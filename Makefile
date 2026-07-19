.DEFAULT_GOAL := help

.PHONY: help install browsers serve test test-headed test-parallel smoke allure lint format typecheck clean

help:
	@printf "install | browsers | serve | test | test-headed | test-parallel | smoke | allure | lint | format | typecheck | clean\n"

install:
	python -m pip install -e ".[test,dev]"

browsers:
	python -m playwright install --with-deps chromium firefox webkit

serve:
	python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

test:
	python -m pytest

test-headed:
	python -m pytest --headed

test-parallel:
	python -m pytest -n auto

smoke:
	python -m pytest -m smoke

allure:
	allure serve allure-results

lint:
	python -m ruff check .

format:
	python -m ruff format --check .

typecheck:
	python -m mypy app tests

clean:
	rm -rf allure-results allure-report test-results .pytest_cache .mypy_cache .ruff_cache
