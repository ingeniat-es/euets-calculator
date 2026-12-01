"""EU ETS Calculation Engine — Directive 2003/87/EC as amended by 2023/959.

SCOPE (audit fix): from 1 January 2026, methane (CH4) and nitrous oxide
(N2O) are in EU ETS maritime scope, converted to CO2-equivalent with the
GWP100 values referenced by Reg. (EU) 2015/757 as amended by Reg. (EU)
2023/957 (which refers to Directive 2020/1044 / IPCC AR5): CH4 = 28,
N2O = 265. For compliance years from 2026 this engine adds the per-fuel
TtW CH4/N2O factors (EU MRV / Annex II conventions, with the Annex II
"TBM" rule resolved to the highest value in the fuel-class column for
methanol/ethanol) and, for LNG, the slipped fraction counted as methane.
For 2024-2025 the surrender basis remains CO2-only, as before.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from euets_calculator.models.fuel import FuelRecord
from euets_calculator.schemas.ets import ETSInput, ETSResult

# Default CO2 emission factors (tCO2 per tonne fuel) per IMO Resolution
# MEPC.281(70), which EU MRV Regulation (EU) 2015/757 Annex I incorporates
# by reference (and which EU ETS maritime, as amended by Reg. (EU)
# 2023/959, uses as its emissions basis).
#
# CORRECTED (this audit): MGO/LSMGO and METHANOL had been changed from the
# correct, published IMO table values (3.206 and 1.375) to incorrect ones
# (3.19 and 1.374) by a prior "audit" pass that mistakenly believed it was
# fixing an error. Verified directly against MEPC.281(70)'s CF table:
#   Diesel/Gas Oil = 3.206, LFO = 3.151, HFO = 3.114, LPG Propane = 3.000,
#   LPG Butane = 3.030, LNG = 2.750, Methanol = 1.375, Ethanol = 1.913.
# CORRECTED (1.0.4): LFO had been lumped to HFO's 3.114; Annex I Part A
# point 2 of Reg. (EU) 2015/757 gives LFO its own value of 3.151.
EMISSION_FACTORS: dict[str, Decimal] = {
    "VLSFO": Decimal("3.114"),
    "LSFO": Decimal("3.114"),
    "LFO": Decimal("3.151"),
    "HFO": Decimal("3.114"),
    "MGO": Decimal("3.206"),
    "LSMGO": Decimal("3.206"),
    "DFO": Decimal("3.206"),
    "LNG": Decimal("2.750"),
    # AUDIT FIX: "LPG" previously mapped to a single value (3.000, the
    # propane figure) with no butane entry at all, despite the module's
    # own comment above citing both propane and butane factors. IMO
    # MEPC.281(70) gives different factors for the two LPG variants
    # (propane 3.000, butane 3.030 — about a 1% difference). "LPG" is
    # kept as an alias for propane (the more commonly bunkered of the
    # two, and the previous behavior) for backward compatibility; callers
    # who know which LPG variant they're using should prefer the
    # explicit keys.
    "LPG": Decimal("3.000"),
    "LPG_PROPANE": Decimal("3.000"),
    "PROPANE": Decimal("3.000"),
    "LPG_BUTANE": Decimal("3.030"),
    "BUTANE": Decimal("3.030"),
    "METHANOL": Decimal("1.375"),
    # AUDIT FIX: cited in this module's own header comment (Ethanol =
    # 1.913) but never actually added to this dict — any caller passing
    # "ETHANOL" was silently priced as HFO via the unknown-fuel fallback
    # below (itself also fixed in this pass).
    "ETHANOL": Decimal("1.913"),
    "BIO_FUEL": Decimal("0.000"),
    "BIOGAS": Decimal("0.000"),
    "AMMONIA": Decimal("0.000"),
    "HYDROGEN": Decimal("0.000"),
}

# TtW non-CO2 factors (gGHG/gFuel) for the ETS 2026+ CO2e basis. Sources:
# Reg. (EU) 2023/1805 Annex II columns (identical to the EU MRV conventions).
# Methanol/ethanol are "TBM" in Annex II — the Annex II rule of using the
# highest value in the fuel-class column applies (0.00005 / 0.00018).
# Zero-carbon keys carry no non-CO2 combustion factors.
NON_CO2_FACTORS: dict[str, tuple[Decimal, Decimal]] = {
    "VLSFO": (Decimal("0.00005"), Decimal("0.00018")),
    "LSFO": (Decimal("0.00005"), Decimal("0.00018")),
    "LFO": (Decimal("0.00005"), Decimal("0.00018")),
    "HFO": (Decimal("0.00005"), Decimal("0.00018")),
    "MGO": (Decimal("0.00005"), Decimal("0.00018")),
    "LSMGO": (Decimal("0.00005"), Decimal("0.00018")),
    "DFO": (Decimal("0.00005"), Decimal("0.00018")),
    "LNG": (Decimal("0"), Decimal("0.00011")),
    "LPG": (Decimal("0"), Decimal("0.00018")),
    "LPG_PROPANE": (Decimal("0"), Decimal("0.00018")),
    "PROPANE": (Decimal("0"), Decimal("0.00018")),
    "LPG_BUTANE": (Decimal("0"), Decimal("0.00018")),
    "BUTANE": (Decimal("0"), Decimal("0.00018")),
    "METHANOL": (Decimal("0.00005"), Decimal("0.00018")),
    "ETHANOL": (Decimal("0.00005"), Decimal("0.00018")),
    "BIO_FUEL": (Decimal("0"), Decimal("0")),
    "BIOGAS": (Decimal("0"), Decimal("0")),
    "AMMONIA": (Decimal("0"), Decimal("0")),
    "HYDROGEN": (Decimal("0"), Decimal("0")),
}

# GWP100 (IPCC AR5 via Directive 2020/1044, referenced by Reg. (EU) 2023/957)
# applicable to EU ETS/MRV non-CO2 gases from reporting year 2026.
GWP_ETS_CH4 = Decimal("28")
GWP_ETS_N2O = Decimal("265")

# CH4/N2O enter EU ETS maritime scope from 1 January 2026.
NON_CO2_START_YEAR = 2026

# Annex II default LNG methane slip (Otto dual-fuel medium speed), as a
# percentage of LNG fuel mass; other engine defaults: 1.7 (Otto slow speed),
# 0.2 (diesel dual fuel), 2.6 (LBSI).
DEFAULT_LNG_SLIP_PCT = Decimal("3.1")

# Official EU ETS maritime phase-in per Directive 2003/87/EC as amended by
# Directive (EU) 2023/959, Art. 3ga: shipping companies surrender
# allowances for 40% of verified 2024 emissions, 70% of verified 2025
# emissions, and 100% from 2026 onward. Confirmed against multiple
# independent regulatory sources (EU Commission Climate Action, DNV, ICAP,
# UK P&I, EU Sustainable Ships), all in exact agreement.
#
# CORRECTED (this audit): a prior "audit" pass changed these from the
# correct values (40%/70%/100%) to incorrect ones (85%/95%/100%),
# believing the correct values were the error. This significantly
# overstated EU ETS costs — by 112% for 2024 voyages and 36% for 2025
# voyages at current EUA prices. See EU_ETS_AUDIT.md for the full
# analysis and sourcing.
PHASE_IN: dict[int, Decimal] = {
    2024: Decimal("0.40"),
    2025: Decimal("0.70"),
    2026: Decimal("1.00"),
    2027: Decimal("1.00"),
    2028: Decimal("1.00"),
    2029: Decimal("1.00"),
    2030: Decimal("1.00"),
}

# EU ETS maritime coverage started on 1 January 2024; there is no maritime
# phase-in (and no surrender obligation) for earlier years.
MARITIME_PHASE_IN_START_YEAR = 2024


def get_phase_in_factor(phase_in_year: int) -> Decimal:
    """Return the official EU ETS maritime phase-in factor for a compliance year.

    Raises ValueError for years before 2024, when shipping emissions were
    not covered by EU ETS (previously these silently defaulted to 1.0,
    overstating the surrender obligation).
    """
    if phase_in_year < MARITIME_PHASE_IN_START_YEAR:
        raise ValueError(
            f"phase_in_year {phase_in_year} is before EU ETS maritime coverage "
            f"(which starts in {MARITIME_PHASE_IN_START_YEAR}); such voyages have "
            "no surrender obligation"
        )
    return PHASE_IN.get(phase_in_year, Decimal("1.00"))

COVERAGE_INTRA = Decimal("1.0")
COVERAGE_EXTRA = Decimal("0.5")


class ETSEngine:
    """Computes EU ETS emissions and costs for a voyage."""

    def compute(
        self,
        fuel_records: list[FuelRecord],
        phase_in_year: int,
        eua_price_eur_per_tCO2: Decimal,
        coverage_factor: Optional[Decimal] = None,
        lng_slip_pct: Decimal = DEFAULT_LNG_SLIP_PCT,
    ) -> list[ETSResult]:
        results = []
        phase_in = get_phase_in_factor(phase_in_year)

        for fr in fuel_records:
            if fr.quantity_mt < 0:
                raise ValueError(f"quantity_mt cannot be negative for fuel {fr.fuel_type}")
            cf = coverage_factor if coverage_factor is not None else COVERAGE_INTRA
            fuel_key = fr.fuel_type.upper()
            if fuel_key not in EMISSION_FACTORS:
                # AUDIT FIX: previously silently defaulted to HFO's factor
                # (3.114) for any unrecognized fuel type -- a misspelling
                # or unsupported fuel (e.g. "MGO-ULSF", "E_FUEL") would
                # produce a plausible-looking but wrong result with no
                # indication anything was off. EU ETS requires a
                # fuel-specific factor; failing loudly here matches the
                # existing ValueError pattern already used for negative
                # quantities and pre-2024 years in this same method.
                known = ", ".join(sorted(EMISSION_FACTORS))
                raise ValueError(
                    f"Unknown fuel_type {fr.fuel_type!r} for vessel "
                    f"{fr.vessel_imo}. Known fuel types: {known}"
                )
            ef = EMISSION_FACTORS[fuel_key]
            # From 2026, CH4/N2O are in ETS scope (GWP 28/265, AR5). For LNG
            # the slipped fraction counts as methane; combustion CO2 is not
            # reduced by the slip fraction (Commission ETS guidance example).
            ef_tco2e = ef
            if phase_in_year >= NON_CO2_START_YEAR:
                ch4, n2o = NON_CO2_FACTORS.get(fuel_key, (Decimal("0"), Decimal("0")))
                slip = (lng_slip_pct / Decimal("100")) if fuel_key == "LNG" else Decimal("0")
                ef_tco2e = (
                    ef
                    + (ch4 * GWP_ETS_CH4 + n2o * GWP_ETS_N2O) * (Decimal("1") - slip)
                    + slip * GWP_ETS_CH4
                )
            emissions = (fr.quantity_mt * ef_tco2e * cf * phase_in).quantize(Decimal("0.0001"))
            cost = (emissions * eua_price_eur_per_tCO2).quantize(Decimal("0.01"))

            ets_input = ETSInput(
                vessel_imo=fr.vessel_imo,
                voyage_id=str(fr.voyage_id),
                fuel_type=fr.fuel_type,
                quantity_mt=fr.quantity_mt,
                coverage_factor=cf,
                phase_in_year=phase_in_year,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )
            inp_hash = self._hash_input(ets_input)

            results.append(ETSResult(
                fuel_consumed_mt=fr.quantity_mt,
                emission_factor=ef,
                phase_in_factor=phase_in,
                coverage_factor=cf,
                emissions_tCO2=emissions,
                eua_price_eur_per_tCO2=eua_price_eur_per_tCO2,
                computed_cost_eur=cost,
                input_hash=inp_hash,
                computed_at=datetime.now(timezone.utc),
                year=phase_in_year,
                vessel_imo=fr.vessel_imo,
                voyage_id=fr.voyage_id,
                fuel_type=fr.fuel_type,
            ))
        return results

    def compute_voyage_aggregate(
        self,
        fuel_records: list[FuelRecord],
        phase_in_year: int,
        eua_price_eur_per_tCO2: Decimal,
        coverage_factor: Optional[Decimal] = None,
    ) -> ETSResult:
        if not fuel_records:
            raise ValueError("fuel_records cannot be empty")
        results = self.compute(fuel_records, phase_in_year, eua_price_eur_per_tCO2, coverage_factor)
        total_emissions = sum((r.emissions_tCO2 for r in results), Decimal("0"))
        total_cost = (total_emissions * eua_price_eur_per_tCO2).quantize(Decimal("0.01"))
        # For COMBINED voyages report the quantity-weighted average emission
        # factor (previously the EF of the first record was reported, which
        # is wrong for multi-fuel voyages).
        total_fuel = sum(r.fuel_consumed_mt for r in results)
        first_ef = results[0].emission_factor
        if len({r.emission_factor for r in results}) > 1:
            blended_ef = (sum((r.fuel_consumed_mt * r.emission_factor for r in results),
                              Decimal("0")) / total_fuel).quantize(Decimal("0.0001")) if total_fuel else first_ef
        else:
            blended_ef = results[0].emission_factor
        combined_input = {
            "voyage_id": str(fuel_records[0].voyage_id),
            "total_fuel_mt": str(sum(r.fuel_consumed_mt for r in results)),
            "phase_in_year": phase_in_year,
            "total_emissions_tCO2": str(total_emissions),
        }
        inp_hash = hashlib.sha256(json.dumps(combined_input, sort_keys=True).encode()).hexdigest()
        first = results[0]
        return ETSResult(
            fuel_consumed_mt=total_fuel,
            emission_factor=blended_ef,
            phase_in_factor=first.phase_in_factor,
            coverage_factor=first.coverage_factor,
            emissions_tCO2=total_emissions,
            eua_price_eur_per_tCO2=eua_price_eur_per_tCO2,
            computed_cost_eur=total_cost,
            input_hash=inp_hash,
            computed_at=datetime.now(timezone.utc),
            year=phase_in_year,
            vessel_imo=first.vessel_imo,
            voyage_id=first.voyage_id,
            fuel_type="COMBINED",
        )

    def _hash_input(self, inp: ETSInput) -> str:
        # The timestamp is deliberately EXCLUDED so that identical inputs
        # always produce the same hash (reproducible audit trail).
        data = json.dumps({
            "vessel_imo": inp.vessel_imo,
            "voyage_id": inp.voyage_id,
            "fuel_type": inp.fuel_type,
            "quantity_mt": str(inp.quantity_mt),
            "coverage_factor": str(inp.coverage_factor),
            "phase_in_year": inp.phase_in_year,
        }, sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()

    def get_coverage_factor(self, voyage_type: str, eu_ets_coverage: Optional[Decimal] = None) -> Decimal:
        """Return the EU ETS coverage factor for a voyage type.

        Directive (EU) 2023/959 defines coverage for exactly two voyage
        categories: intra-EU/EEA voyages (100% of emissions covered) and
        extra-EU/EEA voyages (50% covered, i.e. 50% each way). There is no
        regulatory "mixed voyage" category.

        AUDIT NOTE: `voyage_type="MIXED"` (or any string other than
        "INTRA"/"EXTRA") falls through to a flat 75% -- the numeric
        midpoint of the two regulatory values. This is a PLANNING DEFAULT
        internal to this codebase, not a regulatory value, and callers
        should not treat it as authoritative for actual compliance
        reporting. Prefer passing an explicit `eu_ets_coverage` (which
        always takes precedence) when the real intra/extra-EU split for a
        mixed-itinerary voyage is known.
        """
        if eu_ets_coverage is not None:
            return eu_ets_coverage
        if voyage_type == "INTRA":
            return COVERAGE_INTRA
        elif voyage_type == "EXTRA":
            return COVERAGE_EXTRA
        return Decimal("0.75")  # Planning default only -- see docstring above
