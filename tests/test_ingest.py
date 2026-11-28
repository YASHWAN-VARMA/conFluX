"""The workbook must load completely, and the counts must match the brief."""
EXPECTED = {"document": 100, "message": 500, "task": 50, "meeting": 20}


def test_counts_match_the_brief(con):
    for kind, n in EXPECTED.items():
        got = con.execute("SELECT count(*) FROM record WHERE kind=?", (kind,)).fetchone()[0]
        assert got == n, f"{kind}: expected {n}, got {got}"


def test_projects_and_people(con):
    assert con.execute("SELECT count(*) FROM project").fetchone()[0] == 20
    assert con.execute("SELECT count(*) FROM person").fetchone()[0] == 30
    assert con.execute("SELECT count(DISTINCT project_id) FROM record").fetchone()[0] == 20


def test_every_record_has_a_timestamp(con):
    bad = con.execute("SELECT count(*) FROM record WHERE ts IS NULL OR ts=''").fetchone()[0]
    assert bad == 0


def test_ids_are_unique(con):
    total = con.execute("SELECT count(*) FROM record").fetchone()[0]
    distinct = con.execute("SELECT count(DISTINCT record_id) FROM record").fetchone()[0]
    assert total == distinct


def test_restricted_projects_are_exactly_the_expected_four(con):
    rows = con.execute(
        """SELECT project_id, count(*) AS n,
                  sum(visibility='Restricted') AS restricted
           FROM record GROUP BY project_id""").fetchall()
    fully = sorted(r["project_id"] for r in rows if r["n"] == r["restricted"])
    assert fully == ["P005", "P010", "P015", "P020"]
