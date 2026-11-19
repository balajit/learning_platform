"""Driver test: upload a real PDF, then queue it for the single pipeline.

The single pipeline chain is the only pipeline; ``POST
/lp/api/documents/{id}/process`` enqueues a ``default`` process row (202)
for the poller to execute.
"""

from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from learning_platform.api.app import create_app
from learning_platform.api.auth import get_current_user
from learning_platform.api.deps import get_session
from learning_platform.config import Settings

# ── Constants ────────────────────────────────────────────────────────────────

TEST_PDF_PATH: Path = (
    Path(__file__).parent.parent.parent.parent
    / "test_pdfs"
    / "950ec5720caf4339ac468e834dcfaa70.pdf"
)


# ══════════════════════════════════════════════════════════════════════════════
# Driver Test
# ══════════════════════════════════════════════════════════════════════════════


class TestDriverWithRealPDF:
    """Upload a real PDF, then queue it for the single pipeline (async)."""

    @pytest.mark.asyncio
    async def test_driver_upload_then_pipeline_enqueue(self, tmp_path: Path) -> None:
        """Upload → 202 with a default process row behind it."""
        if not TEST_PDF_PATH.exists():
            pytest.skip(f"Test PDF not found: {TEST_PDF_PATH}")
        from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

        from learning_platform.infrastructure.persistence.models import Base

        settings = Settings(
            environment="test",
            database_url="sqlite+aiosqlite:///:memory:",
            debug=True,
            s3_access_key="minioadmin",
            s3_secret_key="minioadmin",
            jwt_secret="test-jwt-secret",
            upload_path=str(tmp_path / "uploads"),
        )
        application = create_app(settings)
        application.dependency_overrides[get_current_user] = lambda: {
            "id": 1,
            "email": "test@example.com",
        }
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                with open(TEST_PDF_PATH, "rb") as f:
                    upload_resp = await client.post(
                        "/lp/api/documents/upload",
                        files={"file": (TEST_PDF_PATH.name, f, "application/pdf")},
                        data={
                            "course_name": "Test Course",
                            "course_id": str(uuid4()),
                        },
                    )
                assert upload_resp.status_code == 201
                doc_id = UUID(upload_resp.json()["doc_id"])

                process_resp = await client.post(f"/lp/api/documents/{doc_id}/process")

            assert process_resp.status_code == 202
            payload = process_resp.json()
            assert payload["doc_id"] == str(doc_id)
            assert payload["run_mode"] == "default"

            async with factory() as session:
                from learning_platform.infrastructure.persistence.repositories.document_process import (
                    DocumentProcessRepository,
                )

                rows = await DocumentProcessRepository(session).find_pending(limit=10)
                assert len(rows) == 1
                assert rows[0].run_mode == "default"
                assert rows[0].status == "pending"
        finally:
            await engine.dispose()
