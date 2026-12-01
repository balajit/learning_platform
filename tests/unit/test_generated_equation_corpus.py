"""Checks for the categorized equation corpus generated from local PDF pages."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from scripts.generate_equation_corpus import generate

ROOT = Path(__file__).parent
CORPUS = ROOT / "fixtures" / "equations" / "generated_equation_corpus_20261130.json"
SOURCE_MANIFEST = ROOT / "fixtures" / "pdfs" / "m6_source_pages_20261130" / "source_manifest.json"
MANIFEST = ROOT / "fixtures" / "equations" / "generated_equation_corpus_20261130.manifest.json"


def test_generated_corpus_has_local_provenance_and_distinct_equation_kinds() -> None:
    records = json.loads(CORPUS.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    source_manifest = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))

    assert len(records) == manifest["record_count"] == 1_601
    assert len({record["source_id"] for record in records}) == 211
    assert {record["source_id"] for record in records} <= {
        source["source_id"] for source in source_manifest["records"]
    }
    assert manifest["source_page_count"] == len(source_manifest["records"]) == 247
    assert manifest["record_source_count"] == 211
    assert {record["kind"] for record in records} == {
        "calculus",
        "equality_or_relation",
        "fraction",
        "inequality",
        "reaction",
        "symbolic_expression",
        "trigonometric",
        "vector",
    }
    assert all(
        set(record)
        == {
            "source_id",
            "fixture",
            "page_number",
            "line_number",
            "kind",
            "text",
        }
        and record["source_id"].startswith("m6-source-")
        and record["fixture"].startswith("source_")
        and record["fixture"].endswith(".pdf")
        and record["page_number"] >= 1
        and record["line_number"] >= 1
        and record["text"].strip()
        for record in records
    )
    assert manifest["kind_counts"] == {
        "calculus": 38,
        "equality_or_relation": 523,
        "fraction": 8,
        "inequality": 25,
        "reaction": 6,
        "symbolic_expression": 963,
        "trigonometric": 26,
        "vector": 12,
    }
    assert hashlib.sha256(CORPUS.read_bytes()).hexdigest() == manifest["sha256"]


def test_generated_corpus_is_reproducible_from_committed_pages() -> None:
    records = json.loads(CORPUS.read_text(encoding="utf-8"))
    regenerated = generate(SOURCE_MANIFEST.parent)
    assert regenerated == records
    encoded = json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    assert (
        hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        == (json.loads(MANIFEST.read_text(encoding="utf-8"))["sha256"])
    )
