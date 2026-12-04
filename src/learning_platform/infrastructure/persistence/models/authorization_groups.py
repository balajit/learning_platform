"""Organization-scoped groups and role assignments."""
from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import (
    CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index,
    String, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column
from learning_platform.infrastructure.persistence.models.base import Base

class GroupRow(Base):
    __tablename__ = "lp_group"
    __table_args__ = (
        UniqueConstraint("organization_id", "key", name="uq_lp_group_org_key"),
        UniqueConstraint("id", "organization_id", name="uq_lp_group_id_org"),
        CheckConstraint("status IN ('active','suspended','disabled')", name="ck_lp_group_status"),
        CheckConstraint("length(trim(key)) > 0", name="ck_lp_group_key_nonempty"),
        CheckConstraint("length(trim(name)) > 0", name="ck_lp_group_name_nonempty"),
        Index("ix_lp_group_org_status", "organization_id", "status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lp_organization.id", ondelete="CASCADE"), nullable=False)
    key: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    is_system: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True)
    updated_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class GroupMembershipRow(Base):
    __tablename__ = "lp_group_membership"
    __table_args__ = (
        ForeignKeyConstraint(["group_id", "organization_id"], ["lp_group.id", "lp_group.organization_id"], name="fk_lp_group_membership_group_org", ondelete="CASCADE"),
        ForeignKeyConstraint(["membership_id", "organization_id"], ["lp_organization_membership.id", "lp_organization_membership.organization_id"], name="fk_lp_group_membership_member_org", ondelete="CASCADE"),
        ForeignKeyConstraint(["created_by_principal_id"], ["lp_principal.id"], name="fk_lp_group_membership_created_by", ondelete="SET NULL"),
        UniqueConstraint("group_id", "membership_id", name="uq_lp_group_membership"),
        Index("ix_lp_group_membership_membership", "membership_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    group_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    membership_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class GroupRoleAssignmentRow(Base):
    __tablename__ = "lp_group_role_assignment"
    __table_args__ = (
        ForeignKeyConstraint(["group_id", "organization_id"], ["lp_group.id", "lp_group.organization_id"], name="fk_lp_group_role_group_org", ondelete="CASCADE"),
        ForeignKeyConstraint(["role_key"], ["lp_role.key"], name="fk_lp_group_role_role", ondelete="RESTRICT"),
        ForeignKeyConstraint(["created_by_principal_id"], ["lp_principal.id"], name="fk_lp_group_role_created_by", ondelete="SET NULL"),
        UniqueConstraint("group_id", "role_key", name="uq_lp_group_role_assignment"),
        Index("ix_lp_group_role_org", "organization_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    group_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    role_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MemberRoleAssignmentRow(Base):
    __tablename__ = "lp_member_role_assignment"
    __table_args__ = (
        ForeignKeyConstraint(["membership_id", "organization_id"], ["lp_organization_membership.id", "lp_organization_membership.organization_id"], name="fk_lp_member_role_membership_org", ondelete="CASCADE"),
        ForeignKeyConstraint(["role_key"], ["lp_role.key"], name="fk_lp_member_role_role", ondelete="RESTRICT"),
        ForeignKeyConstraint(["created_by_principal_id"], ["lp_principal.id"], name="fk_lp_member_role_created_by", ondelete="SET NULL"),
        UniqueConstraint("membership_id", "role_key", name="uq_lp_member_role_assignment"),
        Index("ix_lp_member_role_org", "organization_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    membership_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    role_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
