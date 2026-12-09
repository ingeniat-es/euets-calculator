# EU ETS Calculator — Project Summary

## What this is

`euets-calculator` is a Python package and CLI for maritime carbon compliance calculations.
This repository contains the package: source, tests, examples and documentation.

## Current state (verified 2026-12-09)

| Property | Value |
|---|---|
| Version | 1.0.6 |
| License | MIT — Copyright 2026 Ingeniat Estudios y Proyectos SL |
| Python | >=3.10 |
| Dependencies | click>=8.1, pydantic>=2.0 |
| Console script | `euets-calc` |
| Tests | 165 passing |
| CLI commands | 9 (`allocate`, `allocation`, `calculate`, `cii`, `compare`, `ets`, `fuel-eu`, `report`, `sensitivity`) |
| Engines | 4 (EU ETS, FuelEU Maritime, CII, charterparty allocation) |
| Wheel | builds cleanly |

## Source structure

```
├── pyproject.toml
├── README.md
├── CHANGELOG.md
├── AUDIT_HISTORY.md
├── LICENSE
├── docs/
│   ├── API_REFERENCE.md
│   ├── CHANGELOG.md
│   ├── DEPLOYMENT.md
│   ├── OPERATION.md
│   ├── PROJECT_SUMMARY.md
│   ├── QUICK_START.md
│   └── USER_GUIDE.md
├── examples/
│   ├── allocation_comparison.py
│   ├── combined_analysis.py
│   └── fleet_calculation.py
├── src/euets_calculator/
│   ├── cli.py
│   ├── engines/
│   │   ├── ets_engine.py
│   │   ├── fuelleu_engine.py
│   │   ├── cii_engine.py
│   │   └── allocation_engine.py
│   ├── models/
│   │   ├── fuel.py
│   │   └── voyage.py
│   └── schemas/
│       ├── ets.py
│       └── allocation.py
└── tests/
    ├── test_accuracy.py
    ├── test_comprehensive.py
    ├── test_ets_engine.py
    ├── test_fueleu_audit.py
    └── test_fueleu_precision_audit.py
```

## Key features

1. Decimal precision — decimals, not floats, for financial and emission quantities
2. Audit trail — SHA-256 input hashes on every computation
3. Four regulatory engines — EU ETS, FuelEU Maritime, IMO CII, BIMCO charterparty allocation
4. Multi-fuel — 12+ fuel types with emission factors from the regulations
5. CLI and Python API
6. FuelEU exact unrounded values for regulatory auditability
7. Regulatory corrections from audit passes 1.0.1–1.0.4

## Quick start

```bash
pip install -e .
euets-calc ets --imo 9123456 --voyage-id V001 --fuel-type VLSFO \
  --quantity 1000 --voyage-type INTRA --phase-in-year 2025 --eua-price 80
```

## Validation

- `python3 -m pytest -q` → 165 passed
- `python3 -m pip wheel --no-deps -w dist .` → wheel builds
- `python3 -m euets_calculator.cli --help` → 9 commands
