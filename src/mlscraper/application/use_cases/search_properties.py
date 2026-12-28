"""Use case: search real-estate listings on MercadoLibre."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from mlscraper.application.services.page_walker import STOPPED_BLOCKED, STOPPED_PAGE_CAP, walk_pages
from mlscraper.inmuebles import Query, search_url

if TYPE_CHECKING:
    from mlscraper.domain.ports import PageFetcherPort
    from mlscraper.inmuebles import Listing
    from mlscraper.inmuebles.parsers import Reader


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

    def __init__(self, fetcher: PageFetcherPort, reader: Reader, page_cap: int = 0) -> None:
        if page_cap < 0:
            raise ValueError("page_cap no puede ser negativo")
        self.fetcher = fetcher
        self.reader = reader
        self.page_cap = page_cap

    def execute(self, query: Query, max_pages: int = 1) -> SearchResult:
        def read(body: bytes, url: str) -> tuple[list[Listing], int]:
            page = self.reader.parse_listing_page(body, url)
            return page.listings, page.paging.pages

        walk = walk_pages(self.fetcher, lambda n: search_url(query, n), read, max_pages=max_pages, page_cap=self.page_cap)
        return SearchResult(listings=walk.items, pages=walk.pages, complete=walk.complete, stopped=walk.stopped)


__all__ = ["STOPPED_BLOCKED", "STOPPED_PAGE_CAP", "SearchPropertiesUseCase", "SearchResult"]
