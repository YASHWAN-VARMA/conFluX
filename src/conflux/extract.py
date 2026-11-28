"""Record text → structured claims.

The corpus sentences are short and formulaic, so the primary extractor is a set
of anchored patterns rather than a model: exact, fast, debuggable, and it cannot
hallucinate. An LLM fallback exists for phrasings the rules miss — it is off by
default and reports when it fires, so "the rules covered everything" is a
measurement, not a claim.
"""
from __future__ import annotations

import re
import sqlite3
from collections import defaultdict

from .config import AUTHORITY
from .schema import Claim, Record

# Pattern → what it yields. Named groups: attr, value, old, reason, alt.
PATTERNS: list[tuple[str, re.Pattern]] = [
    ("final_revision", re.compile(
        r"Final revision:\s*(?P<attr>[^,]+?)\s+is\s+(?P<value>.+?),\s*replacing\s+"
        r"(?P<old>.+?);\s*reason:\s*(?P<reason>.+?)\.?$", re.I)),
    ("initial_approval", re.compile(
        r"(?P<attr>[a-z][a-z ]+?)\s+approved as\s+(?P<value>.+?)\s+for the initial pilot",
        re.I)),
    ("initial_proposal", re.compile(
        r"Initial proposal:\s*(?P<attr>[^=]+?)\s*=\s*(?P<value>.+?)\.\s*Subject to review",
        re.I)),
    ("meeting_confirmation", re.compile(
        r"Review of .+?:\s*(?P<reason>.+?)\.\s*The manager confirmed\s+(?P<value>.+?)\s+for\s+"
        r"(?P<attr>[a-z][a-z ]+?);\s*alternative\s+(?P<alt>.+?)\s+remains unapproved", re.I)),
    ("historical_reference", re.compile(
        r"Historical setup used\s+(?P<value>.+?);\s*check latest approved record", re.I)),
    ("rejected_alternative", re.compile(
        r"An alternative of\s+(?P<value>.+?)\s+was discussed but not approved", re.I)),
    ("stale_mention", re.compile(
        r"Pilot notes mention\s+(?P<value>.+?);\s*check the approved decision", re.I)),
    ("unsigned_suggestion", re.compile(
        r"We should consider\s+(?P<value>.+?),\s*but it is not signed off", re.I)),
]

# A second, equally regular grammar: the organiser's stress-test variant. Kept
# separate from PATTERNS so the original corpus still matches through the same
# first-tier rules and its benchmark cannot move.
VARIANT_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("baseline_approval", re.compile(
        r"Baseline approval:\s*(?P<attr>[a-z][a-z0-9 _/-]{2,40}?)\s+set to\s+"
        r"(?P<value>(?:[^.;]|\.(?=\d))+?)\s+for initial rollout", re.I)),
    ("amended_decision", re.compile(
        r"(?:Amended decision|Final revision):\s*(?P<attr>[a-z][a-z0-9 _/-]{2,40}?)\s+updated to\s+"
        r"(?P<value>(?:[^,;.]|\.(?=\d))+?),\s*superseding\s+(?P<old>(?:[^;.]|\.(?=\d))+?);\s*"
        r"rationale:\s*(?P<reason>.+?)\.?$", re.I)),
    ("draft_proposal", re.compile(
        r"Draft proposal for\s+[^:]+:\s*(?P<attr>[a-z][a-z0-9 _/-]{2,40}?)\s*=\s*"
        r"(?P<value>(?:[^.;]|\.(?=\d))+?)\.(?!\d)", re.I)),
    ("historical_baseline", re.compile(
        r"Historical baseline used\s+(?P<value>(?:[^;.]|\.(?=\d))+?)\s*;", re.I)),
    ("rejected_option", re.compile(
        r"Option of\s+(?P<value>.+?)\s+was floated in review but explicitly rejected",
        re.I)),
    ("signoff", re.compile(
        r"signed off on\s+(?P<value>.+?)\s+for\s+(?P<attr>[a-z][a-z0-9 _/-]{2,40}?)"
        r"\s*;\s*proposal\s+(?P<alt>.+?)\s+remains unapproved", re.I)),
]

# Last resort, for a workbook whose wording we have never seen. It only fires
# when no known grammar matched, so it can never change an answer on a corpus we
# already understand. Lower confidence, and never on chatter.
GENERIC = re.compile(
    r"\b(?P<attr>[a-z][a-z0-9 _/-]{2,36}?)\s+"
    r"(?:is|are|set to|updated to|changed to|raised to|lowered to|reduced to|=)\s+"
    r"(?P<value>\d[^,.;]{0,40}|[A-Z][A-Za-z0-9 .%/-]{1,40})", re.I)

# Records whose text carries a value but never an attribute name; the resolver
# inherits the project's attribute for these.
NO_ATTRIBUTE = {"historical_reference", "rejected_alternative",
                "stale_mention", "unsigned_suggestion",
                "historical_baseline", "rejected_option"}

_ATTR_CLEAN = re.compile(r"\s+")


def _norm_attr(raw: str | None) -> str | None:
    if not raw:
        return None
    a = _ATTR_CLEAN.sub(" ", raw.strip().strip(".,:;")).lower()
    return a or None


def _norm_value(raw: str | None) -> str | None:
    if not raw:
        return None
    v = raw.strip().strip(" ,;.")
    v = re.sub(r"\.$", "", v).strip()
    return v or None


def extract_claim(record: Record) -> Claim | None:
    """One claim per record, or None when the record asserts nothing answerable."""
    if record.kind == "task":          # operational, never a decision
        return None

    text = " ".join((record.body or "").split())
    for name, rx in PATTERNS + VARIANT_PATTERNS:
        m = rx.search(text)
        if not m:
            continue
        g = m.groupdict()
        attr = _norm_attr(g.get("attr")) if name not in NO_ATTRIBUTE else None
        value = _norm_value(g.get("value"))
        if not value and not g.get("reason"):
            continue
        return Claim(
            claim_id=f"C-{record.record_id}",
            record_id=record.record_id,
            project_id=record.project_id,
            attribute=attr,
            value=value,
            status=record.status,
            ts=record.ts,
            visibility=record.visibility,
            reason=_norm_value(g.get("reason")),
            replaced_value=_norm_value(g.get("old")),
            alternative=_norm_value(g.get("alt")),
            confidence=1.0,
            extractor=f"rule:{name}",
        )

    # nothing we recognise: try the structural fallback on decision records only
    if record.kind in ("document", "meeting"):
        m = GENERIC.search(text)
        if m:
            attr = _norm_attr(m.group("attr"))
            value = _norm_value(m.group("value"))
            if attr and value and len(attr.split()) <= 4:
                return Claim(
                    claim_id=f"C-{record.record_id}",
                    record_id=record.record_id,
                    project_id=record.project_id,
                    attribute=attr,
                    value=value,
                    status=record.status,
                    ts=record.ts,
                    visibility=record.visibility,
                    confidence=0.7,
                    extractor="generic",
                )
    return None


def infer_project_attributes(claims: list[Claim]) -> dict[str, str]:
    """Each project has exactly one decision attribute in this corpus.

    Take it from the records that state it (documents), most authoritative first.
    """
    votes: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for c in claims:
        if c.attribute:
            votes[c.project_id][c.attribute] += AUTHORITY.get(c.status, 0) + 1
    return {pid: max(v.items(), key=lambda kv: kv[1])[0] for pid, v in votes.items()}


def extract_all(records: list[Record]) -> tuple[list[Claim], dict]:
    _kind_of = {r.record_id: r.kind for r in records}
    claims = [c for c in (extract_claim(r) for r in records) if c]
    attrs = infer_project_attributes(claims)
    for c in claims:
        if c.attribute is None:
            c.attribute = attrs.get(c.project_id)

    docs = [r for r in records if r.kind in ("document", "meeting")]
    covered = {c.record_id for c in claims if c.attribute}
    report = {
        "documents_and_meetings": len(docs),
        "with_claim_and_attribute": len(covered & {d.record_id for d in docs}),
        "documents_total": sum(1 for r in records if r.kind == "document"),
        "documents_with_claim": len({c.record_id for c in claims
                                     if _kind_of.get(c.record_id) == "document"}),
        "messages_total": sum(1 for r in records if r.kind == "message"),
        "messages_with_claim": len({c.record_id for c in claims
                                    if _kind_of.get(c.record_id) == "message"}),
        "distinct_attributes": len({c.attribute for c in claims if c.attribute}),
        "attributes": sorted({c.attribute for c in claims if c.attribute}),
        "rule_coverage_pct": round(
            100 * len(covered & {d.record_id for d in docs}) / max(len(docs), 1), 1),
    }
    return claims, report


def persist(con: sqlite3.Connection, claims: list[Claim],
            company_id: str = "demo") -> None:
    con.execute("DELETE FROM claim WHERE company_id=?", (company_id,))
    con.executemany(
        """INSERT INTO claim (claim_id, company_id, record_id, project_id, attribute,
                              value, status, ts, visibility, reason, replaced_value,
                              alternative, confidence, extractor, authority)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(c.claim_id, company_id, c.record_id, c.project_id, c.attribute, c.value,
          c.status, c.ts, c.visibility, c.reason, c.replaced_value, c.alternative,
          c.confidence, c.extractor, AUTHORITY.get(c.status, 0)) for c in claims],
    )
    con.commit()


# ─────────────────────────────────────────── model fallback (ingest time only)
LLM_SYSTEM = """You read ONE organisational record and return the decisions it states.

Return JSON exactly like:
{"claims": [{"attribute": "release window", "value": "Tuesday 10:00",
            "reason": "why it changed, or null", "quote": "the exact sentence"}]}

Rules:
- "quote" MUST be an exact substring of the TEXT you are given. Never paraphrase it.
- "attribute" is a short lowercase noun phrase naming what the value is about.
- Do not report opinions, questions or plans. Only statements of what was decided,
  agreed or is in force.
- If the text states no decision, return {"claims": []}.
"""


def extract_with_llm(record: Record) -> list[Claim] | None:
    """Claims from prose the patterns could not parse. None means 'needs review'.

    The model chooses the attribute and the value only. The **status** is copied
    from the record, never from the model — authority stays a column.
    """
    from .llm import CLIENT, LLMUnavailable

    text = " ".join((record.body or "").split())
    if len(text) < 20:
        return None
    payload = (f"PROJECT: {record.project_id}\nKIND: {record.kind}\n"
               f"TITLE: {record.title}\nTEXT: {text[:4000]}")
    try:
        raw = CLIENT.complete_json(LLM_SYSTEM, payload)
    except LLMUnavailable:
        return None
    except Exception:                                    # noqa: BLE001
        return None

    out: list[Claim] = []
    for i, item in enumerate((raw.get("claims") or [])[:5]):
        value = _norm_value(item.get("value"))
        quote = (item.get("quote") or "").strip()
        # anti-hallucination gate: the supporting sentence must exist verbatim
        if not value or not quote or quote[:40] not in text:
            continue
        out.append(Claim(
            claim_id=f"C-{record.record_id}-{i}",
            record_id=record.record_id,
            project_id=record.project_id,
            attribute=_norm_attr(item.get("attribute")),
            value=value,
            status=record.status,          # ← never the model's opinion
            ts=record.ts,
            visibility=record.visibility,
            reason=_norm_value(item.get("reason")),
            confidence=0.6,
            extractor="llm",
        ))
    return out or None


def persist_add(con: sqlite3.Connection, claims: list[Claim],
                company_id: str = "demo") -> None:
    """Insert claims without clearing the tenant's ledger (persist() replaces)."""
    con.executemany(
        """INSERT OR REPLACE INTO claim (claim_id, company_id, record_id, project_id,
                                         attribute, value, status, ts, visibility, reason,
                                         replaced_value, alternative, confidence, extractor,
                                         authority)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(c.claim_id, company_id, c.record_id, c.project_id, c.attribute, c.value,
          c.status, c.ts, c.visibility, c.reason, c.replaced_value, c.alternative,
          c.confidence, c.extractor, AUTHORITY.get(c.status, 0)) for c in claims],
    )
    con.commit()
