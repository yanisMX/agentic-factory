# Une seule source de vérité : les mêmes commandes en local, dans les hooks et en CI.
.PHONY: check lint test secrets format build dev

check: lint test

lint:
	uv run ruff format --check .
	uv run ruff check .
	uv run mypy
	npm --prefix web run --silent typecheck
	$(MAKE) --no-print-directory secrets

secrets:
	gitleaks dir . --no-banner --redact --config .gitleaks.toml

test:
	uv run pytest -n auto
	npm --prefix web run --silent test

build:
	npm --prefix web run --silent build

dev:
	uv run uvicorn {{package}}.api:app --reload --port 8000 & npm --prefix web run dev

format:
	uv run ruff format .
	uv run ruff check --fix .
