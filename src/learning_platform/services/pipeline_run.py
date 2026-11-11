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
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.core.logging_setup import correlation_context, get_logger
from learning_platform.core.source_identity import detect_source_type
from learning_platform.core.telemetry import (
    TelemetryCollector,
    classify_error_code,
    record_pipeline_result,
)
from learning_platform.core.text_utils import truncate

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
                stage="book",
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
    ) -> None:
        """Mark the process pipeline stage complete, clear resume, refresh health.

        Runs in the caller's transaction — no commit here.
        """
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )
        from learning_platform.services.document_health import refresh_document_health

        if document_process_id is not None:
            proc_repo = DocumentProcessRepository(session)
            proc_row = await proc_repo.find_by_id(document_process_id)
            if proc_row is not None:
                await proc_repo.record_stage_completed(proc_row, "pipeline")
                await proc_repo.update_resume_state(proc_row, resume_state=None)
        for doc_id in doc_ids:
            try:
                await refresh_document_health(session, doc_id)
            except Exception:  # noqa: BLE001 — health denorm must not fail runs
                _LOG.warning("Health refresh failed for doc %s", doc_id, exc_info=True)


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
