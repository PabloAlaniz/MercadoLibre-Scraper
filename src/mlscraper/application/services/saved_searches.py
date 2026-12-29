"""Service: name a search so that its runs can be told apart and repeated."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from mlscraper import inmuebles, productos
from mlscraper.shared.history import SavedSearch
from mlscraper.shared.records import is_empty

VERTICAL_PROPERTIES = "inmuebles"


def _key(first_page_url: str, pages: int) -> str:
    """Runs that read a different number of pages are different searches:
    comparing them would show as new or gone what was simply not read."""
    return first_page_url if pages <= 1 else f"{first_page_url}#paginas={pages}"


def _asked(query: productos.Query | inmuebles.Query, pages: int) -> dict[str, Any]:
    return {name: value for name, value in {**asdict(query), "pages": pages}.items() if not is_empty(value)}


def _label(parts: list[str], pages: int) -> str:
    words = " ".join(part for part in parts if part)
    return words if pages <= 1 else f"{words} · {pages} páginas"


def product_search(query: productos.Query, pages: int = 1) -> SavedSearch:
    """The saved search of a product or vehicle query read `pages` deep."""
    return SavedSearch(
        key=_key(productos.search_url(query, 1), pages),
        vertical=query.vertical,
        label=_label([query.text.strip(), query.condition], pages),
        query=_asked(query, pages),
    )


def property_search(query: inmuebles.Query, pages: int = 1) -> SavedSearch:
    """The saved search of a real-estate query read `pages` deep."""
    return SavedSearch(
        key=_key(inmuebles.search_url(query, 1), pages),
        vertical=VERTICAL_PROPERTIES,
        label=_label([query.property_type, query.operation, query.location], pages),
        query=_asked(query, pages),
    )
