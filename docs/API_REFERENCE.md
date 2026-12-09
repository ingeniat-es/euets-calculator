# EU ETS Calculator — API Reference

**Package:** `euets-calculator` v1.0.6 · **Python ≥ 3.10** · **License:** MIT

Multi-engine maritime compliance calculator: **EU ETS**, **FuelEU Maritime**,
**CII rating**, and **allowance/charterparty allocation**. All monetary values
use `Decimal` for exact arithmetic; every result carries a SHA-256 input hash
for audit traceability.

---

## Quick Start

```python
from decimal import Decimal
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord

engine = ETSEngine()
results = engine.compute(
    [FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"))],
    phase_in_year=2025,
    eua_price_eur_per_tCO2=Decimal("80"),
    coverage_factor=Decimal("1.0"),   # intra-EU voyage
)
print(results[0].emissions_tCO2)      # Decimal('2958.3000')
print(results[0].computed_cost_eur)   # Decimal('236664.00')
```

---

## Official Regulatory Parameters (pinned in `tests/test_accuracy.py`)

### EU ETS Maritime Phase-in — Directive 2003/87/EC Art. 3g(6)(a)

| Compliance Year | Share of Covered Emissions Subject to Surrender |
|-----------------|------------------------------------------------|
| 2024            | **40%**                                        |
| 2025            | **70%**                                        |
| 2026 and later  | **100%**                                       |

### Voyage Coverage

| Voyage Type | Coverage Factor |
|-------------|-----------------|
| Intra-EU (`INTRA`)          | 1.0 (100%) |
| Extra-EU (`EXTRA`)          | 0.5 (50%)  |
| Mixed / custom override     | any `Decimal` in [0, 1] |

### Default CO2 Emission Factors (tCO2/t fuel)

| Fuel      | EF (tCO2/t) | Fuel      | EF (tCO2/t) |
|-----------|-------------|-----------|-------------|
| VLSFO/HFO/LSFO/LFO/DFO | 3.114 | LNG        | 2.750 |
| MGO / LSMGO              | 3.206 | LPG        | 3.000 |
| METHANOL                 | 1.375 | BIO_FUEL / BIOGAS / AMMONIA / HYDROGEN | 0.000 (biogenic/zero-carbon) |

Unknown fuel types fall back to the VLSFO factor (3.114).

---

## Engine 1 — EU ETS (`euets_calculator.engines.ets_engine`)

### `ETSEngine.compute(fuel_records, phase_in_year, eua_price_eur_per_tCO2, coverage_factor=None) -> list[ETSResult]`

Per-fuel EU ETS compliance computation.

| Parameter | Type | Description |
|-----------|------|-------------|
| `fuel_records` | `list[FuelRecord]` | Fuel consumed on the voyage (see Models) |
| `phase_in_year` | `int` | Compliance year (2024 → 0.40, 2025 → 0.70, ≥2026 → 1.0; pre-2024 → 1.0) |
| `eua_price_eur_per_tCO2` | `Decimal` | EUA price in EUR per tCO2 |
| `coverage_factor` | `Decimal \| None` | Voyage coverage; defaults to intra-EU (1.0) |

```python
results = engine.compute(
    [FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"))],
    phase_in_year=2025,
    eua_price_eur_per_tCO2=Decimal("80"),
)
# emissions = 1000 × 3.114 × 0.70 × 1.0 = 2179.80 tCO2
# cost      = 2179.80 × 80              = €174,384.00
```

### `ETSEngine.compute_voyage_aggregate(fuel_records, phase_in_year, eua_price_eur_per_tCO2, coverage_factor=None) -> ETSResult`

Aggregates a multi-fuel voyage into a single result (`fuel_type="COMBINED"`,
own input hash). Raises `ValueError` on empty input.

### `ETSEngine.get_coverage_factor(voyage_type, eu_ets_coverage=None) -> Decimal`

Maps `"INTRA"` → 1.0, `"EXTRA"` → 0.5, anything else → 0.75; explicit
`eu_ets_coverage` overrides all defaults.

---

## Engine 2 — FuelEU Maritime (`euets_calculator.engines.fuelleu_engine`)

### `FuelEUEngine.compute(fuel_records, compliance_year, total_energy_mj=None) -> FuelEUResult`

Computes GHG intensity vs. the FuelEU annual reduction target (Regulation
(EU) 2023/1805), with baseline energy-intensity (VLC-C) comparison.

| Parameter | Type | Description |
|-----------|------|-------------|
| `fuel_records` | `list[FuelRecord]` | Fuels with NCV + GHG intensity applied internally |
| `compliance_year` | `int` | Target year for the reduction limit |
| `total_energy_mj` | `Decimal \| None` | Override computed total energy (MJ) |

```python
result = engine.compute(
    [FuelRecord("9123456", "V001", "METHANOL", Decimal("1000"))],
    compliance_year=2030,
)
# result.ghg_intensity_kgco2eq_mj, result.compliance_limit,
# result.intensity_gap, result.is_compliant, result.fuelEU_credit
```

Helper methods: `get_compliance_limit(year)`, `get_vlcc(year)`,
`calculate_compliance_gap(actual, vlcc)`, `calculate_energy_intensity(...)`,
`calculate_fuel_credit(fr)`, `calculate_supercredit(fr, year)`,
`calculate_pooling_transfer(credits, ratio)`.

---

## Engine 3 — CII Rating (`euets_calculator.engines.cii_engine`)

### `CIIEngine.compute(vessel_imo, vessel_type, total_co2_tonnes, cargo_capacity, annual_distance_nm, vessel_size="medium") -> CIIResult`

Computes the annual CII score and A–E rating (IMO Data Collection System).

```python
result = engine.compute(
    vessel_imo="9123456",
    vessel_type="Bulk",
    total_co2_tonnes=Decimal("5000"),
    cargo_capacity=Decimal("10000"),
    annual_distance_nm=Decimal("50000"),
    vessel_size="medium",
)
# result.annual_cii, result.reference_line, result.rating ("A".."E"),
# result.requires_cip (True for D/E)
```

Helper methods: `calculate_cip_measures(...)`, `calculate_cii_rating(...)`,
`get_reference_co2(year, vessel_type, size)`, `calculate_cii_score(...)`,
`calculate_operational_factor(speed, design_speed)`,
`calculate_capacity_factor(actual, design)`, `calculate_distance_factor(dist)`,
`calculate_actual_co2(fuel, ef)`, `calculate_grt(gt)`, `get_air_lift_factor()`,
`get_rating_thresholds(year)`, `get_yearly_reduction_target(year)`,
`get_compliance_history()`.

---

## Engine 4 — Allocation (`euets_calculator.engines.allocation_engine`)

### `AllocationEngine.calculate_allocation(total_allowances, method, year, coverage_factor=None) -> Decimal`

Applies the official phase-in schedule to a total allowance pool.
`method` ∈ `"linear" | "free" | "market"`; raises `ValueError` for invalid
method or negative allowances.

```python
Decimal("100000")  # total allowances
AllocationEngine().calculate_allocation(
    Decimal("100000"), method="linear", year=2025, coverage_factor=Decimal("1.0")
)
# 100000 × 0.70 (2025 phase-in) = 70000.0000
```

### `CharterpartyAllocationEngine.allocate_ets(ets_result, cp_type, clause_type, charter_start_date, charter_end_date, off_hire_days=0, db_value=None, custom_clause=None, eua_price=None) -> AllocationResult`

Splits an `ETSResult` between charterer and owner.

| Clause | Split Rule |
|--------|-----------|
| `BIMCO_SHORTNM` | By hire days: charterer = (total_days − off_hire_days) / total_days |
| `BIMCO_SHIPMAN` | By DB value (`db_value`, 0.0–1.0; default 1.0) |
| `CUSTOM`        | Explicit `custom_clause = {"charterer_pct": "0.6", "owner_pct": "0.4"}` |
| `NONE`          | No allocation (owner retains all) |

```python
from datetime import date
alloc = CharterpartyAllocationEngine().allocate_ets(
    ets_result, cp_type="TIME", clause_type="BIMCO_SHORTNM",
    charter_start_date=date(2025, 1, 1), charter_end_date=date(2025, 12, 31),
    off_hire_days=15,
)
# alloc.charterer_share_tCO2, alloc.owner_cost_eur, alloc.input_hash (SHA-256)
```

---

## Data Models

### `FuelRecord` (`euets_calculator.models.fuel`)

```python
@dataclass
class FuelRecord:
    vessel_imo: str
    voyage_id: str
    fuel_type: str            # VLSFO, LSMGO, LNG, METHANOL, BIO_FUEL, ...
    quantity_mt: Decimal      # tonnes (floats auto-converted to Decimal)
    voyage_type: str = "INTRA"
    fuel_date: str | None = None
    port_of_loading: str | None = None
    port_of_discharge: str | None = None
    notes: str | None = None
```

### `ETSResult` (`euets_calculator.schemas.ets`)

Fields: `fuel_consumed_mt`, `emission_factor`, `phase_in_factor`,
`coverage_factor`, `emissions_tCO2`, `eua_price_eur_per_tCO2`,
`computed_cost_eur`, `input_hash` (SHA-256), `computed_at`, `year`,
`vessel_imo`, `voyage_id`, `fuel_type`. Serialize with `.to_dict()`.

### `ETSRecord` (Pydantic validation model)

Validates API payloads: IMO must match `^\d{7}$`, quantity > 0,
known fuel types. Use for request validation at service boundaries.

### `AllocationResult` (`euets_calculator.schemas.allocation`)

Fields: `charterer_share_tCO2`, `charterer_cost_eur`, `owner_share_tCO2`,
`owner_cost_eur`, `charterer_days`, `total_days`, `charterer_pct`,
`clause_type`, `input_hash`, `computed_at`. Serialize with `.to_dict()`.

---

## CLI Reference (`euets-calc`)

| Command | Purpose | Key Options |
|---------|---------|-------------|
| `ets` | EU ETS compliance for one fuel record | `--imo --voyage-id --fuel-type --quantity --voyage-type {INTRA,EXTRA,MIXED} --phase-in-year --eua-price --output {text,json}` |
| `allocate` | Charterparty allocation of an ETS result | adds `--cp-type --clause-type --charter-start --charter-end --off-hire-days --db-value` |
| `fuel_eu` | FuelEU Maritime GHG intensity check | `--imo --voyage-id --fuel-type --quantity --compliance-year --output` |
| `cii` | CII rating | `--imo --vessel-type --co2 --cargo-capacity --distance --size --output` |
| `calculate` | Quick emission/cost calculation | `--fuel-type --quantity --year --price-per-tonne --coverage --output` |
| `allocation` | Allowance pool allocation | `--total-allowances --method {linear,free,market} --year --coverage --output` |
| `compare` | Two-fuel comparison | `--fuel-type-a --fuel-type-b --quantity --year --price --output` |
| `report` | Full compliance report (JSON/text) | `--fuel-type --quantity --year --price --output` |
| `sensitivity` | EUA price sensitivity sweep | `--fuel-type --quantity --price-min --price-max --price-steps --years --output` |

Example:

```bash
euets-calc ets --imo 9123456 --voyage-id V001 --fuel-type VLSFO \
    --quantity 1000 --voyage-type INTRA --phase-in-year 2025 \
    --eua-price 80 --output json
```

---

## Audit Trail

Every engine result embeds `input_hash` — the SHA-256 of a canonical JSON
representation of the inputs (sorted keys). Two runs with identical inputs
produce identical hashes, enabling tamper-evident recomputation and dispute
resolution in charterparty cost allocation.

---

## Validation & Accuracy

* `tests/test_accuracy.py` — golden cases pinned to the **official EU phase-in
  schedule (40% / 70% / 100%)**, coverage rules, emission factors, and hand-
  computed cost expectations.
* `tests/test_ets_engine.py`, `tests/test_comprehensive.py` — full unit and
  edge-case coverage (148 tests total).
