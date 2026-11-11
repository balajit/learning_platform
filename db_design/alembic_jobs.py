"""Create lp_jobs, lp_job_batches, lp_job_items, lp_job_item_errors, and lp_llm_jobs tables.

Revision ID: 1a2b3c4d5e6f
Revises:
Create Date: 2026-08-26 11:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# Revision identifiers, used by Alembic.
revision: str = "1a2b3c4d5e6f"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create Core Jobs Table
    op.create_table(
        "lp_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("study_plan_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("current_attempt", sa.Integer(), server_default="1", nullable=False),
        sa.Column("max_retries", sa.Integer(), server_default="3", nullable=False),
        sa.Column("total_items", sa.Integer(), server_default="0", nullable=False),
        sa.Column("succeeded_items", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_items", sa.Integer(), server_default="0", nullable=False),
        sa.Column("metadata_payload", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("idx_lp_jobs_document", "lp_jobs", ["document_id"])
    op.create_index("idx_lp_jobs_status", "lp_jobs", ["status"])

    # 2. Create Job Batches Table
    op.create_table(
        "lp_job_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lp_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("external_batch_id", sa.String(length=255), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=64), server_default="pending", nullable=False),
        sa.Column("item_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("idx_lp_job_batches_external", "lp_job_batches", ["external_batch_id"])

    # 3. Create Job Items Table
    op.create_table(
        "lp_job_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lp_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lp_job_batches.id", ondelete="SET NULL"), nullable=True),
        sa.Column("node_id", sa.String(length=255), nullable=False),
        sa.Column("custom_id", sa.String(length=255), nullable=False),
        sa.Column("item_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("input_payload", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("raw_response", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("idx_lp_job_items_job_status", "lp_job_items", ["job_id", "status"])
    op.create_index("idx_lp_job_items_custom_id", "lp_job_items", ["custom_id"])

    # 4. Create Job Item Errors Table
    op.create_table(
        "lp_job_item_errors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_item_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lp_job_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("logged_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )

    # 5. Create LLM Extension Table (1:1 Sidecar)
    op.create_table(
        "lp_llm_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lp_jobs.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=True),
        sa.Column("json_schema", sa.Text(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_index("idx_lp_llm_jobs_job_id", "lp_llm_jobs", ["job_id"])


def downgrade() -> None:
    op.drop_table("lp_llm_jobs")
    op.drop_table("lp_job_item_errors")
    op.drop_table("lp_job_items")
    op.drop_table("lp_job_batches")
    op.drop_table("lp_jobs")