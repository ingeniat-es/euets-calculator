.PHONY: install test lint clean

install:
	pip install -e ".[dev]"

test:
	pytest tests/ -v

lint:
	ruff check . || true

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache htmlcov .mypy_cache build dist *.egg-info

check-versions:
	python3 ../scripts/check_version_alignment.py .
