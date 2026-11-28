"""Question → intent.

An employee does not only ask "what is the current value". The real questions,
and the ones this router covers:

    current      what is the approved value, and why did it change?   (the brief's question)
    previous     what was it before?                                  (I remember it differently)
    timeline     when did it change, and through what?                (audit / onboarding)
    approver     who approved it?                                     (I need sign-off)
    pending      what is not approved yet?                            (can I rely on this?)
    preflight    anything I should know before I act on this?         (the highest-value question)
    check        I'm about to write X — does it contradict the record?  (the draft guard)
    search       which projects have this setting?                    (impact / consistency)
    dossier      tell me everything about this project.
    current      ...default

Project, attribute and as_of extraction is shared by every intent.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Intent:
    kind: str
    project_id: str | None = None
    attribute: str | None = None
    as_of: str | None = None
    statement: str | None = None
    claimed_value: str | None = None
    parser: str = "rule"
    extras: dict[str, Any] = field(default_factory=dict)


# order matters: the first match wins
RULES: list[tuple[str, tuple[str, ...]]] = [
    ("check",     ("contradict", "conflict", "inconsistent", "does it match",
                   "does this match", "is this still right", "about to write",
                   "i am writing", "i'm writing", "we are saying", "we're saying")),
    ("preflight", ("anything i should know", "before i act", "before i proceed",
                   "before i start", "before i ship", "before we ship", "anything to watch",
                   "should i be aware", "any risks", "safe to", "can i rely")),
    ("pending",   ("unapproved", "not approved", "still open", "pending", "draft",
                   "what is not decided", "what's not decided", "rejected", "alternative")),
    ("approver",  ("who approved", "who signed", "who authorised", "who authorized",
                   "approved by", "who owns", "who decided", "who should i ask",
                   "who knows", "point of contact")),
    ("previous",  ("before it changed", "what was it before", "previous", "originally",
                   "used to be", "was it previously")),
    ("timeline",  ("when did", "timeline", "history", "versions", "how many times",
                   "audit trail", "change log", "changelog")),
    ("search",    ("which projects", "what projects", "all projects", "across projects",
                   "list every", "list all", "find projects", "everywhere")),
    ("dossier",   ("everything about", "tell me about", "full picture", "dossier",
                   "overview of", "summary of")),
    ("current",   ("current approved", "current", "approved", "what is", "what's")),
]

CHECK_PATTERNS = [
    re.compile(r"(?:is|are|should be|says|states|set to|reads)\s+(?:the\s+)?(.{2,60}?)"
               r"(?:\s+for\s+|\s*[?.!]|$)", re.I),
]


def _projects(con: sqlite3.Connection, company_id: str = "demo") -> list[tuple[str, str]]:
    return [(r["project_name"].lower(), r["project_id"]) for r in
            con.execute("SELECT project_id, project_name FROM project WHERE company_id=?",
                        (company_id,))]


def _attributes(con: sqlite3.Connection, company_id: str = "demo") -> list[str]:
    return [r["attribute"] for r in con.execute(
        "SELECT DISTINCT attribute FROM claim WHERE attribute IS NOT NULL AND company_id=?",
        (company_id,))]


def parse_when(question: str) -> str | None:
    """Find a date the user named: ISO, '12 August 2026', '12 Aug 2026'."""
    q = question.replace(",", " ")
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", q)
    if m:
        return f"{m.group(1)}T00:00:00"
    months = (r"january|february|march|april|may|june|july|august|september|"
              r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec")
    m = re.search(rf"\b(\d{{1,2}})\s+({months})\s+(\d{{4}})\b", q, re.I)
    if m:
        for fmt in ("%d %B %Y", "%d %b %Y", "%d %B %Y"):
            try:
                return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}",
                                         fmt).isoformat()
            except ValueError:
                continue
    return None


def extract_project(con: sqlite3.Connection, question: str,
                    company_id: str = "demo") -> str | None:
    q = question.lower()
    for name, pid in sorted(_projects(con, company_id), key=lambda x: len(x[0]), reverse=True):
        if name in q:
            return pid
    for name, pid in _projects(con, company_id):
        if name.split()[0] in q:
            return pid
    m = re.search(r"\b(p\d{3})\b", q)
    return m.group(1).upper() if m else None


def extract_attribute(con: sqlite3.Connection, question: str,
                      company_id: str = "demo") -> str | None:
    q = question.lower()
    return next((a for a in sorted(_attributes(con, company_id), key=len, reverse=True)
                 if a in q), None)


def parse(con: sqlite3.Connection, question: str,
          default_as_of: str | None = None, company_id: str = "demo") -> Intent:
    q = " ".join(question.lower().split())

    kind = "current"
    for name, cues in RULES:
        if any(cue in q for cue in cues):
            kind = name
            break
    # "who owns" is an ownership question, not an approval one, unless it says approve
    if kind == "approver" and "who owns" in q and "approv" not in q:
        kind = "approver"

    intent = Intent(
        kind=kind,
        project_id=extract_project(con, question, company_id),
        attribute=extract_attribute(con, question, company_id),
        as_of=parse_when(question) or default_as_of,
        statement=question if kind == "check" else None,
        extras={"company_id": company_id},
    )

    if intent.as_of is None:
        intent.as_of = con.execute(
            "SELECT MAX(ts) AS m FROM record WHERE company_id=?", (company_id,)
        ).fetchone()["m"]

    if kind == "check":
        intent.claimed_value = _claimed_value(question, intent.attribute)
    return intent


def _claimed_value(question: str, attribute: str | None) -> str | None:
    """Pull the value out of a sentence someone is about to write.

    "The release window for Atlas is Friday 18:00" → "Friday 18:00".
    """
    q = question.strip().rstrip("?.")
    if attribute:
        m = re.search(rf"{re.escape(attribute)}\b[^.]*?\b(?:is|should be|=)\s+(.{{2,60}}?)$",
                      q, re.I)
        if m:
            return m.group(1).strip(" .")
    for rx in CHECK_PATTERNS:
        m = rx.search(q)
        if m:
            cand = m.group(1).strip(" .")
            if cand and len(cand) < 60:
                return cand
    return None
