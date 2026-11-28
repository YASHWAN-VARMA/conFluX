"""A workspace must work for a workbook we have never seen.

The failure this guards against: a file with unfamiliar classification levels and
no Access_Rules sheet seeded a matrix covering only Internal/Restricted, so every
Public/Confidential record became invisible and *every* question answered
"not available" — a configuration bug that is indistinguishable from a denial.
"""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from conflux.answers import answer_question
from conflux.ingest import build_db, derive_access
from conflux.pipeline import ingest_workbook
from conflux.retrieve import allowed_levels

VARIANT = Path("/Users/sai/Downloads/PS01_Missing_Context_Variant_v2.xlsx")


@pytest.fixture(scope="module")
def no_rules(tmp_path_factory):
    """The variant with its Access_Rules sheet removed."""
    src = VARIANT
    out = tmp_path_factory.mktemp("wb") / "no_rules.xlsx"
    with pd.ExcelWriter(out) as w:
        for s in pd.ExcelFile(src).sheet_names:
            if "access" in s.lower():
                continue
            pd.read_excel(src, sheet_name=s).to_excel(w, sheet_name=s, index=False)

    db = out.parent / "t.db"
    build_db(path=db)
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.execute("INSERT INTO company (company_id,name,slug,created_at,is_demo) "
                "VALUES (?,?,?,?,0)", ("co_nr", "No Rules", "nr", "2026-11-28T00:00:00"))
    rep = ingest_workbook(con, out, "co_nr", "nr", use_model=False)
    con.commit()
    return con, rep


pytestmark = pytest.mark.skipif(not VARIANT.exists(), reason="variant absent")


def test_derive_access_covers_every_level_present():
    rules = derive_access({"Public", "Internal", "Confidential", "Restricted"})
    granted = {lv for levels in rules.values() for lv in levels}
    assert granted == {"Public", "Internal", "Confidential", "Restricted"}
    assert "Restricted" not in rules["Staff"]
    assert rules["External"] == ["Public"]


def test_derive_access_never_blinds_staff_on_a_single_level():
    assert derive_access({"Internal"})["Staff"] == ["Internal"]


def test_unknown_levels_are_not_invisible(no_rules):
    con, _ = no_rules
    earned = allowed_levels(con, "co_nr", "Manager")
    present = {r[0] for r in con.execute(
        "SELECT DISTINCT visibility FROM record WHERE company_id='co_nr'")}
    assert present <= earned, f"unreachable levels: {present - earned}"


def test_a_fresh_workbook_can_answer_its_own_questions(no_rules):
    con, _ = no_rules
    got = answer_question(con, "what is the audit retention for Vanguard ledger",
                          "Manager", company_id="co_nr")
    assert got.verdict == "answer", got.text
    assert got.value == "365 days"


def test_public_level_does_not_leak_to_external(no_rules):
    con, _ = no_rules
    got = answer_question(con, "what is the key rotation for Bastion vault",
                          "External", company_id="co_nr")
    assert got.value is None
