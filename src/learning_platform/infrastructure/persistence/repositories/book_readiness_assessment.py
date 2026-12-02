"""Repository for immutable Book readiness assessments."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid5

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
    BookReadinessAssessmentRow,
)
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.sequence import StudyPlanRepository
from learning_platform.models.book import (
    BookReadinessAssessment,
    BookRevisionReadiness,
    BookValidationReport,
    DiagnosticSeverity,
    LearningReadinessStatus,
    ValidationDiagnostic,
)
from learning_platform.services.book_revision_readiness import (
    BOOK_READINESS_RULES_VERSION,
    study_plan_unit_set_digest,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class BookReadinessAssessmentRepository:
    """Persist immutable readiness results without taking transaction ownership."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_key(
        self,
        processing_run_id: UUID | None,
        book_revision_id: UUID,
        study_plan_version_id: UUID | None,
        unit_set_digest: str,
        rules_version: str,
    ) -> BookReadinessAssessment | None:
        statement = select(BookReadinessAssessmentRow).where(
            BookReadinessAssessmentRow.processing_run_id == processing_run_id,
            BookReadinessAssessmentRow.book_revision_id == book_revision_id,
            BookReadinessAssessmentRow.unit_set_digest == unit_set_digest,
            BookReadinessAssessmentRow.rules_version == rules_version,
        )
        if study_plan_version_id is None:
            statement = statement.where(BookReadinessAssessmentRow.study_plan_version_id.is_(None))
        else:
            statement = statement.where(
                BookReadinessAssessmentRow.study_plan_version_id == study_plan_version_id
            )
        row = (await self._session.execute(statement)).scalars().first()
        return self._to_domain(row) if row is not None else None

    async def find_by_id(self, assessment_id: UUID) -> BookReadinessAssessment | None:
        row = await self._session.get(BookReadinessAssessmentRow, assessment_id)
        return self._to_domain(row) if row is not None else None

    async def find_run_artifact(
        self, processing_run_id: UUID
    ) -> DocumentProcessingRunArtifactRow | None:
        """Return the artifact selection belonging to one explicit run."""
        return await self._session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id
            )
        )

    async def seal_candidate_artifact(
        self,
        processing_run_id: UUID,
        *,
        document_id: UUID,
        book_id: UUID,
        book_revision_id: UUID,
        study_plan_version_id: UUID | None,
    ) -> DocumentProcessingRunArtifactRow:
        """Seal a staged run artifact with the persisted exact Book selection.

        A staged row may be completed only while its run is queued/running and
        before an assessment exists. An already sealed exact tuple is idempotent
        and can be loaded after run completion; conflicting selections are never
        rewritten.
        """
        run = await self._session.get(DocumentProcessingRunRow, processing_run_id)
        artifact = await self._session.scalar(
            select(DocumentProcessingRunArtifactRow)
            .where(DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id)
            .with_for_update()
        )
        if run is None or run.document_id != document_id or artifact is None:
            raise ValueError("ProcessingRun has no staged artifact for this document")
        if artifact.document_id != document_id:
            raise ValueError("Staged artifact belongs to a different document")
        if artifact.study_plan_version_id != study_plan_version_id:
            raise ValueError("Selected StudyPlan does not match the staged run artifact")

        existing_revision = (artifact.book_id, artifact.book_revision_id)
        if existing_revision != (None, None):
            if existing_revision != (book_id, book_revision_id):
                raise ValueError("Selected Book revision conflicts with the staged run artifact")
            return artifact

        if run.status not in {"queued", "running"}:
            raise ValueError("Only queued/running ProcessingRuns can seal an unselected artifact")
        assessed = await self._session.scalar(
            select(BookReadinessAssessmentRow.id)
            .where(BookReadinessAssessmentRow.processing_run_id == processing_run_id)
            .limit(1)
        )
        if assessed is not None:
            raise ValueError("A ProcessingRun artifact cannot change after readiness assessment")

        artifact.book_id = book_id
        artifact.book_revision_id = book_revision_id
        await self._session.flush()
        return artifact

    async def find_current_run_artifact(
        self, document_id: UUID
    ) -> DocumentProcessingRunArtifactRow | None:
        """Resolve the authoritative current pointer to its exact artifact row."""
        current = await self._session.get(DocumentCurrentRunRow, document_id)
        if current is None:
            return None
        artifact = await self.find_run_artifact(current.processing_run_id)
        if artifact is None or artifact.document_id != document_id:
            return None
        return artifact

    async def find_current_for_document(self, document_id: UUID) -> BookReadinessAssessment | None:
        """Find readiness selected by the current pointer's exact run artifact."""
        artifact = await self.find_current_run_artifact(document_id)
        if artifact is None or artifact.book_revision_id is None:
            return None
        study_plan_version_id = artifact.study_plan_version_id
        plan = (
            await StudyPlanRepository(self._session).find_by_version(study_plan_version_id)
            if study_plan_version_id is not None
            else None
        )
        if study_plan_version_id is not None and plan is None:
            return None
        study_plan_unit_ids = (
            [lesson.unit_id for lesson in plan.lessons] if plan is not None else None
        )
        digest = study_plan_unit_set_digest(study_plan_version_id, study_plan_unit_ids)
        return await self.find_by_key(
            artifact.processing_run_id,
            artifact.book_revision_id,
            study_plan_version_id,
            digest,
            BOOK_READINESS_RULES_VERSION,
        )

    async def save_assessment(
        self, assessment: BookReadinessAssessment
    ) -> BookReadinessAssessment:
        """Insert one immutable key, reusing the winner if a concurrent insert wins."""
        existing = await self.find_by_key(
            assessment.processing_run_id,
            assessment.book_revision_id,
            assessment.study_plan_version_id,
            assessment.unit_set_digest,
            assessment.rules_version,
        )
        if existing is not None:
            return existing

        if assessment.processing_run_id is None:
            if assessment.readiness.learning_readiness == LearningReadinessStatus.READY:
                raise ValueError("A READY readiness assessment requires a ProcessingRun")
        else:
            artifact = await self.find_run_artifact(assessment.processing_run_id)
            if (
                artifact is None
                or artifact.book_revision_id != assessment.book_revision_id
                or artifact.study_plan_version_id != assessment.study_plan_version_id
            ):
                raise ValueError(
                    "Readiness assessment must reference the exact ProcessingRun artifact tuple"
                )

        row = BookReadinessAssessmentRow(
            id=assessment.id,
            book_revision_id=assessment.book_revision_id,
            study_plan_version_id=assessment.study_plan_version_id,
            processing_run_id=assessment.processing_run_id,
            unit_set_digest=assessment.unit_set_digest,
            rules_version=assessment.rules_version,
            assembly_status=assessment.readiness.assembly_status.value,
            structural_status=assessment.readiness.structural_status.value,
            source_fidelity_status=assessment.readiness.source_fidelity_status.value,
            learning_readiness=assessment.readiness.learning_readiness.value,
            publication_status=assessment.readiness.publication_status.value,
            validation_report_id=assessment.validation_report.id,
            validation_report_json=assessment.validation_report.model_dump(mode="json"),
            readiness_diagnostics_json=[
                diagnostic.model_dump(mode="json")
                for diagnostic in assessment.readiness.diagnostics
            ],
            assessed_at=assessment.assessed_at,
        )
        try:
            async with self._session.begin_nested():
                self._session.add(row)
                await self._session.flush()
        except IntegrityError:
            existing = await self.find_by_key(
                assessment.processing_run_id,
                assessment.book_revision_id,
                assessment.study_plan_version_id,
                assessment.unit_set_digest,
                assessment.rules_version,
            )
            if existing is None:
                raise
            return existing
        return assessment

    @staticmethod
    def _to_domain(row: BookReadinessAssessmentRow) -> BookReadinessAssessment:
        readiness_diagnostics = [
            ValidationDiagnostic.model_validate(item)
            for item in row.readiness_diagnostics_json
        ]
        learning_readiness = row.learning_readiness
        if row.processing_run_id is None and learning_readiness == "ready":
            learning_readiness = LearningReadinessStatus.BLOCKED
            readiness_diagnostics.append(
                ValidationDiagnostic(
                    id=uuid5(row.id, "legacy-processing-run-required"),
                    code="PROCESSING_RUN_REQUIRED",
                    severity=DiagnosticSeverity.ERROR,
                    message="A legacy assessment without a ProcessingRun cannot authorize work.",
                )
            )
        return BookReadinessAssessment(
            id=row.id,
            book_revision_id=row.book_revision_id,
            processing_run_id=row.processing_run_id,
            study_plan_version_id=row.study_plan_version_id,
            unit_set_digest=row.unit_set_digest,
            rules_version=row.rules_version,
            readiness=BookRevisionReadiness(
                assembly_status=row.assembly_status,
                structural_status=row.structural_status,
                source_fidelity_status=row.source_fidelity_status,
                learning_readiness=learning_readiness,
                publication_status=row.publication_status,
                diagnostics=readiness_diagnostics,
            ),
            validation_report=BookValidationReport.model_validate(row.validation_report_json),
            assessed_at=row.assessed_at,
        )
