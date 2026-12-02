"""Persist pipeline artifacts as immutable, run-scoped document history.

Repositories own persistence details; this application service orders the
writes and leaves transaction ownership to its caller. It never commits.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.core.source_identity import is_url_source, stable_doc_id

_LOG = logging.getLogger(__name__)
_REQUIRED_PIPELINE_STAGES = (
    "parser",
    "normalizer",
    "page_grouping",
    "enricher",
    "unit_builder",
    "concept_extractor",
    "graph_builder",
    "sequence_builder",
)
_REQUIRED_RUN_ARTIFACTS = (
    "source_snapshot",
    "learning_units",
    "annotations",
    "concepts",
    "knowledge_graph",
    "study_plan",
)


class DocumentPersister:
    """Persist full and targeted pipeline outputs without deleting history."""

    async def persist(
        self,
        session: AsyncSession,
        result: Any,
        file_path: str,
        doc_id: UUID,
        owner_sub: str | None = None,
        document_process_id: UUID | None = None,
        *,
        processing_run_id: UUID | None = None,
        completed_stages: list[str] | None = None,
    ) -> set[UUID]:
        """Persist full outputs and enqueue readiness for complete run candidates.

        This method never publishes a run. Book readiness seals the selected
        Book artifacts and performs the compare-and-swap publication.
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
        primary_output = next(
            (output for output in outputs if output.document is result.document), outputs[0]
        )
        return await self._persist_outputs(
            session,
            outputs,
            primary_output,
            doc_id,
            owner_sub,
            document_process_id,
            processing_run_id,
            completed_stages,
        )

    async def persist_state(
        self,
        session: AsyncSession,
        state: Any,
        doc_id: UUID,
        owner_sub: str | None = None,
        document_process_id: UUID | None = None,
        *,
        processing_run_id: UUID | None = None,
        completed_stages: list[str] | None = None,
    ) -> set[UUID]:
        """Persist a complete cascaded state for later Book readiness publication."""
        from learning_platform.pipeline.document_loop import LoopDocumentOutput

        output = LoopDocumentOutput(
            document=state.document,
            pages=list(state.pages),
            units=list(state.units),
            concepts=state.concepts,
            graph=state.graph,
            study_plan=state.study_plan,
            annotations=list(state.annotations),
        )
        return await self._persist_outputs(
            session,
            [output],
            output,
            doc_id,
            owner_sub,
            document_process_id,
            processing_run_id,
            completed_stages,
        )

    async def persist_stage_tables(
        self,
        session: AsyncSession,
        state: Any,
        doc_id: UUID,
        stage_names: list[str],
        owner_sub: str | None = None,
        *,
        processing_run_id: UUID | None = None,
    ) -> None:
        """Append only requested stage outputs under a terminal incomplete run.

        A non-cascade stage run is marked failed/incomplete and is never queued
        for Book readiness. No commit is performed here.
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
        from learning_platform.infrastructure.persistence.repositories.document_image import (
            DocumentImageRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.knowledge_graph import (
            KnowledgeGraphRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.processing_run import (
            ProcessingRunRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.sequence import (
            StudyPlanRepository,
        )

        run_repo = ProcessingRunRepository(session)
        candidate_id = processing_run_id
        try:
            document_repo = DocumentRepository(session)
            await self._ensure_document_identity(
                session, doc_id, state.document, owner_sub=owner_sub, is_primary=True
            )

            run = await self._ensure_running_run(run_repo, doc_id, candidate_id, state.document)
            candidate_id = run.id
            snapshot = await document_repo.stage_source_snapshot(
                doc_id,
                run.id,
                state.document,
                source_archive_id=self._source_archive_id(state.document),
            )
            await DocumentImageRepository(session).save_for_snapshot(
                doc_id, run.id, snapshot.id, state.document.nodes
            )
            await self._select_source_artifact(run_repo, session, run.id, snapshot.id)

            wanted = set(stage_names)
            unit_identity_map = {unit.id: unit.id for unit in state.units}
            if "enricher" in wanted:
                await AnnotationRepository(session).save_all_annotations(
                    list(state.annotations), doc_id, processing_run_id=run.id
                )
            if "unit_builder" in wanted:
                unit_identity_map = await self._save_run_units(
                    session, doc_id, run.id, list(state.units)
                )
            if "concept_extractor" in wanted:
                concepts = self._remap_concept_units(state.concepts, unit_identity_map)
                await ConceptRepository(session).save_concept_map(
                    concepts, doc_id, processing_run_id=run.id
                )
            if "graph_builder" in wanted:
                graph = self._remap_graph_units(state.graph, unit_identity_map)
                await KnowledgeGraphRepository(session).save_graph(
                    graph, doc_id, processing_run_id=run.id
                )
            if "sequence_builder" in wanted:
                plan = self._remap_plan_units(state.study_plan, unit_identity_map)
                await StudyPlanRepository(session).save_plan(
                    plan, doc_id, processing_run_id=run.id
                )

            await self._record_run_outcome(
                session,
                run,
                pipeline_complete=False,
                stage_outcome={
                    "status": "partial",
                    "completed_stages": sorted(wanted),
                    "required_stages": list(_REQUIRED_PIPELINE_STAGES),
                    "required_artifacts": list(_REQUIRED_RUN_ARTIFACTS),
                    "stage_summary_available": True,
                    "completion_basis": "targeted_non_cascade",
                    "units_completed": "unit_builder" in wanted and bool(state.units),
                    "published": False,
                },
            )
            await run_repo.fail_run(run.id)
        except Exception:
            await self._fail_candidates(
                session, run_repo, {candidate_id} if candidate_id else set()
            )
            raise

    async def _persist_outputs(
        self,
        session: AsyncSession,
        outputs: list[Any],
        primary_output: Any,
        primary_doc_id: UUID,
        owner_sub: str | None,
        document_process_id: UUID | None,
        primary_processing_run_id: UUID | None,
        completed_stages: list[str] | None = None,
    ) -> set[UUID]:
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
        from learning_platform.infrastructure.persistence.repositories.document_image import (
            DocumentImageRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.knowledge_graph import (
            KnowledgeGraphRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.processing_run import (
            ProcessingRunRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.sequence import (
            StudyPlanRepository,
        )

        doc_repo = DocumentRepository(session)
        annotation_repo = AnnotationRepository(session)
        concept_repo = ConceptRepository(session)
        graph_repo = KnowledgeGraphRepository(session)
        plan_repo = StudyPlanRepository(session)
        run_repo = ProcessingRunRepository(session)

        seen_ids: set[UUID] = set()
        run_ids: dict[UUID, UUID] = {}
        output_by_document: dict[UUID, Any] = {}
        completion_by_document: dict[UUID, bool] = {}
        try:
            ordered_outputs = [
                primary_output,
                *(output for output in outputs if output is not primary_output),
            ]
            for output in ordered_outputs:
                output_id = (
                    primary_doc_id
                    if output is primary_output
                    else UUID(stable_doc_id(output.document.source)[:32])
                )
                if output_id in seen_ids:
                    continue
                seen_ids.add(output_id)

                supplied_run_id = (
                    primary_processing_run_id if output is primary_output else None
                )
                if supplied_run_id is not None:
                    run_ids[output_id] = supplied_run_id

                await self._ensure_document_identity(
                    session,
                    output_id,
                    output.document,
                    owner_sub=owner_sub,
                    is_primary=output is primary_output,
                )
                run = await self._ensure_running_run(
                    run_repo,
                    output_id,
                    supplied_run_id,
                    output.document,
                    originating_document_process_id=(
                        document_process_id if output is not primary_output else None
                    ),
                    originating_document_id=(
                        primary_doc_id if output is not primary_output else None
                    ),
                )
                run_ids[output_id] = run.id
                output_by_document[output_id] = output
                completion_by_document[output_id] = self._pipeline_outputs_complete(output)

                snapshot = await doc_repo.stage_source_snapshot(
                    output_id,
                    run.id,
                    output.document,
                    source_archive_id=self._source_archive_id(output.document),
                )
                await DocumentImageRepository(session).save_for_snapshot(
                    output_id, run.id, snapshot.id, output.document.nodes
                )
                await self._select_source_artifact(run_repo, session, run.id, snapshot.id)

                unit_identity_map = await self._save_run_units(
                    session, output_id, run.id, list(output.units)
                )
                await annotation_repo.save_all_annotations(
                    list(output.annotations), output_id, processing_run_id=run.id
                )
                await concept_repo.save_concept_map(
                    self._remap_concept_units(output.concepts, unit_identity_map),
                    output_id,
                    processing_run_id=run.id,
                )
                graph = self._remap_graph_units(output.graph, unit_identity_map)
                await graph_repo.save_graph(graph, output_id, processing_run_id=run.id)
                plan = self._remap_plan_units(output.study_plan, unit_identity_map)
                await plan_repo.save_plan(plan, output_id, processing_run_id=run.id)

                if _LOG.isEnabledFor(logging.DEBUG):
                    _LOG.debug(
                        "Persisted document %s: run=%s pages=%d units=%d concepts=%d graph_nodes=%d lessons=%d",
                        output_id,
                        run.id,
                        len(output.pages),
                        len(output.units),
                        len(output.concepts.concepts),
                        len(output.graph.nodes),
                        output.study_plan.total_lessons,
                    )

            # Record operational completion before any BookProcess can observe
            # the run. Content readiness is assessed separately by BookPipeline.
            for output_id, run_id in run_ids.items():
                output = output_by_document[output_id]
                complete = completion_by_document[output_id]
                await self._record_run_outcome(
                    session,
                    await run_repo.find_run(run_id),
                    pipeline_complete=complete,
                    stage_outcome={
                        "status": "complete" if complete else "incomplete",
                        "completed_stages": list(
                            completed_stages if completed_stages is not None else []
                        ),
                        "required_stages": list(_REQUIRED_PIPELINE_STAGES),
                        "required_artifacts": list(_REQUIRED_RUN_ARTIFACTS),
                        "stage_summary_available": completed_stages is not None,
                        "completion_basis": (
                            "complete_cascaded_state"
                            if completed_stages is not None
                            else "complete_pipeline_result"
                        ),
                        "units_completed": bool(output.units),
                        "artifact_outputs_persisted": list(_REQUIRED_RUN_ARTIFACTS),
                        "published": False,
                    },
                )

            # Incomplete candidates are terminal failures. Complete candidates
            # remain running until Book readiness seals the exact Book tuple and
            # publishes the run atomically.
            complete_ids = {
                document_id
                for document_id, is_complete in completion_by_document.items()
                if is_complete
            }
            for document_id, run_id in run_ids.items():
                if document_id not in complete_ids:
                    await run_repo.fail_run(run_id)

            if primary_doc_id in completion_by_document and primary_doc_id not in complete_ids:
                raise ValueError("Primary pipeline output is operationally incomplete")

            # Keep the existing secondary-document shelf behavior. It is an
            # auxiliary association and must not erase or rewrite run history.
            try:
                await BookRepository(session).propagate_shelf_links(
                    primary_doc_id, complete_ids
                )
            except Exception as exc:  # noqa: BLE001 — shelf association is auxiliary
                _LOG.warning(
                    "Failed to propagate book_shelf links for primary %s: %s",
                    primary_doc_id,
                    exc,
                )

            # Book readiness owns completion and publication. Queue complete
            # candidates now, pinned to each document's exact run.
            book_repo = BookProcessRepository(session)
            for document_id in complete_ids:
                run_id = run_ids[document_id]
                process_id = (
                    document_process_id if document_id == primary_doc_id else None
                )
                existing = await book_repo.find_by_document_and_run(document_id, run_id)
                if existing is None:
                    await book_repo.create_entry(
                        document_id,
                        document_process_id=process_id,
                        processing_run_id=run_id,
                    )
                else:
                    await book_repo.reset_entry(
                        existing,
                        document_process_id=process_id,
                        processing_run_id=run_id,
                    )

            return seen_ids
        except Exception:
            await self._fail_candidates(session, run_repo, set(run_ids.values()))
            raise

    @staticmethod
    async def _ensure_running_run(
        run_repo: Any,
        document_id: UUID,
        processing_run_id: UUID | None,
        document: Any,
        *,
        originating_document_process_id: UUID | None = None,
        originating_document_id: UUID | None = None,
    ) -> Any:
        run = (
            await run_repo.find_run(processing_run_id)
            if processing_run_id is not None
            else None
        )
        if run is None:
            if processing_run_id is not None:
                raise ValueError(f"Processing run does not exist: {processing_run_id}")
            provenance: dict[str, object] = {}
            if originating_document_process_id is not None:
                provenance["originating_document_process_id"] = str(
                    originating_document_process_id
                )
            if originating_document_id is not None:
                provenance["originating_document_id"] = str(originating_document_id)
            run = await run_repo.create_run(
                document_id,
                source_archive_id=DocumentPersister._source_archive_id(document),
                provenance_json=provenance,
            )
        if run.document_id != document_id:
            raise ValueError("Processing run belongs to a different canonical document")
        if run.status == "queued":
            run = await run_repo.transition_run(run.id, "running")
        elif run.status != "running":
            raise ValueError(f"Cannot persist outputs for processing run in state {run.status}")
        return run

    @staticmethod
    async def _ensure_document_identity(
        session: AsyncSession,
        document_id: UUID,
        document: Any,
        *,
        owner_sub: str | None,
        is_primary: bool,
    ) -> None:
        """Ensure identity/ownership exists without staging canonical content."""
        await DocumentPersister.ensure_document_identity(
            session,
            document_id,
            document.source,
            owner_sub=owner_sub,
            strict_source=not is_primary,
        )

    @staticmethod
    async def ensure_document_identity(
        session: AsyncSession,
        document_id: UUID,
        source: str,
        *,
        owner_sub: str | None = None,
        strict_source: bool = True,
    ) -> None:
        """Create a minimal stable identity or update only its authorized owner."""
        from learning_platform.infrastructure.persistence.models.document import (
            CanonicalDocumentRow,
        )

        row = await session.get(CanonicalDocumentRow, document_id)
        if row is None:
            row = CanonicalDocumentRow(
                id=document_id,
                source=source,
                source_type="url" if is_url_source(source) else None,
                title="",
                owner_sub=owner_sub,
                metadata_json={},
                nodes_json=[],
            )
            session.add(row)
            await session.flush()
            return

        if strict_source and row.source != source:
            raise ValueError(
                f"Stable document identity {document_id} belongs to a different source"
            )
        if owner_sub is None:
            return
        if row.owner_sub is not None and row.owner_sub != owner_sub:
            raise ValueError(f"Document {document_id} is owned by a different subject")
        if row.owner_sub is None:
            row.owner_sub = owner_sub
            await session.flush()

    @staticmethod
    async def _select_source_artifact(
        run_repo: Any,
        session: AsyncSession,
        processing_run_id: UUID,
        snapshot_id: UUID,
    ) -> None:
        from learning_platform.infrastructure.persistence.models.processing_run import (
            DocumentProcessingRunArtifactRow,
        )

        artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id
            )
        )
        if artifact is None:
            await run_repo.select_artifact(processing_run_id, snapshot_id)
        elif artifact.canonical_source_snapshot_id != snapshot_id:
            raise ValueError("Processing run already selects a different source snapshot")

    @staticmethod
    async def _record_run_outcome(
        session: AsyncSession,
        run: Any,
        *,
        pipeline_complete: bool,
        stage_outcome: dict[str, Any],
    ) -> None:
        if run is None:
            raise ValueError("Cannot record a pipeline outcome for a missing processing run")
        details = dict(run.detail_json or {})
        details["pipeline_complete"] = pipeline_complete
        details["pipeline_stage_outcome"] = stage_outcome
        run.detail_json = details
        await session.flush()

    @staticmethod
    def _pipeline_outputs_complete(output: Any) -> bool:
        """Require all expected stage products and a non-empty unit inventory."""
        return all(
            value is not None
            for value in (
                output.document,
                output.pages,
                output.annotations,
                output.concepts,
                output.graph,
                output.study_plan,
                output.units,
            )
        ) and bool(output.units)

    @staticmethod
    async def _save_run_units(
        session: AsyncSession,
        document_id: UUID,
        processing_run_id: UUID,
        units: list[Any],
    ) -> dict[UUID, UUID]:
        from learning_platform.infrastructure.persistence.repositories.learning_unit import (
            LearningUnitRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.processing_run import (
            ProcessingRunRepository,
        )
        from learning_platform.models.learning_unit import (
            LearningUnitVersion,
            SourceNodeEvidence,
        )
        from learning_platform.services.learning_unit_lineage import resolve_learning_unit_lineage

        unit_repo = LearningUnitRepository(session)
        current_versions = [
            LearningUnitVersion(
                version_id=unit.version_id or uuid4(),
                processing_run_id=processing_run_id,
                unit=unit.model_copy(
                    update={
                        "version_id": unit.version_id or None,
                        "processing_run_id": processing_run_id,
                    }
                ),
            )
            for unit in units
        ]
        current_versions = [
            version.model_copy(
                update={
                    "unit": version.unit.model_copy(
                        update={"version_id": version.version_id}
                    )
                }
            )
            for version in current_versions
        ]

        previous_run = await ProcessingRunRepository(session).find_current_run(document_id)
        previous_versions: list[LearningUnitVersion] = []
        if previous_run is not None:
            previous_units = await unit_repo.find_by_run(previous_run.id)
            previous_versions = [
                LearningUnitVersion(
                    version_id=unit.version_id or unit.id,
                    processing_run_id=previous_run.id,
                    unit=unit.model_copy(
                        update={
                            "version_id": unit.version_id or unit.id,
                            "processing_run_id": previous_run.id,
                        }
                    ),
                )
                for unit in previous_units
            ]

        evidence = {
            version.version_id: SourceNodeEvidence(
                version_id=version.version_id,
                canonical_node_ids=tuple(version.unit.source_node_ids),
                stable_canonical=bool(version.unit.source_node_ids),
            )
            for version in (*previous_versions, *current_versions)
        }
        resolution = resolve_learning_unit_lineage(
            previous_versions,
            current_versions,
            source_evidence=evidence,
        )
        saved = await unit_repo.save_run_units(
            resolution.current_versions,
            document_id,
            processing_run_id,
            lineage=resolution.lineage,
        )
        return {
            original.identity_id: saved.identity_for_version(original.version_id)
            for original in current_versions
        }

    @staticmethod
    def _remap_graph_units(graph: Any, identity_map: dict[UUID, UUID]) -> Any:
        if not identity_map:
            return graph
        nodes = [
            node.model_copy(
                update={"unit_id": identity_map.get(node.unit_id, node.unit_id)}
            )
            if node.unit_id is not None
            else node
            for node in graph.nodes
        ]
        return graph.model_copy(update={"nodes": nodes})

    @staticmethod
    def _remap_concept_units(concept_map: Any, identity_map: dict[UUID, UUID]) -> Any:
        """Rebase Concept source-unit references onto resolved logical IDs."""
        concepts = [
            concept.model_copy(
                update={
                    "source_unit_ids": [
                        identity_map[unit_id]
                        for unit_id in concept.source_unit_ids
                        if unit_id in identity_map
                    ]
                }
            )
            for concept in concept_map.concepts
        ]
        return concept_map.model_copy(update={"concepts": concepts})

    @staticmethod
    def _remap_plan_units(plan: Any, identity_map: dict[UUID, UUID]) -> Any:
        if not identity_map:
            return plan
        lessons = [
            lesson.model_copy(
                update={
                    "unit_id": identity_map.get(lesson.unit_id, lesson.unit_id),
                    "prerequisites": [
                        identity_map.get(item_id, item_id)
                        for item_id in lesson.prerequisites
                    ],
                }
            )
            for lesson in plan.lessons
        ]
        return plan.model_copy(update={"lessons": lessons})

    @staticmethod
    async def _fail_candidates(
        session: AsyncSession, run_repo: Any, processing_run_ids: set[UUID]
    ) -> None:
        for processing_run_id in processing_run_ids:
            if processing_run_id is None:
                continue
            try:
                run = await run_repo.find_run(processing_run_id)
                if run is not None and run.status in {"queued", "running"}:
                    await DocumentPersister._record_run_outcome(
                        session,
                        run,
                        pipeline_complete=False,
                        stage_outcome={
                            "status": "failed",
                            "completed_stages": [],
                            "required_stages": list(_REQUIRED_PIPELINE_STAGES),
                            "units_completed": False,
                            "published": False,
                        },
                    )
                    await run_repo.fail_run(processing_run_id)
            except Exception:  # noqa: BLE001 — preserve the originating failure
                _LOG.exception("Failed to mark candidate processing run %s failed", processing_run_id)

    @staticmethod
    def _source_archive_id(document: Any) -> str | None:
        extraction = getattr(document.metadata, "extraction", None)
        archive_id = getattr(extraction, "archive_id", None)
        return archive_id or None

    @staticmethod
    def _align_primary_source(outputs: list[Any], result: Any, file_path: str) -> None:
        """Keep URL-backed primary identity aligned without collapsing partitions."""
        if not is_url_source(file_path):
            return
        for output in outputs:
            if output.document is result.document:
                output.document.source = file_path
        if result.document is not None and not is_url_source(result.document.source):
            from contextlib import suppress

            with suppress(Exception):
                result.document.source = file_path
