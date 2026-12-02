"""Pagewise figure images — render, persist, hydrate.

Deep-capture strips image bytes before persisting page rows (storing
megabytes of base64 in ``nodes_json`` would bloat every page write).
Instead, figure regions are rasterized straight from the source PDF with
PyMuPDF (fast, no ML) and stored in ``lp_document_images`` keyed by node
id.  Attach hydrates them back onto figure nodes before assembly, the
same way ``BookPipeline`` does for pipeline1.
"""

from __future__ import annotations

import logging
from uuid import UUID

_LOG = logging.getLogger(__name__)

_DEFAULT_DPI = 150
_MAX_SIDE_PX = 2000


def render_figure_png(page: object, bbox: tuple, dpi: int = _DEFAULT_DPI) -> bytes | None:
    """Rasterize a figure bbox to PNG bytes (points → pixmap)."""
    try:
        import pymupdf
    except ImportError:  # noqa: BLE001 — no renderer available
        return None
    x0, y0, x1, y1 = bbox
    if x1 <= x0 or y1 <= y0:
        return None
    rect = pymupdf.Rect(x0, y0, x1, y1)
    # Bound output size for full-page figures.
    zoom = dpi / 72.0
    zoom = min(zoom, _MAX_SIDE_PX / max(rect.width, rect.height, 1.0))
    if zoom <= 0:
        return None
    try:
        pix = page.get_pixmap(clip=rect, matrix=pymupdf.Matrix(zoom, zoom))
        return pix.tobytes("png")
    except Exception:  # noqa: BLE001 — corrupt region; skip, don't fail the unit
        _LOG.debug("figure render failed for bbox %s", bbox, exc_info=True)
        return None


async def persist_figure_images(
    session: object,
    document_id: UUID,
    abs_path: str,
    rows: list,
    *,
    processing_run_id: UUID,
    source_snapshot_id: UUID,
    dpi: int = _DEFAULT_DPI,
) -> int:
    """Render + persist image rows for figure nodes lacking image data.

    Assets are append-only under the exact ProcessingRun and canonical source
    snapshot. This helper never commits.
    """
    from learning_platform.infrastructure.persistence.repositories.document_image import (
        DocumentImageRepository,
    )
    from learning_platform.models.document import DocumentNode

    nodes: list[DocumentNode] = []
    for prow in rows:
        for entry in prow.nodes_json or []:
            if not isinstance(entry, dict):
                continue
            if entry.get("content", {}).get("type") != "figure":
                continue
            try:
                node = DocumentNode.model_validate(entry)
            except Exception:  # noqa: BLE001 — skip corrupt node dicts
                continue
            nodes.append(node)
    if not nodes:
        return 0

    try:
        import pymupdf

        doc = pymupdf.open(abs_path)
    except Exception:  # noqa: BLE001 — unavailable/corrupt source has no renderable assets
        _LOG.warning("cannot open source PDF for figure rendering: %s", abs_path, exc_info=True)
        return 0
    try:
        rendered = 0
        for node in nodes:
            bbox = node.bbox
            page_no = int(getattr(node, "page", 0) or 0)
            if page_no < 1 or page_no > len(doc):
                continue
            data = render_figure_png(
                doc[page_no - 1],
                (bbox.x, bbox.y, bbox.x + bbox.width, bbox.y + bbox.height),
                dpi,
            )
            if data is None:
                continue
            node.content.image_base64 = data
            node.content.format = "PNG"
            try:
                from learning_platform.infrastructure.persistence.repositories.document_image import (
                    stamp_figure_dims,
                )

                stamp_figure_dims(node.content, data)
            except Exception:  # noqa: BLE001 — dims never block persist
                pass
            rendered += 1
    finally:
        doc.close()
    if not rendered:
        return 0
    repo = DocumentImageRepository(session)  # type: ignore[arg-type]
    count = await repo.save_for_snapshot(document_id, processing_run_id, source_snapshot_id, nodes)
    _LOG.info(
        "persisted %d figure images for document %s run %s",
        count,
        document_id,
        processing_run_id,
    )
    return count


async def hydrate_figures(
    session: object,
    document_id: UUID,
    nodes: list,
    *,
    processing_run_id: UUID,
) -> int:
    """Restore image bytes from one exact run snapshot."""
    count, _ = await hydrate_figures_with_inventory(
        session, document_id, nodes, processing_run_id=processing_run_id
    )
    return count


async def hydrate_figures_with_inventory(
    session: object,
    document_id: UUID,
    nodes: list,
    *,
    processing_run_id: UUID,
) -> tuple[int, frozenset[UUID]]:
    """Restore from one exact run and return the persisted figure-node inventory."""
    from learning_platform.infrastructure.persistence.repositories.document_image import (
        DocumentImageRepository,
    )

    repo = DocumentImageRepository(session)  # type: ignore[arg-type]
    return await repo.hydrate_run_images_with_inventory(document_id, processing_run_id, nodes)
