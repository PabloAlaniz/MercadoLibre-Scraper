"""Qué pasa si el sitio cambia sus páginas: un dato con otro nombre o una página cortada.

Lo que no puede pasar es que parezca una búsqueda sin resultados, o que
lleguen resultados sin precio sin que nadie se entere.
"""

import gzip
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import pytest

from mlscraper.inmuebles.parsers import StateParser
from mlscraper.inmuebles.parsers import default_reader as property_reader
from mlscraper.productos import Price
from mlscraper.productos.parsers import StreamParser
from mlscraper.productos.parsers import default_reader as product_reader
from mlscraper.shared.chain import credible_reading, mostly_priced
from mlscraper.shared.errors import NoDataError

SPEC = Path(__file__).resolve().parent.parent / "spec"
PROPERTIES = sorted((SPEC / "inmuebles" / "fixtures").glob("listing_*.gz"))
PRODUCTS = sorted((SPEC / "productos" / "fixtures").glob("listing_*.gz"))
WARNING = "pueden venir sin precio"


def renamed(path, key):
    """La página con un dato cambiado de nombre, esté escrito como JSON o como JSON dentro de un texto."""
    body = gzip.decompress(path.read_bytes())
    plain, quoted = f'"{key}"', f'\\"{key}\\"'
    return body.replace(plain.encode(), b'"otro"').replace(quoted.encode(), b'\\"otro\\"')


def name_of(path):
    return path.name.split("_2026")[0]


@pytest.mark.parametrize("path", PROPERTIES, ids=name_of)
@pytest.mark.parametrize("key", ["results", "polycard", "metadata", "components", "current_price", "value"])
def test_properties_fall_back_to_a_layer_that_still_reads_prices(path, key):
    page = property_reader().parse_listing_page(renamed(path, key), "")
    assert page.fallback and len(page.listings) == 48
    assert all(listing.price and listing.title for listing in page.listings)


@pytest.mark.parametrize("path", PRODUCTS, ids=name_of)
@pytest.mark.parametrize("key", ["results", "polycard", "metadata"])
def test_products_that_cannot_be_read_are_not_an_empty_search(path, key):
    with pytest.raises(NoDataError):
        product_reader().parse_listing_page(renamed(path, key), "")


@pytest.mark.parametrize("path", PRODUCTS, ids=name_of)
@pytest.mark.parametrize("key", ["components", "current_price", "value"])
def test_products_without_prices_come_with_a_warning(path, key, caplog):
    with caplog.at_level(logging.WARNING, logger="mlscraper.shared.chain"):
        page = product_reader().parse_listing_page(renamed(path, key), "")
    assert page.products and not any(product.price for product in page.products)
    assert WARNING in caplog.text


@pytest.mark.parametrize("path", [*PROPERTIES, *PRODUCTS], ids=name_of)
@pytest.mark.parametrize("kept", [0.1, 0.3, 0.5, 0.7, 0.9])
def test_a_page_cut_short_is_read_well_or_not_at_all(path, kept, caplog):
    body = gzip.decompress(path.read_bytes())
    reader, items = (property_reader(), "listings") if path in PROPERTIES else (product_reader(), "products")
    with caplog.at_level(logging.WARNING, logger="mlscraper.shared.chain"):
        try:
            found = getattr(reader.parse_listing_page(body[: int(len(body) * kept)], ""), items)
        except NoDataError:
            return
    assert found and all(item.price for item in found) and WARNING not in caplog.text


def state_page(results):
    root = {"appProps": {"pageProps": {"initialState": {"results": results, "pagination": {}}}}}
    return f"<script>_n.ctx.r={json.dumps(root)}</script>".encode()


def stream_page(results):
    line = json.dumps({"optimizedResponse": {"results": results}})
    return f'<script>_n.ctx.s["nr"].q({json.dumps("0:" + line)})</script>'.encode()


UNREADABLE = [{"otra_cosa": {}}, {"polycard": {"metadata": {}}}]


def test_results_that_cannot_be_read_are_no_data_for_the_layer():
    with pytest.raises(NoDataError, match="de 2 resultados"):
        StateParser().parse_listing_page(state_page(UNREADABLE), "")
    with pytest.raises(NoDataError, match="de 2 resultados"):
        StreamParser().parse_listing_page(stream_page(UNREADABLE), "")


def test_a_search_with_no_results_is_still_an_empty_page():
    page = StateParser().parse_listing_page(state_page([]), "")
    assert (page.listings, page.paging.total) == ([], 0)
    assert StreamParser().parse_listing_page(stream_page([]), "").products == []


@dataclass
class Item:
    price: Price | None = None


def items(priced, bare):
    return [Item(Price(1, "ARS"))] * priced + [Item()] * bare


def test_a_list_is_judged_by_its_prices_only_when_it_is_long_enough():
    assert mostly_priced([]) and mostly_priced(items(0, 4)) and mostly_priced(items(1, 4)) and mostly_priced(items(10, 38))
    assert not mostly_priced(items(0, 5)) and not mostly_priced(items(1, 5)) and not mostly_priced(items(9, 39))


@dataclass
class Page:
    found: list
    fallback: bool = False


class Layer:
    def __init__(self, name, found):
        self.name, self.found = name, found

    def read(self):
        if self.found is None:
            raise NoDataError("no reconoce la página")
        return Page(self.found)


def read_with(*layers):
    return credible_reading(layers, Layer.read, credible=lambda page: mostly_priced(page.found), what="la página")


def test_the_first_credible_layer_answers(caplog):
    bare, priced = items(0, 8), items(8, 0)
    assert read_with(Layer("a", priced), Layer("b", bare)) == Page(priced, fallback=False)
    assert read_with(Layer("a", bare), Layer("b", priced)) == Page(priced, fallback=True)
    assert read_with(Layer("a", None), Layer("b", bare), Layer("c", priced)) == Page(priced, fallback=True)
    assert WARNING not in caplog.text


def test_without_a_credible_layer_the_first_answer_is_kept_and_warned(caplog):
    first, second = items(0, 8), items(0, 3) + items(0, 3)
    with caplog.at_level(logging.WARNING, logger="mlscraper.shared.chain"):
        assert read_with(Layer("a", None), Layer("b", first), Layer("c", second)).found is first
    assert WARNING in caplog.text
    with pytest.raises(NoDataError, match="a: no reconoce"):
        read_with(Layer("a", None))
