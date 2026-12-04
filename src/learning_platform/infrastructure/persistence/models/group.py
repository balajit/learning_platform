"""Organization-scoped groups and group membership mappings."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class GroupRow(Base):
    """A named organization-local group; system_key marks platform defaults."""

    __tablename__ = "lp_group"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_lp_group_org_slug"),
        UniqueConstraint("id", "organization_id", name="uq_lp_group_id_org"),
        UniqueConstraint("organization_id", "system_key", name="uq_lp_group_org_system_key"),
        ForeignKeyConstraint(
            ["organization_id"], ["lp_organization.id"],
            name="fk_lp_group_organization", ondelete="CASCADE",
        ),
        CheckConstraint(
            "system_key IS NULL OR system_key IN ('admins', 'instructors')",
            name="ck_lp_group_system_key",
        ),
        Index("ix_lp_group_org", "organization_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    slug: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    system_key: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class GroupMembershipRow(Base):
    """Membership of an active organization member in an organization-local group."""

    __tablename__ = "lp_group_membership"
    __table_args__ = (
        UniqueConstraint(
            "group_id", "membership_id",
            name="uq_lp_group_membership_group_member",
        ),
        CheckConstraint(
            "status IN ('active', 'removed')",
            name="ck_lp_group_membership_status",
        ),
        ForeignKeyConstraint(
            ["group_id", "organization_id"],
            ["lp_group.id", "lp_group.organization_id"],
            name="fk_lp_group_membership_group_org", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["lp_organization_membership.id", "lp_organization_membership.organization_id"],
            name="fk_lp_group_membership_member_org", ondelete="CASCADE",
        ),
        Index("ix_lp_group_membership_org_member", "organization_id", "membership_id"),
        Index("ix_lp_group_membership_group_status", "group_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    group_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    membership_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class GroupRoleAssignmentRow(Base):
    """An LP-defined role granted to all active members of one group."""

    __tablename__ = "lp_group_role_assignment"
    __table_args__ = (
        UniqueConstraint(
            "group_id", "role_key",
            name="uq_lp_group_role_assignment_group_role",
        ),
        CheckConstraint("status IN ('active', 'revoked')", name="ck_lp_group_role_assignment_status"),
        ForeignKeyConstraint(
            ["group_id", "organization_id"],
            ["lp_group.id", "lp_group.organization_id"],
            name="fk_lp_group_role_assignment_group_org", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["role_key"], ["lp_role.key"],
            name="fk_lp_group_role_assignment_role", ondelete="RESTRICT",
        ),
        Index("ix_lp_group_role_assignment_org_role", "organization_id", "role_key"),
        Index("ix_lp_group_role_assignment_org_status", "organization_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    group_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    role_key: Mapped[str] = mapped_column(String(128), nullable=False)
    assigned_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    revoked_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MemberRoleAssignmentRow(Base):
    """A direct LP-defined role granted to one organization membership."""

    __tablename__ = "lp_member_role_assignment"
    __table_args__ = (
        UniqueConstraint(
            "membership_id", "role_key",
            name="uq_lp_member_role_assignment_member_role",
        ),
        CheckConstraint("status IN ('active', 'revoked')", name="ck_lp_member_role_assignment_status"),
        ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["lp_organization_membership.id", "lp_organization_membership.organization_id"],
            name="fk_lp_member_role_assignment_member_org", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["role_key"], ["lp_role.key"],
            name="fk_lp_member_role_assignment_role", ondelete="RESTRICT",
        ),
        Index("ix_lp_member_role_assignment_org_role", "organization_id", "role_key"),
        Index("ix_lp_member_role_assignment_org_status", "organization_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    membership_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    role_key: Mapped[str] = mapped_column(String(128), nullable=False)
    assigned_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    revoked_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
