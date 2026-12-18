UV := uv run

.PHONY: lint format test migrate bench ingest series publish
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

series:
	$(UV) squaredle-perf export $(ARGS)

publish:
	$(UV) squaredle-perf export
	pnpm -C site run build
	pnpm -C site exec wrangler pages deploy build --project-name squaredle-perf --branch main --commit-dirty=true
