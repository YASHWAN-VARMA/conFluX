"""The decision map and answer trace obey the same access rules as everything else."""
import pytest
from fastapi.testclient import TestClient

from conflux.api import app

client = TestClient(app)
Q = "What is the current approved release window for Atlas checkout, and why did it change?"
ASOF = "2026-08-12T09:00:00"


def test_external_sees_no_graph_and_no_trace_records():
    g = client.get("/graph", params={"role": "External"}).json()
    assert g["nodes"] == [] and g["edges"] == []
    t = client.get("/trace", params={"question": Q, "role": "External", "as_of": ASOF}).json()
    assert t["records"] == [] and t["value"] is None and t["project_id"] is None


def test_manager_graph_is_a_superset_of_staff():
    s = {n["id"] for n in client.get("/graph", params={"role": "Staff"}).json()["nodes"]}
    m = {n["id"] for n in client.get("/graph", params={"role": "Manager"}).json()["nodes"]}
    assert s < m


def test_edges_only_join_visible_nodes():
    g = client.get("/graph", params={"role": "Staff"}).json()
    ids = {n["id"] for n in g["nodes"]}
    assert g["edges"] and all(e["from"] in ids and e["to"] in ids for e in g["edges"])


def test_atlas_trace_cites_tuesday_and_sets_drafts_aside():
    t = client.get("/trace", params={"question": Q, "role": "Staff", "as_of": ASOF}).json()
    assert t["value"] == "Tuesday 10:00" and t["previous_value"] == "Friday 18:00"
    stage = {r["id"]: r["stage"] for r in t["records"]}
    assert stage["D003"] == "cited"
    assert stage["D001"] == "set_aside" and stage["D004"] == "set_aside"


def test_trace_and_graph_carry_no_withheld_metadata():
    for role in ("Staff", "Manager", "External"):
        body = client.get("/trace", params={"question": Q, "role": role, "as_of": ASOF}).text
        assert "withheld" not in body and "hidden" not in body
        assert "withheld" not in client.get("/graph", params={"role": role}).text
