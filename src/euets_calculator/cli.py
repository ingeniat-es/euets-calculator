"""CLI tool for EU ETS Maritime Compliance Calculator."""
from __future__ import annotations
import functools
import json
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
import click

from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.engines.allocation_engine import CharterpartyAllocationEngine
from euets_calculator.engines.fuelleu_engine import FuelEUEngine
from euets_calculator.engines.cii_engine import CIIEngine
from euets_calculator.models.fuel import FuelRecord


class DecimalParamType(click.ParamType):
    """Click param type that parses directly into ``Decimal`` (no float)."""

    name = "decimal"

    def convert(self, value, param=None, ctx=None):
        if isinstance(value, Decimal):
            return value
        try:
            d = Decimal(str(value))
            if not d.is_finite():
                raise InvalidOperation(value)
        except (InvalidOperation, TypeError, ValueError):
            self.fail(f"{value!r} is not a valid decimal number", param, ctx)
        return d


DECIMAL = DecimalParamType()


def _handle_errors(f):
    """Report engine ValueErrors cleanly instead of crashing with a traceback."""

    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except ValueError as exc:
            click.echo(f"Error: {exc}", err=True)
            sys.exit(1)

    return wrapper


@click.group()
def main():
    """EU ETS Maritime Compliance Calculator"""
    pass


@main.command()
@click.option("--imo", required=True, help="Vessel IMO number")
@click.option("--voyage-id", required=True, help="Voyage identifier")
@click.option("--fuel-type", required=True, help="Fuel type (VLSFO, LSMGO, LNG, METHANOL)")
@click.option("--quantity", required=True, type=DECIMAL, help="Fuel quantity in tonnes")
@click.option("--voyage-type", default="INTRA", type=click.Choice(["INTRA", "EXTRA", "MIXED"]))
@click.option("--phase-in-year", default=2025, type=int, help="Compliance year (>= 2024)")
@click.option("--eua-price", default=Decimal("80"), type=DECIMAL, help="EUA price in EUR/tCO2")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def ets(imo, voyage_id, fuel_type, quantity, voyage_type, phase_in_year, eua_price, output):
    """Calculate EU ETS emissions and cost for a voyage."""
    engine = ETSEngine()
    fuel_record = FuelRecord(
        vessel_imo=imo, voyage_id=voyage_id, fuel_type=fuel_type,
        quantity_mt=quantity, voyage_type=voyage_type,
    )
    coverage = engine.get_coverage_factor(voyage_type)
    results = engine.compute([fuel_record], phase_in_year, eua_price, coverage)
    if not results:
        click.echo("No results generated.")
        sys.exit(1)
    result = results[0]
    if output == "json":
        click.echo(json.dumps(result.to_dict(), indent=2))
    else:
        click.echo(f"=== EU ETS Calculation Result ===")
        click.echo(f"Vessel IMO:      {result.vessel_imo}")
        click.echo(f"Voyage ID:       {result.voyage_id}")
        click.echo(f"Fuel Type:       {result.fuel_type}")
        click.echo(f"Fuel Consumed:   {result.fuel_consumed_mt} t")
        click.echo(f"Emission Factor: {result.emission_factor} tCO2/t")
        click.echo(f"Phase-in Factor: {result.phase_in_factor}")
        click.echo(f"Coverage Factor: {result.coverage_factor}")
        click.echo(f"Emissions:       {result.emissions_tCO2} tCO2")
        click.echo(f"EUA Price:       EUR {result.eua_price_eur_per_tCO2}/tCO2")
        click.echo(f"Computed Cost:   EUR {result.computed_cost_eur}")
        click.echo(f"Year:            {result.year}")
        click.echo(f"Input Hash:      {result.input_hash}")


@main.command()
@click.option("--imo", required=True, help="Vessel IMO number")
@click.option("--voyage-id", required=True, help="Voyage identifier")
@click.option("--fuel-type", required=True, help="Fuel type")
@click.option("--quantity", required=True, type=DECIMAL, help="Fuel quantity in tonnes")
@click.option("--cp-type", default="TIME", type=click.Choice(["TIME", "VOYAGE", "BAREBOAT"]))
@click.option("--clause-type", default="BIMCO_SHORTNM", type=click.Choice(["BIMCO_SHORTNM", "BIMCO_SHIPMAN", "CUSTOM", "NONE"]))
@click.option("--charter-start", required=True, type=str, help="Charter start date (YYYY-MM-DD)")
@click.option("--charter-end", required=True, type=str, help="Charter end date (YYYY-MM-DD)")
@click.option("--off-hire-days", default=0, type=int, help="Off-hire days")
@click.option("--db-value", default=None, type=DECIMAL, help="DB value for SHIPMAN (0.0-1.0)")
@click.option("--phase-in-year", default=2025, type=int, help="Compliance year (>= 2024)")
@click.option("--voyage-type", default="INTRA", type=click.Choice(["INTRA", "EXTRA", "MIXED"]),
              help="Voyage type for the EU ETS coverage factor")
@click.option("--eua-price", default=Decimal("80"), type=DECIMAL, help="EUA price in EUR/tCO2")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def allocate(imo, voyage_id, fuel_type, quantity, cp_type, clause_type, charter_start,
             charter_end, off_hire_days, db_value, phase_in_year, voyage_type, eua_price, output):
    """Allocate EU ETS costs to a charterparty."""
    ets_engine = ETSEngine()
    alloc_engine = CharterpartyAllocationEngine()
    fuel_record = FuelRecord(
        vessel_imo=imo, voyage_id=voyage_id, fuel_type=fuel_type,
        quantity_mt=quantity,
    )
    coverage = ets_engine.get_coverage_factor(voyage_type)
    ets_result = ets_engine.compute_voyage_aggregate(
        [fuel_record], phase_in_year, eua_price, coverage
    )
    start = datetime.strptime(charter_start, "%Y-%m-%d").date()
    end = datetime.strptime(charter_end, "%Y-%m-%d").date()
    alloc_result = alloc_engine.allocate_ets(
        ets_result, cp_type, clause_type, start, end, off_hire_days, db_value,
    )
    if output == "json":
        click.echo(json.dumps(alloc_result.to_dict(), indent=2))
    else:
        click.echo(f"=== Charterparty Allocation Result ===")
        click.echo(f"Clause Type:     {alloc_result.clause_type}")
        click.echo(f"Charterer Share: {alloc_result.charterer_share_tCO2} tCO2 (EUR {alloc_result.charterer_cost_eur})")
        click.echo(f"Owner Share:     {alloc_result.owner_share_tCO2} tCO2 (EUR {alloc_result.owner_cost_eur})")
        click.echo(f"Charterer Days:  {alloc_result.charterer_days}/{alloc_result.total_days}")
        click.echo(f"Charterer %:     {alloc_result.charterer_pct}")


@main.command()
@click.option("--imo", required=True, help="Vessel IMO number")
@click.option("--voyage-id", required=True, help="Voyage identifier")
@click.option("--fuel-type", required=True, help="FuelEU-supported fossil fuel (VLSFO/HFO/LSFO/LFO/MGO/LSMGO/MDO)")
@click.option("--quantity", required=True, type=DECIMAL, help="Fuel quantity in tonnes")
@click.option("--voyage-type", default="INTRA", type=click.Choice(["INTRA", "EXTRA"]),
              help="FuelEU scope: INTRA=100%%, EXTRA=50%%")
@click.option("--compliance-year", default=2025, type=int, help="FuelEU reporting year")
@click.option("--ops-electricity-mj", default=Decimal("0"), type=DECIMAL,
              help="FuelEU-scoped shore electricity delivered to ship (MJ)")
@click.option("--rfnbo-energy-mj", default=Decimal("0"), type=DECIMAL,
              help="Certified RFNBO energy eligible for Article 5 multiplier (MJ)")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def fuel_eu(imo, voyage_id, fuel_type, quantity, voyage_type, compliance_year,
           ops_electricity_mj, rfnbo_energy_mj, output):
    """Calculate FuelEU Maritime well-to-wake compliance metrics."""
    engine = FuelEUEngine()
    fuel_record = FuelRecord(
        vessel_imo=imo, voyage_id=voyage_id, fuel_type=fuel_type,
        quantity_mt=quantity, voyage_type=voyage_type,
    )
    result = engine.compute(
        [fuel_record], compliance_year,
        ops_electricity_mj=ops_electricity_mj,
        rfnbo_energy_mj=rfnbo_energy_mj,
    )
    if output == "json":
        click.echo(json.dumps(result.to_dict(), indent=2))
    else:
        click.echo("=== FuelEU Compliance Result ===")
        click.echo(f"Vessel IMO:        {result.vessel_imo}")
        click.echo(f"Total Energy:      {result.total_energy_mj} MJ")
        click.echo(f"Total GHG:         {result.total_ghg_kgco2eq} kgCO2eq")
        click.echo(f"GHG Intensity:     {result.ghg_intensity_gco2eq_mj} gCO2eq/MJ")
        click.echo(f"Compliance Limit:  {result.compliance_limit} gCO2eq/MJ")
        click.echo(f"Intensity Gap:     {result.intensity_gap} gCO2eq/MJ")
        click.echo(f"Compliance Balance:{result.compliance_balance_gco2eq} gCO2eq")
        click.echo("--- FuelEU Audit Precision ---")
        click.echo(f"Actual GHG Intensity (exact): {result.ghg_intensity_exact} gCO2eq/MJ")
        click.echo(f"Target GHG Intensity (exact): {result.compliance_limit_exact} gCO2eq/MJ")
        click.echo(f"Intensity Gap (exact):         {result.intensity_gap_exact} gCO2eq/MJ")
        click.echo(f"Compliance Balance (exact):   {result.compliance_balance_exact_gco2eq} gCO2eq")
        click.echo("Balance formula: (target_exact - actual_exact) x total_energy")
        click.echo(f"Compliant:         {'YES' if result.is_compliant else 'NO'}")
        click.echo(f"FuelEU Credit:     {result.fuelEU_credit} gCO2eq")
        click.echo(f"FuelEU Penalty:    EUR {result.fuel_eu_penalty_eur}")

@main.command()
@click.option("--imo", required=True, help="Vessel IMO number")
@click.option("--vessel-type", required=True, type=click.Choice(["Container", "Bulk", "Tanker", "RoRo", "General_Cargo"]))
@click.option("--co2", required=True, type=DECIMAL, help="Annual CO2 emissions (tonnes)")
@click.option("--cargo-capacity", required=True, type=DECIMAL,
              help="CII capacity: DWT for Container/Bulk/Tanker/General_Cargo; GT for RoRo")
@click.option("--distance", required=True, type=DECIMAL, help="Annual distance (nautical miles)")
@click.option("--size", default="medium", type=click.Choice(["small", "medium", "large", "very_large"]), help="Deprecated compatibility option; ignored by IMO G2")
@click.option("--year", default=2026, type=int, help="CII reporting year (2023-2030)")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def cii(imo, vessel_type, co2, cargo_capacity, distance, size, year, output):
    """Calculate CII rating."""
    engine = CIIEngine()
    result = engine.compute(imo, vessel_type, co2, cargo_capacity, distance, size, year)
    if output == "json":
        click.echo(json.dumps(result.to_dict(), indent=2))
    else:
        click.echo(f"=== CII Rating Result ===")
        click.echo(f"Vessel IMO:       {result.vessel_imo}")
        click.echo(f"Vessel Type:      {result.vessel_type}")
        click.echo(f"Annual CII:       {result.annual_cii}")
        click.echo(f"2019 Reference:   {result.reference_line} gCO2/{result.capacity_unit}·nm")
        click.echo(f"Required CII:     {result.required_cii} gCO2/{result.capacity_unit}·nm")
        click.echo(f"Rating:           {result.rating} ({result.rating_description})")
        click.echo(f"Rating Boundaries: {result.rating_boundaries}")
        click.echo(f"Year:             {result.year}")
        cip_str = "YES" if result.requires_cip else "NO"
        click.echo(f"Requires CIP:     {cip_str}")


@main.command()
@click.option("--fuel-type", required=True, help="Fuel type (VLSFO, LSMGO, LNG, METHANOL)")
@click.option("--quantity", required=True, type=DECIMAL, help="Fuel quantity in tonnes")
@click.option("--year", default=2025, type=int, help="Compliance year (>= 2024)")
@click.option("--price-per-tonne", default=Decimal("80"), type=DECIMAL, help="EUA price in EUR/tCO2")
@click.option("--coverage", default=Decimal("1"), type=DECIMAL, help="Coverage factor (0.0-1.0)")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def calculate(fuel_type, quantity, year, price_per_tonne, coverage, output):
    """Quick calculate emissions for a fuel type."""
    engine = ETSEngine()
    records = [FuelRecord(vessel_imo="0000000", voyage_id="CALC", fuel_type=fuel_type, quantity_mt=quantity)]
    results = engine.compute(records, year, price_per_tonne, coverage)
    if not results:
        click.echo("No results generated.")
        sys.exit(1)
    result = results[0]
    if output == "json":
        click.echo(json.dumps(result.to_dict(), indent=2))
    else:
        click.echo(f"=== Quick ETS Calculation ===")
        click.echo(f"Fuel Type:       {result.fuel_type}")
        click.echo(f"Quantity:        {result.fuel_consumed_mt} t")
        click.echo(f"Emissions:       {result.emissions_tCO2} tCO2")
        click.echo(f"Cost:            EUR {result.computed_cost_eur}")


@main.command()
@click.option("--total-allowances", required=True, type=DECIMAL, help="Total allowances available")
@click.option("--method", default="linear", type=click.Choice(["linear", "free", "market"]), help="Allocation method")
@click.option("--year", default=2025, type=int, help="Compliance year (>= 2024)")
@click.option("--coverage", default=Decimal("1"), type=DECIMAL, help="Coverage factor")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def allocation(total_allowances, method, year, coverage, output):
    """Calculate allowance allocation."""
    from euets_calculator.engines.allocation_engine import AllocationEngine
    engine = AllocationEngine()
    alloc = engine.calculate_allocation(
        total_allowances, method, year, coverage
    )
    if output == "json":
        click.echo(json.dumps({"allocation": str(alloc), "method": method, "year": year}, indent=2))
    else:
        click.echo(f"=== Allocation Result ===")
        click.echo(f"Method:          {method}")
        click.echo(f"Year:            {year}")
        click.echo(f"Total:           {total_allowances}")
        click.echo(f"Allocated:       {alloc}")


@main.command()
@click.option("--fuel-type-a", required=True, help="First fuel type")
@click.option("--fuel-type-b", required=True, help="Second fuel type")
@click.option("--quantity", default=Decimal("1000"), type=DECIMAL, help="Quantity in tonnes")
@click.option("--year", default=2025, type=int, help="Compliance year (>= 2024)")
@click.option("--price", default=Decimal("80"), type=DECIMAL, help="EUA price")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def compare(fuel_type_a, fuel_type_b, quantity, year, price, output):
    """Compare emissions between two fuel types."""
    engine = ETSEngine()
    records = [
        FuelRecord(vessel_imo="0000000", voyage_id="CMP", fuel_type=fuel_type_a, quantity_mt=quantity),
        FuelRecord(vessel_imo="0000000", voyage_id="CMP", fuel_type=fuel_type_b, quantity_mt=quantity),
    ]
    results = engine.compute(records, year, price)
    if output == "json":
        click.echo(json.dumps([r.to_dict() for r in results], indent=2))
    else:
        click.echo(f"=== Fuel Comparison ===")
        for r in results:
            click.echo(f"{r.fuel_type}: {r.emissions_tCO2} tCO2 (EUR {r.computed_cost_eur})")


@main.command()
@click.option("--fuel-type", required=True, help="Fuel type")
@click.option("--quantity", required=True, type=DECIMAL, help="Quantity in tonnes")
@click.option("--year", default=2025, type=int, help="Compliance year (>= 2024)")
@click.option("--price", default=Decimal("80"), type=DECIMAL, help="EUA price")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def report(fuel_type, quantity, year, price, output):
    """Generate emissions report."""
    engine = ETSEngine()
    records = [FuelRecord(vessel_imo="0000000", voyage_id="RPT", fuel_type=fuel_type, quantity_mt=quantity)]
    results = engine.compute(records, year, price)
    if not results:
        click.echo("No results generated.")
        sys.exit(1)
    result = results[0]
    if output == "json":
        click.echo(json.dumps(result.to_dict(), indent=2))
    else:
        click.echo(f"=== Emissions Report ===")
        click.echo(f"Date:            {datetime.now().strftime('%Y-%m-%d')}")
        click.echo(f"Fuel Type:       {result.fuel_type}")
        click.echo(f"Quantity:        {result.fuel_consumed_mt} t")
        click.echo(f"Emissions:       {result.emissions_tCO2} tCO2")
        click.echo(f"Cost:            EUR {result.computed_cost_eur}")
        click.echo(f"Year:            {result.year}")


@main.command()
@click.option("--fuel-type", required=True, help="Fuel type (VLSFO, LSMGO, LNG, METHANOL)")
@click.option("--quantity", required=True, type=DECIMAL, help="Fuel quantity in tonnes")
@click.option("--price-min", default=Decimal("50"), type=DECIMAL, help="Minimum EUA price in EUR/tCO2")
@click.option("--price-max", default=Decimal("120"), type=DECIMAL, help="Maximum EUA price in EUR/tCO2")
@click.option("--price-steps", default=7, type=int, help="Number of price steps (>= 2)")
@click.option("--years", default="2025,2026,2027", help="Compliance years (comma-separated, >= 2024)")
@click.option("--output", default="text", type=click.Choice(["text", "json"]))
@_handle_errors
def sensitivity(fuel_type, quantity, price_min, price_max, price_steps, years, output):
    """Perform sensitivity analysis on EUA price and compliance years."""
    if price_steps < 2:
        click.echo("Error: --price-steps must be >= 2", err=True)
        sys.exit(1)
    engine = ETSEngine()
    price_step = (price_max - price_min) / Decimal(str(price_steps - 1))
    year_list = [int(y.strip()) for y in years.split(",")]

    results = []
    for year in year_list:
        for i in range(price_steps):
            price = price_min + (price_step * Decimal(str(i)))
            coverage_dec = Decimal("1.0")
            records = [FuelRecord(vessel_imo="0000000", voyage_id="SENS", fuel_type=fuel_type, quantity_mt=quantity)]
            res = engine.compute(records, year, price, coverage_dec)
            if res:
                results.append({
                    "year": year,
                    "eua_price_eur_per_tCO2": str(price),
                    "emissions_tCO2": str(res[0].emissions_tCO2),
                    "computed_cost_eur": str(res[0].computed_cost_eur),
                })

    if output == "json":
        click.echo(json.dumps({"fuel_type": fuel_type, "quantity_mt": str(quantity), "results": results}, indent=2))
    else:
        click.echo(f"=== EU ETS Sensitivity Analysis ===")
        click.echo(f"Fuel Type:       {fuel_type}")
        click.echo(f"Quantity:        {quantity} t")
        click.echo(f"Price Range:     EUR {price_min} - {price_max}/tCO2 ({price_steps} steps)")
        click.echo(f"Years:           {', '.join(map(str, year_list))}")
        click.echo("-" * 70)
        click.echo(f"{'Year':<8} | {'EUA Price':<12} | {'Emissions tCO2':<18} | {'Cost EUR':<12}")
        click.echo("-" * 70)
        for r in results:
            click.echo(f"{r['year']:<8} | EUR {r['eua_price_eur_per_tCO2']:<10} | {r['emissions_tCO2']:<18} | EUR {r['computed_cost_eur']:<10}")


if __name__ == "__main__":
    main()
