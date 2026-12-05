"""HTTP-level non-disclosure matrix for Resource processing status lookups."""

from __future__ import annotations

import hashlib
import json
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.api.deps import get_session
from learning_platform.api.routes import learning_resources
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.services.learning_resource_processing_service import (
    LearningResourceProcessingService,
)


@pytest.fixture
async def status_api_state(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    issuer = "https://identity.example.test"
    subject = "status-reader"
    principal_id = uuid4()
    org_a, org_b = uuid4(), uuid4()

    async with factory() as session:
        session.add_all(
            [
                OrganizationRow(
                    id=org_a, slug=f"status-a-{org_a.hex[:8]}", name="Status A", status="active"
                ),
                OrganizationRow(
                    id=org_b, slug=f"status-b-{org_b.hex[:8]}", name="Status B", status="active"
                ),
                PrincipalRow(id=principal_id, status="active"),
            ]
        )
        await session.flush()

        async def seed_resource(organization_id, suffix):
            source = (tmp_path / f"{suffix}.pdf").resolve()
            source.write_bytes(b"%PDF-1.7 status non-disclosure")
            document_id = uuid4()
            session.add(
                CanonicalDocumentRow(
                    id=document_id,
                    source=str(source),
                    title=source.name,
                    owner_sub=subject,
                    metadata_json={},
                    nodes_json=[],
                )
            )
            await session.flush()
            resource = await LearningResourceRepository(session).create(
                owner_sub=subject,
                title=f"Resource {suffix}",
                organization_id=organization_id,
                created_by_principal_id=principal_id,
            )
            await LearningResourceRepository(session).attach_document_for_organization(
                resource.id, organization_id, document_id
            )
            fingerprint = hashlib.sha256(
                json.dumps(
                    {"operation": "initial_process", "document_id": str(document_id)},
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            process = await DocumentProcessRepository(session).create_entry(
                source=source.name,
                abs_path=str(source),
                document_id=document_id,
                resource_id=resource.id,
                organization_id=organization_id,
                resource_operation="initial_process",
                idempotency_key_sha256=hashlib.sha256(suffix.encode()).hexdigest(),
                request_fingerprint_sha256=fingerprint,
                provenance_json={
                    "operation_type": "learning_resource",
                    "resource_operation": "initial_process",
                    "resource_id": str(resource.id),
                    "organization_id": str(organization_id),
                    "initiating_principal_id": str(principal_id),
                    "initiating_issuer": issuer,
                    "initiating_subject": subject,
                    "source_integrity": {"policy": "legacy_unverified"},
                },
            )
            return resource.id, process.id

        resource_a, process_a = await seed_resource(org_a, "a-primary")
        resource_a_sibling, process_a_sibling = await seed_resource(org_a, "a-sibling")
        resource_b, process_b = await seed_resource(org_b, "b-foreign")
        await session.commit()

    app = FastAPI()
    app.include_router(learning_resources.router)

    async def session_override():
        async with factory() as session:
            yield session

    principal = AuthenticatedPrincipal(issuer=issuer, subject=subject)
    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[resolve_current_principal] = lambda: principal

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield {
            "client": client,
            "factory": factory,
        "organization_a": org_a,
        "organization_b": org_b,
        "resource_a": resource_a,
        "resource_a_sibling": resource_a_sibling,
        "resource_b": resource_b,
        "process_a": process_a,
        "process_a_sibling": process_a_sibling,
        "process_b": process_b,
        "issuer": issuer,
        "subject": subject,
    }
    await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lookup",
    [
        "missing_resource",
        "resource_in_wrong_organization",
        "missing_process",
        "process_from_sibling_resource",
        "process_from_foreign_organization",
        "resource_with_foreign_organization_id",
    ],
)
async def test_processing_status_mismatch_matrix_has_identical_not_found_response(
    status_api_state, lookup
):
    state = status_api_state
    async with state["factory"]() as session:
        def service_factory(db_session):
            service = LearningResourceProcessingService(db_session)

            async def authorized(**_kwargs):
                return uuid4()

            service._authorization.require_permission = authorized
            return service

        monkeypatch.setattr(
            learning_resources, "LearningResourceProcessingService", service_factory
        )
        if lookup == "missing_resource":
            organization_id, resource_id, process_id = (
                state["organization_a"], uuid4(), state["process_a"]
            )
        elif lookup == "resource_in_wrong_organization":
            organization_id, resource_id, process_id = (
                state["organization_a"], state["resource_b"], state["process_b"]
            )
        elif lookup == "missing_process":
            organization_id, resource_id, process_id = (
                state["organization_a"], state["resource_a"], uuid4()
            )
        elif lookup == "process_from_sibling_resource":
            organization_id, resource_id, process_id = (
                state["organization_a"], state["resource_a"], state["process_a_sibling"]
            )
        elif lookup == "process_from_foreign_organization":
            organization_id, resource_id, process_id = (
                state["organization_a"], state["resource_a"], state["process_b"]
            )
        else:
            organization_id, resource_id, process_id = (
                state["organization_b"], state["resource_a"], state["process_a"]
            )

        response = await state["client"].get(
            f"/organizations/{organization_id}/{resource_id}/processing/{process_id}"
        )

    assert response.status_code == 404
    assert response.json() == {"detail": "Resource processing operation not found"}
    assert str(state["process_a"]) not in response.text
    assert str(state["process_b"]) not in response.text
