"""The page of a search of real-estate listings."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from mlscraper.application.services.price_stats import price_per_m2, summarize, summarize_by
from mlscraper.interfaces.dashboard.view import (
    Area,
    Described,
    Look,
    PageView,
    build_page,
    currency_reports,
    money,
    number,
    price_scale,
    price_text,
    safe_url,
)

if TYPE_CHECKING:
    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.application.services.price_report import PriceReport
    from mlscraper.inmuebles import Listing
    from mlscraper.interfaces.dashboard.search import Reading, SearchForm

# Con menos barrios que estos no hay qué comparar.
MIN_AREAS = 2


def area_name(listing: Listing) -> str:
    """Where a listing is, for comparing with its neighbours."""
    return listing.location.neighborhood or listing.location.city


def _count(value: float | None) -> str:
    return number(value) if value is not None else ""


def _describe(listing: Listing) -> Described:
    place = listing.location
    where = ", ".join(part for part in (place.neighborhood, place.city) if part) or place.text
    expenses = f"Expensas {price_text(listing.expenses)}" if listing.expenses else ""
    features = listing.features
    return Described(
        title=listing.title or listing.id,
        url=safe_url(listing.url),
        facts=[fact for fact in (place.address, where, expenses, listing.seller) if fact],
        values=[
            _count(features.total_area_m2 or features.covered_area_m2),
            _count(features.rooms),
            _count(features.bedrooms),
        ],
    )


def _per_m2(listing: Listing, amount: float, currency: str) -> str:
    value = price_per_m2(amount, listing)
    return f"{money(value, currency)} por m²" if value else ""


def _per_m2_of(report: PriceReport[Listing]) -> list[tuple[str, float]]:
    """(neighbourhood, price per square metre) of every listing of a report
    that tells both its price and its area."""
    found = ((area_name(entry.item), price_per_m2(entry.amount, entry.item)) for entry in report.entries)
    return [(name, value) for name, value in found if value]


def _aside(report: PriceReport[Listing]) -> str:
    summary = summarize(value for _, value in _per_m2_of(report))
    if summary is None or not summary.reliable:
        return ""
    return f"El metro cuadrado ronda {money(summary.median, report.currency)}."


LOOK = Look(columns=("m²", "Amb.", "Dorm."), describe=_describe, under_price=_per_m2, aside=_aside)


def property_page(
    form: SearchForm, reading: Reading[Listing], conversion: PriceConversionService, *, wanted: str = ""
) -> PageView:
    """The page of real-estate listings; when they are spread over several
    neighbourhoods, the price per square metre of each."""
    reports = currency_reports(reading.items, conversion)
    page = build_page(form, reading, reports, look=LOOK, rate=conversion.rate(), wanted=wanted)
    return replace(page, areas={code: areas for code, report in reports.items() if (areas := _areas(report))})


def _areas(report: PriceReport[Listing]) -> list[Area]:
    """The neighbourhoods of a report from the cheapest square metre, all on
    one axis: the one of every listing of the search."""
    pairs = _per_m2_of(report)
    overall = summarize(value for _, value in pairs)
    groups = summarize_by(pairs)
    if overall is None or len(groups) < MIN_AREAS:
        return []
    scale = price_scale(overall)
    areas = []
    for name, summary in sorted(groups.items(), key=lambda group: group[1].median):
        low, high = money(summary.minimum, report.currency), money(summary.maximum, report.currency)
        areas.append(
            Area(
                name=name,
                count=summary.count,
                median=money(summary.median, report.currency),
                spread=f"{low} a {high}" if summary.count > 1 else "",
                low_at=scale.at(summary.minimum),
                high_at=scale.at(summary.maximum),
                band_at=scale.at(summary.q1),
                band_width=round(scale.at(summary.q3) - scale.at(summary.q1), 2),
                median_at=scale.at(summary.median),
                reliable=summary.reliable,
            )
        )
    return areas
