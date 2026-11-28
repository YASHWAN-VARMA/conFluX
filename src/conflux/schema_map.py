"""Schema tolerance.

A workbook is not a contract. The organiser ships one shape, their stress-test
variant ships another, and a judge may bring a third. Refusing a file because a
column is called `doc_title` instead of `title` is a failure of the system, not
of the file.

This module maps *their* sheet and column names onto ours, and reports exactly
what it mapped, so the upload report can say "Staff_Directory → people,
full_name → name" instead of "missing sheet".

Nothing here guesses silently: every mapping is recorded, and a file we cannot
recognise at all raises with the sheets we did see.
"""
from __future__ import annotations

import re
from typing import Any

# ── sheets ──────────────────────────────────────────────────────────────────
# The first alias is the canonical name we use internally.
SHEET_ALIASES: dict[str, tuple[str, ...]] = {
    "people": ("people", "staff", "staff_directory", "employees", "team",
               "directory", "staff_list", "users"),
    "projects": ("projects", "initiatives", "projects_list", "initiative",
                 "products", "workstreams"),
    "documents": ("documents", "docs", "records", "document", "policies"),
    "messages": ("messages", "message", "chats", "comms", "slack", "emails",
                 "conversations"),
    "tasks": ("tasks", "action_items", "actions", "todos", "tickets", "work_items"),
    "meetings": ("meetings", "meeting", "sessions", "minutes", "reviews"),
}

# ── columns ─────────────────────────────────────────────────────────────────
# key → aliases, per entity. `id` and `project` are required; the rest are
# optional provided we can fall back (see REQUIRED below).
COLUMN_ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "people": {
        "person_id": ("person_id", "staff_id", "employee_id", "emp_id", "id",
                      "user_id"),
        "name": ("name", "full_name", "employee_name", "staff_name", "person"),
        "team": ("team", "department", "division", "group", "org"),
        "role": ("role", "job_role", "title", "position", "level"),
    },
    "projects": {
        "project_id": ("project_id", "initiative_id", "id", "project_key"),
        "project_name": ("project_name", "initiative_name", "name", "title",
                         "project"),
        "owner": ("owner_id", "owning_department", "lead_id", "owner"),
        "tier": ("tier", "priority", "size"),
    },
    "documents": {
        "record_id": ("record_id", "doc_id", "document_id", "id"),
        "project_id": ("project_id", "initiative_id", "project"),
        "title": ("title", "doc_title", "name", "subject", "heading"),
        "body": ("body", "content", "text", "description", "summary", "detail"),
        "ts": ("timestamp", "created_at", "date", "ts", "created", "updated_at"),
        "status": ("status", "lifecycle_status", "state", "doc_status"),
        "visibility": ("visibility", "access_level", "classification",
                       "confidentiality", "sensitivity"),
        "author_id": ("author_id", "created_by", "owner_id", "author", "sender_id"),
        "supersedes": ("supersedes_doc", "replaces_record_id", "supersedes",
                       "replaces", "superseded_by", "previous_record_id"),
        "reason": ("reason", "rationale", "why", "justification"),
    },
    "messages": {
        "record_id": ("message_id", "msg_id", "record_id", "id"),
        "project_id": ("project_id", "initiative_id", "project"),
        "body": ("body", "message_text", "text", "content", "message"),
        "ts": ("timestamp", "sent_at", "date", "ts", "created_at"),
        "author_id": ("author_id", "sender_id", "from_id", "user_id"),
        "visibility": ("visibility", "access_level", "classification"),
        "channel": ("channel", "source_channel", "room", "thread", "source"),
    },
    "tasks": {
        "record_id": ("task_id", "item_id", "record_id", "id", "ticket_id"),
        "project_id": ("project_id", "initiative_id", "project"),
        "title": ("title", "task_title", "name", "summary", "description"),
        "ts": ("due_date", "target_date", "date", "ts", "created_at"),
        "author_id": ("owner_id", "assignee_id", "assignee", "owner"),
        "visibility": ("visibility", "access_level", "classification"),
        "status": ("status", "state", "task_status"),
        "source_doc": ("source_doc", "ref_record_id", "ref_id", "document_id"),
    },
    "meetings": {
        "record_id": ("meeting_id", "session_id", "record_id", "id"),
        "project_id": ("project_id", "initiative_id", "project"),
        "body": ("transcript_excerpt", "summary_notes", "body", "notes",
                 "summary", "minutes", "transcript"),
        "ts": ("timestamp", "held_at", "date", "ts", "created_at"),
        "author_id": ("chair_id", "facilitator_id", "author_id", "owner_id"),
        "visibility": ("visibility", "access_level", "classification"),
        "title": ("title", "agenda", "subject", "topic"),
    },
}

REQUIRED: dict[str, tuple[str, ...]] = {
    "people": ("person_id", "name"),
    "projects": ("project_id", "project_name"),
    "documents": ("record_id", "project_id", "body"),
    "messages": ("record_id", "project_id", "body"),
    "tasks": ("record_id", "project_id"),
    "meetings": ("record_id", "project_id", "body"),
}

# ── values ──────────────────────────────────────────────────────────────────
STATUS_MAP = {
    "approved": "Approved", "approve": "Approved", "final": "Approved",
    "signed off": "Approved", "signed-off": "Approved", "authorised": "Approved",
    "authorized": "Approved", "active": "Approved", "published": "Approved",
    "ratified": "Ratified", "ratification": "Ratified",
    "reference": "Reference", "background": "Reference", "informational": "Reference",
    "draft": "Draft", "proposed": "Draft", "proposal": "Draft", "in review": "Draft",
    "unapproved": "Unapproved", "rejected": "Unapproved", "declined": "Unapproved",
    "superseded": "Reference", "deprecated": "Reference", "obsolete": "Reference",
    "archived": "Reference", "open": "Task", "in progress": "Task",
    "completed": "Task", "done": "Task", "closed": "Task",
}


def norm(value: Any) -> str:
    """Lowercase, collapse anything that is not a letter or digit."""
    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", str(value).strip().lower()).strip()


def resolve_sheet(sheet_names: list[str], entity: str) -> str | None:
    """Find the sheet that means `entity`, by alias then by evidence."""
    wanted = [norm(a) for a in SHEET_ALIASES[entity]]
    by_norm = {norm(s): s for s in sheet_names}
    for alias in wanted:
        if alias in by_norm:
            return by_norm[alias]
    for alias in wanted:                      # prefix / substring
        for n, original in by_norm.items():
            if n.startswith(alias) or alias in n:
                return original
    return None


def resolve_column(columns: list[str], entity: str, key: str) -> str | None:
    """Exact alias match only.

    Loose matching (prefix/suffix) looks helpful and is actively harmful:
    "record_id" suffix-matches "replaces_record_id", and "id" matches
    "facilitator_id". Anything not named explicitly is found by infer_column(),
    which looks at the values instead of guessing from a name.
    """
    aliases = [norm(a) for a in COLUMN_ALIASES.get(entity, {}).get(key, ())]
    by_norm = {norm(c): c for c in columns}
    for alias in aliases:
        if alias in by_norm:
            return by_norm[alias]
    return None


def map_columns(df, entity: str, project_ids: set[str] | None = None,
                allow_infer: bool = True) -> tuple[dict[str, str], list[str], list[str]]:
    """Return (our key → their column, unmapped columns, inferred keys)."""
    columns = list(df.columns)
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for key in COLUMN_ALIASES.get(entity, {}):
        found = resolve_column(columns, entity, key)
        if found and found not in used:
            mapping[key] = found
            used.add(found)

    inferred: list[str] = []
    if allow_infer:
        for key in REQUIRED.get(entity, ()):
            if key in mapping:
                continue
            guess = infer_column(df, key, used, project_ids)
            if guess:
                mapping[key] = guess
                used.add(guess)
                inferred.append(key)

    unmapped = [c for c in columns if c not in used]
    return mapping, unmapped, inferred


def _series(df, col):
    return df[col]


def infer_column(df, key: str, taken: set[str], project_ids: set[str] | None = None,
                 ) -> str | None:
    """Find a column by what is in it, not what it is called.

    A workbook may name its foreign key anything at all ("programme", "init",
    "ref"). The values give it away: they overlap the project ids we already
    established. Record ids are the unique column; the body is the wordiest one;
    a timestamp column is the one that parses as dates.
    """
    import pandas as pd

    free = [c for c in df.columns if c not in taken]
    if not free:
        return None

    def overlap_ratio(col: str) -> float:
        vals = {str(v).strip() for v in df[col].dropna().unique()}
        if not vals:
            return 0.0
        return len(vals & project_ids) / len(vals) if project_ids else 0.0

    if key == "project_id" and project_ids:
        best = max(free, key=overlap_ratio)
        return best if overlap_ratio(best) >= 0.5 else None

    if key in ("record_id", "project_id") and not (key == "project_id" and project_ids):
        # the projects sheet has no ids to compare against yet: its key is the
        # unique, fully-populated, string column
        for col in free:
            s = df[col]
            if s.notna().all() and s.is_unique and s.dtype == object:
                return col
        return free[0] if free else None

    if key == "body":
        def words(col: str) -> float:
            s = df[col].dropna().astype(str)
            return float(s.str.len().mean()) if len(s) else 0.0
        best = max(free, key=words)
        return best if words(best) >= 40 else None

    if key == "ts":
        for col in free:
            try:
                parsed = pd.to_datetime(df[col], errors="coerce")
            except Exception:                   # noqa: BLE001
                continue
            if parsed.notna().mean() >= 0.8:
                return col
        return None

    if key in ("title", "name", "project_name"):
        def avg_len(col: str) -> float:
            s = df[col].dropna().astype(str)
            return float(s.str.len().mean()) if len(s) else 0.0
        return max(free, key=avg_len) if free else None

    return None


def missing_required(entity: str, mapping: dict[str, str]) -> list[str]:
    return [k for k in REQUIRED.get(entity, ()) if k not in mapping]


def normalise_status(raw: Any, default: str = "Reference") -> str:
    return STATUS_MAP.get(norm(raw), default)


def normalise_visibility(raw: Any, known: set[str] | None = None,
                         default: str = "Internal") -> str:
    """Keep the workbook's own classification, tidied; do not invent a mapping."""
    text = str(raw or "").strip()
    if not text:
        return default
    if known:
        for level in known:
            if norm(level) == norm(text):
                return level
    return text[:1].upper() + text[1:]


def inspect(path) -> dict[str, Any]:
    """Describe what we could map, without writing anything."""
    import pandas as pd

    xl = pd.ExcelFile(path)
    sheets = xl.sheet_names
    found: dict[str, Any] = {"sheets": {}, "unmapped_sheets": [], "ok": False,
                             "errors": []}
    claimed: set[str] = set()

    # projects first: their ids are the foreign key every other sheet points at,
    # and those ids are what lets us find an unnamed project column elsewhere
    project_ids: set[str] = set()

    def read(entity: str):
        name = resolve_sheet(sheets, entity)
        if name is None or name in claimed:
            return None, None
        claimed.add(name)
        return name, pd.read_excel(path, sheet_name=name)

    name, df = read("projects")
    if df is not None:
        mapping, unmapped, inferred = map_columns(df, "projects")
        if "project_id" in mapping:
            project_ids = {str(v).strip() for v in df[mapping["project_id"]].dropna()}
        found["sheets"]["projects"] = {
            "sheet": name, "rows": int(df.shape[0]), "columns": mapping,
            "unmapped_columns": unmapped, "inferred": inferred,
            "missing_required": missing_required("projects", mapping)}
        if found["sheets"]["projects"]["missing_required"]:
            found["errors"].append(
                f"sheet '{name}' (projects) is missing "
                f"{', '.join(found['sheets']['projects']['missing_required'])}")

    for entity in ("people", "documents", "messages", "tasks", "meetings"):
        name, df = read(entity)
        if df is None:
            continue
        mapping, unmapped, inferred = map_columns(df, entity, project_ids)
        missing = missing_required(entity, mapping)
        found["sheets"][entity] = {
            "sheet": name, "rows": int(df.shape[0]), "columns": mapping,
            "unmapped_columns": unmapped, "inferred": inferred,
            "missing_required": missing,
        }
        if missing:
            found["errors"].append(
                f"sheet '{name}' ({entity}) is missing {', '.join(missing)} — skipped")

    found["unmapped_sheets"] = [s for s in sheets if s not in claimed]
    usable = [e for e in ("documents", "messages")
              if e in found["sheets"] and not found["sheets"][e]["missing_required"]]
    found["ok"] = bool(usable)
    if not found["ok"] and not found["errors"]:
        found["errors"].append(
            "could not find a documents or messages sheet with a usable schema. "
            f"Sheets present: {', '.join(sheets)}")
    return found
