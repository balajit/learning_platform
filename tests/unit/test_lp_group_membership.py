"""Tests for organization-local groups and group membership."""
from __future__ import annotations

import pytest
from sqlalchemy import select, text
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
        ):
            await connection.run_sync(table.create)
        await connection.execute(
            RoleRow.__table__.insert(),
            [
                {"key": "organization_administrator", "name": "Organization Administrator", "description": "Admin"},
                {"key": "instructor", "name": "Instructor", "description": "Instructor"},
            ],
        )


@pytest.mark.asyncio
async def test_group_membership_is_scoped_to_same_organization() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            principals = PrincipalIdentityRepository(session)
            organizations = OrganizationRepository(session)
            member = await principals.create_principal()
            org_a = await organizations.create_organization(slug="org-a", name="A")
            org_b = await organizations.create_organization(slug="org-b", name="B")
            membership_a = await organizations.create_membership(org_a.id, member.id)
            group_a = GroupRow(
                organization_id=org_a.id, slug="editors", name="Editors"
            )
            session.add(group_a)
            await session.flush()
            session.add(
                GroupMembershipRow(
                    organization_id=org_a.id,
                    group_id=group_a.id,
                    membership_id=membership_a.id,
                    status="active",
                )
            )
            await session.flush()
            membership_b = await organizations.create_membership(org_b.id, member.id)
            with pytest.raises(IntegrityError):
                session.add(
                    GroupMembershipRow(
                        organization_id=org_a.id,
                        group_id=group_a.id,
                        membership_id=membership_b.id,
                        status="active",
                    )
                )
                await session.flush()
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_group_membership_requires_valid_same_org_group_and_member() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    await _create_schema(engine)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            organizations = OrganizationRepository(session)
            principals = PrincipalIdentityRepository(session)
            member = await principals.create_principal()
            org = await organizations.create_organization(slug="one", name="One")
            membership = await organizations.create_membership(org.id, member.id)
            group = GroupRow(organization_id=org.id, slug="reviewers", name="Reviewers")
            session.add(group)
            await session.flush()
            session.add(
                GroupMembershipRow(
                    organization_id=org.id,
                    group_id=group.id,
                    membership_id=membership.id,
                    status="active",
                )
            )
            await session.flush()
            rows = (await session.execute(select(GroupMembershipRow))).scalars().all()
            assert len(rows) == 1
    finally:
        await engine.dispose()
