"""Sequential V1 capture orchestration and deterministic archive sealing."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path
from threading import Event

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
from learning_platform.pipeline.v1.capture.merge import merge_page_results
from learning_platform.pipeline.v1.capture.pymupdf.document_session import (
    capture_document_isolated,
)
from learning_platform.pipeline.v1.capture.pymupdf.page_process import (
    ProcessTreeRssMonitor,
    capture_page_isolated,
)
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
    """Capture and publish a PDF while supervising aggregate process-tree RSS."""
    with ProcessTreeRssMonitor(profile.limits.max_total_rss_bytes) as memory_monitor:
        return _capture_pdf_to_archive_impl(
            source,
            profile=profile,
            archive_directory=archive_directory,
            cancellation=cancellation,
            memory_monitor=memory_monitor,
        )


def _capture_pdf_to_archive_impl(
    source: AdmittedSource,
    *,
    profile: CaptureProfile,
    archive_directory: str | Path,
    cancellation: Event | None,
    memory_monitor: ProcessTreeRssMonitor,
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
        configuration=profile.capture_identity_configuration(),
    )
    # Document facts/page count are prerequisites for a truthful archive. Apply
    # cancellation at the page-work boundary so every physical page can receive
    # an explicit terminal unavailable outcome.
    document_capture = capture_document_isolated(
        source,
        profile,
        max_result_bytes=profile.limits.max_temp_storage_bytes,
    )
    page_count = document_capture.page_count
    document_id = document_capture.document_id
    source_name = document_capture.source_name
    document_facts = document_capture.observations
    document_native_objects = document_capture.native_objects
    document_facets = document_capture.facets

    work_items = build_page_work_items(
        capture_identity=capture_identity,
        source_identity=source.identity,
        profile=profile,
        page_count=page_count,
    )
    results = []
    document_budget_evidence = CaptureEvidence(
        mapper_input={
            "document_native_objects": [
                item.model_dump(mode="json") for item in document_native_objects
            ]
        },
        document_observations=(document_facts,),
        document_facets=document_facets,
    )
    result_bytes_used = len(document_budget_evidence.model_dump_json().encode("utf-8"))
    for work_item in work_items:
        if cancellation is not None and cancellation.is_set():
            cancelled_result = capture_page_isolated(
                source.path,
                work_item,
                profile,
                cancellation=cancellation,
                max_result_bytes=profile.limits.max_temp_storage_bytes - result_bytes_used,
            )
            result_bytes_used += len(cancelled_result.model_dump_json().encode("utf-8"))
            results.append(cancelled_result)
            memory_monitor.check("page_result_retained")
            continue

        remaining_storage = profile.limits.max_temp_storage_bytes - result_bytes_used
        result = capture_page_isolated(
            source.path,
            work_item,
            profile,
            cancellation=cancellation,
            max_result_bytes=remaining_storage,
        )
        attempt = 0
        non_retryable_errors = {
            "page_time_limit_exceeded",
            "worker_rss_limit_exceeded",
            "total_rss_limit_exceeded",
            "temp_storage_limit_exceeded",
            "resource_monitor_failed",
            "page_capture_cancelled",
        }
        while (
            result.outcome.status == "failed"
            and attempt < profile.limits.max_retries
            and not any(
                failure.get("error") in non_retryable_errors
                for failure in result.failures
            )
        ):
            attempt += 1
            retry_item = work_item.model_copy(update={"attempt": attempt})
            result = capture_page_isolated(
                source.path,
                retry_item,
                profile,
                cancellation=cancellation,
                max_result_bytes=remaining_storage,
            )
        result_bytes_used += len(result.model_dump_json().encode("utf-8"))
        results.append(result)
        memory_monitor.check("page_result_retained")

    memory_monitor.check("page_aggregation")
    ordered = merge_page_results(results, expected_page_count=page_count)

    page_outcomes: list[CapturePageOutcome] = []
    mapper_pages = []
    raw_page_observations = []
    assets_by_digest: dict[str, CaptureArchiveAsset] = {}
    asset_references: dict[str, CaptureAssetReference] = {}
    diagnostics: list[str] = []

    for result in ordered:
        outcome, mapper_page = result.outcome, result.mapper_page
        raw, failures = result.raw_observations, result.failures
        page_outcomes.append(outcome)
        if mapper_page is not None:
            mapper_pages.append(mapper_page)
        if failures:
            diagnostics.extend(f"page {outcome.page_index + 1}: {failure}" for failure in failures)

        page_raw = dict(raw)
        page_raw["page_outcome"] = outcome.model_dump(mode="json")
        page_raw["facets"] = [
            item.model_dump(mode="json") for item in result.facets
        ]
        page_raw["failures"] = list(failures)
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
            memory_monitor.check("asset_aggregation")
        raw_page_observations.append(page_raw)
        memory_monitor.check("evidence_aggregation")

    capture_status = (
        "complete"
        if all(item.status == "captured" for item in page_outcomes)
        else "failed"
        if all(item.status != "captured" for item in page_outcomes)
        else "partial"
    )
    mapper_input = {
        "contract_version": "1.0",
        "document_id": document_id,
        "source": source_name,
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
        document_facets=document_facets,
    )
    memory_monitor.check("evidence_construction")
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
    memory_monitor.check("archive_construction")
    estimated_storage = (
        len(archive.manifest_json().encode("utf-8"))
        + len(archive.evidence_json().encode("utf-8"))
        + sum(asset.reference.byte_size for asset in archive.assets)
    )
    if estimated_storage > profile.limits.max_temp_storage_bytes:
        raise ValueError(
            "capture evidence and assets exceed max_temp_storage_bytes "
            f"({estimated_storage} > {profile.limits.max_temp_storage_bytes})"
        )

    memory_monitor.check("archive_publication")
    archive_path = archive.write(
        archive_directory,
        pre_publish_check=lambda: memory_monitor.seal(),
    )
    return CaptureRunResult(archive=archive, archive_path=archive_path)
