"""Domain types. One answer object, four verdicts, nothing loose."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class Verdict(StrEnum):
    ANSWER = "answer"          # one authoritative value
    UNCERTAIN = "uncertain"    # evidence exists but nothing approved
    REFUSE = "refuse"          # evidence exists; the viewer may not see it
    ABSTAIN = "abstain"        # nothing in the record answers this


@dataclass
class Record:
    """One row of the organisational record: a document, message, task or meeting."""
    record_id: str
    kind: str                 # document | message | task | meeting
    project_id: str
    ts: str                   # ISO 8601, normalised
    author_id: str | None
    visibility: str           # Internal | Restricted
    status: str               # Approved | Draft | Reference | Unapproved | Ratified |
                              # Chatter | (tasks: Open/In progress/Done)
    title: str
    body: str
    supersedes: str | None = None
    source_doc: str | None = None


@dataclass
class Claim:
    """A structured assertion extracted from one record.

    `attribute` is None when the text carries a value but not the attribute name
    (e.g. "Pilot notes mention one reviewer") — the resolver infers it from the
    project's other records.
    """
    claim_id: str
    record_id: str
    project_id: str
    attribute: str | None
    value: str | None
    status: str
    ts: str
    visibility: str
    reason: str | None = None
    replaced_value: str | None = None
    alternative: str | None = None
    confidence: float = 1.0
    extractor: str = "rule"   # rule | llm


@dataclass
class Citation:
    record_id: str
    kind: str
    status: str
    quote: str
    role_in_answer: str       # current | previous | rationale | rejected

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Answer:
    verdict: Verdict
    question: str
    project_id: str | None = None
    attribute: str | None = None
    value: str | None = None
    previous_value: str | None = None
    reason: str | None = None
    as_of: str | None = None
    role: str | None = None
    citations: list[Citation] = field(default_factory=list)
    rejected: list[Citation] = field(default_factory=list)
    withheld: dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    text: str = ""
    intent: dict[str, Any] = field(default_factory=dict)
    # richer answers for the question types beyond "what is the current value"
    timeline: list[dict[str, Any]] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)
    check: dict[str, Any] = field(default_factory=dict)
    ask_whom: list[dict[str, Any]] = field(default_factory=list)
    latency_ms: int = 0
    cached: bool = False
    # which engine produced this: the deterministic ledger, or retrieval + model
    mode: str = "ledger"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["verdict"] = str(self.verdict)
        return d

    def public_dict(self) -> dict[str, Any]:
        """What a client may see. `withheld` (hidden-record counts and visibility
        classes) is audit data: it stays in the server log, never in a response."""
        d = self.to_dict()
        d.pop("withheld", None)
        return d

    @property
    def evidence_ids(self) -> list[str]:
        return sorted({c.record_id for c in self.citations})
