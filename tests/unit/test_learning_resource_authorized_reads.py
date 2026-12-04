"""Authorization-boundary tests for Resource revision read operations."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from learning_platform.api.routes.learning_resources import ResourceRevisionResponse
from learning_platform.services.learning_resource_service import LearningResourceService


@pytest.mark.asyncio
async def test_revision_list_requires_resource_view_permission_and_scoped_parent() -> None:
    organization_id, resource_id, principal_id = uuid4(), uuid4(), uuid4()
    revision = SimpleNamespace(
        id=uuid4(),
        resource_id=resource_id,
        revision_number=1,
        document_id=uuid4(),
        processing_run_id=uuid4(),
        canonical_source_snapshot_id=uuid4(),
        created_at=datetime.now(UTC),
    )
    service = LearningResourceService(AsyncMock())
    service._authorization.require_permission = AsyncMock(return_value=principal_id)
    service._resources.find_by_id_for_organization = AsyncMock(
        return_value=SimpleNamespace(id=resource_id)
    )
    service._resources.list_revisions = AsyncMock(return_value=[revision])

    rows = await service.list_revisions_for_organization(
        issuer="https://issuer.example.test",
        subject_identity="member",
        organization_id=organization_id,
        resource_id=resource_id,
    )

    assert rows == [revision]
    service._authorization.require_permission.assert_awaited_once_with(
        issuer="https://issuer.example.test",
        subject="member",
        organization_id=organization_id,
        permission="learning_resource.view",
    )
    service._resources.list_revisions.assert_awaited_once_with(resource_id)


@pytest.mark.asyncio
async def test_revision_detail_cannot_escape_its_resource_parent() -> None:
    organization_id, resource_id, revision_id = uuid4(), uuid4(), uuid4()
    service = LearningResourceService(AsyncMock())
    service._authorization.require_permission = AsyncMock(return_value=uuid4())
    service._resources.find_by_id_for_organization = AsyncMock(
        return_value=SimpleNamespace(id=resource_id)
    )
    service._resources.find_revision = AsyncMock(
        return_value=SimpleNamespace(id=revision_id, resource_id=uuid4())
    )

    with pytest.raises(LookupError, match="Resource revision not found"):
        await service.get_revision_for_organization(
            issuer="https://issuer.example.test",
            subject_identity="member",
            organization_id=organization_id,
            resource_id=resource_id,
            revision_id=revision_id,
        )


def test_revision_response_reads_orm_style_attributes() -> None:
    revision = SimpleNamespace(
        id=uuid4(),
        revision_number=2,
        document_id=uuid4(),
        processing_run_id=uuid4(),
        canonical_source_snapshot_id=uuid4(),
        created_at=datetime.now(UTC),
    )

    response = ResourceRevisionResponse.model_validate(revision)

    assert response.id == revision.id
    assert response.processing_run_id == revision.processing_run_id
