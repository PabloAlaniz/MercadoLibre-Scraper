"""Gramática de las URLs de búsqueda de productos y vehículos. Sin red."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit

from mlscraper.productos.model import (
    CONDITION_NEW,
    CONDITION_USED,
    MAX_PAGES,
    PAGE_SIZE,
    VERTICAL_PRODUCTS,
    VERTICAL_VEHICLES,
)
from mlscraper.shared.errors import InvalidQueryError

SITE_DOMAIN = "mercadolibre.com.ar"
SEARCH_BASE_URLS = {
    VERTICAL_PRODUCTS: f"https://listado.{SITE_DOMAIN}",
    VERTICAL_VEHICLES: f"https://autos.{SITE_DOMAIN}",
}
PRODUCT_BASE_URL = f"https://www.{SITE_DOMAIN}"
ITEM_BASE_URL = f"https://articulo.{SITE_DOMAIN}"

SORT_RELEVANCE = "relevance"
SORT_PRICE_ASC = "price_asc"
SORT_PRICE_DESC = "price_desc"

_SORTS = {"": "", SORT_RELEVANCE: "", SORT_PRICE_ASC: "_OrderId_PRICE", SORT_PRICE_DESC: "_OrderId_PRICE*DESC"}
_CONDITIONS = {"": "", CONDITION_NEW: "_ITEM*CONDITION_2230284", CONDITION_USED: "_ITEM*CONDITION_2230581"}
_NO_INDEX = "_NoIndex_True"
_ID_RE = re.compile(r"^MLA(\d{6,})$")
_ITEM_PATH_RE = re.compile(r"/MLA-(\d{6,})-[^/]*_JM$")
_PRODUCT_PATH_RE = re.compile(r"/p/(MLA\d{6,})$")


@dataclass(frozen=True)
class Query:
    """Una búsqueda por texto."""

    text: str
    vertical: str = VERTICAL_PRODUCTS
    condition: str = ""
    sort: str = ""


def slug(text: str) -> str:
    """El texto como va en la URL: minúsculas, sin tildes, con guiones."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def search_url(query: Query, page: int = 1) -> str:
    """La URL de la página `page` de la búsqueda."""
    base = SEARCH_BASE_URLS.get(query.vertical)
    if base is None:
        raise InvalidQueryError(f"vertical {query.vertical!r} (opciones: {', '.join(SEARCH_BASE_URLS)})")
    words = slug(query.text)
    if not words:
        raise InvalidQueryError("la búsqueda necesita un texto")
    if query.condition not in _CONDITIONS:
        raise InvalidQueryError(f"condición {query.condition!r} (opciones: {CONDITION_NEW}, {CONDITION_USED})")
    if query.sort not in _SORTS:
        raise InvalidQueryError(f"orden {query.sort!r} (opciones: {SORT_RELEVANCE}, {SORT_PRICE_ASC}, {SORT_PRICE_DESC})")
    if not 1 <= page <= MAX_PAGES:
        raise InvalidQueryError(f"página {page}: el sitio muestra de la 1 a la {MAX_PAGES}")
    offset = f"_Desde_{(page - 1) * PAGE_SIZE + 1}" if page > 1 else ""
    return f"{base}/{words}{offset}{_SORTS[query.sort]}{_CONDITIONS[query.condition]}{_NO_INDEX}"


def item_url(item_id: str, product_id: str = "") -> str:
    """La URL de un resultado a partir de sus ids: la del producto de catálogo
    si lo tiene, o la de la publicación."""
    if _ID_RE.match(product_id or ""):
        return f"{PRODUCT_BASE_URL}/p/{product_id}"
    match = _ID_RE.match(item_id or "")
    if not match:
        raise InvalidQueryError(f"id {item_id!r}: se espera MLA seguido de números")
    return f"{ITEM_BASE_URL}/MLA-{match.group(1)}-_JM"


def canonical_url(raw_url: str) -> str:
    """La URL sin parámetros ni fragmento, o "" si no es del sitio."""
    parts = urlsplit((raw_url or "").strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not (host == SITE_DOMAIN or host.endswith("." + SITE_DOMAIN)):
        return ""
    return f"https://{host}{parts.path}"


def ids_from_url(raw_url: str) -> tuple[str, str]:
    """(id de la publicación, id del producto de catálogo) que nombra la URL
    de una ficha; "" el que no nombra."""
    path = urlsplit(canonical_url(raw_url)).path
    if match := _ITEM_PATH_RE.search(path):
        return f"MLA{match.group(1)}", ""
    if match := _PRODUCT_PATH_RE.search(path):
        return "", match.group(1)
    return "", ""
