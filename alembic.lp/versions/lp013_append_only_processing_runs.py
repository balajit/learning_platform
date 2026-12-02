"""Add durable processing runs and append-only artifact provenance.

Revision ID: lp013
Revises: lp012

This forward-only migration preserves every pre-existing row. Legacy documents
receive one explicitly tagged baseline run; jobs and derived artifacts whose
run cannot be proven remain unassociated (NULL). No LearningUnit lineage is
inferred.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "lp013"
down_revision: str | Sequence[str] | None = "lp012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FK_NAMING = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}


def _uuid(value: Any) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _db_uuid(value: Any) -> uuid.UUID | str:
    normalized = _uuid(value)
    return normalized.hex if op.get_bind().dialect.name == "sqlite" else normalized


def _assert_preflight() -> None:
    """Reject ownership or FK ambiguity before creating or altering schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    required = {
        "lp_documents",
        "lp_document_process",
        "lp_book_process",
        "lp_document_images",
        "lp_pipeline_logs",
        "lp_annotations",
        "lp_concepts",
        "lp_concept_relationships",
        "lp_knowledge_graphs",
        "lp_graph_nodes",
        "lp_graph_edges",
        "lp_learning_units",
        "lp_study_plans",
        "lp_lessons",
        "lp_milestones",
        "lp_checkpoints",
        "lp_books",
        "lp_book_revision",
        "lp_book_structure_node",
        "lp_book_content_block",
        "lp_book_content_reference",
        "lp_book_content_source_lineage",
        "lp_book_structural_candidate",
        "lp_book_source_disposition",
        "lp_book_source_disposition_owner",
        "lp_book_learning_unit_mapping",
        "lp_book_readiness_assessment",
        "lp_agent_process",
        "lp_agent_lesson_progress",
        "lp_agent_lesson_completions",
        "lp_keywords",
        "lp_summaries",
        "lp_quiz_questions",
        "lp_practice_questions",
        "lp_agent_flashcards",
    }
    missing = required - set(inspector.get_table_names())
    if missing:
        raise RuntimeError(
            "lp013 preflight failed; missing required tables: " + ", ".join(sorted(missing))
        )

    # Check every declared LP FK, rather than relying on SQLite's FK pragma being enabled.
    preparer = bind.dialect.identifier_preparer
    for table_name in sorted(
        name for name in inspector.get_table_names() if name.startswith("lp_")
    ):
        for fk in inspector.get_foreign_keys(table_name):
            referred = fk.get("referred_table")
            constrained = fk.get("constrained_columns") or []
            referred_columns = fk.get("referred_columns") or []
            if not referred or not constrained or len(constrained) != len(referred_columns):
                raise RuntimeError(f"lp013 preflight failed; unsupported FK shape on {table_name}")
            left = " AND ".join(
                f"src.{preparer.quote(column)} = dst.{preparer.quote(target)}"
                for column, target in zip(constrained, referred_columns, strict=True)
            )
            all_present = " AND ".join(
                f"src.{preparer.quote(column)} IS NOT NULL" for column in constrained
            )
            sql = sa.text(
                f"SELECT count(*) FROM {preparer.quote(table_name)} AS src "
                f"LEFT JOIN {preparer.quote(referred)} AS dst ON {left} "
                f"WHERE ({all_present}) AND dst.{preparer.quote(referred_columns[0])} IS NULL"
            )
            if bind.execute(sql).scalar_one():
                raise RuntimeError(
                    f"lp013 preflight failed; dangling FK rows in {table_name} "
                    f"({fk.get('name') or constrained})"
                )

    ownership_checks = {
        "lesson/unit document ownership": """
            SELECT count(*) FROM lp_lessons l
            JOIN lp_study_plans p ON p.id = l.study_plan_id
            JOIN lp_learning_units u ON u.id = l.unit_id
            WHERE p.document_id != u.document_id
        """,
        "Book mapping/unit document ownership": """
            SELECT count(*) FROM lp_book_learning_unit_mapping m
            JOIN lp_book_revision r ON r.id = m.book_revision_id
            JOIN lp_books b ON b.id = r.book_id
            JOIN lp_learning_units u ON u.id = m.learning_unit_id
            WHERE b.document_id != u.document_id
        """,
        "LearningUnit parent document ownership": """
            SELECT count(*) FROM lp_learning_units child
            JOIN lp_learning_units parent ON parent.id = child.parent_id
            WHERE child.document_id != parent.document_id
        """,
        "assessment document ownership": """
            SELECT count(*) FROM lp_book_readiness_assessment a
            JOIN lp_book_revision r ON r.id = a.book_revision_id
            JOIN lp_books b ON b.id = r.book_id
            JOIN lp_study_plans p ON p.id = a.study_plan_version_id
            WHERE a.study_plan_version_id IS NOT NULL AND b.document_id != p.document_id
        """,
        "agent process document ownership": """
            SELECT count(*) FROM lp_agent_process j
            JOIN lp_book_revision r ON r.id = j.book_revision_id
            JOIN lp_books b ON b.id = r.book_id
            JOIN lp_study_plans p ON p.id = j.study_plan_version_id
            WHERE j.document_id != b.document_id OR j.document_id != p.document_id
        """,
        "agent output document ownership": """
            SELECT count(*) FROM (
                SELECT document_id, book_revision_id FROM lp_keywords UNION ALL
                SELECT document_id, book_revision_id FROM lp_summaries UNION ALL
                SELECT document_id, book_revision_id FROM lp_quiz_questions UNION ALL
                SELECT document_id, book_revision_id FROM lp_practice_questions UNION ALL
                SELECT document_id, book_revision_id FROM lp_agent_flashcards
            ) o JOIN lp_book_revision r ON r.id = o.book_revision_id
            JOIN lp_books b ON b.id = r.book_id WHERE o.document_id != b.document_id
        """,
        "agent progress document ownership": """
            SELECT count(*) FROM (
                SELECT document_id, book_revision_id FROM lp_agent_lesson_progress UNION ALL
                SELECT document_id, book_revision_id FROM lp_agent_lesson_completions
            ) p JOIN lp_book_revision r ON r.id = p.book_revision_id
            JOIN lp_books b ON b.id = r.book_id WHERE p.document_id != b.document_id
        """,
        "BookProcess document ownership": """
            SELECT count(*) FROM lp_book_process bp
            LEFT JOIN lp_documents d ON d.id = bp.document_id WHERE d.id IS NULL
        """,
        "concept relationship document ownership": """
            SELECT count(*) FROM lp_concept_relationships rel
            JOIN lp_concepts src ON src.id = rel.source_concept_id
            JOIN lp_concepts dst ON dst.id = rel.target_concept_id
            WHERE rel.document_id != src.document_id OR rel.document_id != dst.document_id
        """,
        "graph node document ownership": """
            SELECT count(*) FROM lp_graph_nodes n
            JOIN lp_knowledge_graphs g ON g.id = n.graph_id
            LEFT JOIN lp_learning_units u ON u.id = n.unit_id
            LEFT JOIN lp_concepts c ON c.id = n.concept_id
            WHERE (u.id IS NOT NULL AND u.document_id != g.document_id)
               OR (c.id IS NOT NULL AND c.document_id != g.document_id)
        """,
        "graph edge ownership": """
            SELECT count(*) FROM lp_graph_edges e
            JOIN lp_graph_nodes src ON src.id = e.source_node_id
            JOIN lp_graph_nodes dst ON dst.id = e.target_node_id
            WHERE src.graph_id != e.graph_id OR dst.graph_id != e.graph_id
        """,
        "image document ownership": """
            SELECT count(*) FROM lp_document_images i
            LEFT JOIN lp_documents d ON d.id = i.document_id WHERE d.id IS NULL
        """,
    }
    for label, query in ownership_checks.items():
        if bind.execute(sa.text(query)).scalar_one():
            raise RuntimeError(
                f"lp013 preflight failed; inconsistent {label}; no rows were changed"
            )

    for table, document_column, current_column in (
        ("lp_book_revision", "book_id", "is_current"),
        ("lp_study_plans", "document_id", "is_current"),
    ):
        duplicate_current = bind.execute(
            sa.text(
                f"SELECT {document_column}, count(*) FROM {table} WHERE {current_column} IS TRUE "
                f"GROUP BY {document_column} HAVING count(*) > 1"
            )
        ).first()
        if duplicate_current:
            raise RuntimeError(
                f"lp013 preflight failed; duplicate current {table} markers for "
                f"{duplicate_current[0]}"
            )


def _drop_sqlite_health_view() -> str | None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        return None
    definition = bind.execute(
        sa.text("SELECT sql FROM sqlite_master WHERE type='view' AND name='v_document_health'")
    ).scalar_one_or_none()
    if definition:
        op.execute(sa.text("DROP VIEW v_document_health"))
    return definition


def _create_run_tables() -> None:
    op.create_table(
        "lp_document_processing_run",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("run_sequence", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("expected_current_run_id", sa.Uuid(), nullable=True),
        sa.Column("input_digest", sa.String(length=64), nullable=True),
        sa.Column("source_digest", sa.String(length=64), nullable=True),
        sa.Column("source_archive_id", sa.String(length=512), nullable=True),
        sa.Column("provenance_json", sa.JSON(), nullable=False),
        sa.Column("detail_json", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("run_sequence > 0", name="ck_lp_processing_run_sequence_positive"),
        sa.CheckConstraint(
            "status IN ('queued','running','completed','failed','published','superseded','legacy_snapshot')",
            name="ck_lp_processing_run_state",
        ),
        sa.CheckConstraint(
            "status != 'superseded' OR completed_at IS NOT NULL",
            name="ck_lp_processing_run_superseded_completed",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["lp_documents.id"],
            name="fk_lp_processing_run_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "expected_current_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_processing_run_expected_predecessor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_id", "run_sequence", name="uq_lp_processing_run_document_sequence"
        ),
        sa.UniqueConstraint("document_id", "id", name="uq_lp_processing_run_document_id"),
    )
    op.create_index(
        "ix_lp_document_processing_run_document_id", "lp_document_processing_run", ["document_id"]
    )
    op.create_table(
        "lp_document_current_run",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["lp_documents.id"],
            name="fk_lp_document_current_run_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_document_current_run_same_document",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("document_id"),
    )
    op.create_index(
        "ix_lp_document_current_run_processing_run_id",
        "lp_document_current_run",
        ["processing_run_id"],
    )
    op.create_table(
        "lp_canonical_source_snapshot",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("nodes", sa.JSON(), nullable=True),
        sa.Column("source_digest", sa.String(length=64), nullable=False),
        sa.Column("source_archive_id", sa.String(length=512), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_source_snapshot_run_document",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("processing_run_id", "id", name="uq_lp_source_snapshot_run_id"),
        sa.UniqueConstraint(
            "processing_run_id", "document_id", "id", name="uq_lp_source_snapshot_run_document_id"
        ),
        sa.UniqueConstraint(
            "id", "processing_run_id", "document_id", name="uq_lp_source_snapshot_id_run_document"
        ),
    )
    op.create_index(
        "ix_lp_canonical_source_snapshot_document_id",
        "lp_canonical_source_snapshot",
        ["document_id"],
    )
    op.create_table(
        "lp_learning_unit_identity",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["lp_documents.id"],
            name="fk_lp_learning_unit_identity_document",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "id", name="uq_lp_learning_unit_identity_document_id"),
    )
    # Composite targets must exist before SQLite validates the run-artifact table.
    with op.batch_alter_table("lp_books", schema=None) as batch_op:
        batch_op.create_unique_constraint("uq_lp_books_document_id", ["document_id", "id"])
    with op.batch_alter_table("lp_study_plans", schema=None) as batch_op:
        batch_op.create_unique_constraint("uq_lp_study_plans_document_id", ["document_id", "id"])
    _add_columns(
        "lp_book_readiness_assessment", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)]
    )
    with op.batch_alter_table("lp_book_readiness_assessment", schema=None) as batch_op:
        batch_op.create_unique_constraint(
            "uq_lp_assessment_run_revision_plan_id",
            ["processing_run_id", "book_revision_id", "study_plan_version_id", "id"],
        )
    op.create_table(
        "lp_document_processing_run_artifact",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("canonical_source_snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("book_id", sa.Uuid(), nullable=True),
        sa.Column("book_revision_id", sa.Uuid(), nullable=True),
        sa.Column("study_plan_version_id", sa.Uuid(), nullable=True),
        sa.Column(
            "selected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "(book_id IS NULL AND book_revision_id IS NULL) OR (book_id IS NOT NULL AND book_revision_id IS NOT NULL)",
            name="ck_lp_run_artifact_book_pair",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_run_artifact_run_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["processing_run_id", "canonical_source_snapshot_id"],
            ["lp_canonical_source_snapshot.processing_run_id", "lp_canonical_source_snapshot.id"],
            name="fk_lp_run_artifact_snapshot",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "book_id"],
            ["lp_books.document_id", "lp_books.id"],
            name="fk_lp_run_artifact_book_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["book_revision_id", "book_id"],
            ["lp_book_revision.id", "lp_book_revision.book_id"],
            name="fk_lp_run_artifact_revision_book",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "study_plan_version_id"],
            ["lp_study_plans.document_id", "lp_study_plans.id"],
            name="fk_lp_run_artifact_plan_document",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("processing_run_id", name="uq_lp_run_artifact_run"),
        sa.UniqueConstraint(
            "processing_run_id",
            "book_revision_id",
            "study_plan_version_id",
            name="uq_lp_run_artifact_revision_plan",
        ),
        sa.UniqueConstraint(
            "processing_run_id", "book_revision_id", name="uq_lp_run_artifact_revision"
        ),
    )
    op.create_index(
        "ix_lp_document_processing_run_artifact_document_id",
        "lp_document_processing_run_artifact",
        ["document_id"],
    )
    with op.batch_alter_table(
        "lp_book_readiness_assessment", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_foreign_key(
            "fk_lp_assessment_run_revision_plan",
            "lp_document_processing_run_artifact",
            ["processing_run_id", "book_revision_id", "study_plan_version_id"],
            ["processing_run_id", "book_revision_id", "study_plan_version_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_assessment_run_revision_without_plan",
            "lp_document_processing_run_artifact",
            ["processing_run_id", "book_revision_id"],
            ["processing_run_id", "book_revision_id"],
            ondelete="RESTRICT",
        )


def _seed_legacy_runs() -> dict[str, uuid.UUID]:
    bind = op.get_bind()
    metadata = sa.MetaData()
    documents = sa.Table("lp_documents", metadata, autoload_with=bind)
    runs = sa.Table("lp_document_processing_run", metadata, autoload_with=bind)
    snapshots = sa.Table("lp_canonical_source_snapshot", metadata, autoload_with=bind)
    artifacts = sa.Table("lp_document_processing_run_artifact", metadata, autoload_with=bind)
    current_runs = sa.Table("lp_document_current_run", metadata, autoload_with=bind)
    books = sa.Table("lp_books", metadata, autoload_with=bind)
    revisions = sa.Table("lp_book_revision", metadata, autoload_with=bind)
    plans = sa.Table("lp_study_plans", metadata, autoload_with=bind)

    current_revisions = {
        str(_uuid(row.document_id)): (row.book_id, row.id)
        for row in bind.execute(
            sa.select(books.c.document_id, books.c.id.label("book_id"), revisions.c.id)
            .select_from(books.join(revisions, revisions.c.book_id == books.c.id))
            .where(revisions.c.is_current.is_(True))
        )
    }
    current_plans = {
        str(_uuid(row.document_id)): row.id
        for row in bind.execute(
            sa.select(plans.c.document_id, plans.c.id).where(plans.c.is_current.is_(True))
        )
    }
    run_ids: dict[str, uuid.UUID] = {}
    for document in bind.execute(sa.select(documents)).mappings():
        doc_id = _uuid(document["id"])
        run_id = uuid.uuid4()
        canonical = {
            "source": document["source"] or "",
            "source_type": document["source_type"],
            "title": document["title"] or "",
            "metadata": document["metadata"],
            "nodes": document["nodes"],
        }
        serialized = json.dumps(
            canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
        )
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        snapshot_id = uuid.uuid4()
        bind.execute(
            runs.insert().values(
                id=_db_uuid(run_id),
                document_id=_db_uuid(doc_id),
                run_sequence=1,
                status="legacy_snapshot",
                input_digest=digest,
                source_digest=digest,
                source_archive_id=None,
                provenance_json={
                    "kind": "legacy_snapshot",
                    "migration_revision": "lp013",
                    "historical_lineage": "unknown",
                },
                detail_json={
                    "readiness_authorization": "none",
                    "legacy_jobs_and_assessments_remain_unscoped": True,
                },
            )
        )
        bind.execute(
            snapshots.insert().values(
                id=_db_uuid(snapshot_id),
                document_id=_db_uuid(doc_id),
                processing_run_id=_db_uuid(run_id),
                source=canonical["source"],
                source_type=canonical["source_type"],
                title=canonical["title"],
                metadata=canonical["metadata"],
                nodes=canonical["nodes"],
                source_digest=digest,
                source_archive_id=None,
            )
        )
        key = str(doc_id)
        book_id, revision_id = current_revisions.get(key, (None, None))
        bind.execute(
            artifacts.insert().values(
                id=_db_uuid(uuid.uuid4()),
                document_id=_db_uuid(doc_id),
                processing_run_id=_db_uuid(run_id),
                canonical_source_snapshot_id=_db_uuid(snapshot_id),
                book_id=_db_uuid(book_id) if book_id is not None else None,
                book_revision_id=_db_uuid(revision_id) if revision_id is not None else None,
                study_plan_version_id=(
                    _db_uuid(current_plans[key]) if key in current_plans else None
                ),
            )
        )
        bind.execute(
            current_runs.insert().values(
                document_id=_db_uuid(doc_id), processing_run_id=_db_uuid(run_id)
            )
        )
        run_ids[key] = run_id
    return run_ids


def _add_columns(table_name: str, columns: Sequence[sa.Column[Any]]) -> None:
    with op.batch_alter_table(table_name, schema=None) as batch_op:
        for column in columns:
            batch_op.add_column(column)


def _backfill_semantic_ids() -> None:
    tables = (
        "lp_annotations",
        "lp_concepts",
        "lp_concept_relationships",
        "lp_knowledge_graphs",
        "lp_graph_nodes",
        "lp_graph_edges",
    )
    bind = op.get_bind()
    for table_name in tables:
        _add_columns(table_name, [sa.Column("semantic_id", sa.Uuid(), nullable=True)])
        bind.execute(
            sa.text(f"UPDATE {table_name} SET semantic_id = id WHERE semantic_id IS NULL")
        )
        with op.batch_alter_table(table_name, schema=None) as batch_op:
            batch_op.alter_column("semantic_id", existing_type=sa.Uuid(), nullable=False)
            batch_op.create_unique_constraint(
                f"uq_{table_name}_storage_id_run", ["id", "processing_run_id"]
            )
            if table_name == "lp_graph_nodes":
                batch_op.create_unique_constraint(
                    "uq_lp_graph_nodes_graph_storage_id_run",
                    ["graph_id", "id", "processing_run_id"],
                )


def _create_semantic_identity_indexes() -> None:
    for table_name in (
        "lp_annotations",
        "lp_concepts",
        "lp_concept_relationships",
        "lp_knowledge_graphs",
        "lp_graph_nodes",
        "lp_graph_edges",
    ):
        op.create_index(
            f"uq_{table_name}_legacy_semantic_id",
            table_name,
            ["semantic_id"],
            unique=True,
            postgresql_where=sa.text("processing_run_id IS NULL"),
            sqlite_where=sa.text("processing_run_id IS NULL"),
        )
        op.create_index(
            f"uq_{table_name}_run_semantic_id",
            table_name,
            ["processing_run_id", "semantic_id"],
            unique=True,
            postgresql_where=sa.text("processing_run_id IS NOT NULL"),
            sqlite_where=sa.text("processing_run_id IS NOT NULL"),
        )


def _create_lineage_table() -> None:
    op.create_table(
        "lp_learning_unit_lineage",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("relation_type", sa.String(length=16), nullable=False),
        sa.Column("predecessor_identity_id", sa.Uuid(), nullable=True),
        sa.Column("predecessor_unit_version_id", sa.Uuid(), nullable=True),
        sa.Column("successor_identity_id", sa.Uuid(), nullable=True),
        sa.Column("successor_unit_version_id", sa.Uuid(), nullable=True),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("decision_provenance_json", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "relation_type IN ('UNCHANGED','REPLACED','SPLIT','MERGED','REMOVED','CREATED','UNRESOLVED')",
            name="ck_lp_unit_lineage_relation",
        ),
        sa.CheckConstraint(
            "predecessor_identity_id IS NOT NULL OR successor_identity_id IS NOT NULL",
            name="ck_lp_unit_lineage_endpoint",
        ),
        sa.ForeignKeyConstraint(
            ["processing_run_id"],
            ["lp_document_processing_run.id"],
            name="fk_lp_unit_lineage_run",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["predecessor_identity_id"],
            ["lp_learning_unit_identity.id"],
            name="fk_lp_unit_lineage_predecessor_identity",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["successor_identity_id"],
            ["lp_learning_unit_identity.id"],
            name="fk_lp_unit_lineage_successor_identity",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["predecessor_identity_id", "predecessor_unit_version_id"],
            ["lp_learning_units.identity_id", "lp_learning_units.id"],
            name="fk_lp_unit_lineage_predecessor_version_identity",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["successor_identity_id", "successor_unit_version_id"],
            ["lp_learning_units.identity_id", "lp_learning_units.id"],
            name="fk_lp_unit_lineage_successor_version_identity",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lp_learning_unit_lineage_processing_run_id",
        "lp_learning_unit_lineage",
        ["processing_run_id"],
    )


def _create_run_unit_table() -> None:
    op.create_table(
        "lp_document_processing_run_unit",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=False),
        sa.Column("learning_unit_version_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_run_unit_run_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "identity_id"],
            ["lp_learning_unit_identity.document_id", "lp_learning_unit_identity.id"],
            name="fk_lp_run_unit_identity_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["identity_id", "learning_unit_version_id"],
            ["lp_learning_units.identity_id", "lp_learning_units.id"],
            name="fk_lp_run_unit_identity_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["learning_unit_version_id", "processing_run_id"],
            ["lp_learning_units.id", "lp_learning_units.processing_run_id"],
            name="fk_lp_run_unit_version_produced_by_run",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("processing_run_id", "identity_id"),
        sa.UniqueConstraint(
            "processing_run_id",
            "identity_id",
            "learning_unit_version_id",
            name="uq_lp_run_unit_exact_version",
        ),
    )
    op.create_index("ix_lp_run_unit_identity", "lp_document_processing_run_unit", ["identity_id"])
    op.create_index(
        "ix_lp_run_unit_version", "lp_document_processing_run_unit", ["learning_unit_version_id"]
    )
    op.create_index(
        "ix_lp_document_processing_run_unit_document_id",
        "lp_document_processing_run_unit",
        ["document_id"],
    )


def _replace_foreign_keys(table_name: str, replacements: Sequence[dict[str, Any]]) -> None:
    inspector = sa.inspect(op.get_bind())
    current = inspector.get_foreign_keys(table_name)
    resolved: list[tuple[str, dict[str, Any]]] = []
    for replacement in replacements:
        matches = [
            fk
            for fk in current
            if fk.get("constrained_columns") == replacement["old_columns"]
            and fk.get("referred_table") == replacement["old_table"]
            and fk.get("referred_columns") == replacement["old_referred_columns"]
        ]
        if len(matches) != 1:
            raise RuntimeError(
                f"lp013 expected exactly one FK on {table_name} for "
                f"{replacement['old_columns']} -> {replacement['old_table']}; found {len(matches)}"
            )
        old = matches[0]
        name = old.get("name") or (
            f"fk_{table_name}_{replacement['old_columns'][0]}_{replacement['old_table']}"
        )
        resolved.append((name, replacement))
    with op.batch_alter_table(table_name, schema=None, naming_convention=_FK_NAMING) as batch_op:
        for name, _ in resolved:
            batch_op.drop_constraint(name, type_="foreignkey")
        for _, replacement in resolved:
            batch_op.create_foreign_key(
                replacement["name"],
                replacement["new_table"],
                replacement["new_columns"],
                replacement["new_referred_columns"],
                ondelete=replacement.get("ondelete", "RESTRICT"),
            )


def _create_provenance_indexes() -> None:
    indexed_columns = (
        ("lp_document_processing_run", "expected_current_run_id"),
        ("lp_canonical_source_snapshot", "processing_run_id"),
        ("lp_learning_unit_identity", "document_id"),
        ("lp_learning_unit_lineage", "predecessor_identity_id"),
        ("lp_learning_unit_lineage", "predecessor_unit_version_id"),
        ("lp_learning_unit_lineage", "successor_identity_id"),
        ("lp_learning_unit_lineage", "successor_unit_version_id"),
        ("lp_learning_units", "identity_id"),
        ("lp_learning_units", "processing_run_id"),
        ("lp_document_processing_run_artifact", "processing_run_id"),
        ("lp_document_processing_run_artifact", "book_id"),
        ("lp_document_processing_run_artifact", "book_revision_id"),
        ("lp_document_processing_run_artifact", "study_plan_version_id"),
        ("lp_document_process", "document_id"),
        ("lp_document_process", "processing_run_id"),
        ("lp_book_process", "processing_run_id"),
        ("lp_pipeline_logs", "processing_run_id"),
        ("lp_document_images", "processing_run_id"),
        ("lp_document_images", "source_snapshot_id"),
        ("lp_annotations", "processing_run_id"),
        ("lp_concepts", "processing_run_id"),
        ("lp_concept_relationships", "processing_run_id"),
        ("lp_knowledge_graphs", "processing_run_id"),
        ("lp_graph_nodes", "processing_run_id"),
        ("lp_graph_edges", "processing_run_id"),
        ("lp_book_readiness_assessment", "processing_run_id"),
        ("lp_agent_process", "processing_run_id"),
        ("lp_agent_lesson_progress", "processing_run_id"),
        ("lp_agent_lesson_completions", "processing_run_id"),
        ("lp_keywords", "agent_process_id"),
        ("lp_keywords", "processing_run_id"),
        ("lp_summaries", "agent_process_id"),
        ("lp_summaries", "processing_run_id"),
        ("lp_quiz_questions", "agent_process_id"),
        ("lp_quiz_questions", "processing_run_id"),
        ("lp_practice_questions", "agent_process_id"),
        ("lp_practice_questions", "processing_run_id"),
        ("lp_agent_flashcards", "agent_process_id"),
        ("lp_agent_flashcards", "processing_run_id"),
    )
    for table_name, column_name in indexed_columns:
        op.create_index(f"ix_{table_name}_{column_name}", table_name, [column_name])


def _upgrade_existing_tables(run_ids: dict[str, uuid.UUID]) -> None:
    # Preserve the old LearningUnit storage UUID as its logical identity and version ID.
    identity_rows = sa.Table(
        "lp_learning_unit_identity", sa.MetaData(), autoload_with=op.get_bind()
    )
    units = sa.Table("lp_learning_units", sa.MetaData(), autoload_with=op.get_bind())
    bind = op.get_bind()
    unit_rows = list(bind.execute(sa.select(units.c.id, units.c.document_id)))
    for row in unit_rows:
        unit_id = _uuid(row.id)
        document_id = _uuid(row.document_id)
        bind.execute(
            identity_rows.insert().values(id=_db_uuid(unit_id), document_id=_db_uuid(document_id))
        )

    _add_columns(
        "lp_learning_units",
        [
            sa.Column("identity_id", sa.Uuid(), nullable=True),
            sa.Column("processing_run_id", sa.Uuid(), nullable=True),
        ],
    )
    for row in unit_rows:
        uid = _uuid(row.id)
        bind.execute(
            sa.text(
                "UPDATE lp_learning_units SET identity_id=:identity_id, processing_run_id=:run_id WHERE id=:id"
            ),
            {
                "identity_id": _db_uuid(uid),
                "run_id": _db_uuid(run_ids[str(_uuid(row.document_id))]),
                "id": _db_uuid(uid),
            },
        )
    with op.batch_alter_table(
        "lp_learning_units", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.alter_column("identity_id", existing_type=sa.Uuid(), nullable=False)
        batch_op.alter_column("processing_run_id", existing_type=sa.Uuid(), nullable=False)
        batch_op.create_unique_constraint(
            "uq_lp_learning_units_identity_version", ["identity_id", "id"]
        )
        batch_op.create_unique_constraint(
            "uq_lp_learning_units_id_run", ["id", "processing_run_id"]
        )
        batch_op.create_foreign_key(
            "fk_lp_learning_units_identity",
            "lp_learning_unit_identity",
            ["identity_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_learning_units_run_document",
            "lp_document_processing_run",
            ["document_id", "processing_run_id"],
            ["document_id", "id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_learning_units_parent_version_run",
            "lp_learning_units",
            ["parent_id", "processing_run_id"],
            ["id", "processing_run_id"],
            ondelete="RESTRICT",
        )
    _create_lineage_table()
    _create_run_unit_table()
    run_units = sa.Table("lp_document_processing_run_unit", sa.MetaData(), autoload_with=bind)
    for row in unit_rows:
        unit_id = _uuid(row.id)
        bind.execute(
            run_units.insert().values(
                document_id=_db_uuid(row.document_id),
                processing_run_id=_db_uuid(run_ids[str(_uuid(row.document_id))]),
                identity_id=_db_uuid(unit_id),
                learning_unit_version_id=_db_uuid(unit_id),
            )
        )

    # Add run provenance; existing queue/jobs/telemetry stay NULL when provenance is unknown.
    _add_columns(
        "lp_document_process",
        [
            sa.Column("document_id", sa.Uuid(), nullable=True),
            sa.Column("processing_run_id", sa.Uuid(), nullable=True),
        ],
    )
    _add_columns("lp_book_process", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    _add_columns("lp_pipeline_logs", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    _add_columns(
        "lp_document_images",
        [
            sa.Column("processing_run_id", sa.Uuid(), nullable=True),
            sa.Column("source_snapshot_id", sa.Uuid(), nullable=True),
        ],
    )
    _add_columns("lp_annotations", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    _add_columns("lp_concepts", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    _add_columns(
        "lp_concept_relationships", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)]
    )
    _add_columns("lp_knowledge_graphs", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    _add_columns("lp_graph_nodes", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    _add_columns("lp_graph_edges", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    _backfill_semantic_ids()
    _add_columns("lp_agent_process", [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
    for table_name in (
        "lp_agent_lesson_progress",
        "lp_agent_lesson_completions",
        "lp_keywords",
        "lp_summaries",
        "lp_quiz_questions",
        "lp_practice_questions",
        "lp_agent_flashcards",
    ):
        _add_columns(table_name, [sa.Column("processing_run_id", sa.Uuid(), nullable=True)])
        if table_name in {
            "lp_keywords",
            "lp_summaries",
            "lp_quiz_questions",
            "lp_practice_questions",
            "lp_agent_flashcards",
        }:
            _add_columns(table_name, [sa.Column("agent_process_id", sa.Uuid(), nullable=True)])

    # Agent outputs gain process provenance without assigning any old output to a guessed job.
    with op.batch_alter_table(
        "lp_agent_process", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_unique_constraint(
            "uq_lp_agent_process_id_run_revision", ["id", "processing_run_id", "book_revision_id"]
        )
        batch_op.create_unique_constraint(
            "uq_lp_agent_process_id_run", ["id", "processing_run_id"]
        )
        batch_op.create_foreign_key(
            "fk_lp_agent_process_run_document",
            "lp_document_processing_run",
            ["document_id", "processing_run_id"],
            ["document_id", "id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_agent_process_run_readiness_tuple",
            "lp_book_readiness_assessment",
            [
                "processing_run_id",
                "book_revision_id",
                "study_plan_version_id",
                "readiness_assessment_id",
            ],
            ["processing_run_id", "book_revision_id", "study_plan_version_id", "id"],
            ondelete="RESTRICT",
        )
    for table_name in ("lp_agent_lesson_progress", "lp_agent_lesson_completions"):
        with op.batch_alter_table(
            table_name, schema=None, naming_convention=_FK_NAMING
        ) as batch_op:
            batch_op.create_foreign_key(
                f"fk_{table_name}_run",
                "lp_document_processing_run",
                ["processing_run_id"],
                ["id"],
                ondelete="RESTRICT",
            )
            batch_op.create_foreign_key(
                f"fk_{table_name}_process_run_revision",
                "lp_agent_process",
                ["agent_process_id", "processing_run_id", "book_revision_id"],
                ["id", "processing_run_id", "book_revision_id"],
                ondelete="RESTRICT",
            )
    for table_name in (
        "lp_keywords",
        "lp_summaries",
        "lp_quiz_questions",
        "lp_practice_questions",
        "lp_agent_flashcards",
    ):
        with op.batch_alter_table(
            table_name, schema=None, naming_convention=_FK_NAMING
        ) as batch_op:
            batch_op.create_foreign_key(
                f"fk_{table_name}_run",
                "lp_document_processing_run",
                ["processing_run_id"],
                ["id"],
                ondelete="RESTRICT",
            )
            batch_op.create_foreign_key(
                f"fk_{table_name}_process_run_revision",
                "lp_agent_process",
                ["agent_process_id", "processing_run_id", "book_revision_id"],
                ["id", "processing_run_id", "book_revision_id"],
                ondelete="RESTRICT",
            )

    # Run-scoped assessment uniqueness; old NULL-run keys stay independently unique.
    op.drop_index(
        "uq_lp_book_readiness_assessment_plan_key", table_name="lp_book_readiness_assessment"
    )
    op.drop_index(
        "uq_lp_book_readiness_assessment_missing_plan_key",
        table_name="lp_book_readiness_assessment",
    )
    op.create_index(
        "uq_lp_book_readiness_assessment_legacy_plan_key",
        "lp_book_readiness_assessment",
        ["book_revision_id", "study_plan_version_id", "unit_set_digest", "rules_version"],
        unique=True,
        postgresql_where=sa.text(
            "processing_run_id IS NULL AND study_plan_version_id IS NOT NULL"
        ),
        sqlite_where=sa.text("processing_run_id IS NULL AND study_plan_version_id IS NOT NULL"),
    )
    op.create_index(
        "uq_lp_book_readiness_assessment_legacy_missing_plan_key",
        "lp_book_readiness_assessment",
        ["book_revision_id", "unit_set_digest", "rules_version"],
        unique=True,
        postgresql_where=sa.text("processing_run_id IS NULL AND study_plan_version_id IS NULL"),
        sqlite_where=sa.text("processing_run_id IS NULL AND study_plan_version_id IS NULL"),
    )
    op.create_index(
        "uq_lp_book_readiness_assessment_run_plan_key",
        "lp_book_readiness_assessment",
        [
            "processing_run_id",
            "book_revision_id",
            "study_plan_version_id",
            "unit_set_digest",
            "rules_version",
        ],
        unique=True,
        postgresql_where=sa.text(
            "processing_run_id IS NOT NULL AND study_plan_version_id IS NOT NULL"
        ),
        sqlite_where=sa.text(
            "processing_run_id IS NOT NULL AND study_plan_version_id IS NOT NULL"
        ),
    )
    op.create_index(
        "uq_lp_book_readiness_assessment_run_missing_plan_key",
        "lp_book_readiness_assessment",
        ["processing_run_id", "book_revision_id", "unit_set_digest", "rules_version"],
        unique=True,
        postgresql_where=sa.text(
            "processing_run_id IS NOT NULL AND study_plan_version_id IS NULL"
        ),
        sqlite_where=sa.text("processing_run_id IS NOT NULL AND study_plan_version_id IS NULL"),
    )

    # Keep mutable queue rows linked to a run but leave historical attempts unassigned.
    with op.batch_alter_table(
        "lp_document_process", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_check_constraint(
            "ck_lp_document_process_run_document_pair",
            "(processing_run_id IS NULL AND document_id IS NULL) OR (processing_run_id IS NOT NULL AND document_id IS NOT NULL)",
        )
        batch_op.create_foreign_key(
            "fk_lp_document_process_run_document",
            "lp_document_processing_run",
            ["document_id", "processing_run_id"],
            ["document_id", "id"],
            ondelete="RESTRICT",
        )
    with op.batch_alter_table(
        "lp_book_process", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_foreign_key(
            "fk_lp_book_process_run_document",
            "lp_document_processing_run",
            ["document_id", "processing_run_id"],
            ["document_id", "id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index(
            "uq_lp_book_process_run",
            ["processing_run_id"],
            unique=True,
            sqlite_where=sa.text("processing_run_id IS NOT NULL"),
            postgresql_where=sa.text("processing_run_id IS NOT NULL"),
        )
    with op.batch_alter_table(
        "lp_pipeline_logs", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_foreign_key(
            "fk_lp_pipeline_logs_processing_run",
            "lp_document_processing_run",
            ["processing_run_id"],
            ["id"],
            ondelete="RESTRICT",
        )
    with op.batch_alter_table(
        "lp_document_images", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_check_constraint(
            "ck_lp_document_images_run_snapshot_pair",
            "(processing_run_id IS NULL AND source_snapshot_id IS NULL) OR (processing_run_id IS NOT NULL AND source_snapshot_id IS NOT NULL)",
        )
        batch_op.create_foreign_key(
            "fk_lp_document_images_document",
            "lp_documents",
            ["document_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_document_images_run",
            "lp_document_processing_run",
            ["document_id", "processing_run_id"],
            ["document_id", "id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_document_images_snapshot",
            "lp_canonical_source_snapshot",
            ["source_snapshot_id", "processing_run_id", "document_id"],
            ["id", "processing_run_id", "document_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index(
            "uq_lp_document_images_snapshot_node",
            ["source_snapshot_id", "node_id"],
            unique=True,
            sqlite_where=sa.text("source_snapshot_id IS NOT NULL"),
            postgresql_where=sa.text("source_snapshot_id IS NOT NULL"),
        )

    # Documents can no longer be deleted through historical Book/plan/unit/artifact cascades.
    _replace_foreign_keys(
        "lp_books",
        [
            {
                "old_columns": ["document_id"],
                "old_table": "lp_documents",
                "old_referred_columns": ["id"],
                "name": "fk_lp_books_document_retained",
                "new_table": "lp_documents",
                "new_columns": ["document_id"],
                "new_referred_columns": ["id"],
            }
        ],
    )
    _replace_foreign_keys(
        "lp_book_revision",
        [
            {
                "old_columns": ["book_id"],
                "old_table": "lp_books",
                "old_referred_columns": ["id"],
                "name": "fk_lp_book_revision_book_retained",
                "new_table": "lp_books",
                "new_columns": ["book_id"],
                "new_referred_columns": ["id"],
            }
        ],
    )
    _replace_foreign_keys(
        "lp_study_plans",
        [
            {
                "old_columns": ["document_id"],
                "old_table": "lp_documents",
                "old_referred_columns": ["id"],
                "name": "fk_lp_study_plans_document_retained",
                "new_table": "lp_documents",
                "new_columns": ["document_id"],
                "new_referred_columns": ["id"],
            }
        ],
    )
    _replace_foreign_keys(
        "lp_learning_units",
        [
            {
                "old_columns": ["document_id"],
                "old_table": "lp_documents",
                "old_referred_columns": ["id"],
                "name": "fk_lp_learning_units_document_retained",
                "new_table": "lp_documents",
                "new_columns": ["document_id"],
                "new_referred_columns": ["id"],
            },
            {
                "old_columns": ["parent_id"],
                "old_table": "lp_learning_units",
                "old_referred_columns": ["id"],
                "name": "fk_lp_learning_units_parent_version",
                "new_table": "lp_learning_units",
                "new_columns": ["parent_id"],
                "new_referred_columns": ["id"],
            },
        ],
    )
    _replace_foreign_keys(
        "lp_lessons",
        [
            {
                "old_columns": ["study_plan_id"],
                "old_table": "lp_study_plans",
                "old_referred_columns": ["id"],
                "name": "fk_lp_lessons_plan_retained",
                "new_table": "lp_study_plans",
                "new_columns": ["study_plan_id"],
                "new_referred_columns": ["id"],
            },
            {
                "old_columns": ["unit_id"],
                "old_table": "lp_learning_units",
                "old_referred_columns": ["id"],
                "name": "fk_lp_lessons_unit_identity",
                "new_table": "lp_learning_unit_identity",
                "new_columns": ["unit_id"],
                "new_referred_columns": ["id"],
            },
        ],
    )
    for table_name in ("lp_milestones", "lp_checkpoints"):
        _replace_foreign_keys(
            table_name,
            [
                {
                    "old_columns": ["study_plan_id"],
                    "old_table": "lp_study_plans",
                    "old_referred_columns": ["id"],
                    "name": f"fk_{table_name}_plan_retained",
                    "new_table": "lp_study_plans",
                    "new_columns": ["study_plan_id"],
                    "new_referred_columns": ["id"],
                }
            ],
        )
    _replace_foreign_keys(
        "lp_checkpoints",
        [
            {
                "old_columns": ["milestone_id"],
                "old_table": "lp_milestones",
                "old_referred_columns": ["id"],
                "name": "fk_lp_checkpoints_milestone_retained",
                "new_table": "lp_milestones",
                "new_columns": ["milestone_id"],
                "new_referred_columns": ["id"],
            }
        ],
    )
    _replace_foreign_keys(
        "lp_book_learning_unit_mapping",
        [
            {
                "old_columns": ["book_revision_id"],
                "old_table": "lp_book_revision",
                "old_referred_columns": ["id"],
                "name": "fk_lp_book_unit_mapping_revision_retained",
                "new_table": "lp_book_revision",
                "new_columns": ["book_revision_id"],
                "new_referred_columns": ["id"],
            },
            {
                "old_columns": ["learning_unit_id"],
                "old_table": "lp_learning_units",
                "old_referred_columns": ["id"],
                "name": "fk_lp_book_unit_mapping_identity",
                "new_table": "lp_learning_unit_identity",
                "new_columns": ["learning_unit_id"],
                "new_referred_columns": ["id"],
            },
        ],
    )
    _replace_foreign_keys(
        "lp_book_readiness_assessment",
        [
            {
                "old_columns": ["book_revision_id"],
                "old_table": "lp_book_revision",
                "old_referred_columns": ["id"],
                "name": "fk_lp_assessment_revision_retained",
                "new_table": "lp_book_revision",
                "new_columns": ["book_revision_id"],
                "new_referred_columns": ["id"],
            },
            {
                "old_columns": ["study_plan_version_id"],
                "old_table": "lp_study_plans",
                "old_referred_columns": ["id"],
                "name": "fk_lp_assessment_plan_retained",
                "new_table": "lp_study_plans",
                "new_columns": ["study_plan_version_id"],
                "new_referred_columns": ["id"],
            },
        ],
    )

    # Retain versioned Book structure and agent outputs instead of cascading their history away.
    for table_name in (
        "lp_book_structure_node",
        "lp_book_content_block",
        "lp_book_structural_candidate",
        "lp_book_source_disposition",
    ):
        _replace_foreign_keys(
            table_name,
            [
                {
                    "old_columns": ["book_revision_id"],
                    "old_table": "lp_book_revision",
                    "old_referred_columns": ["id"],
                    "name": f"fk_{table_name}_revision_retained",
                    "new_table": "lp_book_revision",
                    "new_columns": ["book_revision_id"],
                    "new_referred_columns": ["id"],
                }
            ],
        )
    for table_name, cols, ref_table, ref_cols, name in (
        (
            "lp_book_structure_node",
            ["book_revision_id", "parent_id"],
            "lp_book_structure_node",
            ["book_revision_id", "id"],
            "fk_lp_book_structure_node_parent_retained",
        ),
        (
            "lp_book_content_reference",
            ["book_revision_id", "structure_node_id"],
            "lp_book_structure_node",
            ["book_revision_id", "id"],
            "fk_lp_content_reference_node_retained",
        ),
        (
            "lp_book_content_reference",
            ["book_revision_id", "content_block_id"],
            "lp_book_content_block",
            ["book_revision_id", "id"],
            "fk_lp_content_reference_block_retained",
        ),
        (
            "lp_book_content_source_lineage",
            ["book_revision_id", "content_block_id"],
            "lp_book_content_block",
            ["book_revision_id", "id"],
            "fk_lp_content_lineage_block_retained",
        ),
        (
            "lp_book_source_disposition_owner",
            ["book_revision_id", "source_disposition_id"],
            "lp_book_source_disposition",
            ["book_revision_id", "id"],
            "fk_lp_disposition_owner_retained",
        ),
        (
            "lp_book_source_disposition_owner",
            ["book_revision_id", "structure_node_id"],
            "lp_book_structure_node",
            ["book_revision_id", "id"],
            "fk_lp_disposition_node_retained",
        ),
        (
            "lp_book_learning_unit_mapping",
            ["book_revision_id", "structure_node_id"],
            "lp_book_structure_node",
            ["book_revision_id", "id"],
            "fk_lp_unit_mapping_node_retained",
        ),
        (
            "lp_book_learning_unit_mapping",
            ["book_revision_id", "content_block_id"],
            "lp_book_content_block",
            ["book_revision_id", "id"],
            "fk_lp_unit_mapping_block_retained",
        ),
    ):
        _replace_foreign_keys(
            table_name,
            [
                {
                    "old_columns": cols,
                    "old_table": ref_table,
                    "old_referred_columns": ref_cols,
                    "name": name,
                    "new_table": ref_table,
                    "new_columns": cols,
                    "new_referred_columns": ref_cols,
                }
            ],
        )

    # Assessment and process rows keep their historical tuple constraints; new rows also pin run.
    _replace_foreign_keys(
        "lp_agent_process",
        [
            {
                "old_columns": [
                    "book_revision_id",
                    "study_plan_version_id",
                    "readiness_assessment_id",
                ],
                "old_table": "lp_book_readiness_assessment",
                "old_referred_columns": ["book_revision_id", "study_plan_version_id", "id"],
                "name": "fk_lp_agent_process_readiness_tuple_retained",
                "new_table": "lp_book_readiness_assessment",
                "new_columns": [
                    "book_revision_id",
                    "study_plan_version_id",
                    "readiness_assessment_id",
                ],
                "new_referred_columns": ["book_revision_id", "study_plan_version_id", "id"],
            }
        ],
    )
    for table_name in ("lp_agent_lesson_progress", "lp_agent_lesson_completions"):
        fk_col = (
            "fk_agent_progress_process_revision"
            if table_name.endswith("progress")
            else "fk_agent_completion_process_revision"
        )
        fk_node = (
            "fk_agent_progress_revision_node"
            if table_name.endswith("progress")
            else "fk_agent_completion_revision_node"
        )
        _replace_foreign_keys(
            table_name,
            [
                {
                    "old_columns": ["agent_process_id", "book_revision_id"],
                    "old_table": "lp_agent_process",
                    "old_referred_columns": ["id", "book_revision_id"],
                    "name": f"{fk_col}_retained",
                    "new_table": "lp_agent_process",
                    "new_columns": ["agent_process_id", "book_revision_id"],
                    "new_referred_columns": ["id", "book_revision_id"],
                },
                {
                    "old_columns": ["book_revision_id", "book_structure_node_key"],
                    "old_table": "lp_book_structure_node",
                    "old_referred_columns": ["book_revision_id", "stable_key"],
                    "name": f"{fk_node}_retained",
                    "new_table": "lp_book_structure_node",
                    "new_columns": ["book_revision_id", "book_structure_node_key"],
                    "new_referred_columns": ["book_revision_id", "stable_key"],
                },
            ],
        )
    for table_name in (
        "lp_keywords",
        "lp_summaries",
        "lp_quiz_questions",
        "lp_practice_questions",
        "lp_agent_flashcards",
    ):
        _replace_foreign_keys(
            table_name,
            [
                {
                    "old_columns": ["book_revision_id", "book_structure_node_key"],
                    "old_table": "lp_book_structure_node",
                    "old_referred_columns": ["book_revision_id", "stable_key"],
                    "name": f"fk_{table_name}_revision_node_retained",
                    "new_table": "lp_book_structure_node",
                    "new_columns": ["book_revision_id", "book_structure_node_key"],
                    "new_referred_columns": ["book_revision_id", "stable_key"],
                }
            ],
        )

    # Keep derived learning artifacts and telemetry attached to their run/document.
    for table_name in (
        "lp_annotations",
        "lp_concepts",
        "lp_concept_relationships",
        "lp_knowledge_graphs",
    ):
        with op.batch_alter_table(
            table_name, schema=None, naming_convention=_FK_NAMING
        ) as batch_op:
            batch_op.create_foreign_key(
                f"fk_{table_name}_processing_run_document",
                "lp_document_processing_run",
                ["document_id", "processing_run_id"],
                ["document_id", "id"],
                ondelete="RESTRICT",
            )
    _replace_foreign_keys(
        "lp_annotations",
        [
            {
                "old_columns": ["document_id"],
                "old_table": "lp_documents",
                "old_referred_columns": ["id"],
                "name": "fk_lp_annotations_document_retained",
                "new_table": "lp_documents",
                "new_columns": ["document_id"],
                "new_referred_columns": ["id"],
            }
        ],
    )
    _replace_foreign_keys(
        "lp_concepts",
        [
            {
                "old_columns": ["document_id"],
                "old_table": "lp_documents",
                "old_referred_columns": ["id"],
                "name": "fk_lp_concepts_document_retained",
                "new_table": "lp_documents",
                "new_columns": ["document_id"],
                "new_referred_columns": ["id"],
            }
        ],
    )
    _replace_foreign_keys(
        "lp_concept_relationships",
        [
            {
                "old_columns": ["document_id"],
                "old_table": "lp_documents",
                "old_referred_columns": ["id"],
                "name": "fk_lp_concept_relationships_document_retained",
                "new_table": "lp_documents",
                "new_columns": ["document_id"],
                "new_referred_columns": ["id"],
            },
            {
                "old_columns": ["source_concept_id"],
                "old_table": "lp_concepts",
                "old_referred_columns": ["id"],
                "name": "fk_lp_concept_relationships_source_retained",
                "new_table": "lp_concepts",
                "new_columns": ["source_concept_id"],
                "new_referred_columns": ["id"],
            },
            {
                "old_columns": ["target_concept_id"],
                "old_table": "lp_concepts",
                "old_referred_columns": ["id"],
                "name": "fk_lp_concept_relationships_target_retained",
                "new_table": "lp_concepts",
                "new_columns": ["target_concept_id"],
                "new_referred_columns": ["id"],
            },
        ],
    )
    _replace_foreign_keys(
        "lp_knowledge_graphs",
        [
            {
                "old_columns": ["document_id"],
                "old_table": "lp_documents",
                "old_referred_columns": ["id"],
                "name": "fk_lp_knowledge_graphs_document_retained",
                "new_table": "lp_documents",
                "new_columns": ["document_id"],
                "new_referred_columns": ["id"],
            }
        ],
    )
    for table_name, columns, ref_table, ref_columns, name in (
        (
            "lp_graph_nodes",
            ["graph_id"],
            "lp_knowledge_graphs",
            ["id"],
            "fk_lp_graph_nodes_graph_retained",
        ),
        (
            "lp_graph_nodes",
            ["unit_id"],
            "lp_learning_units",
            ["id"],
            "fk_lp_graph_nodes_unit_identity",
        ),
        (
            "lp_graph_nodes",
            ["concept_id"],
            "lp_concepts",
            ["id"],
            "fk_lp_graph_nodes_concept_retained",
        ),
        (
            "lp_graph_edges",
            ["graph_id"],
            "lp_knowledge_graphs",
            ["id"],
            "fk_lp_graph_edges_graph_retained",
        ),
        (
            "lp_graph_edges",
            ["source_node_id"],
            "lp_graph_nodes",
            ["id"],
            "fk_lp_graph_edges_source_retained",
        ),
        (
            "lp_graph_edges",
            ["target_node_id"],
            "lp_graph_nodes",
            ["id"],
            "fk_lp_graph_edges_target_retained",
        ),
    ):
        _replace_foreign_keys(
            table_name,
            [
                {
                    "old_columns": columns,
                    "old_table": ref_table,
                    "old_referred_columns": ref_columns,
                    "name": name,
                    "new_table": ref_table,
                    "new_columns": columns,
                    "new_referred_columns": ref_columns,
                }
            ],
        )
    with op.batch_alter_table(
        "lp_concept_relationships", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_foreign_key(
            "fk_lp_concept_relationships_source_run_storage",
            "lp_concepts",
            ["source_concept_id", "processing_run_id"],
            ["id", "processing_run_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_concept_relationships_target_run_storage",
            "lp_concepts",
            ["target_concept_id", "processing_run_id"],
            ["id", "processing_run_id"],
            ondelete="RESTRICT",
        )
    with op.batch_alter_table(
        "lp_graph_nodes", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_foreign_key(
            "fk_lp_graph_nodes_run",
            "lp_document_processing_run",
            ["processing_run_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_nodes_graph_run_storage",
            "lp_knowledge_graphs",
            ["graph_id", "processing_run_id"],
            ["id", "processing_run_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_nodes_run_unit_identity",
            "lp_document_processing_run_unit",
            ["processing_run_id", "unit_id"],
            ["processing_run_id", "identity_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_nodes_concept_run_storage",
            "lp_concepts",
            ["concept_id", "processing_run_id"],
            ["id", "processing_run_id"],
            ondelete="RESTRICT",
        )
    with op.batch_alter_table(
        "lp_graph_edges", schema=None, naming_convention=_FK_NAMING
    ) as batch_op:
        batch_op.create_foreign_key(
            "fk_lp_graph_edges_run",
            "lp_document_processing_run",
            ["processing_run_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_edges_graph_run_storage",
            "lp_knowledge_graphs",
            ["graph_id", "processing_run_id"],
            ["id", "processing_run_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_edges_source_node_run_storage",
            "lp_graph_nodes",
            ["graph_id", "source_node_id", "processing_run_id"],
            ["graph_id", "id", "processing_run_id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_graph_edges_target_node_run_storage",
            "lp_graph_nodes",
            ["graph_id", "target_node_id", "processing_run_id"],
            ["graph_id", "id", "processing_run_id"],
            ondelete="RESTRICT",
        )
    _create_provenance_indexes()
    _create_semantic_identity_indexes()


def upgrade() -> None:
    _assert_preflight()
    health_view_sql = _drop_sqlite_health_view()
    _create_run_tables()
    run_ids = _seed_legacy_runs()
    _upgrade_existing_tables(run_ids)
    if health_view_sql:
        op.execute(sa.text(health_view_sql))


def downgrade() -> None:
    raise RuntimeError(
        "lp013 is forward-only; processing runs and historical artifact selections are retained."
    )
