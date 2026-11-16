"""Pipeline2 runner — prescan → plan → per-unit chain → book attach.

Per unit: scan → enrich → deep_capture → concepts.  A unit failure marks
only that unit (siblings continue).  After all units settle, completed
units attach to the book.  Every page commit is durable; reruns skip
finished work.
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.core.source_identity import stable_doc_id

_LOG = logging.getLogger(__name__)


async def run_pagewise(
    process_id: UUID,
    abs_path: str,
    session_factory: async_sessionmaker,
) -> dict[str, int]:
    """Execute the pipeline2 chain for one document process row.

    Returns a summary (units_total / units_complete / units_failed /
    attached) so the poller can mark the process completed, retry partial
    work, or fail it.  Heartbeats land on the process row per unit.
    """
    from learning_platform.infrastructure.persistence.models.document_units import (
        UNIT_COMPLETE,
        UNIT_ENRICHED,
        UNIT_FULL,
        UNIT_SCANNING,
    )
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentUnitRepository,
    )
    from learning_platform.pipeline.pagewise.attach import attach_completed_units
    from learning_platform.pipeline.pagewise.concepts import extract_unit_concepts
    from learning_platform.pipeline.pagewise.deep_capture import deep_capture_unit
    from learning_platform.pipeline.pagewise.enrich import enrich_unit
    from learning_platform.pipeline.pagewise.worker import prescan_and_plan, scan_unit_pages

    async with session_factory() as session:
        units = await prescan_and_plan(session, process_id, abs_path)
        await session.commit()

    doc_id = UUID(stable_doc_id(abs_path)[:32])
    complete = 0
    failed = 0
    for unit in sorted(units, key=lambda u: u.seq):
        async with session_factory() as session:
            proc_repo = DocumentProcessRepository(session)
            unit_repo = DocumentUnitRepository(session)
            fresh = await unit_repo.find_by_id(unit.id)
            if fresh is None or fresh.status not in ("pending", UNIT_SCANNING):
                if fresh is not None and fresh.status in (UNIT_COMPLETE, UNIT_FULL):
                    complete += 1
                continue
            await unit_repo.mark_status(fresh, UNIT_SCANNING)
            await session.commit()
        try:
            async with session_factory() as session:
                proc_repo = DocumentProcessRepository(session)
                unit_repo = DocumentUnitRepository(session)
                current = await unit_repo.find_by_id(unit.id)
                await scan_unit_pages(session, process_id, current, abs_path)
                await enrich_unit(session, process_id, current)
                await deep_capture_unit(session, process_id, current, abs_path)
                await extract_unit_concepts(session, current)
                current = await unit_repo.find_by_id(unit.id)
                await unit_repo.mark_status(current, UNIT_FULL)
                await session.commit()
                complete += 1
                row = await proc_repo.find_by_id(process_id)
                if row is not None:
                    await proc_repo.touch(row, stage=f"pagewise_unit_{complete}")
                    await session.commit()
        except Exception:  # noqa: BLE001 — per-unit failure, rest continue
            _LOG.exception("pagewise chain failed for unit %s", unit.id)
            failed += 1
            async with session_factory() as session:
                proc_repo = DocumentProcessRepository(session)
                unit_repo = DocumentUnitRepository(session)
                current = await unit_repo.find_by_id(unit.id)
                if current is not None:
                    await unit_repo.mark_failed(current, "unit chain error")
                row = await proc_repo.find_by_id(process_id)
                if row is not None:
                    await proc_repo.touch(row)
                await session.commit()
            continue

    async with session_factory() as session:
        proc_repo = DocumentProcessRepository(session)
        unit_repo = DocumentUnitRepository(session)
        row = await proc_repo.find_by_id(process_id)
        # Persist figure images before attach: deep capture strips image
        # bytes from page rows, and attach hydrates by (document, node id).
        # Without this call hydrate finds nothing and book figures render
        # empty — persist was previously only exercised by unit tests.
        try:
            from learning_platform.pipeline.pagewise.images import (
                persist_figure_images,
            )
            from learning_platform.infrastructure.persistence.repositories.document_units import (
                DocumentPageRepository as _PageRepo,
            )

            page_repo = _PageRepo(session)
            all_rows: list = []
            for u in await unit_repo.find_by_process(process_id):
                all_rows.extend(await page_repo.find_by_unit(u.id))
            persisted = await persist_figure_images(session, doc_id, abs_path, all_rows)
            _LOG.info("persisted %d figure images for process %s", persisted, process_id)
            await session.commit()
        except Exception:  # noqa: BLE001 — figures are enhancement, never block attach
            _LOG.exception("figure persistence failed for process %s", process_id)
        attached = await attach_completed_units(session, process_id, doc_id)
        units = await unit_repo.find_by_process(process_id)
        if row is not None:
            finished = [u for u in units if u.status in (UNIT_COMPLETE, UNIT_FULL, UNIT_ENRICHED)]
            if units and len(finished) == len(units):
                await proc_repo.record_stage_completed(row, "pagewise_scan")
            elif attached:
                await proc_repo.record_stage_completed(row, "pagewise_book_partial")
            await session.commit()
    _LOG.info("pagewise run done for process %s", process_id)
    return {
        "units_total": len(units),
        "units_complete": complete,
        "units_failed": failed,
        "attached": attached,
    }


async def backfill_concepts(session_factory: async_sessionmaker) -> int:
    """Rerun LLM-degraded concept stages when the gateway is reachable."""
    from learning_platform.pipeline.pagewise.backfill import reconcile_degraded_concepts

    return await reconcile_degraded_concepts(session_factory)
