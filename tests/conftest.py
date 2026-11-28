"""Shared fixtures: a throwaway database built from the shipped workbook."""
from __future__ import annotations

import sqlite3

import pytest

from conflux.extract import extract_all, persist
from conflux.ingest import build_db, connect, load_records


@pytest.fixture(scope="session")
def db_path(tmp_path_factory) -> str:
    p = tmp_path_factory.mktemp("db") / "test.db"
    build_db(path=p)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    claims, _ = extract_all(load_records())
    persist(con, claims)
    con.close()
    return str(p)


@pytest.fixture()
def con(db_path) -> sqlite3.Connection:
    from pathlib import Path
    return connect(Path(db_path))
