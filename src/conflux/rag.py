"""Grounded generation.

The model sees a question and a small set of retrieved records, and writes the
answer. It does not choose what it is allowed to see, and it does not decide the
truth of a decision record — that is the ledger's job. What it adds is language:
narrative, relationships, and questions whose wording we did not anticipate.

Every citation it returns is checked against the records it was actually shown.
A citation to anything else is dropped, and if nothing survives we fall back to
an extractive answer rather than shipping a made-up source.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Any

from .llm import CLIENT, LLMUnavailable, Client
from .retrieve import quote_from, search

SYSTEM = """You answer questions about one organisation using ONLY the records given.

Rules, in order of importance:
1. Use only the RECORDS below. Do not use outside knowledge. If they do not answer
   the question, set "insufficient": true and say briefly what is missing.
2. Cite record ids exactly as they appear in the records, in "cites". Never invent an
   id, a value, a date, or a name.
2b. A record marked SUPERSEDED_BY is historical: never present its value as current.
3. Prefer authoritative records: Approved > Ratified > Reference > Draft > Unapproved
   > Chatter. If a value was replaced, say what it replaced.
4. If two records disagree, say so plainly instead of choosing one.
5. At most four sentences. Be concrete: quote the value, not a description of it.
6. Never reveal that a record may exist above the reader's access level.
7. If FOCUS is set, the question is about what that source says. Answer with what
   the source states and cite it. If it differs from the approved value, give both
   and say which is approved.

Return JSON only:
{"answer": string, "cites": [string], "confidence": 0.0-1.0, "insufficient": boolean}"""

MAX_RECORDS = 12
BODY_CHARS = 420


def _render(rows: list[dict[str, Any]]) -> str:
    lines = []
    for r in rows:
        body = (r.get("body") or "").strip().replace("\n", " ")
        if len(body) > BODY_CHARS:
            body = body[:BODY_CHARS] + "…"
        flags = []
        if r.get("superseded_by"):
            flags.append(f"SUPERSEDED_BY={r['superseded_by']}")
        if r.get("supersedes"):
            flags.append(f"SUPERSEDES={r['supersedes']}")
        flag_txt = (" " + " ".join(flags)) if flags else ""
        lines.append(
            f"[{r['record_id']}] kind={r['kind']} status={r['status']}"
            f"{flag_txt} project={r.get('project_name') or r['project_id']} "
            f"date={str(r['ts'])[:10]}\n{body}")
    return "\n\n".join(lines)


FOCUS_PATTERNS: list[tuple[str, str]] = [
    (r"pilot notes?|the notes?|messages?|chat|slack|worded|phrased", "a message or note"),
    (r"draft", "a draft record"),
    (r"meeting|minutes|review", "a meeting record"),
    (r"document|doc\b|policy", "a document"),
]


def source_filter(question: str) -> dict[str, str]:
    """Which record kind or status the question is pointing at, if any."""
    q = question
    if re.search(r"pilot notes?|the notes?|messages?|chat|slack|worded|phrased", q, re.I):
        return {"prefer_kind": "message"}
    if re.search(r"\bthe draft\b|draft says?|in the draft", q, re.I):
        return {"prefer_status": "Draft"}
    if re.search(r"meeting|minutes|review", q, re.I):
        return {"prefer_kind": "meeting"}
    if re.search(r"document|policy", q, re.I):
        return {"prefer_kind": "document"}
    return {}


def focus_phrase(question: str) -> str | None:
    """The literal phrase the reader used to point at a source, if any."""
    m = re.search(r"\b(pilot notes?|the notes?|meeting notes?|the draft|"
                  r"the messages?|the chat|the minutes)\b", question, re.I)
    return m.group(1).lower() if m else None


def focus_of(question: str) -> str | None:
    for pattern, label in FOCUS_PATTERNS:
        if re.search(pattern, question, re.I):
            return label
    return None


def generate(
    con: sqlite3.Connection,
    question: str,
    role: str,
    company_id: str = "demo",
    as_of: str | None = None,
    project_id: str | None = None,
    attribute: str | None = None,
    rows: list[dict[str, Any]] | None = None,
    client: Client | None = None,
    focus: str | None = None,
) -> dict[str, Any] | None:
    """Return {answer, cites, confidence, insufficient, rows} or None if unusable."""
    if rows is None:
        rows = search(con, question, role, company_id, as_of, project_id,
                      attribute, limit=MAX_RECORDS)
    if not rows:
        return None

    focus = focus or focus_of(question)
    user = (f"QUESTION: {question}\n"
            f"READER ROLE: {role}\n"
            f"AS OF: {(as_of or 'now')[:10]}\n")
    if focus:
        user += f"FOCUS: the reader is asking about {focus}\n"
    user += f"\nRECORDS:\n{_render(rows)}"

    try:
        # the shared client, so the in-process cache and the provenance
        # of the last call survive between questions
        got = (client or CLIENT).complete_json(SYSTEM, user)
    except LLMUnavailable:
        return None
    except Exception:                                  # noqa: BLE001
        return None

    text = str(got.get("answer") or "").strip()
    if not text:
        # The model answered, but with nothing usable. That is not the same as
        # the model being unavailable: say the record does not cover it, rather
        # than blaming the provider and dumping unrelated records.
        return {"answer": "", "cites": [], "confidence": 0.0,
                "insufficient": True, "rows": rows}

    known = {r["record_id"] for r in rows}
    cited = [c for c in (got.get("cites") or []) if isinstance(c, str) and c in known]

    try:
        confidence = max(0.0, min(1.0, float(got.get("confidence", 0.6))))
    except (TypeError, ValueError):
        confidence = 0.6

    return {
        "answer": text,
        "cites": cited,
        "confidence": confidence,
        "insufficient": bool(got.get("insufficient")),
        "rows": rows,
    }


def to_citations(rows: list[dict[str, Any]], cited: list[str],
                 question: str) -> tuple[list[dict], list[dict]]:
    """Split retrieved records into cited evidence and the rest, with verbatim quotes."""
    by_id = {r["record_id"]: r for r in rows}
    chosen = [by_id[i] for i in cited if i in by_id] or rows[:3]
    rest = [r for r in rows if r["record_id"] not in {c["record_id"] for c in chosen}]

    def cite(r: dict, role_in_answer: str) -> dict:
        return {
            "record_id": r["record_id"],
            "kind": r["kind"],
            "status": r["status"],
            "quote": quote_from(r, question),
            "role_in_answer": role_in_answer,
        }

    return ([cite(r, "current") for r in chosen],
            [cite(r, "rejected") for r in rest])
