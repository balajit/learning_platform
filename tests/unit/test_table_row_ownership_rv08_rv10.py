"""Generalized row-preservation and document-flow ownership contracts."""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf as fitz

sys.path.insert(0, "src")

from learning_platform.pipeline.document.completeness import (  # noqa: E402
    verify_completeness,
)
from learning_platform.pipeline.document.extraction import (  # noqa: E402
    build_extraction_archive,
    capture_page,
    load_extraction_archive,
)
from learning_platform.pipeline.document.extraction.models import (  # noqa: E402
    DocumentExtraction,
)
from learning_platform.pipeline.document.segment import (  # noqa: E402
    clear_furniture_cache,
    segment_page,
)
from learning_platform.pipeline.document.structure import (  # noqa: E402
    _production_document_flow,
)
from learning_platform.pipeline.document.table_contracts import (  # noqa: E402
    text_run_inventory_from_document_extraction,
    validate_document_flow,
)

FIXTURES = Path("tests/unit/fixtures/pdfs")


def _layout_with_capture(path: Path):
    clear_furniture_cache()
    document = fitz.open(str(path))
    try:
        captured = capture_page(document[0], "rv-row-ownership", 1)
        layout = segment_page(
            document[0],
            doc_id="rv-row-ownership",
            extraction_context=captured,
        )
        return captured.evidence, layout
    finally:
        document.close()


def test_sparse_title_like_row_is_preserved_in_flow_not_deleted_from_table():
    evidence, layout = _layout_with_capture(FIXTURES / "t_quantities.pdf")
    matrixed = [
        block
        for block in layout.blocks_in_order()
        if getattr(block, "matrixed_group", None) is not None
    ]
    assert len(matrixed) == 1
    group = matrixed[0].matrixed_group
    assert all("Table C." not in str(value) for row in group.cells for value in row)
    flow_text = " ".join(
        line.text
        for block in layout.blocks_in_order()
        if block is not matrixed[0]
        for line in block.lines
    )
    assert "Table C." in flow_text
    assert layout.source_line_inventory
    assert group.audit["ownership"]["external_recovery"] == (
        "admitted-only-with-distinct-row-evidence"
    )
    assert evidence.text_blocks


def test_production_flow_exposes_duplicate_and_foreign_owners():
    evidence, _layout = _layout_with_capture(FIXTURES / "a2_p16.pdf")
    document = DocumentExtraction(
        document_id="rv-row-ownership",
        page_count=1,
        pages=(evidence,),
    )
    inventory = text_run_inventory_from_document_extraction(document)
    source_id = inventory[0].source_atom_id
    duplicate_nodes = [
        {
            "id": "node-a",
            "content": {
                "type": "paragraph",
                "metadata": {
                    "extraction_source_references": [source_id],
                },
            },
        },
        {
            "id": "node-b",
            "content": {
                "type": "paragraph",
                "metadata": {
                    "extraction_source_references": [source_id],
                },
            },
        },
    ]
    derived_inventory, duplicate_flow = _production_document_flow(
        document,
        duplicate_nodes,
    )
    duplicate_report = validate_document_flow(
        document.document_id,
        derived_inventory,
        duplicate_flow,
    )
    assert not duplicate_report.valid
    assert any(
        finding.code == "source_atom_multiple_dispositions"
        for finding in duplicate_report.findings
    )

    foreign_node = [
        {
            "id": "foreign",
            "content": {
                "type": "paragraph",
                "metadata": {
                    "extraction_source_references": ["foreign/source/line"],
                },
            },
        }
    ]
    _, foreign_flow = _production_document_flow(document, foreign_node)
    foreign_report = validate_document_flow(
        document.document_id,
        derived_inventory,
        foreign_flow,
    )
    assert not foreign_report.valid
    assert any(
        finding.code == "source_atom_not_in_inventory" for finding in foreign_report.findings
    )


def test_production_flow_maps_parent_text_references_to_terminal_runs():
    evidence, _layout = _layout_with_capture(FIXTURES / "a2_p16.pdf")
    document = DocumentExtraction(
        document_id="rv-row-ownership",
        page_count=1,
        pages=(evidence,),
    )
    page_reference = evidence.stable_id
    first_block = evidence.text_blocks[0]
    first_line = first_block.lines[0]
    first_span = first_line.spans[0]
    reference_matrix = [
        page_reference,
        first_block.source_reference.stable_id,
        first_line.source_reference.stable_id,
        first_span.source_reference.stable_id,
    ]
    if first_span.characters:
        reference_matrix.append(first_span.characters[0].source_reference.stable_id)
    if evidence.words:
        reference_matrix.append(evidence.words[0].source_reference.stable_id)
    terminal_ids = {
        span.source_reference.stable_id
        for block in evidence.text_blocks
        for line in block.lines
        for span in line.spans
    }
    nodes = [
        {
            "id": "parent-owned-node",
            "content": {
                "type": "paragraph",
                "metadata": {
                    "extraction_source_references": reference_matrix,
                },
            },
        }
    ]

    inventory, flow = _production_document_flow(document, nodes)
    report = validate_document_flow(document.document_id, inventory, flow)

    assert report.valid
    assert {item.source_atom_id for item in flow} == terminal_ids


def test_source_deletion_between_capture_and_emission_fails_certification_after_reload(tmp_path):
    evidence, _layout = _layout_with_capture(FIXTURES / "a2_p16.pdf")
    original_terminal_ids = tuple(
        span.source_reference.stable_id
        for block in evidence.text_blocks
        for line in block.lines
        for span in line.spans
    )
    document = DocumentExtraction(
        document_id="rv-row-ownership",
        page_count=1,
        pages=(evidence,),
    )
    archive_path = tmp_path / "source-deletion-archive"
    build_extraction_archive(document).write(archive_path)
    reloaded_document = load_extraction_archive(archive_path).evidence
    nodes = [
        {
            "id": "captured-node",
            "content": {
                "type": "paragraph",
                "metadata": {
                    "extraction_source_references": list(original_terminal_ids),
                },
            },
        }
    ]
    first_block = reloaded_document.pages[0].text_blocks[0]
    first_line = first_block.lines[0]
    mutated_line = first_line.model_copy(update={"spans": first_line.spans[1:]})
    mutated_block = first_block.model_copy(
        update={
            "lines": (mutated_line, *first_block.lines[1:]),
        }
    )
    mutated_evidence = reloaded_document.pages[0].model_copy(
        update={
            "text_blocks": (mutated_block, *evidence.text_blocks[1:]),
        }
    )
    mutated_document = reloaded_document.model_copy(update={"pages": (mutated_evidence,)})

    inventory, flow = _production_document_flow(mutated_document, nodes)
    report = validate_document_flow(mutated_document.document_id, inventory, flow)

    assert not report.valid
    assert any(finding.code == "source_atom_not_in_inventory" for finding in report.findings)
    completeness = verify_completeness(
        mutated_document,
        [],
        [],
        archive=build_extraction_archive(mutated_document),
        native_census={},
        native_census_status="succeeded",
        source_atom_inventory=inventory,
        document_flow=flow,
    )
    assert completeness.certification_status.value != "certified"
    assert any(item["invariant"] == "document_source_atom_flow" for item in completeness.findings)


def test_empty_node_projection_is_exactly_once_after_archive_reload(tmp_path):
    evidence, _layout = _layout_with_capture(FIXTURES / "a2_p16.pdf")
    document = DocumentExtraction(
        document_id="rv-row-ownership",
        page_count=1,
        pages=(evidence,),
    )
    archive = build_extraction_archive(document)
    path = tmp_path / "row-ownership-archive"
    archive.write(path)
    reloaded = load_extraction_archive(path)
    inventory, flow = _production_document_flow(reloaded.evidence, [])
    report = validate_document_flow(reloaded.evidence.document_id, inventory, flow)
    assert not report.valid
    assert all(finding.code == "source_atom_unaccounted" for finding in report.findings)
