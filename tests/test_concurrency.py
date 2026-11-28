"""Under load: no 500s, no lost answers, no uncaught conflicts.

Three things broke the moment requests overlapped:
  - two signups with the same email raced past the existence check
  - SQLite answered "database is locked" instead of waiting
  - a failed query-log write took the whole answer down with it
"""
import concurrent.futures as cf
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from conflux import api as api_mod
from conflux.api import app
from conflux.auth import create_user
from conflux.ingest import build_db, connect


def test_connections_use_wal_and_wait_for_a_writer(tmp_path):
    db = tmp_path / "w.db"
    build_db(path=db)
    con = connect(db)
    assert con.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert con.execute("PRAGMA busy_timeout").fetchone()[0] >= 1000


def test_concurrent_signups_for_one_email_yield_one_account(tmp_path):
    db = tmp_path / "race.db"
    build_db(path=db)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO company (company_id,name,slug,created_at,is_demo) "
                "VALUES ('co_r','Race','race','2026-11-29T00:00:00',0)")
    con.commit()

    def attempt(i: int):
        c = sqlite3.connect(db, timeout=10)
        try:
            create_user(c, "co_r", "same@x.test", f"P{i}", "password123", "staff")
            return "created"
        except ValueError:
            return "refused"
        except sqlite3.IntegrityError:
            return "integrity-error"
        finally:
            c.close()

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(attempt, range(8)))

    assert results.count("created") == 1, results
    assert "integrity-error" not in results, "a unique violation escaped as a raw error"


def test_a_broken_query_log_does_not_break_the_answer(monkeypatch):
    def boom(*a, **kw):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(api_mod, "log_query", boom)
    r = TestClient(app).post("/ask", json={"question": "what is the release window for Atlas checkout",
                                           "role": "Staff"})
    assert r.status_code == 200
    assert r.json()["verdict"] == "answer"


def test_parallel_questions_all_answer():
    client = TestClient(app)
    questions = ["what is the release window for Atlas checkout",
                 "what is the retention period for Beacon analytics"]

    def one(i: int):
        r = client.post("/ask", json={"question": questions[i % 2], "role": "Manager"})
        return r.status_code, r.json().get("verdict")

    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        out = list(ex.map(one, range(12)))
    assert all(code == 200 for code, _ in out), out
    assert all(v == "answer" for _, v in out), out
