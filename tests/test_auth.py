"""No restricted record may ever leave the system for a Staff or External viewer."""
import pytest

from conflux.resolve import resolve


@pytest.mark.parametrize("role", ["External", "Staff"])
def test_no_restricted_evidence_for_low_roles(con, role):
    restricted = {r[0] for r in con.execute(
        "SELECT record_id FROM record WHERE visibility='Restricted'")}
    projects = [r[0] for r in con.execute("SELECT DISTINCT project_id FROM record")]
    leaked = []
    for pid in projects:
        a = resolve(con, "What is the current approved decision and why did it change?",
                    role, project_id=pid)
        leaked += [eid for eid in a.evidence_ids if eid in restricted]
    assert leaked == [], f"{role} saw restricted evidence: {leaked}"


def test_manager_sees_restricted_evidence(con):
    a = resolve(con, "What is the current approved support coverage for Ember mobile?", "Manager")
    assert any(e.startswith("D") for e in a.evidence_ids)


def test_withheld_count_is_tracked_but_not_evidence(con):
    a = resolve(con, "current approved support coverage for Ember mobile", "Staff")
    assert a.withheld.get("records", 0) > 0
    assert a.citations == []
