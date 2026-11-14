"""Pipeline2 deep capture — Docling on needs-based page batches.

Pure-text pages skip Docling entirely (nothing to gain).  Remaining pages
are grouped by need (tables → ACCURATE structure, formulas → code
enrichment, images → picture extraction, no-text → OCR) so expensive
options run only where they pay.  Deep nodes merge into the stored page
rows (``depth='full'``); raw image bytes are replaced by a length marker
until the image-persistence pass lands (see ``lp_document_images``).
"""

from __future__ import annotations

import logging
from uuid import UUID

_LOG = logging.getLogger(__name__)


def batch_key(page: object) -> str | None:
    """Needs profile for one page row, or None when Docling adds nothing."""
    if getattr(page, "needs_ocr", False):
        return "ocr"
    if getattr(page, "likely_table", False):
        return "table"
    if getattr(page, "likely_formula", False):
        return "formula"
    if getattr(page, "image_count", 0) > 0 or getattr(page, "has_vector_drawings", False):
        return "image"
    return None


def plan_batches(pages: list[object], *, max_batch: int = 5) -> list[list[object]]:
    """Group pages by needs profile, preserving page order within a batch."""
    groups: dict[str, list[object]] = {}
    for page in sorted(pages, key=lambda r: r.page_no):  # type: ignore[union-attr]
        key = batch_key(page)
        if key is None:
            continue
        groups.setdefault(key, []).append(page)
    batches: list[list[object]] = []
    for key in ("ocr", "table", "formula", "image"):
        group = groups.get(key, [])
        batches.extend(group[i : i + max_batch] for i in range(0, len(group), max_batch))
    return batches


def _strip_image_bytes(node_dict: dict) -> dict:
    content = node_dict.get("content")
    if isinstance(content, dict) and isinstance(content.get("image_base64"), str):
        content = dict(content)
        content["image_bytes_len"] = len(content.pop("image_base64"))
        node_dict = dict(node_dict, content=content)
    return node_dict


async def deep_capture_unit(
    session: object,
    process_id: UUID,
    unit: object,
    abs_path: str,
    *,
    parser: object | None = None,
    commit_each_batch: bool = True,
) -> int:
    """Run Docling batches for one unit; merge deep nodes per page.

    Returns the number of pages raised to ``depth='full'``.  ``parser``
    defaults to ``Parser2Adapter``; tests inject a fake.
    """
    from learning_platform.infrastructure.persistence.models.document_units import (
        PAGE_FULL,
        STAGE_COMPLETE,
        STAGE_DEEP_CAPTURE,
        STAGE_FAILED,
        STAGE_PROCESSING,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        UnitStageStatusRepository,
    )

    page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
    unit_id: UUID = unit.id  # type: ignore[union-attr]
    await statuses.set_status(unit_id, STAGE_DEEP_CAPTURE, STAGE_PROCESSING)
    try:
        import asyncio

        rows = await page_repo.find_by_unit(unit_id)
        batches = plan_batches(rows)
        _LOG.info("deep_capture: unit %s -> %d batches", unit_id, len(batches))
        if parser is None:
            from learning_platform.stages.parser2 import Parser2Adapter

            parser = Parser2Adapter()
        done = 0
        for batch in batches:
            merged = await asyncio.to_thread(
                _run_batch, parser, abs_path, [r.page_no for r in batch]
            )
            for prow, nodes in zip(batch, merged, strict=True):
                await page_repo.upsert_page(
                    process_id,
                    prow.page_no,
                    depth=PAGE_FULL,
                    nodes_json=[_strip_image_bytes(n) for n in nodes],
                )
                done += 1
            if commit_each_batch:
                await session.commit()  # type: ignore[union-attr]
        await statuses.set_status(unit_id, STAGE_DEEP_CAPTURE, STAGE_COMPLETE)
        return done
    except Exception as exc:  # noqa: BLE001 — per-unit failure, siblings continue
        _LOG.exception("deep_capture failed for unit %s", unit_id)
        await statuses.set_status(
            unit_id, STAGE_DEEP_CAPTURE, STAGE_FAILED, error_message=str(exc)
        )
        await session.commit()  # type: ignore[union-attr]
        return 0


def _run_batch(
    parser: object, abs_path: str, page_nos: list[int]
) -> list[list[dict]]:
    """Splice a batch into a temp PDF, parse, map nodes back to pages."""
    import tempfile
    from pathlib import Path

    import pymupdf

    src = pymupdf.open(abs_path)
    try:
        tmp = pymupdf.open()
        # One insert per page preserves batch order for non-contiguous sets.
        for pno in page_nos:
            tmp.insert_pdf(src, from_page=pno - 1, to_page=pno - 1)
        with tempfile.TemporaryDirectory() as tmpdir:
            batch_pdf = str(Path(tmpdir) / "batch.pdf")
            tmp.save(batch_pdf)
            envelope = parser.parse(batch_pdf)  # type: ignore[union-attr]
        from learning_platform.pipeline.pagewise.nodes import flatten_nodes
        from learning_platform.pipeline.pagewise.scripts import polish_page_nodes

        doc = envelope.documents[0]
        flat = flatten_nodes(
            [node.model_dump(mode="json") for node in doc.nodes]
        )
        by_page: dict[int, list[dict]] = {pno: [] for pno in page_nos}
        dropped = 0
        for dumped in flat:
            idx = int(dumped.get("page", 0) or 0) - 1
            if 0 <= idx < len(page_nos):
                # Stamp the true PDF page: the parser only saw batch positions.
                dumped["page"] = page_nos[idx]
                by_page[page_nos[idx]].append(dumped)
            else:
                dropped += 1
        if dropped:
            _LOG.warning(
                "deep_capture: dropped %d node(s) with unknown batch page (batch=%s)",
                dropped,
                page_nos,
            )
        polished: dict[int, list[dict]] = {}
        for batch_idx, pno in enumerate(page_nos):
            try:
                polished[pno] = polish_page_nodes(tmp[batch_idx], flatten_nodes(by_page[pno]))
            except Exception:  # noqa: BLE001 — polish is best-effort
                _LOG.debug("polish failed for page %s; keeping raw nodes", pno)
                polished[pno] = by_page[pno]
        return [polished[pno] for pno in page_nos]
    finally:
        tmp.close()
        src.close()
