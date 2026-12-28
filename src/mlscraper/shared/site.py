"""El sitio: qué URLs son suyas y cuáles son un bloqueo."""

from __future__ import annotations

from urllib.parse import SplitResult, urlsplit

SITE_DOMAIN = "mercadolibre.com.ar"
# Páginas a las que el sitio manda un pedido que no quiere responder: el
# inicio de sesión y el captcha.
_VERIFICATION_PATHS = ("/gz/account-verification", "/captcha/wall")


def split_url(raw_url: str) -> tuple[SplitResult | None, str]:
    """Las partes de una URL y su host en minúsculas; (None, "") si no se puede leer."""
    try:
        parts = urlsplit((raw_url or "").strip())
        host = (parts.hostname or "").lower()
    except ValueError:
        return None, ""
    return parts, host


def is_site_url(raw_url: str) -> bool:
    """Indica si es una URL absoluta del sitio (cualquier subdominio)."""
    parts, host = split_url(raw_url)
    if parts is None or parts.scheme not in ("http", "https"):
        return False
    return host == SITE_DOMAIN or host.endswith("." + SITE_DOMAIN)


def is_verification_url(raw_url: str) -> bool:
    """Indica si raw_url es una de las páginas a las que el sitio manda un
    pedido que no quiere responder: pide iniciar sesión o resolver un captcha
    en vez de mostrar la búsqueda o la ficha. Quien baja páginas la reconoce
    por la URL final."""
    if not is_site_url(raw_url):
        return False
    path = urlsplit(raw_url.strip()).path.rstrip("/")
    return any(path == p or path.startswith(p + "/") for p in _VERIFICATION_PATHS)
