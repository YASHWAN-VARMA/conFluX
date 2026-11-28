"""Question → intent → resolution → Answer.

The order of operations is the whole design:
    1. parse intent        (what project, what attribute, as of when)
    2. gate on access      (which records may this viewer see at all)
    3. gate on time        (only records that existed by as_of)
    4. rank by authority   (Approved > Ratified > Reference > Draft > Unapproved)
    5. follow supersession (what did the current value replace?)
    6. detect dispute      (two live approvals that disagree)
    7. pick a verdict      (answer | uncertain | refuse | abstain)

No model participates in steps 2-7.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

from .config import AUTHORITY, ROLE_ALLOWED
from .schema import Answer, Citation, Claim, Verdict

REFUSAL = ("I don't have accessible evidence to answer that. The record may sit "
           "above your access level, or it may not exist — I can't distinguish "
           "the two from here, which is deliberate.")


# ─────────────────────────────────────────────────────────────── intent
def _projects(con: sqlite3.Connection) -> dict[str, str]:
    rows = con.execute("SELECT DISTINCT project_id FROM record").fetchall()
    return {r["project_id"]: r["project_id"] for r in rows}


def parse_intent(con: sqlite3.Connection, question: str,
                 default_as_of: str | None,
                 company_id: str = "demo") -> dict[str, Any]:
    """Rule-based intent.

    Projects are matched on their spoken name ("Atlas checkout") and on the
    distinctive first token ("atlas"), longest match first, so "atlas checkout"
    never loses to "atlas".
    """
    q = " ".join(question.lower().split())

    rows = con.execute("SELECT project_id, project_name FROM project "
                       "WHERE company_id=?", (company_id,)).fetchall()
    names = [(r["project_name"].lower(), r["project_id"]) for r in rows]

    project_id = None
    for name, pid in sorted(names, key=lambda x: len(x[0]), reverse=True):
        if name in q:
            project_id = pid
            break
    if project_id is None:
        for name, pid in names:
            if name.split()[0] in q:
                project_id = pid
                break
    if project_id is None:
        for pid, _ in [(r["project_id"], None) for r in rows]:
            if pid.lower() in q:
                project_id = pid
                break

    attrs = [r["attribute"] for r in con.execute(
        "SELECT DISTINCT attribute FROM claim WHERE attribute IS NOT NULL "
        "AND company_id=?", (company_id,))]
    attribute = next((a for a in sorted(attrs, key=len, reverse=True) if a in q), None)

    as_of = default_as_of
    if as_of is None:
        words = q.replace(",", " ").split()
        for i, token in enumerate(words):
            for candidate, fmt in ((token, "%Y-%m-%d"),
                                   (" ".join(words[i:i + 3]), "%d %B %Y"),
                                   (" ".join(words[i:i + 3]), "%d %b %Y")):
                try:
                    as_of = datetime.strptime(candidate, fmt).isoformat()
                    break
                except ValueError:
                    continue
            if as_of:
                break
    if as_of is None:
        as_of = con.execute("SELECT MAX(ts) AS m FROM record WHERE company_id=?",
                            (company_id,)).fetchone()["m"]

    return {
        "project_id": project_id,
        "attribute": attribute,
        "as_of": as_of,
        "asks_why": any(k in q for k in ("why", "reason", "changed", "change")),
        "asks_previous": any(k in q for k in ("previous", "before", "was it", "originally")),
        "parser": "rule",
    }


# ─────────────────────────────────────────────────────────── resolution
def _claim(row: sqlite3.Row) -> Claim:
    return Claim(**{k: row[k] for k in row.keys() if k in Claim.__annotations__})


def _rec(con: sqlite3.Connection, record_id: str) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM record WHERE record_id=?", (record_id,)).fetchone()


def resolve(con: sqlite3.Connection, question: str, role: str,
            as_of: str | None = None, project_id: str | None = None,
            attribute: str | None = None, company_id: str = "demo") -> Answer:
    intent = parse_intent(con, question, as_of, company_id)
    if project_id:
        intent["project_id"] = project_id
    if attribute:
        intent["attribute"] = attribute
    role = role if role in ROLE_ALLOWED else "Staff"
    allowed = ROLE_ALLOWED[role]
    ans = Answer(verdict=Verdict.ABSTAIN, question=question,
                 project_id=intent["project_id"], attribute=intent["attribute"],
                 as_of=intent["as_of"], role=role, intent=intent)

    if not intent["project_id"]:
        ans.text = ("I couldn't identify which project that refers to. Name the "
                    "project and I'll look it up.")
        return ans

    pid = intent["project_id"]
    name_row = con.execute("SELECT project_name FROM project WHERE project_id=?",
                           (pid,)).fetchone()
    name = name_row["project_name"] if name_row else pid
    all_rows = con.execute(
        "SELECT * FROM record WHERE project_id=? AND kind IN ('document','meeting')",
        (pid,)).fetchall()
    if not all_rows:
        ans.text = "I have no records for that project."
        return ans

    # ── 2. access gate ────────────────────────────────────────────────────
    visible = [r for r in all_rows if r["visibility"] in allowed]
    denied = [r for r in all_rows if r["visibility"] not in allowed]
    if not visible:
        ans.verdict = Verdict.REFUSE
        ans.text = REFUSAL
        ans.withheld = {"records": len(denied),
                        "visibilities": sorted({r["visibility"] for r in denied}),
                        "note": "count is logged for audit, not shown to the viewer"}
        ans.confidence = 1.0
        return ans

    # ── 3. time gate ──────────────────────────────────────────────────────
    as_of_ts = intent["as_of"]
    in_time = [r for r in visible if r["ts"] <= as_of_ts]
    if not in_time:
        ans.text = (f"As at {as_of_ts[:10]} nothing had been recorded about this "
                    f"project. The earliest record is "
                    f"{min(r['ts'] for r in visible)[:10]}.")
        ans.confidence = 0.9
        return ans

    # ── 4/5. authority + supersession ─────────────────────────────────────
    claims = [_claim(c) for c in con.execute(
        "SELECT * FROM claim WHERE project_id=? AND ts<=? ORDER BY ts",
        (pid, as_of_ts))]
    if intent["attribute"]:
        targeted = [c for c in claims if c.attribute == intent["attribute"]]
        if not targeted:
            known = sorted({c.attribute for c in claims if c.attribute})
            ans.text = (f"The accessible records for {name} cover "
                        f"{', '.join(known)}, not {intent['attribute']}. "
                        f"I won't answer about a different attribute than you asked.")
            return ans
        claims = targeted
    if not claims:
        ans.text = ("The accessible records mention this project but not the "
                    "specific attribute you asked about.")
        return ans

    # A decision can be recorded by an approved document or by ratified minutes.
    DECISION_STATUSES = ("Approved", "Ratified")
    decision = [c for c in claims if c.status in DECISION_STATUSES]
    # An explicit "replacing X" statement is a revision event: it supersedes an
    # earlier claim carrying that value even if the earlier one outranks it.
    superseded_ids = set()
    for c in decision:
        if not c.replaced_value:
            continue
        for other in decision:
            if (other.record_id != c.record_id and other.value == c.replaced_value
                    and other.ts <= c.ts):
                superseded_ids.add(other.record_id)
    live = [c for c in decision if c.record_id not in superseded_ids]
    head = max(live, key=lambda c: (AUTHORITY.get(c.status, 0), c.ts)) if live else None
    approved = [head] if head else []
    if not approved:
        weakest = max(claims, key=lambda c: (AUTHORITY.get(c.status, 0), c.ts))
        ans.verdict = Verdict.UNCERTAIN
        ans.value = weakest.value
        ans.text = (f"There is no approved decision for {name}'s {weakest.attribute} "
                    f"as at {as_of_ts[:10]}. The only accessible record is a "
                    f"{weakest.status.lower()} ({weakest.record_id}): {weakest.value}. "
                    f"Treat it as unconfirmed.")
        ans.citations = [Citation(weakest.record_id, "document", weakest.status,
                                  _rec(con, weakest.record_id)["body"], "only_evidence")]
        ans.confidence = 0.5
        return ans

    previous_value = head.replaced_value
    previous_claim = None
    if previous_value is None:
        rec = _rec(con, head.record_id)
        if rec and rec["supersedes"]:
            prev_row = con.execute("SELECT * FROM claim WHERE record_id=?",
                                   (rec["supersedes"],)).fetchone()
            if prev_row:
                previous_claim = _claim(prev_row)
                previous_value = previous_claim.value
    if previous_claim is None and previous_value:
        previous_claim = next(
            (c for c in decision if c.value == previous_value and c.ts < head.ts), None)

    # ── 6. dispute: two live approvals that disagree without a supersession
    rivals = [c for c in live
              if c.value != head.value and c.record_id != head.record_id]
    unresolved = [c for c in rivals if not (
        head.replaced_value and c.value == head.replaced_value)]
    if unresolved:
        ans.verdict = Verdict.UNCERTAIN
        ans.value = head.value
        ans.text = (f"Two approved records disagree about {name}'s {head.attribute}: "
                    f"{head.value} ({head.record_id}) and {unresolved[0].value} "
                    f"({unresolved[0].record_id}). I won't choose between them.")
        ans.confidence = 0.4
        ans.citations = [Citation(head.record_id, "document", "Approved",
                                  _rec(con, head.record_id)["body"], "current")]
        return ans

    # ── 7. answer ─────────────────────────────────────────────────────────
    ans.verdict = Verdict.ANSWER
    ans.value = head.value
    ans.previous_value = previous_value
    ans.reason = head.reason
    ans.citations = [Citation(head.record_id, "document", head.status,
                              _rec(con, head.record_id)["body"], "current")]
    if previous_claim:
        ans.citations.append(Citation(
            previous_claim.record_id, "document", previous_claim.status,
            _rec(con, previous_claim.record_id)["body"], "previous"))

    ratified = [c for c in claims if c.status == "Ratified"
                and c.value == head.value and c.record_id != head.record_id]
    if ratified:
        ans.citations.append(Citation(ratified[0].record_id, "meeting", "Ratified",
                                      _rec(con, ratified[0].record_id)["body"], "rationale"))

    # what we deliberately did not use — the card that sells the system
    for c in sorted(claims, key=lambda c: -AUTHORITY.get(c.status, 0)):
        if c.status in ("Unapproved", "Chatter", "Draft") and c.value != head.value:
            ans.rejected.append(Citation(
                c.record_id, "message" if c.record_id.startswith("M") else "document",
                c.status, c.value or "", "rejected"))

    if previous_value and ans.reason:
        ans.text = (f"The current approved {head.attribute} for {name} is "
                    f"{head.value}. It changed from {previous_value} because "
                    f"{ans.reason}.")
    elif previous_value:
        ans.text = (f"The current approved {head.attribute} for {name} is "
                    f"{head.value}, replacing {previous_value}.")
    else:
        ans.text = (f"The current approved {head.attribute} for {name} is {head.value}. "
                    f"It has not been revised since it was approved on "
                    f"{head.ts[:10]}.")

    ans.confidence = round(min(1.0, 0.75 + 0.15 * bool(ans.reason)
                               + 0.10 * bool(ratified)), 2)
    ans.withheld = {"records": len(denied)} if denied else {}
    return ans
