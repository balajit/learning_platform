"""Focused SQLite coverage for the append-only LP processing-run migration."""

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

ROOT = Path(__file__).parents[2]
VERSIONS = ROOT / "alembic.lp" / "versions"
MIGRATION_013 = runpy.run_path(str(VERSIONS / "lp013_append_only_processing_runs.py"))


def _migration_modules(through: str) -> list[dict[str, Any]]:
    modules = [runpy.run_path(str(path)) for path in sorted(VERSIONS.glob("lp*.py"))]
    parent_by_revision = {module["revision"]: module for module in modules}
    ordered: list[dict[str, Any]] = []
    current: str | None = through
    while current is not None:
        module = parent_by_revision[current]
        ordered.append(module)
        current = module["down_revision"]
    return list(reversed(ordered))


def _upgrade_to_lp012(connection: sa.Connection) -> None:
    connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
    connection.exec_driver_sql("CREATE TABLE sections (id INTEGER PRIMARY KEY)")
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        for migration in _migration_modules("lp012"):
            migration["upgrade"]()


def _uuid_value(value: object) -> object:
    return value.hex if isinstance(value, uuid.UUID) else value


def _default_value(column: sa.Column[Any]) -> object:
    name = column.name
    kind = column.type
    if name == "id" or name.endswith("_id"):
        return uuid.uuid4().hex
    if isinstance(kind, sa.JSON):
        return (
            []
            if name.endswith("_ids") or name.endswith("_json") and "diagnostic" not in name
            else {}
        )
    if isinstance(kind, sa.Boolean):
        return False
    if isinstance(kind, sa.Integer):
        return 0
    if isinstance(kind, sa.Float):
        return 0.5
    if isinstance(kind, sa.DateTime):
        return datetime(2026, 1, 1, tzinfo=timezone.utc)
    if isinstance(kind, sa.LargeBinary):
        return b"synthetic-image-bytes"
    if isinstance(kind, sa.String):
        if (
            "digest" in name
            or name.endswith("fingerprint")
            or name in {"revision_fingerprint", "configuration_digest"}
        ):
            return "a" * 64
        return (
            "pending"
            if name
            in {
                "status",
                "assembly_status",
                "structural_status",
                "source_fidelity_status",
                "learning_readiness",
                "publication_status",
            }
            else "legacy"
        )
    return "legacy"


def _insert(
    connection: sa.Connection,
    table_name: str,
    overrides: dict[str, object] | None = None,
) -> dict[str, object]:
    table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
    values = dict(overrides or {})
    for column in table.columns:
        if column.name in values or column.nullable:
            continue
        values[column.name] = _default_value(column)
    stored = {key: _uuid_value(value) for key, value in values.items()}
    connection.execute(table.insert().values(**stored))
    return values


def _seed_history(
    connection: sa.Connection, *, inconsistent_lesson: bool = False
) -> dict[str, uuid.UUID]:
    document_id = uuid.uuid4()
    other_document_id = uuid.uuid4()
    unit_id = uuid.uuid4()
    plan_id = uuid.uuid4()
    old_plan_id = uuid.uuid4()
    book_id = uuid.uuid4()
    revision_id = uuid.uuid4()
    old_revision_id = uuid.uuid4()
    node_id = uuid.uuid4()
    assessment_id = uuid.uuid4()
    job_id = uuid.uuid4()
    document_process_id = uuid.uuid4()
    book_process_id = uuid.uuid4()
    annotation_id = uuid.uuid4()
    concept_id = uuid.uuid4()
    graph_id = uuid.uuid4()
    graph_node_id = uuid.uuid4()
    graph_edge_id = uuid.uuid4()
    output_id = uuid.uuid4()
    progress_id = uuid.uuid4()
    completion_id = uuid.uuid4()

    _insert(
        connection,
        "lp_documents",
        {
            "id": document_id,
            "source": "legacy-source",
            "title": "Legacy document",
            "nodes": [{"id": "source-node"}],
            "metadata": {"archive_id": "unproven"},
        },
    )
    if inconsistent_lesson:
        _insert(
            connection,
            "lp_documents",
            {"id": other_document_id, "source": "other", "title": "Other"},
        )
    _insert(
        connection,
        "lp_learning_units",
        {"id": unit_id, "document_id": document_id, "unit_type": "topic", "title": "Legacy unit"},
    )
    _insert(
        connection,
        "lp_study_plans",
        {
            "id": plan_id,
            "document_id": other_document_id if inconsistent_lesson else document_id,
            "title": "Current plan",
            "is_current": True,
        },
    )
    _insert(
        connection,
        "lp_study_plans",
        {
            "id": old_plan_id,
            "document_id": document_id,
            "title": "Historical plan",
            "is_current": False,
        },
    )
    lesson_id = uuid.uuid4()
    _insert(
        connection,
        "lp_lessons",
        {"id": lesson_id, "study_plan_id": plan_id, "unit_id": unit_id, "title": "Legacy lesson"},
    )

    _insert(
        connection, "lp_books", {"id": book_id, "document_id": document_id, "title": "Legacy book"}
    )
    _insert(
        connection,
        "lp_book_revision",
        {
            "id": revision_id,
            "book_id": book_id,
            "revision_number": 1,
            "revision_fingerprint": "b" * 64,
            "source_digest": "c" * 64,
            "source_archive_id": "legacy-archive",
            "configuration_digest": "d" * 64,
            "learning_unit_mapping_digest": "e" * 64,
            "eligible_learning_unit_ids": [str(unit_id)],
            "canonical_source_node_ids": [],
            "validation_report": {},
            "readiness_diagnostics_json": [],
            "is_current": True,
        },
    )
    _insert(
        connection,
        "lp_book_revision",
        {
            "id": old_revision_id,
            "book_id": book_id,
            "revision_number": 2,
            "revision_fingerprint": "f" * 64,
            "source_digest": "1" * 64,
            "source_archive_id": "older-archive",
            "configuration_digest": "2" * 64,
            "learning_unit_mapping_digest": "3" * 64,
            "eligible_learning_unit_ids": [str(unit_id)],
            "canonical_source_node_ids": [],
            "validation_report": {},
            "readiness_diagnostics_json": [],
            "is_current": False,
        },
    )
    _insert(
        connection,
        "lp_book_structure_node",
        {
            "id": node_id,
            "book_revision_id": revision_id,
            "stable_key": "root",
            "node_type": "root",
            "title": "Book root",
            "order": 0,
            "source_node_ids": [],
            "metadata": {},
        },
    )
    mapping_id = uuid.uuid4()
    _insert(
        connection,
        "lp_book_learning_unit_mapping",
        {
            "id": mapping_id,
            "book_revision_id": revision_id,
            "learning_unit_id": unit_id,
            "structure_node_id": node_id,
            "content_block_id": None,
            "method": "explicit",
            "evidence_json": [],
            "status": "mapped",
            "candidate_alternatives_json": [],
            "findings_json": [],
        },
    )
    _insert(
        connection,
        "lp_book_readiness_assessment",
        {
            "id": assessment_id,
            "book_revision_id": revision_id,
            "study_plan_version_id": plan_id,
            "unit_set_digest": "4" * 64,
            "rules_version": "legacy-rules",
            "assembly_status": "ready",
            "structural_status": "ready",
            "source_fidelity_status": "ready",
            "learning_readiness": "ready",
            "publication_status": "published",
            "validation_report_id": uuid.uuid4(),
            "validation_report": {},
            "readiness_diagnostics_json": [],
        },
    )
    _insert(
        connection,
        "lp_agent_process",
        {
            "id": job_id,
            "document_id": document_id,
            "book_revision_id": revision_id,
            "study_plan_version_id": plan_id,
            "readiness_assessment_id": assessment_id,
            "status": "pending",
        },
    )
    _insert(
        connection,
        "lp_document_process",
        {
            "id": document_process_id,
            "source": "legacy",
            "abs_path": "/legacy/file.pdf",
            "status": "completed",
        },
    )
    _insert(
        connection,
        "lp_book_process",
        {"id": book_process_id, "document_id": document_id, "status": "completed"},
    )
    _insert(
        connection,
        "lp_document_images",
        {
            "id": uuid.uuid4(),
            "document_id": document_id,
            "node_id": uuid.uuid4(),
            "image_format": "PNG",
            "image_data": b"legacy-image-asset",
        },
    )
    _insert(
        connection,
        "lp_annotations",
        {
            "id": annotation_id,
            "document_id": document_id,
            "type": "figure",
            "node_id": uuid.uuid4(),
            "payload": {"keep": True},
        },
    )
    _insert(
        connection,
        "lp_concepts",
        {
            "id": concept_id,
            "document_id": document_id,
            "name": "legacy concept",
            "category": "topic",
        },
    )
    _insert(connection, "lp_knowledge_graphs", {"id": graph_id, "document_id": document_id})
    _insert(
        connection,
        "lp_graph_nodes",
        {
            "id": graph_node_id,
            "graph_id": graph_id,
            "node_type": "unit",
            "unit_id": unit_id,
            "concept_id": concept_id,
        },
    )
    _insert(
        connection,
        "lp_graph_edges",
        {
            "id": graph_edge_id,
            "graph_id": graph_id,
            "source_node_id": graph_node_id,
            "target_node_id": graph_node_id,
            "edge_type": "related",
        },
    )
    _insert(
        connection,
        "lp_keywords",
        {
            "id": output_id,
            "document_id": document_id,
            "book_revision_id": revision_id,
            "book_structure_node_key": "root",
            "term": "legacy",
            "definition": "retained",
        },
    )
    _insert(
        connection,
        "lp_agent_lesson_progress",
        {
            "id": progress_id,
            "agent_process_id": job_id,
            "document_id": document_id,
            "book_revision_id": revision_id,
            "book_structure_node_key": "root",
            "status": "completed",
        },
    )
    _insert(
        connection,
        "lp_agent_lesson_completions",
        {
            "id": completion_id,
            "agent_process_id": job_id,
            "document_id": document_id,
            "book_revision_id": revision_id,
            "book_structure_node_key": "root",
            "agent_type": "keywords",
        },
    )

    return {
        "document_id": document_id,
        "other_document_id": other_document_id,
        "unit_id": unit_id,
        "plan_id": plan_id,
        "old_plan_id": old_plan_id,
        "book_id": book_id,
        "revision_id": revision_id,
        "old_revision_id": old_revision_id,
        "node_id": node_id,
        "assessment_id": assessment_id,
        "job_id": job_id,
        "document_process_id": document_process_id,
        "book_process_id": book_process_id,
        "annotation_id": annotation_id,
        "concept_id": concept_id,
        "graph_id": graph_id,
        "graph_node_id": graph_node_id,
        "graph_edge_id": graph_edge_id,
        "output_id": output_id,
        "progress_id": progress_id,
        "completion_id": completion_id,
        "lesson_id": lesson_id,
        "mapping_id": mapping_id,
    }


def _apply_lp013(connection: sa.Connection) -> None:
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        MIGRATION_013["upgrade"]()


def _scalar(connection: sa.Connection, query: str, *parameters: object) -> object:
    return connection.exec_driver_sql(query, parameters).scalar_one()


def test_lp013_preserves_history_and_seeds_non_authorizing_legacy_baseline() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
            _upgrade_to_lp012(connection)
            ids = _seed_history(connection)
            _apply_lp013(connection)
            connection.commit()

            doc_id = ids["document_id"].hex
            run_id = _scalar(
                connection,
                "SELECT processing_run_id FROM lp_document_current_run WHERE document_id = ?",
                doc_id,
            )
            assert (
                _scalar(
                    connection,
                    "SELECT status FROM lp_document_processing_run WHERE id = ?",
                    run_id,
                )
                == "legacy_snapshot"
            )
            assert (
                _scalar(
                    connection,
                    "SELECT expected_current_run_id FROM lp_document_processing_run WHERE id = ?",
                    run_id,
                )
                is None
            )
            assert (
                _scalar(
                    connection,
                    "SELECT run_sequence FROM lp_document_processing_run WHERE id = ?",
                    run_id,
                )
                == 1
            )

            artifact = connection.exec_driver_sql(
                "SELECT canonical_source_snapshot_id, book_revision_id, study_plan_version_id "
                "FROM lp_document_processing_run_artifact WHERE processing_run_id = ?",
                (run_id,),
            ).one()
            assert artifact.book_revision_id == ids["revision_id"].hex
            assert artifact.study_plan_version_id == ids["plan_id"].hex
            assert (
                len(
                    str(
                        _scalar(
                            connection,
                            "SELECT source_digest FROM lp_canonical_source_snapshot WHERE id = ?",
                            artifact.canonical_source_snapshot_id,
                        )
                    )
                )
                == 64
            )
            assert (
                _scalar(
                    connection,
                    "SELECT count(*) FROM lp_document_processing_run_unit WHERE processing_run_id = ?",
                    run_id,
                )
                == 1
            )
            assert (
                _scalar(
                    connection,
                    "SELECT learning_unit_version_id FROM lp_document_processing_run_unit WHERE processing_run_id = ? AND identity_id = ?",
                    run_id,
                    ids["unit_id"].hex,
                )
                == ids["unit_id"].hex
            )

            unit = connection.exec_driver_sql(
                "SELECT id, identity_id, processing_run_id FROM lp_learning_units WHERE id = ?",
                (ids["unit_id"].hex,),
            ).one()
            assert tuple(unit) == (ids["unit_id"].hex, ids["unit_id"].hex, run_id)
            assert (
                _scalar(
                    connection, "SELECT unit_id FROM lp_lessons WHERE id = ?", ids["lesson_id"].hex
                )
                == ids["unit_id"].hex
            )
            assert (
                _scalar(
                    connection,
                    "SELECT learning_unit_id FROM lp_book_learning_unit_mapping WHERE id = ?",
                    ids["mapping_id"].hex,
                )
                == ids["unit_id"].hex
            )

            assert (
                _scalar(
                    connection,
                    "SELECT is_current FROM lp_study_plans WHERE id = ?",
                    ids["plan_id"].hex,
                )
                == 1
            )
            assert (
                _scalar(
                    connection,
                    "SELECT is_current FROM lp_study_plans WHERE id = ?",
                    ids["old_plan_id"].hex,
                )
                == 0
            )
            assert (
                _scalar(
                    connection,
                    "SELECT id FROM lp_book_revision WHERE id = ?",
                    ids["old_revision_id"].hex,
                )
                == ids["old_revision_id"].hex
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_book_readiness_assessment WHERE id = ?",
                    ids["assessment_id"].hex,
                )
                is None
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_agent_process WHERE id = ?",
                    ids["job_id"].hex,
                )
                is None
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_document_process WHERE id = ?",
                    ids["document_process_id"].hex,
                )
                is None
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_book_process WHERE id = ?",
                    ids["book_process_id"].hex,
                )
                is None
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_keywords WHERE id = ?",
                    ids["output_id"].hex,
                )
                is None
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_agent_lesson_progress WHERE id = ?",
                    ids["progress_id"].hex,
                )
                is None
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_agent_lesson_completions WHERE id = ?",
                    ids["completion_id"].hex,
                )
                is None
            )
            assert _scalar(connection, "SELECT count(*) FROM lp_learning_unit_lineage") == 0

            image = connection.exec_driver_sql(
                "SELECT id, image_data, source_snapshot_id FROM lp_document_images"
            ).one()
            assert image.id
            assert image.image_data == b"legacy-image-asset"
            assert image.source_snapshot_id is None
            assert (
                _scalar(
                    connection,
                    "SELECT count(*) FROM lp_annotations WHERE id = ?",
                    ids["annotation_id"].hex,
                )
                == 1
            )
            assert (
                _scalar(
                    connection,
                    "SELECT count(*) FROM lp_concepts WHERE id = ?",
                    ids["concept_id"].hex,
                )
                == 1
            )
            assert (
                _scalar(
                    connection,
                    "SELECT count(*) FROM lp_graph_edges WHERE id = ?",
                    ids["graph_edge_id"].hex,
                )
                == 1
            )
            for table_name, row_id in (
                ("lp_annotations", ids["annotation_id"]),
                ("lp_concepts", ids["concept_id"]),
                ("lp_knowledge_graphs", ids["graph_id"]),
                ("lp_graph_nodes", ids["graph_node_id"]),
                ("lp_graph_edges", ids["graph_edge_id"]),
            ):
                assert (
                    _scalar(
                        connection,
                        f"SELECT semantic_id FROM {table_name} WHERE id = ?",
                        row_id.hex,
                    )
                    == row_id.hex
                )

            assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
            assessment_fks = sa.inspect(connection).get_foreign_keys(
                "lp_book_readiness_assessment"
            )
            assert any(
                fk["name"] == "fk_lp_assessment_revision_retained"
                and fk["options"].get("ondelete") == "RESTRICT"
                for fk in assessment_fks
            )
            lesson_fks = sa.inspect(connection).get_foreign_keys("lp_lessons")
            identity_fk = next(
                fk for fk in lesson_fks if fk["name"] == "fk_lp_lessons_unit_identity"
            )
            assert identity_fk["referred_table"] == "lp_learning_unit_identity"
            assert identity_fk["options"].get("ondelete") == "RESTRICT"

            # A later run may reuse semantic Book/plan artifacts, but records a
            # fresh immutable unit version for the same logical identity.
            run2_id = uuid.uuid4()
            unit_version2_id = uuid.uuid4()
            snapshot2_id = uuid.uuid4()
            assessment2_id = uuid.uuid4()
            _insert(
                connection,
                "lp_document_processing_run",
                {
                    "id": run2_id,
                    "document_id": ids["document_id"],
                    "run_sequence": 2,
                    "status": "completed",
                    "expected_current_run_id": uuid.UUID(str(run_id)),
                },
            )
            _insert(
                connection,
                "lp_learning_units",
                {
                    "id": unit_version2_id,
                    "document_id": ids["document_id"],
                    "identity_id": ids["unit_id"],
                    "processing_run_id": run2_id,
                    "unit_type": "topic",
                    "title": "Legacy unit",
                },
            )
            _insert(
                connection,
                "lp_canonical_source_snapshot",
                {
                    "id": snapshot2_id,
                    "document_id": ids["document_id"],
                    "processing_run_id": run2_id,
                    "source": "legacy-source",
                    "source_type": "pdf",
                    "title": "Legacy document",
                    "metadata": {"reused": True},
                    "nodes": [{"id": "source-node"}],
                    "source_digest": "5" * 64,
                },
            )
            _insert(
                connection,
                "lp_document_processing_run_unit",
                {
                    "document_id": ids["document_id"],
                    "processing_run_id": run2_id,
                    "identity_id": ids["unit_id"],
                    "learning_unit_version_id": unit_version2_id,
                },
            )
            _insert(
                connection,
                "lp_learning_unit_lineage",
                {
                    "id": uuid.uuid4(),
                    "processing_run_id": run2_id,
                    "relation_type": "UNCHANGED",
                    "predecessor_identity_id": ids["unit_id"],
                    "predecessor_unit_version_id": ids["unit_id"],
                    "successor_identity_id": ids["unit_id"],
                    "successor_unit_version_id": unit_version2_id,
                    "evidence_json": {"anchor": "same-source-node"},
                    "decision_provenance_json": {"decision": "exact-fingerprint-and-anchor"},
                },
            )
            assert (
                _scalar(
                    connection,
                    "SELECT learning_unit_version_id FROM lp_document_processing_run_unit "
                    "WHERE processing_run_id = ? AND identity_id = ?",
                    run2_id.hex,
                    ids["unit_id"].hex,
                )
                == unit_version2_id.hex
            )
            assert (
                _scalar(
                    connection,
                    "SELECT relation_type FROM lp_learning_unit_lineage "
                    "WHERE processing_run_id = ?",
                    run2_id.hex,
                )
                == "UNCHANGED"
            )
            _insert(
                connection,
                "lp_document_processing_run_artifact",
                {
                    "id": uuid.uuid4(),
                    "document_id": ids["document_id"],
                    "processing_run_id": run2_id,
                    "canonical_source_snapshot_id": snapshot2_id,
                    "book_id": ids["book_id"],
                    "book_revision_id": ids["revision_id"],
                    "study_plan_version_id": ids["plan_id"],
                },
            )
            _insert(
                connection,
                "lp_book_readiness_assessment",
                {
                    "id": assessment2_id,
                    "processing_run_id": run2_id,
                    "book_revision_id": ids["revision_id"],
                    "study_plan_version_id": ids["plan_id"],
                    "unit_set_digest": "4" * 64,
                    "rules_version": "legacy-rules",
                    "assembly_status": "ready",
                    "structural_status": "ready",
                    "source_fidelity_status": "ready",
                    "learning_readiness": "ready",
                    "publication_status": "published",
                    "validation_report_id": uuid.uuid4(),
                    "validation_report": {},
                    "readiness_diagnostics_json": [],
                },
            )
            assert (
                _scalar(
                    connection,
                    "SELECT count(*) FROM lp_book_readiness_assessment "
                    "WHERE book_revision_id = ? AND study_plan_version_id = ? "
                    "AND unit_set_digest = ? AND rules_version = ?",
                    ids["revision_id"].hex,
                    ids["plan_id"].hex,
                    "4" * 64,
                    "legacy-rules",
                )
                == 2
            )

            run4_id = uuid.uuid4()
            unit_version4_id = uuid.uuid4()
            snapshot4_id = uuid.uuid4()
            _insert(
                connection,
                "lp_document_processing_run",
                {
                    "id": run4_id,
                    "document_id": ids["document_id"],
                    "run_sequence": 4,
                    "status": "completed",
                    "expected_current_run_id": uuid.UUID(str(run_id)),
                },
            )
            _insert(
                connection,
                "lp_learning_units",
                {
                    "id": unit_version4_id,
                    "document_id": ids["document_id"],
                    "identity_id": ids["unit_id"],
                    "processing_run_id": run4_id,
                    "unit_type": "topic",
                    "title": "Legacy unit",
                },
            )
            _insert(
                connection,
                "lp_canonical_source_snapshot",
                {
                    "id": snapshot4_id,
                    "document_id": ids["document_id"],
                    "processing_run_id": run4_id,
                    "source": "legacy-source",
                    "source_type": "pdf",
                    "title": "Legacy document",
                    "metadata": {"reused": True},
                    "nodes": [{"id": "source-node"}],
                    "source_digest": "6" * 64,
                },
            )
            _insert(
                connection,
                "lp_document_processing_run_unit",
                {
                    "document_id": ids["document_id"],
                    "processing_run_id": run4_id,
                    "identity_id": ids["unit_id"],
                    "learning_unit_version_id": unit_version4_id,
                },
            )
            _insert(
                connection,
                "lp_document_processing_run_artifact",
                {
                    "id": uuid.uuid4(),
                    "document_id": ids["document_id"],
                    "processing_run_id": run4_id,
                    "canonical_source_snapshot_id": snapshot4_id,
                    "book_id": ids["book_id"],
                    "book_revision_id": ids["revision_id"],
                    "study_plan_version_id": ids["plan_id"],
                },
            )
            assert unit_version2_id != unit_version4_id
            assert (
                _scalar(
                    connection,
                    "SELECT identity_id FROM lp_learning_units WHERE id = ?",
                    unit_version2_id.hex,
                )
                == ids["unit_id"].hex
            )
            assert (
                _scalar(
                    connection,
                    "SELECT learning_unit_version_id FROM lp_document_processing_run_unit "
                    "WHERE processing_run_id = ? AND identity_id = ?",
                    run4_id.hex,
                    ids["unit_id"].hex,
                )
                == unit_version4_id.hex
            )
            with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
                _insert(
                    connection,
                    "lp_document_processing_run_unit",
                    {
                        "document_id": ids["document_id"],
                        "processing_run_id": run2_id,
                        "identity_id": ids["unit_id"],
                        "learning_unit_version_id": unit_version4_id,
                    },
                )
            with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
                connection.exec_driver_sql(
                    "UPDATE lp_document_processing_run_unit SET learning_unit_version_id = ? "
                    "WHERE processing_run_id = ? AND identity_id = ?",
                    (unit_version4_id.hex, run2_id.hex, ids["unit_id"].hex),
                )

            reused_semantics = {
                "annotation": uuid.uuid4(),
                "concept": uuid.uuid4(),
                "relationship": uuid.uuid4(),
                "graph": uuid.uuid4(),
                "graph_node": uuid.uuid4(),
                "graph_edge": uuid.uuid4(),
            }
            storage_rows: dict[str, dict[str, dict[str, uuid.UUID]]] = {}
            for run_label, scoped_run in (("run2", run2_id), ("run4", run4_id)):
                annotation_storage_id = uuid.uuid4()
                concept_storage_id = uuid.uuid4()
                relationship_storage_id = uuid.uuid4()
                graph_storage_id = uuid.uuid4()
                graph_node_storage_id = uuid.uuid4()
                graph_edge_storage_id = uuid.uuid4()
                _insert(
                    connection,
                    "lp_annotations",
                    {
                        "id": annotation_storage_id,
                        "semantic_id": reused_semantics["annotation"],
                        "document_id": ids["document_id"],
                        "processing_run_id": scoped_run,
                        "type": "figure",
                        "node_id": uuid.uuid4(),
                    },
                )
                _insert(
                    connection,
                    "lp_concepts",
                    {
                        "id": concept_storage_id,
                        "semantic_id": reused_semantics["concept"],
                        "document_id": ids["document_id"],
                        "processing_run_id": scoped_run,
                        "name": "reused concept",
                        "category": "topic",
                    },
                )
                _insert(
                    connection,
                    "lp_concept_relationships",
                    {
                        "id": relationship_storage_id,
                        "semantic_id": reused_semantics["relationship"],
                        "document_id": ids["document_id"],
                        "processing_run_id": scoped_run,
                        "source_concept_id": concept_storage_id,
                        "target_concept_id": concept_storage_id,
                        "relation_type": "related",
                    },
                )
                _insert(
                    connection,
                    "lp_knowledge_graphs",
                    {
                        "id": graph_storage_id,
                        "semantic_id": reused_semantics["graph"],
                        "document_id": ids["document_id"],
                        "processing_run_id": scoped_run,
                    },
                )
                _insert(
                    connection,
                    "lp_graph_nodes",
                    {
                        "id": graph_node_storage_id,
                        "semantic_id": reused_semantics["graph_node"],
                        "graph_id": graph_storage_id,
                        "processing_run_id": scoped_run,
                        "node_type": "unit",
                        "unit_id": ids["unit_id"],
                        "concept_id": concept_storage_id,
                    },
                )
                _insert(
                    connection,
                    "lp_graph_edges",
                    {
                        "id": graph_edge_storage_id,
                        "semantic_id": reused_semantics["graph_edge"],
                        "graph_id": graph_storage_id,
                        "processing_run_id": scoped_run,
                        "source_node_id": graph_node_storage_id,
                        "target_node_id": graph_node_storage_id,
                        "edge_type": "related",
                    },
                )
                storage_rows[run_label] = {
                    "concept": {"id": concept_storage_id},
                    "relationship": {"id": relationship_storage_id},
                    "graph": {"id": graph_storage_id},
                    "graph_node": {"id": graph_node_storage_id},
                }

            for table_name, semantic_key in (
                ("lp_annotations", "annotation"),
                ("lp_concepts", "concept"),
                ("lp_concept_relationships", "relationship"),
                ("lp_knowledge_graphs", "graph"),
                ("lp_graph_nodes", "graph_node"),
                ("lp_graph_edges", "graph_edge"),
            ):
                assert (
                    _scalar(
                        connection,
                        f"SELECT count(*) FROM {table_name} WHERE semantic_id = ?",
                        reused_semantics[semantic_key].hex,
                    )
                    == 2
                )
                assert (
                    _scalar(
                        connection,
                        f"SELECT count(DISTINCT id) FROM {table_name} WHERE semantic_id = ?",
                        reused_semantics[semantic_key].hex,
                    )
                    == 2
                )
                semantic_indexes = {
                    index["name"]: index
                    for index in sa.inspect(connection).get_indexes(table_name)
                }
                assert semantic_indexes[f"uq_{table_name}_legacy_semantic_id"]["unique"] == 1
                assert semantic_indexes[f"uq_{table_name}_run_semantic_id"]["unique"] == 1

            with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
                _insert(
                    connection,
                    "lp_annotations",
                    {
                        "id": uuid.uuid4(),
                        "semantic_id": reused_semantics["annotation"],
                        "document_id": ids["document_id"],
                        "processing_run_id": run2_id,
                        "type": "figure",
                        "node_id": uuid.uuid4(),
                    },
                )

            with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
                _insert(
                    connection,
                    "lp_concept_relationships",
                    {
                        "id": uuid.uuid4(),
                        "semantic_id": uuid.uuid4(),
                        "document_id": ids["document_id"],
                        "processing_run_id": run2_id,
                        "source_concept_id": storage_rows["run4"]["concept"]["id"],
                        "target_concept_id": storage_rows["run2"]["concept"]["id"],
                        "relation_type": "cross-run-invalid",
                    },
                )
            with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
                _insert(
                    connection,
                    "lp_graph_edges",
                    {
                        "id": uuid.uuid4(),
                        "semantic_id": uuid.uuid4(),
                        "graph_id": storage_rows["run2"]["graph"]["id"],
                        "processing_run_id": run2_id,
                        "source_node_id": storage_rows["run4"]["graph_node"]["id"],
                        "target_node_id": storage_rows["run2"]["graph_node"]["id"],
                        "edge_type": "cross-run-invalid",
                    },
                )
            assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()

            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_document_current_run WHERE document_id = ?",
                    doc_id,
                )
                == run_id
            )

            superseded_id = uuid.uuid4()
            _insert(
                connection,
                "lp_document_processing_run",
                {
                    "id": superseded_id,
                    "document_id": ids["document_id"],
                    "run_sequence": 3,
                    "status": "superseded",
                    "expected_current_run_id": run2_id,
                    "completed_at": datetime(2026, 1, 2, tzinfo=timezone.utc),
                },
            )
            assert (
                _scalar(
                    connection,
                    "SELECT status FROM lp_document_processing_run WHERE id = ?",
                    superseded_id.hex,
                )
                == "superseded"
            )
            assert (
                _scalar(
                    connection,
                    "SELECT processing_run_id FROM lp_document_current_run WHERE document_id = ?",
                    doc_id,
                )
                == run_id
            )

            with pytest.raises(sa.exc.IntegrityError):
                connection.exec_driver_sql("DELETE FROM lp_documents WHERE id = ?", (doc_id,))
            connection.rollback()
    finally:
        engine.dispose()


def test_lp013_preflight_fails_closed_for_cross_document_lesson_unit() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
            _upgrade_to_lp012(connection)
            _seed_history(connection, inconsistent_lesson=True)
            connection.commit()
            table_names_before = set(sa.inspect(connection).get_table_names())
            with pytest.raises(RuntimeError, match="inconsistent lesson/unit document ownership"):
                _apply_lp013(connection)
            assert set(sa.inspect(connection).get_table_names()) == table_names_before
            assert "lp_document_processing_run" not in table_names_before
            assert _scalar(connection, "SELECT count(*) FROM lp_lessons") == 1
    finally:
        engine.dispose()
