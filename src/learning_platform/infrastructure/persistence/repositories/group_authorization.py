"""Organization-scoped group, role assignment, and permission resolution."""
from __future__ import annotations

import re
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select, union
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.authorization_catalog import (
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
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.repositories.organization_admin_guard import (
    LastAdministratorError,
    assert_active_administrator_remains,
    lock_active_organization,
)


_GROUP_SLUG_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,126}[a-z0-9])?")


class GroupAuthorizationRepository:
    """Manage organization-local group membership and additive role grants.

    Callers must authorize administrative operations before using this
    repository. It enforces persistence scope and resolves effective grants.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_group(
        self, organization_id: UUID, *, slug: str, name: str,
        created_by_principal_id: UUID | None = None,
    ) -> GroupRow:
        organization = await self._session.get(OrganizationRow, organization_id)
        normalized_slug = slug.strip().lower()
        normalized_name = name.strip()
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        if not _GROUP_SLUG_PATTERN.fullmatch(normalized_slug):
            raise ValueError("group slug must be 1-128 lowercase letters, digits, or hyphens")
        if not normalized_name:
            raise ValueError("group name must not be empty")
        await self._validate_actor(organization_id, created_by_principal_id)
        row = GroupRow(
            id=uuid4(),
            organization_id=organization_id,
            slug=normalized_slug,
            name=normalized_name,
            system_key=None,
            created_by_principal_id=created_by_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def add_member(
        self, organization_id: UUID, group_id: UUID, membership_id: UUID,
        *, added_by_principal_id: UUID | None = None,
    ) -> GroupMembershipRow:
        await lock_active_organization(self._session, organization_id)
        organization = await self._session.get(OrganizationRow, organization_id)
        group = await self._session.get(GroupRow, group_id)
        membership = await self._session.get(OrganizationMembershipRow, membership_id)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        if group is None or group.organization_id != organization_id:
            raise LookupError("organization group not found")
        if membership is None or membership.organization_id != organization_id or membership.status != "active":
            raise LookupError("active organization membership not found")
        await self._validate_actor(organization_id, added_by_principal_id)
        result = await self._session.execute(
            select(GroupMembershipRow)
            .where(
                GroupMembershipRow.group_id == group_id,
                GroupMembershipRow.membership_id == membership_id,
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is not None:
            if row.status == "active":
                raise ValueError("member is already active in this group")
            row.status = "active"
            row.updated_by_principal_id = added_by_principal_id
        else:
            row = GroupMembershipRow(
                id=uuid4(),
                organization_id=organization_id,
                group_id=group_id,
                membership_id=membership_id,
                status="active",
                created_by_principal_id=added_by_principal_id,
            )
            self._session.add(row)
        await self._session.flush()
        return row

    async def remove_member(
        self, organization_id: UUID, group_id: UUID, membership_id: UUID,
        *, removed_by_principal_id: UUID | None = None,
    ) -> GroupMembershipRow:
        await lock_active_organization(self._session, organization_id)
        organization = await self._session.get(OrganizationRow, organization_id)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        membership = await self._session.get(OrganizationMembershipRow, membership_id)
        if membership is None or membership.organization_id != organization_id:
            raise LookupError("organization membership not found")
        before_permissions = await self.effective_permissions(
            organization_id, membership.principal_id
        )
        await self._validate_actor(organization_id, removed_by_principal_id)
        result = await self._session.execute(
            select(GroupMembershipRow)
            .where(
                GroupMembershipRow.organization_id == organization_id,
                GroupMembershipRow.group_id == group_id,
                GroupMembershipRow.membership_id == membership_id,
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("group membership not found")
        previous_updated_by = row.updated_by_principal_id
        row.status = "removed"
        row.updated_by_principal_id = removed_by_principal_id
        await self._session.flush()
        if "organization.manage_members" in before_permissions:
            try:
                await assert_active_administrator_remains(self._session, organization_id)
            except LastAdministratorError:
                row.status = "active"
                row.updated_by_principal_id = previous_updated_by
                await self._session.flush()
                raise
        return row

    async def assign_role_to_group(
        self,
        organization_id: UUID,
        group_id: UUID,
        role_key: str,
        *,
        assigned_by_principal_id: UUID | None = None,
    ) -> GroupRoleAssignmentRow:
        await lock_active_organization(self._session, organization_id)
        organization = await self._session.get(OrganizationRow, organization_id)
        group = await self._session.get(GroupRow, group_id)
        role = await self._session.get(RoleRow, role_key)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        if group is None or group.organization_id != organization_id:
            raise LookupError("organization group not found")
        if role is None:
            raise LookupError("LP-defined role not found")
        await self._validate_actor(organization_id, assigned_by_principal_id)
        result = await self._session.execute(
            select(GroupRoleAssignmentRow)
            .where(
                GroupRoleAssignmentRow.organization_id == organization_id,
                GroupRoleAssignmentRow.group_id == group_id,
                GroupRoleAssignmentRow.role_key == role_key,
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is not None:
            if row.status == "active":
                raise ValueError("role is already assigned to this group")
            row.status = "active"
            row.assigned_by_principal_id = assigned_by_principal_id
            row.revoked_by_principal_id = None
            row.revoked_at = None
        else:
            row = GroupRoleAssignmentRow(
                id=uuid4(),
                organization_id=organization_id,
                group_id=group_id,
                role_key=role_key,
                assigned_by_principal_id=assigned_by_principal_id,
                status="active",
            )
            self._session.add(row)
        await self._session.flush()
        return row

    async def assign_role_to_member(
        self,
        organization_id: UUID,
        membership_id: UUID,
        role_key: str,
        *,
        assigned_by_principal_id: UUID | None = None,
    ) -> MemberRoleAssignmentRow:
        await lock_active_organization(self._session, organization_id)
        organization = await self._session.get(OrganizationRow, organization_id)
        membership = await self._session.get(OrganizationMembershipRow, membership_id)
        role = await self._session.get(RoleRow, role_key)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        if (
            membership is None
            or membership.organization_id != organization_id
            or membership.status != "active"
        ):
            raise LookupError("active organization membership not found")
        if role is None:
            raise LookupError("LP-defined role not found")
        await self._validate_actor(organization_id, assigned_by_principal_id)
        result = await self._session.execute(
            select(MemberRoleAssignmentRow)
            .where(
                MemberRoleAssignmentRow.organization_id == organization_id,
                MemberRoleAssignmentRow.membership_id == membership_id,
                MemberRoleAssignmentRow.role_key == role_key,
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is not None:
            if row.status == "active":
                raise ValueError("role is already assigned to this member")
            row.status = "active"
            row.assigned_by_principal_id = assigned_by_principal_id
            row.revoked_by_principal_id = None
            row.revoked_at = None
        else:
            row = MemberRoleAssignmentRow(
                id=uuid4(),
                organization_id=organization_id,
                membership_id=membership_id,
                role_key=role_key,
                assigned_by_principal_id=assigned_by_principal_id,
                status="active",
            )
            self._session.add(row)
        await self._session.flush()
        return row

    async def revoke_group_role(
        self,
        organization_id: UUID,
        group_id: UUID,
        role_key: str,
        *,
        revoked_by_principal_id: UUID | None = None,
    ) -> GroupRoleAssignmentRow:
        await lock_active_organization(self._session, organization_id)
        organization = await self._session.get(OrganizationRow, organization_id)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        group_memberships = (
            await self._session.execute(
                select(OrganizationMembershipRow.principal_id)
                .join(
                    GroupMembershipRow,
                    GroupMembershipRow.membership_id == OrganizationMembershipRow.id,
                )
                .where(
                    GroupMembershipRow.organization_id == organization_id,
                    GroupMembershipRow.group_id == group_id,
                    GroupMembershipRow.status == "active",
                    OrganizationMembershipRow.status == "active",
                )
            )
        ).scalars().all()
        group_had_administrator = False
        for principal_id in group_memberships:
            permissions = await self.effective_permissions(organization_id, principal_id)
            if "organization.manage_members" in permissions:
                group_had_administrator = True
                break
        await self._validate_actor(organization_id, revoked_by_principal_id)
        result = await self._session.execute(
            select(GroupRoleAssignmentRow)
            .where(
                GroupRoleAssignmentRow.organization_id == organization_id,
                GroupRoleAssignmentRow.group_id == group_id,
                GroupRoleAssignmentRow.role_key == role_key,
                GroupRoleAssignmentRow.status == "active",
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("active group role assignment not found")
        previous_revoked_by = row.revoked_by_principal_id
        previous_revoked_at = row.revoked_at
        row.status = "revoked"
        row.revoked_by_principal_id = revoked_by_principal_id
        row.revoked_at = datetime.now(UTC)
        await self._session.flush()
        if group_had_administrator:
            try:
                await assert_active_administrator_remains(self._session, organization_id)
            except LastAdministratorError:
                row.status = "active"
                row.revoked_by_principal_id = previous_revoked_by
                row.revoked_at = previous_revoked_at
                await self._session.flush()
                raise
        return row

    async def revoke_member_role(
        self,
        organization_id: UUID,
        membership_id: UUID,
        role_key: str,
        *,
        revoked_by_principal_id: UUID | None = None,
    ) -> MemberRoleAssignmentRow:
        await lock_active_organization(self._session, organization_id)
        organization = await self._session.get(OrganizationRow, organization_id)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        membership = await self._session.get(OrganizationMembershipRow, membership_id)
        if membership is None or membership.organization_id != organization_id:
            raise LookupError("organization membership not found")
        before_permissions = await self.effective_permissions(
            organization_id, membership.principal_id
        )
        await self._validate_actor(organization_id, revoked_by_principal_id)
        result = await self._session.execute(
            select(MemberRoleAssignmentRow)
            .where(
                MemberRoleAssignmentRow.organization_id == organization_id,
                MemberRoleAssignmentRow.membership_id == membership_id,
                MemberRoleAssignmentRow.role_key == role_key,
                MemberRoleAssignmentRow.status == "active",
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("active member role assignment not found")
        previous_revoked_by = row.revoked_by_principal_id
        previous_revoked_at = row.revoked_at
        row.status = "revoked"
        row.revoked_by_principal_id = revoked_by_principal_id
        row.revoked_at = datetime.now(UTC)
        await self._session.flush()
        if "organization.manage_members" in before_permissions:
            try:
                await assert_active_administrator_remains(self._session, organization_id)
            except LastAdministratorError:
                row.status = "active"
                row.revoked_by_principal_id = previous_revoked_by
                row.revoked_at = previous_revoked_at
                await self._session.flush()
                raise
        return row

    async def effective_permissions(
        self, organization_id: UUID, principal_id: UUID
    ) -> frozenset[str]:
        """Resolve current permissions from persistence; no session claims/cache."""
        result = await self._session.execute(
            select(OrganizationRow.id)
            .join(
                OrganizationMembershipRow,
                OrganizationMembershipRow.organization_id == OrganizationRow.id,
            )
            .join(PrincipalRow, PrincipalRow.id == OrganizationMembershipRow.principal_id)
            .where(
                OrganizationRow.id == organization_id,
                OrganizationRow.status == "active",
                OrganizationMembershipRow.principal_id == principal_id,
                OrganizationMembershipRow.status == "active",
                PrincipalRow.status == "active",
            )
        )
        if result.scalar_one_or_none() is None:
            return frozenset()

        group_permissions = (
            select(RolePermissionRow.permission_key)
            .select_from(GroupMembershipRow)
            .join(
                GroupRoleAssignmentRow,
                (GroupRoleAssignmentRow.group_id == GroupMembershipRow.group_id)
                & (GroupRoleAssignmentRow.organization_id == GroupMembershipRow.organization_id),
            )
            .join(RolePermissionRow, RolePermissionRow.role_key == GroupRoleAssignmentRow.role_key)
            .join(
                OrganizationMembershipRow,
                OrganizationMembershipRow.id == GroupMembershipRow.membership_id,
            )
            .where(
                GroupMembershipRow.organization_id == organization_id,
                GroupMembershipRow.status == "active",
                GroupRoleAssignmentRow.status == "active",
                OrganizationMembershipRow.principal_id == principal_id,
                OrganizationMembershipRow.status == "active",
            )
        )
        direct_permissions = (
            select(RolePermissionRow.permission_key)
            .select_from(MemberRoleAssignmentRow)
            .join(RolePermissionRow, RolePermissionRow.role_key == MemberRoleAssignmentRow.role_key)
            .join(
                OrganizationMembershipRow,
                OrganizationMembershipRow.id == MemberRoleAssignmentRow.membership_id,
            )
            .where(
                MemberRoleAssignmentRow.organization_id == organization_id,
                MemberRoleAssignmentRow.status == "active",
                OrganizationMembershipRow.principal_id == principal_id,
                OrganizationMembershipRow.status == "active",
            )
        )
        permissions = await self._session.execute(union(group_permissions, direct_permissions))
        return frozenset(permissions.scalars().all())

    async def _validate_actor(
        self, organization_id: UUID, actor_id: UUID | None
    ) -> None:
        if actor_id is None:
            return
        actor = await self._session.get(PrincipalRow, actor_id)
        membership = await self._session.execute(
            select(OrganizationMembershipRow.id).where(
                OrganizationMembershipRow.organization_id == organization_id,
                OrganizationMembershipRow.principal_id == actor_id,
                OrganizationMembershipRow.status == "active",
            )
        )
        if actor is None or actor.status != "active" or membership.scalar_one_or_none() is None:
            raise LookupError("active assigning organization member not found")
