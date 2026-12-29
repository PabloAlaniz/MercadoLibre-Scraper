"""Regenera las capturas y animaciones de docs/img/.

Levanta el dashboard con publicaciones inventadas (no lee el sitio) y lo
recorre con un navegador. Necesita Playwright con Chromium y ffmpeg:

    pip install -e ".[dashboard]" playwright && playwright install chromium
    python scripts/capturas.py
"""

from __future__ import annotations

import random
import subprocess
import tempfile
import threading
import time
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from playwright.sync_api import sync_playwright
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
    from collections.abc import Callable, Hashable, Iterator

    from playwright.sync_api import Browser, Page

OUT = Path(__file__).resolve().parent.parent / "docs" / "img"
PORT = 5099
BASE = f"http://127.0.0.1:{PORT}"
RATE = 1450.0
DESKTOP = {"width": 1200, "height": 750}
MOBILE = {"width": 390, "height": 844}
REREAD = "&releer=1"
SEARCH_PAUSE = 0.9  # deja ver el estado «leyendo»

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

CURSOR = """
addEventListener('DOMContentLoaded', () => {
  const dot = document.createElement('div');
  const css = {position: 'fixed', width: '18px', height: '18px', borderRadius: '50%', zIndex: '9999',
               background: 'rgba(14, 79, 58, .28)', border: '2px solid #0e4f3a', pointerEvents: 'none',
               transform: 'translate(-50%, -50%)', left: '-40px', top: '-40px'};
  Object.assign(dot.style, css);
  document.body.append(dot);
  const at = sessionStorage.getItem('cursor');
  if (at) [dot.style.left, dot.style.top] = at.split(',');
  addEventListener('mousemove', (e) => {
    dot.style.left = e.clientX + 'px';
    dot.style.top = e.clientY + 'px';
    sessionStorage.setItem('cursor', dot.style.left + ',' + dot.style.top);
  });
});
"""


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
    primera lectura de cada búsqueda deja afuera la última; la segunda cambia."""

    def __init__(self) -> None:
        self.search_products = self.search_properties = self
        self.price_conversion = PriceConversionService(Rate())
        self.seen: Counter[Hashable] = Counter()

    def execute(self, query: Any, **_options: object) -> Any:
        time.sleep(SEARCH_PAUSE)
        self.seen[query] += 1
        if hasattr(query, "operation"):
            flats_found = self._read(query, flats(query.operation or "venta", query.location.rsplit("/", 1)[-1]))
            return SearchResult(listings=flats_found, pages=1)
        return ProductSearchResult(products=self._read(query, cars() if query.vertical == "autos" else notebooks()), pages=1)

    def _read[T: (Product, Listing)](self, query: Hashable, found: list[T]) -> list[T]:
        return found[:-1] if self.seen[query] == 1 else later(found)


def serve(directory: Path) -> Callable[[], None]:
    demo = Demo()
    app = create_app(demo, demo, PriceHistoryService(SqliteHistory(directory / "history.db")))
    server = make_server("127.0.0.1", PORT, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.shutdown


def go(page: Page, selector: str, *, click: bool = True) -> None:
    """Lleva el cursor hasta el elemento y, si hace falta, lo aprieta."""
    target = page.locator(selector).first
    target.scroll_into_view_if_needed()
    box = target.bounding_box()
    if box:
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=28)
    page.wait_for_timeout(250)
    if click:
        target.click()


def scroll(page: Page, selector: str) -> None:
    page.locator(selector).first.evaluate("el => el.scrollIntoView({behavior: 'smooth', block: 'center'})")
    page.wait_for_timeout(1500)


def top(page: Page) -> None:
    page.evaluate("scrollTo({top: 0, behavior: 'smooth'})")
    page.wait_for_timeout(1200)


def results(page: Page) -> None:
    page.wait_for_selector("tbody[data-rows] tr")
    page.wait_for_timeout(1600)


def tour_products(page: Page) -> None:
    page.goto(BASE)
    page.wait_for_timeout(900)
    go(page, "#q")
    page.keyboard.type("notebook gamer", delay=85)
    go(page, "[data-submit]")
    results(page)
    go(page, "[data-set-currency=USD]")
    page.wait_for_timeout(1500)
    go(page, "[data-set-currency=ARS]")
    page.wait_for_timeout(900)
    scroll(page, "tbody[data-rows] tr:nth-child(4)")
    scroll(page, "tbody[data-rows] tr:nth-child(14)")
    top(page)
    go(page, "[data-keeps-currency]")
    page.wait_for_selector(".changes")
    page.wait_for_timeout(2400)


def tour_cars(page: Page) -> None:
    page.goto(f"{BASE}/?vertical=autos")
    page.wait_for_timeout(700)
    go(page, "#q")
    page.keyboard.type("toyota corolla", delay=85)
    go(page, "[data-submit]")
    results(page)
    scroll(page, "figure.plot:visible")
    for n in (6, 19, 31):
        go(page, f"figure.plot:visible .plot-point:nth-of-type({n}) .plot-hit", click=False)
        page.wait_for_timeout(1300)


def tour_properties(page: Page) -> None:
    page.goto(f"{BASE}/?vertical=inmuebles")
    page.wait_for_timeout(700)
    page.select_option("#tipo", "departamentos")
    go(page, "#donde")
    page.keyboard.type("capital federal", delay=85)
    go(page, "[data-submit]")
    results(page)
    scroll(page, "tbody[data-rows] tr:nth-child(5)")
    scroll(page, "table.areas:visible")
    page.wait_for_timeout(1800)


TOURS = {"productos": tour_products, "autos": tour_cars, "inmuebles": tour_properties}
STILLS = (
    ("inicio", "/", DESKTOP, ""),
    ("cambios", "/?q=notebook+gamer&condicion=nuevo&releer=1", DESKTOP, ""),
    ("barrios", "/?vertical=inmuebles&operacion=venta&tipo=departamentos&donde=capital-federal", DESKTOP, "table.areas:visible"),
    ("movil", "/?q=toyota+corolla&vertical=autos", MOBILE, ""),
)


def gif(video: Path, name: str) -> None:
    look = "fps=10,scale=840:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=48[p];[b][p]paletteuse=dither=none"
    command = ["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.4", "-i", str(video), "-vf", look, str(OUT / f"{name}.gif")]
    subprocess.run(command, check=True)


def record(browser: Browser, directory: Path) -> Iterator[tuple[str, Path]]:
    for name, tour in TOURS.items():
        context = browser.new_context(viewport=DESKTOP, record_video_dir=str(directory), record_video_size=DESKTOP)
        context.add_init_script(CURSOR)
        page = context.new_page()
        tour(page)
        context.close()
        if page.video:
            yield name, Path(page.video.path())


def shoot(browser: Browser) -> None:
    for name, path, size, focus in STILLS:
        page = browser.new_page(viewport=size, device_scale_factor=2)
        if REREAD in path:  # los cambios se ven en la segunda lectura
            page.goto(BASE + path.replace(REREAD, ""))
        page.goto(BASE + path)
        page.wait_for_selector("main")
        if focus:
            page.locator(focus).first.evaluate("el => el.scrollIntoView({block: 'center'})")
        page.screenshot(path=OUT / f"{name}.png")
        page.close()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        stop = serve(directory)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for name, video in record(browser, directory):
                gif(video, name)
            shoot(browser)
            browser.close()
        stop()
    for made in sorted(OUT.iterdir()):
        print(f"{made.name}: {made.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
