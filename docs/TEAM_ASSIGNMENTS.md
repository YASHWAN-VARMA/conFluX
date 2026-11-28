# Team Assignments and File Ownership

Five people, one product. Ownership is by file so two people never edit the same
thing at once. The stack is Python + FastAPI + SQLite + React; the original
Node/Mongo plan was superseded (see `docs/DECISIONS.md`).

Fill in your names below and keep the ownership boundaries.

## Junior 1 — Interface shell
**Name:** ______
Owns:
- `web/src/App.tsx`
- `web/src/main.tsx`
- `web/src/styles.css`
- `web/src/components/Sidebar.tsx`
- `web/index.html`

Responsibilities: app shell, header, role switcher, as-of control, layout,
suggestion groups, project list.

## Junior 2 — Answer presentation
**Name:** ______
Owns:
- `web/src/components/AnswerCard.tsx`
- `web/src/api.ts`
- `web/src/types.ts`

Responsibilities: the answer card (verdict badge, values, evidence, rejected
panel, timeline, check result, ask-whom), the fetch client, and keeping
`types.ts` in sync with `src/conflux/schema.py`.

Coordination: Junior 1 and Junior 2 both touch `web/`. Agree props before editing
anything shared. `types.ts` is Junior 2's; `App.tsx` is Junior 1's.

## Senior 1 — Backend, API and database
**Name:** ______
Owns:
- `src/conflux/api.py`, `ingest.py`, `config.py`, `schema.py`, `cli.py`
- `docs/API_CONTRACT.md`, `docs/DATABASE_SCHEMA.md`

Responsibilities: HTTP surface, workbook ingestion, SQLite schema and migration
guard, command line, and the two contract documents.

## Senior 2 — Extraction, intent, resolution and the AI boundary
**Name:** ______
Owns:
- `src/conflux/extract.py`, `intent.py`, `resolve.py`, `answers.py`
- `src/conflux/nlu.py`, `llm.py`, `samples.py`

Responsibilities: turning records into claims, parsing questions into intents,
the six-step resolver, the guards around the model, and the curated question set.

**The rule that must not be broken:** the model may parse intent and rewrite
prose. It may never choose the value, the status or the access decision.

## Senior 3 — Integration, QA, deployment
**Name:** ______
Owns:
- `tests/**`, `bench/keys.json`, `Makefile`, `README.md`, `docs/EVALUATION.md`
- deployment and the demo script

Responsibilities: keep `make test` and `make bench` green, extend `bench/keys.json`
when behaviour changes, regenerate `docs/EVALUATION.md`, run the end-to-end demo,
and own the submission checklist.

Do not rewrite production code owned by others. Report a reproducible bug to the
owner, or agree the fix first.

## Shared files

`AGENTS.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`,
`pyproject.toml`, `requirements.txt`, `web/package.json`, `.gitignore`,
`.env.example`.

The integration lead (Senior 3) coordinates changes here; the contract owner
(Senior 1) approves contract changes.

## Handoff checklist — every member, every task

1. What works now.
2. Files changed.
3. How to run / verify it.
4. Tests run and their results.
5. Any new environment variable or dependency.
6. Known limitations and what the next person must know.
