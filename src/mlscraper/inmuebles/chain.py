"""Lectura por capas con respaldo."""

from __future__ import annotations

from dataclasses import fields
from typing import TYPE_CHECKING

from mlscraper.inmuebles.model import Listing, NoDataError, Page

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mlscraper.inmuebles.ports import DetailParser, ListingPageParser


class ListingChain:
    """Prueba parsers en orden: el primero que reconoce la página responde."""

    def __init__(self, parsers: Sequence[ListingPageParser]) -> None:
        self.parsers = list(parsers)

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        for i, parser in enumerate(self.parsers):
            try:
                page = parser.parse_listing_page(body, page_url)
            except Exception:
                continue
            page.fallback = i > 0
            return page
        raise NoDataError("ningún parser reconoció la página de resultados")


class DetailChain:
    """Lee la ficha con todos los parsers: manda el primero que responde y los
    siguientes completan lo que le falta."""

    def __init__(self, parsers: Sequence[DetailParser]) -> None:
        self.parsers = list(parsers)

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        out = None
        for i, parser in enumerate(self.parsers):
            try:
                listing = parser.parse_detail(body, page_url)
            except Exception:
                continue
            if out is None:
                out = listing
                out.fallback = i > 0
            else:
                _fill(out, listing)
        if out is None:
            raise NoDataError("ningún parser reconoció la ficha")
        return out


def _missing(value: object) -> bool:
    return value is None or value in ("", [], {})


def _fill(dst: Listing, src: Listing) -> None:
    """Completa en dst lo que no tiene con lo que trae src."""
    for f in fields(Listing):
        if f.name in ("parser", "fallback", "development"):
            continue
        if f.name in ("features", "location"):
            d, s = getattr(dst, f.name), getattr(src, f.name)
            for sub in fields(d):
                if _missing(getattr(d, sub.name)):
                    setattr(d, sub.name, getattr(s, sub.name))
        elif _missing(getattr(dst, f.name)):
            setattr(dst, f.name, getattr(src, f.name))
