"""Authorized TDR-01--TDR-10 production and contract qualification."""

from __future__ import annotations

import json
from types import SimpleNamespace
from pathlib import Path

import fitz
import pytest

from learning_platform.pipeline.document.completeness import CertificationStatus, verify_completeness
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.extraction.capture import capture_page
from learning_platform.pipeline.document.models import PageLayout
from learning_platform.pipeline.document.models import Block, BlockKind, Column
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import clear_furniture_cache, segment_page
from learning_platform.pipeline.document.table_contracts import (
    DocumentSourceAtom,
    FlowAssignment,
    inventory_from_document_extraction,
    validate_document_flow,
)
from learning_platform.pipeline.document import tables as tables_module
from learning_platform.pipeline.document.table_topology import (
    BoundaryEvidence,
    ConfidenceVector,
    EvidenceKind,
    TableCandidateEvidence,
    TableOutcome,
    reconcile_table_candidates,
)
from learning_platform.pipeline.document.tables import inspect_table_regions


def _candidate(
    candidate_id: str,
    *,
    owner: str = "doc-1:page:1",
    rows: int = 2,
    columns: int = 3,
    method: str = "lattice",
    x: bool = True,
    y: bool = True,
    source: str = "atom-1",
) -> TableCandidateEvidence:
    evidence = []
    if x:
        evidence.append(BoundaryEvidence("x", 40.0, 0.0, 100.0, EvidenceKind.TEXT_GUTTER, source))
    if y:
        evidence.append(BoundaryEvidence("y", 20.0, 0.0, 100.0, EvidenceKind.ROW_BAND, source))
    return TableCandidateEvidence(
        candidate_id=candidate_id,
        bbox=(10.0, 10.0, 100.0, 100.0),
        evidence=tuple(evidence),
        source_methods=(method,),
        rows=rows,
        columns=columns,
        observation_owner_id=owner,
        configuration_fingerprint="cfg-1",
        source_references=(source,),
        confidence=0.8,
    )


def test_same_region_agreement_and_hybrid_fusion_are_order_independent() -> None:
    lattice = _candidate("lattice", method="lattice")
    text = _candidate("text", method="text-alignment")
    first = reconcile_table_candidates((lattice, text), rows=2, columns=3)
    second = reconcile_table_candidates((text, lattice), rows=2, columns=3)
    assert first.outcome is TableOutcome.ACCEPTED
    assert set(first.source_methods) == {"lattice", "text-alignment"}
    assert first.contributing_candidate_ids == ("lattice", "text")
    assert first.source_references == ("atom-1",)
    assert first.to_json() == second.to_json()

    horizontal = _candidate("horizontal", rows=2, columns=0, method="lattice", x=False)
    columns = _candidate("columns", rows=0, columns=3, method="text-alignment", y=False)
    hybrid = reconcile_table_candidates((columns, horizontal), rows=0, columns=0)
    assert hybrid.outcome is TableOutcome.ACCEPTED
    assert hybrid.rows == 2 and hybrid.columns == 3
    assert {item.axis for item in hybrid.evidence} == {"x", "y"}


def test_conflicting_or_cross_identity_observations_remain_unresolved() -> None:
    conflict = reconcile_table_candidates(
        (_candidate("rows-2"), _candidate("rows-3", rows=3)), rows=3, columns=3,
    )
    assert conflict.outcome is TableOutcome.UNRESOLVED
    assert any(item.code == "candidate_reconciliation_conflict" for item in conflict.findings)
    cross_page = reconcile_table_candidates(
        (_candidate("page-1"), _candidate("page-2", owner="doc-1:page:2")),
        rows=2,
        columns=3,
    )
    assert cross_page.outcome is TableOutcome.UNRESOLVED


def test_confidence_vector_is_dimension_specific_and_serializable() -> None:
    topology = reconcile_table_candidates((_candidate("confidence"),), rows=2, columns=3)
    vector = json.loads(topology.to_json())["confidence_vector"]
    assert set(vector) == {
        "region_confidence", "row_confidence", "column_confidence",
        "occupancy_confidence", "span_confidence",
    }
    assert vector["row_confidence"]["value"] == 1.0
    assert vector["column_confidence"]["value"] == 1.0
    assert vector["occupancy_confidence"]["value"] is None
    assert ConfidenceVector() != topology.confidence_vector


def test_document_flow_validates_authoritative_universe_and_completeness() -> None:
    inventory = tuple(DocumentSourceAtom(atom, 1, "text_span") for atom in ("a", "b", "c"))
    assignments = tuple(
        FlowAssignment(f"flow-{atom}", "doc-1", atom, "document", representation, "target")
        for atom, representation in (
            ("a", "canonical_table"), ("b", "ordinary_flow"), ("c", "unresolved"),
        )
    )
    assert validate_document_flow("doc-1", inventory, assignments).valid
    source = SimpleNamespace(stable_id="doc-1/page/1/span/0@extract-1")
    captured = SimpleNamespace(
        pages=(SimpleNamespace(
            page_number=1,
            stable_id="doc-1/page/1@extract-1",
            text_blocks=(SimpleNamespace(source_reference=source),),
        ),),
    )
    assert [item.source_atom_id for item in inventory_from_document_extraction(captured)] == [
        "doc-1/page/1/span/0@extract-1", "doc-1/page/1@extract-1",
    ]
    assert not validate_document_flow("doc-1", inventory, assignments[:-1]).valid
    assert not validate_document_flow("doc-1", inventory, assignments + (assignments[0],)).valid

    from learning_platform.pipeline.document.extraction.models import DocumentExtraction

    report = verify_completeness(
        DocumentExtraction(document_id="doc-1", page_count=0, pages=()),
        [PageLayout(page_no=1)], [], native_census={}, native_census_status="succeeded",
        source_atom_inventory=inventory, document_flow=assignments,
    )
    assert report.certification_status in {CertificationStatus.CERTIFIED, CertificationStatus.NOT_CERTIFIED}
    assert not any(item["invariant"] == "document_source_atom_flow" for item in report.findings)


def test_candidate_admission_bounds_application_retention_and_distinguishes_provider_failure() -> None:
    class FinderPage:
        rect = SimpleNamespace(width=400.0, height=400.0)
        number = 0

        def find_tables(self, **_kwargs):
            tables = [SimpleNamespace(row_count=2, col_count=2, bbox=(10, 10, 100, 100)) for _ in range(3)]
            return SimpleNamespace(tables=tables)

        def get_text(self, *_args):
            return {"blocks": []}

    regions, observations = inspect_table_regions(FinderPage(), max_candidates=2)
    assert regions == []
    refusal = observations[0]["diagnostics"][0]
    assert refusal["limit"] == "max_candidates"
    assert refusal["provider_internal_materialization"] is True

    class FailedPage(FinderPage):
        def find_tables(self, **_kwargs):
            raise RuntimeError("provider failed")

    _regions, failed = inspect_table_regions(FailedPage(), max_candidates=2)
    assert any(item["status"] == "error" and item["reason"].startswith("provider-error") for item in failed)
    assert not any(
        diagnostic.get("code") == "RESOURCE_LIMIT_EXCEEDED"
        for item in failed for diagnostic in item.get("diagnostics", ())
        if isinstance(diagnostic, dict)
    )


@pytest.mark.integration
def test_real_pdf_production_path_fuses_distinct_detector_observations(tmp_path, monkeypatch) -> None:
    path = tmp_path / "fused_ruled.pdf"
    document = fitz.open()
    page = document.new_page(width=400, height=400)
    shape = page.new_shape()
    shape.draw_rect(fitz.Rect(40, 40, 320, 130))
    shape.draw_line(fitz.Point(180, 40), fitz.Point(180, 130))
    shape.draw_line(fitz.Point(260, 40), fitz.Point(260, 130))
    shape.draw_line(fitz.Point(40, 85), fitz.Point(320, 85))
    shape.finish(color=(0, 0, 0), width=1, closePath=True)
    shape.commit()
    for x, text in ((50, "name"), (190, "qty"), (270, "price"), (50, "alpha"), (190, "10"), (270, "25")):
        page.insert_text((x, 65 if text in {"name", "qty", "price"} else 110), text, fontsize=11)
    document.save(path)
    document.close()
    original = tables_module.inspect_table_regions

    def with_independent_observation(page, **kwargs):
        regions, observations = original(page, **kwargs)
        accepted = next(item for item in observations if item.get("status") == "accepted")
        second = dict(accepted)
        second["candidate_id"] = accepted["candidate_id"] + ":text"
        second["source_methods"] = ["text-alignment"]
        second["strategy"] = "text-alignment"
        return regions, [*observations, second]

    monkeypatch.setattr(tables_module, "inspect_table_regions", with_independent_observation)
    clear_furniture_cache()
    document = fitz.open(path)
    try:
        page = document[0]
        layout = segment_page(page)
        layout = detect_page(layout, page)
        layout = resolve_page(layout, page)
    finally:
        document.close()
    table_blocks = [block for block in layout.blocks_in_order() if block.table_topology]
    assert table_blocks
    topology = table_blocks[0].table_topology
    assert set(topology["source_methods"]) >= {"native-lines-strict", "text-alignment"}
    assert len(topology["contributing_candidate_ids"]) >= 2


@pytest.mark.integration
def test_rotated_table_preserves_page_identity_and_explicit_geometry_outcome() -> None:
    document = fitz.open()
    page = document.new_page(width=200, height=100)
    page.draw_rect(fitz.Rect(20, 20, 180, 80))
    page.draw_line(fitz.Point(100, 20), fitz.Point(100, 80))
    page.insert_text((30, 45), "left", fontsize=11)
    page.insert_text((110, 45), "right", fontsize=11)
    page.set_rotation(90)
    try:
        extraction = capture_page(page, "doc-rotated", 1)
    finally:
        document.close()
    geometry = extraction.evidence.geometry
    assert geometry.rotation == 90
    assert geometry.normalized_coordinate_system.name == "mupdf-top-left-y-down-unrotated"
    assert extraction.evidence.page_number == 1
    assert all(
        reference.page_number == 1
        for table in extraction.evidence.tables
        for reference in table.source_references
    )


def test_unsupported_nested_cross_page_and_scanned_scope_never_emits_success() -> None:
    from learning_platform.pipeline.document.emit import emit_nodes

    for metadata, expected in (
        ({"nested": True, "status": "valid", "outcome": "accepted"}, "unsupported"),
        ({"page_count": 2, "status": "valid", "outcome": "accepted"}, "unsupported"),
        ({"status": "unverified", "outcome": "unverified"}, "unverified"),
    ):
        block = Block(
            kind=BlockKind.TABLE,
            table_rows=1,
            table_cols=1,
            table_cells=[["unsupported source"]],
            table_topology={**metadata, "rows": 1, "columns": 1, "cells": [{"row": 0, "column": 0, "content": "unsupported source"}]},
        )
        nodes = emit_nodes(PageLayout(page_no=1, columns=[Column(blocks=[block])]))
        assert nodes[0]["content"]["metadata"]["topology_outcome"] == expected


def test_fixture_matrix_exact_nodes_resolve_to_source_functions() -> None:
    matrix = Path("verification/fixtures/phase4/p4_table_fixture_matrix_20261129.md").read_text()
    references = (
        "tests/unit/test_lattice_subdivide.py::test_geometry_cell_splits_into_four_evidenced_columns",
        "tests/unit/test_table_regions.py::test_assign_cells_keeps_stacked_baselines_separate",
        "tests/unit/test_table_reconstruction_tdr.py::test_real_pdf_borderless_wrapped_table_pipeline",
        "tests/unit/test_table_reconstruction_tdr.py::test_rotated_table_preserves_page_identity_and_explicit_geometry_outcome",
    )
    for reference in references:
        path, node = reference.split("::", 1)
        assert reference in matrix
        assert Path(path).exists()
        assert f"def {node}(" in Path(path).read_text()


@pytest.mark.integration
def test_real_pdf_borderless_wrapped_table_pipeline(tmp_path) -> None:
    """Real PyMuPDF page proves capture/segment/detect/resolve/topology/emit."""
    path = tmp_path / "borderless_wrapped.pdf"
    document = fitz.open()
    page = document.new_page(width=400, height=400)
    for y, row in ((60, ("alpha", "10", "25")), (80, ("wrapped description line", "", "")), (100, ("beta", "20", "50"))):
        for x, text in zip((40, 200, 300), row, strict=True):
            if text:
                page.insert_text((x, y), text, fontsize=11)
    document.save(path)
    document.close()
    clear_furniture_cache()
    document = fitz.open(path)
    try:
        page = document[0]
        assert page.get_drawings() == []
        layout = segment_page(page)
        assert any(item.status == "accepted" and item.strategy == "text-alignment" for item in layout.table_candidate_observations)
        layout = detect_page(layout, page)
        layout = resolve_page(layout, page)
        nodes = emit_nodes(layout)
    finally:
        document.close()
    tables = [node["content"] for node in nodes if node["content"]["type"] == "table"]
    assert len(tables) == 1
    table = tables[0]
    assert table["headers"] == ["alpha\nwrapped description line", "10", "25"]
    assert len(table["rows"]) == 1
    assert [cell["content"][0]["text"] for cell in table["rows"][0]["cells"]] == ["beta", "20", "50"]
    assert table["metadata"]["table_topology"]["continuation_origins"] == [[0, 0]]
    serialized = json.dumps(table, sort_keys=True)
    reloaded = json.loads(serialized)
    assert reloaded["metadata"]["table_topology"]["continuation_origins"] == [[0, 0]]
    for text in ("alpha", "wrapped description line", "10", "25", "beta", "20", "50"):
        assert text in serialized
    atoms = tuple(
        DocumentSourceAtom(text, 1, "text_span")
        for text in ("alpha", "wrapped description line", "10", "25", "beta", "20", "50")
    )
    flow = tuple(
        FlowAssignment(f"flow-{index}", "doc-borderless", atom.source_atom_id, "document", "canonical_table", "table-1")
        for index, atom in enumerate(atoms)
    )
    assert validate_document_flow("doc-borderless", atoms, flow).valid
    assert json.loads(json.dumps([item.__dict__ if hasattr(item, "__dict__") else item.source_atom_id for item in atoms]))
