"""Diagnostic-only PoC for attributing document-worker RSS and thread growth.

The test compares three isolated worker configurations:
1. Standard profile with PyMuPDF Layout enabled (the current production profile).
2. Standard profile with PyMuPDF Layout disabled via the documented global switch.
3. Standard profile with layout_lists retained but explicitly reported as not_checked.

Each scenario gets a fresh spawned process so native allocations and module caches
cannot contaminate the next measurement. Production source is not changed and no
memory threshold is asserted.
"""

from __future__ import annotations

import json
import multiprocessing
import os
import platform
import sys
import tracemalloc
from pathlib import Path
from typing import Any

import psutil
import pymupdf


def _worker_snapshot(stage: str) -> dict[str, Any]:
    process = psutil.Process(os.getpid())
    memory = process.memory_info()
    try:
        unique_bytes = process.memory_full_info().uss
    except (AttributeError, psutil.Error):
        unique_bytes = None
    interesting_prefixes = (
        "onnxruntime", "torch", "transformers", "docling", "numpy",
        "scipy", "tokenizers", "sentencepiece", "pymupdf", "fitz",
    )
    loaded = sorted(
        name for name in sys.modules
        if name == "fitz" or name.startswith(interesting_prefixes)
    )
    thread_names: list[dict[str, Any]] = []
    task_root = Path(f"/proc/{os.getpid()}/task")
    if task_root.is_dir():
        for task in task_root.iterdir():
            try:
                thread_names.append({
                    "tid": int(task.name),
                    "name": (task / "comm").read_text(encoding="utf-8").strip(),
                })
            except (OSError, ValueError):
                continue
    traced_current, traced_peak = (
        tracemalloc.get_traced_memory() if tracemalloc.is_tracing() else (None, None)
    )
    return {
        "stage": stage,
        "tracemalloc_current_bytes": traced_current,
        "tracemalloc_peak_bytes": traced_peak,
        "rss_bytes": memory.rss,
        "uss_bytes": unique_bytes,
        "thread_count": process.num_threads(),
        "thread_names": thread_names,
        "loaded_modules": loaded,
    }


def _profile_document_worker(
    source_path: str,
    source_identity_json: str,
    profile_json: str,
    layout_enabled: bool | None,
    skip_layout_capture: bool,
    connection: Any,
) -> None:
    """Run the same document-session operations in an instrumented spawned worker."""
    try:
        tracemalloc.start(10)
        stages = [_worker_snapshot("F_worker_entry")]

        from learning_platform.pipeline.v1.admission.source_admission import (
            AdmittedSource,
        )
        from learning_platform.pipeline.v1.admission.source_identity import (
            SourceIdentity,
        )
        from learning_platform.pipeline.v1.capture.contracts import CaptureProfile
        from learning_platform.pipeline.v1.capture.pymupdf import document_session
        from learning_platform.pipeline.v1.capture.pymupdf.document_session import (
            PyMuPDFDocumentSession,
        )

        source = AdmittedSource(
            path=Path(source_path),
            identity=SourceIdentity.model_validate_json(source_identity_json),
        )
        profile = CaptureProfile.model_validate_json(profile_json)
        stages.append(_worker_snapshot("after_capture_stack_imports"))

        if layout_enabled is not None:
            pymupdf.use_layout(layout_enabled)
            stages.append(_worker_snapshot(
                "after_layout_enabled" if layout_enabled else "after_layout_disabled"
            ))

        layout_capture_invocations = 0
        layout_model_invocations = 0
        original_capture_layout_lists = document_session._capture_layout_lists

        def measured_layout_capture(document: Any) -> Any:
            nonlocal layout_capture_invocations, layout_model_invocations
            layout_capture_invocations += 1
            if skip_layout_capture:
                from learning_platform.pipeline.v1.capture.contracts import (
                    CapturedFacetOutcome,
                )
                return [], {"skipped": True}, CapturedFacetOutcome(
                    facet="layout_lists",
                    status="not_checked",
                    detail="skipped_by_memory_policy",
                )
            layout_model_invocations += 1
            stages.append(_worker_snapshot("before_layout_list_capture"))
            result = original_capture_layout_lists(document)
            stages.append(_worker_snapshot("after_layout_list_capture"))
            return result

        document_session._capture_layout_lists = measured_layout_capture

        with PyMuPDFDocumentSession(source, profile) as session:
            page_count = session.page_count
            stages.append(_worker_snapshot("after_pymupdf_open"))
            observations, native_objects, facets = session.capture_document_facts()
            stages.append(_worker_snapshot("G_after_document_facts"))

        connection.send({
            "status": "ok",
            "stages": stages,
            "layout_capture_invocations": layout_capture_invocations,
            "layout_model_invocations": layout_model_invocations,
            "document_page_count": page_count,
            "native_object_count": len(native_objects),
            "facet_statuses": [
                {"facet": item.facet, "status": item.status} for item in facets
            ],
            "layout_list_count": len(observations.get("layout_lists", [])),
            "runtime": {
                "python": sys.version,
                "platform": platform.platform(),
                "pymupdf": getattr(pymupdf, "VersionBind", "unknown"),
                "cpu_count": os.cpu_count(),
                "thread_environment": {
                    key: os.environ.get(key)
                    for key in (
                        "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                        "MKL_NUM_THREADS", "ORT_NUM_THREADS",
                    )
                },
            },
        })
        connection.close()
        os._exit(0)
    except BaseException as exc:
        try:
            connection.send({
                "status": "error",
                "error_type": type(exc).__name__,
                "error": str(exc),
            })
            connection.close()
        finally:
            os._exit(1)


def _run_worker(
    *,
    source_path: Path,
    source_identity_json: str,
    profile_json: str,
    layout_enabled: bool | None,
    skip_layout_capture: bool,
) -> dict[str, Any]:
    receive_connection, send_connection = multiprocessing.get_context("spawn").Pipe(
        duplex=False
    )
    worker = multiprocessing.get_context("spawn").Process(
        target=_profile_document_worker,
        args=(
            str(source_path),
            source_identity_json,
            profile_json,
            layout_enabled,
            skip_layout_capture,
            send_connection,
        ),
        name="pymupdf-document-memory-poc",
    )
    worker.start()
    send_connection.close()
    try:
        assert receive_connection.poll(120.0), "memory PoC worker did not report within 120s"
        report = receive_connection.recv()
    finally:
        receive_connection.close()
        worker.join(timeout=5.0)
        if worker.is_alive():
            worker.terminate()
            worker.join(timeout=5.0)

    assert report["status"] == "ok", report
    assert worker.exitcode == 0
    stages = report["stages"]
    by_name = {item["stage"]: item for item in stages}
    start = by_name["F_worker_entry"]
    end = by_name["G_after_document_facts"]
    report["deltas"] = {
        "F_to_G_rss_bytes": end["rss_bytes"] - start["rss_bytes"],
        "F_to_G_uss_bytes": (
            None
            if end["uss_bytes"] is None or start["uss_bytes"] is None
            else end["uss_bytes"] - start["uss_bytes"]
        ),
        "F_to_G_thread_count": end["thread_count"] - start["thread_count"],
        "F_to_G_tracemalloc_bytes": (
            end["tracemalloc_current_bytes"] - start["tracemalloc_current_bytes"]
        ),
    }
    if "before_layout_list_capture" in by_name:
        before = by_name["before_layout_list_capture"]
        after = by_name["after_layout_list_capture"]
        report["deltas"]["layout_capture_rss_bytes"] = (
            after["rss_bytes"] - before["rss_bytes"]
        )
        report["deltas"]["layout_capture_uss_bytes"] = (
            None if after["uss_bytes"] is None or before["uss_bytes"] is None
            else after["uss_bytes"] - before["uss_bytes"]
        )
        report["deltas"]["layout_capture_thread_count"] = (
            after["thread_count"] - before["thread_count"]
        )
        report["deltas"]["layout_capture_tracemalloc_bytes"] = (
            after["tracemalloc_current_bytes"] - before["tracemalloc_current_bytes"]
        )
    report["parent_after_worker"] = {
        "rss_bytes": psutil.Process(os.getpid()).memory_info().rss,
        "thread_count": psutil.Process(os.getpid()).num_threads(),
    }
    return report


def test_document_worker_memory_and_thread_profile(tmp_path: Path) -> None:
    """Compare layout-enabled, layout-disabled, and facet-skipped worker memory."""
    from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
    from learning_platform.pipeline.v1.capture.pymupdf.profile import (
        create_pymupdf_capture_profile,
    )

    source_path = tmp_path / "document-worker-memory-poc.pdf"
    document = pymupdf.open()
    first_page = document.new_page(width=300, height=400)
    first_page.insert_text((30, 40), "Physics review topics", fontsize=12)
    first_page.insert_text((40, 70), "1. First principle", fontsize=11)
    first_page.insert_text((40, 90), "2. Second principle", fontsize=11)
    first_page.insert_text((40, 110), "3. Third principle", fontsize=11)
    first_page.insert_text((40, 140), "• A bullet item", fontsize=11)
    first_page.insert_text((40, 160), "• Another bullet item", fontsize=11)
    document.new_page(width=300, height=400).insert_text((30, 40), "second page")
    document.save(source_path)
    document.close()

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
        max_document_worker_rss_bytes=2_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "private-source",
        limits=limits,
    )
    profile = create_pymupdf_capture_profile(limits)

    scenarios = (
        ("layout_enabled", None, False),
        ("layout_disabled", False, False),
        ("layout_facet_skipped", None, True),
    )
    reports: dict[str, Any] = {}
    for name, layout_enabled, skip_layout_capture in scenarios:
        reports[name] = _run_worker(
            source_path=admitted.path,
            source_identity_json=admitted.identity.model_dump_json(),
            profile_json=profile.model_dump_json(),
            layout_enabled=layout_enabled,
            skip_layout_capture=skip_layout_capture,
        )

    report = {
        "status": "ok",
        "scenarios": reports,
        "runtime": reports["layout_enabled"]["runtime"],
    }
    output = os.environ.get("LP_DOCUMENT_WORKER_MEMORY_REPORT")
    if output:
        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(report, indent=2))
    assert reports["layout_enabled"]["layout_model_invocations"] == 1
    assert reports["layout_disabled"]["layout_model_invocations"] == 1
    assert reports["layout_facet_skipped"]["layout_model_invocations"] == 0
    skipped_facets = {
        item["facet"]: item["status"]
        for item in reports["layout_facet_skipped"]["facet_statuses"]
    }
    assert skipped_facets["layout_lists"] == "not_checked"
