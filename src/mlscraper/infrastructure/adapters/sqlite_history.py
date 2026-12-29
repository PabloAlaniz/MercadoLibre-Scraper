"""SQLite adapter for HistoryPort: one file on the user's machine."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from typing import TYPE_CHECKING, Any

from mlscraper.application.ports import HistoryError
from mlscraper.shared.history import Observation, PricePoint, Run, SavedSearch, SearchSummary
from mlscraper.shared.records import Price

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

SCHEMA_VERSION = 2
_SCHEMA = """
CREATE TABLE IF NOT EXISTS searches (
    key TEXT PRIMARY KEY,
    vertical TEXT NOT NULL,
    label TEXT NOT NULL,
    query TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    search_key TEXT NOT NULL REFERENCES searches(key) ON DELETE CASCADE,
    taken_at TEXT NOT NULL,
    complete INTEGER NOT NULL,
    items INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_by_search ON runs(search_key, id DESC);
CREATE TABLE IF NOT EXISTS observations (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    amount REAL,
    currency TEXT NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (run_id, item_id)
);
CREATE INDEX IF NOT EXISTS observations_by_item ON observations(item_id, run_id);
"""
_RUN_COLUMNS = "id, search_key, taken_at, complete, items"


def _loads(text: str, path: Path) -> dict[str, Any]:
    """Un dato guardado como JSON; si está dañado, es una falla del historial."""
    try:
        value = json.loads(text)
    except ValueError as error:
        raise HistoryError(f"el historial en {path} tiene un dato dañado: {error}") from error
    if not isinstance(value, dict):
        raise HistoryError(f"el historial en {path} tiene un dato dañado: {text[:40]!r}")
    return value


def _run(row: tuple[Any, ...]) -> Run:
    run_id, search_key, taken_at, complete, items = row
    return Run(id=run_id, search_key=search_key, taken_at=datetime.fromisoformat(taken_at), complete=bool(complete), items=items)


def _price(amount: float | None, currency: str) -> Price | None:
    if amount is None:
        return None
    return Price(amount=int(amount) if amount.is_integer() else amount, currency=currency)


class SqliteHistory:
    """Implements HistoryPort. Each operation opens its own connection, so
    the same object serves any thread. The file and its folder are created
    on first use."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._ready = False

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """A connection inside a transaction; any failure of the store is
        raised as HistoryError."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as connection, connection:
                connection.execute("PRAGMA foreign_keys = ON")
                if not self._ready:
                    self._migrate(connection)
                yield connection
        except (sqlite3.Error, OSError) as error:
            raise HistoryError(f"no se pudo usar el historial en {self.path}: {error}") from error

    def _migrate(self, connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise sqlite3.DatabaseError(f"el historial es de una versión más nueva ({version})")
        connection.executescript(_SCHEMA)
        columns = {row[1] for row in connection.execute("PRAGMA table_info(searches)")}
        if "query" not in columns:
            connection.execute("ALTER TABLE searches ADD COLUMN query TEXT NOT NULL DEFAULT '{}'")
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self._ready = True

    def save_run(self, search: SavedSearch, observations: list[Observation], taken_at: datetime, *, complete: bool) -> Run:
        unique = list({observation.item_id: observation for observation in observations}.values())
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO searches (key, vertical, label, query) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET vertical = excluded.vertical, label = excluded.label, query = excluded.query",
                (search.key, search.vertical, search.label, json.dumps(search.query, ensure_ascii=False)),
            )
            cursor = connection.execute(
                "INSERT INTO runs (search_key, taken_at, complete, items) VALUES (?, ?, ?, ?)",
                (search.key, taken_at.isoformat(), int(complete), len(unique)),
            )
            run_id = cursor.lastrowid
            connection.executemany(
                "INSERT INTO observations (run_id, position, item_id, title, url, amount, currency, data) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        run_id,
                        position,
                        o.item_id,
                        o.title,
                        o.url,
                        o.price.amount if o.price else None,
                        o.price.currency if o.price else "",
                        json.dumps(o.data, ensure_ascii=False),
                    )
                    for position, o in enumerate(unique)
                ],
            )
        return Run(id=run_id or 0, search_key=search.key, taken_at=taken_at, complete=complete, items=len(unique))

    def searches(self) -> list[SearchSummary]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT s.key, s.vertical, s.label, s.query, COUNT(r.id), MAX(r.id) FROM searches s "
                "LEFT JOIN runs r ON r.search_key = s.key GROUP BY s.key ORDER BY MAX(r.id) DESC"
            ).fetchall()
            last = {
                row[0]: _run(row)
                for row in connection.execute(
                    f"SELECT {_RUN_COLUMNS} FROM runs WHERE id IN (SELECT MAX(id) FROM runs GROUP BY search_key)"  # noqa: S608
                )
            }
        return [
            SearchSummary(
                search=SavedSearch(key=key, vertical=vertical, label=label, query=_loads(query, self.path)),
                runs=count,
                last_run=last.get(last_id),
            )
            for key, vertical, label, query, count, last_id in rows
        ]

    def runs(self, search_key: str, limit: int = 0) -> list[Run]:
        with self._connection() as connection:
            rows = connection.execute(
                f"SELECT {_RUN_COLUMNS} FROM runs WHERE search_key = ? ORDER BY id DESC LIMIT ?",  # noqa: S608
                (search_key, limit if limit > 0 else -1),
            ).fetchall()
        return [_run(row) for row in rows]

    def observations(self, run_id: int) -> list[Observation]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT item_id, title, url, amount, currency, data FROM observations WHERE run_id = ? ORDER BY position",
                (run_id,),
            ).fetchall()
        return [
            Observation(item_id=item_id, title=title, url=url, price=_price(amount, currency), data=_loads(data, self.path))
            for item_id, title, url, amount, currency, data in rows
        ]

    def price_points(self, item_id: str) -> list[PricePoint]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT r.taken_at, o.amount, o.currency FROM observations o JOIN runs r ON r.id = o.run_id "
                "WHERE o.item_id = ? ORDER BY r.id",
                (item_id,),
            ).fetchall()
        return [
            PricePoint(taken_at=datetime.fromisoformat(taken_at), price=_price(amount, currency))
            for taken_at, amount, currency in rows
        ]
