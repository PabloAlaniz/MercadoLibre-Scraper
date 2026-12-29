"""Lo que comparten las CLIs: las opciones de ritmo y los avisos."""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING

from mlscraper.application.services.page_walker import STOPPED_BLOCKED, STOPPED_ERROR, STOPPED_PAGE_CAP
from mlscraper.shared.pace import DEFAULT_PACE, Pace, pace_profile, pace_profiles

if TYPE_CHECKING:
    import argparse

EXIT_ERROR = 1
EXIT_BLOCKED = 3


def add_pace_arguments(parser: argparse.ArgumentParser) -> None:
    pace = parser.add_argument_group("ritmo", "cuánto esperar entre pedidos y qué hacer si el sitio bloquea")
    pace.add_argument("--pace", default=DEFAULT_PACE, help=f"perfil: {' | '.join(pace_profiles())} (por defecto, {DEFAULT_PACE})")
    pace.add_argument("--min-delay", type=float, metavar="S", help="pausa mínima entre pedidos, en segundos")
    pace.add_argument("--max-delay", type=float, metavar="S", help="pausa máxima entre pedidos, en segundos")
    pace.add_argument("--max-retries", type=int, metavar="N", help="reintentos de una página bloqueada")
    pace.add_argument("--block-wait", type=float, metavar="S", help="espera antes del primer reintento, en segundos")
    pace.add_argument("--no-warm-up", action="store_true", help="no visitar la portada antes del primer pedido")


def pace_of(args: argparse.Namespace) -> Pace:
    """El perfil elegido, con los valores sueltos que se hayan pasado."""
    changes = {
        name: value
        for name, value in [
            ("min_delay", args.min_delay),
            ("max_delay", args.max_delay),
            ("max_retries", args.max_retries),
            ("block_wait", args.block_wait),
        ]
        if value is not None
    }
    return pace_profile(args.pace, **changes)


def warn(message: str) -> None:
    print(f"aviso: {message}", file=sys.stderr, flush=True)


def fail(error: Exception) -> None:
    print(f"error: {error}", file=sys.stderr)


def report_stop(stopped: str, pages: int) -> int:
    """Avisa por qué una búsqueda cortó antes de tiempo. Devuelve el código
    de salida que le corresponde: 0 si lo leído está completo."""
    if stopped == STOPPED_BLOCKED:
        warn(f"el sitio bloqueó la búsqueda: quedó incompleta, con {pages} páginas leídas")
        return EXIT_BLOCKED
    if stopped == STOPPED_ERROR:
        warn(f"una página no se pudo leer: la búsqueda quedó incompleta, con {pages} páginas leídas")
        return EXIT_ERROR
    if stopped == STOPPED_PAGE_CAP:
        warn(f"el perfil de ritmo corta en {pages} páginas por corrida; quedan más")
    return 0
