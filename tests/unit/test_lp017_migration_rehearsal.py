"""SQLite migration rehearsal through lp032 (Resource processing identity).

Runs the real Alembic chain on a disposable SQLite file: upgrade to the
parent revision, seed legacy rows, upgrade through the current head, downgrade, and
re-upgrade — asserting object creation/removal and legacy-row preservation
at each step. PostgreSQL lp032 execution evidence is recorded in
docs/chatgpt/validation/learning_resource_phaseB_b4_qualification.md;
this test guards operation ordering and downgrade completeness in CI.
"""

import os
import subprocess
import uuid
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).parents[2]
ALEMBIC = [
    "alembic",
    "-c",
    str(ROOT / "alembic.lp.ini"),
]


def _run(*args, database_url):
    env = dict(os.environ, DATABASE_URL=database_url)
    completed = subprocess.run(
        [*ALEMBIC, *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert completed.returncode == 0, (
        f"alembic {' '.join(args)} failed:\n{completed.stdout}\n{completed.stderr}"
    )
    return completed


def _create_host_stubs(engine):
    """The LP chain assumes host-schema tables (pre-existing lp001/lp013
    property, unrelated to Phase 1): FK targets and preflight integrity
    checks reference users/sections, which do not exist in a bare test DB."""
    from sqlalchemy.orm import Session

    with Session(engine) as session:
        session.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        session.execute(text("CREATE TABLE sections (id INTEGER PRIMARY KEY)"))
        session.commit()


def _seed_legacy(engine):
    """Insert legacy rows with raw lp013-era SQL: the ORM models already carry
    the lp017 columns, so ORM inserts would reference nonexistent columns.
    Timestamps are supplied explicitly because the baseline migrations use
    PG-style server_default=text("now()"), which SQLite cannot evaluate."""
    from datetime import datetime

    from sqlalchemy.orm import Session

    now = datetime.now().isoformat()
    course_owned, course_orphan = uuid.uuid4(), uuid.uuid4()
    doc_owned, doc_legacy = uuid.uuid4(), uuid.uuid4()
    run_id, snapshot_id, artifact_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    with Session(engine) as session:
        session.execute(
            text(
                "INSERT INTO lp_courses (id, title, description, number_of_credits,"
                " difficulty, status, owner_id, created_at)"
                " VALUES (:id, :title, :description, 3, 'beginner', 'COMING_SOON',"
                " :owner, :now)"
            ),
            [
                {
                    "id": course_owned.hex,
                    "title": "Mechanics",
                    "description": "d",
                    "owner": 42,
                    "now": now,
                },
                {
                    "id": course_orphan.hex,
                    "title": "Orphan",
                    "description": "d",
                    "owner": None,
                    "now": now,
                },
            ],
        )
        session.execute(
            text(
                "INSERT INTO lp_documents (id, source, title, owner_sub, created_at)"
                " VALUES (:id, :source, :title, :owner, :now)"
            ),
            [
                {
                    "id": doc_owned.hex,
                    "source": "s1",
                    "title": "Owned Doc",
                    "owner": "owner1",
                    "now": now,
                },
                {
                    "id": doc_legacy.hex,
                    "source": "s2",
                    "title": "Legacy Doc",
                    "owner": None,
                    "now": now,
                },
            ],
        )
        session.execute(
            text(
                "INSERT INTO lp_document_processing_run (id, document_id,"
                " run_sequence, status, provenance_json, detail_json, created_at)"
                " VALUES (:id, :doc, 1, 'published', '{}', '{}', :now)"
            ),
            {"id": run_id.hex, "doc": doc_owned.hex, "now": now},
        )
        session.execute(
            text(
                "INSERT INTO lp_canonical_source_snapshot (id, document_id,"
                " processing_run_id, source, title, source_digest, created_at)"
                " VALUES (:id, :doc, :run, 's', 't', 'd', :now)"
            ),
            {"id": snapshot_id.hex, "doc": doc_owned.hex, "run": run_id.hex, "now": now},
        )
        session.execute(
            text(
                "INSERT INTO lp_document_current_run (document_id, processing_run_id,"
                " published_at) VALUES (:doc, :run, :now)"
            ),
            {"doc": doc_owned.hex, "run": run_id.hex, "now": now},
        )
        session.execute(
            text(
                "INSERT INTO lp_document_processing_run_artifact (id, document_id,"
                " processing_run_id, canonical_source_snapshot_id, selected_at)"
                " VALUES (:id, :doc, :run, :snap, :now)"
            ),
            {
                "id": artifact_id.hex,
                "doc": doc_owned.hex,
                "run": run_id.hex,
                "snap": snapshot_id.hex,
                "now": now,
            },
        )
        session.commit()
    return {
        "courses": (course_owned, course_orphan),
        "documents": (doc_owned, doc_legacy),
        "run": run_id,
        "snapshot": snapshot_id,
        "artifact": artifact_id,
    }


def _row_tuples(connection, sql):
    return [tuple(row) for row in connection.execute(text(sql))]


def _seed_legacy_document_process(engine, ids):
    """Seed a pre-lp032 generic queue row whose nullable Resource fields must survive."""
    from datetime import datetime

    from sqlalchemy.orm import Session

    process_id = uuid.uuid4()
    now = datetime.now().isoformat()
    with Session(engine) as session:
        session.execute(
            text(
                "INSERT INTO lp_document_process "
                "(id, document_id, processing_run_id, source, abs_path, status, "
                "run_mode, run_agents, retry_count, max_retries, created_at, updated_at) "
                "VALUES (:id, :document_id, :run_id, 's1', 's1', 'pending', "
                "'default', 0, 0, 3, :now, :now)"
            ),
            {
                "id": process_id.hex,
                "document_id": ids["documents"][0].hex,
                "run_id": ids["run"].hex,
                "now": now,
            },
        )
        session.commit()
    return process_id


def _assert_seeded_authorization_catalog(connection):
    assert connection.execute(text("SELECT count(*) FROM lp_permission")).scalar() == 15
    assert connection.execute(text("SELECT count(*) FROM lp_role")).scalar() == 2
    assert connection.execute(text("SELECT count(*) FROM lp_role_permission")).scalar() == 27
    assert connection.execute(text("SELECT count(*) FROM lp_group_role_assignment")).scalar() == 0
    assert connection.execute(text("SELECT count(*) FROM lp_member_role_assignment")).scalar() == 0
    instructor_permissions = {
        row[0]
        for row in connection.execute(
            text("SELECT permission_key FROM lp_role_permission WHERE role_key = 'instructor'")
        )
    }
    assert instructor_permissions == {
        "course.view",
        "course.create",
        "course.update",
        "course.manage_resources",
        "learning_resource.create",
        "learning_resource.view",
        "learning_resource.update",
        "learning_resource.attach_to_course",
        "document.upload",
        "document.process",
        "document.reprocess",
        "learning_resource.publish",
    }
    assert instructor_permissions.isdisjoint(
        {
            "organization.manage_members",
            "organization.manage_groups",
            "organization.manage_roles",
        }
    )


def _assert_legacy_graph(connection, ids):
    course_owned, course_orphan = ids["courses"]
    doc_owned, doc_legacy = ids["documents"]
    assert _row_tuples(
        connection,
        "SELECT id, title FROM lp_courses ORDER BY title",
    ) == [
        (course_owned.hex, "Mechanics"),
        (course_orphan.hex, "Orphan"),
    ]
    assert _row_tuples(
        connection,
        "SELECT id, source, title, owner_sub FROM lp_documents ORDER BY title",
    ) == [
        (doc_legacy.hex, "s2", "Legacy Doc", None),
        (doc_owned.hex, "s1", "Owned Doc", "owner1"),
    ]
    run_hex, snap_hex = ids["run"].hex, ids["snapshot"].hex
    assert _row_tuples(
        connection,
        "SELECT id, document_id, run_sequence, status FROM lp_document_processing_run",
    ) == [(run_hex, doc_owned.hex, 1, "published")]
    assert _row_tuples(
        connection,
        "SELECT id, document_id, processing_run_id, source_digest"
        " FROM lp_canonical_source_snapshot",
    ) == [(snap_hex, doc_owned.hex, run_hex, "d")]
    assert _row_tuples(
        connection,
        "SELECT document_id, processing_run_id FROM lp_document_current_run",
    ) == [(doc_owned.hex, run_hex)]
    assert _row_tuples(
        connection,
        "SELECT id, document_id, processing_run_id,"
        " canonical_source_snapshot_id"
        " FROM lp_document_processing_run_artifact",
    ) == [(ids["artifact"].hex, doc_owned.hex, run_hex, snap_hex)]


def _seed_legacy_resource_association(engine, ids):
    """Seed Phase 1 Resource/association rows before the organization migrations."""
    from datetime import datetime

    from sqlalchemy.orm import Session

    now = datetime.now().isoformat()
    resource_id = uuid.uuid4()
    course_id = ids["courses"][0]
    document_id = ids["documents"][0]
    with Session(engine) as session:
        session.execute(
            text(
                "INSERT INTO lp_learning_resource "
                "(id, owner_sub, document_id, title, description, subject, "
                "intended_level, tags, owner_notes, created_at, updated_at) "
                "VALUES (:id, 'owner1', :document_id, 'Legacy Resource', "
                "NULL, NULL, NULL, '[]', NULL, :now, :now)"
            ),
            {"id": resource_id.hex, "document_id": document_id.hex, "now": now},
        )
        session.execute(
            text(
                "INSERT INTO lp_course_learning_resource "
                "(course_id, learning_resource_id, source_role, position, notes, "
                "created_by_sub, created_at, updated_by_sub, updated_at) "
                "VALUES (:course_id, :resource_id, 'OTHER', NULL, NULL, "
                "'owner1', :now, NULL, :now)"
            ),
            {"course_id": course_id.hex, "resource_id": resource_id.hex, "now": now},
        )
        session.commit()
    return resource_id


def _assert_legacy_resource_association(connection, ids):
    resource_id = ids["resource"].hex
    course_id = ids["courses"][0].hex
    assert connection.execute(
        text(
            "SELECT owner_sub, organization_id, created_by_principal_id "
            "FROM lp_learning_resource WHERE id = :id"
        ),
        {"id": resource_id},
    ).one() == ("owner1", None, None)
    assert connection.execute(
        text(
            "SELECT organization_id, created_by_principal_id, updated_by_principal_id "
            "FROM lp_course_learning_resource "
            "WHERE course_id = :course_id AND learning_resource_id = :resource_id"
        ),
        {"course_id": course_id, "resource_id": resource_id},
    ).one() == (None, None, None)


def test_lp032_upgrade_downgrade_reupgrade_preserves_legacy_queue_rows(tmp_path):
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'lp032.db'}"
    sync_url = f"sqlite:///{tmp_path / 'lp032.db'}"

    engine = create_engine(sync_url)
    _create_host_stubs(engine)
    _run("upgrade", "lp013", database_url=database_url)
    ids = _seed_legacy(engine)
    _run("upgrade", "lp026", database_url=database_url)
    ids["resource"] = _seed_legacy_resource_association(engine, ids)

    # lp027/lp028 must preserve the legacy owner_id values; lp029 is the
    # deliberate destructive boundary that removes the individual-owner field.
    _run("upgrade", "lp028", database_url=database_url)
    with engine.connect() as connection:
        course_columns = {
            column["name"] for column in inspect(connection).get_columns("lp_courses")
        }
        assert {"owner_id", "organization_id"} <= course_columns
        assert _row_tuples(
            connection,
            "SELECT title, owner_id FROM lp_courses ORDER BY title",
        ) == [("Mechanics", 42), ("Orphan", None)]
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version_lp")).scalar()
            == "lp028"
        )

    _run("upgrade", "lp031", database_url=database_url)
    ids["process"] = _seed_legacy_document_process(engine, ids)
    views_before_lp032 = set(inspect(engine).get_view_names())
    with engine.connect() as connection:
        view_definition_before_lp032 = connection.execute(
            text(
                "SELECT sql FROM sqlite_master WHERE type = 'view' AND name = 'v_document_health'"
            )
        ).scalar_one_or_none()

    _run("upgrade", "lp032", database_url=database_url)
    with engine.connect() as connection:
        assert inspect(connection).has_table("lp_learning_resource")
        assert inspect(connection).has_table("lp_resource_revision")
        process_columns = {
            column["name"] for column in inspect(connection).get_columns("lp_document_process")
        }
        assert {
            "resource_id",
            "organization_id",
            "resource_operation",
            "idempotency_key_sha256",
            "request_fingerprint_sha256",
        } <= process_columns
        process_checks = {
            constraint["name"]
            for constraint in inspect(connection).get_check_constraints("lp_document_process")
        }
        assert {
            "ck_lp_document_process_resource_fields",
            "ck_lp_document_process_resource_operation",
            "ck_lp_document_process_resource_key_digest",
            "ck_lp_document_process_resource_fingerprint_digest",
        } <= process_checks
        process_foreign_keys = {
            constraint["name"]
            for constraint in inspect(connection).get_foreign_keys("lp_document_process")
        }
        assert {
            "fk_lp_document_process_resource_organization",
            "fk_lp_document_process_resource_document",
        } <= process_foreign_keys
        process_unique = {
            constraint["name"]
            for constraint in inspect(connection).get_unique_constraints("lp_document_process")
        }
        assert "uq_lp_document_process_resource_idempotency" in process_unique
        process_row = connection.execute(
            text(
                "SELECT id, document_id, processing_run_id, status, resource_id, "
                "organization_id, resource_operation, idempotency_key_sha256, "
                "request_fingerprint_sha256 FROM lp_document_process WHERE id = :id"
            ),
            {"id": ids["process"].hex},
        ).one()
        assert process_row == (
            ids["process"].hex,
            ids["documents"][0].hex,
            ids["run"].hex,
            "pending",
            None,
            None,
            None,
            None,
            None,
        )
        assert set(inspect(connection).get_view_names()) >= views_before_lp032
        view_definition_after_lp032 = connection.execute(
            text(
                "SELECT sql FROM sqlite_master WHERE type = 'view' AND name = 'v_document_health'"
            )
        ).scalar_one_or_none()
        assert view_definition_after_lp032 == view_definition_before_lp032
        assert inspect(connection).has_table("lp_course_learning_resource")
        assert inspect(connection).has_table("lp_auth_session")
        assert inspect(connection).has_table("lp_oidc_login_state")
        assert inspect(connection).has_table("lp_principal")
        assert inspect(connection).has_table("lp_external_identity")
        assert inspect(connection).has_table("lp_organization")
        assert inspect(connection).has_table("lp_organization_membership")
        assert "updated_by_principal_id" in {
            column["name"] for column in inspect(connection).get_columns("lp_organization")
        }
        course_columns = {
            column["name"] for column in inspect(connection).get_columns("lp_courses")
        }
        assert "organization_id" in course_columns
        assert "owner_id" not in course_columns
        assert "organization_id" in {
            column["name"] for column in inspect(connection).get_columns("lp_learning_resource")
        }
        assert "created_by_principal_id" in {
            column["name"] for column in inspect(connection).get_columns("lp_learning_resource")
        }
        association_columns = {
            column["name"]
            for column in inspect(connection).get_columns("lp_course_learning_resource")
        }
        assert {
            "organization_id",
            "created_by_principal_id",
            "updated_by_principal_id",
        } <= association_columns
        assert inspect(connection).has_table("lp_permission")
        assert inspect(connection).has_table("lp_role")
        assert inspect(connection).has_table("lp_role_permission")
        assert inspect(connection).has_table("lp_group")
        assert inspect(connection).has_table("lp_group_membership")
        assert inspect(connection).has_table("lp_group_role_assignment")
        assert inspect(connection).has_table("lp_member_role_assignment")
        assert "created_by_principal_id" in {
            column["name"] for column in inspect(connection).get_columns("lp_group")
        }
        assert "created_by_principal_id" in {
            column["name"] for column in inspect(connection).get_columns("lp_group_membership")
        }
        assert "updated_by_principal_id" in {
            column["name"] for column in inspect(connection).get_columns("lp_group_membership")
        }
        _assert_legacy_graph(connection, ids)
        _assert_legacy_resource_association(connection, ids)
        _assert_seeded_authorization_catalog(connection)
        assert connection.execute(text("SELECT count(*) FROM lp_learning_resource")).scalar() == 1
        assert (
            connection.execute(
                text("SELECT count(*) FROM lp_courses WHERE subject IS NULL")
            ).scalar()
            == 2
        )
        assert (
            connection.execute(
                text("SELECT count(*) FROM lp_courses WHERE organization_id IS NOT NULL")
            ).scalar()
            == 0
        )
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version_lp")).scalar()
            == "lp032"
        )

    _run("downgrade", "lp013", database_url=database_url)
    with engine.connect() as connection:
        assert not inspect(connection).has_table("lp_learning_resource")
        assert not inspect(connection).has_table("lp_resource_revision")
        assert not inspect(connection).has_table("lp_course_learning_resource")
        assert not inspect(connection).has_table("lp_auth_session")
        assert not inspect(connection).has_table("lp_oidc_login_state")
        assert not inspect(connection).has_table("lp_principal")
        assert not inspect(connection).has_table("lp_external_identity")
        assert not inspect(connection).has_table("lp_organization")
        assert not inspect(connection).has_table("lp_organization_membership")
        assert not inspect(connection).has_table("lp_permission")
        assert not inspect(connection).has_table("lp_role")
        assert not inspect(connection).has_table("lp_role_permission")
        assert not inspect(connection).has_table("lp_group")
        assert not inspect(connection).has_table("lp_group_membership")
        assert not inspect(connection).has_table("lp_group_role_assignment")
        assert not inspect(connection).has_table("lp_member_role_assignment")
        _assert_legacy_graph(connection, ids)
        course_columns = {
            column["name"] for column in inspect(connection).get_columns("lp_courses")
        }
        assert "owner_id" in course_columns
        assert (
            connection.execute(
                text("SELECT count(*) FROM lp_courses WHERE owner_id IS NOT NULL")
            ).scalar()
            == 0
        )
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version_lp")).scalar()
            == "lp013"
        )
        if inspect(connection).has_table("lp_document_process"):
            downgraded_process_columns = {
                column["name"] for column in inspect(connection).get_columns("lp_document_process")
            }
            assert {
                "resource_id",
                "organization_id",
                "resource_operation",
                "idempotency_key_sha256",
                "request_fingerprint_sha256",
            }.isdisjoint(downgraded_process_columns)

    _run("upgrade", "lp032", database_url=database_url)
    with engine.connect() as connection:
        assert inspect(connection).has_table("lp_learning_resource")
        assert inspect(connection).has_table("lp_auth_session")
        assert inspect(connection).has_table("lp_oidc_login_state")
        assert inspect(connection).has_table("lp_principal")
        assert inspect(connection).has_table("lp_external_identity")
        assert inspect(connection).has_table("lp_organization")
        assert inspect(connection).has_table("lp_organization_membership")
        _assert_legacy_graph(connection, ids)
        assert "owner_id" not in {
            column["name"] for column in inspect(connection).get_columns("lp_courses")
        }
        _assert_seeded_authorization_catalog(connection)
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version_lp")).scalar()
            == "lp032"
        )
        assert connection.execute(text("SELECT count(*) FROM lp_courses")).scalar() == 2
        process_columns = {
            column["name"] for column in inspect(connection).get_columns("lp_document_process")
        }
        assert {
            "resource_id",
            "organization_id",
            "resource_operation",
            "idempotency_key_sha256",
            "request_fingerprint_sha256",
        } <= process_columns
        assert connection.execute(
            text(
                "SELECT resource_id, organization_id, resource_operation, "
                "idempotency_key_sha256, request_fingerprint_sha256 "
                "FROM lp_document_process WHERE id = :id"
            ),
            {"id": ids["process"].hex},
        ).one() == (None, None, None, None, None)

    assert ids["courses"][0] != ids["courses"][1]
    engine.dispose()
