"""
Pytest configuration and fixtures for MercadoLibre-Scraper tests.

Mocks heavy dependencies to allow unit testing without full stack.
"""
import sys
from unittest.mock import MagicMock

# Mock heavy dependencies before they're imported
mock_flask = MagicMock()
mock_flask.Flask = MagicMock()
sys.modules['flask'] = mock_flask

mock_socketio = MagicMock()
sys.modules['flask_socketio'] = mock_socketio

mock_dash = MagicMock()
sys.modules['dash'] = mock_dash
sys.modules['dash.dash_table'] = mock_dash
sys.modules['dash_bootstrap_components'] = mock_dash
