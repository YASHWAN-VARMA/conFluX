"""Uploading a workbook must create an isolated workspace and leave demo alone."""
import sqlite3

import pytest

from conflux import auth
from conflux.pipeline import ingest_workbook, inspect_workbook
from conflux.config import CORPUS_XLSX
from conflux.ingest import DEMO_COMPANY, build_db

PREFIX = "acme-"


@pytest.fixture()
def db(tmp_path):
    p = tmp_path / "t.db"
    build_db(path=p)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    return con


@pytest.fixture()
def acme(db):
    co = auth.create_company(db, "Acme")
    report = ingest_workbook(db, CORPUS_XLSX, co["company_id"], co["slug"],
                             use_model=False)
    return db, co, report


def test_inspect_reports_the_sheets(db):
    info = inspect_workbook(CORPUS_XLSX)
    assert info["sheets"]["Documents"] == 100
    assert info["sheets"]["Messages"] == 500


def test_upload_creates_an_isolated_copy(acme):
    db, co, report = acme
    assert report["records"] == 670
    assert report["coverage"]["percent"] == 100.0
    assert report["claims_by_model"] == 0

    demo = db.execute("SELECT count(*) FROM record WHERE company_id=?",
                      (DEMO_COMPANY,)).fetchone()[0]
    mine = db.execute("SELECT count(*) FROM record WHERE company_id=?",
                      (co["company_id"],)).fetchone()[0]
    assert demo == 670 and mine == 670

    overlap = db.execute(
        """SELECT count(*) FROM record a JOIN record b
           ON a.record_id=b.record_id AND a.company_id<>b.company_id""").fetchone()[0]
    assert overlap == 0


def test_tenant_ids_are_namespaced(acme):
    db, co, _ = acme
    ids = [r[0] for r in db.execute(
        "SELECT record_id FROM record WHERE company_id=?", (co["company_id"],))]
    assert all(i.startswith(PREFIX) for i in ids)


def test_answers_stay_inside_the_tenant(acme):
    from conflux.answers import answer_question
    db, co, _ = acme
    ans = answer_question(db, "What is the current approved release window for Atlas checkout?",
                          "Manager", company_id=co["company_id"])
    assert ans.verdict == "answer"
    assert ans.value == "Tuesday 10:00"
    assert all(c.record_id.startswith(PREFIX) for c in ans.citations)


def test_demo_answers_are_unchanged(db):
    from conflux.answers import answer_question
    ans = answer_question(db, "What is the current approved release window for Atlas checkout?",
                          "Manager")
    assert ans.value == "Tuesday 10:00"
    assert {c.record_id for c in ans.citations} == {"D003", "D002", "N001"}


def test_reupload_replaces_without_touching_demo(acme):
    db, co, _ = acme
    before = db.execute("SELECT count(*) FROM record WHERE company_id=?",
                        (DEMO_COMPANY,)).fetchone()[0]
    ingest_workbook(db, CORPUS_XLSX, co["company_id"], co["slug"], use_model=False)
    assert db.execute("SELECT count(*) FROM record WHERE company_id=?",
                      (co["company_id"],)).fetchone()[0] == 670
    assert db.execute("SELECT count(*) FROM record WHERE company_id=?",
                      (DEMO_COMPANY,)).fetchone()[0] == before


def test_missing_sheets_are_rejected(db, tmp_path):
    from conflux.pipeline import WorkbookError
    import pandas as pd
    bad = tmp_path / "bad.xlsx"
    with pd.ExcelWriter(bad) as w:
        pd.DataFrame({"a": [1]}).to_excel(w, sheet_name="Documents", index=False)
    with pytest.raises(WorkbookError) as err:
        inspect_workbook(bad)
    assert "missing" in str(err.value)


def test_empty_tenant_never_borrows_the_demo_answer(db):
    """A workspace with no records must abstain — not answer from another tenant."""
    from conflux.answers import answer_question
    from conflux import auth

    co = auth.create_company(db, "Empty Co")
    ans = answer_question(db, "What is the current approved release window for Atlas checkout?",
                          "Manager", company_id=co["company_id"])

    assert ans.verdict != "answer", "an empty tenant must not answer"
    assert ans.value is None
    assert ans.citations == []


def test_tenant_answer_carries_only_its_own_ids(acme):
    """The same question answered in two tenants must cite different ids."""
    from conflux.answers import answer_question
    db, co, _ = acme

    demo = answer_question(db, "What is the current approved release window for Atlas checkout?",
                           "Manager", company_id=DEMO_COMPANY)
    mine = answer_question(db, "What is the current approved release window for Atlas checkout?",
                           "Manager", company_id=co["company_id"])

    assert demo.citations and mine.citations
    assert {c.record_id for c in demo.citations}.isdisjoint({c.record_id for c in mine.citations})
