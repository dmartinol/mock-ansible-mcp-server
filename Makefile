.PHONY: install test lint format typecheck docker-build docker-push docker-run clean help

# Docker configuration
DOCKER_ENGINE ?= podman
DOCKER_REGISTRY ?= quay.io
DOCKER_ORG ?= dmartino
DOCKER_IMAGE ?= mock-ansible-mcp-server
DOCKER_TAG ?= latest
DOCKER_FULL_IMAGE = $(DOCKER_REGISTRY)/$(DOCKER_ORG)/$(DOCKER_IMAGE):$(DOCKER_TAG)

help: ## Show this help message
	@echo "Available targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install package in development mode
	uv pip install -e ".[dev]"

test: ## Run tests with coverage (usage: make test [test_pattern])
	uv run pytest tests/ -v --cov=ansible_mcp --cov-report=term-missing $(if $(filter-out test,$(MAKECMDGOALS)),-k "$(filter-out test,$(MAKECMDGOALS))")

# Allow test names to be passed as targets without causing "no rule" errors
%:
	@:

lint: ## Run linter (ruff check)
	uv run ruff check src/ tests/

format: ## Format code with ruff
	uv run ruff format src/ tests/

typecheck: ## Run type checking with mypy
	uv run mypy src/

docker-build: ## Build Docker image
	$(DOCKER_ENGINE) build -t $(DOCKER_FULL_IMAGE) .

docker-push: ## Push Docker image to registry
	$(DOCKER_ENGINE) push $(DOCKER_FULL_IMAGE)

docker-run: ## Run Docker container with stdio transport (use docker-run-http for HTTP)
	$(DOCKER_ENGINE) run -i --rm $(DOCKER_FULL_IMAGE)

docker-run-http: ## Run Docker container with HTTP transport on port 8000
	$(DOCKER_ENGINE) run -p 8000:8000 --rm -e MCP_TRANSPORT=http $(DOCKER_FULL_IMAGE)

clean: ## Remove build artifacts and caches
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf dist/ build/ *.egg-info .pytest_cache .ruff_cache .mypy_cache .coverage htmlcov/

check: lint typecheck test ## Run all checks (lint, typecheck, test)

run: ## Run the MCP server locally
	python -m ansible_mcp
