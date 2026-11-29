"""Golden accuracy tests for the EU ETS calculator.

These cases are pinned to the OFFICIAL EU ETS maritime / FuelEU Maritime
parameters so that any regulatory drift in the engine is caught immediately:

* Phase-in schedule — Directive 2003/87/EC as amended by Directive (EU)
  2023/959, Art. 3ga: surrender obligation applies to
    - 40% of covered emissions in 2024
    - 70% of covered emissions in 2025
    - 100% of covered emissions from 2026 onwards
  Confirmed against multiple independent regulatory sources (EU Commission
  Climate Action, DNV, ICAP, UK P&I, EU Sustainable Ships), all in exact
  agreement. A prior revision of this test file pinned these to 85%/95%,
  which was itself the error, not the fix — see EU_ETS_AUDIT.md.
* Coverage — intra-EU voyages: 100% of emissions; extra-EU voyages: 50%.
* Default CO2 emission factors per fuel (tCO2/t fuel) per IMO Resolution
  MEPC.281(70), which EU MRV Regulation (EU) 2015/757 Annex I incorporates
  by reference.
* FuelEU Maritime GHG-intensity reduction schedule per Reg. (EU) 2023/1805
  Annex I: 2%/6%/14.5%/31%/62%/80% at 2025/2030/2035/2040/2045/2050
  respectively, against a 91.16 gCO2eq/MJ 2020 baseline.

Golden-case convention: every expected value below is hand-computed from the
official parameters — NOT derived from the engine output.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from decimal import Decimal

import pytest

from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord


def _compute(fuel_type: str, quantity_mt: Decimal, year: int,
             coverage: Decimal = Decimal("1.0"),
             eua_price: Decimal = Decimal("80")):
    engine = ETSEngine()
    record = FuelRecord("9123456", "V001", fuel_type, quantity_mt)
    results = engine.compute([record], year, eua_price, coverage)
    assert len(results) == 1
    return results[0]


# ---------------------------------------------------------------------------
# Phase-in schedule (official EU Commission values)
# ---------------------------------------------------------------------------

def test_phase_in_2024_is_40_percent():
    """Golden: 2024 phase-in = 40% of covered emissions."""
    r = _compute("VLSFO", Decimal("1000"), 2024)
    # 1000 t x 3.114 EF x 0.40 phase-in x 1.0 coverage = 1245.6 tCO2
    assert r.phase_in_factor == Decimal("0.40")
    assert r.emissions_tCO2 == Decimal("1245.6000")


def test_phase_in_2025_is_70_percent():
    """Golden: 2025 phase-in = 70% of covered emissions."""
    r = _compute("VLSFO", Decimal("1000"), 2025)
    # 1000 t x 3.114 EF x 0.70 phase-in x 1.0 coverage = 2179.8 tCO2
    assert r.phase_in_factor == Decimal("0.70")
    assert r.emissions_tCO2 == Decimal("2179.8000")


def test_phase_in_2026_is_100_percent():
    """Golden: from 2026 the full (100%) emissions are covered, including CH4/N2O."""
    for year in (2026, 2027, 2028):
        r = _compute("VLSFO", Decimal("1000"), year)
        assert r.phase_in_factor == Decimal("1.00")
        # CO2-only basis: 1000 t x 3.114 EF = 3114.0 tCO2. From 2026 the
        # ETS scope adds CH4 x 28 + N2O x 265 (AR5):
        # 1000 x (3.114 + 0.00005*28 + 0.00018*265) = 3163.1 tCO2e
        assert r.emissions_tCO2 == Decimal("3163.1000")


def test_phase_in_schedule_is_monotonic_and_bounded():
    """Phase-in must be non-decreasing and always within [0, 1]."""
    factors = []
    for year in range(2024, 2031):
        r = _compute("VLSFO", Decimal("1"), year)
        factors.append((year, r.phase_in_factor))
    values = [f for _, f in factors]
    assert all(Decimal("0") <= v <= Decimal("1") for v in values)
    assert values == sorted(values)
    # Exact official schedule
    assert (2024, Decimal("0.40")) in factors
    assert (2025, Decimal("0.70")) in factors
    assert (2026, Decimal("1.00")) in factors


# ---------------------------------------------------------------------------
# Coverage rules
# ---------------------------------------------------------------------------

def test_intra_eu_coverage_is_100_percent():
    """Golden: intra-EU voyages — 100% of emissions covered."""
    r = _compute("VLSFO", Decimal("1000"), 2025, coverage=Decimal("1.0"))
    assert r.coverage_factor == Decimal("1.0")
    assert r.emissions_tCO2 == Decimal("2179.8000")


def test_extra_eu_coverage_is_50_percent():
    """Golden: extra-EU voyages — 50% of emissions covered."""
    r = _compute("VLSFO", Decimal("1000"), 2025, coverage=Decimal("0.5"))
    # 1000 x 3.114 x 0.70 x 0.5 = 1089.90 tCO2
    assert r.emissions_tCO2 == Decimal("1089.9000")


def test_coverage_factor_helpers():
    engine = ETSEngine()
    assert engine.get_coverage_factor("INTRA") == Decimal("1.0")
    assert engine.get_coverage_factor("EXTRA") == Decimal("0.5")


# ---------------------------------------------------------------------------
# Emission factors (official defaults, tCO2/t fuel) — IMO MEPC.281(70)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fuel_type,expected_ef", [
    ("VLSFO", Decimal("3.114")),
    ("HFO", Decimal("3.114")),
    ("MGO", Decimal("3.206")),
    ("LNG", Decimal("2.750")),
    ("METHANOL", Decimal("1.375")),
])
def test_emission_factors_match_regulation(fuel_type, expected_ef):
    """Golden: default emission factors match the IMO MEPC.281(70) table."""
    r = _compute(fuel_type, Decimal("1"), 2026)
    assert r.emission_factor == expected_ef


@pytest.mark.parametrize("fuel_type", ["BIO_FUEL", "AMMONIA", "HYDROGEN"])
def test_zero_carbon_fuels_produce_no_emissions(fuel_type):
    """Golden: biogenic/zero-carbon fuels carry zero direct emissions."""
    r = _compute(fuel_type, Decimal("1000"), 2025)
    assert r.emissions_tCO2 == Decimal("0.0000")
    assert r.computed_cost_eur == Decimal("0.00")


# ---------------------------------------------------------------------------
# Cost golden cases
# ---------------------------------------------------------------------------

def test_cost_golden_case_2025():
    """Golden: 1000 t VLSFO, intra-EU, 2025, EUA @ EUR80/tCO2.

    Emissions = 1000 x 3.114 x 0.70 = 2179.80 tCO2
    Cost      = 2179.80 x 80        = EUR174,384.00
    """
    r = _compute("VLSFO", Decimal("1000"), 2025, eua_price=Decimal("80"))
    assert r.emissions_tCO2 == Decimal("2179.8000")
    assert r.computed_cost_eur == Decimal("174384.00")


def test_cost_golden_case_2024_extra_eu():
    """Golden: 2000 t VLSFO, extra-EU (50%), 2024, EUA @ EUR70/tCO2.

    Emissions = 2000 x 3.114 x 0.40 x 0.5 = 1245.60 tCO2
    Cost      = 1245.60 x 70             = EUR87,192.00
    """
    r = _compute("VLSFO", Decimal("2000"), 2024, coverage=Decimal("0.5"),
                 eua_price=Decimal("70"))
    assert r.emissions_tCO2 == Decimal("1245.6000")
    assert r.computed_cost_eur == Decimal("87192.00")


def test_aggregate_golden_case():
    """Golden: multi-fuel voyage aggregate (2025, intra-EU).

    VLSFO 800 t: 800 x 3.114 x 0.70 = 1743.84
    LSMGO 200 t: 200 x 3.206 x 0.70 = 448.84
    Total      = 2192.68 tCO2; cost @ EUR80 = EUR175,414.40
    """
    engine = ETSEngine()
    records = [
        FuelRecord("9123456", "V001", "VLSFO", Decimal("800")),
        FuelRecord("9123456", "V001", "LSMGO", Decimal("200")),
    ]
    result = engine.compute_voyage_aggregate(
        records, 2025, Decimal("80"), Decimal("1.0")
    )
    assert result.emissions_tCO2 == Decimal("2192.6800")
    assert result.computed_cost_eur == Decimal("175414.40")


def test_negative_quantity_rejected():
    """Input validation: negative fuel quantities must be rejected."""
    engine = ETSEngine()
    record = FuelRecord("9123456", "V001", "VLSFO", Decimal("-1"))
    with pytest.raises(ValueError):
        engine.compute([record], 2025, Decimal("80"), Decimal("1.0"))


# ---------------------------------------------------------------------------
# FuelEU Maritime limits — Reg (EU) 2023/1805 Annex I
#   2% by 2025, 6% by 2030, 14.5% by 2035, 31% by 2040, 62% by 2045,
#   80% by 2050 (linear interpolation; no reduction before 2025).
#   Baseline: 91.16 gCO2eq/MJ (2020 fleet average, per Annex I).
# ---------------------------------------------------------------------------

def test_fuelleu_limit_milestones():
    """Golden: Annex I milestone limits (vs 91.16 gCO2eq/MJ baseline)."""
    from euets_calculator.engines.fuelleu_engine import FuelEUEngine
    engine = FuelEUEngine()
    assert engine.get_vlcc(2025) == Decimal("89.34")   # 91.16 x (1 - 0.02)
    assert engine.get_vlcc(2030) == Decimal("85.69")   # 91.16 x (1 - 0.06)
    assert engine.get_vlcc(2035) == Decimal("77.94")   # 91.16 x (1 - 0.145)
    assert engine.get_vlcc(2040) == Decimal("62.90")   # 91.16 x (1 - 0.31)
    assert engine.get_vlcc(2045) == Decimal("34.64")   # 91.16 x (1 - 0.62)
    assert engine.get_vlcc(2050) == Decimal("18.23")   # 91.16 x (1 - 0.80)


def test_fuelleu_limit_interpolation_and_bounds():
    """Golden: Article 4(2) flat five-year bands (no interpolation); no
    reduction before 2025 (the first band); capped at the 2050 value
    afterwards."""
    from euets_calculator.engines.fuelleu_engine import FuelEUEngine
    engine = FuelEUEngine()
    assert engine.get_vlcc(2024) == Decimal("91.16")   # before 2025: baseline
    assert engine.get_vlcc(2029) == Decimal("89.34")   # 2025-2029 band: -2%
    assert engine.get_vlcc(2034) == Decimal("85.69")   # 2030-2034 band: -6%
    assert engine.get_vlcc(2060) == Decimal("18.23")   # capped at 80% (2050 value)
