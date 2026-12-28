"""Dominio de los avisos inmobiliarios: datos y errores. No importa nada de afuera."""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any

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


class InmueblesError(Exception):
    """Base de los errores del núcleo."""


class NoDataError(InmueblesError):
    """La página no tiene datos reconocibles."""


class InvalidQueryError(InmueblesError, ValueError):
    """El sitio no puede expresar esa búsqueda."""


class NotListingError(InmueblesError, ValueError):
    """El id o la URL no es de un aviso."""


class InvalidPaceError(InmueblesError, ValueError):
    """La política de ritmo no tiene sentido."""


class BlockedError(InmueblesError):
    """El sitio no respondió el pedido: lo mandó a una página de verificación
    (inicio de sesión o captcha). El núcleo no baja páginas; lo lanza quien las baja (ver is_verification_url)."""


def _compact(value: Any) -> Any:
    """Convierte a dict/list planos y descarta lo que no tiene dato."""
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, dict):
        return {k: _compact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_compact(v) for v in value]
    return value


def _is_empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


class _Record:
    """to_dict() con el formato de spec/inmuebles/expected: sin campos vacíos."""

    _always: tuple = ()

    def to_dict(self) -> dict:
        out = {}
        for f in fields(self):  # type: ignore[arg-type]
            value = _compact(getattr(self, f.name))
            if f.name in self._always or not _is_empty(value):
                out[f.name] = value
        return out


@dataclass
class Price(_Record):
    amount: float
    currency: str = ""


@dataclass
class Features(_Record):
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
class Location(_Record):
    address: str = ""
    neighborhood: str = ""
    city: str = ""
    state: str = ""
    text: str = ""
    lat: float | None = None
    lon: float | None = None


@dataclass
class Listing(_Record):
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
class Paging(_Record):
    _always = ("total", "pages", "page")

    total: int = 0
    pages: int = 0
    page: int = 1


@dataclass
class Page(_Record):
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
