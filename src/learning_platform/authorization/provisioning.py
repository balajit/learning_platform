"""Trusted organization provisioning and organization administration operations."""
from __future__ import annotations

import re
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.organization import (
    AuthorizationRoleRow, ExternalIdentityRow, GroupRoleAssignmentRow,
    MemberRoleAssignmentRow, OrganizationGroupMembershipRow, OrganizationGroupRow,
    OrganizationMembershipRow, OrganizationRow, PrincipalRow,
)


class OrganizationProvisioningService:
    """Trusted bootstrap entry point; deliberately not exposed as a public route."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def link_external_identity(
        self, principal_id: UUID, *, issuer: str, subject: str,
        email: str | None = None, display_name: str | None = None,
    ) -> ExternalIdentityRow:
        if not issuer.strip() or not subject.strip():
            raise ValueError("issuer and subject must not be blank")
        principal = await self._session.get(PrincipalRow, principal_id)
        if principal is None:
            raise LookupError("canonical principal not found")
        existing = await self._session.scalar(select(ExternalIdentityRow).where(
            ExternalIdentityRow.issuer == issuer.strip(),
            ExternalIdentityRow.subject == subject.strip(),
        ))
        if existing is not None:
            if existing.principal_id != principal_id:
                raise ValueError("external identity is already linked to another principal")
            return existing
        identity = ExternalIdentityRow(
            id=uuid4(), principal_id=principal_id, issuer=issuer.strip(),
            subject=subject.strip(), email=email, display_name=display_name,
        )
        self._session.add(identity)
        await self._session.flush()
        return identity

    async def provision_organization(
        self, *, slug: str, name: str, issuer: str, subject: str,
        email: str | None = None, display_name: str | None = None,
    ) -> tuple[OrganizationRow, OrganizationMembershipRow]:
        normalized_slug = slug.strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", normalized_slug):
            raise ValueError("organization slug must contain lowercase letters, digits, and hyphens")
        if not name.strip() or not issuer.strip() or not subject.strip():
            raise ValueError("organization name and trusted issuer/subject are required")
        identity = await self._session.scalar(select(ExternalIdentityRow).where(
            ExternalIdentityRow.issuer == issuer.strip(),
            ExternalIdentityRow.subject == subject.strip(),
        ))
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
        organization = OrganizationRow(
            id=uuid4(), slug=normalized_slug, name=name.strip(), status="active"
        )
        membership = OrganizationMembershipRow(
            id=uuid4(), organization_id=organization.id,
            principal_id=identity.principal_id, status="active",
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
        roles = {
            row.key: row for row in (await self._session.scalars(
                select(AuthorizationRoleRow).where(
                    AuthorizationRoleRow.key.in_(["organization_admin", "instructor"])
                )
            )).all()
        }
        if set(roles) != {"organization_admin", "instructor"}:
            raise RuntimeError("system role catalog is not installed")
        self._session.add_all([
            GroupRoleAssignmentRow(group_id=admins.id, role_id=roles["organization_admin"].id),
            GroupRoleAssignmentRow(group_id=instructors.id, role_id=roles["instructor"].id),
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
        if not issuer.strip() or not subject.strip():
            raise ValueError("issuer and subject must not be blank")
        identity = await self._session.scalar(select(ExternalIdentityRow).where(
            ExternalIdentityRow.issuer == issuer.strip(),
            ExternalIdentityRow.subject == subject.strip(),
        ))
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
        existing = await self._session.scalar(select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.organization_id == organization_id,
            OrganizationMembershipRow.principal_id == identity.principal_id,
        ))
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
        if not name.strip():
            raise ValueError("group name must not be blank")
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
        group = await self._session.scalar(select(OrganizationGroupRow).where(
            OrganizationGroupRow.id == group_id,
            OrganizationGroupRow.organization_id == organization_id,
        ))
        member = await self._session.scalar(select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.id == membership_id,
            OrganizationMembershipRow.organization_id == organization_id,
            OrganizationMembershipRow.status == "active",
        ))
        if group is None or member is None:
            raise LookupError("group or active organization membership not found")
        existing = await self._session.get(
            OrganizationGroupMembershipRow, (group_id, membership_id)
        )
        if existing is not None:
            return
        self._session.add(OrganizationGroupMembershipRow(
            group_id=group_id, membership_id=membership_id,
            organization_id=organization_id,
        ))
        await self._session.flush()

    async def assign_role_to_group(
        self, organization_id: UUID, group_id: UUID, role_key: str
    ) -> None:
        group = await self._session.scalar(select(OrganizationGroupRow).where(
            OrganizationGroupRow.id == group_id,
            OrganizationGroupRow.organization_id == organization_id,
        ))
        role = await self._session.scalar(select(AuthorizationRoleRow).where(
            AuthorizationRoleRow.key == role_key
        ))
        if group is None or role is None:
            raise LookupError("organization group or platform role not found")
        if await self._session.get(GroupRoleAssignmentRow, (group_id, role.id)) is None:
            self._session.add(GroupRoleAssignmentRow(group_id=group_id, role_id=role.id))
            await self._session.flush()

    async def assign_role_to_member(
        self, organization_id: UUID, membership_id: UUID, role_key: str
    ) -> None:
        member = await self._session.scalar(select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.id == membership_id,
            OrganizationMembershipRow.organization_id == organization_id,
            OrganizationMembershipRow.status == "active",
        ))
        role = await self._session.scalar(select(AuthorizationRoleRow).where(
            AuthorizationRoleRow.key == role_key
        ))
        if member is None or role is None:
            raise LookupError("active organization membership or platform role not found")
        if await self._session.get(MemberRoleAssignmentRow, (membership_id, role.id)) is None:
            self._session.add(MemberRoleAssignmentRow(membership_id=membership_id, role_id=role.id))
            await self._session.flush()

    async def _is_admin(self, organization_id: UUID, membership_id: UUID) -> bool:
        role_id = await self._session.scalar(select(AuthorizationRoleRow.id).where(
            AuthorizationRoleRow.key == "organization_admin"
        ))
        if role_id is None:
            return False
        direct = await self._session.scalar(select(MemberRoleAssignmentRow.membership_id).where(
            MemberRoleAssignmentRow.membership_id == membership_id,
            MemberRoleAssignmentRow.role_id == role_id,
        ))
        if direct is not None:
            return True
        grouped = await self._session.scalar(
            select(OrganizationGroupMembershipRow.membership_id)
            .join(GroupRoleAssignmentRow, GroupRoleAssignmentRow.group_id == OrganizationGroupMembershipRow.group_id)
            .where(
                OrganizationGroupMembershipRow.membership_id == membership_id,
                OrganizationGroupMembershipRow.organization_id == organization_id,
                GroupRoleAssignmentRow.role_id == role_id,
            )
        )
        return grouped is not None

    async def _ensure_not_last_admin(self, organization_id: UUID, membership_id: UUID) -> None:
        if not await self._is_admin(organization_id, membership_id):
            return
        role_id = await self._session.scalar(select(AuthorizationRoleRow.id).where(
            AuthorizationRoleRow.key == "organization_admin"
        ))
        if role_id is None:
            raise RuntimeError("organization administrator role is missing")
        direct = select(MemberRoleAssignmentRow.membership_id).where(
            MemberRoleAssignmentRow.role_id == role_id
        )
        grouped = (
            select(OrganizationGroupMembershipRow.membership_id)
            .join(GroupRoleAssignmentRow, GroupRoleAssignmentRow.group_id == OrganizationGroupMembershipRow.group_id)
            .where(
                OrganizationGroupMembershipRow.organization_id == organization_id,
                GroupRoleAssignmentRow.role_id == role_id,
            )
        )
        admins = direct.union(grouped).subquery()
        count = await self._session.scalar(
            select(func.count()).select_from(OrganizationMembershipRow).where(
                OrganizationMembershipRow.organization_id == organization_id,
                OrganizationMembershipRow.status == "active",
                OrganizationMembershipRow.id.in_(select(admins.c.membership_id)),
            )
        )
        if (count or 0) <= 1:
            raise ValueError("cannot remove or deactivate the last active organization administrator")

    async def remove_member_from_group(
        self, organization_id: UUID, group_id: UUID, membership_id: UUID
    ) -> bool:
        group = await self._session.scalar(select(OrganizationGroupRow).where(
            OrganizationGroupRow.id == group_id,
            OrganizationGroupRow.organization_id == organization_id,
        ))
        row = await self._session.get(OrganizationGroupMembershipRow, (group_id, membership_id))
        if group is None or row is None or row.organization_id != organization_id:
            return False
        admin_role = await self._session.scalar(select(AuthorizationRoleRow.id).where(
            AuthorizationRoleRow.key == "organization_admin"
        ))
        if admin_role is not None and await self._session.get(
            GroupRoleAssignmentRow, (group_id, admin_role)
        ) is not None:
            await self._ensure_not_last_admin(organization_id, membership_id)
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def remove_role_from_group(
        self, organization_id: UUID, group_id: UUID, role_key: str
    ) -> bool:
        group = await self._session.scalar(select(OrganizationGroupRow).where(
            OrganizationGroupRow.id == group_id,
            OrganizationGroupRow.organization_id == organization_id,
        ))
        role = await self._session.scalar(select(AuthorizationRoleRow).where(
            AuthorizationRoleRow.key == role_key
        ))
        if group is None or role is None:
            return False
        if role_key == "organization_admin":
            raise ValueError("the system administrator role cannot be removed from a group")
        assignment = await self._session.get(GroupRoleAssignmentRow, (group_id, role.id))
        if assignment is None:
            return False
        await self._session.delete(assignment)
        await self._session.flush()
        return True

    async def remove_role_from_member(
        self, organization_id: UUID, membership_id: UUID, role_key: str
    ) -> bool:
        member = await self._session.scalar(select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.id == membership_id,
            OrganizationMembershipRow.organization_id == organization_id,
        ))
        role = await self._session.scalar(select(AuthorizationRoleRow).where(
            AuthorizationRoleRow.key == role_key
        ))
        if member is None or role is None:
            return False
        if role_key == "organization_admin":
            await self._ensure_not_last_admin(organization_id, membership_id)
        assignment = await self._session.get(MemberRoleAssignmentRow, (membership_id, role.id))
        if assignment is None:
            return False
        await self._session.delete(assignment)
        await self._session.flush()
        return True

    async def reactivate_member(self, organization_id: UUID, membership_id: UUID) -> bool:
        member = await self._session.scalar(select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.id == membership_id,
            OrganizationMembershipRow.organization_id == organization_id,
        ))
        if member is None:
            return False
        member.status = "active"
        await self._session.flush()
        return True

    async def deactivate_member(self, organization_id: UUID, membership_id: UUID) -> bool:
        member = await self._session.scalar(select(OrganizationMembershipRow).where(
            OrganizationMembershipRow.id == membership_id,
            OrganizationMembershipRow.organization_id == organization_id,
        ))
        if member is None:
            return False
        if member.status == "active":
            await self._ensure_not_last_admin(organization_id, membership_id)
        member.status = "inactive"
        await self._session.flush()
        return True
