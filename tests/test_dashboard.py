"""El dashboard: informe de precios, modelo de la página y las rutas de Flask."""

import gzip
import sqlite3
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from mlscraper import inmuebles
from mlscraper.application.ports import HistoryError, PageFetchError
from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.services.price_history import PriceHistoryService
from mlscraper.application.services.price_report import build_report, main_currency
from mlscraper.application.services.property_rows import COLUMNS, property_rows
from mlscraper.application.services.saved_searches import product_search, property_search
from mlscraper.application.use_cases.search_products import STOPPED_BLOCKED, ProductSearchResult
from mlscraper.application.use_cases.search_properties import SearchResult
from mlscraper.infrastructure.adapters.sqlite_history import SqliteHistory
from mlscraper.inmuebles import Features, Listing, Location
from mlscraper.inmuebles import parsers as property_parsers
from mlscraper.interfaces.dashboard.app import create_app, dashboard_pace
from mlscraper.interfaces.dashboard.products_view import product_page
from mlscraper.interfaces.dashboard.properties_view import property_page
from mlscraper.interfaces.dashboard.search import Reading, RecentSearches, SearchForm, place_name, place_route
from mlscraper.interfaces.dashboard.view import Scale, money, nice_ticks, price_scale, short_number
from mlscraper.productos import BlockedError, InvalidQueryError, Price, Product, Query
from mlscraper.productos.parsers import default_reader

SPEC = Path(__file__).resolve().parent.parent / "spec"
AUTOS = SPEC / "productos" / "fixtures" / "listing_autos_toyota_corolla_p1_2026-12-28.html.gz"
PALERMO = SPEC / "inmuebles" / "fixtures" / "listing_venta_palermo_rango_p1_2026-12-27.html.gz"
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


def page_of(found, rate=1000, **options):
    return product_page(SearchForm(text="cosa"), Reading(found, NOON), PriceConversionService(Rate(rate)), **options)


def test_report_orders_and_places_prices():
    found = [*NINE, Product(id="MLA99", title="Sin precio"), Product(id="MLA98", price=Price(1, "USD"))]
    report = build_report(found, PriceConversionService(Rate(1000)), "ARS")
    assert [entry.amount for entry in report.entries][:3] == [100, 110, 120]
    assert (report.entries[-1].amount, report.entries[-1].position) == (None, "")
    assert report.entries[-2].position == "very_high" and report.summary.count == 10
    without_rate = build_report(found, PriceConversionService(Rate(None)), "USD")
    assert without_rate.summary.count == 1 and without_rate.entries[0].item.id == "MLA98"
    assert build_report([], PriceConversionService(Rate(1000)), "ARS").summary is None


def test_main_currency():
    assert main_currency(products(1, 2, currency="USD") + products(3)) == "USD"
    assert main_currency(products(1)) == "ARS" and main_currency([]) == "ARS"


def test_numbers_and_axis():
    assert (money(1250000.4, "ARS"), money(19500, "USD"), money(5, "BRL")) == ("$ 1.250.000", "US$ 19.500", "BRL 5")
    assert (short_number(2_500_000), short_number(12_000_000), short_number(19500)) == ("2,5 M", "12 M", "19.500")
    assert nice_ticks(0, 100) == [0, 25, 50, 75, 100] and nice_ticks(14500, 48000) == [20000, 30000, 40000]
    assert nice_ticks(5, 5) == [5] and nice_ticks(14500, 48000, cover=True) == [10000, 20000, 30000, 40000, 50000]
    assert (Scale(100, 200).at(150), Scale(100, 200).at(999), Scale(100, 200).at(1), Scale(5, 5).at(5)) == (50, 100, 0, 50)
    report = build_report([*NINE, *products(9000)], PriceConversionService(Rate(1000)), "ARS")
    assert price_scale(report.summary) == Scale(100, report.summary.high_fence)


def test_page_in_both_currencies():
    found = [*NINE, *products(1, currency="USD")]
    page = page_of(found)
    assert (page.currency, page.rate, page.notes, page.plots) == ("ARS", "$ 1.000", [], {})
    assert (page.columns, page.rows[0].values, page.changes) == ([], [], None)
    assert [row.title for row in page.rows][:2] == ["Cosa 2", "Cosa 3"] and page.rows[-1].title == "Cosa 1"
    ars, usd = page.currencies["ARS"], page.currencies["USD"]
    assert (ars.count, ars.reliable, usd.count) == (10, True, 10)
    last = page.rows[-1].cells
    assert (last["ARS"].amount, last["ARS"].label, last["ARS"].out, last["ARS"].at) == ("$ 1.000", "Muy alto", True, 100)
    assert (last["USD"].amount, last["USD"].order, page.rows[-1].published_in) == ("US$ 1", 9, "USD")
    assert page_of(found, wanted="USD").currency == "USD"


def test_page_without_rate_or_with_few_prices():
    found = [*products(100, 200), *products(5, currency="USD")]
    page = page_of(found, rate=None)
    assert (page.currencies["ARS"].count, page.currencies["USD"].count, page.rate) == (2, 1, "")
    assert not page.currencies["ARS"].reliable and "cotización" in page.notes[0]
    assert all(not cell.label for row in page.rows for cell in row.cells.values())
    assert page.rows[-1].cells["ARS"].amount == "" and page.rows[-1].published == "US$ 5"
    blocked = Reading(products(1), NOON, pages=2, complete=False, stopped=STOPPED_BLOCKED, unsaved="disco lleno")
    notes = product_page(SearchForm(text="cosa"), blocked, PriceConversionService(Rate(1))).notes
    assert "después de 2 páginas" in notes[0] and "disco lleno" in notes[1]
    empty = page_of([])
    assert (empty.rows, empty.priced, empty.currency) == ([], False, "ARS")


def test_plot_of_a_real_vehicle_page():
    found = default_reader().parse_listing_page(gzip.decompress(AUTOS.read_bytes()), "").products
    page = product_page(SearchForm(text="auto", vertical="autos"), Reading(found, NOON), PriceConversionService(Rate(1000)))
    plot = page.plots[page.currency]
    assert len(plot.points) >= 3 and page.columns == ["Año", "Km"]
    assert all(plot.left <= point.x <= plot.right and plot.top <= point.y <= plot.bottom for point in plot.points)
    assert {point.step for point in plot.points} <= set(range(len(plot.legend)))
    assert all(row.url == "" or row.url.startswith("https://") for row in page.rows)


def test_search_form():
    form = SearchForm.from_args({"q": "  notebook   gamer ", "vertical": "x", "condicion": "usado", "paginas": "3"})
    assert form == SearchForm("notebook gamer", "productos", "usado", 3)
    assert form.params() == {"q": "notebook gamer", "vertical": "productos", "condicion": "usado", "paginas": "3"}
    cars = SearchForm.from_args({"q": "gol", "vertical": "autos", "condicion": "usado", "paginas": "99"})
    assert (cars.condition, cars.pages, cars.is_vehicles) == ("", 1, True)
    assert cars.query().vertical == "autos" and cars.params() == {"q": "gol", "vertical": "autos"}


def test_recent_searches_keep_the_last_ones():
    recent, reading = RecentSearches(limit=2), Reading([], NOON)
    for text in ("a", "b", "c"):
        recent.keep(SearchForm(text), reading)
    assert recent.get(SearchForm("a")) is None and recent.get(SearchForm("c")) is reading
    recent.forget(SearchForm("c"))
    assert recent.get(SearchForm("c")) is None


def test_home_and_headers():
    services = Services()
    response = client(services).get("/")
    assert response.status_code == 200 and "Cuánto sale" in response.text and services.queries == []
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]
    assert client(services).get("/static/guia.css").status_code == 200


def test_search_page_and_reload():
    services = Services(ProductSearchResult(products=[*NINE, Product(id="MLA7", title="<b>raro</b>", url="javascript:alert(1)")]))
    web = client(services)
    response = web.get("/?q=cosa&paginas=2")
    assert "sale alrededor de <strong>$ 140</strong>" in response.text and "Leído a las" in response.text
    assert "&lt;b&gt;raro&lt;/b&gt;" in response.text and "javascript:" not in response.text
    assert services.queries[0][1] == {"max_pages": 2}
    web.get("/?q=cosa&paginas=2&moneda=USD")
    assert len(services.queries) == 1
    again = web.get("/?q=cosa&paginas=2&moneda=USD&releer=1")
    assert again.status_code == 303 and "releer" not in again.headers["Location"] and "moneda=USD" in again.headers["Location"]
    web.get(again.headers["Location"])
    assert len(services.queries) == 2


@pytest.mark.parametrize(
    ("services", "text"),
    [
        (Services(error=BlockedError("captcha")), "pidió una verificación"),
        (Services(ProductSearchResult(complete=False, stopped=STOPPED_BLOCKED)), "pidió una verificación"),
        (Services(error=InvalidQueryError("la búsqueda necesita un texto")), "No se pudo buscar"),
        (Services(error=PageFetchError("sin conexión")), "No se pudo buscar: sin conexión"),
        (Services(ProductSearchResult()), "No hay publicaciones"),
    ],
)
def test_search_states(services, text):
    web = client(services)
    assert text in web.get("/?q=cosa").text
    web.get("/?q=cosa")
    assert len(services.queries) == (1 if services.result and services.result.complete else 2)


def test_dashboard_does_not_wait_to_retry():
    pace = dashboard_pace()
    assert pace.max_retries == 0 and pace.min_delay > 0 and pace.validate() is pace


def test_export():
    web = client(Services(ProductSearchResult(products=NINE)))
    assert web.get("/exportar.csv?q=cosa").status_code == 404
    web.get("/?q=cosa")
    response = web.get("/exportar.csv?q=cosa")
    lines = response.data.decode("utf-8-sig").splitlines()
    assert response.mimetype == "text/csv" and 'filename="cosa-productos.csv"' in response.headers["Content-Disposition"]
    assert lines[0].startswith("id,title,price,currency,price_ars,price_usd") and len(lines) == 10


def test_property_form():
    assert (place_route(" Palermo "), place_route("Córdoba / Villa Carlos Paz")) == (
        "capital-federal/palermo",
        "cordoba/villa-carlos-paz",
    )
    assert (place_route("san martin"), place_route("")) == ("san-martin", "")
    assert place_name("capital-federal/palermo") == "Palermo, Capital Federal"
    empty = SearchForm.from_args({"vertical": "inmuebles"})
    assert (empty.asked, empty.params()) == (False, {"vertical": "inmuebles"})
    form = SearchForm.from_args(
        {"vertical": "inmuebles", "operacion": "alquiler", "tipo": "x", "donde": "palermo", "ambientes": "4+", "q": "no"}
    )
    assert (form.asked, form.text, form.property_type, form.is_properties) == (True, "", "", True)
    assert form.title == "Inmuebles en alquiler en Palermo, Capital Federal de 4 o más ambientes"
    assert form.property_query() == inmuebles.Query(
        operation="alquiler", location="capital-federal/palermo", rooms=inmuebles.Count(min=4)
    )
    one = SearchForm(vertical="inmuebles", operation="venta", property_type="casas", rooms="1")
    assert (one.title, one.property_query().rooms) == ("Casas en venta de 1 ambiente", inmuebles.Count(exact=1))
    assert one.file_name == "casas-en-venta-de-1-ambiente-inmuebles"


def test_saved_searches_know_how_to_repeat():
    saved = product_search(Query("notebook gamer", condition="usado"), pages=3)
    assert saved.key.endswith("#paginas=3") and saved.label == "notebook gamer usado · 3 páginas"
    assert saved.query == {"text": "notebook gamer", "vertical": "productos", "condition": "usado", "pages": 3}
    assert SearchForm.from_saved(saved) == SearchForm("notebook gamer", "productos", "usado", 3)
    assert "#" not in product_search(Query("gol", vertical="autos")).key
    form = SearchForm(
        vertical="inmuebles", operation="venta", property_type="ph", location="capital-federal/boedo", rooms="2", pages=2
    )
    flat = property_search(form.property_query(), form.pages)
    assert (flat.vertical, flat.label) == ("inmuebles", "ph venta capital-federal/boedo · 2 páginas")
    assert SearchForm.from_saved(flat) == form


def test_property_page_per_m2_and_areas():
    found = flats(
        *[("Palermo", 100_000 + n * 10_000, 50) for n in range(5)], ("Boedo", 60_000, 60), ("Boedo", 90_000, 60), ("", 1, 0)
    )
    form = SearchForm(vertical="inmuebles", operation="venta")
    page = property_page(form, Reading(found, NOON), PriceConversionService(Rate(1000)))
    assert (page.currency, page.columns, page.rows[1].values) == ("USD", ["m²", "Amb."], ["60", "2"])
    assert page.rows[1].cells["USD"].under == "US$ 1.000 por m²" and page.rows[0].cells["USD"].under == ""
    assert page.rows[1].facts == ["Boedo, Capital Federal"] and "metro cuadrado ronda US$ 2.200" in page.currencies["USD"].aside
    boedo, palermo = page.areas["USD"]
    assert (boedo.name, boedo.count, boedo.median, boedo.spread, boedo.reliable) == (
        "Boedo",
        2,
        "US$ 1.250",
        "US$ 1.000 a US$ 1.500",
        False,
    )
    assert (palermo.count, palermo.reliable, palermo.high_at) == (5, True, 100) and palermo.median_at > boedo.median_at
    one_area = property_page(form, Reading(found[:5], NOON), PriceConversionService(Rate(1000)))
    assert one_area.areas == {} and one_area.plots == {}


def test_property_page_of_a_real_listing_page():
    found = property_parsers.default_reader().parse_listing_page(gzip.decompress(PALERMO.read_bytes()), "").listings
    form = SearchForm(vertical="inmuebles", operation="venta", location="capital-federal/palermo")
    page = property_page(form, Reading(found, NOON), PriceConversionService(Rate(1000)))
    assert len(page.rows) == len(found) and "m²" in page.columns
    assert any("por m²" in row.cells[page.currency].under for row in page.rows)
    rows = property_rows(found, PriceConversionService(Rate(1000)))
    assert set(rows[0]) == set(COLUMNS) and rows[0]["id"] == found[0].id


def test_property_search_page_and_export():
    services = Services(SearchResult(listings=flats(*[("Palermo", 100_000 + n * 10_000, 50) for n in range(6)])))
    web = client(services)
    assert "Operación" in web.get("/?vertical=inmuebles").text and services.queries == []
    response = web.get("/?vertical=inmuebles&operacion=venta&tipo=departamentos&donde=Palermo&paginas=2")
    assert "Departamentos en venta en Palermo, Capital Federal salen alrededor de <strong>US$ 125.000</strong>" in response.text
    assert services.queries[0] == (
        inmuebles.Query(operation="venta", property_type="departamentos", location="capital-federal/palermo"),
        {"max_pages": 2},
    )
    export = web.get("/exportar.csv?vertical=inmuebles&operacion=venta&tipo=departamentos&donde=palermo&paginas=2")
    lines = export.data.decode("utf-8-sig").splitlines()
    assert lines[0].startswith("id,title,operation") and len(lines) == 7


def test_changes_since_the_previous_run():
    services, memory = Services(ProductSearchResult(products=NINE)), history()
    web = client(services, memory)
    assert "primera lectura guardada" in web.get("/?q=cosa").text
    changed = [*products(180, 90, 110), Product(id="MLA77", title="Otra", price=Price(5, "ARS"))]
    services.result = ProductSearchResult(products=changed)
    web.get("/?q=cosa&releer=1")
    text = web.get("/?q=cosa").text
    since = (NOON + timedelta(hours=1)).astimezone().strftime("%d/%m a las %H:%M")
    assert (
        f"Desde la lectura del {since}: <b>1 nueva</b>, <b>1 bajó</b>, <b>6 ya no aparecen</b>. Las otras 2 siguen igual." in text
    )
    assert "Bajó: antes $ 100" in text and '<span class="change">Nueva</span>' in text
    assert "Ya no aparecen (6)" in text and "Cosa 9" in text and "incompleta" not in text
    web.get("/?q=cosa&releer=1")
    assert "no cambió nada" in web.get("/?q=cosa").text
    services.result = ProductSearchResult(products=changed[:1], pages=1, complete=False, stopped=STOPPED_BLOCKED)
    web.get("/?q=cosa&releer=1")
    assert "Alguna de las dos lecturas quedó incompleta" in web.get("/?q=cosa").text
    assert len(memory.runs(product_search(Query("cosa")).key)) == 4


def test_home_lists_the_saved_searches():
    services, memory = Services(ProductSearchResult(products=NINE)), history()
    memory.record(product_search(Query("termo", sort="price_asc")), NINE, complete=True)
    web = client(services, memory)
    web.get("/?q=cosa&paginas=2")
    home = web.get("/").text
    assert (
        "Tus búsquedas" in home
        and '<a href="/?q=cosa&amp;vertical=productos&amp;paginas=2" data-busy>cosa · 2 páginas</a>' in home
    )
    assert "<span>termo</span>" in home and "1 lectura ·" in home
    assert "Tus búsquedas" not in client(services).get("/").text


def test_history_that_fails_does_not_stop_the_search(tmp_path):
    services = Services(ProductSearchResult(products=NINE))
    broken = PriceHistoryService(SqliteHistory(tmp_path))
    with pytest.raises(HistoryError):
        broken.searches()
    web = client(services, broken)
    text = web.get("/?q=cosa").text
    assert "sale alrededor de" in text and "no quedó en el historial" in text
    assert "Para empezar" in web.get("/").text


def test_history_of_an_older_version_gains_the_query(tmp_path):
    path = tmp_path / "history.db"
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE searches (key TEXT PRIMARY KEY, vertical TEXT NOT NULL, label TEXT NOT NULL)")
        old.execute("INSERT INTO searches VALUES ('k', 'productos', 'viejo')")
        old.execute("PRAGMA user_version = 1")
    old.close()
    memory = history(tmp_path)
    assert [summary.search.query for summary in memory.searches()] == [{}]
    memory.record(product_search(Query("cosa")), NINE, complete=True)
    assert memory.searches()[0].search.query == {"text": "cosa", "vertical": "productos", "pages": 1}


def test_command_starts_the_app_on_this_machine(monkeypatch, tmp_path):
    import flask

    from mlscraper.interfaces.dashboard import __main__ as command

    started = []
    monkeypatch.setenv("MLSCRAPER_HOME", str(tmp_path))
    monkeypatch.setattr(flask.Flask, "run", lambda app, **options: started.append(options))
    command.main()
    assert started == [{"host": "127.0.0.1", "port": 5003, "debug": False}]


def test_command_says_what_is_missing_without_flask(monkeypatch):
    import sys

    from mlscraper.interfaces.dashboard import __main__ as command

    monkeypatch.delitem(sys.modules, "mlscraper.interfaces.dashboard.app")
    monkeypatch.setitem(sys.modules, "flask", None)
    with pytest.raises(SystemExit, match=r"mlscraper\[dashboard\]"):
        command.main()
