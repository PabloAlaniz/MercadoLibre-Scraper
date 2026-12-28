import importlib.util
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGGING_SETUP_PATH = ROOT / "src" / "mlscraper" / "infrastructure" / "logging_setup.py"


def _load_logging_setup():
    spec = importlib.util.spec_from_file_location("logging_setup_under_test", LOGGING_SETUP_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_setup_logging_sets_levels():
    logging_setup = _load_logging_setup()
    logging_setup.setup_logging()

    assert logging.getLogger("urllib3").level == logging.ERROR
    assert logging.getLogger("werkzeug").level == logging.ERROR
    assert logging.getLogger("socketio").level == logging.WARNING
