"""Lightweight telemetry — counters, timings, and stage records.

Stdlib-only facade so the pipeline stays dependency-free.  The pipeline
emits ``PipelineEvent``s on the event bus; :class:`TelemetryCollector`
subscribes to the bus and builds per-stage records
(``started_at``/``completed_at``/``elapsed_ms``/``attempts``/``error``/
``error_code``) that the application layer persists as
``stage_output_json``.  :class:`TelemetryRegistry` additionally keeps
in-memory counters and timing distributions for health checks and tests.

Nothing here performs I/O — persistence is the recorder's job.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

_LOG = logging.getLogger(__name__)


def utcnow() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


def elapsed_ms_from_event_data(data: dict[str, Any]) -> int | None:
    """Extract elapsed milliseconds from a stage event payload.

    Accepts ``elapsed_ms`` (int/float) or ``elapsed_seconds`` (float).
    Returns ``None`` when neither is present or parseable.
    """
    val = data.get("elapsed_ms")
    if isinstance(val, (int, float)):
        return int(val)
    val = data.get("elapsed_seconds")
    if val is None:
        return None
    try:
        return int(float(val) * 1000)
    except (TypeError, ValueError):
        return None


class StageTimer:
    """Measure a stage execution window.

    Use as a context manager; on exit exposes ``elapsed_ms``,
    ``started_at`` and ``completed_at`` (UTC).  Never raises.
    """

    def __init__(self, stage: str) -> None:
        self.stage = stage
        self.started_at: datetime = utcnow()
        self.completed_at: datetime | None = None
        self.elapsed_ms: int | None = None
        self._start_mono = time.monotonic()

    def __enter__(self) -> StageTimer:
        return self

    def __exit__(self, *exc: object) -> None:
        self.completed_at = utcnow()
        self.elapsed_ms = int((time.monotonic() - self._start_mono) * 1000)

    def window(self, fallback_elapsed_ms: int | None = None) -> tuple[datetime | None, datetime]:
        """Return ``(started_at, completed_at)`` for persistence.

        When the timer never ran (event replay path), derive ``started_at``
        by subtracting *fallback_elapsed_ms* from ``completed_at``.
        """
        completed = self.completed_at or utcnow()
        started: datetime | None = self.started_at
        if self.completed_at is None and fallback_elapsed_ms is not None:
            from datetime import timedelta

            started = completed - timedelta(milliseconds=fallback_elapsed_ms)
        return started, completed


class TelemetryRegistry:
    """Thread-safe in-memory counters and timing distributions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._timings_ms: dict[str, list[int]] = defaultdict(list)

    def increment(self, name: str, amount: int = 1) -> None:
        """Increment counter *name* by *amount*."""
        with self._lock:
            self._counters[name] += amount

    def record_timing(self, name: str, elapsed_ms: int) -> None:
        """Record a timing sample (milliseconds) for *name*."""
        with self._lock:
            self._timings_ms[name].append(elapsed_ms)

    def counter(self, name: str) -> int:
        """Return the current value of counter *name*."""
        with self._lock:
            return self._counters.get(name, 0)

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-serialisable snapshot (for health checks/tests)."""
        with self._lock:
            timings = {
                name: {
                    "count": len(samples),
                    "total_ms": sum(samples),
                    "max_ms": max(samples) if samples else 0,
                }
                for name, samples in self._timings_ms.items()
            }
            return {"counters": dict(self._counters), "timings": timings}

    def reset(self) -> None:
        """Clear all counters and timings (tests)."""
        with self._lock:
            self._counters.clear()
            self._timings_ms.clear()


_default_registry = TelemetryRegistry()


def get_registry() -> TelemetryRegistry:
    """Return the process-global telemetry registry."""
    return _default_registry


@contextmanager
def time_stage(
    stage: str,
    registry: TelemetryRegistry | None = None,
) -> Iterator[StageTimer]:
    """Time a stage, recording ``stage.<name>.completed`` + duration.

    Failures inside the block still record timing, then propagate.
    """
    reg = registry or _default_registry
    timer = StageTimer(stage)
    with timer:
        try:
            yield timer
        finally:
            if timer.elapsed_ms is not None:
                reg.record_timing(f"stage.{stage}.duration_ms", timer.elapsed_ms)
    reg.increment(f"stage.{stage}.completed")


@dataclass
class StageRecord:
    """Telemetry-derived view of one stage execution (persistable)."""

    stage: str
    result: str  # "success" | "error"
    started_at: datetime | None = None
    completed_at: datetime | None = None
    elapsed_ms: int | None = None
    attempts: int = 1
    error: str = ""
    error_code: str | None = None
    counts: dict[str, object] = field(default_factory=dict)


class TelemetryCollector:
    """Build :class:`StageRecord`s by subscribing to the pipeline event bus.

    Replaces ad-hoc per-call-site event-collector closures with a single
    boundary: pipeline emits events → collector accumulates → recorder
    persists.  Also mirrors counts into a :class:`TelemetryRegistry`.
    """

    def __init__(self, registry: TelemetryRegistry | None = None) -> None:
        self._registry = registry or _default_registry
        self._records: dict[str, StageRecord] = {}
        self._order: list[str] = []
        self._pipeline_id: str | None = None

    @property
    def pipeline_id(self) -> str | None:
        """Pipeline ID captured from ``PIPELINE_STARTED`` (if seen)."""
        return self._pipeline_id

    def subscribe(self, event_bus: Any, source: str | None = None) -> bool:
        """Subscribe to *event_bus*; filter to one pipeline when *source* given."""
        subscribe = getattr(event_bus, "subscribe", None)
        if subscribe is None:
            return False
        if source is None:
            subscribe(self.collect)
            return True

        def _filtered(event: Any) -> None:
            if getattr(event, "event_type", None) == "PIPELINE_STARTED" and (
                event.data.get("source") == source
            ):
                self._pipeline_id = str(event.pipeline_id)
            if self._pipeline_id is None:
                return
            if str(event.pipeline_id) != self._pipeline_id:
                return
            self.collect(event)

        subscribe(_filtered)
        return True

    def unsubscribe(self, event_bus: Any) -> None:
        """Best-effort unsubscribe (bus may not support it)."""
        unsubscribe = getattr(event_bus, "unsubscribe", None)
        if unsubscribe is None:
            return
        try:
            unsubscribe(self.collect)
        except Exception:  # noqa: BLE001 — best-effort cleanup only
            _LOG.debug("TelemetryCollector.unsubscribe failed", exc_info=True)

    def collect(self, event: Any) -> None:
        """Fold one pipeline event into the stage records."""
        from learning_platform.pipeline.events import EventType

        event_type = getattr(event, "event_type", None)
        stage = str(getattr(event, "stage", "") or "")
        data = getattr(event, "data", None) or {}
        now = utcnow()

        if event_type == EventType.PIPELINE_STARTED:
            self._pipeline_id = str(getattr(event, "pipeline_id", ""))
            self._registry.increment("pipeline.started")
        elif event_type == EventType.STAGE_STARTED and stage:
            self._upsert(stage).started_at = now
            self._registry.increment("stage.started")
            self._registry.increment(f"stage.{stage}.started")
        elif event_type in (EventType.STAGE_COMPLETED, EventType.STAGE_FAILED) and stage:
            rec = self._upsert(stage)
            rec.completed_at = now
            rec.elapsed_ms = elapsed_ms_from_event_data(data)
            if rec.started_at is None and rec.elapsed_ms is not None:
                from datetime import timedelta

                rec.started_at = now - timedelta(milliseconds=rec.elapsed_ms)
            if event_type == EventType.STAGE_FAILED:
                rec.result = "error"
                rec.error = str(data.get("error", ""))
                rec.error_code = self._classify(rec.error)
                self._registry.increment("stage.failed")
                self._registry.increment(f"stage.{stage}.failed")
            else:
                self._registry.increment("stage.completed")
                self._registry.increment(f"stage.{stage}.completed")
            attempts = data.get("attempts")
            if isinstance(attempts, int):
                rec.attempts = attempts
            for key in ("nodes", "units", "concepts", "graph_nodes", "graph_edges"):
                if key in data:
                    rec.counts[key] = data[key]
            if rec.elapsed_ms is not None:
                self._registry.record_timing(f"stage.{stage}.duration_ms", rec.elapsed_ms)
        elif event_type == EventType.STAGE_RETRYING and stage:
            rec = self._upsert(stage)
            attempts = data.get("attempt")
            if isinstance(attempts, int):
                rec.attempts = max(rec.attempts, attempts + 1)
            self._registry.increment("stage.retries")
            self._registry.increment(f"stage.{stage}.retries")
        elif event_type == EventType.PIPELINE_COMPLETED:
            self._registry.increment("pipeline.completed")
        elif event_type == EventType.PIPELINE_FAILED:
            self._registry.increment("pipeline.failed")

    def stage_records(self) -> list[StageRecord]:
        """Return accumulated stage records in first-seen order."""
        return [self._records[key] for key in self._order]

    def _upsert(self, stage: str) -> StageRecord:
        rec = self._records.get(stage)
        if rec is None:
            rec = StageRecord(stage=stage, result="success")
            self._records[stage] = rec
            self._order.append(stage)
        return rec

    @staticmethod
    def _classify(error: str) -> str | None:
        return classify_error_code(error)


def classify_error_code(error: str) -> str | None:
    """Map a free-text error to a ``PipelineErrorCode`` value (never raises)."""
    try:
        from learning_platform.pipeline.errors import classify_error

        return classify_error(error).value
    except Exception:  # noqa: BLE001 — taxonomy must never break callers
        _LOG.debug("Error classification failed", exc_info=True)
        return None


def record_pipeline_result(
    result: str,
    pipeline_id: UUID | None = None,
    registry: TelemetryRegistry | None = None,
) -> None:
    """Record a terminal pipeline outcome (``success`` | ``error``)."""
    (registry or _default_registry).increment(f"pipeline.{result}")
