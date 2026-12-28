"""Interfaces de parser. Cada parser lee una página de una sola manera."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from mlscraper.productos.model import Page, Product


class ListingPageParser(Protocol):
    """Lee una página de resultados. Sin datos reconocibles lanza NoDataError."""

    name: str

    def parse_listing_page(self, body: bytes, page_url: str) -> Page: ...


class DetailParser(Protocol):
    """Lee la ficha de un producto. Sin datos reconocibles lanza NoDataError."""

    name: str

    def parse_detail(self, body: bytes, page_url: str) -> Product: ...
