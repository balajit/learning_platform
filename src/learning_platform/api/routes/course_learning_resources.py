"""Organization-scoped Course–Learning Resource association API."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.authorization import require_permission, require_permissions
from learning_platform.api.deps import get_session
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authorization.service import AuthorizationContext
from learning_platform.infrastructure.persistence.models.learning_resource import CourseLearningResourceRow
from learning_platform.infrastructure.persistence.repositories.course_learning_resource import CourseLearningResourceRepository
from learning_platform.models.learning_resource import SourceRole
from learning_platform.services.course_learning_resource_service import CourseLearningResourceService

router = APIRouter()


class AssociationCreateRequest(BaseModel):
    learning_resource_id: UUID
    source_role: SourceRole
    position: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=4000)


class AssociationPatchRequest(BaseModel):
    source_role: SourceRole | None = None
    position: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=4000)


class AssociationResponse(BaseModel):
    course_id: UUID
    learning_resource_id: UUID
    source_role: SourceRole
    position: int | None
    notes: str | None


class AssociationListResponse(BaseModel):
    associations: list[AssociationResponse]
    count: int


def _response(row: CourseLearningResourceRow) -> AssociationResponse:
    return AssociationResponse(
        course_id=row.course_id, learning_resource_id=row.learning_resource_id,
        source_role=SourceRole(row.source_role), position=row.position, notes=row.notes,
    )


@router.post("/{course_id}/learning-resources", response_model=AssociationResponse, status_code=201)
async def add_resource_to_course(
    course_id: UUID,
    payload: AssociationCreateRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permissions(
        "learning_resource.attach_to_course", "course.manage_resources"
    )),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> AssociationResponse:
    try:
        row = await CourseLearningResourceService(session).add_resource_to_course(
            context=context, course_id=course_id,
            resource_id=payload.learning_resource_id, source_role=payload.source_role,
            position=payload.position, notes=payload.notes, actor_sub=principal.subject,
            actor_principal_id=context.principal_id,
        )
        await session.commit()
        await session.refresh(row)
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _response(row)


@router.get("/{course_id}/learning-resources", response_model=AssociationListResponse)
async def list_course_resources(
    course_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permissions("course.view", "learning_resource.view")),
) -> AssociationListResponse:
    rows = await CourseLearningResourceRepository(session).list_for_course(
        course_id, context.organization_id
    )
    associations = [_response(row) for row in rows]
    return AssociationListResponse(associations=associations, count=len(associations))


@router.patch("/{course_id}/learning-resources/{resource_id}", response_model=AssociationResponse)
async def update_course_resource(
    course_id: UUID,
    resource_id: UUID,
    payload: AssociationPatchRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("course.manage_resources")),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> AssociationResponse:
    try:
        row = await CourseLearningResourceService(session).update_association(
            context=context, course_id=course_id,
            resource_id=resource_id, actor_sub=principal.subject,
            actor_principal_id=context.principal_id,
            source_role=payload.source_role, position=payload.position,
            position_set="position" in payload.model_fields_set,
            notes=payload.notes, notes_set="notes" in payload.model_fields_set,
        )
        await session.commit()
        await session.refresh(row)
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Course association not found") from exc
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _response(row)


@router.delete("/{course_id}/learning-resources/{resource_id}", status_code=204)
async def remove_course_resource(
    course_id: UUID,
    resource_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("course.manage_resources")),
) -> None:
    try:
        removed = await CourseLearningResourceService(session).remove_resource_from_course(
            context, course_id, resource_id
        )
        if not removed:
            await session.rollback()
            raise HTTPException(status_code=404, detail="Course association not found")
        await session.commit()
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Course not found") from exc
