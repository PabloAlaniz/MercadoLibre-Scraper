"""Parser de los resultados que la página carga por partes."""
from __future__ import annotations

import re

from mlscraper.productos import urls
from mlscraper.productos.model import CONDITION_NEW, CONDITION_USED, MAX_PAGES, PARSER_STREAM, Page, Product
from mlscraper.shared.embedded import as_list, dig, stream_documents
from mlscraper.shared.errors import NoDataError
from mlscraper.shared.records import Paging, Price

_PLACEHOLDER_RE = re.compile(r"\{(\w+)\}")
_TOTAL_RE = re.compile(r"^([\d.]+)\s+resultados?$")
_YEAR_RE = re.compile(r"^(19|20)\d{2}$")
_KM_RE = re.compile(r"^([\d.]+)\s*km$", re.IGNORECASE)
_CONDITIONS = {"nuevo": CONDITION_NEW, "usado": CONDITION_USED}
_OFFICIAL_STORE_ICON = "icon_cockade"


class StreamParser:
    """Lee los resultados del objeto `optimizedResponse`."""

    name = PARSER_STREAM

    def parse_listing_page(self, body: bytes, page_url: str) -> Page:
        response = next(
            (doc["optimizedResponse"] for doc in stream_documents(body) if isinstance(doc.get("optimizedResponse"), dict)),
            None,
        )
        if response is None or not isinstance(response.get("results"), list):
            raise NoDataError("la página no trae resultados en el flujo")
        products = [_product(card) for result in response["results"] if isinstance(card := dig(result, "polycard"), dict)]
        return Page(products=[p for p in products if p.id], paging=_paging(response), parser=self.name)


def _paging(response: dict) -> Paging:
    total = 0
    for component in as_list(dig(response, "sidebar", "components")):
        match = _TOTAL_RE.match(str(dig(component, "text") or "").strip())
        if match:
            total = int(match.group(1).replace(".", ""))
            break
    pages = dig(response, "pagination", "page_count")
    page = dig(response, "pagination", "selected_page")
    return Paging(
        total=total,
        pages=min(pages, MAX_PAGES) if isinstance(pages, int) else 0,
        page=page if isinstance(page, int) else 1,
    )


def _product(card: dict) -> Product:
    meta = card.get("metadata") if isinstance(card.get("metadata"), dict) else {}
    product = Product(
        id=str(meta.get("id") or ""),
        product_id=str(meta.get("product_id") or ""),
        category_id=str(meta.get("category_id") or ""),
        domain_id=str(meta.get("domain_id") or ""),
        sponsored=meta.get("is_pad") == "true",
    )
    product.url = _url(product, str(meta.get("url") or ""))
    pictures = as_list(dig(card, "pictures", "pictures"))
    picture = dig(pictures[0], "id") if pictures else None
    if isinstance(picture, str) and picture:
        product.image_url = f"https://http2.mlstatic.com/D_NQ_NP_{picture}-O.webp"
    for component in as_list(card.get("components")):
        kind = dig(component, "type")
        reader = _COMPONENTS.get(kind)
        if reader and kind in component:
            reader(product, component[kind])
    return product


def _url(product: Product, raw: str) -> str:
    """La URL del resultado. Los patrocinados traen la de un contador de
    clics: para esos se arma con los ids."""
    if raw and not product.sponsored:
        return raw if raw.startswith("http") else f"https://{raw}"
    try:
        return urls.item_url(product.id, product.product_id)
    except ValueError:
        return ""


def _text(node) -> str:
    """El texto de un nodo, con sus `{claves}` reemplazadas por el texto del
    valor que nombran (los íconos quedan vacíos)."""
    if isinstance(node, list):
        return " ".join(filter(None, (_text(item) for item in node)))
    if not isinstance(node, dict):
        return ""
    values = {v.get("key"): v for v in as_list(node.get("values")) if isinstance(v, dict)}

    def fill(match: re.Match) -> str:
        value = values.get(match.group(1), {})
        inner = value.get(value.get("type"))
        return _text(inner) if isinstance(inner, dict) else ""

    return " ".join(_PLACEHOLDER_RE.sub(fill, str(node.get("text") or "")).split())


def _read_title(product: Product, data) -> None:
    product.title = str(dig(data, "text") or "").strip()


def _read_price(product: Product, data) -> None:
    amount = dig(data, "current_price", "value")
    if isinstance(amount, (int, float)):
        product.price = Price(amount=amount, currency=str(dig(data, "current_price", "currency") or ""))
    discount = dig(data, "discount_pct")
    if isinstance(discount, int) and discount > 0:
        product.discount_pct = discount
    for label in as_list(dig(data, "price_labels")):
        for value in as_list(dig(label, "values")):
            previous = dig(value, "price")
            if isinstance(previous, dict) and previous.get("previous") and isinstance(previous.get("value"), (int, float)):
                product.previous_price = previous["value"]


def _read_seller(product: Product, data) -> None:
    product.seller = _text(data)
    product.official_store = any(dig(v, "key") == _OFFICIAL_STORE_ICON for v in as_list(dig(data, "values")))


def _read_shipping(product: Product, data) -> None:
    product.shipping = _text(data)
    product.free_shipping = "gratis" in product.shipping.lower()


def _read_condition(product: Product, data) -> None:
    product.condition = _CONDITIONS.get(str(dig(data, "text") or "").strip().lower(), "")


def _read_attributes(product: Product, data) -> None:
    for text in as_list(dig(data, "texts")):
        text = str(text).strip()
        if _YEAR_RE.match(text):
            product.year = int(text)
        elif match := _KM_RE.match(text):
            product.km = int(match.group(1).replace(".", ""))


def _read_location(product: Product, data) -> None:
    product.location = str(dig(data, "text") or "").strip()


_COMPONENTS = {
    "title": _read_title,
    "price": _read_price,
    "seller": _read_seller,
    "shipping_v2": _read_shipping,
    "item_condition": _read_condition,
    "attributes_list": _read_attributes,
    "location": _read_location,
}
