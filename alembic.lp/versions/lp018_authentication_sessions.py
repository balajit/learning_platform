"""Add LP-owned OIDC login state and revocable application sessions.

Revision ID: lp018
Revises: lp017

Additive only. No existing user or document ownership is migrated.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp018"
down_revision: str | Sequence[str] | None = "lp017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_auth_session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("csrf_token_hash", sa.String(length=64), nullable=False),
        sa.Column("issuer", sa.String(length=512), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("display_name", sa.String(length=512), nullable=True),
        sa.Column("roles", sa.JSON(), nullable=False),
        sa.Column("permissions", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_lp_auth_session_token_hash", "lp_auth_session", ["token_hash"], unique=True)
    op.create_index("ix_lp_auth_session_expires_at", "lp_auth_session", ["expires_at"])
    op.create_index("ix_lp_auth_session_identity", "lp_auth_session", ["issuer", "subject"])

    op.create_table(
        "lp_oidc_login_state",
        sa.Column("state_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("state_hash"),
    )
    op.create_index("ix_lp_oidc_login_state_expires_at", "lp_oidc_login_state", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_lp_oidc_login_state_expires_at", table_name="lp_oidc_login_state")
    op.drop_table("lp_oidc_login_state")
    op.drop_index("ix_lp_auth_session_identity", table_name="lp_auth_session")
    op.drop_index("ix_lp_auth_session_expires_at", table_name="lp_auth_session")
    op.drop_index("uq_lp_auth_session_token_hash", table_name="lp_auth_session")
    op.drop_table("lp_auth_session")
