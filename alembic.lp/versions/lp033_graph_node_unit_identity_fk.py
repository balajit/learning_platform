"""Align graph-node unit references with logical LearningUnit identity.

Revision ID: lp033
Revises: lp032

lp013 retained a legacy FK from lp_graph_nodes.unit_id to the version table
while the ORM and run-scoped contract define unit_id as a logical identity.
Replace that FK with the identity-table FK. lp013 seeded legacy identity IDs
from their historical version IDs, so existing graph-node references remain
valid without rewriting data.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp033"
down_revision: str | Sequence[str] | None = "lp032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FK_NAME = "fk_lp_graph_nodes_unit_identity"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    foreign_keys = inspector.get_foreign_keys("lp_graph_nodes")
    matches = [fk for fk in foreign_keys if fk.get("name") == _FK_NAME]
    if len(matches) != 1:
        raise RuntimeError(
            f"lp033 expected exactly one {_FK_NAME} constraint; found {len(matches)}"
        )

    current = matches[0]
    if (
        current.get("constrained_columns") != ["unit_id"]
        or current.get("referred_table") != "lp_learning_units"
        or current.get("referred_columns") != ["id"]
    ):
        raise RuntimeError(
            "lp033 found an unexpected graph-node unit identity FK definition; "
            "refusing to alter an unrecognized schema"
        )

    orphan_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM lp_graph_nodes n "
            "LEFT JOIN lp_learning_unit_identity i ON i.id = n.unit_id "
            "WHERE n.unit_id IS NOT NULL AND i.id IS NULL"
        )
    ).scalar_one()
    if orphan_count:
        raise RuntimeError(
            "lp033 preflight failed: "
            f"{orphan_count} graph node(s) do not resolve to a LearningUnit identity"
        )

    with op.batch_alter_table("lp_graph_nodes") as batch_op:
        batch_op.drop_constraint(_FK_NAME, type_="foreignkey")
        batch_op.create_foreign_key(
            _FK_NAME,
            "lp_learning_unit_identity",
            ["unit_id"],
            ["id"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    raise RuntimeError(
        "lp033 is forward-only; restoring the version-ID FK would reject valid "
        "graph nodes whose logical identity ID differs from their version ID."
    )
