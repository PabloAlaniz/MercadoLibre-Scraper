"""Propiedades: lo que tiene que valer para cualquier entrada, no solo para
los casos que se nos ocurrieron."""

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from mlscraper import inmuebles
from mlscraper.inmuebles import reading
from mlscraper.inmuebles.parsers import default_reader as property_reader
from mlscraper.productos.parsers import default_reader as product_reader
from mlscraper.productos.urls import canonical_url as product_canonical_url
from mlscraper.shared.errors import InvalidQueryError, NoDataError
from mlscraper.shared.spreadsheet import safe_cell

SEARCH = "https://inmuebles.mercadolibre.com.ar/"
# Los pedazos con los que se arma una URL de búsqueda, más ruido.
PIECES = st.sampled_from(
    [
        "departamentos",
        "alquiler",
        "venta",
        "/",
        "_",
        "_Desde_",
        "_NoIndex_True",
        "49",
        "0",
        "A",
        "_OrderId_PRICE",
        "?",
        "#",
        "%",
        " ",
    ]
)
PATHS = st.lists(PIECES, max_size=12).map("".join)
PAGES = st.integers(min_value=1, max_value=inmuebles.MAX_PAGES)
# Páginas: bytes cualesquiera, a veces con las marcas que buscan los parsers.
MARKS = st.sampled_from(
    [b"_n.ctx.r=", b'<script type="application/ld+json">', b"</script>", b'{"results":[', b'"polycard"', b"{", b"}", b"[", b'"']
)
PAGES_OF_BYTES = st.lists(st.one_of(st.binary(max_size=40), MARKS), max_size=12).map(b"".join)


@given(PATHS, PAGES)
def test_paging_a_paged_url_changes_nothing(path, page):
    try:
        url = inmuebles.search_page_url(SEARCH + path, page)
    except InvalidQueryError:
        return
    assert inmuebles.is_site_url(url)
    assert inmuebles.search_page_url(url, page) == url


@given(st.text(max_size=120))
def test_a_canonical_url_is_already_canonical(raw):
    for canonical in (inmuebles.canonical_url, product_canonical_url):
        once = canonical(raw)
        assert canonical(once) == once


@given(st.integers(min_value=10**5, max_value=10**12))
def test_the_url_of_a_listing_names_the_same_listing(number):
    listing = f"MLA{number}"
    assert inmuebles.listing_id(inmuebles.detail_url(listing)) == listing


@given(PAGES_OF_BYTES)
def test_any_page_is_read_or_refused_never_a_crash(body):
    for reader in (property_reader(), product_reader()):
        try:
            page = reader.parse_listing_page(body, SEARCH)
        except NoDataError:
            continue
        ids = [item.id for item in getattr(page, "listings", None) or getattr(page, "products", [])]
        assert all(ids) and len(ids) == len(set(ids))


@given(st.one_of(st.text(max_size=30), st.floats(), st.integers(), st.booleans(), st.none(), st.lists(st.integers(), max_size=2)))
def test_a_coordinate_is_a_finite_number_or_nothing(value):
    read = reading.coordinate(value)
    assert read is None or (isinstance(read, float) and math.isfinite(read))


@given(st.one_of(st.text(max_size=30), st.integers(), st.floats(allow_nan=False), st.none()))
def test_a_cell_never_starts_a_formula(value):
    cell = safe_cell(value)
    if not isinstance(value, str):
        assert cell is value
        return
    assert not cell.startswith(("=", "+", "-", "@", "\t", "\r"))
    assert cell in (value, "'" + value)


@given(st.text(max_size=40))
def test_a_number_read_from_text_is_finite_and_not_negative(text):
    number = reading.number(text)
    assert number is None or (math.isfinite(number) and number >= 0)


@pytest.mark.parametrize("canonical", [inmuebles.canonical_url, product_canonical_url])
def test_canonical_of_nothing_is_nothing(canonical):
    assert canonical("") == ""
