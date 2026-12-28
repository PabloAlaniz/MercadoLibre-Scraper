"""
Port interfaces (Protocol classes) for the MercadoLibre Scraper domain.

These define the contracts that adapters must satisfy. Using Protocol
means existing classes automatically satisfy the interface without
changing their inheritance — duck typing with static checking.
"""

from __future__ import annotations

from typing import Any, Protocol


class ExchangeRatePort(Protocol):
    """Interface for fetching currency exchange rates."""

    def get_usd_to_ars_rate(self) -> float | None:
        """Get the current USD to ARS exchange rate."""
        ...


class ProductExporterPort(Protocol):
    """Interface for exporting product data."""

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
