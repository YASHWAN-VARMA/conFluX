# Shared instructions for all contributors and AI coding agents

conFluX is an organisational-memory system for **INNOVEDAM 2026, track PS-01
"The Missing Context"**. It answers questions such as *"what is the current
approved release window for Atlas checkout, and why did it change?"* from a
structured claim ledger, with citations, an as-of date and role-based access.

## Before coding

1. Read this file, then `docs/PROJECT_OVERVIEW.md` and `docs/ARCHITECTURE.md`.
2. Read `docs/TEAM_ASSIGNMENTS.md` and confirm which folder you own.
3. Inspect the existing code before creating or changing files.
4. State a brief plan and list the files you intend to modify.

## Stack (settled — do not change without the integration lead)

| Layer | Choice |
|---|---|
| Backend | **Python 3.10+**, FastAPI, Uvicorn |
| Storage | **SQLite** (stdlib `sqlite3`), one file at `data/corpus.db` |
| Frontend | **React 19 + Vite + TypeScript**, hand-written CSS (no UI framework) |
| Model | Gemini free tier via the OpenAI-compatible endpoint, `.env` only |
| Tests | `pytest` |

The original starter documents proposed Node + Express + MongoDB. That plan was
**superseded**: the judged dataset is a workbook whose answers are determined by
record status and timestamps, not by passage similarity, and the delivered
system meets the track benchmark at 14/14. See `docs/DECISIONS.md` for the
reasoning, including why retrieval-only fails on this corpus.

## Ownership

- Junior 1 owns `web/src/App.tsx`, `web/src/AppShell.tsx`, `web/src/main.tsx`,
  `web/src/styles.css`, `web/src/pages/`, `web/src/router.ts`, and the view
  components (`ProjectsView`, `TimelineView`, `SearchHistory`, `DraftGuard`,
  `SystemStatus`, `BenchmarkView`).
- Junior 2 owns `web/src/components/AnswerCard.tsx`, `SearchInterface.tsx`,
  `SearchResults.tsx`, the evidence components, `web/src/api.ts`, `web/src/types.ts`.
- Senior 1 owns `src/conflux/api.py`, `ingest.py`, `config.py`, `schema.py`,
  `cli.py`, and maintains `docs/API_CONTRACT.md` and `docs/DATABASE_SCHEMA.md`.
- Senior 2 owns `src/conflux/extract.py`, `intent.py`, `resolve.py`,
  `answers.py`, `nlu.py`, `llm.py`, `samples.py`.
- Senior 3 owns `tests/**`, `bench/**`, `Makefile`, `README.md` and deployment.

Do not edit files outside your ownership. Do not edit another member's branch or
overwrite their work.

## Shared contracts

- `docs/API_CONTRACT.md` and `docs/DATABASE_SCHEMA.md` are the source of truth.
- Do not silently change endpoint paths, field names, types or response shapes.
  Propose the change, get approval, update the document, then implement.
- The `Answer` object in `src/conflux/schema.py` and `web/src/types.ts` are the
  same contract in two languages. **Changing one without the other is a bug.**

## Engineering rules

- Small, readable, modular changes. Follow the existing naming and layout.
- Do not add frameworks, services or dependencies without approval.
- Never hardcode API keys, passwords or tokens. `.env` stays out of Git; every
  variable is documented in `.env.example`. `tests/test_secrets.py` enforces it.
- Use only the organiser-supplied fictional data in `corpus/`.
- **The model never decides the answer.** It may parse intent and rewrite prose;
  the value, the authority status and the access decision come from code and
  from database columns. See `docs/ARCHITECTURE.md` §3.
- Every answer must cite a record that exists, and every citation must carry a
  verbatim quote. Never invent an answer, a quote or a record id.
- Represent missing and contradictory evidence explicitly. `abstain`, `uncertain`
  and `refuse` are first-class outcomes, not errors.
- Enforce access on the server, before retrieval. Never filter in the UI.

## Git and collaboration

- `main` must always run: `make test` and `make bench` green.
- Work on your own branch and open a pull request. Never push to `main`.
- Do not force-push, rebase or rewrite history without asking the integration lead.
- Do not commit another member's changes.
- Before finishing, report: files changed, behaviour, tests run and results,
  known limitations, and anything the next person must know.

## Definition of done

The requested behaviour works, `make test` passes, the contracts are followed,
no unrelated files changed, and you reported your changes.
