# The four words a judge will ask about

Plain answers, and exactly where each one lives in this repo. One of them we do
not use, on purpose.

---

## FastAPI — the front desk

**What it is:** a Python library for building web APIs. You write ordinary
functions; it turns them into HTTP endpoints, checks the inputs against types
you declare, and returns JSON.

**Why it is nice:** you do not hand-write routing, parsing or validation. A
function typed `def ask(req: AskRequest) -> dict` gives you a validated request
body, a 422 when the client sends nonsense, and interactive docs at `/docs`.

**In conFluX:** `src/conflux/api.py` — 32 routes behind one app. The same app
serves the JSON API *and* the React interface, so there is one origin, one
session cookie, and nothing to configure between them.

```
POST /ask          a question → an answer object
GET  /projects     what this viewer may see
GET  /search       retrieval only, no answer
POST /uploads      a workbook → records + claims
POST /auth/login   sets the session cookie
```

Legal note: FastAPI is the *plumbing*. It decides nothing about answers.

---

## BM25 — the index at the back of the book

**What it is:** the classic keyword-ranking formula. It scores how relevant a
document is to a query, using three intuitions:

1. a rare word is worth more than a common one (`idf`),
2. a document that uses the term often is more relevant (`tf`),
3. a very long document should not win just by being long (length norm).

**In conFluX:** `src/conflux/retrieve.py`, using SQLite's built-in FTS5 index
(`bm25(record_fts)`). No extra service, no extra dependency — the database is
the search engine.

**The twist that matters:** we do not trust the raw score. We multiply it by the
record's authority and demote anything that was superseded:

```sql
ORDER BY bm25(record_fts)
       * CASE status WHEN 'Approved' THEN 3.0 ... ELSE 0.5 END
       * CASE WHEN superseded THEN 0.3 ELSE 1.0 END
```

Without that, the most "relevant" record for *"what is the release window"* was
the superseded one — same words, wrong authority. With it, the approved decision
comes first.

---

## RAG — an open-book exam

**What it is:** Retrieval-Augmented Generation. Instead of asking a model from
memory, you:

1. **retrieve** a few relevant documents,
2. put them **in the prompt**,
3. let the model **write** the answer from those documents only.

The point is grounding: the model is answering an open-book exam, not a memory
test.

**In conFluX:** `src/conflux/rag.py`.

```
question ──▶ retrieve 12 records ──▶ prompt ──▶ model writes answer + cites
                                                      │
                                        every cite checked against
                                        the 12 records it was shown
```

Two rules we added:

- **Citations are verified.** If the model names a record it was not shown, the
  citation is dropped. A made-up source cannot reach the screen.
- **RAG is the second engine, not the first.** Decision questions are answered
  by the claim ledger with no model call at all. RAG only runs where the ledger
  genuinely has nothing — a free-text question, a relationship, an unusual
  phrasing.

That is why the answer object says which one ran: `mode: "ledger"` or
`mode: "rag"`.

---

## Vectors — the one we deliberately did not use

**What they are:** you turn text into a list of numbers (an "embedding") so that
sentences with similar *meaning* end up close together. "release window" and
"go-live date" would be near each other even with no words in common. A vector
database then finds the nearest ones.

**It is genuinely good for:** "find me things that mean the same as this",
across paraphrases, in messy prose.

**Why we did not use it here.** This task is not "find similar text". It is
"decide which of several similar records is authoritative, as of a date, for
this role". Every record that mentions the release window is *semantically
similar* — the approved one, the superseded one, the rumour, the rejected
alternative. Similarity is exactly the signal that cannot separate them; it
ranks them all the same and then coin-flips on the noise.

So we made the decision on things a vector cannot see: `status`, `ts`,
`supersedes`, and the access level. Retrieval (BM25) finds candidates; the
ledger decides. No embeddings, no vector database, and the whole thing runs in
one SQLite file with no external service.

**If a judge asks "did you use a vector database?"** the honest answer is:

> "No, deliberately. Our task isn't semantic similarity — every candidate is
> already similar. The decision depends on authority and time, which similarity
> cannot represent. We use lexical retrieval to find candidates and a
> deterministic ledger to decide, and that is why we can show you eight rejected
> records and say why each one lost."

---

## One sentence each

| Word | One line |
|---|---|
| **FastAPI** | the Python framework that turns our functions into the HTTP API |
| **BM25** | the keyword ranking that finds candidate records, re-weighted by authority |
| **RAG** | retrieval then generation: the model writes from records it was shown, never from memory |
| **Vectors** | meaning-similarity search — powerful, and the wrong tool for deciding which record is authoritative |
