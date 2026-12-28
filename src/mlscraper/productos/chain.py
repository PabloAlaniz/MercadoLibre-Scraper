"""Lectura por capas con respaldo."""

from __future__ import annotations

from dataclasses import fields
from typing import TYPE_CHECKING

from mlscraper.productos.model import Page, Product
from mlscraper.shared.errors import NoDataError
from mlscraper.shared.records import is_empty

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mlscraper.productos.ports import DetailParser, ListingPageParser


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

    def parse_detail(self, body: bytes, page_url: str) -> Product:
        out = None
        for i, parser in enumerate(self.parsers):
            try:
                product = parser.parse_detail(body, page_url)
            except Exception:
                continue
            if out is None:
                out = product
                out.fallback = i > 0
            else:
                _fill(out, product)
        if out is None:
            raise NoDataError("ningún parser reconoció la ficha")
        return out


_NOT_FILLED = ("parser", "fallback", "official_store", "free_shipping", "sponsored")


def _fill(dst: Product, src: Product) -> None:
    """Completa en dst lo que no tiene con lo que trae src. Las
    características se suman: las de dst mandan."""
    for f in fields(Product):
        if f.name in _NOT_FILLED:
            continue
        if f.name == "attributes":
            dst.attributes = {**src.attributes, **dst.attributes}
        elif is_empty(getattr(dst, f.name)):
            setattr(dst, f.name, getattr(src, f.name))
