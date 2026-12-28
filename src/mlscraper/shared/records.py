"""Base de los datos que devuelven los núcleos."""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any


def compact(value: Any) -> Any:
    """Convierte a dict/list planos."""
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, dict):
        return {k: compact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [compact(v) for v in value]
    return value


def is_empty(value: Any) -> bool:
    return value is None or value in ("", [], {})


class Record:
    """to_dict() con el formato de los archivos de spec/: sin campos vacíos,
    salvo los que la clase nombra en `_always`."""

    _always: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        out = {}
        for f in fields(self):  # type: ignore[arg-type]
            value = compact(getattr(self, f.name))
            if f.name in self._always or not is_empty(value):
                out[f.name] = value
        return out


@dataclass
class Price(Record):
    amount: float
    currency: str = ""


@dataclass
class Paging(Record):
    _always = ("total", "pages", "page")

    total: int = 0
    pages: int = 0
    page: int = 1
