"""The two places a model is allowed to help — and the guards around each.

1. intent fallback: free-form question → (project, attribute, as_of), chosen from
   closed sets. A hallucinated project is impossible: the reply is validated
   against the database and discarded if it is not in the list.
2. narrative: rewrite the resolved answer into prose, forbidden from introducing
   any number, date or record id that is not in the fact sheet.

Everything else in this system is deterministic. `OFFLINE=1` turns both off and
the answers remain correct — only the wording changes.
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from .llm import CLIENT, LLMUnavailable
from .schema import Answer

INTENT_SYSTEM = """You map an employee's question onto a database lookup.
You must choose from the supplied lists only. If you cannot, return null.
Return JSON with exactly these keys: project_id, attribute, as_of.
as_of is an ISO date (YYYY-MM-DD) if the question names one, else null.
Never invent a project or attribute that is not in the lists."""

NARRATE_SYSTEM = """You rewrite a structured answer into one or two plain sentences
for an employee. Use ONLY the facts supplied. Do not add numbers, dates, names or
record ids that are not in the facts. Do not hedge or editorialise.
Return JSON with exactly one key: text."""


def available_vocabulary(con: sqlite3.Connection) -> tuple[list[str], list[str]]:
    projects = [f"{r['project_id']} ({r['project_name']})" for r in
                con.execute("SELECT project_id, project_name FROM project")]
    attrs = [r["attribute"] for r in
             con.execute("SELECT DISTINCT attribute FROM claim "
                         "WHERE attribute IS NOT NULL ORDER BY attribute")]
    return projects, attrs


def parse_intent_llm(con: sqlite3.Connection, question: str) -> dict[str, Any] | None:
    """Return a validated intent, or None. Never raises for a bad model reply."""
    projects, attrs = available_vocabulary(con)
    user = (f"PROJECTS: {json.dumps(projects)}\n"
            f"ATTRIBUTES: {json.dumps(attrs)}\n"
            f"QUESTION: {question}")
    try:
        raw = CLIENT.complete_json(INTENT_SYSTEM, user)
    except LLMUnavailable:
        return None

    pid = raw.get("project_id")
    if isinstance(pid, str):
        m = re.match(r"(P\d{3})", pid)
        pid = m.group(1) if m else None
    if pid and not con.execute("SELECT 1 FROM project WHERE project_id=?", (pid,)).fetchone():
        pid = None

    attr = raw.get("attribute")
    if attr not in attrs:
        attr = None

    as_of = raw.get("as_of")
    if isinstance(as_of, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
        as_of = f"{as_of}T00:00:00"
    else:
        as_of = None

    if not pid and not attr:
        return None
    return {"project_id": pid, "attribute": attr, "as_of": as_of, "parser": "llm"}


def _facts(answer: Answer) -> str:
    return json.dumps({
        "project": answer.project_id,
        "attribute": answer.attribute,
        "value": answer.value,
        "previous_value": answer.previous_value,
        "reason": answer.reason,
        "as_of": (answer.as_of or "")[:10],
        "status": "approved",
    })


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def narrate(answer: Answer) -> str | None:
    """Rewrite the answer as prose. Returns None if the model is unusable or unsafe."""
    facts = _facts(answer)
    try:
        raw = CLIENT.complete_json(
            NARRATE_SYSTEM,
            f"FACTS: {facts}\n\nStructured answer to rewrite:\n{answer.text}")
    except LLMUnavailable:
        return None

    text = (raw.get("text") or "").strip()
    if not text or len(text) > 400:
        return None
    # Guard: no digit may appear that is not in the facts.
    if not _numbers(text) <= _numbers(facts):
        return None
    # Guard: no record ids invented.
    if re.search(r"\b[DNMT]\d{2,3}\b", text) and not re.search(r"\b[DNMT]\d{2,3}\b", facts):
        return None
    return text
