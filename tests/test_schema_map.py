"""A workbook is not a contract: other schemas must be readable, and reported."""
from pathlib import Path

import pytest

from conflux import schema_map
from conflux.config import CORPUS_XLSX
from conflux.pipeline import WorkbookError, inspect_workbook

VARIANT = Path("/Users/sai/Downloads/PS01_Missing_Context_Variant_v2.xlsx")
has_variant = pytest.mark.skipif(not VARIANT.exists(), reason="variant workbook absent")


def test_our_own_workbook_maps_cleanly():
    r = schema_map.inspect(CORPUS_XLSX)
    assert r["ok"]
    assert r["sheets"]["documents"]["columns"]["record_id"] == "doc_id"


@has_variant
def test_variant_maps_sheets_and_columns():
    r = schema_map.inspect(VARIANT)
    assert r["ok"]
    assert r["sheets"]["people"]["sheet"] == "Staff_Directory"
    assert r["sheets"]["projects"]["sheet"] == "Initiatives"
    assert r["sheets"]["tasks"]["sheet"] == "Action_Items"
    docs = r["sheets"]["documents"]["columns"]
    assert docs["project_id"] == "initiative_id"
    assert docs["body"] == "content"
    assert docs["visibility"] == "access_level"
    assert docs["supersedes"] == "replaces_record_id"


@has_variant
def test_variant_inspection_does_not_raise():
    info = inspect_workbook(VARIANT)
    assert info["ok"]
    assert "Staff_Directory" in info["sheets"]


def test_unreadable_workbook_is_rejected_with_advice(tmp_path):
    import pandas as pd
    bad = tmp_path / "bad.xlsx"
    pd.DataFrame({"nonsense": [1, 2]}).to_excel(bad, index=False)
    with pytest.raises(WorkbookError) as exc:
        inspect_workbook(bad)
    assert "Sheets present" in str(exc.value) or "recognisable" in str(exc.value)


def test_status_vocabulary_is_normalised():
    assert schema_map.normalise_status("FINAL") == "Approved"
    assert schema_map.normalise_status("in review") == "Draft"
    assert schema_map.normalise_status("REJECTED") == "Unapproved"
    assert schema_map.normalise_status("completed") == "Task"


def test_pathological_status_does_not_crash():
    assert schema_map.normalise_status(None) == "Reference"
    assert schema_map.normalise_status("") == "Reference"
