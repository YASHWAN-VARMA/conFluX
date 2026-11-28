# API Contract

Senior 1 maintains this document. A change must be agreed with Junior 2 (the UI
consumer) and Senior 2 (the resolver), documented here, **then** implemented.

Base: `http://127.0.0.1:8000` · interactive docs at `/docs` · UI at `/ui/`

There is no `/api` prefix. The frontend is same-origin when served by the API, and
`web/vite.config.ts` proxies these paths in dev.

---

## `POST /ask` — the only endpoint the UI needs

Request:

```json
{
  "question": "What is the current approved release window for Atlas checkout, and why did it change?",
  "role": "Staff",              // External | Staff | Manager
  "as_of": "2026-08-12T09:00:00",   // optional; defaults to the latest record
  "project_id": "P001",         // optional; overrides intent detection
  "attribute": "release window",// optional; overrides intent detection
  "narrate": false              // true → optional LLM prose rewrite
}
```

Response `200` — the `Answer` object (mirrored in `web/src/types.ts`):

```json
{
  "verdict": "answer",
  "question": "…",
  "project_id": "P001",
  "attribute": "release window",
  "value": "Tuesday 10:00",
  "previous_value": "Friday 18:00",
  "reason": "customer acceptance criteria changed",
  "as_of": "2026-08-12T09:00:00",
  "role": "Staff",
  "citations": [
    {"record_id": "D003", "kind": "document", "status": "Approved",
     "quote": "Final revision: release window is Tuesday 10:00, …", "role_in_answer": "current"},
    {"record_id": "D002", "kind": "document", "status": "Approved",
     "quote": "release window approved as Friday 18:00 …", "role_in_answer": "previous"}
  ],
  "rejected": [
    {"record_id": "D001", "kind": "document", "status": "Draft",
     "quote": "Friday 18:00", "role_in_answer": "rejected"}
  ],
  "withheld": {},
  "confidence": 1.0,
  "text": "The current approved release window for Atlas checkout is Tuesday 10:00. …",
  "intent": {"kind": "current", "parser": "rule"},
  "timeline": [{"at": "2026-08-05", "value": "Friday 18:00", "status": "Approved",
                "record_id": "D002", "reason": null, "replaces": null}],
  "items": [],
  "check": {},
  "ask_whom": [{"person_id": "U001", "name": "Staff 01", "role": "Manager",
                "team": "Product", "why": "authored the decision records for this project"}],
  "latency_ms": 3,
  "cached": false
}
```

### Verdict semantics — do not change these

| `verdict` | Meaning | UI treatment |
|---|---|---|
| `answer` | one live approval the viewer may see, inside the as-of window | green card |
| `uncertain` | evidence exists but nothing is approved, or approvals disagree | amber card, show the draft |
| `refuse` | evidence exists above the viewer's clearance | grey card, **same text as `abstain`** |
| `abstain` | nothing in the record answers this | grey card, add `ask_whom` |

`withheld.records` is a **count only** and must never be rendered as evidence or
used to name a document.

### `intent.kind`

`current` · `previous` · `timeline` · `approver` · `pending` · `preflight` ·
`check` · `search` · `dossier`

`intent.parser` is `rule` or `llm` — display it, it is part of the honesty story.

---

## `GET /health`

```json
{"ok": true, "records": 670, "claims": 240, "model": "gemini-3.5-flash-lite", "db": "corpus.db"}
```

## `GET /projects`

```json
{"projects": [{"project_id": "P001", "project_name": "Atlas checkout",
               "records": 34, "restricted": 0}]}
```

`restricted == records` means the project is invisible to Staff.

## `GET /questions`

Curated real questions grouped by intent — powers the suggestion chips.

```json
{"groups": [{"label": "Before I act", "why": "…",
             "items": [{"q": "…", "role": "Staff", "as_of": "2026-08-12", "intent": "preflight"}]}]}
```

## `GET /timeline/{project_id}?role=Staff&as_of=…`

```json
{"project_id": "P001", "verdict": "answer",
 "timeline": [{"at": "2026-08-08", "value": "Tuesday 10:00", "status": "Approved",
               "record_id": "D003", "reason": "customer acceptance criteria changed",
               "replaces": "Friday 18:00"}],
 "text": "…"}
```

## `GET /bench`

`{"summary": {...}, "rows": [...]}` — the scoreboard rendered in the demo.

## `GET /log?limit=20`

Last N rows of `query_log`: every question asked, verdict, citations, withheld
count and latency. This is the audit surface.

## `GET /`

Redirects to `/ui/` when the frontend is built; otherwise returns a JSON hint.

---

## Errors

| Status | When |
|---|---|
| `422` | request body fails Pydantic validation (e.g. unknown `role`) |
| `500` | only if the resolver raises; `answers.answer_question` catches and returns `abstain` instead, so this should never appear in a demo |

## Freeze rule

Before submission the shape above is frozen. Additive fields are acceptable
(the UI ignores unknown keys); renames and removals are not.
