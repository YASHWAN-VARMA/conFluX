"""GET /search — the retrieval arm on its own.

It must never decide an answer, never widen access, and never cross a tenant.
"""
import pytest
from fastapi.testclient import TestClient

from conflux.api import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_staff_gets_internal_records(client):
    r = client.get("/search", params={"q": "release window atlas", "k": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] >= 1
    assert all(h["visibility"] == "Internal" for h in body["hits"])


def test_external_gets_nothing(client):
    r = client.get("/search", params={"q": "release window atlas", "role": "External"})
    assert r.json()["count"] == 0


def test_a_restricted_project_does_not_leak_to_staff(client):
    r = client.get("/search", params={"q": "support coverage ember",
                                      "role": "Staff", "project_id": "P005"})
    assert r.json()["count"] == 0


def test_as_of_closes_the_window(client):
    r = client.get("/search", params={"q": "release window atlas",
                                      "as_of": "2026-08-05T00:00:00"})
    for hit in r.json()["hits"]:
        assert hit["ts"] <= "2026-08-05T00:00:00"


def test_query_that_is_too_short_is_rejected(client):
    assert client.get("/search", params={"q": "a"}).status_code == 422


def test_k_is_capped(client):
    assert client.get("/search", params={"q": "release", "k": 99}).status_code == 422


def test_the_endpoint_never_returns_a_value_or_a_verdict(client):
    """Retrieval returns records, not answers: no value, no verdict, no score."""
    body = client.get("/search", params={"q": "release window atlas"}).json()
    assert "verdict" not in body and "value" not in body
    for hit in body["hits"]:
        assert "value" not in hit
        assert "score" not in hit          # ranking is internal
