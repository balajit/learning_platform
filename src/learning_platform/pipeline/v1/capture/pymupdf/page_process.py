"""Hard-deadline, resource-supervised isolation for one PyMuPDF page.

The coordinator remains sequential, and each page runs in a disposable process.
The worker publishes a bounded result file atomically; the parent polls process
state rather than blocking on a pipe receive, so cancellation and deadlines stay
observable while the worker serializes its result.
RSS enforcement is sampled and supervisory; container/cgroup limits are still
required where an absolute OS-enforced memory ceiling is mandatory.
"""

from __future__ import annotations

import json
import logging
import multiprocessing
import os
import tempfile
import time
from collections.abc import Iterator, Mapping
from multiprocessing.process import BaseProcess
from pathlib import Path
from threading import Event, Thread
from typing import Any, Literal

import psutil
from pydantic import BaseModel, TypeAdapter

from learning_platform.pipeline.v1.capture.contracts import (
    CapturedFacetOutcome,
    CapturePageOutcome,
    CaptureProfile,
    PageCaptureResult,
    PageWorkItem,
)


logger = logging.getLogger(__name__)


def _failure_result(
    work_item: PageWorkItem,
    profile: CaptureProfile,
    *,
    error_code: str,
    reason: str,
    status: Literal["failed", "unavailable"] = "failed",
) -> PageCaptureResult:
    facets = [
        CapturedFacetOutcome(
            facet=name,
            status="unsupported" if name in profile.unsupported_facets else "unavailable",
            detail=reason,
        )
        for name in sorted(
            set(profile.required_facets)
            | set(profile.optional_facets)
            | set(profile.unsupported_facets)
        )
    ]
    facets.append(CapturedFacetOutcome(
        facet="page",
        status="unavailable" if status == "unavailable" else "capture_failed",
        detail=reason,
    ))
    failures: tuple[dict[str, Any], ...] = (
        ()
        if status == "unavailable"
        else ({
            "facet": "page",
            "error": error_code,
            "message": reason,
        },)
    )
    return PageCaptureResult(
        work_item=work_item,
        outcome=CapturePageOutcome(
            page_index=work_item.page_index,
            status=status,
            reason=f"{error_code}: {reason}",
        ),
        facets=tuple(facets),
        failures=failures,
    )




def _iter_json_string(value: str) -> Iterator[str]:
    """Escape strings incrementally without copying a complete large value."""
    yield '"'
    buffer: list[str] = []
    for character in value:
        if ord(character) < 0x20 or character in (chr(34), chr(92)):
            if buffer:
                yield "".join(buffer)
                buffer.clear()
            yield json.dumps(character, ensure_ascii=False)[1:-1]
            continue
        buffer.append(character)
        if len(buffer) >= 8192:
            yield "".join(buffer)
            buffer.clear()
    if buffer:
        yield "".join(buffer)
    yield '"'



def _iter_json_chunks(value: Any) -> Iterator[str]:
    """Yield JSON text without materializing a complete nested model dictionary."""
    if isinstance(value, BaseModel):
        yield "{"
        first = True
        for field_name, field in type(value).model_fields.items():
            if field.exclude is True:
                continue
            if not first:
                yield ","
            first = False
            yield from _iter_json_string(field_name)
            yield ":"
            yield from _iter_json_chunks(getattr(value, field_name))
        yield "}"
        return
    if isinstance(value, Mapping):
        yield "{"
        for index, (key, item) in enumerate(value.items()):
            if index:
                yield ","
            yield from _iter_json_string(str(key))
            yield ":"
            yield from _iter_json_chunks(item)
        yield "}"
        return
    if isinstance(value, (list, tuple)):
        yield "["
        for index, item in enumerate(value):
            if index:
                yield ","
            yield from _iter_json_chunks(item)
        yield "]"
        return
    if isinstance(value, str):
        yield from _iter_json_string(value)
        return
    json_value = TypeAdapter(type(value)).dump_python(value, mode="json")
    yield from json.JSONEncoder(
        ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).iterencode(json_value)


def _capture_page_child(
    source_path: str,
    work_item_json: str,
    profile_json: str,
    result_path: str,
    max_result_bytes: int,
) -> None:
    """Capture and stream JSON to a bounded private file, never a blocking pipe."""
    from learning_platform.pipeline.v1.capture.pymupdf.page_capture import (
        PyMuPDFPageCaptureWorker,
    )

    work_item = PageWorkItem.model_validate_json(work_item_json)
    profile = CaptureProfile.model_validate_json(profile_json)
    try:
        import pymupdf

        document = pymupdf.open(source_path)  # type: ignore[no-untyped-call]
        try:
            if bool(getattr(document, "needs_pass", False)):
                raise ValueError("encrypted PDF requires a password; password capture is unsupported")
            result = PyMuPDFPageCaptureWorker().capture_page(document, work_item, profile)
        finally:
            document.close()  # type: ignore[no-untyped-call]
    except Exception as exc:
        result = _failure_result(
            work_item,
            profile,
            error_code="page_worker_exception",
            reason=f"{type(exc).__name__}: {exc}",
        )

    destination = Path(result_path)
    partial = destination.with_suffix(".partial")
    complete = destination.with_suffix(".complete")
    oversized = destination.with_suffix(".oversized")
    written = 0
    with partial.open("xb") as stream:
        for chunk in _iter_json_chunks(result):
            for offset in range(0, len(chunk), 16_384):
                encoded = chunk[offset : offset + 16_384].encode("utf-8")
                written += len(encoded)
                if written > max_result_bytes:
                    stream.close()
                    partial.unlink(missing_ok=True)
                    oversized.touch(exist_ok=False)
                    return
                stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(partial, destination)
    completion_tmp = complete.with_suffix(".complete.partial")
    with completion_tmp.open("x", encoding="ascii") as stream:
        stream.write(str(time.monotonic_ns()))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(completion_tmp, complete)
    # The worker is disposable. Its result and completion marker are durable;
    # bypass interpreter finalization, which may wait on native/OCR thread pools.
    os._exit(0)


def _memory_snapshot(
    parent: psutil.Process,
    worker_pid: int | None = None,
) -> tuple[int, int, int]:
    """Return parent RSS, all descendant RSS, and the selected worker RSS."""
    parent_rss = parent.memory_info().rss
    descendant_rss = 0
    worker_rss = 0
    worker_found = False
    for child in parent.children(recursive=True):
        try:
            child_rss = child.memory_info().rss
        except psutil.NoSuchProcess:
            continue
        descendant_rss += child_rss
        if child.pid == worker_pid:
            worker_rss = child_rss
            worker_found = True
    if worker_pid is not None and not worker_found:
        try:
            worker_rss = psutil.Process(worker_pid).memory_info().rss
            descendant_rss += worker_rss
        except psutil.NoSuchProcess:
            pass
    return parent_rss, descendant_rss, worker_rss


class ProcessTreeRssMonitor:
    """Continuously sample coordinator plus descendant RSS for a capture run.

    An over-budget observation is raised at the next coordinator checkpoint.
    This is supervisory protection, not an OS-enforced memory reservation.
    """

    def __init__(self, max_total_rss_bytes: int, *, interval_seconds: float = 0.05) -> None:
        if max_total_rss_bytes <= 0:
            raise ValueError("max_total_rss_bytes must be positive")
        self.max_total_rss_bytes = max_total_rss_bytes
        self.interval_seconds = interval_seconds
        self.peak_rss_bytes = 0
        self._stop = Event()
        self._thread: Thread | None = None
        self._failure: str | None = None
        self._parent = psutil.Process(os.getpid())

    def _sample(self, phase: str) -> None:
        try:
            parent_rss, descendant_rss, _ = _memory_snapshot(self._parent)
        except psutil.Error as exc:
            self._failure = (
                f"resource_monitor_failed during {phase}: "
                f"unable to sample process-tree RSS ({type(exc).__name__})"
            )
            return
        total = parent_rss + descendant_rss
        self.peak_rss_bytes = max(self.peak_rss_bytes, total)
        if total > self.max_total_rss_bytes and self._failure is None:
            self._failure = (
                f"total_rss_limit_exceeded during {phase}: process-tree RSS "
                f"{total} exceeds max_total_rss_bytes {self.max_total_rss_bytes}"
            )

    def _run(self) -> None:
        while not self._stop.is_set():
            self._sample("capture_run")
            self._stop.wait(self.interval_seconds)

    def __enter__(self) -> ProcessTreeRssMonitor:
        self._sample("capture_start")
        self._thread = Thread(
            target=self._run,
            name="pymupdf-capture-rss-monitor",
            daemon=True,
        )
        self._thread.start()
        try:
            self.check("capture_start")
        except Exception:
            self._stop.set()
            self._thread.join()
            raise
        return self

    def check(self, phase: str) -> None:
        self._sample(phase)
        if self._failure is not None:
            raise RuntimeError(self._failure)

    def seal(self) -> None:
        """Stop sampling and make the final pre-publication budget decision."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        self._sample("pre_publication")
        if self._failure is not None:
            raise RuntimeError(self._failure)

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if not self._stop.is_set():
            self._stop.set()
            if self._thread is not None:
                self._thread.join()
            self._sample("capture_finish")
        if exc_type is None and self._failure is not None:
            raise RuntimeError(self._failure)

def _stop_process(process: BaseProcess) -> None:
    """Terminate a worker and prove it has exited and been reaped.

    Returning while the child is still alive would let capture continue with an
    unaccounted process consuming resources or writing to a stale pipe.
    """
    if process.pid is None:
        return
    if process.is_alive():
        process.terminate()
        process.join(timeout=1.0)
    if process.is_alive():
        process.kill()
        process.join(timeout=1.0)
    if process.is_alive():
        raise RuntimeError(
            f"isolated page worker could not be reaped (pid={process.pid})"
        )
    # join() is required even when is_alive() is already false so the child
    # exit status and OS process resources are collected by multiprocessing.
    process.join()
    if process.exitcode is None:
        raise RuntimeError(
            f"isolated page worker has no exit status after join (pid={process.pid})"
        )


def capture_page_isolated(
    source_path: str | os.PathLike[str],
    work_item: PageWorkItem,
    profile: CaptureProfile,
    *,
    cancellation: Event | None = None,
    max_result_bytes: int | None = None,
) -> PageCaptureResult:
    """Capture one page under a hard wall-clock deadline and sampled RSS ceilings."""
    if cancellation is not None and cancellation.is_set():
        return _failure_result(
            work_item,
            profile,
            error_code="page_capture_cancelled",
            reason="capture cancelled before page worker started",
            status="unavailable",
        )
    result_limit = (
        profile.limits.max_temp_storage_bytes
        if max_result_bytes is None else max_result_bytes
    )
    if result_limit <= 0:
        return _failure_result(
            work_item,
            profile,
            error_code="temp_storage_limit_exceeded",
            reason="no temporary-storage budget remains for another page result",
        )

    try:
        parent = psutil.Process(os.getpid())
        parent_rss, descendant_rss, _ = _memory_snapshot(parent)
    except psutil.Error as exc:
        return _failure_result(
            work_item,
            profile,
            error_code="resource_monitor_failed",
            reason=f"unable to measure coordinator RSS: {type(exc).__name__}",
        )
    process_tree_rss = parent_rss + descendant_rss
    if process_tree_rss >= profile.limits.max_total_rss_bytes:
        return _failure_result(
            work_item,
            profile,
            error_code="total_rss_limit_exceeded",
            reason=(
                "coordinator process-tree RSS already meets/exceeds max_total_rss_bytes "
                f"({process_tree_rss} >= {profile.limits.max_total_rss_bytes})"
            ),
        )

    # Leave room for JSON parsing and Pydantic object expansion in the parent.
    transfer_headroom = max(
        1,
        (profile.limits.max_total_rss_bytes - process_tree_rss) // 4,
    )
    result_limit = min(result_limit, transfer_headroom)

    process_directory = tempfile.TemporaryDirectory(prefix="pymupdf-page-result-")
    result_path = Path(process_directory.name) / "result.json"
    complete_path = result_path.with_suffix(".complete")
    oversized_path = result_path.with_suffix(".oversized")
    context = multiprocessing.get_context("spawn")
    process = context.Process(
        target=_capture_page_child,
        args=(
            str(Path(source_path)),
            work_item.model_dump_json(),
            profile.model_dump_json(),
            str(result_path),
            result_limit,
        ),
        name=f"pymupdf-page-{work_item.page_index}",
    )
    deadline_ns = time.monotonic_ns() + int(
        profile.limits.max_page_seconds * 1_000_000_000
    )
    try:
        process.start()
    except Exception as exc:
        process_directory.cleanup()
        return _failure_result(
            work_item,
            profile,
            error_code="worker_start_failed",
            reason=f"unable to start isolated page worker: {type(exc).__name__}: {exc}",
        )

    failure_code: str | None = None
    failure_reason: str | None = None
    stop_attempted = False
    try:
        while True:
            if cancellation is not None and cancellation.is_set():
                failure_code = "page_capture_cancelled"
                failure_reason = "capture cancelled while page worker was running"
                break

            if process.pid is not None and process.is_alive():
                try:
                    parent_rss, descendant_rss, worker_rss = _memory_snapshot(
                        parent, process.pid
                    )
                except psutil.NoSuchProcess:
                    parent_rss, descendant_rss, worker_rss = _memory_snapshot(parent)
                except psutil.Error as exc:
                    failure_code = "resource_monitor_failed"
                    failure_reason = f"unable to sample capture RSS: {type(exc).__name__}"
                    break
                if worker_rss > profile.limits.max_worker_rss_bytes:
                    failure_code = "worker_rss_limit_exceeded"
                    failure_reason = (
                        f"worker RSS {worker_rss} exceeds "
                        f"max_worker_rss_bytes {profile.limits.max_worker_rss_bytes}"
                    )
                    break
                if parent_rss + descendant_rss > profile.limits.max_total_rss_bytes:
                    failure_code = "total_rss_limit_exceeded"
                    failure_reason = (
                        f"coordinator process-tree RSS {parent_rss + descendant_rss} exceeds "
                        f"max_total_rss_bytes {profile.limits.max_total_rss_bytes}"
                    )
                    break

            if oversized_path.exists():
                failure_code = "temp_storage_limit_exceeded"
                failure_reason = (
                    "serialized page result exceeds the remaining temporary-storage "
                    f"budget ({result_limit} bytes)"
                )
                break

            if complete_path.exists() and result_path.is_file():
                process.join(timeout=0.5)
                if process.is_alive():
                    # The child has atomically published and fsynced its complete
                    # result. No more evidence writes occur after the completion
                    # marker, so force-reap a worker stuck in interpreter/native
                    # cleanup instead of discarding an already complete result.
                    logger.warning(
                        "page worker %s remained alive after publishing its complete result; "
                        "terminating and reaping it",
                        process.pid,
                    )
                    _stop_process(process)
                elif process.exitcode != 0:
                    failure_code = "page_worker_crashed"
                    failure_reason = (
                        f"isolated page worker exited abnormally (exit={process.exitcode})"
                    )
                    break
                try:
                    finished_at_ns = int(complete_path.read_text(encoding="ascii"))
                    if finished_at_ns > deadline_ns:
                        failure_code = "page_time_limit_exceeded"
                        failure_reason = "isolated page worker completed after max_page_seconds"
                        break
                    if result_path.stat().st_size > result_limit:
                        failure_code = "temp_storage_limit_exceeded"
                        failure_reason = "serialized page result exceeded its file budget"
                        break
                    payload = result_path.read_bytes()
                except (OSError, ValueError) as exc:
                    failure_code = "invalid_page_worker_result"
                    failure_reason = (
                        f"unable to read completed page result: {type(exc).__name__}"
                    )
                    break
                try:
                    result = PageCaptureResult.model_validate_json(payload)
                except Exception as exc:
                    failure_code = "invalid_page_worker_result"
                    failure_reason = (
                        f"page worker returned invalid serialized evidence: {type(exc).__name__}"
                    )
                    break
                if result.work_item.work_id != work_item.work_id:
                    failure_code = "page_worker_identity_mismatch"
                    failure_reason = "page worker returned evidence for a different page work item"
                    break
                try:
                    parent_rss, descendant_rss, _ = _memory_snapshot(parent)
                    if parent_rss + descendant_rss > profile.limits.max_total_rss_bytes:
                        failure_code = "total_rss_limit_exceeded"
                        failure_reason = (
                            "coordinator process-tree RSS exceeded max_total_rss_bytes "
                            "after result deserialization"
                        )
                        break
                except psutil.Error as exc:
                    failure_code = "resource_monitor_failed"
                    failure_reason = (
                        f"unable to verify coordinator RSS after result: {type(exc).__name__}"
                    )
                    break
                return result

            if not process.is_alive():
                failure_code = "page_worker_crashed"
                failure_reason = (
                    f"isolated page worker exited without a result (exit={process.exitcode})"
                )
                break
            if time.monotonic_ns() >= deadline_ns:
                failure_code = "page_time_limit_exceeded"
                failure_reason = (
                    "isolated page worker exceeded max_page_seconds "
                    f"({profile.limits.max_page_seconds})"
                )
                break
            time.sleep(0.02)

        stop_attempted = True
        _stop_process(process)
        return _failure_result(
            work_item,
            profile,
            error_code=failure_code or "page_worker_crashed",
            reason=failure_reason or "page worker failed without a result",
            status="unavailable" if failure_code == "page_capture_cancelled" else "failed",
        )
    finally:
        if process.is_alive() and not stop_attempted:
            _stop_process(process)
        if process.pid is not None and not process.is_alive():
            process.close()
        process_directory.cleanup()
