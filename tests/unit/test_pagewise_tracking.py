"""Repository tests for pipeline2 unit/page tracking rows (sqlite in-memory)."""

from __future__ import annotations

import uuid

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


async def _process_id(session) -> uuid.UUID:
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )

    row = DocumentProcessRow(
        source="796/x.pdf", abs_path="/tmp/x.pdf", status="pending", run_mode="pagewise"
    )
    session.add(row)
    await session.flush()
    return row.id


async def test_unit_plan_and_claim(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentUnitRepository,
    )

    async with session_factory() as session:
        pid = await _process_id(session)
        repo = DocumentUnitRepository(session)
        rows = await repo.create_units(
            pid,
            [
                {"kind": "chapter", "title": "Atomic Structure", "page_start": 1, "page_end": 10},
                {"kind": "chapter", "title": "Stoichiometry", "page_start": 11, "page_end": 20},
            ],
        )
        assert [r.seq for r in rows] == [0, 1]
        claimed = await repo.claim_next_pending(pid)
        assert claimed is not None and claimed.title == "Atomic Structure"
        await repo.mark_status(claimed, "scanning")
        await session.commit()

    async with session_factory() as session:
        repo = DocumentUnitRepository(session)
        claimed = await repo.claim_next_pending(pid)
        assert claimed is not None and claimed.title == "Stoichiometry"


async def test_page_upsert_and_needs_catalog(session_factory) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
    )

    async with session_factory() as session:
        pid = await _process_id(session)
        units = await DocumentUnitRepository(session).create_units(
            pid, [{"kind": "unit", "title": "U1", "page_start": 1, "page_end": 2}]
        )
        pages = DocumentPageRepository(session)
        await pages.upsert_page(
            pid,
            1,
            unit_id=units[0].id,
            depth="scanned",
            text_chars=1200,
            image_count=3,
            likely_table=True,
        )
        # Idempotent refresh of the same page (e.g. enrich pass updating depth).
        row = await pages.upsert_page(pid, 1, depth="enriched", text_chars=1200)
        assert row.depth == "enriched"
        assert row.likely_table is True
        assert row.unit_id == units[0].id
        by_unit = await pages.find_by_unit(units[0].id)
        assert len(by_unit) == 1
        await session.commit()


async def test_stage_status_degraded_backfill_query(session_factory) -> None:
    from learning_platform.infrastructure.persistence.models.document_units import (
        STAGE_CONCEPTS,
        STAGE_DEGRADED,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )

    async with session_factory() as session:
        pid = await _process_id(session)
        units = await DocumentUnitRepository(session).create_units(
            pid, [{"kind": "unit", "title": "U1", "page_start": 1, "page_end": 1}]
        )
        statuses = UnitStageStatusRepository(session)
        await statuses.set_status(
            units[0].id,
            STAGE_CONCEPTS,
            STAGE_DEGRADED,
            error_code="llm_unavailable",
            error_message="gateway down",
        )
        owed = await statuses.find_degraded(STAGE_CONCEPTS)
        assert len(owed) == 1
        assert owed[0].error_code == "llm_unavailable"
        await session.commit()
