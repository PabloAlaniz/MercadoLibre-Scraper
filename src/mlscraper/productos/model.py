"""Dominio de los resultados de productos y vehículos: datos y constantes."""
from __future__ import annotations

from dataclasses import dataclass, field

from mlscraper.shared.records import Paging, Price, Record

PAGE_SIZE = 48
# El sitio no muestra más páginas que estas de una búsqueda.
MAX_PAGES = 42

VERTICAL_PRODUCTS = "productos"
VERTICAL_VEHICLES = "autos"

CONDITION_NEW = "nuevo"
CONDITION_USED = "usado"

PARSER_STREAM = "stream"


@dataclass
class Product(Record):
    """Un resultado de una búsqueda. Los vehículos son productos con año,
    kilómetros y ubicación."""

    id: str = ""
    product_id: str = ""
    title: str = ""
    url: str = ""
    price: Price | None = None
    previous_price: float | None = None
    discount_pct: int | None = None
    seller: str = ""
    official_store: bool = False
    condition: str = ""
    shipping: str = ""
    free_shipping: bool = False
    image_url: str = ""
    category_id: str = ""
    domain_id: str = ""
    sponsored: bool = False
    year: int | None = None
    km: int | None = None
    location: str = ""

    def to_dict(self) -> dict:
        out = super().to_dict()
        for flag in ("official_store", "free_shipping", "sponsored"):
            if not out.get(flag):
                out.pop(flag, None)
        return out


@dataclass
class Page(Record):
    """Una página de resultados."""

    _always = ("products", "paging")

    products: list = field(default_factory=list)
    paging: Paging = field(default_factory=Paging)
    parser: str = ""
    fallback: bool = False

    def to_dict(self) -> dict:
        out = super().to_dict()
        if not self.fallback:
            out.pop("fallback", None)
        return out


__all__ = ["Page", "Paging", "Price", "Product"]
