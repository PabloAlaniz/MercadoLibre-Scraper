"""El dashboard con publicaciones inventadas, sin leer el sitio.

Lo usan las pruebas en navegador y el programa que regenera las capturas.
"""

from __future__ import annotations

import random
import threading
import time
from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from werkzeug.serving import make_server

from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.services.price_history import PriceHistoryService
from mlscraper.application.use_cases.search_products import ProductSearchResult
from mlscraper.application.use_cases.search_properties import SearchResult
from mlscraper.infrastructure.adapters.sqlite_history import SqliteHistory
from mlscraper.inmuebles import Features, Listing, Location
from mlscraper.interfaces.dashboard.app import create_app
from mlscraper.productos import Price, Product

if TYPE_CHECKING:
    from collections.abc import Hashable
    from pathlib import Path

RATE = 1450.0
SELLERS = ("Tienda Norte", "Casa Pampa", "Electro Sur", "Punto Hogar", "Almacén Digital", "")
BRANDS = ("Halcón", "Cóndor", "Puma", "Yaguar", "Ñandú")
CHIPS = (("i5 16GB RTX 3050", 1.0), ("i7 16GB RTX 4060", 1.35), ("Ryzen 5 8GB RTX 2050", 0.8), ("Ryzen 7 32GB RTX 4070", 1.8))
TRIMS = ("XLI", "XEI", "SEG", "XEI Hybrid")
CITIES = ("Capital Federal", "Córdoba", "Rosario", "La Plata", "Mendoza")
AREAS = (
    ("Palermo", 3250),
    ("Belgrano", 3050),
    ("Recoleta", 3400),
    ("Caballito", 2450),
    ("Almagro", 2250),
    ("Villa Crespo", 2600),
    ("Boedo", 1950),
)
STREETS = ("Av. del Parque", "Los Tilos", "Las Acacias", "Pasaje del Sol", "Av. Central", "Los Aromos")
AGENCIES = ("Estudio Ribera", "Inmobiliaria del Centro", "Dueño directo", "Propiedades Sur")


def notebooks() -> list[Product]:
    rng = random.Random(7)
    found = []
    for n in range(1, 41):
        chip, factor = rng.choice(CHIPS)
        amount = round(1_450_000 * factor * rng.uniform(0.86, 1.18), -3)
        found.append(
            Product(
                id=f"MLA{9000 + n}",
                title=f"Notebook Gamer {rng.choice(BRANDS)} {rng.choice((15, 16, 17))} {chip}",
                url=f"https://example.com/notebook-{n}",
                price=Price(amount, "ARS"),
                seller=rng.choice(SELLERS),
                condition="nuevo",
            )
        )
    found[4] = replace(found[4], title="Notebook Gamer Puma 15 para repuestos, no enciende", price=Price(380_000, "ARS"))
    found[11] = replace(found[11], title="Notebook Gamer Cóndor 17 Edición Limitada", price=Price(6_900_000, "ARS"))
    return found


def cars() -> list[Product]:
    rng = random.Random(11)
    found = []
    for n in range(1, 43):
        year = rng.randint(2012, 2024)
        km = max(4000, int((2025 - year) * rng.uniform(9000, 17000)))
        amount = round((9500 + (year - 2012) * 1350 - km * 0.012) * rng.uniform(0.92, 1.1), -2)
        found.append(
            Product(
                id=f"MLA{7000 + n}",
                title=f"Toyota Corolla 1.8 {rng.choice(TRIMS)} {rng.choice(('CVT', 'MT'))}",
                url=f"https://example.com/corolla-{n}",
                price=Price(amount, "USD"),
                condition="usado",
                year=year,
                km=round(km, -2),
                location=rng.choice(CITIES),
            )
        )
    return found


def flats(operation: str, only: str = "") -> list[Listing]:
    rng = random.Random(23)
    areas = [area for area in AREAS if not only or area[0].lower() == only] or list(AREAS)
    found = []
    for n in range(1, 49):
        name, per_m2 = areas[(n * 3) % len(areas)]
        rooms = rng.choice((1, 2, 2, 3, 3, 4))
        size = round(rooms * rng.uniform(19, 27) + 12)
        sale = round(size * per_m2 * rng.uniform(0.85, 1.2), -3)
        price = Price(sale, "USD") if operation == "venta" else Price(round(sale * RATE * 0.0042, -4), "ARS")
        found.append(
            Listing(
                id=f"MLA{5000 + n}",
                title=f"Departamento {rooms} ambientes {rng.choice(('luminoso', 'con balcón', 'a estrenar', 'al frente'))}",
                url=f"https://example.com/depto-{n}",
                operation=operation,
                price=price,
                expenses=Price(round(size * rng.uniform(1900, 3100), -3), "ARS"),
                features=Features(total_area_m2=size, covered_area_m2=size - 4, rooms=rooms, bedrooms=max(rooms - 1, 1)),
                location=Location(
                    address=f"{rng.choice(STREETS)} al {rng.randint(3, 58) * 100}",
                    neighborhood=name,
                    city="Capital Federal",
                ),
                seller=rng.choice(AGENCIES),
            )
        )
    return found


def later[T: (Product, Listing)](found: list[T]) -> list[T]:
    """La segunda lectura: salen tres publicaciones, bajan dos y sube una."""
    out = found[3:]
    for n, factor in ((2, 0.92), (5, 0.85), (9, 1.07)):
        old = out[n].price
        if old:
            out[n] = replace(out[n], price=Price(round(old.amount * factor, -2), old.currency))
    return out


class Rate:
    def get_usd_to_ars_rate(self) -> float:
        return RATE


class Demo:
    """Servicios de búsqueda que devuelven las publicaciones inventadas. La
    primera lectura de cada búsqueda deja afuera la última; la segunda cambia.
    Mientras `open` está apagado, las búsquedas esperan: así se puede mirar
    la página en el estado «leyendo». `asked` avisa que llegó una búsqueda."""

    def __init__(self, pause: float = 0) -> None:
        self.pause = pause
        self.search_products = self.search_properties = self
        self.price_conversion = PriceConversionService(Rate())
        self.seen: Counter[Hashable] = Counter()
        self.open = threading.Event()
        self.open.set()
        self.asked = threading.Event()

    def execute(self, query: Any, **_options: object) -> Any:
        self.asked.set()
        self.open.wait(timeout=30)
        time.sleep(self.pause)
        self.seen[query] += 1
        if hasattr(query, "operation"):
            flats_found = self._read(query, flats(query.operation or "venta", query.location.rsplit("/", 1)[-1]))
            return SearchResult(listings=flats_found, pages=1)
        return ProductSearchResult(products=self._read(query, cars() if query.vertical == "autos" else notebooks()), pages=1)

    def _read[T: (Product, Listing)](self, query: Hashable, found: list[T]) -> list[T]:
        return found[:-1] if self.seen[query] == 1 else later(found)


class Server:
    """El dashboard de muestra atendiendo en esta computadora, en un puerto libre."""

    def __init__(self, directory: Path, pause: float = 0) -> None:
        self.demo = Demo(pause)
        app = create_app(self.demo, self.demo, PriceHistoryService(SqliteHistory(directory / "history.db")))
        self._server = make_server("127.0.0.1", 0, app, threaded=True)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self.demo.open.set()
        self._server.shutdown()
        self._server.server_close()
