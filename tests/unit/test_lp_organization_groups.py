"""Organization group membership and role assignment persistence tests."""
from __future__ import annotations

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.authorization_catalog import RoleRow
from learning_platform.infrastructure.persistence.models.authorization_groups import GroupMembershipRow, GroupRow
from learning_platform.infrastructure.persistence.models.organization import (
    OrganizationMembershipRow, OrganizationRow,
)
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.repositories.organization_groups import (
    OrganizationGroupRepository,
)


async def _factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_fk(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    return async_sessionmaker(engine, expire_on_commit=False), engine


@pytest.mark.asyncio
async def test_group_membership_and_direct_group_roles_record_actor() -> None:
    factory, engine = await _factory()
    try:
        async with factory() as session:
            actor = PrincipalRow(status="active")
            member_principal = PrincipalRow(status="active")
            organization = OrganizationRow(slug="school", name="School", status="active")
            session.add_all([actor, member_principal, organization, RoleRow(
                key="instructor", name="Instructor", description="Course author",
            )])
            await session.flush()
            membership = OrganizationMembershipRow(
                organization_id=organization.id, principal_id=member_principal.id,
                status="active", created_by_principal_id=actor.id,
            )
            session.add(membership)
            await session.flush()
            repository = OrganizationGroupRepository(session)
            group = await repository.create_group(
                organization.id, key="instructors", name="Instructors",
                actor_principal_id=actor.id,
            )
            group_link = await repository.add_member_to_group(
                organization.id, group.id, membership.id, actor_principal_id=actor.id,
            )
            group_role = await repository.assign_role_to_group(
                organization.id, group.id, "instructor", actor_principal_id=actor.id,
            )
            member_role = await repository.assign_role_to_member(
                organization.id, membership.id, "instructor", actor_principal_id=actor.id,
            )
            await session.commit()
            assert group_link.created_by_principal_id == actor.id
            assert group_role.created_by_principal_id == actor.id
            assert member_role.created_by_principal_id == actor.id
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_cross_organization_group_and_role_assignments_are_rejected() -> None:
    factory, engine = await _factory()
    try:
        async with factory() as session:
            actor = PrincipalRow(status="active")
            member_principal = PrincipalRow(status="active")
            org_a = OrganizationRow(slug="org-a", name="A", status="active")
            org_b = OrganizationRow(slug="org-b", name="B", status="active")
            session.add_all([actor, member_principal, org_a, org_b, RoleRow(
                key="instructor", name="Instructor", description="Course author",
            )])
            await session.flush()
            member_b = OrganizationMembershipRow(
                organization_id=org_b.id, principal_id=member_principal.id, status="active"
            )
            session.add(member_b)
            await session.flush()
            repository = OrganizationGroupRepository(session)
            group_a = await repository.create_group(
                org_a.id, key="instructors", name="Instructors", actor_principal_id=actor.id
            )
            with pytest.raises(LookupError):
                await repository.add_member_to_group(
                    org_a.id, group_a.id, member_b.id, actor_principal_id=actor.id
                )
            with pytest.raises(LookupError):
                await repository.assign_role_to_member(
                    org_a.id, member_b.id, "instructor", actor_principal_id=actor.id
                )
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_duplicate_group_membership_is_database_rejected() -> None:
    factory, engine = await _factory()
    try:
        async with factory() as session:
            actor = PrincipalRow(status="active")
            member_principal = PrincipalRow(status="active")
            organization = OrganizationRow(slug="org", name="Org", status="active")
            session.add_all([actor, member_principal, organization, RoleRow(
                key="instructor", name="Instructor", description="Course author",
            )])
            await session.flush()
            membership = OrganizationMembershipRow(
                organization_id=organization.id, principal_id=member_principal.id, status="active"
            )
            session.add(membership)
            await session.flush()
            repository = OrganizationGroupRepository(session)
            group = await repository.create_group(
                organization.id, key="instructors", name="Instructors", actor_principal_id=actor.id
            )
            await repository.add_member_to_group(
                organization.id, group.id, membership.id, actor_principal_id=actor.id
            )
            await repository.assign_role_to_group(
                organization.id, group.id, "instructor", actor_principal_id=actor.id
            )
            with pytest.raises(IntegrityError):
                await repository.add_member_to_group(
                    organization.id, group.id, membership.id, actor_principal_id=actor.id
                )
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_system_groups_cannot_be_disabled() -> None:
    factory, engine = await _factory()
    try:
        async with factory() as session:
            actor = PrincipalRow(status="active")
            organization = OrganizationRow(slug="org", name="Org", status="active")
            session.add_all([actor, organization])
            await session.flush()
            repository = OrganizationGroupRepository(session)
            group = await repository.create_group(
                organization.id, key="admins", name="Admins",
                actor_principal_id=actor.id, is_system=True,
            )
            with pytest.raises(ValueError):
                await repository.set_group_status(
                    organization.id, group.id, "disabled", actor_principal_id=actor.id
                )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_duplicate_group_role_assignment_is_database_rejected() -> None:
    factory, engine = await _factory()
    try:
        async with factory() as session:
            actor = PrincipalRow(status="active")
            organization = OrganizationRow(slug="role-org", name="Role Org", status="active")
            session.add_all([actor, organization, RoleRow(
                key="instructor", name="Instructor", description="Course author",
            )])
            await session.flush()
            repository = OrganizationGroupRepository(session)
            group = await repository.create_group(
                organization.id, key="instructors", name="Instructors",
                actor_principal_id=actor.id,
            )
            await repository.assign_role_to_group(
                organization.id, group.id, "instructor", actor_principal_id=actor.id
            )
            with pytest.raises(IntegrityError):
                await repository.assign_role_to_group(
                    organization.id, group.id, "instructor", actor_principal_id=actor.id
                )
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_database_rejects_cross_organization_group_membership() -> None:
    factory, engine = await _factory()
    try:
        async with factory() as session:
            actor = PrincipalRow(status="active")
            member_principal = PrincipalRow(status="active")
            org_a = OrganizationRow(slug="db-org-a", name="A", status="active")
            org_b = OrganizationRow(slug="db-org-b", name="B", status="active")
            session.add_all([actor, member_principal, org_a, org_b])
            await session.flush()
            membership_b = OrganizationMembershipRow(
                organization_id=org_b.id, principal_id=member_principal.id, status="active"
            )
            session.add(membership_b)
            await session.flush()
            group_a = GroupRow(
                organization_id=org_a.id, key="instructors", name="Instructors",
                status="active", is_system=False, created_by_principal_id=actor.id,
            )
            session.add(group_a)
            await session.flush()
            session.add(GroupMembershipRow(
                organization_id=org_a.id, group_id=group_a.id,
                membership_id=membership_b.id, created_by_principal_id=actor.id,
            ))
            with pytest.raises(IntegrityError):
                await session.flush()
            await session.rollback()
    finally:
        await engine.dispose()
