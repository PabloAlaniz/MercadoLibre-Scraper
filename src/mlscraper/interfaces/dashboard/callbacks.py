"""Callbacks del dashboard."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import pandas as pd
from dash.dependencies import Input, Output, State

from mlscraper.interfaces.dashboard import layout as ui
from mlscraper.productos import Query, ScraperError

if TYPE_CHECKING:
    from dash import Dash

    from mlscraper.bootstrap import ProductServices
    from mlscraper.interfaces.dashboard.presenter import DashPresenter

logger = logging.getLogger(__name__)


def register_callbacks(app: Dash, services: ProductServices, presenter: DashPresenter) -> None:
    @app.callback(
        [
            Output("scrape-message", "children"),
            Output("scrape-message", "is_open"),
            Output("table-results", "data"),
            Output("table-results", "columns"),
            Output("scatter-plot-container", "children"),
        ],
        [Input("btn-scrape", "n_clicks")],
        [State("input-product", "value"), State("input-vertical", "value")],
    )
    def run_search(n_clicks: int | None, text: str | None, vertical: str | None) -> tuple[Any, ...]:
        text = text or ""
        if not n_clicks or not text.strip():
            return "", False, [], [], None
        try:
            result = services.search_products.execute(Query(text=text, vertical=vertical or "productos"))
        except (ScraperError, ValueError) as error:
            logger.warning("la búsqueda falló: %s", error)
            return f"No se pudo buscar: {error}", True, [], [], None
        rows, columns = presenter.table(result.products)
        if not rows:
            message = f"No se encontraron resultados para {text}."
        elif result.complete:
            message = f"{len(rows)} resultados para {text}."
        else:
            message = f"{len(rows)} resultados para {text}; el sitio cortó la búsqueda antes de terminar."
        plot = None
        if presenter.has_vehicles(rows):
            plot = ui.create_scatter_plot(
                pd.DataFrame([r for r in rows if r["year"] is not None and r["km"] is not None and r["price"] is not None]),
                x_col="km",
                y_col="price",
                color_col="year",
                labels={"km": "Kilómetros", "price": "Precio", "year": "Año"},
                title="Precio según kilómetros y año",
            )
        return message, True, rows, columns, plot
