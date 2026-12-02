"""Repository for study plans, lessons, milestones, and checkpoints."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import select

from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.models.sequence import (
    CheckpointRow,
    LessonRow,
    MilestoneRow,
    StudyPlanRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.models.sequence import (
    Checkpoint,
    CheckpointType,
    Lesson,
    LessonType,
    Milestone,
    StudyPlan,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


def _semantic_fingerprint(plan: StudyPlan) -> str:
    """Hash plan meaning without version, child, or storage identifiers."""
    lesson_units = {lesson.id: str(lesson.unit_id) for lesson in plan.lessons}

    def canonical_key(value: object) -> str:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)

    lesson_refs = {
        lesson.id: canonical_key(
            {
                **lesson.model_dump(mode="json", exclude={"id", "milestone_id"}),
                "unit_id": str(lesson.unit_id),
            }
        )
        for lesson in plan.lessons
    }
    milestone_refs = {
        milestone.id: canonical_key(
            {
                **milestone.model_dump(mode="json", exclude={"id", "lesson_ids"}),
                "lesson_refs": [lesson_refs.get(lesson_id) for lesson_id in milestone.lesson_ids],
            }
        )
        for milestone in plan.milestones
    }

    ordered_lessons = sorted(
        plan.lessons,
        key=lambda lesson: (
            lesson.order,
            canonical_key(
                {
                    **lesson.model_dump(mode="json", exclude={"id", "milestone_id"}),
                    "milestone_ref": milestone_refs.get(lesson.milestone_id),
                }
            ),
        ),
    )
    ordered_milestones = sorted(
        plan.milestones,
        key=lambda milestone: (
            milestone.order,
            canonical_key(
                {
                    **milestone.model_dump(mode="json", exclude={"id", "lesson_ids"}),
                    "lesson_refs": [
                        lesson_refs.get(lesson_id) for lesson_id in milestone.lesson_ids
                    ],
                }
            ),
        ),
    )
    ordered_checkpoints = sorted(
        plan.checkpoints,
        key=lambda checkpoint: (
            checkpoint.order,
            canonical_key(
                {
                    **checkpoint.model_dump(
                        mode="json", exclude={"id", "milestone_id", "lesson_ids"}
                    ),
                    "milestone_ref": milestone_refs.get(checkpoint.milestone_id),
                    "lesson_unit_ids": [
                        lesson_units.get(lesson_id) for lesson_id in checkpoint.lesson_ids
                    ],
                }
            ),
        ),
    )

    content = {
        "title": plan.title,
        "description": plan.description,
        "total_estimated_minutes": plan.total_estimated_minutes,
        "total_lessons": plan.total_lessons,
        "metadata": plan.metadata,
        "lessons": [
            {
                "unit_id": str(lesson.unit_id),
                "order": lesson.order,
                "title": lesson.title,
                "description": lesson.description,
                "learning_objectives": lesson.learning_objectives,
                "lesson_type": lesson.lesson_type.value,
                "difficulty": lesson.difficulty,
                "estimated_minutes": lesson.estimated_minutes,
                "milestone_ref": milestone_refs.get(lesson.milestone_id),
                "prerequisites": [str(unit_id) for unit_id in lesson.prerequisites],
                "metadata": lesson.metadata,
            }
            for lesson in ordered_lessons
        ],
        "milestones": [
            {
                "order": milestone.order,
                "title": milestone.title,
                "description": milestone.description,
                "lesson_refs": [lesson_refs.get(lesson_id) for lesson_id in milestone.lesson_ids],
                "estimated_minutes": milestone.estimated_minutes,
                "metadata": milestone.metadata,
            }
            for milestone in ordered_milestones
        ],
        "checkpoints": [
            {
                "milestone_ref": milestone_refs.get(checkpoint.milestone_id),
                "order": checkpoint.order,
                "title": checkpoint.title,
                "checkpoint_type": checkpoint.checkpoint_type.value,
                "estimated_minutes": checkpoint.estimated_minutes,
                "lesson_unit_ids": [
                    lesson_units.get(lesson_id) for lesson_id in checkpoint.lesson_ids
                ],
                "metadata": checkpoint.metadata,
            }
            for checkpoint in ordered_checkpoints
        ],
    }
    encoded = json.dumps(content, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class StudyPlanRepository(BaseRepository[StudyPlanRow]):
    """Persists and retrieves ``StudyPlan`` instances."""

    model_class = StudyPlanRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)
        self._lesson_repo = LessonRepository(session)
        self._milestone_repo = MilestoneRepository(session)
        self._checkpoint_repo = CheckpointRepository(session)

    async def save_plan(
        self,
        plan: StudyPlan,
        document_id: UUID,
        *,
        processing_run_id: UUID | None = None,
    ) -> None:
        """Append a semantic version and optionally select it for one run.

        The repository flushes changes but never commits. Run selection is
        staged atomically with the surrounding session transaction.
        """
        await self.replace_for_document(plan, document_id, processing_run_id=processing_run_id)

    async def replace_for_document(
        self,
        plan: StudyPlan,
        document_id: UUID,
        *,
        processing_run_id: UUID | None = None,
    ) -> None:
        """Append or reuse one immutable semantic version atomically."""
        await self._session.execute(
            select(CanonicalDocumentRow.id)
            .where(CanonicalDocumentRow.id == document_id)
            .with_for_update()
        )

        fingerprint = _semantic_fingerprint(plan)
        matching_version: UUID | None = None
        historical_rows = await self._session.scalars(
            select(StudyPlanRow).where(StudyPlanRow.document_id == document_id)
        )
        for historical_row in historical_rows:
            historical_plan = await self._to_domain(historical_row)
            if _semantic_fingerprint(historical_plan) == fingerprint:
                matching_version = historical_row.id
                break

        if matching_version is None:
            existing_id = await self._session.get(StudyPlanRow, plan.id)
            plan_id = plan.id if existing_id is None else uuid4()
            plan_row = StudyPlanRow(
                id=plan_id,
                document_id=document_id,
                title=plan.title,
                description=plan.description,
                total_estimated_minutes=plan.total_estimated_minutes,
                total_lessons=plan.total_lessons,
                metadata_json=plan.metadata,
                # The authoritative current selection is a run artifact, never
                # this mutable legacy marker.
                is_current=False,
            )
            await self.save(plan_row)

            milestone_storage_ids = {milestone.id: uuid4() for milestone in plan.milestones}
            milestone_rows = [
                self._milestone_repo._milestone_to_row(
                    milestone,
                    plan_id,
                    storage_id=milestone_storage_ids[milestone.id],
                )
                for milestone in plan.milestones
            ]
            lesson_rows = [
                self._lesson_repo._lesson_to_row(
                    lesson,
                    plan_id,
                    milestone_storage_ids=milestone_storage_ids,
                )
                for lesson in plan.lessons
            ]
            checkpoint_rows = [
                self._checkpoint_repo._checkpoint_to_row(
                    checkpoint,
                    plan_id,
                    milestone_storage_ids=milestone_storage_ids,
                )
                for checkpoint in plan.checkpoints
            ]

            if milestone_rows:
                await self._milestone_repo.save_all(milestone_rows)
            if lesson_rows:
                await self._lesson_repo.save_all(lesson_rows)
            if checkpoint_rows:
                await self._checkpoint_repo.save_all(checkpoint_rows)
            matching_version = plan_id

        if processing_run_id is not None:
            await self._select_plan_for_run(document_id, processing_run_id, matching_version)

    async def _select_plan_for_run(
        self, document_id: UUID, processing_run_id: UUID, plan_version_id: UUID
    ) -> None:
        run = await self._session.get(DocumentProcessingRunRow, processing_run_id)
        if run is None or run.document_id != document_id:
            raise ValueError("Processing run does not belong to this document")

        snapshot_id = await self._session.scalar(
            select(CanonicalSourceSnapshotRow.id).where(
                CanonicalSourceSnapshotRow.processing_run_id == processing_run_id,
                CanonicalSourceSnapshotRow.document_id == document_id,
            )
        )
        if snapshot_id is None:
            raise ValueError("Processing run must have a source snapshot before plan selection")
        await ProcessingRunRepository(self._session).select_artifact(
            processing_run_id,
            snapshot_id,
            study_plan_version_id=plan_version_id,
        )

    async def find_by_document(self, document_id: UUID) -> StudyPlan | None:
        """Load the plan selected by the document's published run artifact."""
        plan_row = await self._current_plan_row(document_id)
        return await self._to_domain(plan_row) if plan_row is not None else None

    async def mark_current_for_run(self, processing_run_id: UUID) -> bool:
        """Refresh legacy current markers after this run has been published.

        The run artifact remains authoritative. The compatibility markers move
        only when the document pointer already selects this run, and all writes
        remain in the caller's transaction.
        """
        run = await self._session.get(DocumentProcessingRunRow, processing_run_id)
        if run is None:
            raise ValueError(f"Processing run does not exist: {processing_run_id}")

        pointer = await self._session.scalar(
            select(DocumentCurrentRunRow)
            .where(DocumentCurrentRunRow.document_id == run.document_id)
            .with_for_update()
        )
        if pointer is None or pointer.processing_run_id != processing_run_id:
            return False

        artifact = await self._session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id
            )
        )
        if artifact is not None and artifact.document_id != run.document_id:
            raise ValueError("Processing run artifact belongs to a different document")

        selected_plan: StudyPlanRow | None = None
        if artifact is not None and artifact.study_plan_version_id is not None:
            selected_plan = await self._session.get(StudyPlanRow, artifact.study_plan_version_id)
            if selected_plan is None or selected_plan.document_id != run.document_id:
                raise ValueError(
                    "Processing run selected a StudyPlan version for another document"
                )

        plan_rows = (
            await self._session.scalars(
                select(StudyPlanRow).where(StudyPlanRow.document_id == run.document_id)
            )
        ).all()
        for plan_row in plan_rows:
            if (selected_plan is None or plan_row.id != selected_plan.id) and plan_row.is_current:
                plan_row.is_current = False
        await self._session.flush()
        if selected_plan is None:
            return True
        selected_plan.is_current = True
        await self._session.flush()
        return True

    async def find_current_for_assessment(self, document_id: UUID) -> StudyPlan | None:
        """Lock the document, then load its run-selected plan version."""
        await self._session.execute(
            select(CanonicalDocumentRow.id)
            .where(CanonicalDocumentRow.id == document_id)
            .with_for_update()
        )
        plan_row = await self._current_plan_row(document_id, lock=True)
        return await self._to_domain(plan_row) if plan_row is not None else None

    async def _current_plan_row(
        self, document_id: UUID, *, lock: bool = False
    ) -> StudyPlanRow | None:
        statement = (
            select(StudyPlanRow)
            .join(
                DocumentProcessingRunArtifactRow,
                DocumentProcessingRunArtifactRow.study_plan_version_id == StudyPlanRow.id,
            )
            .join(
                DocumentCurrentRunRow,
                DocumentCurrentRunRow.processing_run_id
                == DocumentProcessingRunArtifactRow.processing_run_id,
            )
            .where(
                DocumentCurrentRunRow.document_id == document_id,
                DocumentProcessingRunArtifactRow.document_id == document_id,
                StudyPlanRow.document_id == document_id,
            )
        )
        if lock:
            statement = statement.with_for_update()
        return await self._session.scalar(statement)

    async def find_by_version(self, study_plan_version_id: UUID) -> StudyPlan | None:
        """Load an immutable StudyPlan version regardless of current status."""
        result = await self._session.execute(
            select(StudyPlanRow).where(StudyPlanRow.id == study_plan_version_id)
        )
        plan_row = result.scalars().first()
        return await self._to_domain(plan_row) if plan_row is not None else None

    async def _to_domain(self, plan_row: StudyPlanRow) -> StudyPlan:
        milestones = await self._milestone_repo.find_by_plan(plan_row.id)
        lessons = await self._lesson_repo.find_by_plan(plan_row.id)
        checkpoints = await self._checkpoint_repo.find_by_plan(plan_row.id)

        return StudyPlan(
            id=plan_row.id,
            title=plan_row.title,
            description=plan_row.description,
            lessons=lessons,
            milestones=milestones,
            checkpoints=checkpoints,
            total_estimated_minutes=plan_row.total_estimated_minutes,
            total_lessons=plan_row.total_lessons,
            metadata=plan_row.metadata_json or {},
        )


class LessonRepository(BaseRepository[LessonRow]):
    """Persists and retrieves ``Lesson`` instances."""

    model_class = LessonRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def _save_lesson(self, lesson: Lesson, plan_id: UUID) -> UUID:
        row = self._lesson_to_row(lesson, plan_id)
        await self.save(row)
        return row.id

    @staticmethod
    def _lesson_to_row(
        lesson: Lesson,
        plan_id: UUID,
        *,
        milestone_storage_ids: dict[UUID, UUID] | None = None,
    ) -> LessonRow:
        milestone_id = lesson.milestone_id
        if milestone_id is not None and milestone_storage_ids is not None:
            if milestone_id not in milestone_storage_ids:
                raise ValueError("a StudyPlan lesson references an unknown milestone")
            milestone_id = milestone_storage_ids[milestone_id]
        return LessonRow(
            id=uuid4(),
            study_plan_id=plan_id,
            plan_item_id=lesson.id,
            milestone_id=milestone_id,
            unit_id=lesson.unit_id,
            order=lesson.order,
            title=lesson.title,
            description=lesson.description,
            lesson_type=lesson.lesson_type.value,
            difficulty=lesson.difficulty,
            estimated_minutes=lesson.estimated_minutes,
            learning_objectives_json=lesson.learning_objectives,
            prerequisites_json=[str(uid) for uid in lesson.prerequisites],
            metadata_json=lesson.metadata,
        )

    async def find_by_plan(self, plan_id: UUID) -> list[Lesson]:
        stmt = (
            select(LessonRow)
            .where(LessonRow.study_plan_id == plan_id)
            .order_by(LessonRow.order.asc(), LessonRow.id.asc())
        )
        result = await self._session.execute(stmt)
        milestone_rows = (
            (
                await self._session.execute(
                    select(MilestoneRow).where(MilestoneRow.study_plan_id == plan_id)
                )
            )
            .scalars()
            .all()
        )
        milestone_ids = {row.id: row.plan_item_id for row in milestone_rows}
        return [self._to_domain(row, milestone_ids) for row in result.scalars().all()]

    @staticmethod
    def _to_domain(row: LessonRow, milestone_ids: dict[UUID, UUID] | None = None) -> Lesson:
        milestone_id = row.milestone_id
        if milestone_id is not None and milestone_ids is not None:
            milestone_id = milestone_ids.get(milestone_id)
        return Lesson(
            id=row.plan_item_id,
            unit_id=row.unit_id,
            order=row.order,
            title=row.title,
            description=row.description,
            learning_objectives=row.learning_objectives_json or [],
            lesson_type=LessonType(row.lesson_type),
            difficulty=row.difficulty,
            estimated_minutes=row.estimated_minutes,
            milestone_id=milestone_id,
            prerequisites=[UUID(u) for u in (row.prerequisites_json or [])],
            metadata=row.metadata_json or {},
        )


class MilestoneRepository(BaseRepository[MilestoneRow]):
    """Persists and retrieves ``Milestone`` instances."""

    model_class = MilestoneRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def _save_milestone(self, milestone: Milestone, plan_id: UUID) -> UUID:
        row = self._milestone_to_row(milestone, plan_id)
        await self.save(row)
        return row.id

    @staticmethod
    def _milestone_to_row(
        milestone: Milestone, plan_id: UUID, *, storage_id: UUID | None = None
    ) -> MilestoneRow:
        return MilestoneRow(
            id=storage_id or uuid4(),
            study_plan_id=plan_id,
            plan_item_id=milestone.id,
            order=milestone.order,
            title=milestone.title,
            description=milestone.description,
            estimated_minutes=milestone.estimated_minutes,
            lesson_ids_json=[str(uid) for uid in milestone.lesson_ids],
            metadata_json=milestone.metadata,
        )

    async def find_by_plan(self, plan_id: UUID) -> list[Milestone]:
        stmt = (
            select(MilestoneRow)
            .where(MilestoneRow.study_plan_id == plan_id)
            .order_by(MilestoneRow.order.asc(), MilestoneRow.id.asc())
        )
        result = await self._session.execute(stmt)
        return [self._to_domain(r) for r in result.scalars().all()]

    @staticmethod
    def _to_domain(row: MilestoneRow) -> Milestone:
        return Milestone(
            id=row.plan_item_id,
            order=row.order,
            title=row.title,
            description=row.description,
            estimated_minutes=row.estimated_minutes,
            lesson_ids=[UUID(u) for u in (row.lesson_ids_json or [])],
            metadata=row.metadata_json or {},
        )


class CheckpointRepository(BaseRepository[CheckpointRow]):
    """Persists and retrieves ``Checkpoint`` instances."""

    model_class = CheckpointRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def _save_checkpoint(self, cp: Checkpoint, plan_id: UUID) -> UUID:
        row = self._checkpoint_to_row(cp, plan_id)
        await self.save(row)
        return row.id

    @staticmethod
    def _checkpoint_to_row(
        cp: Checkpoint,
        plan_id: UUID,
        *,
        milestone_storage_ids: dict[UUID, UUID] | None = None,
    ) -> CheckpointRow:
        milestone_id = cp.milestone_id
        if milestone_storage_ids is not None:
            if milestone_id not in milestone_storage_ids:
                raise ValueError("a StudyPlan checkpoint references an unknown milestone")
            milestone_id = milestone_storage_ids[milestone_id]
        return CheckpointRow(
            id=uuid4(),
            study_plan_id=plan_id,
            plan_item_id=cp.id,
            milestone_id=milestone_id,
            order=cp.order,
            title=cp.title,
            checkpoint_type=cp.checkpoint_type.value,
            estimated_minutes=cp.estimated_minutes,
            lesson_ids_json=[str(uid) for uid in cp.lesson_ids],
            metadata_json=cp.metadata,
        )

    async def find_by_plan(self, plan_id: UUID) -> list[Checkpoint]:
        stmt = (
            select(CheckpointRow)
            .where(CheckpointRow.study_plan_id == plan_id)
            .order_by(CheckpointRow.order.asc(), CheckpointRow.id.asc())
        )
        result = await self._session.execute(stmt)
        milestone_rows = (
            (
                await self._session.execute(
                    select(MilestoneRow).where(MilestoneRow.study_plan_id == plan_id)
                )
            )
            .scalars()
            .all()
        )
        milestone_ids = {row.id: row.plan_item_id for row in milestone_rows}
        return [self._to_domain(row, milestone_ids) for row in result.scalars().all()]

    @staticmethod
    def _to_domain(
        row: CheckpointRow, milestone_ids: dict[UUID, UUID] | None = None
    ) -> Checkpoint:
        milestone_id = row.milestone_id
        if milestone_ids is not None:
            milestone_id = milestone_ids.get(milestone_id, milestone_id)
        return Checkpoint(
            id=row.plan_item_id,
            milestone_id=milestone_id,
            order=row.order,
            title=row.title,
            checkpoint_type=CheckpointType(row.checkpoint_type),
            estimated_minutes=row.estimated_minutes,
            lesson_ids=[UUID(u) for u in (row.lesson_ids_json or [])],
            metadata=row.metadata_json or {},
        )
