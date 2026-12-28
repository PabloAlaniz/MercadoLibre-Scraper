"""Parser `html`: el marcado de la página (tarjetas del listado y ficha)."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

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
from mlscraper.inmuebles.parsers._embedded import text_of
from mlscraper.inmuebles.urls import canonical_url, listing_id

_GEO_RE = re.compile(r"center=(-?\d+\.\d+)%2C(-?\d+\.\d+)")
_PHOTO_RE = re.compile(r"/D_NQ_NP_(?:2X_)?([^/]+)-[A-Z]\.\w+$")
_TOTAL_RE = re.compile(r"(\d[\d.]*) resultados")


def _text(node) -> str:
    """Texto de un nodo; cada <br> es un salto de línea."""
    if node is None:
        return ""
    for br in node.find_all("br"):
        br.replace_with("\n")
    return node.get_text()


def _card_price(card) -> Price | None:
    """Precio de una tarjeta: el monto vigente, con «US$» o «$»."""
    current = card.find(class_="poly-price__current")
    amount = current.find(class_="andes-money-amount__fraction") if current else None
    value = reading.number(_text(amount))
    if not value:
        return None
    symbol = reading.clean(_text(current.find(class_="andes-money-amount__currency-symbol")))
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
        seen = set()
        for card in soup.find_all(class_="poly-card"):
            link = card.find("a", class_="poly-component__title")
            url = canonical_url(link.get("href", "") if link else "")
            lid = listing_id(url)
            if not lid or lid in seen:
                continue
            seen.add(lid)
            listing = Listing(id=lid, url=url, title=reading.clean(_text(link)), parser=self.name)
            listing.property_type, listing.operation = reading.headline(_text(card.find(class_="poly-component__headline")))
            listing.development = any(
                reading.clean(_text(pill)).lower() == "emprendimiento" for pill in card.find_all(class_="poly-pill__pill")
            )
            listing.price = _card_price(card)
            for item in card.find_all(class_="poly-attributes_list__item"):
                reading.card_attribute(listing.features, _text(item))
            location = card.find(class_="poly-component__location")
            if location is not None:
                listing.location = reading.card_location(_text(location))
            picture = card.find("img", class_="poly-component__picture")
            match = _PHOTO_RE.search(picture.get("src", "") if picture else "")
            if match:
                listing.photos = [reading.photo_url(match.group(1))]
            page.listings.append(listing)
        if not page.listings:
            raise NoDataError("la página no trae tarjetas de avisos")
        total = len(page.listings)
        match = _TOTAL_RE.search(_text(soup.find(class_="ui-search-search-result__quantity-results")))
        if match:
            total = max(total, int(reading.number(match.group(1)) or 0))
        current = reading.number(_text(soup.find(class_="andes-pagination__button--current")))
        page.paging = Paging(total=total, pages=pages_for(total), page=int(current) if current else 1)
        return page

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        text = text_of(body)
        soup = BeautifulSoup(text, "html.parser")
        title = reading.clean(_text(soup.find("h1", class_="ui-pdp-title")))
        if not title:
            raise NoDataError("la página no tiene el título de una ficha")
        listing = Listing(title=title, parser=self.name)
        listing.url = canonical_url(page_url)
        listing.id = listing_id(listing.url) or ""
        subtitle = _text(soup.find(class_="ui-pdp-subtitle"))
        listing.property_type, listing.operation = reading.headline(subtitle.split("|")[0])
        listing.description = reading.lines(_text(soup.find(class_="ui-pdp-description__content")))
        specs = []
        for row in soup.find_all("tr"):
            label = "".join(_text(cell) for cell in row.find_all("th"))
            value = "".join(_text(cell) for cell in row.find_all("td"))
            specs.append((label, value))
        reading.apply_specs(listing, specs)
        match = _GEO_RE.search(text)
        if match:
            listing.location.lat, listing.location.lon = float(match.group(1)), float(match.group(2))
        return listing
