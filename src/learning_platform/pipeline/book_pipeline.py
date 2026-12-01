"""Book assembly pipeline.

Reads persisted document artifacts (CanonicalDocument, learning units)
for a given document_id, assembles a CanonicalBook, and persists it.

This stage is independent of the document pipeline and can be re-run when the
book assembly logic changes without re-parsing the original document.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from learning_platform.infrastructure.persistence.repositories.agent_process import (
    AgentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.book import (
    BookRepository,
)
from learning_platform.infrastructure.persistence.repositories.document import (
    DocumentRepository,
)
from learning_platform.infrastructure.persistence.repositories.document_image import (
    DocumentImageRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_unit import (
    LearningUnitRepository,
)
from learning_platform.stages.book_assembler.assembler import BookAssembler

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.ext.asyncio import AsyncSession

    from learning_platform.models.book import CanonicalBook
    from learning_platform.models.document import CanonicalDocument
    from learning_platform.models.learning_unit import LearningUnit

_LOG = logging.getLogger(__name__)


class BookPipeline:
    """Assembles and persists a CanonicalBook for a given document."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._assembler = BookAssembler()
        self._book_repo = BookRepository(session)
        self._doc_repo = DocumentRepository(session)
        self._unit_repo = LearningUnitRepository(session)
        self._image_repo = DocumentImageRepository(session)
        self._agent_process_repo = AgentProcessRepository(session)

    async def run(
        self, document_id: UUID, document_process_id: UUID | None = None
    ) -> CanonicalBook:
        """Run the book assembly pipeline for a document.

        Raises:
            ValueError: if the document or its units are not found.
        """
        _LOG.info("BookPipeline: assembling book for document %s", document_id)

        document: CanonicalDocument | None = await self._doc_repo.find_document(document_id)
        if document is None:
            raise ValueError(f"Document {document_id} not found in LP database")

        # Hydrate figure image bytes from lp_document_images before assembling.
        # DocumentRepository strips image_base64 on save; restore it here so
        # BookAssembler can populate ImageItem.data.
        hydrated = await self._image_repo.hydrate_document_images(document_id, document.nodes)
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

        units: list[LearningUnit] = await self._unit_repo.find_by_document(document_id)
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

        book = self._assembler.assemble(units, document)

        if not book.chapters:
            raise ValueError(
                f"Book assembly produced no chapters for document {document_id} "
                f"({len(units)} units)"
            )

        # Use model_copy for Pydantic v2 to stamp the correct document_id
        book = book.model_copy(update={"document_id": document_id})
        from learning_platform.services.book_studyplan_integrity import (
            validate_and_record_book_study_plan,
        )

        book, _integrity = await validate_and_record_book_study_plan(
            self._session,
            book,
            units,
            source_label=document.source,
            source_full=document.source,
            document_process_id=document_process_id,
        )

        await self._book_repo.save_book(book)
        _LOG.info(
            "BookPipeline: saved book for document %s — %d chapters",
            document_id,
            len(book.chapters),
        )

        # Enqueue the agent pipeline
        await self._agent_process_repo.create_entry(
            str(document_id), document_process_id=document_process_id
        )
        _LOG.info(
            "BookPipeline: enqueued agent_process job for document %s",
            document_id,
        )

        return book
