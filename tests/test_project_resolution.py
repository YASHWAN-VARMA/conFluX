"""Which project did the question mean? Never guess between two."""
import sqlite3

import pytest

from conflux.ingest import build_db
from conflux.intent import extract_project, score_projects


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = tmp_path_factory.mktemp("i") / "i.db"
    build_db(path=p)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


def test_contrast_picks_the_wanted_project(con):
    assert extract_project(con, "i want beacon not atlas") == "P002"


def test_contrast_excludes_only_its_own_clause(con):
    assert extract_project(con, "instead of ember mobile, what about cedar onboarding?") == "P003"


def test_exact_name_wins(con):
    assert extract_project(con, "release window for atlas checkout") == "P001"


def test_two_projects_without_contrast_is_ambiguous(con):
    assert extract_project(con, "compare atlas and beacon") is None


def test_no_project_named_is_not_guessed(con):
    assert extract_project(con, "what is the release window?") is None


def test_a_common_word_is_not_a_project(con):
    """'release' must not match 'Tidal releases'."""
    assert extract_project(con, "when is the release?") is None


def test_excluded_projects_are_reported(con):
    cands = score_projects(con, "i want beacon not atlas")
    excluded = {c["project_id"] for c in cands if c["excluded"]}
    assert excluded == {"P001"}


def test_ambiguous_lists_both(con):
    cands = score_projects(con, "compare atlas and beacon")
    live = {c["project_id"] for c in cands if not c["excluded"]}
    assert {"P001", "P002"} <= live
