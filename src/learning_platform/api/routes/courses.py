"""Organization-scoped Course listing."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.authorization import require_permission
from learning_platform.api.deps import get_session
from learning_platform.authorization.service import AuthorizationContext
from learning_platform.infrastructure.persistence.repositories.course import CourseRepository

router = APIRouter()


class CourseResponse(BaseModel):
    id: UUID
    title: str
    description: str


class CoursesListResponse(BaseModel):
    courses: list[CourseResponse]
    count: int


@router.get("/", response_model=CoursesListResponse, summary="List Courses in the selected organization")
async def list_courses(
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    authorization: AuthorizationContext = Depends(require_permission("course.view")),
) -> CoursesListResponse:
    try:
        rows = await CourseRepository(session).list_for_organization(
            authorization.organization_id
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Course authority is unavailable") from exc
    courses = [
        CourseResponse(id=row.id, title=row.title, description=row.description)
        for row in rows
    ]
    return CoursesListResponse(courses=courses, count=len(courses))
