"""Tests for infrastructure adapters."""

import csv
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


def exported(tmp_path, data, name="test", separator=";"):
    """Exporta y devuelve las filas del archivo, encabezado incluido."""
    from mlscraper.infrastructure.adapters.csv_exporter import CsvProductExporter

    CsvProductExporter(str(tmp_path), separator).export(data, name)
    with (tmp_path / f"{name.replace(' ', '-')}.csv").open(newline="", encoding="utf-8") as file:
        return list(csv.reader(file, delimiter=separator))


def test_export_writes_every_row_under_its_column(tmp_path):
    data = [{"title": "Notebook; 15 pulgadas", "price": 100}, {"title": 'Con "comillas"', "price": 200}]
    assert exported(tmp_path, data, "test product") == [
        ["", "title", "price"],
        ["0", "Notebook; 15 pulgadas", "100"],
        ["1", 'Con "comillas"', "200"],
    ]


def test_export_uses_the_separator_it_was_given(tmp_path):
    assert exported(tmp_path, [{"title": "a|b", "price": 1}], separator="|")[1] == ["0", "a|b", "1"]


def test_export_creates_the_directory_if_missing(tmp_path):
    assert exported(tmp_path / "nueva" / "carpeta", [{"title": "x"}])[1] == ["0", "x"]


def test_export_of_nothing_is_an_empty_file_not_a_failure(tmp_path):
    assert exported(tmp_path, []) == [[""]]


def test_export_keeps_formulas_as_text(tmp_path):
    assert exported(tmp_path, [{"title": "=1+1", "price": -5}])[1] == ["0", "'=1+1", "-5"]
