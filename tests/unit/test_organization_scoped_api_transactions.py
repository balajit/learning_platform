"""Transaction-boundary tests for organization-scoped API mutations."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.api.routes import courses, learning_resources
from learning_platform.models.learning_resource import ResourceMetadataPatch


@pytest.fixture
def principal() -> AuthenticatedPrincipal:
    return AuthenticatedPrincipal(
        issuer="https://issuer.example.test",
        subject="member-1",
    )


@pytest.fixture
def session() -> SimpleNamespace:
    return SimpleNamespace(commit=AsyncMock())


def _course_row(organization_id):
    return SimpleNamespace(
        id=uuid4(),
        title="Physics",
        description="",
        number_of_credits=3,
        difficulty="beginner",
        subject="science",
        level="undergraduate",
        organization_id=organization_id,
    )


def _resource_row(organization_id):
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        organization_id=organization_id,
        title="Physics Text",
        description=None,
        subject="science",
        intended_level="undergraduate",
        tags=[],
        owner_notes=None,
        created_by_principal_id=uuid4(),
        created_at=now,
        updated_at=now,
    )


@pytest.mark.asyncio
async def test_create_course_commits_successful_mutation(session, principal) -> None:
    organization_id = uuid4()
    row = _course_row(organization_id)
    service = SimpleNamespace(create_course=AsyncMock(return_value=row))
    with patch.object(courses, "CourseService", return_value=service):
        response = await courses.create_course(
            organization_id,
            courses.CourseCreateRequest(title="Physics"),
            session,
            principal,
        )
    assert response.id == row.id
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_course_commits_successful_mutation(session, principal) -> None:
    organization_id = uuid4()
    row = _course_row(organization_id)
    service = SimpleNamespace(update_course=AsyncMock(return_value=row))
    with patch.object(courses, "CourseService", return_value=service):
        response = await courses.update_course(
            organization_id,
            row.id,
            courses.CourseUpdateRequest(title="Physics"),
            session,
            principal,
        )
    assert response.id == row.id
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_learning_resource_commits_successful_mutation(
    session, principal
) -> None:
    organization_id = uuid4()
    row = _resource_row(organization_id)
    service = SimpleNamespace(create_resource_for_organization=AsyncMock(return_value=row))
    with patch.object(learning_resources, "LearningResourceService", return_value=service):
        response = await learning_resources.create_learning_resource(
            organization_id,
            learning_resources.LearningResourceCreateRequest(title="Physics Text"),
            session,
            principal,
        )
    assert response.id == row.id
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_learning_resource_commits_successful_mutation(
    session, principal
) -> None:
    organization_id = uuid4()
    row = _resource_row(organization_id)
    service = SimpleNamespace(update_metadata_for_organization=AsyncMock(return_value=row))
    with patch.object(learning_resources, "LearningResourceService", return_value=service):
        response = await learning_resources.update_learning_resource(
            organization_id,
            row.id,
            ResourceMetadataPatch(description="Updated"),
            session,
            principal,
        )
    assert response.id == row.id
    session.commit.assert_awaited_once()
