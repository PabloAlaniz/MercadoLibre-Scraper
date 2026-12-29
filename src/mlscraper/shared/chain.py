"""Lectura por capas con respaldo: lo que comparten las cadenas de parsers.

Una capa que no reconoce la página lanza NoDataError y responde la
siguiente. Si una capa falla por otra cosa (un error del parser), también
responde la siguiente, y la falla queda en el log. Cuando ninguna responde,
el error dice por qué no pudo cada una.

Una capa también puede responder sin entender la página: si el sitio le
cambia el nombre a un dato, devuelve los resultados sin él. Por eso una
página de resultados se le pide a la primera capa cuya lectura es creíble.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Protocol

from mlscraper.shared.errors import NoDataError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

logger = logging.getLogger(__name__)


class Named(Protocol):
    name: str


class Reading(Protocol):
    """Lo que devuelve una capa: sabe si vino de una de respaldo."""

    fallback: bool


def _readings[P: Named, R: Reading](parsers: Sequence[P], read: Callable[[P], R], reasons: list[str]) -> Iterator[R]:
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


# Con menos resultados que estos no se juzga una lectura por sus precios.
MIN_ITEMS_TO_JUDGE = 5
# De cada cuántos resultados al menos uno tiene que traer precio.
PRICED_ONE_IN = 5


class Priced(Protocol):
    @property
    def price(self) -> object: ...


def mostly_priced(items: Sequence[Priced]) -> bool:
    """Si una lista de resultados trae los precios que cabe esperar. Que casi
    ninguno lo traiga es señal de que la capa no entendió la página."""
    priced = sum(1 for item in items if item.price is not None)
    return len(items) < MIN_ITEMS_TO_JUDGE or priced * PRICED_ONE_IN >= len(items)


def credible_reading[P: Named, R: Reading](
    parsers: Sequence[P], read: Callable[[P], R], *, credible: Callable[[R], bool], what: str
) -> R:
    """Lo que lee la primera capa cuya lectura es creíble. Si ninguna lo es,
    lo que leyó la primera que respondió: es mejor que nada, y queda avisado."""
    reasons: list[str] = []
    first: R | None = None
    for reading in _readings(parsers, read, reasons):
        if credible(reading):
            return reading
        first = first or reading
    if first is None:
        raise _no_data(what, reasons)
    logger.warning("ninguna capa leyó bien %s: los resultados pueden venir sin precio", what)
    return first


def merged_reading[P: Named, R: Reading](
    parsers: Sequence[P], read: Callable[[P], R], *, fill: Callable[[R, R], None], what: str
) -> R:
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
