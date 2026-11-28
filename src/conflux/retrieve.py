"""Retrieval arm: rank the visible records by text relevance to a question.

The claim ledger decides *the answer*. This module finds *related context* the
ledger cannot slot (free-text questions, "what else mentions this"). It never
decides a value and never widens access:

  - tenant:  only the caller's company_id
  - access:  only visibilities the role may read (same ROLE_ALLOWED as /ask)
  - time:    only records written on or before the as-of date

Scoring is BM25 over title + body, stdlib only: no model call, no cost, no
network, deterministic. `Embedder` is the seam for a vector model later; with
none configured the lexical score is the whole score.
"""
from __future__ import annotations

import math
import re
import sqlite3
from collections import Counter
from typing import Protocol

from .config import ROLE_ALLOWED

_TOKEN = re.compile(r"[a-z0-9][a-z0-9:\-.]*[a-z0-9]|[a-z0-9]")
_STOP = frozenset(
    "a an and are as at be but by can did do does for from has have how i if in "
    "is it its me of on or our should so that the their there this to was we "
    "were what when where which who why will with you your about before after "
    "into than then them they over under".split())
K1, B = 1.5, 0.75
MAX_K = 20
AUTHORITATIVE = {"approved", "ratified"}


class Embedder(Protocol):
    """Optional: return a similarity in [0, 1] between query and a record's text."""

    def similarity(self, query: str, text: str) -> float: ...


def tokens(text: str) -> list[str]:
    return [t for t in _TOKEN.findall((text or "").lower()) if t not in _STOP]


def _as_of_cutoff(as_of: str | None) -> str | None:
    if not as_of:
        return None
    return as_of + "T23:59:59" if len(as_of) == 10 else as_of


def _snippet(body: str, q_terms: set[str], width: int = 220) -> str:
    body = " ".join((body or "").split())
    if len(body) <= width:
        return body
    low = body.lower()
    hits = [low.find(t) for t in q_terms if low.find(t) >= 0]
    start = max(0, (min(hits) if hits else 0) - 60)
    piece = body[start:start + width].strip()
    return ("…" if start else "") + piece + ("…" if start + width < len(body) else "")


def search(con: sqlite3.Connection, query: str, role: str, *,
           company_id: str = "demo", as_of: str | None = None,
           project_id: str | None = None, k: int = 8,
           embedder: Embedder | None = None) -> list[dict]:
    """Top-k visible records for `query`, best first. Empty if nothing matches."""
    q_terms = tokens(query)
    if not q_terms:
        return []
    k = max(1, min(int(k), MAX_K))
    allowed = ROLE_ALLOWED.get(role, set())
    if not allowed:
        return []

    sql = ("SELECT record_id, kind, project_id, ts, visibility, status, title, body "
           "FROM record WHERE company_id=? AND visibility IN (%s)"
           % ",".join("?" * len(allowed)))
    args: list = [company_id, *sorted(allowed)]
    cutoff = _as_of_cutoff(as_of)
    if cutoff:
        sql += " AND ts<=?"
        args.append(cutoff)
    if project_id:
        sql += " AND project_id=?"
        args.append(project_id)
    rows = con.execute(sql, args).fetchall()
    if not rows:
        return []

    docs = [tokens(f"{r['title'] or ''} {r['body'] or ''}") for r in rows]
    n = len(docs)
    avg = sum(len(d) for d in docs) / n or 1.0
    df: Counter[str] = Counter()
    for d in docs:
        df.update(set(d))
    uniq = set(q_terms)

    scored: list[tuple[float, int]] = []
    for i, d in enumerate(docs):
        tf = Counter(d)
        s = 0.0
        for t in uniq:
            f = tf.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * len(d) / avg))
        if s > 0:
            scored.append((s, i))
    if not scored:
        return []
    if embedder is not None:
        scored = [(s * (0.5 + embedder.similarity(query, f"{rows[i]['title']} {rows[i]['body']}")), i)
                  for s, i in scored]
    scored.sort(key=lambda x: (-x[0], rows[x[1]]["record_id"]))
    top = scored[0][0]

    out = []
    for s, i in scored[:k]:
        r = rows[i]
        out.append({
            "record_id": r["record_id"],
            "kind": r["kind"],
            "project_id": r["project_id"],
            "ts": r["ts"],
            "status": r["status"],
            "title": r["title"],
            "snippet": _snippet(r["body"], uniq),
            "score": round(s / top, 3),            # 1.0 = best match in this result set
            "authoritative": (r["status"] or "").lower() in AUTHORITATIVE,
        })
    return out
