"""Persistence mappings for LP organizations and memberships."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class OrganizationRow(Base):
    """Canonical organization and ownership boundary within LP."""

    __tablename__ = "lp_organization"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_lp_organization_slug"),
        CheckConstraint(
            "status IN ('active', 'suspended', 'disabled')",
            name="ck_lp_organization_status",
        ),
        Index("ix_lp_organization_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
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


class OrganizationMembershipRow(Base):
    """A principal's organization-scoped membership and lifecycle state."""

    __tablename__ = "lp_organization_membership"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "principal_id",
            name="uq_lp_organization_membership_org_principal",
        ),
        UniqueConstraint(
            "id", "organization_id",
            name="uq_lp_organization_membership_id_org",
        ),
        CheckConstraint(
            "status IN ('active', 'suspended', 'removed')",
            name="ck_lp_organization_membership_status",
        ),
        Index(
            "ix_lp_organization_membership_principal_status",
            "principal_id", "status",
        ),
        Index(
            "ix_lp_organization_membership_org_status",
            "organization_id", "status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_organization.id", ondelete="CASCADE"), nullable=False
    )
    principal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="RESTRICT"), nullable=False
    )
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
