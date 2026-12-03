"""Fence agent-job leases and enforce one active job per BookRevision.

Revision ID: lp016
Revises: lp015

This migration fails closed when legacy processing rows lack lease ownership or
when multiple active jobs already exist for one revision.
It does not rewrite, cancel, or merge existing jobs.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp016"
down_revision: str | Sequence[str] | None = "lp015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _assert_preflight() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "lp_agent_process" not in inspector.get_table_names():
        raise RuntimeError("lp016 preflight failed; missing table lp_agent_process")

    existing_columns = {item["name"] for item in inspector.get_columns("lp_agent_process")}
    new_columns = {"lease_owner_id", "lease_token", "lease_expires_at"}
    present_columns = existing_columns & new_columns
    if present_columns:
        raise RuntimeError(
            "lp016 preflight failed; lease columns already exist: "
            + ", ".join(sorted(present_columns))
        )

    processing_rows = (
        bind.execute(
            sa.text(
                "SELECT id FROM lp_agent_process WHERE status = 'processing' ORDER BY id LIMIT 20"
            )
        )
        .scalars()
        .all()
    )
    if processing_rows:
        raise RuntimeError(
            "lp016 preflight failed; legacy processing rows require explicit disposition "
            "before lease migration: " + ", ".join(str(row_id) for row_id in processing_rows)
        )

    duplicate_active_rows = bind.execute(
        sa.text(
            "SELECT book_revision_id, COUNT(*) AS active_count "
            "FROM lp_agent_process "
            "WHERE status IN ('pending', 'processing') "
            "GROUP BY book_revision_id HAVING COUNT(*) > 1 "
            "ORDER BY book_revision_id LIMIT 20"
        )
    ).all()
    if duplicate_active_rows:
        details = ", ".join(
            f"{revision_id} ({active_count})"
            for revision_id, active_count in duplicate_active_rows
        )
        raise RuntimeError(
            "lp016 preflight failed; duplicate active agent jobs exist per revision: " + details
        )


def upgrade() -> None:
    _assert_preflight()

    with op.batch_alter_table("lp_agent_process", schema=None) as batch_op:
        batch_op.add_column(sa.Column("lease_owner_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("lease_token", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("lease_expires_at", sa.DateTime(), nullable=True))
        batch_op.create_check_constraint(
            "ck_lp_agent_process_lease_state",
            "(status = 'processing' AND lease_owner_id IS NOT NULL "
            "AND lease_token IS NOT NULL AND lease_expires_at IS NOT NULL) OR "
            "(status <> 'processing' AND lease_owner_id IS NULL "
            "AND lease_token IS NULL AND lease_expires_at IS NULL)",
        )

    op.create_index(
        "uq_lp_agent_process_active_revision",
        "lp_agent_process",
        ["book_revision_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'processing')"),
        sqlite_where=sa.text("status IN ('pending', 'processing')"),
    )
    op.create_index(
        "ix_lp_agent_process_processing_lease_expiry",
        "lp_agent_process",
        ["lease_expires_at"],
        postgresql_where=sa.text("status = 'processing'"),
        sqlite_where=sa.text("status = 'processing'"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_lp_agent_process_processing_lease_expiry", table_name="lp_agent_process"
    )
    op.drop_index("uq_lp_agent_process_active_revision", table_name="lp_agent_process")
    with op.batch_alter_table("lp_agent_process", schema=None) as batch_op:
        batch_op.drop_constraint("ck_lp_agent_process_lease_state", type_="check")
        batch_op.drop_column("lease_expires_at")
        batch_op.drop_column("lease_token")
        batch_op.drop_column("lease_owner_id")
