"""Fuel consumption record model."""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

@dataclass
class FuelRecord:
    vessel_imo: str
    voyage_id: str
    fuel_type: str
    quantity_mt: Decimal
    voyage_type: str = "INTRA"
    fuel_date: Optional[str] = None
    port_of_loading: Optional[str] = None
    port_of_discharge: Optional[str] = None
    notes: Optional[str] = None

    def __post_init__(self):
        if isinstance(self.quantity_mt, float):
            self.quantity_mt = Decimal(str(self.quantity_mt))
