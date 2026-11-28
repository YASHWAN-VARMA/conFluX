"""Draft Guard reads the meaning of a sentence; project pages honour the as-of date."""
import sqlite3

import pytest

from conflux.answers import answer_question, project_detail
from conflux.ingest import build_db


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = tmp_path_factory.mktemp("g") / "t.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


def _guard(con, sentence):
    a = answer_question(con, "I'm about to write: " + sentence, "Staff", as_of="2026-08-12T09:00:00")
    return a.check.get("result")


def test_plain_agreement_still_matches(con):
    assert _guard(con, "The release window for Atlas checkout is Tuesday 10:00.") == "agrees"


def test_negated_approved_value_contradicts(con):
    assert _guard(con, "The release window for Atlas checkout is not Tuesday 10:00.") == "contradicts"


def test_either_or_is_ambiguous_not_a_match(con):
    r = _guard(con, "The release window for Atlas checkout is Tuesday 10:00 or Friday 18:00.")
    assert r == "ambiguous"


def test_project_detail_respects_as_of(con):
    early = project_detail(con, "P001", "Staff", "demo", "2026-08-06T23:59:59")
    late = project_detail(con, "P001", "Staff", "demo", "2026-08-12T23:59:59")
    assert all(r["ts"] <= "2026-08-06T23:59:59" for r in early["records"])
    assert all(c["ts"] <= "2026-08-06T23:59:59" for c in early["claims"])
    approved = [c["value"] for c in early["claims"] if c["status"] == "Approved"]
    assert "Tuesday 10:00" not in approved
    assert any(c["value"] == "Tuesday 10:00" for c in late["claims"])
