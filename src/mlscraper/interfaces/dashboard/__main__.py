"""Entry point of the dashboard: `ml-dashboard` or `python -m mlscraper.interfaces.dashboard`."""

from mlscraper.bootstrap import create_product_services, setup_logging
from mlscraper.interfaces.dashboard.app import create_app, dashboard_pace
from mlscraper.interfaces.dashboard.settings import DEBUG, HOST, PORT


def main() -> None:
    setup_logging()
    create_app(create_product_services(pace=dashboard_pace())).run(host=HOST, port=PORT, debug=DEBUG)


if __name__ == "__main__":
    main()
