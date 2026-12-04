"""Negative-path persistence coverage for Learning Resource v1 (Phase 1, B2).

SQLite with FK enforcement (PRAGMA foreign_keys=ON per connection) so that
composite-FK and unique-constraint violations surface like they do on
PostgreSQL. Happy-path coverage lives in test_learning_resource_persistence.py.
"""

from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.authorization.service import AuthorizationContext
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    CourseLearningResourceRow,
    ResourceRevisionRow,
)
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow, PrincipalRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.course_learning_resource import (
    CourseLearningResourceRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.models.learning_resource import ResourceMetadataPatch, SourceRole
from learning_platform.services.learning_resource_service import LearningResourceService


def _fk_engine(path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{path}")

    @event.listens_for(engine.sync_engine, "connect")
    def _pragma(dbapi_conn, _record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


async def _session_factory(tmp_path):
    engine = _fk_engine(tmp_path / "negative.db")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def _seed_scope(session):
    principal = PrincipalRow(id=uuid4())
    organization = OrganizationRow(id=uuid4(), slug=f"org-{uuid4().hex[:8]}", name="Test Org")
    session.add_all([principal, organization])
    await session.flush()
    return organization.id, principal.id


def _authorization_context(organization_id, principal_id):
    return AuthorizationContext(
        organization_id=organization_id, principal_id=principal_id,
        membership_id=uuid4(), role_keys=frozenset(),
        permissions=frozenset({"learning_resource.create", "document.upload"}),
    )


async def _seed_document(session, owner_sub="owner1"):
    document = CanonicalDocumentRow(
        id=uuid4(), source="seed", title="Seed Doc", owner_sub=owner_sub
    )
    session.add(document)
    await session.flush()
    return document.id


async def _seed_published_graph(session, owner_sub="owner1"):
    """Canonical document with one published run, snapshot, current pointer, artifact.

    Flushes in dependency stages (run, then snapshot/pointer, then artifact):
    the pre-existing processing-run models carry a self-referential FK that
    defeats single-flush unit-of-work ordering when FKs are enforced.
    """
    document_id = await _seed_document(session, owner_sub)
    run_id, snapshot_id = uuid4(), uuid4()
    session.add(
        DocumentProcessingRunRow(
            id=run_id, document_id=document_id, run_sequence=1, status="published",
            provenance_json={}, detail_json={},
        )
    )
    await session.flush()
    session.add(
        CanonicalSourceSnapshotRow(
            id=snapshot_id, document_id=document_id, processing_run_id=run_id,
            source="s", title="t", source_digest="d",
        )
    )
    session.add(DocumentCurrentRunRow(document_id=document_id, processing_run_id=run_id))
    await session.flush()
    session.add(
        DocumentProcessingRunArtifactRow(
            id=uuid4(), document_id=document_id, processing_run_id=run_id,
            canonical_source_snapshot_id=snapshot_id,
        )
    )
    await session.flush()
    return document_id, run_id, snapshot_id


@pytest.mark.asyncio
async def test_duplicate_document_attach_rejected(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        repository = LearningResourceRepository(session)
        document_id = await _seed_document(session)
        first = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="First")
        await repository.attach_document(first.id, organization_id, document_id)
        await session.commit()
        second = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Second")
        await session.commit()
        with pytest.raises(IntegrityError):
            await repository.attach_document(second.id, organization_id, document_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_cross_owner_document_attach_rejected(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        repository = LearningResourceRepository(session)
        foreign_id = await _seed_document(session, owner_sub="owner2")
        resource = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Mine")
        with pytest.raises(ValueError, match="different owner"):
            await repository.attach_document(resource.id, organization_id, foreign_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_null_owner_document_attach_rejected(tmp_path):
    """Legacy documents without owner_sub can never satisfy the owner-matching FK."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        repository = LearningResourceRepository(session)
        legacy_id = await _seed_document(session, owner_sub=None)
        resource = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Mine")
        with pytest.raises(ValueError, match="missing or has a different owner"):
            await repository.attach_document(resource.id, organization_id, legacy_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_reattach_different_document_rejected(tmp_path):
    """v1 immutability: an attached resource cannot be re-pointed at another document."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        repository = LearningResourceRepository(session)
        first_id = await _seed_document(session)
        second_id = await _seed_document(session)
        resource = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Mine")
        await repository.attach_document(resource.id, organization_id, first_id)
        with pytest.raises(ValueError, match="cannot replace"):
            await repository.attach_document(resource.id, organization_id, second_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_mismatched_revision_row_rejected_by_fk(tmp_path):
    """Raw revision rows pinning another document's snapshot die at the composite FK."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        repository = LearningResourceRepository(session)
        document_id = await _seed_document(session)
        resource = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Mine")
        await repository.attach_document(resource.id, organization_id, document_id)
        session.add(
            ResourceRevisionRow(
                id=uuid4(), resource_id=resource.id, revision_number=1,
                document_id=uuid4(), processing_run_id=uuid4(),
                canonical_source_snapshot_id=uuid4(), created_by_sub="owner1",
            )
        )
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_cross_document_revision_binding_rejected_by_fk(tmp_path):
    """Composite FKs must reject revisions combining valid records from
    different documents: document A pinned with document B's run/snapshot,
    and run A paired with document B's snapshot."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        repository = LearningResourceRepository(session)
        doc_a, run_a, snap_a = await _seed_published_graph(session, "owner1")
        doc_b, run_b, snap_b = await _seed_published_graph(session, "owner1")
        resource = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Mine")
        await repository.attach_document(resource.id, organization_id, doc_a)
        # Capture the plain id: ORM attribute access after rollback would
        # trigger implicit IO, which async sessions forbid.
        resource_id = resource.id
        # Commit the setup: both invalid attempts below must fail on the
        # mismatched combination while all referenced rows exist. Without this,
        # a rollback would remove the seed and any failure would prove only
        # that missing rows violate foreign keys.
        await session.commit()
        session.add(
            ResourceRevisionRow(
                id=uuid4(), resource_id=resource_id, revision_number=1,
                document_id=doc_a, processing_run_id=run_b,
                canonical_source_snapshot_id=snap_b, created_by_sub="owner1",
            )
        )
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
        session.add(
            ResourceRevisionRow(
                id=uuid4(), resource_id=resource_id, revision_number=1,
                document_id=doc_a, processing_run_id=run_a,
                canonical_source_snapshot_id=snap_b, created_by_sub="owner1",
            )
        )
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
        # Positive control: the valid combination succeeds, proving the
        # referenced rows survived both rollbacks and the rejections above
        # were on the mismatched combination, not on missing rows.
        session.add(
            ResourceRevisionRow(
                id=uuid4(), resource_id=resource_id, revision_number=1,
                document_id=doc_a, processing_run_id=run_a,
                canonical_source_snapshot_id=snap_a, created_by_sub="owner1",
            )
        )
        await session.flush()
    await engine.dispose()


@pytest.mark.asyncio
async def test_duplicate_association_rejected(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        associations = CourseLearningResourceRepository(session)
        course = CourseRow(id=uuid4(), title="Mechanics", description="", organization_id=organization_id)
        session.add(course)
        resources = LearningResourceRepository(session)
        resource = await resources.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Physics")
        await associations.add(
            course.id, resource.id, organization_id, SourceRole.PRIMARY_TEXTBOOK,
            0, None, "owner1", principal_id
        )
        with pytest.raises(ValueError, match="already associated"):
            await associations.add(
                course.id, resource.id, organization_id, SourceRole.OTHER,
                1, None, "owner1", principal_id
            )
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_ghost_course_association_rejected_by_fk(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        resources = LearningResourceRepository(session)
        resource = await resources.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Physics")
        session.add(
            CourseLearningResourceRow(
                course_id=uuid4(), learning_resource_id=resource.id,
                organization_id=organization_id,
                source_role=SourceRole.OTHER.value, created_by_sub="owner1",
            )
        )
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_record_published_snapshot_success_and_idempotent(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        service = LearningResourceService(session)
        document_id, run_id, snapshot_id = await _seed_published_graph(session)
        resource = await service.create_resource(context=_authorization_context(organization_id, principal_id), actor_sub="owner1", title="Physics")
        await service.attach_document(_authorization_context(organization_id, principal_id), resource.id, document_id)
        first = await service.record_published_snapshot(
            resource.id, document_id, run_id, snapshot_id, "owner1"
        )
        assert first.revision_number == 1
        second = await service.record_published_snapshot(
            resource.id, document_id, run_id, snapshot_id, "owner1"
        )
        assert second.id == first.id
        assert second.revision_number == 1
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_record_published_snapshot_mismatch_rejected(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        service = LearningResourceService(session)
        document_id, run_id, _snapshot_id = await _seed_published_graph(session)
        resource = await service.create_resource(context=_authorization_context(organization_id, principal_id), actor_sub="owner1", title="Physics")
        await service.attach_document(_authorization_context(organization_id, principal_id), resource.id, document_id)
        with pytest.raises(ValueError, match="does not select"):
            await service.record_published_snapshot(
                resource.id, document_id, run_id, uuid4(), "owner1"
            )
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_metadata_update_creates_no_revision(tmp_path):
    """Metadata edits change the resource row only; revision history stays empty."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_id, principal_id = await _seed_scope(session)
        repository = LearningResourceRepository(session)
        document_id = await _seed_document(session)
        resource = await repository.create(organization_id=organization_id, created_by_principal_id=principal_id, actor_sub="owner1", title="Physics")
        await repository.attach_document(resource.id, organization_id, document_id)
        await repository.update_metadata(
            resource.id, organization_id, ResourceMetadataPatch(subject="Physics"),
            actor_principal_id=principal_id,
        )
        assert resource.subject == "Physics"
        revisions = await repository.list_revisions(resource.id)
        assert revisions == []
        current = await repository.get_current_revision(resource.id)
        assert current is None
        rows = (
            await session.execute(
                select(ResourceRevisionRow).where(
                    ResourceRevisionRow.resource_id == resource.id
                )
            )
        ).scalars().all()
        assert rows == []
    await engine.dispose()


@pytest.mark.asyncio
async def test_cross_organization_course_resource_association_rejected(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        organization_a, principal_a = await _seed_scope(session)
        organization_b, principal_b = await _seed_scope(session)
        course = CourseRow(
            id=uuid4(), title="Course A", description="",
            organization_id=organization_a,
        )
        session.add(course)
        resources = LearningResourceRepository(session)
        resource = await resources.create(
            organization_id=organization_b,
            created_by_principal_id=principal_b,
            actor_sub="member-b",
            title="Resource B",
        )
        await session.flush()
        session.add(CourseLearningResourceRow(
            course_id=course.id,
            learning_resource_id=resource.id,
            organization_id=organization_a,
            source_role=SourceRole.OTHER.value,
            created_by_sub="member-a",
            created_by_principal_id=principal_a,
        ))
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
    await engine.dispose()
