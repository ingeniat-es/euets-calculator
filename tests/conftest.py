"""Shared pytest configuration.

Makes the ``src/`` layout importable without an editable install, so any single
test module can be run on its own::

    pytest tests/test_ets_engine.py

pytest imports this file before any test module in the directory, which replaces
the per-module ``sys.path`` manipulation those modules used to carry. In
particular ``tests/test_ets_engine.py`` used a bare relative ``'../src'`` that
only resolved when the working directory happened to be the repository root, so
single-file runs failed with ``ModuleNotFoundError`` even though the full
directory run passed.
"""
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))