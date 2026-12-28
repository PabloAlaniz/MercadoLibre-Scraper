"""Estadísticas de precio: rango habitual, precios fuera de rango, grupos y precio por m²."""

import pytest

from mlscraper.application.services.price_conversion import PriceConversionService
from mlscraper.application.services.price_stats import cheapest_first, price_per_m2, summarize, summarize_by
from mlscraper.inmuebles import Features, Listing
from mlscraper.productos import Price


def test_summary_of_a_search():
    summary = summarize([100, 110, 120, 130, 140, 150, 160, 170, 180])
    assert (summary.count, summary.minimum, summary.maximum, summary.median) == (9, 100, 180, 140)
    assert (summary.q1, summary.q3) == (120, 160)
    assert (summary.low_fence, summary.high_fence) == (60, 220) and summary.reliable


@pytest.mark.parametrize(
    ("amount", "position"),
    [
        (50, "very_low"),
        (60, "low"),
        (119, "low"),
        (120, "usual"),
        (160, "usual"),
        (161, "high"),
        (220, "high"),
        (221, "very_high"),
    ],
)
def test_position_of_a_price(amount, position):
    assert summarize([100, 110, 120, 130, 140, 150, 160, 170, 180]).position(amount) == position


def test_summary_with_few_or_odd_prices():
    assert summarize([]) is None and summarize([0, -5]) is None
    one = summarize([0, 500])
    assert (one.count, one.median, one.q1, one.q3, one.reliable) == (1, 500, 500, 500, False)
    few = summarize([100, 200, 300, 9000])
    assert not few.reliable and few.position(9000) == "usual" and few.position(1) == "usual"
    assert summarize([100, 100, 100, 100, 100]).position(100) == "usual"
    assert summarize([100, 100, 100, 100, 100]).position(99) == "very_low"
    assert summarize(iter([3, 1, 2])).median == 2


def test_an_outlier_does_not_move_the_usual_range():
    prices = [100, 105, 110, 115, 120, 125, 130]
    with_outlier = summarize([*prices, 5000])
    assert with_outlier.position(5000) == "very_high" and with_outlier.position(115) == "usual"
    assert abs(with_outlier.median - summarize(prices).median) < 5


def test_summary_by_group():
    pairs = [("Palermo", 3000), ("Palermo", 3200), ("Caballito", 2000), ("", 9999), ("Palermo", 3100), ("Almagro", 2100)]
    groups = summarize_by(pairs)
    assert list(groups) == ["Palermo", "Almagro", "Caballito"]
    assert (groups["Palermo"].count, groups["Palermo"].median) == (3, 3100)
    assert summarize_by([("Palermo", 0)]) == {}


def test_price_per_m2():
    def listing(total=None, covered=None):
        return Listing(id="MLA1", features=Features(total_area_m2=total, covered_area_m2=covered))

    assert price_per_m2(150000, listing(total=50, covered=45)) == 3000
    assert price_per_m2(150000, listing(covered=45)) == 3333.33
    assert price_per_m2(150000, listing()) is None and price_per_m2(None, listing(total=50)) is None
    assert price_per_m2(150000, listing(total=0)) is None and price_per_m2(0, listing(total=50)) is None


def test_cheapest_first():
    assert cheapest_first([300, None, 100, 200, None]) == [2, 3, 0, 1, 4]
    assert cheapest_first([]) == []


def test_prices_in_one_currency():
    class Rate:
        def __init__(self, rate):
            self.rate = rate

        def get_usd_to_ars_rate(self):
            return self.rate

    service = PriceConversionService(Rate(1000))
    assert service.in_currency(Price(150000, "ARS"), "USD") == 150
    assert service.in_currency(Price(150, "USD"), "USD") == 150
    assert service.in_currency(Price(150, "USD"), "ARS") == 150000
    assert service.in_currency(Price(150, "USD"), "BRL") is None and service.in_currency(None, "USD") is None
    without = PriceConversionService(Rate(None))
    assert without.in_currency(Price(150, "USD"), "USD") == 150 and without.in_currency(Price(150, "USD"), "ARS") is None
