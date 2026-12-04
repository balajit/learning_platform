"""Course organization isolation and association permission contracts."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.models.learning_resource import SourceRole
from learning_platform.services.course_learning_resource_service import (
    CourseLearningResourceService,
)
from learning_platform.services.course_service import CourseService


@pytest.mark.asyncio
async def test_course_service_scopes_list_detail_and_update_by_organization() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            org_a = OrganizationRow(
                id=uuid4(), slug="course-scope-a", name="Course Scope A", status="active"
            )
            org_b = OrganizationRow(
                id=uuid4(), slug="course-scope-b", name="Course Scope B", status="active"
            )
            session.add_all([org_a, org_b])
            await session.flush()
            course_a = CourseRow(
                id=uuid4(), title="Course A", description="", organization_id=org_a.id
            )
            course_b = CourseRow(
                id=uuid4(), title="Course B", description="", organization_id=org_b.id
            )
            session.add_all([course_a, course_b])
            await session.flush()

            service = CourseService(session)
            service._authorization.require_permission = AsyncMock(return_value=uuid4())
            listed = await service.list_courses(
                issuer="https://issuer.example.test",
                subject_identity="collaborator",
                organization_id=org_a.id,
            )
            assert [row.id for row in listed] == [course_a.id]

            with pytest.raises(LookupError, match="Course not found"):
                await service.get_course(
                    issuer="https://issuer.example.test",
                    subject_identity="collaborator",
                    organization_id=org_a.id,
                    course_id=course_b.id,
                )
            with pytest.raises(LookupError, match="Course not found"):
                await service.update_course(
                    issuer="https://issuer.example.test",
                    subject_identity="collaborator",
                    organization_id=org_a.id,
                    course_id=course_b.id,
                    changes={"title": "Cross-org mutation"},
                )
            updated = await service.update_course(
                issuer="https://issuer.example.test",
                subject_identity="collaborator",
                organization_id=org_a.id,
                course_id=course_a.id,
                changes={"title": "Updated by collaborator"},
            )
            assert updated.title == "Updated by collaborator"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_course_resource_service_enforces_permission_matrix() -> None:
    organization_id, course_id, resource_id, principal_id = (
        uuid4(), uuid4(), uuid4(), uuid4()
    )
    association = SimpleNamespace(
        course_id=course_id,
        learning_resource_id=resource_id,
        organization_id=organization_id,
    )
    service = CourseLearningResourceService(AsyncMock())
    service._authorization.require_permission = AsyncMock(return_value=principal_id)
    service._authorization.require_permissions = AsyncMock(return_value=principal_id)
    service._courses.find_by_id_for_organization = AsyncMock(
        return_value=SimpleNamespace(id=course_id)
    )
    service._resources.find_by_id_for_organization = AsyncMock(
        return_value=SimpleNamespace(id=resource_id)
    )
    service._associations.list_for_course_in_organization = AsyncMock(
        return_value=[association]
    )
    service._associations.add_for_organization = AsyncMock(return_value=association)
    service._associations.update_for_organization = AsyncMock(return_value=association)
    service._associations.remove_for_organization = AsyncMock(return_value=True)

    args = {
        "organization_id": organization_id,
        "course_id": course_id,
        "resource_id": resource_id,
        "issuer": "https://issuer.example.test",
        "subject_identity": "collaborator",
    }
    listed = await service.list_resources_for_course(
        organization_id=organization_id,
        course_id=course_id,
        issuer=args["issuer"],
        subject_identity=args["subject_identity"],
    )
    assert listed == [association]
    service._authorization.require_permission.assert_awaited_with(
        issuer=args["issuer"], subject=args["subject_identity"],
        organization_id=organization_id, permission="course.view",
    )

    await service.add_resource_to_course(
        **args,
        source_role=SourceRole.OTHER,
        position=None,
        notes=None,
    )
    service._authorization.require_permissions.assert_awaited_once_with(
        issuer=args["issuer"], subject=args["subject_identity"],
        organization_id=organization_id,
        permissions={"learning_resource.attach_to_course", "course.manage_resources"},
    )

    await service.update_resource_association(
        **args, changes={"notes": None}
    )
    await service.remove_resource_from_course(
        organization_id=organization_id, course_id=course_id, resource_id=resource_id,
        issuer=args["issuer"], subject_identity=args["subject_identity"],
    )
    assert service._authorization.require_permission.await_count == 3
    assert service._associations.update_for_organization.await_count == 1
    assert service._associations.remove_for_organization.await_count == 1
