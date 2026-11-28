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

# Records whose text carries a value but never an attribute name; the resolver
# inherits the project's attribute for these.
NO_ATTRIBUTE = {"historical_reference", "rejected_alternative",
                "stale_mention", "unsigned_suggestion"}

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
    for name, rx in PATTERNS:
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
                                     if c.record_id.startswith("D")}),
        "messages_total": sum(1 for r in records if r.kind == "message"),
        "messages_with_claim": len({c.record_id for c in claims
                                    if c.record_id.startswith("M")}),
        "distinct_attributes": len({c.attribute for c in claims if c.attribute}),
        "attributes": sorted({c.attribute for c in claims if c.attribute}),
        "rule_coverage_pct": round(
            100 * len(covered & {d.record_id for d in docs}) / max(len(docs), 1), 1),
    }
    return claims, report


def persist(con: sqlite3.Connection, claims: list[Claim]) -> None:
    con.execute("DELETE FROM claim")
    con.executemany(
        """INSERT INTO claim (claim_id, record_id, project_id, attribute, value, status,
                              ts, visibility, reason, replaced_value, alternative,
                              confidence, extractor, authority)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(c.claim_id, c.record_id, c.project_id, c.attribute, c.value, c.status, c.ts,
          c.visibility, c.reason, c.replaced_value, c.alternative, c.confidence,
          c.extractor, AUTHORITY.get(c.status, 0)) for c in claims],
    )
    con.commit()
