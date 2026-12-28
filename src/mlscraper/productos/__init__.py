"""Núcleo de productos y vehículos de MercadoLibre. Sin red.

    from mlscraper.productos import Query, search_url
    from mlscraper.productos.parsers import default_listing_reader

    url = search_url(Query("notebook gamer"), page=2)
    page = default_listing_reader().parse_listing_page(body, url)
"""
from mlscraper.productos.model import (
    CONDITION_NEW,
    CONDITION_USED,
    MAX_PAGES,
    PAGE_SIZE,
    VERTICAL_PRODUCTS,
    VERTICAL_VEHICLES,
    Page,
    Paging,
    Price,
    Product,
)
from mlscraper.productos.urls import (
    SORT_PRICE_ASC,
    SORT_PRICE_DESC,
    SORT_RELEVANCE,
    Query,
    item_url,
    search_url,
)
from mlscraper.shared.errors import BlockedError, InvalidQueryError, NoDataError, ScraperError

__all__ = [
    "CONDITION_NEW",
    "CONDITION_USED",
    "MAX_PAGES",
    "PAGE_SIZE",
    "SORT_PRICE_ASC",
    "SORT_PRICE_DESC",
    "SORT_RELEVANCE",
    "VERTICAL_PRODUCTS",
    "VERTICAL_VEHICLES",
    "BlockedError",
    "InvalidQueryError",
    "NoDataError",
    "Page",
    "Paging",
    "Price",
    "Product",
    "Query",
    "ScraperError",
    "item_url",
    "search_url",
]
