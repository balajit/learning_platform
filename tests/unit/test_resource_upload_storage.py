"""Unit tests for Resource PDF upload validation and deterministic storage."""

from __future__ import annotations

import hashlib
from io import BytesIO
from uuid import uuid4

import pytest

from learning_platform.api.resource_upload_storage import (
    ResourceUploadStorageError,
    ResourceUploadTooLargeError,
    ResourceUploadUnsupportedType,
    ResourceUploadValidationError,
    idempotency_key_sha256,
    normalize_idempotency_key,
    normalize_pdf_media_type,
    promote_resource_upload,
    resource_upload_id,
    stage_resource_pdf,
    validate_resource_pdf_filename,
    _fsync_directory,
)


@pytest.mark.parametrize(
    "filename",
    [
        "/tmp/source.pdf",
        r"C:\\temp\\source.pdf",
        r"..\\source.pdf",
        "bad\x00name.pdf",
        "bad\nname.pdf",
        "bad\x85name.pdf",
    ],
)
def test_pdf_filename_rejects_paths_and_control_characters(filename):
    with pytest.raises(ResourceUploadValidationError):
        validate_resource_pdf_filename(filename)


def test_pdf_filename_requires_pdf_extension():
    with pytest.raises(ResourceUploadUnsupportedType):
        validate_resource_pdf_filename("source.txt")
    assert validate_resource_pdf_filename("  SOURCE.PDF  ") == "SOURCE.PDF"


@pytest.mark.parametrize("value", [None, "", "x" * 129, "non-ascii-é", "bad\nkey"])
def test_idempotency_key_rejects_missing_or_invalid_values(value):
    with pytest.raises(ResourceUploadValidationError):
        normalize_idempotency_key(value)


def test_idempotency_key_is_trimmed_and_only_digest_is_persisted():
    key = normalize_idempotency_key("  stable-resource-key  ")
    assert key == "stable-resource-key"
    assert idempotency_key_sha256(key) == hashlib.sha256(
        b"stable-resource-key"
    ).hexdigest()
    resource_id = uuid4()
    digest = idempotency_key_sha256(key)
    assert resource_upload_id(resource_id, digest) == resource_upload_id(resource_id, digest)
    assert resource_upload_id(resource_id, digest) != resource_upload_id(uuid4(), digest)


def test_media_type_is_canonicalized_and_restricted():
    assert normalize_pdf_media_type("application/pdf; charset=binary") == "application/pdf"
    assert normalize_pdf_media_type("application/octet-stream") == "application/pdf"
    with pytest.raises(ResourceUploadUnsupportedType):
        normalize_pdf_media_type("text/plain")


def test_staging_counts_actual_bytes_and_computes_content_digest(tmp_path):
    payload = b"%PDF-1.7\n" + (b"x" * 32)
    staged = stage_resource_pdf(
        BytesIO(payload),
        upload_root=tmp_path / "uploads",
        filename="source.pdf",
        owner_sub="resource-owner",
        max_bytes=len(payload),
    )
    assert staged.byte_count == len(payload)
    assert staged.content_sha256 == hashlib.sha256(payload).hexdigest()
    assert (staged.staging_dir / "source.pdf").read_bytes() == payload
    assert (staged.staging_dir / ".owner_sub").read_text() == "resource-owner"


def test_staging_rejects_one_byte_over_limit_and_cleans_partial_directory(tmp_path):
    with pytest.raises(ResourceUploadTooLargeError):
        stage_resource_pdf(
            BytesIO(b"%PDF-1.7\n" + (b"x" * 32)),
            upload_root=tmp_path / "uploads",
            filename="source.pdf",
            owner_sub="resource-owner",
            max_bytes=8,
        )
    assert list((tmp_path / "uploads").iterdir()) == []


@pytest.mark.parametrize("payload", [b"", b"not a PDF"])
def test_staging_rejects_empty_and_invalid_pdf_signature(tmp_path, payload):
    with pytest.raises(ResourceUploadValidationError):
        stage_resource_pdf(
            BytesIO(payload),
            upload_root=tmp_path / "uploads",
            filename="source.pdf",
            owner_sub="resource-owner",
            max_bytes=1024,
        )
    assert list((tmp_path / "uploads").iterdir()) == []


def test_promotion_reuses_only_the_deterministic_upload_directory(tmp_path):
    root = tmp_path / "uploads"
    root.mkdir()
    upload_id = uuid4()
    final_dir = root / str(upload_id)
    final_dir.mkdir()
    (final_dir / "old.pdf").write_bytes(b"orphan")

    staging_dir = root / ".stage"
    staging_dir.mkdir()
    (staging_dir / "source.pdf").write_bytes(b"%PDF-1.7\nnew")

    promoted = promote_resource_upload(
        staging_dir, upload_root=root, upload_id=upload_id
    )
    assert promoted == final_dir
    assert (promoted / "source.pdf").read_bytes() == b"%PDF-1.7\nnew"
    assert not (promoted / "old.pdf").exists()


def test_promotion_failure_is_reported_without_claiming_success(tmp_path, monkeypatch):
    root = tmp_path / "uploads"
    root.mkdir()
    staging_dir = root / ".stage"
    staging_dir.mkdir()
    (staging_dir / "source.pdf").write_bytes(b"%PDF-1.7\\nsource")

    def _fail_replace(_source, _destination):
        raise OSError("simulated atomic rename failure")

    monkeypatch.setattr("learning_platform.api.resource_upload_storage.os.replace", _fail_replace)
    with pytest.raises(ResourceUploadStorageError):
        promote_resource_upload(
            staging_dir, upload_root=root, upload_id=uuid4()
        )
    assert staging_dir.exists()



def test_staging_and_promotion_fsync_directory_entries(tmp_path, monkeypatch):
    from learning_platform.api import resource_upload_storage

    upload_root = tmp_path / "uploads"
    synced_directories = []
    monkeypatch.setattr(
        resource_upload_storage,
        "_fsync_directory",
        lambda directory: synced_directories.append(directory),
    )

    staged = stage_resource_pdf(
        BytesIO(b"%PDF-1.7\\nfsync"),
        upload_root=upload_root,
        filename="source.pdf",
        owner_sub="resource-owner",
        max_bytes=1024,
    )
    assert synced_directories == [staged.staging_dir]

    upload_id = uuid4()
    promoted = promote_resource_upload(
        staged.staging_dir,
        upload_root=upload_root,
        upload_id=upload_id,
    )
    assert promoted == upload_root / str(upload_id)
    assert synced_directories == [staged.staging_dir, upload_root]
