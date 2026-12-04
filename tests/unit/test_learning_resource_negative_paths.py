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

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    CourseLearningResourceRow,
    ResourceRevisionRow,
)
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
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


async def _seed_document(session, owner_sub="owner1"):
    document = CanonicalDocumentRow(
        id=uuid4(), source="seed", title="Seed Doc", owner_sub=owner_sub
    )
    session.add(document)
    await session.flush()
    return document.id




async def _resource_scope(session):
    organization = await session.scalar(select(OrganizationRow).limit(1))
    if organization is None:
        organization = OrganizationRow(
            id=uuid4(), slug="resource-test-org", name="Resource Test Org", status="active"
        )
        session.add(organization)
    principal = await session.scalar(select(PrincipalRow).limit(1))
    if principal is None:
        principal = PrincipalRow(id=uuid4(), status="active")
        session.add(principal)
    await session.flush()
    return organization, principal


async def _create_resource(session, repository, *, owner_sub, title):
    organization, principal = await _resource_scope(session)
    return await repository.create(
        owner_sub=owner_sub, title=title, organization_id=organization.id,
        created_by_principal_id=principal.id,
    )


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
        repository = LearningResourceRepository(session)
        document_id = await _seed_document(session)
        first = await _create_resource(session, repository, owner_sub="owner1", title="First")
        await repository.attach_document(first.id, "owner1", document_id)
        await session.commit()
        second = await _create_resource(session, repository, owner_sub="owner1", title="Second")
        await session.commit()
        with pytest.raises(IntegrityError):
            await repository.attach_document(second.id, "owner1", document_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_cross_owner_document_attach_rejected(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        repository = LearningResourceRepository(session)
        foreign_id = await _seed_document(session, owner_sub="owner2")
        resource = await _create_resource(session, repository, owner_sub="owner1", title="Mine")
        with pytest.raises(ValueError, match="different owner"):
            await repository.attach_document(resource.id, "owner1", foreign_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_null_owner_document_attach_rejected(tmp_path):
    """Legacy documents without owner_sub can never satisfy the owner-matching FK."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        repository = LearningResourceRepository(session)
        legacy_id = await _seed_document(session, owner_sub=None)
        resource = await _create_resource(session, repository, owner_sub="owner1", title="Mine")
        with pytest.raises(ValueError, match="missing or has a different owner"):
            await repository.attach_document(resource.id, "owner1", legacy_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_reattach_different_document_rejected(tmp_path):
    """v1 immutability: an attached resource cannot be re-pointed at another document."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        repository = LearningResourceRepository(session)
        first_id = await _seed_document(session)
        second_id = await _seed_document(session)
        resource = await _create_resource(session, repository, owner_sub="owner1", title="Mine")
        await repository.attach_document(resource.id, "owner1", first_id)
        with pytest.raises(ValueError, match="cannot replace"):
            await repository.attach_document(resource.id, "owner1", second_id)
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_mismatched_revision_row_rejected_by_fk(tmp_path):
    """Raw revision rows pinning another document's snapshot die at the composite FK."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        repository = LearningResourceRepository(session)
        document_id = await _seed_document(session)
        resource = await _create_resource(session, repository, owner_sub="owner1", title="Mine")
        await repository.attach_document(resource.id, "owner1", document_id)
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
        repository = LearningResourceRepository(session)
        doc_a, run_a, snap_a = await _seed_published_graph(session, "owner1")
        doc_b, run_b, snap_b = await _seed_published_graph(session, "owner1")
        resource = await _create_resource(session, repository, owner_sub="owner1", title="Mine")
        await repository.attach_document(resource.id, "owner1", doc_a)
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
        associations = CourseLearningResourceRepository(session)
        resources = LearningResourceRepository(session)
        resource = await _create_resource(
            session, resources, owner_sub="owner1", title="Physics"
        )
        course = CourseRow(
            id=uuid4(), title="Mechanics", description="",
            organization_id=resource.organization_id,
        )
        session.add(course)
        await associations.add_for_organization(
            course.id, resource.id, resource.organization_id,
            SourceRole.PRIMARY_TEXTBOOK, 0, None, "owner1",
            resource.created_by_principal_id,
        )
        with pytest.raises(ValueError, match="already associated"):
            await associations.add_for_organization(
                course.id, resource.id, resource.organization_id,
                SourceRole.OTHER, 1, None, "owner1", resource.created_by_principal_id,
            )
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_ghost_course_association_rejected_by_fk(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        resources = LearningResourceRepository(session)
        resource = await _create_resource(session, resources, owner_sub="owner1", title="Physics")
        session.add(
            CourseLearningResourceRow(
                course_id=uuid4(), learning_resource_id=resource.id,
                organization_id=resource.organization_id,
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
        service = LearningResourceService(session)
        document_id, run_id, snapshot_id = await _seed_published_graph(session)
        resource = await _create_resource(
            session, LearningResourceRepository(session), owner_sub="owner1", title="Physics"
        )
        repository = LearningResourceRepository(session)
        await repository.attach_document(resource.id, "owner1", document_id)
        first = await repository.create_revision_for_snapshot(
            resource.id,
            document_id,
            run_id,
            snapshot_id,
            "owner1",
            created_by_principal_id=resource.created_by_principal_id,
        )
        assert first.revision_number == 1
        assert first.created_by_principal_id == resource.created_by_principal_id
        second = await LearningResourceRepository(session).create_revision_for_snapshot(
            resource.id,
            document_id,
            run_id,
            snapshot_id,
            "owner1",
            created_by_principal_id=resource.created_by_principal_id,
        )
        assert second.id == first.id
        assert second.revision_number == 1
        assert second.created_by_principal_id == resource.created_by_principal_id
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_revision_principal_provenance_restricts_principal_deletion(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        repository = LearningResourceRepository(session)
        document_id, run_id, snapshot_id = await _seed_published_graph(session)
        resource = await _create_resource(
            session, repository, owner_sub="owner1", title="Physics"
        )
        await repository.attach_document(resource.id, "owner1", document_id)
        principal_id = resource.created_by_principal_id
        await repository.create_revision_for_snapshot(
            resource.id,
            document_id,
            run_id,
            snapshot_id,
            "owner1",
            created_by_principal_id=principal_id,
        )
        await session.commit()
        principal = await session.get(PrincipalRow, principal_id)
        assert principal is not None
        await session.delete(principal)
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_organization_scoped_source_attachment_is_immutable(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        repository = LearningResourceRepository(session)
        resource = await _create_resource(
            session, repository, owner_sub="owner1", title="Attachment"
        )
        document_ids = [uuid4(), uuid4(), uuid4()]
        session.add_all(
            [
                CanonicalDocumentRow(
                    id=document_ids[0],
                    source="synthetic://resource-attachment/one",
                    title="One",
                    owner_sub="owner1",
                    metadata_json={},
                    nodes_json=[],
                ),
                CanonicalDocumentRow(
                    id=document_ids[1],
                    source="synthetic://resource-attachment/two",
                    title="Two",
                    owner_sub="owner1",
                    metadata_json={},
                    nodes_json=[],
                ),
                CanonicalDocumentRow(
                    id=document_ids[2],
                    source="synthetic://resource-attachment/foreign",
                    title="Foreign",
                    owner_sub="other-owner",
                    metadata_json={},
                    nodes_json=[],
                ),
            ]
        )
        await session.flush()

        # A foreign organization is deliberately indistinguishable from a
        # missing Resource; do not disclose cross-organization existence.
        with pytest.raises(LookupError, match="Learning Resource not found"):
            await repository.attach_document_for_organization(
                resource.id, uuid4(), document_ids[0]
            )
        assert resource.document_id is None
        with pytest.raises(ValueError, match="owner"):
            await repository.attach_document_for_organization(
                resource.id, resource.organization_id, document_ids[2]
            )

        await repository.attach_document_for_organization(
            resource.id, resource.organization_id, document_ids[0]
        )
        with pytest.raises(ValueError, match="cannot replace its attached document"):
            await repository.attach_document_for_organization(
                resource.id, resource.organization_id, document_ids[1]
            )
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_record_published_snapshot_mismatch_rejected(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        service = LearningResourceService(session)
        document_id, run_id, _snapshot_id = await _seed_published_graph(session)
        resource = await _create_resource(
            session, LearningResourceRepository(session), owner_sub="owner1", title="Physics"
        )
        repository = LearningResourceRepository(session)
        await repository.attach_document(resource.id, "owner1", document_id)
        with pytest.raises(ValueError, match="does not select"):
            await repository.create_revision_for_snapshot(
                resource.id, document_id, run_id, uuid4(), "owner1"
            )
        await session.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_metadata_update_creates_no_revision(tmp_path):
    """Metadata edits change the resource row only; revision history stays empty."""
    engine, factory = await _session_factory(tmp_path)
    async with factory() as session:
        repository = LearningResourceRepository(session)
        document_id = await _seed_document(session)
        resource = await _create_resource(session, repository, owner_sub="owner1", title="Physics")
        await repository.attach_document(resource.id, "owner1", document_id)
        await repository.update_metadata_for_organization(
            resource.id, resource.organization_id,
            ResourceMetadataPatch(subject="Physics"),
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
async def test_course_resource_composite_foreign_keys_reject_cross_organization_pair(tmp_path):
    engine, factory = await _session_factory(tmp_path)
    try:
        async with factory() as session:
            org_a = OrganizationRow(
                id=uuid4(), slug="association-org-a", name="Org A", status="active"
            )
            org_b = OrganizationRow(
                id=uuid4(), slug="association-org-b", name="Org B", status="active"
            )
            principal = PrincipalRow(id=uuid4(), status="active")
            session.add_all([org_a, org_b, principal])
            await session.flush()
            course = CourseRow(
                id=uuid4(), title="Org A Course", description="",
                organization_id=org_a.id,
            )
            session.add(course)
            resource = await LearningResourceRepository(session).create(
                owner_sub="legacy-actor", title="Org B Resource",
                organization_id=org_b.id, created_by_principal_id=principal.id,
            )
            session.add(
                CourseLearningResourceRow(
                    course_id=course.id,
                    learning_resource_id=resource.id,
                    organization_id=org_a.id,
                    source_role=SourceRole.OTHER.value,
                    created_by_sub="actor",
                )
            )
            with pytest.raises(IntegrityError):
                await session.flush()
            await session.rollback()
    finally:
        await engine.dispose()
