from decimal import Decimal as D

import pytest

from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord


def rec(kind):
    return FuelRecord("9123456", "V1", "VLSFO", D("1000"), kind)


def cost(kind, coverage=None):
    return ETSEngine().compute([rec(kind)], 2026, D("80"), coverage)[0].computed_cost_eur


@pytest.mark.parametrize("kind,expected", [
    ("INTRA", "253048.00"),
    ("EXTRA", "126524.00"),
    ("extra", "126524.00"),
    ("MIXED", "189786.00"),
])
def test_coverage_from_voyage_type(kind, expected):
    assert cost(kind) == D(expected)


def test_unknown_voyage_type_rejected():
    with pytest.raises(ValueError):
        cost("JUNK")


def test_explicit_coverage_wins():
    assert cost("EXTRA", D("1")) == D("253048.00")


def test_mixed_record_list():
    results = ETSEngine().compute([rec("INTRA"), rec("EXTRA")], 2026, D("80"))
    assert [r.coverage_factor for r in results] == [D("1.0"), D("0.5")]


def test_aggregate_uses_voyage_type():
    total = ETSEngine().compute_voyage_aggregate([rec("EXTRA")], 2026, D("80"))
    assert total.computed_cost_eur == D("126524.00")
