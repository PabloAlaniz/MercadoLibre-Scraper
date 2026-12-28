"""Lo que comparten las CLIs para guardar una corrida en el historial."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from mlscraper.application.ports import HistoryError
from mlscraper.bootstrap import create_price_history
from mlscraper.interfaces.cli.pace_args import fail

if TYPE_CHECKING:
    import argparse
    from collections.abc import Sequence

    from mlscraper.application.services.price_history import Priced
    from mlscraper.shared.history import SavedSearch


def add_save_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--save", action="store_true", help="guardar los resultados en el historial de precios de esta máquina")


def save_run(search: SavedSearch, items: Sequence[Priced], *, complete: bool) -> bool:
    """Guarda la corrida y avisa cuántas publicaciones quedaron. Devuelve
    False, con el error informado, si el historial falla."""
    try:
        run = create_price_history().record(search, items, complete=complete)
    except HistoryError as error:
        fail(error)
        return False
    saved = f"{run.items} publicaciones guardadas" if run else "no se guardó nada, la búsqueda no leyó ninguna publicación"
    print(f"historial: {saved}", file=sys.stderr, flush=True)
    return True
