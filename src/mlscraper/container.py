"""Composition root — wires adapters, use cases, and services together."""
from dataclasses import dataclass

from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.use_cases.get_product_details import GetProductDetailsUseCase
from mlscraper.application.use_cases.search_products import SearchProductsUseCase
from mlscraper.interfaces.dashboard.presenter import DashPresenter


@dataclass
class ApplicationServices:
    """Holds all application-level services required by the presentation layer."""
    search_products: SearchProductsUseCase
    get_product_details: GetProductDetailsUseCase
    price_conversion: PriceConversionService
    presenter: DashPresenter


class Container:
    """Factory methods for assembling the application in different contexts."""

    @staticmethod
    def _create_scraper(retailer: str, notifier, config=None):
        if retailer == 'mercadolibre':
            from mlscraper.infrastructure.scrapers.mercadolibre.mercadolibre_scraper import MercadoLibreScraper
            return MercadoLibreScraper(progress_notifier=notifier, config=config)
        raise ValueError(f"Unknown retailer: {retailer}")

    @staticmethod
    def create_for_dashboard(retailer: str = 'mercadolibre') -> ApplicationServices:
        from mlscraper.config import CSV_SEPARATOR, DATA_DIRECTORY, SCRAPER_CONFIG
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter
        from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate
        from mlscraper.infrastructure.adapters.socketio_notifier import SocketIOProgressNotifier

        # Import the socketio instance created in dashboard.py
        from mlscraper.interfaces.dashboard.app import socketio

        notifier = SocketIOProgressNotifier(socketio)
        scraper = Container._create_scraper(retailer, notifier, SCRAPER_CONFIG)
        exchange_rate = DolarApiExchangeRate()
        exporter = CsvProductExporter(DATA_DIRECTORY, CSV_SEPARATOR)

        return ApplicationServices(
            search_products=SearchProductsUseCase(scraper=scraper, exporter=exporter),
            get_product_details=GetProductDetailsUseCase(scraper=scraper),
            price_conversion=PriceConversionService(exchange_rate_provider=exchange_rate),
            presenter=DashPresenter(exchange_rate_provider=exchange_rate),
        )

    @staticmethod
    def create_for_cli(retailer: str = 'mercadolibre') -> ApplicationServices:
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter
        from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate
        from mlscraper.infrastructure.adapters.null_notifier import NullProgressNotifier

        notifier = NullProgressNotifier()
        scraper = Container._create_scraper(retailer, notifier)
        exchange_rate = DolarApiExchangeRate()
        exporter = CsvProductExporter("data", ";")

        return ApplicationServices(
            search_products=SearchProductsUseCase(scraper=scraper, exporter=exporter),
            get_product_details=GetProductDetailsUseCase(scraper=scraper),
            price_conversion=PriceConversionService(exchange_rate_provider=exchange_rate),
            presenter=DashPresenter(exchange_rate_provider=exchange_rate),
        )

    @staticmethod
    def create_for_api(retailer: str = 'mercadolibre') -> ApplicationServices:
        from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate
        from mlscraper.infrastructure.adapters.null_notifier import NullProgressNotifier

        notifier = NullProgressNotifier()
        scraper = Container._create_scraper(retailer, notifier)
        exchange_rate = DolarApiExchangeRate()

        return ApplicationServices(
            search_products=SearchProductsUseCase(scraper=scraper),
            get_product_details=GetProductDetailsUseCase(scraper=scraper),
            price_conversion=PriceConversionService(exchange_rate_provider=exchange_rate),
            presenter=DashPresenter(exchange_rate_provider=exchange_rate),
        )
