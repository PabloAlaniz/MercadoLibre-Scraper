"""Use case: read the detail page of a product or a vehicle."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mlscraper.productos import InvalidQueryError, item_url
from mlscraper.productos.urls import canonical_url

if TYPE_CHECKING:
    from mlscraper.domain.ports import PageFetcherPort
    from mlscraper.productos import Product
    from mlscraper.productos.parsers import Reader


class GetProductDetailUseCase:
    """Accepts the URL of the page or an item id ("MLA123456")."""

    def __init__(self, fetcher: PageFetcherPort, reader: Reader) -> None:
        self.fetcher = fetcher
        self.reader = reader

    def execute(self, id_or_url: str) -> Product:
        text = (id_or_url or "").strip()
        url = canonical_url(text) if "/" in text else item_url(text)
        if not url:
            raise InvalidQueryError(f"{id_or_url!r} no es una página del sitio")
        return self.reader.parse_detail(self.fetcher.fetch(url), url)
