.PHONY: venv setup install dev up logs down migrate admin admin-local test lint format format-check worker shell clean

PYTHON ?= python3
VENV := .venv
BIN := $(VENV)/bin

$(BIN)/python:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/python -m pip install --upgrade pip
	@echo "======== [DONE!] ========"
	@echo "Окружение готово. Активация:"
	@echo "[Linux/macOS]: source $(VENV)/bin/activate"
	@echo "[Windows PowerShell]: $(VENV)/Scripts/activate.ps1"
	@echo "======="
	@echo "Для установки зависимостей: make install"

venv setup: $(BIN)/python

install: $(BIN)/python
	$(BIN)/python -m pip install -e ".[dev]"

dev:
	$(BIN)/python manage.py runserver 0.0.0.0:8000

up:
	docker compose up -d --build

logs:
	docker compose logs -f

down:
	docker compose down --remove-orphans

migrate:
	$(BIN)/python manage.py migrate

admin:
	docker compose exec -T web python manage.py create_test_admin

admin-local:
	$(BIN)/python manage.py create_test_admin

test:
	$(BIN)/pytest

lint:
	$(BIN)/ruff check .

format-check:
	$(BIN)/ruff format --check .

format:
	$(BIN)/ruff check . --fix
	$(BIN)/ruff format .

worker:
	$(BIN)/celery -A config worker --loglevel=info

shell:
	$(BIN)/python manage.py shell

clean:
	rm -rf .pytest_cache .ruff_cache .cache *.egg-info htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type f -name '*.py[co]' -delete
