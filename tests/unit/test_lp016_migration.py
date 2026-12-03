"""Fail-closed preflight and index behavior for LP016."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _migration_module():
    migration_path = (
        Path(__file__).parents[2]
        / "alembic.lp"
        / "versions"
        / "lp016_agent_process_leases_and_active_revision.py"
    )
    spec = importlib.util.spec_from_file_location("lp016_agent_process_migration", migration_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _create_legacy_agent_process_table(connection) -> None:
    connection.exec_driver_sql(
        "CREATE TABLE lp_agent_process ("
        "id VARCHAR(36) PRIMARY KEY, "
        "book_revision_id VARCHAR(36) NOT NULL, "
        "status VARCHAR(16) NOT NULL)"
    )


def test_lp016_adds_lease_state_and_active_revision_index() -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    migration = _migration_module()
    with engine.begin() as connection:
        _create_legacy_agent_process_table(connection)
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()

        inspector = sa.inspect(connection)
        columns = {column["name"] for column in inspector.get_columns("lp_agent_process")}
        assert {"lease_owner_id", "lease_token", "lease_expires_at"}.issubset(columns)
        indexes = {index["name"] for index in inspector.get_indexes("lp_agent_process")}
        assert "uq_lp_agent_process_active_revision" in indexes
        assert "ix_lp_agent_process_processing_lease_expiry" in indexes

        connection.execute(
            sa.text(
                "INSERT INTO lp_agent_process (id, book_revision_id, status) "
                "VALUES ('job-1', 'revision-1', 'pending')"
            )
        )
        with pytest.raises(sa.exc.IntegrityError):
            connection.execute(
                sa.text(
                    "INSERT INTO lp_agent_process (id, book_revision_id, status) "
                    "VALUES ('job-2', 'revision-1', 'pending')"
                )
            )
    engine.dispose()


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([("job-1", "revision-1", "processing")], "legacy processing rows"),
        (
            [
                ("job-1", "revision-1", "pending"),
                ("job-2", "revision-1", "pending"),
            ],
            "duplicate active agent jobs",
        ),
    ],
)
def test_lp016_preflight_fails_closed_without_rewriting_rows(rows, message: str) -> None:
    engine = sa.create_engine("sqlite:///:memory:")
    migration = _migration_module()
    with engine.begin() as connection:
        _create_legacy_agent_process_table(connection)
        connection.execute(
            sa.text(
                "INSERT INTO lp_agent_process (id, book_revision_id, status) "
                "VALUES (:id, :revision_id, :status)"
            ),
            [
                {"id": job_id, "revision_id": revision_id, "status": status}
                for job_id, revision_id, status in rows
            ],
        )
        with (
            Operations.context(MigrationContext.configure(connection)),
            pytest.raises(RuntimeError, match=message),
        ):
            migration.upgrade()

        columns = {
            column["name"] for column in sa.inspect(connection).get_columns("lp_agent_process")
        }
        assert "lease_owner_id" not in columns
        stored_statuses = (
            connection.execute(sa.text("SELECT status FROM lp_agent_process ORDER BY id"))
            .scalars()
            .all()
        )
        assert stored_statuses == sorted(status for _job, _revision, status in rows)
    engine.dispose()
