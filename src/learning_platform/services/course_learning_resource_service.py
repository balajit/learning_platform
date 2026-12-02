"""Internal Course association use cases; authorization is intentionally Phase 2."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.learning_resource import (
    CourseLearningResourceRow,
)
from learning_platform.infrastructure.persistence.repositories.course import CourseRepository
from learning_platform.infrastructure.persistence.repositories.course_learning_resource import (
    CourseLearningResourceRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.models.learning_resource import SourceRole


class CourseLearningResourceService:
    """Internal-only association service. Do not expose to untrusted callers in Phase 1."""

    def __init__(self, session: AsyncSession) -> None:
        self._courses = CourseRepository(session)
        self._resources = LearningResourceRepository(session)
        self._associations = CourseLearningResourceRepository(session)

    async def add_resource_to_course(
        self, *, course_id: UUID, resource_id: UUID, source_role: SourceRole,
        position: int | None, notes: str | None, actor_sub: str,
    ) -> CourseLearningResourceRow:
        if await self._courses.find_by_id(course_id) is None:
            raise LookupError("Course not found")
        resource = await self._resources.find_by_id(resource_id)
        if resource is None:
            raise LookupError("Learning Resource not found")
        return await self._associations.add(
            course_id, resource_id, source_role, position, notes, actor_sub
        )

    async def remove_resource_from_course(self, course_id: UUID, resource_id: UUID) -> bool:
        return await self._associations.remove(course_id, resource_id)
