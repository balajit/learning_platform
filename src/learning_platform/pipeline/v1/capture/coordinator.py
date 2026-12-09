"""Sequential V1 capture orchestration and deterministic archive sealing."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import Any

from learning_platform.pipeline.v1.admission.source_admission import AdmittedSource
from learning_platform.pipeline.v1.capture.archive import (
    CaptureArchive,
    CaptureArchiveAsset,
    CaptureAssetReference,
    build_capture_archive,
)
from learning_platform.pipeline.v1.capture.contracts import (
    CaptureEvidence,
    CapturePageOutcome,
    CaptureProfile,
    build_page_work_items,
)
from learning_platform.pipeline.v1.capture.pymupdf.document_session import PyMuPDFDocumentSession
from learning_platform.pipeline.v1.capture.pymupdf.page_capture import PyMuPDFPageCaptureWorker
from learning_platform.pipeline.v1.capture.pymupdf.profile import pymupdf_runtime


@dataclass(frozen=True, slots=True)
class CaptureRunResult:
    """Sealed archive and its published filesystem location."""

    archive: CaptureArchive
    archive_path: Path


def capture_pdf_to_archive(
    source: AdmittedSource,
    *,
    profile: CaptureProfile,
    archive_directory: str | Path,
    cancellation: Event | None = None,
) -> CaptureRunResult:
    """Capture every page, merge in physical order, and seal one immutable archive.

    The first qualified execution path is deliberately sequential. Parallel
    modes remain disabled until representative-corpus benchmarking selects one.
    """
    if profile.execution_mode != "sequential":
        raise ValueError("V1 PyMuPDF capture currently supports sequential execution only")
    runtime = pymupdf_runtime()
    capture_identity = source.identity.capture_identity(
        capture_schema_version="1",
        capture_profile_id=profile.profile_id,
        capture_profile_version=profile.profile_version,
        pymupdf_version=runtime.pymupdf_version,
        mupdf_version=runtime.mupdf_version,
        python_version=runtime.python_version,
        configuration=profile.model_dump(mode="json"),
    )
    worker = PyMuPDFPageCaptureWorker()

    with PyMuPDFDocumentSession(source, profile) as session:
        page_count = session.page_count
        document_facts, document_native_objects = session.capture_document_facts()
        work_items = build_page_work_items(
            capture_identity=capture_identity,
            source_identity=source.identity,
            profile=profile,
            page_count=page_count,
        )
        results = []
        for work_item in work_items:
            if cancellation is not None and cancellation.is_set():
                results.append({
                    "work_item": work_item,
                    "outcome": CapturePageOutcome(
                        page_index=work_item.page_index,
                        status="unavailable",
                        reason="capture cancelled before page work began",
                    ),
                    "mapper_page": None,
                    "raw_observations": {},
                    "failures": (),
                })
                continue

            result = worker.capture_page(session.document, work_item, profile)
            attempt = 0
            while result.outcome.status == "failed" and attempt < profile.limits.max_retries:
                attempt += 1
                retry_item = work_item.model_copy(update={"attempt": attempt})
                result = worker.capture_page(session.document, retry_item, profile)
            results.append(result)

    ordered = sorted(
        results,
        key=lambda item: item["work_item"].page_index if isinstance(item, dict) else item.work_item.page_index,
    )
    indexes = [
        item["work_item"].page_index if isinstance(item, dict) else item.work_item.page_index
        for item in ordered
    ]
    if indexes != list(range(page_count)):
        raise ValueError("page capture merge does not contain exactly one result per physical page")

    page_outcomes: list[CapturePageOutcome] = []
    mapper_pages: list[dict[str, Any]] = []
    raw_page_observations: list[dict[str, Any]] = []
    assets_by_digest: dict[str, CaptureArchiveAsset] = {}
    asset_references: dict[str, CaptureAssetReference] = {}
    diagnostics: list[str] = []

    for result in ordered:
        if isinstance(result, dict):
            outcome, mapper_page = result["outcome"], result["mapper_page"]
            raw, failures = result["raw_observations"], result["failures"]
        else:
            outcome, mapper_page = result.outcome, result.mapper_page
            raw, failures = result.raw_observations, result.failures
        page_outcomes.append(outcome)
        if mapper_page is not None:
            mapper_pages.append(mapper_page)
        if failures:
            diagnostics.extend(f"page {outcome.page_index + 1}: {failure}" for failure in failures)

        page_raw = dict(raw)
        for payload in page_raw.pop("asset_payloads", []):
            digest = str(payload["sha256"])
            binary = base64.b64decode(payload["base64"], validate=True)
            reference = CaptureAssetReference(
                sha256=digest,
                relative_path=f"assets/{digest}",
                byte_size=int(payload["byte_size"]),
                media_type=payload.get("media_type"),
            )
            asset = CaptureArchiveAsset(reference=reference, payload=binary)
            existing = assets_by_digest.get(digest)
            if existing is not None and existing.payload != binary:
                raise ValueError(f"conflicting image bytes for asset {digest}")
            assets_by_digest.setdefault(digest, asset)
            asset_references.setdefault(digest, reference)
        raw_page_observations.append(page_raw)

    capture_status = (
        "complete"
        if all(item.status == "captured" for item in page_outcomes)
        else "failed"
        if all(item.status != "captured" for item in page_outcomes)
        else "partial"
    )
    mapper_input = {
        "contract_version": "1.0",
        "document_id": session.document_id,
        "source": session.source_name,
        "source_sha256": source.identity.sha256,
        "source_size": source.identity.size_bytes,
        "archive_id": "",
        "manifest_id": "",
        "page_outcomes": [
            {
                "page_number": item.page_index + 1,
                "status": item.status,
                "extraction_id": item.extraction_id,
                "reason": item.reason,
            }
            for item in page_outcomes
        ],
        "capture_status": capture_status,
        "mapper_profile": profile.profile_id,
        "metadata": document_facts.get("metadata", {}),
        "expected_page_count": page_count,
        "pages": mapper_pages,
        "document_native_objects": [
            item.model_dump(mode="json") for item in document_native_objects
        ],
        "diagnostics": diagnostics,
    }
    evidence = CaptureEvidence(
        mapper_input=mapper_input,
        document_observations=(document_facts,),
        page_observations=tuple(raw_page_observations),
        asset_references=tuple(
            asset_references[key].model_dump(mode="json") for key in sorted(asset_references)
        ),
    )
    estimated_storage = (
        sum(asset.reference.byte_size for asset in assets_by_digest.values())
        + len(evidence.model_dump_json().encode("utf-8"))
    )
    if estimated_storage > profile.limits.max_temp_storage_bytes:
        raise ValueError(
            "capture evidence and assets exceed max_temp_storage_bytes "
            f"({estimated_storage} > {profile.limits.max_temp_storage_bytes})"
        )

    archive = build_capture_archive(
        capture_identity=capture_identity,
        source_identity=source.identity,
        profile=profile,
        runtime=runtime,
        expected_page_count=page_count,
        page_outcomes=tuple(page_outcomes),
        evidence=evidence,
        assets=tuple(assets_by_digest[key] for key in sorted(assets_by_digest)),
    )
    archive_path = archive.write(archive_directory)
    return CaptureRunResult(archive=archive, archive_path=archive_path)
