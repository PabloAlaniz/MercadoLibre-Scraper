"""Use case: search real-estate listings on MercadoLibre."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from inmuebles import Query, search_url

if TYPE_CHECKING:
    from domain.ports import PageFetcherPort
    from inmuebles import Listing
    from inmuebles.parsers import Reader


class SearchPropertiesUseCase:
    """Walks the result pages of a search. Knows nothing about HTTP or HTML:
    the fetcher downloads, the reader parses, and `pause` waits between pages."""

    def __init__(self, fetcher: PageFetcherPort, reader: Reader, pause: Callable[[], None] | None = None):
        self.fetcher = fetcher
        self.reader = reader
        self.pause = pause or (lambda: None)

    def execute(self, query: Query, max_pages: int = 1) -> list[Listing]:
        if max_pages < 1:
            raise ValueError("max_pages empieza en 1")
        listings: list[Listing] = []
        seen: set[str] = set()
        page_number = 1
        while page_number <= max_pages:
            url = search_url(query, page_number)
            page = self.reader.parse_listing_page(self.fetcher.fetch(url), url)
            for listing in page.listings:
                if listing.id not in seen:
                    seen.add(listing.id)
                    listings.append(listing)
            if not page.listings or page_number >= page.paging.pages:
                break
            page_number += 1
            if page_number <= max_pages:
                self.pause()
        return listings
