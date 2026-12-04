"""Add typed Resource processing identity and request idempotency.

Revision ID: lp032
Revises: lp031
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp032"
down_revision: str | Sequence[str] | None = "lp031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _preserve_document_health_view() -> str | None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        definition = bind.execute(
            sa.text(
                "SELECT sql FROM sqlite_master "
                "WHERE type = 'view' AND name = 'v_document_health'"
            )
        ).scalar_one_or_none()
    elif bind.dialect.name == "postgresql":
        definition = bind.execute(
            sa.text(
                "SELECT CASE WHEN to_regclass('v_document_health') IS NULL THEN NULL "
                "ELSE 'CREATE VIEW v_document_health AS ' || "
                "pg_get_viewdef(to_regclass('v_document_health'), true) END"
            )
        ).scalar_one_or_none()
    else:
        definition = None
    if definition:
        op.execute(sa.text("DROP VIEW v_document_health"))
    return definition


def _restore_document_health_view(definition: str | None) -> None:
    if definition:
        op.execute(sa.text(definition))


def upgrade() -> None:
    view_definition = _preserve_document_health_view()
    with op.batch_alter_table("lp_document_process") as batch_op:
        batch_op.add_column(sa.Column("resource_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("organization_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("resource_operation", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("idempotency_key_sha256", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("request_fingerprint_sha256", sa.String(length=64), nullable=True))
        batch_op.create_foreign_key(
            "fk_lp_document_process_resource_organization",
            "lp_learning_resource",
            ["resource_id", "organization_id"],
            ["id", "organization_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_document_process_resource_document",
            "lp_learning_resource",
            ["resource_id", "document_id"],
            ["id", "document_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_unique_constraint(
            "uq_lp_document_process_resource_idempotency",
            ["resource_id", "idempotency_key_sha256"],
        )
        batch_op.create_check_constraint(
            "ck_lp_document_process_resource_fields",
            "(resource_id IS NULL AND organization_id IS NULL AND resource_operation IS NULL "
            "AND idempotency_key_sha256 IS NULL AND request_fingerprint_sha256 IS NULL) OR "
            "(resource_id IS NOT NULL AND organization_id IS NOT NULL AND document_id IS NOT NULL "
            "AND resource_operation IS NOT NULL AND idempotency_key_sha256 IS NOT NULL "
            "AND request_fingerprint_sha256 IS NOT NULL)",
        )
        batch_op.create_check_constraint(
            "ck_lp_document_process_resource_operation",
            "resource_operation IS NULL OR resource_operation IN ('initial_process', 'reprocess')",
        )
        batch_op.create_check_constraint(
            "ck_lp_document_process_resource_key_digest",
            "idempotency_key_sha256 IS NULL OR length(idempotency_key_sha256) = 64",
        )
        batch_op.create_check_constraint(
            "ck_lp_document_process_resource_fingerprint_digest",
            "request_fingerprint_sha256 IS NULL OR length(request_fingerprint_sha256) = 64",
        )
    _restore_document_health_view(view_definition)


def downgrade() -> None:
    view_definition = _preserve_document_health_view()
    with op.batch_alter_table("lp_document_process") as batch_op:
        batch_op.drop_constraint("ck_lp_document_process_resource_fingerprint_digest", type_="check")
        batch_op.drop_constraint("ck_lp_document_process_resource_key_digest", type_="check")
        batch_op.drop_constraint("ck_lp_document_process_resource_operation", type_="check")
        batch_op.drop_constraint("ck_lp_document_process_resource_fields", type_="check")
        batch_op.drop_constraint("uq_lp_document_process_resource_idempotency", type_="unique")
        batch_op.drop_constraint("fk_lp_document_process_resource_document", type_="foreignkey")
        batch_op.drop_constraint("fk_lp_document_process_resource_organization", type_="foreignkey")
        batch_op.drop_column("request_fingerprint_sha256")
        batch_op.drop_column("idempotency_key_sha256")
        batch_op.drop_column("resource_operation")
        batch_op.drop_column("organization_id")
        batch_op.drop_column("resource_id")
    _restore_document_health_view(view_definition)
