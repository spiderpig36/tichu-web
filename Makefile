SHELL := /bin/bash

-include .env
export

.PHONY: help env install install-backend install-frontend backend frontend dev docker-up docker-down docker-rebuild clean

help:
	@echo "Available targets:"
	@echo "  make env             - Create .env from .env.example if missing"
	@echo "  make install         - Install backend and frontend dependencies"
	@echo "  make backend         - Run backend locally with uv"
	@echo "  make frontend        - Run frontend locally with npm"
	@echo "  make dev             - Start both services with live reload; Ctrl+C stops both"
	@echo "  make docker-up       - Start docker compose stack"
	@echo "  make docker-rebuild  - Rebuild and start docker compose stack"
	@echo "  make docker-down     - Stop docker compose stack"
	@echo "  make clean           - Remove local virtual env and frontend build artifacts"

env:
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "Created .env from .env.example"; \
	else \
		echo ".env already exists"; \
	fi

install-backend: env
	cd backend && uv sync --reinstall

install-frontend: env
	cd frontend && npm install

install: install-backend install-frontend

backend: env
	cd backend && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

frontend: env
	cd frontend && npm run dev

dev:
	python3 scripts/dev.py

docker-up: env
	docker compose up

docker-rebuild: env
	docker compose up --build

docker-down:
	docker compose down

clean:
	rm -rf backend/.venv frontend/node_modules frontend/dist

.PHONY: k8s-render
k8s-render:
	kubectl kustomize deploy/kubernetes
