"""Grounded generation: the model may write prose, never invent a source."""
import sqlite3

import pytest

from conflux import rag
from conflux.answers import answer_question
from conflux.ingest import build_db
from conflux.llm import LLMUnavailable


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = tmp_path_factory.mktemp("g") / "g.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


class FakeClient:
    def __init__(self, payload=None, boom=False):
        self.payload, self.boom = payload, boom

    def complete_json(self, system, user, temperature=0.0):
        if self.boom:
            raise LLMUnavailable("no model")
        return self.payload


def test_invented_citations_are_dropped(con):
    rows = rag.search(con, "release window atlas checkout", "Manager")
    ids = [r["record_id"] for r in rows]
    payload = {"answer": "The window is Tuesday 10:00.",
               "cites": [ids[0], "D999", "MADE-UP"], "confidence": 0.9,
               "insufficient": False}
    got = rag.generate(con, "release window atlas", "Manager", "demo",
                       rows=rows, client=FakeClient(payload))
    assert got["cites"] == [ids[0]]


def test_model_failure_falls_back_to_evidence(con, monkeypatch):
    # generate() uses the shared client, so that is what must be replaced
    monkeypatch.setattr(rag, "CLIENT", FakeClient(boom=True))
    # anchor the project: an unanchored question is now asked back before any
    # model call (see test_source_questions), which is a different path
    ans = answer_question(
        con, "what do the meetings say about customer acceptance for Atlas checkout",
        "Manager")
    assert ans.mode in ("extractive", "ledger")
    if ans.mode == "extractive":
        assert ans.citations, "must still show sources when the model is down"
        assert "unavailable" in ans.text.lower()


def test_insufficient_answer_is_not_dressed_up(con):
    rows = rag.search(con, "release window atlas checkout", "Manager")
    payload = {"answer": "The records do not say.", "cites": [],
               "confidence": 0.2, "insufficient": True}
    got = rag.generate(con, "unrelated", "Manager", "demo",
                       rows=rows, client=FakeClient(payload))
    assert got["insufficient"] is True


def test_every_citation_quote_is_verbatim(con):
    ans = answer_question(con, "what do the meetings say about customer acceptance",
                          "Manager")
    if ans.mode != "rag":
        pytest.skip("model not available in this environment")
    for c in ans.citations:
        body = con.execute("SELECT body FROM record WHERE record_id=?",
                           (c.record_id,)).fetchone()["body"]
        assert c.quote == "" or c.quote[:60] in body or c.quote in (body or "")
