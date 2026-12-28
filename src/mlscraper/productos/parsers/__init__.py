"""Parsers concretos y la cadena por defecto.

Cada parser lee la página de una sola manera. Sumar una manera de leer es
escribir otro parser y agregarlo a la cadena; los existentes no cambian.
"""
from __future__ import annotations

from mlscraper.productos.chain import ListingChain
from mlscraper.productos.parsers.stream import StreamParser


def default_listing_reader() -> ListingChain:
    """La cadena con todos los parsers de resultados."""
    return ListingChain([StreamParser()])


__all__ = ["StreamParser", "default_listing_reader"]
