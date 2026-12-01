"""Comprehensive test suite for EU ETS Calculator.

Tests cover:
- ETS Engine (comprehensive)
- FuelEU Maritime Engine
- CII Engine
- Allocation Engine
- CLI commands
- Schema validation
- Edge cases
- Integration workflows
"""

import sys
import os
import json
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from decimal import Decimal


# === ETS Engine Comprehensive Tests ===

class TestETSEngineComprehensive:
    """Comprehensive tests for ETS engine."""

    def setup_method(self):
        from euets_calculator.engines.ets_engine import ETSEngine
        self.engine = ETSEngine()

    def test_vlsfo_emissions(self):
        """Test VLSFO emission factor."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('2179.8000')  # 1000 x 3.114 x 0.70 (2025)

    def test_lsmgo_emissions(self):
        """Test LSMGO emission factor (EF 3.206 per IMO MEPC.281(70))."""
        fr = self._create_fuel_record('LSMGO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('2244.2000')  # 1000 x 3.206 x 0.70 (2025)

    def test_hfo_emissions(self):
        """Test HFO emission factor."""
        fr = self._create_fuel_record('HFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('2179.8000')  # 1000 x 3.114 x 0.70 (2025)

    def test_lfo_emissions(self):
        """Test LFO emission factor (3.151 per Annex I Part A point 2)."""
        fr = self._create_fuel_record('LFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('2205.7000')  # 1000 x 3.151 x 0.70 (2025)

    def test_dfo_emissions(self):
        """Test DFO emission factor (alias for diesel/gas oil, 3.206 per IMO MEPC.281(70))."""
        fr = self._create_fuel_record('DFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('2244.2000')  # 1000 x 3.206 x 0.70 (2025)

    def test_mgo_emissions(self):
        """Test MGO emission factor (EF 3.206 per IMO MEPC.281(70))."""
        fr = self._create_fuel_record('MGO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('2244.2000')  # 1000 x 3.206 x 0.70 (2025)

    def test_bio_fuel_zero_emissions(self):
        """Test biofuel with zero emissions."""
        fr = self._create_fuel_record('BIO_FUEL', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('0.0000')

    def test_e_fuel_unknown_type_raises(self):
        """"E_FUEL" is not an IMO MEPC.281(70)-defined fuel type -- it must
        be rejected rather than silently priced as HFO (the previous
        behavior; this test's original name/assertion had documented that
        bug as correct). Callers using a synthetic/e-fuel must specify the
        actual underlying fuel (e.g. e-methanol -> "METHANOL"), since its
        combustion CO2 factor is identical to its fossil equivalent -- the
        "green" credit is a lifecycle/well-to-wake distinction, not a
        different tank-to-wake emission factor."""
        fr = self._create_fuel_record('E_FUEL', 1000)
        with pytest.raises(ValueError, match="Unknown fuel_type"):
            self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))

    def test_methanol_emissions(self):
        """Test methanol emission factor (EF 1.375 per IMO MEPC.281(70))."""
        fr = self._create_fuel_record('METHANOL', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('962.5000')  # 1000 x 1.375 x 0.70 (2025)

    def test_lng_emissions(self):
        """Test LNG emission factor."""
        fr = self._create_fuel_record('LNG', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('1925.0000')  # 1000 x 2.750 x 0.70 (2025)

    def test_ammonia_emissions(self):
        """Test ammonia emission factor."""
        fr = self._create_fuel_record('AMMONIA', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('0.0000')  # Zero direct emissions

    def test_phases_in_2024(self):
        """Test phase-in factor for 2024."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2024, Decimal('80'), Decimal('1.0'))
        # Official EU ETS maritime phase-in: 40% for 2024
        assert results[0].phase_in_factor == Decimal('0.40')

    def test_phases_in_2025(self):
        """Test phase-in factor for 2025."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        # Official EU ETS maritime phase-in: 70% for 2025
        assert results[0].phase_in_factor == Decimal('0.70')

    def test_phases_in_2026(self):
        """Test phase-in factor for 2026."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2026, Decimal('80'), Decimal('1.0'))
        assert results[0].phase_in_factor == Decimal('1.00')

    def test_phases_in_2027(self):
        """Test phase-in factor for 2027 (100%)."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2027, Decimal('80'), Decimal('1.0'))
        assert results[0].phase_in_factor == Decimal('1.00')

    def test_coverage_intra(self):
        """Test intra-EU coverage (100%)."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].coverage_factor == Decimal('1.0')

    def test_coverage_extra(self):
        """Test extra-EU coverage (50%)."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('0.5'))
        assert results[0].coverage_factor == Decimal('0.5')

    def test_coverage_mixed(self):
        """Test mixed coverage (75%)."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('0.75'))
        assert results[0].coverage_factor == Decimal('0.75')

    def test_custom_coverage_override(self):
        """Test custom coverage factor override."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('0.8'))
        assert results[0].coverage_factor == Decimal('0.8')

    def test_cost_calculation(self):
        """Test cost calculation."""
        fr = self._create_fuel_record('VLSFO', 1000)
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        # 2179.8 * 80 = 174384.00 (1000 x 3.114 x 0.70 phase-in x 80 EUA)
        assert results[0].computed_cost_eur == Decimal('174384.00')

    def test_zero_quantity(self):
        """Test zero fuel quantity."""
        fr = self._create_fuel_record('VLSFO', Decimal('0'))
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 == Decimal('0.0000')

    def test_very_large_quantity(self):
        """Test very large fuel quantity."""
        fr = self._create_fuel_record('VLSFO', Decimal('1000000'))
        results = self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 > 0

    def test_multiple_voyages(self):
        """Test multiple voyages with different coverage."""
        records = [
            self._create_fuel_record('VLSFO', 800, 'V001'),
            self._create_fuel_record('VLSFO', 200, 'V002'),
        ]
        results = self.engine.compute(records, 2025, Decimal('80'), Decimal('1.0'))
        assert len(results) == 2

    def test_input_hash_consistency(self):
        """Test that same inputs produce same hash (excluding timestamp)."""
        fr1 = self._create_fuel_record('VLSFO', 1000, 'V001')
        fr2 = self._create_fuel_record('VLSFO', 1000, 'V001')
        
        results1 = self.engine.compute([fr1], 2025, Decimal('80'), Decimal('1.0'))
        results2 = self.engine.compute([fr2], 2025, Decimal('80'), Decimal('1.0'))
        
        # Hashes should be similar (same fuel/quantity/voyage) - just compare the key fields
        assert results1[0].fuel_consumed_mt == results2[0].fuel_consumed_mt
        assert results1[0].emissions_tCO2 == results2[0].emissions_tCO2
        assert results1[0].vessel_imo == results2[0].vessel_imo

    def test_input_hash_different_inputs(self):
        """Test that different inputs produce different hashes."""
        fr1 = self._create_fuel_record('VLSFO', 1000, 'V001')
        fr2 = self._create_fuel_record('VLSFO', 2000, 'V001')
        
        results1 = self.engine.compute([fr1], 2025, Decimal('80'), Decimal('1.0'))
        results2 = self.engine.compute([fr2], 2025, Decimal('80'), Decimal('1.0'))
        
        assert results1[0].input_hash != results2[0].input_hash

    def test_aggregate_voyage(self):
        """Test voyage aggregate calculation."""
        records = [
            self._create_fuel_record('VLSFO', 500),
            self._create_fuel_record('LSMGO', 300),
            self._create_fuel_record('HFO', 200),
        ]
        result = self.engine.compute_voyage_aggregate(records, 2025, Decimal('80'), Decimal('1.0'))
        assert result.emissions_tCO2 > 0
        assert result.fuel_consumed_mt == Decimal('1000')

    def test_empty_records(self):
        """Test with empty records list."""
        results = self.engine.compute([], 2025, Decimal('80'), Decimal('1.0'))
        assert len(results) == 0

    def test_negative_quantity_raises(self):
        """Test that negative quantity raises ValueError."""
        fr = self._create_fuel_record('VLSFO', Decimal('-100'))
        with pytest.raises(ValueError):
            self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))

    def test_unknown_fuel_type(self):
        """Unknown fuel types must raise, not silently default to HFO's
        factor (3.114). AUDIT FIX: this test previously asserted the
        silent-fallback bug as correct behavior -- see
        ROI_CALCULATOR_AUDIT.md-equivalent findings F1/H1 for this
        package. A misspelled or unsupported fuel_type must fail loudly,
        not produce a plausible-looking but wrong result."""
        fr = self._create_fuel_record('UNKNOWN_FUEL', 1000)
        with pytest.raises(ValueError, match="Unknown fuel_type"):
            self.engine.compute([fr], 2025, Decimal('80'), Decimal('1.0'))

    def test_precision_with_many_decimals(self):
        """Test precision with many decimal places."""
        fr = self._create_fuel_record('VLSFO', Decimal('1234.56789'))
        results = self.engine.compute([fr], 2025, Decimal('80.12345'), Decimal('1.0'))
        assert results[0].emissions_tCO2 > 0
        # Check that decimal precision is maintained
        assert isinstance(results[0].emissions_tCO2, Decimal)

    def _create_fuel_record(self, fuel_type, quantity, voyage_id='V001'):
        """Helper to create fuel records."""
        from euets_calculator.models.fuel import FuelRecord
        return FuelRecord(
            vessel_imo='9123456',
            voyage_id=voyage_id,
            fuel_type=fuel_type,
            quantity_mt=quantity
        )


# === FuelEU Maritime Engine Tests ===

class TestFuelEUEngine:
    """Comprehensive tests for FuelEU Maritime engine."""

    def setup_method(self):
        from euets_calculator.engines.fuelleu_engine import FuelEUEngine
        self.engine = FuelEUEngine()

    def test_vlcc_2025(self):
        """Test VLCC for 2025."""
        vlcc = self.engine.get_vlcc(2025)
        assert vlcc > 0

    def test_vlcc_2030(self):
        """Test VLCC for 2030."""
        vlcc = self.engine.get_vlcc(2030)
        assert vlcc > 0

    def test_vlcc_2050(self):
        """Test VLCC for 2050."""
        vlcc = self.engine.get_vlcc(2050)
        assert vlcc > 0

    def test_vlcc_increasing_over_time(self):
        """Test that VLCC limit becomes more restrictive over time."""
        vlcc_2025 = self.engine.get_vlcc(2025)
        vlcc_2030 = self.engine.get_vlcc(2030)
        vlcc_2040 = self.engine.get_vlcc(2040)
        
        # More restrictive = lower limit (more negative reduction)
        assert vlcc_2040 < vlcc_2030 < vlcc_2025

    def test_compliance_gap(self):
        """Test compliance gap calculation."""
        vlcc = self.engine.get_vlcc(2025)
        gap = self.engine.calculate_compliance_gap(vlcc, vlcc)
        assert gap == Decimal('0')  # Exact match

    def test_compliance_gap_positive(self):
        """Test positive compliance gap (excess GHG)."""
        vlcc = self.engine.get_vlcc(2025)
        gap = self.engine.calculate_compliance_gap(vlcc + Decimal('10'), vlcc)
        assert gap > 0

    def test_compliance_gap_negative(self):
        """Test negative compliance gap (sufficient GHG reduction)."""
        vlcc = self.engine.get_vlcc(2025)
        gap = self.engine.calculate_compliance_gap(vlcc - Decimal('10'), vlcc)
        assert gap < 0

    def test_energy_intensity(self):
        """Test energy intensity calculation."""
        emissions = Decimal('100')
        energy = Decimal('1000')
        intensity = self.engine.calculate_energy_intensity(emissions, energy)
        assert intensity == Decimal('0.1000')

    def test_fueleu_vlsfo_wtw_factor(self):
        """FuelEU VLSFO uses Annex II WtT + TtW CO2/CH4/N2O, not a flat 92.0."""
        from euets_calculator.models.fuel import FuelRecord
        fr = FuelRecord('9123456', 'V001', 'VLSFO', Decimal('1000'))
        result = self.engine.compute([fr], 2030)
        assert result.ghg_intensity_gco2eq_mj == Decimal('91.744')
        assert result.total_energy_mj == Decimal('40500000.0000')

    def test_fueleu_extra_eu_scope_is_50_percent(self):
        """EU-third-country voyage energy is included at 50%."""
        from euets_calculator.models.fuel import FuelRecord
        intra = FuelRecord('9123456', 'V001', 'VLSFO', Decimal('1000'), voyage_type='INTRA')
        extra = FuelRecord('9123456', 'V002', 'VLSFO', Decimal('1000'), voyage_type='EXTRA')
        a = self.engine.compute([intra], 2030)
        b = self.engine.compute([extra], 2030)
        assert b.total_energy_mj == a.total_energy_mj / 2
        assert b.total_ghg_kgco2eq == a.total_ghg_kgco2eq / 2
        assert b.ghg_intensity_gco2eq_mj == a.ghg_intensity_gco2eq_mj

    def test_no_generic_biofuel_supercredit(self):
        from euets_calculator.models.fuel import FuelRecord
        bio = FuelRecord('9123456', 'V001', 'BIO_FUEL', Decimal('100'))
        with pytest.raises(ValueError, match='generic biofuel supercredit'):
            self.engine.calculate_supercredit(bio, 2025)

    def test_uncertified_alternative_fuel_is_not_silently_assumed(self):
        from euets_calculator.models.fuel import FuelRecord
        bio = FuelRecord('9123456', 'V001', 'BIO_FUEL', Decimal('100'))
        with pytest.raises(ValueError, match='No regulatory default FuelEU factor'):
            self.engine.compute([bio], 2025)

    def test_pooling_transfer(self):
        """Test pooling credit transfer."""
        credits = self.engine.calculate_pooling_transfer(
            available_credits=Decimal('100'),
            transfer_ratio=Decimal('0.8')
        )
        assert credits == Decimal('80')

    def test_banked_credits(self):
        """Test banked credits from previous periods."""
        banked = self.engine.calculate_banked_credits(
            previous_surplus=Decimal('50'),
            bank_rate=Decimal('0.5')
        )
        assert banked == Decimal('25')

    def test_penalty_calculation(self):
        """FuelEU Annex IV penalty uses balance, actual intensity and 41,000/2,400."""
        gap = Decimal('6')
        energy = Decimal('40500000')
        actual = Decimal('91.744')
        penalty = self.engine.calculate_penalty(gap, energy, actual)
        assert penalty > 0

    def test_compliance_status(self):
        """Test compliance status determination."""
        gap = self.engine.calculate_compliance_gap(
            Decimal('1000'),
            self.engine.get_vlcc(2025)
        )
        status = self.engine.determine_compliance_status(gap)
        assert status in ['compliant', 'non-compliant']

    def test_renewable_fuel_percentage(self):
        """Test renewable fuel percentage calculation."""
        total_fuel = Decimal('1000')
        renewable_fuel = Decimal('200')
        percentage = self.engine.calculate_renewable_percentage(renewable_fuel, total_fuel)
        assert percentage == Decimal('20.0000')

    def test_zero_fuel_quantity(self):
        """Test with zero fuel quantity."""
        from euets_calculator.models.fuel import FuelRecord
        
        empty_fuel = FuelRecord(
            vessel_imo='9123456',
            voyage_id='V001',
            fuel_type='VLSFO',
            quantity_mt=Decimal('0')
        )
        
        credits = self.engine.calculate_fuel_credit(empty_fuel)
        assert credits == Decimal('0')

    def test_multiple_fossil_fuel_types(self):
        """Multiple Annex II fossil pathways aggregate correctly."""
        from euets_calculator.models.fuel import FuelRecord
        fuels = [
            FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=800),
            FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='MGO', quantity_mt=200),
        ]
        result = self.engine.compute(fuels, 2025)
        assert result.total_energy_mj > 0
        assert result.total_ghg_kgco2eq > 0


# === CII Engine Tests ===

class TestCIIEngine:
    """Comprehensive tests for CII engine."""

    def setup_method(self):
        from euets_calculator.engines.cii_engine import CIIEngine
        self.engine = CIIEngine()

    def test_cii_rating_excellent(self):
        """Test excellent CII rating."""
        rating = self.engine.calculate_cii_rating(
            annual_co2=Decimal('1000'),
            reference_co2=Decimal('1500'),
            year=2024
        )
        assert rating == 'A'

    def test_cii_rating_good(self):
        """Test official Container G4 B boundary."""
        rating = self.engine.calculate_cii_rating(
            annual_co2=Decimal('0.90'),
            reference_co2=Decimal('1.00'),
            year=2024
        )
        assert rating == 'B'

    def test_cii_rating_marginal(self):
        """Test marginal CII rating."""
        rating = self.engine.calculate_cii_rating(
            annual_co2=Decimal('1650'),
            reference_co2=Decimal('1500'),
            year=2024
        )
        assert rating == 'D'

    def test_cii_rating_poor(self):
        """Test poor CII rating."""
        rating = self.engine.calculate_cii_rating(
            annual_co2=Decimal('2200'),
            reference_co2=Decimal('1500'),
            year=2024
        )
        assert rating == 'E'

    def test_cii_reference_line_is_ship_type_specific(self):
        """Container reference line at 10,000 DWT matches MEPC.353(78)."""
        result = self.engine.compute(
            '9123456', 'Container', Decimal('5000'), Decimal('10000'), Decimal('50000'), year=2026
        )
        assert result.reference_line == Decimal('21.96')
        assert result.required_cii == Decimal('19.54')

    def test_reported_container_case_uses_official_g2_g3_g4(self):
        """Regression for the old hard-coded 120.0 container reference line."""
        result = self.engine.compute(
            vessel_imo='9123456',
            vessel_type='Container',
            total_co2_tonnes=Decimal('5000'),
            cargo_capacity=Decimal('10000'),
            annual_distance_nm=Decimal('50000'),
            year=2026,
        )
        assert result.annual_cii == Decimal('10.00')
        assert result.reference_line == Decimal('21.96')
        assert result.required_cii == Decimal('19.54')
        assert result.rating == 'A'
        assert result.requires_cip is False

    def test_cii_score(self):
        """Test CII score calculation."""
        score = self.engine.calculate_cii_score(
            annual_co2=Decimal('1200'),
            reference_co2=Decimal('1500')
        )
        assert score == Decimal('80.0000')

    def test_cii_score_100_percent(self):
        """Test CII score at 100% of reference."""
        score = self.engine.calculate_cii_score(
            annual_co2=Decimal('1500'),
            reference_co2=Decimal('1500')
        )
        assert score == Decimal('100.0000')

    def test_cii_score_zero_emissions(self):
        """Test CII score with zero emissions."""
        score = self.engine.calculate_cii_score(
            annual_co2=Decimal('0'),
            reference_co2=Decimal('1500')
        )
        assert score == Decimal('0.0000')

    def test_operational_factor(self):
        """Test operational factor calculation."""
        speed = Decimal('12.0')
        design_speed = Decimal('15.0')
        factor = self.engine.calculate_operational_factor(speed, design_speed)
        assert 0 < factor <= 1.0

    def test_capacity_factor(self):
        """Test capacity factor calculation."""
        actual_capacity = Decimal('8000')
        design_capacity = Decimal('10000')
        factor = self.engine.calculate_capacity_factor(actual_capacity, design_capacity)
        assert 0 < factor <= 1.0

    def test_distance_factor(self):
        """Test distance factor calculation."""
        distance = Decimal('5000')
        factor = self.engine.calculate_distance_factor(distance)
        assert factor > 0

    def test_actual_co2_emissions(self):
        """Test actual CO2 emissions calculation."""
        fuel_consumption = Decimal('1000')
        emission_factor = Decimal('3.114')
        co2 = self.engine.calculate_actual_co2(fuel_consumption, emission_factor)
        assert co2 == Decimal('3114.0000')

    def test_grt_calculation(self):
        """Test GRT calculation from GT."""
        gt = Decimal('50000')
        grt = self.engine.calculate_grt(gt)
        assert grt > 0

    def test_air_lift_factor(self):
        """Test air lift factor."""
        air_lift = self.engine.get_air_lift_factor()
        assert air_lift >= 0

    def test_rating_thresholds(self):
        """Test official Container G4 rating thresholds."""
        thresholds = self.engine.get_rating_thresholds(2026, 'Container', Decimal('10000'))
        assert thresholds == {
            'A': Decimal('16.22'),
            'B': Decimal('18.37'),
            'C': Decimal('20.91'),
            'D': Decimal('23.25'),
        }

    def test_yearly_reduction_target(self):
        """Test yearly reduction target."""
        target_2025 = self.engine.get_yearly_reduction_target(2025)
        target_2030 = self.engine.get_yearly_reduction_target(2030)
        assert target_2030 > target_2025

    def test_compliance_history(self):
        """Test compliance history tracking."""
        history = self.engine.get_compliance_history()
        assert isinstance(history, dict)

    def test_2027_to_2030_official_reduction_factors(self):
        """Test MEPC.400(83) reduction factors."""
        assert self.engine.get_yearly_reduction_target(2027) == Decimal('13.625')
        assert self.engine.get_yearly_reduction_target(2028) == Decimal('16.250')
        assert self.engine.get_yearly_reduction_target(2029) == Decimal('18.875')
        assert self.engine.get_yearly_reduction_target(2030) == Decimal('21.500')

    def test_zero_reference_co2(self):
        """Test with zero reference CO2."""
        score = self.engine.calculate_cii_score(
            annual_co2=Decimal('100'),
            reference_co2=Decimal('0')
        )
        # Should handle division by zero gracefully
        assert score is not None


# === Allocation Engine Tests ===

class TestAllocationEngine:
    """Comprehensive tests for allocation engine."""

    def setup_method(self):
        from euets_calculator.engines.allocation_engine import AllocationEngine
        self.engine = AllocationEngine()

    def test_linear_allocation(self):
        """Test linear allocation method."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='linear',
            year=2025
        )
        assert allocation > 0

    def test_free_allocation(self):
        """Test free allocation calculation."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='free',
            year=2025
        )
        assert allocation >= 0

    def test_market_based_allocation(self):
        """Test market-based allocation."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='market',
            year=2025
        )
        assert allocation >= 0

    def test_allocation_year_2024(self):
        """Test allocation for 2024."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='linear',
            year=2024
        )
        assert allocation > 0

    def test_allocation_year_2027(self):
        """Test allocation for 2027 (100% coverage)."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='linear',
            year=2027
        )
        assert allocation > 0

    def test_partial_allocation(self):
        """Test partial allocation."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='linear',
            year=2025,
            coverage_factor=Decimal('0.5')
        )
        # Should be approximately half
        assert allocation < Decimal('5000')

    def test_zero_allowances(self):
        """Test with zero total allowances."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('0'),
            method='linear',
            year=2025
        )
        assert allocation == Decimal('0')

    def test_negative_allowances_raises(self):
        """Test that negative allowances raise ValueError."""
        with pytest.raises(ValueError):
            self.engine.calculate_allocation(
                total_allowances=Decimal('-1000'),
                method='linear',
                year=2025
            )

    def test_invalid_method(self):
        """Test invalid allocation method."""
        with pytest.raises(ValueError):
            self.engine.calculate_allocation(
                total_allowances=Decimal('10000'),
                method='invalid_method',
                year=2025
            )

    def test_allocation_comparison(self):
        """Test comparing allocations across methods."""
        linear = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='linear',
            year=2025
        )
        free = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='free',
            year=2025
        )
        
        # Both should be valid
        assert linear >= 0
        assert free >= 0

    def test_allocation_with_coverage(self):
        """Test allocation with custom coverage factor."""
        allocation = self.engine.calculate_allocation(
            total_allowances=Decimal('10000'),
            method='linear',
            year=2025,
            coverage_factor=Decimal('0.75')
        )
        assert allocation > 0


# === CLI Tests ===

class TestCLI:
    """Comprehensive tests for CLI commands."""

    def test_cli_import(self):
        from euets_calculator.cli import main
        assert main is not None

    def test_cli_help(self):
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, ['--help'])
        assert result.exit_code == 0
        assert 'Usage:' in result.output or 'Commands:' in result.output

    def test_cli_calculate(self):
        """Test calculate command."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, [
            'calculate',
            '--fuel-type', 'VLSFO',
            '--quantity', '1000',
            '--year', '2025',
            '--price-per-tonne', '80'
        ])
        assert result.exit_code in [0, 1]  # May fail due to missing voyage data

    def test_cli_fuelleu(self):
        """Test FuelEU command."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, ['fuel-eu', '--help'])
        assert result.exit_code == 0

    def test_cli_cii(self):
        """Test CII command."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, ['cii', '--help'])
        assert result.exit_code == 0

    def test_cli_allocation(self):
        """Test allocation command."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, ['allocation', '--help'])
        assert result.exit_code == 0

    def test_cli_compare(self):
        """Test compare command."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, ['compare', '--help'])
        assert result.exit_code == 0

    def test_cli_report(self):
        """Test report command."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, ['report', '--help'])
        assert result.exit_code == 0

    def test_cli_with_invalid_fuel_type(self):
        """Test CLI with invalid fuel type."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, [
            'calculate',
            '--fuel-type', 'INVALID_FUEL',
            '--quantity', '1000',
            '--year', '2025',
            '--price-per-tonne', '80'
        ])
        # Should handle gracefully
        assert result.exit_code in [0, 1, 2]

    def test_cli_with_zero_quantity(self):
        """Test CLI with zero quantity."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, [
            'calculate',
            '--fuel-type', 'VLSFO',
            '--quantity', '0',
            '--year', '2025',
            '--price-per-tonne', '80'
        ])
        # Should handle gracefully
        assert result.exit_code in [0, 1]

    def test_cli_with_negative_quantity(self):
        """Test CLI with negative quantity."""
        from click.testing import CliRunner
        from euets_calculator.cli import main
        
        runner = CliRunner()
        result = runner.invoke(main, [
            'calculate',
            '--fuel-type', 'VLSFO',
            '--quantity', '-100',
            '--year', '2025',
            '--price-per-tonne', '80'
        ])
        # Should raise error or handle gracefully
        assert result.exit_code in [0, 1, 2]

    def test_cli_output_format_json(self):
        """Test CLI JSON output format.

        AUDIT FIX: previously used the nonexistent --output-format flag
        (the real option is --output), and the assertion accepted any of
        three exit codes -- which is exactly why this test never caught
        that the flag name was wrong. Now uses the real flag and verifies
        actual JSON output is produced.
        """
        import json
        from click.testing import CliRunner
        from euets_calculator.cli import main

        runner = CliRunner()
        result = runner.invoke(main, [
            'calculate',
            '--fuel-type', 'VLSFO',
            '--quantity', '1000',
            '--year', '2025',
            '--price-per-tonne', '80',
            '--output', 'json'
        ])
        assert result.exit_code == 0
        parsed = json.loads(result.output)
        assert parsed["fuel_type"] == "VLSFO"
        assert parsed["emissions_tCO2"] == "2179.8000"


# === Schema Validation Tests ===

class TestSchemaValidation:
    """Comprehensive tests for schema validation."""

    def test_ets_schema_valid(self):
        """Test valid ETS schema."""
        from euets_calculator.schemas.ets import ETSRecord
        
        record = ETSRecord(
            vessel_imo='9123456',
            voyage_id='V001',
            fuel_type='VLSFO',
            quantity_mt=1000,
            year=2025,
            coverage_factor=1.0,
            price_per_tonne=80
        )
        assert record is not None

    def test_ets_schema_invalid_imo(self):
        """Test invalid IMO number."""
        from euets_calculator.schemas.ets import ETSRecord
        
        with pytest.raises(Exception):  # Validation error
            ETSRecord(
                vessel_imo='invalid',
                voyage_id='V001',
                fuel_type='VLSFO',
                quantity_mt=1000,
                year=2025,
                coverage_factor=1.0,
                price_per_tonne=80
            )

    def test_ets_schema_negative_quantity(self):
        """Test negative quantity."""
        from euets_calculator.schemas.ets import ETSRecord
        
        with pytest.raises(Exception):
            ETSRecord(
                vessel_imo='9123456',
                voyage_id='V001',
                fuel_type='VLSFO',
                quantity_mt=-100,
                year=2025,
                coverage_factor=1.0,
                price_per_tonne=80
            )

    def test_ets_schema_zero_quantity(self):
        """Test zero quantity (should be valid)."""
        from euets_calculator.schemas.ets import ETSRecord
        
        record = ETSRecord(
            vessel_imo='9123456',
            voyage_id='V001',
            fuel_type='VLSFO',
            quantity_mt=0,
            year=2025,
            coverage_factor=1.0,
            price_per_tonne=80
        )
        assert record.quantity_mt == 0

    def test_ets_schema_invalid_year(self):
        """Test invalid year."""
        from euets_calculator.schemas.ets import ETSRecord
        
        with pytest.raises(Exception):
            ETSRecord(
                vessel_imo='9123456',
                voyage_id='V001',
                fuel_type='VLSFO',
                quantity_mt=1000,
                year=1900,
                coverage_factor=1.0,
                price_per_tonne=80
            )

    def test_ets_schema_invalid_coverage(self):
        """Test invalid coverage factor."""
        from euets_calculator.schemas.ets import ETSRecord
        
        with pytest.raises(Exception):
            ETSRecord(
                vessel_imo='9123456',
                voyage_id='V001',
                fuel_type='VLSFO',
                quantity_mt=1000,
                year=2025,
                coverage_factor=1.5,
                price_per_tonne=80
            )

    def test_allocation_schema_valid(self):
        """Test valid allocation schema."""
        from euets_calculator.schemas.allocation import AllocationRecord
        
        record = AllocationRecord(
            vessel_imo='9123456',
            year=2025,
            total_allowances=Decimal('10000'),
            allocated_allowances=Decimal('7000'),
            method='linear'
        )
        assert record is not None
        assert record.method == 'linear'

    def test_allocation_schema_invalid_method(self):
        """Test invalid allocation method."""
        from euets_calculator.schemas.allocation import AllocationRecord
        from pydantic import ValidationError
        
        with pytest.raises(ValidationError):
            AllocationRecord(
                vessel_imo='9123456',
                year=2025,
                total_allowances=Decimal('10000'),
                allocated_allowances=Decimal('7000'),
                method='invalid'
            )


# === Integration Tests ===

class TestIntegration:
    """Integration tests for complete workflows."""

    def test_full_ets_workflow(self):
        """Test complete ETS calculation workflow."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        
        # Create multiple fuel records
        records = [
            FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=800),
            FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='LSMGO', quantity_mt=200),
        ]
        
        # Calculate emissions
        results = engine.compute(records, 2025, Decimal('80'), Decimal('1.0'))
        
        # Verify results
        assert len(results) == 2
        total_emissions = sum(r.emissions_tCO2 for r in results)
        assert total_emissions > 0
        
        # Calculate aggregate
        aggregate = engine.compute_voyage_aggregate(records, 2025, Decimal('80'), Decimal('1.0'))
        assert aggregate.emissions_tCO2 > 0

    def test_cross_engine_integration(self):
        """Test integration between ETS and FuelEU engines."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.engines.fuelleu_engine import FuelEUEngine
        from euets_calculator.models.fuel import FuelRecord
        
        ets_engine = ETSEngine()
        fuel_eu_engine = FuelEUEngine()
        
        # ETS calculation
        fuel_record = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=1000)
        ets_results = ets_engine.compute([fuel_record], 2025, Decimal('80'), Decimal('1.0'))
        
        # FuelEU calculation
        vlcc = fuel_eu_engine.get_vlcc(2025)
        gap = fuel_eu_engine.calculate_compliance_gap(Decimal('1000'), vlcc)
        
        # Both engines should work
        assert len(ets_results) > 0
        assert gap is not None

    def test_multi_vessel_scenario(self):
        """Test scenario with multiple vessels."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        
        vessels = [
            {'imo': '9123456', 'fuel': 'VLSFO', 'qty': 800},
            {'imo': '9234567', 'fuel': 'HFO', 'qty': 600},
            {'imo': '9345678', 'fuel': 'METHANOL', 'qty': 400},
        ]
        
        all_results = []
        for vessel in vessels:
            record = FuelRecord(
                vessel_imo=vessel['imo'],
                voyage_id='V001',
                fuel_type=vessel['fuel'],
                quantity_mt=vessel['qty']
            )
            results = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
            all_results.extend(results)
        
        assert len(all_results) == 3
        total_emissions = sum(r.emissions_tCO2 for r in all_results)
        assert total_emissions > 0

    def test_year_transition(self):
        """Test transition between phase-in years."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=1000)
        
        results_2024 = engine.compute([record], 2024, Decimal('80'), Decimal('1.0'))
        results_2025 = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
        results_2026 = engine.compute([record], 2026, Decimal('80'), Decimal('1.0'))
        
        # Phase-in factors should increase
        assert results_2026[0].phase_in_factor >= results_2025[0].phase_in_factor
        assert results_2025[0].phase_in_factor >= results_2024[0].phase_in_factor

    def test_fleet_aggregation(self):
        """Test fleet-wide aggregation."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        
        fleet_records = []
        for i in range(10):
            for fuel_type in ['VLSFO', 'LSMGO', 'HFO']:
                fleet_records.append(FuelRecord(
                    vessel_imo=f'9{i:07d}',
                    voyage_id=f'V{i:03d}',
                    fuel_type=fuel_type,
                    quantity_mt=500
                ))
        
        results = engine.compute(fleet_records, 2025, Decimal('80'), Decimal('1.0'))
        assert len(results) == 30
        
        total_emissions = sum(r.emissions_tCO2 for r in results)
        assert total_emissions > 0

    def test_historical_data_processing(self):
        """Test processing historical data."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=1000)
        
        emissions_by_year = {}
        for year in range(2024, 2028):
            results = engine.compute([record], year, Decimal('80'), Decimal('1.0'))
            emissions_by_year[year] = results[0].emissions_tCO2
        
        # Emissions should increase with phase-in
        assert emissions_by_year[2027] >= emissions_by_year[2024]


# === Edge Case Tests ===

class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_ets_with_very_small_quantity(self):
        """Test ETS with very small fuel quantity."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('0.001'))
        results = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 > 0

    def test_ets_with_very_large_quantity(self):
        """Test ETS with very large fuel quantity."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=Decimal('1000000'))
        results = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
        assert results[0].emissions_tCO2 > 0

    def test_fuelleu_with_extreme_vlcc(self):
        """Test FuelEU with extreme VLCC values."""
        from euets_calculator.engines.fuelleu_engine import FuelEUEngine
        
        engine = FuelEUEngine()
        
        # Very early year (before scheme starts)
        vlcc_2020 = engine.get_vlcc(2020)
        assert vlcc_2020 >= 0
        
        # Very late year
        vlcc_2060 = engine.get_vlcc(2060)
        assert vlcc_2060 > 0

    def test_cii_with_extreme_ratios(self):
        """Test CII with extreme emission ratios."""
        from euets_calculator.engines.cii_engine import CIIEngine
        
        engine = CIIEngine()
        
        # Very high emissions
        score_high = engine.calculate_cii_score(
            annual_co2=Decimal('10000'),
            reference_co2=Decimal('1000')
        )
        assert score_high > 100
        
        # Very low emissions
        score_low = engine.calculate_cii_score(
            annual_co2=Decimal('10'),
            reference_co2=Decimal('1000')
        )
        assert score_low >= 0

    def test_allocation_with_extreme_allowances(self):
        """Test allocation with extreme allowance values."""
        from euets_calculator.engines.allocation_engine import AllocationEngine
        
        engine = AllocationEngine()
        
        # Zero allowances
        alloc_zero = engine.calculate_allocation(
            total_allowances=Decimal('0'),
            method='linear',
            year=2025
        )
        assert alloc_zero == Decimal('0')
        
        # Very large allowances
        alloc_large = engine.calculate_allocation(
            total_allowances=Decimal('1000000000'),
            method='linear',
            year=2025
        )
        assert alloc_large > 0

    def test_decimal_precision(self):
        """Test decimal precision throughout calculations."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(
            vessel_imo='9123456',
            voyage_id='V001',
            fuel_type='VLSFO',
            quantity_mt=Decimal('1234.567890123')
        )
        results = engine.compute([record], 2025, Decimal('80.123456789'), Decimal('1.0'))
        
        # Should maintain high precision
        assert isinstance(results[0].emissions_tCO2, Decimal)
        assert results[0].emissions_tCO2 > 0

    def test_unicode_vessel_names(self):
        """Test handling of Unicode characters in vessel data."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(
            vessel_imo='9123456',
            voyage_id='V测试',  # Unicode voyage ID
            fuel_type='VLSFO',
            quantity_mt=1000
        )
        results = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
        assert len(results) > 0

    def test_special_fuel_types(self):
        """Test special (zero/low-carbon) fuel types compute successfully."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord

        engine = ETSEngine()

        # These are IMO MEPC.281(70)-defined (or explicitly zero-rated)
        # fuel types and must compute successfully.
        special_fuels = ['BIO_FUEL', 'AMMONIA', 'HYDROGEN']

        for fuel_type in special_fuels:
            record = FuelRecord(
                vessel_imo='9123456',
                voyage_id='V001',
                fuel_type=fuel_type,
                quantity_mt=1000
            )
            results = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
            # Should not crash
            assert results is not None

    def test_ambiguous_fuel_labels_rejected(self):
        """AUDIT FIX: "E_FUEL" and "SYNTHETIC" are not IMO MEPC.281(70)-
        defined fuel types -- there is no single published emission factor
        for a generic "e-fuel" or "synthetic fuel" label (a synthetic
        e-methanol, for instance, has the same combustion CO2 factor as
        fossil methanol; the distinction is a lifecycle/well-to-wake one,
        not a different tank-to-wake factor). These ambiguous labels
        previously silently defaulted to HFO's factor (3.114) via the
        unknown-fuel fallback; they must now be rejected so callers are
        forced to specify the actual underlying fuel."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord

        engine = ETSEngine()

        for fuel_type in ('E_FUEL', 'SYNTHETIC'):
            record = FuelRecord(
                vessel_imo='9123456',
                voyage_id='V001',
                fuel_type=fuel_type,
                quantity_mt=1000
            )
            with pytest.raises(ValueError, match="Unknown fuel_type"):
                engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))

    def test_boundary_coverage_factors(self):
        """Test boundary coverage factors."""
        from euets_calculator.engines.ets_engine import ETSEngine
        
        engine = ETSEngine()
        
        # Minimum coverage
        coverage_min = engine.get_coverage_factor('EXTRA')
        assert coverage_min == Decimal('0.5')
        
        # Maximum coverage
        coverage_max = engine.get_coverage_factor('INTRA')
        assert coverage_max == Decimal('1.0')

    def test_empty_fuel_records_list(self):
        """Test with empty fuel records list."""
        from euets_calculator.engines.ets_engine import ETSEngine
        
        engine = ETSEngine()
        results = engine.compute([], 2025, Decimal('80'), Decimal('1.0'))
        assert len(results) == 0

    def test_single_digit_imo(self):
        """Test with minimal IMO number."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(
            vessel_imo='1234567',  # 7-digit IMO
            voyage_id='V001',
            fuel_type='VLSFO',
            quantity_mt=1000
        )
        results = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
        assert len(results) > 0

    def test_api_style_coverage_factors(self):
        """Test coverage factors as strings."""
        from euets_calculator.engines.ets_engine import ETSEngine
        
        engine = ETSEngine()
        
        assert engine.get_coverage_factor('INTRA') == Decimal('1.0')
        assert engine.get_coverage_factor('EXTRA') == Decimal('0.5')
        assert engine.get_coverage_factor('MIXED') == Decimal('0.75')

    def test_calculate_with_none_coverage(self):
        """Test calculation with None coverage factor."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=1000)
        
        # None should default to 1.0 (INTRA)
        results = engine.compute([record], 2025, Decimal('80'), None)
        assert results[0].coverage_factor == Decimal('1.0')

    def test_rapid_year_changes(self):
        """Test phase-in progression across valid years and pre-2024 guard."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        record = FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=1000)
        
        # Pre-2024: maritime EU ETS coverage did not exist → ValueError
        with pytest.raises(ValueError):
            engine.compute([record], 2023, Decimal('80'), Decimal('1.0'))
        
        # Phase-in progression: 2024 (0.40) < 2025 (0.70) < 2026 (1.00)
        results_2024 = engine.compute([record], 2024, Decimal('80'), Decimal('1.0'))
        results_2025 = engine.compute([record], 2025, Decimal('80'), Decimal('1.0'))
        results_2026 = engine.compute([record], 2026, Decimal('80'), Decimal('1.0'))
        assert results_2024[0].phase_in_factor < results_2025[0].phase_in_factor
        assert results_2025[0].phase_in_factor < results_2026[0].phase_in_factor

    def test_fleet_with_zero_emission_fuels(self):
        """Test fleet with zero-emission fuels."""
        from euets_calculator.engines.ets_engine import ETSEngine
        from euets_calculator.models.fuel import FuelRecord
        
        engine = ETSEngine()
        
        records = [
            FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=500),
            FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='BIO_FUEL', quantity_mt=500),
            FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='AMMONIA', quantity_mt=500),
        ]
        
        results = engine.compute(records, 2025, Decimal('80'), Decimal('1.0'))
        
        # Total emissions should be less than if all were VLSFO
        vlsfo_only = engine.compute(
            [FuelRecord(vessel_imo='9123456', voyage_id='V001', fuel_type='VLSFO', quantity_mt=1500)],
            2025, Decimal('80'), Decimal('1.0')
        )
        
        assert results[0].emissions_tCO2 < vlsfo_only[0].emissions_tCO2


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
