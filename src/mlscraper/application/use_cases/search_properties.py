"""Use case: search real-estate listings on MercadoLibre."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from mlscraper.inmuebles import BlockedError, Query, search_url

if TYPE_CHECKING:
    from mlscraper.domain.ports import PageFetcherPort
    from mlscraper.inmuebles import Listing
    from mlscraper.inmuebles.parsers import Reader

STOPPED_BLOCKED = "blocked"
STOPPED_PAGE_CAP = "page_cap"


@dataclass
class SearchResult:
    """What a search read. `complete` is False when it stopped before the
    pages that were asked for: `stopped` says why ("blocked": the site
    blocked and the retries ran out; "page_cap": the per-run page cap)."""

    listings: list[Listing] = field(default_factory=list)
    pages: int = 0
    complete: bool = True
    stopped: str = ""


class SearchPropertiesUseCase:
    """Walks the result pages of a search. Knows nothing about HTTP, HTML or
    waiting: the fetcher downloads (and paces itself), the reader parses.

    `page_cap` limits the pages of one run whatever the caller asks for
    (0: no cap). If the site blocks, the listings already read are returned."""

    def __init__(self, fetcher: PageFetcherPort, reader: Reader, page_cap: int = 0):
        if page_cap < 0:
            raise ValueError("page_cap no puede ser negativo")
        self.fetcher = fetcher
        self.reader = reader
        self.page_cap = page_cap

    def execute(self, query: Query, max_pages: int = 1) -> SearchResult:
        if max_pages < 1:
            raise ValueError("max_pages empieza en 1")
        limit = min(max_pages, self.page_cap) if self.page_cap else max_pages
        result = SearchResult()
        seen: set[str] = set()
        page_number = 1
        while True:
            url = search_url(query, page_number)
            try:
                body = self.fetcher.fetch(url)
            except BlockedError:
                result.complete, result.stopped = False, STOPPED_BLOCKED
                return result
            page = self.reader.parse_listing_page(body, url)
            result.pages = page_number
            for listing in page.listings:
                if listing.id not in seen:
                    seen.add(listing.id)
                    result.listings.append(listing)
            if not page.listings or page_number >= page.paging.pages:
                return result
            if page_number >= limit:
                if limit < max_pages:
                    result.complete, result.stopped = False, STOPPED_PAGE_CAP
                return result
            page_number += 1
