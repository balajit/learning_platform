"""SQLite migration and FK qualification for LP014 semantic Book edges."""

from __future__ import annotations

import runpy
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.exc import IntegrityError

ROOT = Path(__file__).parents[2]
VERSIONS = ROOT / "alembic.lp" / "versions"
MIGRATION_014 = runpy.run_path(str(VERSIONS / "lp014_book_semantic_relationships.py"))


def _migration_modules(through: str) -> list[dict[str, Any]]:
    modules = [runpy.run_path(str(path)) for path in sorted(VERSIONS.glob("lp*.py"))]
    by_revision = {module["revision"]: module for module in modules}
    ordered: list[dict[str, Any]] = []
    current: str | None = through
    while current is not None:
        module = by_revision[current]
        ordered.append(module)
        current = module["down_revision"]
    return list(reversed(ordered))


def _upgrade_to(connection: sa.Connection, head: str) -> None:
    connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
    connection.exec_driver_sql("CREATE TABLE sections (id INTEGER PRIMARY KEY)")
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        for migration in _migration_modules(head):
            migration["upgrade"]()


def _default_value(column: sa.Column[Any]) -> object:
    name = column.name
    kind = column.type
    if name == "id" or name.endswith("_id"):
        return uuid.uuid4().hex
    if isinstance(kind, sa.JSON):
        return [] if name.endswith("_ids") or name.endswith("_json") else {}
    if isinstance(kind, sa.Boolean):
        return False
    if isinstance(kind, sa.Integer):
        return 0
    if isinstance(kind, sa.Float):
        return 0.5
    if isinstance(kind, sa.DateTime):
        return datetime(2026, 12, 2, tzinfo=timezone.utc)
    if isinstance(kind, sa.String):
        return "a" * 64 if "digest" in name or "fingerprint" in name else "legacy"
    return "legacy"


def _insert(
    connection: sa.Connection,
    table_name: str,
    overrides: dict[str, object] | None = None,
) -> dict[str, object]:
    table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
    values = dict(overrides or {})
    for column in table.columns:
        if column.name not in values and not column.nullable:
            values[column.name] = _default_value(column)
    stored = {
        key: value.hex if isinstance(value, uuid.UUID) else value
        for key, value in values.items()
    }
    connection.execute(table.insert().values(**stored))
    return values


def _semantic_row(
    *,
    revision_id: uuid.UUID,
    book_id: uuid.UUID,
    document_id: uuid.UUID,
    processing_run_id: uuid.UUID,
    edge_key: str,
    concept_semantic_id: uuid.UUID,
    concept_storage_id: uuid.UUID | None,
    relationship_status: str = "accepted",
    target_key: str | None = None,
) -> dict[str, object]:
    resolved_target_key = target_key or f"book/{revision_id.hex}"
    return {
        "id": uuid.uuid4(),
        "book_revision_id": revision_id,
        "book_id": book_id,
        "source_document_id": document_id,
        "processing_run_id": processing_run_id,
        "edge_key": edge_key,
        "relationship_type": "covers_concept",
        "status": relationship_status,
        "confidence": 1.0,
        "book_target_kind": "structure",
        "book_target_key": resolved_target_key,
        "structure_node_key": resolved_target_key,
        "concept_semantic_id": concept_semantic_id,
        "concept_storage_id": concept_storage_id,
        "concept_version_digest": "c" * 64 if concept_storage_id is not None else None,
        "evidence_json": [{"kind": "canonical_source_anchor", "source_node_ids": []}],
        "provenance_json": {"producer": "lp014-test"},
        "findings_json": [],
    }


def test_lp014_migration_preserves_existing_revisions_with_empty_edge_digests() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            _upgrade_to(connection, "lp013")
            document_id = uuid.uuid4()
            book_id = uuid.uuid4()
            revision_id = uuid.uuid4()
            old_fingerprint = "f" * 64
            _insert(connection, "lp_documents", {"id": document_id, "source": "synthetic"})
            _insert(connection, "lp_books", {"id": book_id, "document_id": document_id})
            _insert(
                connection,
                "lp_book_revision",
                {
                    "id": revision_id,
                    "book_id": book_id,
                    "revision_number": 1,
                    "revision_fingerprint": old_fingerprint,
                },
            )

            context = MigrationContext.configure(connection)
            with Operations.context(context):
                MIGRATION_014["upgrade"]()

            revision = connection.execute(
                sa.text(
                    "SELECT revision_fingerprint, semantic_relationship_digest, "
                    "semantic_relationship_binding_digest, semantic_relationship_version "
                    "FROM lp_book_revision WHERE id = :revision_id"
                ),
                {"revision_id": revision_id.hex},
            ).one()
            assert revision.revision_fingerprint == old_fingerprint
            assert revision.semantic_relationship_digest == MIGRATION_014["_EMPTY_EDGE_DIGEST"]
            assert (
                revision.semantic_relationship_binding_digest
                == MIGRATION_014["_EMPTY_EDGE_DIGEST"]
            )
            assert revision.semantic_relationship_version == 0
            assert connection.execute(
                sa.text("SELECT count(*) FROM lp_book_semantic_relationship")
            ).scalar_one() == 0
            with Operations.context(context), pytest.raises(RuntimeError, match="forward-only"):
                MIGRATION_014["downgrade"]()
    finally:
        engine.dispose()


def test_lp014_composite_foreign_keys_reject_cross_revision_and_cross_run_edges() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.connect() as connection:
            with connection.begin():
                _upgrade_to(connection, "lp014")
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
            with connection.begin():
                document_id = uuid.uuid4()
                other_document_id = uuid.uuid4()
                book_id = uuid.uuid4()
                revision_id = uuid.uuid4()
                second_revision_id = uuid.uuid4()
                root_id = uuid.uuid4()
                second_root_id = uuid.uuid4()
                run_id = uuid.uuid4()
                other_run_id = uuid.uuid4()
                concept_semantic_id = uuid.uuid4()
                concept_storage_id = uuid.uuid4()

                _insert(connection, "lp_documents", {"id": document_id, "source": "synthetic"})
                _insert(connection, "lp_documents", {"id": other_document_id, "source": "other"})
                _insert(connection, "lp_books", {"id": book_id, "document_id": document_id})
                for revision_number, current_revision_id in enumerate(
                    (revision_id, second_revision_id), start=1
                ):
                    _insert(
                        connection,
                        "lp_book_revision",
                        {
                            "id": current_revision_id,
                            "book_id": book_id,
                            "revision_number": revision_number,
                            "revision_fingerprint": str(revision_number) * 64,
                            "semantic_relationship_version": 1,
                        },
                    )
                _insert(
                    connection,
                    "lp_document_processing_run",
                    {
                        "id": run_id,
                        "document_id": document_id,
                        "run_sequence": 1,
                        "status": "completed",
                        "provenance_json": {},
                        "detail_json": {},
                    },
                )
                _insert(
                    connection,
                    "lp_document_processing_run",
                    {
                        "id": other_run_id,
                        "document_id": document_id,
                        "run_sequence": 2,
                        "status": "completed",
                        "provenance_json": {},
                        "detail_json": {},
                    },
                )
                unit_identity_id = uuid.uuid4()
                _insert(
                    connection,
                    "lp_learning_unit_identity",
                    {"id": unit_identity_id, "document_id": document_id},
                )
                _insert(
                    connection,
                    "lp_concepts",
                    {
                        "id": concept_storage_id,
                        "semantic_id": concept_semantic_id,
                        "document_id": document_id,
                        "processing_run_id": run_id,
                        "name": "Synthetic concept",
                        "category": "concept",
                        "aliases": [],
                        "source_node_ids": [],
                        "source_unit_ids": [],
                        "metadata": {},
                    },
                )
                for current_revision_id, current_root_id in (
                    (revision_id, root_id),
                    (second_revision_id, second_root_id),
                ):
                    _insert(
                        connection,
                        "lp_book_structure_node",
                        {
                            "id": current_root_id,
                            "book_revision_id": current_revision_id,
                            "parent_id": None,
                            "stable_key": f"book/{current_revision_id.hex}",
                            "node_type": "book",
                            "title": "Book",
                            "order": 0,
                            "source_node_ids": [],
                            "metadata": {},
                        },
                    )

                semantic_table = sa.Table(
                    "lp_book_semantic_relationship", sa.MetaData(), autoload_with=connection
                )
                valid_row = _semantic_row(
                    revision_id=revision_id,
                    book_id=book_id,
                    document_id=document_id,
                    processing_run_id=run_id,
                    edge_key="a" * 64,
                    concept_semantic_id=concept_semantic_id,
                    concept_storage_id=concept_storage_id,
                )
                def insert_semantic(values: dict[str, object]) -> None:
                    stored = {
                        key: value.hex if isinstance(value, uuid.UUID) else value
                        for key, value in values.items()
                    }
                    connection.execute(semantic_table.insert().values(**stored))

                insert_semantic(valid_row)
                insert_semantic(
                    {
                        "id": uuid.uuid4(),
                        "book_revision_id": revision_id,
                        "book_id": book_id,
                        "source_document_id": document_id,
                        "processing_run_id": run_id,
                        "edge_key": "g" * 64,
                        "relationship_type": "supports_objective",
                        "status": "accepted",
                        "confidence": 0.9,
                        "book_target_kind": "structure",
                        "book_target_key": f"book/{revision_id.hex}",
                        "structure_node_key": f"book/{revision_id.hex}",
                        "learning_unit_id": unit_identity_id,
                        "learning_unit_identity_id": unit_identity_id,
                        "objective_text": "Use the concept",
                        "evidence_json": [{"kind": "explicit-objective", "source_node_ids": []}],
                        "provenance_json": {"producer": "lp014-test"},
                        "findings_json": [],
                    }
                )

                def assert_rejected(values: dict[str, object]) -> None:
                    with connection.begin_nested(), pytest.raises(IntegrityError):
                        insert_semantic(values)

                cross_revision = _semantic_row(
                    revision_id=revision_id,
                    book_id=book_id,
                    document_id=document_id,
                    processing_run_id=run_id,
                    edge_key="b" * 64,
                    concept_semantic_id=concept_semantic_id,
                    concept_storage_id=concept_storage_id,
                    target_key=f"book/{second_revision_id.hex}",
                )
                assert_rejected(cross_revision)

                cross_run = _semantic_row(
                    revision_id=second_revision_id,
                    book_id=book_id,
                    document_id=document_id,
                    processing_run_id=other_run_id,
                    edge_key="d" * 64,
                    concept_semantic_id=concept_semantic_id,
                    concept_storage_id=concept_storage_id,
                )
                assert_rejected(cross_run)

                wrong_document = _semantic_row(
                    revision_id=revision_id,
                    book_id=book_id,
                    document_id=other_document_id,
                    processing_run_id=run_id,
                    edge_key="e" * 64,
                    concept_semantic_id=concept_semantic_id,
                    concept_storage_id=concept_storage_id,
                )
                assert_rejected(wrong_document)

                duplicate_edge = {**valid_row, "id": uuid.uuid4()}
                assert_rejected(duplicate_edge)

                unresolved = _semantic_row(
                    revision_id=second_revision_id,
                    book_id=book_id,
                    document_id=document_id,
                    processing_run_id=other_run_id,
                    edge_key="c" * 64,
                    concept_semantic_id=uuid.uuid4(),
                    concept_storage_id=None,
                    relationship_status="unresolved",
                )
                insert_semantic(unresolved)
                assert connection.execute(
                    sa.select(semantic_table.c.status).where(
                        semantic_table.c.edge_key == "c" * 64
                    )
                ).scalar_one() == "unresolved"

                unresolved_unit = {
                    "id": uuid.uuid4(),
                    "book_revision_id": revision_id,
                    "book_id": book_id,
                    "source_document_id": document_id,
                    "processing_run_id": run_id,
                    "edge_key": "f" * 64,
                    "relationship_type": "supports_objective",
                    "status": "unresolved",
                    "book_target_kind": "structure",
                    "book_target_key": "book/missing-source-node",
                    "structure_node_key": None,
                    "content_block_key": None,
                    "learning_unit_id": uuid.uuid4(),
                    "learning_unit_identity_id": None,
                    "objective_text": "Objective with unresolved endpoints",
                    "evidence_json": [],
                    "provenance_json": {"producer": "lp014-test"},
                    "findings_json": [],
                }
                insert_semantic(unresolved_unit)
                assert connection.execute(
                    sa.select(semantic_table.c.learning_unit_identity_id).where(
                        semantic_table.c.edge_key == "f" * 64
                    )
                ).scalar_one() is None
    finally:
        engine.dispose()
