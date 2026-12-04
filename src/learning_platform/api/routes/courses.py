"""Organization-scoped Course API."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.deps import get_session
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.services.course_service import CourseService
from learning_platform.services.organization_authorization_service import (
    OrganizationPermissionDenied,
)

_LOG = logging.getLogger(__name__)
router = APIRouter()


class CourseCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=512)
    description: str = Field(default="", max_length=10000)
    number_of_credits: int = Field(default=0, ge=0)
    difficulty: str = Field(default="beginner", min_length=1, max_length=32)
    subject: str | None = Field(default=None, max_length=128)
    level: str | None = Field(default=None, max_length=64)


class CourseUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=10000)
    number_of_credits: int | None = Field(default=None, ge=0)
    difficulty: str | None = Field(default=None, min_length=1, max_length=32)
    subject: str | None = Field(default=None, max_length=128)
    level: str | None = Field(default=None, max_length=64)


class CourseResponse(BaseModel):
    id: UUID
    title: str
    description: str
    number_of_credits: int
    difficulty: str
    subject: str | None
    level: str | None
    organization_id: UUID


class CoursesListResponse(BaseModel):
    courses: list[CourseResponse]
    count: int


def _raise_course_error(exc: Exception) -> None:
    if isinstance(exc, OrganizationPermissionDenied):
        raise HTTPException(status_code=403, detail="Forbidden") from exc
    if isinstance(exc, LookupError):
        raise HTTPException(status_code=404, detail="Course not found") from exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if isinstance(exc, SQLAlchemyError):
        _LOG.exception("Course persistence or authorization unavailable")
        raise HTTPException(
            status_code=503, detail="Course service is unavailable"
        ) from exc
    raise exc


def _response(row: CourseRow) -> CourseResponse:
    return CourseResponse(
        id=row.id, title=row.title, description=row.description,
        number_of_credits=row.number_of_credits, difficulty=row.difficulty,
        subject=row.subject, level=row.level, organization_id=row.organization_id,
    )


@router.post(
    "/organizations/{organization_id}",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Course in an organization",
)
async def create_course(
    organization_id: UUID,
    payload: CourseCreateRequest,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> CourseResponse:
    try:
        row = await CourseService(session).create_course(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, **payload.model_dump(),
        )
        await session.commit()
    except (OrganizationPermissionDenied, LookupError, ValueError, SQLAlchemyError) as exc:
        _raise_course_error(exc)
    return _response(row)


@router.get(
    "/organizations/{organization_id}",
    response_model=CoursesListResponse,
    summary="List Courses in an organization",
)
async def list_courses(
    organization_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> CoursesListResponse:
    try:
        rows = await CourseService(session).list_courses(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id,
        )
    except (OrganizationPermissionDenied, LookupError, ValueError, SQLAlchemyError) as exc:
        _raise_course_error(exc)
    courses = [_response(row) for row in rows]
    return CoursesListResponse(courses=courses, count=len(courses))


@router.get(
    "/organizations/{organization_id}/{course_id}",
    response_model=CourseResponse,
    summary="Get a Course in an organization",
)
async def get_course(
    organization_id: UUID,
    course_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> CourseResponse:
    try:
        row = await CourseService(session).get_course(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, course_id=course_id,
        )
    except (OrganizationPermissionDenied, LookupError, ValueError, SQLAlchemyError) as exc:
        _raise_course_error(exc)
    return _response(row)


@router.patch(
    "/organizations/{organization_id}/{course_id}",
    response_model=CourseResponse,
    summary="Update a Course in an organization",
)
async def update_course(
    organization_id: UUID,
    course_id: UUID,
    payload: CourseUpdateRequest,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> CourseResponse:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one Course field is required")
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Course fields cannot be set to null")
    try:
        row = await CourseService(session).update_course(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, course_id=course_id, changes=changes,
        )
        await session.commit()
    except (OrganizationPermissionDenied, LookupError, ValueError, SQLAlchemyError) as exc:
        _raise_course_error(exc)
    return _response(row)
