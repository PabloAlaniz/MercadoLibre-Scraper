"""El dashboard frente a texto hostil y a pedidos que no vienen de esta computadora."""

import csv
import io
from html.parser import HTMLParser

import pytest

from mlscraper.application.use_cases.search_products import ProductSearchResult
from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter
from mlscraper.interfaces.dashboard.app import CONTENT_POLICY
from mlscraper.productos import Price, Product
from mlscraper.shared.spreadsheet import safe_cell, safe_rows
from tests.doubles import NINE, Services, client, history

HOSTILE = "\"><script>alert(1)</script><img src=x onerror=alert(2)> 'comilla'"
FORMULAS = ['=HYPERLINK("http://x.test")', "+1+1", "-2+3", "@SUM(1)", "\tcmd", "\rcmd"]


@pytest.mark.parametrize("path", ["/", "/?q=cosa", "/exportar.csv?q=cosa", "/static/guia.css", "/static/guia.js", "/no-existe"])
def test_every_answer_carries_the_security_headers(path):
    web = client(Services(ProductSearchResult(products=NINE)))
    web.get("/?q=cosa")
    with web.get(path) as response:  # un estático queda abierto hasta cerrarlo
        headers = response.headers
    assert headers["Content-Security-Policy"] == CONTENT_POLICY
    assert (headers["X-Content-Type-Options"], headers["Referrer-Policy"]) == ("nosniff", "no-referrer")


def test_the_policy_allows_only_what_the_page_uses():
    policy = dict(part.strip().split(" ", 1) for part in CONTENT_POLICY.split(";"))
    assert policy == {
        "default-src": "'none'",
        "style-src": "'self'",
        "script-src": "'self'",
        "img-src": "'self'",
        "form-action": "'self'",
        "base-uri": "'none'",
        "frame-ancestors": "'none'",
    }


@pytest.mark.parametrize("host", ["127.0.0.1:5003", "localhost:5003", "localhost"])
def test_requests_from_this_machine_are_answered(host):
    assert client(Services()).get("/", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("host", ["evil.test", "evil.test:5003", "127.0.0.1.evil.test", "192.168.0.10:5003", "[::1]:5003"])
def test_requests_under_another_host_name_are_refused(host):
    web = client(Services(ProductSearchResult(products=NINE)))
    assert web.get("/", headers={"Host": host}).status_code == 400
    assert web.get("/exportar.csv?q=cosa", headers={"Host": host}).status_code == 400


class Markup(HTMLParser):
    """Las etiquetas y los atributos que un navegador vería en la página."""

    def __init__(self):
        super().__init__()
        self.tags, self.attributes, self.scripts = set(), set(), []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.attributes.update(name for name, _ in attrs)
        if tag == "script":
            self.scripts.append(dict(attrs).get("src"))


def assert_no_injected_markup(text):
    """El texto hostil no abrió etiquetas ni agregó atributos: la página tiene
    solo su propio script y ningún manejador de eventos."""
    seen = Markup()
    seen.feed(text)
    assert seen.scripts == ["/static/guia.js"] and "img" not in seen.tags
    assert not {name for name in seen.attributes if name.startswith("on")}


def hostile_cars():
    """Autos con texto hostil en todo lo que viene del sitio."""
    return [
        Product(
            id=f"MLA{n}",
            title=f"{HOSTILE} {n}",
            url=f'https://x.test/{n}?a="><script>alert(3)</script>',
            price=Price(10_000 + n * 500, "USD"),
            seller=HOSTILE,
            location=HOSTILE,
            condition=HOSTILE,
            year=2015 + n,
            km=50_000 + n * 1000,
        )
        for n in range(1, 9)
    ]


def test_text_from_the_site_never_becomes_markup():
    services = Services(ProductSearchResult(products=hostile_cars()))
    memory = history()
    web = client(services, memory)
    web.get("/?q=cosa&vertical=autos")
    # La segunda lectura pierde dos autos: aparecen en «Ya no aparecen».
    services.result = ProductSearchResult(products=hostile_cars()[2:])
    text = web.get("/?q=cosa&vertical=autos&releer=1", follow_redirects=True).text
    assert "Ya no aparecen (2)" in text and "data-tip=" in text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text
    assert_no_injected_markup(text)


def test_a_search_text_with_markup_is_shown_as_text():
    web = client(Services(ProductSearchResult(products=NINE)))
    text = web.get("/", query_string={"q": HOSTILE}).text
    assert "&lt;script&gt;" in text
    assert_no_injected_markup(text)


def test_the_next_search_keeps_the_currency_that_was_chosen():
    web = client(Services(ProductSearchResult(products=NINE)))
    field = '<input type="hidden" name="moneda"'
    assert f'{field} value="USD" data-currency-field>' in web.get("/?q=cosa&moneda=USD").text
    assert f'{field} value="" data-currency-field disabled>' in web.get("/?q=cosa").text


@pytest.mark.parametrize("text", FORMULAS)
def test_text_a_spreadsheet_would_run_is_written_as_text(text):
    assert safe_cell(text) == "'" + text


@pytest.mark.parametrize("value", ["Notebook", "a=b", "", 0, -5, -5.5, 1200.0, None, True])
def test_other_cells_are_left_alone(value):
    assert safe_cell(value) is value
    assert safe_rows([{"x": value}]) == [{"x": value}]


def test_exports_do_not_carry_formulas(tmp_path):
    found = [Product(id=f"MLA{n}", title=text, seller="@SUM(1)", price=Price(-5 + n, "ARS")) for n, text in enumerate(FORMULAS)]
    web = client(Services(ProductSearchResult(products=found)))
    web.get("/?q=cosa")
    rows = list(csv.DictReader(io.StringIO(web.get("/exportar.csv?q=cosa").data.decode("utf-8-sig"))))
    assert [row["title"] for row in rows] == ["'" + text for text in FORMULAS]
    assert {row["seller"] for row in rows} == {"'@SUM(1)"} and rows[0]["price"].startswith("-5")

    CsvProductExporter(str(tmp_path), ";").export([{"title": text, "price": -5} for text in FORMULAS], "cosa")
    with (tmp_path / "cosa.csv").open(newline="", encoding="utf-8") as saved:
        kept = list(csv.DictReader(saved, delimiter=";"))
    assert [row["title"] for row in kept] == ["'" + text for text in FORMULAS] and {row["price"] for row in kept} == {"-5"}
