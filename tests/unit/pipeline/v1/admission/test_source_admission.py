"""Behavioral tests for byte-verified, immutable source admission."""

from __future__ import annotations

import hashlib
import io
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from learning_platform.pipeline.v1.admission import (
    ProcessingLimits,
    SourceAdmissionError,
    SourceIdentity,
    admit_source,
)


def _limits(**overrides: object) -> ProcessingLimits:
    values: dict[str, object] = {
        "max_source_bytes": 1024,
        "max_pages": 20,
        "max_text_bytes": 100_000,
        "max_drawings_per_page": 5_000,
        "max_image_bytes": 10_000_000,
        "max_image_width": 10_000,
        "max_image_height": 10_000,
        "max_image_pixels": 40_000_000,
        "max_page_seconds": 30.0,
        "max_worker_rss_bytes": 512_000_000,
        "max_document_seconds": 60.0,
        "max_document_worker_rss_bytes": 1_000_000_000,
        "max_total_rss_bytes": 2_000_000_000,
        "max_workers": 4,
        "max_queue_depth": 16,
        "max_temp_storage_bytes": 1_000_000_000,
        "max_retries": 1,
        "page_chunk_size": 4,
    }
    values.update(overrides)
    return ProcessingLimits.model_validate(values)


def test_admission_creates_owner_only_staging_directory(tmp_path) -> None:
    staging = tmp_path / "private-staging"

    admit_source(b"private source", staging_directory=staging, limits=_limits())

    assert staging.stat().st_mode & 0o077 == 0


def test_admission_rejects_group_or_world_accessible_staging_directory(tmp_path) -> None:
    staging = tmp_path / "shared-staging"
    staging.mkdir(mode=0o755)
    staging.chmod(0o755)

    with pytest.raises(SourceAdmissionError, match="must be private"):
        admit_source(b"private source", staging_directory=staging, limits=_limits())

    assert list(staging.iterdir()) == []


def test_admission_rejects_symlinked_staging_directory(tmp_path) -> None:
    actual = tmp_path / "actual"
    actual.mkdir()
    staging_link = tmp_path / "staging-link"
    staging_link.symlink_to(actual, target_is_directory=True)

    with pytest.raises(SourceAdmissionError, match="not a symlink"):
        admit_source(b"private source", staging_directory=staging_link, limits=_limits())


def test_admission_hashes_exact_bytes_and_creates_private_copy(tmp_path) -> None:
    payload = b"%PDF-1.7\nexample source bytes"
    result = admit_source(payload, staging_directory=tmp_path, limits=_limits())

    assert result.identity.sha256 == hashlib.sha256(payload).hexdigest()
    assert result.identity.size_bytes == len(payload)
    assert result.path.name == f"{result.identity.sha256}.source"
    assert result.path.read_bytes() == payload
    assert result.path.stat().st_mode & 0o222 == 0


def test_admission_supports_paths_and_binary_streams_without_closing_caller_stream(tmp_path) -> None:
    payload = b"source stream"
    source_path = tmp_path / "caller.pdf"
    source_path.write_bytes(payload)

    from_path = admit_source(source_path, staging_directory=tmp_path / "stage", limits=_limits())
    stream = io.BytesIO(payload)
    from_stream = admit_source(stream, staging_directory=tmp_path / "stage", limits=_limits())

    assert from_path.identity.sha256 == from_stream.identity.sha256
    assert stream.closed is False
    assert from_path.path == from_stream.path


def test_admission_rejects_digest_mismatch_without_publishing_copy(tmp_path) -> None:
    with pytest.raises(SourceAdmissionError, match="does not match expected_sha256"):
        admit_source(
            b"actual bytes",
            staging_directory=tmp_path,
            limits=_limits(),
            expected_sha256="0" * 64,
        )

    assert list(tmp_path.glob("*.source")) == []


def test_admission_rejects_source_over_limit_without_publishing_copy(tmp_path) -> None:
    with pytest.raises(SourceAdmissionError, match="max_source_bytes"):
        admit_source(b"x" * 1025, staging_directory=tmp_path, limits=_limits())

    assert list(tmp_path.glob("*.source")) == []


def test_admission_reuses_identical_digest_copy_and_never_overwrites(tmp_path) -> None:
    payload = b"same bytes"
    first = admit_source(payload, staging_directory=tmp_path, limits=_limits())
    second = admit_source(payload, staging_directory=tmp_path, limits=_limits())

    assert first.path == second.path
    assert first.path.read_bytes() == payload


def test_concurrent_admission_of_same_source_publishes_one_verified_copy(tmp_path) -> None:
    payload = b"same source under concurrent admission"

    def admit():
        return admit_source(payload, staging_directory=tmp_path, limits=_limits())

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: admit(), range(8)))

    assert len({result.path for result in results}) == 1
    assert results[0].path.read_bytes() == payload
    assert results[0].path.stat().st_mode & 0o222 == 0


def test_source_identity_capture_id_changes_with_profile_or_runtime() -> None:
    identity = SourceIdentity(sha256="a" * 64, size_bytes=12)
    common = {
        "capture_schema_version": "1",
        "capture_profile_id": "native-pdf",
        "capture_profile_version": "1",
        "pymupdf_version": "2.2.0",
        "mupdf_version": "1.26.0",
        "python_version": "3.12.0",
        "configuration": {"sort": False},
    }

    first = identity.capture_identity(**common)
    same = identity.capture_identity(**common)
    changed = identity.capture_identity(**{**common, "capture_profile_version": "2"})

    assert first == same
    assert first != changed


def test_source_identity_rejects_non_hex_digest() -> None:
    with pytest.raises(ValidationError, match="lowercase hexadecimal"):
        SourceIdentity(sha256="z" * 64, size_bytes=1)


def test_processing_limits_require_explicit_positive_budgets() -> None:
    with pytest.raises(ValidationError):
        _limits(max_source_bytes=0)
    with pytest.raises(ValidationError):
        _limits(max_document_seconds=0)
    with pytest.raises(ValidationError, match="cannot exceed"):
        _limits(max_worker_rss_bytes=3, max_total_rss_bytes=2)
    with pytest.raises(ValidationError, match="max_document_worker_rss_bytes"):
        _limits(
            max_worker_rss_bytes=1,
            max_document_worker_rss_bytes=3,
            max_total_rss_bytes=2,
        )
