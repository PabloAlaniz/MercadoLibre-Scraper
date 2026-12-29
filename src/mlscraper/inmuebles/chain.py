"""Lectura por capas con respaldo."""

from __future__ import annotations

from dataclasses import fields
from typing import TYPE_CHECKING

from mlscraper.inmuebles.model import Listing, Page
from mlscraper.shared.chain import credible_reading, merged_reading, mostly_priced
from mlscraper.shared.records import is_empty

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mlscraper.inmuebles.ports import DetailParser, ListingPageParser


class ListingChain:
    """Prueba parsers en orden: responde el primero que reconoce la página
    y trae los precios que cabe esperar."""

    def __init__(self, parsers: Sequence[ListingPageParser]) -> None:
        self.parsers = list(parsers)

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        def read(parser: ListingPageParser) -> Page:
            return parser.parse_listing_page(body, page_url)

        def credible(page: Page) -> bool:
            return mostly_priced(page.listings)

        return credible_reading(self.parsers, read, credible=credible, what="la página de resultados")


class DetailChain:
    """Lee la ficha con todos los parsers: manda el primero que responde y los
    siguientes completan lo que le falta."""

    def __init__(self, parsers: Sequence[DetailParser]) -> None:
        self.parsers = list(parsers)

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        return merged_reading(self.parsers, lambda parser: parser.parse_detail(body, page_url), fill=_fill, what="la ficha")


def _fill(dst: Listing, src: Listing) -> None:
    """Completa en dst lo que no tiene con lo que trae src."""
    for f in fields(Listing):
        if f.name in ("parser", "fallback", "development"):
            continue
        if f.name in ("features", "location"):
            d, s = getattr(dst, f.name), getattr(src, f.name)
            for sub in fields(d):
                if is_empty(getattr(d, sub.name)):
                    setattr(d, sub.name, getattr(s, sub.name))
        elif is_empty(getattr(dst, f.name)):
            setattr(dst, f.name, getattr(src, f.name))
