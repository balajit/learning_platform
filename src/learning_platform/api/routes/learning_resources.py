"""Organization-scoped Learning Resource metadata API."""

from __future__ import annotations

import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.deps import get_session
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.models.learning_resource import ResourceMetadataPatch
from learning_platform.services.learning_resource_service import LearningResourceService
from learning_platform.services.organization_authorization_service import (
    OrganizationPermissionDenied,
)

_LOG = logging.getLogger(__name__)
router = APIRouter()


class LearningResourceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=4000)
    subject: str | None = Field(default=None, max_length=128)
    intended_level: str | None = Field(default=None, max_length=64)
    tags: list[str] = Field(default_factory=list)
    owner_notes: str | None = Field(default=None, max_length=4000)


class LearningResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    title: str
    description: str | None
    subject: str | None
    intended_level: str | None
    tags: list[str]
    owner_notes: str | None
    created_by_principal_id: UUID | None
    created_at: datetime
    updated_at: datetime


class ResourceRevisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    revision_number: int
    document_id: UUID
    processing_run_id: UUID
    canonical_source_snapshot_id: UUID
    created_at: datetime


class ResourceRevisionsListResponse(BaseModel):
    revisions: list[ResourceRevisionResponse]
    count: int


class LearningResourcesListResponse(BaseModel):
    resources: list[LearningResourceResponse]
    count: int


def _raise_authorization_error(exc: Exception) -> None:
    if isinstance(exc, OrganizationPermissionDenied):
        raise HTTPException(status_code=403, detail="Forbidden") from exc
    if isinstance(exc, SQLAlchemyError):
        _LOG.exception("Learning Resource authorization persistence unavailable")
        raise HTTPException(
            status_code=503, detail="Authorization authority is unavailable"
        ) from exc
    raise exc


@router.post(
    "/organizations/{organization_id}",
    response_model=LearningResourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an organization Learning Resource",
)
async def create_learning_resource(
    organization_id: UUID,
    payload: LearningResourceCreateRequest,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> LearningResourceResponse:
    try:
        row = await LearningResourceService(session).create_resource_for_organization(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            **payload.model_dump(),
        )
        await session.commit()
    except (OrganizationPermissionDenied, SQLAlchemyError) as exc:
        _raise_authorization_error(exc)
    return LearningResourceResponse.model_validate(row)


@router.get(
    "/organizations/{organization_id}",
    response_model=LearningResourcesListResponse,
    summary="List organization Learning Resources",
)
async def list_learning_resources(
    organization_id: UUID,
    subject: str | None = None,
    search: str | None = Query(default=None, max_length=256),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> LearningResourcesListResponse:
    try:
        rows = await LearningResourceService(session).list_resources_for_organization(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, subject=subject, search=search,
            limit=limit, offset=offset,
        )
    except (OrganizationPermissionDenied, SQLAlchemyError) as exc:
        _raise_authorization_error(exc)
    resources = [LearningResourceResponse.model_validate(row) for row in rows]
    return LearningResourcesListResponse(resources=resources, count=len(resources))


@router.get(
    "/organizations/{organization_id}/{resource_id}",
    response_model=LearningResourceResponse,
    summary="Get an organization Learning Resource",
)
async def get_learning_resource(
    organization_id: UUID,
    resource_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> LearningResourceResponse:
    try:
        row = await LearningResourceService(session).get_resource_for_organization(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, resource_id=resource_id,
        )
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Learning Resource not found") from exc
    except SQLAlchemyError as exc:
        _raise_authorization_error(exc)
    return LearningResourceResponse.model_validate(row)


@router.patch(
    "/organizations/{organization_id}/{resource_id}",
    response_model=LearningResourceResponse,
    summary="Update Learning Resource metadata",
)
async def update_learning_resource(
    organization_id: UUID,
    resource_id: UUID,
    patch: ResourceMetadataPatch,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> LearningResourceResponse:
    try:
        row = await LearningResourceService(session).update_metadata_for_organization(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, resource_id=resource_id, patch=patch,
        )
        await session.commit()
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Learning Resource not found") from exc
    except SQLAlchemyError as exc:
        _raise_authorization_error(exc)
    return LearningResourceResponse.model_validate(row)


@router.get(
    "/organizations/{organization_id}/{resource_id}/revisions",
    response_model=ResourceRevisionsListResponse,
    summary="List Learning Resource revisions",
)
async def list_learning_resource_revisions(
    organization_id: UUID,
    resource_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> ResourceRevisionsListResponse:
    try:
        rows = await LearningResourceService(session).list_revisions_for_organization(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, resource_id=resource_id,
        )
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        _raise_authorization_error(exc)
    revisions = [ResourceRevisionResponse.model_validate(row) for row in rows]
    return ResourceRevisionsListResponse(revisions=revisions, count=len(revisions))


@router.get(
    "/organizations/{organization_id}/{resource_id}/revisions/{revision_id}",
    response_model=ResourceRevisionResponse,
    summary="Get Learning Resource revision provenance",
)
async def get_learning_resource_revision(
    organization_id: UUID,
    resource_id: UUID,
    revision_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> ResourceRevisionResponse:
    try:
        row = await LearningResourceService(session).get_revision_for_organization(
            issuer=principal.issuer, subject_identity=principal.subject,
            organization_id=organization_id, resource_id=resource_id,
            revision_id=revision_id,
        )
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        _raise_authorization_error(exc)
    return ResourceRevisionResponse.model_validate(row)
