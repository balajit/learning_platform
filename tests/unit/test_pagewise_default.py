"""Staged-runner routing tests: run_mode default, sticky retry, poller finish."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest.fixture
async def session_factory():
    from learning_platform.infrastructure.persistence.models import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


async def test_default_run_mode_is_pipeline3(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("a.pdf", "/tmp/a.pdf")
        assert row.run_mode == "pipeline3"


async def test_default_run_mode_env_kill_switch(session_factory, monkeypatch) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
        default_run_mode,
    )

    monkeypatch.setenv("LEARNING_PLATFORM_RUN_MODE", "pagewise")
    assert default_run_mode() == "pagewise"
    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("a.pdf", "/tmp/a.pdf")
        assert row.run_mode == "pagewise"
    monkeypatch.setenv("LEARNING_PLATFORM_RUN_MODE", "bogus")
    assert default_run_mode() == "pipeline3"


async def test_mark_retry_preserves_staged_flips_legacy(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        for mode in ("pagewise", "pipeline3"):
            row = await repo.create_entry("a.pdf", f"/tmp/{mode}.pdf", run_mode=mode)
            await repo.mark_retry(row, "boom")
            assert row.run_mode == mode
        legacy = await repo.create_entry("b.pdf", "/tmp/b.pdf", run_mode="process")
        await repo.mark_retry(legacy, "boom")
        assert legacy.run_mode == "retry"


async def test_touch_heartbeat_advances_updated_at(session_factory) -> None:
    import asyncio

    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("a.pdf", "/tmp/a.pdf")
        await session.commit()
        before = row.updated_at
        await asyncio.sleep(0.02)
        await repo.touch(row, stage="pagewise_unit_3")
        assert row.updated_at is not None and before is not None
        assert row.updated_at >= before
        assert row.last_completed_stage == "pagewise_unit_3"


async def test_poller_completes_pagewise_success(session_factory, tmp_path) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.poller import FilePoller

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("p.pdf", "/tmp/p.pdf", run_mode="pagewise")
        await session.commit()
        row_id = row.id

    poller = FilePoller(
        upload_path=str(tmp_path),
        session_factory=session_factory,
        service=object(),
    )
    summary = {"units_total": 3, "units_complete": 3, "units_failed": 0, "attached": 3}
    with patch(
        "learning_platform.pipeline.pagewise.runner.run_pagewise",
        new=AsyncMock(return_value=summary),
    ):
        await poller._try_process(
            await _processing_row(session_factory, row_id),
        )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        done = await repo.find_by_id(row_id)
        assert done is not None and done.status == "completed"


async def test_poller_routes_pipeline3_to_v3_runner(session_factory, tmp_path) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.poller import FilePoller

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("p.pdf", "/tmp/p.pdf", run_mode="pipeline3")
        await session.commit()
        row_id = row.id

    poller = FilePoller(
        upload_path=str(tmp_path),
        session_factory=session_factory,
        service=object(),
    )
    summary = {"units_total": 2, "units_complete": 2, "units_failed": 0, "attached": 1}
    with patch(
        "learning_platform.pipeline.v3.runner.run_pipeline3",
        new=AsyncMock(return_value=summary),
    ):
        await poller._try_process(
            await _processing_row(session_factory, row_id),
        )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        done = await repo.find_by_id(row_id)
        assert done is not None and done.status == "completed"


async def test_poller_retries_pagewise_partial(session_factory, tmp_path) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.poller import FilePoller

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("p.pdf", "/tmp/p.pdf", run_mode="pagewise")
        await session.commit()
        row_id = row.id

    poller = FilePoller(
        upload_path=str(tmp_path),
        session_factory=session_factory,
        service=object(),
    )
    summary = {"units_total": 3, "units_complete": 2, "units_failed": 1, "attached": 2}
    with patch(
        "learning_platform.pipeline.pagewise.runner.run_pagewise",
        new=AsyncMock(return_value=summary),
    ):
        await poller._try_process(
            await _processing_row(session_factory, row_id),
        )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.find_by_id(row_id)
        assert row is not None and row.status == "pending"
        assert row.run_mode == "pagewise"
        assert "2/3" in (row.error_message or "")


async def _processing_row(session_factory, row_id):  # type: ignore[no-untyped-def]
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.find_by_id(row_id)
        assert row is not None and row.status == "pending"
        return row
