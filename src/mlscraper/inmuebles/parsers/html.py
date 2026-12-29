"""Parser `html`: el marcado de la página (tarjetas del listado y ficha)."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from mlscraper.inmuebles import reading
from mlscraper.inmuebles.model import (
    CURRENCY_ARS,
    CURRENCY_USD,
    PARSER_HTML,
    Listing,
    NoDataError,
    Page,
    Paging,
    Price,
    pages_for,
)
from mlscraper.inmuebles.urls import canonical_url, listing_id
from mlscraper.shared.embedded import text_of

_GEO_RE = re.compile(r"center=(-?\d+\.\d+)%2C(-?\d+\.\d+)")
_PHOTO_RE = re.compile(r"/D_NQ_NP_(?:2X_)?([^/]+)-[A-Z]\.\w+$")
_TOTAL_RE = re.compile(r"(\d[\d.]*) resultados")


def _text(node: Tag | None) -> str:
    """Texto de un nodo; cada <br> es un salto de línea."""
    if node is None:
        return ""
    for br in node.select("br"):
        br.replace_with("\n")
    return node.get_text()


def _attr(node: Tag | None, name: str) -> str:
    """Valor de un atributo, o "" si falta."""
    value = node.get(name) if node is not None else None
    return value if isinstance(value, str) else ""


def _card_price(card: Tag) -> Price | None:
    """Precio de una tarjeta: el monto vigente, con «US$» o «$»."""
    current = card.select_one(".poly-price__current")
    if current is None:
        return None
    amount = current.select_one(".andes-money-amount__fraction")
    value = reading.number(_text(amount))
    if not value:
        return None
    symbol = reading.clean(_text(current.select_one(".andes-money-amount__currency-symbol")))
    currency = CURRENCY_USD if "U" in symbol.upper() else CURRENCY_ARS if "$" in symbol else ""
    return Price(amount=value, currency=currency)


class HtmlParser:
    """Lee el marcado: en el listado, las tarjetas; en la ficha, título,
    subtítulo, descripción, tabla de características y coordenadas. No lee
    datos de contacto."""

    name = PARSER_HTML

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        soup = BeautifulSoup(text_of(body), "html.parser")
        page = Page(parser=self.name)
        seen: set[str] = set()
        for card in soup.select(".poly-card"):
            link = card.select_one("a.poly-component__title")
            url = canonical_url(_attr(link, "href"))
            lid = listing_id(url)
            if not lid or lid in seen:
                continue
            seen.add(lid)
            listing = Listing(id=lid, url=url, title=reading.clean(_text(link)), parser=self.name)
            listing.property_type, listing.operation = reading.headline(_text(card.select_one(".poly-component__headline")))
            listing.development = any(
                reading.clean(_text(pill)).lower() == "emprendimiento" for pill in card.select(".poly-pill__pill")
            )
            listing.price = _card_price(card)
            for item in card.select(".poly-attributes_list__item"):
                reading.card_attribute(listing.features, _text(item))
            location = card.select_one(".poly-component__location")
            if location is not None:
                listing.location = reading.card_location(_text(location))
            match = _PHOTO_RE.search(_attr(card.select_one("img.poly-component__picture"), "src"))
            if match:
                listing.photos = [reading.photo_url(match.group(1))]
            page.listings.append(listing)
        if not page.listings:
            raise NoDataError("la página no trae tarjetas de avisos")
        total = len(page.listings)
        match = _TOTAL_RE.search(_text(soup.select_one(".ui-search-search-result__quantity-results")))
        if match:
            total = max(total, int(reading.number(match.group(1)) or 0))
        current = reading.number(_text(soup.select_one(".andes-pagination__button--current")))
        page.paging = Paging(total=total, pages=pages_for(total), page=int(current) if current else 1)
        return page

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        text = text_of(body)
        soup = BeautifulSoup(text, "html.parser")
        title = reading.clean(_text(soup.select_one("h1.ui-pdp-title")))
        if not title:
            raise NoDataError("la página no tiene el título de una ficha")
        listing = Listing(title=title, parser=self.name)
        listing.url = canonical_url(page_url)
        listing.id = listing_id(listing.url) or ""
        if not listing.id:
            raise NoDataError("el HTML no trae el id: hace falta la URL de la ficha")
        subtitle = _text(soup.select_one(".ui-pdp-subtitle"))
        listing.property_type, listing.operation = reading.headline(subtitle.split("|")[0])
        listing.description = reading.lines(_text(soup.select_one(".ui-pdp-description__content")))
        specs = []
        for row in soup.select("tr"):
            label = "".join(_text(cell) for cell in row.select("th"))
            value = "".join(_text(cell) for cell in row.select("td"))
            specs.append((label, value))
        reading.apply_specs(listing, specs)
        match = _GEO_RE.search(text)
        if match:
            listing.location.lat, listing.location.lon = float(match.group(1)), float(match.group(2))
        return listing
