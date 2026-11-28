# Database Schema

Senior 1 owns this file and the schema. It is SQLite: one file, `data/corpus.db`,
created from scratch by `make ingest` (idempotent — it drops and rebuilds).

The full DDL lives in `src/conflux/ingest.py` (`SCHEMA` constant). This document
is the contract other members code against.

---

## Tenant tables

| Table | Purpose |
|---|---|
| `company` | `company_id`, `name`, `slug` (**the id prefix**), `created_at`, `is_demo` |
| `app_user` | `email` (unique), `password_hash` (scrypt), `role` ∈ `admin manager staff external`, `company_id` |
| `session` | `token_hash` (sha256 — the cookie value is never stored), `user_id`, `expires_at` |
| `upload` | one row per upload attempt: `filename`, `sha256`, `status`, `report_json` |

**Isolation rule.** Every tenant owns its identifiers. A company with slug `acme`
stores records as `acme-D003` and projects as `acme-P001`. Because all downstream
queries filter by `project_id` / `record_id`, a query can never cross tenants —
isolation is a property of the data, not of remembering a `WHERE` clause.
The `demo` tenant has an **empty prefix**, so the organiser's corpus keeps its
original ids and the benchmark is unchanged.

`company_id` is also carried on `record`, `claim`, `project`, `person` and
`query_log` so admin queries ("everything this tenant owns") stay cheap.

## `record` — one row per organisational artefact (670 rows)

| Column | Type | Notes |
|---|---|---|
| `record_id` | TEXT PK | `D###` document, `M###` message, `T###` task, `N###` meeting — prefixed with the company slug for non-demo tenants |
| `kind` | TEXT | `document` · `message` · `task` · `meeting` |
| `project_id` | TEXT | `P001`…`P020` |
| `ts` | TEXT | ISO-8601, normalised on ingest |
| `author_id` | TEXT | → `person.person_id` |
| `visibility` | TEXT | `Internal` · `Restricted` |
| `status` | TEXT | documents: `Approved`/`Reference`/`Draft`/`Unapproved`; meetings: `Ratified`; messages: `Chatter`; tasks: `Task` |
| `title` | TEXT | document title, or channel for a message |
| `body` | TEXT | the text every claim is extracted from |
| `supersedes` | TEXT | document id this one replaces (from `supersedes_doc`) |
| `source_doc` | TEXT | tasks only — the decision record they came from |
| `authority` | INTEGER | derived from `status`; see ranks below |

Index: `(project_id, visibility, ts)`.

## `claim` — one structured assertion per record (240 rows)

| Column | Type | Notes |
|---|---|---|
| `claim_id` | TEXT PK | `C-<record_id>` |
| `record_id` | TEXT FK | → `record` |
| `project_id` | TEXT | denormalised for lookup |
| `attribute` | TEXT | one of 10 closed values; NULL for records that carry a value but no attribute name (inherited) |
| `value` | TEXT | e.g. `Tuesday 10:00` |
| `status` | TEXT | copied from `record.status` — **never inferred from text** |
| `ts` | TEXT | copied from `record.ts` |
| `visibility` | TEXT | copied — the access gate needs it without a join |
| `reason` | TEXT | why the value changed |
| `replaced_value` | TEXT | the value this one supersedes |
| `alternative` | TEXT | the rejected option named in a meeting |
| `confidence` | REAL | extraction confidence |
| `extractor` | TEXT | e.g. `rule:final_revision` — provenance of the extraction |
| `authority` | INTEGER | copied from `record.authority` |

Index: `(project_id, attribute, status, ts)`.

## `record_fts` — the retrieval index

`record_id`, `company_id`, `text` (title + body + project name + claim words), an
FTS5 virtual table with `unicode61`. BM25 ranks it, and ranking multiplies by
authority and demotes anything that another record supersedes, so retrieval cannot
out-vote the ledger. Rebuilt by `retrieve.reindex()` on every ingest.

## `access_rule` — who may see which classification

`(company_id, role, level)`, one row per granted level. Seeded from the workbook's
`Access_Rules` sheet when it has one, otherwise from the defaults for the organiser
corpus. Canonical viewer roles (`External`/`Staff`/`Manager`) are derived by rank
when a workbook uses its own vocabulary (`Contributor`/`Lead`/`Executive`).

## `invite` — a pending teammate invitation

`email`, `role`, `company_id`, `token_hash`, `created_by`, `expires_at` (+7 days),
`accepted_at`. The raw token is never stored; accepting sets `accepted_at` and is
one-shot. A row with `expires_at` in the past resolves to nothing.

## `reset` — a pending password reset

`token_hash` (PK), `user_id`, `expires_at` (+60 minutes), `used_at`. Consuming it
rewrites the password hash **and** deletes every session for that user.

## `review` — records stored but not yet understood

| Column | Notes |
|---|---|
| `record_id` | PK, FK to `record` |
| `company_id` | tenant |
| `added_at` | when it entered the queue |
| `suggested_attribute` · `suggested_value` · `suggested_reason` | what the **model** proposed. Never a claim. |

A row leaves the queue when a human confirms a claim (`POST /review/{id}`) or dismisses
it. `claim.extractor` is then `manual`, which is how you tell a confirmed claim from a
rule-extracted one.

## `project` (20) · `person` (30) · `meta` · `query_log`

| Table | Purpose |
|---|---|
| `project` | `project_id`, `project_name` — the spoken name used for intent matching |
| `person` | `person_id`, `name`, `team`, `role` — for "who approved / who to ask" |
| `meta` | build info incl. `schema_version`; a stale DB refuses to open |
| `query_log` | audit: every question, verdict, citations, withheld count, latency |

---

## Authority and supersession

`Approved` and `Ratified` are both decision-grade; a document outranks minutes on a tie,
then recency decides. An explicit **"replacing X"** statement supersedes an earlier live
claim carrying X **even if the earlier claim outranks it** — that is how a newly added
meeting can move an approved decision.

## Authority ranks (single source of truth: `config.AUTHORITY`)

```
Approved 5 · Ratified 4 · Reference 3 · Draft 2 · Unapproved 1 · Chatter 0 · Task 0
```

## Access model (from the workbook's `Access_Rules` sheet)

| Role | Allowed visibility |
|---|---|
| `External` | *(none)* |
| `Staff` | `Internal` |
| `Manager` | `Internal`, `Restricted` |

Exactly four projects — **P005, P010, P015, P020** — are entirely Restricted, so
they are invisible to `Staff` and every question about them is a refusal.

## Rules for changing the schema

1. Bump `SCHEMA_VERSION` in `ingest.py`. `connect()` refuses a mismatch and tells
   you to re-ingest, which is what protects a running demo.
2. Update this file in the same commit.
3. Update `docs/API_CONTRACT.md` if the change surfaces in the API.
4. `make ingest && make test && make bench` must pass before you push.
