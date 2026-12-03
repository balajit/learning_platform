"""LP persistence migration tests using isolated in-memory SQLite."""

from __future__ import annotations

import runpy
from io import StringIO
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

MIGRATION_PATH = (
    Path(__file__).parents[2] / "alembic.lp" / "versions" / "lp010_book_revisioned_domain.py"
)
MIGRATION = runpy.run_path(str(MIGRATION_PATH))
TRANSITION_TABLES = MIGRATION["_EMPTY_TABLE_PREFLIGHT"]


def _create_preflight_tables(connection: sa.Connection, *, omit: str | None = None) -> None:
    for table_name in TRANSITION_TABLES:
        if table_name != omit:
            connection.exec_driver_sql(f'CREATE TABLE "{table_name}" (id INTEGER PRIMARY KEY)')


def test_lp010_preflight_accepts_all_present_empty_transition_tables() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            _create_preflight_tables(connection)
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                MIGRATION["_assert_transition_tables_empty"]()
    finally:
        engine.dispose()


@pytest.mark.parametrize("table_name", TRANSITION_TABLES)
def test_lp010_upgrade_fails_before_ddl_when_a_transition_table_has_rows(
    table_name: str,
) -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            _create_preflight_tables(connection)
            connection.exec_driver_sql(f'INSERT INTO "{table_name}" (id) VALUES (9)')
            before = set(sa.inspect(connection).get_table_names())
            context = MigrationContext.configure(connection)
            with (
                Operations.context(context),
                pytest.raises(
                    RuntimeError,
                    match=rf"{table_name}=1.*reset or reprocessed.*never migrates them",
                ),
            ):
                MIGRATION["upgrade"]()
            assert set(sa.inspect(connection).get_table_names()) == before
    finally:
        engine.dispose()


def test_lp010_preflight_fails_closed_when_a_transition_table_is_missing() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            _create_preflight_tables(connection, omit="lp_book_item")
            context = MigrationContext.configure(connection)
            with Operations.context(context), pytest.raises(RuntimeError, match="lp_book_item"):
                MIGRATION["_assert_transition_tables_empty"]()
    finally:
        engine.dispose()


def test_current_revision_index_is_unique_and_reflects_on_sqlite() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE lp_books (id CHAR(32) PRIMARY KEY)")
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                MIGRATION["_create_revision_tables"]()
            columns = {
                column["name"]: column
                for column in sa.inspect(connection).get_columns("lp_book_revision")
            }
            assert isinstance(columns["eligible_learning_unit_ids"]["type"], sa.JSON)
            assert not columns["eligible_learning_unit_ids"]["nullable"]
            assert columns["learning_unit_mapping_digest"]["type"].length == 64
            assert not columns["learning_unit_mapping_digest"]["nullable"]
            indexes = sa.inspect(connection).get_indexes("lp_book_revision")
            current_index = next(
                index
                for index in indexes
                if index["name"] == "uq_lp_book_revision_current_per_book"
            )
            assert current_index["unique"] == 1
            index_sql = connection.exec_driver_sql(
                "SELECT sql FROM sqlite_master WHERE type='index' "
                "AND name='uq_lp_book_revision_current_per_book'"
            ).scalar_one()
            assert "where is_current = 1" in index_sql.lower()
    finally:
        engine.dispose()


def test_current_revision_index_uses_equivalent_postgresql_predicate() -> None:
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with Operations.context(context):
        MIGRATION["_create_revision_tables"]()

    statements = output.getvalue().lower()
    assert "create unique index uq_lp_book_revision_current_per_book" in statements
    assert "where is_current is true" in statements
    assert "eligible_learning_unit_ids json not null" in statements
    assert "learning_unit_mapping_digest varchar(64) not null" in statements


def test_lp010_downgrade_fails_closed_as_intentionally_non_reversible() -> None:
    with pytest.raises(RuntimeError, match="intentionally non-reversible"):
        MIGRATION["downgrade"]()


def test_agent_revision_migration_drops_lesson_ids_and_requires_revision_node() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    output_tables = MIGRATION["_AGENT_OUTPUT_TABLES"]
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE lp_book_revision (id CHAR(32) PRIMARY KEY)")
            connection.exec_driver_sql(
                "CREATE TABLE lp_book_structure_node ("
                "id CHAR(32) PRIMARY KEY, book_revision_id CHAR(32) NOT NULL, "
                "stable_key VARCHAR(512) NOT NULL, "
                "UNIQUE (book_revision_id, stable_key))"
            )
            connection.exec_driver_sql(
                "CREATE TABLE lp_agent_process ("
                "id CHAR(32) PRIMARY KEY, document_id CHAR(32) NOT NULL, "
                "document_process_id CHAR(32), status VARCHAR(16) NOT NULL, "
                "retry_count INTEGER NOT NULL, max_retries INTEGER NOT NULL, "
                "error_message TEXT, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
            )
            connection.exec_driver_sql(
                "CREATE TABLE lp_agent_lesson_progress ("
                "id CHAR(32) PRIMARY KEY, agent_process_id CHAR(32) NOT NULL, "
                "document_id CHAR(32) NOT NULL, lesson_id CHAR(32) NOT NULL, "
                "status VARCHAR(16) NOT NULL, missing_agents TEXT, error_message TEXT, "
                "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
            )
            connection.exec_driver_sql(
                "CREATE UNIQUE INDEX uq_agent_lesson_progress "
                "ON lp_agent_lesson_progress (agent_process_id, lesson_id)"
            )
            connection.exec_driver_sql(
                "CREATE TABLE lp_agent_lesson_completions ("
                "id CHAR(32) PRIMARY KEY, agent_process_id CHAR(32) NOT NULL, "
                "document_id CHAR(32) NOT NULL, lesson_id CHAR(32) NOT NULL, "
                "agent_type VARCHAR(32) NOT NULL, ran_at DATETIME NOT NULL)"
            )
            connection.exec_driver_sql(
                "CREATE UNIQUE INDEX uq_agent_lesson_completion "
                "ON lp_agent_lesson_completions (agent_process_id, lesson_id, agent_type)"
            )
            for table_name in output_tables:
                connection.exec_driver_sql(
                    f'CREATE TABLE "{table_name}" ('
                    "id CHAR(32) PRIMARY KEY, document_id CHAR(32) NOT NULL, "
                    "lesson_id CHAR(32) NOT NULL)"
                )
                connection.exec_driver_sql(
                    f'CREATE INDEX "ix_{table_name}_lesson_id" ON "{table_name}" (lesson_id)'
                )

            context = MigrationContext.configure(connection)
            with Operations.context(context):
                MIGRATION["_add_agent_revision_scope"]()

            inspector = sa.inspect(connection)
            associated_tables = (
                "lp_agent_lesson_progress",
                "lp_agent_lesson_completions",
                *output_tables,
            )
            process_columns = {
                column["name"]: column for column in inspector.get_columns("lp_agent_process")
            }
            assert not process_columns["book_revision_id"]["nullable"]
            for table_name in associated_tables:
                columns = {column["name"]: column for column in inspector.get_columns(table_name)}
                assert "lesson_id" not in columns
                assert not columns["book_revision_id"]["nullable"]
                assert not columns["book_structure_node_key"]["nullable"]
                assert not any(
                    index["name"].endswith("lesson_id")
                    or index["name"] in {"uq_agent_lesson_progress", "uq_agent_lesson_completion"}
                    for index in inspector.get_indexes(table_name)
                )
    finally:
        engine.dispose()


def _ordered_lp_migrations() -> list[dict[str, object]]:
    versions_directory = Path(__file__).parents[2] / "alembic.lp" / "versions"
    migrations = [runpy.run_path(str(path)) for path in sorted(versions_directory.glob("lp*.py"))]
    by_revision = {migration["revision"]: migration for migration in migrations}
    assert len(by_revision) == len(migrations)
    parent_revisions = {
        migration["down_revision"]
        for migration in migrations
        if migration["down_revision"] is not None
    }
    heads = set(by_revision) - parent_revisions
    assert heads == {"lp016"}

    descending: list[dict[str, object]] = []
    current: str | None = "lp016"
    while current is not None:
        migration = by_revision[current]
        descending.append(migration)
        current = migration["down_revision"]
    assert len(descending) == len(migrations)
    return list(reversed(descending))


def test_full_lp_chain_upgrades_fresh_sqlite_schema_with_core_parent_stubs() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("CREATE TABLE sections (id INTEGER PRIMARY KEY)")

            context = MigrationContext.configure(connection)
            with Operations.context(context):
                for migration in _ordered_lp_migrations():
                    migration["upgrade"]()

            inspector = sa.inspect(connection)
            tables = set(inspector.get_table_names())
            assert {
                "lp_books",
                "lp_book_shelf",
                "lp_book_shelf_documents",
                "lp_documents",
                "lp_learning_units",
                "lp_pipeline_logs",
                "lp_book_revision",
                "lp_book_structure_node",
                "lp_book_structural_candidate",
                "lp_book_readiness_assessment",
            } <= tables
            assert {
                "lp_book_chapter",
                "lp_book_lesson",
                "lp_book_page",
                "lp_book_item",
                "lp_book_studyplan_integrity",
            }.isdisjoint(tables)

            revision_columns = {
                column["name"]: column for column in inspector.get_columns("lp_book_revision")
            }
            assert isinstance(revision_columns["eligible_learning_unit_ids"]["type"], sa.JSON)
            assert not revision_columns["eligible_learning_unit_ids"]["nullable"]
            assert revision_columns["learning_unit_mapping_digest"]["type"].length == 64
            assert not revision_columns["learning_unit_mapping_digest"]["nullable"]

            candidate_columns = {
                column["name"]: column
                for column in inspector.get_columns("lp_book_structural_candidate")
            }
            assert candidate_columns["resolved_structure_key"]["type"].length == 512
            assert candidate_columns["resolved_structure_key"]["nullable"]
            candidate_fks = inspector.get_foreign_keys("lp_book_structural_candidate")
            resolved_fk = next(
                fk
                for fk in candidate_fks
                if fk["name"] == "fk_lp_book_candidate_resolved_structure_revision"
            )
            assert resolved_fk["constrained_columns"] == [
                "book_revision_id",
                "resolved_structure_key",
            ]
            assert resolved_fk["referred_table"] == "lp_book_structure_node"
            assert resolved_fk["referred_columns"] == ["book_revision_id", "stable_key"]
            candidate_index = next(
                index
                for index in inspector.get_indexes("lp_book_structural_candidate")
                if index["name"] == "ix_lp_book_candidate_resolved_structure"
            )
            assert candidate_index["column_names"] == [
                "book_revision_id",
                "resolved_structure_key",
            ]

            current_index = next(
                index
                for index in inspector.get_indexes("lp_book_revision")
                if index["name"] == "uq_lp_book_revision_current_per_book"
            )
            assert current_index["unique"] == 1
            current_index_sql = connection.exec_driver_sql(
                "SELECT sql FROM sqlite_master WHERE type='index' "
                "AND name='uq_lp_book_revision_current_per_book'"
            ).scalar_one()
            assert "where is_current = 1" in current_index_sql.lower()

            study_plan_columns = {
                column["name"]: column for column in inspector.get_columns("lp_study_plans")
            }
            assert not study_plan_columns["is_current"]["nullable"]
            study_plan_current_index = next(
                index
                for index in inspector.get_indexes("lp_study_plans")
                if index["name"] == "uq_lp_study_plans_current_per_document"
            )
            assert study_plan_current_index["unique"] == 1
            assert study_plan_current_index["column_names"] == ["document_id"]

            assessment_columns = {
                column["name"]: column
                for column in inspector.get_columns("lp_book_readiness_assessment")
            }
            assert assessment_columns["unit_set_digest"]["type"].length == 64
            assert assessment_columns["study_plan_version_id"]["nullable"]
            assessment_indexes = {
                index["name"]: index
                for index in inspector.get_indexes("lp_book_readiness_assessment")
            }
            assert (
                assessment_indexes["uq_lp_book_readiness_assessment_legacy_plan_key"]["unique"]
                == 1
            )
            assert (
                assessment_indexes["uq_lp_book_readiness_assessment_legacy_missing_plan_key"][
                    "unique"
                ]
                == 1
            )

            process_columns = {
                column["name"]: column for column in inspector.get_columns("lp_agent_process")
            }
            assert not process_columns["book_revision_id"]["nullable"]
            assert not process_columns["study_plan_version_id"]["nullable"]
            assert not process_columns["readiness_assessment_id"]["nullable"]
            assert "lesson_id" not in process_columns
            process_fks = inspector.get_foreign_keys("lp_agent_process")
            assessment_fk = next(
                fk
                for fk in process_fks
                if fk["name"] == "fk_lp_agent_process_readiness_tuple_retained"
            )
            assert assessment_fk["constrained_columns"] == [
                "book_revision_id",
                "study_plan_version_id",
                "readiness_assessment_id",
            ]
            assert assessment_fk["referred_table"] == "lp_book_readiness_assessment"
            assert assessment_fk["referred_columns"] == [
                "book_revision_id",
                "study_plan_version_id",
                "id",
            ]
            for table_name in (
                "lp_agent_lesson_progress",
                "lp_agent_lesson_completions",
                *MIGRATION["_AGENT_OUTPUT_TABLES"],
            ):
                columns = {column["name"]: column for column in inspector.get_columns(table_name)}
                assert "lesson_id" not in columns
                assert not columns["book_revision_id"]["nullable"]
                assert not columns["book_structure_node_key"]["nullable"]
    finally:
        engine.dispose()


def test_lp011_preserves_existing_candidate_rows_without_resolved_key_backfill() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    migration_path = (
        Path(__file__).parents[2]
        / "alembic.lp"
        / "versions"
        / "lp011_candidate_resolved_structure.py"
    )
    migration = runpy.run_path(str(migration_path))
    revision_id = "revision-1"
    candidate_id = "candidate-1"
    stable_key = "book:root"
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.exec_driver_sql(
                "CREATE TABLE lp_book_revision (id VARCHAR(64) PRIMARY KEY)"
            )
            connection.exec_driver_sql(
                "CREATE TABLE lp_book_structure_node ("
                "id VARCHAR(64) PRIMARY KEY, book_revision_id VARCHAR(64) NOT NULL, "
                "stable_key VARCHAR(512) NOT NULL, "
                "UNIQUE (book_revision_id, stable_key), "
                "FOREIGN KEY (book_revision_id) REFERENCES lp_book_revision(id))"
            )
            connection.exec_driver_sql(
                "CREATE TABLE lp_book_structural_candidate ("
                "id VARCHAR(64) PRIMARY KEY, book_revision_id VARCHAR(64) NOT NULL, "
                "candidate_key VARCHAR(512) NOT NULL, "
                "UNIQUE (book_revision_id, candidate_key))"
            )
            connection.exec_driver_sql(
                "INSERT INTO lp_book_revision (id) VALUES (?)", (revision_id,)
            )
            connection.exec_driver_sql(
                "INSERT INTO lp_book_structure_node (id, book_revision_id, stable_key) "
                "VALUES (?, ?, ?)",
                ("node-1", revision_id, stable_key),
            )
            connection.exec_driver_sql(
                "INSERT INTO lp_book_structural_candidate (id, book_revision_id, candidate_key) "
                "VALUES (?, ?, ?)",
                (candidate_id, revision_id, "candidate:1"),
            )

            context = MigrationContext.configure(connection)
            with Operations.context(context):
                migration["upgrade"]()

            assert (
                connection.exec_driver_sql(
                    "SELECT resolved_structure_key FROM lp_book_structural_candidate WHERE id = ?",
                    (candidate_id,),
                ).scalar_one()
                is None
            )
            connection.exec_driver_sql(
                "UPDATE lp_book_structural_candidate SET resolved_structure_key = ? WHERE id = ?",
                (stable_key, candidate_id),
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT resolved_structure_key FROM lp_book_structural_candidate WHERE id = ?",
                    (candidate_id,),
                ).scalar_one()
                == stable_key
            )
    finally:
        engine.dispose()


def test_lp012_preflight_refuses_agent_rows_without_pinned_readiness_identity() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    migration_path = (
        Path(__file__).parents[2]
        / "alembic.lp"
        / "versions"
        / "lp012_study_plan_readiness_assessments.py"
    )
    migration = runpy.run_path(str(migration_path))
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE lp_agent_process (id VARCHAR(64) PRIMARY KEY)"
            )
            connection.exec_driver_sql("INSERT INTO lp_agent_process (id) VALUES ('legacy-job')")
            context = MigrationContext.configure(connection)
            with (
                Operations.context(context),
                pytest.raises(
                    RuntimeError,
                    match="lp_agent_process contains 1 row.*never backfills or redirects jobs",
                ),
            ):
                migration["_assert_agent_process_rows_empty"]()
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM lp_agent_process").scalar_one()
                == 1
            )
    finally:
        engine.dispose()


def test_lp012_backfills_child_domain_ids_and_scopes_uniqueness_to_plan_version() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    migration_path = (
        Path(__file__).parents[2]
        / "alembic.lp"
        / "versions"
        / "lp012_study_plan_readiness_assessments.py"
    )
    migration = runpy.run_path(str(migration_path))
    child_tables = {
        "lp_lessons": "uq_lp_lessons_plan_item",
        "lp_milestones": "uq_lp_milestones_plan_item",
        "lp_checkpoints": "uq_lp_checkpoints_plan_item",
    }
    try:
        with engine.begin() as connection:
            for table_name in child_tables:
                connection.exec_driver_sql(
                    f"CREATE TABLE {table_name} (id VARCHAR(64) PRIMARY KEY, "
                    "study_plan_id VARCHAR(64) NOT NULL)"
                )
                connection.exec_driver_sql(
                    f"INSERT INTO {table_name} (id, study_plan_id) VALUES "
                    "('shared-child-id', 'plan-1'), ('shared-child-id-v2', 'plan-2')"
                )

            context = MigrationContext.configure(connection)
            with Operations.context(context):
                for table_name, constraint_name in child_tables.items():
                    migration["_add_plan_item_identity"](table_name, constraint_name)

            for table_name, constraint_name in child_tables.items():
                rows = connection.exec_driver_sql(
                    f"SELECT study_plan_id, plan_item_id FROM {table_name} ORDER BY study_plan_id"
                ).all()
                assert rows == [("plan-1", "shared-child-id"), ("plan-2", "shared-child-id-v2")]
                constraints = {
                    item["name"]
                    for item in sa.inspect(connection).get_unique_constraints(table_name)
                }
                assert constraint_name in constraints
                connection.exec_driver_sql(
                    f"INSERT INTO {table_name} (id, study_plan_id, plan_item_id) "
                    "VALUES ('new-storage-id', 'plan-3', 'shared-child-id')"
                )
    finally:
        engine.dispose()
