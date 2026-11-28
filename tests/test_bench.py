"""The practice set is the contract: full score, no leaks, real temporal behaviour."""
from conflux.bench import run, temporal_sweep


def test_practice_set_scores_perfectly(con):
    s = run(con)["summary"]
    assert s["verdict_accuracy"] == 1.0
    assert s["value_accuracy"] == 1.0
    assert s["previous_accuracy"] == 1.0
    assert s["reason_f1"] == 1.0
    assert s["leaks"] == 0


def test_every_project_changes_value_across_its_revision(con):
    sweep = temporal_sweep(con)
    assert len(sweep) == 20
    assert all(row["changed"] for row in sweep)
    assert all(row["before_value"] == row["expected_before"] for row in sweep)
    assert all(row["after_value"] == row["expected_after"] for row in sweep)
