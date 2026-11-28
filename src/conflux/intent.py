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


# Questions about what a *specific source* says, rather than what is approved.
# "what do the pilot notes mention" has a different correct answer from "what is
# the approved retention", and answering the second when asked the first is wrong.
SOURCE_CUES = re.compile(
    r"\b(pilot notes?|the notes?|notes? mention|message says?|messages? say|"
    r"according to|the draft|draft says?|in the (?:draft|message|notes?)|"
    r"what did .{2,40} say|chat says?|minutes say|meeting notes?|"
    r"still say|worded|phrased|quote[sd]? back)\b", re.I)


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


CONTRAST = re.compile(
    r"\b(?:not|instead\s+of|rather\s+than|except|other\s+than|don'?t\s+want|"
    r"do\s+not\s+want|isn'?t|is\s+not|no)\b", re.I)

FUZZY_MIN = 0.86


def _tokens(text: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", text.lower()) if w]


# Words that turn "not" into a status rather than a contrast: "not approved",
# "not available", "not recorded" are questions, not exclusions.
STATUS_AFTER_NEGATION = {
    "approved", "unapproved", "decided", "available", "recorded", "found",
    "sure", "yet", "only", "the", "a", "an", "in", "on", "at", "for", "to",
    # rhetorical: "do not forget that X" affirms X, it does not exclude it
    "forget", "ignore", "overlook", "underestimate", "miss", "doubt",
    "question", "worry", "be",
}


def _contrast_spans(question: str) -> list[tuple[int, int]]:
    """Token ranges a negation actually applies to.

    "not atlas" excludes Atlas. "not approved for Kestrel gateway" excludes
    nothing — the negation is attached to a status word, not to a project.
    """
    words = list(re.finditer(r"[A-Za-z0-9][A-Za-z0-9'\-]*", question))
    spans: list[tuple[int, int]] = []
    for m in CONTRAST.finditer(question):
        after = question[m.end():m.end() + 60]
        stop = re.search(r"[,;.!?]|\bbut\b|\bwhat about\b|\band then\b", after, re.I)
        end = m.end() + (stop.start() if stop else len(after))
        following = [w for w in words if m.end() <= w.start() < end]
        if following and following[0].group(0).lower() in STATUS_AFTER_NEGATION:
            continue                       # a status phrase, not a contrast
        spans.append((m.end(), end))
    return spans


def score_projects(con: sqlite3.Connection, question: str,
                   company_id: str = "demo") -> list[dict[str, Any]]:
    """Every project the question plausibly names, best first, with a reason.

    Deliberately *not* fuzzy on ids (edge case 17): a project is matched on its
    name, by exact phrase, then by all of its words, then by a distinctive word,
    and only then by a typo-tolerant ratio above FUZZY_MIN.
    """
    import difflib

    q = " " + " ".join(_tokens(question)) + " "
    spans = _contrast_spans(question)
    negated = " " + " ".join(
        w for a, b in spans for w in _tokens(question[a:b])) + " "
    out: list[dict[str, Any]] = []

    for name, pid in _projects(con, company_id):
        words = _tokens(name)
        if not words:
            continue
        phrase = " " + " ".join(words) + " "
        how, score = None, 0.0
        if phrase in q:
            how, score = "exact", 1.0
        elif all(f" {w} " in q for w in words):
            how, score = "all-words", 0.9
        elif any(f" {w} " in q for w in words):
            # a distinctive word is enough, but never a word another project shares
            how, score = "word", 0.75
        else:
            # typo tolerance, but only for a near-identical *full* name: matching
            # one word loosely turns "release" into "tidal releases".
            best = max((difflib.SequenceMatcher(None, phrase.strip(), " ".join(_tokens(question[i:i + len(name) + 4])))
                        .ratio() for i in range(max(1, len(question) - len(name)))), default=0.0)
            if best >= 0.92:
                how, score = "fuzzy", 0.4

        if not how:
            continue
        # only a project mentioned *right after* the negation is excluded
        excluded = False
        if negated.strip():
            first = words[0]
            pos = q.find(f" {first} ")
            excluded = pos != -1 and f" {first} " in negated
        out.append({"project_id": pid, "project_name": name, "score": score,
                    "how": how, "excluded": excluded})

    # ids always beat words, and cannot be negated by accident
    m = re.search(r"\b(p\d{3})\b", question.lower())
    if m:
        out.insert(0, {"project_id": m.group(1).upper(), "project_name": m.group(1).upper(),
                       "score": 1.2, "how": "id", "excluded": False})

    out.sort(key=lambda d: (-d["score"], d["excluded"]))
    return out


def extract_project(con: sqlite3.Connection, question: str,
                    company_id: str = "demo") -> str | None:
    """The single project the question is about — or None when it is not settled."""
    cands = [c for c in score_projects(con, question, company_id) if not c["excluded"]]
    if not cands:
        return None
    top = cands[0]
    rivals = [c for c in cands[1:]
              if c["project_id"] != top["project_id"] and c["score"] >= top["score"] - 0.06]
    return None if rivals else top["project_id"]


def extract_attribute(con: sqlite3.Connection, question: str,
                      company_id: str = "demo") -> str | None:
    q = question.lower()
    return next((a for a in sorted(_attributes(con, company_id), key=len, reverse=True)
                 if a in q), None)


def parse(con: sqlite3.Connection, question: str,
          default_as_of: str | None = None, company_id: str = "demo") -> Intent:
    q = " ".join(question.lower().split())

    kind = "current"
    if SOURCE_CUES.search(question) and not re.search(
            r"\b(approved|authoritative|official|current)\b", q):
        kind = "source_lookup"
    if kind != "source_lookup":
        for name, cues in RULES:
            if any(cue in q for cue in cues):
                kind = name
                break
    # "who owns" is an ownership question, not an approval one, unless it says approve
    if kind == "approver" and "who owns" in q and "approv" not in q:
        kind = "approver"

    candidates = score_projects(con, question, company_id)
    chosen = [c for c in candidates if not c["excluded"]]
    rivals = [c for c in chosen[1:]
              if c["project_id"] != chosen[0]["project_id"]
              and c["score"] >= chosen[0]["score"] - 0.06] if chosen else []

    intent = Intent(
        kind=kind,
        project_id=None if rivals else (chosen[0]["project_id"] if chosen else None),
        attribute=extract_attribute(con, question, company_id),
        as_of=parse_when(question) or default_as_of,
        statement=question if kind == "check" else None,
        extras={
            "company_id": company_id,
            "candidates": candidates[:4],
            "excluded": [c for c in candidates if c["excluded"]],
            "ambiguous": rivals if rivals else [],
        },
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
        m = re.search(rf"{re.escape(attribute)}\b[^.]*?\b(?:is|was|were|should be|"
                      rf"remains|stays|is now|=)\s+(.{{2,120}}?)(?:$|[.;])",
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
