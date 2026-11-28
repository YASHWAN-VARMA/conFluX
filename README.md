# conFluX

**PS-01 · The Missing Context · INNOVEDAM 2026**

### [▶ Open the live demo](https://amuser-eggbeater-evident.ngrok-free.dev)

The landing page opens the read-only demo workspace on the organiser's dataset. Creating
your own company is a separate signup: the first user becomes its admin and invites everyone
else with a role. The first visit shows an ngrok interstitial once; click **Visit Site**.

**Contents:** [Quick start](#quick-start) · [Try the demo](#try-the-demo-in-two-minutes) ·
[Results](#results) · [Architecture](#architecture) · [Access control](#access-control) ·
[Role-access test results](#role-access-test-results-live-demo-28-nov-2026) ·
[Interface](#the-interface) · [API](#api-at-a-glance) · [Run it](#run-it) ·
[Layout](#layout) · [What is not claimed](#what-is-not-claimed)

> A question like *"what is the current approved release window for Atlas checkout, and
> why did it change?"* has a correct answer in the record — and three wrong ones that are
> easier to find. The approved decision, the value it replaced, and an alternative that was
> explicitly rejected all share the same vocabulary. Similarity search cannot tell them apart.

This system answers from a **claim ledger** instead of from retrieved text. Retrieval finds evidence;
authority and time decide the answer; a model only writes the sentence.

```
$ python -m conflux ask "What is the current approved release window for Atlas checkout, and why did it change?" --role Staff --as-of 2026-08-12

  APPROVED ANSWER
  The current approved release window for Atlas checkout is Tuesday 10:00.
  It changed from Friday 18:00 because customer acceptance criteria changed.

  evidence
    D003  Approved  current   "Final revision: release window is Tuesday 10:00, replacing Friday 18:00; reason: …"
    D002  Approved  previous  "release window approved as Friday 18:00 for the initial pilot."
    N001  Ratified  rationale "Review of Atlas checkout: customer acceptance criteria changed. The manager confirmed …"

  considered and rejected (8)
    D001  Draft      Friday 18:00
    D004  Unapproved Friday 20:00
    M011  Chatter    Friday 20:00

  as-of 2026-08-12 · role Staff · confidence 1.00 · 0 ms · parser rule
```

Showing what was **rejected** is the point. A demo that only shows the right answer proves nothing.

---

## Quick start

```bash
git clone https://github.com/YASHWAN-VARMA/conFluX.git && cd conFluX
make setup      # venv + dependencies + .env  (Python 3.10+)
make ingest     # workbook -> data/corpus.db
make ask Q="What is the current approved release window for Atlas checkout, and why did it change?" ROLE=Staff
```

No API key is needed to get correct answers: set `OFFLINE=1` in `.env` and the model is never
called. For the web interface, `make serve` builds it with npm and serves it on
http://127.0.0.1:8000/ui/. More commands are under [Run it](#run-it).

## Try the demo in two minutes

1. Open the live demo and click **Visit Site** on the ngrok page.
2. Ask: *what is the current approved release window for Atlas checkout, and why did it change?*
   Expect **Tuesday 10:00**, replacing Friday 18:00, with evidence D003, D002, N001 and a panel of
   rejected records.
3. Open the **rejected** panel and the **timeline**. Both show records that were considered and
   not used.
4. Ask the same question as an **External** viewer (`--role External` on the CLI, or `role` in the `/ask` body on the demo workspace). The answer is a refusal with no value and no
   citations. The wording is identical to "nothing recorded".
5. Ask about **Ember mobile** as Staff (refused) and as Manager (answered), the same way. See
   [Role-access test results](#role-access-test-results-live-demo-28-nov-2026).
6. To use your own data, sign up to create a company, upload a workbook in **Workspace**, and
   invite teammates with a role.

---

## Read first

| Document | What it covers |
|---|---|
| [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) | the problem, the questions it answers, what "correct" means |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | the five layers, the resolution order, the model boundary |
| [docs/API_CONTRACT.md](docs/API_CONTRACT.md) | every endpoint and the `Answer` object |
| [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) | the SQLite tables and the authority/access model |
| [docs/DECISIONS.md](docs/DECISIONS.md) | why a claim ledger, why SQLite, why the model is not allowed to answer |
| [docs/EVALUATION.md](docs/EVALUATION.md) | the scoreboard, regenerated from the code |
| [docs/TEAM_ASSIGNMENTS.md](docs/TEAM_ASSIGNMENTS.md) · [docs/WORKFLOW.md](docs/WORKFLOW.md) | who owns what, and how we work |
| [AGENTS.md](AGENTS.md) | the rules for every contributor and AI agent on this repo |

## Results

`python -m conflux bench` — all 14 shipped practice queries, scored per axis:

| | |
|---|---|
| Weighted score | **1.000** |
| Verdict accuracy | **100%** (12 answered, 2 refused) |
| Value accuracy | **100%** |
| Previous-value accuracy | **100%** |
| Rationale F1 | **1.00** |
| Evidence score | **1.00** |
| Unauthorized citations | **0** |
| Latency | **p50 < 1 ms**, max 8 ms |

Plus an as-of regression sweep: every one of the **20 projects** returns a different value either
side of its revision, and both values match the earlier and later approval. See
[docs/EVALUATION.md](docs/EVALUATION.md), regenerated by `bench --report`.

**How the key was made:** by reading the workbook directly, before the resolver existed — not by
recording the system's own output. [bench/keys.json](bench/keys.json) documents this.

---

## Architecture

```
 workbook ──▶ ingest ──▶ ┌──────────────┐
                         │  records     │  670 rows: documents, messages, tasks, meetings
                         │  claims      │  240 structured assertions
                         └──────┬───────┘
                                │
 question ──▶ intent ──▶ ┌──────▼───────────────────────────────────────┐
   (rule, LLM fallback)  │ 1 access gate   role → allowed visibility     │
                         │ 2 time gate     only records with ts ≤ as_of  │
                         │ 3 authority     Approved > Ratified >         │
                         │                 Reference > Draft > Unapproved│
                         │ 4 supersession  what did the value replace?   │
                         │ 5 dispute       two live approvals that differ│
                         │ 6 verdict       answer|uncertain|refuse|abstain│
                         └──────┬───────────────────────────────────────┘
                                │
                         answer object ──▶ CLI · HTTP API · web UI
                         {value, previous_value, reason, citations[],
                          rejected[], withheld{}, confidence, verdict}
```

**The rule the whole design follows:** the determinism lives in steps 1–6; the model lives in intent
parsing (*fallback only*) and in the optional prose rewrite. **Nothing a model says can change what
the answer is.**

### Why a claim ledger

The corpus has 240 assertions hiding in 670 free-text rows, but only ~30 of them are decisions
around which a question could be asked. Extracting `(project, attribute, value, status, supersedes,
reason)` once at ingest time turns "which of these twelve similar sentences is authoritative?" into
a single indexed lookup with a deterministic sort order.

Extraction is **100% rule-based on the shipped corpus** (`rule_coverage_pct: 100.0`) — anchored
patterns over a closed attribute vocabulary, every value carrying a verbatim source span. The LLM
extraction path exists for phrasings the rules miss and reports when it fires, so "the rules covered
everything" is a measurement, not a claim.

### The four verdicts

| Verdict | When | What the viewer sees |
|---|---|---|
| `answer` | one live approval, visible, in the as-of window | green card: value, what it replaced, why, citations |
| `uncertain` | evidence exists but nothing is approved yet | amber card quoting the draft, explicitly not to be relied on |
| `refuse` | evidence exists above the viewer's clearance | **identical wording** to `abstain`; count logged for audit only |
| `abstain` | nothing in the record answers this | same wording, plus the attribute the records actually cover |

`refuse` and `abstain` are deliberately indistinguishable from the answer text. Revealing *why* you
cannot answer would leak the existence of a restricted record.

---

## Access control

Straight from the workbook's `Access_Rules` sheet:

| Role | May see | Consequence in this corpus |
|---|---|---|
| External | *(none)* | every query refused |
| Staff | Internal | P005 / P010 / P015 / P020 (fully Restricted) refused |
| Manager | Internal + Restricted | sees all 20 projects |

Filtering happens **before** scoring, not after: no restricted record ever enters the working set,
so there is no post-filter leak and no "shortened answer" tell. A test asserts this across every
role × every project (`tests/test_auth.py`).

---

## Two engines, one answer object

The brief calls the advanced tier "hybrid retrieval". This is it, made explicit:

| Mode | When it runs | What decides the answer |
|---|---|---|
| **ledger** | the question is about a decision and the ledger has it | the claim ledger — deterministic, no model call |
| **rag** | the ledger abstains, retrieval finds evidence | the model writes prose from the retrieved records |
| **extractive** | same, but the model is unreachable | the records themselves, ranked |

`/ask` reports which one ran in `mode`, and the UI shows it as a badge, so a
judge can see when the model is being used and when it is not. Every citation the
model returns is checked against the records it was shown — an invented id is
dropped before it can reach the screen.

**The ledger is not optional.** Retrieval cannot out-vote it: BM25 ranking is
multiplied by authority and demoted for anything another record supersedes, so the
approved decision outranks the message that merely repeats the old one.

## Any workbook, not just ours

Uploads used to require six exact sheet names and twelve exact column names. The
organiser's stress-test variant — `Staff_Directory`, `Initiatives`, `Action_Items`,
`record_id`/`initiative_id`/`lifecycle_status`/`access_level`/`replaces_record_id` —
failed on the first line.

`schema_map.py` resolves sheets and columns by alias, reports exactly what it mapped
(`Staff_Directory → people`, `full_name → name`), seeds the tenant's access matrix
from an `Access_Rules` sheet when one exists, and falls back to a structural
extractor for wording it has never seen. Nothing is guessed silently.

| | organiser corpus | variant v2 |
|---|---|---|
| sheets | 6 canonical | `Staff_Directory`, `Initiatives`, `Action_Items` … |
| ids | `P001` / `D003` | `PRJ-101` / `REC-117` |
| levels | Internal, Restricted | Public, Internal, Confidential, Restricted |
| roles | External, Staff, Manager | External, Contributor, Lead, Executive |
| ingestion | 670 records, 240 claims | **736 records, 146 claims, 98% coverage** |
| answering | 14/14 benchmark | its own questions: retention 365 (was 180), rotation 30 (was 90) |

## Answering from a named source

"The pilot notes" is not a synonym for "the approved value". Asking *"how many days
do the pilot notes mention for Beacon analytics"* used to return the approved 90
days; the notes say 30. The question now routes to retrieval, searches the phrase
the reader used, and answers from that record with its status attached:

| asked | answered from | result |
|---|---|---|
| `how many days do the pilot notes mention` | M027, M035, M043 | **30 days** |
| `what is the approved retention period` | D008, D007, N002 | **90 days** (ledger) |

## Choosing the right project



"i want beacon not atlas" used to answer about **Atlas**: project matching returned
the first project whose first word appeared anywhere in the sentence. It now scores
candidates (exact name > all words > distinctive word > near-identical spelling),
honours negation and its own clause, and refuses to choose when two projects are
named:

| question | before | now |
|---|---|---|
| `i want beacon not atlas` | Atlas (wrong, confident) | Beacon, Atlas excluded |
| `instead of ember mobile, what about cedar onboarding?` | Ember | Cedar, Ember excluded |
| `compare atlas and beacon` | Atlas | *"That could be more than one project…"* |
| `what is the release window?` | Atlas | *"I couldn't identify which project…"* |

## The interface

`make serve` → **http://127.0.0.1:8000/ui/**

![The landing page](docs/img/landing.png)

The landing page is a product page, not a search box: what the problem is, how the
resolver works, and the four verdicts it is allowed to return. **Open the live demo**
opens the read-only demo workspace on the organiser's dataset. Signing up creates your own company, with you as its admin; everyone else joins by invite.

![An answered question](docs/img/answer.png)

Three things it does that a chat box cannot:

**It shows what it rejected.** The eight records carrying a different value — the draft,
the unapproved alternative, the messages still quoting the old release window — sit in a
collapsible panel under the answer. A similarity search would have ranked several of them
above the correct document.

**It shows the decision changing.** The timeline under every answer is the supersession
chain itself: draft, approved, superseded, ratified, rejected — each one a record.

**The draft guard.** Type a sentence you are about to write into a document and it is
checked against the record before it ships. This is the inverse of search.

![A contradiction caught](docs/img/check.png)

## Roles, and who can see what

A role is assigned **when an admin invites someone**, not chosen in the UI. There is no
role switcher: an external viewer sees what an external viewer sees, on the server, for
every request. The demo runs read-only as **Staff**.

An **admin** may preview another role's view — that is a server-side check
(`preview_role` is honoured only for an admin session and ignored for everyone else), and
the control does not exist for any other role.

![A refusal](docs/img/refuse.png)

## After you sign in

Signing in lands on **Home**, which states who you are, what your workspace contains, and
gives you one obvious button into it.

![Home](docs/img/home.png)

**Workspace** is where the product work happens — upload a workbook, add a meeting by
hand, clear the review queue, invite the team. Passwords are scrypt-hashed, invitations
are single-use links, and a reset signs you out everywhere.

![Workspace](docs/img/workspace.png)

![Sign in](docs/img/login.png)

Views are deep-linkable, so a demo can be scripted:
`/ui/app?q=<question>&as_of=2026-08-24`

## Make it public

```bash
ngrok config add-authtoken <TOKEN>   # once — free account, no card, no domain
make public
```

That prints a permanent URL — ours is
**https://amuser-eggbeater-evident.ngrok-free.dev** — which survives restarts and
reboots of the tunnel. The free plan shows a one-time "Visit Site" interstitial on
the first browser visit; the app's own API calls carry the opt-out header, so
nothing breaks after that click.
A serverless host (Vercel, Netlify) cannot run this app: SQLite needs a disk, and
serverless filesystems are read-only and ephemeral — every upload would vanish.
See [docs/WORKFLOW.md](docs/WORKFLOW.md) for the caveats.

## Role-access test results (live demo, 28 Nov 2026)

Tested against the public demo with one fresh account per role (admin invites each role, invitee sets a password through the single-use link). Demo credentials are not published here; they are held privately by the team.

| Check | External | Staff | Manager |
|---|---|---|---|
| Sign up, invite, accept, login | pass | pass | pass |
| Session role reported by server | External | Staff | Manager |
| Atlas checkout release window (Internal) | refuse | answer: Tuesday 10:00, was Friday 18:00 (D003, D002, N001) | answer: same |
| Ember mobile (fully Restricted) | refuse | refuse | answer: 24-hour coverage, was business hours (D023, D022, N005) |
| Claiming a higher role in the request body while logged in | ignored (server role wins) | ignored | n/a |

What this shows:
- Access is decided on the server from the session role. A body-supplied `role` cannot raise a logged-in user's access.
- External never receives a value or citation. Staff is blocked from Restricted projects. Manager sees everything.
- Refusal wording is the same as the "nothing recorded" wording, so a restricted record's existence is not revealed.

Caveat: a newly signed-up company starts with an empty workspace, so its users get "abstain" on every question until a workbook is uploaded. The seeded organiser dataset is served by the demo workspace, where the role is set per request.

## API at a glance

Full contract: [docs/API_CONTRACT.md](docs/API_CONTRACT.md). Interactive docs at `/docs` when
the server runs.

| Area | Endpoints |
|---|---|
| Ask | `POST /ask`, `GET /questions`, `GET /projects`, `GET /projects/{id}`, `GET /timeline/{id}` |
| Accounts | `POST /auth/signup`, `/auth/login`, `/auth/logout`, `GET /auth/me`, `POST /auth/invite`, `/auth/accept-invite`, `/auth/forgot`, `/auth/reset` |
| Workspace | `POST /uploads`, `GET /uploads`, `POST /records`, `GET /review`, `POST /review/{id}` |
| Status | `GET /health`, `GET /bench`, `GET /log`, `GET /cost` |

## Run it

```bash
make setup          # venv + deps + .env
make ingest         # workbook → data/corpus.db  (~1 s)
make test           # 125 test functions, 20 files
make bench          # scoreboard
make ui             # build the React interface (needs Node and npm)
make serve          # http://127.0.0.1:8000/ui/   (API docs at /docs)
make ask Q="What is the current approved retry limit for Delta support, and why did it change?" ROLE=Staff
make report         # bench + regenerate docs/EVALUATION.md
make dev            # interface hot reload on :5173 (run `make serve` too)
make clean          # remove generated data (keeps .env and corpus)
```

`make help` lists every target. `make ask` also takes `ASOF=YYYY-MM-DD`.

`make check` prints configuration with the key masked, plus data and cache state.

### The model is optional

Everything above runs with no network. `OFFLINE=1` disables the model entirely; answers stay
correct and only the wording becomes the template. Every model reply is cached to
`data/llm_cache.jsonl`, so a demo replays from disk.

Free-tier Gemini (`gemini-3.5-flash-lite`, ~1.2 s). Configured only through `.env`.

---

## Layout

```
src/conflux/
  config.py    paths, roles, authority ranks — the policy, in one screen
  schema.py    Record, Claim, Answer, Citation, Verdict
  ingest.py    workbook → SQLite (the only file that knows the spreadsheet)
  extract.py   record text → claims (patterns + coverage report)
  resolve.py   access → time → authority → supersession → verdict
  nlu.py       the two model touchpoints, both guarded
  llm.py       one client, retries across models, disk cache, masked key
  bench.py     scoring + the as-of regression sweep
  cli.py       ingest · ask · bench · check · serve
  intent.py    question -> intent (rules first)
  answers.py   intent -> answer, one function per question type
  pipeline.py  workbook in, working memory out
  schema_map.py  alias-based sheet and column mapping for other workbooks
  retrieve.py  BM25 retrieval, access-filtered before scoring
  rag.py       grounded generation for questions the ledger abstains on
  auth.py      accounts, companies, sessions, invites (standard library only)
  compose.py   composer and review queue for adding records by hand
  mail.py      optional email
  samples.py   sample questions shown in the UI
  api.py       FastAPI: /ask, auth, uploads, review queue, and the built UI at /ui/
tests/         125 test functions in 20 files: data, extraction, verdicts, as-of, access, secrets
bench/keys.json  hand-written expectations for the 14 practice queries
web/           React + Vite interface (built into web/dist by `make ui`)
docs/          architecture, API contract, schema, decisions, evaluation, demo script
scripts/       public.sh (permanent public URL through ngrok)
```

---

## Where AI is used, and where it is forbidden

| Stage | Owner | Guard |
|---|---|---|
| Question → intent + project/attribute/as_of | rules, **LLM only as fallback** | reply validated against the database's closed sets; a hallucinated project is impossible |
| Displayed value | **deterministic resolver** | model never sees the choice |
| Authority status | **a column in the database** | never inferred from tone |
| Access decision | **code** | never a prompt |
| Supersession | **explicit link + replaced value** | never a similarity threshold |
| Final sentence | template, optional LLM rewrite | rewrite is rejected if it introduces a number, date or record id not in the fact sheet |

---

## Relationship to the original starter plan

This repository began as a five-person starter kit that proposed **Node.js +
Express + MongoDB** with a `frontend/ backend/ document-processing/ ai-retrieval/`
split. That plan is superseded, and the reasoning is in
[docs/DECISIONS.md](docs/DECISIONS.md): the judged dataset is a workbook whose
answer is determined by a record's **status** and **timestamp**, not by how
similar its text is to the question. A retrieval-first design loses most of the
track's marks on this corpus.

The team structure survived the change — the same five roles now own Python and
React files. [docs/TEAM_ASSIGNMENTS.md](docs/TEAM_ASSIGNMENTS.md) has the current
boundaries. The original documents remain readable on the `archive/team-blueprint`
branch:

```bash
git show archive/team-blueprint:docs/ARCHITECTURE.md
```

## What is not claimed

- **The 14 practice queries are the only labelled data.** The jury's 16 unseen queries are unknown
  to us; the architecture generalises by project and attribute, but we cannot report a number on
  them.
- **The corpus is templated.** Rule extraction reaches 100% here partly because the sentences are
  regular. On messier prose the LLM extraction path would carry more weight and the measured
  coverage would drop — that path is built but unexercised on this data.
- **Access is role-level, not person-level.** The workbook ships three role rules and no per-person
  ACLs. We model exactly that; we do not invent per-user permissions.
- **`External` sees nothing** because `Access_Rules` gives it no allowed visibility. We refuse
  rather than guess that it should see something.
- **The rationale is quoted, not reasoned about.** "Why did it change" is answered from the
  `reason:` field of the superseding record and cross-checked against the meeting minutes. If the
  corpus did not state a reason, the system would not invent one.
- **Tasks are evidence, not decisions.** They link to the record they came from but never source an
  answer.

---

## Security

- The API key lives only in `.env` (mode `600`, git-ignored). It is read once and never printed —
  `make check` prints the key masked to `••••••••` plus its length.
- `tests/test_secrets.py` fails the build if a key-shaped string appears anywhere outside `.env`,
  if `.env` is not ignored, or if its permissions widen.
- The repo contains no other secrets: no tokens, no cookies, no personal data. The corpus is the
  organiser-supplied synthetic workbook.
- **Rotate the key after the event.** It was pasted into a chat transcript during development.
