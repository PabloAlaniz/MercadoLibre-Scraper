"""Dominio de los avisos inmobiliarios: datos y errores."""
from __future__ import annotations

from dataclasses import dataclass, field

from mlscraper.shared.errors import BlockedError, InvalidQueryError, NoDataError, ScraperError
from mlscraper.shared.records import Paging, Price, Record

PAGE_SIZE = 48
# El sitio no muestra más páginas que estas de una búsqueda, tenga los
# resultados que tenga.
MAX_PAGES = 42

OPERATION_SALE = "venta"
OPERATION_RENT = "alquiler"
OPERATION_TEMP_RENT = "alquiler-temporario"

CURRENCY_ARS = "ARS"
CURRENCY_USD = "USD"

PARSER_STATE = "state"
PARSER_JSONLD = "jsonld"
PARSER_HTML = "html"


# Nombre histórico de la base de errores: es la misma clase para los dos núcleos.
InmueblesError = ScraperError


class NotListingError(InmueblesError, ValueError):
    """El id o la URL no es de un aviso."""


class InvalidPaceError(InmueblesError, ValueError):
    """La política de ritmo no tiene sentido."""


@dataclass
class Features(Record):
    """Características. None es «no informado», que no es lo mismo que cero."""

    total_area_m2: float | None = None
    covered_area_m2: float | None = None
    rooms: int | None = None
    bedrooms: int | None = None
    bathrooms: int | None = None
    parking_spaces: int | None = None
    age_years: int | None = None
    other: dict = field(default_factory=dict)


@dataclass
class Location(Record):
    address: str = ""
    neighborhood: str = ""
    city: str = ""
    state: str = ""
    text: str = ""
    lat: float | None = None
    lon: float | None = None


@dataclass
class Listing(Record):
    """Un aviso inmobiliario."""

    _always = ("development",)

    id: str = ""
    url: str = ""
    title: str = ""
    property_type: str = ""
    operation: str = ""
    development: bool = False
    price: Price | None = None
    expenses: Price | None = None
    features: Features = field(default_factory=Features)
    amenities: list = field(default_factory=list)
    location: Location = field(default_factory=Location)
    seller: str = ""
    photos: list = field(default_factory=list)
    description: str = ""
    parser: str = ""
    fallback: bool = False

    def to_dict(self) -> dict:
        out = super().to_dict()
        if not self.fallback:
            out.pop("fallback", None)
        return out


@dataclass
class Page(Record):
    """Una página de resultados."""

    _always = ("listings", "paging")

    listings: list = field(default_factory=list)
    paging: Paging = field(default_factory=Paging)
    parser: str = ""
    fallback: bool = False

    def to_dict(self) -> dict:
        out = super().to_dict()
        if not self.fallback:
            out.pop("fallback", None)
        return out


def pages_for(total: int) -> int:
    """Páginas de una búsqueda a partir del total que informa la página."""
    return min(-(-total // PAGE_SIZE), MAX_PAGES)


__all__ = [
    "BlockedError",
    "InvalidQueryError",
    "NoDataError",
    "Paging",
    "Price",
]
