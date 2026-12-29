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
            rate = response.json()["venta"]
        except (requests.RequestException, ValueError, KeyError, TypeError):
            logger.exception("Error al obtener la tasa de cambio USD")
            return None
        if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not rate > 0:
            logger.error("La cotización del dólar no es un número válido: %r", rate)
            return None
        return float(rate)
