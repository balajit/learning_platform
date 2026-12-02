"""Persist immutable StudyPlan versions and Book readiness assessments.

Revision ID: lp012
Revises: lp011

Existing AgentProcess rows cannot be assigned a historical StudyPlan version or
readiness assessment without guessing. The migration fails closed when any
such rows exist and does not backfill or redirect them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp012"
down_revision: str | Sequence[str] | None = "lp011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _assert_agent_process_rows_empty() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "lp_agent_process" not in inspector.get_table_names():
        raise RuntimeError("lp012 preflight failed: lp_agent_process table is missing")
    count = bind.execute(sa.text("SELECT count(*) FROM lp_agent_process")).scalar_one()
    if count:
        raise RuntimeError(
            "lp012 preflight failed: lp_agent_process contains "
            f"{count} row(s); readiness tuples cannot be inferred. Reprocess or explicitly "
            "retire those jobs before migration; lp012 never backfills or redirects jobs."
        )


def _add_plan_item_identity(table_name: str, constraint_name: str) -> None:
    op.add_column(table_name, sa.Column("plan_item_id", sa.Uuid(), nullable=True))
    op.execute(sa.text(f"UPDATE {table_name} SET plan_item_id = id WHERE plan_item_id IS NULL"))
    with op.batch_alter_table(table_name, schema=None) as batch_op:
        batch_op.alter_column(
            "plan_item_id",
            existing_type=sa.Uuid(),
            nullable=False,
        )
        batch_op.create_unique_constraint(
            constraint_name,
            ["study_plan_id", "plan_item_id"],
        )


def upgrade() -> None:
    _assert_agent_process_rows_empty()

    with op.batch_alter_table("lp_study_plans", schema=None) as batch_op:
        batch_op.drop_constraint("uq_lp_study_plans_document_id", type_="unique")
        batch_op.add_column(
            sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true())
        )

    op.create_index(
        "uq_lp_study_plans_current_per_document",
        "lp_study_plans",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE"),
        sqlite_where=sa.text("is_current = 1"),
    )

    _add_plan_item_identity("lp_lessons", "uq_lp_lessons_plan_item")
    _add_plan_item_identity("lp_milestones", "uq_lp_milestones_plan_item")
    _add_plan_item_identity("lp_checkpoints", "uq_lp_checkpoints_plan_item")

    op.create_table(
        "lp_book_readiness_assessment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_revision_id", sa.Uuid(), nullable=False),
        sa.Column("study_plan_version_id", sa.Uuid(), nullable=True),
        sa.Column("unit_set_digest", sa.String(length=64), nullable=False),
        sa.Column("rules_version", sa.String(length=128), nullable=False),
        sa.Column("assembly_status", sa.String(length=16), nullable=False),
        sa.Column("structural_status", sa.String(length=16), nullable=False),
        sa.Column("source_fidelity_status", sa.String(length=16), nullable=False),
        sa.Column("learning_readiness", sa.String(length=16), nullable=False),
        sa.Column("publication_status", sa.String(length=16), nullable=False),
        sa.Column("validation_report_id", sa.Uuid(), nullable=False),
        sa.Column("validation_report", sa.JSON(), nullable=False),
        sa.Column("readiness_diagnostics_json", sa.JSON(), nullable=False),
        sa.Column(
            "assessed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(unit_set_digest) = 64",
            name="ck_lp_book_readiness_assessment_unit_digest_length",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id"],
            ["lp_book_revision.id"],
            name="fk_lp_book_readiness_assessment_revision",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["study_plan_version_id"],
            ["lp_study_plans.id"],
            name="fk_lp_book_readiness_assessment_study_plan_version",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "book_revision_id",
            "study_plan_version_id",
            "id",
            name="uq_lp_book_readiness_assessment_job_reference",
        ),
    )
    op.create_index(
        "ix_lp_book_readiness_assessment_revision",
        "lp_book_readiness_assessment",
        ["book_revision_id"],
    )
    op.create_index(
        "ix_lp_book_readiness_assessment_study_plan_version",
        "lp_book_readiness_assessment",
        ["study_plan_version_id"],
    )
    op.create_index(
        "ix_lp_book_readiness_assessment_learning_readiness",
        "lp_book_readiness_assessment",
        ["learning_readiness"],
    )
    op.create_index(
        "uq_lp_book_readiness_assessment_plan_key",
        "lp_book_readiness_assessment",
        ["book_revision_id", "study_plan_version_id", "unit_set_digest", "rules_version"],
        unique=True,
        postgresql_where=sa.text("study_plan_version_id IS NOT NULL"),
        sqlite_where=sa.text("study_plan_version_id IS NOT NULL"),
    )
    op.create_index(
        "uq_lp_book_readiness_assessment_missing_plan_key",
        "lp_book_readiness_assessment",
        ["book_revision_id", "unit_set_digest", "rules_version"],
        unique=True,
        postgresql_where=sa.text("study_plan_version_id IS NULL"),
        sqlite_where=sa.text("study_plan_version_id IS NULL"),
    )

    with op.batch_alter_table("lp_agent_process", schema=None) as batch_op:
        batch_op.add_column(sa.Column("study_plan_version_id", sa.Uuid(), nullable=False))
        batch_op.add_column(sa.Column("readiness_assessment_id", sa.Uuid(), nullable=False))
        batch_op.create_unique_constraint(
            "uq_lp_agent_process_readiness_tuple",
            ["book_revision_id", "study_plan_version_id", "readiness_assessment_id"],
        )
        batch_op.create_foreign_key(
            "fk_lp_agent_process_readiness_assessment_tuple",
            "lp_book_readiness_assessment",
            ["book_revision_id", "study_plan_version_id", "readiness_assessment_id"],
            ["book_revision_id", "study_plan_version_id", "id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index(
            "ix_lp_agent_process_study_plan_version_id", ["study_plan_version_id"]
        )
        batch_op.create_index(
            "ix_lp_agent_process_readiness_assessment_id", ["readiness_assessment_id"]
        )


def downgrade() -> None:
    raise RuntimeError(
        "lp012 is forward-only; readiness assessments and StudyPlan versions are immutable."
    )
