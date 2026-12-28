from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import dash_bootstrap_components as dbc
import plotly.express as px
from dash import dash_table, dcc, html

if TYPE_CHECKING:
    import pandas as pd
    from dash.development.base_component import Component


def load_index_html() -> str:
    template = Path(__file__).parent / "templates" / "main_template.html"
    return template.read_text(encoding="utf-8")


def create_layout() -> Component:
    layout = dbc.Container(
        [
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.H1("ML Scraper", className="text-center p-5"),
                            dbc.Input(id="input-product", placeholder="¿Qué buscás?", type="text"),
                            html.Br(),
                            dbc.Select(
                                id="input-vertical",
                                value="productos",
                                options=[{"label": "Productos", "value": "productos"}, {"label": "Autos", "value": "autos"}],
                            ),
                            html.Br(),
                            dbc.Button("Buscar", id="btn-scrape", n_clicks=0),
                            dbc.Alert(id="scrape-message", color="primary", is_open=False),
                            html.Br(),
                            dash_table.DataTable(  # type: ignore[attr-defined]
                                id="table-results",
                                columns=[],
                                data=[],
                                filter_action="native",
                                sort_action="native",
                                sort_mode="multi",
                                page_size=48,
                            ),
                            html.Div(id="scatter-plot-container"),
                        ],
                        width=12,
                    ),
                ]
            ),
        ],
        fluid=True,
    )
    return dcc.Loading(layout, type="circle")


def create_scatter_plot(
    data: pd.DataFrame, *, x_col: str, y_col: str, color_col: str, labels: dict[str, str], title: str
) -> Component:
    if x_col not in data.columns or y_col not in data.columns or color_col not in data.columns:
        return html.Div("Faltan columnas para el gráfico.", style={"color": "red"})
    fig = px.scatter(data, x=x_col, y=y_col, color=color_col, labels=labels, title=title)
    return dcc.Graph(figure=fig)
