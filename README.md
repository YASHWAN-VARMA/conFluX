# conFluX

**Your company already made the decision. conFluX finds the one that still counts.**

Built for **INNOVEDAM 2026**, track **PS-01 — "The Missing Context"**.

### ▶ [Try it live](https://amuser-eggbeater-evident.ngrok-free.dev)

No signup, no card. It runs on the organiser's own dataset.
*(First visit shows an ngrok "Visit Site" page once. Click it and you're in.)*

---

## The problem, in one story

It's Monday, 9:04am. **Priya left on Friday.**

She knew why the release window moved. She knew which document was real, and which one
was the version someone renamed `FINAL_v3_use-this-one`. Nobody else does.

The answer is written down in several places, and three of them disagree. The loudest
one is the wrong one.

Your intranet picks the oldest. A chatbot invents a third. Your new joiner gives up and
asks in the group chat, where a fourth answer appears.

**Search finds what sounds right. conFluX finds what is true — and shows its working.**

---

## Try it in two minutes

1. Open the live demo and click **Visit Site** on the ngrok page.
2. Ask: *"what is the current approved release window for Atlas checkout, and why did it change?"*
   You should get **Tuesday 10:00**, replacing Friday 18:00, with the reason and three citations.
3. Open **"why other information was not accepted"** — eight records that were considered
   and rejected, each with its status.
4. Ask *"how many days do the pilot notes mention for Beacon analytics?"* — **30 days**,
   answered from the message itself, flagged as retrieved rather than approved.
5. Ask about **Ember mobile** — a refusal with no value and no citations.

---

## What it does

| | |
|---|---|
| **The answer** | `Tuesday 10:00` — not a paragraph. One value. |
| **What it replaced** | Friday 18:00, struck through |
| **Why** | customer acceptance criteria changed |
| **The proof** | the exact records, with quotes and dates |
| **What it rejected** | the other 8 records, and why each one lost |
| **The history** | how that decision changed, record by record |

Every claim points at a real record. You can check all of it.

---

## The four answers it's allowed to give

Most tools only know how to sound confident. This one is allowed to say no.

| Answer | Means |
|---|---|
| **Answered** | one approved record exists — here it is, with its evidence |
| **Unconfirmed** | something exists, but nothing is approved yet — don't rely on it |
| **Not available** | you may not be allowed to see it, or it may not exist |
| **Not in the record** | nothing supports this question |

**"I don't know" is a real answer**, not a failure.

---

## How it works (in plain words)

Three jobs, done by three different things.

**1. A ledger keeps score.**
Every decision becomes one tidy line: *what* was decided, *which project*, *what value*,
*who approved it*, *when*, and *what it replaced*. Like a bank statement for decisions.

**2. A judge picks the winner.**
It checks — in this order — what you're allowed to see, how far back you're asking, which
record has the most authority, and which one was replaced. Same question, same answer,
every time.

**3. A writer puts it in a sentence.**
Only at the end does an AI touch the words. It does not pick the answer, the status, or
what you're allowed to see. Those come from the database.

> The AI is the narrator, not the judge.

---

## Why you can trust it

- **The AI never chooses the answer.** It can read an unfamiliar question and write the
  sentence. The facts come from records and rules.
- **If the AI suggests something new, a human confirms it first.** It waits in a review
  queue. It cannot sneak into an answer.
- **A refusal tells you nothing.** "Above your clearance" and "doesn't exist" return the
  *same sentence*, so nobody can fish for secrets.
- **It shows what it threw away.** The draft, the rumour, the rejected alternative — all
  visible under the answer, with the reason each one lost.

---

## Who sees what

You get a role when an admin invites you. You don't choose it, and you can't switch it.

| Role | Sees |
|---|---|
| **Admin** | everything, plus the team and uploads |
| **Manager** | internal and restricted records |
| **Staff** | internal records only |
| **External** | no internal records at all |

We tested this against the live demo with a fresh account per role: External and Staff are
refused on a restricted project, Manager is answered, and claiming a higher role in the
request body is ignored — **the server's session role always wins**. Full table:
[role-access test results](docs/TECHNICAL.md#role-access-test-results-live-demo-28-nov-2026).

---

## Use your own spreadsheet

Sign up, upload a workbook in **Workspace**, then invite your team with roles. The file
needs projects, and documents or messages. That's it.

It works on the organiser's own **stress-test variant**, which looks nothing like the
original:

| | organiser's file | the variant |
|---|---|---|
| tab names | `People`, `Projects`… | `Staff_Directory`, `Initiatives`, `Action_Items`… |
| record ids | `P001`, `D003` | `PRJ-101`, `REC-117` |
| confidentiality | 2 levels | 4 levels, different names |
| job titles | 3 roles | 4 roles, different names |

It reads the file, works out which column is which, takes the access rules from the file
itself, and answers immediately. **736 records, 98% read correctly, no configuration.**

---


## What's been tested

`make bench` scores the organiser's 14 practice questions and writes
[docs/EVALUATION.md](docs/EVALUATION.md): **14/14**, every value and reason correct,
**zero** unauthorised citations. `make test` runs the full suite.

This file deliberately does not quote a test count: it changes every day, and the
command is one line away. Every number in that report is produced by running the code.

---

## Run it yourself

```bash
git clone https://github.com/YASHWAN-VARMA/conFluX.git && cd conFluX
make setup     # virtualenv, dependencies, .env   (Python 3.10+)
make ingest    # load the demo dataset
make serve     # http://127.0.0.1:8000/ui/
```

No API key is needed to get correct answers — set `OFFLINE=1` and the model is never
called. There is no database server and no paid service. `make help` lists everything
(`bench`, `test`, `check`, `clean`, `dev`, `public`).

---

## Where the details live

- **[Technical detail](docs/TECHNICAL.md)** — architecture, the two answer engines, edge cases, full role-access results
- [API contract](docs/API_CONTRACT.md) — every endpoint and field (also live at `/docs`)
- [Database schema](docs/DATABASE_SCHEMA.md) — every table
- [Design decisions](docs/DECISIONS.md) — why it's built this way
- [Demo script](docs/DEMO_SCRIPT.md) — the 3-minute video, with a spatula

---

## Honest limits

- **Hiding a project's existence is not absolute.** An unknown project id and another
  workspace's id both return `404`, but naming a project id that exists inside *your own*
  workspace yet is above your clearance returns the ordinary refusal. That reveals only
  that the id exists — never its name or contents. Closing it fully would mean refusing
  uniformly on every surface, which is a contract change we did not make on demo day.
- **A question with no project named gets asked back.** If the evidence spans several
  projects, conFluX asks which one rather than letting the model pick. That is deliberate,
  but it means very broad questions need one more turn.
- It answers **PS-01-shaped workbooks** — projects with documents, messages or meetings.
  Not any spreadsheet on earth.
- It reads English questions. It will not translate.
- A brand-new workspace is empty until you upload a workbook, so it answers "not in the
  record" until then.
- The dataset is fictional, supplied by the organisers.
- Hosted on a free tier: the first page load can be slow.

---

<sub>Built at INNOVEDAM 2026 · Vedam School of Technology, Pune · Track PS-01 "The Missing Context"</sub>
