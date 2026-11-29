from decimal import Decimal, getcontext

from euets_calculator.engines.fuelleu_engine import FuelEUEngine
from euets_calculator.models.fuel import FuelRecord


def test_fueleu_uses_unrounded_target_for_balance_and_penalty():
    getcontext().prec = 50
    r = FuelEUEngine().compute([
        FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"), voyage_type="INTRA")
    ], 2030)

    expected_actual = Decimal("91.744197530864197530864197530864197530864197530864")
    expected_target = Decimal("85.6904")
    expected_gap = expected_actual - expected_target
    expected_balance = (expected_target - expected_actual) * Decimal("40500000")

    assert r.ghg_intensity_exact == expected_actual
    assert r.compliance_limit_exact == expected_target
    assert r.intensity_gap_exact == expected_gap
    assert r.compliance_balance_exact_gco2eq == expected_balance
    assert r.compliance_balance_gco2eq == Decimal("-245178800.000")
    assert r.fuel_eu_penalty_eur == Decimal("156434.20")


def test_fueleu_presentation_rounding_does_not_drive_regulatory_balance():
    r = FuelEUEngine().compute([
        FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"), voyage_type="INTRA")
    ], 2030)
    rounded_balance = (r.compliance_limit - r.ghg_intensity_gco2eq_mj) * r.total_energy_mj
    assert rounded_balance != r.compliance_balance_exact_gco2eq


def test_fueleu_json_contains_exact_audit_values():
    r = FuelEUEngine().compute([
        FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"), voyage_type="INTRA")
    ], 2030)
    data = r.to_dict()
    assert Decimal(data["compliance_limit_exact"]) == Decimal("85.6904")
    assert data["compliance_balance_exact_gco2eq"] == str(r.compliance_balance_exact_gco2eq)
