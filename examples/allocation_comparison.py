#!/usr/bin/env python3
"""
Example: Charterparty Cost Allocation Comparison

Shows how different BIMCO clauses affect cost allocation between owner and charterer.
"""
import sys
sys.path.insert(0, 'src')

from datetime import date
from decimal import Decimal
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.engines.allocation_engine import CharterpartyAllocationEngine
from euets_calculator.models.fuel import FuelRecord


def main():
    engine = ETSEngine()
    alloc_engine = CharterpartyAllocationEngine()

    fuel_record = FuelRecord(
        vessel_imo="9123456",
        voyage_id="V001",
        fuel_type="VLSFO",
        quantity_mt=Decimal("1000"),
    )

    # Get aggregate ETS result
    ets_result = engine.compute_voyage_aggregate(
        [fuel_record], 2025, Decimal("80"), Decimal("1.0")
    )

    start = date(2025, 1, 1)
    end = date(2025, 12, 31)

    print("=" * 80)
    print("Charterparty Allocation — BIMCO Clause Comparison")
    print(f"Vessel: 9123456 | Fuel: VLSFO 1000t | Total Emissions: {ets_result.emissions_tCO2} tCO2")
    print("=" * 80)
    print()

    # Test different clauses
    scenarios = [
        ("BIMCO_SHORTNM", {"off_hire_days": 0}),
        ("BIMCO_SHORTNM", {"off_hire_days": 10}),
        ("BIMCO_SHIPMAN", {"db_value": 1.0}),
        ("BIMCO_SHIPMAN", {"db_value": 0.75}),
        ("BIMCO_SHIPMAN", {"db_value": 0.50}),
        ("BIMCO_SHIPMAN", {"db_value": 0.0}),
        ("CUSTOM", {"custom_clause": {"charterer_pct": "0.60", "owner_pct": "0.40"}}),
        ("NONE", {}),
    ]

    for clause_type, kwargs in scenarios:
        result = alloc_engine.allocate_ets(
            ets_result, "TIME", clause_type, start, end, **kwargs
        )
        print(f"Clause: {clause_type}")
        print(f"  Charterer: {result.charterer_share_tCO2} tCO2 (EUR {result.charterer_cost_eur})")
        print(f"  Owner:     {result.owner_share_tCO2} tCO2 (EUR {result.owner_cost_eur})")
        print()


if __name__ == "__main__":
    main()
