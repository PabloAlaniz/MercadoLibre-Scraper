"""Lectura por capas con respaldo: lo que comparten las cadenas de parsers.

Una capa que no reconoce la página lanza NoDataError y responde la
siguiente. Si una capa falla por otra cosa (un error del parser), también
responde la siguiente, y la falla queda en el log. Cuando ninguna responde,
el error dice por qué no pudo cada una.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Protocol, TypeVar

from mlscraper.shared.errors import NoDataError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

logger = logging.getLogger(__name__)


class Named(Protocol):
    name: str


class Reading(Protocol):
    """Lo que devuelve una capa: sabe si vino de una de respaldo."""

    fallback: bool


P = TypeVar("P", bound=Named)
R = TypeVar("R", bound=Reading)


def _readings(parsers: Sequence[P], read: Callable[[P], R], reasons: list[str]) -> Iterator[R]:
    """Lo que lee cada capa que responde, en orden. Los motivos de las que
    no responden quedan en `reasons`."""
    for position, parser in enumerate(parsers):
        try:
            reading = read(parser)
        except NoDataError as error:
            reasons.append(f"{parser.name}: {error}")
            continue
        except Exception as error:
            logger.warning("el parser %s falló al leer la página", parser.name, exc_info=True)
            reasons.append(f"{parser.name}: {type(error).__name__}: {error}")
            continue
        reading.fallback = position > 0
        yield reading


def _no_data(what: str, reasons: list[str]) -> NoDataError:
    detail = f" ({'; '.join(reasons)})" if reasons else ""
    return NoDataError(f"ningún parser reconoció {what}{detail}")


def first_reading(parsers: Sequence[P], read: Callable[[P], R], *, what: str) -> R:
    """Lo que lee la primera capa que reconoce la página."""
    reasons: list[str] = []
    for reading in _readings(parsers, read, reasons):
        return reading
    raise _no_data(what, reasons)


def merged_reading(parsers: Sequence[P], read: Callable[[P], R], *, fill: Callable[[R, R], None], what: str) -> R:
    """Lo que leen todas las capas: manda la primera que responde y
    `fill(primera, otra)` completa con las demás lo que le falta."""
    reasons: list[str] = []
    readings = _readings(parsers, read, reasons)
    first = next(readings, None)
    if first is None:
        raise _no_data(what, reasons)
    for other in readings:
        fill(first, other)
    return first
