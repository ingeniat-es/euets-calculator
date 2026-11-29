from decimal import Decimal
import pytest

from euets_calculator.engines.fuelleu_engine import FuelEUEngine
from euets_calculator.models.fuel import FuelRecord


def test_original_vlsfo_example_is_corrected_to_annex_ii_wtw():
    r = FuelEUEngine().compute([
        FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"), voyage_type="INTRA")
    ], 2030)
    assert r.total_energy_mj == Decimal("40500000.0000")
    assert r.total_ghg_kgco2eq == Decimal("3715640.000")
    assert r.ghg_intensity_gco2eq_mj == Decimal("91.744")
    assert r.compliance_limit == Decimal("85.69")
    assert r.intensity_gap == Decimal("6.054")
    assert r.compliance_balance_gco2eq == Decimal("-245178800.000")
    assert r.is_compliant is False
    assert r.fuel_eu_penalty_eur == Decimal("156434.20")


def test_extra_eu_scope_half_energy_and_ghg():
    e = FuelEUEngine()
    intra = e.compute([FuelRecord("9123456", "I", "VLSFO", Decimal("1000"), voyage_type="INTRA")], 2030)
    extra = e.compute([FuelRecord("9123456", "E", "VLSFO", Decimal("1000"), voyage_type="EXTRA")], 2030)
    assert extra.total_energy_mj == intra.total_energy_mj / 2
    assert extra.total_ghg_kgco2eq == intra.total_ghg_kgco2eq / 2
    assert extra.ghg_intensity_gco2eq_mj == intra.ghg_intensity_gco2eq_mj


def test_ops_energy_is_zero_numerator_but_denominator_energy():
    e = FuelEUEngine()
    fuel = FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"))
    base = e.compute([fuel], 2025)
    with_ops = e.compute([fuel], 2025, ops_electricity_mj=Decimal("40500000"))
    assert with_ops.total_energy_mj == Decimal("81000000.0000")
    assert with_ops.total_ghg_kgco2eq == base.total_ghg_kgco2eq
    assert with_ops.ghg_intensity_gco2eq_mj == (base.ghg_intensity_gco2eq_mj / 2).quantize(Decimal("0.001"))


def test_rfnbo_multiplier_is_only_2025_to_2033_and_is_not_biofuel_supercredit():
    e = FuelEUEngine()
    fuel = FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"))
    # Explicit RFNBO energy is certification-level input; no generic BIO_FUEL
    # factor is inferred by the engine.
    r2033 = e.compute([fuel], 2033, rfnbo_energy_mj=Decimal("1000000"))
    r2034 = e.compute([fuel], 2034, rfnbo_energy_mj=Decimal("1000000"))
    assert r2033.ghg_intensity_gco2eq_mj < r2034.ghg_intensity_gco2eq_mj


def test_unknown_alternative_fuel_does_not_fall_back_to_92():
    with pytest.raises(ValueError):
        FuelEUEngine().compute([FuelRecord("9123456", "V001", "BIO_FUEL", Decimal("100"))], 2025)


def test_penalty_matches_annex_iv_formula():
    e = FuelEUEngine()
    balance = Decimal("-245195000")
    actual = Decimal("91.74419753086419753086419753086419753086")
    assert e.calculate_penalty_from_balance(balance, actual) == Decimal("156444.53")
