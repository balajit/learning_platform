"""Focused ORM qualification for the revisioned Book persistence schema."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.book_revision import BookRevisionRow


def test_revisioned_book_tables_are_registered_without_retired_authority() -> None:
    expected_tables = {
        "lp_books",
        "lp_book_shelf",
        "lp_book_shelf_documents",
        "lp_book_revision",
        "lp_book_structure_node",
        "lp_book_content_block",
        "lp_book_content_reference",
        "lp_book_content_source_lineage",
        "lp_book_structural_candidate",
        "lp_book_source_disposition",
        "lp_book_source_disposition_owner",
        "lp_book_learning_unit_mapping",
        "lp_book_semantic_relationship",
        "lp_pipeline_logs",
    }
    retired_tables = {
        "lp_book_chapter",
        "lp_book_lesson",
        "lp_book_page",
        "lp_book_item",
        "lp_book_studyplan_integrity",
    }

    assert expected_tables <= set(Base.metadata.tables)
    assert retired_tables.isdisjoint(Base.metadata.tables)


def test_revision_tables_have_revision_scoped_constraints() -> None:
    revision = Base.metadata.tables["lp_book_revision"]
    structure = Base.metadata.tables["lp_book_structure_node"]
    references = Base.metadata.tables["lp_book_content_reference"]
    dispositions = Base.metadata.tables["lp_book_source_disposition"]
    mappings = Base.metadata.tables["lp_book_learning_unit_mapping"]
    candidates = Base.metadata.tables["lp_book_structural_candidate"]

    assert {
        "validation_report",
        "readiness_diagnostics_json",
        "eligible_learning_unit_ids",
        "learning_unit_mapping_digest",
        "semantic_relationship_digest",
        "semantic_relationship_binding_digest",
        "semantic_relationship_version",
        "is_current",
    } <= set(revision.c.keys())
    assert revision.c.eligible_learning_unit_ids.nullable is False
    assert revision.c.learning_unit_mapping_digest.type.length == 64
    assert revision.c.semantic_relationship_digest.type.length == 64
    assert revision.c.semantic_relationship_binding_digest.type.length == 64

    semantic_relationships = Base.metadata.tables["lp_book_semantic_relationship"]
    assert any(
        constraint.name == "ck_lp_book_semantic_relationship_endpoint_matrix"
        for constraint in semantic_relationships.constraints
    )
    assert any(
        constraint.name == "uq_lp_book_semantic_relationship_edge_key"
        for constraint in semantic_relationships.constraints
    )
    concept_fk = next(
        constraint
        for constraint in semantic_relationships.constraints
        if constraint.name == "fk_lp_book_semantic_relationship_concept_version"
    )
    assert [element.parent.name for element in concept_fk.elements] == [
        "concept_storage_id",
        "processing_run_id",
    ]
    assert [element.column.name for element in concept_fk.elements] == ["id", "processing_run_id"]
    assert any(
        constraint.name == "uq_lp_book_revision_current_per_book"
        for constraint in revision.indexes
    )
    assert any(
        constraint.name == "uq_lp_book_structure_node_stable_key"
        for constraint in structure.constraints
    )
    assert any(
        constraint.name == "uq_lp_book_content_reference_order"
        for constraint in references.constraints
    )
    assert any(
        constraint.name == "uq_lp_book_source_disposition_node"
        for constraint in dispositions.constraints
    )
    assert any(
        constraint.name == "ck_lp_book_unit_mapping_one_target"
        for constraint in mappings.constraints
    )
    assert candidates.c.resolved_structure_key.nullable
    assert candidates.c.resolved_structure_key.type.length == 512
    resolved_structure_fk = next(
        constraint
        for constraint in candidates.constraints
        if constraint.name == "fk_lp_book_candidate_resolved_structure_revision"
    )
    assert [element.parent.name for element in resolved_structure_fk.elements] == [
        "book_revision_id",
        "resolved_structure_key",
    ]
    assert [element.column.name for element in resolved_structure_fk.elements] == [
        "book_revision_id",
        "stable_key",
    ]
    assert any(
        index.name == "ix_lp_book_candidate_resolved_structure"
        and [column.name for column in index.columns]
        == ["book_revision_id", "resolved_structure_key"]
        for index in candidates.indexes
    )


def test_metadata_creates_on_sqlite_without_recreating_retired_tables() -> None:
    engine = create_engine("sqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        with engine.connect() as connection:
            table_names = set(
                connection.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).scalars()
            )
        assert "lp_book_revision" in table_names
        assert "lp_book_structure_node" in table_names
        assert "lp_pipeline_logs" in table_names
        assert "lp_book_chapter" not in table_names
        assert "lp_book_studyplan_integrity" not in table_names
    finally:
        engine.dispose()


def test_revision_manifest_learning_unit_inventory_round_trips_on_sqlite() -> None:
    engine = create_engine("sqlite:///:memory:")
    revision_id = uuid4()
    eligible_unit_ids = [str(uuid4()), str(uuid4())]
    mapping_digest = "a" * 64
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(
                BookRevisionRow(
                    id=revision_id,
                    book_id=uuid4(),
                    revision_number=1,
                    revision_fingerprint="b" * 64,
                    source_digest="c" * 64,
                    source_archive_id="test-archive",
                    source_provenance_version=0,
                    domain_schema_version="1",
                    structural_analyzer_version="1",
                    assembler_version="1",
                    mapping_version="1",
                    normalization_version="1",
                    content_transformation_version="1",
                    configuration_digest="d" * 64,
                    eligible_learning_unit_ids_json=eligible_unit_ids,
                    learning_unit_mapping_digest=mapping_digest,
                    canonical_source_node_ids_json=[],
                    validation_report_id=uuid4(),
                    validation_report_json={"status": "not_run"},
                    readiness_diagnostics_json=[],
                )
            )
            session.commit()
            stored = session.get(BookRevisionRow, revision_id)

        assert stored is not None
        assert stored.eligible_learning_unit_ids_json == eligible_unit_ids
        assert stored.learning_unit_mapping_digest == mapping_digest
    finally:
        engine.dispose()


def test_agent_records_require_revision_node_identity_and_have_no_lesson_id() -> None:
    index_names = {
        "lp_agent_lesson_progress": "ix_lp_agent_lesson_progress_revision_node",
        "lp_agent_lesson_completions": "ix_lp_agent_lesson_completions_revision_node",
        "lp_keywords": "ix_lp_keywords_revision_node",
        "lp_summaries": "ix_lp_summaries_revision_node",
        "lp_quiz_questions": "ix_lp_quiz_questions_revision_node",
        "lp_practice_questions": "ix_lp_practice_questions_revision_node",
        "lp_agent_flashcards": "ix_lp_agent_flashcards_revision_node",
    }
    for table_name, index_name in index_names.items():
        table = Base.metadata.tables[table_name]
        assert not table.c.book_revision_id.nullable
        assert not table.c.book_structure_node_key.nullable
        assert "lesson_id" not in table.c
        assert any(index.name == index_name for index in table.indexes)

    job = Base.metadata.tables["lp_agent_process"]
    assert not job.c.book_revision_id.nullable
    assert any(
        fk.target_fullname == "lp_book_revision.id" for fk in job.c.book_revision_id.foreign_keys
    )
