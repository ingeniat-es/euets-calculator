"""Tests for EU ETS engine."""
import sys
sys.path.insert(0, '../src')

from decimal import Decimal
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord


def test_basic_calculation():
    engine = ETSEngine()
    fr = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000'))
    results = engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
    assert len(results) == 1
    r = results[0]
    # 1000 * 3.114 * 0.70 (2025 phase-in) * 1.0 = 2179.8
    assert r.emissions_tCO2 == Decimal('2179.8000')
    assert r.computed_cost_eur == Decimal('174384.00')
    assert r.phase_in_factor == Decimal('0.70')
    assert r.coverage_factor == Decimal('1.0')


def test_coverage_extra():
    engine = ETSEngine()
    fr = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000'))
    results = engine.compute([fr], 2025, Decimal('80'), Decimal('0.5'))
    # 1000 * 3.114 * 0.70 * 0.5 (extra-EU coverage) = 1089.90
    assert results[0].emissions_tCO2 == Decimal('1089.9000')


def test_phase_in_2026():
    engine = ETSEngine()
    fr = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000'))
    results = engine.compute([fr], 2026, Decimal('80'), Decimal('1.0'))
    # From 2026 the ETS scope includes CH4 x 28 + N2O x 265 (AR5):
    # 1000 x (3.114 + 0.00005*28 + 0.00018*265) x 1.00 x 1.0 = 3163.1 tCO2e
    assert results[0].emissions_tCO2 == Decimal('3163.1000')


def test_bio_fuel():
    engine = ETSEngine()
    fr = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='BIO_FUEL', quantity_mt=Decimal('1000'))
    results = engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
    # 1000 * 0.000 * 0.95 * 1.0 = 0
    assert results[0].emissions_tCO2 == Decimal('0.0000')


def test_methanol():
    engine = ETSEngine()
    fr = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='METHANOL', quantity_mt=Decimal('1000'))
    results = engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
    # 1000 * 1.375 (IMO MEPC.281(70)) * 0.70 * 1.0 = 962.5
    assert results[0].emissions_tCO2 == Decimal('962.5000')


def test_aggregate():
    engine = ETSEngine()
    records = [
        FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('800')),
        FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='LSMGO', quantity_mt=Decimal('200')),
    ]
    result = engine.compute_voyage_aggregate(records, 2025, Decimal('80'), Decimal('1.0'))
    # VLSFO: 800 * 3.114 * 0.70 * 1.0 = 1743.84
    # LSMGO: 200 * 3.206 (IMO MEPC.281(70)) * 0.70 * 1.0 = 448.84
    # Total: 2192.68
    assert result.emissions_tCO2 == Decimal('2192.6800')
    # COMBINED aggregate reports the quantity-weighted EF, not the first record's
    assert result.fuel_type == 'COMBINED'
    assert result.emission_factor == ((Decimal('800') * Decimal('3.114') + Decimal('200') * Decimal('3.206'))
                                      / Decimal('1000')).quantize(Decimal('0.0001'))


def test_coverage_factor_intra():
    engine = ETSEngine()
    assert engine.get_coverage_factor('INTRA') == Decimal('1.0')


def test_coverage_factor_extra():
    engine = ETSEngine()
    assert engine.get_coverage_factor('EXTRA') == Decimal('0.5')


def test_coverage_factor_mixed():
    engine = ETSEngine()
    assert engine.get_coverage_factor('MIXED') == Decimal('0.75')


def test_coverage_factor_override():
    engine = ETSEngine()
    assert engine.get_coverage_factor('INTRA', Decimal('0.8')) == Decimal('0.8')


def test_input_hash():
    engine = ETSEngine()
    fr = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000'))
    results = engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
    assert len(results[0].input_hash) == 64  # SHA-256 hex digest
    assert results[0].input_hash != ''


def test_input_hash_reproducible():
    """Identical inputs must produce the SAME hash (timestamp excluded)."""
    engine = ETSEngine()
    fr1 = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000'))
    fr2 = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000'))
    r1 = engine.compute([fr1], 2025, Decimal('80'), Decimal('1.0'))
    r2 = engine.compute([fr2], 2025, Decimal('80'), Decimal('1.0'))
    assert r1[0].input_hash == r2[0].input_hash


def test_pre_2024_year_rejected():
    """Maritime EU ETS coverage starts in 2024; earlier years must raise."""
    engine = ETSEngine()
    fr = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000'))
    import pytest
    with pytest.raises(ValueError):
        engine.compute([fr], 2023, Decimal('80'), Decimal('1.0'))
