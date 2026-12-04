"""SQLite persistence coverage for organization-scoped Learning Resources."""
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.models.learning_resource import CourseLearningResourceRow
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow, PrincipalRow
from learning_platform.infrastructure.persistence.repositories.learning_resource import LearningResourceRepository
from learning_platform.models.learning_resource import ResourceMetadataPatch, SourceRole


@pytest.mark.asyncio
async def test_resource_metadata_and_course_association_are_separate() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        principal = PrincipalRow(id=uuid4())
        organization = OrganizationRow(id=uuid4(), slug="test-org", name="Test Org")
        session.add_all([principal, organization])
        await session.flush()
        course = CourseRow(
            id=uuid4(), title="Mechanics", description="",
            organization_id=organization.id,
        )
        session.add(course)
        repository = LearningResourceRepository(session)
        resource = await repository.create(
            organization_id=organization.id,
            created_by_principal_id=principal.id,
            actor_sub="owner",
            title="Physics",
            tags=["Math"],
        )
        await repository.update_metadata(
            resource.id,
            organization.id,
            ResourceMetadataPatch(subject="Physics"),
            actor_principal_id=principal.id,
        )
        association = CourseLearningResourceRow(
            course_id=course.id,
            learning_resource_id=resource.id,
            organization_id=organization.id,
            source_role=SourceRole.PRIMARY_TEXTBOOK.value,
            created_by_sub="owner",
            created_by_principal_id=principal.id,
        )
        session.add(association)
        await session.flush()
        assert resource.subject == "Physics"
        assert resource.updated_by_principal_id == principal.id
        assert association.source_role == "PRIMARY_TEXTBOOK"
        assert resource.document_id is None
    await engine.dispose()
