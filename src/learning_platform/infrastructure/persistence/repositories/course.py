"""Persistence operations for LP-owned courses."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.course import CourseRow


class CourseRepository:
    """Persist and resolve LP-owned course identities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, course_id: UUID) -> CourseRow | None:
        return await self._session.get(CourseRow, course_id)

    async def list(self) -> list[CourseRow]:
        result = await self._session.execute(select(CourseRow).order_by(CourseRow.id))
        return list(result.scalars().all())

    async def save(self, course: CourseRow) -> CourseRow:
        self._session.add(course)
        await self._session.flush()
        return course
