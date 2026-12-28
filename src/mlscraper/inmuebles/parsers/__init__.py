"""Parsers concretos y la cadena por defecto.

Cada parser lee la página de una sola manera. Sumar una manera de leer es
escribir otro parser y agregarlo a una cadena; los existentes no cambian.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from mlscraper.inmuebles.chain import DetailChain, ListingChain
from mlscraper.inmuebles.parsers.html import HtmlParser
from mlscraper.inmuebles.parsers.jsonld import JsonLdParser
from mlscraper.inmuebles.parsers.state import StateParser

if TYPE_CHECKING:
    from mlscraper.inmuebles.model import Listing, Page


@dataclass
class Reader:
    """Lee listados y fichas con una cadena de parsers para cada uno."""

    listings: ListingChain
    details: DetailChain

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        return self.listings.parse_listing_page(body, page_url)

    def parse_detail(self, body: bytes, page_url: str) -> Listing:
        return self.details.parse_detail(body, page_url)


def default_reader() -> Reader:
    """El lector con todos los parsers, del más completo al más simple."""
    return Reader(
        listings=ListingChain([StateParser(), JsonLdParser(), HtmlParser()]),
        details=DetailChain([StateParser(), JsonLdParser(), HtmlParser()]),
    )


__all__ = ["HtmlParser", "JsonLdParser", "Reader", "StateParser", "default_reader"]
