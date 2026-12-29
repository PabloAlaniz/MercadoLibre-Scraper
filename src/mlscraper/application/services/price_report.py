"""Service: the prices of a search, in one currency and read against each other."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, Protocol, TypeVar

from mlscraper.application.services.price_conversion import ARS, USD
from mlscraper.application.services.price_stats import PriceSummary, cheapest_first, summarize

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.shared.records import Price


class HasPrice(Protocol):
    """Anything a search returns: a product, a vehicle, a listing."""

    price: Price | None


T = TypeVar("T", bound=HasPrice)


@dataclass(frozen=True)
class ReportEntry(Generic[T]):
    """An item with its price in the currency of the report. `position`
    says where the price falls in the search, or "" when it has no price."""

    item: T
    amount: float | None
    position: str


@dataclass(frozen=True)
class PriceReport(Generic[T]):
    """A search read in one currency: how its prices are spread and its
    items from the cheapest, the ones without a price last."""

    currency: str
    summary: PriceSummary | None
    entries: list[ReportEntry[T]]


def main_currency(items: Sequence[HasPrice]) -> str:
    """The currency most items are published in: pesos or dollars."""
    counts = Counter(item.price.currency for item in items if item.price)
    return USD if counts[USD] > counts[ARS] else ARS


def build_report(items: Sequence[T], conversion: PriceConversionService, currency: str) -> PriceReport[T]:
    """The report of `items` in `currency`. An item whose price cannot be
    expressed in it (no exchange rate, another currency) has no amount."""
    amounts = [_priced(conversion.in_currency(item.price, currency)) for item in items]
    summary = summarize(amount for amount in amounts if amount is not None)
    entries = []
    for index in cheapest_first(amounts):
        amount = amounts[index]
        position = summary.position(amount) if summary is not None and amount is not None else ""
        entries.append(ReportEntry(items[index], amount, position))
    return PriceReport(currency, summary, entries)


def _priced(amount: float | None) -> float | None:
    return amount if amount is not None and amount > 0 else None
