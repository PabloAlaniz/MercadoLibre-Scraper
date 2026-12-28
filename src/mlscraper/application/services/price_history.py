"""Service: keep what each run of a search found and compare runs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Protocol

from mlscraper.shared.history import (
    CHANGE_DOWN,
    CHANGE_GONE,
    CHANGE_NEW,
    CHANGE_OTHER,
    CHANGE_SAME,
    CHANGE_UP,
    Comparison,
    Observation,
    PriceChange,
    PricePoint,
    Run,
    SavedSearch,
    SearchSummary,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from mlscraper.application.ports import HistoryPort
    from mlscraper.shared.records import Price


class Priced(Protocol):
    """What a search returns, of any kind: a listing, a product, a vehicle."""

    id: str
    title: str
    url: str
    price: Price | None

    def to_dict(self) -> dict[str, Any]: ...


def _now() -> datetime:
    return datetime.now(UTC)


def observation_of(item: Priced) -> Observation:
    return Observation(item_id=item.id, title=item.title, url=item.url, price=item.price, data=item.to_dict())


def change_kind(current: Price | None, previous: Price | None) -> str:
    """How a price moved between two runs. Prices in different currencies,
    or a price that appeared or disappeared, cannot be compared."""
    if current is None and previous is None:
        return CHANGE_SAME
    if current is None or previous is None or current.currency != previous.currency:
        return CHANGE_OTHER
    if current.amount == previous.amount:
        return CHANGE_SAME
    return CHANGE_UP if current.amount > previous.amount else CHANGE_DOWN


def compare(current: Sequence[Observation], previous: Sequence[Observation]) -> list[PriceChange]:
    """What changed between two runs: first what the current run saw, in its
    order, then what only the previous one saw."""
    before = {observation.item_id: observation for observation in previous}
    changes = []
    for observation in current:
        earlier = before.pop(observation.item_id, None)
        kind = CHANGE_NEW if earlier is None else change_kind(observation.price, earlier.price)
        changes.append(PriceChange(kind=kind, current=observation, previous=earlier))
    changes.extend(PriceChange(kind=CHANGE_GONE, current=None, previous=gone) for gone in before.values())
    return changes


class PriceHistoryService:
    """Knows nothing about where the history is kept: the store is a port.
    `clock` is injected so tests choose the time of each run."""

    def __init__(self, store: HistoryPort, clock: Callable[[], datetime] = _now) -> None:
        self.store = store
        self._clock = clock

    def record(self, search: SavedSearch, items: Sequence[Priced], *, complete: bool) -> Run | None:
        """Store a run of `search` that found `items`. A run that was cut
        short before reading anything says nothing and is not stored."""
        if not items and not complete:
            return None
        return self.store.save_run(search, [observation_of(item) for item in items], self._clock(), complete=complete)

    def searches(self) -> list[SearchSummary]:
        return self.store.searches()

    def runs(self, search_key: str) -> list[Run]:
        return self.store.runs(search_key)

    def observations(self, run_id: int) -> list[Observation]:
        return self.store.observations(run_id)

    def price_points(self, item_id: str) -> list[PricePoint]:
        return self.store.price_points(item_id)

    def latest_changes(self, search_key: str) -> Comparison | None:
        """The last run of a search against the one before, or None if the
        search never ran. With a single run, everything is new."""
        runs = self.store.runs(search_key, limit=2)
        if not runs:
            return None
        current = runs[0]
        previous = runs[1] if len(runs) > 1 else None
        earlier = self.store.observations(previous.id) if previous else []
        return Comparison(
            current=current,
            previous=previous,
            changes=compare(self.store.observations(current.id), earlier),
            reliable=current.complete and (previous is None or previous.complete),
        )
