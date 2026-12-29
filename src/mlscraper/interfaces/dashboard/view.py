"""What the page shows: a search turned into text, positions and marks.

Nothing here computes a price: the report service does. This module formats
numbers, places them on a shared axis and words the notes.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from mlscraper.application.services.page_walker import STOPPED_BLOCKED, STOPPED_ERROR
from mlscraper.application.services.price_conversion import ARS, USD
from mlscraper.application.services.price_history import Priced
from mlscraper.application.services.price_report import PriceReport, build_report, main_currency
from mlscraper.application.services.price_stats import HIGH, LOW, USUAL, VERY_HIGH, VERY_LOW
from mlscraper.shared.history import CHANGE_DOWN, CHANGE_GONE, CHANGE_NEW, CHANGE_OTHER, CHANGE_UP

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.application.services.price_stats import PriceSummary
    from mlscraper.interfaces.dashboard.search import Reading, SearchForm
    from mlscraper.shared.history import Comparison, PriceChange
    from mlscraper.shared.records import Price


CURRENCY_NAMES = {ARS: "Pesos", USD: "Dólares"}
CURRENCY_SYMBOLS = {ARS: "$", USD: "US$"}
POSITION_LABELS = {VERY_LOW: "Muy bajo", LOW: "Bajo", USUAL: "Habitual", HIGH: "Alto", VERY_HIGH: "Muy alto"}
OUT_OF_RANGE = (VERY_LOW, VERY_HIGH)
MILLION = 1_000_000
PLOT_WIDTH, PLOT_HEIGHT = 760, 460
PLOT_LEFT, PLOT_RIGHT, PLOT_TOP, PLOT_BOTTOM = 84, 20, 48, 58
# Cómo se cuenta cada cambio contra la lectura anterior: una, varias.
CHANGE_WORDS = {
    CHANGE_NEW: ("nueva", "nuevas"),
    CHANGE_DOWN: ("bajó", "bajaron"),
    CHANGE_UP: ("subió", "subieron"),
    CHANGE_OTHER: ("cambió cómo publica el precio", "cambiaron cómo publican el precio"),
    CHANGE_GONE: ("ya no aparece", "ya no aparecen"),
}
CHANGE_TAGS = {CHANGE_NEW: "Nueva", CHANGE_DOWN: "Bajó", CHANGE_UP: "Subió", CHANGE_OTHER: "Cambió"}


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
    """The prices of the search in one currency. `aside` is one more
    sentence about them, for what a kind of item adds."""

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
    aside: str = ""

    @property
    def has_out(self) -> bool:
        return any(mark.out for mark in self.marks)


@dataclass(frozen=True)
class Cell:
    """The price of a row in one currency. `under` goes below the amount."""

    amount: str = ""
    at: float | None = None
    position: str = ""
    label: str = ""
    out: bool = False
    order: int = 0
    under: str = ""


@dataclass(frozen=True)
class Described:
    """An item in words. `values` go one under each column of its kind."""

    title: str
    url: str
    facts: list[str]
    values: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Row:
    """`change` says what happened to the item since the previous run."""

    title: str
    url: str
    facts: list[str]
    values: list[str]
    published: str
    published_in: str
    cells: dict[str, Cell]
    change: str = ""


@dataclass(frozen=True)
class Look[T: Priced]:
    """How a kind of item is shown: its own columns, each item in words,
    what goes under its price (item, amount, currency) and one more
    sentence about the prices of a report."""

    columns: tuple[str, ...]
    describe: Callable[[T], Described]
    under_price: Callable[[T, float, str], str] = lambda _item, _amount, _currency: ""
    aside: Callable[[PriceReport[T]], str] = lambda _report: ""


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
class Area:
    """The price per square metre of a neighbourhood, on the axis the
    others share: its range, its usual range and its median."""

    name: str
    count: int
    median: str
    spread: str
    low_at: float
    high_at: float
    band_at: float
    band_width: float
    median_at: float
    reliable: bool


@dataclass(frozen=True)
class Gone:
    title: str
    url: str
    price: str


@dataclass(frozen=True)
class ChangesView:
    """What changed since the previous run. `since` is "" when this is the
    first one. `unsure` is True when either run was cut short."""

    since: str
    counts: list[str]
    same: int
    gone: list[Gone]
    unsure: bool


@dataclass(frozen=True)
class PageView:
    """Everything the page needs to show a search."""

    rows: list[Row]
    columns: list[str]
    currencies: dict[str, CurrencyView]
    currency: str
    notes: list[str]
    taken_at: str
    rate: str
    changes: ChangesView | None = None
    plots: dict[str, Plot] = field(default_factory=dict)
    areas: dict[str, list[Area]] = field(default_factory=dict)

    @property
    def priced(self) -> bool:
        return any(view.available for view in self.currencies.values())


def price_text(price: Price | None) -> str:
    return money(price.amount, price.currency) if price else ""


def safe_url(url: str) -> str:
    return url if url.startswith("https://") else ""


def currency_reports[T: Priced](items: Sequence[T], conversion: PriceConversionService) -> dict[str, PriceReport[T]]:
    """The report of a search in each currency the page can show."""
    return {code: build_report(items, conversion, code) for code in (ARS, USD)}


def build_page[T: Priced](
    form: SearchForm,
    reading: Reading[T],
    reports: dict[str, PriceReport[T]],
    *,
    look: Look[T],
    rate: float | None,
    wanted: str = "",
) -> PageView:
    """The page of a search. `wanted` is the currency asked for; without one,
    or when it has no prices, the one most items are published in."""
    currencies = {code: _currency_view(report, look.aside(report)) for code, report in reports.items()}
    preferred = [wanted, main_currency(reading.items), ARS, USD]
    currency = next((code for code in preferred if code in currencies and currencies[code].available), ARS)
    cells = _cells(reports, currencies, look)
    tags = _change_tags(reading.changes)
    described = {item.id: look.describe(item) for item in reading.items}
    kept = [n for n, _ in enumerate(look.columns) if any(words.values[n] for words in described.values())]
    rows = []
    for entry in reports[currency].entries:
        item, words = entry.item, described[entry.item.id]
        rows.append(
            Row(
                title=words.title,
                url=words.url,
                facts=words.facts,
                values=[words.values[n] for n in kept],
                published=price_text(item.price),
                published_in=item.price.currency if item.price else "",
                cells=cells[item.id],
                change=tags.get(item.id, ""),
            )
        )
    return PageView(
        rows=rows,
        columns=[look.columns[n] for n in kept],
        currencies=currencies,
        currency=currency,
        notes=_notes(form, reading, has_rate=rate is not None),
        taken_at=reading.taken_at.strftime("%H:%M"),
        rate=money(rate, ARS) if rate else "",
        changes=_changes(reading.changes),
    )


def _cells[T: Priced](
    reports: dict[str, PriceReport[T]], currencies: dict[str, CurrencyView], look: Look[T]
) -> dict[str, dict[str, Cell]]:
    """The price of every item in every currency, by item id."""
    cells: dict[str, dict[str, Cell]] = {}
    for code, report in reports.items():
        scale = price_scale(report.summary) if report.summary else None
        for order, entry in enumerate(report.entries):
            amount = entry.amount
            cells.setdefault(entry.item.id, {})[code] = Cell(
                amount=money(amount, code) if amount is not None else "",
                at=scale.at(amount) if scale and amount is not None else None,
                position=entry.position,
                label=POSITION_LABELS.get(entry.position, "") if currencies[code].reliable else "",
                out=entry.position in OUT_OF_RANGE,
                order=order,
                under=look.under_price(entry.item, amount, code) if amount is not None else "",
            )
    return cells


def _currency_view[T: Priced](report: PriceReport[T], aside: str) -> CurrencyView:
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
        aside=aside,
    )


def _notes[T: Priced](form: SearchForm, reading: Reading[T], *, has_rate: bool) -> list[str]:
    notes = []
    if not reading.complete and reading.stopped == STOPPED_BLOCKED:
        notes.append(
            f"El sitio cortó la lectura después de {_pages(reading.pages)}, así que la lista puede estar incompleta. "
            "Esperá unos minutos antes de volver a leer."
        )
    elif not reading.complete and reading.stopped == STOPPED_ERROR:
        notes.append(
            f"Una página no se pudo leer: la lista tiene lo de {_pages(reading.pages)} y puede estar incompleta. "
            "Probá volver a leer."
        )
    elif not reading.complete:
        notes.append(f"Se leyeron {_pages(reading.pages)} de las {form.pages} pedidas: es el tope de una lectura.")
    published = {item.price.currency for item in reading.items if item.price}
    if not has_rate and {ARS, USD} <= published:
        notes.append(
            "No se pudo obtener la cotización del dólar. Los precios en pesos y en dólares no se pueden comparar entre sí: "
            "cada moneda muestra solo lo publicado en ella."
        )
    if reading.unsaved:
        notes.append(f"Esta lectura no quedó en el historial: {reading.unsaved}.")
    return notes


def _pages(count: int) -> str:
    return "1 página" if count == 1 else f"{count} páginas"


def _change_tag(change: PriceChange) -> str:
    tag = CHANGE_TAGS.get(change.kind, "")
    before = price_text(change.previous.price) if change.previous else ""
    return f"{tag}: antes {before}" if tag and before else tag


def _change_tags(comparison: Comparison | None) -> dict[str, str]:
    """What to say next to each item that changed, by item id. On a first
    run everything is new, so nothing is."""
    if comparison is None or comparison.previous is None:
        return {}
    return {change.item_id: tag for change in comparison.changes if change.current and (tag := _change_tag(change))}


def _changes(comparison: Comparison | None) -> ChangesView | None:
    if comparison is None:
        return None
    if comparison.previous is None:
        return ChangesView(since="", counts=[], same=0, gone=[], unsure=False)
    found = Counter(change.kind for change in comparison.changes)
    counts = [f"{found[kind]} {words[found[kind] > 1]}" for kind, words in CHANGE_WORDS.items() if found[kind]]
    gone = [
        Gone(title=seen.title or seen.item_id, url=safe_url(seen.url), price=price_text(seen.price))
        for change in comparison.changes
        if change.kind == CHANGE_GONE and (seen := change.previous) is not None
    ]
    return ChangesView(
        since=comparison.previous.taken_at.astimezone().strftime("%d/%m a las %H:%M"),
        counts=counts,
        same=len(comparison.changes) - sum(found[kind] for kind in CHANGE_WORDS),
        gone=gone,
        unsure=not comparison.reliable,
    )
