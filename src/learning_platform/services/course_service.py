"""Organization-scoped Course application use cases."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.repositories.course import CourseRepository
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
)


class CourseService:
    """Apply current LP permissions before organization-scoped Course access."""

    def __init__(self, session: AsyncSession) -> None:
        self._courses = CourseRepository(session)
        self._authorization = OrganizationAuthorizationService(session)

    async def list_courses(
        self, *, issuer: str, subject_identity: str, organization_id: UUID
    ) -> list[CourseRow]:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="course.view",
        )
        return await self._courses.list_for_organization(organization_id)

    async def get_course(
        self, *, issuer: str, subject_identity: str, organization_id: UUID, course_id: UUID
    ) -> CourseRow:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="course.view",
        )
        row = await self._courses.find_by_id_for_organization(course_id, organization_id)
        if row is None:
            raise LookupError("Course not found")
        return row

    async def create_course(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        title: str, description: str = "", number_of_credits: int = 0,
        difficulty: str = "beginner", course_subject_identity: str | None = None,
        level: str | None = None,
    ) -> CourseRow:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="course.create",
        )
        return await self._courses.create_for_organization(
            organization_id, title=title, description=description,
            number_of_credits=number_of_credits, difficulty=difficulty,
            subject=subject, level=level,
        )

    async def update_course(
        self, *, issuer: str, subject_identity: str, organization_id: UUID, course_id: UUID,
        changes: dict[str, object],
    ) -> CourseRow:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="course.update",
        )
        return await self._courses.update_for_organization(
            course_id, organization_id, changes
        )
