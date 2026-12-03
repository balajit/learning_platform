"""Pipeline2 book attach — completed units become a semantic Book revision.

Reassembles completed units so late units refresh the immutable revision.
Units whose stages are all complete attach as non-partial and bump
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
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.models.document import CanonicalDocument
    from learning_platform.models.page_context import PageContext
    from learning_platform.pipeline.document.structure import _stage_pagewise_run
    from learning_platform.pipeline.document.units import stabilize_unit_ids
    from learning_platform.pipeline.pagewise.images import hydrate_figures_with_inventory
    from learning_platform.pipeline.pagewise.nodes import pages_from_rows
    from learning_platform.stages.unit_builder.builder import LearningUnitBuilder

    unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
    page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]

    units = await unit_repo.find_by_process(process_id)
    ready = [u for u in units if u.status in (UNIT_ENRICHED, UNIT_FULL, UNIT_COMPLETE)]
    if not ready:
        return 0

    process = await DocumentProcessRepository(session).find_by_id(process_id)  # type: ignore[arg-type]
    if process is None or process.document_id != document_id:
        raise ValueError("DocumentProcessRow does not identify the requested canonical document")
    if process.processing_run_id is None:
        raise ValueError("DocumentProcessRow has no associated ProcessingRun")

    builder = unit_builder or LearningUnitBuilder()
    all_pages: list[PageContext] = []
    for unit in sorted(ready, key=lambda u: u.seq):
        rows = await page_repo.find_by_unit(unit.id)
        all_pages.extend(pages_from_rows(rows))
    learning_units = builder.build_pages(all_pages)  # type: ignore[union-attr]
    if not learning_units:
        return 0

    nodes = [n for p in all_pages for n in p.nodes]
    stabilize_unit_ids(learning_units, document_id)
    title = process.abs_path.rsplit("/", 1)[-1] or process.abs_path
    document = CanonicalDocument(source=process.abs_path, title=title, nodes=nodes)
    document = document.model_copy(update={"id": document_id})
    (
        processing_run_id,
        snapshot,
        revision_document,
        run_units,
        _process,
    ) = await _stage_pagewise_run(
        session,
        process_id,
        document_id,
        document,
        learning_units,
    )
    _, persisted_image_node_ids = await hydrate_figures_with_inventory(
        session,
        document_id,
        nodes,
        processing_run_id=processing_run_id,
    )
    from learning_platform.infrastructure.persistence.repositories.concept import (
        ConceptRepository,
    )
    from learning_platform.models.book import BookSourceProvenance

    concept_map, concept_version_bindings = await ConceptRepository(
        session
    ).find_by_run_with_version_bindings(document_id, processing_run_id)

    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )
    from learning_platform.stages.book_assembler.assembler import BookAssembler

    revision = BookAssembler().assemble(
        run_units,
        revision_document,
        revision_number=await BookRepository(session).next_revision_number(document_id),
        verified_asset_source_node_ids=set(persisted_image_node_ids),
        source_snapshot_id=snapshot.id,
        source_provenance=BookSourceProvenance(
            source_document_id=snapshot.document_id,
            processing_run_id=snapshot.processing_run_id,
            source_snapshot_id=snapshot.id,
            source_snapshot_digest=snapshot.source_digest,
            source_type=snapshot.source_type,
            source_archive_id=snapshot.source_archive_id,
        ),
        concept_map=concept_map,
        concept_version_bindings=concept_version_bindings,
        processing_run_id=processing_run_id,
    )
    assessment = await validate_and_record_book_study_plan(
        session,  # type: ignore[arg-type]
        revision,
        run_units,
        source_label=process.abs_path,
        source_full=process.abs_path,
        document_process_id=process_id,
        processing_run_id=processing_run_id,
        enqueue_agent=False,
    )
    pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)  # type: ignore[arg-type]
    if assessment.processing_run_id != processing_run_id or (
        pointer is None or pointer.processing_run_id != processing_run_id
    ):
        return 0

    attached = 0
    for unit in ready:
        unit_stages = await statuses.find_by_unit(unit.id)
        non_attach = [s for s in unit_stages if s.stage != STAGE_BOOK_ATTACH]
        partial = any(s.status != STAGE_COMPLETE for s in non_attach)
        await statuses.set_status(unit.id, STAGE_BOOK_ATTACH, STAGE_COMPLETE)
        await unit_repo.mark_status(unit, UNIT_COMPLETE)
        await unit_repo.bump_version(unit, partial=partial)
        attached += 1
    _LOG.info("book_attach: %d units attached for process %s", attached, process_id)
    return attached
