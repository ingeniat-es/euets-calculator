# EU ETS Maritime Compliance Calculator — Technical Documentation

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Regulatory Framework](#regulatory-framework)
4. [Engines](#engines)
5. [Data Models](#data-models)
6. [CLI Reference](#cli-reference)
7. [Python API](#python-api)
8. [Installation](#installation)
9. [Examples](#examples)
10. [Testing](#testing)
11. [Extending](#extending)
12. [Known Limitations](#known-limitations)

---

## Overview

The EU ETS Maritime Compliance Calculator is a standalone Python package that computes carbon compliance obligations for maritime vessels under three major regulatory frameworks:

- **EU ETS** (Emissions Trading System) — Directive 2003/87/EC as amended
- **FuelEU Maritime** — Regulation (EU) 2023/1805
- **CII** (Carbon Intensity Indicator) — IMO MARPOL Annex VI Chapter 4

The calculator provides:
- Precise emission calculations using `decimal.Decimal` (no float)
- Charterparty cost allocation per BIMCO clauses
- Audit trail via SHA-256 input hashes
- Command-line interface for quick calculations
- Python API for integration into larger systems

---

## Architecture

```
euets-calculator/
├── pyproject.toml                          # Package config
├── README.md                               # Quick start
├── src/euets_calculator/
│   ├── __init__.py                         # Public exports
│   ├── cli.py                              # Click CLI (9 commands)
│   ├── engines/
│   │   ├── ets_engine.py                   # EU ETS calculation engine
│   │   ├── fuelleu_engine.py               # FuelEU GHG intensity engine
│   │   ├── cii_engine.py                   # CII rating engine
│   │   └── allocation_engine.py            # Charterparty allocation engine
│   ├── models/
│   │   ├── fuel.py                         # FuelRecord dataclass
│   │   └── voyage.py                       # Voyage dataclass
│   └── schemas/
│       ├── ets.py                          # ETSInput, ETSResult
│       └── allocation.py                   # AllocationResult
└── tests/
    └── test_ets_engine.py                  # 11 unit tests
```

### Design Principles

1. **Decimal Precision**: All financial and emission quantities use `decimal.Decimal` — never `float`
2. **Immutable Results**: Result dataclasses are append-only with audit hashes
3. **Separation of Concerns**: Each engine handles one regulatory domain
4. **Configuration as Data**: Emission factors, phase-in schedules, and limits are module-level constants
5. **Auditability**: Every computation produces a SHA-256 input hash for reproducibility

---

## Regulatory Framework

### EU ETS (Directive 2003/87/EC)

**Coverage**: All maritime transport emissions within the EU/EEA (100% from 2026, phase-in 40% in 2024, 70% in 2025)

**Formula**:
```
Emissions (tCO2) = Fuel Quantity (t) × Emission Factor (tCO2/t) × Coverage Factor × Phase-in Factor
```

**Phase-in Schedule**:
| Year | Phase-in Factor |
|------|-----------------|
| 2024 | 40% |
| 2025 | 70% |
| 2026+ | 100% |

**Coverage Factors**:
| Voyage Type | Coverage |
|-------------|----------|
| INTRA-EU | 100% |
| EXTRA-EU | 50% |
| MIXED | 75% (default, calculate from port times) |

### FuelEU Maritime (Regulation (EU) 2023/1805)

**Coverage**: All commercial vessels ≥5,000 GT operating in EU ports

**Formula**:
```
GHG Intensity = Total GHG Emissions (kgCO2eq) / Total Energy Supplied (MJ)
Compliance Limit = Baseline × (1 + Phase-in Reduction)
```

**Phase-in Targets** (Reg. (EU) 2023/1805 Annex I, vs. the 2020 baseline of 91.16 gCO2eq/MJ):
| Year | Reduction vs 2020 |
|------|-------------------|
| 2025 | -2% |
| 2030 | -6% |
| 2035 | -14.5% |
| 2040 | -31% |
| 2045 | -62% |
| 2050 | -80% |

### CII (IMO MARPOL Annex VI)

**Coverage**: Ships subject to MARPOL Annex VI Regulation 28.

**Attained CII**:
```
CII = Total CO2 (g) / (Capacity × Annual Distance in nautical miles)
```

The compliance path uses the IMO ship-type-specific 2019 reference line from **MEPC.353(78) (G2)**:
```
CII_ref = a × Capacity^(-c)
Required CII = CII_ref × (1 - Z/100)
```

The rating boundaries are then calculated from the ship-type-specific **MEPC.354(78) (G4)** dd vectors. There are no regulatory `small/medium/large/very_large` reference-line buckets.

**Capacity units**: Container, Bulk, Tanker and General_Cargo use **DWT**; RoRo uses **GT**.

**Reduction factors**: 2023 5%, 2024 7%, 2025 9%, 2026 11%, 2027 13.625%, 2028 16.250%, 2029 18.875%, 2030 21.500% (MEPC.400(83)).

**CIP note**: an E rating can trigger corrective action from the current result; a D rating requires the applicable consecutive-year history and cannot be determined from one year alone.

---

## Engines

### ETSEngine

**File**: `src/euets_calculator/engines/ets_engine.py`

**Methods**:

```python
def compute(fuel_records, phase_in_year, eua_price, coverage_factor=None) -> list[ETSResult]
def compute_voyage_aggregate(fuel_records, phase_in_year, eua_price, coverage_factor=None) -> ETSResult
def get_coverage_factor(voyage_type, eu_ets_coverage=None) -> Decimal
```

**Emission Factors** (tCO2/tFuel):
| Fuel | Factor |
|------|--------|
| VLSFO | 3.114 |
| LSFO | 3.114 |
| HFO | 3.114 |
| MGO/LSMGO | 3.206 |
| LNG | 2.750 |
| LPG | 3.000 |
| METHANOL | 1.375 |
| BIO_FUEL | 0.000 (zero-rated) |
| AMMONIA | 0.000 |
| HYDROGEN | 0.000 |

### FuelEUEngine

**File**: `src/euets_calculator/engines/fuelleu_engine.py`

**Methods**:
```python
def compute(fuel_records, compliance_year, total_energy_mj=None) -> FuelEUResult
def get_compliance_limit(compliance_year) -> Decimal
```

**GHG Intensity Factors** (gCO2eq/MJ — see audit note in fuelleu_engine.py: the
engine's `ghg_intensity_kgco2eq_mj` field name says "kg" but the value is
actually in grams; not yet renamed to avoid a breaking API change):
| Fuel | Factor |
|------|--------|
| VLSFO/LSFO | 92.0 |
| HFO | 94.0 |
| MGO/LSMGO | 95.0 |
| LNG | 64.0 |
| LPG | 74.0 |
| METHANOL | 35.0 |
| BIO_FUEL | 5.0 |
| HYDROGEN | 0.0 |

### CIIEngine

**File**: `src/euets_calculator/engines/cii_engine.py`

**Methods**:
```python
def compute(vessel_imo, vessel_type, total_co2_tonnes, cargo_capacity, annual_distance_nm, vessel_size) -> CIIResult
def calculate_cip_measures(current_cii, reference_line, target_rating) -> list[dict]
```

**Reference Lines** (gCO2/tonne-nm):

| Vessel Type | Small | Medium | Large | Very Large |
|-------------|-------|--------|-------|------------|
| Container | 135.0 | 120.0 | 105.0 | 90.0 |
| Bulk | 110.0 | 95.0 | 80.0 | 70.0 |
| Tanker | 100.0 | 85.0 | 70.0 | 60.0 |
| RoRo | 150.0 | 130.0 | 110.0 | 95.0 |
| General Cargo | 120.0 | 105.0 | 90.0 | 80.0 |

### CharterpartyAllocationEngine

**File**: `src/euets_calculator/engines/allocation_engine.py`

**Methods**:
```python
def allocate_ets(ets_result, cp_type, clause_type, charter_start, charter_end, 
                 off_hire_days=0, db_value=None, custom_clause=None, eua_price=None) -> AllocationResult
```

**Clause Types**:
| Type | Description |
|------|-------------|
| BIMCO_SHORTNM | Time-based allocation with off-hire deduction |
| BIMCO_SHIPMAN | DB-value based (0.0=owner, 1.0=charterer) |
| CUSTOM | JSON-defined custom split |
| NONE | 100% to vessel operator |

---

## Data Models

### FuelRecord

```python
@dataclass
class FuelRecord:
    vessel_imo: str           # IMO number (e.g., "9123456")
    voyage_id: str            # Voyage identifier
    fuel_type: str            # VLSFO, LSMGO, LNG, METHANOL, BIO_FUEL, etc.
    quantity_mt: Decimal      # Tonnes of fuel
    voyage_type: str = "INTRA" # INTRA | EXTRA | MIXED
    fuel_date: str = None     # ISO-8601 date
    port_of_loading: str = None
    port_of_discharge: str = None
    notes: str = None
```

### Voyage

```python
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
    cargo_dwt: Decimal = None
    cargo_teu: Decimal = None
    eu_ets_coverage: Decimal = None
    fuelEU_compliance_year: int = None
```

### ETSResult

```python
@dataclass
class ETSResult:
    fuel_consumed_mt: Decimal
    emission_factor: Decimal
    phase_in_factor: Decimal
    coverage_factor: Decimal
    emissions_tCO2: Decimal
    eua_price_eur_per_tCO2: Decimal
    computed_cost_eur: Decimal
    input_hash: str           # SHA-256 audit hash
    computed_at: datetime
    year: int
    vessel_imo: str = None
    voyage_id: str = None
    fuel_type: str = None
```

### AllocationResult

```python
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
```

---

## CLI Reference

### Install & Run

```bash
cd eu-ets-calculator
pip install -e .

# Or directly:
PYTHONPATH=src python3 -m euets_calculator.cli <command> [options]
```

### Commands

#### `ets` — EU ETS Calculation

```bash
euets-calc ets \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type VLSFO \
  --quantity 1000 \
  --voyage-type INTRA \
  --phase-in-year 2025 \
  --eua-price 80 \
  --output json
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--imo` | Yes | — | Vessel IMO number |
| `--voyage-id` | Yes | — | Voyage identifier |
| `--fuel-type` | Yes | — | Fuel type (VLSFO, LSMGO, LNG, METHANOL, BIO_FUEL) |
| `--quantity` | Yes | — | Fuel quantity in tonnes |
| `--voyage-type` | No | INTRA | INTRA, EXTRA, or MIXED |
| `--phase-in-year` | No | 2025 | Compliance year (2024-2030) |
| `--eua-price` | No | 80.0 | EUA price in EUR/tCO2 |
| `--output` | No | text | Output format: text or json |

#### `fuel-eu` — FuelEU Compliance

```bash
euets-calc fuel-eu \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type VLSFO \
  --quantity 1000 \
  --compliance-year 2030 \
  --output json
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--imo` | Yes | — | Vessel IMO number |
| `--voyage-id` | Yes | — | Voyage identifier |
| `--fuel-type` | Yes | — | Fuel type |
| `--quantity` | Yes | — | Fuel quantity in tonnes |
| `--compliance-year` | No | 2025 | Compliance year |
| `--output` | No | text | Output format: text or json |

#### `cii` — CII Rating

```bash
euets-calc cii \
  --imo 9123456 \
  --vessel-type Container \
  --co2 5000 \
  --cargo-capacity 10000 \
  --distance 50000 \
  --size medium \
  --output json
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--imo` | Yes | — | Vessel IMO number |
| `--vessel-type` | Yes | — | Container, Bulk, Tanker, RoRo, General_Cargo |
| `--co2` | Yes | — | Annual CO2 emissions (tonnes) |
| `--cargo-capacity` | Yes | — | CII capacity (DWT for Container/Bulk/Tanker/General_Cargo; GT for RoRo) |
| `--distance` | Yes | — | Annual distance (nautical miles) |
| `--size` | No | medium | Deprecated compatibility option; ignored by IMO G2 |
| `--year` | No | 2026 | CII reporting year (2023-2030) |
| `--output` | No | text | Output format: text or json |

#### `allocate` — Charterparty Allocation

```bash
euets-calc allocate \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type VLSFO \
  --quantity 1000 \
  --charter-start 2025-01-01 \
  --charter-end 2025-12-31 \
  --off-hire-days 5 \
  --clause-type BIMCO_SHORTNM \
  --output json
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--imo` | Yes | — | Vessel IMO number |
| `--voyage-id` | Yes | — | Voyage identifier |
| `--fuel-type` | Yes | — | Fuel type |
| `--quantity` | Yes | — | Fuel quantity in tonnes |
| `--cp-type` | No | TIME | TIME, VOYAGE, or BAREBOAT |
| `--clause-type` | No | BIMCO_SHORTNM | BIMCO_SHORTNM, BIMCO_SHIPMAN, CUSTOM, NONE |
| `--charter-start` | Yes | — | Charter start date (YYYY-MM-DD) |
| `--charter-end` | Yes | — | Charter end date (YYYY-MM-DD) |
| `--off-hire-days` | No | 0 | Off-hire days (SHORTNM) |
| `--db-value` | No | 1.0 | DB value 0.0-1.0 (SHIPMAN) |
| `--eua-price` | No | 80.0 | EUA price in EUR/tCO2 |
| `--output` | No | text | Output format: text or json |

---

## Python API

### Quick Start

```python
import sys
sys.path.insert(0, 'src')

from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord
from decimal import Decimal

engine = ETSEngine()

# Single fuel record
fuel_record = FuelRecord(
    vessel_imo="9123456",
    voyage_id="V001",
    fuel_type="VLSFO",
    quantity_mt=Decimal("1000"),
)

results = engine.compute(
    [fuel_record],
    phase_in_year=2025,
    eua_price_eur_per_tCO2=Decimal("80"),
    coverage_factor=engine.get_coverage_factor("INTRA"),
)

for r in results:
    print(f"Emissions: {r.emissions_tCO2} tCO2")
    print(f"Cost: EUR {r.computed_cost_eur}")
```

### Batch Calculation

```python
fuel_records = [
    FuelRecord(vessel_imo="9123456", voyage_id="V001", fuel_type="VLSFO", quantity_mt=Decimal("800")),
    FuelRecord(vessel_imo="9123456", voyage_id="V001", fuel_type="LSMGO", quantity_mt=Decimal("200")),
]

result = engine.compute_voyage_aggregate(fuel_records, 2025, Decimal("80"), Decimal("1.0"))
print(f"Total Emissions: {result.emissions_tCO2} tCO2")
print(f"Total Cost: EUR {result.computed_cost_eur}")
```

### FuelEU Compliance

```python
from euets_calculator.engines.fuelleu_engine import FuelEUEngine

engine = FuelEUEngine()
result = engine.compute([fuel_record], 2030)
print(f"GHG Intensity: {result.ghg_intensity_kgco2eq_mj} kgCO2eq/MJ")
print(f"Compliant: {result.is_compliant}")
print(f"FuelEU Credit: {result.fuelEU_credit}")
```

### CII Rating

```python
from euets_calculator.engines.cii_engine import CIIEngine

engine = CIIEngine()
result = engine.compute(
    vessel_imo="9123456",
    vessel_type="Container",
    total_co2_tonnes=Decimal("5000"),
    cargo_capacity=Decimal("10000"),
    annual_distance_nm=Decimal("50000"),
    vessel_size="medium",
)
print(f"Rating: {result.rating} ({result.rating_description})")
print(f"Requires CIP: {result.requires_cip}")
```

### Charterparty Allocation

```python
from euets_calculator.engines.allocation_engine import CharterpartyAllocationEngine
from datetime import date

ets_engine = ETSEngine()
alloc_engine = CharterpartyAllocationEngine()

# Get aggregate ETS result
ets_result = ets_engine.compute_voyage_aggregate([fuel_record], 2025, Decimal("80"))

# Allocate to charterparty
allocation = alloc_engine.allocate_ets(
    ets_result,
    cp_type="TIME",
    clause_type="BIMCO_SHORTNM",
    charter_start_date=date(2025, 1, 1),
    charter_end_date=date(2025, 12, 31),
    off_hire_days=5,
)
print(f"Charterer Share: {allocation.charterer_share_tCO2} tCO2 (EUR {allocation.charterer_cost_eur})")
print(f"Owner Share: {allocation.owner_share_tCO2} tCO2 (EUR {allocation.owner_cost_eur})")
```

---

## Installation

### From Source

```bash
cd eu-ets-calculator
pip install -e .
```

### CLI Entry Point

After installation, use:
```bash
euets-calc <command> [options]
```

### Dependencies

**Required**:
- Python >= 3.10
- pydantic >= 2.0 (for configuration, optional)

**Optional**:
- click >= 8.1 (for CLI)
- pytest >= 7.0 (for testing)

---

## Examples

### Example 1: Single Voyage EU ETS Calculation

A container vessel burns 800t VLSFO on an INTRA-EU voyage in 2025. EUA price is EUR 85/tCO2.

```bash
euets-calc ets \
  --imo 9456789 \
  --voyage-id CN-ROT-2025-01 \
  --fuel-type VLSFO \
  --quantity 800 \
  --voyage-type INTRA \
  --phase-in-year 2025 \
  --eua-price 85
```

**Result**:
```
Emissions: 1971.7200 tCO2
Cost: EUR 167596.20
```

### Example 2: Mixed Voyage EXTRA-EU

A bulk carrier burns 500t VLSFO on an EXTRA-EU voyage (e.g., Rotterdam to Shanghai).

```bash
euets-calc ets \
  --imo 9345678 \
  --voyage-id ROT-SHA-2025-02 \
  --fuel-type VLSFO \
  --quantity 500 \
  --voyage-type EXTRA \
  --phase-in-year 2025 \
  --eua-price 75
```

**Result**:
```
Emissions: 547.4250 tCO2  (50% coverage)
Cost: EUR 41056.88
```

### Example 3: FuelEU Compliance Check

A vessel burns 1000t VLSFO. Is it compliant with 2030 FuelEU limits?

```bash
euets-calc fuel-eu \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type VLSFO \
  --quantity 1000 \
  --compliance-year 2030
```

**Result**:
```
GHG Intensity: 92.000 gCO2eq/MJ (field name says kg, actual unit is g — see audit note)
Compliance Limit: 85.69 gCO2eq/MJ
Intensity Gap: 6.310 gCO2eq/MJ
Compliant: NO
FuelEU Credit: -255555.000
```

### Example 4: CII Rating with CIP Measures

A container vessel has a CII of 130 gCO2/tonne-nm. What measures are needed to reach rating C?

```python
from euets_calculator.engines.cii_engine import CIIEngine

engine = CIIEngine()
measures = engine.calculate_cip_measures(
    current_cii=Decimal("130.0"),
    reference_line=Decimal("120.0"),
    target_rating="C",
)
for m in measures:
    print(f"{m['measure']} - Impact: {m['typical_impact']} - Meets Target: {m['meets_target']}")
```

**Result**:
```
Speed reduction (slow steaming) - Impact: 5-15% - Meets Target: True
Weather routing optimization - Impact: 3-8% - Meets Target: True
Hull cleaning / antifouling - Impact: 5-10% - Meets Target: True
Air lubrication system - Impact: 5-15% - Meets Target: True
Waste heat recovery - Impact: 3-7% - Meets Target: False
Optimal trim and draft - Impact: 2-5% - Meets Target: False
```

### Example 5: Charterparty Allocation (BIMCO SHORTNM)

Time charter: 365 days, 5 days off-hire. Vessel burns 1000t VLSFO, emissions = 2179.8 tCO2. EUA = EUR 80/tCO2.

```bash
euets-calc allocate \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type VLSFO \
  --quantity 1000 \
  --charter-start 2025-01-01 \
  --charter-end 2025-12-31 \
  --off-hire-days 5 \
  --clause-type BIMCO_SHORTNM
```

**Result**:
```
Charterer Share: 2149.9397 tCO2 (EUR 171995.18)
Owner Share: 29.8603 tCO2 (EUR 2388.82)
Charterer %: 98.63%
```

### Example 6: BIMCO SHIPMAN Allocation

DB value = 0.75 means charterer pays 75% of fuel consumption.

```bash
euets-calc allocate \
  --imo 9123456 \
  --voyage-id V001 \
  --fuel-type VLSFO \
  --quantity 1000 \
  --clause-type BIMCO_SHIPMAN \
  --db-value 0.75
```

**Result**:
```
Charterer Share: 75% of emissions
Owner Share: 25% of emissions
```

---

## Testing

```bash
cd eu-ets-calculator
PYTHONPATH=src python3 -m pytest tests/ -v
```

### Test Coverage

| Test | What It Validates |
|------|-------------------|
| `test_basic_calculation` | VLSFO, INTRA, 2025 phase-in |
| `test_coverage_extra` | EXTRA-EU 50% coverage |
| `test_phase_in_2026` | 100% phase-in from 2026 |
| `test_bio_fuel` | Zero-rated biofuel |
| `test_methanol` | Methanol emission factor |
| `test_aggregate` | Multi-fuel voyage aggregation |
| `test_coverage_factor_intra` | INTRA = 100% |
| `test_coverage_factor_extra` | EXTRA = 50% |
| `test_coverage_factor_mixed` | MIXED = 75% default |
| `test_coverage_factor_override` | Custom coverage override |
| `test_input_hash` | SHA-256 audit hash generated |

---

## Extending

### Adding New Fuel Types

Edit `src/euets_calculator/engines/ets_engine.py`:

```python
EMISSION_FACTORS["NEW_FUEL"] = Decimal("X.XXX")
NCV["NEW_FUEL"] = Decimal("XX.X")
GHG_INTENSITY_FACTORS["NEW_FUEL"] = Decimal("XX.X")
```

### Adding New Compliance Years

Edit `src/euets_calculator/engines/ets_engine.py`:

```python
PHASE_IN[2031] = Decimal("1.00")
```

Edit `src/euets_calculator/engines/fuelleu_engine.py`:

```python
FUEL_EU_LIMITS[2055] = Decimal("-0.90")
```

### Adding Custom Allocation Clauses

```python
custom_clause = {
    "charterer_pct": "0.60",
    "owner_pct": "0.40",
}
allocation = alloc_engine.allocate_ets(
    ets_result,
    "TIME",
    "CUSTOM",
    start,
    end,
    custom_clause=custom_clause,
)
```

---

## Known Limitations

1. **MIXED Coverage**: Default 75% — for accurate MIXED coverage, calculate port times within/outside EU/EEA
2. **EUA Price**: Fixed at computation time — does not pull live market prices
3. **Biofuel Certification**: Zero-rated but does not verify ISCC certification status
4. **CII Reference Lines**: Based on IMO MEPC.354(78) — verify against latest amendments
5. **FuelEU Energy Calculation**: Assumes standard NCV values — actual energy content may vary by batch
6. **No Database**: All data is in-memory — no persistence between sessions
7. **Single Vessel**: Does not handle fleet-wide pooling (that's covered in SOP-007)

---

## Audit Trail

Every computation result includes:
- `input_hash`: SHA-256 of all inputs (immutable, reproducible)
- `computed_at`: ISO-8601 timestamp
- `input_hash` can be used to verify results were not tampered with

```python
# Verify a result
print(f"Hash: {result.input_hash}")
print(f"Computed: {result.computed_at}")
```

---

## License

MIT License

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.6 | 2026-12-09 | EU ETS coverage-factor derivation fix: `compute()` derives the factor from `voyage_type`, case-insensitive input, unknown types raise `ValueError` |
| 1.0.5 | 2026-12-01 | LFO emission-factor correction (3.114 → 3.151, Annex I Part A point 2); README/CITATION version sync |
| 1.0.4 | 2026-12-01 | LFO emission-factor correction (first release of the fix; superseded by 1.0.5, which corrected the packaging metadata) |
| 1.0.3 | 2026-11-29 | FuelEU auditability precision pass; repo/docs cleanup |
| 1.0.2 | 2026-08-16 | FuelEU compliance-model audit fix |
| 1.0.1 | 2026-08-16 | CII compliance audit fix |
| 1.0.0 | 2026-08-11 | Initial release: EU ETS, FuelEU, CII, Charterparty Allocation |
