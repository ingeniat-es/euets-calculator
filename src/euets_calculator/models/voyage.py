"""Voyage record model."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

@dataclass
class Voyage:
    voyage_id: str
    vessel_imo: str
    vessel_name: str
    departure_port: str
    arrival_port: str
    departure_date: date
    arrival_date: date
    voyage_type: str
    distance_nm: Decimal
    cargo_dwt: Optional[Decimal] = None
    cargo_teu: Optional[Decimal] = None
    eu_ets_coverage: Optional[Decimal] = None
    fuelEU_compliance_year: Optional[int] = None

    def __post_init__(self):
        if isinstance(self.distance_nm, float):
            self.distance_nm = Decimal(str(self.distance_nm))
        if isinstance(self.cargo_dwt, float):
            self.cargo_dwt = Decimal(str(self.cargo_dwt))
        if isinstance(self.cargo_teu, float):
            self.cargo_teu = Decimal(str(self.cargo_teu))
