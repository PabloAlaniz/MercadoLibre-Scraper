"""Lo que pasa cuando algo falla: el sitio rechaza, una página no llega o un dato guardado está dañado."""

import sqlite3
from datetime import UTC, datetime

import pytest
import requests

from mlscraper.application.ports import HistoryError, PageFetchError
from mlscraper.application.services.page_walker import STOPPED_BLOCKED, STOPPED_ERROR, walk_pages
from mlscraper.application.services.price_history import PriceHistoryService
from mlscraper.application.services.saved_searches import product_search
from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate
from mlscraper.infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher
from mlscraper.infrastructure.adapters.sqlite_history import SqliteHistory
from mlscraper.inmuebles import InvalidQueryError, search_url
from mlscraper.inmuebles import Query as PropertyQuery
from mlscraper.productos import BlockedError, NoDataError, Price, Product, Query
from mlscraper.productos.reading import apply_year_km

URL = "https://inmuebles.mercadolibre.com.ar/alquiler/"
WALL = "https://www.mercadolibre.com.ar/captcha/wall/web-risk-verification?go_url=x"


class Session:
    """Una sesión que responde siempre lo mismo, con respuestas de requests de verdad."""

    def __init__(self, status=200, final_url=""):
        self.status, self.final_url = status, final_url

    def get(self, url, headers=None, timeout=None):
        response = requests.Response()
        response.status_code, response.url, response._content = self.status, self.final_url or url, b"<html>"
        return response


@pytest.mark.parametrize("status", [403, 429])
def test_a_refused_request_is_a_block(status):
    with pytest.raises(BlockedError, match=str(status)):
        RequestsPageFetcher(session=Session(status)).fetch(URL)


@pytest.mark.parametrize("status", [404, 500, 503])
def test_any_other_http_failure_is_a_fetch_error(status):
    with pytest.raises(PageFetchError, match=str(status)):
        RequestsPageFetcher(session=Session(status)).fetch(URL)


def test_a_refusal_that_lands_on_the_verification_page_is_a_block():
    with pytest.raises(BlockedError, match="verificación"):
        RequestsPageFetcher(session=Session(403, WALL)).fetch(URL)


class FailsAt:
    """Baja páginas hasta la que falla."""

    def __init__(self, page, error):
        self.page, self.error, self.asked = page, error, 0

    def fetch(self, url):
        self.asked += 1
        if self.asked == self.page:
            raise self.error
        return b""


def walk(fetcher, read=lambda body, url: ([Product(id=url)], 5)):
    return walk_pages(fetcher, lambda n: f"u{n}", read, max_pages=5)


@pytest.mark.parametrize(
    ("error", "stopped"),
    [(PageFetchError("sin red"), STOPPED_ERROR), (BlockedError("captcha"), STOPPED_BLOCKED)],
)
def test_a_failure_after_the_first_page_keeps_what_was_read(error, stopped):
    found = walk(FailsAt(3, error))
    assert ([item.id for item in found.items], found.pages) == (["u1", "u2"], 2)
    assert (found.complete, found.stopped) == (False, stopped)


def test_a_page_that_cannot_be_read_keeps_the_previous_ones():
    def read(body, url):
        if url == "u2":
            raise NoDataError("cambió el formato")
        return [Product(id=url)], 5

    found = walk(FailsAt(0, None), read)
    assert ([item.id for item in found.items], found.complete, found.stopped) == (["u1"], False, STOPPED_ERROR)


@pytest.mark.parametrize("error", [PageFetchError("sin red"), NoDataError("cambió el formato")])
def test_a_failure_of_the_first_page_is_raised(error):
    def read(body, url):
        if isinstance(error, NoDataError):
            raise error
        return [], 1

    with pytest.raises(type(error)):
        walk(FailsAt(1 if isinstance(error, PageFetchError) else 0, error), read)


def rate_of(monkeypatch, payload):
    class Answer:
        def raise_for_status(self):
            pass

        def json(self):
            if isinstance(payload, Exception):
                raise payload
            return payload

    monkeypatch.setattr(requests, "get", lambda url, timeout: Answer())
    return DolarApiExchangeRate().get_usd_to_ars_rate()


@pytest.mark.parametrize(
    "payload",
    [{}, {"venta": None}, {"venta": "1450"}, {"venta": 0}, {"venta": -5}, {"venta": True}, [], "x", ValueError("no es JSON")],
)
def test_a_rate_that_is_not_a_price_is_no_rate(monkeypatch, payload):
    assert rate_of(monkeypatch, payload) is None


def test_a_rate_is_a_number(monkeypatch):
    assert rate_of(monkeypatch, {"venta": 1450}) == 1450.0


@pytest.mark.parametrize(
    ("table", "column", "read"),
    [
        ("searches", "query", lambda memory: memory.searches()),
        ("observations", "data", lambda memory: memory.latest_changes(product_search(Query("cosa")).key)),
    ],
)
@pytest.mark.parametrize("damaged", ["{no es json", "[1, 2]"])
def test_damaged_history_is_a_history_error(tmp_path, table, column, read, damaged):
    path = tmp_path / "history.db"
    memory = PriceHistoryService(SqliteHistory(path), clock=lambda: datetime(2026, 1, 5, tzinfo=UTC))
    for _ in range(2):
        memory.record(product_search(Query("cosa")), [Product(id="MLA1", price=Price(10, "ARS"))], complete=True)
    connection = sqlite3.connect(path)
    with connection:
        connection.execute(f"UPDATE {table} SET {column} = ?", (damaged,))  # noqa: S608
    connection.close()
    with pytest.raises(HistoryError, match="dañado"):
        read(memory)


def test_history_of_an_older_version_keeps_its_runs(tmp_path):
    """Una base de la versión 1 con corridas: se migra sin perder nada."""
    path = tmp_path / "history.db"
    old = sqlite3.connect(path)
    with old:
        old.executescript(
            """
            CREATE TABLE searches (key TEXT PRIMARY KEY, vertical TEXT NOT NULL, label TEXT NOT NULL);
            CREATE TABLE runs (id INTEGER PRIMARY KEY AUTOINCREMENT, search_key TEXT NOT NULL, taken_at TEXT NOT NULL,
                               complete INTEGER NOT NULL, items INTEGER NOT NULL);
            CREATE TABLE observations (run_id INTEGER NOT NULL, position INTEGER NOT NULL, item_id TEXT NOT NULL,
                                       title TEXT NOT NULL, url TEXT NOT NULL, amount REAL, currency TEXT NOT NULL,
                                       data TEXT NOT NULL, PRIMARY KEY (run_id, item_id));
            INSERT INTO searches VALUES ('k', 'productos', 'viejo');
            INSERT INTO runs VALUES (1, 'k', '2026-01-01T10:00:00+00:00', 1, 1);
            INSERT INTO observations VALUES (1, 0, 'MLA1', 'Cosa', 'https://x.test/1', 100, 'ARS', '{}');
            PRAGMA user_version = 1;
            """
        )
    old.close()
    store = SqliteHistory(path)
    summary = store.searches()[0]
    assert (summary.search.query, summary.runs, summary.last_run.items) == ({}, 1, 1)
    assert [(o.item_id, o.price.amount) for o in store.observations(1)] == [("MLA1", 100)]
    # La base migrada sigue recibiendo corridas.
    memory = PriceHistoryService(store, clock=lambda: datetime(2026, 1, 5, tzinfo=UTC))
    memory.record(summary.search, [Product(id="MLA1", price=Price(90, "ARS"))], complete=True)
    assert [change.kind for change in memory.latest_changes("k").changes] == ["down"]


def test_cli_rejects_options_that_cannot_work(monkeypatch, capsys):
    from mlscraper.interfaces.cli import inmuebles as cli

    monkeypatch.setattr(cli, "create_property_services", lambda **options: pytest.fail("no debe buscar"))
    with pytest.raises(SystemExit) as stop:
        cli.main(["--price-min", "50000"])
    assert stop.value.code == 2 and "--price-max" in capsys.readouterr().err


def test_cli_reports_a_page_count_that_makes_no_sense(capsys):
    from mlscraper.interfaces.cli import inmuebles as cli

    assert cli.main(["--pages", "0", "--pace", "off", "--no-warm-up"]) == 1
    assert "max_pages" in capsys.readouterr().err


@pytest.mark.parametrize("location", ["palermo\n", "palermo ", "Palermo", "capital-federal//palermo", "../x"])
def test_a_location_must_be_a_route_of_the_site(location):
    with pytest.raises(InvalidQueryError):
        search_url(PropertyQuery(location=location))


@pytest.mark.parametrize("text", [". km", "... Km", "km", "12 kg"])
def test_text_that_is_not_a_distance_is_ignored(text):
    product = Product()
    apply_year_km(product, [text])
    assert product.km is None


def test_cli_prints_what_was_read_and_fails_when_a_page_is_lost(monkeypatch, capsys):
    from mlscraper import bootstrap
    from mlscraper.application.use_cases.search_properties import SearchResult
    from mlscraper.inmuebles import Listing
    from mlscraper.interfaces.cli import inmuebles as cli

    class Search:
        def execute(self, query, max_pages=1):
            return SearchResult(listings=[Listing(id="MLA1000001")], pages=1, complete=False, stopped=STOPPED_ERROR)

    monkeypatch.setattr(cli, "create_property_services", lambda **options: bootstrap.PropertyServices(Search(), None))
    assert cli.main(["--pages", "3"]) == 1
    captured = capsys.readouterr()
    assert "MLA1000001" in captured.out and "no se pudo leer" in captured.err


def test_dashboard_says_when_a_page_was_lost_and_survives_damaged_history(tmp_path):
    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.application.use_cases.search_products import ProductSearchResult
    from mlscraper.interfaces.dashboard.app import create_app

    class Services:
        def __init__(self):
            self.search_products = self.search_properties = self
            self.price_conversion = PriceConversionService(self)

        def get_usd_to_ars_rate(self):
            return None

        def execute(self, query, **options):
            found = [Product(id=f"MLA{n}", title="Cosa", price=Price(100 + n, "ARS")) for n in range(6)]
            return ProductSearchResult(products=found, pages=1, complete=False, stopped=STOPPED_ERROR)

    path = tmp_path / "history.db"
    memory = PriceHistoryService(SqliteHistory(path))
    services = Services()
    web = create_app(services, services, memory).test_client()
    assert "Una página no se pudo leer" in web.get("/?q=cosa&paginas=2").text
    connection = sqlite3.connect(path)
    with connection:
        connection.execute("UPDATE searches SET query = 'roto'")
        connection.execute("UPDATE observations SET data = 'roto'")
    connection.close()
    assert web.get("/").status_code == 200
    again = web.get("/?q=cosa&paginas=2&releer=1", follow_redirects=True)
    assert again.status_code == 200 and "sale alrededor de" in again.text
