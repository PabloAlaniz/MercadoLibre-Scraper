"""The dashboard: a Flask app that shows a search as a price guide."""

from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from flask import Flask, Response, redirect, render_template, request, url_for

from mlscraper import inmuebles
from mlscraper.application.ports import HistoryError, PageFetchError
from mlscraper.application.services.saved_searches import VERTICAL_PROPERTIES
from mlscraper.interfaces.dashboard.search import (
    CONDITIONS,
    OPERATION_NAMES,
    PAGE_CHOICES,
    PROPERTY_TYPES,
    ROOMS,
    VERTICALS,
    Reading,
    RecentSearches,
    SearchForm,
)
from mlscraper.interfaces.dashboard.sections import ProductSection, PropertySection, Section
from mlscraper.productos import VERTICAL_PRODUCTS, VERTICAL_VEHICLES, BlockedError, ScraperError
from mlscraper.shared.pace import DEFAULT_PACE, Pace, pace_profile
from mlscraper.shared.spreadsheet import safe_rows

if TYPE_CHECKING:
    from collections.abc import Callable

    from werkzeug.wrappers import Response as BaseResponse

    from mlscraper.application.services.price_history import PriceHistoryService
    from mlscraper.bootstrap import ProductServices, PropertyServices
    from mlscraper.interfaces.dashboard.sections import Found
    from mlscraper.shared.history import Comparison, SavedSearch, SearchSummary

logger = logging.getLogger(__name__)

EXAMPLES = (
    SearchForm(text="notebook gamer"),
    SearchForm(text="toyota corolla", vertical=VERTICAL_VEHICLES),
    SearchForm(vertical=VERTICAL_PROPERTIES, operation="venta", property_type="departamentos", location="capital-federal"),
    SearchForm(vertical=VERTICAL_PROPERTIES, operation="alquiler", property_type="departamentos", location="mendoza"),
)
CONTENT_POLICY = (
    "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; "
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
)
# El dashboard solo se abre desde esta computadora: un pedido que llega con
# otro nombre de host viene de una página ajena que apunta acá.
TRUSTED_HOSTS = ["127.0.0.1", "localhost"]
BLOCKED = (
    "El sitio pidió una verificación y no dejó leer la búsqueda. Suele pasar un rato después: "
    "esperá unos minutos y volvé a intentar."
)
NOT_KEPT = "Esa búsqueda ya no está en memoria: volvé a buscarla para exportarla."
SAVED_SHOWN = 12


def _now() -> datetime:
    return datetime.now(tz=UTC).astimezone()


@dataclass(frozen=True)
class SavedLink:
    """A search kept in the history, for the start page. `form` is None when
    the search form cannot ask for it again as it was saved."""

    title: str
    kind: str
    runs: int
    last: str
    form: SearchForm | None


class Pages:
    """The pages of the dashboard. Searches already read are kept in memory,
    so reloading a page or exporting it does not ask the site again. Every
    search read goes to the history."""

    def __init__(self, sections: dict[str, Section], history: PriceHistoryService, clock: Callable[[], datetime]) -> None:
        self.sections = sections
        self.history = history
        self.clock = clock
        self.recent = RecentSearches()

    def read(self, form: SearchForm) -> tuple[Reading[Any] | None, str]:
        """(what the search found, or None; why it could not be read)."""
        reading = self.recent.get(form)
        if reading is not None:
            return reading, ""
        section = self.sections[form.vertical]
        try:
            found = section.search(form)
        except BlockedError:
            return None, BLOCKED
        except (ScraperError, PageFetchError, ValueError) as error:
            logger.warning("la búsqueda falló: %s", error)
            return None, f"No se pudo buscar: {error}."
        if not found.items and not found.complete:
            return None, BLOCKED
        changes, unsaved = self._remember(section.saved(form), found)
        reading = Reading(found.items, self.clock(), found.pages, found.complete, found.stopped, changes, unsaved)
        self.recent.keep(form, reading)
        return reading, ""

    def _remember(self, search: SavedSearch, found: Found) -> tuple[Comparison | None, str]:
        """Keep the run in the history. (how it compares with the previous
        one; why it could not be kept)."""
        try:
            self.history.record(search, found.items, complete=found.complete)
            return self.history.latest_changes(search.key), ""
        except HistoryError as error:
            logger.warning("no se guardó la lectura: %s", error)
            return None, str(error)

    def saved(self) -> list[SavedLink]:
        """The last searches of the history, the most recent first."""
        try:
            summaries = self.history.searches()[:SAVED_SHOWN]
        except HistoryError as error:
            logger.warning("no se leyó el historial: %s", error)
            return []
        return [self._saved_link(summary) for summary in summaries]

    def _saved_link(self, summary: SearchSummary) -> SavedLink:
        search = summary.search
        form: SearchForm | None = SearchForm.from_saved(search)
        try:
            same = form is not None and form.asked and self.sections[form.vertical].saved(form).key == search.key
        except ScraperError:
            same = False
        form = form if same else None
        last = summary.last_run.taken_at.astimezone().strftime("%d/%m a las %H:%M") if summary.last_run else ""
        pages = f" · {form.pages} páginas" if form and form.pages > 1 else ""
        return SavedLink(
            title=form.title + pages if form else search.label,
            kind=VERTICALS.get(search.vertical, search.vertical),
            runs=summary.runs,
            last=last,
            form=form,
        )

    def index(self) -> str | BaseResponse:
        form = SearchForm.from_args(request.args)
        currency = request.args.get("moneda", "")
        if form.asked and "releer" in request.args:
            self.recent.forget(form)
            values: dict[str, Any] = {**form.params(), "moneda": currency or None}
            return redirect(url_for("index", **values), code=303)
        reading, problem = self.read(form) if form.asked else (None, "")
        page = self.sections[form.vertical].page(form, reading, currency) if reading else None
        return render_template(
            "index.html",
            form=form,
            page=page,
            problem=problem,
            wanted=currency,
            saved=[] if form.asked else self.saved(),
            examples=EXAMPLES,
            **CHOICES,
        )

    def export(self) -> Response:
        form = SearchForm.from_args(request.args)
        reading = self.recent.get(form)
        if reading is None:
            return Response(NOT_KEPT, status=404, mimetype="text/plain")
        table = self.sections[form.vertical].table(reading)
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=table.columns)
        writer.writeheader()
        writer.writerows(safe_rows(table.rows))
        return Response(
            out.getvalue().encode("utf-8-sig"),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{form.file_name}.csv"'},
        )


# Lo que ofrecen los campos del formulario.
CHOICES: dict[str, Any] = {
    "verticals": VERTICALS,
    "conditions": CONDITIONS,
    "operations": OPERATION_NAMES,
    "property_types": PROPERTY_TYPES,
    "rooms": ROOMS,
    "page_choices": PAGE_CHOICES,
    "places": inmuebles.locations(),
}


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


def create_app(
    products: ProductServices,
    properties: PropertyServices,
    history: PriceHistoryService,
    *,
    clock: Callable[[], datetime] = _now,
) -> Flask:
    """The app over the given services."""
    app = Flask(__name__)
    app.config["TRUSTED_HOSTS"] = TRUSTED_HOSTS
    goods = ProductSection(products)
    sections: dict[str, Section] = {
        VERTICAL_PRODUCTS: goods,
        VERTICAL_VEHICLES: goods,
        VERTICAL_PROPERTIES: PropertySection(properties, products.price_conversion),
    }
    pages = Pages(sections, history, clock)
    app.add_url_rule("/", "index", pages.index)
    app.add_url_rule("/exportar.csv", "export", pages.export)
    app.after_request(_harden)
    return app
