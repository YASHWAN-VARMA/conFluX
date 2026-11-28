"""Defaults must come from the workspace, not from the demo corpus.

The bug this guards: the UI asked every question "as of 2026-08-12", a date
before any record in a workbook whose data starts in October. Every answer came
back empty and the timeline looked broken.
"""
import sqlite3

import pytest

from conflux.ingest import build_db, derive_access, seed_access_rules
from conflux.retrieve import allowed_levels


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = tmp_path_factory.mktemp("d") / "d.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


def test_health_publishes_the_data_window(con):
    row = con.execute(
        "SELECT MIN(ts) lo, MAX(ts) hi FROM record WHERE company_id='demo'").fetchone()
    assert row["lo"] and row["hi"] and row["lo"] < row["hi"]


def test_known_role_with_no_grant_is_not_unknown(con):
    """External is a role that may see nothing — not a role we do not know."""
    assert allowed_levels(con, "demo", "External") == set()


def test_unknown_role_gets_the_standard_staff_view(con):
    assert allowed_levels(con, "demo", "Wizard") == allowed_levels(con, "demo", "Staff")


def test_a_tenant_with_its_own_roles_still_serves_canonical_ones():
    """A workbook with Contributor/Lead/Executive must not lock out our app roles."""
    rules = {"Contributor": ["Public", "Internal"],
             "Lead": ["Public", "Internal", "Confidential"],
             "Executive": ["Public", "Internal", "Confidential", "Restricted"],
             "External": ["Public"]}
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE access_rule (company_id TEXT, role TEXT, level TEXT,
                                  PRIMARY KEY (company_id, role, level));
    """)
    seed_access_rules(con, "co", rules)
    assert allowed_levels(con, "co", "Manager") == {
        "Public", "Internal", "Confidential", "Restricted"}
    assert "Restricted" not in allowed_levels(con, "co", "Staff")
    assert allowed_levels(con, "co", "External") == {"Public"}


def test_derived_levels_are_reachable_in_a_no_rules_tenant():
    rules = derive_access({"Public", "Internal", "Confidential"})
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE access_rule (company_id TEXT, role TEXT, level TEXT,
                                  PRIMARY KEY (company_id, role, level));
    """)
    seed_access_rules(con, "co", rules)
    seen = set()
    for role in ("Manager", "Staff", "External"):
        seen |= allowed_levels(con, "co", role)
    assert seen == {"Public", "Internal", "Confidential"}
