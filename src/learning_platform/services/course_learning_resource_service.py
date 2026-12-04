"""Organization-scoped Course–Resource association use cases."""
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
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
)


class CourseLearningResourceService:
    """Enforce both authorization permissions and organization scope for associations."""

    def __init__(self, session: AsyncSession) -> None:
        self._courses = CourseRepository(session)
        self._resources = LearningResourceRepository(session)
        self._associations = CourseLearningResourceRepository(session)
        self._authorization = OrganizationAuthorizationService(session)

    async def list_resources_for_course(
        self, *, organization_id: UUID, course_id: UUID,
        issuer: str, subject_identity: str,
    ) -> list[CourseLearningResourceRow]:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="course.view",
        )
        if await self._courses.find_by_id_for_organization(course_id, organization_id) is None:
            raise LookupError("Course not found")
        return await self._associations.list_for_course_in_organization(
            course_id, organization_id
        )

    async def add_resource_to_course(
        self, *, organization_id: UUID, course_id: UUID, resource_id: UUID,
        source_role: SourceRole, position: int | None, notes: str | None,
        issuer: str, subject_identity: str,
    ) -> CourseLearningResourceRow:
        principal_id = await self._authorization.require_permissions(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permissions={"learning_resource.attach_to_course", "course.manage_resources"},
        )
        if await self._courses.find_by_id_for_organization(course_id, organization_id) is None:
            raise LookupError("Course not found")
        resource = await self._resources.find_by_id_for_organization(resource_id, organization_id)
        if resource is None:
            raise LookupError("Learning Resource not found")
        return await self._associations.add_for_organization(
            course_id, resource_id, organization_id, source_role, position, notes,
            subject_identity, principal_id,
        )

    async def remove_resource_from_course(
        self, *, organization_id: UUID, course_id: UUID, resource_id: UUID,
        issuer: str, subject_identity: str,
    ) -> bool:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="course.manage_resources",
        )
        if await self._courses.find_by_id_for_organization(course_id, organization_id) is None:
            raise LookupError("Course not found")
        if await self._resources.find_by_id_for_organization(resource_id, organization_id) is None:
            raise LookupError("Learning Resource not found")
        return await self._associations.remove_for_organization(
            course_id, resource_id, organization_id
        )

    async def update_resource_association(
        self, *, organization_id: UUID, course_id: UUID, resource_id: UUID,
        issuer: str, subject_identity: str, changes: dict[str, object],
    ) -> CourseLearningResourceRow:
        if not changes:
            raise ValueError("at least one association field is required")
        principal_id = await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="course.manage_resources",
        )
        if await self._courses.find_by_id_for_organization(course_id, organization_id) is None:
            raise LookupError("Course not found")
        if await self._resources.find_by_id_for_organization(resource_id, organization_id) is None:
            raise LookupError("Learning Resource not found")
        return await self._associations.update_for_organization(
            course_id, resource_id, organization_id, changes=changes,
            actor_sub=subject_identity, actor_principal_id=principal_id,
        )
