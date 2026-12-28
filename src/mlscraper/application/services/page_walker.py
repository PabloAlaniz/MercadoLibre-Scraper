"""Service: walk the result pages of a search, whatever is being searched."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Generic, Protocol, TypeVar

from mlscraper.shared.errors import BlockedError

if TYPE_CHECKING:
    from collections.abc import Callable

    from mlscraper.application.ports import PageFetcherPort


class Identified(Protocol):
    """Something a search returns: it is told apart by its id."""

    id: str


T = TypeVar("T", bound=Identified)

STOPPED_BLOCKED = "blocked"
STOPPED_PAGE_CAP = "page_cap"


@dataclass
class Walk(Generic[T]):
    """What a walk read. `complete` is False when it stopped before the pages
    that were asked for: `stopped` says why ("blocked": the site blocked and
    the retries ran out; "page_cap": the per-run page cap)."""

    items: list[T] = field(default_factory=list)
    pages: int = 0
    complete: bool = True
    stopped: str = ""


def _keep_new(kept: list[T], seen: set[str], items: list[T]) -> None:
    for item in items:
        if item.id not in seen:
            seen.add(item.id)
            kept.append(item)


def walk_pages(
    fetcher: PageFetcherPort,
    url_for: Callable[[int], str],
    read: Callable[[bytes, str], tuple[list[T], int]],
    *,
    max_pages: int = 1,
    page_cap: int = 0,
    max_items: int = 0,
) -> Walk[T]:
    """Read pages 1..max_pages. `url_for(n)` gives the URL of page n and
    `read(body, url)` its items and how many pages the search has. Items are
    told apart by their `id`. `page_cap` limits the pages of one run whatever
    the caller asks for and `max_items` the items kept (0: no limit). If the
    site blocks, what was already read is returned."""
    if max_pages < 1:
        raise ValueError("max_pages empieza en 1")
    limit = min(max_pages, page_cap) if page_cap else max_pages
    walk: Walk[T] = Walk()
    seen: set[str] = set()
    for page_number in range(1, limit + 1):
        url = url_for(page_number)
        try:
            body = fetcher.fetch(url)
        except BlockedError:
            walk.complete, walk.stopped = False, STOPPED_BLOCKED
            return walk
        items, total_pages = read(body, url)
        walk.pages = page_number
        _keep_new(walk.items, seen, items)
        if max_items and len(walk.items) >= max_items:
            del walk.items[max_items:]
            return walk
        if not items or page_number >= total_pages:
            return walk
    if limit < max_pages:
        walk.complete, walk.stopped = False, STOPPED_PAGE_CAP
    return walk
