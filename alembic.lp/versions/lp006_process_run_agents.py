"""Process-level agent opt-in flag.

Revision ID: lp006
Revises: lp005
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "lp006"
down_revision: Union[str, Sequence[str], None] = "lp005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("lp_document_process", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("run_agents", sa.Boolean(), nullable=False, server_default="0")
        )


def downgrade() -> None:
    with op.batch_alter_table("lp_document_process", schema=None) as batch_op:
        batch_op.drop_column("run_agents")
