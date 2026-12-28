"""Ports: what the use cases ask of the outside world.

They are Protocol classes: an adapter satisfies one by having its methods,
without inheriting from it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from mlscraper import inmuebles, productos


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
