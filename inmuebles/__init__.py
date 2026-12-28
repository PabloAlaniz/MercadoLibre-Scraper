"""Núcleo de los avisos inmobiliarios de MercadoLibre Argentina.

No usa la red: leer una página recibe bytes y devuelve datos. La
especificación está en docs/especificacion-inmuebles.md y las pruebas
compartidas con la implementación Go, en spec/inmuebles.
"""
from inmuebles import reading
from inmuebles.chain import DetailChain, ListingChain
from inmuebles.model import (
    MAX_PAGES,
    PAGE_SIZE,
    BlockedError,
    Features,
    InmueblesError,
    InvalidQueryError,
    Listing,
    Location,
    NoDataError,
    NotListingError,
    Page,
    Paging,
    Price,
)
from inmuebles.ports import DetailParser, ListingPageParser
from inmuebles.urls import (
    Count,
    PriceRange,
    Query,
    canonical_url,
    detail_url,
    is_site_url,
    is_verification_url,
    listing_id,
    locations,
    search_operation,
    search_page_url,
    search_url,
    search_url_with_sort,
)

__all__ = [
    "MAX_PAGES",
    "PAGE_SIZE",
    "BlockedError",
    "Count",
    "DetailChain",
    "DetailParser",
    "Features",
    "InmueblesError",
    "InvalidQueryError",
    "Listing",
    "ListingChain",
    "ListingPageParser",
    "Location",
    "NoDataError",
    "NotListingError",
    "Page",
    "Paging",
    "Price",
    "PriceRange",
    "Query",
    "canonical_url",
    "detail_url",
    "is_site_url",
    "is_verification_url",
    "listing_id",
    "locations",
    "reading",
    "search_operation",
    "search_page_url",
    "search_url",
    "search_url_with_sort",
]
