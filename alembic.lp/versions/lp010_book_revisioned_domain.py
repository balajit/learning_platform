"""Add revisioned canonical Book persistence.

Revision ID: lp010
Revises: lp009

Intentionally non-reversible, as required by design §13.3. No legacy Book or
agent job/progress/output rows are migrated. Before any DDL, the migration
proves all retired/transition tables are empty; downgrade fails closed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp010"
down_revision: str | Sequence[str] | None = "lp009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EMPTY_TABLE_PREFLIGHT = (
    "lp_book_chapter",
    "lp_book_lesson",
    "lp_book_page",
    "lp_book_item",
    "lp_book_studyplan_integrity",
    "lp_agent_process",
    "lp_agent_lesson_progress",
    "lp_agent_lesson_completions",
    "lp_keywords",
    "lp_summaries",
    "lp_quiz_questions",
    "lp_practice_questions",
    "lp_agent_flashcards",
)

_AGENT_OUTPUT_TABLES = (
    "lp_keywords",
    "lp_summaries",
    "lp_quiz_questions",
    "lp_practice_questions",
    "lp_agent_flashcards",
)


def _assert_transition_tables_empty() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    nonempty: list[str] = []
    missing: list[str] = []

    for table_name in _EMPTY_TABLE_PREFLIGHT:
        if not inspector.has_table(table_name):
            missing.append(table_name)
            continue
        table = sa.Table(table_name, sa.MetaData(), autoload_with=bind)
        row_count = bind.execute(sa.select(sa.func.count()).select_from(table)).scalar_one()
        if row_count:
            nonempty.append(f"{table_name}={row_count}")

    if missing or nonempty:
        details = []
        if missing:
            details.append(
                "preflight could not prove these tables empty (missing): " + ", ".join(missing)
            )
        if nonempty:
            details.append("nonempty transition tables (table=count): " + ", ".join(nonempty))
        raise RuntimeError(
            "lp010 Book migration stopped before schema changes; "
            + "; ".join(details)
            + ". Old generated outputs/jobs must be explicitly reset or reprocessed before retrying; "
            "lp010 never migrates them."
        )


def _create_revision_tables() -> None:
    op.create_table(
        "lp_book_revision",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_id", sa.Uuid(), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("revision_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("source_digest", sa.String(length=64), nullable=False),
        sa.Column("source_archive_id", sa.String(length=512), nullable=False),
        sa.Column("domain_schema_version", sa.String(length=128), nullable=False),
        sa.Column("structural_analyzer_version", sa.String(length=128), nullable=False),
        sa.Column("assembler_version", sa.String(length=128), nullable=False),
        sa.Column("mapping_version", sa.String(length=128), nullable=False),
        sa.Column("normalization_version", sa.String(length=128), nullable=False),
        sa.Column("content_transformation_version", sa.String(length=128), nullable=False),
        sa.Column("configuration_digest", sa.String(length=64), nullable=False),
        sa.Column("eligible_learning_unit_ids", sa.JSON(), nullable=False),
        sa.Column("learning_unit_mapping_digest", sa.String(length=64), nullable=False),
        sa.Column("canonical_source_node_ids", sa.JSON(), nullable=False),
        sa.Column("validation_report_id", sa.Uuid(), nullable=False),
        sa.Column("validation_report", sa.JSON(), nullable=False),
        sa.Column(
            "assembly_status", sa.String(length=16), nullable=False, server_default="pending"
        ),
        sa.Column(
            "structural_status",
            sa.String(length=16),
            nullable=False,
            server_default="not_validated",
        ),
        sa.Column(
            "source_fidelity_status",
            sa.String(length=16),
            nullable=False,
            server_default="not_evaluated",
        ),
        sa.Column(
            "learning_readiness",
            sa.String(length=16),
            nullable=False,
            server_default="not_evaluated",
        ),
        sa.Column(
            "publication_status", sa.String(length=16), nullable=False, server_default="draft"
        ),
        sa.Column("readiness_diagnostics_json", sa.JSON(), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["book_id"], ["lp_books.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("book_id", "revision_number", name="uq_lp_book_revision_number"),
        sa.UniqueConstraint(
            "book_id", "revision_fingerprint", name="uq_lp_book_revision_fingerprint"
        ),
        sa.UniqueConstraint("id", "book_id", name="uq_lp_book_revision_id_book"),
    )
    op.create_index("ix_lp_book_revision_book_id", "lp_book_revision", ["book_id"])
    op.create_index(
        "uq_lp_book_revision_current_per_book",
        "lp_book_revision",
        ["book_id"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE"),
        sqlite_where=sa.text("is_current = 1"),
    )

    op.create_table(
        "lp_book_structure_node",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("stable_key", sa.String(length=512), nullable=False),
        sa.Column("node_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("source_node_ids", sa.JSON(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["book_revision_id"], ["lp_book_revision.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "parent_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_structure_node_parent_revision",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "book_revision_id", "id", name="uq_lp_book_structure_node_revision_id"
        ),
        sa.UniqueConstraint(
            "book_revision_id", "stable_key", name="uq_lp_book_structure_node_stable_key"
        ),
    )
    op.create_index(
        "ix_lp_book_structure_node_book_revision_id",
        "lp_book_structure_node",
        ["book_revision_id"],
    )
    op.create_index("ix_lp_book_structure_node_parent_id", "lp_book_structure_node", ["parent_id"])
    op.create_index(
        "uq_lp_book_structure_node_root_per_revision",
        "lp_book_structure_node",
        ["book_revision_id"],
        unique=True,
        postgresql_where=sa.text("parent_id IS NULL"),
        sqlite_where=sa.text("parent_id IS NULL"),
    )

    op.create_table(
        "lp_book_content_block",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("stable_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["book_revision_id"], ["lp_book_revision.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("book_revision_id", "id", name="uq_lp_book_content_block_revision_id"),
        sa.UniqueConstraint(
            "book_revision_id", "stable_key", name="uq_lp_book_content_block_stable_key"
        ),
    )
    op.create_index(
        "ix_lp_book_content_block_book_revision_id", "lp_book_content_block", ["book_revision_id"]
    )

    op.create_table(
        "lp_book_content_reference",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("structure_node_id", sa.Uuid(), nullable=False),
        sa.Column("content_block_id", sa.Uuid(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("shared_content_evidence", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "structure_node_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_content_reference_node_revision",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "content_block_id"],
            ["lp_book_content_block.book_revision_id", "lp_book_content_block.id"],
            name="fk_lp_book_content_reference_block_revision",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "book_revision_id",
            "structure_node_id",
            "order",
            name="uq_lp_book_content_reference_order",
        ),
    )
    op.create_index(
        "ix_lp_book_content_reference_book_revision_id",
        "lp_book_content_reference",
        ["book_revision_id"],
    )
    op.create_index(
        "ix_lp_book_content_reference_structure_node_id",
        "lp_book_content_reference",
        ["structure_node_id"],
    )
    op.create_index(
        "ix_lp_book_content_reference_content_block_id",
        "lp_book_content_reference",
        ["content_block_id"],
    )

    op.create_table(
        "lp_book_content_source_lineage",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("content_block_id", sa.Uuid(), nullable=False),
        sa.Column("source_node_id", sa.Uuid(), nullable=False),
        sa.Column("source_order", sa.Integer(), nullable=False),
        sa.Column("source_location_json", sa.JSON(), nullable=True),
        sa.Column("transformation_lineage_json", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "content_block_id"],
            ["lp_book_content_block.book_revision_id", "lp_book_content_block.id"],
            name="fk_lp_book_content_lineage_block_revision",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "book_revision_id",
            "content_block_id",
            "source_node_id",
            name="uq_lp_book_content_lineage_source",
        ),
        sa.UniqueConstraint(
            "book_revision_id",
            "content_block_id",
            "source_order",
            name="uq_lp_book_content_lineage_order",
        ),
    )
    op.create_index(
        "ix_lp_book_content_source_lineage_book_revision_id",
        "lp_book_content_source_lineage",
        ["book_revision_id"],
    )
    op.create_index(
        "ix_lp_book_content_source_lineage_content_block_id",
        "lp_book_content_source_lineage",
        ["content_block_id"],
    )
    op.create_index(
        "ix_lp_book_content_source_lineage_source_node_id",
        "lp_book_content_source_lineage",
        ["source_node_id"],
    )

    op.create_table(
        "lp_book_structural_candidate",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_key", sa.String(length=512), nullable=False),
        sa.Column("proposed_type", sa.String(length=32), nullable=False),
        sa.Column("source_node_ids", sa.JSON(), nullable=False),
        sa.Column("heading_text", sa.Text(), nullable=False),
        sa.Column("numbering_evidence_json", sa.JSON(), nullable=False),
        sa.Column("toc_evidence_json", sa.JSON(), nullable=False),
        sa.Column("layout_evidence_json", sa.JSON(), nullable=False),
        sa.Column("neighboring_hierarchy_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("conflicts_json", sa.JSON(), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("findings_json", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["book_revision_id"], ["lp_book_revision.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("book_revision_id", "candidate_key", name="uq_lp_book_candidate_key"),
    )
    op.create_index(
        "ix_lp_book_structural_candidate_book_revision_id",
        "lp_book_structural_candidate",
        ["book_revision_id"],
    )

    op.create_table(
        "lp_book_source_disposition",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("source_node_id", sa.Uuid(), nullable=False),
        sa.Column("disposition", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("alias_target_source_node_id", sa.Uuid(), nullable=True),
        sa.Column("shared_content_evidence", sa.Text(), nullable=True),
        sa.Column("findings_json", sa.JSON(), nullable=False),
        sa.CheckConstraint(
            "disposition != 'intentionally_excluded' OR "
            "(reason IS NOT NULL AND length(trim(reason)) > 0)",
            name="ck_lp_book_source_disposition_exclusion_reason",
        ),
        sa.CheckConstraint(
            "disposition != 'duplicate_or_alias' OR "
            "(alias_target_source_node_id IS NOT NULL AND "
            "alias_target_source_node_id != source_node_id)",
            name="ck_lp_book_source_disposition_alias_target",
        ),
        sa.ForeignKeyConstraint(["book_revision_id"], ["lp_book_revision.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "book_revision_id", "source_node_id", name="uq_lp_book_source_disposition_node"
        ),
        sa.UniqueConstraint(
            "book_revision_id", "id", name="uq_lp_book_source_disposition_revision_id"
        ),
    )
    op.create_index(
        "ix_lp_book_source_disposition_book_revision_id",
        "lp_book_source_disposition",
        ["book_revision_id"],
    )
    op.create_index(
        "ix_lp_book_source_disposition_source_node_id",
        "lp_book_source_disposition",
        ["source_node_id"],
    )

    op.create_table(
        "lp_book_source_disposition_owner",
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("source_disposition_id", sa.Uuid(), nullable=False),
        sa.Column("structure_node_id", sa.Uuid(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "source_disposition_id"],
            ["lp_book_source_disposition.book_revision_id", "lp_book_source_disposition.id"],
            name="fk_lp_book_disposition_owner_disposition_revision",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "structure_node_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_disposition_owner_node_revision",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("book_revision_id", "source_disposition_id", "structure_node_id"),
        sa.UniqueConstraint(
            "book_revision_id",
            "source_disposition_id",
            "structure_node_id",
            name="uq_lp_book_disposition_owner_node",
        ),
    )

    op.create_table(
        "lp_book_learning_unit_mapping",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("learning_unit_id", sa.Uuid(), nullable=False),
        sa.Column("structure_node_id", sa.Uuid(), nullable=True),
        sa.Column("content_block_id", sa.Uuid(), nullable=True),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("candidate_alternatives_json", sa.JSON(), nullable=False),
        sa.Column("findings_json", sa.JSON(), nullable=False),
        sa.CheckConstraint(
            "(structure_node_id IS NOT NULL AND content_block_id IS NULL) OR "
            "(structure_node_id IS NULL AND content_block_id IS NOT NULL)",
            name="ck_lp_book_unit_mapping_one_target",
        ),
        sa.ForeignKeyConstraint(["book_revision_id"], ["lp_book_revision.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["learning_unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "structure_node_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_unit_mapping_node_revision",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "content_block_id"],
            ["lp_book_content_block.book_revision_id", "lp_book_content_block.id"],
            name="fk_lp_book_unit_mapping_block_revision",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lp_book_learning_unit_mapping_book_revision_id",
        "lp_book_learning_unit_mapping",
        ["book_revision_id"],
    )
    op.create_index(
        "ix_lp_book_learning_unit_mapping_learning_unit_id",
        "lp_book_learning_unit_mapping",
        ["learning_unit_id"],
    )
    op.create_index(
        "ix_lp_book_learning_unit_mapping_structure_node_id",
        "lp_book_learning_unit_mapping",
        ["structure_node_id"],
    )
    op.create_index(
        "ix_lp_book_learning_unit_mapping_content_block_id",
        "lp_book_learning_unit_mapping",
        ["content_block_id"],
    )


def _add_agent_revision_scope() -> None:
    with op.batch_alter_table("lp_agent_process", schema=None) as batch_op:
        batch_op.add_column(sa.Column("book_revision_id", sa.Uuid(), nullable=False))
        batch_op.create_foreign_key(
            "fk_lp_agent_process_book_revision",
            "lp_book_revision",
            ["book_revision_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_unique_constraint(
            "uq_lp_agent_process_revision", ["id", "book_revision_id"]
        )
        batch_op.create_index("ix_lp_agent_process_book_revision_id", ["book_revision_id"])

    associated_tables = (
        ("lp_agent_lesson_progress", True),
        ("lp_agent_lesson_completions", True),
        *((table_name, False) for table_name in _AGENT_OUTPUT_TABLES),
    )
    for table_name, has_process_id in associated_tables:
        if table_name == "lp_agent_lesson_progress":
            process_fk_name = "fk_agent_progress_process_revision"
            node_fk_name = "fk_agent_progress_revision_node"
        elif table_name == "lp_agent_lesson_completions":
            process_fk_name = "fk_agent_completion_process_revision"
            node_fk_name = "fk_agent_completion_revision_node"
        else:
            process_fk_name = f"fk_{table_name}_process_revision"
            node_fk_name = f"fk_{table_name}_revision_node"

        with op.batch_alter_table(table_name, schema=None) as batch_op:
            if table_name == "lp_agent_lesson_progress":
                batch_op.drop_index("uq_agent_lesson_progress")
            elif table_name == "lp_agent_lesson_completions":
                batch_op.drop_index("uq_agent_lesson_completion")
            else:
                batch_op.drop_index(f"ix_{table_name}_lesson_id")

            batch_op.add_column(sa.Column("book_revision_id", sa.Uuid(), nullable=False))
            batch_op.add_column(
                sa.Column("book_structure_node_key", sa.String(length=512), nullable=False)
            )
            batch_op.drop_column("lesson_id")
            batch_op.create_foreign_key(
                node_fk_name,
                "lp_book_structure_node",
                ["book_revision_id", "book_structure_node_key"],
                ["book_revision_id", "stable_key"],
                ondelete="CASCADE",
            )
            if has_process_id:
                batch_op.create_foreign_key(
                    process_fk_name,
                    "lp_agent_process",
                    ["agent_process_id", "book_revision_id"],
                    ["id", "book_revision_id"],
                    ondelete="CASCADE",
                )
                if table_name == "lp_agent_lesson_progress":
                    batch_op.create_unique_constraint(
                        "uq_agent_progress_revision_node",
                        ["agent_process_id", "book_revision_id", "book_structure_node_key"],
                    )
                else:
                    batch_op.create_unique_constraint(
                        "uq_agent_completion_revision_node",
                        [
                            "agent_process_id",
                            "book_revision_id",
                            "book_structure_node_key",
                            "agent_type",
                        ],
                    )
                batch_op.create_index(
                    f"ix_{table_name}_revision_node",
                    ["agent_process_id", "book_revision_id", "book_structure_node_key"],
                )
            else:
                batch_op.create_index(
                    f"ix_{table_name}_revision_node",
                    ["book_revision_id", "book_structure_node_key"],
                )
            batch_op.create_index(f"ix_{table_name}_book_revision_id", ["book_revision_id"])


def upgrade() -> None:
    _assert_transition_tables_empty()
    _create_revision_tables()
    _add_agent_revision_scope()

    # Drop children leaf-first only after every retired-table preflight passed.
    op.drop_table("lp_book_item")
    op.drop_table("lp_book_page")
    op.drop_table("lp_book_lesson")
    op.drop_table("lp_book_chapter")
    op.drop_table("lp_book_studyplan_integrity")


def downgrade() -> None:
    raise RuntimeError(
        "lp010 is intentionally non-reversible: downgrading would discard revisioned Book data "
        "and cannot restore legacy hierarchy or document-unique integrity records."
    )
