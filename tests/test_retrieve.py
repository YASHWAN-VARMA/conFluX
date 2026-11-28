"""Retrieval arm: relevant, bounded by role, tenant and date, and never the verdict."""
import sqlite3

import pytest

from conflux import auth
from conflux.config import CORPUS_XLSX, ROLE_ALLOWED
from conflux.ingest import build_db
from conflux.pipeline import ingest_workbook
from conflux.retrieve import search, tokens

Q = "release window for Atlas checkout"


def test_tokens_drop_stopwords():
    assert tokens("What is the release window?") == ["release", "window"]


def test_finds_relevant_records_best_first(con):
    hits = search(con, Q, "Manager")
    assert hits and len(hits) <= 8
    assert hits[0]["score"] == 1.0
    assert all(hits[i]["score"] >= hits[i + 1]["score"] for i in range(len(hits) - 1))
    assert any(h["project_id"] == "P001" for h in hits[:3])
    assert {"record_id", "kind", "status", "snippet", "authoritative"} <= set(hits[0])


def test_no_match_and_empty_query(con):
    assert search(con, "zzzzqqq xylophone", "Manager") == []
    assert search(con, "the of and", "Manager") == []


def test_role_visibility_never_leaks(con):
    for role in ("External", "Staff", "Manager"):
        allowed = ROLE_ALLOWED[role]
        for h in search(con, "restricted budget approval", role, k=20):
            vis = con.execute("SELECT visibility FROM record WHERE record_id=?",
                              (h["record_id"],)).fetchone()["visibility"]
            assert vis in allowed, (role, h["record_id"], vis)
    assert search(con, Q, "External", k=20) == [] or all(
        con.execute("SELECT visibility FROM record WHERE record_id=?", (h["record_id"],)
                    ).fetchone()["visibility"] in ROLE_ALLOWED["External"]
        for h in search(con, Q, "External", k=20))


def test_unknown_role_gets_nothing(con):
    assert search(con, Q, "Intruder") == []


def test_as_of_hides_later_records(con):
    early = search(con, Q, "Manager", as_of="2026-08-01", k=20)
    late = search(con, Q, "Manager", as_of="2026-08-31", k=20)
    assert len(early) <= len(late)
    assert all(h["ts"] <= "2026-08-01T23:59:59" for h in early)


def test_project_filter(con):
    hits = search(con, "release", "Manager", project_id="P002", k=20)
    assert all(h["project_id"] == "P002" for h in hits)


def test_k_is_capped(con):
    assert len(search(con, "release window", "Manager", k=500)) <= 20


def test_tenants_are_isolated(tmp_path):
    p = tmp_path / "t.db"
    build_db(path=p)
    db = sqlite3.connect(p)
    db.row_factory = sqlite3.Row
    co = auth.create_company(db, "Acme")
    ingest_workbook(db, CORPUS_XLSX, co["company_id"], co["slug"], use_model=False)
    demo = search(db, Q, "Manager", company_id="demo", k=20)
    acme = search(db, Q, "Manager", company_id=co["company_id"], k=20)
    assert demo and acme
    assert not {h["record_id"] for h in demo} & {h["record_id"] for h in acme}
    assert all(h["record_id"].startswith(co["slug"] + "-") for h in acme)
    assert search(db, Q, "Manager", company_id="no-such-company") == []
