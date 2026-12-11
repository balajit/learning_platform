"""Document-scoped PyMuPDF ownership for V1 capture."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf

from learning_platform.models.v1.document import NativeObjectRecord, SourceAddress
from learning_platform.pipeline.v1.admission.source_admission import AdmittedSource
from learning_platform.pipeline.v1.admission.source_identity import SourceIdentity
from learning_platform.pipeline.v1.capture.contracts import (
    CapturedFacetOutcome,
    CaptureProfile,
)


class PyMuPDFDocumentSession:
    """Own one live PyMuPDF document handle; never return it in capture results."""

    def __init__(self, source: AdmittedSource, profile: CaptureProfile) -> None:
        self._source = source
        self._profile = profile
        self._document: Any | None = None

    def __enter__(self) -> PyMuPDFDocumentSession:
        self._document = pymupdf.open(str(self._source.path))  # type: ignore[no-untyped-call]
        if bool(getattr(self._document, "needs_pass", False)):
            self._document.close()  # type: ignore[no-untyped-call]
            self._document = None
            raise ValueError("encrypted PDF requires a password; password capture is unsupported")
        page_count = len(self._document)
        if page_count > self._profile.limits.max_pages:
            self.close()
            raise ValueError(
                f"PDF page count exceeds max_pages ({self._profile.limits.max_pages})"
            )
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    @property
    def document(self) -> Any:
        if self._document is None:
            raise RuntimeError("PyMuPDF document session is not open")
        return self._document

    @property
    def page_count(self) -> int:
        return len(self.document)

    @property
    def document_id(self) -> str:
        return f"sha256:{self._source.identity.sha256}"

    @property
    def source_name(self) -> str:
        return self._source.identity.original_filename or self._source.path.name

    def capture_document_facts(
        self,
    ) -> tuple[dict[str, Any], tuple[NativeObjectRecord, ...], tuple[CapturedFacetOutcome, ...]]:
        """Capture metadata and navigation as serializable document-level facts."""
        facets: list[CapturedFacetOutcome] = []
        try:
            metadata = dict(self.document.metadata or {})
            facets.append(CapturedFacetOutcome(
                facet="metadata",
                status="observed" if metadata else "checked_absent",
            ))
        except Exception as exc:
            metadata = {}
            facets.append(CapturedFacetOutcome(
                facet="metadata", status="capture_failed", detail=type(exc).__name__
            ))
        source = SourceAddress(
            provider="pymupdf",
            document_id=self.document_id,
            page_number=None,
            element_type="document_metadata",
            native_position=(),
            stable_id=f"pymupdf:{self.document_id}:document:metadata",
        )
        native_objects: list[NativeObjectRecord] = [
            NativeObjectRecord(
                kind="document_metadata",
                source_address=source,
                payload=metadata,
            )
        ]
        observations: dict[str, Any] = {"metadata": metadata, "navigation": {}}

        try:
            toc = self.document.get_toc(simple=True)
            observations["navigation"]["outline"] = toc
            facets.append(CapturedFacetOutcome(
                facet="navigation",
                status="observed" if toc else "checked_absent",
            ))
            native_objects.append(
                NativeObjectRecord(
                    kind="document_outline",
                    source_address=SourceAddress(
                        provider="pymupdf",
                        document_id=self.document_id,
                        page_number=None,
                        element_type="document_outline",
                        native_position=(),
                        stable_id=f"pymupdf:{self.document_id}:document:outline",
                    ),
                    payload={"entries": toc},
                )
            )
        except Exception as exc:  # provider facet failure remains explicit
            observations["navigation"]["outline_error"] = type(exc).__name__
            facets.append(CapturedFacetOutcome(
                facet="navigation", status="capture_failed", detail=type(exc).__name__
            ))

        get_page_labels = getattr(self.document, "get_page_labels", None)
        if callable(get_page_labels):
            try:
                labels = get_page_labels()
                observations["navigation"]["page_labels"] = labels
                facets.append(CapturedFacetOutcome(
                    facet="page_labels",
                    status="observed" if labels else "checked_absent",
                ))
            except Exception as exc:
                observations["navigation"]["page_labels_error"] = type(exc).__name__
                facets.append(CapturedFacetOutcome(
                    facet="page_labels", status="capture_failed", detail=type(exc).__name__
                ))
        else:
            observations["navigation"]["page_labels_status"] = "unsupported"
            facets.append(CapturedFacetOutcome(facet="page_labels", status="unsupported"))

        return observations, tuple(native_objects), tuple(facets)

    def close(self) -> None:
        if self._document is not None:
            self._document.close()
            self._document = None


@dataclass(frozen=True, slots=True)
class IsolatedDocumentCapture:
    """Serializable document facts captured by a disposable native-provider worker."""

    page_count: int
    document_id: str
    source_name: str
    observations: dict[str, Any]
    native_objects: tuple[NativeObjectRecord, ...]
    facets: tuple[CapturedFacetOutcome, ...]


def _capture_document_child(
    source_path: str,
    source_identity_json: str,
    profile_json: str,
    result_path: str,
    max_result_bytes: int,
) -> None:
    import json
    import os
    import time

    from learning_platform.pipeline.v1.capture.pymupdf.page_process import (
        _iter_json_chunks,
    )

    try:
        profile = CaptureProfile.model_validate_json(profile_json)
        source = AdmittedSource(
            path=Path(source_path),
            identity=SourceIdentity.model_validate_json(source_identity_json),
        )
        with PyMuPDFDocumentSession(source, profile) as session:
            payload = {
                "page_count": session.page_count,
                "document_id": session.document_id,
                "source_name": session.source_name,
                "observations": None,
                "native_objects": None,
                "facets": None,
            }
            observations, native_objects, facets = session.capture_document_facts()
            payload["observations"] = observations
            payload["native_objects"] = native_objects
            payload["facets"] = facets
    except Exception as exc:
        # Preserve caller-visible domain failures without transferring a traceback.
        failure = {
            "error_type": type(exc).__name__,
            "error_message": str(exc)[:1024] if isinstance(exc, ValueError) else "",
        }
        failure_path = Path(result_path).with_suffix(".error")
        failure_partial = failure_path.with_suffix(".error.partial")
        encoded = json.dumps(failure, separators=(",", ":")).encode("utf-8")
        with failure_partial.open("xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(failure_partial, failure_path)
        return

    destination = Path(result_path)
    partial = destination.with_suffix(".partial")
    complete = destination.with_suffix(".complete")
    oversized = destination.with_suffix(".oversized")
    written = 0
    with partial.open("xb") as stream:
        for chunk in _iter_json_chunks(payload):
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


def capture_document_isolated(
    source: AdmittedSource,
    profile: CaptureProfile,
    *,
    max_result_bytes: int | None = None,
) -> IsolatedDocumentCapture:
    """Open PDF and capture document-level facts in a killable worker process."""
    import json
    import multiprocessing
    import tempfile
    import time

    import psutil

    from learning_platform.pipeline.v1.capture.pymupdf.page_process import (
        _memory_snapshot,
        _stop_process,
    )

    limit = (
        profile.limits.max_temp_storage_bytes
        if max_result_bytes is None else max_result_bytes
    )
    if limit <= 0:
        raise ValueError("no temporary-storage budget remains for document observations")
    directory = tempfile.TemporaryDirectory(prefix="pymupdf-document-result-")
    result_path = Path(directory.name) / "document.json"
    complete_path = result_path.with_suffix(".complete")
    oversized_path = result_path.with_suffix(".oversized")
    failure_path = result_path.with_suffix(".error")
    process = multiprocessing.get_context("spawn").Process(
        target=_capture_document_child,
        args=(
            str(source.path),
            source.identity.model_dump_json(),
            profile.model_dump_json(),
            str(result_path),
            limit,
        ),
        name="pymupdf-document-capture",
    )
    deadline_ns = time.monotonic_ns() + int(
        profile.limits.max_document_seconds * 1_000_000_000
    )
    try:
        process.start()
    except Exception:
        directory.cleanup()
        raise

    parent = psutil.Process(os.getpid())
    try:
        while True:
            if process.is_alive():
                try:
                    _, _, worker_rss = _memory_snapshot(parent, process.pid)
                except psutil.Error as exc:
                    _stop_process(process)
                    raise RuntimeError(
                        f"document_resource_monitor_failed: {type(exc).__name__}"
                    ) from exc
                if worker_rss > profile.limits.max_document_worker_rss_bytes:
                    _stop_process(process)
                    raise RuntimeError("document_worker_rss_limit_exceeded")
            if failure_path.is_file():
                process.join(timeout=0.5)
                if process.is_alive():
                    _stop_process(process)
                    raise RuntimeError("document worker published failure but did not exit")
                if process.exitcode != 0:
                    raise RuntimeError(
                        "document worker published failure but exited abnormally "
                        f"(exit={process.exitcode})"
                    )
                try:
                    failure = json.loads(failure_path.read_text(encoding="utf-8"))
                    error_type = failure["error_type"]
                    error_message = failure.get("error_message", "")
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    raise RuntimeError(
                        "document worker published an invalid failure envelope"
                    ) from exc
                if error_type == "ValueError":
                    raise ValueError(error_message or "document capture rejected the source")
                raise RuntimeError(f"document worker failed ({error_type})")
            if oversized_path.exists():
                _stop_process(process)
                raise ValueError("document observations exceed max_temp_storage_bytes")
            if complete_path.exists() and result_path.is_file():
                process.join(timeout=0.5)
                if process.is_alive():
                    _stop_process(process)
                    raise RuntimeError("document worker published result but did not exit")
                if process.exitcode != 0:
                    raise RuntimeError(
                        f"document worker exited abnormally (exit={process.exitcode})"
                    )
                if int(complete_path.read_text(encoding="ascii")) > deadline_ns:
                    raise TimeoutError("document capture exceeded max_document_seconds")
                if result_path.stat().st_size > limit:
                    raise ValueError("document observations exceed max_temp_storage_bytes")
                payload = json.loads(result_path.read_text(encoding="utf-8"))
                return IsolatedDocumentCapture(
                    page_count=payload["page_count"],
                    document_id=payload["document_id"],
                    source_name=payload["source_name"],
                    observations=payload["observations"],
                    native_objects=tuple(
                        NativeObjectRecord.model_validate(item)
                        for item in payload["native_objects"]
                    ),
                    facets=tuple(
                        CapturedFacetOutcome.model_validate(item)
                        for item in payload["facets"]
                    ),
                )
            if not process.is_alive():
                raise RuntimeError(
                    f"document worker exited without result (exit={process.exitcode})"
                )
            if time.monotonic_ns() >= deadline_ns:
                _stop_process(process)
                raise TimeoutError("document capture exceeded max_document_seconds")
            time.sleep(0.02)
    finally:
        if process.is_alive():
            _stop_process(process)
        if process.pid is not None and not process.is_alive():
            process.close()
        directory.cleanup()
