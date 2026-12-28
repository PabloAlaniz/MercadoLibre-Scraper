"""Service: express a price in pesos and in dollars."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mlscraper.application.ports import ExchangeRatePort
    from mlscraper.shared.records import Price

ARS, USD = "ARS", "USD"


class PriceConversionService:
    """Converts with the rate of an injected provider, asked once."""

    def __init__(self, exchange_rate_provider: ExchangeRatePort) -> None:
        self.exchange_rate_provider = exchange_rate_provider
        self._rate: float | None = None
        self._asked = False

    def rate(self) -> float | None:
        """Pesos per dollar, or None when the provider has no rate."""
        if not self._asked:
            rate = self.exchange_rate_provider.get_usd_to_ars_rate()
            self._rate = rate if isinstance(rate, (int, float)) and rate > 0 else None
            self._asked = True
        return self._rate

    def both(self, price: Price | None) -> tuple[float | None, float | None]:
        """(pesos, dollars) of a price. The side that needs the rate is None
        when there is none; both are None for a price in another currency."""
        if price is None or price.currency not in (ARS, USD):
            return None, None
        rate = self.rate()
        if price.currency == ARS:
            return price.amount, round(price.amount / rate, 2) if rate else None
        return round(price.amount * rate, 2) if rate else None, price.amount

    def in_currency(self, price: Price | None, currency: str) -> float | None:
        """A price in pesos ("ARS") or in dollars ("USD"), so that prices
        published in either can be compared. None when it cannot be told."""
        ars, usd = self.both(price)
        if currency == ARS:
            return ars
        return usd if currency == USD else None
