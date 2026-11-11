"""Baseline: all LP tables (squashed)

Single squashed migration that creates all ``lp_``-prefixed tables and the
``v_document_health`` view in their final HEAD state.  This is the initial
revision for the ``alembic.lp`` chain.

Revision ID: lp001
Revises:
Create Date: 2026-08-18

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from learning_platform.infrastructure.persistence.models.base import JsonType  # noqa: TID251

# revision identifiers, used by Alembic.
revision: str = "lp001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── 1. Core LP tables (no LP FKs) ────────────────────────────────────

    op.create_table(
        "lp_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("owner_sub", sa.String(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.Column("nodes", JsonType(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("last_pipeline_status", sa.Text(), nullable=True),
        sa.Column("last_pipeline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_process_id", sa.Uuid(), nullable=True),
        sa.Column("downstream_counts", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_documents", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_lp_documents_owner_sub"), ["owner_sub"], unique=False)
        batch_op.create_index(
            "ix_lp_documents_last_pipeline_status",
            ["last_pipeline_status"],
            unique=False,
            postgresql_where=sa.text("last_pipeline_status IS NOT NULL"),
            sqlite_where=sa.text("last_pipeline_status IS NOT NULL"),
        )

    op.create_table(
        "lp_courses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("number_of_credits", sa.Integer(), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "lp_document_process",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=512), nullable=False),
        sa.Column("abs_path", sa.String(length=1024), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("run_mode", sa.String(length=16), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("max_retries", sa.Integer(), nullable=False),
        sa.Column("last_completed_stage", sa.String(length=64), nullable=True),
        sa.Column("failed_stage", sa.String(length=64), nullable=True),
        sa.Column("resume_state", JsonType(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("original_process_id", sa.Uuid(), nullable=True),
        sa.Column("root_process_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_document_process", schema=None) as batch_op:
        batch_op.create_index(
            "uq_lp_document_process_active_abs_path",
            ["abs_path"],
            unique=True,
            postgresql_where=sa.text("status IN ('pending','processing')"),
            sqlite_where=sa.text("status IN ('pending','processing')"),
        )
        batch_op.create_index(
            "ix_lp_document_process_original_process_id",
            ["original_process_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_document_process_root_process_id",
            ["root_process_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_document_process_original",
            "lp_document_process",
            ["original_process_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_lp_document_process_root",
            "lp_document_process",
            ["root_process_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "lp_document_images",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("image_format", sa.String(length=16), nullable=False),
        sa.Column("image_data", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_document_images", schema=None) as batch_op:
        batch_op.create_index("ix_lp_document_images_document_id", ["document_id"], unique=False)
        batch_op.create_index("ix_lp_document_images_node_id", ["node_id"], unique=False)

    op.create_table(
        "lp_roll_back_agent_action",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("tool_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("requested_by", sa.String(length=255), nullable=False),
        sa.Column("target_key", sa.String(length=64), nullable=False),
        sa.Column("precheck_passed", sa.Boolean(), nullable=False),
        sa.Column("target_summary", JsonType(), nullable=True),
        sa.Column("undo_steps", JsonType(), nullable=True),
        sa.Column("integrity_hash", sa.String(length=64), nullable=False),
        sa.Column("affected_row_count", sa.Integer(), nullable=False),
        sa.Column("affected_file_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("prepared_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("canceled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_roll_back_agent_action", schema=None) as batch_op:
        batch_op.create_index(
            "idx_lp_roll_back_agent_action_action_type",
            ["action_type"],
            unique=False,
        )
        batch_op.create_index(
            "idx_lp_roll_back_agent_action_created_at",
            ["created_at"],
            unique=False,
        )
        batch_op.create_index(
            "idx_lp_roll_back_agent_action_status",
            ["status"],
            unique=False,
        )
        batch_op.create_index(
            "uq_lp_roll_back_agent_action_prepared_target_key",
            ["target_key"],
            unique=True,
            postgresql_where=sa.text("status = 'prepared'"),
            sqlite_where=sa.text("status = 'prepared'"),
        )

    op.create_table(
        "lp_book_process",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("document_process_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("max_retries", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_book_process", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_book_process_document_process_id",
            ["document_process_id"],
            unique=False,
        )

    op.create_table(
        "lp_agent_process",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("document_process_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("max_retries", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_agent_process", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_agent_process_document_process_id",
            ["document_process_id"],
            unique=False,
        )

    op.create_table(
        "lp_agent_lesson_completions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent_process_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("agent_type", sa.String(length=32), nullable=False),
        sa.Column(
            "ran_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_agent_lesson_completions", schema=None) as batch_op:
        batch_op.create_index(
            "uq_agent_lesson_completion",
            ["agent_process_id", "lesson_id", "agent_type"],
            unique=True,
        )

    op.create_table(
        "lp_agent_lesson_progress",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent_process_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("missing_agents", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_agent_lesson_progress", schema=None) as batch_op:
        batch_op.create_index(
            "uq_agent_lesson_progress",
            ["agent_process_id", "lesson_id"],
            unique=True,
        )

    op.create_table(
        "lp_keywords",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("term", sa.Text(), nullable=False),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "lp_summaries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "lp_quiz_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("choices", sa.Text(), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "lp_practice_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("choices", sa.Text(), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "lp_agent_flashcards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("front", sa.Text(), nullable=False),
        sa.Column("back", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "lp_reviewer_run",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("requested_lp_documents_id", sa.Uuid(), nullable=False),
        sa.Column("resolved_lp_documents_id", sa.Uuid(), nullable=False),
        sa.Column("resolved_document_name", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("aggregate_verdict", sa.String(length=32), nullable=True),
        sa.Column("aggregate_summary", sa.Text(), nullable=False),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_reviewer_run", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_reviewer_run_requested_lp_documents_id",
            ["requested_lp_documents_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_reviewer_run_resolved_lp_documents_id",
            ["resolved_lp_documents_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_reviewer_run_status",
            ["status"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_reviewer_run_resolved_doc",
            "lp_documents",
            ["resolved_lp_documents_id"],
            ["id"],
            ondelete="CASCADE",
        )

    # ── 2. Tables with FKs to lp_documents ────────────────────────────────

    op.create_table(
        "lp_learning_units",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("unit_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("estimated_study_time_minutes", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("learning_objectives", JsonType(), nullable=True),
        sa.Column("content_references", JsonType(), nullable=True),
        sa.Column("definitions", JsonType(), nullable=True),
        sa.Column("examples", JsonType(), nullable=True),
        sa.Column("figures", JsonType(), nullable=True),
        sa.Column("tables", JsonType(), nullable=True),
        sa.Column("equations", JsonType(), nullable=True),
        sa.Column("exercises", JsonType(), nullable=True),
        sa.Column("source_node_ids", JsonType(), nullable=True),
        sa.Column("children_ids", JsonType(), nullable=True),
        sa.Column("prerequisite_ids", JsonType(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_learning_units", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_learning_units_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_learning_units_parent_id",
            ["parent_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_learning_units_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_learning_units_parent",
            "lp_learning_units",
            ["parent_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "lp_concepts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False),
        sa.Column("mention_count", sa.Integer(), nullable=False),
        sa.Column("aliases", JsonType(), nullable=True),
        sa.Column("source_node_ids", JsonType(), nullable=True),
        sa.Column("source_unit_ids", JsonType(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_concepts", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_concepts_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_concepts_name",
            ["name"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_concepts_category",
            ["category"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_concepts_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_annotations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("detector", sa.String(length=128), nullable=False),
        sa.Column("payload", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_annotations", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_annotations_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_annotations_type",
            ["type"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_annotations_node_id",
            ["node_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_annotations_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_knowledge_graphs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_knowledge_graphs", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_knowledge_graphs_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_knowledge_graphs_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_concept_relationships",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("source_concept_id", sa.Uuid(), nullable=False),
        sa.Column("target_concept_id", sa.Uuid(), nullable=False),
        sa.Column("relation_type", sa.String(length=64), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_concept_relationships", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_concept_relationships_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_concept_relationships_source_concept_id",
            ["source_concept_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_concept_relationships_target_concept_id",
            ["target_concept_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_concept_relationships_relation_type",
            ["relation_type"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_concept_rel_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_concept_rel_source",
            "lp_concepts",
            ["source_concept_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_concept_rel_target",
            "lp_concepts",
            ["target_concept_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_graph_nodes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("graph_id", sa.Uuid(), nullable=False),
        sa.Column("node_type", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=512), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("concept_id", sa.Uuid(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_graph_nodes", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_graph_nodes_graph_id",
            ["graph_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_graph_nodes_node_type",
            ["node_type"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_graph_nodes_unit_id",
            ["unit_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_graph_nodes_concept_id",
            ["concept_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_nodes_graph",
            "lp_knowledge_graphs",
            ["graph_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_nodes_unit",
            "lp_learning_units",
            ["unit_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_nodes_concept",
            "lp_concepts",
            ["concept_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "lp_graph_edges",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("graph_id", sa.Uuid(), nullable=False),
        sa.Column("source_node_id", sa.Uuid(), nullable=False),
        sa.Column("target_node_id", sa.Uuid(), nullable=False),
        sa.Column("edge_type", sa.String(length=64), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_graph_edges", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_graph_edges_graph_id",
            ["graph_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_graph_edges_source_node_id",
            ["source_node_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_graph_edges_target_node_id",
            ["target_node_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_graph_edges_edge_type",
            ["edge_type"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_edges_graph",
            "lp_knowledge_graphs",
            ["graph_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_edges_source",
            "lp_graph_nodes",
            ["source_node_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_edges_target",
            "lp_graph_nodes",
            ["target_node_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_study_plans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("description", sa.String(length=2048), nullable=False),
        sa.Column("total_estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("total_lessons", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_study_plans", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_study_plans_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_study_plans_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_milestones",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("study_plan_id", sa.Uuid(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("description", sa.String(length=2048), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("lesson_ids", JsonType(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_milestones", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_milestones_study_plan_id",
            ["study_plan_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_milestones_study_plan",
            "lp_study_plans",
            ["study_plan_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_checkpoints",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("study_plan_id", sa.Uuid(), nullable=False),
        sa.Column("milestone_id", sa.Uuid(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("checkpoint_type", sa.String(length=32), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("lesson_ids", JsonType(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_checkpoints", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_checkpoints_study_plan_id",
            ["study_plan_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_checkpoints_milestone_id",
            ["milestone_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_checkpoints_study_plan",
            "lp_study_plans",
            ["study_plan_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_checkpoints_milestone",
            "lp_milestones",
            ["milestone_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_lessons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("study_plan_id", sa.Uuid(), nullable=False),
        sa.Column("milestone_id", sa.Uuid(), nullable=True),
        sa.Column("unit_id", sa.Uuid(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("description", sa.String(length=2048), nullable=False),
        sa.Column("lesson_type", sa.String(length=32), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("learning_objectives", JsonType(), nullable=True),
        sa.Column("prerequisites", JsonType(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_lessons", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_lessons_study_plan_id",
            ["study_plan_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_lessons_milestone_id",
            ["milestone_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_lessons_unit_id",
            ["unit_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_lessons_study_plan",
            "lp_study_plans",
            ["study_plan_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_lessons_milestone",
            "lp_milestones",
            ["milestone_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_lp_lessons_unit",
            "lp_learning_units",
            ["unit_id"],
            ["id"],
            ondelete="CASCADE",
        )

    # ── 3. Book hierarchy ─────────────────────────────────────────────────

    op.create_table(
        "lp_books",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("book_shelf_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_books", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_books_document_id",
            ["document_id"],
            unique=True,
        )
        batch_op.create_index(
            "ix_lp_books_book_shelf_id",
            ["book_shelf_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_books_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_book_chapter",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("book_id", sa.Uuid(), nullable=True),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_book_chapter", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_book_chapter_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_book_chapter_book_id",
            ["book_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_book_chapter_unit_id",
            ["unit_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_book_chapter_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_book_chapter_book",
            "lp_books",
            ["book_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_book_lesson",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("chapter_id", sa.Uuid(), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_book_lesson", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_book_lesson_chapter_id",
            ["chapter_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_book_lesson_unit_id",
            ["unit_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_book_lesson_chapter",
            "lp_book_chapter",
            ["chapter_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_book_page",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_book_page", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_book_page_lesson_id",
            ["lesson_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_book_page_lesson",
            "lp_book_lesson",
            ["lesson_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_book_item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("page_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("content", JsonType(), nullable=True),
        sa.Column("bbox", JsonType(), nullable=True),
        sa.Column("style", JsonType(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_book_item", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_book_item_page_id",
            ["page_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_book_item_page",
            "lp_book_page",
            ["page_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_book_shelf",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_book_shelf", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_book_shelf_course_id",
            ["course_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_book_shelf_course",
            "lp_courses",
            ["course_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "lp_book_shelf_documents",
        sa.Column("book_shelf_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("book_shelf_id", "document_id"),
    )
    with op.batch_alter_table("lp_book_shelf_documents", schema=None) as batch_op:
        batch_op.create_foreign_key(
            "fk_lp_book_shelf_docs_shelf",
            "lp_book_shelf",
            ["book_shelf_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_book_shelf_docs_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="CASCADE",
        )

    # ── 4. Pipeline logs (FK to lp_document_process + lp_documents) ──────

    op.create_table(
        "lp_pipeline_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=512), nullable=False),
        sa.Column("stage", sa.String(length=128), nullable=False),
        sa.Column("output", sa.String(length=1024), nullable=False),
        sa.Column("result", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("document_process_id", sa.Uuid(), nullable=True),
        sa.Column("source_full", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=16), nullable=True),
        sa.Column("stage_output_json", JsonType(), nullable=True),
        sa.Column("elapsed_ms", sa.Integer(), nullable=True),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_pipeline_logs", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_pipeline_logs_document_process_id",
            ["document_process_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_pipeline_logs_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_pipeline_logs_started_at",
            ["started_at"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_pipeline_logs_orphan",
            ["id"],
            unique=False,
            postgresql_where=sa.text("document_process_id IS NULL AND document_id IS NULL"),
            sqlite_where=sa.text("document_process_id IS NULL AND document_id IS NULL"),
        )
        batch_op.create_foreign_key(
            "fk_lp_pipeline_logs_document_process",
            "lp_document_process",
            ["document_process_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            "fk_lp_pipeline_logs_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # ── 5. Reviewer page results (FK to lp_reviewer_run + lp_documents) ──

    op.create_table(
        "lp_reviewer_page_result",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_run_id", sa.Uuid(), nullable=False),
        sa.Column("lp_documents_id", sa.Uuid(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("review_status", sa.String(length=64), nullable=False),
        sa.Column("review_error", sa.Text(), nullable=True),
        sa.Column("extracted_text_char_count", sa.Integer(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("strengths", JsonType(), nullable=True),
        sa.Column("issues", JsonType(), nullable=True),
        sa.Column("recommendations", JsonType(), nullable=True),
        sa.Column("verdict", sa.String(length=32), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("metadata", JsonType(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_reviewer_page_result", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_reviewer_page_result_reviewer_run_id",
            ["reviewer_run_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_reviewer_page_result_lp_documents_id",
            ["lp_documents_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_reviewer_page_result_review_status",
            ["review_status"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_lp_reviewer_page_result_run",
            "lp_reviewer_run",
            ["reviewer_run_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_reviewer_page_result_doc",
            "lp_documents",
            ["lp_documents_id"],
            ["id"],
            ondelete="CASCADE",
        )

    # ── 6. Core-base LP tables (FKs to core tables) ──────────────────────

    op.create_table(
        "lp_flashcards",
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("front", sa.Text(), nullable=False),
        sa.Column("back", sa.Text(), nullable=False),
        sa.Column("state", sa.Integer(), nullable=False),
        sa.Column("stability", sa.Float(), nullable=False),
        sa.Column("difficulty", sa.Float(), nullable=False),
        sa.Column("elapsed_days", sa.Integer(), nullable=False),
        sa.Column("scheduled_days", sa.Integer(), nullable=False),
        sa.Column("due", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("card_id"),
    )

    op.create_table(
        "lp_practices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("section_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("required_correct", sa.Integer(), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("practice_type", sa.String(), nullable=True),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["section_id"],
            ["sections.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_practices", schema=None) as batch_op:
        batch_op.create_index(
            "idx_lp_practices_section_id",
            ["section_id", "display_order"],
            unique=False,
        )

    op.create_table(
        "lp_quizzes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("section_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["section_id"],
            ["sections.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_quizzes", schema=None) as batch_op:
        batch_op.create_index(
            "idx_lp_quizzes_section_id",
            ["section_id"],
            unique=False,
        )

    op.create_table(
        "lp_user_practice_progress",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("practice_id", sa.Uuid(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("best_score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["practice_id"],
            ["lp_practices.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("user_id", "practice_id"),
    )

    op.create_table(
        "lp_user_quiz_progress",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("quiz_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("completed_at", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(
            ["quiz_id"],
            ["lp_quizzes.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("user_id", "quiz_id"),
    )

    op.create_table(
        "lp_user_flashcards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("front", sa.Text(), nullable=False),
        sa.Column("back", sa.Text(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=True),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("lesson_id", sa.Uuid(), nullable=True),
        sa.Column("is_generated", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_user_flashcards", schema=None) as batch_op:
        batch_op.create_index(
            "idx_lp_user_flashcards_user_id",
            ["user_id"],
            unique=False,
        )
        batch_op.create_index(
            "idx_lp_user_flashcards_created_by",
            ["created_by"],
            unique=False,
        )
        batch_op.create_index(
            "idx_lp_user_flashcards_course_id",
            ["course_id"],
            unique=False,
        )
        batch_op.create_index(
            "idx_lp_user_flashcards_unit_id",
            ["unit_id"],
            unique=False,
        )
        batch_op.create_index(
            "idx_lp_user_flashcards_lesson_id",
            ["lesson_id"],
            unique=False,
        )

    op.create_table(
        "lp_user_flashcards_request",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("scope", sa.String(), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_user_flashcards_request", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lp_user_flashcards_request_scope_target",
            ["scope", "target_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_lp_user_flashcards_request_user_id",
            ["user_id"],
            unique=False,
        )
        batch_op.create_index(
            "uq_user_flashcards_request_active",
            ["scope", "target_id"],
            unique=True,
            postgresql_where=sa.text("status IN ('pending', 'in_progress')"),
            sqlite_where=sa.text("status IN ('pending', 'in_progress')"),
        )

    # ── 7. v_document_health view (dialect-portable JSON extraction) ──────

    op.execute(sa.text("DROP VIEW IF EXISTS v_document_health"))
    _bind = op.get_bind()
    _dialect = _bind.dialect.name if _bind is not None else "postgresql"
    if _dialect == "sqlite":
        _books_expr = "CAST(json_extract(d.downstream_counts, '$.books') AS INTEGER)"
        _units_expr = "CAST(json_extract(d.downstream_counts, '$.units') AS INTEGER)"
    else:
        _books_expr = "(d.downstream_counts->>'books')::int"
        _units_expr = "(d.downstream_counts->>'units')::int"
    op.execute(
        sa.text(
            f"""
            CREATE VIEW v_document_health AS
            SELECT
                d.id AS document_id,
                d.source,
                d.title,
                d.last_pipeline_status,
                d.last_pipeline_at,
                d.last_process_id,
                dp.status AS process_status,
                dp.error_code AS process_error_code,
                dp.error_message AS process_error_message,
                (SELECT count(*) FROM lp_pipeline_logs pl
                 WHERE pl.document_process_id = dp.id
                   AND pl.result = 'failed') AS failed_stage_count,
                {_books_expr} AS book_count,
                {_units_expr} AS unit_count
            FROM lp_documents d
            LEFT JOIN lp_document_process dp ON dp.id = d.last_process_id
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DROP VIEW IF EXISTS v_document_health"))

    op.drop_table("lp_user_flashcards_request")
    op.drop_table("lp_user_flashcards")
    op.drop_table("lp_user_quiz_progress")
    op.drop_table("lp_user_practice_progress")
    op.drop_table("lp_quizzes")
    op.drop_table("lp_practices")
    op.drop_table("lp_flashcards")
    op.drop_table("lp_reviewer_page_result")
    op.drop_table("lp_pipeline_logs")
    op.drop_table("lp_book_shelf_documents")
    op.drop_table("lp_book_shelf")
    op.drop_table("lp_book_item")
    op.drop_table("lp_book_page")
    op.drop_table("lp_book_lesson")
    op.drop_table("lp_book_chapter")
    op.drop_table("lp_books")
    op.drop_table("lp_lessons")
    op.drop_table("lp_checkpoints")
    op.drop_table("lp_milestones")
    op.drop_table("lp_study_plans")
    op.drop_table("lp_graph_edges")
    op.drop_table("lp_graph_nodes")
    op.drop_table("lp_knowledge_graphs")
    op.drop_table("lp_concept_relationships")
    op.drop_table("lp_annotations")
    op.drop_table("lp_concepts")
    op.drop_table("lp_learning_units")
    op.drop_table("lp_agent_flashcards")
    op.drop_table("lp_practice_questions")
    op.drop_table("lp_quiz_questions")
    op.drop_table("lp_summaries")
    op.drop_table("lp_keywords")
    op.drop_table("lp_agent_lesson_progress")
    op.drop_table("lp_agent_lesson_completions")
    op.drop_table("lp_agent_process")
    op.drop_table("lp_book_process")
    op.drop_table("lp_roll_back_agent_action")
    op.drop_table("lp_document_images")
    op.drop_table("lp_document_process")
    op.drop_table("lp_courses")
    op.drop_table("lp_documents")
