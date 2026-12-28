"""Tests for infrastructure adapters."""
import os
import tempfile
from unittest.mock import Mock, patch


class TestDolarApiExchangeRate:
    """DolarApiExchangeRate should fetch from dolarapi.com."""

    def test_get_rate_success(self):
        from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate

        client = DolarApiExchangeRate()

        with patch('mlscraper.infrastructure.adapters.dolarapi_client.requests.get') as mock_get:
            mock_response = Mock()
            mock_response.json.return_value = {'venta': 1200.0}
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response

            rate = client.get_usd_to_ars_rate()

            assert rate == 1200.0
            mock_get.assert_called_once_with("https://dolarapi.com/v1/dolares/blue", timeout=10)

    def test_get_rate_returns_none_on_error(self):
        import requests

        from mlscraper.infrastructure.adapters.dolarapi_client import DolarApiExchangeRate

        client = DolarApiExchangeRate()

        with patch('mlscraper.infrastructure.adapters.dolarapi_client.requests.get') as mock_get:
            mock_get.side_effect = requests.RequestException('Network error')

            rate = client.get_usd_to_ars_rate()

            assert rate is None


class TestCsvProductExporter:
    """CsvProductExporter should write CSV files."""

    def test_export_creates_file(self):
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CsvProductExporter(tmpdir, ';')

            data = [
                {'title': 'Product 1', 'price': '100'},
                {'title': 'Product 2', 'price': '200'},
            ]
            exporter.export(data, 'test product')

            expected_file = os.path.join(tmpdir, 'test-product.csv')
            assert os.path.exists(expected_file)

    def test_export_creates_directory_if_missing(self):
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

        with tempfile.TemporaryDirectory() as tmpdir:
            subdir = os.path.join(tmpdir, 'new_subdir')
            exporter = CsvProductExporter(subdir, ';')

            data = [{'title': 'Product 1', 'price': '100'}]
            exporter.export(data, 'test')

            assert os.path.exists(subdir)
            assert os.path.exists(os.path.join(subdir, 'test.csv'))

    def test_export_uses_correct_separator(self):
        from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CsvProductExporter(tmpdir, '|')

            data = [{'title': 'Product 1', 'price': '100'}]
            exporter.export(data, 'test')

            file_path = os.path.join(tmpdir, 'test.csv')
            with open(file_path) as f:
                content = f.read()
            assert '|' in content
