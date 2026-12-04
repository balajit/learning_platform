"""Tests for additive organization-scoped role and permission resolution."""
from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.authorization_catalog import (
    PermissionRow,
    RolePermissionRow,
    RoleRow,
)
from learning_platform.infrastructure.persistence.models.group import (
    GroupMembershipRow,
    GroupRoleAssignmentRow,
    GroupRow,
    MemberRoleAssignmentRow,
)
from learning_platform.infrastructure.persistence.models.organization import (
    OrganizationMembershipRow,
    OrganizationRow,
)
from learning_platform.infrastructure.persistence.models.principal import (
    ExternalIdentityRow,
    PrincipalRow,
)
from learning_platform.infrastructure.persistence.repositories.group_authorization import (
    GroupAuthorizationRepository,
)
from learning_platform.infrastructure.persistence.repositories.organization import (
    OrganizationRepository,
)
from learning_platform.infrastructure.persistence.repositories.organization_admin_guard import (
    LastAdministratorError,
)
from learning_platform.infrastructure.persistence.repositories.principal import (
    PrincipalIdentityRepository,
)
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
)

ADMIN_PERMISSIONS = {
    "organization.manage_members",
    "organization.manage_groups",
    "organization.manage_roles",
    "course.create",
    "course.view",
    "course.update",
    "course.manage_resources",
    "learning_resource.create",
    "learning_resource.view",
    "learning_resource.update",
    "learning_resource.attach_to_course",
    "document.upload",
    "document.process",
    "document.reprocess",
    "learning_resource.publish",
}
INSTRUCTOR_PERMISSIONS = ADMIN_PERMISSIONS - {
    "organization.manage_members",
    "organization.manage_groups",
    "organization.manage_roles",
}


async def _create_schema(engine) -> None:
    async with engine.begin() as connection:
        await connection.execute(text("PRAGMA foreign_keys=ON"))
        for table in (
            PrincipalRow.__table__,
            ExternalIdentityRow.__table__,
            OrganizationRow.__table__,
            OrganizationMembershipRow.__table__,
            PermissionRow.__table__,
            RoleRow.__table__,
            RolePermissionRow.__table__,
            GroupRow.__table__,
            GroupMembershipRow.__table__,
            GroupRoleAssignmentRow.__table__,
            MemberRoleAssignmentRow.__table__,
        ):
            await connection.run_sync(table.create)
        await connection.execute(
            PermissionRow.__table__.insert(),
            [{"key": key, "description": key} for key in sorted(ADMIN_PERMISSIONS)],
        )
        await connection.execute(
            RoleRow.__table__.insert(),
            [
                {
                    "key": "organization_administrator",
                    "name": "Organization Administrator",
                    "description": "Admin",
                },
                {"key": "instructor", "name": "Instructor", "description": "Instructor"},
            ],
        )
        await connection.execute(
            RolePermissionRow.__table__.insert(),
            [
                {"role_key": "organization_administrator", "permission_key": key}
                for key in sorted(ADMIN_PERMISSIONS)
            ]
            + [
                {"role_key": "instructor", "permission_key": key}
                for key in sorted(INSTRUCTOR_PERMISSIONS)
            ],
        )


@pytest.mark.asyncio
async def test_effective_permissions_union_group_and_direct_roles_and_revoke_immediately() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principals = PrincipalIdentityRepository(session)
            principal = await principals.create_principal()
            admin_principal = await principals.create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="learning-org", name="Learning Org"
            )
            membership = await organizations.create_membership(organization.id, principal.id)
            admin_membership = await organizations.create_membership(
                organization.id, admin_principal.id
            )
            groups = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "instructors",
                    )
                )
            ).scalar_one()
            authorization = GroupAuthorizationRepository(session)
            await authorization.add_member(organization.id, groups.id, membership.id)
            admins_group = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "admins",
                    )
                )
            ).scalar_one()
            await authorization.add_member(
                organization.id, admins_group.id, admin_membership.id
            )

            assert await authorization.effective_permissions(
                organization.id, principal.id
            ) == frozenset(INSTRUCTOR_PERMISSIONS)

            await authorization.assign_role_to_member(
                organization.id,
                membership.id,
                "organization_administrator",
                assigned_by_principal_id=principal.id,
            )
            assert await authorization.effective_permissions(
                organization.id, principal.id
            ) == frozenset(ADMIN_PERMISSIONS)

            revoked = await authorization.revoke_member_role(
                organization.id, membership.id, "organization_administrator",
                revoked_by_principal_id=principal.id,
            )
            assert revoked.status == "revoked"
            assert revoked.revoked_by_principal_id == principal.id
            assert revoked.revoked_at is not None
            assert await authorization.effective_permissions(
                organization.id, principal.id
            ) == frozenset(INSTRUCTOR_PERMISSIONS)
            reactivated = await authorization.assign_role_to_member(
                organization.id, membership.id, "organization_administrator",
                assigned_by_principal_id=principal.id,
            )
            assert reactivated.status == "active"
            assert reactivated.revoked_at is None
            await authorization.revoke_member_role(
                organization.id, membership.id, "organization_administrator",
                revoked_by_principal_id=principal.id,
            )
            assert await authorization.effective_permissions(
                organization.id, principal.id
            ) == frozenset(INSTRUCTOR_PERMISSIONS)

            await authorization.remove_member(organization.id, groups.id, membership.id)
            assert await authorization.effective_permissions(
                organization.id, principal.id
            ) == frozenset()

            await organizations.set_membership_status(
                organization.id, principal.id, "suspended"
            )
            assert await authorization.effective_permissions(
                organization.id, principal.id
            ) == frozenset()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_custom_groups_can_be_created_but_system_groups_are_not_redefined() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await PrincipalIdentityRepository(session).create_principal()
            organization = await OrganizationRepository(session).create_organization(
                slug="group-admin", name="Group Admin"
            )
            groups = GroupAuthorizationRepository(session)
            custom = await groups.create_group(
                organization.id, slug="content-reviewers", name="Content Reviewers"
            )
            assert custom.system_key is None
            assert custom.slug == "content-reviewers"
            with pytest.raises(ValueError):
                await groups.create_group(organization.id, slug="invalid slug", name="Bad")
            with pytest.raises(ValueError):
                await groups.create_group(organization.id, slug="empty-name", name=" ")
            with pytest.raises(LookupError):
                await groups.create_group(
                    uuid4(), slug="outside", name="Outside"
                )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_role_assignment_rejects_cross_organization_member_and_actor() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principals = PrincipalIdentityRepository(session)
            organizations = OrganizationRepository(session)
            target = await principals.create_principal()
            outsider = await principals.create_principal()
            org_a = await organizations.create_organization(slug="a", name="A")
            org_b = await organizations.create_organization(slug="b", name="B")
            member_a = await organizations.create_membership(org_a.id, target.id)
            await organizations.create_membership(org_b.id, outsider.id)
            authorization = GroupAuthorizationRepository(session)

            with pytest.raises(LookupError, match="active organization membership"):
                await authorization.assign_role_to_member(
                    org_a.id, member_a.id, "instructor",
                    assigned_by_principal_id=outsider.id,
                )

            member_b = await organizations.find_membership(org_b.id, outsider.id)
            assert member_b is not None
            with pytest.raises(LookupError, match="active organization membership"):
                await authorization.assign_role_to_member(
                    org_a.id, member_b.id, "instructor"
                )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_direct_role_assignment_is_unique_and_requires_known_role() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(slug="unique", name="Unique")
            membership = await organizations.create_membership(organization.id, principal.id)
            authorization = GroupAuthorizationRepository(session)
            with pytest.raises(LookupError, match="LP-defined role"):
                await authorization.assign_role_to_member(
                    organization.id, membership.id, "unknown-role"
                )
            await authorization.assign_role_to_member(
                organization.id, membership.id, "instructor"
            )
            with pytest.raises(ValueError, match="already assigned"):
                await authorization.assign_role_to_member(
                    organization.id, membership.id, "instructor"
                )
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_last_admin_cannot_be_removed_from_admins_group() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="last-admin-group", name="Last Admin Group"
            )
            membership = await organizations.create_membership(organization.id, principal.id)
            admins = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "admins",
                    )
                )
            ).scalar_one()
            authorization = GroupAuthorizationRepository(session)
            await authorization.add_member(organization.id, admins.id, membership.id)
            with pytest.raises(LastAdministratorError, match="at least one active administrator"):
                await OrganizationAuthorizationService(session).remove_group_member(
                    organization.id, admins.id, membership.id
                )
            persisted = (
                await session.execute(
                    select(GroupMembershipRow).where(
                        GroupMembershipRow.group_id == admins.id,
                        GroupMembershipRow.membership_id == membership.id,
                    )
                )
            ).scalar_one()
            assert persisted.status == "active"
            assert "organization.manage_members" in await authorization.effective_permissions(
                organization.id, principal.id
            )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_last_direct_admin_role_cannot_be_revoked() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="last-admin-direct", name="Last Admin Direct"
            )
            membership = await organizations.create_membership(organization.id, principal.id)
            authorization = GroupAuthorizationRepository(session)
            await authorization.assign_role_to_member(
                organization.id, membership.id, "organization_administrator"
            )
            with pytest.raises(LastAdministratorError, match="at least one active administrator"):
                await OrganizationAuthorizationService(session).revoke_member_role(
                    organization.id, membership.id, "organization_administrator"
                )
            assignment = (
                await session.execute(
                    select(MemberRoleAssignmentRow).where(
                        MemberRoleAssignmentRow.membership_id == membership.id,
                        MemberRoleAssignmentRow.role_key == "organization_administrator",
                    )
                )
            ).scalar_one()
            assert assignment.status == "active"
            assert "organization.manage_members" in await authorization.effective_permissions(
                organization.id, principal.id
            )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_last_admin_membership_cannot_be_suspended() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="last-admin-member", name="Last Admin Member"
            )
            membership = await organizations.create_membership(organization.id, principal.id)
            admins = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "admins",
                    )
                )
            ).scalar_one()
            authorization = GroupAuthorizationRepository(session)
            await authorization.add_member(organization.id, admins.id, membership.id)
            with pytest.raises(LastAdministratorError, match="at least one active administrator"):
                await OrganizationAuthorizationService(session).set_membership_status(
                    organization.id, principal.id, "suspended"
                )
            persisted = await organizations.find_membership(organization.id, principal.id)
            assert persisted is not None and persisted.status == "active"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_admin_transition_allowed_when_another_active_admin_remains() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principals = PrincipalIdentityRepository(session)
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="two-admins", name="Two Admins"
            )
            first = await principals.create_principal()
            second = await principals.create_principal()
            first_membership = await organizations.create_membership(organization.id, first.id)
            second_membership = await organizations.create_membership(organization.id, second.id)
            admins = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "admins",
                    )
                )
            ).scalar_one()
            authorization = GroupAuthorizationRepository(session)
            await authorization.add_member(organization.id, admins.id, first_membership.id)
            await authorization.add_member(organization.id, admins.id, second_membership.id)
            await authorization.remove_member(
                organization.id, admins.id, first_membership.id
            )
            assert await authorization.effective_permissions(
                organization.id, first.id
            ) == frozenset()
            assert "organization.manage_members" in await authorization.effective_permissions(
                organization.id, second.id
            )
            with pytest.raises(LastAdministratorError):
                await authorization.remove_member(
                    organization.id, admins.id, second_membership.id
                )
            await session.commit()
            assert "organization.manage_members" in await authorization.effective_permissions(
                organization.id, second.id
            )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_last_admin_group_role_cannot_be_revoked() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="last-admin-group-role", name="Last Admin Group Role"
            )
            membership = await organizations.create_membership(organization.id, principal.id)
            admins = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "admins",
                    )
                )
            ).scalar_one()
            authorization = GroupAuthorizationRepository(session)
            await authorization.add_member(organization.id, admins.id, membership.id)
            with pytest.raises(LastAdministratorError):
                await OrganizationAuthorizationService(session).revoke_group_role(
                    organization.id, admins.id, "organization_administrator"
                )
            assignment = (
                await session.execute(
                    select(GroupRoleAssignmentRow).where(
                        GroupRoleAssignmentRow.group_id == admins.id,
                        GroupRoleAssignmentRow.role_key == "organization_administrator",
                    )
                )
            ).scalar_one()
            assert assignment.status == "active"
            assert "organization.manage_members" in await authorization.effective_permissions(
                organization.id, principal.id
            )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_admin_can_lose_one_grant_while_retaining_another() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="admin-multiple-grants", name="Admin Multiple Grants"
            )
            membership = await organizations.create_membership(organization.id, principal.id)
            admins = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "admins",
                    )
                )
            ).scalar_one()
            authorization = GroupAuthorizationRepository(session)
            await authorization.add_member(organization.id, admins.id, membership.id)
            await authorization.assign_role_to_member(
                organization.id, membership.id, "organization_administrator"
            )

            await OrganizationAuthorizationService(session).revoke_member_role(
                organization.id, membership.id, "organization_administrator"
            )

            assert "organization.manage_members" in await authorization.effective_permissions(
                organization.id, principal.id
            )
            group_assignment = (
                await session.execute(
                    select(GroupRoleAssignmentRow).where(
                        GroupRoleAssignmentRow.group_id == admins.id,
                        GroupRoleAssignmentRow.role_key == "organization_administrator",
                    )
                )
            ).scalar_one()
            assert group_assignment.status == "active"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_request_authorization_resolves_exact_identity_and_current_permissions() -> None:
    from learning_platform.services.organization_authorization_service import (
        OrganizationPermissionDenied,
    )

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            identities = PrincipalIdentityRepository(session)
            principal = await identities.create_principal()
            await identities.bind_external_identity(
                principal.id, issuer="https://issuer-a.example", subject="same-subject"
            )
            organization = await OrganizationRepository(session).create_organization(
                slug="request-auth-org", name="Request Auth Org"
            )
            membership = await OrganizationRepository(session).create_membership(
                organization.id, principal.id
            )
            groups = GroupAuthorizationRepository(session)
            await groups.assign_role_to_member(
                organization.id, membership.id, "instructor"
            )
            service = OrganizationAuthorizationService(session)

            resolved_id = await service.require_permission(
                issuer="https://issuer-a.example",
                subject="same-subject",
                organization_id=organization.id,
                permission="course.view",
            )
            assert resolved_id == principal.id

            with pytest.raises(OrganizationPermissionDenied):
                await service.require_permission(
                    issuer="https://issuer-b.example",
                    subject="same-subject",
                    organization_id=organization.id,
                    permission="course.view",
                )
            with pytest.raises(OrganizationPermissionDenied):
                await service.require_permission(
                    issuer="https://issuer-a.example",
                    subject="same-subject",
                    organization_id=uuid4(),
                    permission="course.view",
                )
            with pytest.raises(OrganizationPermissionDenied):
                await service.require_permission(
                    issuer="https://issuer-a.example",
                    subject="same-subject",
                    organization_id=organization.id,
                    permission="organization.manage_members",
                )
    finally:
        await engine.dispose()
