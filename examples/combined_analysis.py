#!/usr/bin/env python3
"""
Example: Combined FuelEU + CII Analysis

Shows how to run both engines for a comprehensive compliance assessment.
"""
import sys
sys.path.insert(0, 'src')

from decimal import Decimal
from euets_calculator.engines.fuelleu_engine import FuelEUEngine
from euets_calculator.engines.cii_engine import CIIEngine
from euets_calculator.models.fuel import FuelRecord


def main():
    print("=" * 80)
    print("Combined FuelEU + CII Compliance Assessment")
    print("Vessel: MV Test (IMO 9123456) | Type: Container | Size: Medium")
    print("=" * 80)
    print()

    # FuelEU Analysis
    fuel_engine = FuelEUEngine()
    fuel_record = FuelRecord(
        vessel_imo="9123456",
        voyage_id="V001",
        fuel_type="VLSFO",
        quantity_mt=Decimal("10000"),
    )

    print("--- FuelEU Compliance ---")
    for year in [2025, 2030, 2035, 2040]:
        result = fuel_engine.compute([fuel_record], year)
        compliant = "COMPLIANT" if result.is_compliant else "NON-COMPLIANT"
        print(f"Year {year}: {result.ghg_intensity_kgco2eq_mj} kgCO2eq/MJ "
              f"| Limit: {result.compliance_limit} | {compliant}")
    print()

    # CII Analysis
    cii_engine = CIIEngine()
    cii_result = cii_engine.compute(
        vessel_imo="9123456",
        vessel_type="Container",
        total_co2_tonnes=Decimal("5000"),
        cargo_capacity=Decimal("10000"),
        annual_distance_nm=Decimal("50000"),
        vessel_size="medium",
    )

    print("--- CII Rating ---")
    print(f"Annual CII: {cii_result.annual_cii} gCO2/tonne-nm")
    print(f"Rating: {cii_result.rating} ({cii_result.rating_description})")
    print(f"Reference Line: {cii_result.reference_line}")
    print(f"Requires CIP: {'YES' if cii_result.requires_cip else 'NO'}")
    print()

    # CIP Measures
    if cii_result.requires_cip:
        print("--- CIP Measures (Target: C) ---")
        measures = cii_engine.calculate_cip_measures(
            cii_result.annual_cii, cii_result.reference_line, "C"
        )
        for m in measures:
            status = "✓" if m['meets_target'] else "✗"
            print(f"  {status} {m['measure']} ({m['typical_impact']})")


if __name__ == "__main__":
    main()
