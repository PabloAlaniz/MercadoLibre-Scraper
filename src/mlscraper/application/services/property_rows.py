"""Service: real-estate listings as flat rows, for a table or a file."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from mlscraper.application.services.price_stats import price_per_m2

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.inmuebles import Listing

COLUMNS = (
    "id",
    "title",
    "operation",
    "property_type",
    "price",
    "currency",
    "price_ars",
    "price_usd",
    "price_m2",
    "expenses",
    "expenses_currency",
    "total_area_m2",
    "covered_area_m2",
    "rooms",
    "bedrooms",
    "bathrooms",
    "neighborhood",
    "city",
    "state",
    "address",
    "seller",
    "url",
)


def property_row(listing: Listing, conversion: PriceConversionService | None = None) -> dict[str, Any]:
    """One row per listing, always with the same columns. `price_m2` is in
    the currency the listing is published in. With `conversion`, the price
    also goes in pesos and in dollars."""
    ars, usd = conversion.both(listing.price) if conversion else (None, None)
    features, location = listing.features, listing.location
    return {
        "id": listing.id,
        "title": listing.title,
        "operation": listing.operation,
        "property_type": listing.property_type,
        "price": listing.price.amount if listing.price else None,
        "currency": listing.price.currency if listing.price else "",
        "price_ars": ars,
        "price_usd": usd,
        "price_m2": price_per_m2(listing.price.amount if listing.price else None, listing),
        "expenses": listing.expenses.amount if listing.expenses else None,
        "expenses_currency": listing.expenses.currency if listing.expenses else "",
        "total_area_m2": features.total_area_m2,
        "covered_area_m2": features.covered_area_m2,
        "rooms": features.rooms,
        "bedrooms": features.bedrooms,
        "bathrooms": features.bathrooms,
        "neighborhood": location.neighborhood,
        "city": location.city,
        "state": location.state,
        "address": location.address,
        "seller": listing.seller,
        "url": listing.url,
    }


def property_rows(listings: Sequence[Listing], conversion: PriceConversionService | None = None) -> list[dict[str, Any]]:
    return [property_row(listing, conversion) for listing in listings]
