"""Courses routes — list available courses."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.auth import get_current_user
from learning_platform.api.deps import get_session
from learning_platform.api.routes.documents_common import user_subject
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.repositories.course import (
    CourseMappingConflictError,
    CourseRepository,
)

router = APIRouter()
logger = logging.getLogger(__name__)


# ── Response schemas ─────────────────────────────────────────────────────────


class CourseResponse(BaseModel):
    """Summary of a single course."""

    id: UUID
    title: str
    description: str
    number_of_credits: int = 0
    difficulty: str = "beginner"
    status: str = "COMING_SOON"
    owner_sub: str | None = None
    external_system: str | None = None
    external_course_id: str | None = None
    version: int = 1


class ExternalCourseRef(BaseModel):
    """Opaque identity supplied by an integrating backend."""

    system: str = Field(min_length=1, max_length=64)
    id: str = Field(min_length=1, max_length=128)


class CourseCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    description: str = ""
    number_of_credits: int = Field(default=0, ge=0)
    difficulty: str = Field(default="beginner", max_length=32)
    status: str = Field(default="COMING_SOON", max_length=32)
    external_ref: ExternalCourseRef | None = None


class CourseUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=512)
    description: str | None = None
    number_of_credits: int | None = Field(default=None, ge=0)
    difficulty: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=32)
    expected_version: int = Field(default=1, ge=1)


class CoursesListResponse(BaseModel):
    """List of courses."""

    courses: list[CourseResponse]
    count: int


# ── Endpoints ────────────────────────────────────────────────────────────────


@router.get(
    "/",
    response_model=CoursesListResponse,
    summary="List all courses",
    description="Return all available courses.",
)
async def list_courses(
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
) -> CoursesListResponse:
    """Return all courses from the database."""
    _ = user
    try:
        rows = await CourseRepository(session).list()
        courses = [_to_response(row) for row in rows]
    except Exception as exc:
        logger.exception("Failed to fetch courses")
        raise HTTPException(status_code=500, detail="Failed to fetch courses") from exc

    return CoursesListResponse(courses=courses, count=len(courses))


def _to_response(row: CourseRow | Mapping[str, object]) -> CourseResponse:
    def value(name: str, default: object = None) -> object:
        if isinstance(row, Mapping):
            return row.get(name, default)
        return getattr(row, name, default)

    return CourseResponse(
        id=value("id"),
        title=value("title", ""),
        description=value("description", ""),
        number_of_credits=value("number_of_credits", 0),
        difficulty=value("difficulty", "beginner"),
        status=value("status", "COMING_SOON"),
        owner_sub=value("owner_sub"),
        external_system=value("external_system"),
        external_course_id=value("external_course_id"),
    )


def _assert_owner(row: CourseRow, user: dict) -> None:
    if row.owner_sub is not None and row.owner_sub != user_subject(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Course access forbidden")


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreateRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
) -> CourseResponse:
    """Create an LP-owned course and optionally bind an opaque external reference."""
    repository = CourseRepository(session)
    external = payload.external_ref
    if external is not None and await repository.find_external(external.system, external.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="External course mapping already exists")
    row = CourseRow(
        title=payload.title,
        description=payload.description,
        number_of_credits=payload.number_of_credits,
        difficulty=payload.difficulty,
        status=payload.status,
        owner_sub=user_subject(user),
        external_system=external.system if external else None,
        external_course_id=external.id if external else None,
    )
    try:
        await repository.save(row)
    except CourseMappingConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="External course mapping already exists",
        ) from exc
    await session.commit()
    await session.refresh(row)
    return _to_response(row)


@router.get("/external/{system}/{external_id}", response_model=CourseResponse)
async def get_course_by_external_ref(
    system: str,
    external_id: str,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
) -> CourseResponse:
    """Resolve an opaque integrating-system course reference idempotently."""
    row = await CourseRepository(session).find_external(system, external_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    _assert_owner(row, user)
    return _to_response(row)


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
) -> CourseResponse:
    row = await CourseRepository(session).get(course_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    _assert_owner(row, user)
    return _to_response(row)


@router.put("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: UUID,
    payload: CourseUpdateRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
) -> CourseResponse:
    row = await CourseRepository(session).get(course_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    _assert_owner(row, user)
    if payload.expected_version != 1:
        raise HTTPException(status_code=status.HTTP_412_PRECONDITION_FAILED, detail="Stale course version")
    for field in ("title", "description", "number_of_credits", "difficulty", "status"):
        value = getattr(payload, field)
        if value is not None:
            setattr(row, field, value)
    await session.commit()
    await session.refresh(row)
    return _to_response(row)
