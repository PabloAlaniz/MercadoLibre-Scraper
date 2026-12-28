"""Service: read a price against the rest of a search."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from mlscraper.inmuebles import Listing

VERY_LOW = "very_low"
LOW = "low"
USUAL = "usual"
HIGH = "high"
VERY_HIGH = "very_high"

# Con menos precios que estos no se dice si uno es alto o bajo.
MIN_SAMPLE = 5
# Cuántas veces el ancho del rango habitual se aleja un precio fuera de rango.
FENCE = 1.5


@dataclass(frozen=True)
class PriceSummary:
    """How the prices of a search are spread, all in one currency. Half of
    them fall between `q1` and `q3`: the usual range. Beyond `low_fence` or
    `high_fence` a price is out of range. `reliable` is False when there are
    too few prices to judge one."""

    count: int
    minimum: float
    maximum: float
    median: float
    q1: float
    q3: float
    low_fence: float
    high_fence: float
    reliable: bool

    def position(self, amount: float) -> str:
        """Where a price falls: very_low, low, usual, high or very_high.
        With too few prices everything is usual."""
        if not self.reliable:
            return USUAL
        if amount < self.low_fence:
            return VERY_LOW
        if amount > self.high_fence:
            return VERY_HIGH
        if amount < self.q1:
            return LOW
        return HIGH if amount > self.q3 else USUAL


def summarize(amounts: Iterable[float]) -> PriceSummary | None:
    """The spread of a set of prices, or None if there is none. Prices of
    zero or less are not prices and are left out."""
    values = sorted(amount for amount in amounts if amount > 0)
    if not values:
        return None
    if len(values) == 1:
        q1 = q3 = values[0]
    else:
        q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    spread = (q3 - q1) * FENCE
    return PriceSummary(
        count=len(values),
        minimum=values[0],
        maximum=values[-1],
        median=statistics.median(values),
        q1=q1,
        q3=q3,
        low_fence=q1 - spread,
        high_fence=q3 + spread,
        reliable=len(values) >= MIN_SAMPLE,
    )


def summarize_by(pairs: Iterable[tuple[str, float]]) -> dict[str, PriceSummary]:
    """The spread of the prices of each group, from (group, price) pairs.
    Pairs without a group are left out. Groups come out with the one that
    has more prices first."""
    groups: dict[str, list[float]] = {}
    for group, amount in pairs:
        if group:
            groups.setdefault(group, []).append(amount)
    summaries = {group: summarize(amounts) for group, amounts in groups.items()}
    found = {group: summary for group, summary in summaries.items() if summary is not None}
    return dict(sorted(found.items(), key=lambda item: (-item[1].count, item[0])))


def price_per_m2(amount: float | None, listing: Listing) -> float | None:
    """The price per square metre of a listing: over its total area or, when
    it does not say, over the covered one."""
    area = listing.features.total_area_m2 or listing.features.covered_area_m2
    if not amount or not area or amount <= 0 or area <= 0:
        return None
    return round(amount / area, 2)


def cheapest_first(amounts: Sequence[float | None]) -> list[int]:
    """The positions of a list of prices, from the cheapest; the ones
    without a price go last, in their order."""
    return sorted(range(len(amounts)), key=lambda i: (amounts[i] is None, amounts[i] or 0.0))
