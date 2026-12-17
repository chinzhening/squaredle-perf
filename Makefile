UV := uv run

.PHONY: lint format test migrate
lint:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(UV) mypy .

format:
	$(UV) ruff check --fix --select I .
	$(UV) ruff format .

test:
	$(UV) pytest

migrate:
	$(UV) squaredle-perf migrate
