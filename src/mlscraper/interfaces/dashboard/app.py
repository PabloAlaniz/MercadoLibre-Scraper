"""The dashboard: a Flask app that shows a search as a price guide."""

from __future__ import annotations

import csv
import io
import logging
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from flask import Flask, Response, redirect, render_template, request, url_for

from mlscraper.application.services.product_rows import COLUMNS, product_rows
from mlscraper.interfaces.dashboard.search import CONDITIONS, PAGE_CHOICES, VERTICALS, Reading, RecentSearches, SearchForm
from mlscraper.interfaces.dashboard.view import build_page
from mlscraper.productos import BlockedError, ScraperError
from mlscraper.productos.urls import slug
from mlscraper.shared.pace import DEFAULT_PACE, Pace, pace_profile

if TYPE_CHECKING:
    from collections.abc import Callable

    from werkzeug.wrappers import Response as BaseResponse

    from mlscraper.bootstrap import ProductServices

logger = logging.getLogger(__name__)

EXAMPLES = (
    ("notebook gamer", "productos"),
    ("bicicleta rodado 29", "productos"),
    ("toyota corolla", "autos"),
    ("volkswagen gol trend", "autos"),
)
CONTENT_POLICY = "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'"
BLOCKED = (
    "El sitio pidió una verificación y no dejó leer la búsqueda. Suele pasar un rato después: "
    "esperá unos minutos y volvé a intentar."
)
NOT_KEPT = "Esa búsqueda ya no está en memoria: volvé a buscarla para exportarla."


def _now() -> datetime:
    return datetime.now(tz=UTC).astimezone()


class Pages:
    """The pages of the dashboard. Searches already read are kept in memory,
    so reloading a page or exporting it does not ask the site again."""

    def __init__(self, services: ProductServices, clock: Callable[[], datetime]) -> None:
        self.services = services
        self.clock = clock
        self.recent = RecentSearches()

    def read(self, form: SearchForm) -> tuple[Reading | None, str]:
        """(what the search found, or None; why it could not be read)."""
        reading = self.recent.get(form)
        if reading is not None:
            return reading, ""
        try:
            result = self.services.search_products.execute(form.query(), max_pages=form.pages)
        except BlockedError:
            return None, BLOCKED
        except (ScraperError, ValueError) as error:
            logger.warning("la búsqueda falló: %s", error)
            return None, f"No se pudo buscar: {error}."
        if not result.products and not result.complete:
            return None, BLOCKED
        reading = Reading(result, self.clock())
        self.recent.keep(form, reading)
        return reading, ""

    def index(self) -> str | BaseResponse:
        form = SearchForm.from_args(request.args)
        currency = request.args.get("moneda", "")
        if form.text and "releer" in request.args:
            self.recent.forget(form)
            values: dict[str, Any] = {**form.params(), "moneda": currency or None}
            return redirect(url_for("index", **values), code=303)
        reading, problem = self.read(form) if form.text else (None, "")
        page = build_page(form, reading, self.services.price_conversion, wanted=currency) if reading else None
        return render_template(
            "index.html",
            form=form,
            page=page,
            problem=problem,
            verticals=VERTICALS,
            conditions=CONDITIONS,
            page_choices=PAGE_CHOICES,
            examples=EXAMPLES,
        )

    def export(self) -> Response:
        form = SearchForm.from_args(request.args)
        reading = self.recent.get(form)
        if reading is None:
            return Response(NOT_KEPT, status=404, mimetype="text/plain")
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(product_rows(reading.result.products, self.services.price_conversion))
        name = f"{slug(form.text) or 'busqueda'}-{form.vertical}.csv"
        return Response(
            out.getvalue().encode("utf-8-sig"),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )


def dashboard_pace() -> Pace:
    """The pace of the dashboard: the default one, without waiting to retry
    when the site blocks. A page cannot stay loading for the minutes or
    hours a retry waits; it says the read was cut and lets the user decide."""
    return replace(pace_profile(DEFAULT_PACE), max_retries=0)


def _harden(response: Response) -> Response:
    response.headers["Content-Security-Policy"] = CONTENT_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def create_app(services: ProductServices, clock: Callable[[], datetime] = _now) -> Flask:
    """The app over the given services."""
    app = Flask(__name__)
    pages = Pages(services, clock)
    app.add_url_rule("/", "index", pages.index)
    app.add_url_rule("/exportar.csv", "export", pages.export)
    app.after_request(_harden)
    return app
