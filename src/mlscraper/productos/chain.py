"""Lectura por capas con respaldo."""
from __future__ import annotations

from collections.abc import Sequence

from mlscraper.productos.model import Page
from mlscraper.productos.ports import ListingPageParser
from mlscraper.shared.errors import NoDataError


class ListingChain:
    """Prueba parsers en orden: el primero que reconoce la página responde."""

    def __init__(self, parsers: Sequence[ListingPageParser]):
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
