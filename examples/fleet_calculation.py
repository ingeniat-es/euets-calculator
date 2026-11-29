#!/usr/bin/env python3
"""
Example: EU ETS Calculation for a Fleet of Vessels

Demonstrates batch processing of multiple vessels and fuel types.
"""
import sys
sys.path.insert(0, 'src')

from decimal import Decimal
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord


def main():
    engine = ETSEngine()

    # Fleet data: (vessel_name, imo, fuel_type, quantity_mt, voyage_type)
    fleet = [
        ("MV Alpha", "9111111", "VLSFO", Decimal("800"), "INTRA"),
        ("MV Beta", "9222222", "LSMGO", Decimal("200"), "EXTRA"),
        ("MV Gamma", "9333333", "VLSFO", Decimal("1200"), "INTRA"),
        ("MV Delta", "9444444", "LNG", Decimal("500"), "EXTRA"),
        ("MV Epsilon", "9555555", "METHANOL", Decimal("300"), "INTRA"),
    ]

    phase_in_year = 2025
    eua_price = Decimal("80")

    print("=" * 80)
    print(f"EU ETS Calculation — Year {phase_in_year} | EUA Price: EUR {eua_price}/tCO2")
    print("=" * 80)
    print()

    total_emissions = Decimal("0")
    total_cost = Decimal("0")

    for vessel_name, imo, fuel_type, quantity, voyage_type in fleet:
        coverage = engine.get_coverage_factor(voyage_type)
        fuel_record = FuelRecord(
            vessel_imo=imo,
            voyage_id=f"{imo}-V001",
            fuel_type=fuel_type,
            quantity_mt=quantity,
            voyage_type=voyage_type,
        )
        results = engine.compute([fuel_record], phase_in_year, eua_price, coverage)
        r = results[0]

        total_emissions += r.emissions_tCO2
        total_cost += r.computed_cost_eur

        print(f"{vessel_name} ({imo})")
        print(f"  Fuel: {fuel_type} | Qty: {quantity}t | Voyage: {voyage_type}")
        print(f"  Emissions: {r.emissions_tCO2} tCO2 | Cost: EUR {r.computed_cost_eur}")
        print()

    print("=" * 80)
    print(f"TOTAL: {total_emissions} tCO2 | EUR {total_cost}")
    print("=" * 80)


if __name__ == "__main__":
    main()
