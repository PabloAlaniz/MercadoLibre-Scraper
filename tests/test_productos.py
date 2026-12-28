"""Núcleo de productos y vehículos: casos de spec/productos y bordes de los parsers."""
import gzip
import json
from pathlib import Path

import pytest

from mlscraper.productos import InvalidQueryError, NoDataError, Page, Query, item_url, search_url
from mlscraper.productos.chain import ListingChain
from mlscraper.productos.model import MAX_PAGES, PAGE_SIZE, Product
from mlscraper.productos.parsers import StreamParser, default_listing_reader
from mlscraper.shared.embedded import stream_documents
from mlscraper.shared.records import Paging, Price

SPEC = Path(__file__).resolve().parent.parent / "spec" / "productos"
FIXTURES = json.loads((SPEC / "fixtures.json").read_text(encoding="utf-8"))["fixtures"]
URLS = json.loads((SPEC / "urls.json").read_text(encoding="utf-8"))
PARSERS = {"stream": StreamParser()}


def read(name: str) -> bytes:
    raw = (SPEC / "fixtures" / name).read_bytes()
    return gzip.decompress(raw) if name.endswith(".gz") else raw


def expected(fixture: dict, parser: str):
    path = SPEC / "expected" / f"{fixture['file'].removesuffix('.gz').removesuffix('.html')}.{parser}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


CASES = [(fx, name) for fx in FIXTURES for name in PARSERS]


@pytest.mark.parametrize("fixture,parser", CASES, ids=[f"{fx['file']}:{name}" for fx, name in CASES])
def test_parser_reads_what_the_spec_expects(fixture, parser):
    want = expected(fixture, parser)
    if want is None:
        with pytest.raises(NoDataError):
            PARSERS[parser].parse_listing_page(read(fixture["file"]), fixture["url"])
        return
    assert PARSERS[parser].parse_listing_page(read(fixture["file"]), fixture["url"]).to_dict() == want


def test_every_page_with_results_has_an_expected_file():
    assert sum(expected(fx, name) is not None for fx, name in CASES) == 3


def test_default_reader_reads_every_fixture():
    for fixture in FIXTURES:
        want = expected(fixture, "stream")
        if want is None:
            with pytest.raises(NoDataError):
                default_listing_reader().parse_listing_page(read(fixture["file"]), fixture["url"])
        else:
            page = default_listing_reader().parse_listing_page(read(fixture["file"]), fixture["url"])
            assert page.parser == "stream" and not page.fallback
            assert all(p.id and p.title and p.url.startswith("https://") and p.price for p in page.products)


def test_fixtures_cover_the_cases_that_matter():
    pages = {fx["file"]: StreamParser().parse_listing_page(read(fx["file"]), fx["url"]) for fx in FIXTURES[:3]}
    new, used, cars = pages.values()
    assert any(p.sponsored for p in new.products) and any(not p.sponsored for p in new.products)
    assert all("click1" not in p.url for p in new.products)
    assert any(p.previous_price and p.discount_pct for p in new.products)
    assert any(p.official_store for p in new.products) and any(p.free_shipping for p in new.products)
    assert {p.condition for p in used.products} == {"usado"}
    assert all(p.year and p.km is not None and p.location for p in cars.products)
    assert {p.price.currency for p in cars.products} <= {"ARS", "USD"}


@pytest.mark.parametrize("case", URLS["search"], ids=lambda c: c["url"])
def test_search_url(case):
    assert search_url(Query(**case["query"]), case["page"]) == case["url"]


@pytest.mark.parametrize("case", URLS["invalid"], ids=lambda c: json.dumps(c, ensure_ascii=False))
def test_search_url_rejects(case):
    with pytest.raises(InvalidQueryError):
        search_url(Query(**case["query"]), case["page"])


def test_item_urls_and_constants():
    assert (URLS["page_size"], URLS["max_pages"]) == (PAGE_SIZE, MAX_PAGES)
    for case in URLS["items"]:
        assert item_url(case["id"], case["product_id"]) == case["url"]
    for bad in URLS["invalid_items"]:
        with pytest.raises(InvalidQueryError):
            item_url(bad)


def stream_page(*lines: str) -> bytes:
    return ("<script>" + "".join(f'_n.ctx.s["nr"].q({json.dumps(line)});' for line in lines) + "</script>").encode()


def test_stream_documents_reads_the_site_serialization():
    body = stream_page(
        '{"a":u,"b":@12,"c":$0,"d":NaN,"e":true,"f":[u,1.5e3,"u"],"g":"dice \\"u\\" y @3"}\n',
        '0:{"x":1}\n7:{"y":null}\n',
        "3:[1,2]\n",
        "0:{roto\n",
    )
    assert list(stream_documents(body)) == [
        {"a": None, "b": None, "c": None, "d": None, "e": True, "f": [None, 1500.0, "u"], "g": 'dice "u" y @3'},
        {"x": 1},
        {"y": None},
    ]
    assert list(stream_documents(b'_n.ctx.s["nr"].q(roto);_n.ctx.s["nr"].q(5);')) == []
    assert list(stream_documents(None)) == []


@pytest.mark.parametrize("body", [
    b"",
    b"<html></html>",
    stream_page('0:{"optimizedResponse":{"results":"x"}}\n'),
    stream_page('0:{"optimizedResponse":null}\n'),
    stream_page('0:{"otra":{}}\n'),
])
def test_stream_parser_without_results(body):
    with pytest.raises(NoDataError):
        StreamParser().parse_listing_page(body, "")


def test_stream_parser_tolerates_incomplete_cards():
    results = [
        {"polycard": {"metadata": {"id": "MLA123456", "is_pad": "true"}, "components": "x", "pictures": {"pictures": []}}},
        {"polycard": {"metadata": {"id": "MLA654321", "url": "https://x.test/a"}, "components": [
            {"type": "price", "price": {"current_price": {"value": "caro"}, "discount_pct": 0}},
            {"type": "attributes_list", "attributes_list": {"texts": ["Nafta", "1999", "12.500 km", None]}},
            {"type": "seller", "seller": {"text": "Por {quien} {icono}", "values": [
                {"key": "quien", "type": "label", "label": {"text": "Ana"}}, {"key": "icono", "type": "icon", "icon": {}}]}},
            {"type": "item_condition", "item_condition": {"text": "Reacondicionado"}},
            {"type": "desconocido"}, None,
        ]}},
        {"polycard": {"metadata": {"id": "", "url": "x"}}},
        {"polycard": {"metadata": "x"}},
        {"id": "FILTER_INTERVENTION"},
        None,
    ]
    response = {"results": results, "pagination": {"page_count": 99, "selected_page": "2"}}
    body = stream_page(json.dumps({"optimizedResponse": response}))
    page = StreamParser().parse_listing_page(body, "")
    assert page.paging == Paging(total=0, pages=MAX_PAGES, page=1)
    first, second = page.products
    assert first == Product(id="MLA123456", sponsored=True, url="https://articulo.mercadolibre.com.ar/MLA-123456-_JM")
    assert second == Product(id="MLA654321", url="https://x.test/a", seller="Por Ana", year=1999, km=12500)


def test_product_to_dict_leaves_out_what_is_empty():
    assert Product(id="MLA123456", km=0, price=Price(10, "ARS")).to_dict() == {
        "id": "MLA123456", "price": {"amount": 10, "currency": "ARS"}, "km": 0}
    assert Page().to_dict() == {"products": [], "paging": {"total": 0, "pages": 0, "page": 1}}


class FakeParser:
    def __init__(self, name, page=None):
        self.name, self.page = name, page

    def parse_listing_page(self, body, page_url):
        if self.page is None:
            raise NoDataError(self.name)
        return self.page


def test_chain_falls_back_in_order():
    chain = ListingChain([FakeParser("a"), FakeParser("b", Page(parser="b")), FakeParser("c", Page(parser="c"))])
    page = chain.parse_listing_page(b"", "")
    assert (page.parser, page.fallback) == ("b", True)
    assert page.to_dict()["fallback"] is True
    with pytest.raises(NoDataError):
        ListingChain([FakeParser("a")]).parse_listing_page(b"", "")
