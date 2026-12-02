"""Persistence operations for LP-owned courses."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.course import CourseRow


class CourseMappingConflictError(ValueError):
    """Raised when an external course reference belongs to another LP course."""


class CourseRepository:
    """Persist and resolve LP-owned course identities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, course_id: UUID) -> CourseRow | None:
        return await self._session.get(CourseRow, course_id)

    async def list(self) -> list[CourseRow]:
        result = await self._session.execute(select(CourseRow).order_by(CourseRow.id))
        return list(result.scalars().all())

    async def find_external(self, system: str, external_id: str) -> CourseRow | None:
        result = await self._session.execute(
            select(CourseRow).where(
                CourseRow.external_system == system,
                CourseRow.external_course_id == external_id,
            )
        )
        return result.scalar_one_or_none()

    async def save(self, course: CourseRow) -> CourseRow:
        self._session.add(course)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise CourseMappingConflictError("External course mapping already exists") from exc
        return course
