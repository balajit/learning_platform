"""Behavioral tests for the isolated page-worker process boundary."""

from __future__ import annotations

import json
import multiprocessing
import os
import signal
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Thread, current_thread, main_thread
from typing import Any

import pymupdf
import pytest

from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.admission.source_admission import AdmittedSource
from learning_platform.pipeline.v1.capture import coordinator as capture_coordinator
from learning_platform.pipeline.v1.capture.contracts import (
    CapturePageOutcome,
    CaptureProfile,
    PageCaptureResult,
    PageWorkItem,
)
from learning_platform.pipeline.v1.capture.pymupdf import page_process
from learning_platform.pipeline.v1.capture.pymupdf.document_session import (
    capture_document_isolated,
)
from learning_platform.pipeline.v1.capture.pymupdf.page_process import (
    ProcessTreeRssMonitor,
    _failure_result,
    _iter_json_chunks,
    _stop_process,
    capture_page_isolated,
)
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile

pytestmark = pytest.mark.worker


def _prepare_page(tmp_path: Path) -> tuple[AdmittedSource, CaptureProfile, PageWorkItem]:
    source = tmp_path / "page-process.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    for index in range(5000):
        y = 10 + (index % 350)
        x = 10 + (index % 250)
        page.draw_rect(pymupdf.Rect(x, y, x + 1, y + 1))
    document.save(source)
    document.close()

    # Aggregate RSS includes the pytest coordinator and all descendants.
    # Keep normal capture tests independent of the CI runner's test-process baseline.
    limits = ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=2,
        max_text_bytes=100_000,
        max_drawings_per_page=10_000,
        max_image_bytes=2_000_000,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=30.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=60.0,
        max_document_worker_rss_bytes=512_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )
    admitted = admit_source(
        source,
        staging_directory=tmp_path / "private-source",
        limits=limits,
    )
    profile = create_pymupdf_capture_profile(limits)
    work_item = PageWorkItem(
        capture_identity="b" * 64,
        source_sha256=admitted.identity.sha256,
        page_index=0,
        profile_id=profile.profile_id,
        profile_version=profile.profile_version,
    )
    return admitted, profile, work_item


def test_process_tree_rss_monitor_enforces_real_process_budget() -> None:
    with (
        pytest.raises(RuntimeError, match="total_rss_limit_exceeded"),
        ProcessTreeRssMonitor(1) as monitor,
    ):
        monitor.check("test_checkpoint")


def test_successful_page_capture_reaps_worker(tmp_path) -> None:
    admitted, profile, work_item = _prepare_page(tmp_path)

    result = capture_page_isolated(admitted.path, work_item, profile)

    assert result.outcome.status == "captured"
    assert result.mapper_page is not None
    assert not [
        child for child in multiprocessing.active_children()
        if child.name.startswith("pymupdf-page-")
    ]


def test_published_result_is_accepted_after_slow_worker_exit(
    tmp_path, monkeypatch
) -> None:
    admitted, profile, work_item = _prepare_page(tmp_path)
    release_worker = Event()
    created_processes: list[Any] = []
    real_child = page_process._capture_page_child

    def delayed_child(*args: Any) -> None:
        real_child(*args)
        release_worker.wait(timeout=30.0)

    class DelayedExitProcess:
        def __init__(self, *, target, args, name) -> None:
            self._target = target
            self._args = args
            self.name = name
            self.pid = os.getpid() + 1
            self.exitcode: int | None = None
            self._thread: Thread | None = None
            self.terminated = False

        def start(self) -> None:
            def run() -> None:
                try:
                    self._target(*self._args)
                    self.exitcode = 0
                except BaseException:
                    self.exitcode = 1

            self._thread = Thread(target=run, name=self.name, daemon=True)
            self._thread.start()

        def is_alive(self) -> bool:
            return self._thread is not None and self._thread.is_alive()

        def join(self, timeout: float | None = None) -> None:
            if self._thread is not None:
                self._thread.join(timeout)

        def terminate(self) -> None:
            self.terminated = True
            release_worker.set()

        def kill(self) -> None:
            self.terminate()

        def close(self) -> None:
            assert not self.is_alive()

    class DelayedExitContext:
        def Process(self, *, target, args, name):
            process = DelayedExitProcess(target=target, args=args, name=name)
            created_processes.append(process)
            return process

    monkeypatch.setattr(
        page_process.multiprocessing,
        "get_context",
        lambda _method: DelayedExitContext(),
    )
    monkeypatch.setattr(page_process, "_capture_page_child", delayed_child)
    monkeypatch.setattr(page_process.os, "_exit", lambda _status: None)
    monkeypatch.setattr(
        page_process,
        "_memory_snapshot",
        lambda _parent, _worker_pid=None: (1, 0, 0),
    )

    result = capture_page_isolated(admitted.path, work_item, profile)

    assert result.outcome.status == "captured"
    assert result.mapper_page is not None
    assert len(created_processes) == 1
    assert created_processes[0].terminated
    assert not created_processes[0].is_alive()
    assert created_processes[0].exitcode is not None


def test_stop_process_terminates_and_reaps_worker() -> None:
    context = multiprocessing.get_context("spawn")
    process = context.Process(target=time.sleep, args=(60,), name="test-page-worker")
    process.start()
    try:
        _stop_process(process)
        assert not process.is_alive()
        assert process.exitcode is not None
    finally:
        if process.is_alive():
            _stop_process(process)
        if process.pid is not None and not process.is_alive():
            process.close()


def _ignore_terminate_and_wait(ready: Any) -> None:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    ready.set()
    time.sleep(60)


@pytest.mark.skipif(os.name == "nt", reason="SIGTERM ignore/kill escalation is POSIX-specific")
def test_stop_process_escalates_to_kill_and_reaps_worker() -> None:
    context = multiprocessing.get_context("spawn")
    ready = context.Event()
    process = context.Process(
        target=_ignore_terminate_and_wait,
        args=(ready,),
        name="test-page-worker-ignores-terminate",
    )
    process.start()
    try:
        assert ready.wait(timeout=5.0), "worker did not install its SIGTERM handler"
        _stop_process(process)
        assert not process.is_alive()
        assert process.exitcode is not None
    finally:
        if process.is_alive():
            process.kill()
            process.join(timeout=2.0)
        if process.pid is not None and not process.is_alive():
            process.close()


def test_real_aggregate_budget_failure_cleans_unpublished_archive(tmp_path, monkeypatch) -> None:
    admitted, profile, _ = _prepare_page(tmp_path)
    destination = tmp_path / "aggregate-budget-archive"
    force_over_budget = Event()
    real_memory_snapshot = page_process._memory_snapshot

    def controlled_memory_snapshot(parent, worker_pid=None):
        if force_over_budget.is_set() and current_thread() is main_thread():
            return profile.limits.max_total_rss_bytes + 1, 0, 0
        return real_memory_snapshot(parent, worker_pid)

    class ControlledRssMonitor(ProcessTreeRssMonitor):
        def __init__(self, max_total_rss_bytes: int) -> None:
            super().__init__(max_total_rss_bytes, interval_seconds=60.0)

        def seal(self) -> None:
            force_over_budget.set()
            super().seal()

    monkeypatch.setattr(page_process, "_memory_snapshot", controlled_memory_snapshot)
    monkeypatch.setattr(capture_coordinator, "ProcessTreeRssMonitor", ControlledRssMonitor)
    with pytest.raises(RuntimeError, match="total_rss_limit_exceeded during pre_publication"):
        capture_coordinator.capture_pdf_to_archive(
            admitted, profile=profile, archive_directory=destination
        )

    assert not destination.exists()
    assert not destination.with_name(f".{destination.name}.lock").exists()
    assert not list(tmp_path.glob(f".{destination.name}-*"))
    assert not [
        child for child in multiprocessing.active_children()
        if child.name.startswith("pymupdf-page-")
    ]


def test_one_page_failure_does_not_prevent_later_page_capture(tmp_path, monkeypatch) -> None:
    source = tmp_path / "page-failure-isolation.pdf"
    document = pymupdf.open()
    document.new_page(width=300, height=400).insert_text((30, 40), "first page")
    document.new_page(width=300, height=400).insert_text((30, 40), "second page succeeds")
    document.save(source)
    document.close()
    # Same process-tree budget rationale as _prepare_page: this is a test-runner
    # aggregate ceiling, not a worker-memory limit.
    limits = ProcessingLimits(
        max_source_bytes=5_000_000, max_pages=2, max_text_bytes=100_000,
        max_drawings_per_page=10_000, max_image_bytes=2_000_000,
        max_image_width=4000, max_image_height=4000, max_image_pixels=8_000_000,
        max_page_seconds=30.0, max_worker_rss_bytes=512_000_000,
        max_document_seconds=60.0, max_document_worker_rss_bytes=768_000_000,
        max_total_rss_bytes=4_000_000_000, max_workers=1, max_queue_depth=1,
        max_temp_storage_bytes=10_000_000, max_retries=0, page_chunk_size=1,
    )
    admitted = admit_source(source, staging_directory=tmp_path / "private-source", limits=limits)
    profile = create_pymupdf_capture_profile(limits)
    real_capture = capture_coordinator.capture_page_isolated

    def fail_first_page(source_path, work_item, capture_profile, **kwargs):
        if work_item.page_index == 0:
            return PageCaptureResult(
                work_item=work_item,
                outcome=CapturePageOutcome(
                    page_index=0, status="failed",
                    reason="injected page-local provider failure",
                ),
                failures=({"facet": "page", "error": "injected_failure"},),
            )
        return real_capture(source_path, work_item, capture_profile, **kwargs)

    monkeypatch.setattr(capture_coordinator, "capture_page_isolated", fail_first_page)
    result = capture_coordinator.capture_pdf_to_archive(
        admitted, profile=profile, archive_directory=tmp_path / "isolated-archive"
    )
    outcomes = result.archive.manifest.page_outcomes

    assert [(item.page_index, item.status) for item in outcomes] == [
        (0, "failed"), (1, "captured"),
    ]
    assert len({item.page_index for item in outcomes}) == 2
    assert result.archive.manifest.expected_page_count == 2
    assert [page["page_number"] for page in result.archive.evidence.mapper_input["pages"]] == [2]
    assert not [
        child for child in multiprocessing.active_children()
        if child.name.startswith("pymupdf-page-")
    ]


def test_capture_page_isolated_enforces_transfer_budget_and_reaps_worker(tmp_path) -> None:
    admitted, profile, work_item = _prepare_page(tmp_path)

    result = capture_page_isolated(
        admitted.path,
        work_item,
        profile,
        max_result_bytes=32,
    )

    assert result.outcome.status == "failed"
    assert "temp_storage_limit_exceeded" in (result.outcome.reason or "")
    assert not [
        child for child in multiprocessing.active_children()
        if child.name.startswith("pymupdf-page-")
    ]


def test_active_cancellation_terminates_and_reaps_page_worker(tmp_path) -> None:
    admitted, profile, work_item = _prepare_page(tmp_path)
    cancellation = Event()

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(
            capture_page_isolated,
            admitted.path,
            work_item,
            profile,
            cancellation=cancellation,
        )
        deadline = time.monotonic() + 15.0
        worker = None
        while time.monotonic() < deadline and not future.done():
            worker = next(
                (
                    child for child in multiprocessing.active_children()
                    if child.name.startswith("pymupdf-page-")
                ),
                None,
            )
            if worker is not None:
                break
            time.sleep(0.01)
        assert worker is not None, "isolated page worker did not start"
        cancellation.set()
        result = future.result(timeout=10.0)

    assert result.outcome.status == "unavailable"
    assert "page_capture_cancelled" in (result.outcome.reason or "")
    assert not [
        child for child in multiprocessing.active_children()
        if child.name.startswith("pymupdf-page-")
    ]


def test_page_worker_result_handoff_is_file_backed_and_bounded(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    admitted, profile, work_item = _prepare_page(tmp_path)
    result = capture_page_isolated(admitted.path, work_item, profile, max_result_bytes=32)
    assert result.outcome.status == "failed"
    assert "temp_storage_limit_exceeded" in (result.outcome.reason or "")
    assert not list(tmp_path.glob("pymupdf-page-result-*"))
    assert not [
        child for child in multiprocessing.active_children()
        if child.name.startswith("pymupdf-page-")
    ]
    assert not [
        child for child in multiprocessing.active_children()
        if child.name == "pymupdf-document-capture"
    ]


def test_document_open_and_facts_run_in_isolated_worker(tmp_path) -> None:
    admitted, profile, _ = _prepare_page(tmp_path)
    result = capture_document_isolated(admitted, profile)
    assert result.page_count == 1
    assert result.document_id == f"sha256:{admitted.identity.sha256}"
    assert result.observations["metadata"] is not None
    assert any(item.kind == "document_metadata" for item in result.native_objects)
    assert not [
        child for child in multiprocessing.active_children()
        if child.name == "pymupdf-document-capture"
    ]


def test_document_open_deadline_is_enforced_in_worker(tmp_path) -> None:
    admitted, profile, _ = _prepare_page(tmp_path)
    limits = profile.limits.model_copy(update={"max_document_seconds": 1e-9})
    constrained_profile = profile.model_copy(update={"limits": limits})
    with pytest.raises(TimeoutError, match="document capture exceeded max_document_seconds"):
        capture_document_isolated(admitted, constrained_profile)
    assert not [
        child for child in multiprocessing.active_children()
        if child.name == "pymupdf-document-capture"
    ]


def test_document_worker_uses_its_own_rss_budget(tmp_path) -> None:
    admitted, profile, _ = _prepare_page(tmp_path)
    limits = profile.limits.model_copy(update={"max_document_worker_rss_bytes": 1})
    constrained_profile = profile.model_copy(update={"limits": limits})
    with pytest.raises(RuntimeError, match="document_worker_rss_limit_exceeded"):
        capture_document_isolated(admitted, constrained_profile)
    assert not [
        child for child in multiprocessing.active_children()
        if child.name == "pymupdf-document-capture"
    ]


def test_streaming_page_serializer_matches_pydantic_json(tmp_path) -> None:
    _, profile, work_item = _prepare_page(tmp_path)
    result = _failure_result(
        work_item,
        profile,
        error_code="serialization_test",
        reason=("unicode payload: café / 東京\\n \"quoted\" " * 2000),
    )
    streamed = "".join(_iter_json_chunks(result))
    assert json.loads(streamed) == json.loads(result.model_dump_json())
