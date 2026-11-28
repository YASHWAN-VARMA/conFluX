"""Invitation links and password reset tokens: single use, expiring, no leaks."""
import sqlite3
from datetime import datetime, timedelta

import pytest

from conflux import auth
from conflux.ingest import build_db


@pytest.fixture()
def con(tmp_path):
    p = tmp_path / "t.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    co = auth.create_company(c, "Meridian")
    admin = auth.create_user(c, co["company_id"], "a@m.test", "Asha", "password123", "admin")
    return c, co["company_id"], admin


def test_invite_creates_a_token_and_previews(con):
    c, cid, admin = con
    inv, token = auth.create_invite(c, cid, "new@m.test", "staff", admin["user_id"])
    assert inv["email"] == "new@m.test" and inv["role"] == "staff"

    preview = auth.peek_invite(c, token)
    assert preview["company_name"] == "Meridian"
    assert preview["role"] == "staff"


def test_invite_token_is_stored_hashed(con):
    c, cid, admin = con
    _inv, token = auth.create_invite(c, cid, "new@m.test", "staff", admin["user_id"])
    stored = [r[0] for r in c.execute("SELECT token_hash FROM invite")]
    assert token not in stored


def test_invite_accepts_once(con):
    c, cid, admin = con
    _inv, token = auth.create_invite(c, cid, "new@m.test", "manager", admin["user_id"])
    user = auth.accept_invite(c, token, "New Person", "password123")
    assert user["role"] == "manager"
    assert user["company_id"] == cid
    with pytest.raises(ValueError):
        auth.accept_invite(c, token, "Imposter", "password123")


def test_expired_invite_is_refused(con):
    c, cid, admin = con
    _inv, token = auth.create_invite(c, cid, "new@m.test", "staff", admin["user_id"])
    past = (datetime.now() - timedelta(days=1)).replace(microsecond=0).isoformat()
    c.execute("UPDATE invite SET expires_at=?", (past,))
    c.commit()
    assert auth.peek_invite(c, token) is None
    with pytest.raises(ValueError):
        auth.accept_invite(c, token, "Late", "password123")


def test_cannot_invite_an_existing_account(con):
    c, cid, admin = con
    with pytest.raises(ValueError):
        auth.create_invite(c, cid, "a@m.test", "staff", admin["user_id"])


def test_reset_token_changes_the_password_once(con):
    c, cid, _ = con
    _uid, token = auth.create_reset(c, "a@m.test")
    assert auth.peek_reset(c, token)["email"] == "a@m.test"

    auth.consume_reset(c, token, "brand-new-pass")
    assert auth.authenticate(c, "a@m.test", "brand-new-pass") is not None
    assert auth.authenticate(c, "a@m.test", "password123") is None

    with pytest.raises(ValueError):
        auth.consume_reset(c, token, "another-pass")


def test_reset_kills_existing_sessions(con):
    c, cid, _ = con
    row = c.execute("SELECT * FROM app_user WHERE email='a@m.test'").fetchone()
    sess = auth.start_session(c, row)
    assert auth.get_session(c, sess) is not None

    _uid, token = auth.create_reset(c, "a@m.test")
    auth.consume_reset(c, token, "brand-new-pass")
    assert auth.get_session(c, sess) is None


def test_reset_for_unknown_email_gives_nothing(con):
    c, _, _ = con
    uid, token = auth.create_reset(c, "nobody@nowhere.test")
    assert uid is None and token is None


def test_short_reset_password_is_refused(con):
    c, _, _ = con
    _uid, token = auth.create_reset(c, "a@m.test")
    with pytest.raises(ValueError):
        auth.consume_reset(c, token, "short")


def test_expired_tokens_are_purged(con):
    c, cid, admin = con
    auth.create_invite(c, cid, "x@m.test", "staff", admin["user_id"])
    past = (datetime.now() - timedelta(days=1)).replace(microsecond=0).isoformat()
    c.execute("UPDATE invite SET expires_at=?", (past,))
    c.commit()
    assert auth.purge_expired_tokens(c)["invites"] == 1
