"""Create canonical LP principals and external identity mappings.

Revision ID: lp019
Revises: lp018

Additive only. No external identities or legacy owners are inferred/backfilled.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp019"
down_revision: str | Sequence[str] | None = "lp018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_principal",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'disabled')",
            name="ck_lp_principal_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lp_principal_status", "lp_principal", ["status"])

    op.create_table(
        "lp_external_identity",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("principal_id", sa.Uuid(), nullable=False),
        sa.Column("issuer", sa.String(length=512), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "length(trim(issuer)) > 0",
            name="ck_lp_external_identity_issuer_nonempty",
        ),
        sa.CheckConstraint(
            "length(trim(subject)) > 0",
            name="ck_lp_external_identity_subject_nonempty",
        ),
        sa.ForeignKeyConstraint(
            ["principal_id"], ["lp_principal.id"],
            name="fk_lp_external_identity_principal", ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "issuer", "subject", name="uq_lp_external_identity_issuer_subject"
        ),
    )
    op.create_index(
        "ix_lp_external_identity_principal",
        "lp_external_identity",
        ["principal_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_lp_external_identity_principal", table_name="lp_external_identity")
    op.drop_table("lp_external_identity")
    op.drop_index("ix_lp_principal_status", table_name="lp_principal")
    op.drop_table("lp_principal")
