"""Retrieval: BM25 over the record corpus, filtered before anything else.

This is the half of the system the brief calls "context retrieval" and
"hybrid retrieval". The claim ledger answers *decision* questions exactly;
retrieval answers everything else — relationships, narrative, "does anything
mention this", and questions whose wording we did not anticipate.

Two rules, both enforced here and not in the UI:

1. **Filter first.** Access and as-of are applied inside the query, so a record
   above the viewer's clearance never enters the candidate set. There is no
   post-filter to leak through.
2. **FTS is untrusted input.** The question is tokenised down to words; no FTS
   operator ever reaches the query string.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Any

from .config import ROLE_ALLOWED

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "do",
    "does", "did", "what", "which", "who", "whom", "whose", "when", "where",
    "why", "how", "i", "we", "you", "they", "it", "this", "that", "these",
    "those", "of", "for", "to", "in", "on", "at", "by", "with", "about", "and",
    "or", "not", "no", "but", "if", "then", "than", "so", "as", "from", "any",
    "all", "can", "could", "should", "would", "will", "shall", "may", "might",
    "me", "my", "our", "your", "there", "here", "have", "has", "had", "want",
    "need", "please", "tell", "give", "show", "find", "get", "know", "think",
    "still", "current", "currently", "now", "today", "record", "records",
}


def allowed_levels(con: sqlite3.Connection, company_id: str, role: str) -> set[str]:
    """What this viewer may see, as data.

    An unrecognised role gets the workspace's standard-staff view, never the
    widest one: a role name we do not know is more likely a typo than a
    promotion. In a tenant whose only roles are its own vocabulary, that is also
    what stops every question answering "not available".
    """
    rows = con.execute(
        "SELECT level FROM access_rule WHERE company_id=? AND role=?",
        (company_id, role)).fetchall()
    if rows:
        # a known role: whatever it was granted, even if that is nothing
        return {r[0] for r in rows if r[0]}

    # the canonical roles are always known, even in a database built before the
    # matrix existed: External means "nothing", not "who are you?"
    if role in ROLE_ALLOWED:
        return set(ROLE_ALLOWED[role])

    staff = con.execute(
        "SELECT level FROM access_rule WHERE company_id=? AND role='Staff'",
        (company_id,)).fetchall()
    if staff:
        return {r[0] for r in staff}
    return set()


def _dicts(cur) -> list[dict[str, Any]]:
    """Rows as dicts regardless of the caller's row_factory."""
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def _terms(question: str) -> list[str]:
    words = re.findall(r"[a-z0-9][a-z0-9'\-]*", question.lower())
    out: list[str] = []
    for w in words:
        w = w.strip("-'")
        if len(w) < 2 or w in STOPWORDS:
            continue
        if w not in out:
            out.append(w)
    return out


def _match_query(terms: list[str], phrases: list[str] | None = None) -> str:
    """Quoted terms, OR-joined, with the question's own bigrams as phrases.

    "pilot notes" as a phrase outranks the same two words apart, which is the
    difference between finding the note that says it and the note that does not.
    """
    clauses = ['"' + p.replace('"', "") + '"' for p in (phrases or [])]
    clauses += ['"' + t.replace('"', "") + '"' for t in terms]
    return " OR ".join(dict.fromkeys(clauses))


def _bigrams(terms: list[str]) -> list[str]:
    return [f"{a} {b}" for a, b in zip(terms, terms[1:])]


def reindex(con: sqlite3.Connection, company_id: str | None = None) -> int:
    """(Re)build the FTS rows for one tenant, or all of them."""
    where, args = ("WHERE r.company_id = ?", (company_id,)) if company_id else ("", ())
    if company_id:
        con.execute("DELETE FROM record_fts WHERE company_id = ?", (company_id,))
    else:
        con.execute("DELETE FROM record_fts")
    rows = _dicts(con.execute(
        f"""SELECT r.record_id, r.company_id, r.title, r.body, p.project_name,
                   (SELECT group_concat(COALESCE(c.attribute,'') || ' ' ||
                                        COALESCE(c.value,''), ' ')
                    FROM claim c WHERE c.record_id = r.record_id) AS claim_words
            FROM record r
            LEFT JOIN project p ON p.project_id = r.project_id
            {where}""", args))
    payload = []
    for r in rows:
        text = " ".join(x for x in (r["title"], r["body"], r["project_name"],
                                    r["claim_words"]) if x)
        payload.append((r["record_id"], r["company_id"], text))
    con.executemany("INSERT INTO record_fts (record_id, company_id, text) VALUES (?,?,?)",
                    payload)
    con.commit()
    return len(payload)


def search(
    con: sqlite3.Connection,
    question: str,
    role: str,
    company_id: str = "demo",
    as_of: str | None = None,
    project_id: str | None = None,
    attribute: str | None = None,
    limit: int = 8,
    prefer_kind: str | None = None,
    prefer_status: str | None = None,
) -> list[dict[str, Any]]:
    """Top-k records for a question, already filtered by access and as-of.

    Ranking is not raw BM25. The score is multiplied by authority, demoted for
    anything another record supersedes, and — when the question names its source
    ("the pilot notes", "the draft") — restricted to that kind of record, with a
    fallback to the whole set when nothing of that kind matches.
    """
    levels = allowed_levels(con, company_id, role)
    if not levels:
        return []                                  # External: nothing, by construction

    terms = _terms(question)
    if attribute:
        terms.extend(t for t in _terms(attribute) if t not in terms)
    if not terms:
        return []

    marks = ",".join("?" for _ in levels)
    order = """bm25(record_fts) * CASE r.status
                   WHEN 'Approved' THEN 3.0
                   WHEN 'Ratified' THEN 2.5
                   WHEN 'Reference' THEN 1.5
                   WHEN 'Draft' THEN 1.0
                   WHEN 'Unapproved' THEN 0.8
                   ELSE 0.5 END
                 * CASE WHEN EXISTS (SELECT 1 FROM record s
                                     WHERE s.supersedes = r.record_id
                                       AND s.company_id = r.company_id)
                        THEN 0.3 ELSE 1.0 END"""

    base = f"""
        SELECT r.record_id, r.kind, r.project_id, r.ts, r.status, r.visibility,
               r.title, r.body, r.author_id, r.supersedes,
               p.project_name,
               bm25(record_fts) AS score,
               snippet(record_fts, 2, '\u00ab', '\u00bb', '\u2026', 14) AS snippet,
               (SELECT s.record_id FROM record s
                 WHERE s.supersedes = r.record_id AND s.company_id = r.company_id
                 LIMIT 1) AS superseded_by
        FROM record_fts
        JOIN record  r ON r.record_id  = record_fts.record_id
        LEFT JOIN project p ON p.project_id = r.project_id
        WHERE record_fts MATCH ?
          AND r.company_id = ?
          AND r.visibility IN ({marks})
    """
    args: list[Any] = [_match_query(terms, _bigrams(terms)), company_id,
                       *sorted(levels)]
    if as_of:
        base += " AND r.ts <= ?"
        args.append(as_of)
    if project_id:
        base += " AND r.project_id = ?"
        args.append(project_id)

    def run(extra_where: str = "", extra_args: list[Any] | None = None):
        sql = base + extra_where + f" ORDER BY {order}, r.ts DESC LIMIT ?"
        bound = args + (extra_args or []) + [limit]
        try:
            rows = _dicts(con.execute(sql, bound))
        except sqlite3.OperationalError:
            return None
        for d in rows:
            d["score"] = round(float(d.get("score") or 0), 4)
        return rows

    # the question pointed at a specific source: honour it, but never return
    # nothing merely because that source has no matching row
    if prefer_kind:
        rows = run(" AND r.kind = ?", [prefer_kind])
        if rows:
            return rows
    if prefer_status:
        rows = run(" AND r.status = ?", [prefer_status])
        if rows:
            return rows

    rows = run()
    if rows is None:
        return _like_fallback(con, terms, company_id, sorted(levels), as_of,
                              project_id, limit)
    return rows


def _like_fallback(con, terms, company_id, levels, as_of, project_id, limit):
    """If FTS5 is missing from this SQLite build, fall back to word overlap."""
    marks = ",".join("?" for _ in levels)
    sql = f"""SELECT r.record_id, r.kind, r.project_id, r.ts, r.status, r.visibility,
                     r.title, r.body, r.author_id, p.project_name
              FROM record r LEFT JOIN project p ON p.project_id = r.project_id
              WHERE r.company_id=? AND r.visibility IN ({marks})"""
    args: list[Any] = [company_id, *levels]
    if as_of:
        sql += " AND r.ts <= ?"
        args.append(as_of)
    if project_id:
        sql += " AND r.project_id = ?"
        args.append(project_id)
    rows = _dicts(con.execute(sql, args))
    scored = []
    for r in rows:
        blob = f"{r['title'] or ''} {r['body'] or ''} {r['project_name'] or ''}".lower()
        hits = sum(1 for t in terms if t in blob)
        if hits:
            d = dict(r)
            d["score"] = -hits
            d["snippet"] = (r["body"] or "")[:200]
            scored.append(d)
    scored.sort(key=lambda d: d["score"])
    return scored[:limit]


def quote_from(row: dict[str, Any], term_source: str = "") -> str:
    """The verbatim span we cite. Never generated, always a substring of the record."""
    body = (row.get("body") or "").strip()
    title = (row.get("title") or "").strip()
    if not body:
        return title[:240]
    # prefer the sentence that shares the most words with the question
    words = set(_terms(term_source)) if term_source else set()
    sentences = re.split(r"(?<=[.!?])\s+", body)
    if words:
        best = max(sentences, key=lambda s: len(words & set(_terms(s))), default=body)
        if len(words & set(_terms(best))) >= 1:
            return best.strip()[:300]
    return body[:240]
