"""M6 equation-variation fixture ownership checks."""

from __future__ import annotations

import json
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "equations" / "adhu_equation_variations.json"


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
    assert len({(item["container"], item["kind"], item["text"]) for item in records}) == len(records)
    assert sum(item["container"] == "table_cell" for item in records) == 547
    assert sum(item["container"] == "box" for item in records) == 665
