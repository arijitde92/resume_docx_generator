.PHONY: install lint format typecheck test run docker-build docker-run check

install:            ## Install all dependencies (incl. dev)
	uv sync

lint:               ## Ruff lint + Black check
	uv run ruff check app tests
	uv run black --check app tests

format:             ## Auto-format and fix
	uv run ruff check app tests --fix
	uv run black app tests

typecheck:          ## MyPy strict
	uv run mypy

test:               ## PyTest with coverage gate
	uv run pytest

check: lint typecheck test  ## Full local CI

run:                ## Run the API locally with reload
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

docker-build:       ## Build the production image
	docker build -t resume-generation-service:local .

docker-run:         ## Run via docker compose
	docker compose up --build
