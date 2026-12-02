"""LearningPlatformService — a callable Python service for the host application.

Instead of proxying HTTP requests through ASGI transport (which creates a
duplicate app instance with a separate cache), the host app imports and calls
this service directly.  Both apps share the same ``pipeline_cache`` singleton
because they run in the same process.

Usage (in ``src/routers/documents.py``)::

    from learning_platform.service import LearningPlatformService, get_service

    # Trigger pipeline processing
    result = await get_service().process(file_path)

    # Read cached results
    result = get_service().get_cached(doc_id)
    units  = get_service().get_units(doc_id)
    ...
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.deps import get_pipeline_orchestrator, get_session_factory
from learning_platform.cache import pipeline_cache
from learning_platform.core.source_identity import stable_doc_id
from learning_platform.pipeline.document_loop import DocumentLoop, LoopDocumentOutput
from learning_platform.pipeline.orchestrator import PipelineOrchestrator, PipelineResult

_LOG = logging.getLogger(__name__)


class LearningPlatformService:
    """Thin service facade over the pipeline orchestrator and cache.

    Instantiated once per process (see ``get_service()``).  The host app
    calls methods here rather than proxying HTTP requests to the LP sub-app.
    """

    async def process(
        self,
        file_path: str,
        session: AsyncSession | None = None,
        document_process_id: UUID | None = None,
        *,
        orchestrator: PipelineOrchestrator | None = None,
        doc_id: UUID | None = None,
        owner_sub: str | None = None,
        dedupe_by_source: bool = True,
    ) -> PipelineResult | LoopDocumentOutput:
        """Run the full pipeline on *file_path* and cache the result.

        Parameters
        ----------
        file_path:
            Absolute (or UPLOAD_PATH-relative) path to the document.
        session:
            Optional async DB session.  When provided, the pipeline result is
            persisted immediately.  When ``None``, only the cache is populated.
        document_process_id:
            Optional ``lp_document_process`` ID to link pipeline logs to.
        orchestrator:
            Optional orchestrator override, used by API tests and DI paths.
        doc_id:
            Optional document ID to use as the cache and persistence key.
        owner_sub:
            Optional owner subject to persist on the canonical document row.
        dedupe_by_source:
            When ``True``, allow source-name dedupe based on pipeline logs.

        Returns
        -------
        PipelineResult
            The complete pipeline output (document, units, concepts, graph,
            study plan, pages, events).
        """
        from learning_platform.infrastructure.persistence.repositories.pipeline_log import (
            PipelineLogRepository,
        )
        from learning_platform.services.document_persister import DocumentPersister
        from learning_platform.services.pipeline_run import PipelineRunRecorder, run_correlation

        orchestrator = orchestrator or get_pipeline_orchestrator()
        doc_id_uuid: UUID = doc_id or UUID(stable_doc_id(file_path)[:32])

        # ── Duplicate check ──────────────────────────────────────────────
        if session is not None and dedupe_by_source:
            source_name = Path(file_path).name
            log_repo = PipelineLogRepository(session)
            already_done = await log_repo.has_success_by_source(source_name)
            if already_done:
                cached = pipeline_cache.get(str(doc_id_uuid))
                if cached is not None:
                    _LOG.info("Skipping already-processed file (cache hit): %s", file_path)
                    return cached
                _LOG.info("Skipping already-processed file, re-caching: %s", file_path)
                run_async = getattr(orchestrator, "run_async", None)
                if run_async is not None and asyncio.iscoroutinefunction(run_async):
                    maybe_result = run_async(file_path)
                    result = (
                        await maybe_result if asyncio.iscoroutine(maybe_result) else maybe_result
                    )
                else:
                    result = await asyncio.to_thread(orchestrator.run, file_path)
                pipeline_cache.set(str(doc_id_uuid), result)
                return result

        recorder = PipelineRunRecorder()

        event_bus = getattr(orchestrator, "_event_bus", None)
        recorder.attach(event_bus, source=file_path)
        resume_row: Any | None = None
        direct_processing_run_id: UUID | None = None
        try:
            run_async = getattr(orchestrator, "run_async", None)
            proc_repo_for_run = None
            if session is not None and document_process_id is not None:
                from learning_platform.infrastructure.persistence.repositories import (
                    document_process as _dp_mod,
                )

                proc_repo_for_run = _dp_mod.DocumentProcessRepository(session)
                resume_row = await proc_repo_for_run.find_by_id(document_process_id)
            elif session is not None:
                from learning_platform.infrastructure.persistence.repositories.processing_run import (
                    ProcessingRunRepository,
                )
                from learning_platform.services.document_persister import DocumentPersister

                await DocumentPersister.ensure_document_identity(
                    session,
                    doc_id_uuid,
                    file_path,
                    owner_sub=owner_sub,
                    strict_source=False,
                )
                run_repository = ProcessingRunRepository(session)
                direct_run = await run_repository.create_run(
                    doc_id_uuid,
                    provenance_json={
                        "invocation": "service_process_without_queue_row",
                        "source": file_path,
                    },
                )
                direct_run = await run_repository.transition_run(direct_run.id, "running")
                direct_processing_run_id = direct_run.id

            resume_start_stage = "parser"
            resume_document = None
            resume_units = None
            resume_annotations = None
            resume_concepts = None
            resume_graph = None

            if (
                proc_repo_for_run is not None
                and resume_row is not None
                and resume_row.run_mode in {"retry", "reprocess"}
            ):
                resume_start_stage, resume_payload = proc_repo_for_run.resolve_resume_from_row(
                    resume_row
                )
                (
                    resume_document,
                    resume_units,
                    resume_annotations,
                    resume_concepts,
                    resume_graph,
                ) = await recorder.restore_resume_payload(
                    resume_payload,
                    expected_stage=resume_start_stage,
                )
                if resume_start_stage != "parser" and resume_document is None:
                    _LOG.warning(
                        "Resume payload missing for process_id=%s; restarting from parser",
                        document_process_id,
                    )
                    resume_start_stage = "parser"

                    if proc_repo_for_run is not None and resume_row is not None:
                        await proc_repo_for_run.update_resume_state(resume_row, resume_state=None)

            if (
                proc_repo_for_run is not None
                and resume_row is not None
                and getattr(resume_row, "target_stages", None)
            ):
                return await self._process_requested_stages(
                    session=session,
                    row=resume_row,
                    file_path=file_path,
                    doc_id_uuid=doc_id_uuid,
                    document_process_id=document_process_id,
                    orchestrator=orchestrator,
                    recorder=recorder,
                    owner_sub=owner_sub,
                )

            if run_async is not None and asyncio.iscoroutinefunction(run_async):
                run_async_resumable = getattr(orchestrator, "run_async_resumable", None)
                if run_async_resumable is not None and asyncio.iscoroutinefunction(
                    run_async_resumable
                ):
                    maybe_result = run_async_resumable(
                        file_path,
                        start_stage=resume_start_stage,
                        resume_document=resume_document,
                        resume_units=resume_units,
                        resume_annotations=resume_annotations,
                        resume_concepts=resume_concepts,
                        resume_graph=resume_graph,
                        checkpoint_hook=(
                            recorder.make_checkpoint_hook(
                                document_process_id, get_session_factory()
                            )
                            if document_process_id is not None
                            else None
                        ),
                    )
                else:
                    maybe_result = run_async(file_path)
                result = await maybe_result if asyncio.iscoroutine(maybe_result) else maybe_result
            else:
                result = await asyncio.to_thread(orchestrator.run, file_path)
        except Exception:
            if session is not None:
                processing_run_id = (
                    getattr(resume_row, "processing_run_id", None)
                    if resume_row is not None
                    else direct_processing_run_id
                )
                if processing_run_id is not None:
                    from learning_platform.infrastructure.persistence.repositories.processing_run import (
                        ProcessingRunRepository,
                    )
                    from learning_platform.services.document_persister import DocumentPersister

                    candidate = await ProcessingRunRepository(session).find_run(
                        processing_run_id
                    )
                    if candidate is not None and candidate.status in {"queued", "running"}:
                        completed_stages = [
                            str(event.stage)
                            for event in recorder.events
                            if str(getattr(getattr(event, "event_type", None), "name", ""))
                            == "STAGE_COMPLETED"
                        ]
                        await DocumentPersister._record_run_outcome(
                            session,
                            candidate,
                            pipeline_complete=False,
                            stage_outcome={
                                "status": "failed",
                                "completed_stages": completed_stages,
                                "failed_stage": getattr(resume_row, "failed_stage", None),
                                "required_stages": [
                                    "parser",
                                    "normalizer",
                                    "page_grouping",
                                    "enricher",
                                    "unit_builder",
                                    "concept_extractor",
                                    "graph_builder",
                                    "sequence_builder",
                                ],
                                "units_completed": False,
                                "published": False,
                            },
                        )
                        if direct_processing_run_id == processing_run_id:
                            await ProcessingRunRepository(session).fail_run(processing_run_id)
            if session is not None and recorder.events:
                await recorder.persist_logs(
                    session,
                    file_path,
                    document_process_id=document_process_id,
                )
            if session is not None and document_process_id is not None:
                await recorder.capture_failure(session, document_process_id)
            if session is not None and (
                recorder.events
                or document_process_id is not None
                or direct_processing_run_id is not None
            ):
                await session.commit()
            raise
        finally:
            recorder.detach(event_bus)

        if session is not None:
            processing_run_id = (
                getattr(resume_row, "processing_run_id", None)
                if resume_row is not None
                else direct_processing_run_id
            )
            with run_correlation(document_process_id):
                persister = DocumentPersister()
                try:
                    seen_ids = await persister.persist(
                        session,
                        result,
                        file_path,
                        doc_id_uuid,
                        owner_sub=owner_sub,
                        document_process_id=document_process_id,
                        processing_run_id=processing_run_id,
                        completed_stages=(
                            [
                                str(event.stage)
                                for event in recorder.events
                                if str(getattr(getattr(event, "event_type", None), "name", ""))
                                == "STAGE_COMPLETED"
                            ]
                            if recorder.events
                            else None
                        ),
                    )

                    await recorder.persist_logs(
                        session,
                        file_path,
                        document_process_id=document_process_id,
                    )
                    await recorder.finalize_success(
                        session, document_process_id, list(seen_ids)
                    )
                except Exception:
                    if direct_processing_run_id is not None:
                        try:
                            from learning_platform.infrastructure.persistence.repositories.processing_run import (
                                ProcessingRunRepository,
                            )
                            from learning_platform.services.document_persister import (
                                DocumentPersister,
                            )

                            run_repository = ProcessingRunRepository(session)
                            candidate = await run_repository.find_run(direct_processing_run_id)
                            if candidate is not None and candidate.status in {"queued", "running"}:
                                await DocumentPersister._record_run_outcome(
                                    session,
                                    candidate,
                                    pipeline_complete=False,
                                    stage_outcome={
                                        "status": "failed",
                                        "failure_phase": "persistence",
                                        "completed_stages": [],
                                        "required_stages": [
                                            "parser",
                                            "normalizer",
                                            "page_grouping",
                                            "enricher",
                                            "unit_builder",
                                            "concept_extractor",
                                            "graph_builder",
                                            "sequence_builder",
                                        ],
                                        "units_completed": False,
                                        "published": False,
                                    },
                                )
                                await run_repository.fail_run(direct_processing_run_id)
                            await session.commit()
                        except Exception:
                            _LOG.exception(
                                "Failed to durably record direct processing run failure %s",
                                direct_processing_run_id,
                            )
                    raise

            await session.commit()
            _LOG.info("Pipeline result persisted for doc_id=%s", doc_id_uuid)

            pipeline_cache.set(str(doc_id_uuid), result)
            _LOG.info("Pipeline result cached for doc_id=%s (file=%s)", doc_id_uuid, file_path)
        else:
            pipeline_cache.set(str(doc_id_uuid), result)
            _LOG.info("Pipeline result cached for doc_id=%s (file=%s)", doc_id_uuid, file_path)

        return result

    async def _process_requested_stages(
        self,
        *,
        session: AsyncSession,
        row: Any,
        file_path: str,
        doc_id_uuid: UUID,
        document_process_id: UUID | None,
        orchestrator: PipelineOrchestrator,
        recorder: Any,
        owner_sub: str | None = None,
    ) -> PipelineResult | LoopDocumentOutput:
        """Execute a targeted stage reprocess requested on *row*.

        Hydrates state from checkpoints, runs the effective definition
        (requested stages ± downstream cascade), persists the affected
        artifacts, records telemetry, and finalizes.  Returns a
        ``PipelineResult`` when the end state is complete, otherwise the
        assembled per-document output.  Raises ``ValueError`` for unknown
        stages and ``MissingStageInputError`` when inputs cannot be hydrated.
        """
        from uuid import uuid4

        from learning_platform.services.document_persister import DocumentPersister
        from learning_platform.services.pipeline_run import run_correlation

        loop = getattr(orchestrator, "_loop", None)
        if loop is None:
            raise ValueError("Orchestrator has no document loop for stage reprocessing")
        pipeline_id = uuid4()
        with run_correlation(document_process_id, str(pipeline_id)):
            hook = (
                recorder.make_checkpoint_hook(document_process_id, get_session_factory())
                if document_process_id is not None
                else None
            )
            state, ran = await recorder.run_requested_stages(
                session=session,
                row=row,
                loop=loop,
                file_path=file_path,
                doc_id=doc_id_uuid,
                pipeline_id=pipeline_id,
                checkpoint_hook=hook,
            )
            cascade = getattr(row, "cascade_downstream", True) is not False

            persister = DocumentPersister()
            if cascade:
                seen_ids = await persister.persist_state(
                    session,
                    state,
                    doc_id_uuid,
                    owner_sub=owner_sub,
                    document_process_id=document_process_id,
                    processing_run_id=getattr(row, "processing_run_id", None),
                    completed_stages=ran,
                )
            else:
                requested = list(getattr(row, "target_stages", None) or [])
                await persister.persist_stage_tables(
                    session,
                    state,
                    doc_id_uuid,
                    requested,
                    owner_sub=owner_sub,
                    processing_run_id=getattr(row, "processing_run_id", None),
                )
                seen_ids = {doc_id_uuid}

            await recorder.persist_logs(
                session,
                file_path,
                document_process_id=document_process_id,
            )
            await recorder.finalize_success(
                session, document_process_id, list(seen_ids), stages=ran
            )

        # Reprocessing invalidates any cached full result for this document.
        pipeline_cache.invalidate(str(doc_id_uuid))
        await session.commit()
        _LOG.info(
            "Stage reprocess complete for doc_id=%s stages=%s cascade=%s",
            doc_id_uuid,
            ran,
            cascade,
        )
        complete = all(
            getattr(state, name, None) is not None
            for name in ("document", "units", "concepts", "graph", "study_plan")
        )
        if complete:
            return PipelineResult(
                document=state.document,
                annotations=list(state.annotations),
                units=list(state.units),
                concepts=state.concepts,
                graph=state.graph,
                study_plan=state.study_plan,
                pages=list(state.pages),
                events=list(recorder.events),
                retry_results={},
                documents=[DocumentLoop.assemble_output(state)],
            )
        return DocumentLoop.assemble_output(state)

    async def request_stage_reprocess(
        self,
        *,
        session: AsyncSession,
        abs_path: str,
        stages: list[str],
        cascade: bool = True,
        source: str | None = None,
        run_mode: str = "reprocess",
        original_process_id: UUID | None = None,
    ) -> UUID:
        """Request reprocessing of specific pipeline *stages* for *abs_path*.

        Creates a ``reprocess`` (or ``retry``) process entry carrying the
        target stages; the :class:`FilePoller` picks it up and executes only
        the requested stages (plus downstream when *cascade* is true).
        Returns the new process ID.  Unknown stages raise ``ValueError``.
        """
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        if not stages:
            raise ValueError("At least one stage must be requested")
        loop = get_pipeline_orchestrator()._loop
        known = loop.definition.names()
        unknown = [name for name in stages if name not in known]
        if unknown:
            raise ValueError(f"Unknown stage(s) {unknown}. Available: {', '.join(known)}")
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry(
            source=source or Path(abs_path).name,
            abs_path=abs_path,
            run_mode=run_mode,
            original_process_id=original_process_id,
            target_stages=list(stages),
            cascade_downstream=cascade,
        )
        await session.commit()
        _LOG.info(
            "Stage reprocess requested for %s stages=%s cascade=%s process=%s",
            abs_path,
            stages,
            cascade,
            row.id,
        )
        return row.id

    def get_cached(self, doc_id: str) -> PipelineResult | None:
        """Return the cached ``PipelineResult`` for *doc_id*, or ``None``."""
        return pipeline_cache.get(doc_id)

    def is_processed(self, doc_id: str) -> bool:
        """Return ``True`` if the document has a cached pipeline result."""
        return pipeline_cache.get(doc_id) is not None

    def list_processed(self) -> list[str]:
        """Return all document IDs with cached pipeline results."""
        return pipeline_cache.keys()


# ── Module-level singleton ───────────────────────────────────────────────────

_service: LearningPlatformService | None = None


def get_service() -> LearningPlatformService:
    """Return the singleton ``LearningPlatformService`` instance."""
    global _service
    if _service is None:
        _service = LearningPlatformService()
    return _service
