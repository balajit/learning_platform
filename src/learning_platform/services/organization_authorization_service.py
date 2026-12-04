"""Transactional application boundary for organization authorization mutations.

Callers must perform the permission check for the requested operation before
calling this service. The repository layer independently enforces organization
scope and the last-administrator invariant.
"""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.group import (
    GroupMembershipRow,
    GroupRoleAssignmentRow,
    MemberRoleAssignmentRow,
)
from learning_platform.infrastructure.persistence.models.organization import (
    OrganizationMembershipRow,
)
from learning_platform.infrastructure.persistence.repositories.group_authorization import (
    GroupAuthorizationRepository,
)
from learning_platform.infrastructure.persistence.repositories.organization import (
    OrganizationRepository,
)
from learning_platform.infrastructure.persistence.repositories.principal import (
    PrincipalIdentityRepository,
)


class OrganizationPermissionDenied(PermissionError):
    """The authenticated principal lacks current permission in the organization."""


class OrganizationAuthorizationService:
    """Execute administrative mutations inside an operation-level savepoint.

    The caller owns the outer unit-of-work commit/rollback. The savepoint makes
    a rejected last-administrator transition atomic even if the caller handles
    the domain exception and continues using the surrounding session.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._groups = GroupAuthorizationRepository(session)
        self._organizations = OrganizationRepository(session)
        self._identities = PrincipalIdentityRepository(session)

    async def require_permissions(
        self, *, issuer: str, subject: str, organization_id: UUID,
        permissions: set[str] | frozenset[str],
    ) -> UUID:
        """Resolve one principal and check all required current grants."""
        required = frozenset(permission.strip() for permission in permissions)
        if not required or any(not permission for permission in required):
            raise ValueError("at least one non-empty permission is required")
        principal = await self._identities.find_by_identity(issuer=issuer, subject=subject)
        if principal is None or principal.status != "active":
            raise OrganizationPermissionDenied("organization permission denied")
        effective = await self._groups.effective_permissions(organization_id, principal.id)
        if not required.issubset(effective):
            raise OrganizationPermissionDenied("organization permission denied")
        return principal.id

    async def require_permission(
        self, *, issuer: str, subject: str, organization_id: UUID, permission: str,
    ) -> UUID:
        """Resolve the canonical principal and require one current LP permission."""
        return await self.require_permissions(
            issuer=issuer, subject=subject, organization_id=organization_id,
            permissions={permission},
        )

    async def remove_group_member(
        self,
        organization_id: UUID,
        group_id: UUID,
        membership_id: UUID,
        *,
        removed_by_principal_id: UUID | None = None,
    ) -> GroupMembershipRow:
        async with self._session.begin_nested():
            return await self._groups.remove_member(
                organization_id,
                group_id,
                membership_id,
                removed_by_principal_id=removed_by_principal_id,
            )

    async def revoke_group_role(
        self,
        organization_id: UUID,
        group_id: UUID,
        role_key: str,
        *,
        revoked_by_principal_id: UUID | None = None,
    ) -> GroupRoleAssignmentRow:
        async with self._session.begin_nested():
            return await self._groups.revoke_group_role(
                organization_id,
                group_id,
                role_key,
                revoked_by_principal_id=revoked_by_principal_id,
            )

    async def revoke_member_role(
        self,
        organization_id: UUID,
        membership_id: UUID,
        role_key: str,
        *,
        revoked_by_principal_id: UUID | None = None,
    ) -> MemberRoleAssignmentRow:
        async with self._session.begin_nested():
            return await self._groups.revoke_member_role(
                organization_id,
                membership_id,
                role_key,
                revoked_by_principal_id=revoked_by_principal_id,
            )

    async def set_membership_status(
        self,
        organization_id: UUID,
        principal_id: UUID,
        status: str,
        *,
        updated_by_principal_id: UUID | None = None,
    ) -> OrganizationMembershipRow:
        async with self._session.begin_nested():
            return await self._organizations.set_membership_status(
                organization_id,
                principal_id,
                status,
                updated_by_principal_id=updated_by_principal_id,
            )
