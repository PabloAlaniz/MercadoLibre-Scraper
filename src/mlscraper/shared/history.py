"""Lo que se guarda de cada corrida de una búsqueda, sea de lo que sea."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from datetime import datetime

    from mlscraper.shared.records import Price

CHANGE_NEW = "new"
CHANGE_GONE = "gone"
CHANGE_UP = "up"
CHANGE_DOWN = "down"
CHANGE_SAME = "same"
# El precio no se puede comparar: cambió de moneda, o apareció o desapareció.
CHANGE_OTHER = "other"


@dataclass(frozen=True)
class SavedSearch:
    """Una búsqueda que se repite. `key` la identifica: es la URL de su
    primera página, más la cantidad de páginas leídas cuando es más de una.
    `query` lleva lo que se pidió, para poder repetirla."""

    key: str
    vertical: str
    label: str
    query: dict[str, Any] = field(default_factory=dict, hash=False)


@dataclass(frozen=True)
class Observation:
    """Una publicación tal como se la vio en una corrida. `data` lleva todo
    lo que se leyó de ella."""

    item_id: str
    title: str = ""
    url: str = ""
    price: Price | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Run:
    """Una corrida de una búsqueda. `complete` es False si cortó antes de
    leer todas las páginas pedidas."""

    id: int
    search_key: str
    taken_at: datetime
    complete: bool
    items: int


@dataclass(frozen=True)
class SearchSummary:
    search: SavedSearch
    runs: int
    last_run: Run | None


@dataclass(frozen=True)
class PricePoint:
    """El precio de una publicación en una corrida."""

    taken_at: datetime
    price: Price | None


@dataclass(frozen=True)
class PriceChange:
    """Qué pasó con una publicación entre dos corridas."""

    kind: str
    current: Observation | None
    previous: Observation | None

    @property
    def item_id(self) -> str:
        seen = self.current or self.previous
        return seen.item_id if seen else ""


@dataclass(frozen=True)
class Comparison:
    """La última corrida de una búsqueda contra la anterior. `reliable` es
    False si alguna de las dos quedó incompleta: ahí una publicación puede
    figurar como nueva o como retirada solo porque no se llegó a leer."""

    current: Run
    previous: Run | None
    changes: list[PriceChange]
    reliable: bool
