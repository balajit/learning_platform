"""PostgreSQL concurrency proof for organization last-administrator protection."""
from __future__ import annotations

import asyncio
import os
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.authorization_catalog import (
    PermissionRow,
    RolePermissionRow,
    RoleRow,
)
from learning_platform.infrastructure.persistence.models.base import Base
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


@pytest.mark.server
@pytest.mark.asyncio
async def test_concurrent_demotions_cannot_remove_both_last_administrators() -> None:
    database_url = os.getenv("LP_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("LP_TEST_DATABASE_URL is required for PostgreSQL concurrency proof")

    schema = f"lp_admin_guard_{uuid4().hex}"
    admin_engine = create_async_engine(database_url)
    async with admin_engine.begin() as connection:
        await connection.execute(text(f'CREATE SCHEMA "{schema}"'))

    engine = create_async_engine(
        database_url,
        connect_args={"server_settings": {"search_path": schema}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        tables = [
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
        ]
        async with engine.begin() as connection:
            await connection.run_sync(
                lambda sync_connection: Base.metadata.create_all(
                    sync_connection, tables=tables
                )
            )
            await connection.execute(
                PermissionRow.__table__.insert(),
                [{
                    "key": "organization.manage_members",
                    "description": "Manage organization membership lifecycle.",
                }],
            )
            await connection.execute(
                RoleRow.__table__.insert(),
                [
                    {
                        "key": "organization_administrator",
                        "name": "Organization Administrator",
                        "description": "Administers an organization.",
                    },
                    {
                        "key": "instructor",
                        "name": "Instructor",
                        "description": "Manages learning content.",
                    },
                ],
            )
            await connection.execute(
                RolePermissionRow.__table__.insert(),
                [{
                    "role_key": "organization_administrator",
                    "permission_key": "organization.manage_members",
                }],
            )
            await connection.execute(
                text(
                    """
                    CREATE FUNCTION delay_admin_group_membership_update()
                    RETURNS trigger LANGUAGE plpgsql AS $guard$
                    BEGIN
                        IF NEW.status = 'removed' THEN
                            PERFORM pg_sleep(0.25);
                        END IF;
                        RETURN NEW;
                    END;
                    $guard$
                    """
                )
            )
            await connection.execute(
                text(
                    """
                    CREATE TRIGGER delay_admin_group_membership_update
                    BEFORE UPDATE ON lp_group_membership
                    FOR EACH ROW EXECUTE FUNCTION delay_admin_group_membership_update()
                    """
                )
            )

        async with factory() as session:
            principals = PrincipalIdentityRepository(session)
            first = await principals.create_principal()
            second = await principals.create_principal()
            organizations = OrganizationRepository(session)
            organization = await organizations.create_organization(
                slug="concurrent-admins", name="Concurrent Admins"
            )
            first_membership = await organizations.create_membership(
                organization.id, first.id
            )
            second_membership = await organizations.create_membership(
                organization.id, second.id
            )
            admins = (
                await session.execute(
                    select(GroupRow).where(
                        GroupRow.organization_id == organization.id,
                        GroupRow.system_key == "admins",
                    )
                )
            ).scalar_one()
            authorization = GroupAuthorizationRepository(session)
            await authorization.add_member(
                organization.id, admins.id, first_membership.id
            )
            await authorization.add_member(
                organization.id, admins.id, second_membership.id
            )
            await session.commit()

        start = asyncio.Event()

        async def demote(membership_id: UUID) -> GroupMembershipRow:
            async with factory() as session:
                async with session.begin():
                    await start.wait()
                    return await GroupAuthorizationRepository(session).remove_member(
                        organization.id, admins.id, membership_id
                    )

        tasks = [
            asyncio.create_task(demote(first_membership.id)),
            asyncio.create_task(demote(second_membership.id)),
        ]
        start.set()
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)
        assert sum(isinstance(item, LastAdministratorError) for item in outcomes) == 1
        assert sum(not isinstance(item, BaseException) for item in outcomes) == 1

        async with factory() as session:
            authorization = GroupAuthorizationRepository(session)
            remaining = [
                await authorization.effective_permissions(organization.id, principal_id)
                for principal_id in (first.id, second.id)
            ]
            assert sum(
                "organization.manage_members" in permissions
                for permissions in remaining
            ) == 1
    finally:
        await engine.dispose()
        async with admin_engine.begin() as connection:
            await connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        await admin_engine.dispose()
