"""Upload-directory cleanup and ambiguous-commit preservation tests."""

from __future__ import annotations

import hashlib
import os
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.datastructures import Headers, UploadFile

from learning_platform.api import resource_upload_storage
from learning_platform.api.routes import learning_resources


class _Session:
    def __init__(
        self, commit_error: Exception, rollback_error: Exception | None = None
    ) -> None:
        self.commit_error = commit_error
        self.rollback_error = rollback_error
        self.rollback_calls = 0

    async def commit(self) -> None:
        raise self.commit_error

    async def rollback(self) -> None:
        self.rollback_calls += 1
        if self.rollback_error is not None and self.rollback_calls > 1:
            raise self.rollback_error


class _ResourceService:
    resource_id = uuid4()
    principal_id = uuid4()
    document_id = uuid4()

    def __init__(self, _session) -> None:
        pass

    async def require_source_upload(self, **_kwargs):
        return SimpleNamespace(owner_sub="resource-owner")

    async def begin_source_upload(self, **_kwargs):
        return (
            SimpleNamespace(
                id=self.resource_id,
                owner_sub="resource-owner",
                organization_id=uuid4(),
                document_id=None,
            ),
            self.principal_id,
            None,
        )

    async def complete_source_upload(self, **kwargs):
        return SimpleNamespace(
            resource_id=self.resource_id,
            document_id=self.document_id,
            upload_id=kwargs["upload_id"],
            filename=kwargs["filename"],
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    (
        "commit_error",
        "rollback_error",
        "preserve_upload",
        "expected_status",
        "cleanup_failure",
    ),
    [
        (
            IntegrityError("INSERT", {}, Exception("constraint rejected")),
            None,
            False,
            409,
            False,
        ),
        (
            OperationalError(
                "COMMIT",
                {},
                Exception("connection lost during commit"),
                connection_invalidated=True,
            ),
            None,
            True,
            503,
            False,
        ),
        (
            IntegrityError("INSERT", {}, Exception("constraint rejected")),
            RuntimeError("rollback outcome unknown"),
            True,
            None,
            False,
        ),
        (
            IntegrityError("INSERT", {}, Exception("constraint rejected")),
            None,
            True,
            409,
            True,
        ),
    ],
    ids=(
        "confirmed-integrity-rejection-cleans",
        "ambiguous-commit-preserves",
        "rollback-failure-preserves",
        "confirmed-rollback-cleanup-failure-preserves-original-error",
    ),
)
async def test_upload_bytes_are_cleaned_only_after_confirmed_rollback(
    monkeypatch,
    tmp_path,
    commit_error,
    rollback_error,
    preserve_upload,
    expected_status,
    cleanup_failure,
    caplog,
):
    upload_root = tmp_path / "uploads"
    session = _Session(commit_error, rollback_error)
    organization_id = uuid4()
    resource_id = _ResourceService.resource_id
    principal = SimpleNamespace(
        issuer="https://identity.example.test",
        subject="resource-uploader",
    )
    settings = SimpleNamespace(
        upload_path=str(upload_root),
        max_upload_size_bytes=1024,
    )

    monkeypatch.setattr(
        learning_resources, "LearningResourceService", _ResourceService
    )

    def stage(source, *, upload_root, filename, owner_sub, max_bytes):
        staging_dir = upload_root / ".staging"
        staging_dir.mkdir(parents=True, exist_ok=True)
        payload = source.read()
        assert len(payload) <= max_bytes
        (staging_dir / filename).write_bytes(payload)
        return resource_upload_storage.StagedResourceUpload(
            staging_dir=staging_dir,
            filename=filename,
            byte_count=len(payload),
            content_sha256=hashlib.sha256(payload).hexdigest(),
        )

    def promote(staging_dir, *, upload_root, upload_id):
        final_dir = upload_root / str(upload_id)
        os.replace(staging_dir, final_dir)
        return final_dir

    monkeypatch.setattr(learning_resources, "stage_resource_pdf", stage)
    monkeypatch.setattr(learning_resources, "promote_resource_upload", promote)
    if cleanup_failure:
        def _fail_rmtree(_path, **_kwargs):
            raise OSError("cleanup unavailable")

        monkeypatch.setattr(resource_upload_storage.shutil, "rmtree", _fail_rmtree)

    payload = b"%PDF-1.7 test"
    upload = UploadFile(
        filename="source.pdf",
        file=BytesIO(payload),
        size=len(payload),
        headers=Headers({"content-type": "application/pdf"}),
    )

    if rollback_error is not None:
        with pytest.raises(RuntimeError, match="rollback outcome unknown"):
            await learning_resources.upload_learning_resource_source(
                organization_id=organization_id,
                resource_id=resource_id,
                file=upload,
                idempotency_key="cleanup-test-key",
                session=session,
                principal=principal,
                settings=settings,
            )
    else:
        with pytest.raises(HTTPException) as caught:
            await learning_resources.upload_learning_resource_source(
                organization_id=organization_id,
                resource_id=resource_id,
                file=upload,
                idempotency_key="cleanup-test-key",
                session=session,
                principal=principal,
                settings=settings,
            )
        assert caught.value.status_code == expected_status

    assert session.rollback_calls == 2
    upload_dirs = (
        [path for path in upload_root.iterdir() if path.is_dir()]
        if upload_root.exists()
        else []
    )
    if preserve_upload:
        assert len(upload_dirs) == 1
        assert (upload_dirs[0] / "source.pdf").read_bytes() == payload
    else:
        assert upload_dirs == []
    if cleanup_failure:
        assert "Unable to remove an unreferenced Resource upload directory" in caplog.text


@pytest.mark.asyncio
async def test_document_or_receipt_flush_failure_rolls_back_and_cleans_final_upload(
    monkeypatch, tmp_path
):
    upload_root = tmp_path / "uploads"
    session = _Session(RuntimeError("commit should not be reached"))
    organization_id = uuid4()
    resource_id = _ResourceService.resource_id
    principal = SimpleNamespace(
        issuer="https://identity.example.test",
        subject="resource-uploader",
    )
    settings = SimpleNamespace(
        upload_path=str(upload_root),
        max_upload_size_bytes=1024,
    )

    class _FlushFailingService(_ResourceService):
        async def complete_source_upload(self, **_kwargs):
            raise IntegrityError(
                "INSERT", {}, Exception("receipt flush rejected")
            )

    monkeypatch.setattr(
        learning_resources, "LearningResourceService", _FlushFailingService
    )

    def stage(source, *, upload_root, filename, owner_sub, max_bytes):
        staging_dir = upload_root / ".staging"
        staging_dir.mkdir(parents=True, exist_ok=True)
        payload = source.read()
        assert len(payload) <= max_bytes
        (staging_dir / filename).write_bytes(payload)
        return resource_upload_storage.StagedResourceUpload(
            staging_dir=staging_dir,
            filename=filename,
            byte_count=len(payload),
            content_sha256=hashlib.sha256(payload).hexdigest(),
        )

    def promote(staging_dir, *, upload_root, upload_id):
        final_dir = upload_root / str(upload_id)
        os.replace(staging_dir, final_dir)
        return final_dir

    monkeypatch.setattr(learning_resources, "stage_resource_pdf", stage)
    monkeypatch.setattr(learning_resources, "promote_resource_upload", promote)
    payload = b"%PDF-1.7 flush failure"
    upload = UploadFile(
        filename="source.pdf",
        file=BytesIO(payload),
        size=len(payload),
        headers=Headers({"content-type": "application/pdf"}),
    )

    with pytest.raises(HTTPException) as caught:
        await learning_resources.upload_learning_resource_source(
            organization_id=organization_id,
            resource_id=resource_id,
            file=upload,
            idempotency_key="flush-failure-key",
            session=session,
            principal=principal,
            settings=settings,
        )
    assert caught.value.status_code == 409
    assert session.rollback_calls == 2
    assert list(upload_root.iterdir()) == []


def test_cleanup_helper_swallows_rmtree_failure_and_never_follows_symlink(
    tmp_path, monkeypatch
):
    upload_root = tmp_path / "uploads"
    upload_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    protected = outside / "protected.txt"
    protected.write_bytes(b"keep")
    symlink = upload_root / "linked"
    symlink.symlink_to(outside, target_is_directory=True)
    directory = upload_root / "directory"
    directory.mkdir()
    (directory / "source.pdf").write_bytes(b"%PDF-1.7\nsource")

    def _fail_rmtree(_path, **_kwargs):
        raise OSError("cleanup unavailable")

    monkeypatch.setattr(resource_upload_storage.shutil, "rmtree", _fail_rmtree)
    resource_upload_storage.remove_resource_upload(directory)
    resource_upload_storage.remove_resource_upload(symlink)
    assert directory.exists()
    assert symlink.is_symlink()
    assert protected.read_bytes() == b"keep"
