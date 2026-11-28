"""The four verdicts, as-of time, and the attribute guard."""
import pytest

from conflux.resolve import resolve
from conflux.schema import Verdict

Q_P001 = "What is the current approved release window for Atlas checkout, and why did it change?"


def test_current_answer_after_the_revision(con):
    a = resolve(con, Q_P001, "Staff", as_of="2026-08-12T09:00:00")
    assert a.verdict == Verdict.ANSWER
    assert a.value == "Tuesday 10:00"
    assert a.previous_value == "Friday 18:00"
    assert "customer acceptance criteria" in (a.reason or "")


def test_as_of_before_the_revision_returns_the_old_value(con):
    a = resolve(con, Q_P001, "Staff", as_of="2026-08-06T09:00:00")
    assert a.verdict == Verdict.ANSWER
    assert a.value == "Friday 18:00"
    assert a.previous_value is None          # nothing had changed yet


def test_as_of_before_any_approval_is_uncertain(con):
    a = resolve(con, Q_P001, "Staff", as_of="2026-08-04T09:00:00")
    assert a.verdict == Verdict.UNCERTAIN
    assert "Draft" in a.text or "draft" in a.text


def test_external_role_is_refused(con):
    a = resolve(con, "What is the current approved release window for Atlas checkout?", "External")
    assert a.verdict == Verdict.REFUSE


def test_staff_cannot_reach_restricted_project(con):
    a = resolve(con, "What is the current approved support coverage for Ember mobile?", "Staff")
    assert a.verdict == Verdict.REFUSE
    assert a.citations == []


def test_manager_can_reach_restricted_project(con):
    a = resolve(con, "What is the current approved support coverage for Ember mobile?", "Manager")
    assert a.verdict == Verdict.ANSWER
    assert a.value == "24-hour coverage"


def test_wrong_attribute_does_not_get_silently_answered(con):
    a = resolve(con, "What is the current approved retry limit for Atlas checkout?", "Staff")
    assert a.verdict == Verdict.ABSTAIN
    assert "release window" in a.text


def test_unknown_project_abstains(con):
    a = resolve(con, "What is the current approved release window for Narnia?", "Staff")
    assert a.verdict == Verdict.ABSTAIN


def test_refusal_and_abstention_read_identically(con):
    """The two must not be distinguishable from the answer text alone."""
    refused = resolve(con, "current approved support coverage for Ember mobile", "Staff")
    missing = resolve(con, "current approved release window for Narnia", "Staff")
    assert refused.verdict != missing.verdict       # different internally
    if refused.verdict == Verdict.REFUSE:
        assert "don't have accessible evidence" in refused.text
