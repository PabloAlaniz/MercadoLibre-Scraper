"""Parser del estado que la ficha trae embebido."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mlscraper.productos import reading
from mlscraper.productos.model import PARSER_STATE, Product
from mlscraper.productos.urls import canonical_url, ids_from_url
from mlscraper.shared.embedded import as_list, dig, initial_state
from mlscraper.shared.errors import NoDataError
from mlscraper.shared.records import Price

if TYPE_CHECKING:
    from mlscraper.shared.typing import JsonObject


class StateParser:
    """Lee la ficha de un producto o de un vehículo."""

    name = PARSER_STATE

    def parse_detail(self, body: bytes, page_url: str) -> Product:
        state = initial_state(body)
        components = dig(state, "components")
        state_id = dig(state, "id")
        if not isinstance(components, dict) or not isinstance(state_id, str) or not state_id:
            raise NoDataError("la página no trae el estado de la ficha")
        track = dig(components, "track", "melidata_event", "event_data") or dig(state, "track", "melidata_event", "event_data")
        product = Product(parser=self.name)
        product.url = canonical_url(dig(state, "metadata", "url_canonical") or "") or canonical_url(page_url)
        _ids(product, state_id, track)
        product.title = reading.clean(dig(components, "header", "title"))
        _price(product, dig(components, "price"))
        product.condition = reading.condition(dig(track, "item_condition")) or reading.condition(
            str(dig(components, "header", "subtitle") or "").split("|")[0]
        )
        product.description = reading.lines(dig(components, "description", "content"))
        reading.apply_attributes(product, _attributes(components))
        for picture in as_list(dig(components, "gallery", "pictures")):
            if isinstance(dig(picture, "id"), str) and picture["id"]:
                product.photos.append(reading.photo_url(picture["id"]))
        product.image_url = product.photos[0] if product.photos else ""
        _seller(product, components)
        product.official_store = dig(track, "official_store_id") is not None
        product.category_id = reading.clean(dig(track, "category_id"))
        product.domain_id = reading.clean(dig(track, "domain_id"))
        product.location = _location(components)
        breadcrumb = dig(components, "breadcrumb") or dig(state, "breadcrumb")
        product.categories = [t for c in as_list(dig(breadcrumb, "categories")) if (t := reading.clean(dig(c, "label", "text")))]
        rating, reviews = dig(components, "header", "reviews", "rating"), dig(components, "header", "reviews", "amount")
        if isinstance(rating, (int, float)) and isinstance(reviews, int) and reviews > 0:
            product.rating, product.reviews = rating, reviews
        return product


def _ids(product: Product, state_id: str, track: object) -> None:
    """En la ficha de un producto de catálogo el estado lleva el id del
    producto; el de la publicación viene en los datos de seguimiento."""
    item_id, product_id = dig(track, "item_id"), dig(track, "catalog_product_id")
    product.product_id = product_id if isinstance(product_id, str) else ""
    if isinstance(item_id, str) and item_id:
        product.id = item_id
    elif "/p/" in product.url or ids_from_url(product.url)[1]:
        product.id = product.product_id = state_id
    else:
        product.id = state_id


def _price(product: Product, component: object) -> None:
    amount = dig(component, "price", "value")
    if isinstance(amount, (int, float)):
        product.price = Price(amount=amount, currency=reading.clean(dig(component, "price", "currency_id")))
    previous = dig(component, "price", "original_value")
    if isinstance(previous, (int, float)):
        product.previous_price = previous
    discount = dig(component, "discount_label", "value")
    if isinstance(discount, int) and discount > 0:
        product.discount_pct = discount


def _attributes(components: JsonObject) -> dict[str, str]:
    out: dict[str, str] = {}
    for component in as_list(dig(components, "highlighted_specs_attrs", "components")):
        if dig(component, "type") != "technical_specifications":
            continue
        for group in as_list(dig(component, "specs")):
            for attribute in as_list(dig(group, "attributes")):
                label, value = dig(attribute, "id"), dig(attribute, "text")
                if isinstance(label, str) and isinstance(value, str):
                    out.setdefault(label, value)
    return out


def _seller(product: Product, components: JsonObject) -> None:
    for component in as_list(dig(components, "seller_data", "components")):
        if dig(component, "type") == "seller_header":
            product.seller = reading.clean(dig(component, "title", "text"))
    if not product.seller:
        product.seller = reading.clean(dig(components, "seller_card_motors", "seller_name", "title", "text"))


def _location(components: JsonObject) -> str:
    for row in as_list(dig(components, "item_proximity", "content_rows")):
        if dig(row, "icon", "id") == "LOCATION":
            return reading.clean(dig(row, "label", "text"))
    return ""
