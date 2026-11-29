"""Charterparty allocation result schema."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator


@dataclass
class AllocationResult:
    charterer_share_tCO2: Decimal
    charterer_cost_eur: Decimal
    owner_share_tCO2: Decimal
    owner_cost_eur: Decimal
    charterer_days: int
    total_days: int
    charterer_pct: Decimal
    clause_type: str
    input_hash: str
    computed_at: datetime

    def to_dict(self) -> dict:
        return {
            "charterer_share_tCO2": str(self.charterer_share_tCO2),
            "charterer_cost_eur": str(self.charterer_cost_eur),
            "owner_share_tCO2": str(self.owner_share_tCO2),
            "owner_cost_eur": str(self.owner_cost_eur),
            "charterer_days": self.charterer_days,
            "total_days": self.total_days,
            "charterer_pct": str(self.charterer_pct),
            "clause_type": self.clause_type,
            "input_hash": self.input_hash,
            "computed_at": self.computed_at.isoformat(),
        }


class AllocationRecord(BaseModel):
    """Validation model for allocation records."""

    vessel_imo: str = Field(..., pattern=r"^\d{7}$")
    year: int
    total_allowances: Decimal
    allocated_allowances: Decimal
    method: str

    @field_validator("method")
    @classmethod
    def method_must_be_valid(cls, v):
        allowed = ("linear", "free", "market")
        if v not in allowed:
            raise ValueError(f"method must be one of {allowed}")
        return v
