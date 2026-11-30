"""M6 equation-variation fixture ownership checks."""

from __future__ import annotations

import json
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "equations" / "adhu_equation_variations.json"
MANIFEST = (
    Path(__file__).parents[2] / "verification" / "fixtures" / "phase4"
    / "m6_adhu_equation_fixture_20261130" / "m6_result_manifest.json"
)
COVERAGE = MANIFEST.parent / "m6_source_coverage.json"


def test_adhu_fixture_classifies_equation_text_and_container_ownership() -> None:
    records = json.loads(FIXTURE.read_text(encoding="utf-8"))

    assert len(records) == 1_986
    assert {item["container"] for item in records} == {
        "box", "flow_equation", "table_cell",
    }
    assert all(set(item) == {"container", "text", "kind"} for item in records)
    assert all(item["text"].strip() for item in records)
    assert {item["kind"] for item in records} == {
        "equation", "formula", "mixed_content",
    }
    assert len({(item["container"], item["kind"], item["text"])
                for item in records}) == len(records)
    assert sum(item["container"] == "table_cell" for item in records) == 547
    assert sum(item["container"] == "box" for item in records) == 665
    assert sum(item["container"] == "flow_equation" for item in records) == 774
    assert sum(item["kind"] == "equation" for item in records) == 1633
    assert sum(item["kind"] == "formula" for item in records) == 229
    assert sum(item["kind"] == "mixed_content" for item in records) == 124

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    coverage = json.loads(COVERAGE.read_text(encoding="utf-8"))
    assert manifest["fixture_record_count"] == len(records)
    assert manifest["container_counts"] == {
        "box": 665, "flow_equation": 774, "table_cell": 547,
    }
    assert manifest["kind_counts"] == {
        "equation": 1633, "formula": 229, "mixed_content": 124,
    }
    assert manifest["verification"]["passed"] == 30
    assert manifest["verification"]["json_validation"] == "passed"
    assert manifest["source_coverage_count"] == 247
    assert manifest["source_coverage_failed"] == 0
    assert len(coverage) == manifest["source_pdf_count"] == 247
    assert len({item["source"] for item in coverage}) == len(coverage)
    assert {item["status"] for item in coverage} == {"processed"}
