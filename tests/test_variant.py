"""The stress-test variant: a second schema, a second role matrix, real answers."""
import sqlite3
from pathlib import Path

import pytest

from conflux.answers import answer_question
from conflux.ingest import build_db
from conflux.pipeline import ingest_workbook
from conflux.retrieve import allowed_levels

VARIANT = Path("/Users/sai/Downloads/PS01_Missing_Context_Variant_v2.xlsx")
pytestmark = pytest.mark.skipif(not VARIANT.exists(), reason="variant workbook absent")


@pytest.fixture(scope="module")
def tenant(tmp_path_factory):
    p = tmp_path_factory.mktemp("v") / "v.db"
    build_db(path=p)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    con.execute("INSERT INTO company (company_id,name,slug,created_at,is_demo) "
                "VALUES (?,?,?,?,0)",
                ("co_v", "Variant Co", "variant", "2026-11-28T00:00:00"))
    rep = ingest_workbook(con, VARIANT, "co_v", "variant", use_model=False)
    con.commit()
    return con, rep


def test_the_file_ingests_at_all(tenant):
    _con, rep = tenant
    assert rep["records"] > 700
    assert rep["claims"] > 100


def test_it_answers_its_own_questions(tenant):
    con, _ = tenant
    got = answer_question(
        con, "What is the authoritative approved audit retention for Vanguard ledger?",
        "Executive", company_id="co_v")
    assert got.verdict == "answer"
    assert got.value == "365 days"
    assert got.previous_value == "180 days"
    assert got.citations


def test_it_reads_the_workbook_role_matrix(tenant):
    con, _ = tenant
    assert "Confidential" in allowed_levels(con, "co_v", "Lead")
    assert "Restricted" not in allowed_levels(con, "co_v", "Lead")
    assert "Restricted" in allowed_levels(con, "co_v", "Executive")
    # this workbook grants External the Public level — and nothing else
    assert allowed_levels(con, "co_v", "External") == {"Public"}


def test_lead_may_see_confidential_but_not_restricted(tenant):
    con, _ = tenant
    q = "What is the approved key rotation for Bastion vault?"   # Restricted project
    lead = answer_question(con, q, "Lead", company_id="co_v")
    exec_ = answer_question(con, q, "Executive", company_id="co_v")
    assert exec_.value is not None
    assert lead.value is None


def test_external_is_refused(tenant):
    con, _ = tenant
    got = answer_question(con, "What is the approved key rotation for Bastion vault?",
                          "External", company_id="co_v")
    assert got.value is None


def test_variant_does_not_leak_into_the_organiser_corpus(tenant):
    con, _ = tenant
    demo = answer_question(con, "What is the approved key rotation for Bastion vault?",
                           "Manager", company_id="demo")
    assert demo.value is None
