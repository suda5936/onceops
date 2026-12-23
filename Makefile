.PHONY: setup fmt verify test openapi db-up db-down verify-db cluster-up cluster-down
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
# 아래는 Docker가 필요하다. DB는 로컬에서만 접속되고 끄면 내용이 사라진다.
TEST_DB = postgresql://postgres:test@127.0.0.1:55432/postgres
db-up:
	docker run -d --rm --name onceops-test-db -e POSTGRES_PASSWORD=test \
	  -p 127.0.0.1:55432:5432 --health-cmd 'pg_isready -h 127.0.0.1 -U postgres' --health-interval 1s postgres:16
	until [ "$$(docker inspect -f '{{.State.Health.Status}}' onceops-test-db)" = healthy ]; do sleep 1; done
db-down:
	docker stop onceops-test-db
verify-db:
	TEST_DATABASE_URL=$(TEST_DB) $(MAKE) verify
cluster-up:
	kind create cluster --name onceops-dev --wait 120s
cluster-down:
	kind delete cluster --name onceops-dev
