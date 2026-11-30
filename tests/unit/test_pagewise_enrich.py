"""Enrich worker test — normalize + detectors on a real scanned unit."""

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


async def test_enrich_unit_roundtrip(session_factory, albert_pdf) -> None:
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.pipeline.pagewise import prescan_and_plan, scan_unit_pages
    from learning_platform.pipeline.pagewise.enrich import enrich_unit

    async with session_factory() as session:
        proc = DocumentProcessRow(
            source="albert_50p.pdf", abs_path=str(albert_pdf), status="processing"
        )
        session.add(proc)
        await session.flush()

        units = await prescan_and_plan(session, proc.id, str(albert_pdf))
        await session.commit()
        first = sorted(units, key=lambda u: u.seq)[0]
        await scan_unit_pages(session, proc.id, first, str(albert_pdf))
        await session.commit()

        n = await enrich_unit(session, proc.id, first)
        await session.commit()
        assert n >= 1

        rows = await DocumentPageRepository(session).find_by_unit(first.id)
        assert all(r.depth == "enriched" for r in rows)
        # Nodes are now canonical DocumentNode dicts (Paragraph content).
        sample = rows[0].nodes_json
        assert isinstance(sample, list) and sample
        assert sample[0]["content"]["type"] == "paragraph"

        statuses = await UnitStageStatusRepository(session).find_by_unit(first.id)
        assert {s.stage: s.status for s in statuses}["enrich"] == "complete"
