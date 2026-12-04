"""Persistence repository for organization groups and role assignments."""
from __future__ import annotations
import re
from uuid import UUID, uuid4
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.authorization_groups import (
    GroupMembershipRow, GroupRoleAssignmentRow, GroupRow, MemberRoleAssignmentRow,
)
from learning_platform.infrastructure.persistence.models.authorization_catalog import RoleRow
from learning_platform.infrastructure.persistence.models.organization import OrganizationMembershipRow, OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository

_KEY = re.compile(r"[a-z0-9](?:[a-z0-9_-]{0,78}[a-z0-9])?")

class OrganizationGroupRepository(BaseRepository[GroupRow]):
    """Organization-scoped group and assignment persistence; no policy bypass is exposed."""

    model_class = GroupRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def _require_actor(self, principal_id: UUID) -> PrincipalRow:
        actor = await self._session.get(PrincipalRow, principal_id)
        if actor is None or actor.status != "active":
            raise LookupError("active actor principal not found")
        return actor

    async def _require_org(self, organization_id: UUID) -> OrganizationRow:
        organization = await self._session.get(OrganizationRow, organization_id)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        return organization

    async def create_group(
        self, organization_id: UUID, *, key: str, name: str, actor_principal_id: UUID,
        is_system: bool = False,
    ) -> GroupRow:
        await self._require_org(organization_id)
        await self._require_actor(actor_principal_id)
        normalized_key, normalized_name = key.strip().lower(), name.strip()
        if not _KEY.fullmatch(normalized_key):
            raise ValueError("group key must contain lowercase letters, digits, hyphens, or underscores")
        if not normalized_name:
            raise ValueError("group name must not be empty")
        row = GroupRow(
            id=uuid4(), organization_id=organization_id, key=normalized_key,
            name=normalized_name, status="active", is_system=is_system,
            created_by_principal_id=actor_principal_id,
            updated_by_principal_id=actor_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_group(self, organization_id: UUID, group_id: UUID) -> GroupRow | None:
        result = await self._session.execute(select(GroupRow).where(
            GroupRow.id == group_id, GroupRow.organization_id == organization_id
        ))
        return result.scalar_one_or_none()

    async def list_groups(self, organization_id: UUID, *, active_only: bool = False) -> list[GroupRow]:
        statement = select(GroupRow).where(GroupRow.organization_id == organization_id)
        if active_only:
            statement = statement.where(GroupRow.status == "active")
        result = await self._session.execute(statement.order_by(GroupRow.name, GroupRow.id))
        return list(result.scalars().all())

    async def set_group_status(
        self, organization_id: UUID, group_id: UUID, status: str, *, actor_principal_id: UUID
    ) -> GroupRow:
        normalized = status.strip().lower()
        if normalized not in {"active", "suspended", "disabled"}:
            raise ValueError("invalid group status")
        await self._require_actor(actor_principal_id)
        row = await self.find_group(organization_id, group_id)
        if row is None:
            raise LookupError("organization group not found")
        if row.is_system and normalized != "active":
            raise ValueError("system default groups cannot be disabled")
        row.status = normalized
        row.updated_by_principal_id = actor_principal_id
        await self._session.flush()
        return row

    async def add_member_to_group(
        self, organization_id: UUID, group_id: UUID, membership_id: UUID,
        *, actor_principal_id: UUID,
    ) -> GroupMembershipRow:
        await self._require_actor(actor_principal_id)
        await self._require_org(organization_id)
        group = await self.find_group(organization_id, group_id)
        member = await self._session.get(OrganizationMembershipRow, membership_id)
        if group is None or group.status != "active":
            raise LookupError("active organization group not found")
        if member is None or member.organization_id != organization_id or member.status != "active":
            raise LookupError("active organization membership not found")
        row = GroupMembershipRow(
            id=uuid4(), organization_id=organization_id, group_id=group_id,
            membership_id=membership_id, created_by_principal_id=actor_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def remove_member_from_group(
        self, organization_id: UUID, group_id: UUID, membership_id: UUID,
        *, actor_principal_id: UUID,
    ) -> bool:
        await self._require_actor(actor_principal_id)
        result = await self._session.execute(select(GroupMembershipRow).where(
            GroupMembershipRow.organization_id == organization_id,
            GroupMembershipRow.group_id == group_id,
            GroupMembershipRow.membership_id == membership_id,
        ).with_for_update())
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def _role(self, role_key: str) -> RoleRow:
        role = (await self._session.execute(select(RoleRow).where(RoleRow.key == role_key))).scalar_one_or_none()
        if role is None:
            raise LookupError("LP-defined role not found")
        return role

    async def assign_role_to_group(
        self, organization_id: UUID, group_id: UUID, role_key: str, *, actor_principal_id: UUID
    ) -> GroupRoleAssignmentRow:
        await self._require_actor(actor_principal_id)
        await self._require_org(organization_id)
        group = await self.find_group(organization_id, group_id)
        if group is None or group.status != "active":
            raise LookupError("active organization group not found")
        role = await self._role(role_key)
        row = GroupRoleAssignmentRow(
            id=uuid4(), organization_id=organization_id, group_id=group_id,
            role_key=role.key, created_by_principal_id=actor_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def assign_role_to_member(
        self, organization_id: UUID, membership_id: UUID, role_key: str, *, actor_principal_id: UUID
    ) -> MemberRoleAssignmentRow:
        await self._require_actor(actor_principal_id)
        await self._require_org(organization_id)
        member = await self._session.get(OrganizationMembershipRow, membership_id)
        if member is None or member.organization_id != organization_id or member.status != "active":
            raise LookupError("active organization membership not found")
        role = await self._role(role_key)
        row = MemberRoleAssignmentRow(
            id=uuid4(), organization_id=organization_id, membership_id=membership_id,
            role_key=role.key, created_by_principal_id=actor_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def remove_group_role(
        self, organization_id: UUID, group_id: UUID, role_key: str, *, actor_principal_id: UUID
    ) -> bool:
        await self._require_actor(actor_principal_id)
        result = await self._session.execute(select(GroupRoleAssignmentRow).where(
            GroupRoleAssignmentRow.organization_id == organization_id,
            GroupRoleAssignmentRow.group_id == group_id,
            GroupRoleAssignmentRow.role_key == role_key,
        ).with_for_update())
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def remove_member_role(
        self, organization_id: UUID, membership_id: UUID, role_key: str, *, actor_principal_id: UUID
    ) -> bool:
        await self._require_actor(actor_principal_id)
        result = await self._session.execute(select(MemberRoleAssignmentRow).where(
            MemberRoleAssignmentRow.organization_id == organization_id,
            MemberRoleAssignmentRow.membership_id == membership_id,
            MemberRoleAssignmentRow.role_key == role_key,
        ).with_for_update())
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True
