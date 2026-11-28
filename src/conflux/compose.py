"""Writing to the record: the composer and the review queue.

Two ways a claim enters the memory after the initial upload:

* **composer** — an admin pastes a meeting note or a decision and chooses what it
  is (approved decision, draft, chatter). The same rule extractor that reads the
  workbook reads it; if it is new phrasing, the model fallback runs; if neither
  can parse it, the record is stored and queued for review.
* **review** — the queue for exactly those records. A human confirms the claim.

Both paths end in the same `claim` table, so a hand-added meeting is
indistinguishable downstream from an uploaded document. That is the point: the
resolver never knows or cares where a claim came from, only its status and time.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime

from .config import AUTHORITY
from .extract import _norm_attr, _norm_value
from .schema import Claim, Record

KIND_LETTER = {"document": "D", "meeting": "N", "message": "M", "task": "T"}
ALLOWED_STATUS = {
    "document": ("Approved", "Draft", "Reference", "Unapproved"),
    "meeting": ("Ratified",),
    "message": ("Chatter",),
}
VISIBILITY = ("Internal", "Restricted")


class ComposeError(ValueError):
    """Rejected input. The message is shown to the user verbatim."""


# ─────────────────────────────────────────────────────────── ids
def next_record_id(con: sqlite3.Connection, company_id: str, slug: str, kind: str) -> str:
    prefix = "" if slug == "demo" else f"{slug}-"
    letter = KIND_LETTER[kind]
    rows = con.execute(
        "SELECT record_id FROM record WHERE company_id=? AND kind=?",
        (company_id, kind)).fetchall()
    highest = 0
    for row in rows:
        tail = row["record_id"].rsplit("-", 1)[-1]
        if tail[:1] == letter and tail[1:].isdigit():
            highest = max(highest, int(tail[1:]))
    return f"{prefix}{letter}{highest + 1:03d}"


# ─────────────────────────────────────────────────────────── composer
def add_record(con: sqlite3.Connection, company_id: str, slug: str, *,
               project_id: str, kind: str, body: str, title: str = "",
               status: str | None = None, visibility: str = "Internal",
               ts: str | None = None, use_model: bool = True) -> dict:
    if kind not in KIND_LETTER or kind == "task":
        raise ComposeError("kind must be document, meeting or message")
    project = con.execute(
        "SELECT 1 FROM project WHERE project_id=? AND company_id=?",
        (project_id, company_id)).fetchone()
    if not project:
        raise ComposeError("that project does not belong to this workspace")

    body = " ".join((body or "").split())
    if len(body) < 10:
        raise ComposeError("give me at least a sentence to work with")

    status = status or ALLOWED_STATUS[kind][0]
    if status not in ALLOWED_STATUS[kind]:
        raise ComposeError(
            f"a {kind} can only be: {', '.join(ALLOWED_STATUS[kind])}")
    if visibility not in VISIBILITY:
        raise ComposeError("visibility must be Internal or Restricted")

    ts = (ts or datetime.now()).replace(" ", "T")[:19] if isinstance(ts, str) else ts
    if not ts or len(str(ts)) < 10:
        ts = datetime.now().replace(microsecond=0).isoformat()

    record_id = next_record_id(con, company_id, slug, kind)
    con.execute(
        """INSERT INTO record (record_id, company_id, kind, project_id, ts, author_id,
                               visibility, status, title, body, supersedes, source_doc,
                               authority)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (record_id, company_id, kind, project_id, ts, None, visibility, status,
         title.strip() or f"{kind} added by hand", body, None, None,
         AUTHORITY.get(status, 0)))
    con.commit()

    rec = Record(record_id=record_id, kind=kind, project_id=project_id, ts=ts,
                 author_id=None, visibility=visibility, status=status,
                 title=title, body=body)

    claims, needs_review = _extract_for(con, company_id, rec, use_model)
    return {"record": {"record_id": record_id, "kind": kind, "project_id": project_id,
                       "status": status, "visibility": visibility, "ts": ts,
                       "title": rec.title, "body": body},
            "claims": [c.__dict__ for c in claims],
            "needs_review": needs_review}


def _extract_for(con, company_id, rec: Record, use_model: bool):
    """Rules may write to the ledger. The model may only propose.

    A model suggestion is stored on the review row and shown pre-filled to a human.
    It is never inserted into `claim`, so it can never be the answer to a question
    without somebody confirming it first.
    """
    from .extract import extract_claim, persist_add

    claim = extract_claim(rec)
    if claim:
        persist_add(con, [claim], company_id)
        return [claim], False

    suggestion = None
    if use_model and rec.kind in ("document", "meeting"):
        from .extract import extract_with_llm
        got = extract_with_llm(rec)
        suggestion = got[0] if got else None

    con.execute(
        """INSERT OR REPLACE INTO review (record_id, company_id, added_at,
                                          suggested_attribute, suggested_value,
                                          suggested_reason)
           VALUES (?,?,?,?,?,?)""",
        (rec.record_id, company_id, datetime.now().replace(microsecond=0).isoformat(),
         suggestion.attribute if suggestion else None,
         suggestion.value if suggestion else None,
         suggestion.reason if suggestion else None))
    con.commit()
    return [], True


# ─────────────────────────────────────────────────────────── review queue
def list_review(con: sqlite3.Connection, company_id: str, limit: int = 50) -> list[dict]:
    rows = con.execute(
        """SELECT r.record_id, r.kind, r.project_id, r.ts, r.status, r.visibility,
                  r.title, r.body, p.project_name,
                  v.suggested_attribute, v.suggested_value, v.suggested_reason
           FROM review v
           JOIN record r ON r.record_id = v.record_id
           LEFT JOIN project p ON p.project_id = r.project_id
           WHERE v.company_id=?
           ORDER BY r.ts DESC LIMIT ?""", (company_id, limit)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        has_claim = con.execute("SELECT 1 FROM claim WHERE record_id=?",
                                (d["record_id"],)).fetchone()
        if has_claim:
            con.execute("DELETE FROM review WHERE record_id=?", (d["record_id"],))
            con.commit()
            continue
        out.append(d)
    return out


def resolve_review(con: sqlite3.Connection, company_id: str, record_id: str, *,
                   attribute: str, value: str, reason: str | None = None) -> dict:
    row = con.execute(
        "SELECT * FROM record WHERE record_id=? AND company_id=?",
        (record_id, company_id)).fetchone()
    if not row:
        raise ComposeError("no such record in this workspace")
    attribute = _norm_attr(attribute)
    value = _norm_value(value)
    if not attribute or not value:
        raise ComposeError("both an attribute and a value are required")
    if value.lower() not in (row["body"] or "").lower():
        raise ComposeError(
            "that value does not appear in the record text — a claim must be "
            "supported by the source")

    claim_id = f"C-{record_id}-m"
    con.execute("DELETE FROM claim WHERE claim_id=?", (claim_id,))
    con.execute(
        """INSERT INTO claim (claim_id, company_id, record_id, project_id, attribute,
                              value, status, ts, visibility, reason, replaced_value,
                              alternative, confidence, extractor, authority)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (claim_id, company_id, record_id, row["project_id"], attribute, value,
         row["status"], row["ts"], row["visibility"], _norm_value(reason),
         None, None, 1.0, "manual", AUTHORITY.get(row["status"], 0)))
    con.execute("DELETE FROM review WHERE record_id=?", (record_id,))
    con.commit()
    return {"claim_id": claim_id, "record_id": record_id, "attribute": attribute,
            "value": value, "status": row["status"]}


def dismiss_review(con: sqlite3.Connection, company_id: str, record_id: str) -> dict:
    con.execute("DELETE FROM review WHERE record_id=? AND company_id=?",
                (record_id, company_id))
    con.commit()
    return {"ok": True, "record_id": record_id}
