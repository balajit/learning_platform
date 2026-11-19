"""Document write routes: upload, process, and enrich."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.auth import get_current_user
from learning_platform.api.deps import (
    get_session,
    get_settings_dependency,
)
from learning_platform.api.schemas import DocumentProcessResponse, ErrorResponse
from learning_platform.cache import pipeline_cache
from learning_platform.config import Settings
from learning_platform.security import InvalidPathError, sanitize_filename

from learning_platform.infrastructure.persistence.models.book import BookShelfRow

from learning_platform.api.routes.documents_common import (
    authorize_persisted_document_owner,
    authorize_upload_owner,
    copy_upload_file,
    get_path_class,
    resolve_uploaded_source,
    user_subject,
    write_upload_owner_sub,
)

router = APIRouter()


class UploadResponse(BaseModel):
    """Response for the upload endpoint."""

    doc_id: UUID
    filename: str


class UploadDocumentRequest(BaseModel):
    """Pydantic request for document upload with course metadata."""

    course_name: str = Field(..., min_length=1, description="Course name")
    course_id: UUID = Field(..., description="Course identifier")


class UploadDocumentPayload(UploadDocumentRequest):
    """Combined payload including file metadata (for OpenAPI/docs)."""

    filename: str = Field(..., description="Original filename")


class ProcessRequest(BaseModel):
    """Backward-compatible request body for legacy process endpoint."""

    file_path: str


class CreateBookShelfRequest(BaseModel):
    """Request body for creating a book shelf."""

    name: str
    course_id: UUID


class BookShelfResponse(BaseModel):
    """Response for the create_book_shelf endpoint."""

    id: UUID
    name: str
    course_id: UUID


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=201,
    deprecated=True,
    summary="Upload a document file (deprecated)",
    description=(
        "Deprecated: use upload with mandatory ``course_name`` and ``course_id``. "
        "Accept a file upload with mandatory ``course_name`` and ``course_id``, "
        "store it under a new UUID, and return the ``doc_id`` to use in "
        "subsequent pipeline calls."
    ),
    responses={
        400: {"model": ErrorResponse, "description": "No filename provided"},
        422: {"description": "Validation error - missing course_name/course_id"},
    },
)
async def upload_document(
    file: UploadFile,
    course_name: str = Form(..., min_length=1, description="Course name"),
    course_id: UUID = Form(..., description="Course identifier"),
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings_dependency),
) -> UploadResponse:
    """Store the uploaded file with course metadata and return a stable doc_id (deprecated - use course fields)."""
    # Validate via Pydantic request model (ensures mandatory constraints + types)
    _validated = UploadDocumentRequest(course_name=course_name, course_id=course_id)
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    try:
        safe_filename = sanitize_filename(file.filename)
    except InvalidPathError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    doc_id = uuid4()
    owner_sub = user_subject(user)
    path_class = get_path_class()
    upload_base_dir = path_class(settings.upload_path)
    dest_dir = upload_base_dir / str(doc_id)
    await run_in_threadpool(dest_dir.mkdir, parents=True, exist_ok=True)
    await run_in_threadpool(write_upload_owner_sub, dest_dir, owner_sub)
    destination = dest_dir / safe_filename

    await run_in_threadpool(copy_upload_file, file.file, destination)

    return UploadResponse(doc_id=doc_id, filename=safe_filename)


class ProcessAcceptedResponse(BaseModel):
    """Response after a document is queued for the single-pipeline run."""

    doc_id: UUID
    process_id: UUID
    run_mode: str = "default"
    message: str = "Document queued for processing"


async def _enqueue_pipeline3(
    session: AsyncSession, doc_id: UUID, source: str
) -> UUID:
    """Create a process row for an upload-resolved file.

    Rejects when a row for the same file is already pending/processing.
    """
    from pathlib import Path

    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    repo = DocumentProcessRepository(session)
    abs_path = str(Path(source).resolve())
    active = await repo.find_active_by_abs_path(abs_path)
    if active is not None:
        raise HTTPException(
            status_code=409,
            detail="Document processing is already pending or in progress",
        )
    row = await repo.create_entry(
        source=Path(source).name,
        abs_path=abs_path,
    )
    await session.commit()
    return row.id  # type: ignore[return-value]


@router.post(
    "/{doc_id}/process",
    response_model=ProcessAcceptedResponse,
    status_code=202,
    summary="Queue a document for processing",
    description=(
        "Enqueue the file previously uploaded under *doc_id* for the full "
        "pipeline run (segment, detect, resolve, verify, structure, "
        "attach, agent enrichment). The file poller picks the row up; poll "
        "process state for completion."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Uploaded file not found"},
        409: {"model": ErrorResponse, "description": "Already pending or in progress"},
    },
)
async def process_document(
    doc_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings_dependency),
) -> ProcessAcceptedResponse:
    """Queue the full pipeline run for the file uploaded under *doc_id*."""
    path_class = get_path_class()
    upload_base_dir = path_class(settings.upload_path)
    upload_dir = upload_base_dir / str(doc_id)
    upload_dir_exists = await run_in_threadpool(upload_dir.exists)
    if not upload_dir_exists:
        raise HTTPException(status_code=404, detail=f"Uploaded file not found for {doc_id}")

    await run_in_threadpool(authorize_upload_owner, upload_dir, user)
    source_path = await run_in_threadpool(resolve_uploaded_source, upload_dir, doc_id)
    source = str(source_path)

    process_id = await _enqueue_pipeline3(session, doc_id, source)
    return ProcessAcceptedResponse(doc_id=doc_id, process_id=process_id)


@router.post(
    "/{doc_id}/enrich",
    summary="Queue enrichment for a document",
    description=(
        "Enqueue the pipeline run for a document. If the document is "
        "already processed, the cached summary is returned instead."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Document not found"},
        409: {"model": ErrorResponse, "description": "Already pending or in progress"},
    },
)
async def enrich_document(
    doc_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings_dependency),
) -> ProcessAcceptedResponse | DocumentProcessResponse:
    """Return cached result if available, otherwise queue a pipeline run."""
    await authorize_persisted_document_owner(session, doc_id, user)

    cached = pipeline_cache.get(str(doc_id))
    if cached is not None:
        return DocumentProcessResponse(
            doc_id=doc_id,
            title=cached.document.title,
            units_count=len(cached.units),
            concepts_count=len(cached.concepts.concepts),
            graph_nodes=len(cached.graph.nodes),
            graph_edges=len(cached.graph.edges),
            lessons=cached.study_plan.total_lessons,
            milestones=len(cached.study_plan.milestones),
            message="Document already processed (cached result)",
        )

    path_class = get_path_class()
    upload_base_dir = path_class(settings.upload_path)
    upload_dir = upload_base_dir / str(doc_id)
    upload_dir_exists = await run_in_threadpool(upload_dir.exists)
    if not upload_dir_exists:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")

    await run_in_threadpool(authorize_upload_owner, upload_dir, user)
    source_path = await run_in_threadpool(resolve_uploaded_source, upload_dir, doc_id)
    source = str(source_path)

    process_id = await _enqueue_pipeline3(session, doc_id, source)
    return JSONResponse(
        status_code=202,
        content={
            "doc_id": str(doc_id),
            "process_id": str(process_id),
            "run_mode": "default",
            "message": "Document queued for processing",
        },
    )


@router.post(
    "/book-shelf",
    response_model=BookShelfResponse,
    status_code=201,
    summary="Create a book shelf",
    description="Create a named shelf grouping for a course and persist it to `lp_book_shelf`.",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid input"},
    },
)
async def create_book_shelf(
    payload: CreateBookShelfRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    user: dict = Depends(get_current_user),
) -> BookShelfResponse:
    """Persist a new book shelf using ``BookShelfRow`` (table ``lp_book_shelf``)."""
    _ = user
    row = BookShelfRow(name=payload.name, course_id=payload.course_id)
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return BookShelfResponse(id=row.id, name=row.name, course_id=row.course_id)
