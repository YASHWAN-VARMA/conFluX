"""Extraction must cover every document and reproduce the known chains."""

def test_rule_coverage_is_total(con):
    docs = con.execute("SELECT count(*) FROM record WHERE kind='document'").fetchone()[0]
    covered = con.execute(
        "SELECT count(DISTINCT record_id) FROM claim WHERE record_id LIKE 'D%'").fetchone()[0]
    assert covered == docs


def test_exactly_ten_attributes(con):
    attrs = [r[0] for r in con.execute(
        "SELECT DISTINCT attribute FROM claim WHERE attribute IS NOT NULL ORDER BY 1")]
    assert len(attrs) == 10
    assert "release window" in attrs


def test_revision_chain_is_captured(con):
    row = con.execute(
        """SELECT value, replaced_value, reason FROM claim
           WHERE record_id='D003'""").fetchone()
    assert row["value"] == "Tuesday 10:00"
    assert row["replaced_value"] == "Friday 18:00"
    assert "customer acceptance criteria" in row["reason"]


def test_unapproved_alternative_is_marked(con):
    row = con.execute(
        "SELECT value, status FROM claim WHERE record_id='D004'").fetchone()
    assert row["status"] == "Unapproved"
    assert row["value"] == "Friday 20:00"


def test_attribute_inherited_for_valueless_records(con):
    # "Pilot notes mention Friday 18:00" states no attribute; it must inherit one.
    row = con.execute(
        "SELECT attribute FROM claim WHERE record_id='M010'").fetchone()
    assert row["attribute"] == "release window"


def test_tasks_are_not_claims(con):
    assert con.execute("SELECT count(*) FROM claim WHERE record_id LIKE 'T%'").fetchone()[0] == 0
