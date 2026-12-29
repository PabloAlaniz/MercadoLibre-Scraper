"""Service: walk the result pages of a search, whatever is being searched."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from mlscraper.application.ports import PageFetchError
from mlscraper.shared.errors import BlockedError, NoDataError

if TYPE_CHECKING:
    from collections.abc import Callable

    from mlscraper.application.ports import PageFetcherPort

logger = logging.getLogger(__name__)


class Identified(Protocol):
    """Something a search returns: it is told apart by its id."""

    id: str


STOPPED_BLOCKED = "blocked"
STOPPED_PAGE_CAP = "page_cap"
STOPPED_ERROR = "error"


@dataclass
class Walk[T: Identified]:
    """What a walk read. `complete` is False when it stopped before the pages
    that were asked for: `stopped` says why ("blocked": the site blocked and
    the retries ran out; "page_cap": the per-run page cap; "error": a page
    after the first could not be downloaded or read)."""

    items: list[T] = field(default_factory=list)
    pages: int = 0
    complete: bool = True
    stopped: str = ""


def _keep_new[T: Identified](kept: list[T], seen: set[str], items: list[T]) -> None:
    for item in items:
        if item.id not in seen:
            seen.add(item.id)
            kept.append(item)


def _try_page[T: Identified](
    fetcher: PageFetcherPort, read: Callable[[bytes, str], tuple[list[T], int]], url: str, *, first: bool
) -> tuple[list[T], int] | str:
    """What a page holds, or why the walk has to stop there. A failure of
    the first page is raised: there is nothing read to return."""
    try:
        return read(fetcher.fetch(url), url)
    except BlockedError:
        return STOPPED_BLOCKED
    except (PageFetchError, NoDataError) as error:
        if first:
            raise
        logger.warning("una página no se pudo leer (%s): %s", url, error)
        return STOPPED_ERROR


def walk_pages[T: Identified](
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
    site blocks, or a page after the first fails, what was already read is
    returned; a failure of the first page is raised."""
    if max_pages < 1:
        raise ValueError("max_pages empieza en 1")
    limit = min(max_pages, page_cap) if page_cap else max_pages
    walk: Walk[T] = Walk()
    seen: set[str] = set()
    for page_number in range(1, limit + 1):
        url = url_for(page_number)
        got = _try_page(fetcher, read, url, first=not walk.pages)
        if isinstance(got, str):
            walk.complete, walk.stopped = False, got
            return walk
        items, total_pages = got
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
