"""Persistence tests for LP organizations and organization memberships."""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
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
from learning_platform.infrastructure.persistence.repositories.organization import (
    OrganizationRepository,
)
from learning_platform.infrastructure.persistence.repositories.principal import (
    PrincipalIdentityRepository,
)


async def _create_schema(engine) -> None:
    async with engine.begin() as connection:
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
            RoleRow.__table__.insert(),
            [
                {"key": "organization_administrator", "name": "Organization Administrator", "description": "Admin"},
                {"key": "instructor", "name": "Instructor", "description": "Instructor"},
            ],
        )
        await connection.execute(
            PermissionRow.__table__.insert(),
            [{"key": "organization.manage_members", "description": "Manage members"}],
        )
        await connection.execute(
            RolePermissionRow.__table__.insert(),
            [{
                "role_key": "organization_administrator",
                "permission_key": "organization.manage_members",
            }],
        )


@pytest.mark.asyncio
async def test_principal_can_belong_to_multiple_organizations() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            first = await organizations.create_organization(slug=" school-one ", name=" School One ")
            second = await organizations.create_organization(slug="school-two", name="School Two")
            first_membership = await organizations.create_membership(first.id, principal.id)
            second_membership = await organizations.create_membership(second.id, principal.id)
            await session.commit()
            assert first.slug == "school-one"
            assert first.name == "School One"
            default_groups = (
                await session.execute(
                    select(GroupRow).where(GroupRow.organization_id == first.id)
                )
            ).scalars().all()
            assert {(group.slug, group.system_key) for group in default_groups} == {
                ("admins", "admins"), ("instructors", "instructors")
            }
            default_assignments = (
                await session.execute(
                    select(GroupRoleAssignmentRow).where(
                        GroupRoleAssignmentRow.organization_id == first.id
                    )
                )
            ).scalars().all()
            assert {
                (assignment.role_key, assignment.group_id)
                for assignment in default_assignments
            } == {
                ("organization_administrator", next(g.id for g in default_groups if g.system_key == "admins")),
                ("instructor", next(g.id for g in default_groups if g.system_key == "instructors")),
            }
            assert first_membership.organization_id != second_membership.organization_id
        async with factory() as session:
            organizations = OrganizationRepository(session)
            assert await organizations.find_membership(first.id, principal.id, active_only=True)
            assert await organizations.find_membership(second.id, principal.id, active_only=True)
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_membership_suspension_and_removal_are_not_active_access() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principals = PrincipalIdentityRepository(session)
            principal = await principals.create_principal()
            admin_principal = await principals.create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(slug="north-campus", name="North")
            await organizations.create_membership(organization.id, principal.id)
            admin_membership = await organizations.create_membership(
                organization.id, admin_principal.id
            )
            session.add(
                MemberRoleAssignmentRow(
                    organization_id=organization.id,
                    membership_id=admin_membership.id,
                    role_key="organization_administrator",
                    status="active",
                )
            )
            await session.commit()
        async with factory() as session:
            organizations = OrganizationRepository(session)
            suspended = await organizations.set_membership_status(
                organization.id, principal.id, "suspended"
            )
            assert suspended.status == "suspended"
            assert await organizations.find_membership(
                organization.id, principal.id, active_only=True
            ) is None
            await organizations.set_membership_status(organization.id, principal.id, "removed")
            assert await organizations.find_membership(
                organization.id, principal.id, active_only=True
            ) is None
            await organizations.set_organization_status(
                organization.id,
                "disabled",
                updated_by_principal_id=admin_principal.id,
            )
            assert (
                await organizations.find_organization(organization.id)
            ).updated_by_principal_id == admin_principal.id
            with pytest.raises(LookupError):
                await organizations.set_membership_status(
                    organization.id, principal.id, "active"
                )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_duplicate_membership_is_rejected_by_database_constraint() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principal = await PrincipalIdentityRepository(session).create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(slug="east", name="East")
            await organizations.create_membership(organization.id, principal.id)
            await session.commit()
        async with factory() as session:
            organizations = OrganizationRepository(session)
            with pytest.raises(IntegrityError):
                await organizations.create_membership(organization.id, principal.id)
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_organization_creation_validates_slug_and_active_actor() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            organizations = OrganizationRepository(session)
            with pytest.raises(ValueError):
                await organizations.create_organization(slug="not a slug", name="Bad")
            with pytest.raises(ValueError):
                await organizations.create_organization(slug="valid", name=" ")
            inactive = await PrincipalIdentityRepository(session).create_principal(status="suspended")
            with pytest.raises(LookupError):
                await organizations.create_organization(
                    slug="not-created", name="No", created_by_principal_id=inactive.id
                )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_membership_requires_active_organization_and_principal() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            repository = OrganizationRepository(session)
            principal = await PrincipalIdentityRepository(session).create_principal(status="disabled")
            organization = await repository.create_organization(slug="inactive-user", name="X")
            with pytest.raises(LookupError):
                await repository.create_membership(organization.id, principal.id)
            disabled_org = await repository.create_organization(slug="inactive-org", name="Y")
            await repository.set_organization_status(disabled_org.id, "disabled")
            active_principal = await PrincipalIdentityRepository(session).create_principal()
            with pytest.raises(LookupError):
                await repository.create_membership(disabled_org.id, active_principal.id)
    finally:
        await engine.dispose()
