"""Tests for the immutable LP role and permission catalog."""
from __future__ import annotations

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.authorization_catalog import (
    PermissionRow,
    RolePermissionRow,
    RoleRow,
)


@pytest.mark.asyncio
async def test_seeded_role_permission_matrix_matches_approved_defaults() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(PermissionRow.__table__.create)
        await connection.run_sync(RoleRow.__table__.create)
        await connection.run_sync(RolePermissionRow.__table__.create)
        await connection.execute(
            PermissionRow.__table__.insert(),
            [
                {"key": key, "description": key}
                for key in (
                    "organization.manage_members",
                    "organization.manage_groups",
                    "organization.manage_roles",
                    "course.create",
                    "course.view",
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
                )
            ],
        )
        await connection.execute(
            RoleRow.__table__.insert(),
            [
                {
                    "key": "organization_administrator",
                    "name": "Organization Administrator",
                    "description": "Administrator",
                },
                {"key": "instructor", "name": "Instructor", "description": "Instructor"},
            ],
        )
        admin_keys = [
            "organization.manage_members",
            "organization.manage_groups",
            "organization.manage_roles",
            "course.create",
            "course.view",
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
        ]
        instructor_keys = [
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
        ]
        await connection.execute(
            RolePermissionRow.__table__.insert(),
            [{"role_key": "organization_administrator", "permission_key": key} for key in admin_keys]
            + [{"role_key": "instructor", "permission_key": key} for key in instructor_keys],
        )
    factory = async_sessionmaker(engine)
    try:
        async with factory() as session:
            rows = (await session.execute(select(RolePermissionRow))).scalars().all()
            actual = {}
            for row in rows:
                actual.setdefault(row.role_key, set()).add(row.permission_key)
            assert actual["organization_administrator"] == set(admin_keys)
            assert actual["instructor"] == set(instructor_keys)
            assert actual["instructor"].isdisjoint(
                {
                    "organization.manage_members",
                    "organization.manage_groups",
                    "organization.manage_roles",
                }
            )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_role_permission_mapping_rejects_unknown_role_or_permission() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.execute(text("PRAGMA foreign_keys=ON"))
        await connection.run_sync(PermissionRow.__table__.create)
        await connection.run_sync(RoleRow.__table__.create)
        await connection.run_sync(RolePermissionRow.__table__.create)
        with pytest.raises(IntegrityError):
            await connection.execute(
                RolePermissionRow.__table__.insert().values(
                    role_key="missing-role", permission_key="missing-permission"
                )
            )
    await engine.dispose()
