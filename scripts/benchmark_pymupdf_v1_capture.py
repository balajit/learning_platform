"""Benchmark PyMuPDF V1 page capture modes on representative PDFs.

Run this against the same fixture set for sequential, thread and process modes.
The script records measurements; it does not select or change production policy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import platform
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from threading import Event, Thread
from typing import Any

import psutil
import pymupdf


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if value == value and abs(value) != float("inf") else None
    if isinstance(value, bytes):
        return {"sha256": hashlib.sha256(value).hexdigest(), "byte_size": len(value)}
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_json_safe(item) for item in value]
    if all(hasattr(value, name) for name in ("x0", "y0", "x1", "y1")):
        return [float(value.x0), float(value.y0), float(value.x1), float(value.y1)]
    if hasattr(value, "__iter__"):
        try:
            return [_json_safe(item) for item in value]
        except TypeError:
            pass
    return {"unavailable_type": type(value).__name__}


class _ProcessTreeSampler:
    """Sample simultaneous RSS for the benchmark parent and all child workers."""

    def __init__(self, interval_seconds: float = 0.01) -> None:
        self.interval_seconds = interval_seconds
        self.peak_parent_rss_bytes = 0
        self.peak_process_tree_rss_bytes = 0
        self.max_sampled_child_rss_bytes = 0
        self.max_concurrent_child_processes = 0
        self._stop = Event()
        self._thread = Thread(target=self._sample, name="benchmark-rss-sampler", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join()

    def _sample(self) -> None:
        parent = psutil.Process(os.getpid())
        while not self._stop.is_set():
            try:
                parent_rss = parent.memory_info().rss
                children = parent.children(recursive=True)
                child_rss_values = []
                for child in children:
                    try:
                        child_rss_values.append(child.memory_info().rss)
                    except psutil.Error:
                        continue
                child_rss = sum(child_rss_values)
                self.peak_parent_rss_bytes = max(self.peak_parent_rss_bytes, parent_rss)
                self.peak_process_tree_rss_bytes = max(
                    self.peak_process_tree_rss_bytes,
                    parent_rss + child_rss,
                )
                self.max_sampled_child_rss_bytes = max(
                    self.max_sampled_child_rss_bytes,
                    max(child_rss_values, default=0),
                )
                self.max_concurrent_child_processes = max(
                    self.max_concurrent_child_processes,
                    len(child_rss_values),
                )
            except psutil.Error:
                pass
            self._stop.wait(self.interval_seconds)


def _capture_chunk(args: tuple[str, tuple[int, ...], int]) -> dict[str, Any]:
    source_path, page_indexes, flags = args
    started = time.perf_counter()
    cpu_started = time.process_time()
    page_summaries: list[dict[str, Any]] = []
    text_bytes = 0
    drawing_count = 0
    image_resource_count = 0
    image_occurrence_count = 0
    image_bytes = 0
    failed_pages = 0
    serialization_seconds = 0.0
    serialization_bytes = 0

    with pymupdf.open(source_path) as document:
        for page_index in page_indexes:
            page_started = time.perf_counter()
            try:
                page = document.load_page(page_index)
                raw_text = page.get_text("rawdict", flags=flags, sort=False)
                drawings = page.get_drawings()
                images = page.get_images(full=True)
                links = page.get_links()
                annotations = list(page.annots() or [])
                widgets = list(page.widgets() or [])
                texttrace_method = getattr(page, "get_texttrace", None)
                bboxlog_method = getattr(page, "get_bboxlog", None)
                texttrace = list(texttrace_method() or []) if callable(texttrace_method) else []
                bboxlog = list(bboxlog_method() or []) if callable(bboxlog_method) else []

                blocks = raw_text.get("blocks", []) if isinstance(raw_text, Mapping) else []
                image_occurrences = [item for item in blocks if isinstance(item, Mapping) and item.get("type") == 1]
                page_text_bytes = 0
                for block in blocks:
                    if not isinstance(block, Mapping) or block.get("type", 0) != 0:
                        continue
                    for line in block.get("lines", []) or []:
                        for span in line.get("spans", []) or []:
                            text = str(span.get("text") or "".join(
                                str(character.get("c") or "")
                                for character in span.get("chars", []) or []
                                if isinstance(character, Mapping)
                            ))
                            page_text_bytes += len(text.encode("utf-8"))

                page_image_bytes = 0
                for image in images:
                    try:
                        extracted = document.extract_image(int(image[0]))
                        payload = extracted.get("image")
                        if isinstance(payload, bytes):
                            page_image_bytes += len(payload)
                    except Exception:
                        pass

                payload = _json_safe({
                    "text": raw_text,
                    "drawings": drawings,
                    "images": images,
                    "links": links,
                    "annotations": [
                        {
                            "xref": getattr(item, "xref", None),
                            "rect": getattr(item, "rect", None),
                            "info": getattr(item, "info", None),
                        }
                        for item in annotations
                    ],
                    "widgets": [
                        {
                            "xref": getattr(item, "xref", None),
                            "rect": getattr(item, "rect", None),
                            "field_name": getattr(item, "field_name", None),
                            "field_value": getattr(item, "field_value", None),
                        }
                        for item in widgets
                    ],
                    "texttrace": texttrace,
                    "bboxlog": bboxlog,
                })
                serialize_started = time.perf_counter()
                serialized = json.dumps(
                    payload,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                    allow_nan=False,
                ).encode("utf-8")
                serialization_seconds += time.perf_counter() - serialize_started
                serialization_bytes += len(serialized)

                text_bytes += page_text_bytes
                drawing_count += len(drawings)
                image_resource_count += len(images)
                image_occurrence_count += len(image_occurrences)
                image_bytes += page_image_bytes
                page_summaries.append({
                    "page_index": page_index,
                    "status": "captured",
                    "wall_seconds": time.perf_counter() - page_started,
                    "text_bytes": page_text_bytes,
                    "drawings": len(drawings),
                    "image_resources": len(images),
                    "image_occurrences": len(image_occurrences),
                    "image_bytes": page_image_bytes,
                    "links": len(links),
                    "annotations": len(annotations),
                    "widgets": len(widgets),
                    "texttrace_records": len(texttrace),
                    "bboxlog_records": len(bboxlog),
                })
            except Exception as exc:
                failed_pages += 1
                page_summaries.append({
                    "page_index": page_index,
                    "status": "failed",
                    "error": type(exc).__name__,
                })

    return {
        "pages": page_summaries,
        "failed_pages": failed_pages,
        "text_bytes": text_bytes,
        "drawings": drawing_count,
        "image_resources": image_resource_count,
        "image_occurrences": image_occurrence_count,
        "image_bytes": image_bytes,
        "serialization_seconds": serialization_seconds,
        "serialization_bytes": serialization_bytes,
        "worker_wall_seconds": time.perf_counter() - started,
        "worker_cpu_seconds": time.process_time() - cpu_started,
    }


def _capture_page_child(
    source_path: str,
    page_index: int,
    flags: int,
    connection: Any,
) -> None:
    """Run one benchmark page in a disposable process, matching production isolation."""
    try:
        connection.send(_capture_chunk((source_path, (page_index,), flags)))
    except Exception as exc:
        connection.send({"worker_error": f"{type(exc).__name__}: {exc}"})
    finally:
        connection.close()


def _capture_isolated_page(
    source_path: str,
    page_index: int,
    flags: int,
    *,
    timeout_seconds: float = 300.0,
) -> dict[str, Any]:
    context = multiprocessing.get_context("spawn")
    receive_connection, send_connection = context.Pipe(duplex=False)
    process = context.Process(
        target=_capture_page_child,
        args=(source_path, page_index, flags, send_connection),
        name=f"benchmark-page-{page_index}",
    )
    process.start()
    send_connection.close()
    try:
        if not receive_connection.poll(timeout_seconds):
            process.terminate()
            process.join(timeout=0.5)
            if process.is_alive():
                process.kill()
                process.join(timeout=0.5)
            raise TimeoutError(
                f"isolated benchmark page {page_index} exceeded {timeout_seconds}s"
            )
        result = receive_connection.recv()
        process.join(timeout=1.0)
        if process.is_alive():
            process.terminate()
            process.join(timeout=0.5)
        if process.exitcode != 0:
            raise RuntimeError(
                f"isolated benchmark page {page_index} exited with {process.exitcode}"
            )
        if "worker_error" in result:
            raise RuntimeError(result["worker_error"])
        return result
    finally:
        receive_connection.close()
        if process.is_alive():
            process.terminate()
            process.join(timeout=0.5)
        if process.pid is not None and not process.is_alive():
            process.close()


def _chunks(page_count: int, size: int) -> list[tuple[int, ...]]:
    return [
        tuple(range(start, min(start + size, page_count)))
        for start in range(0, page_count, size)
    ]


def _run_mode(
    source_path: Path,
    *,
    mode: str,
    workers: int,
    chunk_size: int,
    flags: int,
) -> dict[str, Any]:
    if mode == "thread":
        raise ValueError(
            "PyMuPDF does not support multithreaded use; record this mode as skipped"
        )
    with pymupdf.open(str(source_path)) as document:
        page_count = len(document)
    if mode == "sequential":
        page_chunks = [(page_index,) for page_index in range(page_count)]
        workers = 1
    elif mode == "in-process":
        page_chunks = [tuple(range(page_count))]
        workers = 1
    else:
        page_chunks = _chunks(page_count, chunk_size)

    arguments = [(str(source_path), chunk, flags) for chunk in page_chunks]
    started = time.perf_counter()
    parent_cpu_started = time.process_time()
    results: list[dict[str, Any]] = []
    max_in_flight_tasks = 0
    sampler = _ProcessTreeSampler()
    sampler.start()
    try:
        if mode == "sequential":
            results = [
                _capture_isolated_page(str(source_path), page_index, flags)
                for page_index in range(page_count)
            ]
        elif mode == "in-process":
            results = [_capture_chunk(arguments[0])] if arguments else []
        else:
            with ProcessPoolExecutor(max_workers=workers) as executor:
                pending = set()
                iterator = iter(arguments)
                queue_limit = max(workers, workers * 2)
                for _ in range(min(queue_limit, len(arguments))):
                    pending.add(executor.submit(_capture_chunk, next(iterator)))
                max_in_flight_tasks = max(max_in_flight_tasks, len(pending))
                while pending:
                    completed = next(as_completed(pending))
                    pending.remove(completed)
                    results.append(completed.result())
                    try:
                        pending.add(executor.submit(_capture_chunk, next(iterator)))
                        max_in_flight_tasks = max(max_in_flight_tasks, len(pending))
                    except StopIteration:
                        pass
    finally:
        sampler.stop()

    wall_seconds = time.perf_counter() - started
    parent_cpu_seconds = time.process_time() - parent_cpu_started
    page_results = sorted(
        (page for result in results for page in result["pages"]),
        key=lambda item: item["page_index"],
    )
    total_pages = len(page_results)
    total_cpu = (
        parent_cpu_seconds
        if mode in {"in-process", "thread"}
        else sum(item["worker_cpu_seconds"] for item in results)
    )
    return {
        "mode": mode,
        "workers": workers,
        "page_chunk_size": (
            1 if mode == "sequential"
            else page_count if mode == "in-process"
            else chunk_size
        ),
        "queue_limit": max(workers, workers * 2) if mode not in {"sequential", "in-process"} else 1,
        "max_in_flight_tasks": (
            max_in_flight_tasks
            if mode not in {"sequential", "in-process"}
            else (1 if arguments else 0)
        ),
        "retry_count": 0,
        "wall_seconds": wall_seconds,
        "parent_cpu_seconds": parent_cpu_seconds,
        "worker_cpu_seconds_sum": total_cpu,
        "pages": total_pages,
        "pages_per_second": total_pages / wall_seconds if wall_seconds else None,
        "failed_pages": sum(item["failed_pages"] for item in results),
        "text_bytes": sum(item["text_bytes"] for item in results),
        "drawings": sum(item["drawings"] for item in results),
        "image_resources": sum(item["image_resources"] for item in results),
        "image_occurrences": sum(item["image_occurrences"] for item in results),
        "image_bytes": sum(item["image_bytes"] for item in results),
        "serialization_seconds": sum(item["serialization_seconds"] for item in results),
        "serialization_bytes": sum(item["serialization_bytes"] for item in results),
        "parent_peak_rss_bytes": sampler.peak_parent_rss_bytes,
        "peak_process_tree_rss_bytes": sampler.peak_process_tree_rss_bytes,
        "max_sampled_child_rss_bytes": (
            sampler.max_sampled_child_rss_bytes if mode in {"sequential", "process"} else None
        ),
        "max_concurrent_child_processes": sampler.max_concurrent_child_processes,
        "temporary_storage_bytes_estimate": sum(
            item["serialization_bytes"] for item in results
        ),
        "rss_sample_interval_seconds": sampler.interval_seconds,
        "page_results": page_results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", action="append", required=True, help="PDF path; repeat for corpus")
    parser.add_argument("--modes", default="sequential,thread,process")
    parser.add_argument("--worker-counts", default="1,2,4")
    parser.add_argument("--chunk-sizes", default="1,4,8")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    flags = (
        int(pymupdf.TEXT_PRESERVE_WHITESPACE)
        | int(pymupdf.TEXT_PRESERVE_LIGATURES)
        | int(pymupdf.TEXT_PRESERVE_IMAGES)
    )
    worker_counts = [int(value) for value in args.worker_counts.split(",")]
    chunk_sizes = [int(value) for value in args.chunk_sizes.split(",")]
    modes = [value.strip() for value in args.modes.split(",") if value.strip()]
    invalid_modes = set(modes) - {"sequential", "in-process", "thread", "process"}
    if invalid_modes:
        parser.error(f"unsupported modes: {', '.join(sorted(invalid_modes))}")
    if any(value < 1 for value in worker_counts + chunk_sizes):
        parser.error("worker counts and chunk sizes must be positive")

    report: dict[str, Any] = {
        "runtime": {
            "python": platform.python_version(),
            "pymupdf": str(getattr(pymupdf, "VersionBind", pymupdf.__version__)),
            "mupdf": str(pymupdf.VersionFitz),
        },
        "runs": [],
    }
    for value in args.pdf:
        path = Path(value).resolve()
        if not path.is_file():
            parser.error(f"PDF does not exist: {path}")
        hasher = hashlib.sha256()
        with path.open("rb") as source_stream:
            while chunk := source_stream.read(1024 * 1024):
                hasher.update(chunk)
        digest = hasher.hexdigest()
        with pymupdf.open(str(path)) as document:
            page_count = len(document)
        report["runs"].append({
            "source": str(path),
            "source_sha256": digest,
            "source_bytes": path.stat().st_size,
            "page_count": page_count,
            "measurements": [],
        })
        measurements = report["runs"][-1]["measurements"]
        for mode in modes:
            if mode == "sequential":
                measurements.append(_run_mode(
                    path, mode=mode, workers=1, chunk_size=page_count or 1, flags=flags
                ))
                continue
            for workers in worker_counts:
                for chunk_size in chunk_sizes:
                    if mode == "thread":
                        measurements.append({
                            "mode": "thread",
                            "workers": workers,
                            "page_chunk_size": chunk_size,
                            "status": "skipped_unsupported_by_pymupdf",
                            "reason": (
                                "PyMuPDF does not support multithreaded use; "
                                "no concurrent PyMuPDF calls were executed."
                            ),
                        })
                        continue
                    measurements.append(_run_mode(
                        path,
                        mode=mode,
                        workers=workers,
                        chunk_size=chunk_size,
                        flags=flags,
                    ))

    output = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
