"""EU ETS schemas — input/result models and Pydantic validators."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, field_validator


@dataclass
class ETSInput:
    vessel_imo: str
    voyage_id: str
    fuel_type: str
    quantity_mt: Decimal
    coverage_factor: Decimal
    phase_in_year: int
    timestamp: str


@dataclass
class ETSResult:
    fuel_consumed_mt: Decimal
    emission_factor: Decimal
    phase_in_factor: Decimal
    coverage_factor: Decimal
    emissions_tCO2: Decimal
    eua_price_eur_per_tCO2: Decimal
    computed_cost_eur: Decimal
    input_hash: str
    computed_at: datetime
    year: int
    vessel_imo: Optional[str] = None
    voyage_id: Optional[str] = None
    fuel_type: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "vessel_imo": self.vessel_imo,
            "voyage_id": self.voyage_id,
            "fuel_type": self.fuel_type,
            "fuel_consumed_mt": str(self.fuel_consumed_mt),
            "emission_factor": str(self.emission_factor),
            "phase_in_factor": str(self.phase_in_factor),
            "coverage_factor": str(self.coverage_factor),
            "emissions_tCO2": str(self.emissions_tCO2),
            "eua_price_eur_per_tCO2": str(self.eua_price_eur_per_tCO2),
            "computed_cost_eur": str(self.computed_cost_eur),
            "input_hash": self.input_hash,
            "computed_at": self.computed_at.isoformat(),
            "year": self.year,
        }


class ETSRecord(BaseModel):
    """Validation model for EU ETS input records."""

    vessel_imo: str = Field(..., pattern=r"^\d{7}$")
    voyage_id: str
    fuel_type: str
    quantity_mt: Decimal
    year: int
    coverage_factor: float = Field(default=1.0, ge=0.0, le=1.0)
    price_per_tonne: float = Field(default=80.0, gt=0.0)

    @field_validator("quantity_mt")
    @classmethod
    def quantity_must_be_positive(cls, v):
        if v < 0:
            raise ValueError("quantity_mt must be non-negative")
        return v

    @field_validator("year")
    @classmethod
    def year_must_be_valid(cls, v):
        # EU ETS maritime coverage starts in 2024 (Dir. 2003/87/EC Art. 3g).
        if v < 2024 or v > 2050:
            raise ValueError("year must be between 2024 and 2050")
        return v
