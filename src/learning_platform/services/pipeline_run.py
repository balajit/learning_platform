"""Pipeline run recording — application-layer boundary for run observability.

:class:`PipelineRunRecorder` owns everything a pipeline run must persist
besides domain artifacts:

* event collection (via :class:`TelemetryCollector`, replacing ad-hoc
  per-call-site closures),
* ``lp_pipeline_logs`` rows (stage + pipeline level, with telemetry-derived
  ``stage_output_json`` / ``elapsed_ms`` / timing window / ``error_code``),
* resume checkpoints and failure capture on ``lp_document_process``,
* success finalization (stage completion, resume clearance, denormalized
  health refresh — all in the caller's transaction).

Pipeline stages emit events; repositories persist domain rows; this module
is the only place that translates between the two for run telemetry.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from learning_platform.core.logging_setup import correlation_context, get_logger
from learning_platform.core.source_identity import detect_source_type
from learning_platform.core.telemetry import (
    TelemetryCollector,
    classify_error_code,
    record_pipeline_result,
)
from learning_platform.core.text_utils import truncate

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.ext.asyncio import AsyncSession

_LOG = get_logger(__name__)


class PipelineRunRecorder:
    """Collect run events and persist run telemetry on demand.

    Usage::

        recorder = PipelineRunRecorder()
        recorder.attach(event_bus, source=file_path)
        try:
            result = run_pipeline(...)
        except Exception:
            await recorder.persist_logs(session, file_path, document_process_id)
            await recorder.capture_failure(session, document_process_id)
            await session.commit()
            raise
        finally:
            recorder.detach(event_bus)
    """

    def __init__(self, collector: TelemetryCollector | None = None) -> None:
        self._collector = collector or TelemetryCollector()
        self._events: list[Any] = []
        self._attached_bus: Any | None = None
        self._attached_fn: Any | None = None

    # ── Event collection ──────────────────────────────────────────────

    @property
    def collector(self) -> TelemetryCollector:
        """The underlying telemetry collector (stage records)."""
        return self._collector

    @property
    def events(self) -> list[Any]:
        """Raw collected events (pipeline-level rows, failure scan)."""
        return self._events

    def attach(self, event_bus: Any, source: str | None = None) -> None:
        """Subscribe to *event_bus*, optionally isolating one run by *source*.

        Every accepted event lands in :attr:`events` and is folded into the
        collector's stage records.
        """
        state: dict[str, str | None] = {"pipeline_id": None}

        def _collect(event: Any) -> None:
            data = getattr(event, "data", None) or {}
            event_type = str(getattr(getattr(event, "event_type", None), "name", ""))
            if event_type == "PIPELINE_STARTED":
                if source is not None and data.get("source") != source:
                    return
                state["pipeline_id"] = str(getattr(event, "pipeline_id", ""))
            if source is not None:
                if state["pipeline_id"] is None:
                    return
                if str(getattr(event, "pipeline_id", "")) != state["pipeline_id"]:
                    return
            self._events.append(event)
            self._collector.collect(event)

        subscribe = getattr(event_bus, "subscribe", None)
        if subscribe is None:
            return
        subscribe(_collect)
        self._attached_bus = event_bus
        self._attached_fn = _collect

    def detach(self, event_bus: Any | None = None) -> None:
        """Best-effort unsubscribe from the event bus."""
        bus = event_bus if event_bus is not None else self._attached_bus
        if bus is None or self._attached_fn is None:
            self._attached_bus = None
            self._attached_fn = None
            return
        unsubscribe = getattr(bus, "unsubscribe", None)
        if unsubscribe is not None:
            try:
                unsubscribe(self._attached_fn)
            except Exception:  # noqa: BLE001 — cleanup must not fail runs
                _LOG.debug("PipelineRunRecorder.detach failed", exc_info=True)
        self._attached_bus = None
        self._attached_fn = None

    # ── Log persistence ───────────────────────────────────────────────

    async def persist_logs(
        self,
        session: AsyncSession,
        file_path: str,
        document_process_id: UUID | None = None,
    ) -> int:
        """Persist collected stage + pipeline rows.  Returns row count."""
        from learning_platform.infrastructure.persistence.models.pipeline_log import (
            PipelineLogRow,
        )
        from learning_platform.infrastructure.persistence.repositories.document import (
            DocumentRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.pipeline_log import (
            PipelineLogRepository,
        )

        source = Path(file_path).name
        source_type = detect_source_type(file_path)
        try:
            document_id = await DocumentRepository(session).find_id_by_source(file_path)
        except Exception:  # noqa: BLE001 — correlation is best-effort
            _LOG.debug("Document ID lookup failed for %s", file_path, exc_info=True)
            document_id = None

        rows: list[PipelineLogRow] = []
        for record in self._collector.stage_records():
            stage_output: dict[str, object] | None = None
            if record.elapsed_ms is not None or record.counts:
                stage_output = dict(record.counts)
                if record.elapsed_ms is not None:
                    stage_output["elapsed_ms"] = record.elapsed_ms
            rows.append(
                PipelineLogRow(
                    source=source,
                    source_full=file_path,
                    source_type=source_type,
                    stage=record.stage,
                    output=record.error if record.result == "error" else "",
                    result="success" if record.result == "success" else "error",
                    document_process_id=document_process_id,
                    document_id=document_id,
                    stage_output_json=stage_output,
                    elapsed_ms=record.elapsed_ms,
                    error_code=record.error_code,
                    started_at=record.started_at,
                    completed_at=record.completed_at,
                )
            )

        for event in self._events:
            event_type = getattr(event, "event_type", None)
            event_type_name = str(getattr(event_type, "name", event_type))
            if event_type_name not in ("PIPELINE_COMPLETED", "PIPELINE_FAILED"):
                continue
            data = getattr(event, "data", None) or {}
            failed = event_type_name == "PIPELINE_FAILED"
            error = str(data.get("error", "")) if failed else ""
            rows.append(
                PipelineLogRow(
                    source=source,
                    source_full=file_path,
                    source_type=source_type,
                    stage="pipeline",
                    output=error if failed else str(data.get("elapsed_seconds", "")),
                    result="error" if failed else "success",
                    document_process_id=document_process_id,
                    document_id=document_id,
                    error_code=classify_error_code(error) if failed else None,
                )
            )

        if not rows:
            return 0
        await PipelineLogRepository(session).save_all(rows)
        record_pipeline_result("error" if any(r.result == "error" for r in rows) else "success")
        _LOG.info("Persisted %d pipeline log rows for source=%s", len(rows), source)
        return len(rows)

    async def record_book_event(
        self,
        session: AsyncSession,
        *,
        source_label: str,
        source_full: str | None,
        source_type: str | None,
        document_process_id: UUID | None,
        success: bool,
        output: str,
        stage: str = "book",
    ) -> None:
        """Persist a single book-stage log row (poller paths)."""
        from learning_platform.infrastructure.persistence.models.pipeline_log import (
            PipelineLogRow,
        )

        text, _ = truncate(output)
        session.add(
            PipelineLogRow(
                source=source_label,
                source_full=source_full,
                source_type=source_type,
                stage=stage,
                output=text,
                result="success" if success else "error",
                document_process_id=document_process_id,
            )
        )

    # ── Failure capture / checkpoints / resume ────────────────────────

    async def capture_failure(
        self,
        session: AsyncSession,
        document_process_id: UUID,
    ) -> None:
        """Mark failed/completed stages on the process row from collected events."""
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        if not self._events:
            return
        proc_repo = DocumentProcessRepository(session)
        proc_row = await proc_repo.find_by_id(document_process_id)
        if proc_row is None:
            return
        failed_stage: str | None = None
        failed_error: str | None = None
        for event in self._events:
            event_type = str(getattr(getattr(event, "event_type", None), "name", ""))
            if event_type == "STAGE_FAILED":
                failed_stage = str(event.stage)
                failed_error = str((event.data or {}).get("error", ""))
            elif event_type == "STAGE_COMPLETED":
                await proc_repo.record_stage_completed(proc_row, str(event.stage))
        if failed_stage:
            await proc_repo.record_stage_failed(
                proc_row,
                failed_stage,
                failed_error or proc_row.error_message or "Pipeline error, will retry",
            )

    def make_checkpoint_hook(
        self,
        document_process_id: UUID,
        session_factory: Any,
    ) -> Any:
        """Build a post-stage hook persisting resume checkpoints."""
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        async def _hook(stage_name: str, payload: dict[str, Any]) -> None:
            async with session_factory() as session:
                proc_repo = DocumentProcessRepository(session)
                proc_row = await proc_repo.find_by_id(document_process_id)
                if proc_row is None:
                    return
                now_iso = datetime.now(timezone.utc).isoformat()
                if stage_name == "normalizer":
                    document = payload.get("document")
                    if document is None:
                        return
                    await proc_repo.record_stage_completed(proc_row, "normalizer")
                    await proc_repo.update_resume_state(
                        proc_row,
                        resume_state={
                            "normalized_document": document.model_dump(mode="json"),
                            "saved_at": now_iso,
                        },
                    )
                elif stage_name == "concept_extractor":
                    if not _has_keys(payload, "document", "units", "annotations", "concepts"):
                        return
                    await proc_repo.record_stage_completed(proc_row, "concept_extractor")
                    await proc_repo.update_resume_state(
                        proc_row,
                        resume_state={
                            "normalized_document": _dump(payload["document"]),
                            "units": [_dump(u) for u in payload["units"]],
                            "annotations": [_dump(a) for a in payload["annotations"]],
                            "concepts": _dump(payload["concepts"]),
                            "saved_at": now_iso,
                        },
                    )
                elif stage_name == "graph_builder":
                    if not _has_keys(
                        payload, "document", "units", "annotations", "concepts", "graph"
                    ):
                        return
                    await proc_repo.record_stage_completed(proc_row, "graph_builder")
                    await proc_repo.update_resume_state(
                        proc_row,
                        resume_state={
                            "normalized_document": _dump(payload["document"]),
                            "units": [_dump(u) for u in payload["units"]],
                            "annotations": [_dump(a) for a in payload["annotations"]],
                            "concepts": _dump(payload["concepts"]),
                            "graph": _dump(payload["graph"]),
                            "saved_at": now_iso,
                        },
                    )
                await session.commit()

        return _hook

    async def restore_resume_payload(
        self,
        resume_payload: dict[str, Any],
        *,
        expected_stage: str,
    ) -> ResumePayload:
        """Validate a stored resume payload into (document, units, ..., graph)."""
        from pydantic import TypeAdapter

        from learning_platform.models.annotation import Annotation
        from learning_platform.models.concept import ConceptMap
        from learning_platform.models.document import CanonicalDocument
        from learning_platform.models.knowledge_graph import KnowledgeGraph
        from learning_platform.models.learning_unit import LearningUnit

        document_data = resume_payload.get("normalized_document")
        if document_data is None:
            return None, None, None, None, None
        document = CanonicalDocument.model_validate(document_data)
        document.rebuild_index()
        if expected_stage == "page_grouping":
            return document, None, None, None, None
        units_data = resume_payload.get("units")
        concepts_data = resume_payload.get("concepts")
        if units_data is None or concepts_data is None:
            return None, None, None, None, None
        units = TypeAdapter(list[LearningUnit]).validate_python(units_data)
        annotations = TypeAdapter(list[Annotation]).validate_python(
            resume_payload.get("annotations") or []
        )
        concepts = ConceptMap.model_validate(concepts_data)
        if expected_stage == "graph_builder":
            return document, units, annotations, concepts, None
        graph_data = resume_payload.get("graph")
        if graph_data is None:
            return None, None, None, None, None
        graph = KnowledgeGraph.model_validate(graph_data)
        return document, units, annotations, concepts, graph

    async def finalize_success(
        self,
        session: AsyncSession,
        document_process_id: UUID | None,
        doc_ids: list[UUID],
        stages: list[str] | None = None,
    ) -> None:
        """Mark stages complete on the process row, clear resume, refresh health.

        *stages* lists the stages that actually ran (subset reprocessing);
        ``None`` means a full run (records ``pipeline`` as before).  Runs in
        the caller's transaction — no commit here.
        """
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )
        from learning_platform.services.document_health import refresh_document_health

        if document_process_id is not None:
            proc_repo = DocumentProcessRepository(session)
            proc_row = await proc_repo.find_by_id(document_process_id)
            if proc_row is not None:
                for stage in stages or ["pipeline"]:
                    await proc_repo.record_stage_completed(proc_row, stage)
                await proc_repo.update_resume_state(proc_row, resume_state=None)
        for doc_id in doc_ids:
            try:
                await refresh_document_health(session, doc_id)
            except Exception:  # noqa: BLE001 — health denorm must not fail runs
                _LOG.warning("Health refresh failed for doc %s", doc_id, exc_info=True)

    # ── Targeted reprocessing ───────────────────────────────

    def resolve_target_definition(
        self,
        row: Any,
        full_definition: Any,
    ) -> Any:
        """Compute the effective stage definition for a process row.

        * No ``target_stages`` → the full definition (legacy resume path).
        * With ``target_stages`` → those stages, plus everything downstream
          of the earliest one when ``cascade_downstream`` is set (default).
        """
        target_stages: list[str] | None = getattr(row, "target_stages", None)
        if not target_stages:
            return full_definition
        # Validate names first for a clear error listing available stages.
        full_definition.select(*target_stages)
        if getattr(row, "cascade_downstream", True) is False:
            return full_definition.select(*target_stages)
        names = full_definition.names()
        earliest = min(names.index(name) for name in target_stages)
        return full_definition.slice_from(names[earliest])

    async def hydrate_state(self, session: AsyncSession, row: Any, doc_id: UUID) -> Any:
        """Build a :class:`DocState` for targeted reprocessing.

        Each slot prefers the row's stored checkpoints (freshest for failed
        runs) and falls back to persisted ``lp_*`` artifacts (completed
        runs have their checkpoints cleared on success).  Pages and study
        plans are never checkpointed: pages are rebuilt by running stages,
        plans load from the DB.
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
        from learning_platform.pipeline.definition import DocState

        checkpoint = dict(getattr(row, "resume_state_json", None) or {})
        processing_run_id = getattr(row, "processing_run_id", None)
        document = self._validate_checkpoint_slot(checkpoint, "normalized_document", "document")
        units = self._validate_checkpoint_slot(checkpoint, "units", "units")
        annotations = self._validate_checkpoint_slot(checkpoint, "annotations", "annotations")
        concepts = self._validate_checkpoint_slot(checkpoint, "concepts", "concepts")
        graph = self._validate_checkpoint_slot(checkpoint, "graph", "graph")

        if document is None:
            document = await DocumentRepository(session).find_document(doc_id)
        if not units:
            units = await LearningUnitRepository(session).find_by_document(doc_id)
        if not annotations:
            annotation_repo = AnnotationRepository(session)
            annotations = (
                await annotation_repo.find_by_legacy_document(doc_id)
                if processing_run_id is None
                else await annotation_repo.find_by_run(doc_id, processing_run_id)
            )
        if concepts is None:
            concept_repo = ConceptRepository(session)
            concepts = (
                await concept_repo.find_by_legacy_document(doc_id)
                if processing_run_id is None
                else await concept_repo.find_by_run(doc_id, processing_run_id)
            )
        if graph is None:
            graph_repo = KnowledgeGraphRepository(session)
            graph = (
                await graph_repo.find_by_legacy_document(doc_id)
                if processing_run_id is None
                else await graph_repo.find_by_run(doc_id, processing_run_id)
            )
        study_plan = await StudyPlanRepository(session).find_by_document(doc_id)

        return DocState(
            document=document,
            pages=[],
            units=list(units or []),
            annotations=list(annotations or []),
            concepts=concepts,
            graph=graph,
            study_plan=study_plan,
        )

    @staticmethod
    def _validate_checkpoint_slot(payload: dict[str, Any], key: str, kind: str) -> Any | None:
        """Parse one checkpoint slot; return ``None`` when absent or corrupt."""
        from pydantic import TypeAdapter

        from learning_platform.models.annotation import Annotation
        from learning_platform.models.concept import ConceptMap
        from learning_platform.models.document import CanonicalDocument
        from learning_platform.models.knowledge_graph import KnowledgeGraph
        from learning_platform.models.learning_unit import LearningUnit

        data = payload.get(key)
        if data is None:
            return None
        try:
            if kind == "document":
                document = CanonicalDocument.model_validate(data)
                document.rebuild_index()
                return document
            if kind == "units":
                return TypeAdapter(list[LearningUnit]).validate_python(data)
            if kind == "annotations":
                return TypeAdapter(list[Annotation]).validate_python(data)
            if kind == "concepts":
                return ConceptMap.model_validate(data)
            if kind == "graph":
                return KnowledgeGraph.model_validate(data)
        except Exception:  # noqa: BLE001 — corrupt slots fall back to DB artifacts
            _LOG.debug("Checkpoint slot %s failed validation; using DB fallback", key)
        return None

    async def run_requested_stages(
        self,
        *,
        session: AsyncSession,
        row: Any,
        loop: Any,
        file_path: str,
        doc_id: UUID,
        pipeline_id: Any,
        checkpoint_hook: Any | None = None,
    ) -> tuple[Any, list[str]]:
        """Execute the stages requested on a ``reprocess`` row.

        Hydrates state from checkpoints/DB artifacts, rebuilds transient
        pages structurally when needed, runs the effective definition
        (requested stages ± downstream cascade), and returns the final
        :class:`DocState` plus the names of stages that actually ran, for
        persistence.  Raises ``ValueError`` for unknown stages and
        ``MissingStageInputError`` when inputs cannot be hydrated.
        """
        from learning_platform.pipeline.document_loop import LoopRunContext

        definition = self.resolve_target_definition(row, loop.definition)
        requested = list(getattr(row, "target_stages", None) or definition.names())
        _LOG.info(
            "Reprocessing stages %s (cascade=%s) for process %s file %s",
            requested,
            getattr(row, "cascade_downstream", True),
            getattr(row, "id", "?"),
            file_path,
        )
        state = await self.hydrate_state(session, row, doc_id)
        ctx = LoopRunContext(pipeline_id=pipeline_id)
        ran_extra: list[str] = []
        if (
            state.document is not None
            and not state.pages
            and any("pages" in spec.inputs for spec in definition.stages)
        ):
            # Pages are transient (never persisted): rebuild them structurally
            # so downstream stages have content to work on.  This stage is
            # deterministic and touch-free for the DB.
            _LOG.info("Rebuilding pages structurally for targeted reprocessing")
            state = await loop.run_stages_async(
                loop.definition.select("page_grouping"), state, ctx, checkpoint_hook
            )
            ran_extra.append("page_grouping")
        # Narrow validation to the requested set for a clear early error;
        # execution re-validates each stage just before it runs.
        subset = loop.definition.select(*requested)
        loop.validate_inputs(subset, state)
        state = await loop.run_stages_async(definition, state, ctx, checkpoint_hook)
        return state, ran_extra + list(definition.names())


# (document, units, annotations, concepts, graph) — Nones when not restorable.
ResumePayload = tuple[Any, list[Any] | None, list[Any] | None, Any, Any]


def _has_keys(payload: dict[str, Any], *keys: str) -> bool:
    """Return True when every *key* is present and not None."""
    return all(payload.get(k) is not None for k in keys)


def _dump(model: Any) -> Any:
    """Serialize a pydantic model to JSON-compatible data."""
    return model.model_dump(mode="json")


def run_correlation(
    document_process_id: UUID | None = None, pipeline_id: str | None = None
) -> Any:
    """Return a correlation context manager for a pipeline run."""
    fields = {}
    if document_process_id is not None:
        fields["document_process_id"] = str(document_process_id)
    if pipeline_id is not None:
        fields["pipeline_id"] = pipeline_id
    return correlation_context(**fields)
