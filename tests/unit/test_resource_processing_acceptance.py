"""Authorization-at-acceptance tests for Resource-owned processing jobs."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.core.source_identity import document_id_for_path
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.authorization_catalog import (
    PermissionRow,
    RolePermissionRow,
    RoleRow,
)
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.group import MemberRoleAssignmentRow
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
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.services.learning_resource_processing_service import (
    LearningResourceProcessingService,
)
from learning_platform.services.learning_resource_service import LearningResourceService
from learning_platform.services.organization_authorization_service import (
    OrganizationPermissionDenied,
)


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


@pytest.mark.asyncio
async def test_accepted_resource_job_survives_later_permission_revocation(
    session_factory, tmp_path
):
    source_path = tmp_path / "resource-source.pdf"
    source_path.write_bytes(b"%PDF-1.7 synthetic test source")
    issuer = "https://identity.example.test"
    subject = "resource-collaborator"
    organization_id = uuid4()
    principal_id = uuid4()
    document_id = document_id_for_path(str(source_path.resolve()))

    async with session_factory() as session:
        organization = OrganizationRow(
            id=organization_id,
            slug="resource-processing-org",
            name="Resource Processing Org",
            status="active",
        )
        principal = PrincipalRow(id=principal_id, status="active")
        role = RoleRow(
            key="resource_processor",
            name="Resource Processor",
            description="Test processing role",
        )
        session.add_all([organization, principal, role])
        permissions = {
            "document.upload",
            "document.process",
            "document.reprocess",
            "learning_resource.publish",
            "learning_resource.update",
        }
        session.add_all(
            [PermissionRow(key=key, description=key) for key in permissions]
        )
        # Flush referenced role and permission rows before inserting their
        # association rows; SQLite enforces these foreign keys immediately.
        await session.flush()
        session.add_all(
            [
                RolePermissionRow(
                    role_key="resource_processor",
                    permission_key=permission,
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
        session.add_all([identity, membership])
        await session.flush()

        assignment = MemberRoleAssignmentRow(
            id=uuid4(),
            organization_id=organization_id,
            membership_id=membership.id,
            role_key="resource_processor",
            status="active",
        )
        session.add(assignment)
        document = CanonicalDocumentRow(
            id=document_id,
            source=str(source_path.resolve()),
            title="Resource source",
            owner_sub=subject,
            metadata_json={},
            nodes_json=[],
        )
        session.add(document)
        await session.flush()

        resource = await LearningResourceRepository(session).create(
            owner_sub=subject,
            title="Collaborative Resource",
            organization_id=organization_id,
            created_by_principal_id=principal_id,
        )
        await LearningResourceRepository(session).attach_document_for_organization(
            resource.id, organization_id, document_id
        )

        service = LearningResourceService(session)
        processing_service = LearningResourceProcessingService(session)

        uploaded_path = tmp_path / "second-resource-source.pdf"
        uploaded_path.write_bytes(b"%PDF-1.7 source attachment test")
        upload_resource = await LearningResourceRepository(session).create(
            owner_sub=subject,
            title="Source Attachment Resource",
            organization_id=organization_id,
            created_by_principal_id=principal_id,
        )
        attached_resource = await service.attach_uploaded_source(
            issuer=issuer,
            subject_identity=subject,
            organization_id=organization_id,
            resource_id=upload_resource.id,
            source_path=str(uploaded_path.resolve()),
        )
        assert attached_resource.document_id == document_id_for_path(
            str(uploaded_path.resolve())
        )
        attached_document = await session.get(
            CanonicalDocumentRow, attached_resource.document_id
        )
        assert attached_document is not None
        assert attached_document.owner_sub == subject
        assert attached_document.source == str(uploaded_path.resolve())

        with pytest.raises(ValueError, match="already has its immutable source"):
            await service.attach_uploaded_source(
                issuer=issuer,
                subject_identity=subject,
                organization_id=organization_id,
                resource_id=resource.id,
                source_path=str(uploaded_path.resolve()),
            )
        with pytest.raises(ValueError, match="no published revision to reprocess"):
            await processing_service.enqueue_resource_processing(
                issuer=issuer,
                subject_identity=subject,
                organization_id=organization_id,
                resource_id=resource.id,
                operation="reprocess",
                idempotency_key="resource-reprocess-before-publish",
            )

        process = await processing_service.enqueue_resource_processing(
            issuer=issuer,
            subject_identity=subject,
            organization_id=organization_id,
            resource_id=resource.id,
            operation="initial_process",
            idempotency_key="resource-initial-acceptance",
        )
        run_id = process.processing_run_id
        resource_id = resource.id
        await session.commit()

        # Revocation after durable acceptance must not cancel or rewrite the job.
        assignment.status = "revoked"
        await session.flush()
        with pytest.raises(OrganizationPermissionDenied):
            await processing_service.enqueue_resource_processing(
                issuer=issuer,
                subject_identity=subject,
                organization_id=organization_id,
                resource_id=resource_id,
                operation="initial_process",
                idempotency_key="resource-initial-after-revocation",
            )
        with pytest.raises(OrganizationPermissionDenied):
            await processing_service.enqueue_resource_processing(
                issuer=issuer,
                subject_identity=subject,
                organization_id=organization_id,
                resource_id=resource_id,
                operation="reprocess",
                idempotency_key="resource-reprocess-after-revocation",
            )

        run = await ProcessingRunRepository(session).find_run(run_id)
        assert run is not None
        assert run.status == "queued"
        assert run.provenance_json["operation_type"] == "learning_resource"
        assert run.provenance_json["resource_id"] == str(resource_id)
        assert run.provenance_json["organization_id"] == str(organization_id)
        assert run.provenance_json["initiating_principal_id"] == str(principal_id)
        assert run.provenance_json["initiating_subject"] == subject
        assert run.provenance_json["document_process_id"] == str(process.id)
        assert process.status == "pending"
