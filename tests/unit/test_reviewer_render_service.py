from __future__ import annotations

from pathlib import Path
from uuid import UUID

from learning_platform.capabilities.reviewer_render.service import ReviewerRenderService
from learning_platform.models.book import (
    BookContentBlock,
    BookContentReference,
    BookFigureContent,
    BookRevision,
    BookRevisionManifest,
    BookSourceDisposition,
    BookSourceLocation,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    BookValidationStatus,
    SourceDispositionType,
    UnknownBookContent,
    WorkedExampleContent,
)
from learning_platform.models.document import (
    Callout,
    CanTableCell,
    CodeBlock,
    Definition,
    Equation,
    Exercise,
    FormAreaBlock,
    Heading,
    Link,
    ListBlock,
    ListItem,
    Note,
    Paragraph,
    Question,
    QuestionOption,
    Reference,
    SourceLocation,
    StyledText,
    TableBlock,
    TableRow,
    TextItem,
    TextRun,
)


def _uuid(value: int) -> UUID:
    return UUID(int=value)


def _revision_with_payloads(payloads: list[object]) -> BookRevision:
    source_ids = [_uuid(100 + index) for index in range(len(payloads))]
    content_blocks = [
        BookContentBlock(
            id=_uuid(200 + index),
            stable_key=f"content/{index}",
            payload=payload,
            source_node_ids=[source_ids[index]],
            source_locations=[
                BookSourceLocation(
                    source_node_id=source_ids[index],
                    location=SourceLocation(file="source.pdf", page=1, offset=index * 10),
                )
            ],
            transformation_lineage=["source-extraction"],
        )
        for index, payload in enumerate(payloads)
    ]
    references = [
        BookContentReference(
            id=_uuid(300 + index), content_block_key=block.stable_key, order=index
        )
        for index, block in enumerate(content_blocks)
    ]
    root = BookStructureNode(
        id=_uuid(400),
        stable_key="book/root",
        type=BookStructureType.BOOK,
        title="Book",
        order=0,
        children=[
            BookStructureNode(
                id=_uuid(401 + index),
                stable_key=f"book/section-{index + 1}",
                type=BookStructureType.SECTION,
                title=f"Section {index + 1}",
                order=index,
                content_references=[references[index]],
            )
            for index in range(len(references))
        ],
    )
    report_id = _uuid(500)
    manifest = BookRevisionManifest(
        source_document_id=_uuid(501),
        source_digest="a" * 64,
        source_archive_id="archive-1",
        canonical_source_node_ids=source_ids,
        domain_schema_version="1",
        structural_analyzer_version="1",
        assembler_version="1",
        mapping_version="1",
        normalization_version="1",
        content_transformation_version="1",
        configuration_digest="b" * 64,
        revision_fingerprint="c" * 64,
        learning_unit_mapping_digest="d" * 64,
        validation_report_id=report_id,
    )
    return BookRevision(
        id=_uuid(502),
        book_id=_uuid(503),
        revision_number=1,
        revision_fingerprint="c" * 64,
        manifest=manifest,
        validation_report=BookValidationReport(id=report_id, status=BookValidationStatus.VALID),
        root=root,
        content_blocks=content_blocks,
        source_dispositions=[
            BookSourceDisposition(
                id=_uuid(600 + index),
                source_node_id=source_id,
                disposition=SourceDispositionType.INCLUDED,
                owning_structure_keys=[f"book/section-{index + 1}"],
            )
            for index, source_id in enumerate(source_ids)
        ],
    )


def test_project_revision_pages_keeps_slices_from_multiple_semantic_nodes() -> None:
    text = StyledText(runs=[TextRun(text="Slice text")])
    revision = _revision_with_payloads([Paragraph(text=text), Heading(text=text, number="1")])

    pages = ReviewerRenderService().project_revision_pages(revision)

    assert list(pages) == [1]
    assert [item.content_block_key for item in pages[1].slices] == ["content/0", "content/1"]
    assert all(item.source_node_ids for item in pages[1].slices)
    assert all(item.source_locations[0].location.page == 1 for item in pages[1].slices)
    assert all(item.structure_references for item in pages[1].slices)
    assert all(
        item.structure_references[0][-1].stable_key.startswith("book/section-")
        for item in pages[1].slices
    )


def test_render_revision_page_formats_every_typed_payload() -> None:
    text = StyledText(runs=[TextRun(text="Readable text")])
    payloads = [
        Paragraph(text=text),
        TextItem(text=text),
        Heading(text=text, number="1"),
        Definition(term="Term", definition="Meaning"),
        Note(text=text),
        Callout(title="Example", text=text),
        Reference(label="R1", text="Reference text"),
        Exercise(question=text, solution="Solution"),
        Question(text=text, options=[QuestionOption(label="A", text=text)]),
        WorkedExampleContent(title="Worked", problem="Problem", solution="Answer"),
        BookFigureContent(
            asset={"asset_id": "asset-1", "source_node_id": str(_uuid(110))},
            alt_text="Diagram",
            caption="A figure",
        ),
        TableBlock(
            caption="Data",
            rows=[TableRow(cells=[CanTableCell(content=[TextRun(text="Cell")])])],
        ),
        Equation(latex="x^2", mathml="<math>x²</math>"),
        CodeBlock(language="python", code="print('safe')"),
        ListBlock(items=[ListItem(text=text)]),
        FormAreaBlock(display_hint="answer_box"),
        Link(text=text, url="https://example.invalid"),
        UnknownBookContent(original_type="future", original_payload={"text": "preserved"}),
    ]
    revision = _revision_with_payloads(payloads)

    rendered = ReviewerRenderService(max_text_chars=12000).render_book_page(
        ReviewerRenderService().project_revision_pages(revision)[1]
    )

    assert rendered.item_count == len(payloads)
    assert rendered.pdf_bytes.startswith(b"%PDF")
    assert rendered.png_bytes.startswith(b"\x89PNG")
    for expected in (
        "Readable text",
        "Meaning",
        "Solution",
        "asset-1",
        "Cell",
        "x^2",
        "print('safe')",
        "Form area",
        "https://example.invalid",
        "future",
        "Source nodes:",
        "Structural reference:",
    ):
        assert expected in rendered.text_summary


def test_to_base64_returns_ascii() -> None:
    payload = ReviewerRenderService().to_base64(b"abc")
    assert payload == "YWJj"


def test_persist_generated_pdf_writes_expected_path(tmp_path: Path) -> None:
    service = ReviewerRenderService(reviewer_generated_root=tmp_path)

    saved = service.persist_generated_pdf(
        pdf_bytes=b"%PDF-1.7 test",
        document_name="My Document.pdf",
        page_id="5_42",
    )

    saved_path = Path(saved)
    assert saved_path == tmp_path / "My Document.pdf" / "5_42.pdf"
    assert saved_path.read_bytes() == b"%PDF-1.7 test"
