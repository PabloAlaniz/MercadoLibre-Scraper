"""
Domain layer for MercadoLibre Scraper.

Pure Python types with no external dependencies.
"""
from mlscraper.domain.entities import CarProductDetail, ProductDetail, ProductListing, PropertyProductDetail
from mlscraper.domain.enums import Currency
from mlscraper.domain.ports import (
    ExchangeRatePort,
    ProductExporterPort,
    ProgressNotifierPort,
    ScraperPort,
)
from mlscraper.domain.value_objects import Kilometers, Money, SquareMeters

__all__ = [
    'CarProductDetail',
    'Currency',
    'ExchangeRatePort',
    'Kilometers',
    'Money',
    'ProductDetail',
    'ProductExporterPort',
    'ProductListing',
    'ProgressNotifierPort',
    'PropertyProductDetail',
    'ScraperPort',
    'SquareMeters',
]
