"""Presenter del dashboard: resultados como filas y columnas de una tabla."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from mlscraper.application.services.product_rows import product_rows

if TYPE_CHECKING:
    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.productos import Product

Row = dict[str, Any]

_COLUMNS = [
    ("title", "Título", "text"),
    ("price", "Precio", "numeric"),
    ("currency", "Moneda", "text"),
    ("price_ars", "En pesos", "numeric"),
    ("price_usd", "En dólares", "numeric"),
    ("condition", "Condición", "text"),
    ("seller", "Vendedor", "text"),
    ("year", "Año", "numeric"),
    ("km", "Kilómetros", "numeric"),
    ("location", "Ubicación", "text"),
    ("link", "Link", "text"),
]


class DashPresenter:
    """No calcula nada: pide las filas al servicio y decide qué columnas mostrar."""

    def __init__(self, price_conversion: PriceConversionService) -> None:
        self.price_conversion = price_conversion

    def table(self, products: list[Product]) -> tuple[list[Row], list[Row]]:
        """(filas, columnas) para un DataTable. Solo van las columnas con algún dato."""
        rows = product_rows(products, self.price_conversion)
        for row in rows:
            row["link"] = f"[Ver]({row['url']})" if row["url"] else ""
        columns = []
        for key, name, kind in _COLUMNS:
            if any(row[key] not in (None, "") for row in rows):
                column = {"name": name, "id": key, "type": kind}
                if key == "link":
                    column["presentation"] = "markdown"
                columns.append(column)
        return rows, columns

    @staticmethod
    def has_vehicles(rows: list[Row]) -> bool:
        return any(row.get("year") is not None and row.get("km") is not None for row in rows)
