"""Composition root: the only place that wires use cases to adapters.

It does not know the interfaces (CLI, dashboard): they call it and pass in
what is theirs, such as a progress notifier.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from mlscraper.application.services.paced_fetcher import PacedFetcher
from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.services.price_history import PriceHistoryService
from mlscraper.application.use_cases.get_product_detail import GetProductDetailUseCase
from mlscraper.application.use_cases.get_property_detail import GetPropertyDetailUseCase
from mlscraper.application.use_cases.search_products import SearchProductsUseCase
from mlscraper.application.use_cases.search_properties import SearchPropertiesUseCase
from mlscraper.config import CSV_SEPARATOR, DATA_DIRECTORY, history_path
from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter
from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate
from mlscraper.infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher
from mlscraper.infrastructure.adapters.sqlite_history import SqliteHistory
from mlscraper.infrastructure.logging_setup import setup_logging
from mlscraper.inmuebles import parsers as property_parsers
from mlscraper.inmuebles.urls import SEARCH_BASE_URL
from mlscraper.productos import parsers as product_parsers
from mlscraper.productos.urls import PRODUCT_BASE_URL
from mlscraper.shared.pace import DEFAULT_PACE, Pace, pace_profile

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from mlscraper.application.ports import ProductExporterPort


def _fetcher(pace: Pace | None, notify: Callable[[str], None] | None, warm_up_url: str) -> tuple[PacedFetcher, Pace]:
    """One browsing session that waits what the pace policy says (default:
    the "normal" profile) and retries when the site blocks."""
    pace = pace_profile(DEFAULT_PACE) if pace is None else pace
    return PacedFetcher(RequestsPageFetcher(), pace, notify=notify, warm_up_url=warm_up_url), pace


@dataclass
class PropertyServices:
    """Use cases for real-estate listings."""

    search_properties: SearchPropertiesUseCase
    get_property_detail: GetPropertyDetailUseCase


def create_property_services(
    pace: Pace | None = None,
    notify: Callable[[str], None] | None = None,
    *,
    warm_up: bool = True,
) -> PropertyServices:
    """Wire requests for the network, the `inmuebles` core for URLs and
    parsing, and a pace policy (default: the "normal" profile) that waits
    between requests and retries when the site blocks. `notify` receives a
    line each time it waits because of a block. With `warm_up`, the first
    request of the session visits the site's real-estate home."""
    fetcher, pace = _fetcher(pace, notify, SEARCH_BASE_URL + "/" if warm_up else "")
    reader = property_parsers.default_reader()
    return PropertyServices(
        search_properties=SearchPropertiesUseCase(fetcher=fetcher, reader=reader, page_cap=pace.max_pages),
        get_property_detail=GetPropertyDetailUseCase(fetcher=fetcher, reader=reader),
    )


@dataclass
class ProductServices:
    """Use cases for products and vehicles."""

    search_products: SearchProductsUseCase
    get_product_detail: GetProductDetailUseCase
    price_conversion: PriceConversionService
    exporter: ProductExporterPort


def create_product_services(
    pace: Pace | None = None,
    notify: Callable[[str], None] | None = None,
    *,
    warm_up: bool = True,
) -> ProductServices:
    """Like create_property_services, with the `productos` core, the exchange
    rate and the CSV exporter. With `warm_up`, the first request of the
    session visits the site's home."""
    fetcher, pace = _fetcher(pace, notify, PRODUCT_BASE_URL + "/" if warm_up else "")
    reader = product_parsers.default_reader()
    return ProductServices(
        search_products=SearchProductsUseCase(fetcher=fetcher, reader=reader, page_cap=pace.max_pages),
        get_product_detail=GetProductDetailUseCase(fetcher=fetcher, reader=reader),
        price_conversion=PriceConversionService(exchange_rate_provider=DolarApiExchangeRate()),
        exporter=CsvProductExporter(DATA_DIRECTORY, CSV_SEPARATOR),
    )


def create_price_history(path: Path | None = None) -> PriceHistoryService:
    """The price history, kept in a SQLite file on this machine (default:
    the one `config.history_path()` names)."""
    return PriceHistoryService(store=SqliteHistory(path or history_path()))


__all__ = [
    "ProductServices",
    "PropertyServices",
    "create_price_history",
    "create_product_services",
    "create_property_services",
    "setup_logging",
]
