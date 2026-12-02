"""Synthetic, source-grounded structural-analysis Phase 2 coverage."""

from __future__ import annotations

from typing import cast
from uuid import UUID

import pytest

from learning_platform.models.book import (
    AssemblyStatus,
    BookCandidateDecision,
    BookContentReference,
    BookRevision,
    BookSourceDisposition,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    BookValidationStatus,
    LearningMappingStatus,
    PublicationStatus,
    SourceDispositionType,
)
from learning_platform.models.document import (
    BlockStyle,
    BoundingBox,
    CanonicalDocument,
    DocumentNode,
    FontInfo,
    Heading,
    HeadingLevel,
    PageFooter,
    PageHeader,
    Paragraph,
    SourceLocation,
    StyledText,
    TableOfContents,
    TableOfContentsEntry,
    TextRun,
)
from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.services.book_revision_readiness import (
    validate_book_revision_readiness,
)
from learning_platform.stages.book_assembler.assembler import (
    BookAssembler,
    _SourceDispositionPlan,
)


def _id(number: int) -> UUID:
    return UUID(int=number)


def _styled(text: str) -> StyledText:
    return StyledText(runs=[TextRun(text=text)])


def _node(content: object, *, number: int, page: int = 1, seq: int = 0) -> DocumentNode:
    return DocumentNode(
        id=_id(number),
        page=page,
        seq=seq,
        source=SourceLocation(file="synthetic.pdf", page=page, offset=seq, length=1),
        content=content,  # type: ignore[arg-type]
    )


def _heading(
    text: str,
    level: HeadingLevel,
    *,
    number: int,
    page: int = 1,
    seq: int = 0,
    heading_number: str = "",
) -> DocumentNode:
    return _node(
        Heading(level=level, number=heading_number, text=_styled(text)),
        number=number,
        page=page,
        seq=seq,
    )


def _document(*nodes: DocumentNode) -> CanonicalDocument:
    return CanonicalDocument(
        id=_id(1_000),
        source="synthetic.pdf",
        title="Synthetic Structure",
        nodes=list(nodes),
    )


def _walk(revision: object) -> list[object]:
    result: list[object] = []

    def visit(node: object) -> None:
        result.append(node)
        for child in node.children:  # type: ignore[attr-defined]
            visit(child)

    visit(revision.root)  # type: ignore[attr-defined]
    return result


def _candidate_for(revision: object, node: DocumentNode) -> object:
    return next(
        candidate
        for candidate in revision.structural_candidates  # type: ignore[attr-defined]
        if node.id in candidate.source_node_ids
    )


def _reconcile_revision(
    revision: BookRevision,
    source_occurrences: list[DocumentNode],
    **overrides: object,
) -> BookValidationReport:
    dispositions = cast(
        "list[BookSourceDisposition]",
        overrides.get("dispositions", revision.source_dispositions),
    )
    owner_by_source = {
        item.source_node_id: item.owning_structure_keys[0]
        for item in dispositions
        if item.owning_structure_keys
    }
    arguments: dict[str, object] = {
        "source_occurrences": source_occurrences,
        "dispositions": revision.source_dispositions,
        "owner_by_source": owner_by_source,
        "root": revision.root,
        "content_blocks": revision.content_blocks,
        "mappings": revision.learning_unit_mappings,
        "mapping_inventory": revision.manifest.learning_unit_mapping_inventory,
        "revision_id": revision.id,
        "validation_report_id": revision.validation_report.id,
    }
    arguments.update(overrides)
    return BookAssembler._reconcile_source_inventory(**arguments)  # type: ignore[arg-type]


def test_keyword_only_heading_is_inferred_and_never_materializes_chapter() -> None:
    heading = _heading("Chapter 9: A plausible label", HeadingLevel.CHAPTER, number=10)
    body = _node(Paragraph(text=_styled("Synthetic body text")), number=11, seq=1)

    revision = BookAssembler().assemble([], _document(heading, body))

    candidate = _candidate_for(revision, heading)
    assert candidate.decision == BookCandidateDecision.INFERRED
    assert candidate.proposed_type == BookStructureType.CHAPTER
    assert candidate.resolved_structure_key is not None
    assert candidate.layout_evidence[0].details["source_page"] == heading.page
    assert candidate.layout_evidence[0].details["proposed_level"] == int(HeadingLevel.CHAPTER)
    assert not any(structure.type == BookStructureType.CHAPTER for structure in _walk(revision))
    assert all(
        structure.type == BookStructureType.UNSTRUCTURED_CONTENT
        for structure in revision.root.children
    )


def test_empty_heading_is_rejected_without_discarding_its_source_content() -> None:
    heading = _node(Heading(text=_styled("")), number=12)

    revision = BookAssembler().assemble([], _document(heading))

    candidate = _candidate_for(revision, heading)
    assert candidate.decision == BookCandidateDecision.REJECTED
    assert candidate.conflicts
    assert candidate.resolved_structure_key is None
    disposition = next(
        item for item in revision.source_dispositions if item.source_node_id == heading.id
    )
    assert disposition.disposition == SourceDispositionType.UNRESOLVED
    assert disposition.owning_structure_keys == []
    assert any(heading.id in block.source_node_ids for block in revision.content_blocks)


def test_exact_toc_part_heading_materializes_without_a_numeric_heading_level() -> None:
    part = _node(Heading(text=_styled("Part I: Foundations")), number=13)
    chapter = _heading(
        "Chapter 1: Foundational Concepts",
        HeadingLevel.CHAPTER,
        number=15,
        seq=1,
    )
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Part I: Foundations",
                    page_number=1,
                    node_id=part.id,
                    indent_level=0,
                ),
                TableOfContentsEntry(
                    label="Chapter 1: Foundational Concepts",
                    page_number=1,
                    node_id=chapter.id,
                    indent_level=1,
                ),
            ]
        ),
        number=14,
        page=0,
    )

    revision = BookAssembler().assemble([], _document(toc, part, chapter))

    candidate = _candidate_for(revision, part)
    assert candidate.decision == BookCandidateDecision.ACCEPTED
    assert revision.root.children[0].type == BookStructureType.PART
    assert revision.root.children[0].children[0].type == BookStructureType.CHAPTER
    assert revision.root.children[0].content_references == []
    assert not any(
        evidence.kind == "heading_source_anchor" and evidence.details["proposed_level"] is not None
        for evidence in candidate.layout_evidence
    )


def test_childless_exact_toc_part_candidate_remains_unresolved() -> None:
    part = _node(Heading(text=_styled("Part I: Foundations")), number=16)
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Part I: Foundations",
                    page_number=1,
                    node_id=part.id,
                    indent_level=0,
                )
            ]
        ),
        number=17,
        page=0,
    )

    revision = BookAssembler().assemble([], _document(toc, part))

    candidate = _candidate_for(revision, part)
    assert candidate.decision == BookCandidateDecision.UNRESOLVED
    assert candidate.resolved_structure_key is None
    assert not any(structure.type == BookStructureType.PART for structure in _walk(revision))
    disposition = next(
        item for item in revision.source_dispositions if item.source_node_id == part.id
    )
    assert disposition.disposition == SourceDispositionType.UNRESOLVED
    assert revision.validation_report.status == BookValidationStatus.DEGRADED
    assert "SOURCE_OCCURRENCES_UNRESOLVED" in {
        diagnostic.code for diagnostic in revision.validation_report.diagnostics
    }


def test_nested_part_candidate_remains_unresolved_instead_of_flattening() -> None:
    part = _node(Heading(text=_styled("Part I: Foundations")), number=18)
    chapter = _heading(
        "Chapter 1: Foundational Concepts",
        HeadingLevel.CHAPTER,
        number=19,
        seq=1,
    )
    nested_part = _node(Heading(text=_styled("Part A: Nested Candidate")), number=20, seq=2)
    nested_chapter = _heading(
        "Chapter A: Nested Content",
        HeadingLevel.CHAPTER,
        number=22,
        seq=3,
    )
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Part I: Foundations",
                    page_number=1,
                    node_id=part.id,
                    indent_level=0,
                ),
                TableOfContentsEntry(
                    label="Chapter 1: Foundational Concepts",
                    page_number=1,
                    node_id=chapter.id,
                    indent_level=1,
                ),
                TableOfContentsEntry(
                    label="Part A: Nested Candidate",
                    page_number=1,
                    node_id=nested_part.id,
                    indent_level=1,
                ),
                TableOfContentsEntry(
                    label="Chapter A: Nested Content",
                    page_number=1,
                    node_id=nested_chapter.id,
                    indent_level=2,
                ),
            ]
        ),
        number=23,
        page=0,
    )

    revision = BookAssembler().assemble(
        [], _document(toc, part, chapter, nested_part, nested_chapter)
    )

    parent_candidate = _candidate_for(revision, part)
    nested_candidate = _candidate_for(revision, nested_part)
    nested_chapter_candidate = _candidate_for(revision, nested_chapter)
    assert parent_candidate.decision == BookCandidateDecision.ACCEPTED
    assert nested_candidate.decision == BookCandidateDecision.UNRESOLVED
    assert any("nested PART" in conflict for conflict in nested_candidate.conflicts)
    assert nested_chapter_candidate.decision == BookCandidateDecision.UNRESOLVED
    assert any(
        "unsupported nested PART" in conflict for conflict in nested_chapter_candidate.conflicts
    )
    assert [child.type for child in revision.root.children[0].children] == [
        BookStructureType.CHAPTER
    ]
    assert [
        structure.type for structure in _walk(revision) if structure.type == BookStructureType.PART
    ] == [BookStructureType.PART]
    assert BookStructureType.CHAPTER not in {child.type for child in revision.root.children}


def test_toc_anchored_front_and_back_matter_headings_keep_semantic_types() -> None:
    expected = [
        ("Preface", BookStructureType.FRONT_MATTER),
        ("Appendix A", BookStructureType.APPENDIX),
        ("Glossary", BookStructureType.BACK_MATTER),
        ("Index", BookStructureType.BACK_MATTER),
        ("References", BookStructureType.BACK_MATTER),
    ]
    headings = [
        _heading(label, HeadingLevel.CHAPTER, number=30 + index, page=index + 1, seq=0)
        for index, (label, _) in enumerate(expected)
    ]
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label=heading.content.text.plain_text,
                    page_number=heading.page,
                    node_id=heading.id,
                    indent_level=0,
                )
                for heading in headings
            ]
        ),
        number=40,
        page=0,
    )

    revision = BookAssembler().assemble([], _document(toc, *headings))

    assert [structure.type for structure in revision.root.children] == [
        structure_type for _, structure_type in expected
    ]
    assert all(
        _candidate_for(revision, heading).decision == BookCandidateDecision.ACCEPTED
        for heading in headings
    )


def test_exact_toc_anchor_and_consistent_numbering_accept_with_multiple_headings_per_page() -> (
    None
):
    chapter = _heading("Foundations", HeadingLevel.CHAPTER, number=20, seq=0)
    section = _heading(
        "Matter",
        HeadingLevel.SECTION,
        number=21,
        seq=1,
        heading_number="1.1",
    )
    body_before_page_end = _node(Paragraph(text=_styled("First-page source")), number=22, seq=2)
    body_after_page_start = _node(
        Paragraph(text=_styled("Cross-page continuation")), number=23, page=2, seq=0
    )
    next_section = _heading(
        "Change",
        HeadingLevel.SECTION,
        number=24,
        page=2,
        seq=1,
        heading_number="1.2",
    )
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Foundations", page_number=1, node_id=chapter.id, indent_level=0
                )
            ]
        ),
        number=25,
        page=0,
    )

    revision = BookAssembler().assemble(
        [],
        _document(
            toc, chapter, section, body_before_page_end, body_after_page_start, next_section
        ),
    )

    chapter_candidate = _candidate_for(revision, chapter)
    section_candidate = _candidate_for(revision, section)
    next_section_candidate = _candidate_for(revision, next_section)
    assert chapter_candidate.decision == BookCandidateDecision.ACCEPTED
    assert chapter_candidate.toc_evidence[0].source_node_ids == [toc.id]
    assert section_candidate.decision == BookCandidateDecision.ACCEPTED
    assert section_candidate.numbering_evidence[0].details["depth"] == 2
    assert next_section_candidate.decision == BookCandidateDecision.ACCEPTED
    chapter_structure = next(
        structure
        for structure in revision.root.children
        if structure.type == BookStructureType.CHAPTER
    )
    assert [child.title for child in chapter_structure.children] == ["Matter", "Change"]
    assert len(chapter_structure.children[0].content_references) >= 2


def test_relative_typography_and_neighbor_hierarchy_can_corroborate_a_reliable_level() -> None:
    chapter = _heading("Anchored unit", HeadingLevel.CHAPTER, number=30)
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Anchored unit", page_number=1, node_id=chapter.id, indent_level=0
                )
            ]
        ),
        number=31,
        page=0,
    )
    body = _node(Paragraph(text=_styled("Ordinary text")), number=32, seq=1)
    body.style = BlockStyle(font=FontInfo(size=10, is_bold=False))
    section = _heading("Relative layout section", HeadingLevel.SECTION, number=33, seq=2)
    section.style = BlockStyle(font=FontInfo(size=16, is_bold=True))
    following = _node(Paragraph(text=_styled("Section text")), number=34, seq=3)
    following.style = BlockStyle(font=FontInfo(size=10, is_bold=False))

    revision = BookAssembler().assemble([], _document(toc, chapter, body, section, following))

    candidate = _candidate_for(revision, section)
    assert candidate.decision == BookCandidateDecision.ACCEPTED
    relative = next(
        evidence
        for evidence in candidate.layout_evidence
        if evidence.kind == "distinctive_relative_typography"
    )
    assert relative.details["comparison_scope"] == "same_page"
    assert candidate.neighboring_hierarchy == ["Anchored unit"]
    parent = revision.root.children[0]
    assert parent.type == BookStructureType.CHAPTER
    assert parent.children[0].title == "Relative layout section"


def test_toc_disagreement_and_same_level_typography_conflict_remain_unresolved() -> None:
    first = _heading(
        "Contradictory heading",
        HeadingLevel.CHAPTER,
        number=40,
        heading_number="1",
    )
    first.style = BlockStyle(font=FontInfo(size=17, is_bold=True))
    second = _heading(
        "Another numbered heading",
        HeadingLevel.CHAPTER,
        number=41,
        seq=1,
        heading_number="2",
    )
    second.style = BlockStyle(font=FontInfo(size=11, is_bold=False))
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Different source label",
                    page_number=1,
                    node_id=first.id,
                    indent_level=0,
                )
            ]
        ),
        number=42,
        page=0,
    )

    revision = BookAssembler().assemble([], _document(toc, first, second))

    for heading in (first, second):
        candidate = _candidate_for(revision, heading)
        assert candidate.decision == BookCandidateDecision.UNRESOLVED
        assert candidate.conflicts
        assert candidate.resolved_structure_key is None
    assert any("TOC label" in conflict for conflict in _candidate_for(revision, first).conflicts)
    assert any(
        evidence.kind == "same_level_typography_comparison"
        for evidence in _candidate_for(revision, first).layout_evidence
    )
    assert not any(structure.type == BookStructureType.CHAPTER for structure in _walk(revision))


def test_missing_level_repeated_margin_text_and_typed_furniture_stay_non_authoritative() -> None:
    missing_level = _node(
        Heading(text=_styled("Chapter 8 without reliable level")), number=50, seq=0
    )
    margin_a = _heading("Repeated margin line", HeadingLevel.SECTION, number=51, page=1, seq=0)
    margin_b = _heading("Repeated margin line", HeadingLevel.SECTION, number=52, page=2, seq=0)
    for heading in (margin_a, margin_b):
        heading.bbox = BoundingBox(y=12, height=10, page_height=700)
    body_a = _node(Paragraph(text=_styled("Page one body")), number=53, page=1, seq=1)
    body_b = _node(Paragraph(text=_styled("Page two body")), number=54, page=2, seq=1)
    body_a.bbox = BoundingBox(y=120, height=20, page_height=700)
    body_b.bbox = BoundingBox(y=120, height=20, page_height=700)
    header = _node(PageHeader(text=_styled("Typed running title")), number=55, page=1)
    footer = _node(PageFooter(text=_styled("Typed folio")), number=56, page=1, seq=9)

    revision = BookAssembler().assemble(
        [], _document(missing_level, margin_a, body_a, header, footer, margin_b, body_b)
    )

    missing_candidate = _candidate_for(revision, missing_level)
    assert missing_candidate.decision == BookCandidateDecision.INFERRED
    assert (
        next(
            item
            for item in missing_candidate.layout_evidence
            if item.kind == "heading_source_anchor"
        ).details["heading_level_explicit"]
        is False
    )
    for repeated in (margin_a, margin_b):
        candidate = _candidate_for(revision, repeated)
        assert candidate.decision == BookCandidateDecision.UNRESOLVED
        evidence = next(
            item for item in candidate.layout_evidence if item.kind == "repeated_page_edge_heading"
        )
        assert evidence.details["edge"] == "first_positioned_reading_order"
    dispositions = {item.source_node_id: item for item in revision.source_dispositions}
    assert dispositions[header.id].disposition == SourceDispositionType.NON_CONTENT
    assert dispositions[footer.id].disposition == SourceDispositionType.NON_CONTENT
    assert header.id not in {
        source_id
        for candidate in revision.structural_candidates
        for source_id in candidate.source_node_ids
    }
    assert footer.id not in {
        source_id
        for candidate in revision.structural_candidates
        for source_id in candidate.source_node_ids
    }


def test_page_buckets_are_inferred_presentation_only_and_readiness_stays_blocked() -> None:
    first = _node(Paragraph(text=_styled("Page one content")), number=60, page=1)
    second = _node(Paragraph(text=_styled("Page two content")), number=61, page=2)
    lesson = LearningUnit(
        id=_id(62),
        unit_type=UnitType.LESSON,
        title="One source-node lesson",
        source_node_ids=[first.id],
    )

    revision = BookAssembler().assemble([lesson], _document(first, second))

    fallback = revision.root.children[0]
    page_buckets = [
        structure
        for structure in _walk(revision)
        if structure.metadata.get("presentation_basis") == "source_page_grouping"
    ]
    assert fallback.type == BookStructureType.UNSTRUCTURED_CONTENT
    assert fallback.metadata["page_based_inferred_presentation"] is True
    assert fallback.metadata["semantic_ownership"] is False
    assert len(page_buckets) == 2
    assert all(bucket.type == BookStructureType.UNSTRUCTURED_CONTENT for bucket in page_buckets)
    assert all(bucket.metadata["readiness_eligible"] is False for bucket in page_buckets)
    page_candidates = [
        candidate
        for candidate in revision.structural_candidates
        if candidate.proposed_type == BookStructureType.UNSTRUCTURED_CONTENT
    ]
    assert len(page_candidates) == 2
    assert all(
        candidate.decision == BookCandidateDecision.INFERRED for candidate in page_candidates
    )
    assert all(
        candidate.layout_evidence[0].details["semantic_ownership"] is False
        for candidate in page_candidates
    )
    dispositions = {item.source_node_id: item for item in revision.source_dispositions}
    for source in (first, second):
        assert dispositions[source.id].disposition == SourceDispositionType.UNRESOLVED
        assert dispositions[source.id].owning_structure_keys == []
    assert len(revision.learning_unit_mappings) == 1
    assert revision.learning_unit_mappings[0].status == LearningMappingStatus.EXACT
    assert revision.learning_unit_mappings[0].structural_node_key is None
    assessment = validate_book_revision_readiness(
        revision,
        processing_run_id=_id(63),
        study_plan_version_id=_id(64),
        study_plan_unit_ids=[lesson.id],
        eligible_learning_unit_ids=[lesson.id],
        assembly_status=AssemblyStatus.ASSEMBLED,
        publication_status=PublicationStatus.DRAFT,
    )
    assert assessment.readiness.learning_readiness.value == "blocked"
    assert assessment.readiness.structural_status.value == "degraded"
    assert "SOURCE_DISPOSITION_UNRESOLVED" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_residual_partial_unit_coverage_stays_source_mapped_but_not_qualified() -> None:
    heading = _heading("TOC-backed chapter", HeadingLevel.CHAPTER, number=70)
    anchored_body = _node(Paragraph(text=_styled("Short lesson body")), number=71, seq=1)
    residual_body = _node(Paragraph(text=_styled("Unowned residual")), number=72, page=2)
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="TOC-backed chapter", page_number=1, node_id=heading.id, indent_level=0
                )
            ]
        ),
        number=73,
        page=0,
    )
    short_lesson = LearningUnit(
        id=_id(74),
        unit_type=UnitType.LESSON,
        title="Short lesson",
        source_node_ids=[anchored_body.id],
    )
    partial_lesson = LearningUnit(
        id=_id(75),
        unit_type=UnitType.LESSON,
        title="Partial lesson",
        source_node_ids=[residual_body.id, _id(76)],
    )

    revision = BookAssembler().assemble(
        [short_lesson, partial_lesson], _document(toc, heading, anchored_body, residual_body)
    )

    mappings = {mapping.learning_unit_id: mapping for mapping in revision.learning_unit_mappings}
    assert mappings[short_lesson.id].status == LearningMappingStatus.EXACT
    assert mappings[short_lesson.id].eligible_for_learning_readiness
    partial_mappings = [
        mapping
        for mapping in revision.learning_unit_mappings
        if mapping.learning_unit_id == partial_lesson.id
    ]
    assert partial_mappings
    assert all(mapping.status == LearningMappingStatus.INFERRED for mapping in partial_mappings)
    assert all(not mapping.eligible_for_learning_readiness for mapping in partial_mappings)
    assert all(mapping.method.value != "order_only" for mapping in revision.learning_unit_mappings)
    assert any(block.source_node_ids == [residual_body.id] for block in revision.content_blocks)
    report_codes = {diagnostic.code for diagnostic in revision.validation_report.diagnostics}
    assert "LEARNING_UNIT_MAPPINGS_NON_AUTHORITATIVE" in report_codes
    assert revision.validation_report.status == BookValidationStatus.DEGRADED


def test_source_inventory_preflight_rejects_duplicate_missing_foreign_and_unexplained_exclusion() -> (
    None
):
    node = _node(Paragraph(text=_styled("Inventory node")), number=80)
    duplicate = node.model_copy(deep=True)
    plan = _SourceDispositionPlan(node.id, SourceDispositionType.INCLUDED)

    with pytest.raises(ValueError, match="duplicate node IDs"):
        BookAssembler._validate_source_disposition_inventory([node, duplicate], [plan])
    with pytest.raises(ValueError, match="missing canonical nodes"):
        BookAssembler._validate_source_disposition_inventory([node], [])
    with pytest.raises(ValueError, match="foreign nodes"):
        BookAssembler._validate_source_disposition_inventory(
            [node],
            [
                plan,
                _SourceDispositionPlan(_id(81), SourceDispositionType.UNRESOLVED),
            ],
        )
    with pytest.raises(ValueError, match="duplicate node IDs"):
        BookAssembler._validate_source_disposition_inventory([node], [plan, plan])
    with pytest.raises(ValueError, match="explicit reason"):
        BookAssembler._validate_source_disposition_inventory(
            [node],
            [_SourceDispositionPlan(node.id, SourceDispositionType.INTENTIONALLY_EXCLUDED)],
        )


def test_source_occurrences_count_flat_and_nested_views_once_by_object_identity() -> None:
    child = _node(Paragraph(text=_styled("Nested source")), number=82, seq=1)
    parent = _node(Paragraph(text=_styled("Parent source")), number=83, seq=0)
    parent.children.append(child)
    document = _document(parent, child)

    occurrences = BookAssembler._source_occurrences(document)
    revision = BookAssembler().assemble([], document)
    reconciliation = next(
        diagnostic
        for diagnostic in revision.validation_report.diagnostics
        if diagnostic.code == "SOURCE_RECONCILIATION_COMPLETE"
    )

    assert document.nodes[1] is document.nodes[0].children[0]
    assert len(occurrences) == 2
    assert reconciliation.details["source_occurrence_count"] == 2
    assert reconciliation.details["source_disposition_count"] == 2
    assert len(revision.source_dispositions) == 2
    assert revision.validation_report.status == BookValidationStatus.DEGRADED
    replay = BookAssembler().assemble([], document)
    assert replay.validation_report.model_dump(
        mode="json"
    ) == revision.validation_report.model_dump(mode="json")


def test_distinct_source_occurrences_sharing_uuid_fail_before_deduplication() -> None:
    first = _node(Paragraph(text=_styled("First occurrence")), number=84)
    second = first.model_copy(deep=True)
    document = _document(first, second)

    with pytest.raises(ValueError, match="distinct canonical source occurrences share node ID"):
        BookAssembler().assemble([], document)


def test_post_candidate_reconciliation_rejects_missing_disposition_duplicate_and_orphan() -> None:
    first = _node(Paragraph(text=_styled("First source")), number=85)
    second = _node(Paragraph(text=_styled("Second source")), number=86, seq=1)
    document = _document(first, second)
    revision = BookAssembler().assemble([], document)
    occurrences = BookAssembler._source_occurrences(document)

    with pytest.raises(ValueError, match="dispositions do not reconcile"):
        _reconcile_revision(
            revision,
            occurrences,
            dispositions=revision.source_dispositions[:-1],
        )

    duplicate = revision.content_blocks[0].model_copy(
        update={"id": _id(87), "stable_key": "duplicate-content-assignment"},
        deep=True,
    )
    with pytest.raises(ValueError, match="duplicate content assignments"):
        _reconcile_revision(
            revision,
            occurrences,
            content_blocks=[*revision.content_blocks, duplicate],
        )

    root_without_reference = revision.root.model_copy(deep=True)
    orphaned_key = revision.content_blocks[0].stable_key

    def remove_reference(node: BookStructureNode) -> None:
        node.content_references = [
            reference
            for reference in node.content_references
            if reference.content_block_key != orphaned_key
        ]
        for child_node in node.children:
            remove_reference(child_node)

    remove_reference(root_without_reference)
    with pytest.raises(ValueError, match="orphaned content assignment"):
        _reconcile_revision(revision, occurrences, root=root_without_reference)


def test_reconciliation_accepts_explicit_aliases_and_evidenced_shared_references() -> None:
    target = _node(Paragraph(text=_styled("Canonical target")), number=88)
    alias = _node(Paragraph(text=_styled("Aliased occurrence")), number=89, seq=1)
    alias_document = _document(target, alias)
    alias_revision = BookAssembler().assemble([], alias_document)
    alias_block = next(
        block for block in alias_revision.content_blocks if alias.id in block.source_node_ids
    )
    alias_root = alias_revision.root.model_copy(deep=True)

    def remove_alias_reference(node: BookStructureNode) -> None:
        node.content_references = [
            reference
            for reference in node.content_references
            if reference.content_block_key != alias_block.stable_key
        ]
        for child_node in node.children:
            remove_alias_reference(child_node)

    remove_alias_reference(alias_root)
    alias_disposition = BookSourceDisposition(
        source_node_id=alias.id,
        disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
        alias_target_source_node_id=target.id,
    )
    alias_dispositions = [
        item for item in alias_revision.source_dispositions if item.source_node_id == target.id
    ] + [alias_disposition]
    alias_report = _reconcile_revision(
        alias_revision,
        BookAssembler._source_occurrences(alias_document),
        dispositions=alias_dispositions,
        root=alias_root,
        content_blocks=[
            block
            for block in alias_revision.content_blocks
            if block.stable_key != alias_block.stable_key
        ],
    )
    assert alias_report.status == BookValidationStatus.DEGRADED

    shared_source = _node(Paragraph(text=_styled("Shared content")), number=90)
    shared_document = _document(shared_source)
    shared_revision = BookAssembler().assemble([], shared_document)
    shared_block = shared_revision.content_blocks[0]
    shared_root = shared_revision.root.model_copy(deep=True)

    def add_share_evidence(node: BookStructureNode) -> None:
        node.content_references = [
            reference.model_copy(
                update={"shared_content_evidence": "Owner-authorized shared reference."}
            )
            if reference.content_block_key == shared_block.stable_key
            else reference
            for reference in node.content_references
        ]
        for child_node in node.children:
            add_share_evidence(child_node)

    add_share_evidence(shared_root)
    shared_root.children.append(
        BookStructureNode(
            stable_key="book/shared-content-reference",
            type=BookStructureType.CHAPTER,
            order=len(shared_root.children),
            content_references=[
                BookContentReference(
                    content_block_key=shared_block.stable_key,
                    order=0,
                    shared_content_evidence="Owner-authorized shared reference.",
                )
            ],
        )
    )
    shared_report = _reconcile_revision(
        shared_revision,
        BookAssembler._source_occurrences(shared_document),
        root=shared_root,
    )
    assert shared_report.status == BookValidationStatus.DEGRADED

    unsupported_root = shared_revision.root.model_copy(deep=True)
    unsupported_root.children.append(
        BookStructureNode(
            stable_key="book/unapproved-shared-reference",
            type=BookStructureType.CHAPTER,
            order=len(unsupported_root.children),
            content_references=[
                BookContentReference(
                    content_block_key=shared_block.stable_key,
                    order=0,
                )
            ],
        )
    )
    with pytest.raises(ValueError, match="overlapping content assignment lacks evidence"):
        _reconcile_revision(
            shared_revision,
            BookAssembler._source_occurrences(shared_document),
            root=unsupported_root,
        )
