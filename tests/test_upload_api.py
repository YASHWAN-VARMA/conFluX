"""Uploads through the API: the success path, duplicates, and refusals.

The success path had no API-level test, which is how a broken error handler
(an unreachable except branch leaving `status` unbound) slipped through and made
every upload a 500.
"""
import uuid

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from conflux.api import app
from conflux.config import CORPUS_XLSX


@pytest.fixture(scope="module")
def client():
    """A signed-in company of its own, so uploads never touch another tenant."""
    c = TestClient(app)
    email = f"upload-{uuid.uuid4().hex[:8]}@t.test"
    r = c.post("/auth/signup", json={"company_name": f"Upload {uuid.uuid4().hex[:6]}",
                                     "name": "U", "email": email, "password": "password123"})
    assert r.status_code == 200
    return c


def _xlsx(tmp_path, mutate=None, sheets=("People", "Projects", "Documents",
                                        "Messages", "Tasks", "Meetings")):
    out = tmp_path / f"{uuid.uuid4().hex[:8]}.xlsx"
    with pd.ExcelWriter(out) as w:
        for s in sheets:
            df = pd.read_excel(CORPUS_XLSX, sheet_name=s)
            if mutate:
                df = mutate(s, df)
            df.to_excel(w, sheet_name=s, index=False)
    return out


def test_a_normal_upload_succeeds(client):
    with CORPUS_XLSX.open("rb") as fh:
        r = client.post("/uploads", files={"file": ("corpus.xlsx", fh.read())})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok"
    assert body["report"]["records"] > 600


def test_duplicate_rows_are_deduplicated_not_fatal(client, tmp_path):
    def dup(s, df):
        if s in ("Projects", "Documents"):
            return pd.concat([df, df.iloc[[0]]], ignore_index=True)
        return df
    path = _xlsx(tmp_path, mutate=dup)
    r = client.post("/uploads", files={"file": ("dup.xlsx", path.read_bytes())})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ok"


def test_a_workbook_without_projects_is_refused(client, tmp_path):
    path = _xlsx(tmp_path, sheets=("Documents", "Messages"))
    r = client.post("/uploads", files={"file": ("noproj.xlsx", path.read_bytes())})
    assert r.status_code == 400
    assert "projects" in r.json()["detail"].lower()


def test_a_corrupt_file_is_refused(client):
    r = client.post("/uploads", files={"file": ("x.xlsx", b"not a spreadsheet")})
    assert r.status_code == 400


def test_a_text_file_is_refused(client):
    r = client.post("/uploads", files={"file": ("x.txt", b"hello")})
    assert r.status_code == 400
