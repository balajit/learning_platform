"""Canonical principal, organization, group, role, and permission persistence."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint, func
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class PrincipalRow(Base):
    __tablename__ = "lp_principal"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ExternalIdentityRow(Base):
    __tablename__ = "lp_external_identity"
    __table_args__ = (
        UniqueConstraint("issuer", "subject", name="uq_lp_external_identity_issuer_subject"),
        Index("ix_lp_external_identity_principal", "principal_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    principal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_principal.id", ondelete="CASCADE"), nullable=False)
    issuer: Mapped[str] = mapped_column(String(512), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OrganizationRow(Base):
    __tablename__ = "lp_organization"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_lp_organization_slug"),
        UniqueConstraint("id", "slug", name="uq_lp_organization_id_slug"),
        CheckConstraint("status IN ('active','inactive')", name="ck_lp_organization_status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OrganizationMembershipRow(Base):
    __tablename__ = "lp_organization_membership"
    __table_args__ = (
        UniqueConstraint("organization_id", "principal_id", name="uq_lp_org_membership_org_principal"),
        UniqueConstraint("id", "organization_id", name="uq_lp_org_membership_id_org"),
        Index("ix_lp_org_membership_principal_status", "principal_id", "status"),
        CheckConstraint("status IN ('active','inactive')", name="ck_lp_org_membership_status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_organization.id", ondelete="CASCADE"), nullable=False)
    principal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_principal.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OrganizationGroupRow(Base):
    __tablename__ = "lp_organization_group"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_lp_org_group_org_slug"),
        UniqueConstraint("id", "organization_id", name="uq_lp_org_group_id_org"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_organization.id", ondelete="CASCADE"), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_system: Mapped[bool] = mapped_column(default=False, server_default="false", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OrganizationGroupMembershipRow(Base):
    __tablename__ = "lp_organization_group_membership"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "organization_id"],
            ["lp_organization_group.id", "lp_organization_group.organization_id"],
            name="fk_lp_org_group_membership_group_org", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["lp_organization_membership.id", "lp_organization_membership.organization_id"],
            name="fk_lp_org_group_membership_member_org", ondelete="CASCADE",
        ),
        Index("ix_lp_org_group_membership_member", "membership_id"),
    )
    group_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    membership_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AuthorizationRoleRow(Base):
    __tablename__ = "lp_authorization_role"
    __table_args__ = (UniqueConstraint("key", name="uq_lp_authorization_role_key"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_system: Mapped[bool] = mapped_column(default=True, server_default="true", nullable=False)


class AuthorizationPermissionRow(Base):
    __tablename__ = "lp_authorization_permission"
    __table_args__ = (UniqueConstraint("key", name="uq_lp_authorization_permission_key"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class RolePermissionRow(Base):
    __tablename__ = "lp_role_permission"
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_authorization_role.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_authorization_permission.id", ondelete="CASCADE"), primary_key=True)


class GroupRoleAssignmentRow(Base):
    __tablename__ = "lp_group_role_assignment"
    __table_args__ = (Index("ix_lp_group_role_assignment_role", "role_id"),)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_organization_group.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_authorization_role.id", ondelete="RESTRICT"), primary_key=True)


class MemberRoleAssignmentRow(Base):
    __tablename__ = "lp_member_role_assignment"
    __table_args__ = (Index("ix_lp_member_role_assignment_role", "role_id"),)
    membership_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_organization_membership.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_authorization_role.id", ondelete="RESTRICT"), primary_key=True)
