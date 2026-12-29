"""The sections of the dashboard: what each one searches and how it shows it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

from mlscraper.application.services import product_rows, property_rows
from mlscraper.application.services.saved_searches import product_search, property_search
from mlscraper.interfaces.dashboard.products_view import product_page
from mlscraper.interfaces.dashboard.properties_view import property_page

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.application.services.price_history import Priced
    from mlscraper.bootstrap import ProductServices, PropertyServices
    from mlscraper.inmuebles import Listing
    from mlscraper.interfaces.dashboard.search import Reading, SearchForm
    from mlscraper.interfaces.dashboard.view import PageView
    from mlscraper.productos import Product
    from mlscraper.shared.history import SavedSearch


@dataclass(frozen=True)
class Found:
    """What a search read. `complete` is False when it stopped before the
    pages asked for, and `stopped` says why."""

    items: Sequence[Priced]
    pages: int
    complete: bool
    stopped: str


@dataclass(frozen=True)
class Table:
    columns: Sequence[str]
    rows: list[dict[str, Any]]


class Section(Protocol):
    """One kind of search, behind a tab."""

    def search(self, form: SearchForm) -> Found:
        """Read the search from the site."""
        ...

    def saved(self, form: SearchForm) -> SavedSearch:
        """The name the search has in the history."""
        ...

    def page(self, form: SearchForm, reading: Reading[Any], wanted: str) -> PageView:
        """The page of a search already read, in the currency wanted."""
        ...

    def table(self, reading: Reading[Any]) -> Table:
        """A search already read as flat rows, for a file."""
        ...


class ProductSection:
    """Products and vehicles."""

    def __init__(self, services: ProductServices) -> None:
        self.services = services

    def search(self, form: SearchForm) -> Found:
        result = self.services.search_products.execute(form.query(), max_pages=form.pages)
        return Found(result.products, result.pages, result.complete, result.stopped)

    def saved(self, form: SearchForm) -> SavedSearch:
        return product_search(form.query(), form.pages)

    def page(self, form: SearchForm, reading: Reading[Product], wanted: str) -> PageView:
        return product_page(form, reading, self.services.price_conversion, wanted=wanted)

    def table(self, reading: Reading[Product]) -> Table:
        rows = product_rows.product_rows(list(reading.items), self.services.price_conversion)
        return Table(product_rows.COLUMNS, rows)


class PropertySection:
    """Real-estate listings."""

    def __init__(self, services: PropertyServices, conversion: PriceConversionService) -> None:
        self.services = services
        self.conversion = conversion

    def search(self, form: SearchForm) -> Found:
        result = self.services.search_properties.execute(form.property_query(), max_pages=form.pages)
        return Found(result.listings, result.pages, result.complete, result.stopped)

    def saved(self, form: SearchForm) -> SavedSearch:
        return property_search(form.property_query(), form.pages)

    def page(self, form: SearchForm, reading: Reading[Listing], wanted: str) -> PageView:
        return property_page(form, reading, self.conversion, wanted=wanted)

    def table(self, reading: Reading[Listing]) -> Table:
        return Table(property_rows.COLUMNS, property_rows.property_rows(reading.items, self.conversion))
