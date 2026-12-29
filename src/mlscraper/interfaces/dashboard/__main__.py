"""Entry point of the dashboard: `ml-dashboard` or `python -m mlscraper.interfaces.dashboard`."""

from mlscraper.bootstrap import create_price_history, create_product_services, create_property_services, setup_logging
from mlscraper.interfaces.dashboard.app import create_app, dashboard_pace
from mlscraper.interfaces.dashboard.settings import DEBUG, HOST, PORT


def main() -> None:
    setup_logging()
    pace = dashboard_pace()
    app = create_app(create_product_services(pace=pace), create_property_services(pace=pace), create_price_history())
    app.run(host=HOST, port=PORT, debug=DEBUG)


if __name__ == "__main__":
    main()
