# Project Overview — PS-01: The Missing Context

## The problem

A decision is made in one team. Three weeks later someone needs it — a new joiner,
an auditor, the person who has to change the release plan. The record contains the
approved answer, the value it replaced, a draft that was never adopted, an
alternative that was explicitly rejected, and messages that still quote the old
value. All of them share the same vocabulary.

A search box makes this worse, not better: the most similar sentence is usually
the stale or unapproved one, because people phrase questions the way they talk.

## The product

**conFluX** answers from a *claim ledger*: every record is parsed once into
`(project, attribute, value, status, timestamp, source)`, and a question is
resolved by filtering on access, then on time, then on authority. Every answer
carries its evidence, the value it replaced, the reason, and — deliberately — the
records it rejected.

## The questions it answers

| Question | Example |
|---|---|
| What is the approved value, and why did it change? | "What is the current approved release window for Atlas checkout, and why did it change?" |
| What was it before? | "What was the retention period before it changed?" |
| When did it change? | "When did the export format change for Reef alerts?" |
| Who approved it? | "Who approved the release window for Atlas checkout?" |
| What is not approved yet? | "What is still unapproved for Atlas checkout?" |
| Is anything about to bite me? | "Anything I should know before I act on Atlas checkout?" |
| Does what I'm writing contradict the record? | "I'm writing that the release window is Friday 18:00" |
| Where else is this setting used? | "Which projects use JSON for export format?" |
| Tell me everything about a project | "Tell me about Cedar onboarding" |

## What "correct" means here

Four outcomes, all legitimate:

- **answer** — one live approval, visible to the viewer, inside the as-of window.
- **uncertain** — evidence exists but nothing is approved, or two approvals disagree.
- **refuse** — the evidence sits above the viewer's access level.
- **abstain** — the record does not answer this.

`refuse` and `abstain` read identically to the user. A refusal that sounds
different from "not found" tells the asker that a record exists — an oracle, and
the exact failure this track tests.

## Status

Working, demoable, measured:

- 14/14 on the shipped practice queries, 0 unauthorized citations
- 47 tests, including a cross-role leak assertion and a secrets guard
- 20/20 projects return a different value either side of their revision

See `docs/EVALUATION.md` for the numbers and `docs/DECISIONS.md` for the trade-offs.

## Not claimed

- The jury's 16 unseen queries are unknown to us; no score is claimed on them.
- Rule extraction reaches 100% coverage *because* this corpus is templated.
- Access is role-level, because the workbook's `Access_Rules` is role-level.
- The rationale is quoted from the corpus; the system does not reason about motives.
