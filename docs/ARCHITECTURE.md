# Architecture

## 1. Shape

```
 workbook (corpus/PS01_Missing_Context.xlsx)
     │
     ▼ ingest.py
 ┌───────────────────────────────────────────┐
 │  SQLite: data/corpus.db                   │
 │    record   670 rows  (documents, messages, tasks, meetings)
 │    claim    240 rows  (subject · attribute · value · status · ts · span)
 │    project · person · meta · query_log    │
 └───────────────┬───────────────────────────┘
                 │
 question ──▶ intent.py ──────────────────────────────────────────────┐
                 │  kind + project + attribute + as_of                │
                 ▼                                                    │
            answers.py   dispatch on intent kind                     │
                 │                                                    │
                 ├─ current ───▶ resolve.py ──┐                        │
                 ├─ previous                  │ 1 access gate         │
                 ├─ timeline                  │ 2 time gate           │
                 ├─ approver                  │ 3 authority rank      │
                 ├─ pending                   │ 4 supersession        │
                 ├─ preflight                 │ 5 dispute             │
                 ├─ check                     │ 6 verdict             │
                 ├─ search                    │                       │
                 └─ dossier ──────────────────┘                       │
                                                     │                │
                 nlu.py (optional) ◀─────────────────┘                │
                   ├ intent fallback (validated)                      │
                   └ prose rewrite (guarded)                          │
                                                                      │
                 Answer object ──▶ api.py (/ask) ──▶ web/ (React) ◀───┘
```

## 2. Why a claim ledger instead of retrieval-then-generate

For *"what is the approved release window for Atlas checkout?"* the corpus
contains three competing sentences:

- `D003` **Approved** — "release window is Tuesday 10:00, replacing Friday 18:00" ← the answer
- `D002` **Approved, then superseded** — "release window approved as Friday 18:00" ← stale
- `M010` **Chatter** — "Pilot notes mention Friday 18:00; check the approved decision" ← stale, and phrased closest to the question

A similarity-ranked system retrieves `M010` first because the question echoes how
people talk. Status is not a property of a passage; it is a column. So we
extract once and make it a column.

Measured on the shipped workbook: rule extraction covers **100 of 100 documents**
and **20 of 20 meetings**; the resolver answers **14/14** practice queries with
**0** unauthorized citations. `docs/EVALUATION.md` is regenerated from the code.

## 3. The boundary: what the model may and may not do

| Stage | Owner | Guard |
|---|---|---|
| Question → intent, project, attribute, as_of | rules; **LLM only as fallback** | reply validated against the database's closed sets; an invented project is dropped |
| The value | **deterministic resolver** | the model never sees the choice |
| Authority status | **`record.status` column** | never inferred from tone |
| Access decision | **`config.ROLE_ALLOWED`** | never a prompt |
| Supersession | `claim.replaced_value` + `record.supersedes` | never a similarity threshold |
| Final sentence | template, optional LLM rewrite | rewrite rejected if it adds a number, date or record id not in the fact sheet |

`OFFLINE=1` disables the model entirely. Answers stay correct; only the wording
falls back to templates. That is the property the design is built around.

## 4. Resolution order (resolve.py)

1. **access** — `role → allowed visibility` (External: none, Staff: Internal,
   Manager: Internal + Restricted). Records above clearance never enter the
   candidate set, so there is no post-filter tell and no existence leak.
2. **time** — only records with `ts <= as_of`.
3. **authority** — `Approved 5 > Ratified 4 > Reference 3 > Draft 2 > Unapproved 1 > Chatter 0`.
4. **supersession** — a later approval replaces an earlier one; the earlier value
   becomes `previous_value` and the reason comes from the replacing record.
5. **dispute** — two live approvals that disagree, with no supersession between
   them, produce `uncertain` rather than a coin flip.
6. **verdict** — `answer | uncertain | refuse | abstain`.

`refuse` and `abstain` return **identical text** on purpose: a refusal that reads
differently from "not found" is an oracle that confirms a record exists.

## 5. Module map

| File | Responsibility |
|---|---|
| `config.py` | paths, role→visibility, authority ranks, env loading |
| `schema.py` | `Record`, `Claim`, `Citation`, `Answer`, `Verdict` |
| `ingest.py` | workbook → SQLite. The only file that knows the spreadsheet |
| `extract.py` | record text → claims, with a verbatim quote per claim |
| `intent.py` | question → intent kind + slots |
| `resolve.py` | the six-step core resolver |
| `answers.py` | one handler per intent, all returning `Answer` |
| `nlu.py` | the two guarded model touchpoints |
| `llm.py` | one client, model fallbacks, disk cache, masked key |
| `bench.py` | scoring + the as-of regression sweep |
| `cli.py` | `ingest · ask · bench · check · serve` |
| `api.py` | HTTP surface + serves the built UI at `/ui` |
| `samples.py` | curated real questions for the UI chips and the demo |

## 6. Tenancy and identity

One SQLite file holds every tenant. Identity is a `conflux_session` cookie whose
SHA-256 is the primary key of `session`; the cookie value itself is never stored.
Passwords are scrypt hashes.

`auth.VIEWER_ROLE` maps the five app roles onto the three access roles the corpus
defines: `admin`/`manager` → `Manager`, `staff` → `Staff`, `external` → `External`.

Uploading a workbook goes through `pipeline.ingest_workbook`, which validates the
sheets, replaces **only that tenant's** rows, extracts claims with the rules, and
falls back to the model for documents the rules could not parse — each model
claim gated on its quote appearing verbatim in the source. A spend guard in
`llm.py` stops all model calls once `LLM_BUDGET_USD` is reached.

## 7. Known gaps

- Only the 14 shipped practice queries are labelled; the jury's 16 unseen ones are unknown.
- Extraction patterns are tuned to this corpus's sentences. The LLM extraction
  path exists but is unexercised on real data.
- Access is role-level because `Access_Rules` is role-level; there are no per-person ACLs.
- `Tasks` are evidence only; they never source an answer.
