"""Default deterministic rule set for triage (lp_* graph only)."""

from __future__ import annotations

from learning_platform.agentic_ops.rules.models import (
    CrossTableMinimumRule,
    RuleSet,
    TableNonEmptyRule,
)


def build_default_rule_set() -> RuleSet:
    """Return default rules for documents and revisioned Book graph coverage.

    The schema graph is derived from active database foreign keys, including
    revision structure, content, source disposition, and LearningUnit mapping
    relationships. No legacy Book child tables are active in these rules.
    """
    return RuleSet(
        name="default-db-triage",
        version="3.0.0",
        rules=[
            TableNonEmptyRule(
                id="table.lp_documents.non_empty",
                description="lp_documents table must contain at least one row",
                severity="warning",
                table_name="lp_documents",
            ),
            CrossTableMinimumRule(
                id="ratio.lp_book_structure_node.to.lp_book_revision",
                description="each Book revision should include its semantic root structure",
                severity="warning",
                driving_table="lp_book_revision",
                dependent_table="lp_book_structure_node",
                minimum_ratio=1.0,
            ),
            CrossTableMinimumRule(
                id="ratio.lp_book_content_block.to.lp_book_revision",
                description="each Book revision should retain revision-scoped content slices",
                severity="warning",
                driving_table="lp_book_revision",
                dependent_table="lp_book_content_block",
                minimum_ratio=1.0,
            ),
            CrossTableMinimumRule(
                id="ratio.lp_book_source_disposition.to.lp_book_revision",
                description="each Book revision should record canonical source dispositions",
                severity="warning",
                driving_table="lp_book_revision",
                dependent_table="lp_book_source_disposition",
                minimum_ratio=1.0,
            ),
            CrossTableMinimumRule(
                id="ratio.lp_book_learning_unit_mapping.to.lp_book_revision",
                description="each Book revision should include explicit LearningUnit mappings",
                severity="warning",
                driving_table="lp_book_revision",
                dependent_table="lp_book_learning_unit_mapping",
                minimum_ratio=1.0,
            ),
        ],
    )
