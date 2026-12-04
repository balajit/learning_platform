"""Trusted organization provisioning and organization administration operations."""
from __future__ import annotations

import re
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.organization import (
    AuthorizationRoleRow,
    ExternalIdentityRow,
    GroupRoleAssignmentRow,
    MemberRoleAssignmentRow,
    OrganizationGroupMembershipRow,
    OrganizationGroupRow,
    OrganizationMembershipRow,
    OrganizationRow,
    PrincipalRow,
)


class OrganizationProvisioningService:
    """Trusted bootstrap entry point; deliberately not exposed as a public route."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def provision_organization(
        self, *, slug: str, name: str, issuer: str, subject: str,
        email: str | None = None, display_name: str | None = None,
    ) -> tuple[OrganizationRow, OrganizationMembershipRow]:
        normalized_slug = slug.strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", normalized_slug):
            raise ValueError("organization slug must contain lowercase letters, digits, and hyphens")
        if not issuer.strip() or not subject.strip() or not name.strip():
            raise ValueError("organization name and trusted issuer/subject are required")
        existing = await self._session.scalar(
            select(ExternalIdentityRow).where(
                ExternalIdentityRow.issuer == issuer.strip(),
                ExternalIdentityRow.subject == subject.strip(),
            )
        )
        if existing is None:
            principal = PrincipalRow(id=uuid4())
            self._session.add(principal)
            await self._session.flush()
            identity = ExternalIdentityRow(
                id=uuid4(), principal_id=principal.id, issuer=issuer.strip(),
                subject=subject.strip(), email=email, display_name=display_name,
            )
            self._session.add(identity)
            await self._session.flush()
            principal_id = principal.id
        else:
            principal_id = existing.principal_id

        organization = OrganizationRow(
            id=uuid4(), slug=normalized_slug, name=name.strip(), status="active"
        )
        membership = OrganizationMembershipRow(
            id=uuid4(), organization_id=organization.id,
            principal_id=principal_id, status="active",
        )
        admins = OrganizationGroupRow(
            id=uuid4(), organization_id=organization.id,
            slug="admins", name="Admins", is_system=True,
        )
        instructors = OrganizationGroupRow(
            id=uuid4(), organization_id=organization.id,
            slug="instructors", name="Instructors", is_system=True,
        )
        self._session.add_all([organization, membership, admins, instructors])
        await self._session.flush()

        admin_role = await self._session.scalar(
            select(AuthorizationRoleRow).where(AuthorizationRoleRow.key == "organization_admin")
        )
        if admin_role is None:
            raise RuntimeError("system role catalog is not installed")
        self._session.add_all([
            GroupRoleAssignmentRow(group_id=admins.id, role_id=admin_role.id),
            OrganizationGroupMembershipRow(
                group_id=admins.id, membership_id=membership.id,
                organization_id=organization.id,
            ),
        ])
        await self._session.flush()
        return organization, membership


class OrganizationAdministrationService:
    """Organization-scoped membership, group, and role assignment operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_member(
        self, organization_id: UUID, *, issuer: str, subject: str,
        email: str | None = None, display_name: str | None = None,
    ) -> OrganizationMembershipRow:
        identity = await self._session.scalar(
            select(ExternalIdentityRow).where(
                ExternalIdentityRow.issuer == issuer.strip(),
                ExternalIdentityRow.subject == subject.strip(),
            )
        )
        if identity is None:
            principal = PrincipalRow(id=uuid4())
            self._session.add(principal)
            await self._session.flush()
            identity = ExternalIdentityRow(
                id=uuid4(), principal_id=principal.id, issuer=issuer.strip(),
                subject=subject.strip(), email=email, display_name=display_name,
            )
            self._session.add(identity)
            await self._session.flush()
        existing = await self._session.scalar(
            select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.organization_id == organization_id,
                OrganizationMembershipRow.principal_id == identity.principal_id,
            )
        )
        if existing is not None:
            raise ValueError("identity already has an organization membership")
        membership = OrganizationMembershipRow(
            id=uuid4(), organization_id=organization_id,
            principal_id=identity.principal_id, status="active",
        )
        self._session.add(membership)
        await self._session.flush()
        return membership

    async def create_group(
        self, organization_id: UUID, *, slug: str, name: str
    ) -> OrganizationGroupRow:
        normalized_slug = slug.strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", normalized_slug):
            raise ValueError("group slug must contain lowercase letters, digits, and hyphens")
        group = OrganizationGroupRow(
            id=uuid4(), organization_id=organization_id,
            slug=normalized_slug, name=name.strip(), is_system=False,
        )
        self._session.add(group)
        await self._session.flush()
        return group

    async def add_member_to_group(
        self, organization_id: UUID, group_id: UUID, membership_id: UUID
    ) -> None:
        group = await self._session.scalar(
            select(OrganizationGroupRow).where(
                OrganizationGroupRow.id == group_id,
                OrganizationGroupRow.organization_id == organization_id,
            )
        )
        member = await self._session.scalar(
            select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.id == membership_id,
                OrganizationMembershipRow.organization_id == organization_id,
                OrganizationMembershipRow.status == "active",
            )
        )
        if group is None or member is None:
            raise LookupError("group or active organization membership not found")
        self._session.add(OrganizationGroupMembershipRow(
            group_id=group_id, membership_id=membership_id,
            organization_id=organization_id,
        ))
        await self._session.flush()

    async def assign_role_to_group(
        self, organization_id: UUID, group_id: UUID, role_key: str
    ) -> None:
        group = await self._session.scalar(
            select(OrganizationGroupRow).where(
                OrganizationGroupRow.id == group_id,
                OrganizationGroupRow.organization_id == organization_id,
            )
        )
        role = await self._session.scalar(
            select(AuthorizationRoleRow).where(AuthorizationRoleRow.key == role_key)
        )
        if group is None or role is None:
            raise LookupError("organization group or platform role not found")
        self._session.add(GroupRoleAssignmentRow(group_id=group_id, role_id=role.id))
        await self._session.flush()

    async def assign_role_to_member(
        self, organization_id: UUID, membership_id: UUID, role_key: str
    ) -> None:
        member = await self._session.scalar(
            select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.id == membership_id,
                OrganizationMembershipRow.organization_id == organization_id,
                OrganizationMembershipRow.status == "active",
            )
        )
        role = await self._session.scalar(
            select(AuthorizationRoleRow).where(AuthorizationRoleRow.key == role_key)
        )
        if member is None or role is None:
            raise LookupError("active organization membership or platform role not found")
        self._session.add(MemberRoleAssignmentRow(membership_id=membership_id, role_id=role.id))
        await self._session.flush()

    async def deactivate_member(
        self, organization_id: UUID, membership_id: UUID
    ) -> bool:
        member = await self._session.scalar(
            select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.id == membership_id,
                OrganizationMembershipRow.organization_id == organization_id,
            )
        )
        if member is None:
            return False
        member.status = "inactive"
        await self._session.flush()
        return True
