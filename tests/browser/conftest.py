"""Pruebas del dashboard en un navegador de verdad, con publicaciones inventadas.

Necesitan el extra `browser` y Chromium (`playwright install chromium`); sin
ellos, se saltean.
"""

import importlib.util

import pytest

from tests.browser.demo import Server

if importlib.util.find_spec("pytest_playwright") is None:
    collect_ignore_glob = ["test_*.py"]


@pytest.fixture
def server(tmp_path):
    """Un dashboard nuevo por prueba: sin búsquedas hechas ni historial."""
    running = Server(tmp_path)
    yield running
    running.stop()


@pytest.fixture
def page(browser, server):
    """Una página en blanco apuntada a ese dashboard, sin animaciones."""
    context = browser.new_context(base_url=server.url, reduced_motion="reduce")
    yield context.new_page()
    context.close()


@pytest.fixture(autouse=True)
def no_browser_errors(page):
    """Ninguna prueba pasa si la página dejó un error en la consola, una
    excepción o algo que la política de contenido tuvo que frenar."""
    problems = []
    page.on("console", lambda message: problems.append(message.text) if message.type == "error" else None)
    page.on("pageerror", lambda error: problems.append(str(error)))
    yield
    assert problems == []
