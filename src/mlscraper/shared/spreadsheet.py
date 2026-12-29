"""Texto que va a parar a una planilla.

Una planilla toma por fórmula la celda que empieza con ciertos signos. Lo que
se exporta viene del sitio, así que un título como `=HYPERLINK(…)` no puede
llegar tal cual: se le antepone un apóstrofo, que la planilla muestra como
texto.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: object) -> object:
    """El valor de una celda. Solo cambia los textos; los números quedan como están."""
    if isinstance(value, str) and value.startswith(_FORMULA_STARTS):
        return "'" + value
    return value


def safe_rows(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [{key: safe_cell(value) for key, value in row.items()} for row in rows]
