"""Read-only Course repository for Learning Resource aggregation."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository


class CourseRepository(BaseRepository[CourseRow]):
    model_class = CourseRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def find_by_id_for_organization(
        self, course_id: UUID, organization_id: UUID
    ) -> CourseRow | None:
        result = await self._session.execute(
            select(CourseRow).where(
                CourseRow.id == course_id,
                CourseRow.organization_id == organization_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_organization(self, organization_id: UUID) -> list[CourseRow]:
        result = await self._session.execute(
            select(CourseRow)
            .where(CourseRow.organization_id == organization_id)
            .order_by(CourseRow.title)
        )
        return list(result.scalars().all())

    async def create_for_organization(
        self, organization_id: UUID, *, title: str, description: str = "",
        number_of_credits: int = 0, difficulty: str = "beginner",
        subject: str | None = None, level: str | None = None,
    ) -> CourseRow:
        normalized_title = title.strip()
        if not normalized_title:
            raise ValueError("Course title must not be empty")
        if number_of_credits < 0:
            raise ValueError("number_of_credits must be non-negative")
        row = CourseRow(
            title=normalized_title, description=description,
            number_of_credits=number_of_credits, difficulty=difficulty,
            subject=subject, level=level, organization_id=organization_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def update_for_organization(
        self, course_id: UUID, organization_id: UUID, changes: dict[str, object]
    ) -> CourseRow:
        row = await self.find_by_id_for_organization(course_id, organization_id)
        if row is None:
            raise LookupError("Course not found")
        if "title" in changes:
            title = str(changes["title"]).strip()
            if not title:
                raise ValueError("Course title must not be empty")
            row.title = title
        if "description" in changes:
            row.description = str(changes["description"])
        if "number_of_credits" in changes:
            credits = int(changes["number_of_credits"])
            if credits < 0:
                raise ValueError("number_of_credits must be non-negative")
            row.number_of_credits = credits
        if "difficulty" in changes:
            row.difficulty = str(changes["difficulty"])
        if "subject" in changes:
            row.subject = changes["subject"]  # type: ignore[assignment]
        if "level" in changes:
            row.level = changes["level"]  # type: ignore[assignment]
        await self._session.flush()
        return row
