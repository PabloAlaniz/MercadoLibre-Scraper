"""What the page shows: a search turned into text, positions and marks.

Nothing here computes a price: the report service does. This module formats
numbers, places them on a shared axis and words the notes.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from mlscraper.application.services.price_conversion import ARS, USD
from mlscraper.application.services.price_report import PriceReport, build_report, main_currency
from mlscraper.application.services.price_stats import HIGH, LOW, USUAL, VERY_HIGH, VERY_LOW
from mlscraper.application.use_cases.search_products import STOPPED_BLOCKED

if TYPE_CHECKING:
    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.application.services.price_stats import PriceSummary
    from mlscraper.interfaces.dashboard.search import Reading, SearchForm
    from mlscraper.productos import Product

CURRENCY_NAMES = {ARS: "Pesos", USD: "Dólares"}
CURRENCY_SYMBOLS = {ARS: "$", USD: "US$"}
POSITION_LABELS = {VERY_LOW: "Muy bajo", LOW: "Bajo", USUAL: "Habitual", HIGH: "Alto", VERY_HIGH: "Muy alto"}
OUT_OF_RANGE = (VERY_LOW, VERY_HIGH)
MILLION = 1_000_000
MIN_PLOT_POINTS = 3
YEAR_STEPS = 4
PLOT_WIDTH, PLOT_HEIGHT = 760, 460
PLOT_LEFT, PLOT_RIGHT, PLOT_TOP, PLOT_BOTTOM = 84, 20, 48, 58


def number(value: float) -> str:
    """A whole number the way it is written here: 1.250.000."""
    return f"{round(value):,}".replace(",", ".")


def money(amount: float, currency: str) -> str:
    return f"{CURRENCY_SYMBOLS.get(currency, currency)} {number(amount)}"


def short_number(value: float) -> str:
    """A number for an axis: millions are abbreviated."""
    if abs(value) >= MILLION:
        return f"{value / MILLION:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " M"
    return number(value)


def nice_ticks(low: float, high: float, count: int = 4, *, cover: bool = False) -> list[float]:
    """Round values between `low` and `high`, about `count` of them. With
    `cover`, the first and the last one enclose the two."""
    if high <= low:
        return [low]
    raw = (high - low) / count
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    first, last = low / step, high / step
    numbers = range(math.floor(first), math.ceil(last) + 1) if cover else range(math.ceil(first), math.floor(last) + 1)
    return [n * step for n in numbers]


@dataclass(frozen=True)
class Scale:
    """A stretch of values laid on a line that goes from 0 to 100."""

    low: float
    high: float

    def at(self, value: float) -> float:
        if self.high <= self.low:
            return 50.0
        return round(min(100.0, max(0.0, 100 * (value - self.low) / (self.high - self.low))), 2)


def price_scale(summary: PriceSummary) -> Scale:
    """The axis every price of a search is placed on. Prices out of range do
    not stretch it: they sit at its ends."""
    if not summary.reliable:
        return Scale(summary.minimum, summary.maximum)
    return Scale(max(summary.minimum, summary.low_fence), min(summary.maximum, summary.high_fence))


@dataclass(frozen=True)
class Tick:
    at: float
    label: str


@dataclass(frozen=True)
class Mark:
    at: float
    out: bool


@dataclass(frozen=True)
class CurrencyView:
    """The prices of the search in one currency."""

    code: str
    name: str
    available: bool = False
    reliable: bool = False
    count: int = 0
    median: str = ""
    low: str = ""
    high: str = ""
    minimum: str = ""
    maximum: str = ""
    band_at: float = 0.0
    band_width: float = 0.0
    median_at: float = 0.0
    ticks: list[Tick] = field(default_factory=list)
    marks: list[Mark] = field(default_factory=list)

    @property
    def has_out(self) -> bool:
        return any(mark.out for mark in self.marks)


@dataclass(frozen=True)
class Cell:
    """The price of a row in one currency."""

    amount: str = ""
    at: float | None = None
    position: str = ""
    label: str = ""
    out: bool = False
    order: int = 0


@dataclass(frozen=True)
class Row:
    title: str
    url: str
    facts: list[str]
    year: str
    km: str
    published: str
    published_in: str
    cells: dict[str, Cell]


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    step: int
    tip: str


@dataclass(frozen=True)
class Plot:
    """Price against kilometres, one point per vehicle, darker when newer."""

    points: list[Point]
    x_ticks: list[Tick]
    y_ticks: list[Tick]
    legend: list[str]
    width: int = PLOT_WIDTH
    height: int = PLOT_HEIGHT
    left: int = PLOT_LEFT
    right: int = PLOT_WIDTH - PLOT_RIGHT
    top: int = PLOT_TOP
    bottom: int = PLOT_HEIGHT - PLOT_BOTTOM


@dataclass(frozen=True)
class PageView:
    """Everything the page needs to show a search."""

    rows: list[Row]
    currencies: dict[str, CurrencyView]
    currency: str
    plots: dict[str, Plot]
    notes: list[str]
    taken_at: str
    rate: str
    has_years: bool
    has_km: bool

    @property
    def priced(self) -> bool:
        return any(view.available for view in self.currencies.values())


def build_page(form: SearchForm, reading: Reading, conversion: PriceConversionService, *, wanted: str = "") -> PageView:
    """The page of a search. `wanted` is the currency asked for; without one,
    or when it has no prices, the one most products are published in."""
    products = reading.result.products
    reports = {code: build_report(products, conversion, code) for code in (ARS, USD)}
    currencies = {code: _currency_view(report) for code, report in reports.items()}
    preferred = [wanted, main_currency(products), ARS, USD]
    currency = next((code for code in preferred if code in currencies and currencies[code].available), ARS)
    scales = {code: price_scale(report.summary) for code, report in reports.items() if report.summary}
    cells: dict[int, dict[str, Cell]] = {id(product): {} for product in products}
    for code, report in reports.items():
        for order, entry in enumerate(report.entries):
            at = scales[code].at(entry.amount) if entry.amount is not None else None
            cells[id(entry.product)][code] = Cell(
                amount=money(entry.amount, code) if entry.amount is not None else "",
                at=at,
                position=entry.position,
                label=POSITION_LABELS.get(entry.position, "") if currencies[code].reliable else "",
                out=entry.position in OUT_OF_RANGE,
                order=order,
            )
    rate = conversion.rate()
    return PageView(
        rows=[_row(entry.product, cells[id(entry.product)]) for entry in reports[currency].entries],
        currencies=currencies,
        currency=currency,
        plots={code: plot for code, report in reports.items() if (plot := _plot(report)) is not None},
        notes=_notes(form, reading, has_rate=rate is not None),
        taken_at=reading.taken_at.strftime("%H:%M"),
        rate=money(rate, ARS) if rate else "",
        has_years=any(product.year is not None for product in products),
        has_km=any(product.km is not None for product in products),
    )


def _currency_view(report: PriceReport) -> CurrencyView:
    summary = report.summary
    name = CURRENCY_NAMES[report.currency]
    if summary is None:
        return CurrencyView(code=report.currency, name=name)
    scale = price_scale(summary)
    return CurrencyView(
        code=report.currency,
        name=name,
        available=True,
        reliable=summary.reliable,
        count=summary.count,
        median=money(summary.median, report.currency),
        low=money(summary.q1, report.currency),
        high=money(summary.q3, report.currency),
        minimum=money(summary.minimum, report.currency),
        maximum=money(summary.maximum, report.currency),
        band_at=scale.at(summary.q1),
        band_width=round(scale.at(summary.q3) - scale.at(summary.q1), 2),
        median_at=scale.at(summary.median),
        ticks=[Tick(scale.at(value), short_number(value)) for value in nice_ticks(scale.low, scale.high)],
        marks=[
            Mark(scale.at(entry.amount), entry.position in OUT_OF_RANGE) for entry in report.entries if entry.amount is not None
        ],
    )


def _row(product: Product, cells: dict[str, Cell]) -> Row:
    facts = [product.condition.capitalize(), product.location, product.seller]
    price = product.price
    return Row(
        title=product.title or product.id,
        url=product.url if product.url.startswith("https://") else "",
        facts=[fact for fact in facts if fact],
        year=str(product.year) if product.year is not None else "",
        km=number(product.km) if product.km is not None else "",
        published=money(price.amount, price.currency) if price else "",
        published_in=price.currency if price else "",
        cells=cells,
    )


def _notes(form: SearchForm, reading: Reading, *, has_rate: bool) -> list[str]:
    result = reading.result
    notes = []
    if not result.complete and result.stopped == STOPPED_BLOCKED:
        notes.append(
            f"El sitio cortó la lectura después de {_pages(result.pages)}, así que la lista puede estar incompleta. "
            "Esperá unos minutos antes de volver a leer."
        )
    elif not result.complete:
        notes.append(f"Se leyeron {_pages(result.pages)} de las {form.pages} pedidas: es el tope de una lectura.")
    published = {product.price.currency for product in result.products if product.price}
    if not has_rate and {ARS, USD} <= published:
        notes.append(
            "No se pudo obtener la cotización del dólar. Los precios en pesos y en dólares no se pueden comparar entre sí: "
            "cada moneda muestra solo lo publicado en ella."
        )
    return notes


def _pages(count: int) -> str:
    return "1 página" if count == 1 else f"{count} páginas"


def _plot(report: PriceReport) -> Plot | None:
    found = [
        (entry.product, entry.amount)
        for entry in report.entries
        if entry.amount is not None and entry.product.km is not None and entry.product.year is not None
    ]
    if len(found) < MIN_PLOT_POINTS:
        return None
    kms = [float(product.km or 0) for product, _ in found]
    amounts = [amount for _, amount in found]
    years = [product.year or 0 for product, _ in found]
    x_ticks = nice_ticks(0, max(kms) or 1, cover=True)
    y_ticks = nice_ticks(min(amounts) * 0.98, max(amounts) * 1.02, 5, cover=True)
    x_scale, y_scale = Scale(0, x_ticks[-1]), Scale(y_ticks[0], y_ticks[-1])
    width, height = PLOT_WIDTH - PLOT_LEFT - PLOT_RIGHT, PLOT_HEIGHT - PLOT_TOP - PLOT_BOTTOM

    def x_of(km: float) -> float:
        return round(PLOT_LEFT + x_scale.at(km) * width / 100, 1)

    def y_of(amount: float) -> float:
        return round(PLOT_TOP + height - y_scale.at(amount) * height / 100, 1)

    first, steps = min(years), min(YEAR_STEPS, max(years) - min(years) + 1)
    span = (max(years) - first + 1) / steps
    points = [
        Point(
            x=x_of(float(product.km or 0)),
            y=y_of(amount),
            step=min(steps - 1, int(((product.year or 0) - first) / span)),
            tip=f"{product.title} · {product.year} · {number(product.km or 0)} km · {money(amount, report.currency)}",
        )
        for product, amount in found
    ]
    edges = [first + math.ceil(step * span) for step in range(steps + 1)]
    legend = [str(low) if high - 1 <= low else f"{low}–{high - 1}" for low, high in itertools.pairwise(edges)]
    return Plot(
        points=points,
        x_ticks=[Tick(x_of(value), short_number(value)) for value in x_ticks],
        y_ticks=[Tick(y_of(value), short_number(value)) for value in y_ticks],
        legend=legend,
    )
