""""What do the pilot notes say" is a different question from "what is approved"."""
import sqlite3

import pytest

from conflux.answers import answer_question
from conflux.ingest import build_db
from conflux.intent import parse


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = tmp_path_factory.mktemp("s") / "s.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


def test_source_questions_are_routed_to_retrieval(con):
    assert parse(con, "what do the pilot notes say about the design").kind == "source_lookup"
    assert parse(con, "how many days Pilot notes mention in Beacon analytics").kind == "source_lookup"


def test_approved_questions_stay_on_the_ledger(con):
    assert parse(con, "what is the current approved retention period").kind != "source_lookup"
    assert parse(con, "what is the authoritative value for Atlas checkout").kind != "source_lookup"


def test_pilot_notes_answer_is_the_note_not_the_approval(con):
    got = answer_question(con, "how many days Pilot notes mention in Beacon analytics",
                          "Manager")
    assert got.verdict == "answer"
    assert got.mode == "rag"
    assert "30 days" in got.text
    assert any(c.record_id.startswith("M") for c in got.citations)


def test_approved_answer_is_still_the_ledger(con):
    got = answer_question(con, "what is the approved retention period for Beacon analytics",
                          "Manager")
    assert got.mode == "ledger"
    assert got.value == "90 days"


def test_the_named_source_reaches_the_context(con):
    got = answer_question(
        con, "what do the pilot notes say about the release window for Atlas checkout",
        "Manager")
    assert got.verdict == "answer"
    assert "Friday 18:00" in got.text
