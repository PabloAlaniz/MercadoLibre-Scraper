"""Historial de precios: comparación de corridas, almacenamiento en SQLite y la opción de las CLIs."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from mlscraper import bootstrap, config
from mlscraper.application.ports import HistoryError
from mlscraper.application.services.price_history import PriceHistoryService, change_kind, compare, observation_of
from mlscraper.infrastructure.adapters.sqlite_history import SqliteHistory
from mlscraper.inmuebles import Listing
from mlscraper.productos import Price, Product
from mlscraper.shared.history import Observation, SavedSearch

SEARCH = SavedSearch(key="https://listado.mercadolibre.com.ar/notebook_NoIndex_True", vertical="productos", label="notebook")
START = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


class Clock:
    """Cada lectura adelanta un día."""

    def __init__(self):
        self.now = START - timedelta(days=1)

    def __call__(self):
        self.now += timedelta(days=1)
        return self.now


@pytest.fixture
def history(tmp_path):
    return PriceHistoryService(SqliteHistory(tmp_path / "datos" / "history.db"), clock=Clock())


def product(item_id, amount=None, currency="ARS", title=""):
    return Product(
        id=item_id, title=title or item_id, url=f"https://x.test/{item_id}", price=Price(amount, currency) if amount else None
    )


def kinds(comparison):
    return {change.item_id: change.kind for change in comparison.changes}


def test_change_kind():
    ars, usd = Price(100, "ARS"), Price(100, "USD")
    assert change_kind(Price(120, "ARS"), ars) == "up"
    assert change_kind(Price(80, "ARS"), ars) == "down"
    assert change_kind(Price(100, "ARS"), ars) == "same" and change_kind(None, None) == "same"
    assert change_kind(usd, ars) == "other" and change_kind(None, ars) == "other" and change_kind(ars, None) == "other"


def test_compare_keeps_the_order_of_the_current_run():
    old = [Observation("a", price=Price(10, "ARS")), Observation("b", price=Price(10, "ARS")), Observation("c")]
    new = [Observation("d"), Observation("b", price=Price(9, "ARS")), Observation("a", price=Price(10, "ARS"))]
    changes = compare(new, old)
    assert [(c.item_id, c.kind) for c in changes] == [("d", "new"), ("b", "down"), ("a", "same"), ("c", "gone")]
    assert changes[1].previous.price == Price(10, "ARS") and changes[3].current is None
    assert compare([], []) == []


def test_observation_keeps_everything_that_was_read():
    listing = Listing(id="MLA1", title="Depto", url="https://x.test/1", price=Price(900, "USD"), operation="venta")
    observation = observation_of(listing)
    assert (observation.item_id, observation.title, observation.price) == ("MLA1", "Depto", Price(900, "USD"))
    assert observation.data == listing.to_dict() and observation.data["operation"] == "venta"


def test_record_and_read_back(history):
    assert history.searches() == [] and history.runs(SEARCH.key) == [] and history.latest_changes(SEARCH.key) is None
    first = history.record(SEARCH, [product("a", 100), product("b", 2500.5, "USD"), product("c")], complete=True)
    assert (first.items, first.complete, first.taken_at, first.search_key) == (3, True, START, SEARCH.key)
    seen = history.observations(first.id)
    assert [o.item_id for o in seen] == ["a", "b", "c"]
    assert [o.price for o in seen] == [Price(100, "ARS"), Price(2500.5, "USD"), None]
    assert isinstance(seen[0].price.amount, int) and seen[0].data == product("a", 100).to_dict()
    assert history.runs(SEARCH.key) == [first]
    (summary,) = history.searches()
    assert (summary.search, summary.runs, summary.last_run) == (SEARCH, 1, first)


def test_latest_changes(history):
    history.record(SEARCH, [product("a", 100), product("b", 200), product("c", 300)], complete=True)
    only = history.latest_changes(SEARCH.key)
    assert only.previous is None and only.reliable and set(kinds(only).values()) == {"new"}

    history.record(SEARCH, [product("a", 90), product("b", 200), product("d", 50)], complete=True)
    comparison = history.latest_changes(SEARCH.key)
    assert kinds(comparison) == {"a": "down", "b": "same", "d": "new", "c": "gone"}
    assert comparison.reliable and comparison.current.taken_at - comparison.previous.taken_at == timedelta(days=1)

    assert history.record(SEARCH, [], complete=False) is None
    history.record(SEARCH, [product("a", 95)], complete=False)
    partial = history.latest_changes(SEARCH.key)
    assert kinds(partial)["a"] == "up" and not partial.reliable
    history.record(SEARCH, [product("a", 95)], complete=True)
    assert not history.latest_changes(SEARCH.key).reliable

    assert [p.price.amount for p in history.price_points("a")] == [100, 90, 95, 95]
    assert history.price_points("a")[0].taken_at == START and history.price_points("zzz") == []
    assert [run.items for run in history.runs(SEARCH.key)] == [1, 1, 3, 3]


def test_searches_are_kept_apart_and_listed_by_last_run(history):
    other = SavedSearch(key="https://autos.mercadolibre.com.ar/corolla_NoIndex_True", vertical="autos", label="corolla")
    history.record(SEARCH, [product("a", 100)], complete=True)
    history.record(other, [product("a", 500), product("z", 700)], complete=True)
    assert [s.search.label for s in history.searches()] == ["corolla", "notebook"]
    assert kinds(history.latest_changes(SEARCH.key)) == {"a": "new"}
    history.record(SEARCH, [product("a", 100), product("a", 100)], complete=True)
    renamed = SavedSearch(key=SEARCH.key, vertical="productos", label="notebook gamer")
    history.record(renamed, [], complete=True)
    summaries = history.searches()
    assert [(s.search.label, s.runs, s.last_run.items) for s in summaries] == [("notebook gamer", 3, 0), ("corolla", 1, 2)]
    assert [run.items for run in history.runs(SEARCH.key)] == [0, 1, 1]
    assert len(history.price_points("a")) == 3


def test_store_failures_are_history_errors(tmp_path):
    blocker = tmp_path / "archivo"
    blocker.write_text("no es una carpeta")
    with pytest.raises(HistoryError, match="no se pudo usar el historial"):
        SqliteHistory(blocker / "history.db").searches()
    path = tmp_path / "history.db"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("PRAGMA user_version = 99")
    with pytest.raises(HistoryError, match="versión más nueva"):
        SqliteHistory(path).searches()


def test_history_survives_a_new_process(tmp_path):
    path = tmp_path / "history.db"
    PriceHistoryService(SqliteHistory(path)).record(SEARCH, [product("a", 100)], complete=True)
    again = PriceHistoryService(SqliteHistory(path))
    assert again.searches()[0].runs == 1 and again.searches()[0].last_run.taken_at.tzinfo is not None


def test_history_path_follows_the_environment(monkeypatch, tmp_path):
    monkeypatch.delenv(config.HOME_VARIABLE, raising=False)
    assert config.history_path().name == "history.db" and config.history_path().parent.name == ".mlscraper"
    monkeypatch.setenv(config.HOME_VARIABLE, str(tmp_path))
    assert config.history_path() == tmp_path / "history.db"
    assert bootstrap.create_price_history().store.path == tmp_path / "history.db"
    assert bootstrap.create_price_history(tmp_path / "otro.db").store.path == tmp_path / "otro.db"


class FakeSearch:
    def __init__(self, result):
        self.result = result

    def execute(self, query, **options):
        return self.result


@pytest.fixture
def product_cli(monkeypatch, tmp_path):
    """El comando de productos con una búsqueda cortada por un bloqueo."""
    from mlscraper.application.use_cases.search_products import ProductSearchResult
    from mlscraper.interfaces.cli import productos as cli_productos

    monkeypatch.setenv(config.HOME_VARIABLE, str(tmp_path))
    found = ProductSearchResult(products=[product("MLA1", 100)], pages=1, complete=False, stopped="blocked")
    services = bootstrap.ProductServices(FakeSearch(found), None, None, None)
    monkeypatch.setattr(cli_productos, "create_product_services", lambda **kw: services)
    return cli_productos.main


def test_cli_saves_a_product_search_even_when_cut_short(product_cli, capsys):
    assert product_cli(["Notebook Gamer", "--condition", "usado", "--save"]) == 3
    out, err = capsys.readouterr()
    assert json.loads(out)["id"] == "MLA1" and "historial: 1 publicaciones guardadas" in err
    (saved,) = bootstrap.create_price_history().searches()
    assert saved.search.label == "Notebook Gamer usado" and not saved.last_run.complete
    assert saved.search.key == "https://listado.mercadolibre.com.ar/notebook-gamer_ITEM*CONDITION_2230581_NoIndex_True"


def test_cli_saves_a_property_search_only_when_asked(monkeypatch, capsys, tmp_path):
    from mlscraper.application.use_cases.search_properties import SearchResult
    from mlscraper.interfaces.cli import inmuebles as cli_inmuebles

    monkeypatch.setenv(config.HOME_VARIABLE, str(tmp_path))
    listings = SearchResult(listings=[Listing(id="MLA2", price=Price(900, "USD"))], pages=1)
    monkeypatch.setattr(
        cli_inmuebles, "create_property_services", lambda **kw: bootstrap.PropertyServices(FakeSearch(listings), None)
    )
    assert cli_inmuebles.main(["--operation", "venta", "--type", "departamentos", "--location", "capital-federal", "--save"]) == 0
    assert cli_inmuebles.main(["--operation", "venta"]) == 0
    capsys.readouterr()
    (saved,) = bootstrap.create_price_history().searches()
    assert saved.search.label == "departamentos venta capital-federal"
    assert (saved.runs, saved.last_run.complete) == (1, True)


def test_cli_still_prints_when_the_history_cannot_be_used(product_cli, monkeypatch, capsys, tmp_path):
    (tmp_path / "history.db").write_text("no es una carpeta")
    monkeypatch.setenv(config.HOME_VARIABLE, str(tmp_path / "history.db" / "adentro"))
    assert product_cli(["x", "--save"]) == 1
    out, err = capsys.readouterr()
    assert json.loads(out)["id"] == "MLA1" and "no se pudo usar el historial" in err
