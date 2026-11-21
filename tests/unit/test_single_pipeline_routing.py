"""Single-pipeline routing tests: everything runs through one pipeline.

Covers: default run mode ("default"),
reprocess/retry/reset/requeue normalization, poller dispatch of every
run_mode to the document runner, and the unit-layout reload fallback contract.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest.fixture()
async def session_factory():
    from learning_platform.infrastructure.persistence.models import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


async def test_default_run_mode_is_default(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("a.pdf", "/tmp/a.pdf")
        assert row.run_mode == "default"


async def test_default_run_mode_ignores_env(session_factory, monkeypatch) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
        default_run_mode,
    )

    for value in ("pagewise", "pipeline", "bogus", ""):
        monkeypatch.setenv("LEARNING_PLATFORM_RUN_MODE", value)
        assert default_run_mode() == "default"
        async with session_factory() as session:
            repo = DocumentProcessRepository(session)
            row = await repo.create_entry("a.pdf", f"/tmp/{value or 'empty'}.pdf")
            assert row.run_mode == "default"


async def test_reprocess_and_retry_entries_are_default(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        latest = await repo.create_entry("b.pdf", "/tmp/b.pdf", run_mode="default")
        await session.commit()
        other = await repo.create_entry("b2.pdf", "/tmp/b2.pdf", run_mode="default")
        await session.commit()
        await repo.mark_completed(latest)
        await repo.mark_completed(other)
        await session.commit()
        reprocess_row = await repo.create_reprocess_entry(latest)
        assert reprocess_row.run_mode == "default"
        await session.commit()
        retry_row = await repo.create_retry_entry(other)
        assert retry_row.run_mode == "default"


async def test_mark_retry_reset_requeue_normalize_to_default(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        for mode in ("default", "pipeline", "pagewise", "process", "retry", "reprocess"):
            row = await repo.create_entry("c.pdf", f"/tmp/{mode}.pdf", run_mode=mode)
            await repo.mark_retry(row, "boom")
            assert row.run_mode == "default"
        reset = await repo.create_entry("d.pdf", "/tmp/d.pdf", run_mode="default")
        await repo.reset_entry(reset)
        assert reset.run_mode == "default"
        await repo.requeue_processing_after_restart(reset, "restart")
        assert reset.run_mode == "default"


async def test_poller_routes_everything_to_document_runner(session_factory, tmp_path) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.poller import FilePoller

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        ids = []
        for mode in ("default", "retry", "reprocess", "pagewise", "process"):
            row = await repo.create_entry("p.pdf", f"/tmp/{mode}.pdf", run_mode=mode)
            await session.commit()
            ids.append(row.id)

    for row_id in ids:
        poller = FilePoller(
            upload_path=str(tmp_path),
            session_factory=session_factory,
            service=object(),
        )
        summary = {"units_total": 2, "units_complete": 2, "units_failed": 0, "attached": 1}
        with patch(
            "learning_platform.pipeline.document.runner.run_pipeline",
            new=AsyncMock(return_value=summary),
        ):
            await poller._try_process(
                await _processing_row(session_factory, row_id),
            )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        for row_id in ids:
            done = await repo.find_by_id(row_id)
            assert done is not None and done.status == "completed"


async def test_poller_partial_marks_default_retry(session_factory, tmp_path) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.poller import FilePoller

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("p.pdf", "/tmp/p.pdf", run_mode="default")
        await session.commit()
        row_id = row.id

    poller = FilePoller(
        upload_path=str(tmp_path),
        session_factory=session_factory,
        service=object(),
    )
    summary = {"units_total": 3, "units_complete": 2, "units_failed": 1, "attached": 2}
    with patch(
        "learning_platform.pipeline.document.runner.run_pipeline",
        new=AsyncMock(return_value=summary),
    ):
        await poller._try_process(
            await _processing_row(session_factory, row_id),
        )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.find_by_id(row_id)
        assert row is not None and row.status == "pending"
        assert row.run_mode == "default"
        assert "2/3" in (row.error_message or "")


async def test_load_unit_layouts_empty_without_pages(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentUnitRepository,
    )
    from learning_platform.pipeline.document.runner import _load_unit_layouts

    async with session_factory() as session:
        proc_repo = DocumentProcessRepository(session)
        proc = await proc_repo.create_entry("p.pdf", "/tmp/p.pdf")
        await session.commit()
        proc_id = proc.id

    async with session_factory() as session:
        unit_repo = DocumentUnitRepository(session)
        units = await unit_repo.create_units(
            proc_id, [{"kind": "unit", "title": "u", "page_start": 1, "page_end": 1}]
        )
        await session.commit()
        unit = units[0]

    reloaded = await _load_unit_layouts(session_factory, proc_id, unit)
    assert reloaded == []


async def test_create_entry_run_agents_defaults_off(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        off = await repo.create_entry("a.pdf", "/tmp/a.pdf")
        assert off.run_agents is False
        on = await repo.create_entry("b.pdf", "/tmp/b.pdf", run_agents=True)
        assert on.run_agents is True


async def test_agents_requested_follows_process_flag(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.pipeline.document.structure import _agents_requested

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        off = await repo.create_entry("a.pdf", "/tmp/a.pdf")
        await session.commit()
        on = await repo.create_entry("b.pdf", "/tmp/b.pdf", run_agents=True)
        await session.commit()
        assert await _agents_requested(session, off.id) is False
        assert await _agents_requested(session, on.id) is True
        from uuid import uuid4

        assert await _agents_requested(session, uuid4()) is False


async def _processing_row(session_factory, row_id):  # type: ignore[no-untyped-def]
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.find_by_id(row_id)
        assert row is not None and row.status == "pending"
        return row


async def test_poller_completion_invalidates_cached_result(session_factory, tmp_path) -> None:
    """Reprocessed docs must not keep serving the stale cached result.

    Regression: the poller path never touched pipeline_cache, so
    study-plan endpoints (cache-first with 1h TTL) kept returning the
    pre-reprocess PipelineResult after a poller-driven reprocess landed
    fresh rows. _finish_single must clear both key forms readers try.
    """
    from learning_platform.cache import pipeline_cache
    from learning_platform.core.source_identity import document_id_for_path, stable_doc_id
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.poller import FilePoller

    abs_path = "/tmp/cache_inv.pdf"
    hex_key = stable_doc_id(abs_path)
    uuid_key = str(document_id_for_path(abs_path))
    assert hex_key != uuid_key  # the two reader key forms really differ
    sentinel, control = object(), object()
    pipeline_cache.set(hex_key, sentinel)
    pipeline_cache.set(uuid_key, sentinel)
    pipeline_cache.set("unrelated-doc", control)
    try:
        async with session_factory() as session:
            repo = DocumentProcessRepository(session)
            row = await repo.create_entry("p.pdf", abs_path, run_mode="default")
            await session.commit()
            row_id = row.id

        poller = FilePoller(
            upload_path=str(tmp_path),
            session_factory=session_factory,
            service=object(),
        )
        summary = {"units_total": 2, "units_complete": 2, "units_failed": 0, "attached": 1}
        with patch(
            "learning_platform.pipeline.document.runner.run_pipeline",
            new=AsyncMock(return_value=summary),
        ):
            await poller._try_process(
                await _processing_row(session_factory, row_id),
            )

        assert pipeline_cache.get(hex_key) is None
        assert pipeline_cache.get(uuid_key) is None
        assert pipeline_cache.get("unrelated-doc") is control
        async with session_factory() as session:
            repo = DocumentProcessRepository(session)
            done = await repo.find_by_id(row_id)
            assert done is not None and done.status == "completed"
    finally:
        pipeline_cache.invalidate(hex_key)
        pipeline_cache.invalidate(uuid_key)
        pipeline_cache.invalidate("unrelated-doc")


async def test_poller_total_failure_preserves_cache(session_factory, tmp_path) -> None:
    """No progress landed => the last good cached result stays (best available)."""
    from learning_platform.cache import pipeline_cache
    from learning_platform.core.source_identity import stable_doc_id
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.poller import FilePoller

    abs_path = "/tmp/cache_keep.pdf"
    hex_key = stable_doc_id(abs_path)
    sentinel = object()
    pipeline_cache.set(hex_key, sentinel)
    try:
        async with session_factory() as session:
            repo = DocumentProcessRepository(session)
            row = await repo.create_entry("p.pdf", abs_path, run_mode="default")
            await session.commit()
            row_id = row.id

        poller = FilePoller(
            upload_path=str(tmp_path),
            session_factory=session_factory,
            service=object(),
        )
        summary = {"units_total": 2, "units_complete": 0, "units_failed": 2, "attached": 0}
        with patch(
            "learning_platform.pipeline.document.runner.run_pipeline",
            new=AsyncMock(return_value=summary),
        ):
            await poller._try_process(
                await _processing_row(session_factory, row_id),
            )

        assert pipeline_cache.get(hex_key) is sentinel
    finally:
        pipeline_cache.invalidate(hex_key)
