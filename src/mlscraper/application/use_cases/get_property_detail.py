"""Use case: read the detail page of a real-estate listing."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mlscraper.inmuebles import NotListingError, detail_url, listing_id

if TYPE_CHECKING:
    from mlscraper.domain.ports import PageFetcherPort
    from mlscraper.inmuebles import Listing
    from mlscraper.inmuebles.parsers import Reader


class GetPropertyDetailUseCase:
    """Accepts a listing id ("MLA123456") or the URL of its page."""

    def __init__(self, fetcher: PageFetcherPort, reader: Reader) -> None:
        self.fetcher = fetcher
        self.reader = reader

    def execute(self, id_or_url: str) -> Listing:
        url = (id_or_url or "").strip()
        if listing_id(url) is None:
            if "/" in url:
                raise NotListingError(f"{id_or_url!r} no es la ficha de un aviso")
            url = detail_url(url)
        return self.reader.parse_detail(self.fetcher.fetch(url), url)
