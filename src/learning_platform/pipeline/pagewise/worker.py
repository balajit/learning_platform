"""Pipeline2 pagewise worker — prescan → plan → per-unit page scan.

Each page commits independently to ``lp_document_pages`` (needs catalog +
text nodes), so a 627-page run that dies at page 600 keeps 599 pages.  Units
land in ``lp_document_units``; per-stage outcomes go to
``lp_unit_stage_status`` with ``complete | degraded | failed`` semantics.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import TYPE_CHECKING

from learning_platform.infrastructure.persistence.models.document_units import (
    PAGE_SCANNED,
    STAGE_COMPLETE,
    STAGE_DEGRADED,
    STAGE_FAILED,
    STAGE_PRESCAN,
    STAGE_PROCESSING,
    STAGE_SCAN,
)
from learning_platform.pipeline.pagewise.scripts import recover_line_text
from learning_platform.stages.division import UnitPlan, plan_from_document

_LOG = logging.getLogger(__name__)

if TYPE_CHECKING:
    from uuid import UUID


async def prescan_and_plan(
    session: object,
    process_id: UUID,
    abs_path: str,
    *,
    max_pages: int | None = None,
) -> list[object]:
    """Run the PyMuPDF prescan, persist unit plan + page needs catalog.

    Returns the created unit rows.  Idempotent: existing units for the
    process are reused (resume-safe).
    """
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )

    unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
    existing = await unit_repo.find_by_process(process_id)
    if existing:
        _LOG.info("prescan: reusing %d existing units for process %s", len(existing), process_id)
        return existing

    plans, signals, page_count = await _to_thread_plan(abs_path)
    if max_pages is not None:
        if max_pages < 1:
            raise ValueError("max_pages must be at least one page per processing part")
        partitioned: list[object] = []
        for plan in plans:
            start = int(plan.page_start)
            end = int(plan.page_end)
            part = 1
            while start <= end:
                part_end = min(start + max_pages - 1, end)
                partitioned.append(
                    replace(
                        plan,
                        title=(
                            plan.title
                            if start == plan.page_start and part_end == end
                            else f"{plan.title} (part {part})"
                        ),
                        page_start=start,
                        page_end=part_end,
                    )
                )
                start = part_end + 1
                part += 1
        plans = partitioned
    _LOG.info("prescan: %s -> %d pages, %d units", abs_path, page_count, len(plans))
    units = await unit_repo.create_units(process_id, [p.to_dict() for p in plans])

    page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
    by_page = {s.page_no: s for s in signals}
    for unit in units:
        for page_no in range(unit.page_start, unit.page_end + 1):
            signal = by_page.get(page_no)
            await page_repo.upsert_page(
                process_id,
                page_no,
                unit_id=unit.id,
                depth=PAGE_SCANNED,
                text_chars=signal.text_chars if signal else 0,
                image_count=signal.image_count if signal else 0,
                has_vector_drawings=bool(signal and signal.has_vector_drawings),
                likely_table=bool(signal and signal.likely_table),
                likely_formula=bool(signal and signal.likely_formula),
                needs_ocr=bool(signal and signal.needs_ocr),
            )
    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
    for unit in units:
        await statuses.set_status(unit.id, STAGE_PRESCAN, STAGE_COMPLETE)
    return units


async def _to_thread_plan(abs_path: str) -> tuple[list[UnitPlan], list[object], int]:
    import asyncio

    return await asyncio.to_thread(plan_from_document, abs_path)


async def scan_unit_pages(
    session: object,
    process_id: UUID,
    unit: object,
    abs_path: str,
    *,
    commit_each_page: bool = True,
) -> int:
    """Run the legacy lightweight text scan for one unit's pages.

    The queued v3 runner is authoritative for native extraction and uses
    ``capture_page()`` before segment/detect/resolve/verify. This callable
    pagewise fallback remains for incremental scan/backfill workflows and
    deliberately emits only its historical lightweight node contract.

    Returns the number of pages scanned.  Each page commits (when the caller
    commits per call) so progress survives crashes mid-unit.
    """
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        UnitStageStatusRepository,
    )

    page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
    await statuses.set_status(unit.id, STAGE_SCAN, STAGE_PROCESSING)  # type: ignore[union-attr]

    import asyncio

    nodes_by_page = await asyncio.to_thread(
        _extract_unit_nodes,
        abs_path,
        unit.page_start,
        unit.page_end,  # type: ignore[union-attr]
    )
    count = 0
    for page_no, nodes in nodes_by_page.items():
        from learning_platform.pipeline.pagewise.scripts import order_columns

        await page_repo.upsert_page(
            process_id,
            page_no,
            unit_id=unit.id,  # type: ignore[union-attr]
            depth=PAGE_SCANNED,
            nodes_json=order_columns(nodes),
        )
        count += 1
        if commit_each_page:
            await session.commit()  # type: ignore[union-attr]
    await statuses.set_status(unit.id, STAGE_SCAN, STAGE_COMPLETE)  # type: ignore[union-attr]
    return count


def _extract_unit_nodes(abs_path: str, page_start: int, page_end: int) -> dict[int, list[dict]]:
    """PyMuPDF word/span extraction for a page range (thread worker)."""
    import pymupdf

    doc = pymupdf.open(abs_path)
    try:
        out: dict[int, list[dict]] = {}
        for page_no in range(page_start, page_end + 1):
            page = doc[page_no - 1]
            nodes: list[dict] = []
            for block in page.get_text("dict").get("blocks", []):
                if "lines" not in block:
                    continue
                for line in block["lines"]:
                    text = (
                        recover_line_text(line)
                        or "".join(s.get("text", "") for s in line.get("spans", "")).strip()
                    )
                    text = text.strip()
                    if not text:
                        continue
                    spans = line.get("spans", [])
                    first = spans[0] if spans else {}
                    nodes.append(
                        {
                            "type": "text",
                            "text": text,
                            "font": str(first.get("font", "")),
                            "size": round(float(first.get("size", 0)), 2),
                            "bbox": [round(v, 1) for v in line.get("bbox", [0, 0, 0, 0])],
                        }
                    )
            out[page_no] = nodes
        return out
    finally:
        doc.close()


async def record_stage_outcome(
    session: object,
    unit_id: UUID,
    stage: str,
    outcome: str,
    *,
    error_code: str | None = None,
    error_message: str | None = None,
) -> None:
    """Record complete/degraded/failed for a unit stage.

    ``degraded`` releases the unit downstream (book/study-plan refresh when
    the capability returns via backfill); only ``failed`` blocks the unit.
    """
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        UnitStageStatusRepository,
    )

    if outcome not in (STAGE_COMPLETE, STAGE_DEGRADED, STAGE_FAILED):
        raise ValueError(f"Unknown outcome {outcome!r}")
    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
    await statuses.set_status(
        unit_id, stage, outcome, error_code=error_code, error_message=error_message
    )
