PYTHON := .venv/bin/python

.PHONY: setup dev backend frontend test
setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r backend/requirements.txt
	npm --prefix frontend ci

dev:
	$(MAKE) -j2 --output-sync=none backend frontend

backend:
	$(PYTHON) -m uvicorn backend.main:app --reload --port 8000

frontend:
	npm --prefix frontend run dev

test:
	$(PYTHON) -m pytest
	npm --prefix frontend run build
