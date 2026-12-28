"""Composition root: the only place that wires use cases to adapters.

It does not know the interfaces (CLI, dashboard): they call it and pass in
what is theirs, such as a progress notifier.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from mlscraper.application.services.paced_fetcher import PacedFetcher
from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.use_cases.get_product_details import GetProductDetailsUseCase
from mlscraper.application.use_cases.get_property_detail import GetPropertyDetailUseCase
from mlscraper.application.use_cases.search_products import SearchProductsUseCase
from mlscraper.application.use_cases.search_properties import SearchPropertiesUseCase
from mlscraper.config import CSV_SEPARATOR, DATA_DIRECTORY, SCRAPER_CONFIG
from mlscraper.domain.ports import ExchangeRatePort, ProgressNotifierPort
from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter
from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate
from mlscraper.infrastructure.adapters.null_notifier import NullProgressNotifier
from mlscraper.infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher
from mlscraper.infrastructure.logging_setup import setup_logging
from mlscraper.infrastructure.scrapers.mercadolibre.mercadolibre_scraper import MercadoLibreScraper
from mlscraper.inmuebles import DEFAULT_PACE, Pace, pace_profile
from mlscraper.inmuebles.parsers import default_reader
from mlscraper.inmuebles.urls import SEARCH_BASE_URL


@dataclass
class PropertyServices:
    """Use cases for real-estate listings."""

    search_properties: SearchPropertiesUseCase
    get_property_detail: GetPropertyDetailUseCase


def create_property_services(
    pace: Pace | None = None,
    notify: Callable[[str], None] | None = None,
    warm_up: bool = True,
) -> PropertyServices:
    """Wire requests for the network, the `inmuebles` core for URLs and
    parsing, and a pace policy (default: the "normal" profile) that waits
    between requests and retries when the site blocks. `notify` receives a
    line each time it waits because of a block. With `warm_up`, the first
    request of the session visits the site's real-estate home."""
    pace = pace_profile(DEFAULT_PACE) if pace is None else pace
    fetcher = PacedFetcher(
        RequestsPageFetcher(), pace, notify=notify, warm_up_url=SEARCH_BASE_URL + "/" if warm_up else ""
    )
    reader = default_reader()
    return PropertyServices(
        search_properties=SearchPropertiesUseCase(fetcher=fetcher, reader=reader, page_cap=pace.max_pages),
        get_property_detail=GetPropertyDetailUseCase(fetcher=fetcher, reader=reader),
    )


@dataclass
class ProductServices:
    """Use cases for products and cars."""

    search_products: SearchProductsUseCase
    get_product_details: GetProductDetailsUseCase
    price_conversion: PriceConversionService
    exchange_rate: ExchangeRatePort


def create_product_services(notifier: ProgressNotifierPort | None = None, export: bool = True) -> ProductServices:
    """Wire the product scraper, the exchange rate and, with `export`, the
    CSV exporter. `notifier` receives the progress of a search."""
    scraper = MercadoLibreScraper(progress_notifier=notifier or NullProgressNotifier(), config=SCRAPER_CONFIG)
    exchange_rate = DolarApiExchangeRate()
    exporter = CsvProductExporter(DATA_DIRECTORY, CSV_SEPARATOR) if export else None
    return ProductServices(
        search_products=SearchProductsUseCase(scraper=scraper, exporter=exporter),
        get_product_details=GetProductDetailsUseCase(scraper=scraper),
        price_conversion=PriceConversionService(exchange_rate_provider=exchange_rate),
        exchange_rate=exchange_rate,
    )


__all__ = [
    "ProductServices",
    "PropertyServices",
    "create_product_services",
    "create_property_services",
    "setup_logging",
]
