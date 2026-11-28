"""Draft Guard reads meaning, not keywords; project pages honour the as-of date.

Every sentence below contains the approved value "Tuesday 10:00". Keyword
matching gets most of them wrong, which is exactly what this file pins.
"""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from conflux.answers import answer_question, project_detail
from conflux.api import app
from conflux.ingest import build_db

ATTR = "The release window for Atlas checkout"


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = tmp_path_factory.mktemp("g") / "t.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


def _guard(con, sentence):
    a = answer_question(con, "I'm about to write: " + sentence, "Staff",
                        as_of="2026-08-12T09:00:00")
    return a.check.get("result")


# ── agrees: the sentence affirms the approved value ─────────────────────────
@pytest.mark.parametrize("sentence", [
    f"{ATTR} is Tuesday 10:00.",
    f"{ATTR} was Tuesday 10:00.",
    f"{ATTR} is Tuesday 10:00, not Friday 18:00.",
    f"{ATTR} is Tuesday 10:00 and not Friday 18:00.",
    f"{ATTR} is Tuesday 10:00 instead of Friday 18:00.",
    f"{ATTR} is Tuesday 10:00, not Friday 18:00, because finance froze month-end.",
    f"{ATTR} is Tuesday 10:00 is correct.",
    f"Do not forget the {ATTR[0].lower() + ATTR[1:]} is Tuesday 10:00.",
])
def test_sentences_that_affirm_the_record(con, sentence):
    assert _guard(con, sentence) == "agrees", sentence


# ── contradicts: the sentence denies or replaces the value ──────────────────
@pytest.mark.parametrize("sentence", [
    f"{ATTR} is not Tuesday 10:00.",
    f"{ATTR} is no longer Tuesday 10:00.",
    f"{ATTR} is Tuesday 10:00 is wrong.",
    f"{ATTR} is not Tuesday 10:00, it is Friday 18:00.",
    f"{ATTR} is Friday 18:00 instead of Tuesday 10:00.",
    f"{ATTR} is Tuesday 14:00.",
    f"{ATTR} is Wednesday 09:00.",
])
def test_sentences_that_deny_the_record(con, sentence):
    assert _guard(con, sentence) == "contradicts", sentence


# ── ambiguous: more than one value, or a hedge ─────────────────────────────
@pytest.mark.parametrize("sentence", [
    f"{ATTR} is Tuesday 10:00 or Friday 18:00.",
    f"{ATTR} is Tuesday 10:00 and Friday 18:00.",
    f"{ATTR} is maybe Tuesday 10:00.",
    f"{ATTR} is probably Tuesday 10:00.",
])
def test_sentences_that_are_not_decidable(con, sentence):
    assert _guard(con, sentence) == "ambiguous", sentence


def test_the_three_verdicts_are_distinct(con):
    """A guard that says 'agrees' to everything is worse than no guard."""
    results = {
        _guard(con, f"{ATTR} is Tuesday 10:00."),
        _guard(con, f"{ATTR} is not Tuesday 10:00."),
        _guard(con, f"{ATTR} is Tuesday 10:00 or Friday 18:00."),
    }
    assert results == {"agrees", "contradicts", "ambiguous"}


# ── the project page is a function of the as-of date ───────────────────────
def test_project_detail_respects_as_of(con):
    early = project_detail(con, "P001", "Staff", "demo", "2026-08-06T23:59:59")
    late = project_detail(con, "P001", "Staff", "demo", "2026-08-12T23:59:59")
    assert all(r["ts"] <= "2026-08-06T23:59:59" for r in early["records"])
    assert all(c["ts"] <= "2026-08-06T23:59:59" for c in early["claims"])
    approved = [c["value"] for c in early["claims"] if c["status"] == "Approved"]
    assert "Tuesday 10:00" not in approved, "the 8 Aug approval must not appear on 6 Aug"
    assert any(c["value"] == "Friday 18:00" for c in early["claims"])
    assert any(c["value"] == "Tuesday 10:00" for c in late["claims"])


def test_project_detail_agrees_with_search_at_the_same_date(con):
    """Search and the project page must never disagree about a date."""
    as_of = "2026-08-06T09:00:00"
    asked = answer_question(con, "what is the approved release window for Atlas checkout",
                            "Staff", as_of=as_of)
    page = project_detail(con, "P001", "Staff", "demo", as_of)
    approved = [c for c in page["claims"] if c["status"] == "Approved"]
    newest = max(approved, key=lambda c: c["ts"]) if approved else None
    assert newest is not None
    assert newest["value"] == asked.value


def test_the_api_applies_as_of_to_the_project_page():
    body = TestClient(app).get("/projects/P001", params={
        "role": "Staff", "as_of": "2026-08-06T23:59:59"}).json()
    assert all(c["ts"] <= "2026-08-06T23:59:59" for c in body["claims"])
    assert all(r["ts"] <= "2026-08-06T23:59:59" for r in body["records"])
