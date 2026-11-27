PYTHON := .venv/bin/python
API_PORT ?= 8000
FRONTEND_PORT ?= 5173

.PHONY: setup dev backend frontend test
setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r backend/requirements.txt
	npm --prefix frontend ci

dev:
	$(MAKE) -j2 --output-sync=none backend frontend

backend:
	$(PYTHON) -m uvicorn backend.main:app --reload --port $(API_PORT)

frontend:
	IMG_GEN_API_PORT=$(API_PORT) npm --prefix frontend run dev -- --port $(FRONTEND_PORT)

test:
	$(PYTHON) -m pytest
	npm --prefix frontend run build
