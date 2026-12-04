"""Organization authorization isolation and permission-union tests."""
from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authorization.provisioning import (
    OrganizationAdministrationService,
    OrganizationProvisioningService,
)
from learning_platform.authorization.service import (
    AuthorizationContext,
    OrganizationAuthorizationService,
)
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.organization import (
    AuthorizationPermissionRow,
    AuthorizationRoleRow,
    ExternalIdentityRow,
    GroupRoleAssignmentRow,
    MemberRoleAssignmentRow,
    OrganizationGroupMembershipRow,
    OrganizationGroupRow,
    OrganizationMembershipRow,
    OrganizationRow,
    PrincipalRow,
    RolePermissionRow,
)
from learning_platform.models.learning_resource import SourceRole
from learning_platform.services.course_learning_resource_service import CourseLearningResourceService
from learning_platform.services.learning_resource_service import LearningResourceService


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


@pytest.mark.asyncio
async def test_issuer_subject_mapping_prevents_bare_subject_collision(session_factory):
    async with session_factory() as session:
        principal_a = PrincipalRow(id=uuid4())
        principal_b = PrincipalRow(id=uuid4())
        org = OrganizationRow(id=uuid4(), slug="org-a", name="Org A")
        session.add_all([principal_a, principal_b, org])
        await session.flush()
        session.add_all([
            ExternalIdentityRow(
                id=uuid4(), principal_id=principal_a.id,
                issuer="https://issuer-a", subject="same-subject",
            ),
            ExternalIdentityRow(
                id=uuid4(), principal_id=principal_b.id,
                issuer="https://issuer-b", subject="same-subject",
            ),
            OrganizationMembershipRow(
                id=uuid4(), organization_id=org.id,
                principal_id=principal_a.id, status="active",
            ),
        ])
        await session.flush()

        allowed = await OrganizationAuthorizationService(session).resolve(
            AuthenticatedPrincipal("https://issuer-a", "same-subject"), org.id
        )
        denied = await OrganizationAuthorizationService(session).resolve(
            AuthenticatedPrincipal(
                "https://issuer-b", "same-subject",
                roles=frozenset({"organization_admin"}),
                permissions=frozenset({"*"}),
            ), org.id
        )
        assert allowed is not None
        assert allowed.principal_id == principal_a.id
        assert denied is None


@pytest.mark.asyncio
async def test_effective_permissions_are_union_of_direct_and_group_roles(session_factory):
    async with session_factory() as session:
        principal = PrincipalRow(id=uuid4())
        org = OrganizationRow(id=uuid4(), slug="org-union", name="Org Union")
        membership = OrganizationMembershipRow(
            id=uuid4(), organization_id=org.id, principal_id=principal.id,
            status="active",
        )
        group = OrganizationGroupRow(
            id=uuid4(), organization_id=org.id, slug="reviewers",
            name="Reviewers", is_system=False,
        )
        direct_role = AuthorizationRoleRow(
            id=uuid4(), key="direct_role", name="Direct Role", is_system=True,
        )
        group_role = AuthorizationRoleRow(
            id=uuid4(), key="group_role", name="Group Role", is_system=True,
        )
        direct_permission = AuthorizationPermissionRow(
            id=uuid4(), key="learning_resource.update",
        )
        group_permission = AuthorizationPermissionRow(
            id=uuid4(), key="course.view",
        )
        session.add_all([
            principal, org, membership, group, direct_role, group_role,
            direct_permission, group_permission,
        ])
        await session.flush()
        session.add_all([
            MemberRoleAssignmentRow(membership_id=membership.id, role_id=direct_role.id),
            GroupRoleAssignmentRow(group_id=group.id, role_id=group_role.id),
            OrganizationGroupMembershipRow(
                group_id=group.id, membership_id=membership.id,
                organization_id=org.id,
            ),
            RolePermissionRow(role_id=direct_role.id, permission_id=direct_permission.id),
            RolePermissionRow(role_id=group_role.id, permission_id=group_permission.id),
            ExternalIdentityRow(
                id=uuid4(), principal_id=principal.id,
                issuer="https://issuer", subject="person-1",
            ),
        ])
        await session.flush()

        context = await OrganizationAuthorizationService(session).resolve(
            AuthenticatedPrincipal("https://issuer", "person-1"), org.id
        )
        assert context is not None
        assert context.role_keys == frozenset({"direct_role", "group_role"})
        assert context.permissions == frozenset({"learning_resource.update", "course.view"})

        membership.status = "inactive"
        await session.flush()
        assert await OrganizationAuthorizationService(session).resolve(
            AuthenticatedPrincipal("https://issuer", "person-1"), org.id
        ) is None


@pytest.mark.asyncio
async def test_trusted_bootstrap_creates_admin_and_instructor_groups(session_factory):
    async with session_factory() as session:
        admin_role = AuthorizationRoleRow(
            id=uuid4(), key="organization_admin", name="Organization Administrator",
            is_system=True,
        )
        instructor_role = AuthorizationRoleRow(
            id=uuid4(), key="instructor", name="Instructor", is_system=True,
        )
        session.add_all([admin_role, instructor_role])
        await session.flush()
        org, member = await OrganizationProvisioningService(session).provision_organization(
            slug="trusted-org", name="Trusted Org",
            issuer="https://trusted-issuer", subject="initial-admin",
        )
        groups = (await session.scalars(
            select(OrganizationGroupRow).where(
                OrganizationGroupRow.organization_id == org.id
            )
        )).all()
        group_roles = (await session.scalars(
            select(GroupRoleAssignmentRow)
            .where(GroupRoleAssignmentRow.group_id.in_([group.id for group in groups]))
        )).all()
        assert {group.slug for group in groups} == {"admins", "instructors"}
        assert len(group_roles) == 2
        admin_group = next(group for group in groups if group.slug == "admins")
        assert await session.get(
            OrganizationGroupMembershipRow, (admin_group.id, member.id)
        ) is not None


@pytest.mark.asyncio
async def test_last_active_organization_administrator_cannot_be_removed(session_factory):
    async with session_factory() as session:
        session.add_all([
            AuthorizationRoleRow(
                id=uuid4(), key="organization_admin",
                name="Organization Administrator", is_system=True,
            ),
            AuthorizationRoleRow(
                id=uuid4(), key="instructor", name="Instructor", is_system=True,
            ),
        ])
        await session.flush()
        organization, first_admin = await OrganizationProvisioningService(session).provision_organization(
            slug="admin-guard-org", name="Admin Guard Org",
            issuer="https://issuer", subject="admin-one",
        )
        admin_group = await session.scalar(select(OrganizationGroupRow).where(
            OrganizationGroupRow.organization_id == organization.id,
            OrganizationGroupRow.slug == "admins",
        ))
        service = OrganizationAdministrationService(session)
        with pytest.raises(ValueError, match="last active organization administrator"):
            await service.deactivate_member(organization.id, first_admin.id)
        with pytest.raises(ValueError, match="last active organization administrator"):
            await service.remove_member_from_group(
                organization.id, admin_group.id, first_admin.id
            )

        second_admin = await service.add_member(
            organization.id, issuer="https://issuer", subject="admin-two"
        )
        await service.add_member_to_group(
            organization.id, admin_group.id, second_admin.id
        )
        assert await service.deactivate_member(organization.id, first_admin.id)
        await session.flush()
        assert first_admin.status == "inactive"


@pytest.mark.asyncio
async def test_course_resource_association_requires_both_permissions():
    context = AuthorizationContext(
        organization_id=uuid4(), principal_id=uuid4(), membership_id=uuid4(),
        role_keys=frozenset({"instructor"}),
        permissions=frozenset({"learning_resource.attach_to_course"}),
    )
    service = CourseLearningResourceService(None)
    with pytest.raises(PermissionError, match="required organization permission"):
        await service.add_resource_to_course(
            context=context, course_id=uuid4(), resource_id=uuid4(),
            source_role=SourceRole.OTHER, position=None, notes=None,
            actor_sub="actor", actor_principal_id=context.principal_id,
        )


@pytest.mark.asyncio
async def test_learning_resource_creation_requires_persisted_permission_context():
    context = AuthorizationContext(
        organization_id=uuid4(), principal_id=uuid4(), membership_id=uuid4(),
        role_keys=frozenset(), permissions=frozenset(),
    )
    service = LearningResourceService(None)
    with pytest.raises(PermissionError, match="required organization permission"):
        await service.create_resource(
            context=context, actor_sub="actor", title="Should be denied"
        )
