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
import re
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import schema_map
from .config import AUTHORITY, CORPUS_XLSX, DB_PATH
from .schema import Record

SCHEMA_VERSION = "7"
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
DROP TABLE IF EXISTS access_rule;
DROP TABLE IF EXISTS record_fts;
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

-- WHO MAY SEE WHICH CLASSIFICATION. Seeded per tenant: from the workbook's
-- Access_Rules sheet when it has one, otherwise from config defaults.
CREATE TABLE access_rule (
    company_id TEXT NOT NULL,
    role       TEXT NOT NULL,
    level      TEXT NOT NULL,
    PRIMARY KEY (company_id, role, level)
);

-- Full-text index over every record. Kept in its own virtual table so the
-- record table stays a plain, inspectable table.
CREATE VIRTUAL TABLE record_fts USING fts5(
    record_id  UNINDEXED,
    company_id UNINDEXED,
    text,
    tokenize = 'unicode61 remove_diacritics 2'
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


def _frames(path: Path) -> tuple[dict[str, pd.DataFrame], dict]:
    """Read every recognised sheet and rename its columns to our vocabulary.

    Two passes: projects first (their ids are the join key), then everything
    else, which lets an unnamed foreign-key column be found by its values.
    """
    from . import schema_map

    xl = pd.ExcelFile(path)
    frames: dict[str, pd.DataFrame] = {}
    report: dict[str, dict] = {}
    claimed: set[str] = set()
    project_ids: set[str] = set()

    def load(entity: str):
        sheet = schema_map.resolve_sheet(xl.sheet_names, entity)
        if sheet is None or sheet in claimed:
            return None, None
        claimed.add(sheet)
        return sheet, pd.read_excel(path, sheet_name=sheet)

    sheet, df = load("projects")
    if df is not None:
        mapping, unmapped, inferred = schema_map.map_columns(df, "projects")
        if "project_id" in mapping:
            project_ids = {str(v).strip() for v in df[mapping["project_id"]].dropna()}
        if not schema_map.missing_required("projects", mapping):
            frames["projects"] = df.rename(columns={v: k for k, v in mapping.items()})
            report["projects"] = {"sheet": sheet, "columns": mapping,
                                  "unmapped_columns": unmapped,
                                  "inferred": inferred, "rows": int(df.shape[0])}

    for entity in ("people", "documents", "messages", "tasks", "meetings"):
        sheet, df = load(entity)
        if df is None:
            continue
        mapping, unmapped, inferred = schema_map.map_columns(df, entity, project_ids)
        if schema_map.missing_required(entity, mapping):
            continue
        frames[entity] = df.rename(columns={v: k for k, v in mapping.items()})
        report[entity] = {"sheet": sheet, "columns": mapping,
                          "unmapped_columns": unmapped, "inferred": inferred,
                          "rows": int(df.shape[0])}
    return frames, report


def _levels_from_rules(path: Path) -> dict[str, list[str]] | None:
    """Read Access_Rules: role → permitted classification levels."""
    try:
        names = pd.ExcelFile(path).sheet_names
    except Exception:                       # noqa: BLE001
        return None
    sheet = next((s for s in names if "access" in s.lower()), None)
    if not sheet:
        return None
    df = pd.read_excel(path, sheet_name=sheet)
    cols = {str(c).lower(): c for c in df.columns}
    role_col = next((cols[k] for k in cols if "role" in k), None)
    level_col = next((cols[k] for k in cols if "level" in k or "permit" in k), None)
    if not role_col or not level_col:
        return None
    out: dict[str, list[str]] = {}
    for _, r in df.iterrows():
        role = str(r[role_col]).strip()
        raw = str(r[level_col])
        levels = [x.strip() for x in re.split(r"[;,/|]", raw) if x.strip()]
        levels = [x for x in levels if x.lower() not in ("none", "-", "null", "")]
        if role and role.lower() != "nan":
            out[role] = levels
    return out or None


def load_records(path: Path = CORPUS_XLSX, prefix: str = "") -> list[Record]:
    """Read every recognised sheet and emit one flat, typed record list.

    Sheet and column names come from `schema_map`, so the organiser workbook,
    its stress-test variant, and a judge's own export all work. `prefix`
    namespaces every identifier so tenants can never collide.
    """
    frames, _report = _frames(path)
    levels = _levels_from_rules(path)
    known_levels = sorted({lv for lvs in (levels or {}).values() for lv in lvs})

    p = (lambda x: f"{prefix}{x}") if prefix else (lambda x: x)
    out: list[Record] = []
    seen: dict[str, int] = {}

    def add(rec: Record) -> None:
        """Append, keeping the last row with a given id.

        Real workbooks repeat rows — export artefacts, copy-paste, a project
        listed twice. A repeated id used to reach the database and come back as a
        500 (UNIQUE constraint), leaving the tenant half-replaced.
        """
        if rec.record_id in seen:
            out[seen[rec.record_id]] = rec
        else:
            seen[rec.record_id] = len(out)
            out.append(rec)

    def col(df: pd.DataFrame, key: str, default: str = ""):
        return df[key] if key in df.columns else pd.Series([default] * len(df))

    if "documents" in frames:
        df = frames["documents"]
        for _, r in df.iterrows():
            sup = _clean(r.get("supersedes"))
            add(Record(
                record_id=p(_clean(r["record_id"])), kind="document",
                project_id=p(_clean(r["project_id"])),
                ts=_iso(r.get("ts")), author_id=_clean(r.get("author_id")),
                visibility=schema_map.normalise_visibility(
                    r.get("visibility"), set(known_levels)),
                status=schema_map.normalise_status(r.get("status"), "Reference"),
                title=_clean(r.get("title")) or "",
                body=_clean(r.get("body")) or "",
                supersedes=(p(sup) if sup else None),
            ))

    if "messages" in frames:
        df = frames["messages"]
        for _, r in df.iterrows():
            add(Record(
                record_id=p(_clean(r["record_id"])), kind="message",
                project_id=p(_clean(r["project_id"])),
                ts=_iso(r.get("ts")), author_id=_clean(r.get("author_id")),
                visibility=schema_map.normalise_visibility(
                    r.get("visibility"), set(known_levels)),
                status="Chatter",
                title=_clean(r.get("channel")) or "message",
                body=_clean(r.get("body")) or "",
            ))

    if "tasks" in frames:
        df = frames["tasks"]
        for _, r in df.iterrows():
            src = _clean(r.get("source_doc"))
            add(Record(
                record_id=p(_clean(r["record_id"])), kind="task",
                project_id=p(_clean(r["project_id"])),
                ts=_iso(r.get("ts")), author_id=_clean(r.get("author_id")),
                visibility=schema_map.normalise_visibility(
                    r.get("visibility"), set(known_levels)),
                status="Task",
                title=_clean(r.get("title")) or "",
                body=_clean(r.get("title")) or "",
                source_doc=(p(src) if src else None),
            ))

    if "meetings" in frames:
        df = frames["meetings"]
        for _, r in df.iterrows():
            add(Record(
                record_id=p(_clean(r["record_id"])), kind="meeting",
                project_id=p(_clean(r["project_id"])),
                ts=_iso(r.get("ts")), author_id=_clean(r.get("author_id")),
                visibility=schema_map.normalise_visibility(
                    r.get("visibility"), set(known_levels)),
                status="Ratified",
                title=_clean(r.get("title")) or "meeting excerpt",
                body=_clean(r.get("body")) or "",
            ))

    return out


def _sheet_or_none(path: Path, name: str) -> pd.DataFrame | None:
    try:
        return pd.read_excel(path, sheet_name=name)
    except (ValueError, KeyError):
        return None


REQUIRED_SHEETS = ("People", "Projects", "Documents", "Messages", "Tasks", "Meetings")


DEFAULT_ACCESS = {
    "External": (),
    "Staff": ("Internal",),
    "Manager": ("Internal", "Restricted"),
}

# How sensitive a classification is, when the workbook does not tell us.
LEVEL_RANK = {
    "public": 0, "open": 0, "external": 0, "unclassified": 0,
    "internal": 1, "private": 1, "staff": 1,
    "confidential": 2, "sensitive": 2, "secret": 3,
    "restricted": 3, "classified": 3, "top secret": 4,
}


def _rank(level: str) -> int:
    return LEVEL_RANK.get(level.strip().lower(), 2)


def derive_access(levels: set[str]) -> dict[str, list[str]]:
    """Build a role matrix from the classifications a workbook actually uses.

    A fixed default is only correct for the corpus it was written for. With
    unknown level names it grants nothing, every record becomes invisible, and
    every question answers "not available" — a configuration bug that looks
    exactly like a permission decision. So when a workbook ships no Access_Rules,
    read the matrix off the data: the most permissive role sees everything, staff
    lose the top tier, and external sees only genuinely public material.
    """
    present = sorted({lv for lv in levels if lv}, key=_rank)
    if not present:
        return dict(DEFAULT_ACCESS)
    top = max(_rank(lv) for lv in present)
    staff = [lv for lv in present if _rank(lv) < top] or list(present)
    return {
        "External": [lv for lv in present if _rank(lv) == 0],
        "Staff": staff,
        "Manager": list(present),
    }


def seed_access_rules(con: sqlite3.Connection, company_id: str,
                      rules: dict[str, list[str]] | None = None) -> int:
    """Write the role → permitted-levels matrix for one tenant.

    From the workbook's Access_Rules sheet when it has one, otherwise the
    defaults for the organiser corpus. Returns the number of rows written.
    """
    rules = dict(rules or DEFAULT_ACCESS)

    # A workbook may use its own role vocabulary (External/Contributor/Lead/
    # Executive). Our app roles are admin/manager/staff/external, so derive a
    # mapping for any canonical viewer role the workbook did not define, by
    # rank: most permissive → Manager, a plain internal role → Staff, the least
    # permissive → External. The workbook's own names are left untouched.
    ordered = sorted(rules.items(), key=lambda kv: len(kv[1]))
    if ordered:
        least = ordered[0][1]
        most = ordered[-1][1]
        middle = next(
            (lv for _r, lv in ordered
             if "Internal" in lv and "Restricted" not in lv and "Confidential" not in lv),
            ordered[len(ordered) // 2][1])
        for canonical, levels in (("External", least), ("Staff", middle),
                                  ("Manager", most)):
            rules.setdefault(canonical, levels)

    con.execute("DELETE FROM access_rule WHERE company_id=?", (company_id,))
    rows = [(company_id, role, level)
            for role, levels in rules.items() for level in levels]
    con.executemany(
        "INSERT OR IGNORE INTO access_rule (company_id, role, level) VALUES (?,?,?)", rows)
    # a role that is known but granted nothing needs a marker row: otherwise it
    # is indistinguishable from a role we have never heard of, and would inherit
    # the staff fallback.
    con.executemany(
        "INSERT OR IGNORE INTO access_rule (company_id, role, level) VALUES (?,?,'')",
        [(company_id, role) for role, levels in rules.items() if not levels])
    con.commit()
    return len(rows)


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

    frames, mapping_report = _frames(xlsx)

    if "projects" in frames:
        df = frames["projects"].drop_duplicates(subset=["project_id"], keep="last")
        con.executemany(
            "INSERT INTO project (project_id, company_id, project_name) VALUES (?,?,?)",
            [(f"{prefix}{_clean(r['project_id'])}", company_id,
              _clean(r["project_name"])[:120])
             for _, r in df.iterrows()])

    if "people" in frames:
        df = frames["people"].drop_duplicates(subset=["person_id"], keep="last")
        con.executemany(
            "INSERT INTO person (person_id, company_id, name, team, role) VALUES (?,?,?,?,?)",
            [(f"{prefix}{_clean(r['person_id'])}", company_id, _clean(r["name"]),
              _clean(r.get("team")) or "", _clean(r.get("role")) or "")
             for _, r in df.iterrows()])

    con.commit()
    from .retrieve import reindex
    reindex(con, company_id)

    rules = _levels_from_rules(xlsx)
    if not rules:
        seen = {r.visibility for r in records if r.visibility}
        rules = derive_access(seen)
    else:
        # a level nobody was granted would be invisible to everyone: grant it to
        # the most permissive role rather than silently hiding the records
        granted = {lv for lvs in rules.values() for lv in lvs}
        orphan = {r.visibility for r in records if r.visibility} - granted
        if orphan:
            widest = max(rules, key=lambda role: len(rules[role]))
            rules[widest] = sorted(set(rules[widest]) | orphan)
    seed_access_rules(con, company_id, rules)
    con.commit()

    return {
        "mapping": mapping_report,
        "access_rules": rules or DEFAULT_ACCESS,
        "records": len(records),
        "projects": len({r.project_id for r in records}),
        "people": len(frames["people"]) if "people" in frames else 0,
        "restricted_records": sum(1 for r in records if r.visibility == "Restricted"),
    }


def load_tenant(con: sqlite3.Connection, xlsx: Path, company_id: str,
                prefix: str = "") -> dict:
    """Load one workbook into one tenant: records, claims, access matrix, index.

    Shared by the full build and by the in-place refresh, so the two can never
    drift apart.
    """
    counts = Counter(r.kind for r in load_records(xlsx, prefix=prefix))
    inserted = insert_tenant_data(con, xlsx, company_id, prefix=prefix, replace=True)

    from .extract import extract_all, persist
    claims, coverage = extract_all(load_records(xlsx, prefix=prefix))
    persist(con, claims, company_id=company_id)
    seed_access_rules(con, company_id)
    con.commit()
    return {
        "records": inserted["records"],
        "projects": inserted["projects"],
        "restricted_records": inserted["restricted_records"],
        "by_kind": dict(counts),
        "claims": len(claims),
        "rule_coverage_pct": coverage.get("rule_coverage_pct", 0.0),
        "documents_with_claim": coverage.get("documents_with_claim", 0),
        "attributes": len(coverage.get("attributes", [])),
    }


def refresh_tenant(path: Path = DB_PATH, xlsx: Path = CORPUS_XLSX,
                   company_id: str = DEMO_COMPANY, prefix: str = "") -> dict:
    """Reload one tenant inside an existing database. Other tenants are untouched.

    `build_db` drops every table, which is fine for a fresh checkout and
    destructive on a live demo: it deletes other companies, their accounts and
    their uploads. This is the safe path, and it is what `make ingest` uses when
    the database already exists.
    """
    if not Path(path).exists():
        return build_db(path=path, xlsx=xlsx, company_id=company_id, prefix=prefix)

    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    if not con.execute("SELECT 1 FROM company WHERE company_id=?",
                       (company_id,)).fetchone():
        con.close()
        return build_db(path=path, xlsx=xlsx, company_id=company_id, prefix=prefix)

    meta = load_tenant(con, xlsx, company_id, prefix)
    now = datetime.now().replace(microsecond=0).isoformat()
    rows = {
        "built_at": now,
        "source": xlsx.name,
        "company_id": company_id,
        "id_prefix": prefix,
        "records": meta["records"],
        "by_kind": json.dumps(meta["by_kind"]),
        "projects": meta["projects"],
        "restricted_records": meta["restricted_records"],
        "schema_version": SCHEMA_VERSION,
        "claims": meta["claims"],
        "rule_coverage_pct": meta["rule_coverage_pct"],
        "documents_with_claim": meta["documents_with_claim"],
        "attributes": meta["attributes"],
    }
    con.executemany("INSERT OR REPLACE INTO meta (key,value) VALUES (?,?)", list(rows.items()))
    con.commit()
    con.close()
    return rows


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

    loaded = load_tenant(con, xlsx, company_id, prefix)
    meta = {
        "built_at": now,
        "source": xlsx.name,
        "company_id": company_id,
        "id_prefix": prefix,
        "records": loaded["records"],
        "by_kind": json.dumps(loaded["by_kind"]),
        "projects": loaded["projects"],
        "restricted_records": loaded["restricted_records"],
        "schema_version": SCHEMA_VERSION,
        "claims": loaded["claims"],
        "rule_coverage_pct": loaded["rule_coverage_pct"],
        "documents_with_claim": loaded["documents_with_claim"],
        "attributes": loaded["attributes"],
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
    # timeout: wait for a writer instead of failing immediately
    con = sqlite3.connect(path, timeout=10.0)
    con.row_factory = sqlite3.Row
    # WAL lets readers run while one writer holds the database; without it every
    # concurrent request that writes (signup, query log) can hit "database is
    # locked". busy_timeout covers the remaining writer-writer case.
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA busy_timeout=10000")
        con.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.OperationalError:
        pass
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
