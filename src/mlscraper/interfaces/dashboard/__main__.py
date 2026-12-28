"""Entry point of the dashboard: `ml-dashboard` or `python -m mlscraper.interfaces.dashboard`."""

from mlscraper.interfaces.dashboard.app import Dashboard


def main() -> None:
    Dashboard().run()


if __name__ == "__main__":
    main()
