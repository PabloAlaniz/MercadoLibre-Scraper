"""DolarAPI adapter for ExchangeRatePort."""

from __future__ import annotations

import logging

import requests

logger = logging.getLogger(__name__)


class DolarApiExchangeRate:
    """Fetches USD/ARS blue exchange rate from dolarapi.com."""

    URL = "https://dolarapi.com/v1/dolares/blue"

    def get_usd_to_ars_rate(self) -> float | None:
        try:
            response = requests.get(self.URL, timeout=10)
            response.raise_for_status()
            rate: float | None = response.json()["venta"]
        except requests.RequestException:
            logger.exception("Error al obtener la tasa de cambio USD")
            return None
        return rate
