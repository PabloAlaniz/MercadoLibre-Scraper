"""What the search form asks for, and the searches already read in this session."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from mlscraper.productos import CONDITION_NEW, CONDITION_USED, VERTICAL_PRODUCTS, VERTICAL_VEHICLES, Query

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from mlscraper.application.use_cases.search_products import ProductSearchResult

VERTICALS = {VERTICAL_PRODUCTS: "Productos", VERTICAL_VEHICLES: "Autos"}
CONDITIONS = {"": "Nuevo y usado", CONDITION_NEW: "Nuevo", CONDITION_USED: "Usado"}
PAGE_CHOICES = (1, 2, 3, 5)
KEPT_SEARCHES = 8


@dataclass(frozen=True)
class SearchForm:
    """The fields of the search form, already checked."""

    text: str = ""
    vertical: str = VERTICAL_PRODUCTS
    condition: str = ""
    pages: int = 1

    @classmethod
    def from_args(cls, args: Mapping[str, str]) -> SearchForm:
        """Read the form from the query string; anything unknown falls back
        to its default."""
        vertical = args.get("vertical", "")
        vertical = vertical if vertical in VERTICALS else VERTICAL_PRODUCTS
        condition = args.get("condicion", "")
        condition = condition if condition in CONDITIONS and vertical == VERTICAL_PRODUCTS else ""
        pages = args.get("paginas", "")
        return cls(
            text=" ".join(args.get("q", "").split()),
            vertical=vertical,
            condition=condition,
            pages=int(pages) if pages.isdigit() and int(pages) in PAGE_CHOICES else 1,
        )

    def params(self) -> dict[str, str]:
        """The form as query string parameters, without the defaults."""
        params = {"q": self.text, "vertical": self.vertical, "condicion": self.condition}
        if self.pages != 1:
            params["paginas"] = str(self.pages)
        return {name: value for name, value in params.items() if value}

    def query(self) -> Query:
        return Query(text=self.text, vertical=self.vertical, condition=self.condition)

    @property
    def is_vehicles(self) -> bool:
        return self.vertical == VERTICAL_VEHICLES


@dataclass(frozen=True)
class Reading:
    """What a search found and when it was read."""

    result: ProductSearchResult
    taken_at: datetime


class RecentSearches:
    """The last searches read, so that reloading a page or exporting it does
    not ask the site again."""

    def __init__(self, limit: int = KEPT_SEARCHES) -> None:
        self._limit = limit
        self._readings: OrderedDict[SearchForm, Reading] = OrderedDict()

    def get(self, form: SearchForm) -> Reading | None:
        return self._readings.get(form)

    def keep(self, form: SearchForm, reading: Reading) -> None:
        self._readings[form] = reading
        self._readings.move_to_end(form)
        while len(self._readings) > self._limit:
            self._readings.popitem(last=False)

    def forget(self, form: SearchForm) -> None:
        self._readings.pop(form, None)
