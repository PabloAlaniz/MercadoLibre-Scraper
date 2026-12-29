"""Lectura de textos de las páginas: lo que comparten los parsers."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from mlscraper.productos.model import CONDITION_NEW, CONDITION_USED, Product

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

_YEAR_RE = re.compile(r"^(19|20)\d{2}$")
_KM_RE = re.compile(r"^(\d[\d.]*)\s*km$", re.IGNORECASE)
_CONDITIONS = {
    "nuevo": CONDITION_NEW,
    "new": CONDITION_NEW,
    "newcondition": CONDITION_NEW,
    "usado": CONDITION_USED,
    "used": CONDITION_USED,
    "usedcondition": CONDITION_USED,
}
_CURRENCIES = {"$": "ARS", "US$": "USD", "U$S": "USD"}


def clean(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def lines(value: object) -> str:
    """Texto de varias líneas, sin espacios de más ni líneas vacías repetidas."""
    if not isinstance(value, str):
        return ""
    out = [" ".join(line.split()) for line in value.replace("\r", "").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def condition(value: object) -> str:
    """nuevo / usado a partir de como lo nombre la página."""
    word = clean(value).rsplit("/", 1)[-1].lower()
    return _CONDITIONS.get(word, "")


def currency(symbol: object) -> str:
    return _CURRENCIES.get(clean(symbol).upper(), "")


def photo_url(photo_id: str) -> str:
    return f"https://http2.mlstatic.com/D_NQ_NP_{photo_id}-O.webp"


def apply_year_km(product: Product, texts: Iterable[object]) -> None:
    """Año y kilómetros de una lista de textos como ["2015", "128.000 Km"]."""
    for raw in texts:
        text = clean(raw)
        if _YEAR_RE.match(text):
            product.year = int(text)
        elif match := _KM_RE.match(text):
            product.km = int(match.group(1).replace(".", ""))


def apply_attributes(product: Product, attributes: Mapping[str, object]) -> None:
    """Guarda las características y saca de ellas marca, modelo, año y kilómetros."""
    product.attributes = {clean(k): clean(v) for k, v in attributes.items() if clean(k) and clean(v)}
    product.brand = product.brand or product.attributes.get("Marca", "")
    product.model = product.model or product.attributes.get("Modelo", "")
    apply_year_km(product, [product.attributes.get("Año", ""), product.attributes.get("Kilómetros", "")])
