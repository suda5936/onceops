.PHONY: setup fmt verify test openapi
setup:
	uv sync
fmt:
	uv run ruff format .
	uv run ruff check --fix .
openapi:
	uv run python -m onceops.api.export docs
test:
	uv run pytest -q
verify:
	uv run ruff format --check .
	uv run ruff check .
	uv run mypy
	uv run pytest -q
