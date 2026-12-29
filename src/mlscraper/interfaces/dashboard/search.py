"""What the search form asks for, and the searches already read in this session."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from mlscraper import inmuebles
from mlscraper.application.services.saved_searches import VERTICAL_PROPERTIES
from mlscraper.inmuebles.urls import OPERATIONS
from mlscraper.productos import CONDITION_NEW, CONDITION_USED, VERTICAL_PRODUCTS, VERTICAL_VEHICLES, Query
from mlscraper.productos.urls import slug

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime

    from mlscraper.shared.history import Comparison, SavedSearch

T = TypeVar("T")

VERTICALS = {VERTICAL_PRODUCTS: "Productos", VERTICAL_VEHICLES: "Autos", VERTICAL_PROPERTIES: "Inmuebles"}
CONDITIONS = {"": "Nuevo y usado", CONDITION_NEW: "Nuevo", CONDITION_USED: "Usado"}
OPERATION_NAMES = dict(zip(OPERATIONS, ("Venta", "Alquiler", "Alquiler temporario"), strict=True))
PROPERTY_TYPES = {
    "": "Todos",
    "departamentos": "Departamentos",
    "casas": "Casas",
    "ph": "PH",
    "terrenos-lotes": "Terrenos y lotes",
    "oficinas": "Oficinas",
}
MANY_ROOMS = 4
ROOMS = {"": "Cualquiera", "1": "1", "2": "2", "3": "3", f"{MANY_ROOMS}+": f"{MANY_ROOMS} o más"}
PAGE_CHOICES = (1, 2, 3, 5)
KEPT_SEARCHES = 8


def known_places() -> dict[str, str]:
    """Each place of the site that has one name only, with its route:
    palermo -> capital-federal/palermo."""
    routes: dict[str, list[str]] = {}
    for route in inmuebles.locations():
        routes.setdefault(route.rsplit("/", 1)[-1], []).append(route)
    return {name: found[0] for name, found in routes.items() if len(found) == 1}


_PLACES = known_places()


def place_route(text: str) -> str:
    """What was typed as a place, as the route the site uses. A known name
    gets its zone: "Palermo" is capital-federal/palermo."""
    route = "/".join(part for part in (slug(part) for part in text.split("/")) if part)
    return _PLACES.get(route, route)


def place_name(route: str) -> str:
    """A route the way it is said: Palermo, Capital Federal."""
    return ", ".join(part.replace("-", " ").title() for part in reversed(route.split("/")) if part)


@dataclass(frozen=True)
class SearchForm:
    """The fields of the search form, already checked. Products and
    vehicles are searched by `text`; real estate, by operation, type,
    place and rooms."""

    text: str = ""
    vertical: str = VERTICAL_PRODUCTS
    condition: str = ""
    pages: int = 1
    operation: str = ""
    property_type: str = ""
    location: str = ""
    rooms: str = ""

    @classmethod
    def from_args(cls, args: Mapping[str, str]) -> SearchForm:
        """Read the form from the query string; anything unknown falls back
        to its default."""
        vertical = args.get("vertical", "")
        vertical = vertical if vertical in VERTICALS else VERTICAL_PRODUCTS
        pages = args.get("paginas", "")
        depth = int(pages) if pages.isdigit() and int(pages) in PAGE_CHOICES else 1
        if vertical == VERTICAL_PROPERTIES:
            return cls(
                vertical=vertical,
                pages=depth,
                operation=_known(args.get("operacion", ""), OPERATION_NAMES),
                property_type=_known(args.get("tipo", ""), PROPERTY_TYPES),
                location=place_route(args.get("donde", "")),
                rooms=_known(args.get("ambientes", ""), ROOMS),
            )
        condition = args.get("condicion", "") if vertical == VERTICAL_PRODUCTS else ""
        return cls(
            text=" ".join(args.get("q", "").split()), vertical=vertical, condition=_known(condition, CONDITIONS), pages=depth
        )

    @classmethod
    def from_saved(cls, search: SavedSearch) -> SearchForm:
        """The form that repeats a saved search, as far as the form can ask
        for it: a search saved with other filters gives a different one."""
        asked = search.query
        return cls.from_args(
            {
                "vertical": search.vertical,
                "q": str(asked.get("text", "")),
                "condicion": str(asked.get("condition", "")),
                "paginas": str(asked.get("pages", 1)),
                "operacion": str(asked.get("operation", "")),
                "tipo": str(asked.get("property_type", "")),
                "donde": str(asked.get("location", "")),
                "ambientes": _rooms_choice(asked.get("rooms")),
            }
        )

    def params(self) -> dict[str, str]:
        """The form as query string parameters, without the defaults."""
        params = {
            "q": self.text,
            "vertical": self.vertical,
            "condicion": self.condition,
            "operacion": self.operation,
            "tipo": self.property_type,
            "donde": self.location,
            "ambientes": self.rooms,
            "paginas": str(self.pages) if self.pages != 1 else "",
        }
        return {name: value for name, value in params.items() if value}

    def query(self) -> Query:
        return Query(text=self.text, vertical=self.vertical, condition=self.condition)

    def property_query(self) -> inmuebles.Query:
        rooms = None
        if self.rooms:
            rooms = inmuebles.Count(min=MANY_ROOMS) if self.rooms.endswith("+") else inmuebles.Count(exact=int(self.rooms))
        return inmuebles.Query(operation=self.operation, property_type=self.property_type, location=self.location, rooms=rooms)

    @property
    def is_vehicles(self) -> bool:
        return self.vertical == VERTICAL_VEHICLES

    @property
    def is_properties(self) -> bool:
        return self.vertical == VERTICAL_PROPERTIES

    @property
    def asked(self) -> bool:
        """Whether the form asks for a search, or is still empty."""
        return bool(self.operation if self.is_properties else self.text)

    @property
    def title(self) -> str:
        """What is searched, in words."""
        if not self.is_properties:
            return self.text
        kind = PROPERTY_TYPES.get(self.property_type) if self.property_type else "Inmuebles"
        parts = [f"{kind} en {OPERATION_NAMES.get(self.operation, '').lower()}"]
        if self.location:
            parts.append(f"en {place_name(self.location)}")
        if self.rooms:
            parts.append(f"de {ROOMS[self.rooms].lower()} {'ambiente' if self.rooms == '1' else 'ambientes'}")
        return " ".join(parts)

    @property
    def file_name(self) -> str:
        return f"{slug(self.title) or 'busqueda'}-{self.vertical}"


def _known(value: str, choices: Mapping[str, str]) -> str:
    return value if value in choices else ""


def _rooms_choice(rooms: object) -> str:
    if not isinstance(rooms, dict):
        return ""
    return f"{rooms['min']}+" if rooms.get("min") else str(rooms.get("exact") or "")


@dataclass(frozen=True)
class Reading(Generic[T]):
    """What a search found and when it was read. `complete` is False when it
    stopped before the pages asked for, and `stopped` says why. `changes`
    compares it with the previous run kept in the history; `unsaved` says
    why it could not be kept."""

    items: Sequence[T]
    taken_at: datetime
    pages: int = 0
    complete: bool = True
    stopped: str = ""
    changes: Comparison | None = None
    unsaved: str = ""


class RecentSearches:
    """The last searches read, so that reloading a page or exporting it does
    not ask the site again."""

    def __init__(self, limit: int = KEPT_SEARCHES) -> None:
        self._limit = limit
        self._readings: OrderedDict[SearchForm, Reading[Any]] = OrderedDict()

    def get(self, form: SearchForm) -> Reading[Any] | None:
        return self._readings.get(form)

    def keep(self, form: SearchForm, reading: Reading[Any]) -> None:
        self._readings[form] = reading
        self._readings.move_to_end(form)
        while len(self._readings) > self._limit:
            self._readings.popitem(last=False)

    def forget(self, form: SearchForm) -> None:
        self._readings.pop(form, None)
