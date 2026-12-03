"""SQLite migration and composite-FK qualification for LP015 provenance."""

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


def _insert(
    connection: sa.Connection,
    table_name: str,
    values: dict[str, object],
) -> None:
    table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
    stored_values = dict(values)
    for column in table.columns:
        if column.name in stored_values or column.nullable:
            continue
        if column.name == "id" or column.name.endswith("_id"):
            stored_values[column.name] = uuid.uuid4()
        elif isinstance(column.type, sa.JSON):
            stored_values[column.name] = [] if column.name.endswith("_json") else {}
        elif isinstance(column.type, sa.Boolean):
            stored_values[column.name] = False
        elif isinstance(column.type, sa.Integer):
            stored_values[column.name] = 0
        elif isinstance(column.type, sa.Float):
            stored_values[column.name] = 0.5
        elif isinstance(column.type, sa.DateTime):
            stored_values[column.name] = datetime(2026, 12, 2, tzinfo=timezone.utc)
        elif isinstance(column.type, sa.String):
            stored_values[column.name] = (
                "a" * 64 if "digest" in column.name or "fingerprint" in column.name else "legacy"
            )
        else:
            stored_values[column.name] = "legacy"
    normalized = {
        key: value.hex if isinstance(value, uuid.UUID) else value
        for key, value in stored_values.items()
    }
    connection.execute(table.insert().values(**normalized))


def _seed_document_book_run(
    connection: sa.Connection,
    *,
    document_id: uuid.UUID,
    book_id: uuid.UUID,
    run_id: uuid.UUID,
    run_sequence: int = 1,
) -> None:
    _insert(connection, "lp_documents", {"id": document_id, "source": "synthetic-lp015"})
    _insert(
        connection,
        "lp_books",
        {"id": book_id, "document_id": document_id, "title": "LP015 fixture"},
    )
    _insert(
        connection,
        "lp_document_processing_run",
        {
            "id": run_id,
            "document_id": document_id,
            "run_sequence": run_sequence,
            "status": "completed",
            "provenance_json": {},
            "detail_json": {},
        },
    )


def _seed_snapshot(
    connection: sa.Connection,
    *,
    document_id: uuid.UUID,
    run_id: uuid.UUID,
    snapshot_id: uuid.UUID,
) -> None:
    _insert(
        connection,
        "lp_canonical_source_snapshot",
        {
            "id": snapshot_id,
            "document_id": document_id,
            "processing_run_id": run_id,
            "source": "synthetic-lp015",
            "source_type": None,
            "title": "Snapshot fixture",
            "metadata": {},
            "nodes": [],
            "source_digest": "a" * 64,
            "source_archive_id": None,
        },
    )


def _seed_revision(
    connection: sa.Connection,
    *,
    revision_id: uuid.UUID,
    book_id: uuid.UUID,
    document_id: uuid.UUID,
    run_id: uuid.UUID,
    snapshot_id: uuid.UUID,
    revision_number: int = 1,
) -> None:
    columns = {column["name"] for column in sa.inspect(connection).get_columns("lp_book_revision")}
    values: dict[str, object] = {
        "id": revision_id,
        "book_id": book_id,
        "revision_number": revision_number,
        "revision_fingerprint": str(revision_number) * 64,
    }
    if "source_document_id" in columns:
        values.update(
            source_document_id=document_id,
            processing_run_id=run_id,
            source_snapshot_id=snapshot_id,
            source_snapshot_digest="a" * 64,
            source_provenance_version=1,
            semantic_relationship_version=2,
        )
    _insert(connection, "lp_book_revision", values)


def _legacy_edge_values(
    *,
    revision_id: uuid.UUID,
    book_id: uuid.UUID,
    document_id: uuid.UUID,
    run_id: uuid.UUID,
    edge_key: str,
) -> dict[str, object]:
    return {
        "id": uuid.uuid4(),
        "book_revision_id": revision_id,
        "book_id": book_id,
        "source_document_id": document_id,
        "processing_run_id": run_id,
        "edge_key": edge_key,
        "relationship_type": "supports_objective",
        "status": "unresolved",
        "book_target_kind": "structure",
        "book_target_key": "book/missing-source-target",
        "structure_node_key": None,
        "content_block_key": None,
        "learning_unit_id": uuid.uuid4(),
        "learning_unit_identity_id": None,
        "objective_text": "Synthetic unresolved objective",
        "evidence_json": [{"kind": "legacy-unresolved", "source_node_ids": []}],
        "provenance_json": {"producer": "lp015-test"},
        "findings_json": [],
    }


def test_lp015_preserves_legacy_revisions_and_edges_as_explicitly_unbound() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.connect() as connection:
            with connection.begin():
                _upgrade_to(connection, "lp014")
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
            document_id, book_id, run_id, revision_id = (uuid.uuid4() for _ in range(4))
            old_fingerprint = "f" * 64
            old_semantic_digest = "b" * 64
            old_binding_digest = "c" * 64
            with connection.begin():
                _seed_document_book_run(
                    connection,
                    document_id=document_id,
                    book_id=book_id,
                    run_id=run_id,
                )
                _insert(
                    connection,
                    "lp_book_revision",
                    {
                        "id": revision_id,
                        "book_id": book_id,
                        "revision_number": 1,
                        "revision_fingerprint": old_fingerprint,
                        "semantic_relationship_digest": old_semantic_digest,
                        "semantic_relationship_binding_digest": old_binding_digest,
                        "semantic_relationship_version": 1,
                    },
                )
                _insert(
                    connection,
                    "lp_book_semantic_relationship",
                    _legacy_edge_values(
                        revision_id=revision_id,
                        book_id=book_id,
                        document_id=document_id,
                        run_id=run_id,
                        edge_key="d" * 64,
                    ),
                )

            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
            migration = runpy.run_path(str(VERSIONS / "lp015_book_revision_source_provenance.py"))
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                migration["upgrade"]()

            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
            revision = connection.execute(
                sa.text(
                    "SELECT revision_fingerprint, semantic_relationship_digest, "
                    "semantic_relationship_binding_digest, semantic_relationship_version, "
                    "source_document_id, processing_run_id, source_snapshot_id, "
                    "source_snapshot_digest, source_provenance_version "
                    "FROM lp_book_revision WHERE id = :id"
                ),
                {"id": revision_id.hex},
            ).one()
            edge = connection.execute(
                sa.text(
                    "SELECT processing_run_id, revision_processing_run_id, "
                    "source_provenance_version FROM lp_book_semantic_relationship "
                    "WHERE edge_key = :edge_key"
                ),
                {"edge_key": "d" * 64},
            ).one()

            assert revision.revision_fingerprint == old_fingerprint
            assert revision.semantic_relationship_digest == old_semantic_digest
            assert revision.semantic_relationship_binding_digest == old_binding_digest
            assert revision.semantic_relationship_version == 1
            assert revision.source_document_id is None
            assert revision.processing_run_id is None
            assert revision.source_snapshot_id is None
            assert revision.source_snapshot_digest is None
            assert revision.source_provenance_version == 0
            assert edge.processing_run_id == run_id.hex
            assert edge.revision_processing_run_id is None
            assert edge.source_provenance_version == 0
    finally:
        engine.dispose()


def test_lp015_composite_fks_bind_new_revision_and_edge_to_exact_snapshot_run() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.connect() as connection:
            with connection.begin():
                _upgrade_to(connection, "lp015")
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
            document_id, book_id, run_a, run_b, snapshot_a, snapshot_b, revision_id = (
                uuid.uuid4() for _ in range(7)
            )
            with connection.begin():
                _seed_document_book_run(
                    connection, document_id=document_id, book_id=book_id, run_id=run_a
                )
                _insert(
                    connection,
                    "lp_document_processing_run",
                    {
                        "id": run_b,
                        "document_id": document_id,
                        "run_sequence": 2,
                        "status": "completed",
                        "provenance_json": {},
                        "detail_json": {},
                    },
                )
                _seed_snapshot(
                    connection,
                    document_id=document_id,
                    run_id=run_a,
                    snapshot_id=snapshot_a,
                )
                _seed_snapshot(
                    connection,
                    document_id=document_id,
                    run_id=run_b,
                    snapshot_id=snapshot_b,
                )
                _seed_revision(
                    connection,
                    revision_id=revision_id,
                    book_id=book_id,
                    document_id=document_id,
                    run_id=run_a,
                    snapshot_id=snapshot_a,
                )
                valid_edge = _legacy_edge_values(
                    revision_id=revision_id,
                    book_id=book_id,
                    document_id=document_id,
                    run_id=run_a,
                    edge_key="a" * 64,
                )
                valid_edge.update(
                    revision_processing_run_id=run_a,
                    source_provenance_version=1,
                )
                _insert(connection, "lp_book_semantic_relationship", valid_edge)

                def assert_rejected(values: dict[str, object]) -> None:
                    with connection.begin_nested(), pytest.raises(IntegrityError):
                        _insert(connection, "lp_book_semantic_relationship", values)

                wrong_run_edge = _legacy_edge_values(
                    revision_id=revision_id,
                    book_id=book_id,
                    document_id=document_id,
                    run_id=run_b,
                    edge_key="b" * 64,
                )
                wrong_run_edge.update(
                    revision_processing_run_id=run_b,
                    source_provenance_version=1,
                )
                assert_rejected(wrong_run_edge)

                wrong_run_binding = {**valid_edge, "id": uuid.uuid4(), "edge_key": "c" * 64}
                wrong_run_binding["revision_processing_run_id"] = run_b
                assert_rejected(wrong_run_binding)

                wrong_snapshot_revision = {
                    "id": uuid.uuid4(),
                    "book_id": book_id,
                    "revision_number": 2,
                    "revision_fingerprint": "2" * 64,
                    "source_document_id": document_id,
                    "processing_run_id": run_a,
                    "source_snapshot_id": snapshot_b,
                    "source_snapshot_digest": "a" * 64,
                    "source_provenance_version": 1,
                    "semantic_relationship_version": 2,
                }
                with connection.begin_nested(), pytest.raises(IntegrityError):
                    _insert(connection, "lp_book_revision", wrong_snapshot_revision)

                foreign_document_id, foreign_book_id, foreign_run_id, foreign_snapshot_id = (
                    uuid.uuid4() for _ in range(4)
                )
                _seed_document_book_run(
                    connection,
                    document_id=foreign_document_id,
                    book_id=foreign_book_id,
                    run_id=foreign_run_id,
                )
                _seed_snapshot(
                    connection,
                    document_id=foreign_document_id,
                    run_id=foreign_run_id,
                    snapshot_id=foreign_snapshot_id,
                )
                wrong_document_revision = {
                    **wrong_snapshot_revision,
                    "id": uuid.uuid4(),
                    "book_id": foreign_book_id,
                    "revision_number": 1,
                    "revision_fingerprint": "3" * 64,
                    "processing_run_id": foreign_run_id,
                    "source_snapshot_id": foreign_snapshot_id,
                }
                with connection.begin_nested(), pytest.raises(IntegrityError):
                    _insert(connection, "lp_book_revision", wrong_document_revision)

                foreign_snapshot_revision = {
                    **wrong_snapshot_revision,
                    "id": uuid.uuid4(),
                    "revision_fingerprint": "4" * 64,
                    "source_snapshot_id": foreign_snapshot_id,
                }
                with connection.begin_nested(), pytest.raises(IntegrityError):
                    _insert(connection, "lp_book_revision", foreign_snapshot_revision)
    finally:
        engine.dispose()
