"""Retrieval: filtered before ranking, and never allowed to out-vote the ledger."""
import sqlite3

import pytest

from conflux.ingest import build_db, DB_PATH
from conflux.retrieve import allowed_levels, reindex, search
from conflux.config import CORPUS_XLSX


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = tmp_path_factory.mktemp("r") / "r.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


def test_index_covers_every_record(con):
    n = con.execute("SELECT count(*) FROM record").fetchone()[0]
    assert con.execute("SELECT count(*) FROM record_fts").fetchone()[0] == n


def test_external_sees_nothing(con):
    assert search(con, "release window", "External") == []


def test_staff_never_receives_a_restricted_record(con):
    rows = search(con, "support coverage ember mobile", "Staff", limit=20)
    assert all(r["visibility"] != "Restricted" for r in rows)


def test_manager_may_receive_restricted(con):
    rows = search(con, "support coverage ember mobile", "Manager", limit=20)
    assert any(r["visibility"] == "Restricted" for r in rows)


def test_as_of_removes_later_records(con):
    rows = search(con, "release window atlas checkout", "Manager",
                  as_of="2026-08-05T00:00:00", limit=20)
    assert rows
    assert all(r["ts"] <= "2026-08-05T00:00:00" for r in rows)


def test_authority_beats_chatter_and_superseded_loses(con):
    rows = search(con, "release window atlas checkout", "Manager", limit=6)
    ids = [r["record_id"] for r in rows]
    assert "D003" in ids                      # the live approval
    assert ids[0] == "D003", ids              # ranked first
    assert rows[0]["superseded_by"] is None
    assert "D002" in ids                      # superseded, still retrievable
    assert ids.index("D003") < ids.index("D002")


def test_question_is_not_an_fts_query(con):
    """Operators and quotes must not reach the MATCH expression."""
    for hostile in ['" OR *', "NEAR(foo)", "a AND (b OR c)", '"']:
        rows = search(con, hostile, "Manager")
        assert isinstance(rows, list)
