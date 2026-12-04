"""PostgreSQL races for Resource-scoped source upload receipt serialization."""

from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.config import get_settings
from learning_platform.infrastructure.persistence.engine import create_engine
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.authorization_catalog import (
    PermissionRow,
    RolePermissionRow,
    RoleRow,
)
from learning_platform.infrastructure.persistence.models.group import MemberRoleAssignmentRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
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
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.services.learning_resource_service import LearningResourceService

pytestmark = pytest.mark.server

_ISSUER = "https://identity.example.test"


@pytest.fixture
async def session_factory():
    settings = get_settings()
    database = make_url(settings.database_url).database
    if database != "book_redesign_agent_test":
        raise RuntimeError(
            "Resource upload concurrency qualification is restricted to the dedicated "
            "book_redesign_agent_test database"
        )
    engine = create_engine(settings)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        yield factory
    finally:
        # The external qualification runner owns disposal of this dedicated DB.
        await engine.dispose()


async def _seed_resource(session):
    organization_id = uuid4()
    principal_id = uuid4()
    subject = f"resource-upload-concurrency-{uuid4().hex}"
    role_key = f"resource_upload_race_{organization_id.hex[:8]}"
    organization = OrganizationRow(
        id=organization_id,
        slug=f"resource-upload-race-{organization_id.hex[:8]}",
        name="Resource upload race",
        status="active",
    )
    principal = PrincipalRow(id=principal_id, status="active")
    role = RoleRow(
        key=role_key,
        name="Resource Upload Race",
        description="Concurrency test role",
    )
    session.add_all([organization, principal, role])
    permissions = {"document.upload", "learning_resource.update"}
    existing_permissions = {
        row.key
        for row in (
            await session.scalars(
                select(PermissionRow).where(PermissionRow.key.in_(permissions))
            )
        ).all()
    }
    session.add_all(
        [
            PermissionRow(key=key, description=key)
            for key in permissions - existing_permissions
        ]
    )
    await session.flush()
    session.add_all(
        [
            RolePermissionRow(role_key=role_key, permission_key=permission)
            for permission in permissions
        ]
    )
    membership = OrganizationMembershipRow(
        id=uuid4(),
        organization_id=organization_id,
        principal_id=principal_id,
        status="active",
    )
    identity = ExternalIdentityRow(
        id=uuid4(),
        principal_id=principal_id,
        issuer=_ISSUER,
        subject=subject,
    )
    session.add_all([membership, identity])
    await session.flush()
    session.add(
        MemberRoleAssignmentRow(
            id=uuid4(),
            organization_id=organization_id,
            membership_id=membership.id,
            role_key=role_key,
            status="active",
        )
    )
    resource = await LearningResourceRepository(session).create(
        owner_sub=subject,
        title="Concurrent source upload",
        organization_id=organization_id,
        created_by_principal_id=principal_id,
    )
    await session.commit()
    return resource.id, organization_id, principal_id, subject


async def _upload_transaction(
    session_factory,
    *,
    resource_id,
    organization_id,
    principal_id,
    subject,
    upload_id,
    key_digest,
    content_digest,
    filename,
    source_path,
):
    async with session_factory() as session:
        service = LearningResourceService(session)
        resource, actor_id, receipt = await service.begin_source_upload(
            issuer=_ISSUER,
            subject_identity=subject,
            organization_id=organization_id,
            resource_id=resource_id,
        )
        assert actor_id == principal_id
        if receipt is not None:
            outcome = (
                "replay"
                if receipt.idempotency_key_sha256 == key_digest
                else "conflict"
            )
            result = (outcome, receipt.upload_id, receipt.document_id)
            await session.rollback()
            return result
        receipt = await service.complete_source_upload(
            resource=resource,
            principal_id=actor_id,
            organization_id=organization_id,
            source_path=str(source_path),
            upload_id=upload_id,
            idempotency_key_sha256=key_digest,
            content_sha256=content_digest,
            filename=filename,
            media_type="application/pdf",
        )
        await session.commit()
        return "created", receipt.upload_id, receipt.document_id


@pytest.mark.asyncio
async def test_concurrent_same_key_same_payload_creates_one_receipt(
    session_factory, tmp_path
):
    import hashlib

    from learning_platform.api.resource_upload_storage import resource_upload_id

    async with session_factory() as session:
        resource_id, organization_id, principal_id, subject = await _seed_resource(session)

    key_digest = hashlib.sha256(b"same-key").hexdigest()
    upload_id = resource_upload_id(resource_id, key_digest)
    source_path = tmp_path / f"{upload_id}.pdf"
    source_path.write_bytes(b"%PDF-1.7\nconcurrent same payload")
    content_digest = hashlib.sha256(source_path.read_bytes()).hexdigest()

    async def attempt():
        return await _upload_transaction(
            session_factory,
            resource_id=resource_id,
            organization_id=organization_id,
            principal_id=principal_id,
            subject=subject,
            upload_id=upload_id,
            key_digest=key_digest,
            content_digest=content_digest,
            filename="source.pdf",
            source_path=source_path,
        )

    results = await asyncio.gather(attempt(), attempt())
    assert results[0][1:] == results[1][1:]
    assert {result[0] for result in results} == {"created", "replay"}

    async with session_factory() as session:
        receipts = (
            await session.scalars(
                select(ResourceSourceUploadRow).where(
                    ResourceSourceUploadRow.resource_id == resource_id
                )
            )
        ).all()
        assert len(receipts) == 1


@pytest.mark.asyncio
async def test_concurrent_different_keys_have_one_attachment_winner(
    session_factory, tmp_path
):
    import hashlib

    from learning_platform.api.resource_upload_storage import resource_upload_id

    async with session_factory() as session:
        resource_id, organization_id, principal_id, subject = await _seed_resource(session)

    async def attempt(key: str):
        key_digest = hashlib.sha256(key.encode("ascii")).hexdigest()
        upload_id = resource_upload_id(resource_id, key_digest)
        source_path = tmp_path / f"{upload_id}.pdf"
        source_path.write_bytes(f"%PDF-1.7\n{key}".encode("ascii"))
        content_digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
        return await _upload_transaction(
            session_factory,
            resource_id=resource_id,
            organization_id=organization_id,
            principal_id=principal_id,
            subject=subject,
            upload_id=upload_id,
            key_digest=key_digest,
            content_digest=content_digest,
            filename="source.pdf",
            source_path=source_path,
        )

    results = await asyncio.gather(attempt("key-a"), attempt("key-b"))
    assert sorted(result[0] for result in results) == ["conflict", "created"]
    assert len({result[2] for result in results}) == 1

    async with session_factory() as session:
        receipts = (
            await session.scalars(
                select(ResourceSourceUploadRow).where(
                    ResourceSourceUploadRow.resource_id == resource_id
                )
            )
        ).all()
        assert len(receipts) == 1
