"""Workbook → SQLite. The only place that knows the spreadsheet's shape.

Multi-tenancy rule
------------------
Every tenant owns its identifiers. When company `acme` uploads a workbook whose
projects are P001…P020, they are stored as `acme-P001`… `acme-P020`, and the same
for records. Because every downstream query filters on `project_id` or
`record_id`, no query can ever reach another tenant's rows — isolation is a
property of the data, not of remembering to add a WHERE clause.

The demo tenant (company_id `demo`) uses an **empty prefix**, so the organiser's
corpus keeps its original ids (P001, D003, M010 …) and the judged benchmark is
unchanged.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import AUTHORITY, CORPUS_XLSX, DB_PATH
from .schema import Record

SCHEMA_VERSION = "6"
DEMO_COMPANY = "demo"

SCHEMA = """
DROP TABLE IF EXISTS record;
DROP TABLE IF EXISTS claim;
DROP TABLE IF EXISTS project;
DROP TABLE IF EXISTS person;
DROP TABLE IF EXISTS query_log;
DROP TABLE IF EXISTS upload;
DROP TABLE IF EXISTS session;
DROP TABLE IF EXISTS app_user;
DROP TABLE IF EXISTS company;
DROP TABLE IF EXISTS review;
DROP TABLE IF EXISTS invite;
DROP TABLE IF EXISTS reset;
DROP TABLE IF EXISTS meta;

-- ── tenants ────────────────────────────────────────────────────────────────
CREATE TABLE company (
    company_id  TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    slug        TEXT NOT NULL UNIQUE,       -- also the id prefix for its records
    created_at  TEXT NOT NULL,
    created_by  TEXT,                        -- app_user.user_id
    is_demo     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE app_user (
    user_id       TEXT PRIMARY KEY,
    company_id    TEXT NOT NULL REFERENCES company(company_id),
    email         TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL,             -- admin | manager | staff | external
    created_at    TEXT NOT NULL,
    last_login    TEXT
);

CREATE TABLE session (
    token_hash TEXT PRIMARY KEY,             -- sha256 of the cookie value
    user_id    TEXT NOT NULL REFERENCES app_user(user_id),
    company_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE upload (
    upload_id   TEXT PRIMARY KEY,
    company_id  TEXT NOT NULL,
    filename    TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    uploaded_by TEXT,
    created_at  TEXT NOT NULL,
    status      TEXT NOT NULL,               -- ok | partial | failed
    report_json TEXT
);

-- ── organisational record ──────────────────────────────────────────────────
CREATE TABLE record (
    record_id   TEXT PRIMARY KEY,
    company_id  TEXT NOT NULL DEFAULT 'demo',
    kind        TEXT NOT NULL,
    project_id  TEXT NOT NULL,
    ts          TEXT NOT NULL,
    author_id   TEXT,
    visibility  TEXT NOT NULL,
    status      TEXT NOT NULL,
    title       TEXT,
    body        TEXT,
    supersedes  TEXT,
    source_doc  TEXT,
    authority   INTEGER NOT NULL
);
CREATE INDEX ix_record_project ON record(project_id, visibility, ts);
CREATE INDEX ix_record_company ON record(company_id);

CREATE TABLE claim (
    claim_id      TEXT PRIMARY KEY,
    company_id    TEXT NOT NULL DEFAULT 'demo',
    record_id     TEXT NOT NULL,
    project_id    TEXT NOT NULL,
    attribute     TEXT,
    value         TEXT,
    status        TEXT NOT NULL,
    ts            TEXT NOT NULL,
    visibility    TEXT NOT NULL,
    reason        TEXT,
    replaced_value TEXT,
    alternative   TEXT,
    confidence    REAL,
    extractor     TEXT,
    authority     INTEGER NOT NULL
);
CREATE INDEX ix_claim_lookup ON claim(project_id, attribute, status, ts);
CREATE INDEX ix_claim_company ON claim(company_id);

CREATE TABLE project (
    project_id   TEXT PRIMARY KEY,
    company_id   TEXT NOT NULL DEFAULT 'demo',
    project_name TEXT NOT NULL
);

CREATE TABLE person (
    person_id  TEXT PRIMARY KEY,
    company_id TEXT NOT NULL DEFAULT 'demo',
    name       TEXT NOT NULL,
    team       TEXT,
    role       TEXT
);

-- an admin invites a teammate by email; the token is single-use and expires
CREATE TABLE invite (
    invite_id   TEXT PRIMARY KEY,
    company_id  TEXT NOT NULL,
    email       TEXT NOT NULL,
    role        TEXT NOT NULL,
    token_hash  TEXT NOT NULL,
    created_by  TEXT,
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    accepted_at TEXT
);
CREATE INDEX ix_invite_token ON invite(token_hash);

-- password reset: one live token per request, single use, 1 hour
CREATE TABLE reset (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used_at    TEXT
);

-- records stored but not yet understood by a human
CREATE TABLE review (
    record_id           TEXT PRIMARY KEY,
    company_id          TEXT NOT NULL,
    added_at            TEXT NOT NULL,
    -- what the model proposed. NEVER a claim: a human has to confirm it.
    suggested_attribute TEXT,
    suggested_value     TEXT,
    suggested_reason    TEXT
);

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE query_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    at         TEXT NOT NULL,
    company_id TEXT NOT NULL DEFAULT 'demo',
    user_id    TEXT,
    role       TEXT NOT NULL,
    question   TEXT NOT NULL,
    project_id TEXT,
    attribute  TEXT,
    verdict    TEXT NOT NULL,
    value      TEXT,
    citations  TEXT,
    withheld   TEXT,
    parser     TEXT,
    latency_ms INTEGER
);
"""


# ─────────────────────────────────────────────────────────────── helpers
def _iso(value) -> str:
    ts = pd.to_datetime(value, errors="coerce")
    if pd.isna(ts):
        return ""
    return ts.to_pydatetime().replace(microsecond=0).isoformat()


def _clean(value) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    s = str(value).strip()
    return s or None


def load_records(path: Path = CORPUS_XLSX, prefix: str = "") -> list[Record]:
    """Read every sheet and emit one flat, typed record list.

    `prefix` namespaces every identifier so tenants can never collide.
    """
    def sheet(name: str) -> pd.DataFrame:
        return pd.read_excel(path, sheet_name=name)

    p = (lambda x: f"{prefix}{x}") if prefix else (lambda x: x)
    out: list[Record] = []

    for _, r in sheet("Documents").iterrows():
        out.append(Record(
            record_id=p(r.doc_id), kind="document", project_id=p(r.project_id),
            ts=_iso(r.timestamp), author_id=_clean(r.author_id),
            visibility=r.visibility, status=r.status,
            title=_clean(r.title) or "", body=_clean(r.body) or "",
            supersedes=(p(r.supersedes_doc) if _clean(r.supersedes_doc) else None),
        ))

    for _, r in sheet("Messages").iterrows():
        out.append(Record(
            record_id=p(r.message_id), kind="message", project_id=p(r.project_id),
            ts=_iso(r.timestamp), author_id=_clean(r.author_id),
            visibility=r.visibility, status="Chatter",
            title=_clean(r.channel) or "", body=_clean(r.body) or "",
        ))

    for _, r in sheet("Tasks").iterrows():
        out.append(Record(
            record_id=p(r.task_id), kind="task", project_id=p(r.project_id),
            ts=_iso(r.due_date), author_id=_clean(r.owner_id),
            visibility=r.visibility, status="Task",
            title=_clean(r.title) or "", body=_clean(r.title) or "",
            source_doc=(p(r.source_doc) if _clean(r.source_doc) else None),
        ))

    for _, r in sheet("Meetings").iterrows():
        out.append(Record(
            record_id=p(r.meeting_id), kind="meeting", project_id=p(r.project_id),
            ts=_iso(r.timestamp), author_id=_clean(r.chair_id),
            visibility=r.visibility, status="Ratified",
            title="meeting excerpt", body=_clean(r.transcript_excerpt) or "",
        ))

    return out


def _sheet_or_none(path: Path, name: str) -> pd.DataFrame | None:
    try:
        return pd.read_excel(path, sheet_name=name)
    except (ValueError, KeyError):
        return None


REQUIRED_SHEETS = ("People", "Projects", "Documents", "Messages", "Tasks", "Meetings")


def insert_tenant_data(con: sqlite3.Connection, xlsx: Path, company_id: str,
                       prefix: str = "", replace: bool = True) -> dict:
    """Load one workbook into one tenant. Never touches another tenant's rows.

    Safe to call on a live database: it deletes only this company's records.
    """
    records = load_records(xlsx, prefix=prefix)

    if replace:
        con.execute("DELETE FROM claim  WHERE company_id=?", (company_id,))
        con.execute("DELETE FROM record WHERE company_id=?", (company_id,))
        con.execute("DELETE FROM project WHERE company_id=?", (company_id,))
        con.execute("DELETE FROM person WHERE company_id=?", (company_id,))
        con.execute("DELETE FROM review WHERE company_id=?", (company_id,))

    con.executemany(
        """INSERT INTO record (record_id, company_id, kind, project_id, ts, author_id,
                               visibility, status, title, body, supersedes, source_doc, authority)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(r.record_id, company_id, r.kind, r.project_id, r.ts, r.author_id,
          r.visibility, r.status, r.title, r.body, r.supersedes, r.source_doc,
          AUTHORITY.get(r.status, 0)) for r in records],
    )

    projects_df = _sheet_or_none(xlsx, "Projects")
    if projects_df is not None:
        con.executemany(
            "INSERT INTO project (project_id, company_id, project_name) VALUES (?,?,?)",
            [(f"{prefix}{r.project_id}", company_id, r.project)
             for _, r in projects_df.iterrows()])

    people_df = _sheet_or_none(xlsx, "People")
    if people_df is not None:
        con.executemany(
            "INSERT INTO person (person_id, company_id, name, team, role) VALUES (?,?,?,?,?)",
            [(f"{prefix}{r.person_id}", company_id, r["name"], r.team, r.role)
             for _, r in people_df.iterrows()])

    con.commit()
    return {
        "records": len(records),
        "projects": len({r.project_id for r in records}),
        "people": len(people_df) if people_df is not None else 0,
        "restricted_records": sum(1 for r in records if r.visibility == "Restricted"),
    }


def build_db(path: Path = DB_PATH, xlsx: Path = CORPUS_XLSX,
             company_id: str = DEMO_COMPANY, prefix: str = "") -> dict:
    """Create the database from scratch and load one tenant's workbook."""
    path.parent.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(path)
    con.executescript(SCHEMA)

    now = datetime.now().replace(microsecond=0).isoformat()
    con.execute("INSERT INTO company (company_id,name,slug,created_at,is_demo) VALUES (?,?,?,?,?)",
                (company_id, "Demo — Atlas checkout" if company_id == DEMO_COMPANY else company_id,
                 prefix.rstrip("-") or DEMO_COMPANY, now, int(company_id == DEMO_COMPANY)))

    counts = Counter(r.kind for r in load_records(xlsx, prefix=prefix))
    inserted = insert_tenant_data(con, xlsx, company_id, prefix=prefix, replace=False)

    # claims are part of building the index, not an optional extra step
    from .extract import extract_all, persist
    claims, coverage = extract_all(load_records(xlsx, prefix=prefix))
    persist(con, claims, company_id=company_id)
    meta = {
        "built_at": now,
        "source": xlsx.name,
        "company_id": company_id,
        "id_prefix": prefix,
        "records": inserted["records"],
        "by_kind": json.dumps(dict(counts)),
        "projects": inserted["projects"],
        "restricted_records": inserted["restricted_records"],
        "schema_version": SCHEMA_VERSION,
        "claims": len(claims),
        "rule_coverage_pct": coverage.get("rule_coverage_pct", 0.0),
        "documents_with_claim": coverage.get("documents_with_claim", 0),
        "attributes": len(coverage.get("attributes", [])),
    }
    con.executemany("INSERT INTO meta (key,value) VALUES (?,?)", list(meta.items()))
    con.commit()
    con.close()
    return meta


def add_tenant(con: sqlite3.Connection, company_id: str, name: str, slug: str) -> None:
    con.execute(
        "INSERT INTO company (company_id,name,slug,created_at,is_demo) VALUES (?,?,?,?,0)",
        (company_id, name, slug, datetime.now().replace(microsecond=0).isoformat()))
    con.commit()


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    if not path.exists():
        raise SystemExit(f"No database at {path}.\n  Run: python -m conflux ingest")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        built = con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    except sqlite3.OperationalError:
        built = None
    if built is None:
        con.close()
        raise SystemExit(f"Database has no schema_version.\n  Run: python -m conflux ingest")
    if built["value"] != SCHEMA_VERSION:
        con.close()
        raise SystemExit(
            f"Database schema is out of date (have {built['value']}, need {SCHEMA_VERSION}).\n"
            f"  Run: python -m conflux ingest")
    return con


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(build_db(), indent=2))
