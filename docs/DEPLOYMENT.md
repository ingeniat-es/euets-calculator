# Deployment Guide

## Prerequisites

- Python >= 3.10
- pip >= 23.0

## Installation

### Development Mode (Recommended for Testing)

```bash
pip install -e .
```

The `-e` flag installs in "editable" mode — changes to source code are reflected immediately without reinstalling.

### Production Mode

```bash
pip install .
```

### Without CLI

If you don't need the CLI:

```bash
pip install . --no-deps  # Only if click and pydantic are already installed
```

Or install just the engines:

```python
import sys
sys.path.insert(0, 'src')
from euets_calculator.engines.ets_engine import ETSEngine
```

---

## Docker Deployment

### Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY eu-ets-calculator/src ./src
COPY eu-ets-calculator/pyproject.toml .

RUN pip install --no-cache-dir -e .

ENTRYPOINT ["euets-calc"]
```

### Build & Run

```bash
docker build -t euets-calculator .
docker run euets-calc ets --imo 9123456 --voyage-id V001 --fuel-type VLSFO --quantity 1000
```

---

## CI/CD Integration

### GitHub Actions

```yaml
name: EU ETS Calculator Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -e .
      - run: PYTHONPATH=src python3 -m pytest tests/ -v
```

---

## Integration Examples

### Flask API Wrapper

```python
from flask import Flask, jsonify, request
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord
from decimal import Decimal

app = Flask(__name__)
engine = ETSEngine()

@app.route('/api/ets', methods=['POST'])
def calculate_ets():
    data = request.get_json()
    fuel_record = FuelRecord(
        vessel_imo=data['imo'],
        voyage_id=data['voyage_id'],
        fuel_type=data['fuel_type'],
        quantity_mt=Decimal(str(data['quantity'])),
    )
    results = engine.compute(
        [fuel_record],
        data.get('phase_in_year', 2025),
        Decimal(str(data.get('eua_price', 80))),
        engine.get_coverage_factor(data.get('voyage_type', 'INTRA')),
    )
    return jsonify(results[0].to_dict())

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
```

### Celery Task

```python
from celery import Celery
from euets_calculator.engines.ets_engine import ETSEngine
from euets_calculator.models.fuel import FuelRecord
from decimal import Decimal

celery = Celery('euets_tasks')

@celery.task
def calculate_ets_task(imo, voyage_id, fuel_type, quantity, voyage_type='INTRA',
                       phase_in_year=2025, eua_price=80):
    engine = ETSEngine()
    fuel_record = FuelRecord(imo, voyage_id, fuel_type, Decimal(str(quantity)), voyage_type)
    results = engine.compute([fuel_record], phase_in_year, Decimal(str(eua_price)),
                             engine.get_coverage_factor(voyage_type))
    return results[0].to_dict()
```

---

## Environment Variables

No environment variables are required. All configuration is passed via function arguments.

Optional environment variables for future extensions:

| Variable | Purpose | Default |
|----------|---------|---------|
| `EUA_PRICE` | Default EUA price | 80.0 |
| `LOG_LEVEL` | Logging level | INFO |
| `AUDIT_LOG_PATH` | Path to audit log file | stdout |

---

## Performance

| Operation | Time |
|-----------|------|
| Single fuel record | < 1ms |
| 100 fuel records | < 5ms |
| CII calculation | < 1ms |
| Charterparty allocation | < 1ms |

The calculator is designed for real-time use — no caching or pre-computation required.

---

## Troubleshooting

### Module Not Found

```bash
# Make sure you're in the right directory

# Reinstall in editable mode
pip install -e .
```

### Decimal Conversion Errors

```python
# WRONG: float loses precision
FuelRecord(..., quantity_mt=1000.5)

# CORRECT: use Decimal
from decimal import Decimal
FuelRecord(..., quantity_mt=Decimal("1000.5"))
```

### Wrong Emissions

Check:
1. Fuel type spelling (case-sensitive, e.g., "VLSFO" not "vlsfo")
2. Voyage type (INTRA=100%, EXTRA=50%, MIXED=75%)
3. Phase-in year (2024=40%, 2025=70%, 2026+=100%)
