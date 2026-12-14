"""Tests for archive-to-mapper identity and observation fidelity hand-off."""

from __future__ import annotations

from dataclasses import replace

import pytest

from learning_platform.pipeline.v1.admission import ProcessingLimits, SourceIdentity
from learning_platform.pipeline.v1.capture.archive import build_capture_archive
from learning_platform.pipeline.v1.capture.contracts import (
    CaptureEvidence,
    CaptureProfile,
    CaptureRuntime,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter


def _archive():
    limits = ProcessingLimits(
        max_source_bytes=1000,
        max_pages=5,
        max_text_bytes=1000,
        max_drawings_per_page=100,
        max_image_bytes=10000,
        max_image_width=1000,
        max_image_height=1000,
        max_image_pixels=1000000,
        max_page_seconds=10,
        max_worker_rss_bytes=1000000,
        max_document_seconds=10,
        max_document_worker_rss_bytes=1000000,
        max_total_rss_bytes=2000000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=1000000,
        max_retries=0,
        page_chunk_size=1,
    )
    profile = CaptureProfile(
        profile_id="native",
        profile_version="1",
        api_calls=("get_text:rawdict",),
        required_facets=("text",),
        limits=limits,
    )
    evidence = CaptureEvidence(
        mapper_input={
            "contract_version": "1.0",
            "document_id": "doc-1",
            "source": "x.pdf",
            "metadata": {"title": "Example"},
            "pages": [],
            "document_native_objects": [],
            "diagnostics": [],
        }
    )
    source_identity = SourceIdentity(sha256="a" * 64, size_bytes=20)
    runtime = CaptureRuntime(
        python_version="3.12.0",
        pymupdf_version="2.2.0",
        mupdf_version="1.26.0",
    )
    capture_identity = source_identity.capture_identity(
        capture_schema_version="1",
        capture_profile_id=profile.profile_id,
        capture_profile_version=profile.profile_version,
        pymupdf_version=runtime.pymupdf_version,
        mupdf_version=runtime.mupdf_version,
        python_version=runtime.python_version,
        configuration=profile.capture_identity_configuration(),
    )
    return build_capture_archive(
        capture_identity=capture_identity,
        source_identity=source_identity,
        profile=profile,
        runtime=runtime,
        expected_page_count=0,
        page_outcomes=(),
        evidence=evidence,
    )


def test_archive_adapter_supplies_verified_identity_and_complete_outcomes() -> None:
    archive = _archive()
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(archive)

    assert mapper_input.source_sha256 == "a" * 64
    assert mapper_input.source_size == 20
    assert mapper_input.archive_id == archive.archive_id
    assert mapper_input.manifest_id == archive.manifest_id
    assert mapper_input.expected_page_count == 0
    assert mapper_input.page_outcomes == []
    assert mapper_input.capture_status == "complete"


def test_archive_adapter_rejects_archive_identity_tampering() -> None:
    archive = _archive()
    bad_evidence = archive.evidence.model_copy(
        update={"mapper_input": {"document_id": "doc-1", "source_sha256": "c" * 64}}
    )
    bad_archive = replace(archive, evidence=bad_evidence)

    with pytest.raises(ValueError, match="evidence digest"):
        ArchiveToMapperAdapter().to_mapper_input(bad_archive)
