"""Service: products as flat rows, for a table or a file."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mlscraper.application.services.price_conversion import PriceConversionService
    from mlscraper.productos import Product

COLUMNS = (
    "id",
    "title",
    "price",
    "currency",
    "price_ars",
    "price_usd",
    "previous_price",
    "discount_pct",
    "condition",
    "seller",
    "shipping",
    "year",
    "km",
    "location",
    "url",
    "image_url",
)


def product_row(product: Product, conversion: PriceConversionService | None = None) -> dict[str, Any]:
    """One row per product, always with the same columns. With `conversion`,
    the price also goes in pesos and in dollars."""
    ars, usd = conversion.both(product.price) if conversion else (None, None)
    return {
        "id": product.id,
        "title": product.title,
        "price": product.price.amount if product.price else None,
        "currency": product.price.currency if product.price else "",
        "price_ars": ars,
        "price_usd": usd,
        "previous_price": product.previous_price,
        "discount_pct": product.discount_pct,
        "condition": product.condition,
        "seller": product.seller,
        "shipping": product.shipping,
        "year": product.year,
        "km": product.km,
        "location": product.location,
        "url": product.url,
        "image_url": product.image_url,
    }


def product_rows(products: list[Product], conversion: PriceConversionService | None = None) -> list[dict[str, Any]]:
    return [product_row(product, conversion) for product in products]
