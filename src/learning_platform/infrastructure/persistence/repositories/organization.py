"""Persistence repository for LP organizations and memberships."""
from __future__ import annotations

import re
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.group import (
    GroupRoleAssignmentRow,
    GroupRow,
)
from learning_platform.infrastructure.persistence.models.organization import (
    OrganizationMembershipRow,
    OrganizationRow,
)
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.infrastructure.persistence.repositories.group_authorization import (
    GroupAuthorizationRepository,
)
from learning_platform.infrastructure.persistence.repositories.organization_admin_guard import (
    LastAdministratorError,
    assert_active_administrator_remains,
    lock_active_organization,
)


_SLUG_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,126}[a-z0-9])?")


class OrganizationRepository(BaseRepository[OrganizationRow]):
    """Create organizations and manage their membership records.

    This repository is an internal persistence boundary. It exposes no HTTP
    provisioning path and does not itself confer administrator privileges.
    """

    model_class = OrganizationRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create_organization(
        self, *, slug: str, name: str, created_by_principal_id: UUID | None = None
    ) -> OrganizationRow:
        normalized_slug = slug.strip().lower()
        normalized_name = name.strip()
        if not _SLUG_PATTERN.fullmatch(normalized_slug):
            raise ValueError("organization slug must be 1-128 lowercase letters, digits, or hyphens")
        if not normalized_name:
            raise ValueError("organization name must not be empty")
        if created_by_principal_id is not None:
            actor = await self._session.get(PrincipalRow, created_by_principal_id)
            if actor is None or actor.status != "active":
                raise LookupError("active creating principal not found")
        row = OrganizationRow(
            id=uuid4(),
            slug=normalized_slug,
            name=normalized_name,
            status="active",
            created_by_principal_id=created_by_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        self._session.add_all(
            [
                GroupRow(
                    organization_id=row.id,
                    slug="admins",
                    name="Admins",
                    system_key="admins",
                ),
                GroupRow(
                    organization_id=row.id,
                    slug="instructors",
                    name="Instructors",
                    system_key="instructors",
                ),
            ]
        )
        await self._session.flush()
        default_groups = (
            await self._session.execute(
                select(GroupRow).where(
                    GroupRow.organization_id == row.id,
                    GroupRow.system_key.in_(("admins", "instructors")),
                )
            )
        ).scalars().all()
        groups_by_key = {group.system_key: group for group in default_groups}
        if set(groups_by_key) != {"admins", "instructors"}:
            raise RuntimeError("default organization groups were not created")
        self._session.add_all(
            [
                GroupRoleAssignmentRow(
                    organization_id=row.id,
                    group_id=groups_by_key["admins"].id,
                    role_key="organization_administrator",
                ),
                GroupRoleAssignmentRow(
                    organization_id=row.id,
                    group_id=groups_by_key["instructors"].id,
                    role_key="instructor",
                ),
            ]
        )
        await self._session.flush()
        return row

    async def find_organization(self, organization_id: UUID) -> OrganizationRow | None:
        return await self._session.get(OrganizationRow, organization_id)

    async def set_organization_status(
        self,
        organization_id: UUID,
        status: str,
        *,
        updated_by_principal_id: UUID | None = None,
    ) -> OrganizationRow:
        normalized_status = status.strip().lower()
        if normalized_status not in {"active", "suspended", "disabled"}:
            raise ValueError("organization status must be active, suspended, or disabled")
        result = await self._session.execute(
            select(OrganizationRow)
            .where(OrganizationRow.id == organization_id)
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("organization not found")
        await self._require_active_org_actor(organization_id, updated_by_principal_id)
        previous_status = row.status
        previous_updated_by = row.updated_by_principal_id
        row.status = normalized_status
        row.updated_by_principal_id = updated_by_principal_id
        await self._session.flush()
        if previous_status != "active" and normalized_status == "active":
            try:
                await assert_active_administrator_remains(self._session, organization_id)
            except LastAdministratorError:
                row.status = previous_status
                row.updated_by_principal_id = previous_updated_by
                await self._session.flush()
                raise
        return row

    async def create_membership(
        self,
        organization_id: UUID,
        principal_id: UUID,
        *,
        created_by_principal_id: UUID | None = None,
    ) -> OrganizationMembershipRow:
        """Create a membership; duplicate and cross-scope safety is DB-enforced."""
        organization = await self._session.get(OrganizationRow, organization_id)
        if organization is None or organization.status != "active":
            raise LookupError("active organization not found")
        principal = await self._session.get(PrincipalRow, principal_id)
        if principal is None or principal.status != "active":
            raise LookupError("active LP principal not found")
        await self._require_active_org_actor(organization_id, created_by_principal_id)
        row = OrganizationMembershipRow(
            id=uuid4(),
            organization_id=organization_id,
            principal_id=principal_id,
            status="active",
            created_by_principal_id=created_by_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_membership(
        self, organization_id: UUID, principal_id: UUID, *, active_only: bool = False
    ) -> OrganizationMembershipRow | None:
        statement = select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.organization_id == organization_id,
            OrganizationMembershipRow.principal_id == principal_id,
        )
        if active_only:
            statement = statement.where(OrganizationMembershipRow.status == "active")
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def set_membership_status(
        self,
        organization_id: UUID,
        principal_id: UUID,
        status: str,
        *,
        updated_by_principal_id: UUID | None = None,
    ) -> OrganizationMembershipRow:
        normalized_status = status.strip().lower()
        if normalized_status not in {"active", "suspended", "removed"}:
            raise ValueError("membership status must be active, suspended, or removed")
        await lock_active_organization(self._session, organization_id)
        result = await self._session.execute(
            select(OrganizationMembershipRow)
            .where(
                OrganizationMembershipRow.organization_id == organization_id,
                OrganizationMembershipRow.principal_id == principal_id,
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("organization membership not found")
        if normalized_status == "active":
            organization = await self._session.get(OrganizationRow, organization_id)
            principal = await self._session.get(PrincipalRow, principal_id)
            if organization is None or organization.status != "active":
                raise LookupError("active organization not found")
            if principal is None or principal.status != "active":
                raise LookupError("active LP principal not found")
        await self._require_active_org_actor(organization_id, updated_by_principal_id)
        before_permissions = frozenset()
        if row.status == "active" and normalized_status != "active":
            before_permissions = await GroupAuthorizationRepository(
                self._session
            ).effective_permissions(organization_id, principal_id)
        previous_status = row.status
        previous_updated_by = row.updated_by_principal_id
        row.status = normalized_status
        row.updated_by_principal_id = updated_by_principal_id
        await self._session.flush()
        if "organization.manage_members" in before_permissions:
            try:
                await assert_active_administrator_remains(self._session, organization_id)
            except LastAdministratorError:
                row.status = previous_status
                row.updated_by_principal_id = previous_updated_by
                await self._session.flush()
                raise
        return row

    async def list_memberships(
        self, organization_id: UUID, *, active_only: bool = False
    ) -> list[OrganizationMembershipRow]:
        statement = select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.organization_id == organization_id
        )
        if active_only:
            statement = statement.where(OrganizationMembershipRow.status == "active")
        result = await self._session.execute(
            statement.order_by(OrganizationMembershipRow.created_at, OrganizationMembershipRow.id)
        )
        return list(result.scalars().all())


    async def _require_active_org_actor(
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
            raise LookupError("active organization actor not found")
