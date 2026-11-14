"""Pipeline2 runner — drives prescan → plan → per-unit scan for one process row.

Enrich / deep-capture / concepts / book-attach stages plug in as additional
per-unit passes over the same tables (see worker helpers).
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

_LOG = logging.getLogger(__name__)


async def run_pagewise(
    process_id: UUID,
    abs_path: str,
    session_factory: async_sessionmaker,
) -> None:
    """Execute the pipeline2 scan phase for one document process row."""
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentUnitRepository,
    )
    from learning_platform.pipeline.pagewise.worker import prescan_and_plan, scan_unit_pages

    async with session_factory() as session:
        proc_repo = DocumentProcessRepository(session)
        row = await proc_repo.find_by_id(process_id)
        if row is None:
            return
        units = await prescan_and_plan(session, process_id, abs_path)
        await session.commit()

    for unit in sorted(units, key=lambda u: u.seq):
        async with session_factory() as session:
            unit_repo = DocumentUnitRepository(session)
            fresh = await unit_repo.find_by_process(process_id)
            current = next((u for u in fresh if u.id == unit.id), None)
            if current is None or current.status != "pending":
                continue
            await unit_repo.mark_status(current, "scanning")
            await session.commit()
        try:
            async with session_factory() as session:
                unit_repo = DocumentUnitRepository(session)
                current = await unit_repo.find_by_id(unit.id)
                await scan_unit_pages(session, process_id, current, abs_path)
                await unit_repo.mark_status(current, "enriched")
                await session.commit()
        except Exception as exc:  # noqa: BLE001 — per-unit failure, rest continue
            _LOG.exception("pagewise scan failed for unit %s", unit.id)
            async with session_factory() as session:
                unit_repo = DocumentUnitRepository(session)
                current = await unit_repo.find_by_id(unit.id)
                if current is not None:
                    await unit_repo.mark_failed(current, str(exc))
                    await session.commit()

    async with session_factory() as session:
        proc_repo = DocumentProcessRepository(session)
        unit_repo = DocumentUnitRepository(session)
        row = await proc_repo.find_by_id(process_id)
        units = await unit_repo.find_by_process(process_id)
        if row is not None:
            if all(u.status in ("enriched", "full", "complete") for u in units):
                await proc_repo.record_stage_completed(row, "pagewise_scan")
            await session.commit()
