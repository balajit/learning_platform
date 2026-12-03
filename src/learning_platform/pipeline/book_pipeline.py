"""Book assembly pipeline.

Reads persisted document artifacts (CanonicalDocument, learning units)
for a given document_id, assembles a CanonicalBook, and persists it.

This stage is independent of the document pipeline and can be re-run when the
book assembly logic changes without re-parsing the original document.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from learning_platform.infrastructure.persistence.repositories.book import (
    BookRepository,
)
from learning_platform.infrastructure.persistence.repositories.concept import ConceptRepository
from learning_platform.infrastructure.persistence.repositories.document import (
    DocumentRepository,
)
from learning_platform.infrastructure.persistence.repositories.document_image import (
    DocumentImageRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_unit import (
    LearningUnitRepository,
)
from learning_platform.models.book import BookSourceProvenance
from learning_platform.stages.book_assembler.assembler import BookAssembler

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.ext.asyncio import AsyncSession

    from learning_platform.models.book import BookReadinessAssessment
    from learning_platform.models.document import CanonicalDocument
    from learning_platform.models.learning_unit import LearningUnit

_LOG = logging.getLogger(__name__)


class BookPipeline:
    """Assembles and persists a revisioned Book for a given document."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._assembler = BookAssembler()
        self._book_repo = BookRepository(session)
        self._doc_repo = DocumentRepository(session)
        self._unit_repo = LearningUnitRepository(session)
        self._image_repo = DocumentImageRepository(session)

    async def run(
        self,
        document_id: UUID,
        document_process_id: UUID | None = None,
        *,
        processing_run_id: UUID | None = None,
    ) -> BookReadinessAssessment:
        """Run the book assembly pipeline for a document.

        Raises:
            ValueError: if the document or its units are not found.
        """
        _LOG.info("BookPipeline: assembling book for document %s", document_id)

        if processing_run_id is None and document_process_id is not None:
            from learning_platform.infrastructure.persistence.repositories.document_process import (
                DocumentProcessRepository,
            )

            process = await DocumentProcessRepository(self._session).find_by_id(
                document_process_id
            )
            processing_run_id = process.processing_run_id if process is not None else None
        if processing_run_id is None:
            raise ValueError("Book assembly requires an explicit ProcessingRun identity")

        from learning_platform.infrastructure.persistence.repositories.processing_run import (
            ProcessingRunRepository,
        )
        from learning_platform.services.book_studyplan_integrity import (
            require_complete_pipeline_run,
        )

        run = await ProcessingRunRepository(self._session).find_run(processing_run_id)
        if run is None or run.document_id != document_id:
            raise ValueError("BookProcess references a missing or foreign ProcessingRun")
        require_complete_pipeline_run(run)
        document: CanonicalDocument | None = await self._doc_repo.load_source_snapshot_by_run(
            document_id, processing_run_id
        )
        if document is None:
            raise ValueError(f"ProcessingRun {processing_run_id} has no source snapshot")

        # Book assembly reads exact snapshot-scoped images and unit versions.
        snapshot = await self._doc_repo.find_source_snapshot_by_run(document_id, processing_run_id)
        if snapshot is None:
            raise ValueError("ProcessingRun has no canonical source snapshot")
        (
            hydrated,
            persisted_image_node_ids,
        ) = await self._image_repo.hydrate_snapshot_images_with_inventory(
            snapshot.id, document.nodes
        )
        units: list[LearningUnit] = await self._unit_repo.find_by_run(processing_run_id)
        concept_map, concept_version_bindings = await ConceptRepository(
            self._session
        ).find_by_run_with_version_bindings(document_id, processing_run_id)
        _LOG.debug(
            "BookPipeline: document=%s nodes=%d hydrated_images=%d",
            document_id,
            len(document.nodes),
            hydrated,
        )
        _LOG.info(
            "BookPipeline: hydrated %d figure image(s) for document %s",
            hydrated,
            document_id,
        )

        if _LOG.isEnabledFor(logging.DEBUG):
            _LOG.debug(
                "BookPipeline: unit breakdown for document %s: %s",
                document_id,
                len(units),
            )
        _LOG.info(
            "BookPipeline: loaded %d learning units for document %s",
            len(units),
            document_id,
        )

        from learning_platform.services.book_studyplan_integrity import (
            validate_and_record_book_study_plan,
        )

        revision_number = await self._book_repo.next_revision_number(document_id)
        revision = self._assembler.assemble(
            units,
            document,
            revision_number=revision_number,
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
            self._session,
            revision,
            units,
            source_label=document.source,
            source_full=document.source,
            document_process_id=document_process_id,
            processing_run_id=processing_run_id,
        )
        _LOG.info(
            "BookPipeline: saved revision %s assessment %s for document %s — readiness=%s",
            assessment.book_revision_id,
            assessment.id,
            document_id,
            assessment.readiness.learning_readiness.value,
        )
        return assessment
