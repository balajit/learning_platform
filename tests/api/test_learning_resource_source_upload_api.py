"""HTTP contract tests for the Resource-scoped PDF source upload endpoint."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.datastructures import UploadFile

from learning_platform.api.deps import get_session, get_settings_dependency
from learning_platform.api.routes import learning_resources
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.config import Settings
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.authorization_catalog import (
    PermissionRow,
    RolePermissionRow,
    RoleRow,
)
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import DocumentProcessRow
from learning_platform.infrastructure.persistence.models.group import MemberRoleAssignmentRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    LearningResourceRow,
    ResourceRevisionRow,
    ResourceSourceUploadRow,
)
from learning_platform.infrastructure.persistence.models.organization import (
    OrganizationMembershipRow,
    OrganizationRow,
)
from learning_platform.infrastructure.persistence.models.principal import (
    ExternalIdentityRow,
    PrincipalRow,
)
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.services.document_persister import DocumentPersister
from learning_platform.services.learning_resource_service import LearningResourceService
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
    OrganizationPermissionDenied,
)


@pytest.fixture
async def upload_api(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'resource-upload-api.db'}")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    issuer = "https://identity.example.test"
    subject = "resource-uploader"
    organization_id = uuid4()
    principal_id = uuid4()
    collaborator_id = uuid4()
    collaborator_subject = "resource-collaborator"
    async with factory() as session:
        organization = OrganizationRow(
            id=organization_id,
            slug="resource-upload-api-org",
            name="Resource Upload API Org",
            status="active",
        )
        principal = PrincipalRow(id=principal_id, status="active")
        collaborator = PrincipalRow(id=collaborator_id, status="active")
        role = RoleRow(
            key="resource_uploader",
            name="Resource Uploader",
            description="Upload API test role",
        )
        session.add_all([organization, principal, collaborator, role])
        permissions = {
            "document.upload",
            "learning_resource.update",
            "document.process",
            "document.reprocess",
            "learning_resource.publish",
            "learning_resource.view",
            "learning_resource.create",
        }
        session.add_all(
            [PermissionRow(key=key, description=key) for key in permissions]
        )
        await session.flush()
        session.add_all(
            [
                RolePermissionRow(
                    role_key="resource_uploader", permission_key=permission
                )
                for permission in permissions
            ]
        )
        identity = ExternalIdentityRow(
            id=uuid4(),
            principal_id=principal_id,
            issuer=issuer,
            subject=subject,
        )
        membership = OrganizationMembershipRow(
            id=uuid4(),
            organization_id=organization_id,
            principal_id=principal_id,
            status="active",
        )
        collaborator_membership = OrganizationMembershipRow(
            id=uuid4(),
            organization_id=organization_id,
            principal_id=collaborator_id,
            status="active",
        )
        collaborator_identity = ExternalIdentityRow(
            id=uuid4(),
            principal_id=collaborator_id,
            issuer=issuer,
            subject=collaborator_subject,
        )
        session.add_all([identity, membership, collaborator_identity, collaborator_membership])
        await session.flush()
        assignment = MemberRoleAssignmentRow(
            id=uuid4(),
            organization_id=organization_id,
            membership_id=membership.id,
            role_key="resource_uploader",
            status="active",
        )
        collaborator_assignment = MemberRoleAssignmentRow(
            id=uuid4(),
            organization_id=organization_id,
            membership_id=collaborator_membership.id,
            role_key="resource_uploader",
            status="active",
        )
        session.add_all([assignment, collaborator_assignment])
        resources = LearningResourceRepository(session)
        resource = await resources.create(
            owner_sub=subject,
            title="Source Upload API Resource",
            organization_id=organization_id,
            created_by_principal_id=principal_id,
        )
        other_organization = OrganizationRow(
            id=uuid4(),
            slug="resource-upload-api-other-org",
            name="Other Resource Upload Org",
            status="active",
        )
        session.add(other_organization)
        await session.flush()
        other_resource = await resources.create(
            owner_sub=subject,
            title="Other Organization Resource",
            organization_id=other_organization.id,
            created_by_principal_id=principal_id,
        )
        await session.commit()
        resource_id = resource.id
        other_resource_id = other_resource.id
        assignment_id = assignment.id

    app = FastAPI()
    app.include_router(learning_resources.router)

    async def _session_override():
        async with factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_session] = _session_override
    principal_holder = {"subject": subject}
    app.dependency_overrides[resolve_current_principal] = lambda: AuthenticatedPrincipal(
        issuer=issuer, subject=principal_holder["subject"]
    )
    app.dependency_overrides[get_settings_dependency] = lambda: Settings(
        environment="test",
        upload_path=str(tmp_path / "uploads"),
        max_upload_size_bytes=64,
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield {
            "client": client,
            "app": app,
            "factory": factory,
            "organization_id": organization_id,
            "resource_id": resource_id,
            "other_resource_id": other_resource_id,
            "assignment_id": assignment_id,
            "principal_id": principal_id,
            "collaborator_id": collaborator_id,
            "principal_holder": principal_holder,
            "collaborator_subject": collaborator_subject,
            "issuer": issuer,
            "subject": subject,
            "upload_root": tmp_path / "uploads",
        }
    await engine.dispose()


def _upload(client, organization_id, resource_id, *, key, content, filename="source.pdf", media_type="application/pdf"):
    return client.post(
        f"/organizations/{organization_id}/{resource_id}/source",
        headers={"Idempotency-Key": key} if key is not None else {},
        files={"file": (filename, content, media_type)},
    )


@pytest.mark.asyncio
async def test_first_upload_and_exact_replay_return_the_same_durable_receipt(upload_api):
    client = upload_api["client"]
    content = b"%PDF-1.7\nminimal test PDF bytes"

    first = await _upload(
        client,
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="resource-source-v1",
        content=content,
    )
    replay = await _upload(
        client,
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="resource-source-v1",
        content=content,
    )

    assert first.status_code == 201, first.text
    assert replay.status_code == 201, replay.text
    assert replay.json() == first.json()

    async with upload_api["factory"]() as session:
        receipts = (
            await session.scalars(select(ResourceSourceUploadRow))
        ).all()
        documents = (await session.scalars(select(CanonicalDocumentRow))).all()
        revisions = (await session.scalars(select(ResourceRevisionRow))).all()
        processes = (await session.scalars(select(DocumentProcessRow))).all()
        runs = (await session.scalars(select(DocumentProcessingRunRow))).all()
        resource = await session.get(LearningResourceRow, upload_api["resource_id"])
        assert len(receipts) == 1
        assert len(documents) == 1
        assert revisions == []
        assert processes == []
        assert runs == []
        assert resource is not None
        assert str(resource.document_id) == first.json()["document_id"]
        assert str(receipts[0].upload_id) == first.json()["upload_id"]
        assert receipts[0].created_by_principal_id == upload_api["principal_id"]
        assert len(receipts[0].idempotency_key_sha256) == 64
        assert len(receipts[0].content_sha256) == 64
        assert receipts[0].media_type == "application/pdf"


@pytest.mark.asyncio
async def test_idempotency_key_and_resource_scope_conflicts_are_rejected(upload_api):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    first = await _upload(
        client, organization_id, resource_id,
        key="resource-source-v1", content=b"%PDF-1.7\nfirst",
    )
    assert first.status_code == 201, first.text

    changed_bytes = await _upload(
        client, organization_id, resource_id,
        key="resource-source-v1", content=b"%PDF-1.7\nchanged",
    )
    changed_filename = await _upload(
        client, organization_id, resource_id,
        key="resource-source-v1", content=b"%PDF-1.7\nfirst",
        filename="renamed.pdf",
    )
    different_key = await _upload(
        client, organization_id, resource_id,
        key="another-key", content=b"%PDF-1.7\nfirst",
    )

    assert changed_bytes.status_code == 409
    assert changed_filename.status_code == 409
    assert different_key.status_code == 409


@pytest.mark.asyncio
async def test_pdf_validation_and_actual_streamed_size_are_enforced(upload_api):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]

    missing_key = await _upload(
        client, organization_id, resource_id,
        key=None, content=b"%PDF-1.7\nsmall",
    )
    unsupported_type = await _upload(
        client, organization_id, resource_id,
        key="key-type", content=b"%PDF-1.7\nsmall",
        media_type="text/plain",
    )
    unsupported_extension = await _upload(
        client, organization_id, resource_id,
        key="key-extension", content=b"%PDF-1.7\nsmall",
        filename="source.txt",
    )
    invalid_signature = await _upload(
        client, organization_id, resource_id,
        key="key-signature", content=b"not a pdf",
    )
    too_large = await _upload(
        client, organization_id, resource_id,
        key="key-large", content=b"%PDF-1.7\n" + (b"x" * 100),
    )

    assert missing_key.status_code == 400
    assert unsupported_type.status_code == 415
    assert unsupported_extension.status_code == 415
    assert invalid_signature.status_code == 400
    assert too_large.status_code == 413

    async with upload_api["factory"]() as session:
        assert await session.scalar(select(ResourceSourceUploadRow)) is None
        resource = await session.get(LearningResourceRow, resource_id)
        assert resource is not None and resource.document_id is None


@pytest.mark.asyncio
@pytest.mark.parametrize("reported_size", [0, None])
async def test_false_or_absent_upload_size_does_not_bypass_actual_byte_limit(
    upload_api, monkeypatch, reported_size
):
    original_init = UploadFile.__init__

    def _init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self.size = reported_size

    monkeypatch.setattr(UploadFile, "__init__", _init)
    response = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key=f"false-size-{reported_size}",
        content=b"%PDF-1.7\n" + (b"x" * 100),
    )
    assert response.status_code == 413

    async with upload_api["factory"]() as session:
        assert await session.scalar(select(ResourceSourceUploadRow)) is None
        assert await session.scalar(select(CanonicalDocumentRow)) is None
        resource = await session.get(LearningResourceRow, upload_api["resource_id"])
        assert resource is not None and resource.document_id is None
    assert list(upload_api["upload_root"].iterdir()) == []


@pytest.mark.asyncio
async def test_actual_bytes_at_limit_are_accepted_despite_false_size_metadata(
    upload_api, monkeypatch
):
    original_init = UploadFile.__init__

    def _init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self.size = 0

    monkeypatch.setattr(UploadFile, "__init__", _init)
    content = b"%PDF-1.7\n" + (b"x" * 55)
    response = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="exact-limit-false-size",
        content=content,
    )
    assert response.status_code == 201, response.text


@pytest.mark.asyncio
async def test_promotion_failure_leaves_database_without_committed_upload_state(
    upload_api, monkeypatch
):
    def _fail_promotion(*_args, **_kwargs):
        raise OSError("atomic promotion failed")

    monkeypatch.setattr(learning_resources, "promote_resource_upload", _fail_promotion)
    response = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="promotion-failure",
        content=b"%PDF-1.7\npromotion failure",
    )
    assert response.status_code == 503

    async with upload_api["factory"]() as session:
        assert await session.scalar(select(CanonicalDocumentRow)) is None
        assert await session.scalar(select(ResourceSourceUploadRow)) is None
        assert await session.scalar(select(DocumentProcessRow)) is None
        assert await session.scalar(select(DocumentProcessingRunRow)) is None
        assert await session.scalar(select(ResourceRevisionRow)) is None
        resource = await session.get(LearningResourceRow, upload_api["resource_id"])
        assert resource is not None and resource.document_id is None
    assert list(upload_api["upload_root"].iterdir()) == []


@pytest.mark.asyncio
async def test_current_permission_is_rechecked_on_receipt_replay(upload_api):
    client = upload_api["client"]
    first = await _upload(
        client,
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="permission-replay",
        content=b"%PDF-1.7\npermission",
    )
    assert first.status_code == 201, first.text

    async with upload_api["factory"]() as session:
        assignment = await session.get(
            MemberRoleAssignmentRow, upload_api["assignment_id"]
        )
        assert assignment is not None
        assignment.status = "revoked"
        await session.commit()

    replay = await _upload(
        client,
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="permission-replay",
        content=b"%PDF-1.7\npermission",
    )
    assert replay.status_code == 403


@pytest.mark.asyncio
async def test_resource_in_another_organization_is_not_disclosed(upload_api):
    response = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["other_resource_id"],
        key="cross-organization",
        content=b"%PDF-1.7\\nnot-visible",
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Learning Resource not found"


@pytest.mark.asyncio
async def test_resource_scoped_key_replays_for_another_currently_authorized_collaborator(upload_api):
    first = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="shared-resource-key",
        content=b"%PDF-1.7\\nshared resource",
    )
    assert first.status_code == 201, first.text

    upload_api["principal_holder"]["subject"] = upload_api["collaborator_subject"]
    replay = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="shared-resource-key",
        content=b"%PDF-1.7\\nshared resource",
    )
    assert replay.status_code == 201, replay.text
    assert replay.json() == first.json()

    async with upload_api["factory"]() as session:
        receipt = await session.scalar(select(ResourceSourceUploadRow))
        assert receipt is not None
        assert receipt.created_by_principal_id == upload_api["principal_id"]


@pytest.mark.asyncio
async def test_ambiguous_commit_is_recovered_by_same_key_replay(upload_api, monkeypatch):
    original_commit = AsyncSession.commit
    fail_after_commit = {"enabled": True}

    async def _commit_then_lose_ack(session):
        await original_commit(session)
        if fail_after_commit["enabled"]:
            fail_after_commit["enabled"] = False
            raise OperationalError(
                "COMMIT",
                {},
                Exception("simulated connection loss after server commit"),
                connection_invalidated=True,
            )

    monkeypatch.setattr(AsyncSession, "commit", _commit_then_lose_ack)
    first = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="ambiguous-commit-key",
        content=b"%PDF-1.7\\ncommit-ack-lost",
    )
    assert first.status_code == 503

    async with upload_api["factory"]() as session:
        receipt = await session.scalar(select(ResourceSourceUploadRow))
        assert receipt is not None
        final_dir = upload_api["upload_root"] / str(receipt.upload_id)
        assert (final_dir / receipt.filename).read_bytes() == b"%PDF-1.7\\ncommit-ack-lost"

    replay = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="ambiguous-commit-key",
        content=b"%PDF-1.7\\ncommit-ack-lost",
    )
    assert replay.status_code == 201, replay.text
    assert replay.json()["upload_id"] == str(receipt.upload_id)


@pytest.mark.asyncio
@pytest.mark.parametrize("permission", ["document.upload", "learning_resource.update"])
async def test_upload_requires_both_current_permissions(upload_api, permission):
    async with upload_api["factory"]() as session:
        await session.execute(
            delete(RolePermissionRow).where(
                RolePermissionRow.role_key == "resource_uploader",
                RolePermissionRow.permission_key == permission,
            )
        )
        await session.commit()

    response = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key=f"missing-{permission}",
        content=b"%PDF-1.7\\nnot-authorized",
    )
    assert response.status_code == 403
    assert not upload_api["upload_root"].exists()


@pytest.mark.asyncio
async def test_permission_revoked_after_preflight_denies_locked_attachment(upload_api, monkeypatch):
    async def _deny_at_locked_boundary(self, **_kwargs):
        raise OrganizationPermissionDenied("organization permission denied")

    monkeypatch.setattr(
        LearningResourceService, "begin_source_upload", _deny_at_locked_boundary
    )
    response = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="revoked-after-preflight",
        content=b"%PDF-1.7\\npermission-revoked",
    )
    assert response.status_code == 403
    assert upload_api["upload_root"].exists()
    assert list(upload_api["upload_root"].iterdir()) == []

    async with upload_api["factory"]() as session:
        resource = await session.get(LearningResourceRow, upload_api["resource_id"])
        receipt = await session.scalar(select(ResourceSourceUploadRow))
        assert resource is not None and resource.document_id is None
        assert receipt is None


@pytest.mark.asyncio
async def test_legacy_attachment_without_receipt_is_not_rewritten_or_backfilled(upload_api, tmp_path):
    legacy_document_id = uuid4()
    legacy_source = tmp_path / "legacy-source.pdf"
    legacy_source.write_bytes(b"%PDF-1.7\\nlegacy")
    async with upload_api["factory"]() as session:
        await DocumentPersister.ensure_document_identity(
            session,
            legacy_document_id,
            str(legacy_source),
            owner_sub=upload_api["subject"],
            strict_source=True,
        )
        await LearningResourceRepository(session).attach_document_for_organization(
            upload_api["resource_id"],
            upload_api["organization_id"],
            legacy_document_id,
        )
        await session.commit()

    response = await _upload(
        upload_api["client"],
        upload_api["organization_id"],
        upload_api["resource_id"],
        key="legacy-resource-key",
        content=b"%PDF-1.7\\nnew-upload",
    )
    assert response.status_code == 409
    assert list(upload_api["upload_root"].iterdir()) == []

    async with upload_api["factory"]() as session:
        resource = await session.get(LearningResourceRow, upload_api["resource_id"])
        receipt = await session.scalar(select(ResourceSourceUploadRow))
        assert resource is not None
        assert resource.document_id == legacy_document_id
        assert receipt is None


@pytest.mark.asyncio
async def test_resource_processing_api_replay_status_and_explicit_retry_contract(upload_api):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]

    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="processing-api-source",
        content=b"%PDF-1.7\\nresource processing api",
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["document_id"]

    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-api-request"},
    )
    replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-api-request"},
    )
    assert accepted.status_code == 202, accepted.text
    assert replay.status_code == 202, replay.text
    assert replay.json() == accepted.json()
    assert accepted.json()["document_id"] == document_id

    # A different currently authorized member may replay the same acceptance;
    # the immutable initiating actor remains the original requester.
    upload_api["principal_holder"]["subject"] = upload_api["collaborator_subject"]
    collaborator_replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-api-request"},
    )
    assert collaborator_replay.status_code == 202, collaborator_replay.text
    assert collaborator_replay.json() == accepted.json()
    async with upload_api["factory"]() as session:
        original_run = await session.get(
            DocumentProcessingRunRow, UUID(accepted.json()["processing_run_id"])
        )
        assert original_run is not None
        assert original_run.provenance_json["initiating_principal_id"] == str(
            upload_api["principal_id"]
        )
        assert original_run.provenance_json["initiating_subject"] == upload_api["subject"]

    active_duplicate = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "different-active-processing-request"},
    )
    assert active_duplicate.status_code == 409

    conflicting_operation = await client.post(
        f"/organizations/{organization_id}/{resource_id}/reprocess",
        headers={"Idempotency-Key": "processing-api-request"},
    )
    assert conflicting_operation.status_code == 409

    process_id = UUID(accepted.json()["process_id"])
    premature_retry = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
        headers={"Idempotency-Key": "premature-resource-retry"},
    )
    assert premature_retry.status_code == 409

    wrong_resource_status = await client.get(
        f"/organizations/{organization_id}/{upload_api['other_resource_id']}/processing/{process_id}"
    )
    assert wrong_resource_status.status_code == 404

    status_response = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}"
    )
    assert status_response.status_code == 200, status_response.text
    status_payload = status_response.json()
    assert status_payload["queue_status"] == "pending"
    assert status_payload["run_status"] == "queued"
    assert status_payload["operation"] == "initial_process"
    assert status_payload["retryable"] is False
    assert "error_message" not in status_payload

    # Model a terminal worker failure; retry must create a distinct queue/run
    # pair while retaining the original canonical document and parent lineage.
    async with upload_api["factory"]() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "failed"
        run.status = "failed"
        await session.commit()

    # Exact replay remains the original acceptance after the worker has
    # reached a terminal failure; it must not enqueue a replacement attempt.
    failed_replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-api-request"},
    )
    assert failed_replay.status_code == 202, failed_replay.text
    assert failed_replay.json() == accepted.json()

    # A different currently authorized organization member may retry. The
    # new run must attribute the new accepted attempt to that member.
    upload_api["principal_holder"]["subject"] = upload_api["collaborator_subject"]
    retry = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
        headers={"Idempotency-Key": "processing-api-retry"},
    )
    # Replay the retry acceptance as the original owner, not the collaborator
    # who initiated it; the new attempt's actor provenance must remain stable.
    upload_api["principal_holder"]["subject"] = upload_api["subject"]
    retry_replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
        headers={"Idempotency-Key": "processing-api-retry"},
    )
    assert retry.status_code == 202, retry.text
    assert retry_replay.status_code == 202, retry_replay.text
    assert retry_replay.json() == retry.json()
    retry_key_conflict = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
        headers={"Idempotency-Key": "processing-api-request"},
    )
    assert retry_key_conflict.status_code == 409
    assert retry.json()["process_id"] != process_id
    assert retry.json()["processing_run_id"] != accepted.json()["processing_run_id"]
    assert retry.json()["document_id"] == document_id

    retry_status = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{retry.json()['process_id']}"
    )
    assert retry_status.status_code == 200, retry_status.text
    assert retry_status.json()["queue_status"] == "pending"
    assert retry_status.json()["run_status"] == "queued"

    parent_status_while_retry_active = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}"
    )
    assert parent_status_while_retry_active.status_code == 200
    assert parent_status_while_retry_active.json()["retryable"] is False

    async with upload_api["factory"]() as session:
        original = await session.get(DocumentProcessRow, process_id)
        retried = await session.get(DocumentProcessRow, UUID(retry.json()["process_id"]))
        retried_run = await session.get(
            DocumentProcessingRunRow, UUID(retry.json()["processing_run_id"])
        )
        assert original is not None and retried is not None and retried_run is not None
        assert original.status == "failed"
        assert retried.original_process_id == original.id
        assert retried.root_process_id == original.id
        assert retried.document_id == original.document_id
        assert retried.resource_id == original.resource_id
        assert retried_run.document_id == original.document_id
        assert retried_run.provenance_json["document_process_id"] == str(retried.id)
        assert retried_run.provenance_json["retry_of_process_id"] == str(original.id)
        assert retried_run.provenance_json["initiating_principal_id"] == str(
            upload_api["collaborator_id"]
        )
        assert retried_run.provenance_json["initiating_subject"] == (
            upload_api["collaborator_subject"]
        )

    # A failed explicit retry can itself be explicitly retried. The immediate
    # parent advances, while root_process_id remains anchored to the first attempt.
    async with upload_api["factory"]() as session:
        first_retry = await session.get(DocumentProcessRow, UUID(retry.json()["process_id"]))
        assert first_retry is not None
        first_retry_run = await session.get(
            DocumentProcessingRunRow, first_retry.processing_run_id
        )
        assert first_retry_run is not None
        first_retry.status = "failed"
        first_retry_run.status = "failed"
        await session.commit()

    second_retry = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{retry.json()['process_id']}/retry",
        headers={"Idempotency-Key": "processing-api-retry-second"},
    )
    assert second_retry.status_code == 202, second_retry.text
    assert second_retry.json()["process_id"] not in {
        process_id,
        retry.json()["process_id"],
    }

    first_retry_status_while_second_active = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{retry.json()['process_id']}"
    )
    assert first_retry_status_while_second_active.status_code == 200
    assert first_retry_status_while_second_active.json()["retryable"] is False

    async with upload_api["factory"]() as session:
        root = await session.get(DocumentProcessRow, process_id)
        first_retry = await session.get(DocumentProcessRow, UUID(retry.json()["process_id"]))
        second_retry_row = await session.get(
            DocumentProcessRow, UUID(second_retry.json()["process_id"])
        )
        assert root is not None and first_retry is not None and second_retry_row is not None
        assert first_retry.original_process_id == root.id
        assert first_retry.root_process_id == root.id
        assert second_retry_row.original_process_id == first_retry.id
        assert second_retry_row.root_process_id == root.id
        second_run = await session.get(
            DocumentProcessingRunRow, UUID(second_retry.json()["processing_run_id"])
        )
        assert second_run is not None
        assert second_run.provenance_json["retry_of_process_id"] == str(first_retry.id)
        assert second_run.provenance_json["document_process_id"] == str(second_retry_row.id)

    async with upload_api["factory"]() as session:
        second_retry_row = await session.get(
            DocumentProcessRow, UUID(second_retry.json()["process_id"])
        )
        second_retry_run = await session.get(
            DocumentProcessingRunRow, UUID(second_retry.json()["processing_run_id"])
        )
        assert second_retry_row is not None and second_retry_run is not None
        second_retry_row.status = "failed"
        second_retry_run.status = "failed"
        await session.commit()

    parent_status_after_all_retries_failed = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}"
    )
    assert parent_status_after_all_retries_failed.status_code == 200
    assert parent_status_after_all_retries_failed.json()["retryable"] is True

@pytest.mark.asyncio
async def test_resource_processing_replay_and_status_recheck_current_permissions(upload_api):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="processing-permission-source",
        content=b"%PDF-1.7\\npermission check",
    )
    assert uploaded.status_code == 201, uploaded.text
    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-permission-request"},
    )
    assert accepted.status_code == 202, accepted.text

    async with upload_api["factory"]() as session:
        assignment = await session.get(
            MemberRoleAssignmentRow, upload_api["assignment_id"]
        )
        assert assignment is not None
        process = await session.get(DocumentProcessRow, UUID(accepted.json()["process_id"]))
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "failed"
        run.status = "failed"
        assignment.status = "revoked"
        await session.commit()

    replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-permission-request"},
    )
    status_response = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{accepted.json()['process_id']}"
    )
    retry_response = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{accepted.json()['process_id']}/retry",
        headers={"Idempotency-Key": "processing-retry-after-revocation"},
    )
    assert replay.status_code == 403
    assert status_response.status_code == 403
    assert retry_response.status_code == 403


@pytest.mark.asyncio
async def test_resource_processing_requires_idempotency_key_with_client_error(upload_api):
    response = await upload_api["client"].post(
        f"/organizations/{upload_api['organization_id']}/{upload_api['resource_id']}/process"
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_processing_acceptance_ambiguous_commit_replays_original_ids(
    upload_api, monkeypatch
):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="processing-ambiguous-source",
        content=b"%PDF-1.7\\nambiguous processing commit",
    )
    assert uploaded.status_code == 201, uploaded.text

    original_commit = AsyncSession.commit
    lose_ack = {"enabled": True}

    async def _commit_then_lose_ack(session):
        await original_commit(session)
        if lose_ack["enabled"]:
            lose_ack["enabled"] = False
            raise OperationalError(
                "COMMIT",
                {},
                Exception("simulated connection loss after processing acceptance commit"),
                connection_invalidated=True,
            )

    monkeypatch.setattr(AsyncSession, "commit", _commit_then_lose_ack)
    first = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-ambiguous-acceptance"},
    )
    assert first.status_code == 503

    async with upload_api["factory"]() as session:
        processes = (await session.scalars(select(DocumentProcessRow))).all()
        runs = (await session.scalars(select(DocumentProcessingRunRow))).all()
        assert len(processes) == 1
        assert len(runs) == 1
        accepted_process_id = processes[0].id
        accepted_run_id = processes[0].processing_run_id

    replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-ambiguous-acceptance"},
    )
    assert replay.status_code == 202, replay.text
    assert replay.json()["process_id"] == str(accepted_process_id)
    assert replay.json()["processing_run_id"] == str(accepted_run_id)

    async with upload_api["factory"]() as session:
        assert await session.scalar(select(DocumentProcessRow.id)) == accepted_process_id
        assert await session.scalar(select(DocumentProcessingRunRow.id)) == accepted_run_id

@pytest.mark.asyncio
async def test_resource_status_rejects_published_run_without_exact_revision(upload_api):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="published-status-source",
        content=b"%PDF-1.7\\npublished status integrity",
    )
    assert uploaded.status_code == 201, uploaded.text
    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "published-status-request"},
    )
    assert accepted.status_code == 202, accepted.text

    async with upload_api["factory"]() as session:
        process = await session.get(DocumentProcessRow, UUID(accepted.json()["process_id"]))
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        # Model a corrupt terminal projection: the run says published, but
        # no exact ResourceRevision was committed for it.
        process.status = "completed"
        run.status = "published"
        await session.commit()

    response = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{accepted.json()['process_id']}"
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Resource processing state is inconsistent"
    assert "ResourceRevision" not in response.text
    assert "initiating_subject" not in response.text


@pytest.mark.asyncio
async def test_processing_acceptance_rolls_back_run_and_queue_when_queue_flush_fails(
    upload_api, monkeypatch
):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="processing-queue-flush-failure-source",
        content=b"%PDF-1.7\\nqueue flush failure",
    )
    assert uploaded.status_code == 201, uploaded.text

    original_create_entry = DocumentProcessRepository.create_entry

    async def _create_then_fail(self, *args, **kwargs):
        await original_create_entry(self, *args, **kwargs)
        raise ValueError("injected failure after queue and run flush")

    monkeypatch.setattr(DocumentProcessRepository, "create_entry", _create_then_fail)
    response = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-queue-flush-failure"},
    )
    assert response.status_code == 409

    async with upload_api["factory"]() as session:
        assert (await session.scalars(select(DocumentProcessRow))).all() == []
        assert (await session.scalars(select(DocumentProcessingRunRow))).all() == []


@pytest.mark.asyncio
async def test_processing_acceptance_rolls_back_when_commit_fails_before_commit(
    upload_api, monkeypatch
):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="processing-precommit-failure-source",
        content=b"%PDF-1.7\\nprecommit failure",
    )
    assert uploaded.status_code == 201, uploaded.text

    original_commit = AsyncSession.commit
    fail_once = {"enabled": True}

    async def _fail_before_commit(session):
        if fail_once["enabled"]:
            fail_once["enabled"] = False
            raise OperationalError(
                "COMMIT",
                {},
                Exception("simulated connection failure before processing commit"),
                connection_invalidated=True,
            )
        await original_commit(session)

    monkeypatch.setattr(AsyncSession, "commit", _fail_before_commit)
    response = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-precommit-failure"},
    )
    assert response.status_code == 503

    async with upload_api["factory"]() as session:
        assert (await session.scalars(select(DocumentProcessRow))).all() == []
        assert (await session.scalars(select(DocumentProcessingRunRow))).all() == []


@pytest.mark.asyncio
async def test_retry_acceptance_ambiguous_commit_replays_original_ids(upload_api, monkeypatch):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="retry-ambiguous-source",
        content=b"%PDF-1.7\\nretry ambiguous commit",
    )
    assert uploaded.status_code == 201, uploaded.text
    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "retry-ambiguous-parent"},
    )
    assert accepted.status_code == 202, accepted.text
    process_id = UUID(accepted.json()["process_id"])

    async with upload_api["factory"]() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "failed"
        run.status = "failed"
        await session.commit()

    retry_url = (
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry"
    )
    missing_key = await client.post(retry_url)
    assert missing_key.status_code == 400

    original_commit = AsyncSession.commit
    lose_ack = {"enabled": True}

    async def _commit_then_lose_ack(session):
        await original_commit(session)
        if lose_ack["enabled"]:
            lose_ack["enabled"] = False
            raise OperationalError(
                "COMMIT",
                {},
                Exception("simulated connection loss after explicit retry commit"),
                connection_invalidated=True,
            )

    monkeypatch.setattr(AsyncSession, "commit", _commit_then_lose_ack)
    first = await client.post(
        retry_url,
        headers={"Idempotency-Key": "retry-ambiguous-acceptance"},
    )
    assert first.status_code == 503

    async with upload_api["factory"]() as session:
        processes = (await session.scalars(select(DocumentProcessRow))).all()
        runs = (await session.scalars(select(DocumentProcessingRunRow))).all()
        assert len(processes) == 2
        assert len(runs) == 2
        retry_process_id = next(row.id for row in processes if row.id != process_id)
        retry_process = await session.get(DocumentProcessRow, retry_process_id)
        assert retry_process is not None
        retry_run_id = retry_process.processing_run_id

    replay = await client.post(
        retry_url,
        headers={"Idempotency-Key": "retry-ambiguous-acceptance"},
    )
    assert replay.status_code == 202, replay.text
    assert replay.json()["process_id"] == str(retry_process_id)
    assert replay.json()["processing_run_id"] == str(retry_run_id)

    async with upload_api["factory"]() as session:
        assert len((await session.scalars(select(DocumentProcessRow))).all()) == 2
        assert len((await session.scalars(select(DocumentProcessingRunRow))).all()) == 2

@pytest.mark.asyncio
async def test_initial_and_reprocess_exact_replay_after_publication(upload_api):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="published-reprocess-source",
        content=b"%PDF-1.7\\nreprocess lifecycle",
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["document_id"]
    document_uuid = UUID(document_id)

    initial = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "published-initial-request"},
    )
    assert initial.status_code == 202, initial.text

    # Establish the durable successful initial-publication projection that
    # makes reprocess eligible; this test is about the enqueue/replay API,
    # not extraction or publication (covered by the integration suite).
    async with upload_api["factory"]() as session:
        process = await session.get(DocumentProcessRow, UUID(initial.json()["process_id"]))
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        runs = ProcessingRunRepository(session)
        await runs.transition_run(run.id, "running")
        snapshot = await runs.create_source_snapshot(
            run.id,
            source=process.abs_path,
            title="Published initial source",
            source_digest="a" * 64,
            source_archive_id="published-initial-archive",
            metadata_json={},
            nodes_json=[],
        )
        await runs.select_artifact(run.id, snapshot.id)
        await runs.transition_run(run.id, "completed")
        assert await runs.publish_run(document_uuid, run.id)
        await LearningResourceRepository(session).create_revision_for_snapshot(
            resource_id,
            document_uuid,
            run.id,
            snapshot.id,
            upload_api["subject"],
            created_by_principal_id=upload_api["principal_id"],
        )
        process.status = "completed"
        await session.commit()

    initial_replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "published-initial-request"},
    )
    assert initial_replay.status_code == 202, initial_replay.text
    assert initial_replay.json() == initial.json()

    new_initial_after_publication = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "published-new-initial-request"},
    )
    assert new_initial_after_publication.status_code == 409

    reprocess = await client.post(
        f"/organizations/{organization_id}/{resource_id}/reprocess",
        headers={"Idempotency-Key": "published-reprocess-request"},
    )
    reprocess_replay = await client.post(
        f"/organizations/{organization_id}/{resource_id}/reprocess",
        headers={"Idempotency-Key": "published-reprocess-request"},
    )
    assert reprocess.status_code == 202, reprocess.text
    assert reprocess_replay.status_code == 202, reprocess_replay.text
    assert reprocess_replay.json() == reprocess.json()
    assert reprocess.json()["operation"] == "reprocess"
    assert reprocess.json()["document_id"] == document_id
    assert reprocess.json()["process_id"] != initial.json()["process_id"]
    assert reprocess.json()["processing_run_id"] != initial.json()["processing_run_id"]


    async with upload_api["factory"]() as session:
        reprocess_row = await session.get(DocumentProcessRow, UUID(reprocess.json()["process_id"]))
        assert reprocess_row is not None
        reprocess_run = await session.get(
            DocumentProcessingRunRow, reprocess_row.processing_run_id
        )
        assert reprocess_run is not None
        reprocess_row.status = "failed"
        reprocess_run.status = "failed"
        await session.commit()

    failed_reprocess_status = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{reprocess.json()['process_id']}"
    )
    assert failed_reprocess_status.status_code == 200
    assert failed_reprocess_status.json()["retryable"] is True

    reprocess_retry = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{reprocess.json()['process_id']}/retry",
        headers={"Idempotency-Key": "published-reprocess-retry"},
    )
    assert reprocess_retry.status_code == 202, reprocess_retry.text
    assert reprocess_retry.json()["operation"] == "reprocess"
    assert reprocess_retry.json()["process_id"] != reprocess.json()["process_id"]

    async with upload_api["factory"]() as session:
        retry_row = await session.get(
            DocumentProcessRow, UUID(reprocess_retry.json()["process_id"])
        )
        retry_run = await session.get(
            DocumentProcessingRunRow, UUID(reprocess_retry.json()["processing_run_id"])
        )
        assert retry_row is not None and retry_run is not None
        assert retry_row.resource_operation == "reprocess"
        assert str(retry_row.original_process_id) == reprocess.json()["process_id"]
        assert str(retry_row.root_process_id) == reprocess.json()["process_id"]
        assert retry_run.provenance_json["resource_operation"] == "reprocess"
        assert retry_run.provenance_json["retry_of_process_id"] == str(
            reprocess.json()["process_id"]
        )

@pytest.mark.asyncio
async def test_processing_permission_revoked_after_preflight_denies_acceptance(
    upload_api, monkeypatch
):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="processing-lock-revocation-source",
        content=b"%PDF-1.7\\nprocessing lock revocation",
    )
    assert uploaded.status_code == 201, uploaded.text

    original = OrganizationAuthorizationService.require_permissions
    calls = {"count": 0}

    async def _revoke_after_preflight(self, *args, **kwargs):
        calls["count"] += 1
        principal_id = await original(self, *args, **kwargs)
        if calls["count"] == 1:
            assignment = await self._session.get(
                MemberRoleAssignmentRow, upload_api["assignment_id"]
            )
            assert assignment is not None
            assignment.status = "revoked"
            await self._session.flush()
            return principal_id
        return principal_id

    monkeypatch.setattr(
        OrganizationAuthorizationService, "require_permissions", _revoke_after_preflight
    )
    response = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "processing-lock-revocation"},
    )
    assert response.status_code == 403
    assert calls["count"] == 2

    async with upload_api["factory"]() as session:
        assert (await session.scalars(select(DocumentProcessRow))).all() == []
        assert (await session.scalars(select(DocumentProcessingRunRow))).all() == []


@pytest.mark.asyncio
async def test_retry_permission_revoked_after_preflight_denies_new_attempt(
    upload_api, monkeypatch
):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="retry-lock-revocation-source",
        content=b"%PDF-1.7\\nretry lock revocation",
    )
    assert uploaded.status_code == 201, uploaded.text
    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "retry-lock-revocation-parent"},
    )
    assert accepted.status_code == 202, accepted.text
    process_id = UUID(accepted.json()["process_id"])

    async with upload_api["factory"]() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "failed"
        run.status = "failed"
        await session.commit()

    original = OrganizationAuthorizationService.require_permissions
    calls = {"count": 0}

    async def _revoke_after_preflight(self, *args, **kwargs):
        calls["count"] += 1
        principal_id = await original(self, *args, **kwargs)
        if calls["count"] == 1:
            assignment = await self._session.get(
                MemberRoleAssignmentRow, upload_api["assignment_id"]
            )
            assert assignment is not None
            assignment.status = "revoked"
            await self._session.flush()
        return principal_id

    monkeypatch.setattr(
        OrganizationAuthorizationService, "require_permissions", _revoke_after_preflight
    )
    response = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
        headers={"Idempotency-Key": "retry-lock-revocation"},
    )
    assert response.status_code == 403
    assert calls["count"] == 3

    async with upload_api["factory"]() as session:
        processes = (await session.scalars(select(DocumentProcessRow))).all()
        runs = (await session.scalars(select(DocumentProcessingRunRow))).all()
        assert len(processes) == 1
        assert len(runs) == 1



@pytest.mark.asyncio
async def test_resource_upload_process_poller_publishes_exact_snapshot_and_revision(
    upload_api, monkeypatch
):
    """Exercise upload API -> acceptance API -> real FilePoller -> real PDF pipeline."""
    import hashlib

    import pymupdf

    from learning_platform.infrastructure.persistence.models.learning_resource import (
        ResourceRevisionRow,
    )
    from learning_platform.pipeline.document import structure
    from learning_platform.poller import FilePoller

    client = upload_api["client"]
    organization_id = upload_api["organization_id"]

    created = await client.post(
        f"/organizations/{organization_id}",
        json={
            "title": "B5 End-to-End Publication Resource",
            "description": "Created through the organization Resource API for B5-A",
        },
    )
    assert created.status_code == 201, created.text
    resource_id = UUID(created.json()["id"])
    assert UUID(created.json()["organization_id"]) == organization_id

    # The shared upload fixture uses a deliberately tiny limit for validation
    # tests. This lifecycle case needs room for a real generated PDF.
    upload_api["app"].dependency_overrides[get_settings_dependency] = lambda: Settings(
        environment="test",
        upload_path=str(upload_api["upload_root"]),
        max_upload_size_bytes=2 * 1024 * 1024,
    )

    pdf = pymupdf.open()
    for heading, body in (
        (
            "Chapter 1: Resource Processing",
            "This chapter describes canonical source evidence, extraction, "
            "document identity, and durable learning content. " * 8,
        ),
        (
            "Chapter 2: Snapshot Publication",
            "This chapter describes immutable snapshots, publication winners, "
            "resource revisions, and recovery after worker interruption. " * 8,
        ),
    ):
        page = pdf.new_page(width=612, height=792)
        page.insert_text((72, 78), heading, fontsize=20)
        page.insert_textbox(
            pymupdf.Rect(72, 120, 530, 700), body, fontsize=12, lineheight=1.4
        )
    source_bytes = pdf.tobytes()
    pdf.close()
    expected_digest = hashlib.sha256(source_bytes).hexdigest()

    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="b5-a-real-pdf-upload",
        content=source_bytes,
        filename="b5-resource.pdf",
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["document_id"]
    document_uuid = UUID(document_id)

    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "b5-a-initial-process"},
    )
    assert accepted.status_code == 202, accepted.text
    assert accepted.json()["document_id"] == document_id

    async with upload_api["factory"]() as session:
        process = await session.get(
            DocumentProcessRow, UUID(accepted.json()["process_id"])
        )
        assert process is not None
        assert process.status == "pending"
        assert process.processing_run_id is not None
        assert str(process.processing_run_id) == accepted.json()["processing_run_id"]
        process_id = process.id
        run_id = process.processing_run_id
        logical_source = process.abs_path

    # Resource execution must use attach_resource and never fall through the
    # legacy Book assembler/readiness path.
    book_path_calls = []

    async def reject_book_path(*_args, **_kwargs):
        book_path_calls.append(True)
        raise AssertionError("Resource processing must not invoke attach_book")

    monkeypatch.setattr(structure, "attach_book", reject_book_path)

    poller = FilePoller(
        str(upload_api["upload_root"]),
        upload_api["factory"],
        service=object(),
    )
    await poller._try_process(process)

    async with upload_api["factory"]() as session:
        persisted_process = await session.get(DocumentProcessRow, process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        resource = await session.get(LearningResourceRow, resource_id)
        document = await session.get(CanonicalDocumentRow, document_uuid)
        receipt = await session.scalar(
            select(ResourceSourceUploadRow).where(
                ResourceSourceUploadRow.resource_id == resource_id,
                ResourceSourceUploadRow.document_id == document_uuid,
            )
        )
        snapshot = await session.scalar(
            select(CanonicalSourceSnapshotRow).where(
                CanonicalSourceSnapshotRow.processing_run_id == run_id
            )
        )
        artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == run_id
            )
        )
        pointer = await session.get(DocumentCurrentRunRow, document_uuid)
        revisions = list(
            (
                await session.scalars(
                    select(ResourceRevisionRow).where(
                        ResourceRevisionRow.resource_id == resource_id
                    )
                )
            ).all()
        )

        assert persisted_process is not None and persisted_process.status == "completed"
        assert run is not None and run.status == "published"
        assert resource is not None and str(resource.document_id) == document_id
        assert document is not None and document.source == logical_source
        assert receipt is not None and receipt.content_sha256 == expected_digest
        assert snapshot is not None and snapshot.processing_run_id == run_id
        assert artifact is not None
        assert artifact.canonical_source_snapshot_id == snapshot.id
        assert pointer is not None and pointer.processing_run_id == run_id
        assert len(revisions) == 1
        assert revisions[0].processing_run_id == run_id
        assert revisions[0].canonical_source_snapshot_id == snapshot.id
        assert run.provenance_json["source_integrity"]["policy"] == "receipt_sha256"
        assert run.provenance_json["source_integrity"]["receipt_id"] == str(receipt.id)
        assert run.provenance_json["source_integrity"]["expected_sha256"] == expected_digest
        assert not book_path_calls

    status = await client.get(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}"
    )
    assert status.status_code == 200, status.text
    assert status.json()["queue_status"] == "completed"
    assert status.json()["run_status"] == "published"


@pytest.mark.asyncio
async def test_restart_after_publication_commit_completes_queue_without_reprocessing(
    upload_api, monkeypatch
):
    """A worker crash after publication commit is reconciled without extraction replay."""
    import pymupdf

    from learning_platform.infrastructure.persistence.models.learning_resource import (
        ResourceRevisionRow,
    )
    from learning_platform.infrastructure.persistence.models.processing_run import (
        CanonicalSourceSnapshotRow,
        DocumentCurrentRunRow,
    )
    from learning_platform.pipeline.document import runner
    from learning_platform.poller import FilePoller

    class SimulatedWorkerTermination(BaseException):
        pass

    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    upload_api["app"].dependency_overrides[get_settings_dependency] = lambda: Settings(
        environment="test",
        upload_path=str(upload_api["upload_root"]),
        max_upload_size_bytes=2 * 1024 * 1024,
    )

    pdf = pymupdf.open()
    page = pdf.new_page(width=612, height=792)
    page.insert_text((72, 78), "Chapter 1: Crash Recovery", fontsize=20)
    page.insert_textbox(
        pymupdf.Rect(72, 120, 530, 700),
        "Publication is committed before queue completion. "
        "Restart recovery must reconcile the existing operation without "
        "rerunning PDF extraction or creating another revision. " * 8,
        fontsize=12,
        lineheight=1.4,
    )
    source_bytes = pdf.tobytes()
    pdf.close()

    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="b5-c-crash-source",
        content=source_bytes,
        filename="b5-crash-recovery.pdf",
    )
    assert uploaded.status_code == 201, uploaded.text
    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "b5-c-process"},
    )
    assert accepted.status_code == 202, accepted.text

    async with upload_api["factory"]() as session:
        process = await session.get(
            DocumentProcessRow, UUID(accepted.json()["process_id"])
        )
        assert process is not None
        process_id = process.id
        run_id = process.processing_run_id
        assert run_id is not None

    runner_calls = 0
    unit_calls = 0
    real_run_pipeline = runner.run_pipeline
    real_process_unit_pages = runner._process_unit_pages

    async def count_run_pipeline(*args, **kwargs):
        nonlocal runner_calls
        runner_calls += 1
        return await real_run_pipeline(*args, **kwargs)

    async def count_unit_processing(*args, **kwargs):
        nonlocal unit_calls
        unit_calls += 1
        return await real_process_unit_pages(*args, **kwargs)

    async def crash_before_queue_completion(*_args, **_kwargs):
        raise SimulatedWorkerTermination()

    monkeypatch.setattr(runner, "run_pipeline", count_run_pipeline)
    monkeypatch.setattr(runner, "_process_unit_pages", count_unit_processing)

    first_worker = FilePoller(
        str(upload_api["upload_root"]),
        upload_api["factory"],
        service=object(),
    )
    monkeypatch.setattr(
        first_worker, "_finish_single", crash_before_queue_completion
    )
    with pytest.raises(SimulatedWorkerTermination):
        await first_worker._try_process(process)

    async with upload_api["factory"]() as session:
        interrupted_process = await session.get(DocumentProcessRow, process_id)
        published_run = await session.get(DocumentProcessingRunRow, run_id)
        revision = await session.scalar(
            select(ResourceRevisionRow).where(
                ResourceRevisionRow.resource_id == resource_id,
                ResourceRevisionRow.processing_run_id == run_id,
            )
        )
        pointer = await session.get(
            DocumentCurrentRunRow, UUID(uploaded.json()["document_id"])
        )
        assert interrupted_process is not None and interrupted_process.status == "processing"
        assert published_run is not None and published_run.status == "published"
        assert revision is not None
        assert pointer is not None and pointer.processing_run_id == run_id
        revision_id = revision.id
        snapshot_id = revision.canonical_source_snapshot_id
        assert snapshot_id is not None

    # A fresh poller instance models a restarted worker process and session scope.
    restarted_worker = FilePoller(
        str(upload_api["upload_root"]),
        upload_api["factory"],
        service=object(),
    )
    await restarted_worker._recover_processing_rows_after_restart()
    # A duplicate delivery carrying the stale pre-crash row must re-read the
    # durable completed state and become a no-op rather than invoke the runner.
    await restarted_worker._try_process(process)
    await restarted_worker._process_pending()

    async with upload_api["factory"]() as session:
        final_process = await session.get(DocumentProcessRow, process_id)
        final_run = await session.get(DocumentProcessingRunRow, run_id)
        final_pointer = await session.get(
            DocumentCurrentRunRow, UUID(uploaded.json()["document_id"])
        )
        final_revisions = list(
            (
                await session.scalars(
                    select(ResourceRevisionRow).where(
                        ResourceRevisionRow.resource_id == resource_id
                    )
                )
            ).all()
        )
        final_snapshots = list(
            (
                await session.scalars(
                    select(CanonicalSourceSnapshotRow).where(
                        CanonicalSourceSnapshotRow.processing_run_id == run_id
                    )
                )
            ).all()
        )

        assert final_process is not None and final_process.status == "completed"
        assert final_run is not None and final_run.status == "published"
        assert final_pointer is not None and final_pointer.processing_run_id == run_id
        assert len(final_revisions) == 1
        assert final_revisions[0].id == revision_id
        assert final_revisions[0].canonical_source_snapshot_id == snapshot_id
        assert len(final_snapshots) == 1
        assert runner_calls == 1
        assert unit_calls >= 1


@pytest.mark.asyncio
async def test_failed_reprocess_preserves_current_revision_and_successful_retry_appends(
    upload_api, monkeypatch
):
    """A failed real reprocess preserves R1; a successful explicit retry appends R2."""
    import pymupdf

    from learning_platform.infrastructure.persistence.models.learning_resource import (
        ResourceRevisionRow,
    )
    from learning_platform.infrastructure.persistence.models.processing_run import (
        DocumentCurrentRunRow,
    )
    from learning_platform.pipeline.document import runner
    from learning_platform.poller import FilePoller

    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    upload_api["app"].dependency_overrides[get_settings_dependency] = lambda: Settings(
        environment="test",
        upload_path=str(upload_api["upload_root"]),
        max_upload_size_bytes=2 * 1024 * 1024,
    )

    pdf = pymupdf.open()
    page = pdf.new_page(width=612, height=792)
    page.insert_text((72, 78), "Chapter 1: Reprocess Preservation", fontsize=20)
    page.insert_textbox(
        pymupdf.Rect(72, 120, 530, 700),
        "A failed reprocessing attempt must not replace the currently published "
        "revision. A later successful retry appends a new immutable revision. " * 8,
        fontsize=12,
        lineheight=1.4,
    )
    source_bytes = pdf.tobytes()
    pdf.close()

    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="b5-d-source",
        content=source_bytes,
        filename="b5-reprocess.pdf",
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["document_id"]
    document_uuid = UUID(document_id)

    initial = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "b5-d-initial"},
    )
    assert initial.status_code == 202, initial.text
    worker = FilePoller(
        str(upload_api["upload_root"]), upload_api["factory"], service=object()
    )
    async with upload_api["factory"]() as session:
        initial_process = await session.get(
            DocumentProcessRow, UUID(initial.json()["process_id"])
        )
    assert initial_process is not None
    await worker._try_process(initial_process)

    async with upload_api["factory"]() as session:
        first_process = await session.get(
            DocumentProcessRow, UUID(initial.json()["process_id"])
        )
        first_run = await session.get(
            DocumentProcessingRunRow, UUID(initial.json()["processing_run_id"])
        )
        first_revision = await session.scalar(
            select(ResourceRevisionRow).where(
                ResourceRevisionRow.resource_id == resource_id
            )
        )
        pointer = await session.get(DocumentCurrentRunRow, document_uuid)
        assert first_process is not None and first_process.status == "completed"
        assert first_run is not None and first_run.status == "published"
        assert first_revision is not None
        assert pointer is not None and pointer.processing_run_id == first_run.id
        first_revision_identity = (
            first_revision.id,
            first_revision.revision_number,
            first_revision.document_id,
            first_revision.processing_run_id,
            first_revision.canonical_source_snapshot_id,
            first_revision.created_by_principal_id,
            first_revision.created_by_sub,
        )

    reprocess = await client.post(
        f"/organizations/{organization_id}/{resource_id}/reprocess",
        headers={"Idempotency-Key": "b5-d-failing-reprocess"},
    )
    assert reprocess.status_code == 202, reprocess.text
    async with upload_api["factory"]() as session:
        failed_process = await session.get(
            DocumentProcessRow, UUID(reprocess.json()["process_id"])
        )
        assert failed_process is not None
        failed_process.max_retries = 1
        await session.commit()

    real_process_unit_pages = runner._process_unit_pages

    extraction_failure_calls = 0

    async def fail_extraction(*_args, **_kwargs):
        nonlocal extraction_failure_calls
        extraction_failure_calls += 1
        raise RuntimeError("B5-D injected extraction failure")

    monkeypatch.setattr(runner, "_process_unit_pages", fail_extraction)
    async with upload_api["factory"]() as session:
        failed_process = await session.get(
            DocumentProcessRow, UUID(reprocess.json()["process_id"])
        )
    assert failed_process is not None
    await worker._try_process(failed_process)
    monkeypatch.setattr(runner, "_process_unit_pages", real_process_unit_pages)
    assert extraction_failure_calls >= 1, "The injected extraction failure was not exercised"

    async with upload_api["factory"]() as session:
        failed_process = await session.get(
            DocumentProcessRow, UUID(reprocess.json()["process_id"])
        )
        failed_run = await session.get(
            DocumentProcessingRunRow, UUID(reprocess.json()["processing_run_id"])
        )
        pointer = await session.get(DocumentCurrentRunRow, document_uuid)
        revisions = list(
            (
                await session.scalars(
                    select(ResourceRevisionRow)
                    .where(ResourceRevisionRow.resource_id == resource_id)
                    .order_by(ResourceRevisionRow.revision_number)
                )
            ).all()
        )
        assert failed_process is not None and failed_process.status == "failed"
        assert failed_run is not None and failed_run.status == "failed"
        assert pointer is not None and pointer.processing_run_id == first_revision_identity[3]
        assert len(revisions) == 1
        assert (
            revisions[0].id,
            revisions[0].revision_number,
            revisions[0].document_id,
            revisions[0].processing_run_id,
            revisions[0].canonical_source_snapshot_id,
            revisions[0].created_by_principal_id,
            revisions[0].created_by_sub,
        ) == first_revision_identity

    retry = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/"
        f"{reprocess.json()['process_id']}/retry",
        headers={"Idempotency-Key": "b5-d-successful-explicit-retry"},
    )
    assert retry.status_code == 202, retry.text
    assert retry.json()["process_id"] != reprocess.json()["process_id"]
    assert retry.json()["processing_run_id"] != reprocess.json()["processing_run_id"]
    assert retry.json()["document_id"] == document_id

    async with upload_api["factory"]() as session:
        retry_process = await session.get(
            DocumentProcessRow, UUID(retry.json()["process_id"])
        )
    assert retry_process is not None
    await worker._try_process(retry_process)

    async with upload_api["factory"]() as session:
        failed_process = await session.get(
            DocumentProcessRow, UUID(reprocess.json()["process_id"])
        )
        failed_run = await session.get(
            DocumentProcessingRunRow, UUID(reprocess.json()["processing_run_id"])
        )
        successful_process = await session.get(
            DocumentProcessRow, UUID(retry.json()["process_id"])
        )
        successful_run = await session.get(
            DocumentProcessingRunRow, UUID(retry.json()["processing_run_id"])
        )
        pointer = await session.get(DocumentCurrentRunRow, document_uuid)
        revisions = list(
            (
                await session.scalars(
                    select(ResourceRevisionRow)
                    .where(ResourceRevisionRow.resource_id == resource_id)
                    .order_by(ResourceRevisionRow.revision_number)
                )
            ).all()
        )
        assert failed_process is not None and failed_process.status == "failed"
        assert failed_run is not None and failed_run.status == "failed"
        assert successful_process is not None and successful_process.status == "completed"
        assert successful_run is not None and successful_run.status == "published"
        assert pointer is not None and pointer.processing_run_id == successful_run.id
        assert len(revisions) == 2
        assert (
            revisions[0].id,
            revisions[0].revision_number,
            revisions[0].document_id,
            revisions[0].processing_run_id,
            revisions[0].canonical_source_snapshot_id,
            revisions[0].created_by_principal_id,
            revisions[0].created_by_sub,
        ) == first_revision_identity
        assert revisions[1].revision_number == first_revision_identity[1] + 1
        assert revisions[1].processing_run_id == successful_run.id
        assert revisions[1].canonical_source_snapshot_id is not None
        assert revisions[1].id != revisions[0].id
        assert await LearningResourceRepository(session).find_revision_for_run(
            resource_id, failed_run.id
        ) is None


@pytest.mark.asyncio
async def test_retry_without_any_retry_permission_is_denied_before_resource_reads(
    upload_api, monkeypatch
):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="retry-no-authority-source",
        content=b"%PDF-1.7\\nretry authorization ordering",
    )
    assert uploaded.status_code == 201, uploaded.text
    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "retry-no-authority-parent"},
    )
    assert accepted.status_code == 202, accepted.text
    process_id = UUID(accepted.json()["process_id"])

    async with upload_api["factory"]() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "failed"
        run.status = "failed"
        await session.execute(
            delete(RolePermissionRow).where(
                RolePermissionRow.role_key == "resource_uploader",
                RolePermissionRow.permission_key.in_(
                    {
                        "document.process",
                        "document.reprocess",
                        "learning_resource.publish",
                    }
                ),
            )
        )
        await session.commit()

    async def _unexpected_resource_read(*_args, **_kwargs):
        raise AssertionError("Resource lookup occurred before retry authorization")

    async def _unexpected_process_read(*_args, **_kwargs):
        raise AssertionError("DocumentProcess lookup occurred before retry authorization")

    monkeypatch.setattr(
        LearningResourceRepository,
        "find_by_id_for_organization",
        _unexpected_resource_read,
    )
    monkeypatch.setattr(AsyncSession, "scalar", _unexpected_process_read)

    response = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
        headers={"Idempotency-Key": "retry-without-authority"},
    )
    assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_retry_with_wrong_operation_capability_does_not_disclose_process(
    upload_api, monkeypatch
):
    client = upload_api["client"]
    organization_id = upload_api["organization_id"]
    resource_id = upload_api["resource_id"]
    uploaded = await _upload(
        client,
        organization_id,
        resource_id,
        key="retry-wrong-capability-source",
        content=b"%PDF-1.7\\nretry operation capability",
    )
    assert uploaded.status_code == 201, uploaded.text
    accepted = await client.post(
        f"/organizations/{organization_id}/{resource_id}/process",
        headers={"Idempotency-Key": "retry-wrong-capability-parent"},
    )
    assert accepted.status_code == 202, accepted.text
    process_id = UUID(accepted.json()["process_id"])

    async with upload_api["factory"]() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None
        run = await session.get(DocumentProcessingRunRow, process.processing_run_id)
        assert run is not None
        process.status = "failed"
        run.status = "failed"
        # Retain the reprocess capability but remove initial-process authority.
        await session.execute(
            delete(RolePermissionRow).where(
                RolePermissionRow.role_key == "resource_uploader",
                RolePermissionRow.permission_key == "document.process",
            )
        )
        await session.commit()

    async def _unexpected_resource_read(*_args, **_kwargs):
        raise AssertionError("Resource lookup occurred for an unauthorized operation")

    monkeypatch.setattr(
        LearningResourceRepository,
        "find_by_id_for_organization",
        _unexpected_resource_read,
    )
    response = await client.post(
        f"/organizations/{organization_id}/{resource_id}/processing/{process_id}/retry",
        headers={"Idempotency-Key": "retry-wrong-operation-capability"},
    )
    assert response.status_code == 404, response.text
    async with upload_api["factory"]() as session:
        assert len((await session.scalars(select(DocumentProcessRow))).all()) == 1
        assert len((await session.scalars(select(DocumentProcessingRunRow))).all()) == 1

