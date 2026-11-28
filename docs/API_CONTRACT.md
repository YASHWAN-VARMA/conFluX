# API Contract

Senior 1 maintains this document. A change must be agreed with Junior 2 (the UI
consumer) and Senior 2 (the resolver), documented here, **then** implemented.

Base: `http://127.0.0.1:8000` · interactive docs at `/docs` · UI at `/ui/`

## Two ways in

| Path | Who | Company | Role |
|---|---|---|---|
| **public demo** — no cookie | judges, anyone | `demo` (seeded) | the `role` in the request body |
| **session** — `conflux_session` cookie | signed-in users | from the session | from the session; **the body's `role` is ignored** |

The demo tenant is read-only over HTTP: `/ask` works, `/uploads` does not.
Every tenant owns its identifiers — a company with slug `acme` stores `acme-P001`,
`acme-D003` — so no query can reach another tenant's rows.

---

## Auth

### `POST /auth/signup`
`{"company_name","name","email","password"}` → creates the company and its
**admin**, sets the session cookie. `400` on a duplicate email or a weak password.

### `POST /auth/login`
`{"email","password"}` → sets the session cookie. `401` on bad credentials.

### `POST /auth/logout` · `GET /auth/me`
`/auth/me` returns `{authenticated, user, company, team[]}`; without a session it
returns `{authenticated:false, demo:true}` so the UI can show the demo banner.

### `POST /auth/invite` *(admin only)*
`{"email","name","password","role"}` — role is `admin|manager|staff|external`.
`403` if the caller is not an admin of that company.

## Upload

### `POST /uploads` *(session, admin or manager)*
`multipart/form-data` with `file` = one `.xlsx` workbook with the sheets
`People, Projects, Documents, Messages, Tasks, Meetings`.
**Replaces that company's data.** Never touches another tenant.

```json
{"upload_id":"up_36e005eee2","filename":"PS01_Missing_Context.xlsx","status":"ok",
 "report":{"records":670,"projects":20,"people":30,"claims":240,
           "claims_by_rule":240,"claims_by_model":0,"model_calls":0,
           "coverage":{"documents":100,"documents_with_claim":100,"percent":100.0},
           "needs_review":[],"needs_review_count":0,"warnings":[]}}
```

`status` is `ok | partial | failed`. `partial` means some documents produced no
claim; they stay stored and citable but will not answer questions until reviewed.
`400` carries a human-readable reason (wrong sheets, unreadable file, prefix clash).

### `GET /uploads` — upload history for the session's company.

## Role preview *(admin only)*

`POST /ask` accepts `preview_role` (`External|Staff|Manager`). It is honoured **only**
when the session belongs to an admin, and ignored for every other role — the check is
`_principal()` on the server, not the UI. The response reports it back:

```json
{"principal": {"auth": "session", "role": "External", "preview_as": "External", ...}}
```

The role is never taken from the request for a signed-in user; it comes from the session.
The public demo has no session and runs read-only, defaulting to `Staff`.

## Team management *(admin only)*

| Route | Body | Notes |
|---|---|---|
| `POST /auth/invite` | `{email,role}` | returns a single-use link, valid 7 days |
| `GET /auth/invite/{token}` | — | preview: company, email, role — `410` if dead |
| `POST /auth/accept-invite` | `{token,name,password}` | sets the password, signs in |
| `PATCH /auth/users/{id}` | `{role}` | `400` if it would demote the last admin |
| `DELETE /auth/users/{id}` | — | `400` on yourself or the last admin |

Roles: `admin` · `manager` · `staff` · `external` → access gate
`Manager` · `Manager` · `Staff` · `External`.

```json
POST /auth/invite  {"email":"ravi@company.com","role":"manager"}
{
  "invite_id": "inv_619f052698", "email": "ravi@company.com", "role": "manager",
  "expires_in_days": 7, "emailed": false,
  "link": "https://…/ui/join?token=3vjkon3ws…",
  "note": "email is not configured, so here is the link to send yourself"
}
```

The raw token is never stored — only its SHA-256. Accepting is one-shot: a second
attempt returns `400`.

## Password reset

| Route | Body | Notes |
|---|---|---|
| `POST /auth/forgot` | `{email}` | **always** the same message, so it cannot enumerate accounts |
| `GET /auth/reset/{token}` | — | preview the email the link belongs to |
| `POST /auth/reset` | `{token,password}` | one-shot; also signs the user out everywhere |

```json
POST /auth/forgot {"email":"ravi@company.com"}
{"ok": true, "message": "Email is not configured in this build, so here is the reset link — a real deployment would email it.",
 "link": "https://…/ui/reset?token=Q-jZAqeC…"}
```

`link` is only present when SMTP is **not** configured. Set `SMTP_HOST`, `SMTP_PORT`,
`SMTP_USER`, `SMTP_PASS`, `MAIL_FROM` and the same endpoint emails it instead and
omits the link. Tokens expire after 60 minutes.

## Writing to the record

### `POST /records` *(session, admin/manager/staff)*
Add a meeting, document or message by hand.

```json
{"project_id":"acme-P001","kind":"meeting","title":"Ops review",
 "body":"Final revision: release window is Thursday 09:00, replacing Tuesday 10:00; reason: month-end finance freeze.",
 "status":"Ratified","visibility":"Internal"}
```

```json
{"record":{"record_id":"acme-N021","kind":"meeting","status":"Ratified"},
 "claims":[{"attribute":"release window","value":"Thursday 09:00","reason":"month-end finance freeze"}],
 "needs_review":false}
```

`kind` must be `document|meeting|message`, and `status` must be legal for that kind
(document: Approved/Draft/Reference/Unapproved, meeting: Ratified, message: Chatter).
The same extractor that reads the workbook reads this. **Supersession:** a claim that
says "replacing X" supersedes an earlier live claim carrying X, even if that claim
outranks it — so a new meeting can move an approved decision.

### `GET /review` · `POST /review/{id}` · `DELETE /review/{id}`
The queue of records that were stored but produced no claim.

```json
{"records":[{"record_id":"acme-N021","body":"…","status":"Ratified",
             "suggested_attribute":"retention question review",
             "suggested_value":"after the quarter closes"}]}
```

`POST /review/{id}` with `{attribute,value,reason?}` confirms a claim. The value must
appear in the record text — a claim the source does not support is rejected `400`.
`DELETE /review/{id}` says "no decision here" and drops it from the queue.

> **The model-proposal rule.** Anything a model extracts is stored as
> `suggested_*` on the review row and shown pre-filled to a human. It is never
> written to `claim`, so it can never answer a question before somebody confirms
> it. `claims_by_model` in an ingestion report is therefore always `0` by
> construction.

### `GET /search`
Retrieval on its own — related records for a question, no answer, no model call.
Access and as-of are applied inside the query, so nothing above the caller's
clearance is ever returned.

| Param | |
|---|---|
| `q` | 2–300 chars |
| `role` | default `Staff`; a signed-in caller's session role wins |
| `as_of` | ISO timestamp; only records at or before it |
| `project_id` | optional, and must belong to the caller's workspace |
| `k` | 1–20, default 8 |

```json
{"query": "release window atlas", "role": "Staff", "count": 4,
 "hits": [{"record_id": "D003", "kind": "document", "status": "Approved",
           "visibility": "Internal", "ts": "2026-08-08T00:00:00",
           "title": "Decision record v2", "body": "...", "snippet": "...",
           "project_name": "Atlas checkout", "superseded_by": null}]}
```

The score is deliberately not exposed: ranking is an implementation detail, the
snippet is the product. `POST /ask` remains the only route that answers.

### `GET /graph`
The decision map: claims as nodes, supersession as edges. Read-only, built from the
ledger, and filtered the same way as everything else.

```json
{"role": "Staff",
 "nodes": [{"id": "D003", "project_id": "P001", "project": "Atlas checkout",
            "attribute": "release window", "value": "Tuesday 10:00",
            "status": "Approved", "ts": "2026-08-08", "kind": "document",
            "reason": "customer acceptance criteria changed",
            "replaced_value": "Friday 18:00", "superseded": false}],
 "edges": [{"from": "D002", "to": "D003", "kind": "supersedes"}],
 "projects": [["P001", "Atlas checkout"]]}
```

An edge or a `superseded` flag appears only when **both** ends are visible, so the
picture never hints at a record the caller cannot read. `as_of` narrows the map.

## Retrieval and generation

`POST /ask` now has two engines, and the response says which one ran:

| `mode` | When | Meaning |
|---|---|---|
| `ledger` | the claim ledger has an authoritative value | deterministic; no model call |
| `rag` | the ledger abstains, retrieval finds evidence | model writes prose from those records |
| `extractive` | same, but the model is unreachable | the most relevant records are returned instead |

Every `cites` entry the model returns is checked against the records it was shown;
anything else is dropped. Retrieval itself is filtered by access and as-of **inside
the query**, so nothing above the viewer's clearance enters the candidate set.

### `GET /projects/{project_id}`
The project page: the project, its records, its claims and its decision timeline,
all access-filtered. Nothing above the viewer's level is counted or mentioned, so the
response cannot be used to detect that a hidden record exists.

```json
{"ok": true,
 "project": {"project_id": "P001", "project_name": "Atlas checkout"},
 "records": [{"record_id": "D003", "kind": "document", "status": "Approved", "...": "..."}],
 "claims":  [{"attribute": "release window", "value": "Tuesday 10:00", "status": "Approved"}],
 "timeline": [{"at": "2026-08-05", "value": "Friday 18:00", "status": "Approved"}],
 "timeline": []}
```

## Cost

### `GET /cost`
`{"usd":0.0,"calls":0,"remaining_usd":0.4,"budget_usd":0.4}` — the model spend
guard. The demo answers on templates, so this stays flat unless someone runs
`narrate` or an upload needs the model fallback.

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
  "cached": false,
  "principal": {"auth": "demo", "role": "Staff",
                "company": "Atlas (demo workspace)", "app_role": null}
}
```

### Verdict semantics — do not change these

| `verdict` | Meaning | UI treatment |
|---|---|---|
| `answer` | one live approval the viewer may see, inside the as-of window | green card |
| `uncertain` | evidence exists but nothing is approved, or approvals disagree | amber card, show the draft |
| `refuse` | evidence exists above the viewer's clearance | grey card, **same text as `abstain`** |
| `abstain` | nothing in the record answers this | grey card, add `ask_whom` |

`withheld` is **audit data and never leaves the server**: it is stripped by
`Answer.public_dict()` before the response is built, so /ask and /projects cannot
be used to detect hidden records. It is written to the query log and shown by the
CLI. The old `withheld` field was removed from the contract; if you are reading an
older copy, treat it as gone.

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

Curated real questions grouped by intent — powers the suggestion chips. Takes the
usual `role` / `preview_role` / session, and is filtered to projects the caller can
read, so it never advertises a project that would only answer with a refusal.
A caller who can read nothing gets `groups: []`.

```json
{"role": "Staff",
 "groups": [{"label": "Before I act", "why": "…",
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
