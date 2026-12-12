.PHONY: install remotion-install test test-all lint typecheck check sample clean

install:
	uv sync --all-extras

remotion-install:
	cd remotion && npm install

test:
	uv run pytest -m "not integration and not remotion and not blender and not e2e"

test-all:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run mypy
	cd remotion && npx tsc --noEmit

check: lint typecheck
	uv run blueprint schema --check
	uv run pytest -m "not integration and not remotion and not blender and not e2e"

sample:
	uv run python scripts/build_example_project.py

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
