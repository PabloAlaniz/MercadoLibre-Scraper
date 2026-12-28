"""Application configuration: constants and what the environment sets."""

import os
from pathlib import Path

DATA_DIRECTORY = "data"
CSV_SEPARATOR = ";"

# Carpeta de los datos del usuario; MLSCRAPER_HOME la cambia.
HOME_VARIABLE = "MLSCRAPER_HOME"


def history_path() -> Path:
    """Dónde se guarda el historial de precios."""
    home = os.environ.get(HOME_VARIABLE)
    return (Path(home) if home else Path.home() / ".mlscraper") / "history.db"
