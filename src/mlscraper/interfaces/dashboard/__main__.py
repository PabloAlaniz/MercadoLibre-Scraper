"""Entry point of the dashboard: `ml-dashboard` or `python -m mlscraper.interfaces.dashboard`."""

from mlscraper.bootstrap import create_price_history, create_product_services, create_property_services, setup_logging
from mlscraper.interfaces.dashboard.settings import DEBUG, HOST, PORT

NEEDS_FLASK = 'El dashboard necesita Flask. Instalalo con: pip install "mlscraper[dashboard]"'


def main() -> None:
    try:
        # Flask es un extra: se importa acá para poder decir qué falta.
        from mlscraper.interfaces.dashboard.app import create_app, dashboard_pace  # noqa: PLC0415
    except ModuleNotFoundError as error:
        if error.name != "flask":
            raise
        raise SystemExit(NEEDS_FLASK) from None
    setup_logging()
    pace = dashboard_pace()
    app = create_app(create_product_services(pace=pace), create_property_services(pace=pace), create_price_history())
    app.run(host=HOST, port=PORT, debug=DEBUG)


if __name__ == "__main__":
    main()
