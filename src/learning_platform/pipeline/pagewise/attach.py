"""Pipeline2 book attach — completed units become book content.

Reassembles the whole book from every completed unit (idempotent:
``save_book`` replaces per document), so a unit finishing late — or
backfilled concepts/full capture landing later — simply refreshes the
book.  Units whose stages are all complete attach as non-partial and bump
``content_version``; the process row records ``pagewise_book``.
"""

from __future__ import annotations

import logging
from uuid import UUID

_LOG = logging.getLogger(__name__)


async def attach_completed_units(
    session: object,
    process_id: UUID,
    document_id: UUID,
    *,
    unit_builder: object | None = None,
) -> int:
    """Assemble book from completed units. Returns units newly attached."""
    from learning_platform.infrastructure.persistence.models.document_units import (
        STAGE_BOOK_ATTACH,
        STAGE_COMPLETE,
        UNIT_COMPLETE,
        UNIT_ENRICHED,
        UNIT_FULL,
    )
    from learning_platform.infrastructure.persistence.repositories.book import (
        BookRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.models.document import CanonicalDocument
    from learning_platform.models.page_context import PageContext
    from learning_platform.pipeline.pagewise.images import hydrate_figures
    from learning_platform.pipeline.pagewise.nodes import pages_from_rows
    from learning_platform.stages.unit_builder.builder import LearningUnitBuilder

    unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
    page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]

    units = await unit_repo.find_by_process(process_id)
    ready = [u for u in units if u.status in (UNIT_ENRICHED, UNIT_FULL, UNIT_COMPLETE)]
    if not ready:
        return 0

    builder = unit_builder or LearningUnitBuilder()
    all_pages: list[PageContext] = []
    for unit in sorted(ready, key=lambda u: u.seq):
        rows = await page_repo.find_by_unit(unit.id)
        all_pages.extend(pages_from_rows(rows))
    learning_units = builder.build_pages(all_pages)  # type: ignore[union-attr]

    nodes = [n for p in all_pages for n in p.nodes]
    await hydrate_figures(session, document_id, nodes)
    title = f"pagewise:{process_id}"
    document = CanonicalDocument(source=title, title=title, nodes=nodes)

    from learning_platform.stages.book_assembler.assembler import BookAssembler

    book = BookAssembler().assemble(learning_units, document)
    book.document_id = document_id
    await BookRepository(session).save_book(book)  # type: ignore[arg-type]

    attached = 0
    for unit in ready:
        unit_stages = await statuses.find_by_unit(unit.id)
        non_attach = [s for s in unit_stages if s.stage != STAGE_BOOK_ATTACH]
        partial = any(s.status != STAGE_COMPLETE for s in non_attach)
        await statuses.set_status(unit.id, STAGE_BOOK_ATTACH, STAGE_COMPLETE)
        await unit_repo.mark_status(unit, UNIT_COMPLETE)
        await unit_repo.bump_version(unit, partial=partial)
        attached += 1
    await session.commit()  # type: ignore[union-attr]
    _LOG.info("book_attach: %d units attached for process %s", attached, process_id)
    return attached
