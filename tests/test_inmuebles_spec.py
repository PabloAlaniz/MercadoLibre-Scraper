"""El núcleo de inmuebles contra las pruebas compartidas con Go (spec/inmuebles)."""

import gzip
import json
import re
from pathlib import Path

import pytest

from mlscraper.inmuebles import (
    DEFAULT_PACE,
    MAX_PAGES,
    PAGE_SIZE,
    InvalidPaceError,
    InvalidQueryError,
    NoDataError,
    NotListingError,
    Pace,
    Query,
    detail_url,
    is_site_url,
    is_verification_url,
    listing_id,
    locations,
    pace_profile,
    pace_profiles,
    search_operation,
    search_page_url,
    search_url,
    search_url_with_sort,
)
from mlscraper.inmuebles.parsers import HtmlParser, JsonLdParser, StateParser, default_reader

SPEC = Path(__file__).resolve().parent.parent / "spec" / "inmuebles"
FIXTURES = json.loads((SPEC / "fixtures.json").read_text(encoding="utf-8"))["fixtures"]
URLS = json.loads((SPEC / "urls.json").read_text(encoding="utf-8"))
PACE = json.loads((SPEC / "pace.json").read_text(encoding="utf-8"))

LISTING_PARSERS = {"state": StateParser(), "jsonld": JsonLdParser(), "html": HtmlParser()}
DETAIL_PARSERS = {"state": StateParser(), "jsonld": JsonLdParser(), "html": HtmlParser()}


def body(name: str) -> bytes:
    raw = (SPEC / "fixtures" / name).read_bytes()
    return gzip.decompress(raw) if name.endswith(".gz") else raw


def expected(fixture: dict, parser: str) -> dict:
    name = re.sub(r"\.html(\.gz)?$", "", fixture["file"]) + f".{parser}.json"
    want = json.loads((SPEC / "expected" / name).read_text(encoding="utf-8"))
    if want.get("fallback") is False:
        del want["fallback"]
    return want


def check(fixture: dict, parser: str, call):
    want = expected(fixture, parser)
    if want.get("error") == "no_data":
        with pytest.raises(NoDataError):
            call()
        return None
    result = call()
    assert result.to_dict() == want
    return result


def of_kind(kind: str) -> list:
    return [f for f in FIXTURES if f["kind"] == kind]


@pytest.mark.parametrize("fixture", of_kind("listing"), ids=lambda f: f["file"])
@pytest.mark.parametrize("parser", sorted(LISTING_PARSERS))
def test_listing_parser(fixture, parser):
    assert LISTING_PARSERS[parser].name == parser
    check(fixture, parser, lambda: LISTING_PARSERS[parser].parse_listing_page(body(fixture["file"]), fixture["url"]))


@pytest.mark.parametrize("fixture", of_kind("listing"), ids=lambda f: f["file"])
def test_listing_chain(fixture):
    page = check(fixture, "chain", lambda: default_reader().parse_listing_page(body(fixture["file"]), fixture["url"]))
    if page is None:
        return
    # Garantías de la especificación (sección 6).
    ids = [listing.id for listing in page.listings]
    assert len(set(ids)) == len(ids) <= PAGE_SIZE
    assert all(listing_id(listing.url) == listing.id for listing in page.listings)
    assert page.paging.total >= len(ids) and page.paging.pages >= 1 and page.paging.page >= 1


@pytest.mark.parametrize("fixture", of_kind("detail"), ids=lambda f: f["file"])
@pytest.mark.parametrize("parser", sorted(DETAIL_PARSERS))
def test_detail_parser(fixture, parser):
    check(fixture, parser, lambda: DETAIL_PARSERS[parser].parse_detail(body(fixture["file"]), fixture["url"]))


@pytest.mark.parametrize("fixture", of_kind("detail"), ids=lambda f: f["file"])
def test_detail_chain(fixture):
    check(fixture, "chain", lambda: default_reader().parse_detail(body(fixture["file"]), fixture["url"]))


@pytest.mark.parametrize("fixture", [f for f in FIXTURES if f["file"].endswith(".gz")], ids=lambda f: f["file"])
def test_fallback_without_state(fixture):
    """Sin el estado embebido responde la capa siguiente, y lo avisa."""
    broken = body(fixture["file"]).replace(b"_n.ctx.r=", b"_n.ctx.x=")
    reader = default_reader()
    if fixture["kind"] == "listing":
        page = reader.parse_listing_page(broken, fixture["url"])
        assert (page.parser, page.fallback, len(page.listings)) == ("jsonld", True, PAGE_SIZE)
        return
    listing = reader.parse_detail(broken, fixture["url"])
    assert (listing.parser, listing.fallback) == ("jsonld", True)
    # Lo que el JSON-LD no trae lo completa el HTML.
    assert listing.features.rooms is not None and listing.description
    assert listing.location.lat is not None and listing.price is not None


@pytest.mark.parametrize(
    "fixture", [f for f in FIXTURES if f["kind"] == "listing" and f["file"].endswith(".gz")], ids=lambda f: f["file"]
)
def test_fallback_to_html(fixture):
    """Sin el estado ni el JSON-LD, el listado se lee de las tarjetas, con los
    mismos avisos que da el estado."""
    full = body(fixture["file"])
    want = StateParser().parse_listing_page(full, fixture["url"])
    broken = full.replace(b"_n.ctx.r=", b"_n.ctx.x=").replace(b"application/ld+json", b"application/x-nada")
    page = default_reader().parse_listing_page(broken, fixture["url"])
    assert (page.parser, page.fallback, page.paging) == ("html", True, want.paging)

    def comparable(listing):
        data = listing.to_dict()
        data.pop("parser")
        return data

    assert [comparable(item) for item in page.listings] == [comparable(item) for item in want.listings]


def test_pages_cap():
    """El total puede ser enorme, pero el sitio muestra MAX_PAGES."""
    card = b'<div class="poly-card"><a class="poly-component__title" href="https://casa.mercadolibre.com.ar/MLA-2293165695-x-_JM">Casa</a></div>'
    data = b'<span class="ui-search-search-result__quantity-results">506.012 resultados</span>' + card
    paging = HtmlParser().parse_listing_page(data, "").paging
    assert (paging.total, paging.pages, paging.page) == (506012, MAX_PAGES, 1)


TOLERANCE = json.loads((SPEC / "tolerance.json").read_text(encoding="utf-8"))
DETAIL_URL = "https://departamento.mercadolibre.com.ar/MLA-1000000001-x-_JM"


@pytest.mark.parametrize("data", TOLERANCE["garbage"])
def test_garbage_never_crashes(data):
    reader = default_reader()
    try:
        page = reader.parse_listing_page(data.encode(), "https://inmuebles.mercadolibre.com.ar/alquiler/")
    except NoDataError:
        pass
    else:
        assert page.listings == []
    with pytest.raises(NoDataError):
        reader.parse_detail(data.encode(), "https://inmuebles.mercadolibre.com.ar/alquiler/")


@pytest.mark.parametrize("case", TOLERANCE["listing"], ids=lambda c: c["name"])
def test_a_broken_datum_costs_only_itself(case):
    reader = default_reader()
    if case.get("no_data"):
        with pytest.raises(NoDataError):
            reader.parse_listing_page(case["body"].encode(), "")
        return
    page = reader.parse_listing_page(case["body"].encode(), "")
    priced = sum(1 for listing in page.listings if listing.price)
    assert (len(page.listings), priced, page.parser) == (case["listings"], case["priced"], case["parser"])
    assert page.fallback == (case["parser"] != "state")


@pytest.mark.parametrize("case", TOLERANCE["detail"], ids=lambda c: c["name"])
def test_coordinates_come_whole_or_not_at_all(case):
    location = default_reader().parse_detail(case["body"].encode(), DETAIL_URL).location
    assert (location.lat, location.lon) == (case["lat"], case["lon"])


def test_html_alone_needs_the_url_to_name_the_listing():
    body = b'<h1 class="ui-pdp-title">Depto</h1>'
    assert HtmlParser().parse_detail(body, DETAIL_URL).id == "MLA1000000001"
    with pytest.raises(NoDataError):
        HtmlParser().parse_detail(body, "https://inmuebles.mercadolibre.com.ar/alquiler/")


def test_an_absurd_measure_is_not_a_measure():
    from mlscraper.inmuebles import reading
    from mlscraper.inmuebles.model import Features, Listing

    features = Features()
    reading.card_attribute(features, "99999999999999999999 ambs.")
    reading.card_attribute(features, "3 dorms.")
    assert (features.rooms, features.bedrooms) == (None, 3)
    listing = Listing()
    reading.apply_specs(listing, [("Ambientes", "99999999999999999999"), ("Baños", "2")])
    assert (listing.features.rooms, listing.features.bathrooms) == (None, 2)
    assert listing.features.other == {"Ambientes": "99999999999999999999"}


def test_pace_at_its_edges():
    """Los bordes de la cuenta: descansar en cada pedido, no acelerar, topes en cero o iguales."""
    base = Pace(min_delay=2, max_delay=2, rest_every=1, rest_min=7, rest_max=7, slowdown=1)
    assert base.validate().delay(1, blocked=False, rnd=0) == 7  # con rest_every 1 descansa siempre
    assert base.delay(3, blocked=True, rnd=0) == 7  # slowdown 1 no cambia la espera
    assert Pace(min_delay=2, max_delay=2, slowdown=3).delay(1, blocked=True, rnd=0) == 6
    waits = Pace(max_retries=3, block_wait=10, block_backoff=1, max_block_wait=10).validate()
    assert [waits.block_wait_for(n) for n in (1, 2, 3)] == [10, 10, 10]  # el tope puede igualar la espera
    growing = Pace(max_retries=3, block_wait=10, block_backoff=2, max_block_wait=0).validate()
    assert [growing.block_wait_for(n) for n in (1, 2, 3)] == [10, 20, 40]  # tope 0: sin tope
    capped = Pace(max_retries=3, block_wait=10, block_backoff=2, max_block_wait=1).block_wait_for(3)
    assert capped == 1
    with pytest.raises(InvalidPaceError, match=r"perfil 'turbo' \(opciones: .+, .+\)"):
        pace_profile("turbo")


def test_errors_say_what_was_wrong():
    with pytest.raises(InvalidQueryError, match="rango de precio 6-5"):
        search_url(Query.from_dict({"operation": "venta", "price": {"min": 6, "max": 5}}))
    with pytest.raises(InvalidQueryError, match=r"ambientes: .* entre 1 y 20"):
        search_url(Query.from_dict({"operation": "venta", "rooms": {"exact": 21}}))
    with pytest.raises(InvalidQueryError, match="operación 'permuta'"):
        search_url(Query.from_dict({"operation": "permuta"}))
    with pytest.raises(InvalidQueryError, match=r"la página empieza en 1 \(0\)"):
        search_url(Query.from_dict({"operation": "venta"}), 0)
    with pytest.raises(InvalidPaceError, match="las esperas no pueden ser negativas"):
        Pace(min_delay=-1).validate()


@pytest.mark.parametrize("field", ["block_backoff", "slowdown"])
@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_pace_factors_must_be_numbers(field, value):
    from dataclasses import replace

    with pytest.raises(InvalidPaceError):
        replace(pace_profile(DEFAULT_PACE), **{field: value}).validate()


def test_page_size():
    assert URLS["page_size"] == PAGE_SIZE
    assert URLS["max_pages"] == MAX_PAGES


@pytest.mark.parametrize("url", URLS["verification"])
def test_verification_url(url):
    assert is_verification_url(url)
    assert listing_id(url) is None


@pytest.mark.parametrize("url", URLS["not_verification"] + ["https://www.mercadolibre.com.ar/%zz"])
def test_not_verification_url(url):
    assert not is_verification_url(url)


@pytest.mark.parametrize("case", URLS["search"], ids=lambda c: c["url"].split(".ar/")[1])
def test_search_url(case):
    url = search_url(Query.from_dict(case["query"]), case["page"])
    assert url == case["url"]
    assert is_site_url(url) and listing_id(url) is None


@pytest.mark.parametrize("case", URLS["invalid_search"], ids=lambda c: c["reason"])
def test_invalid_search(case):
    with pytest.raises(InvalidQueryError):
        search_url(Query.from_dict(case["query"]), case.get("page", 1))


@pytest.mark.parametrize("case", URLS["detail"], ids=lambda c: c["url"])
def test_listing_id(case):
    assert listing_id(case["url"]) == case["id"]


@pytest.mark.parametrize("url", URLS["not_detail"])
def test_not_detail(url):
    assert listing_id(url) is None


@pytest.mark.parametrize("case", URLS["detail_from_id"], ids=lambda c: c["id"])
def test_detail_url(case):
    assert detail_url(case["id"]) == case["url"]
    assert listing_id(case["url"]) == case["id"]


@pytest.mark.parametrize("bad", ["", "123", "MLA12", "MLB2293165695", "MLA2293165695/x", None])
def test_detail_url_rejects(bad):
    with pytest.raises(NotListingError):
        detail_url(bad)


def test_locations():
    want = json.loads((SPEC / "locations.json").read_text(encoding="utf-8"))["locations"]
    assert locations() == want
    locations().append("x")
    assert locations() == want


@pytest.mark.parametrize("case", URLS["search_page"], ids=lambda c: f"{c['url'].strip().split('.ar/')[1]} p{c['page']}")
def test_search_page_url(case):
    url = search_page_url(case["url"], case["page"])
    assert url == case["want"]
    assert search_operation(case["url"]) == case["operation"]
    # Pedir otra página de una URL ya paginada da lo mismo.
    assert search_page_url(url, case["page"]) == url


@pytest.mark.parametrize("url", URLS["not_search"] + ["https://inmuebles.mercadolibre.com.ar/%zz", None])
def test_not_search(url):
    with pytest.raises(InvalidQueryError):
        search_page_url(url, 1)
    assert search_operation(url) is None


@pytest.mark.parametrize("case", URLS["invalid_search_page"], ids=lambda c: str(c["page"]))
def test_invalid_search_page(case):
    with pytest.raises(InvalidQueryError):
        search_page_url(case["url"], case["page"])


@pytest.mark.parametrize("case", URLS["search"], ids=lambda c: c["url"].split(".ar/")[1])
def test_search_urls_can_be_paged(case):
    query = Query.from_dict(case["query"])
    assert search_page_url(case["url"], case["page"] + 1) == search_url(query, case["page"] + 1)


@pytest.mark.parametrize("case", URLS["search_sort"], ids=lambda c: f"{c['url'].split('.ar/')[1]} {c['sort']}")
def test_search_url_with_sort(case):
    assert search_url_with_sort(case["url"], case["sort"]) == case["want"]


@pytest.mark.parametrize("case", URLS["invalid_search_sort"], ids=lambda c: c["sort"])
def test_invalid_search_sort(case):
    with pytest.raises(InvalidQueryError):
        search_url_with_sort(case["url"], case["sort"])


def test_pace_profiles():
    assert sorted(pace_profiles()) == sorted(PACE["profiles"]) and PACE["default_profile"] == DEFAULT_PACE
    for name, fields in PACE["profiles"].items():
        assert pace_profile(name) == Pace(**fields)
    assert Pace() == pace_profile("off")


@pytest.mark.parametrize("case", PACE["delay"], ids=lambda c: f"{c['profile']}-{c['done']}-{c['blocked']}-{c['rnd']}")
def test_pace_delay(case):
    assert pace_profile(case["profile"]).delay(case["done"], blocked=case["blocked"], rnd=case["rnd"]) == pytest.approx(
        case["want"]
    )


@pytest.mark.parametrize("case", PACE["block_wait"], ids=lambda c: f"{c['profile']}-{c['attempt']}")
def test_pace_block_wait(case):
    wait = pace_profile(case["profile"]).block_wait_for(case["attempt"])
    assert wait is None if case["want"] is None else wait == pytest.approx(case["want"])


@pytest.mark.parametrize("case", PACE["invalid"], ids=lambda c: c["reason"])
def test_invalid_pace(case):
    with pytest.raises(InvalidPaceError):
        Pace(**{**PACE["profiles"]["normal"], **case["change"]}).validate()
