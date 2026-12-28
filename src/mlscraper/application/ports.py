"""Ports: what the use cases ask of the outside world.

They are Protocol classes: an adapter satisfies one by having its methods,
without inheriting from it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from datetime import datetime

    from mlscraper import inmuebles, productos
    from mlscraper.shared.history import Observation, PricePoint, Run, SavedSearch, SearchSummary


class ExchangeRatePort(Protocol):
    """Interface for fetching currency exchange rates."""

    def get_usd_to_ars_rate(self) -> float | None:
        """Get the current USD to ARS exchange rate."""
        ...


class ExportError(Exception):
    """The data could not be saved."""


class ProductExporterPort(Protocol):
    """Interface for exporting product data. Raises ExportError when the
    data cannot be saved."""

    def export(self, data: list[dict[str, Any]], name: str) -> None:
        """Export rows of product data under `name` (e.g., to a CSV file)."""
        ...


class PageFetchError(Exception):
    """The page could not be downloaded."""


class PageFetcherPort(Protocol):
    """Interface for downloading a public page. Raises PageFetchError when
    the download fails."""

    def fetch(self, url: str) -> bytes:
        """Return the body of the page at `url`."""
        ...


class PropertyReaderPort(Protocol):
    """Interface for reading real-estate pages. Raises NoDataError when a
    page has nothing it recognizes."""

    def parse_listing_page(self, body: bytes, page_url: str) -> inmuebles.Page:
        """Return the listings of a results page."""
        ...

    def parse_detail(self, body: bytes, page_url: str) -> inmuebles.Listing:
        """Return the listing of a detail page."""
        ...


class ProductReaderPort(Protocol):
    """Interface for reading product and vehicle pages. Raises NoDataError
    when a page has nothing it recognizes."""

    def parse_listing_page(self, body: bytes, page_url: str) -> productos.Page:
        """Return the products of a results page."""
        ...

    def parse_detail(self, body: bytes, page_url: str) -> productos.Product:
        """Return the product of a detail page."""
        ...


class HistoryError(Exception):
    """The history could not be read or written."""


class HistoryPort(Protocol):
    """Interface for keeping what each run of a search found. Raises
    HistoryError when the store fails."""

    def save_run(self, search: SavedSearch, observations: list[Observation], taken_at: datetime, *, complete: bool) -> Run:
        """Store a run of `search` and return it."""
        ...

    def searches(self) -> list[SearchSummary]:
        """Return the saved searches, the most recently run first."""
        ...

    def runs(self, search_key: str, limit: int = 0) -> list[Run]:
        """Return the runs of a search, newest first (`limit` 0: all)."""
        ...

    def observations(self, run_id: int) -> list[Observation]:
        """Return what a run found, in the order it was read."""
        ...

    def price_points(self, item_id: str) -> list[PricePoint]:
        """Return the price of an item in every run that saw it, oldest first."""
        ...
