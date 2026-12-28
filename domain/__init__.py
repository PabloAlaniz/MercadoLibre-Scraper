"""
Domain layer for MercadoLibre Scraper.

Pure Python types with no external dependencies.
"""
from domain.entities import CarProductDetail, ProductDetail, ProductListing, PropertyProductDetail
from domain.enums import Currency
from domain.ports import (
    ExchangeRatePort,
    ProductExporterPort,
    ProgressNotifierPort,
    ScraperPort,
)
from domain.value_objects import Kilometers, Money, SquareMeters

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
