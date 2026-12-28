"""Service: ask the site for pages at a human pace and retry when it blocks."""

from __future__ import annotations

import random
import time
from typing import TYPE_CHECKING

from mlscraper.shared.errors import BlockedError

if TYPE_CHECKING:
    from collections.abc import Callable

    from mlscraper.application.ports import PageFetcherPort
    from mlscraper.shared.pace import Pace


class PacedFetcher:
    """Wraps a PageFetcherPort (and is one). Before each request it waits what
    the `Pace` policy says; when the site blocks, it waits longer and asks for
    the same page again, up to the policy's retries. Once they run out it
    raises BlockedError, so the caller can keep what it already read.

    With `warm_up_url`, the first request of the run is a visit to that page
    (the site's home, say), paced like any other.

    `sleep`, `rnd` and `notify` are injected: tests never wait for real."""

    def __init__(
        self,
        fetcher: PageFetcherPort,
        pace: Pace,
        *,
        sleep: Callable[[float], None] = time.sleep,
        rnd: Callable[[], float] = random.random,
        notify: Callable[[str], None] | None = None,
        warm_up_url: str = "",
    ) -> None:
        self.fetcher = fetcher
        self.pace = pace.validate()
        self._sleep = sleep
        self._rnd = rnd
        self._notify = notify or (lambda _message: None)
        self._warm_up_url = warm_up_url
        self.requests = 0
        self.blocked = False

    def _wait(self, seconds: float) -> None:
        if seconds > 0:
            self._sleep(seconds)

    def fetch(self, url: str) -> bytes:
        if self._warm_up_url:
            warm_up, self._warm_up_url = self._warm_up_url, ""
            self._paced(warm_up)
        return self._paced(url)

    def _paced(self, url: str) -> bytes:
        self._wait(self.pace.delay(self.requests, blocked=self.blocked, rnd=self._rnd()))
        attempt = 0
        while True:
            self.requests += 1
            try:
                return self.fetcher.fetch(url)
            except BlockedError:
                self.blocked = True
                attempt += 1
                wait = self.pace.block_wait_for(attempt)
                if wait is None:
                    raise
                self._notify(
                    f"el sitio bloqueó el pedido; espero {wait:.0f} s y reintento ({attempt} de {self.pace.max_retries})"
                )
                self._wait(wait)
