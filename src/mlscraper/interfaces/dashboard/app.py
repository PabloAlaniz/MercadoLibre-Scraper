"""Dashboard entry point — creates Flask server and Dash app."""

import dash
from flask import Flask

from mlscraper.bootstrap import create_product_services, setup_logging
from mlscraper.interfaces.dashboard.callbacks import register_callbacks
from mlscraper.interfaces.dashboard.layout import create_layout, load_index_html
from mlscraper.interfaces.dashboard.presenter import DashPresenter
from mlscraper.interfaces.dashboard.settings import DEBUG, EXTERNAL_STYLESHEETS, PORT


class Dashboard:
    def __init__(self) -> None:
        setup_logging()
        self.server = Flask(__name__)
        self.app = dash.Dash(__name__, server=self.server, external_stylesheets=EXTERNAL_STYLESHEETS)  # type: ignore[arg-type]
        self.app.config.suppress_callback_exceptions = True
        self.app.index_string = load_index_html()
        self.app.layout = create_layout()

        self.services = create_product_services()
        self.presenter = DashPresenter(self.services.price_conversion)
        register_callbacks(self.app, self.services, self.presenter)

    def run(self) -> None:
        self.app.run(debug=DEBUG, port=PORT)
