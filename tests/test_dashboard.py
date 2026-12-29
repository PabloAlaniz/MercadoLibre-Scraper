"""El dashboard: informe de precios, modelo de la página y las rutas de Flask."""

import gzip
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.services.price_report import build_report, main_currency
from mlscraper.application.use_cases.search_products import STOPPED_BLOCKED, ProductSearchResult
from mlscraper.interfaces.dashboard.app import create_app, dashboard_pace
from mlscraper.interfaces.dashboard.search import Reading, RecentSearches, SearchForm
from mlscraper.interfaces.dashboard.view import Scale, build_page, money, nice_ticks, price_scale, short_number
from mlscraper.productos import BlockedError, InvalidQueryError, Price, Product
from mlscraper.productos.parsers import default_reader

SPEC = Path(__file__).resolve().parent.parent / "spec" / "productos" / "fixtures"
AUTOS = SPEC / "listing_autos_toyota_corolla_p1_2026-12-28.html.gz"
NOON = datetime(2026, 1, 5, 12, 30, tzinfo=UTC)


class Rate:
    def __init__(self, rate):
        self.rate = rate

    def get_usd_to_ars_rate(self):
        return self.rate


class Services:
    """Devuelve el resultado cargado, o lanza el error cargado, y cuenta las búsquedas."""

    def __init__(self, result=None, error=None, rate=1000):
        self.result, self.error, self.queries = result, error, []
        self.search_products = self
        self.price_conversion = PriceConversionService(Rate(rate))

    def execute(self, query, **options):
        self.queries.append((query, options))
        if self.error:
            raise self.error
        return self.result


def products(*amounts, currency="ARS"):
    return [
        Product(id=f"MLA{n}", title=f"Cosa {n}", price=Price(amount, currency), url=f"https://x.test/{n}")
        for n, amount in enumerate(amounts, 1)
    ]


NINE = products(180, 100, 110, 120, 130, 140, 150, 160, 170)


def client(services):
    return create_app(services, clock=lambda: NOON).test_client()


def test_report_orders_and_places_prices():
    found = [*NINE, Product(id="MLA99", title="Sin precio"), Product(id="MLA98", price=Price(1, "USD"))]
    report = build_report(found, PriceConversionService(Rate(1000)), "ARS")
    assert [entry.amount for entry in report.entries][:3] == [100, 110, 120]
    assert (report.entries[-1].amount, report.entries[-1].position) == (None, "")
    assert report.entries[-2].position == "very_high" and report.summary.count == 10
    without_rate = build_report(found, PriceConversionService(Rate(None)), "USD")
    assert without_rate.summary.count == 1 and without_rate.entries[0].product.id == "MLA98"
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
    reading = Reading(ProductSearchResult(products=[*NINE, *products(1, currency="USD")]), NOON)
    page = build_page(SearchForm(text="cosa"), reading, PriceConversionService(Rate(1000)))
    assert (page.currency, page.rate, page.notes, page.plots) == ("ARS", "$ 1.000", [], {})
    assert [row.title for row in page.rows][:2] == ["Cosa 2", "Cosa 3"] and page.rows[-1].title == "Cosa 1"
    ars, usd = page.currencies["ARS"], page.currencies["USD"]
    assert (ars.count, ars.reliable, usd.count) == (10, True, 10)
    last = page.rows[-1].cells
    assert (last["ARS"].amount, last["ARS"].label, last["ARS"].out, last["ARS"].at) == ("$ 1.000", "Muy alto", True, 100)
    assert (last["USD"].amount, last["USD"].order, page.rows[-1].published_in) == ("US$ 1", 9, "USD")
    assert build_page(SearchForm(text="cosa"), reading, PriceConversionService(Rate(1000)), wanted="USD").currency == "USD"


def test_page_without_rate_or_with_few_prices():
    found = [*products(100, 200), *products(5, currency="USD")]
    page = build_page(
        SearchForm(text="cosa"), Reading(ProductSearchResult(products=found), NOON), PriceConversionService(Rate(None))
    )
    assert (page.currencies["ARS"].count, page.currencies["USD"].count, page.rate) == (2, 1, "")
    assert not page.currencies["ARS"].reliable and "cotización" in page.notes[0]
    assert all(not cell.label for row in page.rows for cell in row.cells.values())
    assert page.rows[-1].cells["ARS"].amount == "" and page.rows[-1].published == "US$ 5"
    blocked = ProductSearchResult(products=products(1), pages=2, complete=False, stopped=STOPPED_BLOCKED)
    notes = build_page(SearchForm(text="cosa"), Reading(blocked, NOON), PriceConversionService(Rate(1))).notes
    assert "después de 2 páginas" in notes[0]
    empty = build_page(SearchForm(text="cosa"), Reading(ProductSearchResult(), NOON), PriceConversionService(Rate(1)))
    assert (empty.rows, empty.priced, empty.currency) == ([], False, "ARS")


def test_plot_of_a_real_vehicle_page():
    found = default_reader().parse_listing_page(gzip.decompress(AUTOS.read_bytes()), "").products
    page = build_page(
        SearchForm(text="auto", vertical="autos"),
        Reading(ProductSearchResult(products=found), NOON),
        PriceConversionService(Rate(1000)),
    )
    plot = page.plots[page.currency]
    assert len(plot.points) >= 3 and page.has_years and page.has_km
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
    recent, reading = RecentSearches(limit=2), Reading(ProductSearchResult(), NOON)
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
