"""Organization-scoped Course/Resource association application service."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.learning_resource import CourseLearningResourceRow
from learning_platform.infrastructure.persistence.repositories.course import CourseRepository
from learning_platform.infrastructure.persistence.repositories.course_learning_resource import CourseLearningResourceRepository
from learning_platform.infrastructure.persistence.repositories.learning_resource import LearningResourceRepository
from learning_platform.models.learning_resource import SourceRole


class CourseLearningResourceService:
    """Service-level scope checks plus database composite-FK integrity."""

    def __init__(self, session: AsyncSession) -> None:
        self._courses = CourseRepository(session)
        self._resources = LearningResourceRepository(session)
        self._associations = CourseLearningResourceRepository(session)

    async def add_resource_to_course(
        self, *, organization_id: UUID, course_id: UUID, resource_id: UUID,
        source_role: SourceRole, position: int | None, notes: str | None,
        actor_sub: str, actor_principal_id: UUID,
    ) -> CourseLearningResourceRow:
        if await self._courses.find_by_id_for_organization(course_id, organization_id) is None:
            raise LookupError("Course not found in organization")
        if await self._resources.find_by_id_for_organization(resource_id, organization_id) is None:
            raise LookupError("Learning Resource not found in organization")
        return await self._associations.add(
            course_id, resource_id, organization_id, source_role, position,
            notes, actor_sub, actor_principal_id,
        )

    async def update_association(
        self, *, organization_id: UUID, course_id: UUID, resource_id: UUID,
        actor_sub: str, actor_principal_id: UUID, source_role: SourceRole | None = None,
        position: int | None = None, notes: str | None = None,
    ) -> CourseLearningResourceRow:
        if await self._courses.find_by_id_for_organization(course_id, organization_id) is None:
            raise LookupError("Course not found in organization")
        return await self._associations.update(
            course_id, resource_id, organization_id, source_role=source_role,
            position=position, notes=notes, actor_sub=actor_sub,
            actor_principal_id=actor_principal_id,
        )

    async def remove_resource_from_course(
        self, organization_id: UUID, course_id: UUID, resource_id: UUID
    ) -> bool:
        if await self._courses.find_by_id_for_organization(course_id, organization_id) is None:
            raise LookupError("Course not found in organization")
        return await self._associations.remove(course_id, resource_id, organization_id)
