"""Pipeline2 per-unit enrichment — normalizer + detectors on unit pages.

Builds a unit-scoped ``CanonicalDocument`` from the lightweight page nodes
stored by the scan pass, runs the shared ``StructuralNormalizer`` and
``SemanticEnricher`` (same implementations as pipeline1, new call sites —
no forks), then writes enriched nodes back to ``lp_document_pages`` with
``depth='enriched'``.  Detector failures are best-effort (engine default);
a unit-level failure marks the stage ``failed`` without touching siblings.
"""

from __future__ import annotations

import logging
from uuid import UUID

_LOG = logging.getLogger(__name__)


def build_unit_document(unit: object, page_rows: list[object]) -> object:
    """Assemble a unit-scoped CanonicalDocument from stored page nodes."""
    from learning_platform.models.document import (
        BoundingBox,
        CanonicalDocument,
        DocumentMetadata,
        DocumentNode,
        Paragraph,
        StyledText,
        TextRun,
    )

    nodes: list[DocumentNode] = []
    for prow in sorted(page_rows, key=lambda r: r.page_no):  # type: ignore[union-attr]
        for entry in prow.nodes_json or []:  # type: ignore[union-attr]
            if not isinstance(entry, dict) or not str(entry.get("text", "")).strip():
                continue
            bbox = entry.get("bbox") or [0, 0, 0, 0]
            nodes.append(
                DocumentNode(
                    content=Paragraph(
                        text=StyledText(
                            runs=[TextRun(text=str(entry["text"]))]
                        ),
                        metadata={
                            "font": str(entry.get("font", "")),
                            "size": float(entry.get("size", 0) or 0),
                        },
                    ),
                    page=int(prow.page_no),  # type: ignore[union-attr]
                    bbox=BoundingBox(
                        x=float(bbox[0]),
                        y=float(bbox[1]),
                        width=max(0.0, float(bbox[2]) - float(bbox[0])),
                        height=max(0.0, float(bbox[3]) - float(bbox[1])),
                    ),
                    metadata={"pagewise": True, "unit_id": str(unit.id)},  # type: ignore[union-attr]
                )
            )
    title = getattr(unit, "title", "") or f"Unit {getattr(unit, 'seq', 0)}"
    return CanonicalDocument(
        source=f"pagewise:{getattr(unit, 'id', '')}",
        title=str(title),
        metadata=DocumentMetadata(title=str(title)),
        nodes=nodes,
    )


def default_enricher() -> object:
    """Shared detector set (same classes pipeline1 detectors come from)."""
    from learning_platform.stages.enricher.detectors import (
        CalloutDetector,
        CrossReferenceDetector,
        DefinitionDetector,
        EquationAssociationDetector,
        ExampleDetector,
        ExerciseDetector,
        FigureAssociationDetector,
        KeyTermDetector,
        ObjectiveDetector,
        SummaryDetector,
    )
    from learning_platform.stages.enricher.engine import EnrichmentEngine
    from learning_platform.stages.enricher.semantic import SemanticEnricher

    engine = EnrichmentEngine(
        detectors=[
            DefinitionDetector(),
            KeyTermDetector(),
            ObjectiveDetector(),
            ExampleDetector(),
            ExerciseDetector(),
            CalloutDetector(),
            SummaryDetector(),
            FigureAssociationDetector(),
            EquationAssociationDetector(),
            CrossReferenceDetector(),
        ]
    )
    return SemanticEnricher(engine=engine)


async def enrich_unit(
    session: object,
    process_id: UUID,
    unit: object,
    *,
    normalizer: object | None = None,
    enricher: object | None = None,
) -> int:
    """Normalize + enrich one unit's pages; persist per page. Returns pages done."""
    from learning_platform.infrastructure.persistence.models.document_units import (
        PAGE_ENRICHED,
        STAGE_COMPLETE,
        STAGE_ENRICH,
        STAGE_FAILED,
        STAGE_PROCESSING,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.models.page_context import build_page_contexts
    from learning_platform.stages.normalizer.structural import StructuralNormalizer

    page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
    unit_id = unit.id  # type: ignore[union-attr]
    await statuses.set_status(unit_id, STAGE_ENRICH, STAGE_PROCESSING)

    try:
        rows = await page_repo.find_by_unit(unit_id)
        rows = [r for r in rows if r.nodes_json]
        if not rows:
            await statuses.set_status(unit_id, STAGE_ENRICH, STAGE_COMPLETE)
            return 0
        document = build_unit_document(unit, rows)
        document = (normalizer or StructuralNormalizer()).normalize(document)
        pages = build_page_contexts(document)
        pages = (enricher or default_enricher()).enrich_pages(pages)

        by_page: dict[int, list] = {}
        for page in pages:
            by_page.setdefault(page.page_number, []).extend(page.nodes)
        count = 0
        for prow in rows:
            nodes = by_page.get(prow.page_no, [])
            await page_repo.upsert_page(
                process_id,
                prow.page_no,
                depth=PAGE_ENRICHED,
                nodes_json=[n.model_dump(mode="json") for n in nodes] or prow.nodes_json,
            )
            count += 1
            await session.commit()  # type: ignore[union-attr]
        await statuses.set_status(unit_id, STAGE_ENRICH, STAGE_COMPLETE)
        _LOG.info("enrich: unit %s complete (%d pages)", unit_id, count)
        return count
    except Exception as exc:  # noqa: BLE001 — per-unit failure, siblings continue
        _LOG.exception("enrich failed for unit %s", unit.id)  # type: ignore[union-attr]
        await statuses.set_status(
            unit.id, STAGE_ENRICH, STAGE_FAILED, error_message=str(exc)  # type: ignore[union-attr]
        )
        await session.commit()  # type: ignore[union-attr]
        return 0
