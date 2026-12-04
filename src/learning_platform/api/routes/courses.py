"""Organization-scoped Course listing route."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.authorization import require_organization_permission
from learning_platform.api.deps import get_session
from learning_platform.infrastructure.persistence.repositories.course import CourseRepository

router = APIRouter()


class CourseResponse(BaseModel):
    """Summary of a single Course."""

    id: UUID
    title: str
    description: str


class CoursesListResponse(BaseModel):
    """Organization-scoped Course list."""

    courses: list[CourseResponse]
    count: int


@router.get(
    "/organizations/{organization_id}",
    response_model=CoursesListResponse,
    summary="List Courses in an organization",
    description="Return only Courses owned by the selected organization.",
)
async def list_courses(
    organization_id: UUID,
    session: AsyncSession = Depends(get_session),
    _principal_id: UUID = Depends(require_organization_permission("course.view")),
) -> CoursesListResponse:
    """List Courses after current LP organization authorization."""
    rows = await CourseRepository(session).list_for_organization(organization_id)
    courses = [
        CourseResponse(id=row.id, title=row.title, description=row.description)
        for row in rows
    ]
    return CoursesListResponse(courses=courses, count=len(courses))
