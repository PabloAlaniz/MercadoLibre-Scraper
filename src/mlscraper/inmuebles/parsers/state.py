"""Parser `state`: el JSON embebido en la página (el más completo)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from mlscraper.inmuebles import reading
from mlscraper.inmuebles.model import (
    PARSER_STATE,
    Listing,
    NoDataError,
    Page,
    Paging,
    Price,
    pages_for,
)
from mlscraper.inmuebles.urls import canonical_url, listing_id
from mlscraper.shared.embedded import as_dict, as_list, dig, initial_state

if TYPE_CHECKING:
    from mlscraper.shared.typing import JsonObject

_PLACEHOLDER_RE = re.compile(r"\{[a-z_]+\}")


def _int(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _price(value: object, currency: object) -> Price | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value:
        return Price(amount=value, currency=currency if isinstance(currency, str) else "")
    return None


class StateParser:
    """Lee el estado embebido, en el listado y en la ficha."""

    name = PARSER_STATE

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        state = initial_state(body)
        if state is None or not isinstance(state.get("results"), list):
            raise NoDataError("la página no trae el estado del listado")
        page = Page(parser=self.name)
        seen: set[str] = set()
        for result in state["results"]:
            card = dig(result, "polycard")
            url = canonical_url(dig(card, "metadata", "url") or "")
            lid = listing_id(url)
            if not lid or lid in seen:
                continue
            seen.add(lid)
            page.listings.append(self._card(as_dict(card), lid, url))
        if state["results"] and not page.listings:
            raise NoDataError(f"de {len(state['results'])} resultados no se pudo leer ningún aviso")
        pagination = as_dict(state.get("pagination"))
        total = max(_int(pagination.get("results_limit")), len(page.listings))
        page.paging = Paging(
            total=total,
            pages=max(_int(pagination.get("page_count")), pages_for(total)),
            page=max(_int(pagination.get("selected_page")), 1),
        )
        return page

    def _card(self, card: JsonObject, lid: str, url: str) -> Listing:
        listing = Listing(id=lid, url=url, parser=self.name)
        for comp in as_list(card.get("components")):
            kind = dig(comp, "type")
            reader = _CARD_COMPONENTS.get(kind) if isinstance(kind, str) else None
            if reader:
                reader(listing, dig(comp, kind))
        listing.photos = _photos(as_list(dig(card, "pictures", "pictures")))
        return listing

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        """No lee datos de contacto del anunciante."""
        state = initial_state(body)
        components = dig(state, "components")
        lid = dig(state, "id")
        if not isinstance(components, dict) or not isinstance(lid, str) or not lid:
            raise NoDataError("la página no trae el estado de la ficha")
        listing = Listing(id=lid, parser=self.name)
        listing.url = canonical_url(dig(state, "metadata", "url_canonical") or "") or canonical_url(page_url)
        listing.title = reading.clean(dig(components, "header", "title"))
        subtitle = dig(components, "header", "subtitle")
        headline = subtitle.split("|")[0] if isinstance(subtitle, str) else ""
        listing.property_type, listing.operation = reading.headline(headline)
        listing.price = _price(dig(components, "price", "price", "value"), dig(components, "price", "price", "currency_id"))
        content = dig(components, "description", "content")
        listing.description = reading.lines(content if isinstance(content, str) else "")
        reading.apply_specs(listing, _specs(components))
        _read_detail_location(listing, dig(components, "location_and_points"))
        seller = dig(components, "seller_profile", "seller_name", "title", "text")
        listing.seller = reading.clean(_PLACEHOLDER_RE.sub("", seller)) if isinstance(seller, str) else ""
        gallery = dig(components, "gallery_mosaic")
        listing.photos = _photos([dig(gallery, "primary"), *as_list(dig(gallery, "secondary"))])
        return listing


def _photos(pictures: list[Any]) -> list[str]:
    ids = (dig(picture, "id") for picture in pictures)
    return [reading.photo_url(photo_id) for photo_id in ids if isinstance(photo_id, str) and photo_id]


def _text(data: object) -> str | None:
    text = dig(data, "text")
    return text if isinstance(text, str) else None


def _read_headline(listing: Listing, data: object) -> None:
    if (text := _text(data)) is not None:
        listing.property_type, listing.operation = reading.headline(text)


def _read_title(listing: Listing, data: object) -> None:
    if (text := _text(data)) is not None:
        listing.title = reading.clean(text)


def _read_location(listing: Listing, data: object) -> None:
    if (text := _text(data)) is not None:
        listing.location = reading.card_location(text)


def _read_pill(listing: Listing, data: object) -> None:
    if (text := _text(data)) is not None:
        listing.development = listing.development or reading.clean(text).lower() == "emprendimiento"


def _read_price(listing: Listing, data: object) -> None:
    current = dig(data, "current_price")
    listing.price = _price(dig(current, "value"), dig(current, "currency")) or listing.price


def _read_attributes(listing: Listing, data: object) -> None:
    for attribute in as_list(dig(data, "texts")):
        if isinstance(attribute, str):
            reading.card_attribute(listing.features, attribute)


_CARD_COMPONENTS = {
    "headline": _read_headline,
    "title": _read_title,
    "location": _read_location,
    "pill": _read_pill,
    "price": _read_price,
    "attributes_list": _read_attributes,
}


def _specs(components: JsonObject) -> list[tuple[str, str]]:
    """La tabla de características de la ficha, como pares (nombre, valor)."""
    specs = []
    for comp in as_list(dig(components, "highlighted_specs_attrs", "components")):
        if dig(comp, "type") != "technical_specifications":
            continue
        for group in as_list(dig(comp, "specs")):
            for attribute in as_list(dig(group, "attributes")):
                label, value = dig(attribute, "id"), dig(attribute, "text")
                if isinstance(label, str) and isinstance(value, str):
                    specs.append((label, value))
    return specs


def _read_detail_location(listing: Listing, data: object) -> None:
    for row in as_list(dig(data, "content_rows")):
        text = dig(row, "title", "text")
        if dig(row, "icon", "id") == "LOCATION_RE" and isinstance(text, str):
            listing.location = reading.detail_location(text)
    point = dig(data, "map_info", "location")
    lat, lon = reading.coordinate(dig(point, "latitude")), reading.coordinate(dig(point, "longitude"))
    if lat is not None and lon is not None:  # las dos o ninguna
        listing.location.lat, listing.location.lon = lat, lon
