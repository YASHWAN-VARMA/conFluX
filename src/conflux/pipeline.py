"""Workbook in, working memory out.

Three steps, each of which can fail independently and is reported to the user:

    inspect   — is this the right kind of file? which sheets, how many rows?
    ingest    — normalise into records/projects/people for ONE tenant
    extract   — claims from those records; rules first, model only for the rest

The report is the product: "670 records, 240 claims, 87% by rules, 3 documents need
review" tells an admin exactly how much they can trust the workspace.
"""
from __future__ import annotations

import hashlib
import shutil
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import ROOT
from .extract import extract_all, extract_with_llm, persist
from .ingest import REQUIRED_SHEETS, insert_tenant_data, load_records

UPLOAD_DIR = ROOT / "data" / "uploads"


class WorkbookError(ValueError):
    """The file is not something we can ingest. The message is shown to the user."""


# ───────────────────────────────────────────────────────────── inspect
def inspect_workbook(path: Path) -> dict:
    """Work out what this workbook is, before we write anything.

    We no longer require a fixed set of sheet names: a file is valid if we can
    find a documents or messages table with the columns we need. The mapping is
    returned so the upload report can show exactly how their columns were read.
    """
    from . import schema_map

    try:
        report = schema_map.inspect(path)
    except Exception as exc:                        # noqa: BLE001
        raise WorkbookError(f"that file could not be read as a spreadsheet ({exc})") from exc

    if not report["ok"]:
        raise WorkbookError(
            "; ".join(report["errors"]) or
            "that workbook does not contain recognisable documents or messages.")

    for entity, info in report["sheets"].items():
        if info["missing_required"]:
            report["errors"].append(
                f"sheet '{info['sheet']}' ({entity}) is missing "
                f"{', '.join(info['missing_required'])} — skipped")

    # A PS-01 workbook without projects cannot answer anything: every record is
    # addressed by project, and the resolver works project-first. Accepting one
    # would silently replace a working workspace with something unusable.
    if "projects" not in report["sheets"]:
        raise WorkbookError(
            "that workbook has no projects sheet, so none of its records could be "
            "looked up. Expected a sheet of projects (or initiatives) with an id and "
            "a name; nothing in your workspace was changed.")

    counts = {i["sheet"]: i["rows"] for i in report["sheets"].values()}
    if not any(counts.values()):
        raise WorkbookError("the workbook has the right columns but no rows")

    return {
        "ok": True,
        "sheets": counts,
        "mapping": {e: i["columns"] for e, i in report["sheets"].items()},
        "sheet_names": {e: i["sheet"] for e, i in report["sheets"].items()},
        "unmapped_columns": {e: i["unmapped_columns"] for e, i in report["sheets"].items()
                             if i["unmapped_columns"]},
        "missing": [],
        "empty_sheets": [k for k, v in counts.items() if v == 0],
        "unmapped_sheets": report.get("unmapped_sheets", []),
        "warnings": report["errors"] + (
            [f"ignored sheet(s) we do not recognise: {', '.join(report['unmapped_sheets'])}"]
            if report.get("unmapped_sheets") else []),
        "inferred_columns": {e: i.get("inferred", []) for e, i in report["sheets"].items()
                             if i.get("inferred")},
        "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16],
    }


# ───────────────────────────────────────────────────────────── ingest
def ingest_workbook(con: sqlite3.Connection, path: Path, company_id: str,
                    slug: str, *, use_model: bool = True,
                    model_budget: int = 40) -> dict:
    """Replace one tenant's memory with this workbook, then extract claims."""
    report = inspect_workbook(path)
    prefix = f"{slug}-" if slug and slug != "demo" else ""

    # the prefix must not already belong to somebody else
    clash = con.execute(
        "SELECT 1 FROM record WHERE project_id LIKE ? AND company_id<>? LIMIT 1",
        (f"{prefix}%", company_id)).fetchone()
    if clash:
        raise WorkbookError(f"identifier prefix '{prefix}' is already in use")

    stats = insert_tenant_data(con, path, company_id, prefix=prefix, replace=True)

    records = load_records(path, prefix=prefix)
    claims, coverage = extract_all(records)
    persist(con, claims, company_id=company_id)

    # ── documents the rules could not parse ────────────────────────────────
    unparsed = [r for r in records
                if r.kind in ("document", "meeting")
                and not con.execute("SELECT 1 FROM claim WHERE record_id=?",
                                    (r.record_id,)).fetchone()]
    # Documents the rules could not parse are QUEUED, never auto-claimed. The model
    # may propose a claim, which a human then confirms. So `claims_by_model` is
    # always 0 by construction — that is the guarantee, not an accident.
    suggestions = 0
    needs_review: list[str] = []
    model_used = 0
    for rec in unparsed[:model_budget] if use_model else []:
        got = extract_with_llm(rec)
        model_used += 1
        sug = got[0] if got else None
        suggestions += 1 if sug else 0
        con.execute(
            """INSERT OR REPLACE INTO review (record_id, company_id, added_at,
                                              suggested_attribute, suggested_value,
                                              suggested_reason)
               VALUES (?,?,?,?,?,?)""",
            (rec.record_id, company_id,
             datetime.now().replace(microsecond=0).isoformat(),
             sug.attribute if sug else None, sug.value if sug else None,
             sug.reason if sug else None))
        needs_review.append(rec.record_id)
    for rec in (unparsed[model_budget:] if use_model else unparsed):
        con.execute(
            "INSERT OR IGNORE INTO review (record_id, company_id, added_at) VALUES (?,?,?)",
            (rec.record_id, company_id, datetime.now().replace(microsecond=0).isoformat()))
        needs_review.append(rec.record_id)
    con.commit()
    model_claims: list = []

    total_claims = len(claims) + len(model_claims)
    # count by record kind, never by id prefix: another workbook's ids are REC-…
    kind_of = {r.record_id: r.kind for r in records}
    docs = sum(1 for r in records if r.kind == "document")
    docs_with_claim = len({c.record_id for c in claims + model_claims
                           if kind_of.get(c.record_id) == "document"})

    report.update({
        **stats,
        "claims": total_claims,
        "claims_by_rule": len(claims),
        "claims_by_model": 0,
        "suggestions": suggestions,
        "model_calls": model_used,
        "needs_review": needs_review[:25],
        "needs_review_count": len(needs_review),
        "coverage": {
            "documents": docs,
            "documents_with_claim": docs_with_claim,
            "percent": round(100 * docs_with_claim / max(docs, 1), 1),
        },
        "attributes": coverage.get("attributes", []),
        "warnings": [],
    })
    if needs_review:
        report["warnings"].append(
            f"{len(needs_review)} document(s) could not be parsed automatically and are "
            f"listed for review. They are stored, searchable and citable, but will not "
            f"answer questions until a claim is confirmed.")
    if docs and docs_with_claim < docs:
        report["warnings"].append(
            f"{docs - docs_with_claim} of {docs} documents have no extracted claim.")
    return report


# ───────────────────────────────────────────────────────────── upload
def store_upload(con: sqlite3.Connection, upload, company_id: str,
                 user_id: str | None, raw: bytes) -> tuple[Path, dict]:
    """Persist the file, ingest it, and record the attempt."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = Path(getattr(upload, "filename", "upload.xlsx")).name
    if not name.lower().endswith((".xlsx", ".xlsm")):
        raise WorkbookError("only .xlsx workbooks are supported right now")
    if len(raw) > 25 * 1024 * 1024:
        raise WorkbookError("that file is larger than 25 MB")

    digest = hashlib.sha256(raw).hexdigest()
    target = UPLOAD_DIR / f"{uuid.uuid4().hex[:12]}-{name}"
    target.write_bytes(raw)

    upload_id = f"up_{uuid.uuid4().hex[:10]}"
    now = datetime.now().replace(microsecond=0).isoformat()

    def record_failure(message: str) -> None:
        con.execute(
            "INSERT INTO upload (upload_id,company_id,filename,sha256,uploaded_by,"
            "created_at,status,report_json) VALUES (?,?,?,?,?,?,?,?)",
            (upload_id, company_id, name, digest, user_id, now, "failed", message))
        con.commit()
        target.unlink(missing_ok=True)

    try:
        report = ingest_workbook(con, target, company_id,
                                 slug=_company_slug(con, company_id))
        # "partial" means we lost decision coverage, not that a couple of notes
        # need a human glance: the review queue is a feature, not a failure.
        cov = (report.get("coverage") or {}).get("percent", 100)
        status = "ok" if cov >= 60 else "partial"
    except WorkbookError as exc:
        record_failure(str(exc))
        raise
    except Exception as exc:                      # noqa: BLE001
        message = (f"that workbook could not be ingested "
                   f"({type(exc).__name__}: {exc}). Nothing in your workspace was changed.")
        record_failure(message)
        raise WorkbookError(message) from exc

    con.execute(
        "INSERT INTO upload (upload_id,company_id,filename,sha256,uploaded_by,"
        "created_at,status,report_json) VALUES (?,?,?,?,?,?,?,?)",
        (upload_id, company_id, name, digest, user_id, now, status,
         _json(report)))
    con.commit()
    return target, {"upload_id": upload_id, "filename": name, "status": status,
                    "report": report}


def _company_slug(con: sqlite3.Connection, company_id: str) -> str:
    row = con.execute("SELECT slug FROM company WHERE company_id=?", (company_id,)).fetchone()
    return row["slug"] if row else "company"


def _json(value) -> str:
    import json
    return json.dumps(value, default=str)


def uploads_for(con: sqlite3.Connection, company_id: str) -> list[dict]:
    rows = con.execute(
        "SELECT upload_id,filename,status,created_at FROM upload "
        "WHERE company_id=? ORDER BY created_at DESC", (company_id,)).fetchall()
    return [dict(r) for r in rows]
