"""Organization-scoped Learning Resource metadata API; document lifecycle is Increment B."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.authorization import require_permission
from learning_platform.api.deps import get_session
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authorization.service import AuthorizationContext
from learning_platform.infrastructure.persistence.models.learning_resource import LearningResourceRow
from learning_platform.infrastructure.persistence.repositories.learning_resource import LearningResourceRepository
from learning_platform.models.learning_resource import ResourceMetadataPatch
from learning_platform.services.learning_resource_service import LearningResourceService

router = APIRouter()


class ResourceCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=4000)
    subject: str | None = Field(default=None, max_length=128)
    intended_level: str | None = Field(default=None, max_length=64)
    tags: list[str] = Field(default_factory=list)
    owner_notes: str | None = Field(default=None, max_length=4000)


class ResourceResponse(BaseModel):
    id: UUID
    organization_id: UUID
    created_by_principal_id: UUID | None
    updated_by_principal_id: UUID | None
    title: str
    description: str | None
    subject: str | None
    intended_level: str | None
    tags: list[str]
    owner_notes: str | None
    created_at: datetime
    updated_at: datetime


class ResourceListResponse(BaseModel):
    resources: list[ResourceResponse]
    count: int


def _response(row: LearningResourceRow) -> ResourceResponse:
    if row.organization_id is None:
        raise ValueError("unscoped legacy Learning Resource is quarantined")
    return ResourceResponse(
        id=row.id, organization_id=row.organization_id,
        created_by_principal_id=row.created_by_principal_id,
        updated_by_principal_id=row.updated_by_principal_id,
        title=row.title, description=row.description, subject=row.subject,
        intended_level=row.intended_level, tags=row.tags or [],
        owner_notes=row.owner_notes, created_at=row.created_at, updated_at=row.updated_at,
    )


@router.post("/", response_model=ResourceResponse, status_code=201)
async def create_resource(
    payload: ResourceCreateRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("learning_resource.create")),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> ResourceResponse:
    try:
        row = await LearningResourceService(session).create_resource(
            context=context,
            actor_sub=principal.subject, title=payload.title,
            description=payload.description, subject=payload.subject,
            intended_level=payload.intended_level, tags=payload.tags,
            owner_notes=payload.owner_notes,
        )
        await session.commit()
        await session.refresh(row)
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _response(row)


@router.get("/", response_model=ResourceListResponse)
async def list_resources(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    subject: str | None = None,
    search: str | None = None,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("learning_resource.view")),
) -> ResourceListResponse:
    rows = await LearningResourceRepository(session).list_for_organization(
        context.organization_id, subject=subject, search=search,
        limit=limit, offset=offset,
    )
    resources = [_response(row) for row in rows]
    return ResourceListResponse(resources=resources, count=len(resources))


@router.get("/{resource_id}", response_model=ResourceResponse)
async def get_resource(
    resource_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("learning_resource.view")),
) -> ResourceResponse:
    row = await LearningResourceRepository(session).find_by_id_for_organization(
        resource_id, context.organization_id
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Learning Resource not found")
    return _response(row)


@router.patch("/{resource_id}", response_model=ResourceResponse)
async def update_resource(
    resource_id: UUID,
    patch: ResourceMetadataPatch,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("learning_resource.update")),
) -> ResourceResponse:
    try:
        row = await LearningResourceService(session).update_metadata(
            context, resource_id, patch
        )
        await session.commit()
        await session.refresh(row)
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Learning Resource not found") from exc
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _response(row)
