"""What a caller may learn: refusals, prompts and lists must not leak existence.

The product claims a refusal reveals nothing. These tests hold that claim for
every surface that takes a project id, and for the suggestion list — which is
just as public as an answer.
"""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from conflux.api import app
from conflux.ingest import build_db, refresh_tenant

client = TestClient(app)

RESTRICTED = ["Ember mobile", "Juniper search", "Orion scheduler", "Tidal releases"]


def test_timeline_hides_whether_a_restricted_project_exists():
    hidden = client.get("/timeline/P005", params={"role": "Staff"})
    missing = client.get("/timeline/P999", params={"role": "Staff"})
    assert hidden.status_code == missing.status_code == 404
    assert hidden.json() == missing.json()


def test_timeline_still_works_for_what_you_may_read():
    ok = client.get("/timeline/P001", params={"role": "Staff"})
    assert ok.status_code == 200
    assert ok.json()["timeline"]


def test_timeline_lets_a_manager_read_a_restricted_project():
    ok = client.get("/timeline/P005", params={"role": "Manager"})
    assert ok.status_code == 200
    assert ok.json()["timeline"]


def test_project_detail_hides_existence_too():
    hidden = client.get("/projects/P005", params={"role": "Staff"})
    missing = client.get("/projects/P999", params={"role": "Staff"})
    assert hidden.status_code == missing.status_code == 404


def test_suggestions_do_not_name_a_project_you_cannot_read():
    staff = client.get("/questions", params={"role": "Staff"}).json()
    text = str(staff)
    assert not [p for p in RESTRICTED if p in text]


def test_suggestions_still_offer_what_a_manager_can_use():
    manager = client.get("/questions", params={"role": "Manager"}).json()
    assert sum(len(g["items"]) for g in manager["groups"]) >= 15


def test_external_gets_no_suggestions_at_all():
    """External can read nothing, so every suggestion would end in a refusal."""
    ext = client.get("/questions", params={"role": "External"}).json()
    assert ext["groups"] == []
    assert not [p for p in RESTRICTED if p in str(ext)]


# ── ingest must not take the other tenants down with it ──────────────────────

def test_refresh_tenant_keeps_other_workspaces(tmp_path):
    db = tmp_path / "t.db"
    build_db(path=db)
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.execute("INSERT INTO company (company_id,name,slug,created_at,is_demo) "
                "VALUES ('co_x','Other Co','other','2026-11-28T00:00:00',0)")
    con.execute("INSERT INTO app_user (user_id,company_id,email,password_hash,name,role,"
                "created_at) VALUES ('u1','co_x','x@y.z','h','X','admin','2026-11-28')")
    con.execute("INSERT INTO record (record_id,company_id,kind,project_id,ts,author_id,"
                "visibility,status,title,body,authority) VALUES "
                "('co_x-D1','co_x','document','co_x-P1','2026-11-01',NULL,'Internal',"
                "'Approved','t','b',5)")
    con.commit()
    con.close()

    refresh_tenant(path=db)

    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    assert con.execute("SELECT count(*) FROM company").fetchone()[0] == 2
    assert con.execute("SELECT count(*) FROM app_user WHERE company_id='co_x'").fetchone()[0] == 1
    assert con.execute("SELECT count(*) FROM record WHERE company_id='co_x'").fetchone()[0] == 1
    assert con.execute("SELECT count(*) FROM record WHERE company_id='demo'").fetchone()[0] > 600
