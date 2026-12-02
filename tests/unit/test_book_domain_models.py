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
    BookContentBlock,
    BookContentReference,
    BookFigureContent,
    BookLearningUnitMapping,
    BookReadinessAssessment,
    BookRevision,
    BookRevisionManifest,
    BookRevisionReadiness,
    BookSourceDisposition,
    BookStructuralCandidate,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    BookValidationStatus,
    CandidateEvidence,
    LearningMappingEvidence,
    LearningMappingMethod,
    LearningMappingStatus,
    LearningReadinessStatus,
    SourceDispositionType,
    SourceFidelityStatus,
    StructuralStatus,
    UnknownBookContent,
)
from learning_platform.models.document import Equation, Exercise, Question, TableBlock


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
    source_ids = [_uuid(1), _uuid(2), _uuid(3)]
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
            decision=BookCandidateDecision.ACCEPTED,
            resolved_structure_key=structure.stable_key,
        )
        for index, (structure, source_id) in enumerate(
            ((part, source_ids[0]), (direct_chapter, source_ids[2]))
        )
    ]
    unmodified_manifest = _revision_data(source_ids)["manifest"]
    assert isinstance(unmodified_manifest, BookRevisionManifest)

    with pytest.raises(ValidationError, match="require TOC or numbering evidence"):
        _make_revision(
            root=root,
            manifest=BookRevisionManifest.model_validate(
                {
                    **unmodified_manifest.model_dump(),
                    "canonical_source_node_ids": source_ids,
                }
            ),
            source_dispositions=[
                BookSourceDisposition(
                    source_node_id=source_id,
                    disposition=SourceDispositionType.INCLUDED,
                    owning_structure_keys=[root.stable_key],
                )
                for source_id in source_ids
            ],
            structural_candidates=candidates,
        )

    evidenced_candidates = [
        candidate.model_copy(
            update={
                "toc_evidence": [
                    CandidateEvidence(
                        kind="table_of_contents_entry",
                        description="Exact source-backed TOC entry.",
                        source_node_ids=candidate.source_node_ids,
                    )
                ]
            }
        )
        for candidate in candidates
    ]
    revision_data = _revision_data(source_ids)
    manifest = revision_data["manifest"]
    assert isinstance(manifest, BookRevisionManifest)
    revision = _make_revision(
        root=root,
        manifest=manifest,
        source_dispositions=[
            BookSourceDisposition(
                source_node_id=source_id,
                disposition=SourceDispositionType.INCLUDED,
                owning_structure_keys=[root.stable_key],
            )
            for source_id in source_ids
        ],
        structural_candidates=evidenced_candidates,
    )

    assert revision.root.children[0].type == BookStructureType.PART
    assert revision.root.children[1].type == BookStructureType.CHAPTER


def test_source_dispositions_are_total_and_support_each_contract_status() -> None:
    source_ids = [_uuid(index) for index in range(1, 7)]
    root = BookStructureNode(
        stable_key="book/root",
        type=BookStructureType.BOOK,
        order=0,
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
    source_id = _uuid(1)
    figure = BookFigureContent(
        asset=BookAssetReference(
            asset_id="figure-asset-17",
            source_node_id=source_id,
            storage_key="document-images/figure-17",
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
            source_node_ids=[source_id],
        )
        for index, payload in enumerate(payloads)
    ]
    revision = _make_revision(
        content_blocks=blocks,
        root=BookStructureNode(
            stable_key="book/root",
            type=BookStructureType.BOOK,
            order=0,
            content_references=[
                BookContentReference(content_block_key=block.stable_key, order=index)
                for index, block in enumerate(blocks)
            ],
        ),
    )

    assert isinstance(revision.content_blocks[0].payload, Exercise)
    assert isinstance(revision.content_blocks[1].payload, Question)
    assert isinstance(revision.content_blocks[2].payload, TableBlock)
    assert isinstance(revision.content_blocks[3].payload, Equation)
    parsed_figure = revision.content_blocks[4].payload
    assert isinstance(parsed_figure, BookFigureContent)
    assert parsed_figure.asset.asset_id == "figure-asset-17"
    assert "image_base64" not in parsed_figure.model_dump()

    unknown = revision.content_blocks[5].payload
    assert isinstance(unknown, UnknownBookContent)
    serialized = revision.content_blocks[5].model_dump(mode="json")
    reparsed = BookContentBlock.model_validate(serialized)
    assert isinstance(reparsed.payload, UnknownBookContent)
    assert reparsed.payload.original_type == "vendor_widget_v2"
    assert reparsed.payload.original_payload == payloads[-1]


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
        )
    ]

    with pytest.raises(ValidationError, match="alias target must be a canonical source node"):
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
