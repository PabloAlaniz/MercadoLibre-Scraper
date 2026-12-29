"""Dobles que comparten las pruebas del dashboard: servicios que devuelven lo
que se les carga, un reloj que avanza solo y publicaciones inventadas."""

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.services.price_history import PriceHistoryService
from mlscraper.infrastructure.adapters.sqlite_history import SqliteHistory
from mlscraper.inmuebles import Features, Listing, Location
from mlscraper.interfaces.dashboard.app import create_app
from mlscraper.productos import Price, Product

NOON = datetime(2026, 1, 5, 12, 30, tzinfo=UTC)


class Rate:
    def __init__(self, rate):
        self.rate = rate

    def get_usd_to_ars_rate(self):
        return self.rate


class Services:
    """Devuelve el resultado cargado, o lanza el error cargado, y cuenta las
    búsquedas. Sirve de servicios de productos y de inmuebles."""

    def __init__(self, result=None, error=None, rate=1000):
        self.result, self.error, self.queries = result, error, []
        self.search_products = self.search_properties = self
        self.price_conversion = PriceConversionService(Rate(rate))

    def execute(self, query, **options):
        self.queries.append((query, options))
        if self.error:
            raise self.error
        return self.result


class Clock:
    """Cada lectura, una hora después de la anterior."""

    def __init__(self):
        self.now = NOON

    def __call__(self):
        self.now += timedelta(hours=1)
        return self.now


def history(directory=None):
    path = Path(directory or tempfile.mkdtemp()) / "history.db"
    return PriceHistoryService(SqliteHistory(path), clock=Clock())


def products(*amounts, currency="ARS"):
    return [
        Product(id=f"MLA{n}", title=f"Cosa {n}", price=Price(amount, currency), url=f"https://x.test/{n}")
        for n, amount in enumerate(amounts, 1)
    ]


NINE = products(180, 100, 110, 120, 130, 140, 150, 160, 170)


def flats(*found):
    """Avisos de (barrio, precio en dólares, m²)."""
    return [
        Listing(
            id=f"MLA{n}",
            title=f"Depto {n}",
            url=f"https://x.test/{n}",
            price=Price(amount, "USD"),
            features=Features(total_area_m2=area, rooms=2),
            location=Location(neighborhood=neighborhood, city="Capital Federal"),
        )
        for n, (neighborhood, amount, area) in enumerate(found, 1)
    ]


def client(services, memory=None):
    return create_app(services, services, memory or history(), clock=lambda: NOON).test_client()
