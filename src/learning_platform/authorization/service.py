"""Resolve LP authorization from authoritative persistence on every request."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.infrastructure.persistence.models.organization import (
    AuthorizationPermissionRow,
    AuthorizationRoleRow,
    ExternalIdentityRow,
    GroupRoleAssignmentRow,
    MemberRoleAssignmentRow,
    OrganizationGroupMembershipRow,
    OrganizationMembershipRow,
    OrganizationRow,
    RolePermissionRow,
)


@dataclass(frozen=True, slots=True)
class AuthorizationContext:
    organization_id: UUID
    principal_id: UUID
    membership_id: UUID
    role_keys: frozenset[str]
    permissions: frozenset[str]


class OrganizationAuthorizationService:
    """No session claims, email matching, or cached permission snapshots are trusted."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def resolve(
        self, principal: AuthenticatedPrincipal, organization_id: UUID
    ) -> AuthorizationContext | None:
        organization = await self._session.scalar(
            select(OrganizationRow.id).where(
                OrganizationRow.id == organization_id,
                OrganizationRow.status == "active",
            )
        )
        if organization is None:
            return None

        principal_id = await self._session.scalar(
            select(ExternalIdentityRow.principal_id).where(
                ExternalIdentityRow.issuer == principal.issuer,
                ExternalIdentityRow.subject == principal.subject,
            )
        )
        if principal_id is None:
            return None

        membership = await self._session.scalar(
            select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.organization_id == organization_id,
                OrganizationMembershipRow.principal_id == principal_id,
                OrganizationMembershipRow.status == "active",
            )
        )
        if membership is None:
            return None

        member_roles = select(MemberRoleAssignmentRow.role_id).where(
            MemberRoleAssignmentRow.membership_id == membership.id
        )
        group_roles = (
            select(GroupRoleAssignmentRow.role_id)
            .join(
                OrganizationGroupMembershipRow,
                OrganizationGroupMembershipRow.group_id == GroupRoleAssignmentRow.group_id,
            )
            .where(
                OrganizationGroupMembershipRow.membership_id == membership.id,
                OrganizationGroupMembershipRow.organization_id == organization_id,
            )
        )
        role_ids = member_roles.union(group_roles).subquery()
        role_keys = await self._session.scalars(
            select(AuthorizationRoleRow.key).where(
                AuthorizationRoleRow.id.in_(select(role_ids.c.role_id))
            )
        )
        permission_keys = await self._session.scalars(
            select(AuthorizationPermissionRow.key)
            .join(
                RolePermissionRow,
                RolePermissionRow.permission_id == AuthorizationPermissionRow.id,
            )
            .where(RolePermissionRow.role_id.in_(select(role_ids.c.role_id)))
        )
        return AuthorizationContext(
            organization_id=organization_id,
            principal_id=principal_id,
            membership_id=membership.id,
            role_keys=frozenset(role_keys.all()),
            permissions=frozenset(permission_keys.all()),
        )
