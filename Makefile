UV := uv run

.PHONY: lint format test migrate bench ingest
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

bench:
	$(UV) squaredle-perf bench $(ARGS)

ingest:
	$(UV) squaredle-perf ingest $(ARGS)
