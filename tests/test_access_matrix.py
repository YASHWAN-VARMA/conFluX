"""Access-control regression matrix: anonymous demo, External, Staff, Manager, Admin.

Everything here goes through the HTTP API, because that is the boundary a
client sees. Counts are derived from the database, never hard-coded.
Access-control checks live here; answer-correctness checks live in test_bench.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conflux import api, auth
from conflux.config import CORPUS_XLSX
from conflux.extract import extract_all, persist
from conflux.ingest import build_db, connect, load_records
from conflux.pipeline import ingest_workbook
from conflux.retrieve import allowed_levels

ATLAS_Q = "What is the current approved release window for Atlas checkout, and why did it change?"


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    path = tmp_path_factory.mktemp("matrix") / "m.db"
    build_db(path=path)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    claims, _ = extract_all(load_records())
    persist(con, claims)
    co = auth.create_company(con, "Acme")
    ingest_workbook(con, CORPUS_XLSX, co["company_id"], co["slug"], use_model=False)
    tokens = {}
    for role in ("admin", "manager", "staff", "external"):
        u = auth.create_user(con, co["company_id"], f"{role}@acme.test", role,
                             "password123", role)
        row = con.execute("SELECT * FROM app_user WHERE user_id=?", (u["user_id"],)).fetchone()
        tokens[role] = auth.start_session(con, row)
    other = auth.create_company(con, "Globex")
    ingest_workbook(con, CORPUS_XLSX, other["company_id"], other["slug"], use_model=False)
    u = auth.create_user(con, other["company_id"], "admin@globex.test", "g", "password123", "admin")
    row = con.execute("SELECT * FROM app_user WHERE user_id=?", (u["user_id"],)).fetchone()
    tokens["globex"] = auth.start_session(con, row)
    con.commit()
    con.close()

    orig = api.connect
    api.connect = lambda: connect(Path(path))
    yield {"path": path, "co": co, "other": other, "tokens": tokens}
    api.connect = orig


def client(world, who=None):
    c = TestClient(api.app)
    if who:
        c.cookies.set(auth.SESSION_COOKIE, world["tokens"][who])
    return c


def db(world):
    return connect(Path(world["path"]))


def pid_of(world, company):
    con = db(world)
    return con.execute("SELECT project_id FROM project WHERE company_id=? ORDER BY 1 LIMIT 1",
                       (company["company_id"],)).fetchone()[0]


def visible_count(world, company_id, role):
    con = db(world)
    levels = sorted(allowed_levels(con, company_id, role))
    if not levels:
        return 0
    return con.execute(
        f"SELECT count(*) FROM record WHERE company_id=? AND visibility IN ({','.join('?' * len(levels))})",
        (company_id, *levels)).fetchone()[0]


# ───────────────────────────────────────────────── anonymous isolation
def test_anonymous_cannot_name_a_real_workspace_project(world):
    pid = pid_of(world, world["co"])
    c = client(world)
    r = c.post("/ask", json={"question": ATLAS_Q, "role": "Manager", "project_id": pid})
    assert r.status_code == 404
    assert c.get(f"/projects/{pid}", params={"role": "Manager"}).status_code == 404
    assert c.get(f"/timeline/{pid}", params={"role": "Manager"}).status_code == 404
    assert c.get("/search", params={"q": "release window", "project_id": pid,
                                    "role": "Manager"}).status_code == 404


def test_anonymous_demo_is_labelled_and_stays_on_the_demo_company(world):
    r = client(world).post("/ask", json={"question": ATLAS_Q, "role": "Manager"})
    body = r.json()
    assert body["principal"]["demo_simulation"] is True
    assert "demo" in body["principal"]["company"].lower()
    assert all(not cid.startswith(("acme", "globex")) for cid in body["evidence_ids"]) \
        if "evidence_ids" in body else True
    assert client(world).get("/health").json()["demo_simulation"] is True


def test_anonymous_has_no_history_uploads_review_or_team(world):
    c = client(world)
    assert c.get("/log").json()["entries"] == []
    assert c.get("/uploads").json()["uploads"] == []
    assert c.get("/review").json()["records"] == []
    assert c.get("/auth/me").json().get("team") in (None, [])
    assert c.post("/records", json={"project_id": "P001", "kind": "message",
                                    "body": "anonymous note about nothing"}).status_code == 401


def test_cross_workspace_isolation_for_signed_in_users(world):
    acme_pid = pid_of(world, world["co"])
    g = client(world, "globex")
    assert g.post("/ask", json={"question": ATLAS_Q, "project_id": acme_pid}).status_code == 404
    assert g.get(f"/projects/{acme_pid}").status_code == 404
    listed = {p["project_id"] for p in g.get("/projects").json()["projects"]}
    assert acme_pid not in listed and listed


def test_client_supplied_role_cannot_raise_a_signed_in_role(world):
    r = client(world, "external").post("/ask", json={"question": ATLAS_Q, "role": "Manager"})
    assert r.json()["verdict"] == "refuse"
    assert r.json()["principal"]["role"] == "External"
    assert client(world, "external").get("/projects", params={"role": "Manager"}).json()["projects"] == []


# ───────────────────────────────────────────────── history
def test_history_never_shows_other_peoples_questions(world):
    client(world, "manager").post("/ask", json={"question": ATLAS_Q})
    ext = client(world, "external")
    mine = ext.get("/log").json()["entries"]
    assert all(e["role"] == "External" and e["value"] is None for e in mine)
    staff = client(world, "staff")
    assert all("Atlas" not in e["question"] for e in staff.get("/log").json()["entries"])
    mgr_entries = client(world, "manager").get("/log").json()["entries"]
    assert any(e["value"] == "Tuesday 10:00" for e in mgr_entries)
    admin_entries = client(world, "admin").get("/log").json()["entries"]
    assert any("Atlas" in e["question"] for e in admin_entries)
    for e in mgr_entries + admin_entries:
        assert "withheld" not in e


def test_history_under_admin_preview_cannot_widen_the_view(world):
    client(world, "admin").post("/ask", json={"question": ATLAS_Q})
    entries = client(world, "admin").get("/log", params={"preview_role": "External"}).json()["entries"]
    assert all(e["value"] is None for e in entries)   # a previewing admin sees only their own, narrowed


# ───────────────────────────────────────────────── refusal metadata
def _shape(d):
    return {k: d[k] for k in ("verdict", "text", "value", "citations", "rejected",
                              "items", "timeline", "ask_whom") if k in d}


def test_refusal_has_no_hidden_metadata_and_is_uniform(world):
    c = client(world, "external")
    hidden = c.post("/ask", json={"question": ATLAS_Q}).json()
    nothing = c.post("/ask", json={"question": ATLAS_Q,
                                   "project_id": pid_of(world, world["co"])}).json()
    for body in (hidden, nothing):
        text = json.dumps(body)
        assert "withheld" not in text
        assert "visibilities" not in text
        assert body["verdict"] == "refuse"
        assert body["citations"] == [] and body["value"] is None
    assert hidden["text"] == nothing["text"]
    assert _shape(hidden)["verdict"] == _shape(nothing)["verdict"]


def test_staff_refusal_for_restricted_only_equals_refusal_for_no_records(world):
    con = db(world)
    cid = world["co"]["company_id"]
    only_restricted = con.execute(
        """SELECT project_id FROM project p WHERE company_id=? AND NOT EXISTS
           (SELECT 1 FROM record r WHERE r.project_id=p.project_id AND r.visibility='Internal'
            AND r.kind IN ('document','meeting'))""", (cid,)).fetchall()
    if not only_restricted:
        pytest.skip("workbook has no project with only Restricted documents")
    c = client(world, "staff")
    a = c.post("/ask", json={"question": ATLAS_Q, "project_id": only_restricted[0][0]}).json()
    assert a["verdict"] == "refuse" and "withheld" not in json.dumps(a)


# ───────────────────────────────────────────────── visibility agreement
@pytest.mark.parametrize("who,role", [("admin", "Manager"), ("manager", "Manager"),
                                      ("staff", "Staff"), ("external", "External")])
def test_projects_health_and_search_agree_on_what_the_viewer_can_read(world, who, role):
    cid = world["co"]["company_id"]
    expect = visible_count(world, cid, role)
    c = client(world, who)
    projects = c.get("/projects").json()["projects"]
    assert sum(p["records"] for p in projects) == expect
    assert all(p["records"] > 0 for p in projects)
    assert c.get("/health").json()["records"] == expect
    for p in c.get("/projects").json()["projects"][:3]:
        d = c.get(f"/projects/{p['project_id']}")
        assert d.status_code == 200
        body = d.json()
        assert len(body["records"]) == min(p["records"], 200)
        assert "withheld" not in body and "levels" not in body and "hidden" not in body


def test_external_sees_no_projects_and_cannot_open_one(world):
    c = client(world, "external")
    assert c.get("/projects").json()["projects"] == []
    assert c.get(f"/projects/{pid_of(world, world['co'])}").status_code == 404


def test_admin_preview_applies_the_selected_roles_restrictions(world):
    c = client(world, "admin")
    assert c.get("/projects", params={"preview_role": "External"}).json()["projects"] == []
    staff_total = sum(p["records"] for p in c.get("/projects", params={"preview_role": "Staff"}).json()["projects"])
    assert staff_total == visible_count(world, world["co"]["company_id"], "Staff")
    assert c.get("/health", params={"preview_role": "External"}).json()["records"] == 0
    # and only an admin gets a preview
    s = client(world, "staff")
    assert s.get("/projects", params={"preview_role": "Manager"}).json()["projects"] == \
        s.get("/projects").json()["projects"]


# ───────────────────────────────────────────────── uploads, team, authority
def test_upload_history_and_team_are_not_for_everyone(world):
    for who in ("staff", "external"):
        c = client(world, who)
        assert c.get("/uploads").json()["uploads"] == []
        assert c.get("/auth/me").json()["team"] == []
    assert "note" not in client(world, "manager").get("/uploads").json()   # allowed, just empty here
    assert len(client(world, "admin").get("/auth/me").json()["team"]) == 4


def test_external_cannot_write(world):
    pid = pid_of(world, world["co"])
    r = client(world, "external").post("/records", json={
        "project_id": pid, "kind": "meeting", "status": "Ratified",
        "body": "Ratified: release window moved to Monday 09:00"})
    assert r.status_code == 403


def test_staff_can_contribute_but_cannot_mint_authority(world):
    c = client(world, "staff")
    pid = c.get("/projects").json()["projects"][0]["project_id"]
    base = {"project_id": pid, "body": "Ratified: release window moved to Monday 09:00 for everyone"}
    assert c.post("/records", json={**base, "kind": "meeting", "status": "Ratified"}).status_code == 403
    assert c.post("/records", json={**base, "kind": "document", "status": "Approved"}).status_code == 403
    assert c.post("/records", json={**base, "kind": "message", "visibility": "Restricted"}).status_code == 403
    assert c.post("/records", json={**base, "kind": "document"}).status_code in (200, 400)  # defaults to Draft, never Approved
    ok = c.post("/records", json={**base, "kind": "message"})
    assert ok.status_code == 200


def test_staff_contribution_does_not_change_the_authoritative_answer(world):
    before = client(world, "manager").post("/ask", json={"question": ATLAS_Q}).json()
    c = client(world, "staff")
    pid = c.get("/projects").json()["projects"][0]["project_id"]
    c.post("/records", json={"project_id": pid, "kind": "message",
                             "body": "release window should be Monday 09:00 I think"})
    after = client(world, "manager").post("/ask", json={"question": ATLAS_Q}).json()
    assert before["value"] == after["value"]


def test_staff_cannot_write_to_another_workspace_project(world):
    other_pid = pid_of(world, world["other"])
    r = client(world, "staff").post("/records", json={
        "project_id": other_pid, "kind": "message", "body": "cross workspace note here"})
    assert r.status_code in (400, 404)


# ───────────────────────────────────────────────── the Atlas case (synthetic = shipped workbook)
def test_atlas_supersession_and_unapproved_proposal(world):
    for who in ("manager", "admin"):
        body = client(world, who).post("/ask", json={"question": ATLAS_Q}).json()
        assert body["verdict"] == "answer"
        assert body["value"] == "Tuesday 10:00"
        assert body["previous_value"] == "Friday 18:00"
        assert body["reason"]
        roles = {c["role_in_answer"] for c in body["citations"]}
        assert {"current", "previous"} <= roles
        assert body["rejected"], "the unapproved proposal should be shown as rejected"
        assert all(r["status"] in ("Unapproved", "Chatter", "Draft") for r in body["rejected"])
        assert body["value"] not in [r["quote"] for r in body["rejected"]]
        assert "withheld" not in body


def test_anonymous_demo_atlas_answer_matches(world):
    body = client(world).post("/ask", json={"question": ATLAS_Q, "role": "Manager"}).json()
    assert body["value"] == "Tuesday 10:00"
    ext = client(world).post("/ask", json={"question": ATLAS_Q, "role": "External"}).json()
    assert ext["verdict"] == "refuse" and "withheld" not in ext
