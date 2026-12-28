"""Gramática de URLs de MercadoLibre Inmuebles (Argentina)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

from inmuebles.model import (
    CURRENCY_ARS,
    CURRENCY_USD,
    OPERATION_RENT,
    OPERATION_SALE,
    OPERATION_TEMP_RENT,
    PAGE_SIZE,
    InvalidQueryError,
    NotListingError,
)

SITE_DOMAIN = "mercadolibre.com.ar"
SEARCH_BASE_URL = f"https://inmuebles.{SITE_DOMAIN}"
DETAIL_BASE_URL = f"https://inmueble.{SITE_DOMAIN}"
_NO_INDEX = "_NoIndex_True"

SORT_RELEVANCE = "relevance"
SORT_PRICE_ASC = "price_asc"
SORT_PRICE_DESC = "price_desc"

OPERATIONS = (OPERATION_SALE, OPERATION_RENT, OPERATION_TEMP_RENT)
PROPERTY_TYPES = ("departamentos", "casas", "ph", "terrenos-lotes", "oficinas")
_SORTS = {"": "", SORT_RELEVANCE: "", SORT_PRICE_ASC: "_OrderId_PRICE", SORT_PRICE_DESC: "_OrderId_PRICE*DESC"}

_LOCATION_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)*$")
_DETAIL_PATH_RE = re.compile(r"^/MLA-(\d{6,})-[^/\\\s]*_JM$")
_ID_RE = re.compile(r"^MLA(\d{6,})$")
_OFFSET_RE = re.compile(r"_Desde_\d+")
_SEARCH_HOST = f"inmuebles.{SITE_DOMAIN}"

_CAPITAL_FEDERAL = "capital-federal"
_BARRIOS_CABA = """agronomia almagro balvanera barracas barrio-norte belgrano
    belgrano-barrancas belgrano-c belgrano-chico belgrano-r boedo botanico caballito chacarita
    coghlan colegiales congreso constitucion flores floresta la-boca las-canitas liniers mataderos
    monserrat monte-castro nueva-pompeya nunez once palermo palermo-chico palermo-hollywood
    palermo-nuevo palermo-soho palermo-viejo parque-avellaneda parque-centenario parque-chacabuco
    parque-chas parque-patricios paternal puerto-madero recoleta retiro saavedra san-cristobal
    san-nicolas san-telmo santa-rita velez-sarsfield versalles villa-crespo villa-del-parque
    villa-devoto villa-gral-mitre villa-lugano villa-luro villa-ortuzar villa-pueyrredon villa-real
    villa-riachuelo villa-soldati villa-urquiza""".split()


@dataclass(frozen=True)
class Count:
    """Filtra por una cantidad: exactamente `exact`, o `min` o más. Uno solo."""

    exact: int = 0
    min: int = 0


@dataclass(frozen=True)
class PriceRange:
    """Rango de precio. El sitio convierte entre monedas."""

    min: int = 0
    max: int = 0
    currency: str = ""  # vacío: USD para venta, ARS para alquileres


@dataclass(frozen=True)
class Query:
    """Una búsqueda, con los nombres que usa la URL del sitio."""

    operation: str = ""
    property_type: str = ""
    location: str = ""  # ruta del sitio: capital-federal/palermo
    rooms: Count | None = None
    bedrooms: Count | None = None
    price: PriceRange | None = None
    sort: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> Query:
        def sub(kind, value):
            return kind(**value) if isinstance(value, dict) else value

        return cls(
            operation=data.get("operation", ""),
            property_type=data.get("property_type", ""),
            location=data.get("location", ""),
            rooms=sub(Count, data.get("rooms")),
            bedrooms=sub(Count, data.get("bedrooms")),
            price=sub(PriceRange, data.get("price")),
            sort=data.get("sort", ""),
        )


def locations() -> list:
    """Ubicaciones conocidas, listas para Query.location: Capital Federal y sus
    barrios. Una búsqueda acepta cualquier ruta del sitio, no solo estas."""
    return [_CAPITAL_FEDERAL] + [f"{_CAPITAL_FEDERAL}/{b}" for b in _BARRIOS_CABA]


def _count_segment(count: Count, one: str, many: str) -> str:
    if count.exact == 1 and count.min == 0:
        return f"1-{one}"
    if 1 < count.exact <= 20 and count.min == 0:
        return f"{count.exact}-{many}"
    if 1 <= count.min <= 20 and count.exact == 0:
        return f"mas-de-{count.min}-{many}"
    raise InvalidQueryError(f"{many}: se admite un valor exacto o un mínimo, entre 1 y 20")


def search_url(query: Query, page: int = 1) -> str:
    """URL de la página `page` (desde 1) de una búsqueda."""
    if not isinstance(page, int) or page < 1:
        raise InvalidQueryError(f"la página empieza en 1 ({page})")
    if query.operation not in OPERATIONS:
        raise InvalidQueryError(f"operación {query.operation!r} (venta, alquiler o alquiler-temporario)")
    segments = []
    if query.property_type:
        if query.property_type not in PROPERTY_TYPES:
            raise InvalidQueryError(f"tipo {query.property_type!r} (opciones: {', '.join(PROPERTY_TYPES)})")
        segments.append(query.property_type)
    segments.append(query.operation)
    if query.bedrooms is not None:
        segments.append(_count_segment(query.bedrooms, "dormitorio", "dormitorios"))
    if query.rooms is not None:
        segments.append(_count_segment(query.rooms, "ambiente", "ambientes"))
    if query.location:
        if not _LOCATION_RE.match(query.location):
            raise InvalidQueryError(f"ubicación {query.location!r} (usá la ruta del sitio, p. ej. capital-federal/palermo)")
        segments.append(query.location)
    if query.sort not in _SORTS:
        raise InvalidQueryError(f"orden {query.sort!r} (relevance, price_asc o price_desc)")
    suffix = f"_Desde_{(page - 1) * PAGE_SIZE + 1}" if page > 1 else ""
    suffix += _SORTS[query.sort]
    if query.price is not None:
        p = query.price
        if p.min < 0 or p.max <= 0 or p.max < p.min:
            raise InvalidQueryError(f"rango de precio {p.min}-{p.max}")
        currency = p.currency or (CURRENCY_USD if query.operation == OPERATION_SALE else CURRENCY_ARS)
        if currency not in (CURRENCY_ARS, CURRENCY_USD):
            raise InvalidQueryError(f"moneda {p.currency!r} (ARS o USD)")
        suffix += f"_PriceRange_{p.min}{currency}-{p.max}{currency}"
    if suffix:
        suffix += _NO_INDEX
    return f"{SEARCH_BASE_URL}/{'/'.join(segments)}/{suffix}"


def _split(raw_url: str):
    try:
        parts = urlsplit((raw_url or "").strip())
        host = (parts.hostname or "").lower()
    except ValueError:
        return None, ""
    return parts, host


def _split_search_url(raw_url: str):
    """Ruta y filtros (sin página ni _NoIndex_True) de una URL de búsqueda
    del sitio, o None si no lo es."""
    parts, host = _split(raw_url)
    if parts is None or parts.scheme not in ("http", "https") or host != _SEARCH_HOST:
        return None
    path, filters = parts.path.strip("/"), ""
    if "_" in path:
        i = path.index("_")
        path, filters = path[:i].rstrip("/"), path[i:]
    if not path or any(c in path + filters for c in " \t\n\\%"):
        return None
    return path, _OFFSET_RE.sub("", filters).replace(_NO_INDEX, "")


def search_page_url(search_url_: str, page: int = 1) -> str:
    """URL de la página `page` (desde 1) de una búsqueda a partir de su URL,
    por ejemplo una pegada del navegador. Conserva los filtros y el orden, y
    descarta la página que traía, la query y el fragmento."""
    if not isinstance(page, int) or page < 1:
        raise InvalidQueryError(f"la página empieza en 1 ({page})")
    split = _split_search_url(search_url_)
    if split is None:
        raise InvalidQueryError(f"{search_url_!r} no es una URL de búsqueda")
    path, filters = split
    suffix = (f"_Desde_{(page - 1) * PAGE_SIZE + 1}" if page > 1 else "") + filters
    if suffix:
        suffix += _NO_INDEX
    return f"{SEARCH_BASE_URL}/{path}/{suffix}"


def search_url_with_sort(search_url_: str, sort: str = "") -> str:
    """Primera página de una búsqueda dada por su URL, con el orden pedido.
    Si la URL ya trae un orden, lo conserva."""
    if sort not in _SORTS:
        raise InvalidQueryError(f"orden {sort!r} (relevance, price_asc o price_desc)")
    split = _split_search_url(search_url_)
    if split is None:
        raise InvalidQueryError(f"{search_url_!r} no es una URL de búsqueda")
    path, filters = split
    if "_OrderId_" not in filters:
        filters = _SORTS[sort] + filters
    if filters:
        filters += _NO_INDEX
    return f"{SEARCH_BASE_URL}/{path}/{filters}"


def search_operation(search_url_: str) -> str | None:
    """Operación de una URL de búsqueda ("" si la URL no la dice), o None si
    no es una URL de búsqueda del sitio."""
    split = _split_search_url(search_url_)
    if split is None:
        return None
    return next((segment for segment in split[0].split("/") if segment in OPERATIONS), "")


def is_site_url(raw_url: str) -> bool:
    """Indica si es una URL absoluta del sitio (cualquier subdominio)."""
    parts, host = _split(raw_url)
    if parts is None or parts.scheme not in ("http", "https"):
        return False
    return host == SITE_DOMAIN or host.endswith("." + SITE_DOMAIN)


def listing_id(raw_url: str) -> str | None:
    """Id del aviso («MLA2293165695») si la URL es su ficha; si no, None. La
    query y el fragmento no cuentan."""
    if not is_site_url(raw_url):
        return None
    parts, _ = _split(raw_url)
    if "%2f" in parts.path.lower():
        return None
    m = _DETAIL_PATH_RE.match(parts.path)
    return f"MLA{m.group(1)}" if m else None


def detail_url(listing_id_: str) -> str:
    """URL de la ficha de un aviso a partir de su id."""
    m = _ID_RE.match((listing_id_ or "").strip())
    if not m:
        raise NotListingError(f"id {listing_id_!r} (se espera MLA y el número)")
    return f"{DETAIL_BASE_URL}/MLA-{m.group(1)}-_JM"


def canonical_url(raw: str) -> str:
    """Vuelve absoluta una URL del sitio y le quita query y fragmento. Acepta
    la forma sin esquema del listado. Si no es del sitio devuelve ""."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    if not is_site_url(raw):
        return ""
    parts, _ = _split(raw)
    return f"https://{parts.netloc.lower()}{quote(parts.path, safe='/%-._~!$&()*+,;=:@' + chr(39))}"
