"""Adapter: download public pages with requests."""

from __future__ import annotations

import requests

from mlscraper.application.ports import PageFetchError
from mlscraper.shared.errors import BlockedError
from mlscraper.shared.site import is_verification_url

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "es-AR,es;q=0.9",
}
# Respuestas con las que el sitio se niega a atender: prohibido y demasiados pedidos.
REFUSED = (403, 429)


class RequestsPageFetcher:
    """Implements PageFetcherPort. Browses like a person would: one session
    that keeps the site's cookies, and each request carries the previous page
    as Referer. A timeout, no waiting and no retries: the caller decides how
    often to ask. A redirect to one of the site's verification pages (login
    or captcha), or an answer that refuses the request (403 or 429), raises
    BlockedError; any other failure, PageFetchError."""

    def __init__(
        self, session: requests.Session | None = None, timeout: float = 30.0, headers: dict[str, str] | None = None
    ) -> None:
        self._session = session or requests.Session()
        self._timeout = timeout
        self._headers = dict(DEFAULT_HEADERS if headers is None else headers)
        self._last_url = ""

    def fetch(self, url: str) -> bytes:
        headers = dict(self._headers)
        if self._last_url:
            headers["Referer"] = self._last_url
        try:
            response = self._session.get(url, headers=headers, timeout=self._timeout)
        except requests.RequestException as error:
            raise PageFetchError(str(error)) from error
        final_url = response.url or url
        if is_verification_url(final_url):
            raise BlockedError(f"el sitio pidió una verificación en vez de responder {url}")
        if response.status_code in REFUSED:
            raise BlockedError(f"el sitio rechazó el pedido de {url} (HTTP {response.status_code})")
        try:
            response.raise_for_status()
        except requests.RequestException as error:
            raise PageFetchError(str(error)) from error
        self._last_url = final_url
        return response.content
