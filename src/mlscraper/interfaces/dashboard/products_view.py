"""The page of a search of products or vehicles."""

from __future__ import annotations

import itertools
import math
from dataclasses import replace
from typing import TYPE_CHECKING

from mlscraper.interfaces.dashboard.view import (
    PLOT_BOTTOM,
    PLOT_HEIGHT,
    PLOT_LEFT,
    PLOT_RIGHT,
    PLOT_TOP,
    PLOT_WIDTH,
    Described,
    Look,
    PageView,
    Plot,
    Point,
    Scale,
    Tick,
    build_page,
    currency_reports,
    money,
    nice_ticks,
    number,
    safe_url,
    short_number,
)

if TYPE_CHECKING:
    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.application.services.price_report import PriceReport
    from mlscraper.interfaces.dashboard.search import Reading, SearchForm
    from mlscraper.productos import Product

MIN_PLOT_POINTS = 3
YEAR_STEPS = 4


def _describe(product: Product) -> Described:
    facts = [product.condition.capitalize(), product.location, product.seller]
    return Described(
        title=product.title or product.id,
        url=safe_url(product.url),
        facts=[fact for fact in facts if fact],
        values=[
            str(product.year) if product.year is not None else "",
            number(product.km) if product.km is not None else "",
        ],
    )


LOOK = Look(columns=("Año", "Km"), describe=_describe)


def product_page(
    form: SearchForm, reading: Reading[Product], conversion: PriceConversionService, *, wanted: str = ""
) -> PageView:
    """The page of products or vehicles; with enough vehicles, their price
    against their kilometres."""
    reports = currency_reports(reading.items, conversion)
    page = build_page(form, reading, reports, look=LOOK, rate=conversion.rate(), wanted=wanted)
    return replace(page, plots={code: plot for code, report in reports.items() if (plot := _plot(report)) is not None})


def _plot(report: PriceReport[Product]) -> Plot | None:
    found = [
        (entry.item, entry.amount)
        for entry in report.entries
        if entry.amount is not None and entry.item.km is not None and entry.item.year is not None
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
