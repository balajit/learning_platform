"""Persist revision-scoped Book readiness against StudyPlan identity."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING
from uuid import UUID

from learning_platform.models.source_snapshot import canonical_source_snapshot_digest
from learning_platform.services.book_revision_readiness import (
    BOOK_READINESS_RULES_VERSION,
    study_plan_unit_set_digest,
    validate_book_revision_readiness,
)
from learning_platform.services.study_plan_eligibility import select_plan_eligible_units

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from learning_platform.models.book import BookReadinessAssessment, BookRevision
    from learning_platform.models.learning_unit import LearningUnit

_LOG = logging.getLogger(__name__)


def _canonical_snapshot_digest(snapshot: object) -> str:
    return canonical_source_snapshot_digest(
        source=snapshot.source,
        source_type=snapshot.source_type,
        title=snapshot.title,
        metadata=snapshot.metadata_json or {},
        nodes=snapshot.nodes_json or [],
    )


def _snapshot_raw_source_digest(snapshot: object) -> str | None:
    metadata = getattr(snapshot, "metadata_json", None)
    extraction = metadata.get("extraction") if isinstance(metadata, dict) else None
    digest = extraction.get("source_sha256") if isinstance(extraction, dict) else None
    if not isinstance(digest, str) or len(digest) != 64:
        return None
    if any(character not in "0123456789abcdefABCDEF" for character in digest):
        return None
    return digest.lower()


def require_complete_pipeline_run(run: object) -> None:
    """Reject operationally incomplete runs before assessing content readiness.

    Content-readiness diagnostics are separate: a complete run can publish its
    exact artifacts while the resulting Book is not learning-ready.
    """
    details = getattr(run, "detail_json", None)
    outcome = details.get("pipeline_stage_outcome") if isinstance(details, dict) else None
    raw_required = outcome.get("required_artifacts") if isinstance(outcome, dict) else None
    raw_persisted = (
        outcome.get("artifact_outputs_persisted") if isinstance(outcome, dict) else None
    )
    required_artifacts = (
        set(raw_required)
        if isinstance(raw_required, list)
        and raw_required
        and all(isinstance(item, str) and item for item in raw_required)
        else set()
    )
    persisted_stages = (
        set(raw_persisted)
        if isinstance(raw_persisted, list)
        and all(isinstance(item, str) and item for item in raw_persisted)
        else set()
    )
    if (
        not isinstance(details, dict)
        or details.get("pipeline_complete") is not True
        or not isinstance(outcome, dict)
        or outcome.get("status") != "complete"
        or outcome.get("units_completed") is not True
        or not required_artifacts
        or not required_artifacts.issubset(persisted_stages)
    ):
        raise ValueError(
            "ProcessingRun is operationally incomplete and cannot enter Book readiness"
        )


def _eligible_units(units: list[LearningUnit]) -> tuple[list[LearningUnit], bool]:
    return select_plan_eligible_units(
        units,
        unit_type=lambda unit: unit.unit_type.value,
        content_bearing=_is_content_bearing,
        children=lambda unit: unit.children_ids,
    )


def _is_content_bearing(unit: LearningUnit) -> bool:
    return bool(
        unit.source_node_ids
        or unit.content_references
        or unit.definitions
        or unit.examples
        or unit.figures
        or unit.tables
        or unit.equations
        or unit.exercises
    )


async def validate_and_record_book_study_plan(
    session: AsyncSession,
    revision: BookRevision,
    units: list[LearningUnit],
    *,
    source_label: str,
    source_full: str | None = None,
    source_type: str | None = None,
    document_process_id: UUID | None = None,
    processing_run_id: UUID | None = None,
    enqueue_agent: bool = True,
) -> BookReadinessAssessment:
    """Persist/reuse an immutable Book revision and exact readiness assessment.

    StudyPlan versions and their unit-set digests are assessment inputs, not
    Book fingerprint inputs. The same Book fingerprint can therefore reuse its
    revision while a changed StudyPlan creates a new assessment. Every write
    remains in the caller-owned transaction.
    """
    from sqlalchemy import select

    from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
        BookReadinessAssessmentRow,
    )
    from learning_platform.infrastructure.persistence.models.processing_run import (
        CanonicalSourceSnapshotRow,
        DocumentProcessingRunRow,
    )
    from learning_platform.infrastructure.persistence.repositories.agent_process import (
        AgentProcessActiveConflictError,
        AgentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.book import BookRepository
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.sequence import (
        StudyPlanRepository,
    )
    from learning_platform.models.book import AssemblyStatus
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    document_id = revision.manifest.source_document_id
    plan_repository = StudyPlanRepository(session)
    assessment_repository = BookReadinessAssessmentRepository(session)
    if processing_run_id is None:
        plan = await plan_repository.find_current_for_assessment(document_id)
        artifact = None
    else:
        artifact = await assessment_repository.find_run_artifact(processing_run_id)
        run = await session.get(DocumentProcessingRunRow, processing_run_id)
        snapshot = (
            await session.get(CanonicalSourceSnapshotRow, artifact.canonical_source_snapshot_id)
            if artifact is not None
            else None
        )
        if (
            artifact is None
            or run is None
            or run.document_id != document_id
            or artifact.document_id != document_id
            or snapshot is None
            or snapshot.processing_run_id != processing_run_id
            or snapshot.document_id != document_id
            or snapshot.source_digest != _canonical_snapshot_digest(snapshot)
            or _snapshot_raw_source_digest(snapshot) != revision.manifest.source_digest.lower()
            or snapshot.source_archive_id != revision.manifest.source_archive_id
        ):
            raise ValueError(
                "Book readiness requires the explicit ProcessingRun's intact staged source "
                "artifact with matching raw-source and archive provenance"
            )
        require_complete_pipeline_run(run)
        selected_book_fields = (artifact.book_id, artifact.book_revision_id)
        if (selected_book_fields[0] is None) != (selected_book_fields[1] is None):
            raise ValueError("Staged run artifact has an incomplete Book selection")
        if selected_book_fields == (None, None):
            if run.status not in {"queued", "running"}:
                raise ValueError(
                    "Only queued/running ProcessingRuns can seal an unselected artifact"
                )
            already_assessed = await session.scalar(
                select(BookReadinessAssessmentRow.id)
                .where(BookReadinessAssessmentRow.processing_run_id == processing_run_id)
                .limit(1)
            )
            if already_assessed is not None:
                raise ValueError(
                    "A ProcessingRun artifact cannot change after readiness assessment"
                )
        plan = (
            await plan_repository.find_by_version(artifact.study_plan_version_id)
            if artifact.study_plan_version_id is not None
            else None
        )
        if artifact.study_plan_version_id is not None and plan is None:
            raise ValueError("ProcessingRun artifact references a missing StudyPlan version")
        if plan is not None and plan.id != artifact.study_plan_version_id:
            raise ValueError("Loaded StudyPlan does not match the ProcessingRun artifact")
    eligible_units, _degraded = _eligible_units(units)
    saved_revision = await BookRepository(session).save_revision(revision)
    if processing_run_id is not None:
        if artifact is None:
            raise ValueError("ProcessingRun artifact disappeared before readiness assessment")
        await assessment_repository.seal_candidate_artifact(
            processing_run_id,
            document_id=document_id,
            book_id=saved_revision.book_id,
            book_revision_id=saved_revision.id,
            study_plan_version_id=artifact.study_plan_version_id,
        )
    study_plan_version_id = plan.id if plan is not None else None
    study_plan_unit_ids = [lesson.unit_id for lesson in plan.lessons] if plan is not None else None
    unit_set_digest = study_plan_unit_set_digest(study_plan_version_id, study_plan_unit_ids)
    assessment = await assessment_repository.find_by_key(
        processing_run_id,
        saved_revision.id,
        study_plan_version_id,
        unit_set_digest,
        BOOK_READINESS_RULES_VERSION,
    )
    if assessment is None:
        assessment = validate_book_revision_readiness(
            saved_revision,
            processing_run_id=processing_run_id,
            study_plan_version_id=study_plan_version_id,
            study_plan_unit_ids=study_plan_unit_ids,
            eligible_learning_unit_ids=[unit.id for unit in eligible_units],
            assembly_status=AssemblyStatus.ASSEMBLED,
            rules_version=BOOK_READINESS_RULES_VERSION,
        )
        assessment = await assessment_repository.save_assessment(assessment)

    ready = assessment.authorization_eligible
    run_won_publication = False
    if processing_run_id is not None:
        final_artifact = await assessment_repository.find_run_artifact(processing_run_id)
        if (
            final_artifact is None
            or final_artifact.document_id != document_id
            or final_artifact.book_id != saved_revision.book_id
            or final_artifact.book_revision_id != saved_revision.id
            or final_artifact.study_plan_version_id != study_plan_version_id
            or assessment.processing_run_id != processing_run_id
            or assessment.book_revision_id != final_artifact.book_revision_id
            or assessment.study_plan_version_id != final_artifact.study_plan_version_id
        ):
            raise ValueError(
                "ProcessingRun publication requires a complete exact artifact and assessment tuple"
            )

        run_repository = ProcessingRunRepository(session)
        run = await run_repository.find_run(processing_run_id)
        if run is None or run.document_id != document_id:
            raise ValueError("ProcessingRun is missing or belongs to a different document")
        if run.status == "queued":
            await run_repository.transition_run(processing_run_id, "running")
            run.status = "running"
        if run.status == "running":
            await run_repository.transition_run(processing_run_id, "completed")
            run.status = "completed"
        if run.status == "completed":
            published = await run_repository.publish_run(document_id, processing_run_id)
            pointer = await run_repository.find_current_pointer(document_id)
            run_won_publication = (
                published
                and pointer is not None
                and pointer.processing_run_id == processing_run_id
            )
        elif run.status == "published":
            pointer = await run_repository.find_current_pointer(document_id)
            run_won_publication = (
                pointer is not None and pointer.processing_run_id == processing_run_id
            )

        if run_won_publication:
            await BookRepository(session).mark_current_revision_for_run(processing_run_id)

    current_artifact = (
        await assessment_repository.find_current_run_artifact(document_id)
        if run_won_publication
        else None
    )
    current_run_matches_assessment = (
        run_won_publication
        and current_artifact is not None
        and (
            current_artifact.processing_run_id == assessment.processing_run_id
            and current_artifact.book_revision_id == assessment.book_revision_id
            and current_artifact.study_plan_version_id == assessment.study_plan_version_id
        )
    )
    payload = {
        "book_revision_id": str(saved_revision.id),
        "processing_run_id": str(assessment.processing_run_id)
        if assessment.processing_run_id is not None
        else None,
        "study_plan_version_id": (
            str(assessment.study_plan_version_id)
            if assessment.study_plan_version_id is not None
            else None
        ),
        "readiness_assessment_id": str(assessment.id),
        "unit_set_digest": assessment.unit_set_digest,
        "learning_readiness": assessment.readiness.learning_readiness.value,
        "validation_report": assessment.validation_report.model_dump(mode="json"),
        "readiness_diagnostics": [
            diagnostic.model_dump(mode="json") for diagnostic in assessment.readiness.diagnostics
        ],
    }
    log_payload = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    (_LOG.info if ready else _LOG.warning)(
        "Book readiness assessment document_id=%s revision_id=%s assessment_id=%s status=%s",
        document_id,
        saved_revision.id,
        assessment.id,
        assessment.readiness.learning_readiness.value,
    )
    await PipelineRunRecorder().record_book_event(
        session,
        source_label=source_label,
        source_full=source_full,
        source_type=source_type,
        document_process_id=document_process_id,
        success=ready,
        output=log_payload,
        stage="book_integrity",
    )
    if ready and current_run_matches_assessment and enqueue_agent:
        try:
            await AgentProcessRepository(session).create_entry(
                document_id,
                processing_run_id=assessment.processing_run_id,
                book_revision_id=saved_revision.id,
                study_plan_version_id=assessment.study_plan_version_id,
                readiness_assessment_id=assessment.id,
                document_process_id=document_process_id,
            )
        except AgentProcessActiveConflictError as exc:
            _LOG.warning(
                "Agent job not enqueued for document_id=%s revision_id=%s: %s",
                document_id,
                saved_revision.id,
                exc,
            )
    return assessment
