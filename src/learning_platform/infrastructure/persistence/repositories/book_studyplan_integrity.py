"""Repository for durable Book/Study Plan integrity readiness records."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import select

from learning_platform.infrastructure.persistence.models.book_studyplan_integrity import (
    BookStudyPlanIntegrityRow,
)

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.ext.asyncio import AsyncSession

    from learning_platform.services.book_studyplan_integrity import BookStudyPlanIntegrity


class BookStudyPlanIntegrityRepository:
    """Stores the latest non-versioned integrity result per document."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_result(
        self,
        document_id: UUID,
        result: BookStudyPlanIntegrity | None,
    ) -> BookStudyPlanIntegrityRow:
        """Replace the document's current result without committing."""
        row = await self.find_by_document(document_id)
        if row is None:
            row = BookStudyPlanIntegrityRow(document_id=document_id)
            self._session.add(row)

        if result is None:
            row.status = "unavailable"
            row.valid = False
            row.degraded_module_only = False
            row.eligible_unit_ids_json = None
            row.book_unit_ids_json = None
            row.plan_unit_ids_json = None
            row.issues_json = [{"code": "STUDY_PLAN_UNAVAILABLE"}]
        else:
            row.status = "ready" if result.valid else "blocked"
            row.valid = result.valid
            row.degraded_module_only = result.degraded_module_only
            row.eligible_unit_ids_json = [str(value) for value in result.eligible_unit_ids]
            row.book_unit_ids_json = [str(value) for value in result.book_unit_ids]
            row.plan_unit_ids_json = [str(value) for value in result.plan_unit_ids]
            row.issues_json = [issue.model_dump(mode="json") for issue in result.issues]

        await self._session.flush()
        return row

    async def find_by_document(self, document_id: UUID) -> BookStudyPlanIntegrityRow | None:
        """Return the latest integrity result for a document."""
        result = await self._session.execute(
            select(BookStudyPlanIntegrityRow).where(
                BookStudyPlanIntegrityRow.document_id == document_id
            )
        )
        return result.scalars().first()
