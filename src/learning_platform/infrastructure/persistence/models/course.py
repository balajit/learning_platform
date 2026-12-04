"""ORM model for LP-owned organization-scoped Courses."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class CourseRow(Base):
    """LP Course; organization scope is authoritative, owner_id is legacy only."""

    __tablename__ = "lp_courses"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_lp_courses_id_organization"),
        Index("ix_lp_courses_organization", "organization_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=False, default="")
    number_of_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False, default="beginner")
    subject: Mapped[str | None] = mapped_column(String(128), nullable=True)
    level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMING_SOON")
    owner_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_organization.id", ondelete="RESTRICT"), nullable=True
    )
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )
