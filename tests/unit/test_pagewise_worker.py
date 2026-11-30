"""Pagewise worker tests — prescan/plan/scan against a real PDF fixture."""

from __future__ import annotations

import shutil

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


@pytest.fixture
def albert_pdf(tmp_path) -> str:
    try:
        return shutil.copy(
            "tests/unit/fixtures/pdfs/albert_50p.pdf", tmp_path / "albert.pdf"
        )
    except FileNotFoundError:
        pytest.skip("tests/unit/fixtures/pdfs/albert_50p.pdf fixture not present")
    raise AssertionError("unreachable")


async def test_prescan_plan_scan_roundtrip(session_factory, albert_pdf) -> None:
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.pipeline.pagewise import prescan_and_plan, scan_unit_pages

    async with session_factory() as session:
        proc = DocumentProcessRow(
            source="albert_50p.pdf", abs_path=str(albert_pdf), status="processing"
        )
        session.add(proc)
        await session.flush()

        units = await prescan_and_plan(session, proc.id, str(albert_pdf))
        await session.commit()
        assert len(units) >= 2
        # Pages tiled with needs catalog persisted.
        pages = []
        for unit in units:
            pages.extend(await DocumentPageRepository(session).find_by_unit(unit.id))
        assert len(pages) == 50
        assert sum(p.text_chars for p in pages) > 0

        # Idempotent re-run reuses units (resume-safe, no duplicates).
        again = await prescan_and_plan(session, proc.id, str(albert_pdf))
        assert len(again) == len(units)

        # Scan first unit's pages with per-page text nodes.
        first = sorted(units, key=lambda u: u.seq)[0]
        n = await scan_unit_pages(session, proc.id, first, str(albert_pdf))
        await session.commit()
        assert n == first.page_end - first.page_start + 1
        first_pages = await DocumentPageRepository(session).find_by_unit(first.id)
        assert all(
            isinstance(p.nodes_json, list) and len(p.nodes_json) > 0 for p in first_pages
        )

        statuses = await UnitStageStatusRepository(session).find_by_unit(first.id)
        by_stage = {s.stage: s.status for s in statuses}
        assert by_stage.get("scan") == "complete"

        # Other units untouched — crash-safety: partial progress is durable.
        rest = await DocumentUnitRepository(session).find_by_process(proc.id)
        assert len(rest) == len(units)


async def test_prescan_partitions_every_document_page_by_max_pages(
    session_factory, tmp_path,
) -> None:
    import fitz

    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
    )
    from learning_platform.pipeline.pagewise import prescan_and_plan

    pdf = tmp_path / "partitioned.pdf"
    document = fitz.open()
    for index in range(25):
        page = document.new_page(width=200, height=200)
        page.insert_text((20, 40), f"Page {index + 1}", fontsize=12)
    document.save(pdf)
    document.close()

    async with session_factory() as session:
        proc = DocumentProcessRow(
            source="partitioned.pdf", abs_path=str(pdf), status="processing",
        )
        session.add(proc)
        await session.flush()

        units = await prescan_and_plan(session, proc.id, str(pdf), max_pages=10)
        await session.commit()
        ranges = [(unit.page_start, unit.page_end) for unit in units]
        pages = [
            page
            for unit in units
            for page in await DocumentPageRepository(session).find_by_unit(unit.id)
        ]

    assert ranges
    assert all(end - start + 1 <= 10 for start, end in ranges)
    assert sorted((page.page_no for page in pages)) == list(range(1, 26))


async def test_degraded_outcome_releases_unit(session_factory) -> None:
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.models.document_units import STAGE_CONCEPTS
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.pipeline.pagewise import record_stage_outcome

    async with session_factory() as session:
        proc = DocumentProcessRow(source="x.pdf", abs_path="/tmp/x.pdf", status="processing")
        session.add(proc)
        await session.flush()
        units = await DocumentUnitRepository(session).create_units(
            proc.id, [{"kind": "unit", "title": "U", "page_start": 1, "page_end": 2}]
        )
        await record_stage_outcome(
            session,
            units[0].id,
            STAGE_CONCEPTS,
            "degraded",
            error_code="llm_unavailable",
            error_message="gateway down",
        )
        await session.commit()
        owed = await UnitStageStatusRepository(session).find_degraded(STAGE_CONCEPTS)
        assert len(owed) == 1
        with pytest.raises(ValueError):
            await record_stage_outcome(session, units[0].id, STAGE_CONCEPTS, "bogus")
