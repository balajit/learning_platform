"""Read-only BookRevision navigation and cross-reference projection tests."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from learning_platform.models.book import (
    BookCandidateDecision,
    BookRevision,
    BookSourceProvenance,
    BookStructuralCandidate,
    BookStructureType,
)
from learning_platform.models.document import (
    CanonicalDocument,
    DocumentNode,
    Heading,
    HeadingLevel,
    Link,
    Paragraph,
    Reference,
    SourceLocation,
    StyledText,
    TableOfContents,
    TableOfContentsEntry,
    TextRun,
    UnknownDocumentContent,
)
from learning_platform.models.source_snapshot import canonical_source_snapshot_digest_for_document
from learning_platform.services.book_navigation_projection import (
    BookNavigationLinkKind,
    BookNavigationLinkOrigin,
    BookNavigationLinkStatus,
    BookNavigationProjection,
    BookNavigationTargetKind,
    project_book_navigation,
)
from learning_platform.stages.book_assembler.assembler import BookAssembler


def _styled(value: str) -> StyledText:
    return StyledText(runs=[TextRun(text=value)])


def _node(content: object, *, node_id: UUID, page: int, seq: int) -> DocumentNode:
    return DocumentNode(
        id=node_id,
        page=page,
        seq=seq,
        source=SourceLocation(file="synthetic.pdf", page=page, offset=seq * 10, length=5),
        content=content,  # type: ignore[arg-type]
    )


def _chapter_document(
    *, title: str, number: str, document_id: UUID, heading_id: UUID
) -> CanonicalDocument:
    heading_text = f"{number} {title}"
    heading = _node(
        Heading(level=HeadingLevel.CHAPTER, number=number, text=_styled(heading_text)),
        node_id=heading_id,
        page=1,
        seq=0,
    )
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label=heading_text,
                    page_number=1,
                    node_id=heading_id,
                    indent_level=0,
                )
            ]
        ),
        node_id=UUID(int=heading_id.int ^ 0x100),
        page=1,
        seq=1,
    )
    return CanonicalDocument(
        id=document_id,
        source="synthetic-navigation.pdf",
        title="Navigation fixture",
        nodes=[toc, heading],
    )


def _assemble_exact_revision(document: CanonicalDocument) -> BookRevision:
    run_id = uuid4()
    provenance = BookSourceProvenance(
        source_document_id=document.id,
        processing_run_id=run_id,
        source_snapshot_id=uuid4(),
        source_snapshot_digest=canonical_source_snapshot_digest_for_document(
            document, source_type=None
        ),
        source_type=None,
        source_archive_id=None,
    )
    return BookAssembler().assemble(
        [],
        document,
        processing_run_id=run_id,
        source_snapshot_id=provenance.source_snapshot_id,
        source_provenance=provenance,
    )


def test_unknown_content_projects_as_an_explicit_navigation_target() -> None:
    document_id = uuid4()
    source_id = uuid4()
    document = CanonicalDocument(
        id=document_id,
        source="synthetic-navigation.pdf",
        title="Unknown content fixture",
        nodes=[
            _node(
                UnknownDocumentContent(
                    original_type="future_widget",
                    original_payload={"text": "preserved but unsupported"},
                ),
                node_id=source_id,
                page=1,
                seq=0,
            )
        ],
    )

    revision = _assemble_exact_revision(document)
    unknown_block = next(
        block for block in revision.content_blocks if block.payload.type == "unknown"
    )
    projection = project_book_navigation(revision)
    target = next(
        item for item in projection.targets if item.stable_key == unknown_block.stable_key
    )

    assert target.semantic_type == "unknown"
    assert target.source_node_ids == (source_id,)


def test_projection_is_deterministic_and_uses_only_resolved_revision_hierarchy() -> None:
    document_id = uuid4()
    heading_id = uuid4()
    revision = BookAssembler().assemble(
        [],
        _chapter_document(
            title="Introduction", number="1", document_id=document_id, heading_id=heading_id
        ),
    )
    unresolved_candidate = BookStructuralCandidate(
        candidate_key="candidate/unresolved",
        proposed_type=revision.root.type,
        source_node_ids=[revision.manifest.canonical_source_node_ids[0]],
        decision=BookCandidateDecision.UNRESOLVED,
        findings=[],
    )
    revision = revision.model_copy(
        update={"structural_candidates": [*revision.structural_candidates, unresolved_candidate]}
    )

    projection = project_book_navigation(revision)
    repeated = project_book_navigation(revision)

    assert projection == repeated
    assert projection.book_revision_id == revision.id
    assert projection.source_document_id == document_id
    assert all(target.book_revision_id == revision.id for target in projection.targets)
    assert all(
        target.stable_key != unresolved_candidate.candidate_key for target in projection.targets
    )
    assert any(issue.entity_key == "candidate/unresolved" for issue in projection.issues)
    target_keys = {target.stable_key for target in projection.targets}
    structure_keys = {
        target.stable_key
        for target in projection.targets
        if target.kind == BookNavigationTargetKind.STRUCTURE
    }
    assert {placement.target_key for placement in projection.placements} == target_keys
    assert all(
        placement.parent_key is None or placement.parent_key in structure_keys
        for placement in projection.placements
    )


def test_projection_contract_rejects_cross_revision_targets() -> None:
    revision = BookAssembler().assemble(
        [],
        _chapter_document(
            title="Introduction", number="1", document_id=uuid4(), heading_id=uuid4()
        ),
    )
    projection_data = project_book_navigation(revision).model_dump(mode="python")
    projection_data["targets"][0]["book_revision_id"] = uuid4()

    with pytest.raises(ValidationError, match="navigation targets must belong"):
        BookNavigationProjection.model_validate(projection_data)


def test_source_number_requires_accepted_evidence_and_anchor_survives_title_change() -> None:
    document_id = uuid4()
    heading_id = uuid4()
    first_revision = BookAssembler().assemble(
        [],
        _chapter_document(
            title="Introduction", number="1", document_id=document_id, heading_id=heading_id
        ),
    )
    second_revision = BookAssembler().assemble(
        [],
        _chapter_document(
            title="Getting Started", number="2", document_id=document_id, heading_id=heading_id
        ),
    )
    first_projection = project_book_navigation(first_revision)
    second_projection = project_book_navigation(second_revision)
    inferred_data = first_revision.model_dump(mode="python")
    inferred_data["structural_candidates"] = [
        candidate.model_copy(update={"decision": BookCandidateDecision.INFERRED})
        if candidate.resolved_structure_key is not None
        else candidate
        for candidate in first_revision.structural_candidates
    ]
    inferred_revision = BookRevision.model_validate(inferred_data)
    inferred_projection = project_book_navigation(inferred_revision)
    first_chapter = next(
        target for target in first_projection.targets if target.semantic_type == "chapter"
    )
    second_chapter = next(
        target for target in second_projection.targets if target.semantic_type == "chapter"
    )
    inferred_chapter = next(
        target for target in inferred_projection.targets if target.semantic_type == "chapter"
    )

    assert first_chapter.stable_key == second_chapter.stable_key
    assert first_chapter.title != second_chapter.title
    assert first_chapter.number is not None and first_chapter.number.value == "1"
    assert second_chapter.number is not None and second_chapter.number.value == "2"
    assert inferred_chapter.number is None
    assert first_chapter.number.origin == "source_evidence"
    assert second_chapter.number.origin == "source_evidence"
    assert first_chapter.book_revision_id != second_chapter.book_revision_id


def test_projection_does_not_synthesize_a_number_from_hierarchy_order() -> None:
    revision = BookAssembler().assemble(
        [],
        _chapter_document(
            title="Unnumbered Introduction",
            number="",
            document_id=uuid4(),
            heading_id=uuid4(),
        ),
    )
    chapter = next(
        target
        for target in project_book_navigation(revision).targets
        if target.semantic_type == BookStructureType.CHAPTER.value
    )

    assert chapter.number is None


def test_misattributed_heading_number_evidence_is_rejected_and_defensively_ignored() -> None:
    document = _chapter_document(
        title="Introduction", number="1", document_id=uuid4(), heading_id=uuid4()
    )
    revision = _assemble_exact_revision(document)
    candidate = next(
        item for item in revision.structural_candidates if item.resolved_structure_key is not None
    )
    heading_id = candidate.source_node_ids[0]
    toc_id = next(node.id for node in document.nodes if isinstance(node.content, TableOfContents))
    evidence = candidate.numbering_evidence[0]

    evidence_from_other_heading = evidence.model_copy(update={"source_node_ids": [toc_id]})
    bad_source_candidate = candidate.model_copy(
        update={"numbering_evidence": [evidence_from_other_heading]}
    )
    bad_source_data = revision.model_dump(mode="python")
    bad_source_data["structural_candidates"] = [bad_source_candidate]
    with pytest.raises(ValidationError, match="candidate evidence anchors"):
        BookRevision.model_validate(bad_source_data)

    mismatched_anchor = evidence.model_copy(
        update={"details": {**evidence.details, "anchor_node_id": str(toc_id)}}
    )
    bad_anchor_candidate = candidate.model_copy(update={"numbering_evidence": [mismatched_anchor]})
    bad_anchor_data = revision.model_dump(mode="python")
    bad_anchor_data["structural_candidates"] = [bad_anchor_candidate]
    with pytest.raises(ValidationError, match="exact candidate heading"):
        BookRevision.model_validate(bad_anchor_data)

    target_key = candidate.resolved_structure_key
    changed_children = [
        child.model_copy(update={"source_node_ids": [toc_id]})
        if child.stable_key == target_key
        else child
        for child in revision.root.children
    ]
    bad_structure_data = revision.model_dump(mode="python")
    bad_structure_data["root"] = revision.root.model_copy(update={"children": changed_children})
    with pytest.raises(ValidationError, match="accepted candidate source anchors"):
        BookRevision.model_validate(bad_structure_data)

    ignored_candidate = candidate.model_copy(update={"numbering_evidence": [mismatched_anchor]})
    ignored_revision = revision.model_copy(update={"structural_candidates": [ignored_candidate]})
    projection = project_book_navigation(ignored_revision)
    chapter = next(
        target
        for target in projection.targets
        if target.semantic_type == BookStructureType.CHAPTER.value
    )
    assert chapter.number is None
    assert any(issue.code == "NUMBERING_EVIDENCE_ANCHOR_MISMATCH" for issue in projection.issues)
    assert heading_id in candidate.source_node_ids


def test_conflicting_valid_accepted_source_numbers_remain_ambiguous() -> None:
    document_id, first_heading_id, second_heading_id = uuid4(), uuid4(), uuid4()
    first_heading = _node(
        Heading(level=HeadingLevel.CHAPTER, number="1", text=_styled("1 Chapter A")),
        node_id=first_heading_id,
        page=1,
        seq=1,
    )
    second_heading = _node(
        Heading(level=HeadingLevel.CHAPTER, number="2", text=_styled("2 Chapter B")),
        node_id=second_heading_id,
        page=2,
        seq=2,
    )
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="1 Chapter A", page_number=1, node_id=first_heading_id, indent_level=0
                ),
                TableOfContentsEntry(
                    label="2 Chapter B", page_number=2, node_id=second_heading_id, indent_level=0
                ),
            ]
        ),
        node_id=uuid4(),
        page=1,
        seq=0,
    )
    revision = _assemble_exact_revision(
        CanonicalDocument(
            id=document_id,
            source="synthetic-navigation.pdf",
            title="Conflicting number fixture",
            nodes=[toc, first_heading, second_heading],
        )
    )
    first_candidate = next(
        candidate
        for candidate in revision.structural_candidates
        if candidate.heading_text == "1 Chapter A"
    )
    second_candidate = next(
        candidate
        for candidate in revision.structural_candidates
        if candidate.heading_text == "2 Chapter B"
    )
    assert first_candidate.resolved_structure_key is not None
    first_key = first_candidate.resolved_structure_key
    candidates = [
        first_candidate,
        second_candidate.model_copy(update={"resolved_structure_key": first_key}),
    ]
    merged_sources = [first_heading_id, second_heading_id]
    merged_children = [
        child.model_copy(update={"source_node_ids": merged_sources})
        if child.stable_key == first_key
        else child
        for child in revision.root.children
    ]
    conflict_revision = revision.model_copy(
        update={
            "root": revision.root.model_copy(update={"children": merged_children}),
            "structural_candidates": candidates,
        }
    )

    projection = project_book_navigation(conflict_revision)
    first_target = next(target for target in projection.targets if target.stable_key == first_key)
    assert first_target.number is None
    assert any(
        issue.code == "AMBIGUOUS_NUMBERING_EVIDENCE" and issue.entity_key == first_key
        for issue in projection.issues
    )


def test_internal_and_cross_references_resolve_only_to_exact_local_anchors() -> None:
    document_id = uuid4()
    heading_id = uuid4()
    body_id = uuid4()
    chapter = _node(
        Heading(level=HeadingLevel.CHAPTER, number="1", text=_styled("1 Introduction")),
        node_id=heading_id,
        page=1,
        seq=0,
    )
    body = _node(Paragraph(text=_styled("Body")), node_id=body_id, page=2, seq=1)
    cross_reference = _node(
        Reference(ref_type="cross", label="Introduction", target_id=heading_id),
        node_id=uuid4(),
        page=2,
        seq=2,
    )
    internal_link = _node(
        Link(link_type="internal", text=_styled("Read body"), target_id=body_id),
        node_id=uuid4(),
        page=2,
        seq=3,
    )
    foreign_target_id = uuid4()
    foreign_reference = _node(
        Reference(ref_type="cross", label="Foreign title", target_id=foreign_target_id),
        node_id=uuid4(),
        page=2,
        seq=4,
    )
    missing_reference = _node(
        Reference(ref_type="cross", label="Missing"),
        node_id=uuid4(),
        page=2,
        seq=5,
    )
    unsupported_page_link = _node(
        Link(link_type="page", text=_styled("Page 1"), page_number=1),
        node_id=uuid4(),
        page=2,
        seq=6,
    )
    unsupported_reference = _node(
        Reference(ref_type="custom", label="Custom target", target_id=body_id),
        node_id=uuid4(),
        page=2,
        seq=7,
    )
    document = CanonicalDocument(
        id=document_id,
        source="synthetic-links.pdf",
        title="Links",
        nodes=[
            chapter,
            body,
            cross_reference,
            internal_link,
            foreign_reference,
            missing_reference,
            unsupported_page_link,
            unsupported_reference,
        ],
    )
    revision = BookAssembler().assemble([], document)
    projection = project_book_navigation(revision)
    foreign_document = CanonicalDocument(
        id=uuid4(),
        source="synthetic-foreign-revision.pdf",
        title="Foreign revision",
        nodes=[
            _node(
                Paragraph(text=_styled("Foreign title")),
                node_id=foreign_target_id,
                page=1,
                seq=0,
            )
        ],
    )
    foreign_projection = project_book_navigation(BookAssembler().assemble([], foreign_document))
    assert any(
        foreign_target_id in target.source_node_ids for target in foreign_projection.targets
    )
    chapter_target = next(
        target
        for target in projection.targets
        if target.kind == BookNavigationTargetKind.STRUCTURE
        and heading_id in target.source_node_ids
    )
    body_target = next(
        target
        for target in projection.targets
        if target.kind == BookNavigationTargetKind.CONTENT and body_id in target.source_node_ids
    )
    source_links = [
        link for link in projection.links if link.origin == BookNavigationLinkOrigin.SOURCE
    ]
    resolved_cross = next(
        link
        for link in source_links
        if link.kind == BookNavigationLinkKind.CROSS_REFERENCE
        and link.source_target_node_id == heading_id
    )
    resolved_internal = next(
        link for link in source_links if link.kind == BookNavigationLinkKind.INTERNAL_LINK
    )
    unresolved_foreign = next(
        link for link in source_links if link.source_target_node_id == foreign_target_id
    )
    unresolved_missing = next(
        link
        for link in source_links
        if link.kind == BookNavigationLinkKind.CROSS_REFERENCE
        and link.source_target_node_id is None
    )
    unresolved_page = next(
        link for link in source_links if link.kind == BookNavigationLinkKind.UNSUPPORTED_LINK
    )
    unresolved_unsupported_reference = next(
        link for link in source_links if link.kind == BookNavigationLinkKind.UNSUPPORTED_REFERENCE
    )

    assert resolved_cross.target_key == chapter_target.stable_key
    assert resolved_internal.target_key == body_target.stable_key
    assert resolved_cross.book_revision_id == revision.id
    assert resolved_cross.status == BookNavigationLinkStatus.RESOLVED
    assert unresolved_foreign.status == BookNavigationLinkStatus.UNRESOLVED
    assert unresolved_foreign.diagnostic_code == "SOURCE_TARGET_MISSING"
    assert unresolved_missing.diagnostic_code == "SOURCE_TARGET_ID_MISSING"
    assert unresolved_page.diagnostic_code == "UNSUPPORTED_LINK_TARGET"
    assert unresolved_unsupported_reference.diagnostic_code == "UNSUPPORTED_REFERENCE_TYPE"
    assert all(link.book_revision_id == revision.id for link in projection.links)
    assert all(
        link.origin == BookNavigationLinkOrigin.GENERATED
        for link in projection.links
        if link.kind == BookNavigationLinkKind.PARENT
    )


def test_part_and_direct_chapter_projection_preserves_resolved_hierarchy() -> None:
    part_id, part_chapter_id, direct_chapter_id, unresolved_heading_id = (
        uuid4() for _ in range(4)
    )
    toc = _node(
        TableOfContents(
            entries=[
                TableOfContentsEntry(
                    label="Part I: Foundations", page_number=1, node_id=part_id, indent_level=0
                ),
                TableOfContentsEntry(
                    label="Chapter 1: Part Content",
                    page_number=1,
                    node_id=part_chapter_id,
                    indent_level=1,
                ),
                TableOfContentsEntry(
                    label="Chapter 2: Standalone",
                    page_number=1,
                    node_id=direct_chapter_id,
                    indent_level=0,
                ),
                TableOfContentsEntry(
                    label="Chapter 3: Unparented Indented",
                    page_number=1,
                    node_id=unresolved_heading_id,
                    indent_level=1,
                ),
            ]
        ),
        node_id=uuid4(),
        page=0,
        seq=0,
    )
    nodes = [
        _node(
            Heading(text=_styled("Part I: Foundations")),
            node_id=part_id,
            page=1,
            seq=1,
        ),
        _node(
            Heading(
                level=HeadingLevel.CHAPTER,
                number="1",
                text=_styled("Chapter 1: Part Content"),
            ),
            node_id=part_chapter_id,
            page=1,
            seq=2,
        ),
        _node(
            Heading(
                level=HeadingLevel.CHAPTER,
                number="2",
                text=_styled("Chapter 2: Standalone"),
            ),
            node_id=direct_chapter_id,
            page=2,
            seq=3,
        ),
        _node(
            Heading(
                level=HeadingLevel.CHAPTER,
                number="3",
                text=_styled("Chapter 3: Unparented Indented"),
            ),
            node_id=unresolved_heading_id,
            page=2,
            seq=4,
        ),
    ]
    revision = BookAssembler().assemble(
        [],
        CanonicalDocument(
            id=uuid4(),
            source="synthetic-part-navigation.pdf",
            title="Part navigation",
            nodes=[toc, *nodes],
        ),
    )
    projection = project_book_navigation(revision)
    target_by_source = {
        source_id: target
        for target in projection.targets
        if target.kind == BookNavigationTargetKind.STRUCTURE
        for source_id in target.source_node_ids
    }
    placement_by_target = {item.target_key: item for item in projection.placements}
    part_target = target_by_source[part_id]
    part_chapter_target = target_by_source[part_chapter_id]
    direct_chapter_target = target_by_source[direct_chapter_id]

    assert part_target.semantic_type == BookStructureType.PART.value
    assert part_target.number is None
    assert part_target.page_numbers == (1,)
    assert part_chapter_target.semantic_type == BookStructureType.CHAPTER.value
    assert part_chapter_target.page_numbers == (1,)
    assert placement_by_target[part_chapter_target.stable_key].parent_key == part_target.stable_key
    assert direct_chapter_target.semantic_type == BookStructureType.CHAPTER.value
    assert direct_chapter_target.page_numbers == (2,)
    assert (
        placement_by_target[direct_chapter_target.stable_key].parent_key
        == revision.root.stable_key
    )
    assert unresolved_heading_id not in target_by_source
    assert any(issue.code == "STRUCTURAL_CANDIDATE_UNRESOLVED" for issue in projection.issues)


def test_ambiguous_source_anchor_remains_unresolved() -> None:
    document_id = uuid4()
    heading_id = uuid4()
    reference_id = uuid4()
    heading = _node(
        Heading(level=HeadingLevel.CHAPTER, number="1", text=_styled("1 Shared")),
        node_id=heading_id,
        page=1,
        seq=0,
    )
    reference = _node(
        Reference(ref_type="cross", label="Shared", target_id=heading_id),
        node_id=reference_id,
        page=1,
        seq=1,
    )
    revision = BookAssembler().assemble(
        [],
        CanonicalDocument(
            id=document_id,
            source="synthetic-ambiguous.pdf",
            title="Ambiguous anchor",
            nodes=[heading, reference],
        ),
    )
    source_reference_block = next(
        block for block in revision.content_blocks if reference_id in block.source_node_ids
    )
    ambiguous_revision = revision.model_copy(
        update={
            "content_blocks": [
                block.model_copy(
                    update={
                        "source_node_ids": [*block.source_node_ids, heading_id],
                    }
                )
                if block.id == source_reference_block.id
                else block
                for block in revision.content_blocks
            ],
        }
    )

    projection = project_book_navigation(ambiguous_revision)
    ambiguous_link = next(
        link for link in projection.links if link.kind == BookNavigationLinkKind.CROSS_REFERENCE
    )

    assert ambiguous_link.status == BookNavigationLinkStatus.UNRESOLVED
    assert ambiguous_link.diagnostic_code == "SOURCE_TARGET_AMBIGUOUS"
    assert any(issue.code == "SOURCE_TARGET_AMBIGUOUS" for issue in projection.issues)
