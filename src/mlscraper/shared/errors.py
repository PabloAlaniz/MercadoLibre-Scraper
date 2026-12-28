"""Errores comunes a los núcleos."""
from __future__ import annotations


class ScraperError(Exception):
    """Base de los errores de los núcleos."""


class NoDataError(ScraperError):
    """La página no tiene datos reconocibles."""


class InvalidQueryError(ScraperError, ValueError):
    """El sitio no puede expresar esa búsqueda."""


class BlockedError(ScraperError):
    """El sitio no respondió el pedido: lo mandó a una página de verificación
    (inicio de sesión o captcha). Los núcleos no bajan páginas; lo lanza quien las baja."""
