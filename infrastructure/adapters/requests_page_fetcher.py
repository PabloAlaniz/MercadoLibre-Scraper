"""Adapter: download public pages with requests."""
from __future__ import annotations

import requests

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "es-AR,es;q=0.9",
}


class RequestsPageFetcher:
    """Implements PageFetcherPort. One session, a timeout and no retries: the
    caller decides how often to ask."""

    def __init__(self, session: requests.Session | None = None, timeout: float = 30.0, headers: dict | None = None):
        self._session = session or requests.Session()
        self._timeout = timeout
        self._headers = dict(DEFAULT_HEADERS if headers is None else headers)

    def fetch(self, url: str) -> bytes:
        response = self._session.get(url, headers=self._headers, timeout=self._timeout)
        response.raise_for_status()
        return response.content
