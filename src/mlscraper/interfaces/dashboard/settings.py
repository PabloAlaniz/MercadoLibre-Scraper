"""Dashboard settings."""
import dash_bootstrap_components as dbc

EXTERNAL_STYLESHEETS = [dbc.themes.BOOTSTRAP]
SERVER_CONFIG = {
    "debug": True,
    "allow_unsafe_werkzeug": True,
    "port": 5003
}
