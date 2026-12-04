"""Unit tests for Resource PDF upload validation and deterministic storage."""

from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest

from learning_platform.api.resource_upload_storage import (
    ResourceUploadStorageError,
    ResourceUploadTooLargeError,
    ResourceUploadUnsupportedTypeError,
    ResourceUploadValidationError,
    idempotency_key_sha256,
    normalize_idempotency_key,
    normalize_pdf_media_type,
    promote_resource_upload,
    resource_upload_id,
    stage_resource_pdf,
    validate_resource_pdf_filename,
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
    with pytest.raises(ResourceUploadUnsupportedTypeError):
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
    with pytest.raises(ResourceUploadUnsupportedTypeError):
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


def test_staging_directory_creation_failure_does_not_touch_sibling_paths(
    tmp_path, monkeypatch
):
    upload_root = tmp_path / "uploads"
    upload_root.mkdir()
    unrelated = upload_root / "unrelated.txt"
    unrelated.write_bytes(b"keep")

    def _fail_mkdtemp(**_kwargs):
        raise OSError("staging directory unavailable")

    monkeypatch.setattr(
        "learning_platform.api.resource_upload_storage.tempfile.mkdtemp", _fail_mkdtemp
    )
    with pytest.raises(OSError, match="staging directory unavailable"):
        stage_resource_pdf(
            BytesIO(b"%PDF-1.7\nsource"),
            upload_root=upload_root,
            filename="source.pdf",
            owner_sub="resource-owner",
            max_bytes=1024,
        )
    assert list(upload_root.iterdir()) == [unrelated]
    assert unrelated.read_bytes() == b"keep"


class _PartialWriteFailure:
    def __init__(self, wrapped):
        self._wrapped = wrapped

    def __enter__(self):
        self._wrapped.__enter__()
        return self

    def __exit__(self, *args):
        return self._wrapped.__exit__(*args)

    def __getattr__(self, name):
        return getattr(self._wrapped, name)

    def write(self, data):
        self._wrapped.write(data[:3])
        raise OSError("destination write failed")


def test_destination_write_failure_cleans_partial_staging_data(tmp_path, monkeypatch):
    upload_root = tmp_path / "uploads"
    original_open = Path.open

    def _open(path, mode="r", *args, **kwargs):
        opened = original_open(path, mode, *args, **kwargs)
        if path.name == "source.pdf" and mode == "xb":
            return _PartialWriteFailure(opened)
        return opened

    monkeypatch.setattr(Path, "open", _open)
    with pytest.raises(OSError, match="destination write failed"):
        stage_resource_pdf(
            BytesIO(b"%PDF-1.7\nsource"),
            upload_root=upload_root,
            filename="source.pdf",
            owner_sub="resource-owner",
            max_bytes=1024,
        )
    assert upload_root.exists()
    assert list(upload_root.iterdir()) == []


def test_destination_write_failure_preserves_original_when_cleanup_also_fails(
    tmp_path, monkeypatch, caplog
):
    upload_root = tmp_path / "uploads"
    upload_root.mkdir()
    unrelated = upload_root / "unrelated.txt"
    unrelated.write_bytes(b"keep")
    original_open = Path.open
    cleanup_paths = []

    def _open(path, mode="r", *args, **kwargs):
        opened = original_open(path, mode, *args, **kwargs)
        if path.name == "source.pdf" and mode == "xb":
            return _PartialWriteFailure(opened)
        return opened

    def _fail_rmtree(path, **_kwargs):
        cleanup_paths.append(path)
        raise OSError("cleanup unavailable")

    monkeypatch.setattr(Path, "open", _open)
    monkeypatch.setattr(
        "learning_platform.api.resource_upload_storage.shutil.rmtree", _fail_rmtree
    )

    with pytest.raises(OSError, match="destination write failed"):
        stage_resource_pdf(
            BytesIO(b"%PDF-1.7\nsource"),
            upload_root=upload_root,
            filename="source.pdf",
            owner_sub="resource-owner",
            max_bytes=1024,
        )

    assert len(cleanup_paths) == 1
    assert cleanup_paths[0].parent == upload_root
    assert cleanup_paths[0].name.startswith(".resource-source-stage-")
    assert unrelated.read_bytes() == b"keep"
    assert "Unable to remove an unreferenced Resource upload directory" in caplog.text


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


@pytest.mark.parametrize("name", ["staging", "final"])
def test_promotion_rejects_symlinked_storage_component_without_touching_target(
    tmp_path, name
):
    root = tmp_path / "uploads"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    protected = outside / "protected.txt"
    protected.write_bytes(b"keep")
    upload_id = uuid4()
    staging_dir = root / ".stage"
    staging_dir.mkdir()
    (staging_dir / "source.pdf").write_bytes(b"%PDF-1.7\nsource")

    if name == "staging":
        link = root / "stage-link"
        link.symlink_to(outside, target_is_directory=True)
        candidate = link
    else:
        candidate = root / str(upload_id)
        candidate.symlink_to(outside, target_is_directory=True)

    with pytest.raises(ResourceUploadStorageError, match="Unsafe"):
        promote_resource_upload(candidate, upload_root=root, upload_id=upload_id)
    assert protected.read_bytes() == b"keep"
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
