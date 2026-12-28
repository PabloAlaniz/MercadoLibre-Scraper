"""Productos y vehículos fuera del núcleo: casos de uso, servicios, composición, CLI y presenter."""

import gzip
import json
from pathlib import Path

import pytest

from mlscraper import bootstrap
from mlscraper.application.ports import PageFetchError
from mlscraper.application.services.paced_fetcher import PacedFetcher
from mlscraper.application.services.page_walker import walk_pages
from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.services.product_rows import COLUMNS, product_row, product_rows
from mlscraper.application.use_cases.get_product_detail import GetProductDetailUseCase
from mlscraper.application.use_cases.search_products import SearchProductsUseCase
from mlscraper.interfaces.cli import productos as cli
from mlscraper.interfaces.dashboard.presenter import DashPresenter
from mlscraper.productos import BlockedError, InvalidQueryError, Page, Paging, Price, Product, Query
from mlscraper.productos.parsers import default_reader
from mlscraper.shared.pace import Pace, pace_profile

SPEC = Path(__file__).resolve().parent.parent / "spec" / "productos" / "fixtures"


def fixture(name: str) -> bytes:
    return gzip.decompress((SPEC / name).read_bytes())


class FakeFetcher:
    """Devuelve lo que se le cargó por URL; un BaseException cargado se lanza."""

    def __init__(self, pages=None, default=b""):
        self.pages, self.default, self.urls = pages or {}, default, []

    def fetch(self, url: str) -> bytes:
        self.urls.append(url)
        answer = self.pages.get(url, self.default)
        if isinstance(answer, BaseException):
            raise answer
        return answer


class FakeReader:
    """Páginas de dos productos; `pages` es el total que informa cada una."""

    def __init__(self, pages=3, empty_from=99):
        self.pages, self.empty_from, self.calls = pages, empty_from, 0

    def parse_listing_page(self, body, url):
        self.calls += 1
        n = self.calls
        products = [] if n >= self.empty_from else [Product(id=f"MLA10000{n}"), Product(id=f"MLA10000{n + 1}")]
        return Page(products=products, paging=Paging(total=6, pages=self.pages, page=n))

    def parse_detail(self, body, url):
        return Product(id="MLA123456", url=url)


class FakeRate:
    def __init__(self, rate):
        self.rate, self.calls = rate, 0

    def get_usd_to_ars_rate(self):
        self.calls += 1
        return self.rate


def test_search_walks_pages_and_drops_repeats():
    fetcher = FakeFetcher()
    result = SearchProductsUseCase(fetcher, FakeReader(pages=3)).execute(Query("notebook gamer"), max_pages=5)
    assert [p.id for p in result.products] == ["MLA100001", "MLA100002", "MLA100003", "MLA100004"]
    assert (result.pages, result.complete, result.stopped) == (3, True, "")
    assert fetcher.urls == [
        "https://listado.mercadolibre.com.ar/notebook-gamer_NoIndex_True",
        "https://listado.mercadolibre.com.ar/notebook-gamer_Desde_49_NoIndex_True",
        "https://listado.mercadolibre.com.ar/notebook-gamer_Desde_97_NoIndex_True",
    ]


def test_search_limits():
    search = lambda **kw: SearchProductsUseCase(FakeFetcher(), FakeReader(pages=9), **kw)  # noqa: E731
    assert search().execute(Query("x")).pages == 1
    assert len(search().execute(Query("x"), max_pages=9, max_items=3).products) == 3
    assert search().execute(Query("x"), max_pages=9, max_items=3).pages == 2
    capped = search(page_cap=2).execute(Query("x"), max_pages=5)
    assert (capped.pages, capped.complete, capped.stopped) == (2, False, "page_cap")
    assert search(page_cap=2).execute(Query("x"), max_pages=2).complete
    assert SearchProductsUseCase(FakeFetcher(), FakeReader(empty_from=2)).execute(Query("x"), max_pages=5).pages == 2
    with pytest.raises(ValueError, match="max_pages"):
        search().execute(Query("x"), max_pages=0)
    with pytest.raises(ValueError, match="page_cap"):
        search(page_cap=-1)
    with pytest.raises(InvalidQueryError):
        search().execute(Query(""))


def test_search_keeps_what_it_read_when_blocked():
    second = "https://listado.mercadolibre.com.ar/x_Desde_49_NoIndex_True"
    result = SearchProductsUseCase(FakeFetcher({second: BlockedError("bloqueo")}), FakeReader()).execute(Query("x"), max_pages=3)
    assert (len(result.products), result.pages, result.complete, result.stopped) == (2, 1, False, "blocked")


def test_search_reads_a_real_page_at_a_pace():
    waits = []
    fetcher = PacedFetcher(
        FakeFetcher(default=fixture("listing_autos_toyota_corolla_p1_2026-12-28.html.gz")),
        pace_profile("normal"),
        sleep=waits.append,
        rnd=lambda: 0.0,
    )
    result = SearchProductsUseCase(fetcher, default_reader(), page_cap=1).execute(Query("toyota corolla", vertical="autos"), 3)
    assert len(result.products) == 8 and all(p.year and p.price for p in result.products)
    assert (result.stopped, waits) == ("page_cap", [])


def test_walk_pages_reads_generic_items():
    walk = walk_pages(FakeFetcher(), lambda n: f"u{n}", lambda body, url: ([Product(id=url)], 2), max_pages=4)
    assert ([i.id for i in walk.items], walk.pages, walk.complete) == (["u1", "u2"], 2, True)


def test_detail_accepts_url_or_id():
    fetcher = FakeFetcher()
    use_case = GetProductDetailUseCase(fetcher, FakeReader())
    url = "https://auto.mercadolibre.com.ar/MLA-2446960783-toyota-_JM"
    assert use_case.execute(f" {url}?tracking=1#x ").url == url
    assert use_case.execute("MLA2446960783").url == "https://articulo.mercadolibre.com.ar/MLA-2446960783-_JM"
    assert fetcher.urls == [url, "https://articulo.mercadolibre.com.ar/MLA-2446960783-_JM"]
    for bad in ("", "MLB123", "https://example.com/MLA-2446960783-x-_JM", "notebook/gamer"):
        with pytest.raises(InvalidQueryError):
            use_case.execute(bad)
    real = GetProductDetailUseCase(FakeFetcher(default=fixture("detail_MLA2446960783_2026-12-28.html.gz")), default_reader())
    assert real.execute(url).km == 128000


def test_price_conversion():
    provider = FakeRate(1000)
    service = PriceConversionService(provider)
    assert service.both(Price(1500000, "ARS")) == (1500000, 1500.0)
    assert service.both(Price(13800, "USD")) == (13800000, 13800)
    assert service.both(Price(10, "BRL")) == (None, None) and service.both(None) == (None, None)
    assert provider.calls == 1
    for missing in (None, 0, -5, "mil"):
        without = PriceConversionService(FakeRate(missing))
        assert without.both(Price(1000, "ARS")) == (1000, None)
        assert without.both(Price(10, "USD")) == (None, 10)


def test_product_rows():
    car = Product(id="MLA1", title="Auto", price=Price(10, "USD"), year=2015, km=0, location="CABA", url="https://x.test/a")
    row = product_row(car, PriceConversionService(FakeRate(1000)))
    assert tuple(row) == COLUMNS
    assert (row["price"], row["currency"], row["price_ars"], row["price_usd"], row["km"]) == (10, "USD", 10000, 10, 0)
    bare = product_rows([Product(id="MLA2")])[0]
    assert (bare["price"], bare["currency"], bare["price_ars"]) == (None, "", None)


def test_presenter_shows_only_columns_with_data():
    presenter = DashPresenter(PriceConversionService(FakeRate(None)))
    assert presenter.table([]) == ([], [])
    rows, columns = presenter.table(
        [
            Product(id="MLA1", title="Notebook", price=Price(100, "ARS"), url="https://x.test/a"),
            Product(id="MLA2", title="Otra"),
        ]
    )
    assert [c["id"] for c in columns] == ["title", "price", "currency", "price_ars", "link"]
    assert columns[-1]["presentation"] == "markdown"
    assert (rows[0]["link"], rows[1]["link"]) == ("[Ver](https://x.test/a)", "")
    assert not presenter.has_vehicles(rows)
    assert presenter.has_vehicles(presenter.table([Product(id="MLA3", year=2015, km=0)])[0])


def test_composition_root():
    services = bootstrap.create_product_services()
    fetcher = services.search_products.fetcher
    assert fetcher is services.get_product_detail.fetcher and isinstance(fetcher, PacedFetcher)
    assert services.search_products.reader is services.get_product_detail.reader
    assert (fetcher.pace, fetcher._warm_up_url) == (pace_profile("normal"), "https://www.mercadolibre.com.ar/")
    cautious = bootstrap.create_product_services(pace=pace_profile("cauto"), warm_up=False)
    assert (cautious.search_products.page_cap, cautious.search_products.fetcher._warm_up_url) == (20, "")
    assert services.exporter is not None and services.price_conversion is not None


class FakeServices:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.exported, self.queries = result, error, [], []
        self.search_products = self.get_product_detail = self
        self.exporter = self

    def execute(self, query, **options):
        self.queries.append((query, options))
        if self.error:
            raise self.error
        return self.result

    def export(self, rows, name):
        self.exported.append((rows, name))


def run_cli(monkeypatch, capsys, args, services):
    received = {}

    def create(pace=None, notify=None, warm_up=True):
        received.update(pace=pace, warm_up=warm_up)
        return services

    monkeypatch.setattr(cli, "create_product_services", create)
    code = cli.main(args)
    out, err = capsys.readouterr()
    return code, [json.loads(line) for line in out.splitlines()], err, received


def test_cli_search(monkeypatch, capsys):
    from mlscraper.application.use_cases.search_products import ProductSearchResult

    services = FakeServices(ProductSearchResult(products=[Product(id="MLA1", title="Notebook")], pages=1))
    args = [
        "Notebook Gamer",
        "--condition",
        "usado",
        "--sort",
        "price_asc",
        "--pages",
        "2",
        "--limit",
        "5",
        "--csv",
        "--pace",
        "cauto",
        "--min-delay",
        "10",
        "--no-warm-up",
    ]
    code, lines, err, received = run_cli(monkeypatch, capsys, args, services)
    assert (code, lines, err) == (0, [{"id": "MLA1", "title": "Notebook"}], "")
    assert services.queries == [(Query("Notebook Gamer", condition="usado", sort="price_asc"), {"max_pages": 2, "max_items": 5})]
    assert services.exported[0][1] == "notebook-gamer" and services.exported[0][0][0]["id"] == "MLA1"
    assert (received["pace"].min_delay, received["warm_up"]) == (10, False)


def test_cli_exit_codes(monkeypatch, capsys):
    from mlscraper.application.use_cases.search_products import ProductSearchResult

    blocked = ProductSearchResult(products=[Product(id="MLA1")], pages=1, complete=False, stopped="blocked")
    code, lines, err, _ = run_cli(monkeypatch, capsys, ["x"], FakeServices(blocked))
    assert (code, len(lines)) == (3, 1) and "bloqueó" in err
    capped = ProductSearchResult(pages=1, complete=False, stopped="page_cap")
    code, _, err, _ = run_cli(monkeypatch, capsys, ["x"], FakeServices(capped))
    assert code == 0 and "corta en 1" in err
    for error, want in [(BlockedError("b"), 3), (InvalidQueryError("q"), 1), (PageFetchError("red"), 1)]:
        code, lines, err, _ = run_cli(monkeypatch, capsys, ["x"], FakeServices(error=error))
        assert (code, lines) == (want, []) and err.startswith("error:")
    assert run_cli(monkeypatch, capsys, [], FakeServices())[0] == 1
    assert run_cli(monkeypatch, capsys, ["x", "--pace", "turbo"], FakeServices())[0] == 1
    code, lines, _, _ = run_cli(monkeypatch, capsys, ["--detail", "MLA123456"], FakeServices(Product(id="MLA123456")))
    assert (code, lines) == (0, [{"id": "MLA123456"}])


def test_paced_fetcher_takes_any_pace():
    assert PacedFetcher(FakeFetcher(), Pace()).fetch("u") == b""


def test_chain_says_why_each_layer_failed(caplog):
    from mlscraper.productos import NoDataError
    from mlscraper.shared.chain import first_reading, merged_reading

    class Layer:
        def __init__(self, name, answer):
            self.name, self.answer = name, answer

        def read(self):
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer

    layers = [Layer("a", NoDataError("sin estado")), Layer("b", KeyError("roto"))]
    with pytest.raises(NoDataError, match=r"la ficha \(a: sin estado; b: KeyError: 'roto'\)"):
        first_reading(layers, Layer.read, what="la ficha")
    assert "el parser b falló" in caplog.text and "el parser a" not in caplog.text
    with pytest.raises(NoDataError, match=r"ningún parser reconoció la página$"):
        first_reading([], Layer.read, what="la página")

    first, second = Product(id="MLA1"), Product(id="MLA2", title="Otro")
    layers = [Layer("a", KeyError("roto")), Layer("b", first), Layer("c", second)]
    merged = merged_reading(layers, Layer.read, fill=lambda dst, src: setattr(dst, "title", src.title), what="la ficha")
    assert merged is first and (merged.title, merged.fallback) == ("Otro", True)


def test_csv_export_failure_is_reported(monkeypatch, capsys, tmp_path):
    from mlscraper.application.ports import ExportError
    from mlscraper.application.use_cases.search_products import ProductSearchResult
    from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

    blocker = tmp_path / "data"
    blocker.write_text("no es una carpeta")
    with pytest.raises(ExportError, match="no se pudo guardar"):
        CsvProductExporter(str(blocker), ";").export([{"id": "MLA1"}], "x")

    services = FakeServices(ProductSearchResult(products=[Product(id="MLA1")], pages=1))
    services.export = lambda rows, name: (_ for _ in ()).throw(ExportError("disco lleno"))
    code, lines, err, _ = run_cli(monkeypatch, capsys, ["x", "--csv"], services)
    assert (code, lines, err) == (1, [{"id": "MLA1"}], "error: disco lleno\n")
