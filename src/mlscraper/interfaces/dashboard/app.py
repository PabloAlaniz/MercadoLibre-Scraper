"""Dashboard entry point — creates Flask server and Dash app."""
import dash
from flask import Flask
from flask_socketio import SocketIO

from mlscraper.bootstrap import create_product_services, setup_logging
from mlscraper.interfaces.dashboard.callbacks import register_callbacks
from mlscraper.interfaces.dashboard.layout import create_layout, load_index_html
from mlscraper.interfaces.dashboard.notifier import SocketIOProgressNotifier
from mlscraper.interfaces.dashboard.presenter import DashPresenter
from mlscraper.interfaces.dashboard.settings import EXTERNAL_STYLESHEETS, SERVER_CONFIG

server = Flask(__name__)
socketio = SocketIO(server)


class Dashboard:
    def __init__(self):
        setup_logging()
        self.app = dash.Dash(__name__, server=server, external_stylesheets=EXTERNAL_STYLESHEETS)
        self.app.config.suppress_callback_exceptions = True
        self.app.index_string = load_index_html()
        self.app.layout = create_layout()

        self.services = create_product_services(notifier=SocketIOProgressNotifier(socketio))
        self.presenter = DashPresenter(exchange_rate_provider=self.services.exchange_rate)
        register_callbacks(self.app, self.services, self.presenter)

    def run(self):
        socketio.run(server, **SERVER_CONFIG)
