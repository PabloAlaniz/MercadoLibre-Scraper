"""Parser del JSON-LD de la ficha."""

from __future__ import annotations

from typing import Any

from mlscraper.productos import reading
from mlscraper.productos.model import PARSER_JSONLD, Product
from mlscraper.productos.urls import canonical_url, ids_from_url
from mlscraper.shared.embedded import as_list, dig, ld_documents
from mlscraper.shared.errors import NoDataError
from mlscraper.shared.records import Price

_TYPES = ("Product", "Vehicle", "Car")
# propiedad de schema.org -> nombre de la característica en el sitio
_ATTRIBUTES = {
    "brand": "Marca",
    "model": "Modelo",
    "color": "Color",
    "fuelType": "Tipo de combustible",
    "vehicleTransmission": "Transmisión",
    "bodyType": "Tipo de carrocería",
    "numberOfDoors": "Puertas",
    "vehicleEngine": "Motor",
}


class JsonLdParser:
    """Lee el bloque Product o Vehicle. No trae descripción completa, ni
    todas las fotos, ni el vendedor."""

    name = PARSER_JSONLD

    def parse_detail(self, body: bytes, page_url: str) -> Product:
        doc = next((d for d in ld_documents(body) if d.get("@type") in _TYPES), None)
        if doc is None:
            raise NoDataError("la página no trae un producto en JSON-LD")
        product = Product(parser=self.name, title=reading.clean(doc.get("name")))
        product.url = canonical_url(dig(doc, "offers", "url") or "") or canonical_url(page_url)
        sku = reading.clean(doc.get("sku")) or reading.clean(doc.get("productID"))
        item_id, product_id = ids_from_url(product.url)
        product.product_id = product_id
        product.id = item_id or sku or product_id
        if not product.id or not product.title:
            raise NoDataError("el JSON-LD no identifica al producto")
        try:
            amount = _number(dig(doc, "offers", "price"))
            product.price = Price(amount=amount, currency=reading.clean(dig(doc, "offers", "priceCurrency")))
        except (TypeError, ValueError):
            product.price = None
        product.condition = reading.condition(doc.get("itemCondition"))
        image = doc.get("image")
        product.photos = [i for i in ([image] if isinstance(image, str) else as_list(image)) if isinstance(i, str) and i]
        product.image_url = product.photos[0] if product.photos else ""
        product.description = reading.lines(doc.get("description"))
        attributes = {}
        for key, label in _ATTRIBUTES.items():
            value = doc.get(key)
            value = dig(value, "name") if isinstance(value, dict) else value
            if isinstance(value, (str, int)) and not isinstance(value, bool):
                attributes[label] = str(value)
        reading.apply_attributes(product, attributes)
        rating, reviews = dig(doc, "aggregateRating", "ratingValue"), dig(doc, "aggregateRating", "ratingCount")
        if isinstance(rating, (int, float)) and isinstance(reviews, int) and reviews > 0:
            product.rating, product.reviews = rating, reviews
        return product


def _number(value: Any) -> float:
    if isinstance(value, bool) or value is None:
        raise TypeError(value)
    number = float(value)
    return int(number) if number.is_integer() else number
