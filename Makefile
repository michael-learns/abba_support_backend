.PHONY: help build up down restart logs logs-follow shell exec ps clean clean-all test format lint dev

# Default target
help:
	@echo "ABBA Support Portal Backend - Docker Commands"
	@echo ""
	@echo "Setup & Build:"
	@echo "  make build          Build Docker images"
	@echo "  make build-nc       Build Docker images (no cache)"
	@echo ""
	@echo "Running:"
	@echo "  make up             Start all services (detached)"
	@echo "  make down           Stop all services"
	@echo "  make restart        Restart all services"
	@echo "  make dev            Start services in foreground (see logs)"
	@echo ""
	@echo "Logs & Monitoring:"
	@echo "  make logs           View logs (all services)"
	@echo "  make logs-api       View API logs only"
	@echo "  make logs-follow    Follow logs in real-time"
	@echo "  make ps             Show running containers"
	@echo ""
	@echo "Shell & Debugging:"
	@echo "  make shell          Open bash shell in API container"
	@echo "  make exec CMD=...   Execute command in API container"
	@echo "  make python         Open Python REPL in API container"
	@echo ""
	@echo "Database & Scripts:"
	@echo "  make test           Run tests inside container"
	@echo "  make ingest-docs    Run document ingestion script"
	@echo ""
	@echo "Code Quality:"
	@echo "  make format         Format code with black + isort"
	@echo "  make lint           Run linting checks"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean          Stop and remove containers"
	@echo "  make clean-all      Stop, remove containers + volumes"
	@echo ""
	@echo "Environment:"
	@echo "  make env-check      Check if .env file exists"
	@echo "  make env-template   Copy .env.example to .env"

# Setup
env-check:
	@if [ ! -f .env ]; then \
		echo "❌ .env file not found!"; \
		echo "Run 'make env-template' to create from .env.example"; \
		exit 1; \
	else \
		echo "✅ .env file exists"; \
	fi

env-template:
	@if [ -f .env ]; then \
		echo "⚠️  .env file already exists. Skipping..."; \
	else \
		cp .env.example .env; \
		echo "✅ Created .env from .env.example"; \
		echo "📝 Please edit .env with your actual credentials"; \
	fi

# Build
build: env-check
	docker-compose build

build-nc: env-check
	docker-compose build --no-cache

# Run services
up: env-check
	docker-compose up -d
	@echo "✅ Services started!"
	@echo "🌐 API: http://localhost:8000"
	@echo "📚 API Docs: http://localhost:8000/api/docs"
	@echo "🔴 Redis: localhost:6379"

down:
	docker-compose down

restart: down up

dev: env-check
	docker-compose up

# Logs
logs:
	docker-compose logs

logs-api:
	docker-compose logs api

logs-follow:
	docker-compose logs -f

# Container management
ps:
	docker-compose ps

shell:
	docker-compose exec api bash

python:
	docker-compose exec api python

exec:
	docker-compose exec api $(CMD)

# Testing & Scripts
test:
	docker-compose exec api pytest

test-verbose:
	docker-compose exec api pytest -v

test-coverage:
	docker-compose exec api pytest --cov=app --cov-report=html

ingest-docs:
	docker-compose exec api python scripts/data/ingest_docs.py --docs-dir ./docs/product --type product_doc

backfill-embeddings:
	docker-compose exec api python scripts/data/backfill_embeddings.py

backfill-summaries:
	docker-compose exec api python scripts/data/backfill_conversation_summaries.py

# Code quality
format:
	docker-compose exec api black app/
	docker-compose exec api isort app/

lint:
	docker-compose exec api black --check app/
	docker-compose exec api isort --check app/

# Cleanup
clean:
	docker-compose down --remove-orphans

clean-all:
	docker-compose down -v --remove-orphans
	@echo "🧹 Cleaned up containers and volumes"

# Health check
health:
	@curl -f http://localhost:8000/health || echo "❌ API not responding"

# Quick start (build + run)
start: build up logs-follow

# Full reset (clean + build + run)
reset: clean-all build up
	@echo "🔄 Full reset complete!"
