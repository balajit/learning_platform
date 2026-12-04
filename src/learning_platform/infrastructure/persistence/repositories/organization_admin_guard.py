"""Shared organization-scoped serialization and last-administrator invariant."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select, union
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.authorization_catalog import (
    RolePermissionRow,
)
from learning_platform.infrastructure.persistence.models.group import (
    GroupMembershipRow,
    GroupRoleAssignmentRow,
    MemberRoleAssignmentRow,
)
from learning_platform.infrastructure.persistence.models.organization import (
    OrganizationMembershipRow,
    OrganizationRow,
)
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow


class LastAdministratorError(RuntimeError):
    """Raised when a mutation would leave an active organization without an administrator."""


async def lock_active_organization(
    session: AsyncSession, organization_id: UUID
) -> OrganizationRow:
    """Acquire the common serialization lock for all organization authorization changes."""
    result = await session.execute(
        select(OrganizationRow)
        .where(
            OrganizationRow.id == organization_id,
            OrganizationRow.status == "active",
        )
        .with_for_update()
    )
    organization = result.scalar_one_or_none()
    if organization is None:
        raise LookupError("active organization not found")
    return organization


async def assert_active_administrator_remains(
    session: AsyncSession, organization_id: UUID
) -> None:
    """Require at least one active principal with effective organization.manage_members."""
    direct_admins = (
        select(OrganizationMembershipRow.principal_id.label("principal_id"))
        .select_from(OrganizationMembershipRow)
        .join(
            MemberRoleAssignmentRow,
            (MemberRoleAssignmentRow.membership_id == OrganizationMembershipRow.id)
            & (MemberRoleAssignmentRow.organization_id == OrganizationMembershipRow.organization_id),
        )
        .join(
            RolePermissionRow,
            RolePermissionRow.role_key == MemberRoleAssignmentRow.role_key,
        )
        .join(PrincipalRow, PrincipalRow.id == OrganizationMembershipRow.principal_id)
        .where(
            OrganizationMembershipRow.organization_id == organization_id,
            OrganizationMembershipRow.status == "active",
            MemberRoleAssignmentRow.status == "active",
            RolePermissionRow.permission_key == "organization.manage_members",
            PrincipalRow.status == "active",
        )
    )
    group_admins = (
        select(OrganizationMembershipRow.principal_id.label("principal_id"))
        .select_from(OrganizationMembershipRow)
        .join(
            GroupMembershipRow,
            (GroupMembershipRow.membership_id == OrganizationMembershipRow.id)
            & (GroupMembershipRow.organization_id == OrganizationMembershipRow.organization_id),
        )
        .join(
            GroupRoleAssignmentRow,
            (GroupRoleAssignmentRow.group_id == GroupMembershipRow.group_id)
            & (GroupRoleAssignmentRow.organization_id == GroupMembershipRow.organization_id),
        )
        .join(
            RolePermissionRow,
            RolePermissionRow.role_key == GroupRoleAssignmentRow.role_key,
        )
        .join(PrincipalRow, PrincipalRow.id == OrganizationMembershipRow.principal_id)
        .where(
            OrganizationMembershipRow.organization_id == organization_id,
            OrganizationMembershipRow.status == "active",
            GroupMembershipRow.status == "active",
            GroupRoleAssignmentRow.status == "active",
            RolePermissionRow.permission_key == "organization.manage_members",
            PrincipalRow.status == "active",
        )
    )
    administrators = union(direct_admins, group_admins).subquery()
    result = await session.execute(select(func.count()).select_from(administrators))
    if result.scalar_one() < 1:
        raise LastAdministratorError(
            "operation rejected: organization must retain at least one active administrator"
        )
