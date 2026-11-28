"""Intent → answer. One function per question type, all returning the same object.

The UI never special-cases a question: everything comes back as an `Answer` with
a verdict, a sentence, citations and (where it applies) a timeline or a table.
"""
from __future__ import annotations

import re

import sqlite3
from typing import Any, Callable

from .config import AUTHORITY, ROLE_ALLOWED
from .intent import Intent, parse
from .resolve import REFUSAL, resolve
from .schema import Answer, Citation, Verdict


# ─────────────────────────────────────────────────────────── shared helpers
def _project_name(con: sqlite3.Connection, pid: str) -> str:
    row = con.execute("SELECT project_name FROM project WHERE project_id=?", (pid,)).fetchone()
    return row["project_name"] if row else pid


def _person(con: sqlite3.Connection, person_id: str | None) -> dict[str, Any] | None:
    if not person_id:
        return None
    row = con.execute("SELECT name, role, team FROM person WHERE person_id=?",
                      (person_id,)).fetchone()
    return {"person_id": person_id, "name": row["name"], "role": row["role"],
            "team": row["team"]} if row else None


def _visible_claims(con: sqlite3.Connection, pid: str, role: str,
                    as_of: str, company_id: str = "demo") -> list[sqlite3.Row]:
    from .retrieve import allowed_levels
    allowed = allowed_levels(con, company_id, role)
    return con.execute(
        """SELECT c.*, r.author_id, r.kind, r.supersedes
           FROM claim c JOIN record r ON r.record_id = c.record_id
           WHERE c.project_id=? AND c.ts<=? AND c.visibility IN (%s)
           ORDER BY c.ts""" % ",".join("?" * len(allowed)),
        (pid, as_of, *allowed)).fetchall() if allowed else []


def _head(rows: list[sqlite3.Row]) -> sqlite3.Row | None:
    """The authoritative record: an approval outranks minutes, then recency."""
    graded = [r for r in rows if r["status"] in ("Approved", "Ratified")]
    if not graded:
        return None
    order = {"Approved": 5, "Ratified": 4}
    return max(graded, key=lambda r: (order.get(r["status"], 0), r["ts"]))


def _cite(row: sqlite3.Row, role_in_answer: str) -> Citation:
    kind = {"document": "document", "meeting": "meeting"}.get(row["kind"], "record")
    return Citation(row["record_id"], kind, row["status"],
                    _quote(row), role_in_answer)


def _quote(row: sqlite3.Row) -> str:
    return (row["value"] or "") if row["kind"] == "message" else (row["value"] or "")


def _ask_whom(con: sqlite3.Connection, pid: str) -> list[dict[str, Any]]:
    """When the record has no answer, name the people who own it."""
    out: list[dict[str, Any]] = []
    for row in con.execute(
            """SELECT DISTINCT r.author_id FROM claim c JOIN record r
               ON r.record_id=c.record_id WHERE c.project_id=?""", (pid,)):
        p = _person(con, row["author_id"])
        if p:
            out.append({**p, "why": "authored the decision records for this project"})
    for row in con.execute(
            "SELECT author_id FROM record WHERE project_id=? AND kind='meeting' "
            "AND author_id IS NOT NULL", (pid,)):
        p = _person(con, row["author_id"])
        if p and all(x["person_id"] != p["person_id"] for x in out):
            out.append({**p, "why": "chaired the review meeting"})
    return out[:3]


def _empty(question: str, intent: Intent, role: str, text: str,
           verdict: Verdict = Verdict.ABSTAIN) -> Answer:
    return Answer(verdict=verdict, question=question, project_id=intent.project_id,
                  attribute=intent.attribute, as_of=intent.as_of, role=role,
                  text=text, intent={"kind": intent.kind, "parser": intent.parser})


# ─────────────────────────────────────────────────────────── handlers
def _company(intent) -> str:
    return (intent.extras or {}).get("company_id", "demo")


def _current(con, intent, role, question) -> Answer:
    ans = resolve(con, question, role, as_of=intent.as_of,
                  project_id=intent.project_id, attribute=intent.attribute,
                  company_id=_company(intent))
    ans.intent["kind"] = intent.kind
    if intent.project_id:
        ans.timeline = _timeline_rows(con, intent.project_id, role, intent.as_of, _company(intent))
        if ans.verdict in (Verdict.ABSTAIN, Verdict.UNCERTAIN):
            ans.ask_whom = _ask_whom(con, intent.project_id)
    return ans


def _timeline_rows(con, pid, role, as_of, company_id="demo") -> list[dict[str, Any]]:
    rows = _visible_claims(con, pid, role, as_of, company_id)
    out = []
    # chatter is evidence, not a decision event — it would bury the timeline
    for r in sorted((x for x in rows if x["status"] != "Chatter"), key=lambda x: x["ts"]):
        out.append({"at": r["ts"][:10], "value": r["value"], "status": r["status"],
                    "record_id": r["record_id"], "reason": r["reason"],
                    "replaces": r["replaced_value"]})
    return out


def _previous(con, intent, role, question) -> Answer:
    ans = _current(con, intent, role, question)
    if ans.verdict == Verdict.ANSWER and ans.previous_value:
        current = ans.value
        # the question asked for the earlier value, so that is the answer
        ans.value, ans.previous_value = ans.previous_value, current
        ans.text = (f"Before the change, the approved {ans.attribute} for "
                    f"{_project_name(con, ans.project_id)} was {ans.value}. "
                    f"It became {current} because {ans.reason}.")
        ans.items = [
            {"label": "before", "value": ans.value, "status": "Superseded",
             "record_id": next((c.record_id for c in ans.citations
                                if c.role_in_answer == "previous"), None)},
            {"label": "current", "value": current, "status": "Approved",
             "record_id": ans.citations[0].record_id if ans.citations else None},
        ]
    elif ans.verdict == Verdict.ANSWER:
        ans.text = (f"The approved {ans.attribute} for "
                    f"{_project_name(con, ans.project_id)} has never been revised — "
                    f"it has been {ans.value} since it was approved.")
    return ans


def _timeline(con, intent, role, question) -> Answer:
    if not intent.project_id:
        return _empty(question, intent, role, "Which project do you mean?")
    rows = _visible_claims(con, intent.project_id, role, intent.as_of, _company(intent))
    if not rows:
        return _refuse_or_missing(con, intent, role, question)

    timeline = _timeline_rows(con, intent.project_id, role, intent.as_of, _company(intent))
    name = _project_name(con, intent.project_id)
    head = _head(rows)
    ans = Answer(verdict=Verdict.ANSWER, question=question,
                 project_id=intent.project_id, attribute=(head["attribute"] if head else None),
                 as_of=intent.as_of, role=role, timeline=timeline,
                 intent={"kind": "timeline", "parser": intent.parser})
    changes = [t for t in timeline if t["status"] == "Approved"]
    if len(changes) >= 2:
        parts = " → ".join(f"{t['value']} ({t['at']})" for t in changes)
        ans.text = f"{name} has {len(changes)} approved values on record: {parts}."
        ans.value = head["value"] if head else None
        ans.reason = head["reason"] if head else None
        ans.citations = [_cite(r, "current" if r is head else "previous")
                         for r in rows if r["status"] == "Approved"]
    else:
        ans.text = f"{name} has a single approved record and no revisions."
        ans.value = changes[0]["value"] if changes else None
        ans.citations = [_cite(r, "current") for r in rows if r["status"] == "Approved"]
    ans.confidence = 1.0
    return ans


def _approver(con, intent, role, question) -> Answer:
    if not intent.project_id:
        return _empty(question, intent, role, "Which project do you mean?")
    rows = _visible_claims(con, intent.project_id, role, intent.as_of, _company(intent))
    head = _head(rows)
    if not head:
        return _refuse_or_missing(con, intent, role, question)

    person = _person(con, head["author_id"])
    ratified = [r for r in rows if r["status"] == "Ratified"]
    chair = _person(con, ratified[0]["author_id"]) if ratified else None
    name = _project_name(con, head["project_id"])

    ans = Answer(verdict=Verdict.ANSWER, question=question, project_id=intent.project_id,
                 attribute=head["attribute"], value=(person["name"] if person else head["author_id"]),
                 as_of=intent.as_of, role=role,
                 intent={"kind": "approver", "parser": intent.parser})
    who = person["name"] if person else head["author_id"]
    ans.text = (f"{who} approved the {head['attribute']} for {name} "
                f"on {head['ts'][:10]} ({head['record_id']}).")
    if chair:
        ans.text += f" It was confirmed in the review chaired by {chair['name']}."
    ans.citations = [_cite(head, "current")]
    if ratified:
        ans.citations.append(_cite(ratified[0], "rationale"))
    ans.ask_whom = [x for x in [person, chair] if x]
    ans.confidence = 1.0
    return ans


def _pending(con, intent, role, question) -> Answer:
    if not intent.project_id:
        return _empty(question, intent, role, "Which project do you mean?")
    rows = _visible_claims(con, intent.project_id, role, intent.as_of, _company(intent))
    if not rows:
        return _refuse_or_missing(con, intent, role, question)

    head = _head(rows)
    open_items = [r for r in rows
                  if r["status"] in ("Draft", "Unapproved", "Chatter")
                  and r["value"] != (head["value"] if head else None)]
    name = _project_name(con, intent.project_id)

    ans = Answer(verdict=Verdict.ANSWER, question=question, project_id=intent.project_id,
                 attribute=(head["attribute"] if head else None),
                 value=(head["value"] if head else None),
                 as_of=intent.as_of, role=role,
                 intent={"kind": "pending", "parser": intent.parser})
    if not open_items:
        ans.text = f"Nothing is pending for {name}: every variant on record is either " \
                   f"approved or superseded."
    else:
        seen = {}
        for r in open_items:
            seen.setdefault((r["value"], r["status"]), r["record_id"])
        desc = ", ".join(f"{v} ({s.lower()}, {rid})" for (v, s), rid in seen.items())
        ans.text = (f"Not approved for {name}: {desc}. The approved value remains "
                    f"{head['value'] if head else 'undecided'}.")
        ans.items = [{"record_id": rid, "value": v, "status": s,
                      "approved_value": head["value"] if head else None}
                     for (v, s), rid in seen.items()]
        ans.citations = [_cite(r, "rejected") for r in open_items
                         if r["record_id"] in ans.items and False]
        ans.citations = [_cite(next(r for r in open_items if r["record_id"] == it["record_id"]),
                               "rejected") for it in ans.items]
    ans.confidence = 0.95
    return ans


def _preflight(con, intent, role, question) -> Answer:
    """"Anything I should know before I act on this?" — the composite question."""
    if not intent.project_id:
        return _empty(question, intent, role, "Which project do you mean?")
    base = _current(con, intent, role, question)
    if base.verdict != Verdict.ANSWER:
        return base

    rows = _visible_claims(con, intent.project_id, role, intent.as_of, _company(intent))
    head = _head(rows)
    warnings = []
    stale = [r for r in rows if r["status"] == "Chatter" and r["value"] != head["value"]]
    rejected = [r for r in rows if r["status"] == "Unapproved"]
    drafts = [r for r in rows if r["status"] == "Draft" and r["value"] != head["value"]]
    if stale:
        warnings.append(f"{len(stale)} message(s) still quote a different value "
                        f"({', '.join(sorted({r['value'] for r in stale}))})")
    if rejected:
        warnings.append(f"a rejected alternative ({rejected[0]['value']}) is still in circulation")
    if drafts:
        warnings.append(f"a draft proposes {drafts[0]['value']}")

    ans = Answer(verdict=Verdict.ANSWER, question=question, project_id=intent.project_id,
                 attribute=base.attribute, value=base.value, previous_value=base.previous_value,
                 reason=base.reason, as_of=intent.as_of, role=role,
                 citations=base.citations, rejected=base.rejected, withheld=base.withheld,
                 timeline=base.timeline,
                 intent={"kind": "preflight", "parser": intent.parser})
    name = _project_name(con, intent.project_id)
    if warnings:
        ans.text = (f"Act on {base.value} for the {base.attribute} of {name}. "
                    f"Before you do: " + "; ".join(warnings) + ".")
    else:
        ans.text = (f"Act on {base.value} for the {base.attribute} of {name}. "
                    f"Nothing contradicts it in the accessible record.")
    ans.confidence = base.confidence
    return ans


# ── comparing a sentence to the record ──────────────────────────────────────
# Draft Guard has to read meaning, not keywords. "is not Tuesday 10:00" denies
# the record; "Tuesday 10:00, not Friday 18:00" affirms it; "Tuesday 10:00 or
# Friday 18:00" does neither. All three contain the approved value, so substring
# matching gets every one of them wrong.
_NEGATION = re.compile(
    r"\b(?:not|never|isn'?t|wasn'?t|aren'?t|weren'?t|won'?t|can'?t|cannot|"
    r"no\s+longer|instead\s+of|rather\s+than|except|other\s+than|"
    r"excluding|replaced\s+by|superseded\s+by|contrary\s+to)\b", re.I)

# a negation followed by one of these is rhetorical: "do not forget that X"
_NAG_VERBS = re.compile(
    r"\b(?:forget|ignore|overlook|underestimate|miss|doubt|question|"
    r"be\s+surprised|worry)\b", re.I)

_JUDGED_WRONG = re.compile(
    r"\b(?:wrong|incorrect|inaccurate|untrue|false|outdated|out\s+of\s+date|"
    r"stale|obsolete|deprecated|invalid|not\s+correct|not\s+right|"
    r"no\s+longer\s+valid|not\s+valid)\b", re.I)

_HEDGE = re.compile(
    r"\b(?:maybe|perhaps|possibly|probably|presumably|i\s+think|i\s+believe|"
    r"not\s+sure|unsure|roughly|approximately|around|circa|or\s+something|"
    r"might\s+be|could\s+be)\b", re.I)

# ", not Friday 18:00" / " and not X" / " rather than X" denies *another* value
_DENIAL_TAIL = re.compile(
    r"\s*(?:,|;|\band\b|\bbut\b)?\s*"
    r"(?:not|never|rather\s+than|instead\s+of|except|other\s+than)\b.*$", re.I)

_CONNECTIVE = re.compile(r"\b(?:is|are|was|were|be|been|being|the|a|an|now|"
                         r"still|going\s+to\s+be|it|that|this|of|for)\b|[\s,;:—-]",
                         re.I)


def _norm(s: str) -> str:
    return " ".join((s or "").lower().split()).strip(" .;")


def _value_span(sentence: str, value: str) -> tuple[int, int] | None:
    """Where the approved value sits in the sentence, last occurrence first."""
    v = _norm(value)
    if not v:
        return None
    idx = sentence.lower().rfind(v)
    if idx == -1:
        return None
    return idx, idx + len(v)


def _negation_targets_value(sentence: str, span: tuple[int, int]) -> bool:
    """True when the negation in the sentence is aimed at this value.

    Only the *last* negation before the value counts, and only if nothing but
    connectives sits between them. That is what separates "is not Tuesday 10:00"
    from "not Friday 18:00, it is Tuesday 10:00".
    """
    start = span[0]
    window = sentence[max(0, start - 60):start]
    negs = list(_NEGATION.finditer(window))
    if not negs:
        return False
    last = negs[-1]
    between = window[last.end():]
    if _NAG_VERBS.search(between):
        return False                       # "do not forget ..."
    residue = _CONNECTIVE.sub("", between).strip()
    return residue == ""


def compare_statement(sentence: str, claimed: str, approved: str) -> tuple[str, str]:
    """(result, why) where result is agrees | contradicts | ambiguous | unknown."""
    c, a = _norm(claimed), _norm(approved)
    if not c:
        return "unknown", ""
    if not a:
        return "unknown", ""

    span = _value_span(sentence, approved)

    # 1. a negation aimed at the approved value beats everything else: "is not
    #    Tuesday 10:00, it is Friday 18:00" both denies and asserts another value
    if span and _negation_targets_value(sentence, span):
        return "contradicts", "negates"

    # 2. a trailing denial names something else and is not a second candidate:
    #    "Tuesday 10:00, not Friday 18:00" affirms Tuesday
    core = _DENIAL_TAIL.sub("", claimed).strip(" ,;.")

    # 3. more than one candidate value, or a hedge: neither can be confirmed
    if re.search(r"\bor\b|\band\b|/", core, re.I) or _HEDGE.search(sentence):
        return "ambiguous", "multiple values"
    if re.search(r",\s*\S", core) and len(core.split(",")) > 1:
        parts = [x.strip() for x in core.split(",") if x.strip()]
        if len(parts) > 1 and all(any(ch.isdigit() for ch in x) for x in parts):
            return "ambiguous", "multiple values"

    # 4. the record is called wrong where it stands
    if span:
        after = sentence.lower()[span[1]:span[1] + 40]
        before = sentence.lower()[max(0, span[0] - 40):span[0]]
        if _JUDGED_WRONG.search(after) or _JUDGED_WRONG.search(before):
            return "contradicts", "judged"

    if _norm(core) == a or a in _norm(core):
        return "agrees", ""
    return "contradicts", "different value"


def _check(con, intent, role, question) -> Answer:
    """The draft guard: someone is about to write a statement into a document."""
    if not intent.project_id or not intent.attribute:
        return _empty(question, intent, role,
                      "Tell me the project and the attribute you are writing about, "
                      "e.g. 'the release window for Atlas checkout is Friday 18:00'.")
    base = resolve(con, question, role, as_of=intent.as_of,
                   project_id=intent.project_id, attribute=intent.attribute,
                   company_id=_company(intent))
    if base.verdict != Verdict.ANSWER:
        return base

    claimed = (intent.claimed_value or "").strip().rstrip(".")
    name = _project_name(con, intent.project_id)
    ans = Answer(verdict=Verdict.ANSWER, question=question, project_id=intent.project_id,
                 attribute=intent.attribute, value=base.value, as_of=intent.as_of,
                 role=role, citations=base.citations, rejected=base.rejected,
                 intent={"kind": "check", "parser": intent.parser})
    ans.check = {"claimed": claimed, "approved": base.value, "record_id": base.citations[0].record_id
                 if base.citations else None}

    if not claimed:
        ans.text = (f"I can't see a value in that sentence. The approved "
                    f"{intent.attribute} for {name} is {base.value} "
                    f"({ans.check['record_id']}).")
        ans.check["result"] = "no_value_found"
        return ans

    result, why = compare_statement(question, claimed, base.value)
    ans.check["result"] = result
    if why:
        ans.check["why"] = why

    if result == "ambiguous":
        ans.text = (f"That names more than one possible value, so I can't confirm it. "
                    f"The approved {intent.attribute} for {name} is {base.value} "
                    f"({ans.check['record_id']}). Say which single value you mean.")
        ans.confidence = 0.5
        return ans

    if result == "contradicts" and why in ("negates", "judged"):
        what = ("denies the approved value" if why == "negates"
                else "calls the approved value wrong")
        ans.text = (f"That contradicts the record: the sentence {what}. "
                    f"The approved {intent.attribute} for {name} is {base.value} "
                    f"({ans.check['record_id']}).")
        ans.confidence = 1.0
        return ans

    if result == "agrees":
        ans.text = (f"That matches the record: the approved {intent.attribute} for "
                    f"{name} is {base.value}.")
        ans.confidence = 1.0
        return ans

    # does the claimed value appear among the rejected / stale variants?
    rows = _visible_claims(con, intent.project_id, role, intent.as_of, _company(intent))
    hit = next((r for r in rows if _norm(r["value"] or "") == _norm(claimed)
                and r["status"] != "Approved"), None)
    if hit:
        ans.text = (f"That contradicts the record. '{claimed}' is the value from "
                    f"{hit['record_id']}, which is {hit['status'].lower()} — "
                    f"not approved. The approved {intent.attribute} for {name} is "
                    f"{base.value} ({ans.check['record_id']}).")
        ans.check.update({"result": "contradicts", "conflict_with": hit["record_id"],
                          "conflict_status": hit["status"]})
        ans.confidence = 1.0
        return ans

    ans.text = (f"That contradicts the record. The approved {intent.attribute} for "
                f"{name} is {base.value} ({ans.check['record_id']}), not '{claimed}'.")
    ans.check["result"] = "contradicts"
    ans.confidence = 1.0
    return ans


def _search(con, intent, role, question) -> Answer:
    attribute = intent.attribute
    if not attribute:
        return _empty(question, intent, role,
                      "Which attribute should I compare across projects?")
    q = question.lower()
    company_id = _company(intent)
    projects = con.execute("SELECT project_id, project_name FROM project "
                           "WHERE company_id=?", (company_id,)).fetchall()
    rows = []
    for p in projects:
        head = _head(_visible_claims(con, p["project_id"], role, intent.as_of, _company(intent)))
        if not head or head["attribute"] != attribute:
            continue
        rows.append({"project_id": p["project_id"], "project": p["project_name"],
                     "value": head["value"], "record_id": head["record_id"],
                     "visible": True})
    hidden = sum(1 for p in projects
                 if not _visible_claims(con, p["project_id"], role, intent.as_of, _company(intent)))
    matches = [r for r in rows if (r["value"] or "").lower() in q]
    ans = Answer(verdict=Verdict.ANSWER, question=question, attribute=attribute,
                 as_of=intent.as_of, role=role, items=rows,
                 intent={"kind": "search", "parser": intent.parser})
    if matches:
        ans.text = (f"{len(matches)} project(s) currently approve "
                    f"{matches[0]['value']} for {attribute}: "
                    + ", ".join(m["project"] for m in matches) + ".")
    else:
        distinct = sorted({r["value"] for r in rows if r["value"]})
        ans.text = (f"{len(rows)} project(s) have an approved {attribute} you can see: "
                    + "; ".join(f"{r['project']} → {r['value']}" for r in rows[:6])
                    + (" …" if len(rows) > 6 else "") + ".")
    if hidden:
        ans.withheld = {"records": hidden, "note": "projects with no visible records"}
    ans.confidence = 0.9
    return ans


def _dossier(con, intent, role, question) -> Answer:
    if not intent.project_id:
        return _empty(question, intent, role, "Which project do you mean?")
    base = _current(con, intent, role, question)
    if base.verdict == Verdict.REFUSE:
        return base
    rows = _visible_claims(con, intent.project_id, role, intent.as_of, _company(intent))
    head = _head(rows)
    pending = [r for r in rows if r["status"] in ("Draft", "Unapproved")
               and r["value"] != (head["value"] if head else None)]
    base.timeline = _timeline_rows(con, intent.project_id, role, intent.as_of, _company(intent))
    base.items = [{"record_id": r["record_id"], "value": r["value"], "status": r["status"]}
                  for r in pending]
    name = _project_name(con, intent.project_id)
    from .retrieve import allowed_levels
    _lv = sorted(allowed_levels(con, _company(intent), role))
    visible_total = con.execute(
        "SELECT count(*) FROM record WHERE project_id=? AND visibility IN (%s)"
        % ",".join("?" * len(_lv)), (intent.project_id, *_lv)).fetchone()[0] if _lv else 0
    if head:
        base.text = (f"{name}: the approved {head['attribute']} is {head['value']} "
                     f"({head['record_id']}, {head['ts'][:10]}). "
                     f"{len(base.timeline)} records on this decision, {len(pending)} not approved, "
                     f"{visible_total} records you can read for this project.")
    base.intent["kind"] = "dossier"
    base.confidence = 0.95
    return base


def _refuse_or_missing(con, intent, role, question) -> Answer:
    """Distinguish 'you may not see it' from 'it is not there' internally only."""
    total = con.execute("SELECT count(*) FROM record WHERE project_id=?",
                        (intent.project_id,)).fetchone()[0]
    from .retrieve import allowed_levels
    allowed = allowed_levels(con, _company(intent), role)
    visible = con.execute(
        "SELECT count(*) FROM record WHERE project_id=? AND visibility IN (%s)"
        % ",".join("?" * len(allowed)), (intent.project_id, *allowed)).fetchone()[0] \
        if allowed else 0
    if intent.project_id and not visible:
        # nothing readable and nothing there read the same: one public refusal
        return _empty(question, intent, role, REFUSAL, Verdict.REFUSE)
    ans = _empty(question, intent, role,
                 "I don't have accessible evidence to answer that.")
    if intent.project_id:
        ans.ask_whom = _ask_whom(con, intent.project_id)
    return ans


HANDLERS: dict[str, Callable[..., Answer]] = {
    "current": _current,
    "previous": _previous,
    "timeline": _timeline,
    "approver": _approver,
    "pending": _pending,
    "preflight": _preflight,
    "check": _check,
    "search": _search,
    "dossier": _dossier,
}


def answer_question(con: sqlite3.Connection, question: str, role: str,
                    as_of: str | None = None, project_id: str | None = None,
                    attribute: str | None = None,
                    company_id: str = "demo", use_rag: bool = True) -> Answer:
    """Ledger first, retrieval second.

    The claim ledger is authoritative for decision questions and stays the path
    that the benchmark scores. When it has nothing to say — a free-form question,
    a relationship, a name we did not anticipate — we fall back to hybrid
    retrieval, and let the model write the answer from the records it was shown.
    """
    intent = parse(con, question, as_of, company_id)
    if project_id and con.execute(
            "SELECT 1 FROM project WHERE project_id=? AND company_id=?",
            (project_id, company_id)).fetchone():
        intent.project_id = project_id
    if attribute:
        intent.attribute = attribute
    handler = HANDLERS.get(intent.kind, _current)
    try:
        ans = handler(con, intent, role, question)
    except Exception:                    # noqa: BLE001 - never 500 on a demo
        ans = _empty(question, intent, role,
                     "I couldn't resolve that safely, so I'm not answering.")
    # a handler may have answered through retrieval; do not relabel it
    if not ans.mode:
        ans.mode = "ledger"

    # Only where the deterministic path gave up. A refusal is a decision, not a
    # gap: never route an access refusal through retrieval.
    if use_rag and ans.verdict == Verdict.ABSTAIN:
        alt = _rag_answer(con, question, intent, role, company_id)
        if alt is not None:
            return alt
    return ans


def _source_lookup(con, intent, role, question) -> Answer:
    """What does *this source* say — which is not always the approved value."""
    forced = _rag_answer(con, question, intent, role,
                         intent.extras.get("company_id", "demo"),
                         force=True, focus=_focus(question))
    if forced is not None:
        forced.intent = {**(forced.intent or {}), "kind": "source_lookup"}
        return forced
    ans = _empty(question, intent, role,
                 "I could not find a record of that source in the workspace.")
    quantifier = re.search(r"\bhow (?:many|much)\b", question, re.I)
    if quantifier:
        ans.text = ("I couldn't find the source you are referring to, so I won't "
                    "substitute the approved value for it.")
    return ans


def _focus(question: str) -> str | None:
    from .rag import focus_of
    return focus_of(question)


def _rag_answer(con, question: str, intent, role: str,
                company_id: str, *, force: bool = False,
                focus: str | None = None) -> Answer | None:
    """Answer from retrieved records, with the model, or extractively if it is down."""
    from .rag import generate, to_citations
    from .retrieve import search

    from .rag import focus_phrase, source_filter
    hints = source_filter(question)
    try:
        rows = search(con, question, role, company_id, as_of=intent.as_of,
                      project_id=intent.project_id, attribute=intent.attribute,
                      **hints)
        # A question like "what do the pilot notes say about X" names its source
        # in words the rest of the sentence drowns out. Search that phrase on its
        # own and merge: the note that says it must reach the context.
        phrase = focus_phrase(question)
        if phrase:
            extra = search(con, phrase, role, company_id, as_of=intent.as_of,
                           project_id=intent.project_id, limit=4, **hints)
            seen = {r["record_id"] for r in rows}
            rows = rows + [r for r in extra if r["record_id"] not in seen]
            rows = rows[:14]
    except Exception:                    # noqa: BLE001
        return None
    if not rows:
        return None

    got = generate(con, question, role, company_id=company_id,
                   as_of=intent.as_of, project_id=intent.project_id,
                   attribute=intent.attribute, rows=rows, focus=focus)

    # A question that names no project can retrieve from several at once. Letting
    # the model choose one produces a confident answer about an arbitrary project:
    # "what do the pilot notes say about the release window" answered from a
    # different project entirely. Ask instead of guessing, unless they all agree.
    projects = {r["project_id"] for r in rows if r.get("project_id")}
    if not intent.project_id and len(projects) > 1:
        names = []
        for pid in projects:
            row = con.execute("SELECT project_name FROM project WHERE project_id=?",
                              (pid,)).fetchone()
            if row:
                names.append(row["project_name"])
        listing = ", ".join(sorted(names)[:3])
        ans = _empty(question, intent, role,
                     f"That could be about more than one project: {listing}. "
                     f"Which one did you mean?")
        ans.mode = "rag"
        return ans
    if not intent.project_id and len(projects) == 1:
        # one project in evidence: say so, so the answer is attributable
        intent.project_id = next(iter(projects))

    if got and not got["insufficient"]:
        cites, rest = to_citations(rows, got["cites"], question)
        ans = Answer(
            verdict=Verdict.ANSWER, question=question,
            project_id=intent.project_id, attribute=intent.attribute,
            as_of=intent.as_of, role=role,
            citations=[Citation(**c) for c in cites],
            rejected=[Citation(**c) for c in rest],
            confidence=got["confidence"], text=got["answer"],
            intent={"kind": "retrieval", "parser": "hybrid",
                    "project_id": intent.project_id,
                    "candidates": intent.extras.get("candidates", [])},
            mode="rag",
        )
        return ans

    if got and got["insufficient"]:
        ans = _empty(question, intent, role,
                     got["answer"] or "The records I can see do not answer that.")
        ans.mode = "rag"
        ans.ask_whom = _ask_whom(con, intent.project_id) if intent.project_id else []
        return ans

    # model unreachable (offline, quota): stay useful, stay honest
    cites, rest = to_citations(rows, [], question)
    ans = Answer(
        verdict=Verdict.ANSWER, question=question,
        project_id=intent.project_id, attribute=intent.attribute,
        as_of=intent.as_of, role=role,
        citations=[Citation(**c) for c in cites],
        rejected=[Citation(**c) for c in rest],
        confidence=0.5,
        text=("The model is unavailable, so I am showing the most relevant records "
              "instead of a written answer."),
        intent={"kind": "retrieval", "parser": "bm25"},
        mode="extractive",
    )
    return ans


def project_detail(con: sqlite3.Connection, project_id: str, role: str,
                   company_id: str = "demo", as_of: str | None = None) -> dict:
    """Everything the project page needs, filtered by the viewer's access.

    This exists so "Explore" can open a real page instead of redirecting to a
    search box: the project, its records, its claims and its decision history.
    """
    from .retrieve import allowed_levels

    row = con.execute(
        "SELECT project_id, project_name FROM project WHERE project_id=? AND company_id=?",
        (project_id, company_id)).fetchone()
    if not row:
        return {"ok": False, "error": "no such project"}

    levels = sorted(allowed_levels(con, company_id, role))
    if not levels:
        return {"ok": True, "project": dict(row), "records": [], "claims": [],
                "timeline": []}

    marks = ",".join("?" for _ in levels)
    # the as-of date is a cutoff for everything on the page, not just the search
    cut, cut_args = ("", ())
    if as_of:
        cut, cut_args = " AND ts<=?", (as_of,)
    records = [dict(r) for r in con.execute(
        f"""SELECT record_id, kind, ts, status, visibility, title, body, author_id
            FROM record
            WHERE project_id=? AND company_id=? AND visibility IN ({marks}){cut}
            ORDER BY ts DESC LIMIT 200""",
        (project_id, company_id, *levels, *cut_args))]

    claims = [dict(r) for r in con.execute(
        f"""SELECT claim_id, record_id, attribute, value, status, ts, reason,
                   replaced_value
            FROM claim
            WHERE project_id=? AND company_id=? AND visibility IN ({marks}){cut}
            ORDER BY ts DESC""",
        (project_id, company_id, *levels, *cut_args))]

    timeline = sorted(
        ({"at": c["ts"][:10], "value": c["value"], "status": c["status"],
          "record_id": c["record_id"], "reason": c["reason"],
          "replaces": c["replaced_value"]}
         for c in claims if c["status"] != "Chatter"),
        key=lambda x: x["at"])

    return {"ok": True, "project": dict(row), "records": records, "claims": claims,
            "timeline": timeline}


# registered here because the handler is defined below the table
HANDLERS["source_lookup"] = _source_lookup
