"""Authorized TDR-01--TDR-10 production and contract qualification."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pymupdf as fitz
import pytest

from learning_platform.pipeline.document import tables as tables_module
from learning_platform.pipeline.document.completeness import (
    CertificationStatus,
    verify_completeness,
)
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.extraction.capture import capture_page
from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import clear_furniture_cache, segment_page
from learning_platform.pipeline.document.structure import _production_document_flow
from learning_platform.pipeline.document.table_contracts import (
    DocumentSourceAtom,
    FlowAssignment,
    inventory_from_document_extraction,
    validate_document_flow,
)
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
        (_candidate("rows-2"), _candidate("rows-3", rows=3)),
        rows=3,
        columns=3,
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
        "region_confidence",
        "row_confidence",
        "column_confidence",
        "occupancy_confidence",
        "span_confidence",
    }
    assert vector["row_confidence"]["value"] == 0.0
    assert vector["column_confidence"]["value"] == 0.0
    assert "row-count" not in vector["row_confidence"]["evidence"]
    unavailable = _candidate("count-only", x=False, y=False)
    count_only = unavailable.confidence_vector
    assert unavailable.rows > 0 and unavailable.columns > 0
    assert count_only.row_confidence.value is None
    assert count_only.column_confidence.value is None
    assert vector["occupancy_confidence"]["value"] is None
    assert ConfidenceVector() != topology.confidence_vector


def test_document_flow_validates_authoritative_universe_and_completeness() -> None:
    inventory = tuple(DocumentSourceAtom(atom, 1, "text_span") for atom in ("a", "b", "c"))
    assignments = tuple(
        FlowAssignment(f"flow-{atom}", "doc-1", atom, "document", representation, "target")
        for atom, representation in (
            ("a", "canonical_table"),
            ("b", "ordinary_flow"),
            ("c", "unresolved"),
        )
    )
    assert validate_document_flow("doc-1", inventory, assignments).valid
    source = SimpleNamespace(stable_id="doc-1/page/1/span/0@extract-1")
    captured = SimpleNamespace(
        pages=(
            SimpleNamespace(
                page_number=1,
                stable_id="doc-1/page/1@extract-1",
                text_blocks=(SimpleNamespace(source_reference=source),),
            ),
        ),
    )
    assert [item.source_atom_id for item in inventory_from_document_extraction(captured)] == [
        "doc-1/page/1/span/0@extract-1",
        "doc-1/page/1@extract-1",
    ]
    assert not validate_document_flow("doc-1", inventory, assignments[:-1]).valid
    assert not validate_document_flow("doc-1", inventory, assignments + (assignments[0],)).valid

    from learning_platform.pipeline.document.extraction.models import DocumentExtraction

    report = verify_completeness(
        DocumentExtraction(document_id="doc-1", page_count=0, pages=()),
        [PageLayout(page_no=1)],
        [],
        native_census={},
        native_census_status="succeeded",
        source_atom_inventory=inventory,
        document_flow=assignments,
    )
    assert report.certification_status in {
        CertificationStatus.CERTIFIED,
        CertificationStatus.NOT_CERTIFIED,
    }
    assert any(item["invariant"] == "document_source_atom_flow" for item in report.findings)


def test_document_flow_rejects_duplicate_scope_and_missing_targets() -> None:
    inventory = (DocumentSourceAtom("atom-1", 1, "text_run"),)
    duplicate = FlowAssignment(
        "same-assignment",
        "doc-1",
        "atom-1",
        "document",
        "ordinary_flow",
        "target-1",
    )
    invalid = validate_document_flow(
        "doc-1",
        inventory,
        (duplicate, duplicate),
        target_ids={"target-2"},
    )

    codes = {finding.code for finding in invalid.findings}
    assert not invalid.valid
    assert {"duplicate_assignment_id", "flow_target_not_found"} <= codes

    scope_invalid = validate_document_flow(
        "doc-1",
        inventory,
        (
            FlowAssignment(
                "scope-assignment",
                "doc-1",
                "atom-1",
                "page:1",
                "ordinary_flow",
                "target-1",
            ),
        ),
        target_ids={"target-1"},
    )
    assert any(finding.code == "flow_scope_mismatch" for finding in scope_invalid.findings)


def test_candidate_admission_bounds_application_retention_and_distinguishes_provider_failure() -> (
    None
):
    class FinderPage:
        rect = SimpleNamespace(width=400.0, height=400.0)
        number = 0

        def find_tables(self, **_kwargs):
            tables = [
                SimpleNamespace(row_count=2, col_count=2, bbox=(10, 10, 100, 100))
                for _ in range(3)
            ]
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
    assert any(
        item["status"] == "error" and item["reason"].startswith("provider-error")
        for item in failed
    )
    assert not any(
        diagnostic.get("code") == "RESOURCE_LIMIT_EXCEEDED"
        for item in failed
        for diagnostic in item.get("diagnostics", ())
        if isinstance(diagnostic, dict)
    )


@pytest.mark.integration
def test_real_pdf_production_path_fuses_distinct_detector_observations(tmp_path) -> None:
    path = tmp_path / "fused_borderless.pdf"
    document = fitz.open()
    page = document.new_page(width=400, height=400)
    for y, row in (
        (60, ("name", "qty", "price")),
        (80, ("alpha", "10", "25")),
        (100, ("beta", "20", "50")),
    ):
        for x, text in zip((50, 190, 270), row, strict=True):
            page.insert_text((x, y), text, fontsize=11)
    document.save(path)
    document.close()
    clear_furniture_cache()
    document = fitz.open(path)
    try:
        page = document[0]
        regions, observations = tables_module.inspect_table_regions(
            page,
            owner_identity="doc-fusion:page:1",
        )
        accepted = [item for item in observations if item.get("status") == "accepted"]
        assert {item.get("strategy") for item in accepted} >= {"text-alignment", "text"}
        assert len({item.get("candidate_id") for item in accepted}) == 2
        assert all(item.get("boundary_evidence") for item in accepted)
        layout = segment_page(
            page,
            doc_id="doc-fusion",
            table_regions_override=regions,
            table_candidate_observations_override=observations,
        )
        layout = detect_page(layout, page)
        layout = resolve_page(layout, page)
    finally:
        document.close()
    table_blocks = [block for block in layout.blocks_in_order() if block.table_topology]
    assert table_blocks
    topology = table_blocks[0].table_topology
    assert set(topology["source_methods"]) >= {"alignment", "text-provider"}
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
        regions, observations = tables_module.inspect_table_regions(
            page,
            owner_identity="doc-rotated:page:1",
        )
        extraction = capture_page(
            page,
            "doc-rotated",
            1,
            table_regions_override=regions,
            table_observations_override=observations,
            table_observation_owner="doc-rotated:page:1",
        )
        layout = segment_page(
            page,
            doc_id="doc-rotated",
            extraction_context=extraction,
            table_regions_override=regions,
            table_candidate_observations_override=observations,
        )
        layout = resolve_page(detect_page(layout, page), page)
        nodes = emit_nodes(layout)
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
    rotated_tables = [node["content"] for node in nodes if node["content"]["type"] == "table"]
    if rotated_tables:
        assert all(table["metadata"]["table_topology"]["rows"] >= 1 for table in rotated_tables)
        assert all(
            table.get("metadata", {}).get("extraction_source_references")
            for table in rotated_tables
        )
    else:
        assert any(
            item.get("status") in {"rejected", "proposed", "error"} for item in observations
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
            table_topology={
                **metadata,
                "rows": 1,
                "columns": 1,
                "cells": [{"row": 0, "column": 0, "content": "unsupported source"}],
            },
        )
        nodes = emit_nodes(PageLayout(page_no=1, columns=[Column(blocks=[block])]))
        assert nodes[0]["content"]["metadata"]["topology_outcome"] == expected


@pytest.mark.integration
def test_source_level_unsupported_fixtures_are_not_successful_tables(tmp_path) -> None:
    """Real source fixtures remain explicit non-success outcomes."""

    def run_page(document, page_number=1):
        page = document[page_number - 1]
        regions, observations = tables_module.inspect_table_regions(
            page,
            owner_identity=f"unsupported:page:{page_number}",
        )
        captured = capture_page(
            page,
            "unsupported",
            page_number,
            table_regions_override=regions,
            table_observations_override=observations,
            table_observation_owner=f"unsupported:page:{page_number}",
        )
        layout = segment_page(
            page,
            doc_id="unsupported",
            extraction_context=captured,
            table_regions_override=regions,
            table_candidate_observations_override=observations,
        )
        layout = resolve_page(detect_page(layout, page), page)
        return captured, observations, layout, emit_nodes(layout)

    nested_path = tmp_path / "nested.pdf"
    nested = fitz.open()
    page = nested.new_page(width=400, height=300)
    for rect in (fitz.Rect(40, 40, 320, 220), fitz.Rect(100, 90, 260, 180)):
        page.draw_rect(rect)
    page.insert_text((55, 70), "outer", fontsize=11)
    page.insert_text((115, 120), "inner", fontsize=11)
    nested.save(nested_path)
    nested.close()

    cross_page_path = tmp_path / "cross-page.pdf"
    cross_page = fitz.open()
    for page_number, text in ((1, "description qty"), (2, "continued description")):
        page = cross_page.new_page(width=400, height=300)
        page.insert_text((50, 60), text, fontsize=11)
    cross_page.save(cross_page_path)
    cross_page.close()

    shaded_path = tmp_path / "shaded.pdf"
    shaded = fitz.open()
    page = shaded.new_page(width=400, height=300)
    shape = page.new_shape()
    shape.draw_rect(fitz.Rect(40, 40, 320, 180))
    shape.finish(color=None, fill=(0.8, 0.8, 0.8), width=0, closePath=True)
    shape.commit()
    for x, text in ((50, "description"), (200, "qty"), (300, "price")):
        page.insert_text((x, 80), text, fontsize=11)
    shaded.save(shaded_path)
    shaded.close()

    scanned_path = tmp_path / "scanned.pdf"
    source = fitz.open()
    source_page = source.new_page(width=240, height=120)
    source_page.insert_text((20, 60), "scanned table image", fontsize=12)
    pixmap = source_page.get_pixmap()
    scanned = fitz.open()
    scanned_page = scanned.new_page(width=240, height=120)
    scanned_page.insert_image(scanned_page.rect, pixmap=pixmap)
    scanned.save(scanned_path)
    scanned.close()
    source.close()

    for path, expected_category in (
        (nested_path, "nested"),
        (cross_page_path, "cross-page"),
        (shaded_path, "shaded"),
        (scanned_path, "scanned"),
    ):
        document = fitz.open(path)
        try:
            captures = []
            all_observations = []
            all_nodes = []
            layouts = []
            for page_number in range(1, len(document) + 1):
                captured, observations, layout, nodes = run_page(document, page_number)
                captures.append(captured)
                all_observations.extend(observations)
                layouts.append(layout)
                all_nodes.extend(nodes)
            assert not [node for node in all_nodes if node["content"]["type"] == "table"], (
                expected_category
            )
            assert captures
            assert any(
                item.get("status") in {"proposed", "rejected", "error"}
                for item in all_observations
            )
            if expected_category == "scanned":
                assert captures[0].evidence.images or captures[0].evidence.image_occurrences
            from learning_platform.models.document import DocumentNode
            from learning_platform.pipeline.document.extraction import (
                build_extraction_archive,
            )
            from learning_platform.pipeline.document.extraction.models import DocumentExtraction

            evidence = DocumentExtraction(
                document_id="unsupported",
                page_count=len(captures),
                pages=tuple(item.evidence for item in captures),
            )
            archive = build_extraction_archive(evidence)
            inventory, flow = _production_document_flow(evidence, all_nodes)
            report = verify_completeness(
                evidence,
                layouts,
                [DocumentNode.model_validate(node) for node in all_nodes],
                archive=archive,
                native_census={},
                native_census_status="succeeded",
                source_atom_inventory=inventory,
                document_flow=flow,
            )
            assert not any(
                row["layer"] == "canonical"
                and row["category"] in {"table_topology", "table_coordinate"}
                and row["outcome"] == "represented"
                for row in report.accounting
            )
        finally:
            document.close()


def test_fixture_matrix_exact_nodes_resolve_to_source_functions() -> None:
    matrix = Path("verification/fixtures/phase4/p4_table_fixture_matrix_20261129.md").read_text()
    references = (
        "tests/unit/test_lattice_subdivide.py::test_geometry_cell_splits_into_four_evidenced_columns",
        "tests/unit/test_table_regions.py::test_assign_cells_keeps_stacked_baselines_separate",
        "tests/unit/test_table_reconstruction_tdr.py::test_real_pdf_borderless_wrapped_table_pipeline",
        "tests/unit/test_table_reconstruction_tdr.py::test_rotated_table_preserves_page_identity_and_explicit_geometry_outcome",
    )
    semantic_claims = {
        references[0]: ("four", "columns"),
        references[1]: ("stacked", "row bands"),
        references[2]: ("body row", "continuation_origins", "quantity/price"),
        references[3]: ("rotation", "table_topology", "source references"),
    }
    for reference in references:
        path, node = reference.split("::", 1)
        assert reference in matrix
        assert Path(path).exists()
        assert f"def {node}(" in Path(path).read_text()
        assert all(claim.lower() in matrix.lower() for claim in semantic_claims[reference]), (
            reference,
            semantic_claims[reference],
            matrix,
        )


@pytest.mark.integration
def test_real_pdf_borderless_wrapped_table_pipeline(tmp_path) -> None:
    """Real PyMuPDF page proves capture through topology and completeness."""
    path = tmp_path / "borderless_wrapped.pdf"
    document = fitz.open()
    page = document.new_page(width=400, height=400)
    for y, row in (
        (60, ("description", "qty", "price")),
        (80, ("alpha", "10", "25")),
        (100, ("wrapped description line", "", "")),
        (120, ("beta", "20", "50")),
    ):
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
        regions, observations = tables_module.inspect_table_regions(
            page,
            owner_identity="doc-borderless:page:1",
        )
        captured = capture_page(
            page,
            "doc-borderless",
            1,
            table_regions_override=regions,
            table_observations_override=observations,
            table_observation_owner="doc-borderless:page:1",
        )
        assert not captured.evidence.drawings
        assert any(
            item.get("status") == "accepted" and item.get("strategy") == "text-alignment"
            for item in observations
        )
        assert captured.evidence.tables[0].row_count == 3
        assert captured.evidence.tables[0].column_count == 3
        layout = segment_page(
            page,
            doc_id="doc-borderless",
            extraction_context=captured,
            table_regions_override=regions,
            table_candidate_observations_override=observations,
        )
        assert any(
            item.status == "accepted" and item.strategy == "text-alignment"
            for item in layout.table_candidate_observations
        )
        layout = detect_page(layout, page)
        layout = resolve_page(layout, page)
        nodes = emit_nodes(layout)
    finally:
        document.close()
    tables = [node["content"] for node in nodes if node["content"]["type"] == "table"]
    assert len(tables) == 1
    table = tables[0]
    assert table["headers"] == ["description", "qty", "price"]
    assert len(table["rows"]) == 2
    assert [
        "".join(item["text"] for item in cell["content"]) for cell in table["rows"][0]["cells"]
    ] == [
        "alpha wrapped description line",
        "10",
        "25",
    ]
    assert [
        "".join(item["text"] for item in cell["content"]) for cell in table["rows"][1]["cells"]
    ] == ["beta", "20", "50"]
    assert table["metadata"]["table_topology"]["continuation_origins"] == [[1, 0]]
    serialized = json.dumps(table, sort_keys=True)
    reloaded = json.loads(serialized)
    assert reloaded["metadata"]["table_topology"]["continuation_origins"] == [[1, 0]]
    for text in (
        "description",
        "qty",
        "price",
        "alpha",
        "wrapped description line",
        "10",
        "25",
        "beta",
        "20",
        "50",
    ):
        assert text in serialized
    from learning_platform.pipeline.document.extraction.models import DocumentExtraction

    evidence = DocumentExtraction(
        document_id="doc-borderless", page_count=1, pages=(captured.evidence,)
    )
    inventory, flow = _production_document_flow(evidence, nodes)
    assert inventory
    assert validate_document_flow("doc-borderless", inventory, flow).valid
    from learning_platform.models.document import DocumentNode
    from learning_platform.pipeline.document.extraction import build_extraction_archive

    archive = build_extraction_archive(evidence)

    report = verify_completeness(
        evidence,
        [layout],
        [DocumentNode.model_validate(node) for node in nodes],
        archive=archive,
        native_census={1: {}},
        native_census_status="succeeded",
        source_atom_inventory=inventory,
        document_flow=flow,
    )
    assert report.certification_status is CertificationStatus.CERTIFIED, report.findings
    assert not any(item["invariant"] == "document_source_atom_flow" for item in report.findings)

    def mutated_report(mutated_flow):
        return verify_completeness(
            evidence,
            [layout],
            [DocumentNode.model_validate(node) for node in nodes],
            archive=archive,
            native_census={1: {}},
            native_census_status="succeeded",
            source_atom_inventory=inventory,
            document_flow=mutated_flow,
        )

    assert mutated_report(flow[:-1]).certification_status is CertificationStatus.NOT_CERTIFIED
    assert (
        mutated_report(flow + (flow[0],)).certification_status is CertificationStatus.NOT_CERTIFIED
    )
    foreign = FlowAssignment(
        "foreign-flow",
        "doc-borderless",
        "foreign-atom",
        "document",
        "ordinary_flow",
        "ordinary",
    )
    assert (
        mutated_report(flow[:-1] + (foreign,)).certification_status
        is CertificationStatus.NOT_CERTIFIED
    )

    archive_path = tmp_path / "borderless-archive"
    archive.write(archive_path)
    from learning_platform.pipeline.document.extraction import load_extraction_archive

    reloaded = load_extraction_archive(archive_path)
    reloaded_inventory, reloaded_flow = _production_document_flow(reloaded.evidence, nodes)
    assert tuple(item.source_atom_id for item in reloaded_inventory) == tuple(
        item.source_atom_id for item in inventory
    )
    assert validate_document_flow("doc-borderless", reloaded_inventory, reloaded_flow).valid
