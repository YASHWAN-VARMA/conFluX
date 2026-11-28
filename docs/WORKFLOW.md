# Workflow

## One-time setup

```bash
git clone https://github.com/YASHWAN-VARMA/conFluX.git
cd conFluX
make setup            # venv + dependencies, creates .env
# put the Gemini key in .env  (ask the integration lead; never commit it)
make ingest           # workbook -> data/corpus.db
make test             # 47 tests
make bench            # 14/14
make serve            # http://127.0.0.1:8000/ui/
```

Frontend hot reload: in a second terminal `cd web && npm install && npm run dev`
→ http://127.0.0.1:5173 (Vite proxies `/ask`, `/projects`, `/questions`,
`/health`, `/bench` to :8000). Production build: `make ui`, then `make serve`.

## Branches

`main` is protected in spirit: it must always run. Never push to it.

```bash
git switch main && git pull
git switch -c feature/<your-area>     # e.g. feature/answer-timeline
```

Suggested names, one per owner:

| Owner | Branch |
|---|---|
| Junior 1 | `feature/ui-shell` |
| Junior 2 | `feature/answer-card` |
| Senior 1 | `feature/api` |
| Senior 2 | `feature/resolution` |
| Senior 3 | `feature/qa-integration` |

## Before every commit

```bash
git status
git diff
make test          # must be green
make bench         # must still be 14/14, 0 leaks
```

Then commit only your files and open a pull request. The PR description is the
handoff checklist from `docs/TEAM_ASSIGNMENTS.md`.

## Rules that keep the build alive

1. **Contracts first.** Changing `Answer` means editing `src/conflux/schema.py`
   *and* `web/src/types.ts` *and* `docs/API_CONTRACT.md` in one PR.
2. **Schema changes bump `SCHEMA_VERSION`** in `ingest.py`, or an existing
   database will refuse to open mid-demo.
3. **No secrets.** `.env` is git-ignored; `tests/test_secrets.py` fails the build
   if a key-shaped string reaches the repo.
4. **No new dependency** without the integration lead's approval — every added
   package is a way the demo fails on someone else's laptop.
5. **The model never decides the answer.** See `AGENTS.md`.
6. Do not force-push or rewrite history.

## Making it public

The app is a stateful FastAPI + SQLite service, so it needs a real process and a
real disk. Vercel and other serverless hosts cannot run it: the filesystem is
read-only and ephemeral, which would erase every upload and account on each cold
start (Vercel's own documentation states this).

We use a tunnel instead, with a **permanent URL and no domain purchase**:

```bash
ngrok config add-authtoken <TOKEN>     # once, from dashboard.ngrok.com
make public                            # prints the permanent URL
```

The free ngrok plan assigns one dev domain (`<name>.ngrok-free.app`) that does
**not** change when the tunnel restarts. Two caveats to know before demoing:

1. Browser visits to a free ngrok domain show a one-time "Visit Site" interstitial.
   API calls are unaffected.
2. The laptop must stay awake and online for the URL to answer. `caffeinate -s`
   prevents sleep while plugged in.

If the laptop must be closed, a named Cloudflare tunnel on a domain you own is
the alternative — it has no interstitial, but needs a domain on Cloudflare.

## Submission checklist (Senior 3)

- [ ] `git clone` from scratch → `make setup && make ingest && make test` passes
- [ ] `make bench` prints 14/14 with 0 unauthorized citations
- [ ] `docs/EVALUATION.md` regenerated (`make report`)
- [ ] `CONTRIBUTORS.md` names and roles filled in
- [ ] Screenshots in `docs/img/` match the current UI
- [ ] Repo visibility set for the judges, and the submission link pasted in the form
- [ ] Demo rehearsed end to end on the presenting laptop, offline-capable
