"""Document persistence — application-layer boundary for domain artifacts.

:class:`DocumentPersister` owns everything a successful pipeline run must
write besides run telemetry (which belongs to
:mod:`learning_platform.services.pipeline_run`):

* primary/secondary document ID resolution (URL sources, partitions),
* cascade deletion of stale artifacts (reprocess-safe),
* per-document saves across all repositories,
* secondary-to-shelf link propagation,
* book-assembly job enqueue.

Repositories own the SQL; this module owns the order and the transaction
shape.  Callers commit.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.core.source_identity import is_url_source, stable_doc_id

_LOG = logging.getLogger(__name__)


class DocumentPersister:
    """Persist one pipeline result (envelope or single document) to the DB."""

    async def persist(
        self,
        session: AsyncSession,
        result: Any,
        file_path: str,
        doc_id: UUID,
        owner_sub: str | None = None,
        document_process_id: UUID | None = None,
    ) -> set[UUID]:
        """Persist all documents in *result*; return persisted doc IDs.

        No commit — the caller owns the transaction.
        """
        from learning_platform.pipeline.document_loop import LoopDocumentOutput

        outputs: list[LoopDocumentOutput] = list(result.documents)
        if not outputs:
            outputs = [
                LoopDocumentOutput(
                    document=result.document,
                    pages=result.pages,
                    units=result.units,
                    concepts=result.concepts,
                    graph=result.graph,
                    study_plan=result.study_plan,
                    annotations=result.annotations,
                )
            ]

        self._align_primary_source(outputs, result, file_path)

        seen_ids = await self._persist_outputs(
            session, outputs, result, doc_id, owner_sub, document_process_id
        )
        return seen_ids

    async def persist_state(
        self,
        session: AsyncSession,
        state: Any,
        doc_id: UUID,
        owner_sub: str | None = None,
        document_process_id: UUID | None = None,
    ) -> set[UUID]:
        """Persist artifacts from an executed :class:`DocState` (subset runs).

        Used after targeted reprocessing with cascade: the state holds fresh
        outputs for re-ran stages and hydrated values for the rest, so a full
        cascade delete + save-all keeps every table consistent.  No commit —
        the caller owns the transaction.
        """
        from learning_platform.pipeline.document_loop import LoopDocumentOutput

        outputs = [
            LoopDocumentOutput(
                document=state.document,
                pages=list(state.pages),
                units=list(state.units),
                concepts=state.concepts,
                graph=state.graph,
                study_plan=state.study_plan,
                annotations=list(state.annotations),
            )
        ]
        return await self._persist_outputs(
            session, outputs, outputs[0], doc_id, owner_sub, document_process_id
        )

    async def persist_stage_tables(
        self,
        session: AsyncSession,
        state: Any,
        doc_id: UUID,
        stage_names: list[str],
    ) -> None:
        """Replace only the tables backing *stage_names* (no-cascade mode).

        Each requested stage's tables are deleted for *doc_id* and rewritten
        from *state*; all other tables are left untouched.  No commit —
        the caller owns the transaction.
        """
        from learning_platform.infrastructure.persistence.repositories.annotation import (
            AnnotationRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.concept import (
            ConceptRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.document import (
            DocumentRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.knowledge_graph import (
            KnowledgeGraphRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.learning_unit import (
            LearningUnitRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.sequence import (
            StudyPlanRepository,
        )

        wanted = set(stage_names)
        if "normalizer" in wanted:
            # Upsert — reruns never collide.
            await DocumentRepository(session).save_document(state.document, doc_id=doc_id)
        if "enricher" in wanted:
            ann_repo = AnnotationRepository(session)
            await ann_repo.delete_by_document(doc_id)
            await ann_repo.save_all_annotations(list(state.annotations), doc_id)
        if "unit_builder" in wanted:
            unit_repo = LearningUnitRepository(session)
            await unit_repo.delete_by_document(doc_id)
            await unit_repo.save_all_units(list(state.units), doc_id)
        if "concept_extractor" in wanted:
            concept_repo = ConceptRepository(session)
            await concept_repo.delete_map_by_document(doc_id)
            await concept_repo.save_concept_map(state.concepts, doc_id)
        if "graph_builder" in wanted:
            graph_repo = KnowledgeGraphRepository(session)
            await graph_repo.delete_by_document(doc_id)
            await graph_repo.save_graph(state.graph, doc_id)
        if "sequence_builder" in wanted:
            plan_repo = StudyPlanRepository(session)
            await plan_repo.delete_by_document(doc_id)
            await plan_repo.save_plan(state.study_plan, doc_id)
        # page_grouping produces no persisted tables (pages are transient).

    async def _persist_outputs(
        self,
        session: AsyncSession,
        outputs: list[Any],
        result: Any,
        doc_id: UUID,
        owner_sub: str | None,
        document_process_id: UUID | None,
    ) -> set[UUID]:
        """Cascade-delete + save-all for *outputs*; propagate shelves; enqueue books."""
        from learning_platform.infrastructure.persistence.repositories.annotation import (
            AnnotationRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.book import BookRepository
        from learning_platform.infrastructure.persistence.repositories.book_process import (
            BookProcessRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.concept import (
            ConceptRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.document import (
            DocumentRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.knowledge_graph import (
            KnowledgeGraphRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.learning_unit import (
            LearningUnitRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.sequence import (
            StudyPlanRepository,
        )

        doc_repo = DocumentRepository(session)
        unit_repo = LearningUnitRepository(session)
        ann_repo = AnnotationRepository(session)
        concept_repo = ConceptRepository(session)
        graph_repo = KnowledgeGraphRepository(session)
        plan_repo = StudyPlanRepository(session)

        seen_ids: set[UUID] = set()
        for output in outputs:
            if output.document is result.document:
                output_id = doc_id
            else:
                output_id = UUID(stable_doc_id(output.document.source)[:32])
            if output_id in seen_ids:
                continue
            seen_ids.add(output_id)

            await doc_repo.delete_document_cascade(output_id)
            await doc_repo.save_document(output.document, doc_id=output_id, owner_sub=owner_sub)
            await unit_repo.save_all_units(output.units, output_id)
            await ann_repo.save_all_annotations(output.annotations, output_id)
            await concept_repo.save_concept_map(output.concepts, output_id)
            await graph_repo.save_graph(output.graph, output_id)
            await plan_repo.save_plan(output.study_plan, output_id)

            if _LOG.isEnabledFor(logging.DEBUG):
                _LOG.debug(
                    (
                        "Persisted document %s: pages=%d units=%d concepts=%d "
                        "graph_nodes=%d lessons=%d"
                    ),
                    output_id,
                    len(output.pages),
                    len(output.units),
                    len(output.concepts.concepts),
                    len(output.graph.nodes),
                    output.study_plan.total_lessons,
                )

        # Secondary documents share the primary's book shelves.
        try:
            shelf_repo = BookRepository(session)
            await shelf_repo.propagate_shelf_links(doc_id, seen_ids)
        except Exception as exc:  # noqa: BLE001 — shelf propagation is auxiliary
            _LOG.warning(
                "Failed to propagate book_shelf links for primary %s: %s", doc_id, exc
            )

        # Enqueue a book job for every persisted document (primary + partitions).
        try:
            book_proc_repo = BookProcessRepository(session)
            await book_proc_repo.ensure_entries_for_documents(
                seen_ids,
                primary_doc_id=doc_id,
                document_process_id=document_process_id,
            )
        except Exception as exc:  # noqa: BLE001 — book enqueue must not fail LP persist
            _LOG.warning("Failed to enqueue book assembly entries for %s: %s", list(seen_ids), exc)

        return seen_ids

    @staticmethod
    def _align_primary_source(outputs: list[Any], result: Any, file_path: str) -> None:
        """Pin the primary document's source to the original URL for URL runs.

        Only the primary document is aligned; secondary partition documents
        keep their own child URLs so they stay distinct and don't collapse
        onto the primary's ID.
        """
        if not is_url_source(file_path):
            return
        for output in outputs:
            if output.document is result.document:
                output.document.source = file_path
        if result.document is not None and not is_url_source(result.document.source):
            from contextlib import suppress

            with suppress(Exception):
                result.document.source = file_path
