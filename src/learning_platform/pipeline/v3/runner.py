"""Pipeline 3 runner — prescan → segment → detect → resolve → verify → structure → attach.

Mirrors the Pipeline 2 staged/checkpoint shape (per-unit durability, degraded
semantics) so ops tooling transfers. Differences:

* Stages operate on the unified layout model (Page → Column → Block → Line),
  persisted as ``{"pipeline": 3, "layout": {...}}`` envelopes in page rows.
  Pipeline 2 code never reads Pipeline 3 process rows (poller routes by
  run_mode; books/images key off the namespaced document id).
* VERIFY findings ride on the layout; a failing page degrades its unit.
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.pipeline.v3 import RUN_MODE
from learning_platform.pipeline.v3.identity import pipeline_doc_id
from learning_platform.pipeline.v3.models import PageLayout

_LOG = logging.getLogger(__name__)

STAGE_SEGMENT = "segment"
STAGE_DETECT = "detect"
STAGE_RESOLVE = "resolve"
STAGE_VERIFY = "verify"
STAGE_STRUCTURE = "structure"
STAGE_ATTACH = "attach"


async def run_pipeline3(
    process_id: UUID,
    abs_path: str,
    session_factory: async_sessionmaker,
) -> dict[str, int]:
    """Execute the Pipeline 3 chain for one document process row."""
    from learning_platform.infrastructure.persistence.models.document_units import (
        STAGE_COMPLETE,
        STAGE_DEGRADED,
        UNIT_COMPLETE,
    )
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.pipeline.pagewise.worker import prescan_and_plan

    async with session_factory() as session:
        units = await prescan_and_plan(session, process_id, abs_path)
        await session.commit()

    doc_id = pipeline_doc_id(abs_path)
    _LOG.info("pipeline3: process %s -> namespaced document %s", process_id, doc_id)

    all_layouts: list[PageLayout] = []
    complete = failed = 0
    for unit in sorted(units, key=lambda u: u.seq):
        try:
            # Resume-safety: a unit already complete for this process keeps
            # its persisted layouts — reload them instead of re-running the
            # page chain (retry after partial failure stays cheap).
            if getattr(unit, "status", None) == UNIT_COMPLETE:
                reloaded = await _load_unit_layouts(
                    session_factory, process_id, unit
                )
                if reloaded:
                    all_layouts.extend(reloaded)
                    complete += 1
                    continue
            async with session_factory() as session:
                page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
                statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
                unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
                layouts = await _process_unit_pages(
                    session, page_repo, process_id, unit, abs_path,
                )
                await statuses.set_status(unit.id, STAGE_SEGMENT, STAGE_COMPLETE)
                await statuses.set_status(unit.id, STAGE_DETECT, STAGE_COMPLETE)
                await statuses.set_status(unit.id, STAGE_RESOLVE, STAGE_COMPLETE)
                if any(f.severity == "fail" for lay in layouts for f in lay.findings):
                    await statuses.set_status(
                        unit.id, STAGE_VERIFY, STAGE_DEGRADED,
                        error_message="page verdict fail; see layout findings",
                    )
                else:
                    await statuses.set_status(unit.id, STAGE_VERIFY, STAGE_COMPLETE)
                await unit_repo.mark_status(unit, "complete")
                await session.commit()  # type: ignore[union-attr]
            all_layouts.extend(layouts)
            complete += 1
        except Exception:  # noqa: BLE001 — per-unit failure, siblings continue
            _LOG.exception("pipeline3: unit %s failed", unit.id)
            try:
                async with session_factory() as session:
                    unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
                    failed_row = await unit_repo.find_by_id(unit.id)  # type: ignore[attr-defined]
                    if failed_row is not None:
                        await unit_repo.mark_failed(failed_row, "unit processing raised")
                    await session.commit()  # type: ignore[union-attr]
            except Exception:  # noqa: BLE001 — status bookkeeping never blocks
                _LOG.exception("pipeline3: unit failure bookkeeping failed")
            failed += 1

    attached = 0
    if all_layouts:
        try:
            async with session_factory() as session:
                from learning_platform.pipeline.v3.structure import attach_book

                attached = await attach_book(session, process_id, doc_id, all_layouts, abs_path)
                statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
                for unit in units:
                    await statuses.set_status(
                        unit.id, STAGE_ATTACH,
                        STAGE_COMPLETE if attached else STAGE_DEGRADED,
                    )
                await session.commit()  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001 — attach failure must not lose page work
            _LOG.exception("pipeline3: attach failed for process %s", process_id)
    _ = RUN_MODE
    return {"units_total": len(units), "units_complete": complete,
            "units_failed": failed, "attached": attached}


async def _load_unit_layouts(
    session_factory: async_sessionmaker,
    process_id: UUID,
    unit: object,
) -> list[PageLayout]:
    """Reload persisted v3 layouts for an already-complete unit.

    Returns [] when any page lacks a valid pipeline-3 envelope, in which
    case the caller re-runs the unit instead of trusting partial state.
    """
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
    )

    async with session_factory() as session:
        page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
        rows = await page_repo.find_by_unit(unit.id)  # type: ignore[union-attr]
    layouts: list[PageLayout] = []
    for row in sorted(rows, key=lambda r: r.page_no):
        env = getattr(row, "nodes_json", None)
        layout_dict = env.get("layout") if isinstance(env, dict) else None
        if not isinstance(layout_dict, dict) or env.get("pipeline") != 3:
            return []
        try:
            layouts.append(PageLayout.model_validate(layout_dict))
        except Exception:  # noqa: BLE001 — corrupt envelope means re-run
            return []
    return layouts


async def _process_unit_pages(
    session: object, page_repo: object, process_id: UUID, unit: object, abs_path: str,
) -> list[PageLayout]:
    """Segment → detect → resolve → verify every page of one unit."""
    import asyncio

    import pymupdf

    from learning_platform.infrastructure.persistence.models.document_units import PAGE_FULL
    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page
    from learning_platform.pipeline.v3.verify import verify_layout

    start, end = int(unit.page_start), int(unit.page_end)  # type: ignore[attr-defined]

    def one(pno: int) -> PageLayout:
        with pymupdf.open(abs_path) as doc:
            page = doc[pno - 1]
            layout = segment_page(page)
            layout = detect_page(layout, page)
            layout = resolve_page(layout, page)
            return verify_layout(abs_path, layout)

    layouts = await asyncio.gather(*(asyncio.to_thread(one, p) for p in range(start, end + 1)))
    for layout in layouts:
        await page_repo.upsert_page(  # type: ignore[union-attr]
            process_id,
            layout.page_no,
            unit_id=unit.id,  # type: ignore[union-attr]
            depth=PAGE_FULL,
            nodes_json={"pipeline": 3, "layout": layout.model_dump(mode="json")},  # type: ignore[arg-type]
        )
    return list(layouts)
