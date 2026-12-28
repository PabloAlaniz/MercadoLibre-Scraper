"""Tests for infrastructure adapters."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, patch


class TestDolarApiExchangeRate:
    """DolarApiExchangeRate should fetch from dolarapi.com."""

    def test_get_rate_success(self):
        from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate

        client = DolarApiExchangeRate()

        with patch("mlscraper.infrastructure.adapters.dolarapi_client.requests.get") as mock_get:
            mock_response = Mock()
            mock_response.json.return_value = {"venta": 1200.0}
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response

            rate = client.get_usd_to_ars_rate()

            assert rate == 1200.0
            mock_get.assert_called_once_with("https://dolarapi.com/v1/dolares/blue", timeout=10)

    def test_get_rate_returns_none_on_error(self):
        import requests

        from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate

        client = DolarApiExchangeRate()

        with patch("mlscraper.infrastructure.adapters.dolarapi_client.requests.get") as mock_get:
            mock_get.side_effect = requests.RequestException("Network error")

            rate = client.get_usd_to_ars_rate()

            assert rate is None


class TestCsvProductExporter:
    """CsvProductExporter should write CSV files."""

    def test_export_creates_file(self):
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CsvProductExporter(tmpdir, ";")

            data = [
                {"title": "Product 1", "price": "100"},
                {"title": "Product 2", "price": "200"},
            ]
            exporter.export(data, "test product")

            assert (Path(tmpdir) / "test-product.csv").exists()

    def test_export_creates_directory_if_missing(self):
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

        with tempfile.TemporaryDirectory() as tmpdir:
            subdir = Path(tmpdir) / "new_subdir"
            exporter = CsvProductExporter(str(subdir), ";")

            data = [{"title": "Product 1", "price": "100"}]
            exporter.export(data, "test")

            assert (subdir / "test.csv").exists()

    def test_export_uses_correct_separator(self):
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CsvProductExporter(tmpdir, "|")

            data = [{"title": "Product 1", "price": "100"}]
            exporter.export(data, "test")

            assert "|" in (Path(tmpdir) / "test.csv").read_text()
