"""Persist immutable, run-pinned semantic relationships on Book revisions.

Revision ID: lp014
Revises: lp013

Existing Book revisions receive deterministic empty-edge digests; no semantic
relationship or Concept history is inferred or backfilled.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp014"
down_revision: str | Sequence[str] | None = "lp013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EMPTY_EDGE_DIGEST = hashlib.sha256(
    json.dumps(
        {"schema_version": 1, "relationships": []},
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
        "lp_books",
        "lp_book_structure_node",
        "lp_book_content_block",
        "lp_learning_unit_identity",
        "lp_document_processing_run",
        "lp_concepts",
    }
    tables = set(inspector.get_table_names())
    missing = required - tables
    if missing:
        raise RuntimeError("lp014 preflight failed; missing tables: " + ", ".join(sorted(missing)))
    if "lp_book_semantic_relationship" in tables:
        raise RuntimeError("lp014 preflight failed; semantic relationship table already exists")

    revision_columns = {item["name"] for item in inspector.get_columns("lp_book_revision")}
    digest_columns = {
        "semantic_relationship_digest",
        "semantic_relationship_binding_digest",
        "semantic_relationship_version",
    }
    if revision_columns & digest_columns:
        raise RuntimeError("lp014 preflight failed; semantic digest columns already exist")

    expected_unique_keys = {
        "lp_book_revision": {("id", "book_id")},
        "lp_books": {("document_id", "id")},
        "lp_book_structure_node": {("book_revision_id", "id")},
        "lp_book_content_block": {("book_revision_id", "id")},
        "lp_learning_unit_identity": {("document_id", "id")},
        "lp_document_processing_run": {("document_id", "id")},
        "lp_concepts": {("id", "processing_run_id")},
    }
    for table_name, expected_keys in expected_unique_keys.items():
        unique_keys = {
            tuple(constraint.get("column_names") or [])
            for constraint in inspector.get_unique_constraints(table_name)
        }
        if not expected_keys.issubset(unique_keys):
            raise RuntimeError(
                f"lp014 preflight failed; {table_name} lacks required composite key(s): "
                f"{sorted(expected_keys - unique_keys)}"
            )


def upgrade() -> None:
    _assert_preflight()

    with op.batch_alter_table("lp_book_revision", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "semantic_relationship_digest",
                sa.String(length=64),
                nullable=False,
                server_default=sa.text(f"'{_EMPTY_EDGE_DIGEST}'"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "semantic_relationship_binding_digest",
                sa.String(length=64),
                nullable=False,
                server_default=sa.text(f"'{_EMPTY_EDGE_DIGEST}'"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "semantic_relationship_version",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )
        batch_op.create_check_constraint(
            "ck_lp_book_revision_semantic_relationship_digest_length",
            "length(semantic_relationship_digest) = 64",
        )
        batch_op.create_check_constraint(
            "ck_lp_book_revision_semantic_relationship_binding_digest_length",
            "length(semantic_relationship_binding_digest) = 64",
        )
        batch_op.create_check_constraint(
            "ck_lp_book_revision_semantic_relationship_version",
            "semantic_relationship_version IN (0, 1)",
        )

    op.create_table(
        "lp_book_semantic_relationship",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("book_id", sa.Uuid(), nullable=False),
        sa.Column("source_document_id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("edge_key", sa.String(length=64), nullable=False),
        sa.Column("relationship_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("book_target_kind", sa.String(length=16), nullable=True),
        sa.Column("book_target_key", sa.String(length=512), nullable=True),
        sa.Column("structure_node_key", sa.String(length=512), nullable=True),
        sa.Column("content_block_key", sa.String(length=512), nullable=True),
        sa.Column("learning_unit_id", sa.Uuid(), nullable=True),
        sa.Column("learning_unit_identity_id", sa.Uuid(), nullable=True),
        sa.Column("objective_text", sa.Text(), nullable=True),
        sa.Column("prerequisite_learning_unit_id", sa.Uuid(), nullable=True),
        sa.Column("prerequisite_learning_unit_identity_id", sa.Uuid(), nullable=True),
        sa.Column("dependent_learning_unit_id", sa.Uuid(), nullable=True),
        sa.Column("dependent_learning_unit_identity_id", sa.Uuid(), nullable=True),
        sa.Column("concept_semantic_id", sa.Uuid(), nullable=True),
        sa.Column("concept_storage_id", sa.Uuid(), nullable=True),
        sa.Column("concept_version_digest", sa.String(length=64), nullable=True),
        sa.Column("prerequisite_concept_semantic_id", sa.Uuid(), nullable=True),
        sa.Column("prerequisite_concept_storage_id", sa.Uuid(), nullable=True),
        sa.Column("prerequisite_concept_version_digest", sa.String(length=64), nullable=True),
        sa.Column("dependent_concept_semantic_id", sa.Uuid(), nullable=True),
        sa.Column("dependent_concept_storage_id", sa.Uuid(), nullable=True),
        sa.Column("dependent_concept_version_digest", sa.String(length=64), nullable=True),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("provenance_json", sa.JSON(), nullable=False),
        sa.Column("findings_json", sa.JSON(), nullable=False),
        sa.CheckConstraint(
            "relationship_type IN ('supports_objective','covers_concept',"
            "'learning_unit_prerequisite_of','concept_prerequisite_of')",
            name="ck_lp_book_semantic_relationship_type",
        ),
        sa.CheckConstraint(
            "status IN ('accepted','inferred','unresolved')",
            name="ck_lp_book_semantic_relationship_status",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name="ck_lp_book_semantic_relationship_confidence",
        ),
        sa.CheckConstraint(
            "length(edge_key) = 64",
            name="ck_lp_book_semantic_relationship_edge_key_length",
        ),
        sa.CheckConstraint(
            "((book_target_kind = 'structure' AND book_target_key IS NOT NULL "
            "AND content_block_key IS NULL "
            "AND (structure_node_key IS NOT NULL OR status = 'unresolved')) OR "
            "(book_target_kind = 'content' AND book_target_key IS NOT NULL "
            "AND structure_node_key IS NULL "
            "AND (content_block_key IS NOT NULL OR status = 'unresolved')) OR "
            "(book_target_kind IS NULL AND book_target_key IS NULL "
            "AND structure_node_key IS NULL AND content_block_key IS NULL))",
            name="ck_lp_book_semantic_relationship_book_target",
        ),
        sa.CheckConstraint(
            "(structure_node_key IS NULL OR structure_node_key = book_target_key) AND "
            "(content_block_key IS NULL OR content_block_key = book_target_key)",
            name="ck_lp_book_semantic_relationship_target_key_matches_fk",
        ),
        sa.CheckConstraint(
            "(concept_storage_id IS NULL OR concept_version_digest IS NOT NULL) AND "
            "(prerequisite_concept_storage_id IS NULL "
            "OR prerequisite_concept_version_digest IS NOT NULL) AND "
            "(dependent_concept_storage_id IS NULL "
            "OR dependent_concept_version_digest IS NOT NULL) AND "
            "(learning_unit_identity_id IS NULL OR learning_unit_identity_id = learning_unit_id) AND "
            "(prerequisite_learning_unit_identity_id IS NULL OR "
            "prerequisite_learning_unit_identity_id = prerequisite_learning_unit_id) AND "
            "(dependent_learning_unit_identity_id IS NULL OR "
            "dependent_learning_unit_identity_id = dependent_learning_unit_id)",
            name="ck_lp_book_semantic_relationship_endpoint_bindings",
        ),
        sa.CheckConstraint(
            "(relationship_type = 'supports_objective' AND book_target_kind IS NOT NULL "
            "AND book_target_key IS NOT NULL "
            "AND learning_unit_id IS NOT NULL AND objective_text IS NOT NULL "
            "AND prerequisite_learning_unit_id IS NULL AND dependent_learning_unit_id IS NULL "
            "AND prerequisite_learning_unit_identity_id IS NULL "
            "AND dependent_learning_unit_identity_id IS NULL "
            "AND concept_semantic_id IS NULL AND concept_storage_id IS NULL "
            "AND concept_version_digest IS NULL "
            "AND prerequisite_concept_semantic_id IS NULL "
            "AND prerequisite_concept_storage_id IS NULL "
            "AND prerequisite_concept_version_digest IS NULL "
            "AND dependent_concept_semantic_id IS NULL "
            "AND dependent_concept_storage_id IS NULL "
            "AND dependent_concept_version_digest IS NULL "
            "AND (status = 'unresolved' OR "
            "(learning_unit_identity_id IS NOT NULL AND "
            "((book_target_kind = 'structure' AND structure_node_key IS NOT NULL) OR "
            "(book_target_kind = 'content' AND content_block_key IS NOT NULL))))) OR "
            "(relationship_type = 'covers_concept' AND book_target_kind IS NOT NULL "
            "AND book_target_key IS NOT NULL "
            "AND concept_semantic_id IS NOT NULL AND learning_unit_id IS NULL "
            "AND learning_unit_identity_id IS NULL "
            "AND objective_text IS NULL AND prerequisite_learning_unit_id IS NULL "
            "AND dependent_learning_unit_id IS NULL "
            "AND prerequisite_concept_semantic_id IS NULL "
            "AND prerequisite_learning_unit_identity_id IS NULL "
            "AND dependent_learning_unit_identity_id IS NULL "
            "AND prerequisite_concept_storage_id IS NULL "
            "AND prerequisite_concept_version_digest IS NULL "
            "AND dependent_concept_semantic_id IS NULL "
            "AND dependent_concept_storage_id IS NULL "
            "AND dependent_concept_version_digest IS NULL "
            "AND (status = 'unresolved' OR (concept_storage_id IS NOT NULL AND "
            "((book_target_kind = 'structure' AND structure_node_key IS NOT NULL) OR "
            "(book_target_kind = 'content' AND content_block_key IS NOT NULL))))) OR "
            "(relationship_type = 'learning_unit_prerequisite_of' "
            "AND book_target_kind IS NULL AND learning_unit_id IS NULL "
            "AND book_target_key IS NULL AND structure_node_key IS NULL "
            "AND content_block_key IS NULL AND learning_unit_identity_id IS NULL "
            "AND objective_text IS NULL AND prerequisite_learning_unit_id IS NOT NULL "
            "AND dependent_learning_unit_id IS NOT NULL "
            "AND prerequisite_learning_unit_id != dependent_learning_unit_id "
            "AND concept_semantic_id IS NULL AND concept_storage_id IS NULL "
            "AND concept_version_digest IS NULL "
            "AND prerequisite_concept_semantic_id IS NULL "
            "AND prerequisite_concept_storage_id IS NULL "
            "AND prerequisite_concept_version_digest IS NULL "
            "AND dependent_concept_semantic_id IS NULL "
            "AND dependent_concept_storage_id IS NULL "
            "AND dependent_concept_version_digest IS NULL "
            "AND (status = 'unresolved' OR "
            "(prerequisite_learning_unit_identity_id IS NOT NULL AND "
            "dependent_learning_unit_identity_id IS NOT NULL))) OR "
            "(relationship_type = 'concept_prerequisite_of' AND book_target_kind IS NULL "
            "AND book_target_key IS NULL AND structure_node_key IS NULL "
            "AND content_block_key IS NULL AND learning_unit_identity_id IS NULL "
            "AND learning_unit_id IS NULL AND objective_text IS NULL "
            "AND prerequisite_learning_unit_id IS NULL AND dependent_learning_unit_id IS NULL "
            "AND prerequisite_learning_unit_identity_id IS NULL "
            "AND dependent_learning_unit_identity_id IS NULL "
            "AND prerequisite_concept_semantic_id IS NOT NULL "
            "AND dependent_concept_semantic_id IS NOT NULL "
            "AND prerequisite_concept_semantic_id != dependent_concept_semantic_id "
            "AND concept_semantic_id IS NULL AND concept_storage_id IS NULL "
            "AND concept_version_digest IS NULL "
            "AND (status = 'unresolved' OR "
            "(prerequisite_concept_storage_id IS NOT NULL "
            "AND dependent_concept_storage_id IS NOT NULL)))",
            name="ck_lp_book_semantic_relationship_endpoint_matrix",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "book_id"],
            ["lp_book_revision.id", "lp_book_revision.book_id"],
            name="fk_lp_book_semantic_relationship_revision_book",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id", "book_id"],
            ["lp_books.document_id", "lp_books.id"],
            name="fk_lp_book_semantic_relationship_document_book",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_book_semantic_relationship_run_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "structure_node_key"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.stable_key"],
            name="fk_lp_book_semantic_relationship_structure_revision",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "content_block_key"],
            ["lp_book_content_block.book_revision_id", "lp_book_content_block.stable_key"],
            name="fk_lp_book_semantic_relationship_content_revision",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id", "learning_unit_identity_id"],
            ["lp_learning_unit_identity.document_id", "lp_learning_unit_identity.id"],
            name="fk_lp_book_semantic_relationship_learning_unit",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id", "prerequisite_learning_unit_identity_id"],
            ["lp_learning_unit_identity.document_id", "lp_learning_unit_identity.id"],
            name="fk_lp_book_semantic_relationship_prerequisite_unit",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id", "dependent_learning_unit_identity_id"],
            ["lp_learning_unit_identity.document_id", "lp_learning_unit_identity.id"],
            name="fk_lp_book_semantic_relationship_dependent_unit",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["concept_storage_id", "processing_run_id"],
            ["lp_concepts.id", "lp_concepts.processing_run_id"],
            name="fk_lp_book_semantic_relationship_concept_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["prerequisite_concept_storage_id", "processing_run_id"],
            ["lp_concepts.id", "lp_concepts.processing_run_id"],
            name="fk_lp_book_semantic_relationship_prerequisite_concept_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["dependent_concept_storage_id", "processing_run_id"],
            ["lp_concepts.id", "lp_concepts.processing_run_id"],
            name="fk_lp_book_semantic_relationship_dependent_concept_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "book_revision_id",
            "edge_key",
            name="uq_lp_book_semantic_relationship_edge_key",
        ),
    )
    op.create_index(
        "ix_lp_book_semantic_relationship_revision",
        "lp_book_semantic_relationship",
        ["book_revision_id"],
    )
    op.create_index(
        "ix_lp_book_semantic_relationship_run",
        "lp_book_semantic_relationship",
        ["processing_run_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_lp_book_semantic_relationship_run",
        table_name="lp_book_semantic_relationship",
    )
    op.drop_index(
        "ix_lp_book_semantic_relationship_revision",
        table_name="lp_book_semantic_relationship",
    )
    op.drop_table("lp_book_semantic_relationship")
    with op.batch_alter_table("lp_book_revision", schema=None) as batch_op:
        batch_op.drop_constraint(
            "ck_lp_book_revision_semantic_relationship_version", type_="check"
        )
        batch_op.drop_constraint(
            "ck_lp_book_revision_semantic_relationship_binding_digest_length", type_="check"
        )
        batch_op.drop_constraint(
            "ck_lp_book_revision_semantic_relationship_digest_length", type_="check"
        )
        batch_op.drop_column("semantic_relationship_version")
        batch_op.drop_column("semantic_relationship_binding_digest")
        batch_op.drop_column("semantic_relationship_digest")
