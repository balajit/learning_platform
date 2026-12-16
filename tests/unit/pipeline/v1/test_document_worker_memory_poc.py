"""Diagnostic-only PoC for attributing document-worker RSS and thread growth.

F is sampled at child target entry (after Python/spawn and test-module imports).
G is sampled after PyMuPDFDocumentSession.capture_document_facts(), including
layout-list extraction when enabled by the active capture profile.
No production module is patched and no memory threshold is asserted.
"""

from __future__ import annotations

import json
import multiprocessing
import os
import platform
import sys
from pathlib import Path
from typing import Any

import psutil
import pymupdf
import pytest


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
    return {
        "stage": stage,
        "rss_bytes": memory.rss,
        "uss_bytes": unique_bytes,
        "thread_count": process.num_threads(),
        "loaded_modules": loaded,
    }


def _profile_document_worker(
    source_path: str,
    source_identity_json: str,
    profile_json: str,
    connection: Any,
) -> None:
    """Run the same document-session operations in an instrumented spawned worker."""
    try:
        # F: interpreter + spawned test-module baseline, before importing the
        # document-session stack or opening the PDF.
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

        layout_stages: list[dict[str, Any]] = []
        original_capture_layout_lists = document_session._capture_layout_lists

        def measured_layout_capture(document: Any) -> Any:
            layout_stages.append(_worker_snapshot("before_layout_list_capture"))
            result = original_capture_layout_lists(document)
            layout_stages.append(_worker_snapshot("after_layout_list_capture"))
            return result

        document_session._capture_layout_lists = measured_layout_capture

        with PyMuPDFDocumentSession(source, profile) as session:
            page_count = session.page_count
            stages.append(_worker_snapshot("after_pymupdf_open"))
            observations, native_objects, facets = session.capture_document_facts()
            # G: after document facts, including Document.to_chunks(use_ocr=False)
            # if layout_lists is enabled in the profile.
            stages.append(_worker_snapshot("G_after_document_facts"))

        connection.send({
            "status": "ok",
            "stages": stages + layout_stages,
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
        # Match the production worker's disposable-process lifecycle: avoid
        # interpreter teardown waiting on native background threads.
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


def test_document_worker_memory_and_thread_profile(tmp_path: Path) -> None:
    """Measure F-to-G RSS/USS and thread deltas without changing production code."""
    from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
    from learning_platform.pipeline.v1.capture.pymupdf.profile import (
        create_pymupdf_capture_profile,
    )

    source_path = tmp_path / "document-worker-memory-poc.pdf"
    document = pymupdf.open()
    document.new_page(width=300, height=400).insert_text((30, 40), "first page")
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

    receive_connection, send_connection = multiprocessing.get_context("spawn").Pipe(
        duplex=False
    )
    worker = multiprocessing.get_context("spawn").Process(
        target=_profile_document_worker,
        args=(
            str(admitted.path),
            admitted.identity.model_dump_json(),
            profile.model_dump_json(),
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
    }
    report["parent_after_worker"] = {
        "rss_bytes": psutil.Process(os.getpid()).memory_info().rss,
        "thread_count": psutil.Process(os.getpid()).num_threads(),
    }

    output = os.environ.get("LP_DOCUMENT_WORKER_MEMORY_REPORT")
    if output:
        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(report, indent=2))
    assert len(stages) >= 4
