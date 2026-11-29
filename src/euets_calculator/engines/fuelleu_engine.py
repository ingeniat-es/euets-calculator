"""FuelEU Maritime compliance engine — Regulation (EU) 2023/1805.

The engine deliberately models FuelEU separately from EU ETS: FuelEU is a
well-to-wake energy-intensity regime with voyage-scope rules, annual
aggregation, RFNBO treatment, compliance-balance banking/borrowing/pooling,
and a prescribed penalty formula.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from euets_calculator.models.fuel import FuelRecord

# FuelEU Annex II fossil defaults. LCV is MJ/g fuel, WtT is gCO2eq/MJ,
# combustion factors are gGHG/gFuel. GWP100 values are those referenced by
# FuelEU/RED II: CO2=1, CH4=25, N2O=298.
GWP_CO2 = Decimal("1")
GWP_CH4 = Decimal("25")
GWP_N2O = Decimal("298")

@dataclass(frozen=True)
class FuelEUFactor:
    lcv_mj_per_g: Decimal
    wtt_gco2eq_per_mj: Decimal
    cf_co2_g_per_g: Decimal
    cf_ch4_g_per_g: Decimal
    cf_n2o_g_per_g: Decimal
    cslip_pct: Decimal = Decimal("0")

    @property
    def combusted_ttw_gco2eq_per_g(self) -> Decimal:
        return (
            self.cf_co2_g_per_g * GWP_CO2
            + self.cf_ch4_g_per_g * GWP_CH4
            + self.cf_n2o_g_per_g * GWP_N2O
        )

# VLSFO is represented by the residual-fuel/HFO FuelEU pathway. MDO/MGO
# covers MGO/LSMGO. These are the exact fossil defaults from Annex II.
FOSSIL_FACTORS: dict[str, FuelEUFactor] = {
    "VLSFO": FuelEUFactor(Decimal("0.0405"), Decimal("13.5"), Decimal("3.114"), Decimal("0.00005"), Decimal("0.00018")),
    "HFO": FuelEUFactor(Decimal("0.0405"), Decimal("13.5"), Decimal("3.114"), Decimal("0.00005"), Decimal("0.00018")),
    "LSFO": FuelEUFactor(Decimal("0.0405"), Decimal("13.2"), Decimal("3.114"), Decimal("0.00005"), Decimal("0.00018")),
    "LFO": FuelEUFactor(Decimal("0.0410"), Decimal("13.2"), Decimal("3.151"), Decimal("0.00005"), Decimal("0.00018")),
    "MGO": FuelEUFactor(Decimal("0.0427"), Decimal("14.4"), Decimal("3.206"), Decimal("0.00005"), Decimal("0.00018")),
    "LSMGO": FuelEUFactor(Decimal("0.0427"), Decimal("14.4"), Decimal("3.206"), Decimal("0.00005"), Decimal("0.00018")),
    "MDO": FuelEUFactor(Decimal("0.0427"), Decimal("14.4"), Decimal("3.206"), Decimal("0.00005"), Decimal("0.00018")),
}

# Backwards-compatible aliases retained for callers that imported these
# constants. They are no longer used as arbitrary GHG-intensity shortcuts.
NCV = {k: v.lcv_mj_per_g * Decimal("1000") for k, v in FOSSIL_FACTORS.items()}
GHG_INTENSITY_FACTORS = {
    k: (v.wtt_gco2eq_per_mj + v.combusted_ttw_gco2eq_per_g / v.lcv_mj_per_g).quantize(Decimal("0.001"))
    for k, v in FOSSIL_FACTORS.items()
}

BASELINE_GHG_INTENSITY = Decimal("91.16")
FUEL_EU_LIMITS: dict[int, Decimal] = {
    2025: Decimal("-0.02"),
    2030: Decimal("-0.06"),
    2035: Decimal("-0.145"),
    2040: Decimal("-0.31"),
    2045: Decimal("-0.62"),
    2050: Decimal("-0.80"),
}

# FuelEU scope: 100% of energy between EU ports and at EU berth; 50% for
# voyages departing from/arriving at an EU port involving a third country.
VOYAGE_SCOPE_FACTORS = {
    "INTRA": Decimal("1.0"),
    "EXTRA": Decimal("0.5"),
}

RFNBO_MULTIPLIER_START = 2025
RFNBO_MULTIPLIER_END = 2033
RFNBO_MULTIPLIER = Decimal("2")


def _reduction_for_year(year: int) -> Decimal:
    """Return the Article 4(2) GHG-intensity reduction for a reporting year.

    Regulation (EU) 2023/1805 Article 4(2) defines FLAT five-year bands, each
    applying "from 1 January <year>" of the milestone year:
        2025-2029: -2%   2030-2034: -6%    2035-2039: -14.5%
        2040-2044: -31%  2045-2049: -62%   2050 onwards: -80%
    There is no interpolation between milestones; the previous linear
    interpolation overstated mid-band targets (e.g. 2026 -> -2.8% instead of
    the legal -2%, a ~30% overstatement of the compliance deficit).
    """
    if year < 2025:
        return Decimal("0")
    if year >= 2050:
        return FUEL_EU_LIMITS[2050]
    # Largest milestone year that is <= the reporting year; the band applies
    # from that milestone until the next one (exclusive).
    milestone = max(y for y in FUEL_EU_LIMITS if y <= year)
    return FUEL_EU_LIMITS[milestone]


def _scope_factor(voyage_type: str) -> Decimal:
    value = voyage_type.upper()
    if value not in VOYAGE_SCOPE_FACTORS:
        raise ValueError("FuelEU voyage_type must be INTRA or EXTRA")
    return VOYAGE_SCOPE_FACTORS[value]


@dataclass
class FuelEUResult:
    vessel_imo: str
    voyage_id: str
    total_energy_mj: Decimal
    total_ghg_kgco2eq: Decimal
    ghg_intensity_gco2eq_mj: Decimal
    compliance_limit: Decimal
    intensity_gap: Decimal
    compliance_balance_gco2eq: Decimal
    # Exact, unrounded regulatory calculation values retained for auditability.
    compliance_limit_exact: Decimal
    ghg_intensity_exact: Decimal
    intensity_gap_exact: Decimal
    compliance_balance_exact_gco2eq: Decimal
    is_compliant: bool
    fuelEU_credit: Decimal
    fuel_eu_penalty_eur: Decimal
    computed_at: datetime

    # Backward-compatible property for existing consumers. The old field was
    # named kgco2eq_mj but contained gCO2eq/MJ numerically.
    @property
    def ghg_intensity_kgco2eq_mj(self) -> Decimal:
        return self.ghg_intensity_gco2eq_mj

    def to_dict(self) -> dict:
        return {
            "vessel_imo": self.vessel_imo,
            "voyage_id": self.voyage_id,
            "total_energy_mj": str(self.total_energy_mj),
            "total_ghg_kgco2eq": str(self.total_ghg_kgco2eq),
            "ghg_intensity_gco2eq_mj": str(self.ghg_intensity_gco2eq_mj),
            "ghg_intensity_kgco2eq_mj": str(self.ghg_intensity_gco2eq_mj),
            "compliance_limit": str(self.compliance_limit),
            "intensity_gap": str(self.intensity_gap),
            "compliance_balance_gco2eq": str(self.compliance_balance_gco2eq),
            "compliance_limit_exact": str(self.compliance_limit_exact),
            "ghg_intensity_exact": str(self.ghg_intensity_exact),
            "intensity_gap_exact": str(self.intensity_gap_exact),
            "compliance_balance_exact_gco2eq": str(self.compliance_balance_exact_gco2eq),
            "is_compliant": self.is_compliant,
            "fuelEU_credit": str(self.fuelEU_credit),
            "fuel_eu_penalty_eur": str(self.fuel_eu_penalty_eur),
            "computed_at": self.computed_at.isoformat(),
        }


class FuelEUEngine:
    """Compute FuelEU metrics for FuelEU-scoped energy records.

    ``compute`` is suitable for a voyage contribution, but a regulatory
    compliance result must be produced from all FuelEU-scoped records in the
    reporting year. The method therefore never claims that one voyage is an
    annual verified report; it returns the contribution and corresponding
    intensity/balance for the supplied records.
    """

    def get_factor(self, fuel_type: str) -> FuelEUFactor:
        key = fuel_type.upper()
        if key in FOSSIL_FACTORS:
            return FOSSIL_FACTORS[key]
        raise ValueError(
            f"No regulatory default FuelEU factor is hard-coded for {fuel_type!r}. "
            """Provide certified fuel data via a dedicated FuelEU factor record; """
            "or use a supported fossil Annex II pathway."
        )

    def compute(
        self,
        fuel_records: list[FuelRecord],
        compliance_year: int,
        total_energy_mj: Optional[Decimal] = None,
        ops_electricity_mj: Decimal = Decimal("0"),
        rfnbo_energy_mj: Decimal = Decimal("0"),
    ) -> FuelEUResult:
        if not fuel_records:
            raise ValueError("fuel_records cannot be empty")
        if compliance_year < 2025:
            raise ValueError("FuelEU Maritime applies from reporting year 2025")
        if ops_electricity_mj < 0 or rfnbo_energy_mj < 0:
            raise ValueError("Energy inputs cannot be negative")

        total_energy = Decimal("0")
        total_ghg_g = Decimal("0")
        effective_rfnbo_energy = Decimal("0")

        for fr in fuel_records:
            if fr.quantity_mt < 0:
                raise ValueError("Fuel quantity cannot be negative")
            factor = self.get_factor(fr.fuel_type)
            scope = _scope_factor(fr.voyage_type)
            fuel_mass_g = fr.quantity_mt * Decimal("1000000") * scope
            energy = fuel_mass_g * factor.lcv_mj_per_g
            ttw = factor.combusted_ttw_gco2eq_per_g
            # FuelEU default slip is zero for the fossil liquid pathways above.
            ghg = fuel_mass_g * (factor.wtt_gco2eq_per_mj * factor.lcv_mj_per_g + ttw)
            total_energy += energy
            total_ghg_g += ghg

        # OPS electricity contributes energy to the denominator but, for the
        # FuelEU intensity formula, zero to the numerator.
        total_energy += ops_electricity_mj

        # If a caller supplies RFNBO energy explicitly, it is treated as the
        # energy eligible for the Article 5(1) multiplier. This API is kept
        # separate from arbitrary biofuel percentages because RFNBO status is
        # certification-dependent.
        effective_rfnbo_energy = rfnbo_energy_mj
        if effective_rfnbo_energy > total_energy:
            raise ValueError("RFNBO energy cannot exceed total FuelEU energy")

        if total_energy_mj is not None:
            if total_energy_mj <= 0:
                raise ValueError("Total energy cannot be zero")
            total_energy = total_energy_mj

        denominator = total_energy
        if RFNBO_MULTIPLIER_START <= compliance_year <= RFNBO_MULTIPLIER_END:
            denominator += effective_rfnbo_energy * (RFNBO_MULTIPLIER - Decimal("1"))

        if denominator == 0:
            raise ValueError("Total energy cannot be zero")

        # Keep full precision for compliance balance and penalty calculations;
        # round only presentation fields. Rounding the intensity first would
        # introduce avoidable multi-thousand-gCO2eq errors at annual scale.
        ghg_intensity_exact = total_ghg_g / denominator
        ghg_intensity = ghg_intensity_exact.quantize(Decimal("0.001"))
        compliance_limit_exact = self.get_vlcc_exact(compliance_year)
        compliance_limit = compliance_limit_exact.quantize(Decimal("0.01"))
        intensity_gap_exact = ghg_intensity_exact - compliance_limit_exact
        intensity_gap = intensity_gap_exact.quantize(Decimal("0.001"))

        # Annex IV Part A uses the exact target and actual intensities. Never
        # calculate the regulatory balance from presentation-rounded values.
        compliance_balance_exact = (compliance_limit_exact - ghg_intensity_exact) * total_energy
        compliance_balance = compliance_balance_exact.quantize(Decimal("0.001"))
        is_compliant = compliance_balance >= 0
        penalty = self.calculate_penalty_from_balance(compliance_balance_exact, ghg_intensity_exact)

        return FuelEUResult(
            vessel_imo=fuel_records[0].vessel_imo,
            voyage_id=fuel_records[0].voyage_id,
            total_energy_mj=total_energy,
            total_ghg_kgco2eq=(total_ghg_g / Decimal("1000")).quantize(Decimal("0.001")),
            ghg_intensity_gco2eq_mj=ghg_intensity,
            compliance_limit=compliance_limit,
            intensity_gap=intensity_gap,
            compliance_balance_gco2eq=compliance_balance,
            compliance_limit_exact=compliance_limit_exact,
            ghg_intensity_exact=ghg_intensity_exact,
            intensity_gap_exact=intensity_gap_exact,
            compliance_balance_exact_gco2eq=compliance_balance_exact,
            is_compliant=is_compliant,
            fuelEU_credit=compliance_balance,
            fuel_eu_penalty_eur=penalty,
            computed_at=datetime.now(timezone.utc),
        )

    def get_compliance_limit(self, compliance_year: int) -> Decimal:
        return self.get_vlcc(compliance_year)

    def get_vlcc_exact(self, year: int) -> Decimal:
        """Return the unrounded Article 4(2) target intensity."""
        return BASELINE_GHG_INTENSITY * (Decimal("1") + _reduction_for_year(year))

    def get_vlcc(self, year: int) -> Decimal:
        """Return the target intensity rounded for presentation only."""
        return self.get_vlcc_exact(year).quantize(Decimal("0.01"))

    def calculate_compliance_gap(self, actual_ghg_intensity: Decimal, vlcc: Decimal) -> Decimal:
        return (actual_ghg_intensity - vlcc).quantize(Decimal("0.001"))

    def calculate_energy_intensity(self, emissions: Decimal, energy: Decimal) -> Decimal:
        if energy == 0:
            return Decimal("0")
        return (emissions / energy).quantize(Decimal("0.0001"))

    def calculate_fuel_credit(self, fuel_record: FuelRecord) -> Decimal:
        """Return a planning surplus against the 2020 baseline for one fuel.

        This helper is retained for API compatibility; regulatory surplus is
        the annual Annex IV compliance balance, not a per-fuel 'credit'.
        """
        factor = self.get_factor(fuel_record.fuel_type)
        intensity = factor.wtt_gco2eq_per_mj + factor.combusted_ttw_gco2eq_per_g / factor.lcv_mj_per_g
        energy = fuel_record.quantity_mt * Decimal("1000000") * factor.lcv_mj_per_g * _scope_factor(fuel_record.voyage_type)
        surplus = (BASELINE_GHG_INTENSITY - intensity) * energy
        return surplus.quantize(Decimal("0.001")) if surplus > 0 else Decimal("0")

    def calculate_supercredit(self, fuel_record: FuelRecord, year: int) -> Decimal:
        raise ValueError(
            "FuelEU does not define a generic biofuel supercredit. "
            "Use Article 5 RFNBO treatment and certified fuel data instead."
        )

    def calculate_pooling_transfer(self, available_credits: Decimal, transfer_ratio: Decimal) -> Decimal:
        if available_credits < 0 or transfer_ratio < 0:
            raise ValueError("Credits and transfer ratio cannot be negative")
        return (available_credits * transfer_ratio).quantize(Decimal("0.001"))

    def calculate_banked_credits(self, previous_surplus: Decimal, bank_rate: Decimal = Decimal("1")) -> Decimal:
        if previous_surplus < 0 or bank_rate < 0:
            raise ValueError("Banking inputs cannot be negative")
        return (previous_surplus * bank_rate).quantize(Decimal("0.001"))

    def calculate_penalty_from_balance(self, compliance_balance: Decimal, actual_ghg_intensity: Decimal) -> Decimal:
        """FuelEU Annex IV Part B GHG-intensity penalty.

        Penalty = |CB| / (GHGIE_actual * 41,000) * EUR 2,400,
        for a deficit only.
        """
        if compliance_balance >= 0:
            return Decimal("0")
        if actual_ghg_intensity <= 0:
            raise ValueError("Actual GHG intensity must be positive for penalty calculation")
        return (
            abs(compliance_balance)
            / (actual_ghg_intensity * Decimal("41000"))
            * Decimal("2400")
        ).quantize(Decimal("0.01"))

    def calculate_penalty(self, gap: Decimal, energy_mj: Optional[Decimal] = None,
                          actual_ghg_intensity: Optional[Decimal] = None) -> Decimal:
        """Compatibility wrapper around the regulatory penalty formula.

        New code should pass ``energy_mj`` and ``actual_ghg_intensity`` so the
        Annex IV formula can be evaluated exactly. A bare intensity gap is no
        longer treated as EUR 150 per g/MJ.
        """
        if gap <= 0:
            return Decimal("0")
        if energy_mj is None or actual_ghg_intensity is None:
            raise ValueError("energy_mj and actual_ghg_intensity are required for a FuelEU penalty")
        balance = -gap * energy_mj
        return self.calculate_penalty_from_balance(balance, actual_ghg_intensity)

    def determine_compliance_status(self, gap: Decimal) -> str:
        return "compliant" if gap <= 0 else "non-compliant"

    def calculate_renewable_percentage(self, renewable_fuel: Decimal, total_fuel: Decimal) -> Decimal:
        if total_fuel == 0:
            return Decimal("0")
        return (renewable_fuel / total_fuel * Decimal("100")).quantize(Decimal("0.0001"))

    def calculate_renewable_fuel_percentage(self, renewable_fuel: Decimal, total_fuel: Decimal) -> Decimal:
        return self.calculate_renewable_percentage(renewable_fuel, total_fuel)
