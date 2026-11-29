# EU ETS Calculator — Quick Start Guide

## 30-Second Overview

This calculator computes carbon compliance for maritime vessels under:
- **EU ETS** — Emissions trading compliance
- **FuelEU Maritime** — GHG intensity limits
- **CII** — Carbon intensity ratings

All calculations use precise decimal math (no floating-point errors) and include audit trails.

---

## Installation

```bash
pip install -e .
```

---

## Quick Commands

### 1. EU ETS Calculation
```bash
euets-calc ets --imo 9123456 --voyage-id V001 --fuel-type VLSFO \
  --quantity 1000 --voyage-type INTRA --phase-in-year 2025 --eua-price 80
```

### 2. FuelEU Compliance
```bash
euets-calc fuel-eu --imo 9123456 --voyage-id V001 --fuel-type VLSFO \
  --quantity 1000 --compliance-year 2030
```

### 3. CII Rating
```bash
euets-calc cii --imo 9123456 --vessel-type Container --co2 5000 \
  --cargo-capacity 10000 --distance 50000 --size medium
```

### 4. Charterparty Allocation
```bash
euets-calc allocate --imo 9123456 --voyage-id V001 --fuel-type VLSFO \
  --quantity 1000 --charter-start 2025-01-01 --charter-end 2025-12-31 \
  --off-hire-days 5 --clause-type BIMCO_SHORTNM
```

---

## Common Fuel Types

| Fuel | Abbreviation | Emission Factor (tCO2/t) |
|------|--------------|-------------------------|
| Very Low Sulfur Fuel Oil | VLSFO | 3.114 |
| Low Sulfur Marine Gas Oil | LSMGO | 3.206 |
| Liquefied Natural Gas | LNG | 2.750 |
| Methanol | METHANOL | 1.375 |
| Biofuel (certified) | BIO_FUEL | 0.000 |

---

## Common Voyage Types

| Type | Coverage | Example |
|------|----------|---------|
| INTRA | 100% | Rotterdam → Piraeus |
| EXTRA | 50% | Rotterdam → Shanghai |
| MIXED | 75% (default) | Rotterdam → Piraeus → Shanghai |

---

## Python API (5-Line Example)

```python
import sys; sys.path.insert(0, 'src')
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord
from decimal import Decimal

engine = ETSEngine()
result = engine.compute([FuelRecord("9123456", "V001", "VLSFO", Decimal("1000"))],
                        2025, Decimal("80"), Decimal("1.0"))
print(f"Emissions: {result[0].emissions_tCO2} tCO2")
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError` | Run `pip install -e .` or add `src` to PYTHONPATH |
| Wrong emissions | Check fuel type spelling and voyage type |
| Phase-in wrong | Verify year is 2024, 2025, or 2026+ |
| Biofuel not zero | Ensure fuel_type is exactly "BIO_FUEL" (uppercase) |

---

## Full Documentation

See `docs/USER_GUIDE.md` for complete API reference, all regulatory formulas, and 6 detailed examples.
