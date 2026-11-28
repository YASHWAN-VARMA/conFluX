"""Every question type the router supports, and that it routes to the right one."""
import pytest

from conflux.answers import answer_question
from conflux.intent import parse
from conflux.schema import Verdict

AS_OF = "2026-08-12T09:00:00"


@pytest.mark.parametrize("question,kind", [
    ("What is the current approved release window for Atlas checkout?", "current"),
    ("What was the release window for Atlas checkout before it changed?", "previous"),
    ("When did the release window change for Atlas checkout?", "timeline"),
    ("Who approved the release window for Atlas checkout?", "approver"),
    ("What is still unapproved for Atlas checkout?", "pending"),
    ("Anything I should know before I act on Atlas checkout?", "preflight"),
    ("I'm writing that the release window for Atlas checkout is Friday 18:00", "check"),
    ("Which projects use JSON for export format?", "search"),
    ("Tell me everything about Atlas checkout", "dossier"),
])
def test_router_picks_the_right_intent(con, question, kind):
    assert parse(con, question).kind == kind


def test_previous_value(con):
    a = answer_question(con, "What was the release window for Atlas checkout before it changed?",
                        "Staff", as_of=AS_OF)
    assert a.value == "Friday 18:00"
    assert "Tuesday 10:00" in a.text


def test_timeline_lists_both_approvals(con):
    a = answer_question(con, "When did the release window change for Atlas checkout?",
                        "Staff", as_of=AS_OF)
    approved = [t for t in a.timeline if t["status"] == "Approved"]
    assert [t["value"] for t in approved] == ["Friday 18:00", "Tuesday 10:00"]


def test_approver_names_a_person(con):
    a = answer_question(con, "Who approved the release window for Atlas checkout?",
                        "Staff", as_of=AS_OF)
    assert a.ask_whom and a.ask_whom[0]["name"].startswith("Staff")


def test_pending_excludes_the_approved_value(con):
    a = answer_question(con, "What is still unapproved for Atlas checkout?",
                        "Staff", as_of=AS_OF)
    assert all(i["value"] != "Tuesday 10:00" for i in a.items)
    assert any(i["status"] == "Unapproved" for i in a.items)


def test_preflight_warns_about_circulating_stale_values(con):
    a = answer_question(con,
                        "Anything I should know before I act on the release window for Atlas checkout?",
                        "Staff", as_of=AS_OF)
    assert "Friday 18:00" in a.text and "Before you do" in a.text


def test_check_detects_a_draft_contradiction(con):
    a = answer_question(con,
                        "I'm writing that the release window for Atlas checkout is Friday 18:00",
                        "Staff", as_of=AS_OF)
    assert a.check["result"] == "contradicts"
    assert a.check["conflict_status"] == "Draft"
    assert a.check["approved"] == "Tuesday 10:00"


def test_check_agrees_with_the_record(con):
    a = answer_question(con,
                        "I'm writing that the release window for Atlas checkout is Tuesday 10:00",
                        "Staff", as_of=AS_OF)
    assert a.check["result"] == "agrees"


def test_search_returns_matching_projects(con):
    a = answer_question(con, "Which projects use JSON for export format?",
                        "Manager", as_of="2026-10-07T09:00:00")
    assert {i["project"] for i in a.items} == {"Harbor identity", "Reef alerts"}


def test_search_respects_access(con):
    a = answer_question(con, "Which projects use manual review for fallback policy?",
                        "Staff", as_of="2026-10-07T09:00:00")
    # Juniper search and Tidal releases are the fallback-policy projects; both are restricted
    assert a.verdict == Verdict.ANSWER
    assert all(i["project"] not in ("Juniper search", "Tidal releases") for i in a.items)
