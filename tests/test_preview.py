"""Admin-only role preview. The gate is server-side, not in the UI."""
import sqlite3

import pytest

from conflux import auth
from conflux.api import _principal
from conflux.ingest import build_db


@pytest.fixture()
def con(tmp_path):
    p = tmp_path / "t.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    co = auth.create_company(c, "Meridian")
    return c, co["company_id"]


def _session(c, cid, role):
    user = auth.create_user(c, cid, f"{role}@m.test", role, "password123", role)
    row = c.execute("SELECT * FROM app_user WHERE user_id=?", (user["user_id"],)).fetchone()
    return auth.start_session(c, row)


def test_admin_can_preview_another_role(con):
    c, cid = con
    token = _session(c, cid, "admin")
    who = _principal(token, "Staff", "External", con=c)
    assert who["role"] == "External"
    assert who["preview_as"] == "External"


def test_non_admin_cannot_preview(con):
    c, cid = con
    for role in ("staff", "manager"):
        token = _session(c, cid, role)
        who = _principal(token, "Staff", "External", con=c)
        assert who["preview_as"] is None
        assert who["role"] in ("Staff", "Manager")   # their own role, unchanged


def test_preview_defaults_to_off(con):
    c, cid = con
    token = _session(c, cid, "admin")
    who = _principal(token, "Staff", None, con=c)
    assert who["preview_as"] is None
    assert who["role"] == "Manager"      # an admin is a manager, full stop


def test_preview_stays_inside_the_tenant(con):
    c, cid = con
    token = _session(c, cid, "admin")
    who = _principal(token, "Staff", "External", con=c)
    assert who["company_id"] == cid
