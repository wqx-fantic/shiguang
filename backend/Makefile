.PHONY: dev middleware up down install test migrate

install:
	python3.14 -m venv .venv
	.venv/bin/pip install -U pip
	.venv/bin/pip install -e ".[dev]"

middleware:
	docker compose -f docker-compose.middleware.yml up -d

middleware-down:
	docker compose -f docker-compose.middleware.yml down

dev:
	.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

up:
	docker compose up -d --build

down:
	docker compose down

test:
	.venv/bin/pytest

migrate:
	.venv/bin/alembic upgrade head

revision:
	.venv/bin/alembic revision --autogenerate -m "$(msg)"
