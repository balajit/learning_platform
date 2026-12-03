"""Bind Book revisions and semantic edges to their exact source snapshot/run.

Revision ID: lp015
Revises: lp014

This migration gives existing revisions an explicit unbound legacy marker. It
does not infer or backfill historical ProcessingRun/snapshot identity.
New revisions and semantic edges default to exact provenance version 1.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp015"
down_revision: str | Sequence[str] | None = "lp014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EMPTY_EDGE_DIGEST_V2 = hashlib.sha256(
    json.dumps(
        {"schema_version": 2, "relationships": []},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
).hexdigest()


def _assert_preflight() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    required = {
        "lp_book_revision",
        "lp_book_semantic_relationship",
        "lp_books",
        "lp_document_processing_run",
        "lp_canonical_source_snapshot",
    }
    missing = required - set(inspector.get_table_names())
    if missing:
        raise RuntimeError("lp015 preflight failed; missing tables: " + ", ".join(sorted(missing)))

    revision_columns = {item["name"] for item in inspector.get_columns("lp_book_revision")}
    if revision_columns & {
        "source_document_id",
        "processing_run_id",
        "source_snapshot_id",
        "source_snapshot_digest",
        "source_provenance_version",
    }:
        raise RuntimeError("lp015 preflight failed; source provenance columns already exist")
    relationship_columns = {
        item["name"] for item in inspector.get_columns("lp_book_semantic_relationship")
    }
    if relationship_columns & {"revision_processing_run_id", "source_provenance_version"}:
        raise RuntimeError("lp015 preflight failed; semantic edge provenance columns already exist")

    expected_unique = {
        "lp_books": {("document_id", "id")},
        "lp_document_processing_run": {("document_id", "id")},
        "lp_canonical_source_snapshot": {("processing_run_id", "document_id", "id")},
        "lp_book_revision": {("id", "book_id")},
    }
    for table_name, required_keys in expected_unique.items():
        actual = {
            tuple(item.get("column_names") or [])
            for item in inspector.get_unique_constraints(table_name)
        }
        if not required_keys.issubset(actual):
            raise RuntimeError(
                f"lp015 preflight failed; {table_name} lacks composite key(s): "
                f"{sorted(required_keys - actual)}"
            )


def upgrade() -> None:
    _assert_preflight()

    with op.batch_alter_table("lp_book_revision", schema=None) as batch_op:
        batch_op.add_column(sa.Column("source_document_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("processing_run_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("source_snapshot_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("source_snapshot_digest", sa.String(length=64), nullable=True))
        batch_op.add_column(
            sa.Column(
                "source_provenance_version",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )
        batch_op.drop_constraint(
            "ck_lp_book_revision_semantic_relationship_version", type_="check"
        )
        batch_op.create_check_constraint(
            "ck_lp_book_revision_semantic_relationship_version",
            "semantic_relationship_version IN (0, 1, 2)",
        )
        batch_op.create_check_constraint(
            "ck_lp_book_revision_source_provenance_version",
            "source_provenance_version IN (0, 1)",
        )
        batch_op.create_check_constraint(
            "ck_lp_book_revision_source_provenance_matrix",
            "(source_provenance_version = 0 AND source_document_id IS NULL "
            "AND processing_run_id IS NULL AND source_snapshot_id IS NULL "
            "AND source_snapshot_digest IS NULL) OR "
            "(source_provenance_version = 1 AND source_document_id IS NOT NULL "
            "AND processing_run_id IS NOT NULL AND source_snapshot_id IS NOT NULL "
            "AND length(source_snapshot_digest) = 64)",
        )
        batch_op.create_unique_constraint(
            "uq_lp_book_revision_source_run_identity",
            ["id", "book_id", "source_document_id", "processing_run_id"],
        )
        batch_op.create_foreign_key(
            "fk_lp_book_revision_source_document_book",
            "lp_books",
            ["source_document_id", "book_id"],
            ["document_id", "id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_book_revision_source_run_document",
            "lp_document_processing_run",
            ["source_document_id", "processing_run_id"],
            ["document_id", "id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_book_revision_source_snapshot_run_document",
            "lp_canonical_source_snapshot",
            ["processing_run_id", "source_document_id", "source_snapshot_id"],
            ["processing_run_id", "document_id", "id"],
            ondelete="RESTRICT",
        )

    # Existing rows are deliberately version 0 with all provenance fields NULL.
    # The migration changes only the default for subsequent revision inserts.
    op.execute(
        sa.text("UPDATE lp_book_revision SET source_provenance_version = 0")
    )
    with op.batch_alter_table("lp_book_revision", schema=None) as batch_op:
        batch_op.alter_column(
            "source_provenance_version",
            existing_type=sa.Integer(),
            server_default=sa.text("1"),
        )
        batch_op.alter_column(
            "semantic_relationship_version",
            existing_type=sa.Integer(),
            server_default=sa.text("2"),
        )
        batch_op.alter_column(
            "semantic_relationship_digest",
            existing_type=sa.String(length=64),
            server_default=sa.text(f"'{_EMPTY_EDGE_DIGEST_V2}'"),
        )
    op.create_index(
        "ix_lp_book_revision_processing_run_id", "lp_book_revision", ["processing_run_id"]
    )
    op.create_index(
        "ix_lp_book_revision_source_snapshot_id", "lp_book_revision", ["source_snapshot_id"]
    )

    with op.batch_alter_table("lp_book_semantic_relationship", schema=None) as batch_op:
        batch_op.add_column(sa.Column("revision_processing_run_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "source_provenance_version",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )
        batch_op.create_check_constraint(
            "ck_lp_book_semantic_relationship_source_provenance_version",
            "source_provenance_version IN (0, 1)",
        )
        batch_op.create_check_constraint(
            "ck_lp_book_semantic_relationship_revision_run_match",
            "(source_provenance_version = 0 AND revision_processing_run_id IS NULL) OR "
            "(source_provenance_version = 1 AND revision_processing_run_id IS NOT NULL "
            "AND revision_processing_run_id = processing_run_id)",
        )
        batch_op.create_foreign_key(
            "fk_lp_book_semantic_relationship_revision_source_run",
            "lp_book_revision",
            ["book_revision_id", "book_id", "source_document_id", "revision_processing_run_id"],
            ["id", "book_id", "source_document_id", "processing_run_id"],
            ondelete="RESTRICT",
        )

    # Existing LP014 edges remain explicitly legacy/unbound at the revision level;
    # no source-run identity is guessed or backfilled.
    op.execute(
        sa.text(
            "UPDATE lp_book_semantic_relationship "
            "SET source_provenance_version = 0, revision_processing_run_id = NULL"
        )
    )
    with op.batch_alter_table("lp_book_semantic_relationship", schema=None) as batch_op:
        batch_op.alter_column(
            "source_provenance_version",
            existing_type=sa.Integer(),
            server_default=sa.text("1"),
        )
    op.create_index(
        "ix_lp_book_semantic_relationship_revision_processing_run_id",
        "lp_book_semantic_relationship",
        ["revision_processing_run_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_lp_book_semantic_relationship_revision_processing_run_id",
        table_name="lp_book_semantic_relationship",
    )
    with op.batch_alter_table("lp_book_semantic_relationship", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_lp_book_semantic_relationship_revision_source_run", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "ck_lp_book_semantic_relationship_revision_run_match", type_="check"
        )
        batch_op.drop_constraint(
            "ck_lp_book_semantic_relationship_source_provenance_version", type_="check"
        )
        batch_op.drop_column("source_provenance_version")
        batch_op.drop_column("revision_processing_run_id")

    op.drop_index("ix_lp_book_revision_source_snapshot_id", table_name="lp_book_revision")
    op.drop_index("ix_lp_book_revision_processing_run_id", table_name="lp_book_revision")
    with op.batch_alter_table("lp_book_revision", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_lp_book_revision_source_snapshot_run_document", type_="foreignkey"
        )
        batch_op.drop_constraint("fk_lp_book_revision_source_run_document", type_="foreignkey")
        batch_op.drop_constraint("fk_lp_book_revision_source_document_book", type_="foreignkey")
        batch_op.drop_constraint("uq_lp_book_revision_source_run_identity", type_="unique")
        batch_op.drop_constraint("ck_lp_book_revision_source_provenance_matrix", type_="check")
        batch_op.drop_constraint(
            "ck_lp_book_revision_source_provenance_version", type_="check"
        )
        batch_op.drop_constraint(
            "ck_lp_book_revision_semantic_relationship_version", type_="check"
        )
        batch_op.create_check_constraint(
            "ck_lp_book_revision_semantic_relationship_version",
            "semantic_relationship_version IN (0, 1)",
        )
        batch_op.alter_column(
            "semantic_relationship_version",
            existing_type=sa.Integer(),
            server_default=sa.text("0"),
        )
        batch_op.alter_column(
            "semantic_relationship_digest",
            existing_type=sa.String(length=64),
            server_default=sa.text("'" + _EMPTY_EDGE_DIGEST_V2 + "'"),
        )
        batch_op.drop_column("source_provenance_version")
        batch_op.drop_column("source_snapshot_digest")
        batch_op.drop_column("source_snapshot_id")
        batch_op.drop_column("processing_run_id")
        batch_op.drop_column("source_document_id")
