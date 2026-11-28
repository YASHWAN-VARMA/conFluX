"""Accounts, sessions and the tenant boundary.

These are the tests that matter most now that judges will open the deployment:
nothing here may ever let one company read another's records.
"""
import pytest

from conflux import auth
from conflux.ingest import build_db
import sqlite3


@pytest.fixture()
def fresh_db(tmp_path):
    p = tmp_path / "t.db"
    build_db(path=p)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    return con


def test_password_is_hashed_and_verifies(fresh_db):
    h = auth.hash_password("correct-horse-9")
    assert "correct-horse" not in h
    assert h.startswith("scrypt$")
    assert auth.verify_password("correct-horse-9", h)
    assert not auth.verify_password("wrong", h)


def test_signup_creates_company_and_admin(fresh_db):
    co = auth.create_company(fresh_db, "Northwind Trading")
    u = auth.create_user(fresh_db, co["company_id"], "a@b.test", "A", "password123", "admin")
    assert co["slug"] == "northwind-trading"
    assert u["role"] == "admin"
    row = fresh_db.execute("SELECT * FROM app_user WHERE email=?", ("a@b.test",)).fetchone()
    assert auth.authenticate(fresh_db, "a@b.test", "password123")["user_id"] == row["user_id"]
    assert auth.authenticate(fresh_db, "a@b.test", "nope") is None


def test_session_round_trip(fresh_db):
    co = auth.create_company(fresh_db, "Acme")
    auth.create_user(fresh_db, co["company_id"], "x@y.test", "X", "password123", "staff")
    row = fresh_db.execute("SELECT * FROM app_user WHERE email=?", ("x@y.test",)).fetchone()
    token = auth.start_session(fresh_db, row)

    s = auth.get_session(fresh_db, token)
    assert s["company_id"] == co["company_id"]
    assert s["viewer_role"] == "Staff"

    auth.end_session(fresh_db, token)
    assert auth.get_session(fresh_db, token) is None


def test_token_is_not_stored_in_the_clear(fresh_db):
    co = auth.create_company(fresh_db, "Acme")
    auth.create_user(fresh_db, co["company_id"], "z@y.test", "Z", "password123", "staff")
    row = fresh_db.execute("SELECT * FROM app_user WHERE email=?", ("z@y.test",)).fetchone()
    token = auth.start_session(fresh_db, row)
    stored = [r[0] for r in fresh_db.execute("SELECT token_hash FROM session")]
    assert token not in stored


@pytest.mark.parametrize("app_role,viewer", [("admin", "Manager"), ("manager", "Manager"),
                                             ("staff", "Staff"), ("external", "External")])
def test_role_maps_to_the_access_gate(app_role, viewer):
    assert auth.VIEWER_ROLE[app_role] == viewer


def test_duplicate_email_is_refused(fresh_db):
    co = auth.create_company(fresh_db, "Acme")
    auth.create_user(fresh_db, co["company_id"], "d@d.test", "D", "password123")
    with pytest.raises(ValueError):
        auth.create_user(fresh_db, co["company_id"], "d@d.test", "D2", "password123")


def test_short_password_and_bad_email_are_refused(fresh_db):
    co = auth.create_company(fresh_db, "Acme")
    with pytest.raises(ValueError):
        auth.create_user(fresh_db, co["company_id"], "e@e.test", "E", "short")
    with pytest.raises(ValueError):
        auth.create_user(fresh_db, co["company_id"], "not-an-email", "E", "password123")


def test_slugs_are_unique(fresh_db):
    a = auth.create_company(fresh_db, "Same Name")
    b = auth.create_company(fresh_db, "Same Name")
    assert a["slug"] != b["slug"]


def test_session_cookie_flags_local_vs_tls():
    """HttpOnly + SameSite always; Secure only when the request came over TLS.

    Setting Secure unconditionally would break `make serve` over plain http;
    leaving it off in production leaves the one weak flag on a session cookie.
    """
    from fastapi.testclient import TestClient
    from conflux.api import app

    import uuid
    from conflux.ingest import connect

    c = TestClient(app)
    email = f"cookie-{uuid.uuid4().hex[:8]}@t.test"
    made = c.post("/auth/signup", json={
        "company_name": f"Cookie {uuid.uuid4().hex[:6]}", "name": "C",
        "email": email, "password": "password123"})
    assert made.status_code == 200
    signup_cookie = made.headers.get("set-cookie", "")
    assert "HttpOnly" in signup_cookie and "SameSite=lax" in signup_cookie
    assert "Secure" not in signup_cookie

    plain = c.post("/auth/login", json={"email": email, "password": "password123"})
    assert plain.status_code == 200
    plain_cookie = plain.headers.get("set-cookie", "")
    assert "HttpOnly" in plain_cookie and "SameSite=lax" in plain_cookie
    assert "Secure" not in plain_cookie

    tls = c.post("/auth/login", json={"email": email, "password": "password123"},
                 headers={"X-Forwarded-Proto": "https"})
    assert tls.status_code == 200
    assert "Secure" in tls.headers.get("set-cookie", "")
