"""Service: the prices of a search, in one currency and read against each other."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from mlscraper.application.services.price_conversion import ARS, USD
from mlscraper.application.services.price_stats import PriceSummary, cheapest_first, summarize

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.productos import Product


@dataclass(frozen=True)
class ReportEntry:
    """A product with its price in the currency of the report. `position`
    says where the price falls in the search, or "" when it has no price."""

    product: Product
    amount: float | None
    position: str


@dataclass(frozen=True)
class PriceReport:
    """A search read in one currency: how its prices are spread and its
    products from the cheapest, the ones without a price last."""

    currency: str
    summary: PriceSummary | None
    entries: list[ReportEntry]


def main_currency(products: Sequence[Product]) -> str:
    """The currency most products are published in: pesos or dollars."""
    counts = Counter(product.price.currency for product in products if product.price)
    return USD if counts[USD] > counts[ARS] else ARS


def build_report(products: Sequence[Product], conversion: PriceConversionService, currency: str) -> PriceReport:
    """The report of `products` in `currency`. A product whose price cannot
    be expressed in it (no exchange rate, another currency) has no amount."""
    amounts = [_priced(conversion.in_currency(product.price, currency)) for product in products]
    summary = summarize(amount for amount in amounts if amount is not None)
    entries = []
    for index in cheapest_first(amounts):
        amount = amounts[index]
        position = summary.position(amount) if summary is not None and amount is not None else ""
        entries.append(ReportEntry(products[index], amount, position))
    return PriceReport(currency, summary, entries)


def _priced(amount: float | None) -> float | None:
    return amount if amount is not None and amount > 0 else None
