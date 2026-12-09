# Changelog

All notable changes to `euets-calculator` are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---
## [1.0.6] — 2026-12-09 — EU ETS coverage-factor derivation fix

### Fixed
- **`ETSEngine.compute()` now derives the EU ETS coverage factor from each record's
  `voyage_type` when no explicit `coverage_factor` is passed.** The `coverage_factor`
  parameter previously defaulted to `COVERAGE_INTRA` (100%) for every voyage type, so an
  `EXTRA`-EU/EEA voyage submitted through the Python API without a coverage factor was
  charged at 100% instead of the regulated 50% — approximately **double** the correct
  amount. A 1,000 t VLSFO `EXTRA` voyage at EUR 80/t reported EUR 253,048.00 and now
  reports EUR 126,524.00.
- **Callers who omitted the coverage factor may have seen doubled `EXTRA` results.**
  The `ets` and `allocate` CLI commands resolve the factor and pass it in explicitly,
  so they were unaffected, as was any caller that supplied `coverage_factor` itself.
- `compute_voyage_aggregate()` delegates to `compute()` and therefore shared the defect;
  it is corrected by the same change.
- `get_coverage_factor()` is now **case-insensitive**. `voyage_type="extra"` previously
  fell through to the 75% planning default instead of 50%.
- **The source distribution now ships `tests/conftest.py` and `tests/__init__.py`.**
  setuptools was including the `test_*.py` modules but not the rest of the package's test
  directory, so an unpacked sdist could not collect its own tests. This became a hard
  failure once the per-module `sys.path` hacks were replaced by `conftest.py`. `MANIFEST.in`
  now uses `recursive-include tests *.py`; verified by extracting the sdist to a clean
  directory and running the suite from it (173 passed).

### Changed
- **Breaking:** `get_coverage_factor()` raises `ValueError` for a `voyage_type` it does not
  recognise. It previously returned a flat 75% for anything other than `INTRA`/`EXTRA`,
  including misspellings. Scripts passing a lower-case or unrecognised value will now raise
  instead of silently computing a figure.
- An explicit `coverage_factor` (CLI: `--eu-ets-coverage`) still takes precedence over the
  derived value.

### Notes
- `voyage_type="MIXED"` returns 0.75. This is a **planning default internal to this
  codebase, not a regulatory value** — Regulation (EU) 2015/757 defines no mixed-voyage
  category. Callers with a known intra/extra-EU split should pass an explicit coverage
  factor. Requiring a real figure for `MIXED` would change CLI behaviour and is deferred
  to a later release with notice.

### Known limitations
- `compute_voyage_aggregate()` totals each record correctly for a list mixing voyage types,
  but the aggregate it returns reports only the **first** record's coverage factor.
  Unchanged in this release.

### Tests
- 173 tests pass (165 existing plus 8 new in `tests/test_ets_coverage.py`) covering INTRA,
  EXTRA, lower-case input, MIXED, unknown-value rejection, explicit override, mixed-type
  record lists and `compute_voyage_aggregate()`.
- **Test modules no longer carry their own `sys.path` manipulation.** A shared
  `tests/conftest.py` makes the `src/` layout importable, so every test file can now be run
  individually and from any working directory. Previously only `test_accuracy.py` and
  `test_comprehensive.py` resolved the path robustly, `test_ets_engine.py` used a bare
  `'../src'` that depended on the working directory, and `test_ets_coverage.py` relied on
  another module having run first. Running a single file against the old layout raised
  `ModuleNotFoundError` even though the full directory run passed.

---

## [1.0.5] — 2026-12-01 — LFO emission-factor correction

*Released to PyPI twice on 2026-12-01: as **1.0.4** at 12:48 UTC with the LFO fix but
before the README/CITATION version sync, then as **1.0.5** at 12:51 UTC with the packaging
metadata corrected. Both describe this same code change; 1.0.4 is superseded.*

### Fixed
- **LFO emission factor corrected from 3.114 to 3.151 t CO₂/t fuel.** LFO (ISO 8217 grades RMA–RMD)
  had been lumped to HFO's value of 3.114. Annex I Part A point 2 of Regulation (EU) 2015/757 gives
  LFO its own factor of 3.151, distinct from HFO. A ship burning LFO that used the previous factor
  would have under-reported CO₂ by approximately 1.2%.
- Comment block updated to list LFO as a distinct fuel grade with its own factor.

### Changed
- `test_lfo_emissions` expected value updated from 2179.8000 to 2205.7000 to match the corrected factor.

---

## [1.0.3] — 2026-11-29 — FuelEU auditability precision pass and repository cleanup

### Added
- Exact, unrounded FuelEU values on `FuelEUResult`:
  `compliance_limit_exact`, `ghg_intensity_exact`, `intensity_gap_exact`,
  `compliance_balance_exact_gco2eq`
- Regression coverage proving presentation rounding does not drive the regulatory
  compliance balance or penalty (`tests/test_fueleu_precision_audit.py`)
- Repository-based development workflow; package lives at repository root
- Publishing metadata in `pyproject.toml` (Homepage, Documentation, Source URLs)
- Execution tracker and week-by-week implementation plan in the repository `docs/` folder

### Fixed
- FuelEU compliance balance and penalty now use exact unrounded intensities
- Stale absolute install paths in README and documentation replaced with repository-relative paths
- Incorrect FuelEU engine filename and import in `docs/USER_GUIDE.md` corrected to `fuelleu_engine.py`
- Project summary reconciled with the actual state (165 tests, 9 CLI commands, 4 engines)
- Version markers aligned across `pyproject.toml`, package `__init__.py`, API reference,
  project summary and user guide

### Validated
- 165 tests pass
- Wheel builds (`euets_calculator-1.0.3-py3-none-any.whl`)
- CLI exposes 9 commands

---

## [1.0.2] — 2026-08-16 — FuelEU compliance-model audit fix

- Replaced flat FuelEU intensity factors with Annex II WtT/TtW calculations
- Added CH4/N2O GWP treatment and exact fossil default factors
- Applied the 100%/50% FuelEU voyage scope through `FuelRecord.voyage_type`
- Added OPS electricity and Article 5 RFNBO denominator treatment
- Removed invented generic biofuel supercredit logic and unsafe alternative-fuel fallbacks
- Corrected Annex IV compliance-balance and penalty calculations
- Preserved full precision internally; added FuelEU regression coverage

---

## [1.0.1] — 2026-08-16 — CII compliance audit fix

- Replaced the non-regulatory size-band reference table with the IMO MEPC.353(78) ship-type/
  capacity formula
- Replaced generic rating bands with the ship-type-specific MEPC.354(78) rating vectors
- Added the 2027–2030 CII reduction factors from MEPC.400(83)
- Added reporting year to the calculation path and CLI (`--year`, default 2026)
- Corrected the CLI Container capacity description from TEU to DWT
- Stopped treating a generic `size` bucket as a regulatory CII input
- Added regression coverage for the 5,000 tCO2 / 10,000 DWT / 50,000 nm container case

---

## [1.0.0] — 2026-08-11 — Initial release

### Added
- EU ETS engine — emissions, EUA costs, phase-in, per Directive 2003/87/EC
- FuelEU Maritime engine — GHG intensity and compliance per Regulation (EU) 2023/1805
- CII engine — rating and corrective measures per MARPOL Annex VI
- Charterparty allocation engine — BIMCO SHORTNM / SHIPMAN support
- CLI (`euets-calc`) and Python API
- Decimal precision throughout and SHA-256 audit hashes
- Example scripts and documentation

### Notes
- The initial release was followed by three audit passes (1.0.1, 1.0.2, 1.0.3) correcting
  factors, rating vectors and precision handling. See `AUDIT_HISTORY.md`.
