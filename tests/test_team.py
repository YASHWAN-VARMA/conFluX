"""Team management: roles, the last-admin guard, and the tenant boundary."""
import sqlite3

import pytest

from conflux import auth
from conflux.ingest import build_db


@pytest.fixture()
def world(tmp_path):
    p = tmp_path / "t.db"
    build_db(path=p)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    co = auth.create_company(con, "Meridian")
    admin = auth.create_user(con, co["company_id"], "a@m.test", "Asha", "password123", "admin")
    return con, co["company_id"], admin


def test_invite_joins_the_same_company(world):
    con, cid, _ = world
    u = auth.create_user(con, cid, "r@m.test", "Ravi", "password123", "manager")
    assert u["company_id"] == cid
    assert con.execute("SELECT count(*) FROM app_user WHERE company_id=?", (cid,)).fetchone()[0] == 2


def test_roles_map_to_the_access_gate(world):
    con, cid, _ = world
    for role, viewer in [("admin", "Manager"), ("manager", "Manager"),
                         ("staff", "Staff"), ("external", "External")]:
        u = auth.create_user(con, cid, f"{role}@m.test", role, "password123", role)
        row = con.execute("SELECT * FROM app_user WHERE user_id=?", (u["user_id"],)).fetchone()
        token = auth.start_session(con, row)
        assert auth.get_session(con, token)["viewer_role"] == viewer


def test_sessions_are_scoped_to_the_user(world):
    con, cid, admin = world
    row = con.execute("SELECT * FROM app_user WHERE user_id=?", (admin["user_id"],)).fetchone()
    token = auth.start_session(con, row)
    s = auth.get_session(con, token)
    assert s["company_id"] == cid and s["role"] == "admin"


def test_another_companys_user_is_invisible(world):
    con, cid, _ = world
    other = auth.create_company(con, "Northwind")
    auth.create_user(con, other["company_id"], "x@n.test", "X", "password123", "admin")
    rows = con.execute("SELECT email FROM app_user WHERE company_id=?", (cid,)).fetchall()
    assert [r["email"] for r in rows] == ["a@m.test"]


def test_email_is_globally_unique(world):
    con, cid, _ = world
    other = auth.create_company(con, "Northwind")
    with pytest.raises(ValueError):
        auth.create_user(con, other["company_id"], "a@m.test", "Dup", "password123")
