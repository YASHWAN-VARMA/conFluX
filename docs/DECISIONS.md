# Design decisions

Written as we went, because "explain your trade-offs" is 5 marks and a decision you cannot
remember is a decision you cannot defend.

---

## 1. A claim ledger, not retrieval-then-generate

**Chosen:** extract `(project, attribute, value, status, supersedes, reason)` from the corpus once
at ingest, then answer by resolving claims.

**Rejected:** embed the 670 records, retrieve the top-k chunks, ask a model to answer.

**Why.** The corpus is built to defeat similarity search. For *"what is the approved release window
for Atlas checkout?"* the three competing strings are:

- `D003` approved: "release window is Tuesday 10:00, replacing Friday 18:00" ← the answer
- `D002` approved-then-superseded: "release window approved as Friday 18:00" ← stale
- `M010` chatter: "Pilot notes mention Friday 18:00; check the approved decision" ← stale, in a message

`M010` is lexically *closer* to the question than `D003` is, because questions are phrased the way
people talk. Any similarity-ranked system retrieves the stale value first, and a generator asked to
"answer from the context" will faithfully report it. Status is not a property of a chunk; it is a
column. So we made it a column.

**Cost.** ~250 lines of extraction + resolution, and a schema that must be adapted if the organiser
changes the sentence templates.

---

## 2. SQLite and hand-written SQL, not a vector database

**Chosen:** one SQLite file, indexed `(project_id, attribute, status, ts)`.

**Rejected:** Chroma / LanceDB / pgvector / Neo4j.

**Why.** After extraction the answerable content is 240 rows. The query is three equality filters
and an `ORDER BY ts`. A vector store would add a service, an index-build step, a dimension
mismatch risk at 2 a.m., and would answer the wrong question (nearest text, not most authoritative
claim). The 670 raw records are still in the `record` table, so a retrieval layer can be added
without a migration — it simply is not what decides the answer.

---

## 3. Rule extraction first, model extraction second

**Chosen:** anchored patterns over a closed attribute vocabulary, with a verbatim quote required per
claim.

**Why.** Measured coverage on the shipped workbook: **100 of 100 documents, 20 of 20 meetings**. A
model extractor at that coverage would cost tokens, add latency, introduce nondeterminism, and be
undebuggable when one record is wrong. The rule extractor reports its own coverage
(`rule_coverage_pct`) every ingest, so a regression is visible rather than silent.

**Honest limit.** The corpus sentences are regular. On messier prose the rules would miss more and
the LLM path would carry the load — that path exists (`extract.py` → `nlu.py`), is validated
against the same closed vocabulary, and is *unexercised on this data*. We say so in the README
rather than implying we solved general extraction.

---

## 4. The model is not allowed to decide the answer

**Chosen:** deterministic resolver; model used for (a) intent fallback on free-form questions and
(b) optional prose rewriting.

**Why.** Two reasons, one scored and one practical.

- *Scored:* the answer must be reproducible when a judge re-runs it. A model that changes its mind
  between runs is an unforced failure in a benchmark that runs unseen queries live.
- *Practical:* every guard we would need — did it cite the right record, did it invent a number, did
  it read the draft as approved — is a check we can *skip* if the model never made the choice.

**The guards that do exist**, because the model still speaks:
- intent replies are validated against the database's project/attribute sets; a hallucinated
  project id is dropped and the rule parser's result is used instead;
- narrative rewriting is rejected outright if it introduces a number, date or record id that is not
  in the fact sheet (`nlu._numbers`).

**Cost.** Answers read a little more mechanically than a free-form generation. The template output
is quoted in the README; a judge can see exactly what we traded for determinism.

---

## 5. `refuse` and `abstain` are indistinguishable to the viewer

**Chosen:** one sentence for both. The difference is a `verdict` field and an audit row.

**Why.** If "no access" sounds different from "no such record", the refusal itself becomes an
oracle: it confirms the record exists. That is an existence leak, and it is the failure mode this
track is specifically testing.

**What we kept instead:** the withheld *count* is recorded for audit and shown in the trace, never
in the answer text. Aggregate volume is auditable; identity is not disclosed.

---

## 6. Filter before scoring, never after

**Chosen:** the access gate removes records from the working set before any ranking; no record above
the viewer's clearance ever reaches the resolver's candidate list.

**Why.** Post-filtering shows up as an oddly short answer and a lower-confidence badge — a tell that
something was removed. Pre-filtering makes an unauthorized answer impossible to construct rather
than merely unlikely. `tests/test_auth.py` asserts it for every role × every project.

---

## 7. Metadata in the workbook is treated as the specification

**Chosen:** `Access_Rules` defines roles verbatim (External → none, Staff → Internal,
Manager → Internal + Restricted). `status` defines authority. `supersedes_doc` defines the chain.

**Why.** These are the organiser's own policy fields. Inventing a richer model (per-person ACLs,
severity tiers, propagation rules) would look sophisticated and score worse, because the jury key
was almost certainly built from the sheet.

**Consequence we accepted:** `External` sees nothing at all, so those queries are always refusals.
That is what the sheet says. If it is not what the organiser meant, it is a one-line change in
`config.ROLE_ALLOWED`.

---

## 8. Template prose by default, model narration on request

**Chosen:** `--narrate template` (default) or `--narrate llm`.

**Why.** Templates always work, cost nothing, and are byte-identical across runs — which matters
when the demo is replayed. The model is strictly an improvement in fluency: with `OFFLINE=1` the
answers are unchanged and only the wording degrades. That is a sentence we can say to a judge and
demonstrate live by unplugging the network.

---

## 9. Why `gemini-3.5-flash-lite`

Measured on this machine, same JSON prompt: `gemini-3.5-flash-lite` **1.23 s**,
`gemini-3.5-flash` 7.31 s, `gemini-3.8-flash` 503, `gemini-flash-latest` timed out,
and `gemini-2.5-flash` is retired for new keys. Free tier covers this workload many times over
(~400 calls for the whole event), and every reply is cached to disk so the demo cannot fail on wifi.

---

## 10. No frontend yet

Deliberately deferred. The API returns the whole answer object, so a UI is a rendering exercise, not
an architecture one. The JSON is the contract; `/docs` gives a usable interactive surface in the
meantime.

---

## What we would do with more time

1. **Retrieval arm for the free-text questions** the claim ledger cannot slot — "summarise what
   happened on Cedar onboarding" has no attribute and no value. Claims answer *fact* questions; this
   would cover *narrative* ones.
2. **Per-person access**, if the organiser's real ACL model has more than three roles.
3. **A contradiction detector across projects** — same attribute, same value from two records that
   disagree on date — currently only handled when the disagreement is inside one project.
4. **Question-type router** so "who approved this?" and "when did it change?" get first-class
   answers instead of falling through to the attribute-mismatch path.
