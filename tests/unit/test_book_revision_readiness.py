"""Focused tests for immutable BookReadinessAssessment qualification."""

from __future__ import annotations

from uuid import UUID

import pytest

from learning_platform.models.book import (
    AssemblyStatus,
    AssetReferenceStatus,
    BookAssetReference,
    BookCandidateDecision,
    BookContentBlock,
    BookContentReference,
    BookFigureContent,
    BookLearningUnitMapping,
    BookReadinessAssessment,
    BookRevision,
    BookRevisionManifest,
    BookSourceDisposition,
    BookStructuralCandidate,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    LearningMappingEvidence,
    LearningMappingMethod,
    LearningMappingStatus,
    LearningReadinessStatus,
    PublicationStatus,
    SourceDispositionType,
    SourceFidelityStatus,
    StructuralStatus,
    UnknownBookContent,
)
from learning_platform.services.book_revision_readiness import (
    validate_book_revision_readiness,
)


def _uuid(value: int) -> UUID:
    return UUID(int=value)


def _revision(
    *,
    source_ids: list[UUID] | None = None,
    dispositions: list[BookSourceDisposition] | None = None,
    mappings: list[BookLearningUnitMapping] | None = None,
    content_blocks: list[BookContentBlock] | None = None,
    candidates: list[BookStructuralCandidate] | None = None,
    is_current: bool = True,
    eligible_unit_ids: list[UUID] | None = None,
) -> BookRevision:
    source_inventory = source_ids or [_uuid(1)]
    report_id = _uuid(30)
    content = content_blocks or []
    root = BookStructureNode(
        id=_uuid(31),
        stable_key="book/root",
        type=BookStructureType.BOOK,
        title="Book",
        order=0,
        source_node_ids=source_inventory,
        children=[
            BookStructureNode(
                id=_uuid(32),
                stable_key="book/section",
                type=BookStructureType.SECTION,
                title="Section",
                order=0,
            )
        ],
        content_references=[
            BookContentReference(content_block_key=block.stable_key, order=index)
            for index, block in enumerate(content)
        ],
    )
    manifest = BookRevisionManifest(
        source_document_id=_uuid(40),
        source_digest="a" * 64,
        source_archive_id="archive-1",
        canonical_source_node_ids=source_inventory,
        domain_schema_version="1",
        structural_analyzer_version="1",
        assembler_version="1",
        mapping_version="1",
        normalization_version="1",
        content_transformation_version="1",
        configuration_digest="b" * 64,
        revision_fingerprint="c" * 64,
        learning_unit_mapping_digest="d" * 64,
        eligible_learning_unit_ids=(
            eligible_unit_ids if eligible_unit_ids is not None else [_uuid(60)]
        ),
        validation_report_id=report_id,
    )
    resolved_dispositions = (
        dispositions
        if dispositions is not None
        else [
            BookSourceDisposition(
                id=_uuid(100 + index),
                source_node_id=source_id,
                disposition=SourceDispositionType.INCLUDED,
                owning_structure_keys=[root.stable_key],
            )
            for index, source_id in enumerate(source_inventory)
        ]
    )
    return BookRevision(
        id=_uuid(50),
        book_id=_uuid(51),
        revision_number=1,
        revision_fingerprint="c" * 64,
        manifest=manifest,
        validation_report=BookValidationReport(id=report_id),
        is_current=is_current,
        root=root,
        content_blocks=content,
        structural_candidates=candidates or [],
        source_dispositions=resolved_dispositions,
        learning_unit_mappings=mappings if mappings is not None else [_supported_mapping()],
    )


def _assess(
    revision: BookRevision,
    *,
    processing_run_id: UUID | None = _uuid(90),
    study_plan_version_id: UUID | None = _uuid(70),
    study_plan_unit_ids: list[UUID] | None = None,
    eligible_unit_ids: list[UUID] | None = None,
    assembly_status: AssemblyStatus = AssemblyStatus.ASSEMBLED,
    publication_status: PublicationStatus = PublicationStatus.DRAFT,
) -> BookReadinessAssessment:
    eligible_ids = (
        eligible_unit_ids
        if eligible_unit_ids is not None
        else list(revision.manifest.eligible_learning_unit_ids)
    )
    plan_ids = (
        study_plan_unit_ids
        if study_plan_unit_ids is not None
        else eligible_ids if study_plan_version_id is not None else None
    )
    return validate_book_revision_readiness(
        revision,
        processing_run_id=processing_run_id,
        study_plan_version_id=study_plan_version_id,
        study_plan_unit_ids=plan_ids,
        eligible_learning_unit_ids=eligible_ids,
        assembly_status=assembly_status,
        publication_status=publication_status,
    )


def _supported_mapping(
    learning_unit_id: UUID = _uuid(60),
    structural_node_key: str = "book/root",
    status: LearningMappingStatus = LearningMappingStatus.SUPPORTED,
) -> BookLearningUnitMapping:
    return BookLearningUnitMapping(
        learning_unit_id=learning_unit_id,
        structural_node_key=structural_node_key,
        method=LearningMappingMethod.STRUCTURAL_EVIDENCE,
        evidence=[LearningMappingEvidence(kind="heading", reference="source:1")],
        status=status,
    )


def _figure(asset_status: AssetReferenceStatus) -> BookContentBlock:
    return BookContentBlock(
        stable_key="content/figure-1",
        payload=BookFigureContent(
            asset=BookAssetReference(
                asset_id="asset-1",
                source_node_id=_uuid(1),
                storage_key="images/asset-1",
                status=asset_status,
            ),
            alt_text="Diagram",
        ),
        source_node_ids=[_uuid(1)],
    )


def test_evidence_supported_current_revision_is_ready_with_aligned_diagnostics() -> None:
    revision = _revision()

    assessment = _assess(revision)

    assert assessment.book_revision_id == revision.id
    assert assessment.processing_run_id == _uuid(90)
    assert assessment.authorization_eligible
    assert assessment.study_plan_version_id == _uuid(70)
    assert assessment.readiness.learning_readiness == LearningReadinessStatus.READY
    assert assessment.readiness.structural_status == StructuralStatus.VALID
    assert assessment.readiness.source_fidelity_status == SourceFidelityStatus.VALID
    assert assessment.validation_report.id != revision.validation_report.id
    assert assessment.validation_report.status.value == "valid"
    assert assessment.readiness.diagnostics == []


def test_explicit_run_can_assess_ready_candidate_before_publication() -> None:
    candidate = _revision(is_current=False)

    assessment = _assess(candidate, processing_run_id=_uuid(93))

    assert assessment.processing_run_id == _uuid(93)
    assert assessment.readiness.learning_readiness == LearningReadinessStatus.READY
    assert assessment.authorization_eligible
    assert "REVISION_NOT_CURRENT" not in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_same_run_assessment_tuple_is_idempotent_and_different_runs_are_distinct() -> None:
    revision = _revision()
    run_one, run_two = _uuid(91), _uuid(92)

    first = _assess(revision, processing_run_id=run_one)
    same_tuple = _assess(revision, processing_run_id=run_one)
    other_run = _assess(revision, processing_run_id=run_two)

    assert first.id == same_tuple.id
    assert first.id != other_run.id
    assert same_tuple.processing_run_id == run_one
    assert other_run.processing_run_id == run_two
    assert first.unit_set_digest == same_tuple.unit_set_digest == other_run.unit_set_digest


def test_missing_run_id_is_explicitly_legacy_and_cannot_be_ready_or_authorize() -> None:
    assessment = _assess(_revision(), processing_run_id=None)

    assert assessment.processing_run_id is None
    assert assessment.legacy_non_authorizing
    assert not assessment.authorization_eligible
    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert "PROCESSING_RUN_REQUIRED" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


@pytest.mark.parametrize(
    ("disposition", "expected_code"),
    [
        (SourceDispositionType.UNRESOLVED, "SOURCE_DISPOSITION_UNRESOLVED"),
        (SourceDispositionType.NON_CONTENT, "NON_CONTENT_DISPOSITION_WITHOUT_REASON"),
    ],
)
def test_incomplete_or_invalid_source_dispositions_block_readiness(
    disposition: SourceDispositionType, expected_code: str
) -> None:
    source_disposition = BookSourceDisposition(
        source_node_id=_uuid(1),
        disposition=disposition,
        owning_structure_keys=(
            ["book/root"] if disposition == SourceDispositionType.INCLUDED else []
        ),
    )
    revision = _revision(dispositions=[source_disposition])

    assessment = _assess(revision)

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert assessment.readiness.source_fidelity_status == SourceFidelityStatus.INCOMPLETE
    assert expected_code in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_alias_to_non_included_source_blocks_readiness() -> None:
    source_ids = [_uuid(1), _uuid(2)]
    base = _revision(source_ids=source_ids)
    block = BookContentBlock(
        id=_uuid(33),
        stable_key="content/unsupported-canonical-source",
        payload=UnknownBookContent(original_type="metadata_block", original_payload={}),
        source_node_ids=[source_ids[0]],
    )
    root = base.root.model_copy(
        update={
            "source_node_ids": [source_ids[0]],
            "content_references": [
                BookContentReference(content_block_key=block.stable_key, order=0)
            ],
        },
        deep=True,
    )
    dispositions = [
        BookSourceDisposition(
            source_node_id=source_ids[0],
            disposition=SourceDispositionType.UNSUPPORTED_PRESERVED,
        ),
        BookSourceDisposition(
            source_node_id=source_ids[1],
            disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
            alias_target_source_node_id=source_ids[0],
            reason="Explicitly aliased by the source inventory.",
        ),
    ]
    revision_data = base.model_dump()
    revision_data.update(
        {
            "root": root,
            "content_blocks": [block],
            "source_dispositions": dispositions,
        }
    )
    revision = BookRevision.model_validate(revision_data)

    assessment = _assess(revision)

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert "ALIAS_TARGET_NOT_INCLUDED" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_unresolved_structural_candidate_blocks_readiness() -> None:
    candidate = BookStructuralCandidate(
        candidate_key="heading/source-1",
        proposed_type=BookStructureType.CHAPTER,
        source_node_ids=[_uuid(1)],
        heading_text="Chapter One",
    )

    assessment = _assess(_revision(candidates=[candidate]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert assessment.readiness.structural_status == StructuralStatus.DEGRADED
    assert "STRUCTURAL_CANDIDATE_UNRESOLVED" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_resolved_inferred_structural_candidate_is_readiness_valid() -> None:
    candidate = BookStructuralCandidate(
        candidate_key="heading/source-1",
        proposed_type=BookStructureType.CHAPTER,
        source_node_ids=[_uuid(1)],
        decision=BookCandidateDecision.INFERRED,
        resolved_structure_key="book/root",
    )

    assessment = _assess(
        _revision(candidates=[candidate], mappings=[_supported_mapping()])
    )

    codes = {diagnostic.code for diagnostic in assessment.readiness.diagnostics}
    assert assessment.readiness.learning_readiness == LearningReadinessStatus.READY
    assert assessment.readiness.structural_status == StructuralStatus.VALID
    assert "STRUCTURAL_CANDIDATE_INFERRED" in codes
    assert "STRUCTURAL_CANDIDATE_UNRESOLVED" not in codes


def test_ambiguous_mapping_blocks_even_when_another_mapping_is_supported() -> None:
    ambiguous = BookLearningUnitMapping(
        learning_unit_id=_uuid(61),
        structural_node_key="book/root",
        method=LearningMappingMethod.STRUCTURAL_EVIDENCE,
        evidence=[LearningMappingEvidence(kind="heading", reference="source:1")],
        status=LearningMappingStatus.AMBIGUOUS,
    )

    assessment = _assess(_revision(mappings=[_supported_mapping(), ambiguous]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert "LEARNING_UNIT_MAPPING_AMBIGUOUS" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_order_only_mapping_is_degraded_and_cannot_satisfy_readiness() -> None:
    order_only = BookLearningUnitMapping(
        learning_unit_id=_uuid(60),
        structural_node_key="book/root",
        method=LearningMappingMethod.ORDER_ONLY,
        status=LearningMappingStatus.INFERRED,
    )

    assessment = _assess(_revision(mappings=[order_only]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert assessment.readiness.structural_status == StructuralStatus.DEGRADED
    assert "ORDER_ONLY_MAPPING_DEGRADED" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_non_order_inferred_mapping_cannot_cover_an_eligible_unit() -> None:
    inferred = BookLearningUnitMapping(
        learning_unit_id=_uuid(60),
        structural_node_key="book/root",
        method=LearningMappingMethod.STRUCTURAL_EVIDENCE,
        evidence=[LearningMappingEvidence(kind="heading", reference="source:1")],
        status=LearningMappingStatus.INFERRED,
    )

    assessment = _assess(_revision(mappings=[inferred]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert "LEARNING_UNIT_MAPPING_INELIGIBLE" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }
    assert "ELIGIBLE_LEARNING_UNIT_MAPPING_MISSING" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


@pytest.mark.parametrize(
    ("asset_status", "expected_code"),
    [
        (AssetReferenceStatus.MISSING, "REQUIRED_ASSET_MISSING"),
        (AssetReferenceStatus.CORRUPT, "REQUIRED_ASSET_CORRUPT"),
    ],
)
def test_missing_or_corrupt_required_asset_blocks_readiness_and_publication(
    asset_status: AssetReferenceStatus, expected_code: str
) -> None:
    revision = _revision(
        content_blocks=[_figure(asset_status)],
    )

    assessment = _assess(revision, publication_status=PublicationStatus.PUBLISHED)

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert assessment.readiness.publication_status == PublicationStatus.DRAFT
    assert expected_code in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_unknown_preserved_content_blocks_readiness_as_unsupported() -> None:
    unknown = BookContentBlock(
        stable_key="content/unknown",
        payload=UnknownBookContent(
            original_type="vendor_widget",
            original_payload={"type": "vendor_widget", "value": "preserved"},
        ),
        source_node_ids=[_uuid(1)],
    )

    assessment = _assess(_revision(content_blocks=[unknown]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert assessment.readiness.source_fidelity_status == SourceFidelityStatus.UNSUPPORTED
    assert "UNKNOWN_CONTENT_UNSUPPORTED" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_no_eligible_learning_unit_mapping_blocks_readiness() -> None:
    assessment = _assess(_revision(mappings=[]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert "ELIGIBLE_LEARNING_UNIT_MAPPING_MISSING" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_partial_eligible_learning_unit_mapping_coverage_is_blocked() -> None:
    assessment = _assess(_revision(eligible_unit_ids=[_uuid(60), _uuid(61)]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    missing = [
        diagnostic
        for diagnostic in assessment.readiness.diagnostics
        if diagnostic.code == "ELIGIBLE_LEARNING_UNIT_MAPPING_MISSING"
    ]
    assert [diagnostic.entity_key for diagnostic in missing] == [str(_uuid(61))]


def test_many_to_many_supported_mappings_cover_the_eligible_inventory() -> None:
    mappings = [
        _supported_mapping(_uuid(60), "book/root", status=LearningMappingStatus.EXACT),
        _supported_mapping(_uuid(60), "book/section"),
        _supported_mapping(_uuid(61), "book/root"),
    ]

    assessment = _assess(
        _revision(eligible_unit_ids=[_uuid(60), _uuid(61)], mappings=mappings)
    )

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.READY
    assert assessment.validation_report.status.value == "valid"
    assert assessment.readiness.diagnostics == []


def test_absent_eligible_learning_unit_inventory_is_unavailable() -> None:
    assessment = _assess(_revision(eligible_unit_ids=[], mappings=[]), study_plan_unit_ids=[])

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.UNAVAILABLE
    assert assessment.validation_report.status.value == "unavailable"
    assert "NO_ELIGIBLE_LEARNING_UNIT_INVENTORY" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_non_current_revision_cannot_be_learning_ready() -> None:
    assessment = _assess(_revision(is_current=False), processing_run_id=None)

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert "REVISION_NOT_CURRENT" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_unverified_asset_makes_readiness_unavailable() -> None:
    assessment = _assess(_revision(content_blocks=[_figure(AssetReferenceStatus.UNVERIFIED)]))

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.UNAVAILABLE
    assert assessment.readiness.source_fidelity_status == SourceFidelityStatus.INCOMPLETE
    assert "REQUIRED_ASSET_UNVERIFIED" in {
        diagnostic.code for diagnostic in assessment.readiness.diagnostics
    }


def test_readiness_validation_does_not_mutate_input_revision() -> None:
    revision = _revision(is_current=False)
    before = revision.model_dump(mode="json")

    assessment = _assess(revision, processing_run_id=None)

    assert revision.model_dump(mode="json") == before
    assert not hasattr(revision, "readiness")
    assert assessment.book_revision_id == revision.id
    assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert assessment.validation_report.id != revision.manifest.validation_report_id
    assert len({item.id for item in assessment.readiness.diagnostics}) == len(
        assessment.readiness.diagnostics
    )


def test_study_plan_version_and_unit_multiset_are_part_of_assessment_identity() -> None:
    revision = _revision()
    first = _assess(revision, study_plan_version_id=_uuid(70))
    second = _assess(revision, study_plan_version_id=_uuid(71))
    reordered = _assess(revision, study_plan_version_id=_uuid(70), study_plan_unit_ids=[_uuid(60)])
    duplicated = _assess(
        revision,
        study_plan_version_id=_uuid(70),
        study_plan_unit_ids=[_uuid(60), _uuid(60)],
    )

    assert first.id != second.id
    assert first.unit_set_digest == second.unit_set_digest
    assert first.id == reordered.id
    assert duplicated.id != first.id
    assert duplicated.unit_set_digest != first.unit_set_digest


def test_missing_or_mismatched_study_plan_prevents_readiness() -> None:
    revision = _revision()
    missing = _assess(revision, study_plan_version_id=None)
    mismatched = _assess(revision, study_plan_unit_ids=[_uuid(61)])

    assert missing.readiness.learning_readiness == LearningReadinessStatus.UNAVAILABLE
    assert "STUDY_PLAN_UNAVAILABLE" in {
        diagnostic.code for diagnostic in missing.readiness.diagnostics
    }
    assert mismatched.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert {
        "ELIGIBLE_UNIT_MISSING_FROM_STUDY_PLAN",
        "STUDY_PLAN_UNIT_NOT_ELIGIBLE",
    }.issubset({diagnostic.code for diagnostic in mismatched.readiness.diagnostics})
