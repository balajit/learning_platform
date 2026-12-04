"""Organization-scoped Learning Resource metadata API."""

from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.deps import get_session, get_settings_dependency
from learning_platform.api.routes.documents_common import (
    copy_upload_file,
    get_path_class,
    resolve_uploaded_source,
    write_upload_owner_sub,
)
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.config import Settings
from learning_platform.models.learning_resource import ResourceMetadataPatch
from learning_platform.security import InvalidPathError, sanitize_filename
from learning_platform.services.learning_resource_processing_service import (
    LearningResourceProcessingService,
)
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


class LearningResourceSourceUploadResponse(BaseModel):
    resource_id: UUID
    document_id: UUID
    upload_id: UUID
    filename: str


class ResourceProcessingAcceptedResponse(BaseModel):
    resource_id: UUID
    document_id: UUID
    process_id: UUID
    processing_run_id: UUID
    operation: str
    message: str = "Resource processing queued"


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
    "/organizations/{organization_id}/{resource_id}/source",
    response_model=LearningResourceSourceUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload the immutable source for a Learning Resource",
)
async def upload_learning_resource_source(
    organization_id: UUID,
    resource_id: UUID,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
    settings: Settings = Depends(get_settings_dependency),
) -> LearningResourceSourceUploadResponse:
    service = LearningResourceService(session)
    upload_id = uuid4()
    upload_dir: Path | None = None
    preserve_upload_dir = False
    try:
        resource = await service.require_source_upload(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
        )
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        upload_size = file.size
        if upload_size is None:
            await run_in_threadpool(file.file.seek, 0, 2)
            upload_size = file.file.tell()
        await file.seek(0)
        if upload_size <= 0:
            raise HTTPException(status_code=400, detail="Uploaded source is empty")
        if upload_size > settings.max_upload_size_bytes:
            raise HTTPException(status_code=413, detail="Uploaded source exceeds the configured size limit")
        try:
            safe_filename = sanitize_filename(file.filename)
        except InvalidPathError as exc:
            raise HTTPException(status_code=400, detail="Invalid filename") from exc

        path_class = get_path_class()
        upload_dir = path_class(settings.upload_path) / str(upload_id)
        await run_in_threadpool(upload_dir.mkdir, parents=True, exist_ok=False)
        # The marker is compatibility metadata only. It is never an authorization check.
        await run_in_threadpool(write_upload_owner_sub, upload_dir, resource.owner_sub)
        destination = upload_dir / safe_filename
        await run_in_threadpool(copy_upload_file, file.file, destination)
        source_path = await run_in_threadpool(
            resolve_uploaded_source, upload_dir, upload_id
        )
        attached = await service.attach_uploaded_source(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
            source_path=str(source_path),
        )
        # Preserve the source once commit is attempted: a connection failure can
        # leave the database commit outcome ambiguous, and deleting the bytes
        # could orphan a committed CanonicalDocument reference.
        preserve_upload_dir = True
        await session.commit()
        if attached.document_id is None:
            raise RuntimeError("Resource source attachment did not persist")
        return LearningResourceSourceUploadResponse(
            resource_id=attached.id,
            document_id=attached.document_id,
            upload_id=upload_id,
            filename=safe_filename,
        )
    except OrganizationPermissionDenied as exc:
        await session.rollback()
        _raise_authorization_error(exc)
    except IntegrityError as exc:
        # A constraint violation is a deterministic transaction rejection.
        # If rollback succeeds, no committed Resource/document reference can
        # depend on these newly written bytes, so the finally block may clean
        # up the upload directory. If rollback itself fails, preservation stays
        # enabled because the database outcome is no longer established.
        try:
            await session.rollback()
        except Exception:
            preserve_upload_dir = True
            raise
        preserve_upload_dir = False
        _raise_authorization_error(exc)
    except SQLAlchemyError as exc:
        # Non-integrity database errors after COMMIT was attempted may have an
        # ambiguous outcome. Keep preserve_upload_dir=True in that case.
        await session.rollback()
        _raise_authorization_error(exc)
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception:
        await session.rollback()
        raise
    finally:
        if not preserve_upload_dir and upload_dir is not None and upload_dir.exists():
            await run_in_threadpool(shutil.rmtree, upload_dir, ignore_errors=True)


async def _enqueue_resource_operation(
    organization_id: UUID,
    resource_id: UUID,
    operation: str,
    session: AsyncSession,
    principal: AuthenticatedPrincipal,
) -> ResourceProcessingAcceptedResponse:
    try:
        row = await LearningResourceProcessingService(session).enqueue_resource_processing(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
            operation=operation,
        )
        if row.document_id is None or row.processing_run_id is None:
            raise RuntimeError("Resource enqueue did not create a durable run association")
        await session.commit()
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="A Resource processing operation is already pending or processing",
        ) from exc
    except SQLAlchemyError as exc:
        _raise_authorization_error(exc)
    return ResourceProcessingAcceptedResponse(
        resource_id=resource_id,
        document_id=row.document_id,
        process_id=row.id,
        processing_run_id=row.processing_run_id,
        operation=operation,
    )


@router.post(
    "/organizations/{organization_id}/{resource_id}/process",
    response_model=ResourceProcessingAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue initial Learning Resource processing",
)
async def process_learning_resource(
    organization_id: UUID,
    resource_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> ResourceProcessingAcceptedResponse:
    return await _enqueue_resource_operation(
        organization_id, resource_id, "initial_process", session, principal
    )


@router.post(
    "/organizations/{organization_id}/{resource_id}/reprocess",
    response_model=ResourceProcessingAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue Learning Resource reprocessing",
)
async def reprocess_learning_resource(
    organization_id: UUID,
    resource_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> ResourceProcessingAcceptedResponse:
    return await _enqueue_resource_operation(
        organization_id, resource_id, "reprocess", session, principal
    )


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
