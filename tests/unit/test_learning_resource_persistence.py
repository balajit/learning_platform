"""SQLite persistence coverage for Learning Resource schema and repositories."""
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    CourseLearningResourceRow,
)
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.repositories.course_learning_resource import (
    CourseLearningResourceRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.models.learning_resource import ResourceMetadataPatch, SourceRole


@pytest.mark.asyncio
async def test_resource_metadata_and_course_association_are_separate() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        organization = OrganizationRow(
            id=uuid4(), slug="persistence-org", name="Persistence Org", status="active"
        )
        principal = PrincipalRow(id=uuid4(), status="active")
        session.add_all([organization, principal])
        await session.flush()
        course = CourseRow(
            id=uuid4(), title="Mechanics", description="",
            organization_id=organization.id,
        )
        session.add(course)
        repository = LearningResourceRepository(session)
        resource = await repository.create(
            owner_sub="owner", title="Physics", tags=["Math"],
            organization_id=organization.id, created_by_principal_id=principal.id,
        )
        await repository.update_metadata_for_organization(
            resource.id, organization.id, ResourceMetadataPatch(subject="Physics")
        )
        association = CourseLearningResourceRow(
            course_id=course.id, learning_resource_id=resource.id,
            organization_id=organization.id, created_by_principal_id=principal.id,
            source_role=SourceRole.PRIMARY_TEXTBOOK.value, created_by_sub="owner",
        )
        session.add(association)
        await session.flush()
        assert resource.subject == "Physics"
        assert association.source_role == "PRIMARY_TEXTBOOK"
        assert resource.document_id is None
    await engine.dispose()


@pytest.mark.asyncio
async def test_organization_resource_access_is_collaborative_and_scope_isolated() -> None:
    from learning_platform.infrastructure.persistence.models.authorization_catalog import (
        PermissionRow,
        RolePermissionRow,
        RoleRow,
    )
    from learning_platform.infrastructure.persistence.models.group import MemberRoleAssignmentRow
    from learning_platform.infrastructure.persistence.models.organization import (
        OrganizationMembershipRow,
        OrganizationRow,
    )
    from learning_platform.infrastructure.persistence.models.principal import (
        ExternalIdentityRow,
        PrincipalRow,
    )
    from learning_platform.models.learning_resource import ResourceMetadataPatch
    from learning_platform.services.learning_resource_service import LearningResourceService
    from learning_platform.services.organization_authorization_service import (
        OrganizationPermissionDenied,
    )

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    issuer = "https://identity.example.test"
    try:
        async with factory() as session:
            organization = OrganizationRow(id=uuid4(), slug="org-a", name="Org A", status="active")
            other_organization = OrganizationRow(
                id=uuid4(), slug="org-b", name="Org B", status="active"
            )
            creator = PrincipalRow(id=uuid4(), status="active")
            collaborator = PrincipalRow(id=uuid4(), status="active")
            outsider = PrincipalRow(id=uuid4(), status="active")
            session.add_all([
                organization, other_organization, creator, collaborator, outsider,
                RoleRow(key="resource_editor", name="Resource Editor", description="test"),
            ])
            permissions = [
                "learning_resource.create",
                "learning_resource.view",
                "learning_resource.update",
            ]
            session.add_all([PermissionRow(key=key, description=key) for key in permissions])
            session.add_all([
                RolePermissionRow(role_key="resource_editor", permission_key=key)
                for key in permissions
            ])
            session.add_all([
                ExternalIdentityRow(
                    id=uuid4(), principal_id=creator.id, issuer=issuer, subject="creator"
                ),
                ExternalIdentityRow(
                    id=uuid4(), principal_id=collaborator.id, issuer=issuer, subject="collaborator"
                ),
                ExternalIdentityRow(
                    id=uuid4(), principal_id=outsider.id, issuer=issuer, subject="outsider"
                ),
                OrganizationMembershipRow(
                    id=uuid4(), organization_id=organization.id,
                    principal_id=creator.id, status="active",
                ),
                OrganizationMembershipRow(
                    id=uuid4(), organization_id=organization.id,
                    principal_id=collaborator.id, status="active",
                ),
                OrganizationMembershipRow(
                    id=uuid4(), organization_id=other_organization.id,
                    principal_id=outsider.id, status="active",
                ),
            ])
            await session.flush()
            memberships = (
                await session.execute(
                    select(OrganizationMembershipRow).where(
                        OrganizationMembershipRow.organization_id.in_(
                            [organization.id, other_organization.id]
                        )
                    )
                )
            ).scalars().all()
            session.add_all([
                MemberRoleAssignmentRow(
                    id=uuid4(), organization_id=membership.organization_id,
                    membership_id=membership.id, role_key="resource_editor", status="active",
                )
                for membership in memberships
            ])
            await session.flush()

            service = LearningResourceService(session)
            resource = await service.create_resource_for_organization(
                issuer=issuer, subject_identity="creator",
                organization_id=organization.id, title="Shared Physics",
            )
            assert resource.organization_id == organization.id
            assert resource.created_by_principal_id == creator.id
            assert resource.owner_sub == "creator"

            shared = await service.get_resource_for_organization(
                issuer=issuer, subject_identity="collaborator",
                organization_id=organization.id, resource_id=resource.id,
            )
            assert shared.id == resource.id
            updated = await service.update_metadata_for_organization(
                issuer=issuer, subject_identity="collaborator",
                organization_id=organization.id, resource_id=resource.id,
                patch=ResourceMetadataPatch(description="Collaboratively updated"),
            )
            assert updated.description == "Collaboratively updated"

            # A principal who is not a member of the Resource's organization
            # must not gain access merely by knowing the Resource ID.
            with pytest.raises(OrganizationPermissionDenied):
                await service.get_resource_for_organization(
                    issuer=issuer, subject_identity="outsider",
                    organization_id=organization.id, resource_id=resource.id,
                )

            # A principal who is authorized in Org B still cannot retrieve
            # a Resource owned by Org A through an alternate organization selector.
            with pytest.raises(LookupError, match="Learning Resource not found"):
                await service.get_resource_for_organization(
                    issuer=issuer, subject_identity="outsider",
                    organization_id=other_organization.id, resource_id=resource.id,
                )

            # The creator is not a member of Org B and cannot select it to bypass
            # the current membership check.
            with pytest.raises(OrganizationPermissionDenied):
                await service.get_resource_for_organization(
                    issuer=issuer, subject_identity="creator",
                    organization_id=other_organization.id, resource_id=resource.id,
                )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_course_resource_association_patch_can_clear_nullable_fields() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            organization = OrganizationRow(
                id=uuid4(), slug="association-patch-org",
                name="Association Patch Org", status="active",
            )
            principal = PrincipalRow(id=uuid4(), status="active")
            session.add_all([organization, principal])
            await session.flush()
            course = CourseRow(
                id=uuid4(), title="Mechanics", description="",
                organization_id=organization.id,
            )
            session.add(course)
            resource = await LearningResourceRepository(session).create(
                owner_sub="legacy-subject", title="Physics",
                organization_id=organization.id,
                created_by_principal_id=principal.id,
            )
            repository = CourseLearningResourceRepository(session)
            association = await repository.add_for_organization(
                course.id, resource.id, organization.id,
                SourceRole.PRIMARY_TEXTBOOK, 4, "initial note",
                "legacy-subject", principal.id,
            )
            updated = await repository.update_for_organization(
                course.id, resource.id, organization.id,
                changes={"position": None, "notes": None},
                actor_sub="legacy-subject", actor_principal_id=principal.id,
            )
            assert updated.course_id == association.course_id
            assert updated.learning_resource_id == association.learning_resource_id
            assert updated.position is None
            assert updated.notes is None
            with pytest.raises(ValueError, match="unsupported Course"):
                await repository.update_for_organization(
                    course.id, resource.id, organization.id,
                    changes={"source_role": "NOT_A_ROLE"},
                    actor_sub="legacy-subject", actor_principal_id=principal.id,
                )
    finally:
        await engine.dispose()
