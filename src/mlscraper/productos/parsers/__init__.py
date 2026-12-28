"""Parsers concretos y las cadenas por defecto.

Cada parser lee la página de una sola manera. Sumar una manera de leer es
escribir otro parser y agregarlo a una cadena; los existentes no cambian.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from mlscraper.productos.chain import DetailChain, ListingChain
from mlscraper.productos.parsers.html import HtmlParser
from mlscraper.productos.parsers.jsonld import JsonLdParser
from mlscraper.productos.parsers.state import StateParser
from mlscraper.productos.parsers.stream import StreamParser

if TYPE_CHECKING:
    from mlscraper.productos.model import Page, Product


@dataclass
class Reader:
    """Lee resultados y fichas con una cadena de parsers para cada uno."""

    listings: ListingChain
    details: DetailChain

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        return self.listings.parse_listing_page(body, page_url)

    def parse_detail(self, body: bytes, page_url: str) -> Product:
        return self.details.parse_detail(body, page_url)


def default_reader() -> Reader:
    """El lector con todos los parsers, del más completo al más simple."""
    return Reader(
        listings=ListingChain([StreamParser()]),
        details=DetailChain([StateParser(), JsonLdParser(), HtmlParser()]),
    )


def default_listing_reader() -> ListingChain:
    """La cadena con todos los parsers de resultados."""
    return default_reader().listings


__all__ = ["HtmlParser", "JsonLdParser", "Reader", "StateParser", "StreamParser", "default_listing_reader", "default_reader"]
