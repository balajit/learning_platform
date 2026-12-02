"""Revisioned Book assembly and source-evidence tests."""

from __future__ import annotations

from uuid import UUID, uuid4

from learning_platform.models.book import (
    AssetReferenceStatus,
    BookCandidateDecision,
    BookFigureContent,
    BookLearningUnitMapping,
    BookStructureType,
    LearningMappingMethod,
    LearningMappingStatus,
    SourceDispositionType,
    UnknownBookContent,
)
from learning_platform.models.document import (
    AnswerOption,
    BlockStyle,
    BoundingBox,
    Callout,
    CanonicalDocument,
    CanTableCell,
    CellStyle,
    CodeBlock,
    Definition,
    DocumentNode,
    Equation,
    Exercise,
    ExerciseType,
    ExtractionBinding,
    Figure,
    FontInfo,
    FormAreaBlock,
    Heading,
    HeadingLevel,
    ListBlock,
    ListItem,
    MetadataBlock,
    Note,
    NoteType,
    PageBreak,
    PageFooter,
    PageHeader,
    Paragraph,
    Question,
    QuestionType,
    Reference,
    SourceLocation,
    StyledText,
    TableBlock,
    TableOfContents,
    TableOfContentsEntry,
    TableRow,
    TextItem,
    TextRun,
)
from learning_platform.models.learning_unit import LearningUnit, NodeRef, UnitType
from learning_platform.stages.book_assembler.assembler import BookAssembler


def _styled(text: str) -> StyledText:
    return StyledText(runs=[TextRun(text=text)])


def _node(
    content: object, *, page: int = 1, seq: int = 0, node_id: UUID | None = None
) -> DocumentNode:
    return DocumentNode(
        id=node_id or uuid4(),
        page=page,
        seq=seq,
        source=SourceLocation(file="source.pdf", page=page, offset=seq * 10, length=5),
        content=content,  # type: ignore[arg-type]
    )


def _heading(
    text: str,
    level: HeadingLevel,
    *,
    page: int = 1,
    seq: int = 0,
    number: str = "",
    node_id: UUID | None = None,
) -> DocumentNode:
    return _node(
        Heading(level=level, number=number, text=_styled(text)),
        page=page,
        seq=seq,
        node_id=node_id,
    )


def _document(nodes: list[DocumentNode], *, doc_id: UUID | None = None) -> CanonicalDocument:
    return CanonicalDocument(
        id=doc_id or UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
        source="source.pdf",
        title="Evidence Book",
        nodes=nodes,
    )


def _structures(revision: object) -> list[object]:
    result: list[object] = []

    def visit(node: object) -> None:
        result.append(node)
        for child in node.children:  # type: ignore[attr-defined]
            visit(child)

    visit(revision.root)  # type: ignore[attr-defined]
    return result


def _payload_by_source(revision: object) -> dict[UUID, object]:
    return {
        source_id: block.payload
        for block in revision.content_blocks  # type: ignore[attr-defined]
        for source_id in block.source_node_ids
    }


def _revision_row_ids(revision: object) -> list[UUID]:
    result = [revision.id, revision.validation_report.id]  # type: ignore[attr-defined]
    for structure in _structures(revision):
        result.append(structure.id)  # type: ignore[attr-defined]
        result.extend(reference.id for reference in structure.content_references)  # type: ignore[attr-defined]
    result.extend(block.id for block in revision.content_blocks)  # type: ignore[attr-defined]
    for candidate in revision.structural_candidates:  # type: ignore[attr-defined]
        result.append(candidate.id)
        result.extend(finding.id for finding in candidate.findings)
    result.extend(disposition.id for disposition in revision.source_dispositions)  # type: ignore[attr-defined]
    for mapping in revision.learning_unit_mappings:  # type: ignore[attr-defined]
        result.append(mapping.id)
        result.extend(finding.id for finding in mapping.findings)
    return result


def test_every_canonical_node_gets_one_explicit_disposition_and_payload_lineage() -> None:
    chapter = _heading("Chapter 1", HeadingLevel.CHAPTER, seq=0)
    body = _node(Paragraph(text=_styled("body")), seq=1)
    metadata = _node(MetadataBlock(key="source", value="unknown but visible"), seq=2)
    header = _node(PageHeader(text=_styled("running header")), seq=3)
    footer = _node(PageFooter(text=_styled("running footer")), seq=4)
    page_break = _node(PageBreak(page_number=2), page=2, seq=0)
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Chapter 1",
                    page_number=1,
                    node_id=chapter.id,
                    indent_level=0,
                )
            ]
        ),
        page=0,
        seq=0,
    )
    document = _document([toc, chapter, body, metadata, header, footer, page_break])

    revision = BookAssembler().assemble([], document)

    by_id = {item.source_node_id: item for item in revision.source_dispositions}
    assert set(by_id) == {node.id for node in document.nodes}
    assert len(by_id) == len(revision.source_dispositions)
    assert by_id[body.id].disposition == SourceDispositionType.INCLUDED
    assert by_id[metadata.id].disposition == SourceDispositionType.UNSUPPORTED_PRESERVED
    assert isinstance(_payload_by_source(revision)[metadata.id], UnknownBookContent)
    assert _payload_by_source(revision)[metadata.id].original_type == "metadata_block"
    for node in (header, footer, page_break, toc):
        assert by_id[node.id].disposition == SourceDispositionType.NON_CONTENT
        assert by_id[node.id].reason
    body_block = next(
        block for block in revision.content_blocks if body.id in block.source_node_ids
    )
    assert body_block.source_locations[0].source_node_id == body.id
    assert body_block.source_locations[0].location.page == 1


def test_multiple_headings_on_one_page_and_cross_page_content_build_nested_hierarchy() -> None:
    chapter = _heading("Chapter 1: Foundations", HeadingLevel.CHAPTER, seq=0)
    chapter.style = BlockStyle(font=FontInfo(size=20, is_bold=True))
    chapter.bbox = BoundingBox(y=36, width=400, height=24, page_width=612, page_height=792)
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Chapter 1: Foundations",
                    page_number=1,
                    node_id=chapter.id,
                    indent_level=0,
                )
            ]
        ),
        page=0,
        seq=0,
    )
    section = _heading("1.1 Matter", HeadingLevel.SECTION, seq=1)
    first_page = _node(Paragraph(text=_styled("first page")), seq=2)
    second_page = _node(Paragraph(text=_styled("continued")), page=2, seq=0)
    subsection = _heading("1.1.1 Atoms", HeadingLevel.SUBSECTION, page=2, seq=1)
    third_page = _node(Paragraph(text=_styled("subsection text")), page=3, seq=0)
    next_section = _heading("1.2 Change", HeadingLevel.SECTION, page=3, seq=1)
    final_text = _node(Paragraph(text=_styled("new section")), page=3, seq=2)

    revision = BookAssembler().assemble(
        [],
        _document(
            [
                toc,
                chapter,
                section,
                first_page,
                second_page,
                subsection,
                third_page,
                next_section,
                final_text,
            ]
        ),
    )

    chapter_node = revision.root.children[0]
    section_node = chapter_node.children[0]
    subsection_node = section_node.children[0]
    second_section = chapter_node.children[1]
    assert [chapter_node.type, section_node.type, subsection_node.type] == [
        BookStructureType.CHAPTER,
        BookStructureType.SECTION,
        BookStructureType.SUBSECTION,
    ]
    assert [child.title for child in chapter_node.children] == ["1.1 Matter", "1.2 Change"]
    assert [ref.content_block_key for ref in section_node.content_references]
    assert len(section_node.content_references) == 3
    assert len(subsection_node.content_references) == 2
    assert len(second_section.content_references) == 2
    assert len(revision.structural_candidates) == 4
    assert revision.structural_candidates[0].decision == BookCandidateDecision.ACCEPTED
    assert revision.structural_candidates[0].resolved_structure_key == chapter_node.stable_key
    assert revision.structural_candidates[0].layout_evidence
    assert revision.structural_candidates[0].layout_evidence[0].details["style"]["font"]["is_bold"]
    assert revision.structural_candidates[1].numbering_evidence
    assert revision.structural_candidates[1].resolved_structure_key == section_node.stable_key
    assert revision.structural_candidates[2].resolved_structure_key == subsection_node.stable_key
    assert revision.structural_candidates[3].resolved_structure_key == second_section.stable_key
    assert revision.structural_candidates[1].neighboring_hierarchy == ["Chapter 1: Foundations"]


def test_keyword_only_heading_remains_inferred_without_corroborating_evidence() -> None:
    heading = _heading("Chapter 7: Evidence", HeadingLevel.CHAPTER)

    revision = BookAssembler().assemble([], _document([heading]))

    candidate = revision.structural_candidates[0]
    assert candidate.proposed_type == BookStructureType.CHAPTER
    assert candidate.decision == BookCandidateDecision.INFERRED
    assert candidate.confidence is not None and candidate.confidence < 0.8


def test_page_count_never_creates_semantic_chapters_or_lessons() -> None:
    nodes = [_node(Paragraph(text=_styled(f"page {page}")), page=page) for page in range(1, 21)]

    revision = BookAssembler().assemble([], _document(nodes))

    assert [child.type for child in revision.root.children] == [
        BookStructureType.UNSTRUCTURED_CONTENT
    ]
    assert len(revision.root.children[0].content_references) == 20
    assert all(
        structure.type not in {BookStructureType.CHAPTER, BookStructureType.SECTION}
        for structure in _structures(revision)
    )


def test_one_node_mapping_is_source_evidenced_and_revision_is_not_learning_ready() -> None:
    paragraph = _node(Paragraph(text=_styled("mapped content")))
    unit = LearningUnit(
        unit_type=UnitType.TOPIC,
        title="Evidence-backed topic",
        content_references=[NodeRef(node_id=paragraph.id)],
    )

    revision = BookAssembler().assemble([unit], _document([paragraph]))

    assert len(revision.learning_unit_mappings) == 1
    mapping = revision.learning_unit_mappings[0]
    assert mapping.status == LearningMappingStatus.EXACT
    assert mapping.content_block_key is not None
    assert mapping.evidence[0].reference == str(paragraph.id)
    assert mapping.eligible_for_learning_readiness
    assert not hasattr(revision, "readiness")


def test_mapping_with_unresolved_source_anchors_remains_inferred() -> None:
    paragraph = _node(Paragraph(text=_styled("partially resolved")))
    unit = LearningUnit(
        unit_type=UnitType.TOPIC,
        title="Partial evidence",
        source_node_ids=[paragraph.id, uuid4()],
    )

    revision = BookAssembler().assemble([unit], _document([paragraph]))

    assert len(revision.learning_unit_mappings) == 1
    mapping = revision.learning_unit_mappings[0]
    assert mapping.status == LearningMappingStatus.INFERRED
    assert mapping.evidence[0].details["unresolved_source_node_count"] == 1
    assert not mapping.eligible_for_learning_readiness


def test_ambiguous_evidence_is_not_readiness_eligible_and_order_does_not_create_mapping() -> None:
    first = _node(Paragraph(text=_styled("first")), seq=0)
    second = _node(Paragraph(text=_styled("second")), seq=1)
    units = [
        LearningUnit(
            unit_type=UnitType.LESSON,
            title="A",
            source_node_ids=[first.id],
        ),
        LearningUnit(
            unit_type=UnitType.LESSON,
            title="B",
            source_node_ids=[first.id],
        ),
        LearningUnit(
            unit_type=UnitType.TOPIC,
            title="Multi-node unit",
            source_node_ids=[first.id, second.id],
        ),
        LearningUnit(unit_type=UnitType.TOPIC, title="No source anchors"),
    ]

    revision = BookAssembler().assemble(units, _document([first, second]))

    ambiguous = [
        item
        for item in revision.learning_unit_mappings
        if item.status == LearningMappingStatus.AMBIGUOUS
    ]
    assert len(ambiguous) == 3
    assert all(not item.eligible_for_learning_readiness for item in ambiguous)
    assert all(item.method.value != "order_only" for item in revision.learning_unit_mappings)
    assert all(item.learning_unit_id != units[3].id for item in revision.learning_unit_mappings)
    multi_node_mappings = [
        item for item in revision.learning_unit_mappings if item.learning_unit_id == units[2].id
    ]
    assert len(multi_node_mappings) == 2
    assert {item.status for item in multi_node_mappings} == {
        LearningMappingStatus.AMBIGUOUS,
        LearningMappingStatus.SUPPORTED,
    }
    assert len(revision.learning_unit_mappings) == 4
    order_only = BookLearningUnitMapping(
        learning_unit_id=units[3].id,
        content_block_key=revision.content_blocks[0].stable_key,
        method=LearningMappingMethod.ORDER_ONLY,
        status=LearningMappingStatus.INFERRED,
    )
    assert not order_only.eligible_for_learning_readiness


def test_semantic_payloads_keep_types_topology_math_forms_nested_lists_and_asset_references() -> (
    None
):
    exercise = _node(
        Exercise(
            exercise_type=ExerciseType.MULTIPLE_CHOICE,
            question=_styled("Choose the answer"),
            options=[AnswerOption(label="A", text=_styled("one"))],
        ),
        seq=0,
    )
    question = _node(
        Question(question_type=QuestionType.FILL_IN_BLANK, text=_styled("Question")), seq=1
    )
    definition = _node(Definition(term="atom", definition="matter"), seq=2)
    note = _node(Note(note_type=NoteType.TIP, text=_styled("remember")), seq=3)
    callout = _node(Callout(title="Example", text=_styled("callout")), seq=4)
    reference = _node(Reference(label="Source", text="Citation"), seq=5)
    table = _node(
        TableBlock(
            rows=[
                TableRow(
                    cells=[
                        CanTableCell(
                            content=[TextRun(text="merged")],
                            row_span=2,
                            col_span=3,
                            header=True,
                            cell_style=CellStyle(background_color="#eef"),
                        )
                    ]
                )
            ],
            caption="Data",
        ),
        seq=6,
    )
    equation = _node(Equation(latex=r"x^2", mathml="<math/>", label="eq. 1"), seq=7)
    list_parent = _node(ListBlock(items=[ListItem(text=_styled("parent"))]), seq=8)
    list_child = _node(ListBlock(items=[ListItem(text=_styled("nested"))]), seq=9)
    list_child.parent_id = list_parent.id
    list_parent.children = [list_child]
    form = _node(FormAreaBlock(display_hint="word_bank"), seq=10)
    form_child = _node(
        # TextItem is a separate canonical child and remains a separate payload.
        TextItem(text=_styled("choice")),
        seq=11,
    )
    form_child.parent_id = form.id
    form.children = [form_child]
    figure = _node(
        Figure(
            image_uri="asset://figure-1",
            storage_key="images/figure-1.png",
            alt_text="diagram",
            caption_text="Figure caption",
            image_base64=b"do-not-persist",
        ),
        seq=12,
    )
    external_figure = _node(Figure(image_uri="asset://external"), seq=13)
    missing_figure = _node(Figure(alt_text="No stored asset"), seq=14)
    code = _node(CodeBlock(code="print(1)", language="python", filename="example.py"), seq=15)
    nodes = [
        exercise,
        question,
        definition,
        note,
        callout,
        reference,
        table,
        equation,
        list_parent,
        form,
        form_child,
        figure,
        external_figure,
        missing_figure,
        code,
    ]

    revision = BookAssembler().assemble([], _document(nodes))
    payloads = _payload_by_source(revision)

    assert payloads[exercise.id].type == "exercise"
    assert payloads[question.id].type == "question"
    assert payloads[definition.id].type == "definition"
    assert payloads[note.id].type == "note"
    assert payloads[callout.id].type == "callout"
    assert payloads[reference.id].type == "reference"
    assert payloads[table.id].rows[0].cells[0].row_span == 2
    assert payloads[table.id].rows[0].cells[0].col_span == 3
    assert payloads[table.id].rows[0].cells[0].cell_style.background_color == "#eef"
    assert payloads[equation.id].mathml == "<math/>"
    assert payloads[equation.id].latex == r"x^2"
    assert payloads[list_parent.id].type == "list"
    assert any(
        block.metadata["canonical_child_node_ids"] == [str(list_child.id)]
        for block in revision.content_blocks
        if list_parent.id in block.source_node_ids
    )
    assert payloads[form.id].display_hint == "word_bank"
    assert payloads[form_child.id].type == "text_item"
    figure_payload = payloads[figure.id]
    assert isinstance(figure_payload, BookFigureContent)
    assert figure_payload.asset.storage_key == "images/figure-1.png"
    assert figure_payload.asset.source_node_id == figure.id
    assert figure_payload.asset.asset_id == str(figure.id)
    assert figure_payload.asset.status == AssetReferenceStatus.AVAILABLE
    assert "do-not-persist" not in repr(figure_payload.model_dump(mode="json"))
    external_payload = payloads[external_figure.id]
    missing_payload = payloads[missing_figure.id]
    assert external_payload.asset.asset_id == str(external_figure.id)
    assert external_payload.asset.status == AssetReferenceStatus.UNVERIFIED
    assert missing_payload.asset.asset_id == str(missing_figure.id)
    assert missing_payload.asset.status == AssetReferenceStatus.MISSING
    assert payloads[code.id].filename == "example.py"


def test_lined_field_group_is_explicitly_preserved_as_unknown_content() -> None:
    from learning_platform.models.document import LinedFieldGroupBlock

    chapter = _heading("Chapter 1", HeadingLevel.CHAPTER, seq=0)
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Chapter 1", page_number=1, node_id=chapter.id, indent_level=0
                )
            ]
        ),
        page=0,
        seq=0,
    )
    node = _node(LinedFieldGroupBlock(headers=["A"], column_count=1), seq=1)
    revision = BookAssembler().assemble([], _document([toc, chapter, node]))
    disposition = next(
        item for item in revision.source_dispositions if item.source_node_id == node.id
    )
    content_block = next(
        block for block in revision.content_blocks if node.id in block.source_node_ids
    )
    payload = content_block.payload

    assert disposition.disposition == SourceDispositionType.UNSUPPORTED_PRESERVED
    assert isinstance(payload, UnknownBookContent)
    assert payload.original_type == "lined_field_group"
    assert payload.original_payload["headers"] == ["A"]
    assert content_block.source_node_ids == [node.id]


def test_structural_candidates_retain_toc_conflicts_and_decision_status() -> None:
    heading_id = uuid4()
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Different title", page_number=1, node_id=heading_id, indent_level=0
                )
            ]
        ),
        page=0,
    )
    heading = _heading("Chapter 2: Matter", HeadingLevel.CHAPTER, number="2", node_id=heading_id)
    intervening_text = _node(Paragraph(text=_styled("unstructured interim text")), seq=1)
    supported_heading = _heading(
        "1.1 Supported boundary",
        HeadingLevel.SECTION,
        seq=2,
        number="1.1",
    )
    following_text = _node(Paragraph(text=_styled("supported section text")), seq=3)

    revision = BookAssembler().assemble(
        [], _document([toc, heading, intervening_text, supported_heading, following_text])
    )

    candidate = next(
        item for item in revision.structural_candidates if heading.id in item.source_node_ids
    )
    supported_candidate = next(
        item
        for item in revision.structural_candidates
        if supported_heading.id in item.source_node_ids
    )
    assert candidate.toc_evidence[0].source_node_ids == [toc.id]
    assert candidate.numbering_evidence[0].details["number"] == "2"
    assert candidate.conflicts
    assert candidate.decision == BookCandidateDecision.UNRESOLVED
    assert candidate.resolved_structure_key is None
    assert candidate.findings
    assert supported_candidate.decision == BookCandidateDecision.ACCEPTED
    assert supported_candidate.resolved_structure_key == revision.root.children[1].stable_key

    unstructured, supported_section = revision.root.children
    assert unstructured.type == BookStructureType.UNSTRUCTURED_CONTENT
    assert heading.id not in unstructured.source_node_ids
    assert str(heading.id) in unstructured.metadata["unresolved_heading_source_node_ids"]
    assert candidate.candidate_key in unstructured.metadata["unresolved_candidate_keys"]
    assert len(unstructured.content_references) == 2
    assert len(supported_section.content_references) == 2
    heading_block = next(
        block for block in revision.content_blocks if heading.id in block.source_node_ids
    )
    assert heading_block.payload.type == "heading"
    disposition = next(
        item for item in revision.source_dispositions if item.source_node_id == heading.id
    )
    assert disposition.owning_structure_keys == []
    assert candidate.resolved_structure_key not in {
        structure.stable_key for structure in _structures(revision)
    }


def test_unmatched_toc_entries_remain_unresolved_candidates() -> None:
    toc = _node(
        TableOfContents(
            entries=[TableOfContentsEntry(label="Missing heading", page_number=4, indent_level=1)]
        ),
        page=0,
    )

    revision = BookAssembler().assemble([], _document([toc]))

    assert len(revision.structural_candidates) == 1
    candidate = revision.structural_candidates[0]
    assert candidate.heading_text == "Missing heading"
    assert candidate.proposed_type == BookStructureType.SECTION
    assert candidate.decision == BookCandidateDecision.UNRESOLVED
    assert candidate.conflicts
    assert candidate.source_node_ids == [toc.id]


def test_learning_unit_eligibility_inventory_covers_normal_and_degraded_rules() -> None:
    nodes = [
        _node(Paragraph(text=_styled(f"unit content {index}")), page=index)
        for index in range(1, 7)
    ]
    lesson = LearningUnit(
        id=UUID("11111111-1111-4111-8111-111111111111"),
        unit_type=UnitType.LESSON,
        title="Lesson",
        source_node_ids=[nodes[0].id],
    )
    topic = LearningUnit(
        id=UUID("22222222-2222-4222-8222-222222222222"),
        unit_type=UnitType.TOPIC,
        title="Topic",
        content_references=[NodeRef(node_id=nodes[1].id), NodeRef(node_id=nodes[4].id)],
        definitions=[NodeRef(node_id=nodes[2].id)],
    )
    module = LearningUnit(
        id=UUID("33333333-3333-4333-8333-333333333333"),
        unit_type=UnitType.MODULE,
        title="Container",
        source_node_ids=[nodes[2].id],
    )
    course = LearningUnit(
        id=UUID("44444444-4444-4444-8444-444444444444"),
        unit_type=UnitType.COURSE,
        title="Course",
        source_node_ids=[nodes[3].id],
    )

    normal_revision = BookAssembler().assemble([lesson, topic, module, course], _document(nodes))
    reordered_topic = topic.model_copy(
        update={
            "title": "Renamed topic",
            "content_references": list(reversed(topic.content_references)),
        }
    )
    reordered_revision = BookAssembler().assemble(
        [course, module, reordered_topic, lesson], _document(nodes)
    )
    normal_manifest = normal_revision.manifest
    normal_inventory = {
        item.learning_unit_id: item for item in normal_manifest.learning_unit_mapping_inventory
    }
    assert set(normal_inventory) == {lesson.id, topic.id, module.id, course.id}
    assert normal_manifest.eligible_learning_unit_ids == sorted([lesson.id, topic.id], key=str)
    assert set(normal_manifest.eligible_learning_unit_ids).issubset(normal_inventory)
    assert normal_inventory[lesson.id].unit_type == UnitType.LESSON
    assert normal_inventory[topic.id].unit_type == UnitType.TOPIC
    assert normal_inventory[topic.id].content_reference_node_ids == sorted(
        [nodes[1].id, nodes[2].id, nodes[4].id], key=str
    )
    assert normal_inventory[module.id].source_node_ids == [nodes[2].id]
    assert len(normal_manifest.learning_unit_mapping_digest) == 64
    assert reordered_revision.revision_fingerprint == normal_revision.revision_fingerprint
    assert reordered_revision.manifest.learning_unit_mapping_inventory == (
        normal_manifest.learning_unit_mapping_inventory
    )
    assert [item.id for item in reordered_revision.learning_unit_mappings] == [
        item.id for item in normal_revision.learning_unit_mappings
    ]

    leaf_module = LearningUnit(
        id=UUID("55555555-5555-4555-8555-555555555555"),
        unit_type=UnitType.MODULE,
        title="Leaf module",
        source_node_ids=[nodes[4].id],
    )
    parent_module = LearningUnit(
        id=UUID("66666666-6666-4666-8666-666666666666"),
        unit_type=UnitType.MODULE,
        title="Parent module",
        children_ids=[leaf_module.id],
        source_node_ids=[nodes[5].id],
    )
    leaf_module.parent_id = parent_module.id
    empty_module = LearningUnit(
        id=UUID("77777777-7777-4777-8777-777777777777"),
        unit_type=UnitType.MODULE,
        title="Empty module",
    )
    degraded_revision = BookAssembler().assemble(
        [parent_module, empty_module, leaf_module], _document(nodes)
    )
    degraded_manifest = degraded_revision.manifest
    degraded_inventory_ids = {
        item.learning_unit_id for item in degraded_manifest.learning_unit_mapping_inventory
    }
    degraded_inventory = {
        item.learning_unit_id: item for item in degraded_manifest.learning_unit_mapping_inventory
    }
    assert degraded_inventory_ids == {parent_module.id, empty_module.id, leaf_module.id}
    assert degraded_manifest.eligible_learning_unit_ids == [leaf_module.id]
    assert set(degraded_manifest.eligible_learning_unit_ids).issubset(degraded_inventory_ids)
    assert degraded_inventory[parent_module.id].children_ids == [leaf_module.id]
    assert degraded_inventory[leaf_module.id].parent_id == parent_module.id
    assert degraded_inventory[leaf_module.id].unit_type == UnitType.MODULE


def test_fingerprint_and_logical_keys_are_deterministic_for_same_bound_input() -> None:
    toc_id = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
    heading_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
    paragraph_id = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(label="Conflicting label", page_number=1, node_id=heading_id)
            ]
        ),
        page=0,
        node_id=toc_id,
    )
    heading = _heading("Chapter 1: Stable", HeadingLevel.CHAPTER, number="1", node_id=heading_id)
    paragraph = _node(Paragraph(text=_styled("stable")), node_id=paragraph_id, seq=1)
    document = _document([toc, heading, paragraph])
    unit = LearningUnit(
        unit_type=UnitType.LESSON,
        title="Mapped stable content",
        source_node_ids=[heading.id, paragraph.id],
    )
    source_sha256 = "a" * 64
    document.metadata.extraction = ExtractionBinding(
        archive_id="archive-identity",
        source_sha256=source_sha256,
    )

    first = BookAssembler().assemble(
        [unit], document, configuration={"strict": True}, assembler_version="2"
    )
    second = BookAssembler().assemble(
        [unit], document, configuration={"strict": True}, assembler_version="2"
    )
    changed_revision = BookAssembler().assemble(
        [unit], document, configuration={"strict": True}, assembler_version="3"
    )
    equivalent_unit = unit.model_copy(
        update={
            "title": "Different display title",
            "source_node_ids": [paragraph.id, heading.id],
        }
    )
    equivalent_revision = BookAssembler().assemble(
        [equivalent_unit], document, configuration={"strict": True}, assembler_version="2"
    )
    changed_mapping_unit = unit.model_copy(update={"source_node_ids": [heading.id]})
    changed_mapping_revision = BookAssembler().assemble(
        [changed_mapping_unit], document, configuration={"strict": True}, assembler_version="2"
    )

    assert first.revision_fingerprint == second.revision_fingerprint
    assert first.manifest.source_digest == source_sha256
    assert first.manifest.source_archive_id == "archive-identity"
    assert (
        first.manifest.learning_unit_mapping_digest == second.manifest.learning_unit_mapping_digest
    )
    assert first.manifest.eligible_learning_unit_ids == [unit.id]
    assert [item.learning_unit_id for item in first.manifest.learning_unit_mapping_inventory] == [
        unit.id
    ]
    assert equivalent_revision.revision_fingerprint == first.revision_fingerprint
    assert equivalent_revision.manifest.learning_unit_mapping_digest == (
        first.manifest.learning_unit_mapping_digest
    )
    assert changed_mapping_revision.manifest.learning_unit_mapping_digest != (
        first.manifest.learning_unit_mapping_digest
    )
    assert changed_mapping_revision.revision_fingerprint != first.revision_fingerprint
    assert changed_revision.revision_fingerprint != first.revision_fingerprint
    assert first.root.stable_key == second.root.stable_key
    assert [item.stable_key for item in first.content_blocks] == [
        item.stable_key for item in second.content_blocks
    ]
    assert [item.stable_key for item in _structures(first)] == [
        item.stable_key for item in _structures(second)
    ]
    assert first.id == second.id
    assert _revision_row_ids(first) == _revision_row_ids(second)

    assert first.book_id == changed_revision.book_id
    assert first.root.stable_key == changed_revision.root.stable_key
    assert [item.stable_key for item in _structures(first)] == [
        item.stable_key for item in _structures(changed_revision)
    ]
    assert [item.stable_key for item in first.content_blocks] == [
        item.stable_key for item in changed_revision.content_blocks
    ]
    assert [item.candidate_key for item in first.structural_candidates] == [
        item.candidate_key for item in changed_revision.structural_candidates
    ]
    first_row_ids = set(_revision_row_ids(first))
    changed_row_ids = set(_revision_row_ids(changed_revision))
    assert len(first_row_ids) == len(_revision_row_ids(first))
    assert len(changed_row_ids) == len(_revision_row_ids(changed_revision))
    assert first_row_ids.isdisjoint(changed_row_ids)
