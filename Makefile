.PHONY: setup dev stop bootstrap lint typecheck test build check docs
PY := .venv/bin/python

setup:
	python3 -m venv .venv
	.venv/bin/pip install -e './backend[dev]'
	$(PY) scripts/setup_local.py
	cd frontend && npm ci

dev:
	docker compose up --build -d
	$(PY) -m raksha.bootstrap

stop:
	docker compose down

bootstrap:
	$(PY) -m raksha.bootstrap

lint:
	.venv/bin/ruff check backend
	.venv/bin/ruff format --check backend
	cd frontend && npm run lint

typecheck:
	.venv/bin/mypy backend/raksha
	cd frontend && npm run typecheck

test:
	.venv/bin/pytest backend/tests -q
	cd frontend && npm test

build:
	cd frontend && npm run build

docs:
	python3 scripts/check_docs.py
	$(PY) scripts/check_secrets.py
	git diff --check

check: lint typecheck test build docs
