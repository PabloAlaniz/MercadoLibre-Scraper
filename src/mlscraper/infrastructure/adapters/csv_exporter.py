"""CSV adapter for ProductExporterPort."""

import logging
from pathlib import Path
from typing import Any

import pandas as pd

from mlscraper.application.ports import ExportError

logger = logging.getLogger(__name__)


class CsvProductExporter:
    """Exports product data to CSV files."""

    def __init__(self, data_directory: str, csv_separator: str) -> None:
        self.data_directory = data_directory
        self.csv_separator = csv_separator

    def export(self, data: list[dict[str, Any]], name: str) -> None:
        file_path = Path(self.data_directory) / f"{name.replace(' ', '-')}.csv"
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(data).to_csv(file_path, sep=self.csv_separator)
        except OSError as error:
            raise ExportError(f"no se pudo guardar {file_path}: {error}") from error
        logger.info("Datos exportados a %s", file_path)
