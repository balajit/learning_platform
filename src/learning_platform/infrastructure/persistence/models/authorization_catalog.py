"""LP-owned immutable role and permission catalog mappings."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class PermissionRow(Base):
    """A platform-defined permission key; organizations cannot create keys."""

    __tablename__ = "lp_permission"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RoleRow(Base):
    """A platform-defined role; role definitions are global and immutable."""

    __tablename__ = "lp_role"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RolePermissionRow(Base):
    """Permission granted by an LP-defined role."""

    __tablename__ = "lp_role_permission"

    role_key: Mapped[str] = mapped_column(
        String(128), ForeignKey("lp_role.key", ondelete="CASCADE"), primary_key=True
    )
    permission_key: Mapped[str] = mapped_column(
        String(128), ForeignKey("lp_permission.key", ondelete="RESTRICT"), primary_key=True
    )
