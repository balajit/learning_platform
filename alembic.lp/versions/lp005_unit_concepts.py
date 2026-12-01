"""Pipeline2 unit concepts/bookmark columns.

Revision ID: lp005
Revises: lp004
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

from learning_platform.infrastructure.persistence.models.base import JsonType  # noqa: TID251

revision: str = "lp005"
down_revision: str | Sequence[str] | None = "lp004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_document_units", schema=None) as batch_op:
        batch_op.add_column(sa.Column("concepts_json", JsonType(), nullable=True))
        batch_op.add_column(sa.Column("annotations_json", JsonType(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("lp_document_units", schema=None) as batch_op:
        batch_op.drop_column("annotations_json")
        batch_op.drop_column("concepts_json")
