"""Pure readiness assessment for one Book revision and exact StudyPlan version."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID, uuid5

from learning_platform.models.book import (
    AssemblyStatus,
    AssetReferenceStatus,
    BookCandidateDecision,
    BookContentBlock,
    BookFigureContent,
    BookReadinessAssessment,
    BookRevision,
    BookRevisionReadiness,
    BookSourceDisposition,
    BookStructureNode,
    BookStructureType,
    BookValidationStatus,
    DiagnosticSeverity,
    LearningMappingMethod,
    LearningMappingStatus,
    LearningReadinessStatus,
    PublicationStatus,
    SourceDispositionType,
    SourceFidelityStatus,
    StructuralStatus,
    UnknownBookContent,
    ValidationDiagnostic,
)

BOOK_READINESS_RULES_VERSION = "book-readiness-v1"


def study_plan_unit_set_digest(
    study_plan_version_id: UUID | None,
    study_plan_unit_ids: list[UUID] | None,
) -> str:
    """Hash the canonical StudyPlan unit multiset, preserving duplicate IDs."""
    payload = {
        "study_plan_present": study_plan_version_id is not None,
        "unit_ids": sorted(str(unit_id) for unit_id in study_plan_unit_ids or []),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_book_revision_readiness(
    revision: BookRevision,
    *,
    processing_run_id: UUID | None = None,
    study_plan_version_id: UUID | None,
    study_plan_unit_ids: list[UUID] | None,
    eligible_learning_unit_ids: list[UUID] | None = None,
    assembly_status: AssemblyStatus = AssemblyStatus.ASSEMBLED,
    rules_version: str = BOOK_READINESS_RULES_VERSION,
    publication_status: PublicationStatus = PublicationStatus.DRAFT,
) -> BookReadinessAssessment:
    """Return an immutable assessment without mutating the semantic revision.

    READY requires an explicit ProcessingRun identity, an assembled/current
    revision, valid source and structure, complete evidence-backed mapping
    coverage, and exact equality between the eligible LearningUnit inventory
    and the pinned StudyPlan unit multiset. Calls without a run ID produce
    legacy/non-authorizing assessments and can never be READY.
    """
    unit_set_digest = study_plan_unit_set_digest(study_plan_version_id, study_plan_unit_ids)
    assessment_id = uuid5(
        revision.id,
        f"readiness-assessment:{processing_run_id or 'legacy-no-processing-run'}:"
        f"{study_plan_version_id or 'no-plan'}:"
        f"{unit_set_digest}:{rules_version}",
    )
    diagnostics: list[ValidationDiagnostic] = []
    blocked = False
    unavailable = False
    structural_invalid = False
    structural_degraded = False
    fidelity_incomplete = False
    fidelity_unsupported = False

    def add(
        code: str,
        message: str,
        *,
        entity_key: str | None = None,
        severity: DiagnosticSeverity = DiagnosticSeverity.ERROR,
        details: dict[str, Any] | None = None,
        blocks: bool = True,
    ) -> None:
        nonlocal blocked
        diagnostics.append(
            ValidationDiagnostic(
                id=uuid5(
                    assessment_id,
                    f"readiness:{len(diagnostics)}:{code}:{entity_key or ''}",
                ),
                code=code,
                severity=severity,
                message=message,
                entity_key=entity_key,
                details=details or {},
            )
        )
        blocked = blocked or blocks

    if processing_run_id is None:
        add(
            "PROCESSING_RUN_REQUIRED",
            "A newly assessed READY result requires an explicit ProcessingRun identity.",
        )

    manifest_source_ids = set(revision.manifest.canonical_source_node_ids)
    disposition_by_source: dict[UUID, BookSourceDisposition] = {}
    for disposition in revision.source_dispositions:
        if disposition.source_node_id in disposition_by_source:
            add(
                "DUPLICATE_SOURCE_DISPOSITION",
                "A canonical source node has more than one primary disposition.",
                entity_key=str(disposition.source_node_id),
            )
            structural_invalid = True
            fidelity_incomplete = True
        disposition_by_source[disposition.source_node_id] = disposition

    missing_dispositions = manifest_source_ids - set(disposition_by_source)
    extra_dispositions = set(disposition_by_source) - manifest_source_ids
    for source_id in sorted(missing_dispositions, key=str):
        add(
            "SOURCE_DISPOSITION_MISSING",
            "A canonical source node has no disposition.",
            entity_key=str(source_id),
        )
        structural_invalid = True
        fidelity_incomplete = True
    for source_id in sorted(extra_dispositions, key=str):
        add(
            "SOURCE_DISPOSITION_OUTSIDE_MANIFEST",
            "A disposition references a source node outside the revision manifest.",
            entity_key=str(source_id),
        )
        structural_invalid = True
        fidelity_incomplete = True

    represented_source_ids = _represented_source_ids(revision.root, revision.content_blocks)
    for source_id, disposition in disposition_by_source.items():
        if source_id not in manifest_source_ids:
            continue
        if disposition.disposition == SourceDispositionType.UNRESOLVED:
            add(
                "SOURCE_DISPOSITION_UNRESOLVED",
                "A canonical source node has unresolved disposition.",
                entity_key=str(source_id),
            )
            structural_degraded = True
            fidelity_incomplete = True
        elif disposition.disposition == SourceDispositionType.UNSUPPORTED_PRESERVED:
            add(
                "SOURCE_DISPOSITION_UNSUPPORTED",
                "A preserved source node does not have a supported semantic representation.",
                entity_key=str(source_id),
            )
            fidelity_unsupported = True
        elif disposition.disposition == SourceDispositionType.NON_CONTENT and not (
            disposition.reason and disposition.reason.strip()
        ):
            add(
                "NON_CONTENT_DISPOSITION_WITHOUT_REASON",
                "A non-content source disposition requires an explicit reason.",
                entity_key=str(source_id),
            )
            structural_invalid = True
            fidelity_incomplete = True
        elif disposition.disposition == SourceDispositionType.INCLUDED:
            if source_id not in represented_source_ids:
                add(
                    "INCLUDED_SOURCE_NOT_REPRESENTED",
                    "An included source node is not represented by structure or content.",
                    entity_key=str(source_id),
                )
                structural_invalid = True
                fidelity_incomplete = True

    for source_id, disposition in disposition_by_source.items():
        target_id = disposition.alias_target_source_node_id
        if (
            source_id in manifest_source_ids
            and target_id is not None
            and disposition_by_source.get(target_id) is not None
            and disposition_by_source[target_id].disposition != SourceDispositionType.INCLUDED
        ):
            add(
                "ALIAS_TARGET_NOT_INCLUDED",
                "A duplicate or alias disposition must target an included source node.",
                entity_key=str(source_id),
                details={"alias_target_source_node_id": str(target_id)},
            )
            structural_invalid = True
            fidelity_incomplete = True

    for candidate in revision.structural_candidates:
        if candidate.decision == BookCandidateDecision.UNRESOLVED:
            add(
                "STRUCTURAL_CANDIDATE_UNRESOLVED",
                "A structural candidate has no resolved structural disposition.",
                entity_key=candidate.candidate_key,
                details={"decision": candidate.decision.value},
            )
            structural_degraded = True
        elif candidate.decision == BookCandidateDecision.INFERRED:
            add(
                "STRUCTURAL_CANDIDATE_INFERRED",
                "An evidence-supported inferred structural boundary was materialized.",
                entity_key=candidate.candidate_key,
                severity=DiagnosticSeverity.WARNING,
                details={
                    "decision": candidate.decision.value,
                    "resolved_structure_key": candidate.resolved_structure_key,
                },
                blocks=False,
            )

    structure_nodes = list(_walk_structure(revision.root))
    if any(node.type == BookStructureType.UNSTRUCTURED_CONTENT for node in structure_nodes):
        add(
            "UNSTRUCTURED_CONTENT_PRESENT",
            "The revision contains content without a resolved structural placement.",
            severity=DiagnosticSeverity.WARNING,
        )
        structural_degraded = True

    eligible_unit_ids = set(
        revision.manifest.eligible_learning_unit_ids
        if eligible_learning_unit_ids is None
        else eligible_learning_unit_ids
    )
    manifest_eligible_unit_ids = set(revision.manifest.eligible_learning_unit_ids)
    for missing_id in sorted(eligible_unit_ids - manifest_eligible_unit_ids, key=str):
        add(
            "ELIGIBLE_INVENTORY_MISSING_FROM_REVISION",
            "An eligible LearningUnit from the complete inventory is absent from the Book revision.",
            entity_key=str(missing_id),
        )
    for extra_id in sorted(manifest_eligible_unit_ids - eligible_unit_ids, key=str):
        add(
            "REVISION_INVENTORY_HAS_INELIGIBLE_UNIT",
            "The Book revision inventory contains a unit outside the current eligible inventory.",
            entity_key=str(extra_id),
        )
    mapped_eligible_unit_ids: set[UUID] = set()
    if not eligible_unit_ids:
        add(
            "NO_ELIGIBLE_LEARNING_UNIT_INVENTORY",
            "Learning readiness is unavailable without an eligible LearningUnit inventory.",
            severity=DiagnosticSeverity.WARNING,
            blocks=False,
        )
        unavailable = True

    if study_plan_version_id is None:
        if study_plan_unit_ids is not None:
            raise ValueError("a missing StudyPlan version cannot provide unit IDs")
        add(
            "STUDY_PLAN_UNAVAILABLE",
            "StudyPlan data is unavailable; learning readiness cannot be established.",
            entity_key="study-plan",
            severity=DiagnosticSeverity.WARNING,
            blocks=False,
        )
        unavailable = True
    else:
        if study_plan_unit_ids is None:
            raise ValueError("an exact StudyPlan version requires its unit ID inventory")
        plan_ids = list(study_plan_unit_ids)
        plan_id_set = set(plan_ids)
        for duplicate_id in sorted(
            (unit_id for unit_id, count in _count_ids(plan_ids).items() if count > 1), key=str
        ):
            add(
                "DUPLICATE_STUDY_PLAN_UNIT",
                "A StudyPlan version maps the same LearningUnit more than once.",
                entity_key=str(duplicate_id),
            )
        for missing_id in sorted(eligible_unit_ids - plan_id_set, key=str):
            add(
                "ELIGIBLE_UNIT_MISSING_FROM_STUDY_PLAN",
                "An eligible LearningUnit is missing from the exact StudyPlan version.",
                entity_key=str(missing_id),
            )
        for extra_id in sorted(plan_id_set - eligible_unit_ids, key=str):
            add(
                "STUDY_PLAN_UNIT_NOT_ELIGIBLE",
                "The StudyPlan version contains a unit outside the eligible LearningUnit inventory.",
                entity_key=str(extra_id),
            )

    for mapping in revision.learning_unit_mappings:
        if mapping.eligible_for_learning_readiness:
            if mapping.learning_unit_id in eligible_unit_ids:
                mapped_eligible_unit_ids.add(mapping.learning_unit_id)
            continue
        if mapping.method == LearningMappingMethod.ORDER_ONLY:
            add(
                "ORDER_ONLY_MAPPING_DEGRADED",
                "An order-only mapping is presentation-only and cannot establish learning readiness.",
                entity_key=str(mapping.learning_unit_id),
                severity=DiagnosticSeverity.WARNING,
            )
            structural_degraded = True
        else:
            add(
                "LEARNING_UNIT_MAPPING_INELIGIBLE",
                "A LearningUnit mapping lacks supported status or evidence.",
                entity_key=str(mapping.learning_unit_id),
                details={"status": mapping.status.value, "method": mapping.method.value},
            )
        if mapping.status == LearningMappingStatus.AMBIGUOUS:
            add(
                "LEARNING_UNIT_MAPPING_AMBIGUOUS",
                "An ambiguous LearningUnit mapping prevents readiness.",
                entity_key=str(mapping.learning_unit_id),
            )

    missing_eligible_unit_ids = eligible_unit_ids - mapped_eligible_unit_ids
    for learning_unit_id in sorted(missing_eligible_unit_ids, key=str):
        add(
            "ELIGIBLE_LEARNING_UNIT_MAPPING_MISSING",
            "An eligible LearningUnit lacks an evidence-supported exact or supported mapping.",
            entity_key=str(learning_unit_id),
        )

    for content in revision.content_blocks:
        if isinstance(content.payload, UnknownBookContent):
            add(
                "UNKNOWN_CONTENT_UNSUPPORTED",
                "Unknown preserved content cannot satisfy learning readiness.",
                entity_key=content.stable_key,
                details={"original_type": content.payload.original_type},
            )
            fidelity_unsupported = True
        if not isinstance(content.payload, BookFigureContent):
            continue
        asset = content.payload.asset
        if asset.status == AssetReferenceStatus.MISSING:
            add(
                "REQUIRED_ASSET_MISSING",
                "A required content asset is missing and blocks publication.",
                entity_key=content.stable_key,
                details={"asset_id": asset.asset_id},
            )
            fidelity_incomplete = True
        elif asset.status == AssetReferenceStatus.CORRUPT:
            add(
                "REQUIRED_ASSET_CORRUPT",
                "A required content asset is corrupt and blocks publication.",
                entity_key=content.stable_key,
                details={"asset_id": asset.asset_id},
            )
            fidelity_incomplete = True
        elif asset.status == AssetReferenceStatus.UNVERIFIED:
            add(
                "REQUIRED_ASSET_UNVERIFIED",
                "A required content asset has not been verified.",
                entity_key=content.stable_key,
                severity=DiagnosticSeverity.WARNING,
                details={"asset_id": asset.asset_id},
                blocks=False,
            )
            unavailable = True
            fidelity_incomplete = True

    if not revision.is_current and processing_run_id is None:
        add(
            "REVISION_NOT_CURRENT",
            "A revision without ProcessingRun provenance must already be current.",
        )

    if assembly_status != AssemblyStatus.ASSEMBLED:
        if assembly_status == AssemblyStatus.FAILED:
            add("ASSEMBLY_FAILED", "A failed assembly cannot be learning-ready.")
        else:
            add(
                "ASSEMBLY_INCOMPLETE",
                "Readiness cannot be evaluated until assembly is complete.",
                severity=DiagnosticSeverity.WARNING,
                blocks=False,
            )
            unavailable = True

    for report_diagnostic in revision.validation_report.diagnostics:
        if report_diagnostic.severity == DiagnosticSeverity.ERROR:
            add(
                "VALIDATION_REPORT_HAS_ERRORS",
                "The revision validation report contains error diagnostics.",
                entity_key=str(report_diagnostic.id),
                details={"diagnostic_code": report_diagnostic.code},
            )

    if structural_invalid:
        structural_status = StructuralStatus.INVALID
    elif structural_degraded:
        structural_status = StructuralStatus.DEGRADED
    else:
        structural_status = StructuralStatus.VALID

    if fidelity_unsupported:
        fidelity_status = SourceFidelityStatus.UNSUPPORTED
    elif fidelity_incomplete:
        fidelity_status = SourceFidelityStatus.INCOMPLETE
    else:
        fidelity_status = SourceFidelityStatus.VALID

    if not eligible_unit_ids:
        learning_status = LearningReadinessStatus.UNAVAILABLE
        validation_status = (
            BookValidationStatus.INVALID if blocked else BookValidationStatus.UNAVAILABLE
        )
    elif blocked:
        learning_status = LearningReadinessStatus.BLOCKED
        validation_status = BookValidationStatus.INVALID
    elif unavailable:
        learning_status = LearningReadinessStatus.UNAVAILABLE
        validation_status = BookValidationStatus.UNAVAILABLE
    else:
        learning_status = LearningReadinessStatus.READY
        validation_status = BookValidationStatus.VALID

    readiness = BookRevisionReadiness(
        assembly_status=assembly_status,
        structural_status=structural_status,
        source_fidelity_status=fidelity_status,
        learning_readiness=learning_status,
        publication_status=(
            PublicationStatus.DRAFT
            if learning_status != LearningReadinessStatus.READY
            and publication_status == PublicationStatus.PUBLISHED
            else publication_status
        ),
        diagnostics=diagnostics,
    )
    report_id = uuid5(assessment_id, "validation-report")
    report_diagnostics = [
        diagnostic.model_copy(update={"id": uuid5(assessment_id, f"report:{index}")})
        for index, diagnostic in enumerate([*revision.validation_report.diagnostics, *diagnostics])
    ]
    validation_report = revision.validation_report.model_copy(
        update={
            "id": report_id,
            "status": validation_status,
            "diagnostics": report_diagnostics,
        }
    )
    return BookReadinessAssessment(
        id=assessment_id,
        book_revision_id=revision.id,
        processing_run_id=processing_run_id,
        study_plan_version_id=study_plan_version_id,
        unit_set_digest=unit_set_digest,
        rules_version=rules_version,
        readiness=readiness,
        validation_report=validation_report,
    )


def _walk_structure(root: BookStructureNode) -> list[BookStructureNode]:
    return [root, *(node for child in root.children for node in _walk_structure(child))]


def _count_ids(unit_ids: list[UUID]) -> dict[UUID, int]:
    counts: dict[UUID, int] = {}
    for unit_id in unit_ids:
        counts[unit_id] = counts.get(unit_id, 0) + 1
    return counts


def _represented_source_ids(
    root: BookStructureNode, content_blocks: list[BookContentBlock]
) -> set[UUID]:
    source_ids = {
        source_id for node in _walk_structure(root) for source_id in node.source_node_ids
    }
    for content in content_blocks:
        source_ids.update(content.source_node_ids)
    return source_ids
