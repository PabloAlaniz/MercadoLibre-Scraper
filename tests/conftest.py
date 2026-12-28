"""Pytest configuration. The dashboard libraries are replaced by mocks, so the
suite runs without the optional `dashboard` extra."""

import sys
from unittest.mock import MagicMock

for name in ("flask", "dash", "dash.dependencies", "dash.dash_table", "dash_bootstrap_components", "plotly", "plotly.express"):
    sys.modules[name] = MagicMock()
