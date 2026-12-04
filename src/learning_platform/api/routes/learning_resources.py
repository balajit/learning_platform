"""Organization-scoped Learning Resource metadata API."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Header,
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
from learning_platform.api.resource_upload_storage import (
    ResourceUploadTooLargeError,
    ResourceUploadUnsupportedTypeError,
    ResourceUploadValidationError,
    idempotency_key_sha256,
    normalize_pdf_media_type,
    promote_resource_upload,
    remove_resource_upload,
    resource_upload_id,
    stage_resource_pdf,
    validate_resource_pdf_filename,
)
from learning_platform.api.routes.documents_common import resolve_uploaded_source
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.config import Settings
from learning_platform.core.idempotency import (
    IdempotencyKeyValidationError,
    normalize_idempotency_key,
)
from learning_platform.models.learning_resource import ResourceMetadataPatch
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


class ResourceProcessingStatusResponse(BaseModel):
    resource_id: UUID
    document_id: UUID
    process_id: UUID
    processing_run_id: UUID
    operation: str
    queue_status: str
    run_status: str
    created_at: datetime
    updated_at: datetime
    retry_count: int
    max_retries: int
    last_completed_stage: str | None = None
    failed_stage: str | None = None
    error_code: str | None = None
    retryable: bool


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
    summary="Upload the immutable PDF source for a Learning Resource",
)
async def upload_learning_resource_source(
    organization_id: UUID,
    resource_id: UUID,
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
    settings: Settings = Depends(get_settings_dependency),
) -> LearningResourceSourceUploadResponse:
    service = LearningResourceService(session)
    staging_dir: Path | None = None
    final_dir: Path | None = None
    preserve_final_dir = False
    commit_attempted = False
    try:
        # Preflight avoids accepting bytes from a caller who is already denied.
        # A second check under the Resource lock is mandatory before replay/attach.
        resource = await service.require_source_upload(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
        )
        owner_sub = resource.owner_sub
        # Do not hold a database transaction/connection while streaming a
        # potentially large upload. The final locked transaction re-authorizes.
        await session.rollback()
        try:
            key = normalize_idempotency_key(idempotency_key)
            safe_filename = validate_resource_pdf_filename(file.filename)
            media_type = normalize_pdf_media_type(file.content_type)
        except ResourceUploadUnsupportedTypeError as exc:
            raise HTTPException(status_code=415, detail=str(exc)) from exc
        except (ResourceUploadValidationError, IdempotencyKeyValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        staged = await run_in_threadpool(
            stage_resource_pdf,
            file.file,
            upload_root=Path(settings.upload_path),
            filename=safe_filename,
            owner_sub=owner_sub,
            max_bytes=settings.max_upload_size_bytes,
        )
        staging_dir = staged.staging_dir
        key_digest = idempotency_key_sha256(key)
        upload_id = resource_upload_id(resource_id, key_digest)

        # This call re-checks current permissions, locks the Resource, and reads
        # its receipt. The lock remains held through filesystem promotion and commit.
        locked_resource, principal_id, receipt = await service.begin_source_upload(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
        )
        if receipt is not None:
            if receipt.idempotency_key_sha256 != key_digest:
                raise HTTPException(
                    status_code=409,
                    detail="A different upload operation already owns this Resource source",
                )
            if (
                receipt.content_sha256 != staged.content_sha256
                or receipt.filename != safe_filename
                or receipt.media_type != media_type
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Idempotency-Key was already used with a different upload",
                )
            # Materialize response values before rollback expires ORM instances.
            replay_response = LearningResourceSourceUploadResponse(
                resource_id=receipt.resource_id,
                document_id=receipt.document_id,
                upload_id=receipt.upload_id,
                filename=receipt.filename,
            )
            # End the read/lock transaction before returning the durable result.
            await session.rollback()
            return replay_response

        if locked_resource.document_id is not None:
            raise HTTPException(
                status_code=409,
                detail="A Learning Resource already has its immutable source document",
            )

        final_dir = await run_in_threadpool(
            promote_resource_upload,
            staged.staging_dir,
            upload_root=Path(settings.upload_path),
            upload_id=upload_id,
        )
        staging_dir = None
        source_path = resolve_uploaded_source(final_dir, upload_id)
        receipt = await service.complete_source_upload(
            resource=locked_resource,
            principal_id=principal_id,
            organization_id=organization_id,
            source_path=str(source_path),
            upload_id=upload_id,
            idempotency_key_sha256=key_digest,
            content_sha256=staged.content_sha256,
            filename=safe_filename,
            media_type=media_type,
        )
        response = LearningResourceSourceUploadResponse(
            resource_id=receipt.resource_id,
            document_id=receipt.document_id,
            upload_id=receipt.upload_id,
            filename=receipt.filename,
        )
        commit_attempted = True
        # A non-integrity commit failure may have committed despite a lost
        # connection. Preserve the deterministic bytes for receipt-based retry.
        preserve_final_dir = True
        await session.commit()
        return response
    except HTTPException:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        raise
    except OrganizationPermissionDenied as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        _raise_authorization_error(exc)
    except ResourceUploadTooLargeError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ResourceUploadUnsupportedTypeError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except ResourceUploadValidationError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except IntegrityError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        # Integrity failures are deterministic transaction rejection; successful
        # rollback proves the newly promoted directory is not DB-referenced.
        preserve_final_dir = False
        raise HTTPException(status_code=409, detail="Resource source upload conflict") from exc
    except LookupError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        raise HTTPException(status_code=404, detail="Learning Resource not found") from exc
    except ValueError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        raise HTTPException(
            status_code=409,
            detail="Resource source cannot be attached",
        ) from exc
    except SQLAlchemyError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        if commit_attempted:
            preserve_final_dir = True
        _LOG.exception("Learning Resource source upload persistence unavailable")
        raise HTTPException(
            status_code=503,
            detail="Resource source upload could not be confirmed",
        ) from exc
    except OSError as exc:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        if commit_attempted:
            preserve_final_dir = True
        raise HTTPException(status_code=503, detail="Unable to persist uploaded source") from exc
    except Exception:
        try:
            await session.rollback()
        except Exception:
            preserve_final_dir = final_dir is not None
            raise
        if commit_attempted:
            preserve_final_dir = True
        raise
    finally:
        if staging_dir is not None:
            await run_in_threadpool(remove_resource_upload, staging_dir)
        if final_dir is not None and not preserve_final_dir:
            await run_in_threadpool(remove_resource_upload, final_dir)


async def _enqueue_resource_operation(
    organization_id: UUID,
    resource_id: UUID,
    operation: str,
    session: AsyncSession,
    principal: AuthenticatedPrincipal,
    idempotency_key: str | None,
) -> ResourceProcessingAcceptedResponse:
    try:
        row = await LearningResourceProcessingService(session).enqueue_resource_processing(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
            operation=operation,
            idempotency_key=idempotency_key,
        )
        if row.document_id is None or row.processing_run_id is None:
            raise RuntimeError("Resource enqueue did not create a durable run association")
        await session.commit()
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IdempotencyKeyValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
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
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ResourceProcessingAcceptedResponse:
    return await _enqueue_resource_operation(
        organization_id, resource_id, "initial_process", session, principal, idempotency_key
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
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ResourceProcessingAcceptedResponse:
    return await _enqueue_resource_operation(
        organization_id, resource_id, "reprocess", session, principal, idempotency_key
    )


@router.get(
    "/organizations/{organization_id}/{resource_id}/processing/{process_id}",
    response_model=ResourceProcessingStatusResponse,
)
async def get_learning_resource_processing_status(
    organization_id: UUID,
    resource_id: UUID,
    process_id: UUID,
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> ResourceProcessingStatusResponse:
    try:
        processing_service = LearningResourceProcessingService(session)
        process, run = await processing_service.get_resource_processing(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
            process_id=process_id,
        )
        retryable = await processing_service.is_retryable_resource_processing(
            organization_id=organization_id,
            resource_id=resource_id,
            process=process,
            run=run,
        )
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Resource processing operation not found") from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=409, detail="Resource processing state is inconsistent"
        ) from exc
    except SQLAlchemyError as exc:
        _raise_authorization_error(exc)
    return ResourceProcessingStatusResponse(
        resource_id=resource_id,
        document_id=process.document_id,
        process_id=process.id,
        processing_run_id=process.processing_run_id,
        operation=process.resource_operation or "unknown",
        queue_status=process.status,
        run_status=run.status,
        created_at=process.created_at,
        updated_at=process.updated_at,
        retry_count=process.retry_count,
        max_retries=process.max_retries,
        last_completed_stage=process.last_completed_stage,
        failed_stage=process.failed_stage,
        error_code=process.error_code,
        retryable=retryable,
    )


@router.post(
    "/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
    response_model=ResourceProcessingAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_learning_resource_processing(
    organization_id: UUID,
    resource_id: UUID,
    process_id: UUID,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    session: AsyncSession = Depends(get_session),
    principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
) -> ResourceProcessingAcceptedResponse:
    try:
        row = await LearningResourceProcessingService(session).retry_resource_processing(
            issuer=principal.issuer,
            subject_identity=principal.subject,
            organization_id=organization_id,
            resource_id=resource_id,
            process_id=process_id,
            idempotency_key=idempotency_key,
        )
        await session.commit()
    except OrganizationPermissionDenied as exc:
        _raise_authorization_error(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Resource processing operation not found") from exc
    except IdempotencyKeyValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Resource processing retry conflicts with another operation") from exc
    except SQLAlchemyError as exc:
        _raise_authorization_error(exc)
    return ResourceProcessingAcceptedResponse(
        resource_id=resource_id,
        document_id=row.document_id,
        process_id=row.id,
        processing_run_id=row.processing_run_id,
        operation=row.resource_operation or "unknown",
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
