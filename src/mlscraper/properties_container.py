"""Composition root for the real-estate use cases.

Kept apart from container.py so that using them does not require the
dashboard dependencies.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from mlscraper.application.services.paced_fetcher import PacedFetcher
from mlscraper.application.use_cases.get_property_detail import GetPropertyDetailUseCase
from mlscraper.application.use_cases.search_properties import SearchPropertiesUseCase
from mlscraper.infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher
from mlscraper.inmuebles import DEFAULT_PACE, Pace, pace_profile
from mlscraper.inmuebles.parsers import default_reader
from mlscraper.inmuebles.urls import SEARCH_BASE_URL


@dataclass
class PropertyServices:
    """Use cases for real-estate listings."""

    search_properties: SearchPropertiesUseCase
    get_property_detail: GetPropertyDetailUseCase


def create_property_services(
    pace: Pace | None = None,
    notify: Callable[[str], None] | None = None,
    warm_up: bool = True,
) -> PropertyServices:
    """Wire requests for the network, the `inmuebles` core for URLs and
    parsing, and a pace policy (default: the "normal" profile) that waits
    between requests and retries when the site blocks. `notify` receives a
    line each time it waits because of a block. With `warm_up`, the first
    request of the session visits the site's real-estate home."""
    pace = pace_profile(DEFAULT_PACE) if pace is None else pace
    fetcher = PacedFetcher(
        RequestsPageFetcher(), pace, notify=notify, warm_up_url=SEARCH_BASE_URL + "/" if warm_up else ""
    )
    reader = default_reader()
    return PropertyServices(
        search_properties=SearchPropertiesUseCase(fetcher=fetcher, reader=reader, page_cap=pace.max_pages),
        get_property_detail=GetPropertyDetailUseCase(fetcher=fetcher, reader=reader),
    )
