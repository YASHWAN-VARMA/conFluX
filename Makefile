# conFluX — day-to-day commands
PY  := .venv/bin/python
PIP := .venv/bin/pip
Q   ?= What is the current approved release window for Atlas checkout, and why did it change?
ROLE ?= Staff
ASOF ?= 2026-08-12

.DEFAULT_GOAL := help
.PHONY: help setup ingest ask bench test serve check clean report ui dev public

help:            ## show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-9s\033[0m %s\n", $$1, $$2}'

setup:           ## create the venv, install, seed .env
	python3 -m venv .venv
	$(PIP) install -q --no-cache-dir --upgrade pip
	$(PIP) install -q --no-cache-dir -r requirements.txt
	$(PIP) install -q --no-cache-dir -e .
	$(PIP) install -q --no-cache-dir pytest
	@test -f .env || (cp .env.example .env && chmod 600 .env && \
	  echo "  created .env — paste GEMINI_API_KEY into it")
	@mkdir -p data docs
	@echo "  done. next: make ingest"

ingest:          ## workbook -> data/corpus.db + claims
	$(PY) -m conflux ingest

ask:             ## ask one question:  make ask Q="..." ROLE=Manager ASOF=2026-08-12
	$(PY) -m conflux ask "$(Q)" --role $(ROLE) --as-of $(ASOF)

bench:           ## score the 14 practice queries
	$(PY) -m conflux bench

report:          ## bench + regenerate docs/EVALUATION.md
	$(PY) -m conflux bench --report

test:            ## run the test suite
	$(PY) -m pytest tests/ -q

check:           ## config, data and cache state (key masked)
	$(PY) -m conflux check

ui:              ## build the React interface into web/dist
	@test -d web/node_modules || (cd web && npm install)
	cd web && npm run build
	@echo "  built — served at http://127.0.0.1:8000/ui/"

dev:             ## interface dev server with hot reload (:5173) — needs `make serve` too
	cd web && npm run dev

keep-public:      ## keep the public URL alive (restarts app/tunnel when it drops)
	./scripts/keep-public.sh

public:          ## serve on a permanent public URL (needs `ngrok config add-authtoken` once)
	./scripts/public.sh

serve: ui        ## HTTP API + interface on :8000
	$(PY) -m conflux serve

clean:           ## remove generated data (keeps .env and corpus)
	rm -rf data/*.db data/llm_cache.jsonl .pytest_cache
	@echo "  cleaned"
