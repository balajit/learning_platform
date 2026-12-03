"""Focused contract tests for the revisioned semantic Book domain."""

from __future__ import annotations

from uuid import UUID

import pytest
from pydantic import ValidationError

from learning_platform.models import Book as ExportedBook
from learning_platform.models.book import (
    AssemblyStatus,
    AssetReferenceStatus,
    Book,
    BookAssetReference,
    BookCandidateDecision,
    BookConceptEndpoint,
    BookContentBlock,
    BookContentReference,
    BookContentRelationship,
    BookContentRelationshipStatus,
    BookContentRelationshipType,
    BookFigureContent,
    BookLearningUnitMapping,
    BookReadinessAssessment,
    BookRevision,
    BookRevisionManifest,
    BookRevisionReadiness,
    BookSemanticRelationship,
    BookSemanticRelationshipEvidence,
    BookSemanticRelationshipStatus,
    BookSemanticRelationshipType,
    BookSemanticTarget,
    BookSemanticTargetKind,
    BookSourceAliasInput,
    BookSourceDisposition,
    BookStructuralCandidate,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    BookValidationStatus,
    CandidateEvidence,
    ConceptPrerequisiteEvidenceClaim,
    CoversConceptEvidenceClaim,
    LearningMappingEvidence,
    LearningMappingMethod,
    LearningMappingStatus,
    LearningReadinessStatus,
    LearningUnitPrerequisiteEvidenceClaim,
    SourceDispositionType,
    SourceFidelityStatus,
    StructuralStatus,
    SupportsObjectiveEvidenceClaim,
    UnknownBookContent,
    semantic_relationship_binding_digest,
    semantic_relationship_digest,
)
from learning_platform.models.document import (
    Equation,
    Exercise,
    ListBlock,
    Paragraph,
    Question,
    Reference,
    TableBlock,
)


def _uuid(value: int) -> UUID:
    return UUID(int=value)


def _revision_data(source_ids: list[UUID] | None = None) -> dict[str, object]:
    inventory = source_ids or [_uuid(1)]
    report_id = _uuid(30)
    root = BookStructureNode(
        id=_uuid(31),
        stable_key="book/root",
        type=BookStructureType.BOOK,
        title="Book",
        order=0,
    )
    manifest = BookRevisionManifest(
        source_document_id=_uuid(40),
        source_digest="a" * 64,
        source_archive_id="archive-1",
        canonical_source_node_ids=inventory,
        domain_schema_version="1",
        structural_analyzer_version="1",
        assembler_version="1",
        mapping_version="1",
        normalization_version="1",
        content_transformation_version="1",
        configuration_digest="b" * 64,
        revision_fingerprint="c" * 64,
        learning_unit_mapping_digest="d" * 64,
        eligible_learning_unit_ids=[],
        validation_report_id=report_id,
    )
    dispositions = [
        BookSourceDisposition(
            id=_uuid(100 + index),
            source_node_id=source_id,
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=[root.stable_key],
        )
        for index, source_id in enumerate(inventory)
    ]
    return {
        "id": _uuid(50),
        "book_id": _uuid(51),
        "revision_number": 1,
        "revision_fingerprint": "c" * 64,
        "manifest": manifest,
        "validation_report": BookValidationReport(id=report_id),
        "root": root,
        "source_dispositions": dispositions,
    }


def _make_revision(**updates: object) -> BookRevision:
    data = _revision_data()
    data.update(updates)
    return BookRevision.model_validate(data)


def _manifest_with_eligible_units(unit_ids: list[UUID]) -> BookRevisionManifest:
    manifest = _revision_data()["manifest"]
    assert isinstance(manifest, BookRevisionManifest)
    return BookRevisionManifest.model_validate(
        {**manifest.model_dump(), "eligible_learning_unit_ids": unit_ids}
    )


def _revision_with_semantic_relationships(
    relationships: list[BookSemanticRelationship],
    eligible_unit_ids: list[UUID],
    *,
    revision_run_id: UUID | None = None,
) -> BookRevision:
    data = _revision_data()
    base_manifest = data["manifest"]
    assert isinstance(base_manifest, BookRevisionManifest)
    manifest = BookRevisionManifest.model_validate(
        {
            **base_manifest.model_dump(mode="python"),
            "eligible_learning_unit_ids": eligible_unit_ids,
            "source_provenance_version": 1,
            "processing_run_id": revision_run_id or relationships[0].processing_run_id,
            "source_snapshot_id": _uuid(41),
            "source_snapshot_digest": "e" * 64,
            "semantic_relationship_version": 2,
            "semantic_relationship_digest": semantic_relationship_digest(
                relationships, schema_version=2
            ),
            "semantic_relationship_binding_digest": semantic_relationship_binding_digest(
                relationships
            ),
        }
    )
    data.update(manifest=manifest, semantic_relationships=relationships)
    return BookRevision.model_validate(data)


def _semantic_evidence(source_id: UUID = _uuid(1)) -> BookSemanticRelationshipEvidence:
    return BookSemanticRelationshipEvidence(
        kind="canonical_source_anchor",
        source_node_ids=[source_id],
        reference=str(source_id),
    )


def test_semantic_relationship_types_require_typed_evidence_and_authority_status() -> None:
    run_id = _uuid(70)
    unit_id = _uuid(60)
    accepted = BookSemanticRelationship(
        type=BookSemanticRelationshipType.SUPPORTS_OBJECTIVE,
        status=BookSemanticRelationshipStatus.ACCEPTED,
        confidence=0.9,
        processing_run_id=run_id,
        book_target=BookSemanticTarget(
            kind=BookSemanticTargetKind.STRUCTURE,
            stable_key="book/root",
        ),
        learning_unit_id=unit_id,
        objective_text="Explain the source concept",
        evidence=[
            _semantic_evidence().model_copy(
                update={
                    "claim": SupportsObjectiveEvidenceClaim(
                        relationship_type=BookSemanticRelationshipType.SUPPORTS_OBJECTIVE,
                        learning_unit_id=unit_id,
                        objective_text="Explain the source concept",
                        book_target=BookSemanticTarget(
                            kind=BookSemanticTargetKind.STRUCTURE,
                            stable_key="book/root",
                        ),
                    )
                }
            )
        ],
    )
    inferred = accepted.model_copy(update={"status": BookSemanticRelationshipStatus.INFERRED})

    assert accepted.eligible_for_downstream
    assert not inferred.eligible_for_downstream
    assert semantic_relationship_digest([accepted]) == semantic_relationship_digest(
        [accepted.model_copy(update={"id": _uuid(71)})]
    )
    assert semantic_relationship_digest([accepted]) != semantic_relationship_digest([inferred])
    changed_evidence = accepted.model_copy(
        update={
            "evidence": [
                _semantic_evidence().model_copy(update={"reference": "different-source-proof"})
            ]
        }
    )
    assert semantic_relationship_digest([accepted]) != semantic_relationship_digest(
        [changed_evidence]
    )
    other_run = accepted.model_copy(update={"processing_run_id": _uuid(72)})
    assert semantic_relationship_digest([accepted]) == semantic_relationship_digest([other_run])
    assert semantic_relationship_binding_digest(
        [accepted]
    ) != semantic_relationship_binding_digest([other_run])

    with pytest.raises(ValidationError, match="finite type"):
        BookSemanticRelationship(
            type=BookSemanticRelationshipType.SUPPORTS_OBJECTIVE,
            status=BookSemanticRelationshipStatus.ACCEPTED,
            processing_run_id=run_id,
            book_target=BookSemanticTarget(
                kind=BookSemanticTargetKind.CONTENT,
                stable_key="content/one",
            ),
            learning_unit_id=unit_id,
            objective_text="Objective",
            prerequisite_learning_unit_id=_uuid(61),
            evidence=[_semantic_evidence()],
        )

    with pytest.raises(ValidationError, match="processing_run_id"):
        BookSemanticRelationship(
            type=BookSemanticRelationshipType.SUPPORTS_OBJECTIVE,
            status=BookSemanticRelationshipStatus.UNRESOLVED,
            book_target=accepted.book_target,
            learning_unit_id=unit_id,
            objective_text="Explain the source concept",
        )

    mismatched_claim = accepted.model_copy(
        update={
            "evidence": [
                _semantic_evidence().model_copy(
                    update={
                        "claim": SupportsObjectiveEvidenceClaim(
                            relationship_type=BookSemanticRelationshipType.SUPPORTS_OBJECTIVE,
                            learning_unit_id=_uuid(62),
                            objective_text=accepted.objective_text,
                            book_target=accepted.book_target,
                        )
                    }
                )
            ]
        }
    )
    with pytest.raises(ValidationError, match="does not match relationship endpoints"):
        BookSemanticRelationship.model_validate(mismatched_claim.model_dump(mode="python"))


def test_concept_relationship_requires_exact_run_storage_binding() -> None:
    run_id = _uuid(80)
    endpoint = BookConceptEndpoint(
        semantic_id=_uuid(81),
        version_digest="a" * 64,
        storage_id=_uuid(82),
        processing_run_id=run_id,
    )
    relationship = BookSemanticRelationship(
        type=BookSemanticRelationshipType.COVERS_CONCEPT,
        status=BookSemanticRelationshipStatus.ACCEPTED,
        processing_run_id=run_id,
        book_target=BookSemanticTarget(
            kind=BookSemanticTargetKind.CONTENT,
            stable_key="content/one",
        ),
        concept=endpoint,
        evidence=[
            _semantic_evidence().model_copy(
                update={
                    "claim": CoversConceptEvidenceClaim(
                        relationship_type=BookSemanticRelationshipType.COVERS_CONCEPT,
                        concept_semantic_id=endpoint.semantic_id,
                        book_target=BookSemanticTarget(
                            kind=BookSemanticTargetKind.CONTENT,
                            stable_key="content/one",
                        ),
                    )
                }
            )
        ],
    )
    assert relationship.eligible_for_downstream
    mismatched_claim = relationship.model_copy(
        update={
            "evidence": [
                _semantic_evidence().model_copy(
                    update={
                        "claim": CoversConceptEvidenceClaim(
                            relationship_type=BookSemanticRelationshipType.COVERS_CONCEPT,
                            concept_semantic_id=_uuid(84),
                            book_target=relationship.book_target,
                        )
                    }
                )
            ]
        }
    )
    with pytest.raises(ValidationError, match="does not match endpoints"):
        BookSemanticRelationship.model_validate(mismatched_claim.model_dump(mode="python"))
    with pytest.raises(ValidationError, match="exact ProcessingRun"):
        BookSemanticRelationship(
            type=BookSemanticRelationshipType.COVERS_CONCEPT,
            status=BookSemanticRelationshipStatus.ACCEPTED,
            processing_run_id=_uuid(83),
            book_target=relationship.book_target,
            concept=endpoint,
            evidence=[_semantic_evidence()],
        )


def test_concept_prerequisite_evidence_rejects_swapped_concept_endpoints() -> None:
    run_id = _uuid(86)
    prerequisite_id, dependent_id = _uuid(87), _uuid(88)
    prerequisite = BookConceptEndpoint(
        semantic_id=prerequisite_id,
        version_digest="a" * 64,
        storage_id=_uuid(89),
        processing_run_id=run_id,
    )
    dependent = BookConceptEndpoint(
        semantic_id=dependent_id,
        version_digest="b" * 64,
        storage_id=_uuid(90),
        processing_run_id=run_id,
    )
    relationship = BookSemanticRelationship(
        type=BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF,
        status=BookSemanticRelationshipStatus.ACCEPTED,
        processing_run_id=run_id,
        prerequisite_concept=prerequisite,
        dependent_concept=dependent,
        evidence=[
            _semantic_evidence().model_copy(
                update={
                    "claim": ConceptPrerequisiteEvidenceClaim(
                        relationship_type=(BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF),
                        prerequisite_concept_semantic_id=prerequisite_id,
                        dependent_concept_semantic_id=dependent_id,
                        relationship_source_id=prerequisite_id,
                        relationship_target_id=dependent_id,
                    )
                }
            )
        ],
    )
    assert relationship.eligible_for_downstream

    swapped_claim = ConceptPrerequisiteEvidenceClaim(
        relationship_type=BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF,
        prerequisite_concept_semantic_id=dependent_id,
        dependent_concept_semantic_id=prerequisite_id,
        relationship_source_id=dependent_id,
        relationship_target_id=prerequisite_id,
    )
    mismatched = relationship.model_copy(
        update={"evidence": [_semantic_evidence().model_copy(update={"claim": swapped_claim})]}
    )
    with pytest.raises(ValidationError, match="does not match endpoints"):
        BookSemanticRelationship.model_validate(mismatched.model_dump(mode="python"))


def test_revision_rejects_prerequisite_cycles_and_relationship_digest_mismatch() -> None:
    first_unit, second_unit = _uuid(90), _uuid(91)
    first_edge = BookSemanticRelationship(
        type=BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF,
        status=BookSemanticRelationshipStatus.ACCEPTED,
        processing_run_id=_uuid(92),
        prerequisite_learning_unit_id=first_unit,
        dependent_learning_unit_id=second_unit,
        evidence=[
            _semantic_evidence().model_copy(
                update={
                    "claim": LearningUnitPrerequisiteEvidenceClaim(
                        relationship_type=(
                            BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF
                        ),
                        prerequisite_learning_unit_id=first_unit,
                        dependent_learning_unit_id=second_unit,
                        declaration_source="LearningUnit.prerequisite_ids",
                    )
                }
            )
        ],
    )
    mismatched_unit_claim = first_edge.model_copy(
        update={
            "evidence": [
                _semantic_evidence().model_copy(
                    update={
                        "claim": LearningUnitPrerequisiteEvidenceClaim(
                            relationship_type=(
                                BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF
                            ),
                            prerequisite_learning_unit_id=first_unit,
                            dependent_learning_unit_id=_uuid(95),
                            declaration_source="LearningUnit.prerequisite_ids",
                        )
                    }
                )
            ]
        }
    )
    with pytest.raises(ValidationError, match="does not match endpoints"):
        BookSemanticRelationship.model_validate(mismatched_unit_claim.model_dump(mode="python"))
    reverse_edge = first_edge.model_copy(
        update={
            "id": _uuid(93),
            "prerequisite_learning_unit_id": second_unit,
            "dependent_learning_unit_id": first_unit,
            "evidence": [
                _semantic_evidence().model_copy(
                    update={
                        "claim": LearningUnitPrerequisiteEvidenceClaim(
                            relationship_type=(
                                BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF
                            ),
                            prerequisite_learning_unit_id=second_unit,
                            dependent_learning_unit_id=first_unit,
                            declaration_source="LearningUnit.prerequisite_ids",
                        )
                    }
                )
            ],
        }
    )
    with pytest.raises(ValidationError, match="cannot contain cycles"):
        _revision_with_semantic_relationships(
            [first_edge, reverse_edge], [first_unit, second_unit]
        )
    with pytest.raises(ValidationError, match="duplicate semantic relationship endpoints"):
        _revision_with_semantic_relationships(
            [first_edge, first_edge.model_copy(update={"id": _uuid(94)})],
            [first_unit, second_unit],
        )

    valid_revision = _revision_with_semantic_relationships([first_edge], [first_unit, second_unit])
    mismatched_run_edge = first_edge.model_copy(update={"processing_run_id": _uuid(96)})
    with pytest.raises(ValidationError, match="exact ProcessingRun"):
        _revision_with_semantic_relationships(
            [mismatched_run_edge],
            [first_unit, second_unit],
            revision_run_id=first_edge.processing_run_id,
        )
    bad_manifest = BookRevisionManifest.model_validate(
        {
            **valid_revision.manifest.model_dump(mode="python"),
            "semantic_relationship_digest": "f" * 64,
        }
    )
    with pytest.raises(ValidationError, match="digest does not match"):
        BookRevision.model_validate(
            {
                **valid_revision.model_dump(mode="python"),
                "manifest": bad_manifest,
            }
        )


def test_structure_supports_semantic_hierarchy_levels_and_skipped_levels() -> None:
    topic = BookStructureNode(
        stable_key="book/part-1/chapter-1/section-1/topic-1",
        type=BookStructureType.TOPIC,
        title="A topic",
        order=0,
    )
    subsection = BookStructureNode(
        stable_key="book/part-1/chapter-1/section-1/subsection-1",
        type=BookStructureType.SUBSECTION,
        order=0,
        children=[topic],
    )
    section = BookStructureNode(
        stable_key="book/part-1/chapter-1/section-1",
        type=BookStructureType.SECTION,
        order=0,
        children=[subsection],
    )
    chapter = BookStructureNode(
        stable_key="book/part-1/chapter-1",
        type=BookStructureType.CHAPTER,
        order=0,
        children=[section],
    )
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        children=[
            BookStructureNode(
                stable_key="book/part-1",
                type=BookStructureType.PART,
                order=0,
                children=[chapter],
            ),
            BookStructureNode(
                stable_key="book/appendix-a",
                type=BookStructureType.APPENDIX,
                order=1,
            ),
            BookStructureNode(
                stable_key="book/review",
                type=BookStructureType.REVIEW_SECTION,
                order=2,
            ),
            BookStructureNode(
                stable_key="book/front",
                type=BookStructureType.FRONT_MATTER,
                order=3,
            ),
            BookStructureNode(
                stable_key="book/back",
                type=BookStructureType.BACK_MATTER,
                order=4,
            ),
            BookStructureNode(
                stable_key="book/unstructured",
                type=BookStructureType.UNSTRUCTURED_CONTENT,
                order=5,
            ),
        ],
    )

    revision = _make_revision(root=root)

    assert revision.root.children[0].children[0].children[0].children[0].type == (
        BookStructureType.SUBSECTION
    )
    assert revision.root.children[1].type == BookStructureType.APPENDIX
    assert revision.root.children[-1].type == BookStructureType.UNSTRUCTURED_CONTENT


def test_part_hierarchy_requires_book_parent_and_chapter_children() -> None:
    childless_part = BookStructureNode(
        stable_key="book/part-empty",
        type=BookStructureType.PART,
        order=0,
    )
    with pytest.raises(ValidationError, match="at least one CHAPTER child"):
        _make_revision(
            root=BookStructureNode(
                stable_key="book/root",
                type=BookStructureType.BOOK,
                order=0,
                children=[childless_part],
            )
        )

    section = BookStructureNode(
        stable_key="book/part-1/section-1",
        type=BookStructureType.SECTION,
        order=0,
    )
    part_with_section = BookStructureNode(
        stable_key="book/part-1",
        type=BookStructureType.PART,
        order=0,
        children=[section],
    )
    with pytest.raises(ValidationError, match="may only have CHAPTER children"):
        _make_revision(
            root=BookStructureNode(
                stable_key="book/root",
                type=BookStructureType.BOOK,
                order=0,
                children=[part_with_section],
            )
        )

    chapter = BookStructureNode(
        stable_key="book/part-1/chapter-1",
        type=BookStructureType.CHAPTER,
        order=0,
        children=[
            BookStructureNode(
                stable_key="book/part-1/chapter-1/part-nested",
                type=BookStructureType.PART,
                order=0,
                children=[
                    BookStructureNode(
                        stable_key="book/part-1/chapter-1/part-nested/chapter-1",
                        type=BookStructureType.CHAPTER,
                        order=0,
                    )
                ],
            )
        ],
    )
    with pytest.raises(ValidationError, match="direct children of BOOK"):
        _make_revision(
            root=BookStructureNode(
                stable_key="book/root",
                type=BookStructureType.BOOK,
                order=0,
                children=[chapter],
            )
        )

    part_with_content = BookStructureNode(
        stable_key="book/part-with-content",
        type=BookStructureType.PART,
        order=0,
        children=[
            BookStructureNode(
                stable_key="book/part-with-content/chapter",
                type=BookStructureType.CHAPTER,
                order=0,
            )
        ],
        content_references=[BookContentReference(content_block_key="book/content", order=0)],
    )
    with pytest.raises(ValidationError, match="PART nodes cannot directly reference content"):
        _make_revision(
            root=BookStructureNode(
                stable_key="book/root",
                type=BookStructureType.BOOK,
                order=0,
                children=[part_with_content],
            )
        )


def test_direct_book_chapter_remains_valid_without_a_part() -> None:
    revision = _make_revision(
        root=BookStructureNode(
            stable_key="book/root",
            type=BookStructureType.BOOK,
            order=0,
            children=[
                BookStructureNode(
                    stable_key="book/chapter-1",
                    type=BookStructureType.CHAPTER,
                    order=0,
                )
            ],
        )
    )

    assert revision.root.children[0].type == BookStructureType.CHAPTER


def test_mixed_book_part_and_chapter_siblings_require_source_evidence() -> None:
    source_ids = [_uuid(1), _uuid(2), _uuid(3), _uuid(4), _uuid(5)]
    toc_context_id = source_ids[3]
    chapter_in_part = BookStructureNode(
        stable_key="book/part-1/chapter-1",
        type=BookStructureType.CHAPTER,
        order=0,
        source_node_ids=[source_ids[1]],
    )
    part = BookStructureNode(
        stable_key="book/part-1",
        type=BookStructureType.PART,
        order=0,
        children=[chapter_in_part],
        source_node_ids=[source_ids[0]],
    )
    direct_chapter = BookStructureNode(
        stable_key="book/chapter-2",
        type=BookStructureType.CHAPTER,
        order=1,
        source_node_ids=[source_ids[2]],
    )
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        children=[part, direct_chapter],
    )
    candidates = [
        BookStructuralCandidate(
            candidate_key=f"candidate:{index}",
            proposed_type=structure.type,
            source_node_ids=[source_id],
            heading_text=title,
            decision=BookCandidateDecision.ACCEPTED,
            resolved_structure_key=structure.stable_key,
        )
        for index, (structure, source_id, title) in enumerate(
            (
                (part, source_ids[0], "Part I: Foundations"),
                (direct_chapter, source_ids[2], "Chapter 2: Standalone"),
            )
        )
    ]
    revision_data = _revision_data(source_ids)
    manifest = revision_data["manifest"]
    assert isinstance(manifest, BookRevisionManifest)
    dispositions = [
        BookSourceDisposition(
            source_node_id=source_id,
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=[root.stable_key],
        )
        for source_id in source_ids
    ]

    def make_revision(candidate_values: list[BookStructuralCandidate]) -> BookRevision:
        return _make_revision(
            root=root,
            manifest=manifest,
            source_dispositions=dispositions,
            structural_candidates=candidate_values,
        )

    def toc_evidence(
        candidate: BookStructuralCandidate,
        indent: int,
        context_id: UUID = toc_context_id,
    ) -> CandidateEvidence:
        return CandidateEvidence(
            kind="table_of_contents_entry",
            description="TOC entry anchored to the candidate heading.",
            source_node_ids=[context_id],
            details={
                "label": candidate.heading_text,
                "indent_level": indent,
                "anchor_node_id": str(candidate.source_node_ids[0]),
            },
        )

    with pytest.raises(ValidationError, match="require one anchored TOC relationship"):
        make_revision(candidates)

    evidenced_candidates = [
        candidate.model_copy(update={"toc_evidence": [toc_evidence(candidate, 0)]})
        for candidate in candidates
    ]
    revision = make_revision(evidenced_candidates)

    assert revision.root.children[0].type == BookStructureType.PART
    assert revision.root.children[1].type == BookStructureType.CHAPTER

    chapter_nested_by_toc = [
        candidates[0].model_copy(update={"toc_evidence": [toc_evidence(candidates[0], 0)]}),
        candidates[1].model_copy(update={"toc_evidence": [toc_evidence(candidates[1], 1)]}),
    ]
    with pytest.raises(ValidationError, match="shared direct-sibling TOC context"):
        make_revision(chapter_nested_by_toc)

    conflicting_evidence = [
        candidates[0].model_copy(
            update={
                "toc_evidence": [
                    toc_evidence(candidates[0], 0),
                    toc_evidence(candidates[0], 1),
                ]
            }
        ),
        candidates[1].model_copy(update={"toc_evidence": [toc_evidence(candidates[1], 0)]}),
    ]
    with pytest.raises(ValidationError, match="require one anchored TOC relationship"):
        make_revision(conflicting_evidence)

    numbering_only = [
        candidates[0].model_copy(update={"toc_evidence": [toc_evidence(candidates[0], 0)]}),
        candidates[1].model_copy(
            update={
                "numbering_evidence": [
                    CandidateEvidence(
                        kind="heading_numbering",
                        description="Independent chapter numbering.",
                        source_node_ids=candidates[1].source_node_ids,
                    )
                ]
            }
        ),
    ]
    with pytest.raises(ValidationError, match="require one anchored TOC relationship"):
        make_revision(numbering_only)

    separate_toc_contexts = [
        candidates[0].model_copy(update={"toc_evidence": [toc_evidence(candidates[0], 0)]}),
        candidates[1].model_copy(
            update={"toc_evidence": [toc_evidence(candidates[1], 0, context_id=source_ids[4])]}
        ),
    ]
    with pytest.raises(ValidationError, match="shared direct-sibling TOC context"):
        make_revision(separate_toc_contexts)


def test_source_dispositions_are_total_and_support_each_contract_status() -> None:
    source_ids = [_uuid(index) for index in range(1, 7)]
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        source_node_ids=[source_ids[0]],
    )
    dispositions = [
        BookSourceDisposition(
            source_node_id=source_ids[0],
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=[root.stable_key],
        ),
        BookSourceDisposition(
            source_node_id=source_ids[1],
            disposition=SourceDispositionType.INTENTIONALLY_EXCLUDED,
            reason="Publisher copyright notice",
        ),
        BookSourceDisposition(
            source_node_id=source_ids[2], disposition=SourceDispositionType.NON_CONTENT
        ),
        BookSourceDisposition(
            source_node_id=source_ids[3],
            disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
            alias_target_source_node_id=source_ids[0],
            reason="Explicitly identified as a duplicate occurrence of the canonical source.",
        ),
        BookSourceDisposition(
            source_node_id=source_ids[4],
            disposition=SourceDispositionType.UNSUPPORTED_PRESERVED,
        ),
        BookSourceDisposition(
            source_node_id=source_ids[5], disposition=SourceDispositionType.UNRESOLVED
        ),
    ]

    revision = BookRevision.model_validate(
        {
            **_revision_data(source_ids),
            "root": root,
            "source_dispositions": dispositions,
        }
    )

    assert {item.disposition for item in revision.source_dispositions} == set(
        SourceDispositionType
    )


def test_typed_content_preserves_semantics_and_unknown_payload_round_trips() -> None:
    source_ids = [_uuid(value) for value in range(1, 7)]
    figure = BookFigureContent(
        asset=BookAssetReference(
            asset_id=f"sha256:{'a' * 64}",
            source_node_id=source_ids[4],
            source_snapshot_id=_uuid(80),
            content_sha256="a" * 64,
            status=AssetReferenceStatus.AVAILABLE,
        ),
        alt_text="A diagram",
        caption="Figure 1",
    )
    payloads = [
        Exercise(),
        Question(),
        TableBlock(caption="Values", headers=["x", "y"]),
        Equation(latex="x^2 + 1", mathml="<math />"),
        figure,
        {
            "type": "vendor_widget_v2",
            "payload": {"state": [1, 2, 3]},
            "extension": "preserve-me",
        },
    ]
    blocks = [
        BookContentBlock(
            stable_key=f"content/{index}",
            payload=payload,
            source_node_ids=[source_ids[index]],
        )
        for index, payload in enumerate(payloads)
    ]
    data = _revision_data(source_ids)
    data["root"] = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        content_references=[
            BookContentReference(content_block_key=block.stable_key, order=index)
            for index, block in enumerate(blocks)
        ],
    )
    data["content_blocks"] = blocks
    revision = BookRevision.model_validate(data)

    assert isinstance(revision.content_blocks[0].payload, Exercise)
    assert isinstance(revision.content_blocks[1].payload, Question)
    assert isinstance(revision.content_blocks[2].payload, TableBlock)
    assert isinstance(revision.content_blocks[3].payload, Equation)
    parsed_figure = revision.content_blocks[4].payload
    assert isinstance(parsed_figure, BookFigureContent)
    assert parsed_figure.asset.asset_id == f"sha256:{'a' * 64}"
    assert "image_base64" not in parsed_figure.model_dump()

    unknown = revision.content_blocks[5].payload
    assert isinstance(unknown, UnknownBookContent)
    serialized = revision.content_blocks[5].model_dump(mode="json")
    reparsed = BookContentBlock.model_validate(serialized)
    assert isinstance(reparsed.payload, UnknownBookContent)
    assert reparsed.payload.original_type == "vendor_widget_v2"
    assert reparsed.payload.original_payload == payloads[-1]


def test_unknown_book_content_recursively_strips_asset_locators_only() -> None:
    original_payload = {
        "type": "vendor_widget",
        "image_uri": "asset://source-image",
        "description": "retain this description",
        "children": [
            {
                "ASSET_URL": "https://source.invalid/image.png",
                "label": "keep this label",
                "Nested": {
                    "Storage_Key": "private/source/path",
                    "IMAGE_BASE64": "binary bytes",
                    "value": "retain this value",
                },
            }
        ],
    }

    unknown = UnknownBookContent(
        original_type="vendor_widget",
        original_payload=original_payload,
    )

    assert unknown.original_payload == {
        "type": "vendor_widget",
        "description": "retain this description",
        "children": [
            {
                "label": "keep this label",
                "Nested": {"value": "retain this value"},
            }
        ],
    }


def test_book_asset_reference_rejects_legacy_storage_locator() -> None:
    with pytest.raises(ValidationError, match="storage_key"):
        BookAssetReference.model_validate(
            {
                "asset_id": "sha256:" + "a" * 64,
                "source_node_id": str(_uuid(1)),
                "source_snapshot_id": str(_uuid(2)),
                "content_sha256": "a" * 64,
                "status": AssetReferenceStatus.AVAILABLE.value,
                "storage_key": "caller-controlled/path",
            }
        )

    with pytest.raises(ValidationError, match="storage_key"):
        BookContentBlock.model_validate(
            {
                "stable_key": "content/legacy-figure",
                "source_node_ids": [str(_uuid(1))],
                "payload": {
                    "type": "figure",
                    "asset": {
                        "asset_id": str(_uuid(1)),
                        "source_node_id": str(_uuid(1)),
                        "storage_key": "legacy/path",
                        "status": "available",
                    },
                },
            }
        )


def test_content_relationships_are_source_anchored_and_acyclic() -> None:
    parent_source, child_source = _uuid(1), _uuid(2)
    parent_key, child_key = "content/parent", "content/child"
    parent = BookContentBlock(
        stable_key=parent_key,
        payload=Paragraph(),
        source_node_ids=[parent_source],
        relationships=[
            BookContentRelationship(
                relation=BookContentRelationshipType.NESTED,
                source_node_id=parent_source,
                target_source_node_id=child_source,
                target_content_block_key=child_key,
                order=0,
                status=BookContentRelationshipStatus.RESOLVED,
                evidence="canonical DocumentNode parent-child relationship",
            )
        ],
    )
    child = BookContentBlock(
        stable_key=child_key,
        payload=Paragraph(),
        source_node_ids=[child_source],
    )
    data = _revision_data([parent_source, child_source])
    data["content_blocks"] = [parent, child]
    revision = BookRevision.model_validate(data)
    assert revision.content_blocks[0].relationships[0].target_content_block_key == child_key

    cyclic_child = child.model_copy(
        update={
            "relationships": [
                BookContentRelationship(
                    relation=BookContentRelationshipType.NESTED,
                    source_node_id=child_source,
                    target_source_node_id=parent_source,
                    target_content_block_key=parent_key,
                    order=0,
                    status=BookContentRelationshipStatus.RESOLVED,
                    evidence="test cycle",
                )
            ]
        }
    )
    with pytest.raises(ValidationError, match="cannot contain cycles"):
        BookRevision.model_validate({**data, "content_blocks": [parent, cyclic_child]})


def test_revision_rejects_incompatible_content_relationship_endpoints() -> None:
    source_id, target_id = _uuid(1), _uuid(2)
    target_key = "content/target"

    def figure(source_node_id: UUID) -> BookFigureContent:
        return BookFigureContent(
            asset=BookAssetReference(
                asset_id=f"source-node:{source_node_id}",
                source_node_id=source_node_id,
                status=AssetReferenceStatus.MISSING,
            )
        )

    cases = [
        (
            BookContentRelationshipType.CONTINUATION,
            Paragraph(),
            ListBlock(),
            {},
        ),
        (
            BookContentRelationshipType.CONTINUATION,
            ListBlock(continues_from_node_id=target_id),
            Paragraph(),
            {},
        ),
        (
            BookContentRelationshipType.FIGURE_REFERENCE,
            Paragraph(),
            figure(target_id),
            {},
        ),
        (
            BookContentRelationshipType.FIGURE_REFERENCE,
            Reference(target_id=target_id),
            Paragraph(),
            {},
        ),
        (
            BookContentRelationshipType.CAPTION,
            Paragraph(),
            Paragraph(),
            {},
        ),
        (
            BookContentRelationshipType.CAPTION,
            figure(source_id).model_copy(update={"metadata": {"caption_node_id": str(target_id)}}),
            Equation(),
            {},
        ),
        (
            BookContentRelationshipType.NESTED,
            Paragraph(),
            Paragraph(),
            {"canonical_child_node_ids": []},
        ),
    ]

    for relation_type, source_payload, target_payload, source_metadata in cases:
        relationship = BookContentRelationship(
            relation=relation_type,
            source_node_id=source_id,
            target_source_node_id=target_id,
            target_content_block_key=target_key,
            order=0,
            status=BookContentRelationshipStatus.RESOLVED,
            evidence="direct domain-invariant test",
        )
        source_block = BookContentBlock(
            stable_key="content/source",
            payload=source_payload,
            source_node_ids=[source_id],
            relationships=[relationship],
            metadata=source_metadata,
        )
        target_block = BookContentBlock(
            stable_key=target_key,
            payload=target_payload,
            source_node_ids=[target_id],
        )
        data = _revision_data([source_id, target_id])

        with pytest.raises(ValidationError):
            BookRevision.model_validate({**data, "content_blocks": [source_block, target_block]})

    nested_evidence = BookContentRelationship(
        relation=BookContentRelationshipType.NESTED,
        source_node_id=source_id,
        target_source_node_id=target_id,
        target_content_block_key=target_key,
        order=0,
        status=BookContentRelationshipStatus.RESOLVED,
        evidence="canonical child list",
    )
    parent_block = BookContentBlock(
        stable_key="content/parent-evidence",
        payload=Paragraph(),
        source_node_ids=[source_id],
        relationships=[nested_evidence],
        metadata={"canonical_child_node_ids": [str(target_id)]},
    )
    child_block = BookContentBlock(
        stable_key=target_key,
        payload=Paragraph(),
        source_node_ids=[target_id],
        metadata={"canonical_node_metadata": {"parent_id": str(_uuid(3))}},
    )
    data = _revision_data([source_id, target_id])
    with pytest.raises(ValidationError, match="parent-node evidence"):
        BookRevision.model_validate({**data, "content_blocks": [parent_block, child_block]})


def test_learning_mappings_are_many_to_many_and_order_only_is_not_eligible() -> None:
    learning_unit_a = _uuid(60)
    learning_unit_b = _uuid(61)
    mappings = [
        BookLearningUnitMapping(
            learning_unit_id=learning_unit_a,
            structural_node_key="book/root",
            method=LearningMappingMethod.STRUCTURAL_EVIDENCE,
            evidence=[LearningMappingEvidence(kind="heading", reference="source:1")],
            status=LearningMappingStatus.SUPPORTED,
        ),
        BookLearningUnitMapping(
            learning_unit_id=learning_unit_b,
            structural_node_key="book/root",
            method=LearningMappingMethod.EXPLICIT,
            evidence=[LearningMappingEvidence(kind="curator", reference="decision:2")],
            status=LearningMappingStatus.EXACT,
        ),
        BookLearningUnitMapping(
            learning_unit_id=learning_unit_a,
            content_block_key="content/a",
            method=LearningMappingMethod.ORDER_ONLY,
            status=LearningMappingStatus.INFERRED,
        ),
    ]
    content = BookContentBlock(
        stable_key="content/a",
        payload=Exercise(),
        source_node_ids=[_uuid(1)],
    )

    revision = _make_revision(content_blocks=[content], learning_unit_mappings=mappings)

    assert len(revision.learning_unit_mappings) == 3
    assert revision.learning_unit_mappings[0].eligible_for_learning_readiness
    assert revision.learning_unit_mappings[1].eligible_for_learning_readiness
    assert not revision.learning_unit_mappings[2].eligible_for_learning_readiness


def test_semantic_book_revision_does_not_embed_readiness_or_plan_identity() -> None:
    manifest = _manifest_with_eligible_units([_uuid(70), _uuid(71)])
    order_only = BookLearningUnitMapping(
        learning_unit_id=_uuid(70),
        structural_node_key="book/root",
        method=LearningMappingMethod.ORDER_ONLY,
        status=LearningMappingStatus.INFERRED,
    )

    revision = _make_revision(
        manifest=manifest,
        is_current=True,
        learning_unit_mappings=[order_only],
    )

    assert revision.manifest.eligible_learning_unit_ids == [_uuid(70), _uuid(71)]
    assert revision.learning_unit_mappings == [order_only]
    assert not hasattr(revision, "readiness")
    assert not hasattr(revision, "study_plan_version_id")


def test_ready_assessment_requires_an_exact_study_plan_version() -> None:
    readiness = BookRevisionReadiness(
        assembly_status=AssemblyStatus.ASSEMBLED,
        structural_status=StructuralStatus.VALID,
        source_fidelity_status=SourceFidelityStatus.VALID,
        learning_readiness=LearningReadinessStatus.READY,
    )
    report = BookValidationReport(id=_uuid(30), status=BookValidationStatus.VALID)

    with pytest.raises(ValidationError, match="requires an exact StudyPlan version"):
        BookReadinessAssessment(
            id=_uuid(80),
            book_revision_id=_uuid(50),
            processing_run_id=_uuid(90),
            study_plan_version_id=None,
            unit_set_digest="e" * 64,
            rules_version="book-readiness-v1",
            readiness=readiness,
            validation_report=report,
        )


def test_legacy_ready_assessment_hydration_is_explicitly_non_authorizing() -> None:
    readiness = BookRevisionReadiness(
        assembly_status=AssemblyStatus.ASSEMBLED,
        structural_status=StructuralStatus.VALID,
        source_fidelity_status=SourceFidelityStatus.VALID,
        learning_readiness=LearningReadinessStatus.READY,
    )
    assessment = BookReadinessAssessment(
        id=_uuid(80),
        book_revision_id=_uuid(50),
        study_plan_version_id=_uuid(70),
        unit_set_digest="e" * 64,
        rules_version="book-readiness-v1",
        readiness=readiness,
        validation_report=BookValidationReport(id=_uuid(30), status=BookValidationStatus.VALID),
    )

    assert assessment.processing_run_id is None
    assert assessment.legacy_non_authorizing
    assert not assessment.authorization_eligible


def test_manifest_requires_mapping_digest_and_unique_eligible_unit_ids() -> None:
    manifest = _revision_data()["manifest"]
    assert isinstance(manifest, BookRevisionManifest)
    manifest_data = manifest.model_dump()

    with pytest.raises(ValidationError, match="eligible LearningUnit IDs must be unique"):
        BookRevisionManifest.model_validate(
            {
                **manifest_data,
                "eligible_learning_unit_ids": [_uuid(70), _uuid(70)],
            }
        )

    with pytest.raises(ValidationError, match="learning_unit_mapping_digest"):
        BookRevisionManifest.model_validate(
            {**manifest_data, "learning_unit_mapping_digest": "bad-digest"}
        )


def test_stable_keys_and_entity_ids_must_be_unique() -> None:
    duplicate_key_root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        children=[
            BookStructureNode(
                stable_key="same/key",
                type=BookStructureType.SECTION,
                order=0,
            ),
            BookStructureNode(
                stable_key="same/key",
                type=BookStructureType.TOPIC,
                order=1,
            ),
        ],
    )
    with pytest.raises(ValidationError, match="duplicate stable key"):
        _make_revision(root=duplicate_key_root)

    data = _revision_data()
    data["root"] = BookStructureNode(
        id=_uuid(31),
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
    )
    data["content_blocks"] = [
        BookContentBlock(
            id=_uuid(31),
            stable_key="content/collision",
            payload=Exercise(),
            source_node_ids=[_uuid(1)],
        )
    ]
    with pytest.raises(ValidationError, match="entity IDs must be unique"):
        BookRevision.model_validate(data)


def test_invalid_root_order_and_source_partition_are_rejected() -> None:
    with pytest.raises(ValidationError, match="root must have type BOOK"):
        _make_revision(
            root=BookStructureNode(
                stable_key="not-root",
                type=BookStructureType.CHAPTER,
                order=0,
            )
        )

    with pytest.raises(ValidationError, match="order values must be unique"):
        BookStructureNode(
            stable_key="book/root",
            type=BookStructureType.BOOK,
            order=0,
            children=[
                BookStructureNode(stable_key="a", type=BookStructureType.SECTION, order=0),
                BookStructureNode(stable_key="b", type=BookStructureType.SECTION, order=0),
            ],
        )

    data = _revision_data()
    data["source_dispositions"] = []
    with pytest.raises(ValidationError, match="exactly cover manifest nodes"):
        BookRevision.model_validate(data)


def test_source_partition_rejects_one_missing_node() -> None:
    data = _revision_data([_uuid(1), _uuid(2)])
    data["source_dispositions"] = data["source_dispositions"][:1]

    with pytest.raises(ValidationError, match="exactly cover manifest nodes"):
        BookRevision.model_validate(data)


def test_source_partition_rejects_duplicate_primary_disposition() -> None:
    data = _revision_data()
    data["source_dispositions"].append(
        BookSourceDisposition(
            source_node_id=_uuid(1),
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=["book/root"],
        )
    )

    with pytest.raises(ValidationError, match="exactly one primary disposition"):
        BookRevision.model_validate(data)


def test_source_partition_rejects_foreign_source_id() -> None:
    data = _revision_data()
    data["source_dispositions"] = [
        BookSourceDisposition(
            source_node_id=_uuid(999),
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=["book/root"],
        )
    ]

    with pytest.raises(ValidationError, match="missing=1, extra=1"):
        BookRevision.model_validate(data)


def test_source_partition_rejects_unknown_owner_structure_key() -> None:
    data = _revision_data()
    data["source_dispositions"] = [
        BookSourceDisposition(
            source_node_id=_uuid(1),
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=["book/missing"],
        )
    ]

    with pytest.raises(ValidationError, match="unknown structure key"):
        BookRevision.model_validate(data)


def test_source_disposition_rejects_multiple_owners_without_shared_evidence() -> None:
    with pytest.raises(ValidationError, match="require explicit shared-content evidence"):
        BookSourceDisposition(
            source_node_id=_uuid(1),
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=["book/root", "book/section-1"],
        )


def test_source_disposition_accepts_multiple_owners_with_shared_evidence() -> None:
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        children=[
            BookStructureNode(
                stable_key="book/section-1",
                type=BookStructureType.SECTION,
                order=0,
            )
        ],
    )
    disposition = BookSourceDisposition(
        source_node_id=_uuid(1),
        disposition=SourceDispositionType.INCLUDED,
        owning_structure_keys=["book/root", "book/section-1"],
        shared_content_evidence="The source node is intentionally shared across both sections.",
    )

    revision = _make_revision(root=root, source_dispositions=[disposition])

    assert revision.source_dispositions == [disposition]


def test_one_content_block_can_preserve_multiple_sources_and_be_shared_by_references() -> None:
    source_ids = [_uuid(1), _uuid(2)]
    content = BookContentBlock(
        stable_key="content/combined-source-lineage",
        payload=Exercise(),
        source_node_ids=source_ids,
    )
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        content_references=[BookContentReference(content_block_key=content.stable_key, order=0)],
    )
    data = _revision_data(source_ids)
    data.update({"root": root, "content_blocks": [content]})

    revision = BookRevision.model_validate(data)

    assert revision.content_blocks[0].source_node_ids == source_ids

    shared_block = BookContentBlock(
        stable_key="content/shared-reference",
        payload=Exercise(),
        source_node_ids=[_uuid(1)],
    )

    def shared_root(evidence_for_each_reference: bool) -> BookStructureNode:
        evidence = "Explicitly shared canonical content." if evidence_for_each_reference else None
        return BookStructureNode(
            stable_key="book/root",
            type=BookStructureType.BOOK,
            order=0,
            children=[
                BookStructureNode(
                    stable_key="book/chapter-a",
                    type=BookStructureType.CHAPTER,
                    order=0,
                    content_references=[
                        BookContentReference(
                            content_block_key=shared_block.stable_key,
                            order=0,
                            shared_content_evidence=evidence,
                        )
                    ],
                ),
                BookStructureNode(
                    stable_key="book/chapter-b",
                    type=BookStructureType.CHAPTER,
                    order=1,
                    content_references=[
                        BookContentReference(
                            content_block_key=shared_block.stable_key,
                            order=0,
                            shared_content_evidence=evidence,
                        )
                    ],
                ),
            ],
        )

    with pytest.raises(ValidationError, match="shared content references require evidence"):
        _make_revision(root=shared_root(False), content_blocks=[shared_block])

    shared_revision = _make_revision(root=shared_root(True), content_blocks=[shared_block])
    assert len(shared_revision.content_blocks) == 1


def test_source_partition_rejects_unexplained_intentional_exclusion() -> None:
    data = _revision_data()
    disposition = data["source_dispositions"][0].model_dump()
    disposition["disposition"] = SourceDispositionType.INTENTIONALLY_EXCLUDED
    disposition["reason"] = None
    data["source_dispositions"] = [disposition]

    with pytest.raises(ValidationError, match="require a reason"):
        BookRevision.model_validate(data)


def test_source_partition_rejects_alias_target_outside_manifest() -> None:
    data = _revision_data()
    data["source_dispositions"] = [
        BookSourceDisposition(
            source_node_id=_uuid(1),
            disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
            alias_target_source_node_id=_uuid(999),
            reason="Explicit alias evidence.",
        )
    ]

    with pytest.raises(ValidationError, match="alias target must be a canonical source node"):
        BookRevision.model_validate(data)


def test_revision_accepts_explicit_single_hop_alias_to_materialized_source() -> None:
    source_ids = [_uuid(1), _uuid(2)]
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        source_node_ids=[source_ids[0]],
    )
    dispositions = [
        BookSourceDisposition(
            source_node_id=source_ids[0],
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=[root.stable_key],
        ),
        BookSourceDisposition(
            source_node_id=source_ids[1],
            disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
            alias_target_source_node_id=source_ids[0],
            reason="Explicitly aliased by the source inventory.",
        ),
    ]
    data = _revision_data(source_ids)
    data["root"] = root
    data["source_dispositions"] = dispositions

    revision = BookRevision.model_validate(data)

    assert revision.source_dispositions[1].alias_target_source_node_id == source_ids[0]


@pytest.mark.parametrize(
    ("source_ids", "aliases", "other_statuses", "root_source_ids"),
    [
        ([_uuid(1), _uuid(2), _uuid(3)], {_uuid(2): _uuid(1), _uuid(3): _uuid(2)}, {}, [_uuid(1)]),
        ([_uuid(1), _uuid(2), _uuid(3)], {_uuid(2): _uuid(3), _uuid(3): _uuid(2)}, {}, [_uuid(1)]),
        (
            [_uuid(1), _uuid(2), _uuid(3), _uuid(4)],
            {_uuid(2): _uuid(3), _uuid(3): _uuid(4), _uuid(4): _uuid(2)},
            {},
            [_uuid(1)],
        ),
        (
            [_uuid(1), _uuid(2), _uuid(3)],
            {_uuid(3): _uuid(2)},
            {_uuid(2): SourceDispositionType.INTENTIONALLY_EXCLUDED},
            [_uuid(1)],
        ),
        (
            [_uuid(1), _uuid(2), _uuid(3)],
            {_uuid(3): _uuid(2)},
            {_uuid(2): SourceDispositionType.UNRESOLVED},
            [_uuid(1)],
        ),
        (
            [_uuid(1), _uuid(2), _uuid(3)],
            {_uuid(3): _uuid(2)},
            {_uuid(2): SourceDispositionType.INCLUDED},
            [_uuid(1)],
        ),
        ([_uuid(1), _uuid(2)], {_uuid(2): _uuid(1)}, {}, [_uuid(1), _uuid(2)]),
    ],
    ids=[
        "alias-chain",
        "two-node-cycle",
        "longer-cycle",
        "excluded-target",
        "unresolved-target",
        "unmaterialized-target",
        "alias-source-materialized",
    ],
)
def test_revision_rejects_invalid_alias_graphs_and_targets(
    source_ids: list[UUID],
    aliases: dict[UUID, UUID],
    other_statuses: dict[UUID, SourceDispositionType],
    root_source_ids: list[UUID],
) -> None:
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        source_node_ids=root_source_ids,
    )
    dispositions: list[BookSourceDisposition] = []
    for source_id in source_ids:
        if source_id in aliases:
            dispositions.append(
                BookSourceDisposition(
                    source_node_id=source_id,
                    disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
                    alias_target_source_node_id=aliases[source_id],
                    reason="Explicit alias evidence.",
                )
            )
        else:
            disposition_type = other_statuses.get(source_id, SourceDispositionType.INCLUDED)
            dispositions.append(
                BookSourceDisposition(
                    source_node_id=source_id,
                    disposition=disposition_type,
                    owning_structure_keys=[root.stable_key]
                    if disposition_type == SourceDispositionType.INCLUDED
                    else [],
                    reason=(
                        "Explicitly excluded by source policy."
                        if disposition_type == SourceDispositionType.INTENTIONALLY_EXCLUDED
                        else None
                    ),
                )
            )
    data = _revision_data(source_ids)
    data["root"] = root
    data["source_dispositions"] = dispositions

    with pytest.raises(ValidationError, match="alias"):
        BookRevision.model_validate(data)


def test_revision_rejects_alias_source_with_independent_content_materialization() -> None:
    canonical_source_id, alias_source_id = _uuid(1), _uuid(2)
    content = BookContentBlock(
        stable_key="content/alias-source",
        payload=Exercise(),
        source_node_ids=[alias_source_id],
    )
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        source_node_ids=[canonical_source_id],
        content_references=[BookContentReference(content_block_key=content.stable_key, order=0)],
    )
    dispositions = [
        BookSourceDisposition(
            source_node_id=canonical_source_id,
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=[root.stable_key],
        ),
        BookSourceDisposition(
            source_node_id=alias_source_id,
            disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
            alias_target_source_node_id=canonical_source_id,
            reason="Explicit alias evidence.",
        ),
    ]
    data = _revision_data([canonical_source_id, alias_source_id])
    data.update({"root": root, "content_blocks": [content], "source_dispositions": dispositions})

    with pytest.raises(ValidationError, match="alias source cannot be independently materialized"):
        BookRevision.model_validate(data)


def test_alias_disposition_requires_explicit_evidence() -> None:
    with pytest.raises(ValidationError, match="require explicit evidence"):
        BookSourceDisposition(
            source_node_id=_uuid(2),
            disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
            alias_target_source_node_id=_uuid(1),
        )


def test_source_alias_input_requires_explicit_non_self_relationship() -> None:
    alias = BookSourceAliasInput(
        source_node_id=_uuid(2),
        canonical_source_node_id=_uuid(1),
        evidence="Upstream inventory identifies the canonical occurrence.",
    )

    assert alias.source_node_id == _uuid(2)
    with pytest.raises(ValidationError, match="cannot target itself"):
        BookSourceAliasInput(
            source_node_id=_uuid(2),
            canonical_source_node_id=_uuid(2),
            evidence="Self alias.",
        )
    with pytest.raises(ValidationError, match="explicit evidence"):
        BookSourceAliasInput(
            source_node_id=_uuid(2),
            canonical_source_node_id=_uuid(1),
            evidence="  ",
        )


def test_revision_rejects_multiple_content_blocks_for_one_source() -> None:
    source_id = _uuid(1)
    data = _revision_data()
    data["content_blocks"] = [
        BookContentBlock(
            stable_key="content/first",
            payload=Exercise(),
            source_node_ids=[source_id],
        ),
        BookContentBlock(
            stable_key="content/second",
            payload=Exercise(),
            source_node_ids=[source_id],
        ),
    ]

    with pytest.raises(ValidationError, match="multiple content blocks"):
        BookRevision.model_validate(data)


def test_explicit_unresolved_disposition_remains_in_source_partition() -> None:
    source_ids = [_uuid(1), _uuid(2)]
    data = _revision_data(source_ids)
    data["source_dispositions"][1] = BookSourceDisposition(
        source_node_id=_uuid(2),
        disposition=SourceDispositionType.UNRESOLVED,
    )

    revision = BookRevision.model_validate(data)

    assert {item.source_node_id for item in revision.source_dispositions} == set(source_ids)
    unresolved = next(
        item for item in revision.source_dispositions if item.source_node_id == _uuid(2)
    )
    assert unresolved.disposition == SourceDispositionType.UNRESOLVED
    assert unresolved.owning_structure_keys == []


def test_invalid_dispositions_and_mapping_targets_are_rejected() -> None:
    with pytest.raises(ValidationError, match="require a reason"):
        BookSourceDisposition(
            source_node_id=_uuid(1),
            disposition=SourceDispositionType.INTENTIONALLY_EXCLUDED,
        )

    with pytest.raises(ValidationError, match="must remain inferred"):
        BookLearningUnitMapping(
            learning_unit_id=_uuid(2),
            structural_node_key="book/root",
            method=LearningMappingMethod.ORDER_ONLY,
            status=LearningMappingStatus.EXACT,
        )

    with pytest.raises(ValidationError, match="exactly one structure node or content block"):
        BookLearningUnitMapping(
            learning_unit_id=_uuid(2),
            structural_node_key="book/root",
            content_block_key="content/a",
            method=LearningMappingMethod.EXPLICIT,
            status=LearningMappingStatus.EXACT,
        )

    invalid_mapping = BookLearningUnitMapping(
        learning_unit_id=_uuid(2),
        structural_node_key="missing/target",
        method=LearningMappingMethod.EXPLICIT,
        evidence=[LearningMappingEvidence(kind="manual", reference="review")],
        status=LearningMappingStatus.EXACT,
    )
    with pytest.raises(ValidationError, match="unknown structure key"):
        _make_revision(learning_unit_mappings=[invalid_mapping])


def test_book_aggregate_keeps_revision_identity_tied_to_its_document() -> None:
    assert ExportedBook is Book

    revision = _make_revision(is_current=True)
    book = Book(
        id=revision.book_id,
        document_id=revision.manifest.source_document_id,
        current_revision_id=revision.id,
        revisions=[revision],
    )

    assert book.current_revision_id == revision.id

    with pytest.raises(ValidationError, match="source document"):
        Book(
            id=revision.book_id,
            document_id=_uuid(999),
            current_revision_id=revision.id,
            revisions=[revision],
        )


def test_materialized_candidates_resolve_to_existing_structure_nodes() -> None:
    accepted = BookStructuralCandidate(
        candidate_key="heading/source-1",
        proposed_type=BookStructureType.CHAPTER,
        source_node_ids=[_uuid(1)],
        heading_text="Chapter One",
        decision=BookCandidateDecision.ACCEPTED,
        resolved_structure_key="book/chapter-1",
        numbering_evidence=[
            CandidateEvidence(kind="numbering", description="Arabic numeral prefix")
        ],
        confidence=0.9,
    )
    inferred = BookStructuralCandidate(
        candidate_key="heading/source-2",
        proposed_type=BookStructureType.SECTION,
        source_node_ids=[_uuid(1)],
        heading_text="Section One",
        decision=BookCandidateDecision.INFERRED,
        resolved_structure_key="book/chapter-1/section-1",
    )
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
        children=[
            BookStructureNode(
                stable_key="book/chapter-1",
                type=BookStructureType.CHAPTER,
                order=0,
                children=[
                    BookStructureNode(
                        stable_key="book/chapter-1/section-1",
                        type=BookStructureType.SECTION,
                        order=0,
                    )
                ],
            )
        ],
    )

    revision = _make_revision(root=root, structural_candidates=[accepted, inferred])

    assert [candidate.resolved_structure_key for candidate in revision.structural_candidates] == [
        "book/chapter-1",
        "book/chapter-1/section-1",
    ]


def test_candidate_resolution_rules_reject_missing_or_invalid_keys() -> None:
    with pytest.raises(ValidationError, match="accepted or inferred candidates require"):
        BookStructuralCandidate(
            candidate_key="accepted-without-node",
            proposed_type=BookStructureType.CHAPTER,
            source_node_ids=[_uuid(1)],
            decision=BookCandidateDecision.ACCEPTED,
        )

    for decision in (BookCandidateDecision.REJECTED, BookCandidateDecision.UNRESOLVED):
        with pytest.raises(ValidationError, match="cannot claim a resolved structure key"):
            BookStructuralCandidate(
                candidate_key=f"{decision.value}-with-node",
                proposed_type=BookStructureType.CHAPTER,
                source_node_ids=[_uuid(1)],
                decision=decision,
                resolved_structure_key="book/root",
            )

    nonexistent_target = BookStructuralCandidate(
        candidate_key="accepted-with-unknown-node",
        proposed_type=BookStructureType.CHAPTER,
        source_node_ids=[_uuid(1)],
        decision=BookCandidateDecision.ACCEPTED,
        resolved_structure_key="book/missing",
    )
    with pytest.raises(ValidationError, match="unknown structural node key"):
        _make_revision(structural_candidates=[nonexistent_target])
