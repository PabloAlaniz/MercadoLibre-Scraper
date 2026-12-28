"""Interfaces de parser. Cada parser lee una página de una sola manera."""
from __future__ import annotations

from typing import Protocol

from mlscraper.productos.model import Page


class ListingPageParser(Protocol):
    """Lee una página de resultados. Sin datos reconocibles lanza NoDataError."""

    name: str

    def parse_listing_page(self, body: bytes, page_url: str) -> Page: ...
