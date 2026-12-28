"""Núcleo de los avisos inmobiliarios de MercadoLibre Argentina.

No usa la red: leer una página recibe bytes y devuelve datos. La
especificación está en docs/especificacion-inmuebles.md y las pruebas
compartidas con la implementación Go, en spec/inmuebles.
"""

from mlscraper.inmuebles import reading
from mlscraper.inmuebles.chain import DetailChain, ListingChain
from mlscraper.inmuebles.locations import locations
from mlscraper.inmuebles.model import (
    MAX_PAGES,
    PAGE_SIZE,
    BlockedError,
    Features,
    InmueblesError,
    InvalidPaceError,
    InvalidQueryError,
    Listing,
    Location,
    NoDataError,
    NotListingError,
    Page,
    Paging,
    Price,
)
from mlscraper.inmuebles.ports import DetailParser, ListingPageParser
from mlscraper.inmuebles.urls import (
    Count,
    PriceRange,
    Query,
    canonical_url,
    detail_url,
    listing_id,
    search_operation,
    search_page_url,
    search_url,
    search_url_with_sort,
)
from mlscraper.shared.pace import DEFAULT_PACE, Pace, pace_profile, pace_profiles
from mlscraper.shared.site import is_site_url, is_verification_url

__all__ = [
    "DEFAULT_PACE",
    "MAX_PAGES",
    "PAGE_SIZE",
    "BlockedError",
    "Count",
    "DetailChain",
    "DetailParser",
    "Features",
    "InmueblesError",
    "InvalidPaceError",
    "InvalidQueryError",
    "Listing",
    "ListingChain",
    "ListingPageParser",
    "Location",
    "NoDataError",
    "NotListingError",
    "Pace",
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
    "pace_profile",
    "pace_profiles",
    "reading",
    "search_operation",
    "search_page_url",
    "search_url",
    "search_url_with_sort",
]
