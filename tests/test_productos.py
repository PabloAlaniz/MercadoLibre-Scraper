"""Núcleo de productos y vehículos: casos de spec/productos y bordes de los parsers."""

import gzip
import json
from pathlib import Path

import pytest

from mlscraper.productos import InvalidQueryError, NoDataError, Page, Query, item_url, search_url
from mlscraper.productos.chain import DetailChain, ListingChain
from mlscraper.productos.model import MAX_PAGES, PAGE_SIZE, Product
from mlscraper.productos.parsers import (
    HtmlParser,
    JsonLdParser,
    StateParser,
    StreamParser,
    default_listing_reader,
    default_reader,
)
from mlscraper.productos.urls import canonical_url, ids_from_url
from mlscraper.shared.embedded import stream_documents
from mlscraper.shared.records import Paging, Price

SPEC = Path(__file__).resolve().parent.parent / "spec" / "productos"
FIXTURES = json.loads((SPEC / "fixtures.json").read_text(encoding="utf-8"))["fixtures"]
URLS = json.loads((SPEC / "urls.json").read_text(encoding="utf-8"))
LISTING_PARSERS = {"stream": StreamParser()}
DETAIL_PARSERS = {"state": StateParser(), "jsonld": JsonLdParser(), "html": HtmlParser()}


def parse(fixture: dict, parser: str):
    if fixture["kind"] == "listing":
        return LISTING_PARSERS[parser].parse_listing_page(read(fixture["file"]), fixture["url"])
    return DETAIL_PARSERS[parser].parse_detail(read(fixture["file"]), fixture["url"])


def read(name: str) -> bytes:
    raw = (SPEC / "fixtures" / name).read_bytes()
    return gzip.decompress(raw) if name.endswith(".gz") else raw


def expected(fixture: dict, parser: str):
    path = SPEC / "expected" / f"{fixture['file'].removesuffix('.gz').removesuffix('.html')}.{parser}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


CASES = [(fx, name) for fx in FIXTURES for name in (LISTING_PARSERS if fx["kind"] == "listing" else DETAIL_PARSERS)]


@pytest.mark.parametrize(("fixture", "parser"), CASES, ids=[f"{fx['file']}:{name}" for fx, name in CASES])
def test_parser_reads_what_the_spec_expects(fixture, parser):
    want = expected(fixture, parser)
    if want is None:
        with pytest.raises(NoDataError):
            parse(fixture, parser)
        return
    assert parse(fixture, parser).to_dict() == want


def test_every_page_with_results_has_an_expected_file():
    assert sum(expected(fx, name) is not None for fx, name in CASES) == 3 + 2 * 3


def test_default_reader_reads_every_fixture():
    for fixture in [fx for fx in FIXTURES if fx["kind"] == "listing"]:
        want = expected(fixture, "stream")
        if want is None:
            with pytest.raises(NoDataError):
                default_listing_reader().parse_listing_page(read(fixture["file"]), fixture["url"])
        else:
            page = default_listing_reader().parse_listing_page(read(fixture["file"]), fixture["url"])
            assert page.parser == "stream" and not page.fallback
            assert all(p.id and p.title and p.url.startswith("https://") and p.price for p in page.products)


def test_fixtures_cover_the_cases_that_matter():
    listings = [fx for fx in FIXTURES if fx["kind"] == "listing"][:3]
    pages = {fx["file"]: StreamParser().parse_listing_page(read(fx["file"]), fx["url"]) for fx in listings}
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


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"<html></html>",
        stream_page('0:{"optimizedResponse":{"results":"x"}}\n'),
        stream_page('0:{"optimizedResponse":null}\n'),
        stream_page('0:{"otra":{}}\n'),
    ],
    ids=repr,
)
def test_stream_parser_without_results(body):
    with pytest.raises(NoDataError):
        StreamParser().parse_listing_page(body, "")


def test_stream_parser_tolerates_incomplete_cards():
    results = [
        {"polycard": {"metadata": {"id": "MLA123456", "is_pad": "true"}, "components": "x", "pictures": {"pictures": []}}},
        {
            "polycard": {
                "metadata": {"id": "MLA654321", "url": "https://x.test/a"},
                "components": [
                    {"type": "price", "price": {"current_price": {"value": "caro"}, "discount_pct": 0}},
                    {"type": "attributes_list", "attributes_list": {"texts": ["Nafta", "1999", "12.500 km", None]}},
                    {
                        "type": "seller",
                        "seller": {
                            "text": "Por {quien} {icono}",
                            "values": [
                                {"key": "quien", "type": "label", "label": {"text": "Ana"}},
                                {"key": "icono", "type": "icon", "icon": {}},
                            ],
                        },
                    },
                    {"type": "item_condition", "item_condition": {"text": "Reacondicionado"}},
                    {"type": "desconocido"},
                    None,
                ],
            }
        },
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
        "id": "MLA123456",
        "price": {"amount": 10, "currency": "ARS"},
        "km": 0,
    }
    assert Page().to_dict() == {"products": [], "paging": {"total": 0, "pages": 0, "page": 1}}


class FakeParser:
    def __init__(self, name, page=None):
        self.name, self.page = name, page

    def parse_listing_page(self, body, page_url):
        if self.page is None:
            raise NoDataError(self.name)
        return self.page

    parse_detail = parse_listing_page


def test_chain_falls_back_in_order():
    chain = ListingChain([FakeParser("a"), FakeParser("b", Page(parser="b")), FakeParser("c", Page(parser="c"))])
    page = chain.parse_listing_page(b"", "")
    assert (page.parser, page.fallback) == ("b", True)
    assert page.to_dict()["fallback"] is True
    with pytest.raises(NoDataError):
        ListingChain([FakeParser("a")]).parse_listing_page(b"", "")


DETAILS = [fx for fx in FIXTURES if fx["kind"] == "detail" and fx["file"].endswith(".gz")]


@pytest.mark.parametrize("fixture", DETAILS, ids=lambda fx: fx["file"])
def test_detail_chain_leads_with_state_and_parsers_agree(fixture):
    body = read(fixture["file"])
    product = default_reader().parse_detail(body, fixture["url"] + "?tracking=1#x")
    assert (product.parser, product.fallback) == ("state", False)
    assert product.url == fixture["url"] and product.photos and product.description and product.categories
    state, jsonld, html = (p.parse_detail(body, fixture["url"]) for p in DETAIL_PARSERS.values())
    assert state.title == jsonld.title == html.title
    assert state.price == jsonld.price == html.price
    assert state.brand == jsonld.brand == html.brand
    assert state.attributes == html.attributes and state.description == html.description
    assert (state.year, state.km) == (html.year, html.km)
    assert jsonld.photos[0] == state.photos[0] == state.image_url


def test_detail_cases_that_matter():
    catalog, car = (default_reader().parse_detail(read(fx["file"]), fx["url"]) for fx in DETAILS)
    assert (catalog.id, catalog.product_id) == ("MLA4019697760", "MLA76774161")
    assert catalog.official_store and catalog.condition == "nuevo" and catalog.previous_price and catalog.rating
    assert (car.id, car.product_id, car.condition) == ("MLA2446960783", "", "usado")
    assert (car.year, car.km, car.location, car.brand, car.model) == (2015, 128000, "Capital Federal", "Toyota", "Corolla")
    assert car.price.currency == "USD" and car.seller == "Vendedor de ejemplo"


LAYERS = [((), "state"), (("_n.ctx.r=",), "jsonld"), (("_n.ctx.r=", "application/ld+json"), "html")]


@pytest.mark.parametrize(("without", "leader"), LAYERS)
def test_detail_falls_back_layer_by_layer(without, leader):
    fixture = DETAILS[1]
    body = read(fixture["file"]).decode("utf-8")
    for marker in without:
        body = body.replace(marker, "x")
    product = default_reader().parse_detail(body.encode(), fixture["url"])
    assert (product.parser, product.fallback) == (leader, leader != "state")
    assert product.id == "MLA2446960783" and product.price.amount == 13800 and product.brand == "Toyota"
    # lo que el primero no trae lo completan los que siguen
    assert product.description and product.attributes["Kilómetros"] == "128.000 km" and product.year == 2015


@pytest.mark.parametrize("parser", DETAIL_PARSERS.values(), ids=lambda p: p.name)
@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"<html><body><h1>otra cosa</h1></body></html>",
        b'<script>_n.ctx.r={"appProps":{"pageProps":{"initialState":{"id":"","components":{}}}}};</script>',
        b'<script>_n.ctx.r={roto</script><script type="application/ld+json">{roto</script>',
        b'<script type="application/ld+json">{"@type":"Product","name":"Sin id"}</script><h1 class="ui-pdp-title">Sin id</h1>',
        b'<script type="application/ld+json">{"@type":"BreadcrumbList"}</script>',
    ],
    ids=repr,
)
def test_detail_parsers_without_data(parser, body):
    with pytest.raises(NoDataError):
        parser.parse_detail(body, "https://example.com/x")
    with pytest.raises(NoDataError):
        DetailChain([parser]).parse_detail(body, "")


ITEM_URL = "https://articulo.mercadolibre.com.ar/MLA-123456789-algo-_JM"


def test_state_detail_tolerates_incomplete_data():
    url = ITEM_URL
    state = {
        "id": "MLA123456789",
        "components": {
            "header": {"title": " Algo  usado ", "subtitle": "Usado | 3 vendidos", "reviews": {"rating": 4.5, "amount": 0}},
            "price": {"price": {"value": "x"}, "discount_label": {"value": 0}},
            "gallery": {"pictures": [{"id": ""}, None, {"id": "111-MLA1_012026"}]},
            "highlighted_specs_attrs": {
                "components": [
                    None,
                    {
                        "type": "technical_specifications",
                        "specs": [
                            {
                                "attributes": [
                                    {"id": "Marca", "text": "Acme"},
                                    {"id": "Marca", "text": "Otra"},
                                    {"id": 1, "text": "x"},
                                    {"id": "Año", "text": "s/d"},
                                ]
                            }
                        ],
                    },
                ]
            },
            "seller_data": {"components": [{"type": "seller_header", "title": {"text": "Tienda"}}]},
        },
    }
    body = ("<script>_n.ctx.r=" + json.dumps({"appProps": {"pageProps": {"initialState": state}}}) + ";</script>").encode()
    product = StateParser().parse_detail(body, url + "?a=1")
    assert product.to_dict() == {
        "id": "MLA123456789",
        "title": "Algo usado",
        "url": url,
        "seller": "Tienda",
        "condition": "usado",
        "image_url": "https://http2.mlstatic.com/D_NQ_NP_111-MLA1_012026-O.webp",
        "brand": "Acme",
        "photos": ["https://http2.mlstatic.com/D_NQ_NP_111-MLA1_012026-O.webp"],
        "attributes": {"Marca": "Acme", "Año": "s/d"},
        "parser": "state",
    }


def test_jsonld_detail_tolerates_incomplete_data():
    url = ITEM_URL
    ld = {
        "@type": "Product",
        "name": "Algo",
        "sku": "MLA123456789",
        "offers": {"price": "1500.50", "priceCurrency": "ARS"},
        "brand": {"name": "Acme"},
        "image": ["a.webp", 3],
        "aggregateRating": {"ratingValue": 4, "ratingCount": 0},
    }
    product = JsonLdParser().parse_detail(f'<script type="application/ld+json">{json.dumps(ld)}</script>'.encode(), url)
    assert (product.id, product.price.amount, product.brand) == ("MLA123456789", 1500.5, "Acme")
    assert (product.photos, product.rating) == (["a.webp"], None)


def test_html_detail_tolerates_incomplete_data():
    url = ITEM_URL
    page = f'<link rel="canonical" href="{url}"><h1 class="ui-pdp-title">Algo</h1><meta itemprop="price" content="caro">'
    product = HtmlParser().parse_detail(page.encode(), "")
    assert (product.id, product.price, product.condition, product.attributes) == ("MLA123456789", None, "", {})


def test_ids_and_canonical_urls():
    assert ids_from_url("https://auto.mercadolibre.com.ar/MLA-2446960783-toyota-_JM?x=1#y") == ("MLA2446960783", "")
    assert ids_from_url("https://www.mercadolibre.com.ar/notebook/p/MLA76774161") == ("", "MLA76774161")
    assert ids_from_url("https://www.mercadolibre.com.ar/algo/up/MLAU123456789") == ("", "")
    assert ids_from_url("https://example.com/MLA-2446960783-x-_JM") == ("", "")
    assert canonical_url("http://Auto.MercadoLibre.com.ar/x?a=1#b") == "https://auto.mercadolibre.com.ar/x"
    for bad in ("", None, "ftp://www.mercadolibre.com.ar/x", "https://mercadolibre.com.ar.evil.test/x", "no es una url"):
        assert canonical_url(bad) == ""


def test_detail_chain_merges_attributes_and_keeps_flags():
    first = Product(id="MLA1", attributes={"Marca": "A"}, parser="a")
    second = Product(id="MLA2", title="T", attributes={"Marca": "B", "Color": "Rojo"}, official_store=True, parser="b")

    class Fixed:
        def __init__(self, product):
            self.name, self.product = product.parser, product

        def parse_detail(self, body, page_url):
            return self.product

    out = DetailChain([FakeParser("x"), Fixed(first), Fixed(second)]).parse_detail(b"", "")
    assert (out.id, out.title, out.parser, out.fallback, out.official_store) == ("MLA1", "T", "a", True, False)
    assert out.attributes == {"Marca": "A", "Color": "Rojo"}
