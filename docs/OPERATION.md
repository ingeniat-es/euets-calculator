# EU ETS / FuelEU / CII Calculator — Operations Manual

This manual covers day-to-day operation of the `euets-calculator` package:
installation, CLI usage, Python API integration, common workflows, output
interpretation, and known operational caveats.

---

## 1. Installation

### Prerequisites

- Python ≥ 3.10
- pip (standard)

### From source (editable install)

```bash
cd eu-ets-calculator
pip install -e .
```

This registers the `euets-calc` console command. Verify:

```bash
euets-calc --help
```

### Run without installing (development)

```bash
PYTHONPATH=src python3 -m euets_calculator.cli <command> [options]
```

### Dependencies (auto-installed)

| Package | Min Version | Purpose |
|---------|-------------|---------|
| `click` | 8.1 | CLI framework |
| `pydantic` | 2.0 | Schema validation (optional at runtime) |

No database, no network access, no external services — the package is fully
self-contained and deterministic.

---

## 2. CLI Commands

All commands accept `--output json` for machine-readable output (pipe into
`jq`, feed to a BI tool, or log).

### 2.1 `ets` — EU ETS emissions & cost

**Purpose**: Compute the surrender obligation and cost for a single voyage
under EU ETS maritime coverage.

```bash
euets-calc ets \
  --imo 9456789 \
  --voyage-id ROT-HAM-2025-014 \
  --fuel-type VLSFO \
  --quantity 800 \
  --voyage-type INTRA \
  --phase-in-year 2025 \
  --eua-price 85
```

**Key options**:

| Option | Default | Notes |
|--------|---------|-------|
| `--fuel-type` | — | VLSFO, LSFO, HFO, MGO, LSMGO, LNG, LPG, METHANOL, BIO_FUEL, AMMONIA, HYDROGEN |
| `--quantity` | — | Fuel in metric tonnes (Decimal, no float) |
| `--voyage-type` | INTRA | INTRA (100%), EXTRA (50%), MIXED (75% default) |
| `--phase-in-year` | 2025 | Must be ≥ 2024; raises ValueError otherwise |
| `--eua-price` | 80 | EUR per tCO₂ — use current market price |

**Output fields**:

```
emissions_tCO2        Surrenderable emissions (tCO2)
computed_cost_eur     Emissions × EUA price
phase_in_factor       Regulatory phase-in (0.40 / 0.70 / 1.00)
coverage_factor       1.0 INTRA, 0.5 EXTRA, 0.75 MIXED
input_hash            SHA-256 audit hash of inputs
```

**Example output (text)**:

```
=== EU ETS Calculation Result ===
Vessel IMO:      9456789
Voyage ID:       ROT-HAM-2025-014
Fuel Type:       VLSFO
Fuel Consumed:   800 t
Emission Factor: 3.114 tCO2/t
Phase-in Factor: 0.70
Coverage Factor: 1.0
Emissions:       1741.6800 tCO2
EUA Price:       EUR 85/tCO2
Computed Cost:   EUR 148042.80
Year:            2025
Input Hash:      a3f9c2...
```

### 2.2 `fuel-eu` — FuelEU Maritime compliance

**Purpose**: Check whether a fuel supply meets the GHG intensity limit for a
given compliance year under Regulation (EU) 2023/1805.

```bash
euets-calc fuel_eu \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type METHANOL \
  --quantity 1000 \
  --compliance-year 2030
```

**Output fields**:

```
ghg_intensity_kgco2eq_mj   Actual GHG intensity of the fuel supply
compliance_limit           Maximum allowed for the year (kgCO2eq/MJ)
intensity_gap              Positive = exceeds limit, negative = compliant
is_compliant               True/False
fuelEU_credit              Surplus (negative gap × energy) or deficit
```

**Interpretation**:
- `is_compliant: YES` → fuel meets the annual reduction target
- `is_compliant: NO` → vessel must generate credits (renewables, electrification)
  or pay a penalty for the excess intensity

### 2.3 `cii` — CII rating

**Purpose**: Compute the Carbon Intensity Indicator rating (A–E) and determine
whether a Corrective Improvement Plan (CIP) is required.

```bash
euets-calc cii \
  --imo 9123456 \
  --vessel-type Container \
  --co2 5000 \
  --cargo-capacity 10000 \
  --distance 50000 \
  --size medium
```

**Output fields**:

```
annual_cii          gCO2/tonne-nm
reference_line      IMO reference value for type+size
rating              A, B, C, D, or E
requires_cip        True if rating is D or E
```

**CIP measures** (Python API only): `calculate_cip_measures()` returns a
prioritised list of operational measures with typical impact percentages.

### 2.4 `allocate` — Charterparty cost allocation

**Purpose**: Split EU ETS costs between shipowner and charterer based on the
applicable BIMCO clause.

```bash
euets-calc allocate \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type VLSFO \
  --quantity 1000 \
  --cp-type TIME \
  --clause-type BIMCO_SHORTNM \
  --charter-start 2025-01-01 \
  --charter-end 2025-12-31 \
  --off-hire-days 5
```

**Clause types**:

| `--clause-type` | How it works |
|-----------------|--------------|
| `BIMCO_SHORTNM` | Time-based: splits by (total_days − off_hire) / total_days |
| `BIMCO_SHIPMAN` | DB-value based: charterer pays `db_value` fraction |
| `CUSTOM` | Specify `--cp-type BAREBOAT` or use Python API with custom dict |
| `NONE` | 100% to vessel operator (owner) |

**Charterparty types** (`--cp-type`):

| Value | Effect |
|-------|--------|
| `TIME` | Standard time charter allocation |
| `VOYAGE` | Voyage charter — same as NONE (owner retains all emissions) |
| `BAREBOAT` | Bareboat charterer is deemed operator; bears 100% |

### 2.5 `calculate` — Quick single-fuel check

```bash
euets-calc calculate \
  --fuel-type VLSFO \
  --quantity 1000 \
  --year 2026 \
  --price-per-tonne 80
```

### 2.6 `compare` — Fuel type comparison

Compare emissions and cost between two fuel types for the same quantity:

```bash
euets-calc compare \
  --fuel-type-a VLSFO \
  --fuel-type-b METHANOL \
  --quantity 1000 \
  --year 2025 \
  --price 80
```

### 2.7 `sensitivity` — EUA price sensitivity analysis

Generate a cost table across a range of EUA prices and compliance years:

```bash
euets-calc sensitivity \
  --fuel-type VLSFO \
  --quantity 1000 \
  --price-min 50 \
  --price-max 120 \
  --price-steps 7 \
  --years 2025,2026,2027
```

**Output (text)**:
```
=== EU ETS Sensitivity Analysis ===
Fuel Type:       VLSFO
Quantity:        1000 t
Price Range:     EUR 50 - 120/tCO2 (7 steps)
Years:           2025, 2026, 2027
----------------------------------------------------------------------
Year     | EUA Price    | Emissions tCO2     | Cost EUR
----------------------------------------------------------------------
2025     | EUR 50.00    | 2179.8000          | EUR 108990.00
2025     | EUR 61.67    | 2179.8000          | EUR 134468.07
...
```

Use `--output json` to feed into Excel or a dashboard.

### 2.8 `report` — Emissions report

Generates a timestamped emissions report for record-keeping:

```bash
euets-calc report \
  --fuel-type VLSFO \
  --quantity 1000 \
  --year 2025 \
  --price 80
```

### 2.9 `allocation` — Allowance allocation

Calculate allowance allocation by method (linear, free, market):

```bash
euets-calc allocation \
  --total-allowances 10000 \
  --method linear \
  --year 2025
```

---

## 3. Python API

All examples below assume `pip install -e .` has been run.

### 3.1 Single voyage ETS calculation

```python
from decimal import Decimal
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord

engine = ETSEngine()

fuel_record = FuelRecord(
    vessel_imo="9456789",
    voyage_id="ROT-HAM-2025-014",
    fuel_type="VLSFO",
    quantity_mt=Decimal("800"),
    voyage_type="INTRA",
)

results = engine.compute(
    [fuel_record],
    phase_in_year=2025,
    eua_price_eur_per_tCO2=Decimal("85"),
    coverage_factor=engine.get_coverage_factor("INTRA"),
)

r = results[0]
print(f"Emissions: {r.emissions_tCO2} tCO2")  # 1741.6800
print(f"Cost: EUR {r.computed_cost_eur}")      # 148042.80
```

### 3.2 Multi-fuel voyage (aggregate)

For a voyage that burns multiple fuel types (e.g., main engine VLSFO +
auxiliary LSMGO):

```python
fuel_records = [
    FuelRecord(vessel_imo="9123456", voyage_id="V001",
               fuel_type="VLSFO", quantity_mt=Decimal("800")),
    FuelRecord(vessel_imo="9123456", voyage_id="V001",
               fuel_type="LSMGO", quantity_mt=Decimal("200")),
]

result = engine.compute_voyage_aggregate(
    fuel_records, 2025, Decimal("80"), Decimal("1.0")
)
print(f"Total emissions: {result.emissions_tCO2} tCO2")
print(f"Blended EF: {result.emission_factor} tCO2/t")
```

The aggregate uses a **quantity-weighted average emission factor** when
multiple fuel types are present (not the first record's EF).

### 3.3 FuelEU compliance check

```python
from euets_calculator.engines.fuelleu_engine import FuelEUEngine

fuel_engine = FuelEUEngine()

result = fuel_engine.compute(
    [FuelRecord(vessel_imo="9123456", voyage_id="V001",
                fuel_type="METHANOL", quantity_mt=Decimal("1000"))],
    compliance_year=2030,
)

print(f"GHG Intensity: {result.ghg_intensity_kgco2eq_mj} kgCO2eq/MJ")
print(f"Limit:         {result.compliance_limit} kgCO2eq/MJ")
print(f"Compliant:     {result.is_compliant}")
```

### 3.4 CII rating + CIP measures

```python
from euets_calculator.engines.cii_engine import CIIEngine

cii_engine = CIIEngine()

cii_result = cii_engine.compute(
    vessel_imo="9123456",
    vessel_type="Container",
    total_co2_tonnes=Decimal("5000"),
    cargo_capacity=Decimal("10000"),  # TEU for containers, dwt otherwise
    annual_distance_nm=Decimal("50000"),
    vessel_size="medium",
)

print(f"Rating: {cii_result.rating} ({cii_result.rating_description})")
print(f"Requires CIP: {cii_result.requires_cip}")

if cii_result.requires_cip:
    measures = cii_engine.calculate_cip_measures(
        current_cii=cii_result.annual_cii,
        reference_line=cii_result.reference_line,
        target_rating="C",
    )
    for m in measures:
        print(f"  {'✓' if m['meets_target'] else '✗'} "
              f"{m['measure']} ({m['typical_impact']})")
```

### 3.5 Charterparty allocation

```python
from euets_calculator.engines.allocation_engine import CharterpartyAllocationEngine
from datetime import date

alloc_engine = CharterpartyAllocationEngine()

# First get the ETS result (as in 3.1 or 3.2)
ets_result = engine.compute_voyage_aggregate(
    [fuel_record], 2025, Decimal("80"), Decimal("1.0")
)

# BIMCO SHORTNM: time-based with off-hire deduction
allocation = alloc_engine.allocate_ets(
    ets_result,
    cp_type="TIME",
    clause_type="BIMCO_SHORTNM",
    charter_start_date=date(2025, 1, 1),
    charter_end_date=date(2025, 12, 31),
    off_hire_days=5,
)

print(f"Charterer: {allocation.charterer_share_tCO2} tCO2 "
      f"(EUR {allocation.charterer_cost_eur})")
print(f"Owner:     {allocation.owner_share_tCO2} tCO2 "
      f"(EUR {allocation.owner_cost_eur})")
```

### 3.6 Custom allocation (non-BIMCO)

```python
allocation = alloc_engine.allocate_ets(
    ets_result,
    cp_type="TIME",
    clause_type="CUSTOM",
    charter_start_date=date(2025, 1, 1),
    charter_end_date=date(2025, 12, 31),
    custom_clause={"charterer_pct": "0.60"},  # owner gets remainder (40%)
)
```

### 3.7 Sensitivity analysis (programmatic)

```python
from decimal import Decimal

prices = [Decimal(str(p)) for p in range(50, 121, 10)]
years = [2025, 2026, 2027]

for year in years:
    for price in prices:
        results = engine.compute(
            [FuelRecord(vessel_imo="9123456", voyage_id="SENS",
                        fuel_type="VLSFO", quantity_mt=Decimal("1000"))],
            year, price, Decimal("1.0"),
        )
        r = results[0]
        print(f"{year} | EUR {price}/tCO2 | "
              f"{r.emissions_tCO2} tCO2 | EUR {r.computed_cost_eur}")
```

---

## 4. Common Workflows

### Workflow A: Annual compliance assessment (single vessel)

1. Collect annual fuel consumption records (one `FuelRecord` per fuel type/voyage)
2. Run ETS calculation for the current year
3. Run FuelEU check against the applicable reduction target
4. Run CII rating from the MRV data
5. If CII is D/E, generate CIP measures
6. Archive results (JSON with input hashes)

```bash
# Step 2: ETS
euets-calc ets --imo 9123456 --voyage-id V001 --fuel-type VLSFO \
  --quantity 8000 --phase-in-year 2025 --eua-price 80 --output json > ets_2025.json

# Step 3: FuelEU
euets-calc fuel_eu --imo 9123456 --voyage-id V001 --fuel-type VLSFO \
  --quantity 8000 --compliance-year 2025 --output json > fueleu_2025.json

# Step 4: CII
euets-calc cii --imo 9123456 --vessel-type Bulk --co2 25000 \
  --cargo-capacity 50000 --distance 80000 --size medium --output json > cii_2025.json
```

### Workflow B: Voyage planning (compare fuel options)

```bash
# Compare VLSFO vs. Methanol for a planned 1000t consumption
euets-calc compare --fuel-type-a VLSFO --fuel-type-b METHANOL \
  --quantity 1000 --year 2026 --price 85

# Sensitivity across EUA price scenarios
euets-calc sensitivity --fuel-type METHANOL --quantity 1000 \
  --price-min 50 --price-max 150 --price-steps 11 --years 2025,2026,2027
```

### Workflow C: Charterparty negotiations

```bash
# Compare allocation under different clauses
python examples/allocation_comparison.py
```

This generates a table showing how each BIMCO clause (SHORTNM with varying
off-hire days, SHIPMAN with varying DB values, custom splits) affects the
owner/charterer cost split.

### Workflow D: Fleet-wide analysis

```bash
python examples/fleet_calculation.py
```

Processes multiple vessels and fuel types in batch, reporting total fleet
emissions and cost.

---

## 5. Output Interpretation

### JSON output structure (ETS)

```json
{
  "fuel_consumed_mt": "1000",
  "emission_factor": "3.114",
  "phase_in_factor": "0.70",
  "coverage_factor": "1.0",
  "emissions_tCO2": "2179.8000",
  "eua_price_eur_per_tCO2": "80",
  "computed_cost_eur": "174384.00",
  "input_hash": "a3f9c2b1...",
  "computed_at": "2025-01-15T10:30:00+00:00",
  "year": 2025,
  "vessel_imo": "9123456",
  "voyage_id": "V001",
  "fuel_type": "VLSFO"
}
```

All numeric values are **strings** in JSON (to preserve Decimal precision).
Parse with `Decimal(value)` in Python, not `float()`.

### Audit hash

The `input_hash` is a SHA-256 over: vessel IMO, voyage ID, fuel type, quantity,
coverage factor, and phase-in year. It is **not** affected by the EUA price or
timestamp, so you can verify that the physical inputs haven't changed while
re-running with different price scenarios.

To verify reproducibility:
```python
import hashlib, json
data = {
    "vessel_imo": "9123456",
    "voyage_id": "V001",
    "fuel_type": "VLSFO",
    "quantity_mt": "1000",
    "coverage_factor": "1.0",
    "phase_in_year": 2025,
}
h = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
assert h == result.input_hash
```

---

## 6. Error Handling & Validation

| Condition | Behaviour |
|-----------|-----------|
| `phase_in_year < 2024` | Raises `ValueError`: "EU ETS maritime coverage starts in 2024" |
| Negative fuel quantity | Raises `ValueError` |
| Empty fuel_records list | Raises `ValueError` |
| Zero total energy (FuelEU) | Raises `ValueError` |
| Zero distance or cargo capacity (CII) | Raises `ValueError` |
| Invalid vessel type / size band | Falls back to default reference line (no error) |
| Unknown fuel type | Uses default EF 3.114 (ETS) / 92.0 (FuelEU) — **verify inputs** |
| `db_value` outside [0, 1] | Raises `ValueError` |

All CLI commands catch `ValueError` and print a clean error message with
exit code 1 (no traceback).

---

## 7. Operational Caveats & Known Limitations

### Regulatory values are correct as of the audit date

All emission factors, phase-in schedules, and reduction targets have been
verified against primary regulatory sources (MEPC.281(70), Directive
2003/87/EC Art. 3ga, Regulation (EU) 2023/1805 Annex I). See `CHANGELOG.md`
for the full audit trail.

### What this tool does NOT do

| Not covered | Why / where to handle it |
|-------------|--------------------------|
| Live EUA market prices | Supply via `--eua-price`; integrate a market data feed upstream |
| ISCC biofuel certification | Zero-rated in ETS; verify certificates separately |
| Vessel-specific FuelEU baseline | Uses fleet-average 91.16 kgCO2eq/MJ; the regulation requires vessel-specific 2020 baselines — supply via `total_energy_mj` override or extend |
| Fleet-wide pooling (Reg 2023/1805 Art. 9) | Pooling across a fleet owner's vessels is outside single-voyage scope |
| CII reference line updates | Reference lines are planning defaults; verify against latest MEPC resolution before formal compliance submissions |
| MRV data validation | This tool computes from inputs; it does not validate fuel delivery notes or verify consumption against ship records |
| Database / persistence | All results are in-memory; export to your own store via JSON |

### MIXED voyage coverage

The default 75% coverage for MIXED voyages is a planning assumption. For
accurate compliance, calculate the proportion of time the vessel was within
EU/EEA waters and supply via `eu_ets_coverage` parameter:

```python
engine.compute([fr], 2025, Decimal("80"), eu_ets_coverage=Decimal("0.62"))
```

### CII reference lines

The reference lines in `cii_engine.py` are **planning defaults** based on
MEPC.354(78) G4 Rating Guidelines. For formal IMO compliance submissions,
verify against the latest MEPC resolution and use vessel-specific reference
values from the approved methodology.

---

## 8. Testing

```bash
cd eu-ets-calculator
python -m pytest tests/ -v
```

**165 tests** cover:
- Golden cases pinned to official regulatory values (EU ETS phase-in, emission factors)
- Coverage factor edge cases
- FuelEU reduction bands (Article 4(2) flat five-year steps; no interpolation)
- CII rating boundaries
- Charterparty allocation splits (all clause types)
- Input hash reproducibility
- Error conditions (pre-2024 years, negative quantities, empty lists)

### Running a subset

```bash
# Only ETS engine tests
python -m pytest tests/test_ets_engine.py -v

# Only accuracy golden cases
python -m pytest tests/test_accuracy.py -v

# Fast smoke test (no coverage)
python -m pytest tests/ --tb=short -q
```

---

## 9. Extending the Package

### Adding a new fuel type

Edit three module-level dicts:

```python
# ets_engine.py
EMISSION_FACTORS["NEW_FUEL"] = Decimal("X.XXX")

# fuelleu_engine.py
GHG_INTENSITY_FACTORS["NEW_FUEL"] = Decimal("XX.X")
NCV["NEW_FUEL"] = Decimal("XX.X")
```

### Adding a new compliance year (ETS)

```python
# ets_engine.py
PHASE_IN[2031] = Decimal("1.00")
```

### Adding a new FuelEU milestone

```python
# fuelleu_engine.py
FUEL_EU_LIMITS[2055] = Decimal("-0.90")
```

### Custom allocation clause (Python only)

The CLI supports `BIMCO_SHORTNM`, `BIMCO_SHIPMAN`, and `NONE`. For custom
splits, use the Python API:

```python
allocation = alloc_engine.allocate_ets(
    ets_result, "TIME", "CUSTOM", start, end,
    custom_clause={"charterer_pct": "0.65", "owner_pct": "0.35"},
)
```

---

## 10. Integration Patterns

### Standalone CLI in a shell script

```bash
#!/usr/bin/env bash
# nightly_compliance.sh — run every night after fuel logs are updated
set -euo pipefail

VOLUME=800
YEAR=$(date +%Y)
PRICE=80

mkdir -p /data/compliance/$YEAR

euets-calc ets --imo 9123456 --voyage-id V$(date +%d) \
  --fuel-type VLSFO --quantity $VOLUME \
  --phase-in-year $YEAR --eua-price $PRICE \
  --output json > /data/compliance/$YEAR/ets.json

euets-calc fuel_eu --imo 9123456 --voyage-id V$(date +%d) \
  --fuel-type VLSFO --quantity $VOLUME \
  --compliance-year $YEAR \
  --output json > /data/compliance/$YEAR/fuelleu.json
```

### Python package in a compliance platform

```python
from euets_calculator import ETSEngine, FuelEUEngine, CIIEngine
from euets_calculator.models.fuel import FuelRecord
from decimal import Decimal

class ComplianceService:
    def __init__(self):
        self.ets = ETSEngine()
        self.fuelleu = FuelEUEngine()
        self.cii = CIIEngine()

    def assess_voyage(self, fuel_records, year, eua_price):
        """Run full compliance assessment for a voyage."""
        ets_results = self.ets.compute(
            fuel_records, year, Decimal(str(eua_price)), Decimal("1.0")
        )
        fuel_result = self.fuelleu.compute(fuel_records, year)
        return {
            "ets": [r.to_dict() for r in ets_results],
            "fuelleu": fuel_result.to_dict(),
        }
```

### Docker / CI usage

The package has two runtime dependencies: `click` and `pydantic`.
It runs identically in any Python 3.10+ environment:

```dockerfile
FROM python:3.12-slim
COPY eu-ets-calculator/ /app/eu-ets-calculator
WORKDIR /app/eu-ets-calculator
RUN pip install -e .
ENTRYPOINT ["euets-calc"]
```

---

## 11. File Locations (Quick Reference)

| What | Where |
|------|-------|
| Emission factors | `src/euets_calculator/engines/ets_engine.py` → `EMISSION_FACTORS` |
| Phase-in schedule | Same file → `PHASE_IN` |
| Coverage factors | Same file → `COVERAGE_INTRA`, `COVERAGE_EXTRA` |
| FuelEU limits | `src/euets_calculator/engines/fuelleu_engine.py` → `FUEL_EU_LIMITS` |
| GHG intensity factors | Same file → `GHG_INTENSITY_FACTORS` |
| NCV values | Same file → `NCV` |
| CII reference lines | `src/euets_calculator/engines/cii_engine.py` → `CII_REFERENCE_LINES` |
| CLI commands | `src/euets_calculator/cli.py` |
| Data models | `src/euets_calculator/models/fuel.py`, `models/voyage.py` |
| Result schemas | `src/euets_calculator/schemas/ets.py`, `schemas/allocation.py` |
| Tests | `tests/` (165 tests) |
| Examples | `examples/` (3 runnable scripts) |
