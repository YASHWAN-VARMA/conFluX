# conFluX

**Your company already made the decision. conFluX finds the one that still counts.**

Built for **INNOVEDAM 2026**, track **PS-01 — "The Missing Context"**.

### ▶ [Try it live](https://amuser-eggbeater-evident.ngrok-free.dev)

No signup. No card. It runs on the organiser's own dataset.

*(First visit shows an ngrok "Visit Site" page once. Click it and you're in.)*

---

## The problem, in one story

It's Monday, 9:04am. **Priya left on Friday.**

She knew why the release window moved. She knew which document was real, and which
one was the version someone renamed `FINAL_v3_use-this-one`. Nobody else does.

The answer is written down in several places. Three of them disagree. And the loudest
one is the wrong one.

Your intranet picks the oldest. A chatbot invents a third. Your new joiner gives up
and asks in the group chat, where a fourth answer appears.

**Search finds what sounds right. conFluX finds what is true — and shows its working.**

---

## What it does

Ask a question like *"what is the approved release window for Atlas checkout, and
why did it change?"* and you get:

| | |
|---|---|
| **The answer** | `Tuesday 10:00` — not a paragraph. One value. |
| **What it replaced** | Friday 18:00, struck through |
| **Why** | customer acceptance criteria changed |
| **The proof** | the exact documents, with quotes and dates |
| **What it rejected** | the other 8 records, and why each one lost |
| **The history** | how that decision changed, record by record |

Every single claim points at a real record. You can check all of it.

---

## The four answers it's allowed to give

Most tools only know how to sound confident. This one is allowed to say no.

| Answer | Means |
|---|---|
| **Answered** | one approved record exists — here it is, with its evidence |
| **Unconfirmed** | something exists, but nothing is approved yet — don't rely on it |
| **Not available** | you may not be allowed to see it, or it may not exist |
| **Not in the record** | nothing supports this question |

The last one is the important one. **"I don't know" is a real answer**, not a failure.

---

## How it works (in plain words)

Think of it as three jobs done by three different things.

**1. A ledger keeps score.**
Every decision becomes one tidy line: *what* was decided, *which project*, *what
value*, *who approved it*, *when*, and *what it replaced*. Like a bank statement for
decisions.

**2. A judge picks the winner.**
When you ask a question, it checks — in this order — what you're allowed to see, how
far back in time you're asking, which record has the most authority, and which one
was replaced. Same question, same answer, every time. No guessing.

**3. A writer puts it in a sentence.**
Only at the end does an AI touch the words. It does not pick the answer, the status,
or what you're allowed to see. Those come from the database.

> The AI is the narrator, not the judge. That's the whole idea.

---

## Why you can trust it

- **The AI never chooses the answer.** It can write the sentence and read an
  unfamiliar question. The facts come from records and rules.
- **If the AI suggests something new, a human confirms it first.** It sits in a
  review queue until someone approves it. It can't sneak into an answer.
- **A refusal tells you nothing.** "Above your clearance" and "doesn't exist" come
  back as the *same sentence*, so nobody can use this thing to go fishing for
  secrets.
- **It shows what it threw away.** The draft, the rumour, the rejected alternative —
  all visible under the answer, with the reason each one lost.

---

## Use your own spreadsheet

Sign up and upload a workbook. It needs projects, and it needs documents or messages.
That's it.

We tested it against the organiser's own **stress-test variant**, which looks nothing
like the original:

| | organiser's file | the variant |
|---|---|---|
| tab names | `People`, `Projects`… | `Staff_Directory`, `Initiatives`, `Action_Items`… |
| record ids | `P001`, `D003` | `PRJ-101`, `REC-117` |
| confidentiality | 2 levels | 4 levels, different names |
| job titles | 3 roles | 4 roles, different names |

Both work. It reads the file, works out which column is which, reads the access rules
from the file itself, and answers straight away. **736 records, 98% read correctly,
no configuration.**

---

## Who sees what

You get a role when an admin invites you. You don't choose it, and you can't switch it.

| Role | Sees |
|---|---|
| **Admin** | everything, plus the team and uploads |
| **Manager** | internal and restricted records |
| **Staff** | internal records only |
| **External** | no internal records at all |

The check happens on the server, before any searching. Nothing you're not allowed to
see ever enters the room — so there's no way to leak it by accident.

---

## Also in there

- **Draft Guard** — paste a sentence you're about to send, and it tells you if it
  contradicts the record, before you send it.
- **Project pages** — open a project and see its decision, its history, and every
  record behind it.
- **Timeline** — how one decision changed over time.
- **History** — every question anyone asked, and what was decided.
- **Benchmark** — the organiser's 14 practice questions, scored live.

---

## Run it yourself

```bash
make setup     # one-time: virtualenv, dependencies, .env
make ingest    # load the demo dataset
make serve     # http://127.0.0.1:8000/ui/
```

You need Python 3.10+ and Node. That's it. No database server, no paid services, no
accounts. `make help` lists everything else (`bench`, `test`, `check`, `clean`).

**It works without the AI too.** Set `OFFLINE=1` and answers come from the records
directly, in slightly plainer sentences. The reasoning is identical.

---

## What's been checked

| | |
|---|---|
| Organiser's 14 practice questions | **14 / 14** |
| Values correct | **100%** |
| Reasons correct | **100%** |
| Unauthorised information leaked | **0** |
| Automated tests | **136 passing** |

Every number above is produced by running the code, not typed in by hand
(`make bench`, `make test`).

---

## Where the details live

For judges and engineers who want the real thing:

- [Technical detail](docs/TECHNICAL.md) — architecture, the two answer engines, the edge cases
- [API contract](docs/API_CONTRACT.md) — every endpoint and field
- [Database schema](docs/DATABASE_SCHEMA.md) — every table
- [Design decisions](docs/DECISIONS.md) — why it's built this way
- [Demo script](docs/DEMO_SCRIPT.md) — the 3-minute video, with a spatula

---

## Honest limits

- It answers **PS-01-shaped workbooks** — projects with documents, messages or
  meetings. It is not a general-purpose tool for any spreadsheet on earth.
- It reads English questions. It will not translate.
- The demo dataset is fictional, supplied by the organisers. Nothing here is real
  company data.
- Hosted on a free tier, so the first page load can be slow.

---

<sub>Built at INNOVEDAM 2026 · Vedam School of Technology, Pune · Track PS-01 "The Missing Context"</sub>
