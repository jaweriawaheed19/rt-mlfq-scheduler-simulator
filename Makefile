# RT-MLFQ Scheduler Lab - build and run helper (Ubuntu 22.04 or later)
#
# Usage:  make help

PYTHON ?= python3
VENV   := .venv
PY     := $(VENV)/bin/python

.PHONY: help setup run test samples clean

help:
	@echo "Targets:"
	@echo "  make setup    create .venv and install dependencies"
	@echo "  make run      start the web application (http://localhost:8501)"
	@echo "  make test     run the complete automated test suite"
	@echo "  make samples  regenerate the CSV output in samples/output"
	@echo "  make clean    remove .venv and cache files"

setup: $(VENV)/.installed

$(VENV)/.installed: requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt
	touch $(VENV)/.installed

run: setup
	$(PY) -m streamlit run app.py

test: setup
	$(PY) -m unittest discover -s tests -p "test_*.py" -v

samples: setup
	rm -rf samples/output
	mkdir -p samples/output
	@for f in samples/input/*.json; do \
		$(PY) scripts/run_workload.py $$f --out samples/output; \
	done

clean:
	rm -rf $(VENV) .pytest_cache
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
