"""Reglas de lectura que comparten los parsers (docs/especificacion-inmuebles.md)."""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING

from mlscraper.inmuebles.model import (
    CURRENCY_ARS,
    CURRENCY_USD,
    OPERATION_RENT,
    OPERATION_SALE,
    OPERATION_TEMP_RENT,
    Features,
    Listing,
    Location,
    Price,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

_SPACES_RE = re.compile(r"[\s\u00a0]+")
_COORDINATE_RE = re.compile(r"-?\d+(\.\d+)?")
_NUMBER_RE = re.compile(r"\d[\d.]*(?:,\d+)?")

_PROPERTY_TYPES = {
    "departamento": "departamentos",
    "casa": "casas",
    "ph": "ph",
    "terreno": "terrenos-lotes",
    "oficina": "oficinas",
    "quinta": "quintas",
}


def clean(text: str | None) -> str:
    """Une los espacios (también los duros) y recorta los extremos."""
    return _SPACES_RE.sub(" ", text or "").strip()


def lines(text: str | None) -> str:
    """Limpia un texto conservando un párrafo por línea."""
    return "\n".join(line for line in (clean(part) for part in (text or "").split("\n")) if line)


def coordinate(value: object) -> float | None:
    """Una latitud o longitud: un número finito, o un texto que lo escribe."""
    if isinstance(value, str):
        value = float(value) if _COORDINATE_RE.fullmatch(value) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def number(text: str | None) -> float | None:
    """Primer número de un texto: «1.200» es 1200 y «45,5», 45.5."""
    m = _NUMBER_RE.search(text or "")
    if not m:
        return None
    return float(m.group(0).replace(".", "").replace(",", "."))


def headline(text: str | None) -> tuple[str, str]:
    """Separa «Departamento en alquiler» en tipo y operación."""
    low = clean(text).lower()
    kind, operation = low, ""
    if " en " in low:
        kind, rest = low.split(" en ", 1)
        if "tempor" in rest:
            operation = OPERATION_TEMP_RENT
        elif "alquiler" in rest:
            operation = OPERATION_RENT
        elif "venta" in rest:
            operation = OPERATION_SALE
    return _PROPERTY_TYPES.get(kind, kind), operation


def _parts(text: str) -> list[str]:
    return [p for p in (clean(part) for part in text.split(",")) if p]


def card_location(text: str | None) -> Location:
    """Ubicación de una tarjeta: ciudad al final, antes el barrio y el resto la dirección."""
    loc = Location(text=clean(text))
    match _parts(loc.text):
        case [city]:
            loc.city = city
        case [neighborhood, city]:
            loc.neighborhood, loc.city = neighborhood, city
        case [*address, neighborhood, city]:
            loc.address, loc.neighborhood, loc.city = ", ".join(address), neighborhood, city
    return loc


def detail_location(text: str | None) -> Location:
    """Ubicación de una ficha, que termina en ciudad y provincia."""
    loc = Location(text=clean(text))
    match _parts(loc.text):
        case [city, state]:
            loc.city, loc.state = city, state
        case [neighborhood, city, state]:
            loc.neighborhood, loc.city, loc.state = neighborhood, city, state
        case [*address, neighborhood, city, state]:
            loc.address, loc.neighborhood, loc.city, loc.state = ", ".join(address), neighborhood, city, state
    return loc


# Lo máximo que se acepta como medida o cantidad: lo que lo supera no es un
# dato de un aviso.
MAX_COUNT = 1e9


def card_attribute(features: Features, text: str | None) -> None:
    """Lee «5 ambs.», «2 baños», «400 m² totales», «35 m² cubiertos»."""
    low = clean(text).lower()
    value = number(low)
    if value is None or value > MAX_COUNT:
        return
    if "m²" in low and "cubiert" in low:
        features.covered_area_m2 = value
    elif "m²" in low:
        features.total_area_m2 = value
    elif "amb" in low:
        features.rooms = int(value)
    elif "dorm" in low:
        features.bedrooms = int(value)
    elif "baño" in low:
        features.bathrooms = int(value)
    elif "cochera" in low:
        features.parking_spaces = int(value)


_SPEC_AREAS = {"superficie total": "total_area_m2", "superficie cubierta": "covered_area_m2"}
_SPEC_COUNTS = {"ambientes": "rooms", "dormitorios": "bedrooms", "baños": "bathrooms", "cocheras": "parking_spaces"}


def _apply_spec(listing: Listing, label: str, value: str) -> None:
    features = listing.features
    low, low_value, num = label.lower(), value.lower(), number(value)
    size = num if num is not None and num <= MAX_COUNT else None
    if low in _SPEC_AREAS and size is not None:
        setattr(features, _SPEC_AREAS[low], size)
    elif low in _SPEC_COUNTS and size is not None:
        setattr(features, _SPEC_COUNTS[low], int(size))
    elif low == "antigüedad" and size is not None:
        features.age_years = int(size)
    elif low == "antigüedad" and "estrenar" in low_value:
        features.age_years = 0
    elif low == "expensas" and num:
        currency = CURRENCY_USD if "USD" in value or "US$" in value else CURRENCY_ARS
        listing.expenses = Price(amount=num, currency=currency)
    elif low_value == "sí":
        listing.amenities.append(label)
    elif low_value != "no":
        features.other[label] = value


def apply_specs(listing: Listing, specs: Iterable[tuple[str, str]]) -> None:
    """Vuelca la tabla de características: medidas a features, expensas a
    expenses, los «Sí» a amenities (ordenadas), los «No» se descartan y el
    resto queda en features.other."""
    for raw_label, raw_value in specs:
        label, value = clean(raw_label), clean(raw_value)
        if label and value:
            _apply_spec(listing, label, value)
    listing.amenities.sort()


def photo_url(photo_id: str) -> str:
    return f"https://http2.mlstatic.com/D_NQ_NP_{photo_id}-O.webp"
