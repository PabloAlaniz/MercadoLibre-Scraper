"""Composition root for the real-estate use cases.

Kept apart from container.py so that using them does not require the
dashboard dependencies.
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass

from application.use_cases.get_property_detail import GetPropertyDetailUseCase
from application.use_cases.search_properties import SearchPropertiesUseCase
from infrastructure.adapters.requests_page_fetcher import RequestsPageFetcher
from inmuebles.parsers import default_reader


@dataclass
class PropertyServices:
    """Use cases for real-estate listings."""

    search_properties: SearchPropertiesUseCase
    get_property_detail: GetPropertyDetailUseCase


def create_property_services(min_pause: float = 4.0, max_pause: float = 9.0) -> PropertyServices:
    """Wire requests for the network, the `inmuebles` core for URLs and
    parsing, and a random pause between result pages."""
    fetcher = RequestsPageFetcher()
    reader = default_reader()

    def pause() -> None:
        time.sleep(random.uniform(min_pause, max_pause))

    return PropertyServices(
        search_properties=SearchPropertiesUseCase(fetcher=fetcher, reader=reader, pause=pause),
        get_property_detail=GetPropertyDetailUseCase(fetcher=fetcher, reader=reader),
    )
