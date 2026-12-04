"""Canonical LP principals and issuer-scoped external identity mappings."""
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
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class PrincipalRow(Base):
    """Canonical LP person/principal, independent of external identity providers."""

    __tablename__ = "lp_principal"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'suspended', 'disabled')",
            name="ck_lp_principal_status",
        ),
        Index("ix_lp_principal_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="active", server_default=text("'active'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ExternalIdentityRow(Base):
    """A trusted external issuer/subject pair mapped to exactly one LP principal."""

    __tablename__ = "lp_external_identity"
    __table_args__ = (
        UniqueConstraint("issuer", "subject", name="uq_lp_external_identity_issuer_subject"),
        CheckConstraint("length(trim(issuer)) > 0", name="ck_lp_external_identity_issuer_nonempty"),
        CheckConstraint("length(trim(subject)) > 0", name="ck_lp_external_identity_subject_nonempty"),
        Index("ix_lp_external_identity_principal", "principal_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    principal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="CASCADE"), nullable=False
    )
    issuer: Mapped[str] = mapped_column(String(512), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
