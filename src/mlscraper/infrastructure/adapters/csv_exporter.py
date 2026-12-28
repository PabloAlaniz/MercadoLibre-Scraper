"""CSV adapter for ProductExporterPort."""

import logging
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


class CsvProductExporter:
    """Exports product data to CSV files."""

    def __init__(self, data_directory: str, csv_separator: str) -> None:
        self.data_directory = data_directory
        self.csv_separator = csv_separator

    def export(self, data: list[dict[str, Any]], name: str) -> None:
        try:
            directory = Path(self.data_directory)
            directory.mkdir(parents=True, exist_ok=True)
            file_path = directory / f"{name.replace(' ', '-')}.csv"
            pd.DataFrame(data).to_csv(file_path, sep=self.csv_separator)
            logger.info("Datos exportados a %s", file_path)
        except Exception:
            logger.exception("Error al exportar datos a CSV")
