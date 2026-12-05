"""Fail-closed Resource processing identity checks at poller boundaries."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.core.source_identity import document_id_for_path
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import DocumentProcessRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    ResourceSourceUploadRow,
)
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.poller import FilePoller


@pytest.fixture
async def processing_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        await engine.dispose()


async def _create_resource_attempt(session, tmp_path: Path):
    source = (tmp_path / "resource.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 resource poller identity")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    organization_id = uuid4()
    principal_id = uuid4()
    owner_sub = "resource-poller-owner"
    document_id = document_id_for_path(str(source))
    session.add_all(
        [
            OrganizationRow(
                id=organization_id,
                slug=f"resource-poller-{organization_id.hex[:10]}",
                name="Resource poller test",
                status="active",
            ),
            PrincipalRow(id=principal_id, status="active"),
            CanonicalDocumentRow(
                id=document_id,
                source=str(source),
                title=source.name,
                owner_sub=owner_sub,
                metadata_json={},
                nodes_json=[],
            ),
        ]
    )
    await session.flush()
    resource = await LearningResourceRepository(session).create(
        owner_sub=owner_sub,
        title="Resource poller test",
        organization_id=organization_id,
        created_by_principal_id=principal_id,
    )
    await LearningResourceRepository(session).attach_document_for_organization(
        resource.id, organization_id, document_id
    )
    receipt_id = uuid4()
    session.add(
        ResourceSourceUploadRow(
            id=receipt_id,
            resource_id=resource.id,
            organization_id=organization_id,
            document_id=document_id,
            upload_id=uuid4(),
            idempotency_key_sha256="1" * 64,
            content_sha256=digest,
            filename=source.name,
            media_type="application/pdf",
            created_by_principal_id=principal_id,
        )
    )
    await session.flush()
    request_fingerprint = hashlib.sha256(
        json.dumps(
            {"operation": "initial_process", "document_id": str(document_id)},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    process = await DocumentProcessRepository(session).create_entry(
        source=source.name,
        abs_path=str(source),
        document_id=document_id,
        resource_id=resource.id,
        organization_id=organization_id,
        resource_operation="initial_process",
        idempotency_key_sha256="2" * 64,
        request_fingerprint_sha256=request_fingerprint,
        provenance_json={
            "operation_type": "learning_resource",
            "resource_operation": "initial_process",
            "resource_id": str(resource.id),
            "organization_id": str(organization_id),
            "initiating_principal_id": str(principal_id),
            "initiating_issuer": "https://identity.example.test",
            "initiating_subject": owner_sub,
            "source_integrity": {
                "policy": "receipt_sha256",
                "receipt_id": str(receipt_id),
                "expected_sha256": digest,
            },
        },
    )
    await session.flush()
    return process, resource, receipt_id


@pytest.mark.asyncio
async def test_resource_poller_recognizes_valid_typed_run_and_receipt(processing_db, tmp_path):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        await session.commit()
        poller = FilePoller(str(tmp_path), processing_db, service=object())
        assert await poller._reconcile_resource_processing_row(session, process) is False


@pytest.mark.asyncio
async def test_resource_typed_queue_row_without_resource_run_marker_fails_closed(
    processing_db, tmp_path
):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        run.provenance_json = {}
        await session.commit()

        poller = FilePoller(str(tmp_path), processing_db, service=object())
        with pytest.raises(ValueError, match="typed identity has no Resource run provenance"):
            await poller._reconcile_resource_processing_row(session, process)


@pytest.mark.asyncio
async def test_resource_poller_rejects_run_queue_correlation_mismatch(processing_db, tmp_path):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        run.provenance_json = {
            **run.provenance_json,
            "document_process_id": str(uuid4()),
        }
        await session.commit()

        poller = FilePoller(str(tmp_path), processing_db, service=object())
        with pytest.raises(ValueError, match="queue correlation"):
            await poller._reconcile_resource_processing_row(session, process)


@pytest.mark.asyncio
async def test_resource_poller_rejects_receipt_bound_to_another_document(processing_db, tmp_path):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)

        # A receipt's composite FK intentionally prevents rebinding its
        # document_id to an unrelated document on the same Resource. Model
        # corrupted/mismatched provenance instead: point this run at a real,
        # independently valid receipt belonging to another Resource/document.
        other_source_dir = tmp_path / "other-resource"
        other_source_dir.mkdir()
        _other_process, _other_resource, other_receipt_id = (
            await _create_resource_attempt(session, other_source_dir)
        )
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        run.provenance_json = {
            **run.provenance_json,
            "source_integrity": {
                **run.provenance_json["source_integrity"],
                "receipt_id": str(other_receipt_id),
            },
        }
        await session.flush()

        poller = FilePoller(str(tmp_path), processing_db, service=object())
        with pytest.raises(ValueError, match="source receipt does not match"):
            await poller._reconcile_resource_processing_row(session, process)


@pytest.mark.asyncio
async def test_legacy_document_process_remains_on_non_resource_path(processing_db, tmp_path):
    source = (tmp_path / "legacy.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 legacy")
    document_id = document_id_for_path(str(source))
    async with processing_db() as session:
        session.add(
            CanonicalDocumentRow(
                id=document_id,
                source=str(source),
                title=source.name,
                metadata_json={},
                nodes_json=[],
            )
        )
        await session.flush()
        process = await DocumentProcessRepository(session).create_entry(
            source=source.name,
            abs_path=str(source),
            document_id=document_id,
        )
        await session.commit()

        poller = FilePoller(str(tmp_path), processing_db, service=object())
        assert await poller._reconcile_resource_processing_row(session, process) is None


@pytest.mark.asyncio
async def test_resource_completion_boundary_keeps_automatic_retry_on_same_run(
    processing_db, tmp_path
):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "processing"
        run.status = "running"
        await session.commit()
        process_id = process.id
        run_id = run.id

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    await poller._finish_single(
        process_id,
        {
            "units_total": 1,
            "units_complete": 0,
            "units_failed": 1,
            "attached": 0,
        },
    )
    async with processing_db() as session:
        process = await session.get(DocumentProcessRow, process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert process is not None and process.status == "pending"
        assert process.retry_count == 1
        assert run is not None and run.status == "running"


@pytest.mark.asyncio
async def test_resource_attachment_failure_does_not_complete_or_publish(
    processing_db, tmp_path
):
    async with processing_db() as session:
        process, resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "processing"
        run.status = "running"
        await session.commit()
        process_id = process.id
        run_id = run.id
        resource_id = resource.id

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    await poller._finish_single(
        process_id,
        {
            "units_total": 1,
            "units_complete": 1,
            "units_failed": 0,
            "attached": 0,
        },
    )

    async with processing_db() as session:
        process = await session.get(DocumentProcessRow, process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        revisions = await LearningResourceRepository(session).list_revisions(resource_id)
        assert process is not None and process.status == "pending"
        assert process.retry_count == 1
        assert run is not None and run.status == "running"
        assert revisions == []


@pytest.mark.asyncio
async def test_resource_automatic_retry_stops_at_document_process_limit(
    processing_db, tmp_path
):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "processing"
        process.retry_count = process.max_retries
        run.status = "running"
        await session.commit()
        process_id = process.id
        run_id = run.id
        max_retries = process.max_retries

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    await poller._finish_single(
        process_id,
        {
            "units_total": 1,
            "units_complete": 0,
            "units_failed": 1,
            "attached": 0,
        },
    )

    async with processing_db() as session:
        process = await session.get(DocumentProcessRow, process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert process is not None and process.status == "failed"
        assert process.retry_count == max_retries
        assert run is not None and run.status == "failed"


@pytest.mark.asyncio
async def test_resource_completion_boundary_rejects_missing_resource_run_marker(
    processing_db, tmp_path
):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "processing"
        run.status = "running"
        run.provenance_json = {}
        await session.commit()
        process_id = process.id

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    with pytest.raises(ValueError, match="typed identity has no Resource run provenance"):
        await poller._finish_single(
            process_id,
            {
                "units_total": 1,
                "units_complete": 1,
                "units_failed": 0,
                "attached": 1,
            },
        )


@pytest.mark.asyncio
async def test_resource_poller_rejects_queue_run_lifecycle_mismatch(processing_db, tmp_path):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "failed"
        run.status = "running"
        await session.commit()

        poller = FilePoller(str(tmp_path), processing_db, service=object())
        with pytest.raises(ValueError, match="lifecycle states are inconsistent"):
            await poller._reconcile_resource_processing_row(session, process)


@pytest.mark.asyncio
async def test_failed_resource_run_is_reconciled_as_terminal_queue_failure(
    processing_db, tmp_path
):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "pending"
        run.status = "failed"
        await session.commit()
        process_id = process.id

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    async with processing_db() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None
        assert await poller._reconcile_resource_processing_row(session, process) is True
        await session.commit()
        assert process.status == "failed"

@pytest.mark.asyncio
async def test_resource_completion_rejects_published_run_without_exact_revision(
    processing_db, tmp_path
):
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "processing"
        run.status = "published"
        await session.commit()
        process_id = process.id
        run_id = run.id

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    with pytest.raises(ValueError, match="no exact ResourceRevision"):
        await poller._finish_single(
            process_id,
            {
                "units_total": 1,
                "units_complete": 1,
                "units_failed": 0,
                "attached": 1,
            },
        )

    async with processing_db() as session:
        process = await session.get(DocumentProcessRow, process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert process is not None and process.status == "processing"
        assert run is not None and run.status == "published"



@pytest.mark.asyncio
async def test_restart_recovery_isolates_invalid_resource_row_from_later_rows(
    processing_db, tmp_path
):
    async with processing_db() as session:
        invalid, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        invalid.status = "processing"
        invalid_run = await session.get(
            DocumentProcessingRunRow, invalid.processing_run_id
        )
        assert invalid_run is not None
        invalid_run.provenance_json = {}
        legacy_source = (tmp_path / "later-legacy.pdf").resolve()
        legacy_source.write_bytes(b"%PDF-1.7 later legacy")
        legacy_document_id = document_id_for_path(str(legacy_source))
        session.add(
            CanonicalDocumentRow(
                id=legacy_document_id,
                source=str(legacy_source),
                title=legacy_source.name,
                metadata_json={},
                nodes_json=[],
            )
        )
        await session.flush()
        later = await DocumentProcessRepository(session).create_entry(
            source=legacy_source.name,
            abs_path=str(legacy_source),
            document_id=legacy_document_id,
        )
        later.status = "processing"
        invalid.created_at = datetime(2000, 1, 1)
        later.created_at = datetime(2001, 1, 1)
        invalid_id, later_id = invalid.id, later.id
        await session.commit()

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    await poller._recover_processing_rows_after_restart()

    async with processing_db() as session:
        invalid = await session.get(DocumentProcessRow, invalid_id)
        later = await session.get(DocumentProcessRow, later_id)
        assert invalid is not None and invalid.status == "processing"
        assert later is not None and later.status == "pending"
        assert poller._processing_recovery_done is True


@pytest.mark.asyncio
async def test_pending_batch_continues_after_one_row_raises(processing_db, tmp_path):
    async with processing_db() as session:
        first, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        legacy_source = (tmp_path / "later-pending.pdf").resolve()
        legacy_source.write_bytes(b"%PDF-1.7 later pending")
        legacy_document_id = document_id_for_path(str(legacy_source))
        session.add(
            CanonicalDocumentRow(
                id=legacy_document_id,
                source=str(legacy_source),
                title=legacy_source.name,
                metadata_json={},
                nodes_json=[],
            )
        )
        await session.flush()
        second = await DocumentProcessRepository(session).create_entry(
            source=legacy_source.name,
            abs_path=str(legacy_source),
            document_id=legacy_document_id,
        )
        # find_pending() orders by created_at then id; make the failing row
        # deterministically first so the test proves later-row isolation.
        first.created_at = datetime(2000, 1, 1)
        second.created_at = datetime(2001, 1, 1)
        first_id, second_id = first.id, second.id
        await session.commit()

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    poller._processing_recovery_done = True
    attempted = []

    async def _try_process(row):
        attempted.append(row.id)
        if row.id == first_id:
            raise ValueError("simulated malformed row")

    poller._try_process = _try_process
    await poller._process_pending()
    assert attempted == [first_id, second_id]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("operation_type", "non-Resource run provenance"),
        ("resource_id", "typed identity does not match run provenance"),
        ("organization_id", "typed identity does not match run provenance"),
        ("resource_operation", "typed identity does not match run provenance"),
        ("principal_id", "initiating principal provenance is malformed"),
        ("issuer", "provenance is inconsistent"),
        ("subject", "provenance is inconsistent"),
        ("integrity_missing", "source integrity provenance is malformed"),
        ("integrity_policy", "source integrity policy is unsupported"),
        ("receipt_id", "source receipt provenance is malformed"),
        ("receipt_digest", "source receipt does not match"),
        ("retry_parent_without_typed_parent", "retry provenance has no matching parent"),
    ],
)
async def test_resource_recovery_rejects_malformed_provenance_permutation(
    processing_db, tmp_path, mutation, message
):
    """Every malformed run-provenance family fails closed before recovery."""
    async with processing_db() as session:
        process, _resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        provenance = dict(run.provenance_json)

        if mutation == "operation_type":
            provenance["operation_type"] = "book"
        elif mutation == "resource_id":
            provenance["resource_id"] = str(uuid4())
        elif mutation == "organization_id":
            provenance["organization_id"] = str(uuid4())
        elif mutation == "resource_operation":
            provenance["resource_operation"] = "reprocess"
        elif mutation == "principal_id":
            provenance["initiating_principal_id"] = "not-a-uuid"
        elif mutation == "issuer":
            provenance["initiating_issuer"] = " "
        elif mutation == "subject":
            provenance["initiating_subject"] = ""
        elif mutation == "integrity_missing":
            provenance.pop("source_integrity")
        elif mutation == "integrity_policy":
            provenance["source_integrity"] = {"policy": "unknown"}
        elif mutation == "receipt_id":
            provenance["source_integrity"] = {
                **provenance["source_integrity"],
                "receipt_id": "not-a-uuid",
            }
        elif mutation == "receipt_digest":
            provenance["source_integrity"] = {
                **provenance["source_integrity"],
                "expected_sha256": "a" * 64,
            }
        elif mutation == "retry_parent_without_typed_parent":
            provenance["retry_of_process_id"] = str(uuid4())

        run.provenance_json = provenance
        await session.commit()
        process_id = process.id
        run_id = run.id

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    with pytest.raises(ValueError, match=message):
        async with processing_db() as session:
            row = await session.get(DocumentProcessRow, process_id)
            assert row is not None
            await poller._reconcile_resource_processing_row(session, row)

    # Rejected rows remain durable and are not silently requeued or completed.
    async with processing_db() as session:
        row = await session.get(DocumentProcessRow, process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert row is not None and row.status == "pending"
        assert run is not None and run.status == "queued"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("retry_parent_mismatch", "retry provenance does not match its parent"),
        ("retry_parent_missing", "retry provenance does not match its parent"),
        ("retry_root_missing", "retry root lineage is inconsistent"),
        ("retry_parent_not_failed", "retry parent binding is inconsistent"),
        ("retry_parent_run_not_failed", "retry parent is not a terminal failed attempt"),
    ],
)
async def test_resource_recovery_rejects_malformed_retry_lineage(
    processing_db, tmp_path, mutation, message
):
    from learning_platform.services.learning_resource_processing_service import (
        LearningResourceProcessingService,
    )

    async with processing_db() as session:
        parent, resource, _receipt_id = await _create_resource_attempt(session, tmp_path)
        parent_run = await session.get(
            DocumentProcessingRunRow, parent.processing_run_id
        )
        assert parent_run is not None
        parent.status = "failed"
        parent_run.status = "failed"
        parent_id = parent.id
        resource_id = resource.id
        organization_id = resource.organization_id
        principal_id = resource.created_by_principal_id
        await session.commit()

    async with processing_db() as session:
        service = LearningResourceProcessingService(session)

        async def authorized(**_kwargs):
            return principal_id

        service._authorization.require_permissions = authorized
        retry = await service.retry_resource_processing(
            issuer="https://identity.example.test",
            subject_identity="resource-poller-owner",
            organization_id=organization_id,
            resource_id=resource_id,
            process_id=parent_id,
            idempotency_key=f"retry-lineage-{mutation}",
        )
        await session.commit()
        retry_id = retry.id
        retry_run_id = retry.processing_run_id

    async with processing_db() as session:
        retry = await session.get(DocumentProcessRow, retry_id)
        retry_run = await session.get(DocumentProcessingRunRow, retry_run_id)
        parent = await session.get(DocumentProcessRow, parent_id)
        parent_run = await session.get(DocumentProcessingRunRow, parent.processing_run_id)
        assert retry is not None and retry_run is not None
        assert parent is not None and parent_run is not None
        provenance = dict(retry_run.provenance_json)

        if mutation == "retry_parent_mismatch":
            provenance["retry_of_process_id"] = str(uuid4())
        elif mutation == "retry_parent_missing":
            provenance.pop("retry_of_process_id")
        elif mutation == "retry_root_missing":
            retry.root_process_id = None
        elif mutation == "retry_parent_not_failed":
            parent.status = "completed"
        elif mutation == "retry_parent_run_not_failed":
            parent_run.status = "running"

        retry_run.provenance_json = provenance
        await session.commit()

    poller = FilePoller(str(tmp_path), processing_db, service=object())
    with pytest.raises(ValueError, match=message):
        async with processing_db() as session:
            retry = await session.get(DocumentProcessRow, retry_id)
            assert retry is not None
            await poller._reconcile_resource_processing_row(session, retry)
