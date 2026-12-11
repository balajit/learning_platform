"""Unit tests for deterministic page work and pinned capture profiles."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from learning_platform.pipeline.v1.admission import ProcessingLimits, SourceIdentity
from learning_platform.pipeline.v1.admission.source_admission import (
    SourceAdmissionError,
    admit_source,
)
from learning_platform.pipeline.v1.capture.contracts import (
    CaptureProfile,
    PageCaptureResult,
    PageWorkItem,
    build_page_work_items,
)


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=1000,
        max_pages=10,
        max_text_bytes=1000,
        max_drawings_per_page=100,
        max_image_bytes=10000,
        max_image_width=1000,
        max_image_height=1000,
        max_image_pixels=1000000,
        max_page_seconds=10,
        max_worker_rss_bytes=1000000,
        max_document_seconds=30,
        max_document_worker_rss_bytes=1000000,
        max_total_rss_bytes=2000000,
        max_workers=1,
        max_queue_depth=4,
        max_temp_storage_bytes=1000000,
        max_retries=1,
        page_chunk_size=1,
    )


def _profile(**overrides: object) -> CaptureProfile:
    values: dict[str, object] = {
        "profile_id": "pymupdf-native",
        "profile_version": "1",
        "api_calls": ("get_text:rawdict", "get_drawings", "get_images"),
        "required_facets": ("text", "geometry"),
        "optional_facets": ("images", "drawings"),
        "unsupported_facets": ("ocr",),
        "limits": _limits(),
    }
    values.update(overrides)
    return CaptureProfile.model_validate(values)


def test_page_work_items_use_zero_based_physical_indexes_and_stable_ids() -> None:
    identity = SourceIdentity(sha256="a" * 64, size_bytes=120)
    profile = _profile()

    items = build_page_work_items(
        capture_identity="b" * 64,
        source_identity=identity,
        profile=profile,
        page_count=3,
    )

    assert [item.page_index for item in items] == [0, 1, 2]
    assert [item.page_number for item in items] == [1, 2, 3]
    assert len({item.work_id for item in items}) == 3
    assert items == build_page_work_items(
        capture_identity="b" * 64,
        source_identity=identity,
        profile=profile,
        page_count=3,
    )


def test_page_work_items_enforce_profile_page_limit() -> None:
    with pytest.raises(ValueError, match="max_pages"):
        build_page_work_items(
            capture_identity="b" * 64,
            source_identity=SourceIdentity(sha256="a" * 64, size_bytes=120),
            profile=_profile(),
            page_count=11,
        )


def test_sequential_profile_rejects_multiple_configured_workers() -> None:
    limits = _limits().model_dump()
    limits["max_workers"] = 2
    with pytest.raises(ValidationError, match="max_workers=1"):
        _profile(limits=ProcessingLimits.model_validate(limits))


def test_sequential_profile_rejects_multi_page_chunks() -> None:
    limits = _limits().model_dump()
    limits["page_chunk_size"] = 2
    with pytest.raises(ValidationError, match="page_chunk_size=1"):
        _profile(limits=ProcessingLimits.model_validate(limits))


def test_capture_profile_rejects_ambiguous_facet_policy() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        _profile(optional_facets=("text", "images"))


def test_page_result_rejects_provider_failure_as_successful_observation() -> None:
    work = PageWorkItem(
        capture_identity="b" * 64,
        source_sha256="a" * 64,
        page_index=0,
        profile_id="pymupdf-native",
        profile_version="1",
    )
    with pytest.raises(ValidationError, match="requires mapper_page"):
        PageCaptureResult(
            work_item=work,
            outcome={"page_index": 0, "status": "captured"},
        )


def test_bytes_like_source_is_rejected_before_admission_copy(tmp_path) -> None:
    limits = _limits().model_copy(update={"max_source_bytes": 8})
    oversized = bytearray(b"x" * 9)
    with pytest.raises(SourceAdmissionError, match="max_source_bytes"):
        admit_source(oversized, staging_directory=tmp_path / "staging", limits=limits)
    assert not list((tmp_path / "staging").glob("*.source"))
    assert not list((tmp_path / "staging").glob(".source-admission-*"))


def test_memoryview_admission_uses_nbytes(tmp_path) -> None:
    limits = _limits().model_copy(update={"max_source_bytes": 8})
    backing = bytearray(b"x" * 12)
    oversized_view = memoryview(backing)[::2]
    assert oversized_view.nbytes == 6
    admitted = admit_source(
        oversized_view,
        staging_directory=tmp_path / "staging",
        limits=limits,
    )
    assert admitted.identity.size_bytes == 6


def test_oversized_memoryview_is_rejected_before_copy(tmp_path) -> None:
    limits = _limits().model_copy(update={"max_source_bytes": 8})
    backing = bytearray(b"x" * 12)
    oversized_view = memoryview(backing)
    with pytest.raises(SourceAdmissionError, match="max_source_bytes"):
        admit_source(
            oversized_view,
            staging_directory=tmp_path / "staging",
            limits=limits,
        )
    assert not list((tmp_path / "staging").glob(".source-admission-*"))
