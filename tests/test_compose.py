"""Writing to the record: composer + review queue + the model-suggestion rule."""
import sqlite3

import pytest

from conflux import auth
from conflux.compose import ComposeError, add_record, list_review, resolve_review, dismiss_review
from conflux.ingest import build_db, insert_tenant_data, DEMO_COMPANY
from conflux.config import CORPUS_XLSX


@pytest.fixture()
def db(tmp_path):
    p = tmp_path / "t.db"
    build_db(path=p)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    return con


@pytest.fixture()
def tenant(db):
    co = auth.create_company(db, "Meridian")
    insert_tenant_data(db, CORPUS_XLSX, co["company_id"], prefix="meridian-")
    return db, co["company_id"], co["slug"], "meridian-P001"


def test_composer_extracts_a_rule_claim(tenant):
    db, cid, slug, pid = tenant
    out = add_record(db, cid, slug, project_id=pid, kind="meeting", use_model=False,
                     body="Final revision: release window is Thursday 09:00, replacing "
                          "Tuesday 10:00; reason: month-end finance freeze.")
    assert out["needs_review"] is False
    assert len(out["claims"]) == 1
    claim = out["claims"][0]
    assert claim["attribute"] == "release window"
    assert claim["value"] == "Thursday 09:00"
    assert claim["reason"] == "month-end finance freeze"


def test_composer_queues_text_with_no_decision(tenant):
    db, cid, slug, pid = tenant
    out = add_record(db, cid, slug, project_id=pid, kind="meeting", use_model=False,
                     body="We went through the backlog and agreed to talk again next week.")
    assert out["needs_review"] is True
    assert out["claims"] == []
    assert db.execute("SELECT count(*) FROM review WHERE company_id=?",
                      (cid,)).fetchone()[0] == 1


def test_model_output_never_becomes_a_claim(tenant, monkeypatch):
    """The model may propose; only a human may write to the ledger."""
    db, cid, slug, pid = tenant

    class FakeClaim:
        attribute, value, reason = "made up", "something", None

    monkeypatch.setattr("conflux.extract.extract_with_llm", lambda rec: [FakeClaim()])
    out = add_record(db, cid, slug, project_id=pid, kind="meeting", use_model=True,
                     body="Some prose that the patterns cannot parse at all, honestly.")

    assert out["needs_review"] is True
    assert out["claims"] == []
    assert db.execute("SELECT count(*) FROM claim WHERE extractor='llm'").fetchone()[0] == 0
    row = db.execute("SELECT suggested_attribute FROM review WHERE record_id=?",
                     (out["record"]["record_id"],)).fetchone()
    assert row["suggested_attribute"] == "made up"


def test_unknown_project_is_rejected(tenant):
    db, cid, slug, _ = tenant
    with pytest.raises(ComposeError):
        add_record(db, cid, slug, project_id="nope-P999", kind="meeting",
                   body="A perfectly reasonable sentence about a decision.")


def test_status_must_match_kind(tenant):
    db, cid, slug, pid = tenant
    with pytest.raises(ComposeError):
        add_record(db, cid, slug, project_id=pid, kind="meeting", status="Approved",
                   body="A perfectly reasonable sentence about a decision.")


def test_manual_claim_must_be_supported_by_the_text(tenant):
    db, cid, slug, pid = tenant
    out = add_record(db, cid, slug, project_id=pid, kind="meeting", use_model=False,
                     body="The rollout will be owned by the migration team from Monday.")
    rid = out["record"]["record_id"]

    with pytest.raises(ComposeError):
        resolve_review(db, cid, rid, attribute="release window", value="Sunday 03:00")

    ok = resolve_review(db, cid, rid, attribute="rollout owner", value="migration team")
    assert ok["status"] == "Ratified"
    assert db.execute("SELECT count(*) FROM review WHERE record_id=?", (rid,)).fetchone()[0] == 0
    assert db.execute("SELECT extractor FROM claim WHERE record_id=?", (rid,)).fetchone()[0] == "manual"


def test_dismiss_clears_the_queue(tenant):
    db, cid, slug, pid = tenant
    out = add_record(db, cid, slug, project_id=pid, kind="message", use_model=False,
                     body="Nothing decided here, just chatter about the week ahead.")
    dismiss_review(db, cid, out["record"]["record_id"])
    assert list_review(db, cid) == []


def test_review_only_shows_this_tenant(tenant):
    db, cid, slug, pid = tenant
    add_record(db, cid, slug, project_id=pid, kind="meeting", use_model=False,
               body="Nothing was decided, we only reviewed the open questions.")
    assert len(list_review(db, cid)) == 1
    assert list_review(db, DEMO_COMPANY) == []
