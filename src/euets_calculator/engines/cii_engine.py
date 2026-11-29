"""IMO CII calculation engine.

Implements the core annual operational CII / required CII / rating logic from
MARPOL Annex VI Reg. 28 and the IMO CII Guidelines:

* MEPC.352(78) (G1): attained operational CII calculation method
* MEPC.353(78) (G2): 2019 ship-type reference-line parameters
* MEPC.400(83), amending MEPC.338(76) (G3): required-CII reduction factors
* MEPC.354(78) (G4): rating-boundary dd vectors

The former implementation used arbitrary ``small/medium/large`` reference
lines (e.g. 120.0 for a medium container ship) and generic 0.70/0.85/1.00/
1.10 rating bands. Those are not the IMO CII methodology and have therefore
been removed from the compliance path.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional


# MEPC.353(78), Table 1.  Reference line = a * Capacity ** (-c).
# Capacity is DWT except for the ship types whose G2 entry explicitly uses GT.
# The calculator currently exposes the five vessel categories that were in the
# original CLI.  The parameters below are the official G2 values for those
# categories.
CII_REFERENCE_PARAMETERS: dict[str, tuple[Decimal, Decimal, str]] = {
    "Container": (Decimal("1984"), Decimal("0.489"), "DWT"),
    "Bulk": (Decimal("4745"), Decimal("0.622"), "DWT"),
    "Tanker": (Decimal("5247"), Decimal("0.610"), "DWT"),
    # "RoRo" maps to the G2 "Ro-ro cargo ship" category.
    "RoRo": (Decimal("1967"), Decimal("0.485"), "GT"),
    # General cargo has two G2 parameter sets split at 20,000 DWT.  It is
    # selected dynamically by _reference_parameters().
    "General_Cargo": (Decimal("588"), Decimal("0.3885"), "DWT"),
}

# MEPC.353(78), Table 1, general-cargo >=20,000 DWT branch.
GENERAL_CARGO_LARGE_PARAMETERS = (Decimal("31948"), Decimal("0.792"), "DWT")

# MEPC.400(83), Table 1, replacing the 2021 G3 table.
CII_REDUCTION_FACTORS: dict[int, Decimal] = {
    2023: Decimal("0.05"),
    2024: Decimal("0.07"),
    2025: Decimal("0.09"),
    2026: Decimal("0.11"),
    2027: Decimal("0.13625"),
    2028: Decimal("0.16250"),
    2029: Decimal("0.18875"),
    2030: Decimal("0.21500"),
}

# MEPC.354(78), Table 1.  These are exp(d1)..exp(d4), i.e. the four rating
# boundaries around the required annual CII.
CII_RATING_VECTORS: dict[str, tuple[Decimal, Decimal, Decimal, Decimal]] = {
    "Container": (Decimal("0.83"), Decimal("0.94"), Decimal("1.07"), Decimal("1.19")),
    "Bulk": (Decimal("0.86"), Decimal("0.94"), Decimal("1.06"), Decimal("1.18")),
    "Tanker": (Decimal("0.82"), Decimal("0.93"), Decimal("1.08"), Decimal("1.28")),
    "RoRo": (Decimal("0.76"), Decimal("0.89"), Decimal("1.08"), Decimal("1.27")),
    "General_Cargo": (Decimal("0.83"), Decimal("0.94"), Decimal("1.06"), Decimal("1.19")),
}

# Backward-compatible alias for callers that imported the old constant.  It is
# deliberately no longer a size-based table.
CII_REFERENCE_LINES = CII_REFERENCE_PARAMETERS


@dataclass
class CIIResult:
    vessel_imo: str
    vessel_type: str
    annual_cii: Decimal
    reference_line: Decimal
    rating: str
    rating_description: str
    requires_cip: bool
    computed_at: datetime = None
    year: int = 2026
    required_cii: Optional[Decimal] = None
    rating_boundaries: Optional[dict[str, Decimal]] = None
    capacity_unit: str = "DWT"

    def __post_init__(self):
        if self.computed_at is None:
            self.computed_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict:
        return {
            "vessel_imo": self.vessel_imo,
            "vessel_type": self.vessel_type,
            "annual_cii": str(self.annual_cii),
            "reference_line": str(self.reference_line),
            "required_cii": str(self.required_cii) if self.required_cii is not None else None,
            "rating_boundaries": {
                k: str(v) for k, v in (self.rating_boundaries or {}).items()
            },
            "rating": self.rating,
            "rating_description": self.rating_description,
            "requires_cip": self.requires_cip,
            "year": self.year,
            "capacity_unit": self.capacity_unit,
            "computed_at": self.computed_at.isoformat(),
        }


def _reference_parameters(vessel_type: str, capacity: Decimal):
    if vessel_type not in CII_REFERENCE_PARAMETERS:
        raise ValueError(f"Unsupported vessel_type: {vessel_type}")
    if capacity <= 0:
        raise ValueError("cargo_capacity must be greater than zero")
    if vessel_type == "General_Cargo" and capacity >= Decimal("20000"):
        return GENERAL_CARGO_LARGE_PARAMETERS
    return CII_REFERENCE_PARAMETERS[vessel_type]


# MEPC.353(78) Table 1: bulk carriers of 279,000 DWT and above use a fixed
# reference-line capacity of 279,000 DWT (the attained CII still uses the
# ship's actual DWT as denominator).
BULK_CAPACITY_CAP = Decimal("279000")


def _reference_capacity(vessel_type: str, capacity: Decimal) -> Decimal:
    """Capacity entering the G2 reference-line power curve."""
    if vessel_type == "Bulk" and capacity > BULK_CAPACITY_CAP:
        return BULK_CAPACITY_CAP
    return capacity


def _reduction_factor(year: int) -> Decimal:
    if year < 2023:
        raise ValueError("CII rating is defined for reporting years from 2023 onward")
    if year in CII_REDUCTION_FACTORS:
        return CII_REDUCTION_FACTORS[year]
    # The IMO table is currently specified through 2030.  Do not invent a
    # post-2030 regulatory trajectory; fail closed instead.
    raise ValueError(
        f"No IMO CII reduction factor is configured for {year}; "
        "the current G3 table is specified through 2030"
    )


class CIIEngine:
    """Computes attained CII, required CII and IMO A-E ratings."""

    def compute(
        self,
        vessel_imo: str,
        vessel_type: str,
        total_co2_tonnes: Decimal,
        cargo_capacity: Decimal,
        annual_distance_nm: Decimal,
        vessel_size: str = "medium",
        year: int = 2026,
    ) -> CIIResult:
        # vessel_size is retained only for source/API compatibility.  It no
        # longer changes the result: IMO G2 uses ship type + capacity, not an
        # arbitrary small/medium/large bucket.
        del vessel_size
        if total_co2_tonnes < 0:
            raise ValueError("total_co2_tonnes cannot be negative")
        if annual_distance_nm <= 0:
            raise ValueError("annual_distance_nm must be greater than zero")

        a, c, capacity_unit = _reference_parameters(vessel_type, cargo_capacity)
        z = _reduction_factor(year)

        annual_cii_exact = (
            total_co2_tonnes * Decimal("1000000")
            / (cargo_capacity * annual_distance_nm)
        )
        annual_cii = annual_cii_exact.quantize(Decimal("0.01"))

        # AUDIT FIX: keep the regulatory chain unrounded and quantize only
        # the presentation fields. Quantizing the reference line to 2 dp
        # *before* deriving required CII and boundaries double-rounded and
        # could flip a rating for an attained CII within ~0.005 of a
        # boundary. The G2 capacity cap for bulk carriers applies to the
        # reference line only; the attained CII keeps the ship's DWT.
        ref_cap = _reference_capacity(vessel_type, cargo_capacity)
        reference_line_exact = a * (ref_cap ** (-c))
        required_exact = reference_line_exact * (Decimal("1") - z)

        reference_line = reference_line_exact.quantize(Decimal("0.01"))
        required_cii = required_exact.quantize(Decimal("0.01"))

        d1, d2, d3, d4 = CII_RATING_VECTORS[vessel_type]
        boundaries = {
            "A": (required_exact * d1).quantize(Decimal("0.01")),
            "B": (required_exact * d2).quantize(Decimal("0.01")),
            "C": (required_exact * d3).quantize(Decimal("0.01")),
            "D": (required_exact * d4).quantize(Decimal("0.01")),
        }

        # Rate on the exact (unrounded) chain, as the regulation does.
        if annual_cii_exact <= required_exact * d1:
            rating = "A"
        elif annual_cii_exact <= required_exact * d2:
            rating = "B"
        elif annual_cii_exact <= required_exact * d3:
            rating = "C"
        elif annual_cii_exact <= required_exact * d4:
            rating = "D"
        else:
            rating = "E"

        descriptions = {
            "A": "Leading",
            "B": "Advanced",
            "C": "Moderate",
            "D": "Below average",
            "E": "Inferior",
        }

        # A single-year result can identify an E rating as requiring a
        # corrective action plan. A D rating requires the three-consecutive-
        # years condition and therefore cannot be declared from one year of
        # data alone.
        requires_cip = rating == "E"

        return CIIResult(
            vessel_imo=vessel_imo,
            vessel_type=vessel_type,
            annual_cii=annual_cii,
            reference_line=reference_line,
            required_cii=required_cii,
            rating_boundaries=boundaries,
            rating=rating,
            rating_description=descriptions[rating],
            requires_cip=requires_cip,
            year=year,
            capacity_unit=capacity_unit,
        )

    def calculate_cip_measures(self, current_cii, reference_line, target_rating="C") -> list[dict]:
        # Kept as an operational planning helper.  It now uses the official
        # G4 vector when possible, rather than the former generic thresholds.
        target_ratio = CII_RATING_VECTORS["Container"][2] if target_rating == "C" else Decimal("1")
        target_cii = reference_line * target_ratio
        if current_cii <= target_cii:
            return [{"measure": "No action required", "impact": "Already meets target"}]
        improvement_needed = (current_cii - target_cii) / current_cii * Decimal("100")
        measures = [
            {"measure": "Speed reduction (slow steaming)", "typical_impact": "5-15%", "priority": 1},
            {"measure": "Weather routing optimization", "typical_impact": "3-8%", "priority": 2},
            {"measure": "Hull cleaning / antifouling", "typical_impact": "5-10%", "priority": 3},
            {"measure": "Air lubrication system", "typical_impact": "5-15%", "priority": 4},
            {"measure": "Waste heat recovery", "typical_impact": "3-7%", "priority": 5},
            {"measure": "Optimal trim and draft", "typical_impact": "2-5%", "priority": 6},
        ]
        actionable = []
        for m in measures:
            impact = Decimal(m["typical_impact"].split("-")[1].replace("%", ""))
            actionable.append({**m, "meets_target": impact >= improvement_needed})
        return actionable

    def calculate_cii_rating(self, annual_co2: Decimal, reference_co2: Decimal, year: int) -> str:
        """Rate a value against a supplied *required* CII.

        This legacy helper cannot infer ship type from its arguments, so it
        uses the Container-ship G4 vector. New code should call ``compute()``.
        """
        if reference_co2 <= 0:
            raise ValueError("reference_co2 must be greater than zero")
        d1, d2, d3, d4 = CII_RATING_VECTORS["Container"]
        ratio = annual_co2 / reference_co2
        if ratio <= d1:
            return "A"
        if ratio <= d2:
            return "B"
        if ratio <= d3:
            return "C"
        if ratio <= d4:
            return "D"
        return "E"

    def get_reference_co2(self, year: int, vessel_type: str = "Bulk", size: str = "medium") -> Decimal:
        """Return the IMO 2019 reference-line value for a supplied capacity.

        The old API lacked capacity and therefore cannot calculate a ship-
        specific reference line. This method is retained for compatibility and
        returns the 2019 reference-line constant at a nominal capacity of
        10,000 in the requested ship type; new code should call ``compute``.
        """
        del year, size
        capacity = Decimal("10000")
        a, c, _ = _reference_parameters(vessel_type, capacity)
        return (a * (capacity ** (-c))).quantize(Decimal("0.01"))

    def calculate_cii_score(self, annual_co2: Decimal, reference_co2: Decimal) -> Decimal:
        if reference_co2 == 0:
            return Decimal("0")
        return (annual_co2 / reference_co2 * Decimal("100")).quantize(Decimal("0.0001"))

    def calculate_operational_factor(self, speed: Decimal, design_speed: Decimal) -> Decimal:
        if design_speed == 0:
            return Decimal("0")
        factor = speed / design_speed
        return max(Decimal("0"), min(factor, Decimal("1")))

    def calculate_capacity_factor(self, actual_capacity: Decimal, design_capacity: Decimal) -> Decimal:
        if design_capacity == 0:
            return Decimal("0")
        factor = actual_capacity / design_capacity
        return max(Decimal("0"), min(factor, Decimal("1")))

    def calculate_distance_factor(self, distance: Decimal) -> Decimal:
        if distance == 0:
            return Decimal("0")
        return (distance / Decimal("1000")).quantize(Decimal("0.0001"))

    def calculate_actual_co2(self, fuel_consumption: Decimal, emission_factor: Decimal) -> Decimal:
        return (fuel_consumption * emission_factor).quantize(Decimal("0.0001"))

    def calculate_grt(self, gt: Decimal) -> Decimal:
        return (gt * Decimal("1.5")).quantize(Decimal("0.01"))

    def get_air_lift_factor(self) -> Decimal:
        return Decimal("1.20")

    def get_rating_thresholds(self, year: int, vessel_type: str = "Bulk", cargo_capacity: Decimal = Decimal("10000")) -> dict[str, Decimal]:
        a, c, _ = _reference_parameters(vessel_type, cargo_capacity)
        ref_cap = _reference_capacity(vessel_type, cargo_capacity)
        ref_exact = a * (ref_cap ** (-c))
        required_exact = ref_exact * (Decimal("1") - _reduction_factor(year))
        d1, d2, d3, d4 = CII_RATING_VECTORS[vessel_type]
        # Exact chain, quantized for presentation only (consistent with compute()).
        return {
            "A": (required_exact * d1).quantize(Decimal("0.01")),
            "B": (required_exact * d2).quantize(Decimal("0.01")),
            "C": (required_exact * d3).quantize(Decimal("0.01")),
            "D": (required_exact * d4).quantize(Decimal("0.01")),
        }

    def get_yearly_reduction_target(self, year: int) -> Decimal:
        return _reduction_factor(year) * Decimal("100")

    def get_compliance_history(self) -> dict:
        return {
            "years": list(CII_REDUCTION_FACTORS.keys()),
            "reduction_factors": {year: str(value) for year, value in CII_REDUCTION_FACTORS.items()},
        }
