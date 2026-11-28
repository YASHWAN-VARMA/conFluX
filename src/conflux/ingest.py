"""Workbook → SQLite. The only place that knows the spreadsheet's shape.

Everything downstream reads normalised `Record` rows, so if the organiser
changes a column name we patch this file and nothing else.
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import AUTHORITY, CORPUS_XLSX, DB_PATH
from .schema import Record

SCHEMA_VERSION = "2"

SCHEMA = """
DROP TABLE IF EXISTS record;
DROP TABLE IF EXISTS claim;
DROP TABLE IF EXISTS project;
DROP TABLE IF EXISTS person;
DROP TABLE IF EXISTS query_log;
DROP TABLE IF EXISTS meta;

CREATE TABLE record (
    record_id   TEXT PRIMARY KEY,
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

CREATE TABLE claim (
    claim_id      TEXT PRIMARY KEY,
    record_id     TEXT NOT NULL REFERENCES record(record_id),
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

CREATE TABLE project (project_id TEXT PRIMARY KEY, project_name TEXT NOT NULL);

CREATE TABLE person (
    person_id TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    team      TEXT,
    role      TEXT
);

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);

-- every question ever asked, and what the system decided. The audit story.
CREATE TABLE query_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    at         TEXT NOT NULL,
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


def load_records(path: Path = CORPUS_XLSX) -> list[Record]:
    """Read every sheet and emit one flat, typed record list."""
    def sheet(name: str) -> pd.DataFrame:
        return pd.read_excel(path, sheet_name=name)

    out: list[Record] = []

    for _, r in sheet("Documents").iterrows():
        out.append(Record(
            record_id=r.doc_id, kind="document", project_id=r.project_id,
            ts=_iso(r.timestamp), author_id=_clean(r.author_id),
            visibility=r.visibility, status=r.status,
            title=_clean(r.title) or "", body=_clean(r.body) or "",
            supersedes=_clean(r.supersedes_doc),
        ))

    for _, r in sheet("Messages").iterrows():
        out.append(Record(
            record_id=r.message_id, kind="message", project_id=r.project_id,
            ts=_iso(r.timestamp), author_id=_clean(r.author_id),
            visibility=r.visibility,
            # A message is talk until a meeting or document ratifies it.
            status="Chatter",
            title=_clean(r.channel) or "", body=_clean(r.body) or "",
        ))

    for _, r in sheet("Tasks").iterrows():
        out.append(Record(
            record_id=r.task_id, kind="task", project_id=r.project_id,
            ts=_iso(r.due_date), author_id=_clean(r.owner_id),
            visibility=r.visibility, status="Task",
            title=_clean(r.title) or "", body=_clean(r.title) or "",
            source_doc=_clean(r.source_doc),
        ))

    for _, r in sheet("Meetings").iterrows():
        out.append(Record(
            record_id=r.meeting_id, kind="meeting", project_id=r.project_id,
            ts=_iso(r.timestamp), author_id=_clean(r.chair_id),
            visibility=r.visibility,
            # Minutes record that a decision was confirmed → ratification.
            status="Ratified",
            title="meeting excerpt", body=_clean(r.transcript_excerpt) or "",
        ))

    return out


def build_db(path: Path = DB_PATH, xlsx: Path = CORPUS_XLSX) -> dict:
    """Create the database from scratch. Idempotent."""
    path.parent.mkdir(parents=True, exist_ok=True)
    records = load_records(xlsx)

    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.executemany(
        """INSERT INTO record (record_id, kind, project_id, ts, author_id, visibility,
                               status, title, body, supersedes, source_doc, authority)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(r.record_id, r.kind, r.project_id, r.ts, r.author_id, r.visibility,
          r.status, r.title, r.body, r.supersedes, r.source_doc,
          AUTHORITY.get(r.status, 0)) for r in records],
    )

    projects_df = pd.read_excel(xlsx, sheet_name="Projects")
    con.executemany("INSERT INTO project (project_id, project_name) VALUES (?,?)",
                    [(r.project_id, r.project) for _, r in projects_df.iterrows()])
    people_df = pd.read_excel(xlsx, sheet_name="People")
    con.executemany("INSERT INTO person (person_id, name, team, role) VALUES (?,?,?,?)",
                    [(r.person_id, r["name"], r.team, r.role) for _, r in people_df.iterrows()])

    counts = Counter(r.kind for r in records)
    projects = {r.project_id for r in records}
    restricted = sum(1 for r in records if r.visibility == "Restricted")
    meta = {
        "built_at": datetime.now().replace(microsecond=0).isoformat(),
        "source": xlsx.name,
        "records": len(records),
        "by_kind": json.dumps(dict(counts)),
        "projects": len(projects),
        "restricted_records": restricted,
        "schema_version": SCHEMA_VERSION,
    }
    con.executemany("INSERT INTO meta (key,value) VALUES (?,?)", list(meta.items()))
    con.commit()
    con.close()
    return meta


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    if not path.exists():
        raise SystemExit(f"No database at {path}.\n  Run: python -m conflux ingest")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        built = con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    except sqlite3.OperationalError:
        built = None
    if built is None or built["value"] != SCHEMA_VERSION:
        con.close()
        have = built["value"] if built else "unknown"
        raise SystemExit(
            f"Database schema is out of date (have {have}, need {SCHEMA_VERSION}).\n"
            f"  Run: python -m conflux ingest")
    return con


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(build_db(), indent=2))
