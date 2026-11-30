"""Generalized row-preservation and document-flow ownership contracts."""

from __future__ import annotations

import sys
from pathlib import Path

import fitz

sys.path.insert(0, "src")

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
        block for block in layout.blocks_in_order()
        if getattr(block, "matrixed_group", None) is not None
    ]
    assert len(matrixed) == 1
    group = matrixed[0].matrixed_group
    assert all("Table C." not in str(value) for row in group.cells for value in row)
    flow_text = " ".join(
        line.text for block in layout.blocks_in_order()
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
            "content": {"type": "paragraph", "metadata": {
                "extraction_source_references": [source_id],
            }},
        },
        {
            "id": "node-b",
            "content": {"type": "paragraph", "metadata": {
                "extraction_source_references": [source_id],
            }},
        },
    ]
    derived_inventory, duplicate_flow = _production_document_flow(
        document, duplicate_nodes,
    )
    duplicate_report = validate_document_flow(
        document.document_id, derived_inventory, duplicate_flow,
    )
    assert not duplicate_report.valid
    assert any(
        finding.code == "source_atom_multiple_dispositions"
        for finding in duplicate_report.findings
    )

    foreign_node = [{
        "id": "foreign",
        "content": {"type": "paragraph", "metadata": {
            "extraction_source_references": ["foreign/source/line"],
        }},
    }]
    _, foreign_flow = _production_document_flow(document, foreign_node)
    foreign_report = validate_document_flow(
        document.document_id, derived_inventory, foreign_flow,
    )
    assert not foreign_report.valid
    assert any(
        finding.code == "source_atom_not_in_inventory"
        for finding in foreign_report.findings
    )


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
    assert all(
        finding.code == "source_atom_unaccounted"
        for finding in report.findings
    )
