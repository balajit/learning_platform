"""Upload-directory cleanup behavior for Resource source registration failures."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.datastructures import UploadFile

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
        if self.rollback_error is not None:
            raise self.rollback_error


class _ResourceService:
    def __init__(self, _session) -> None:
        pass

    async def require_source_upload(self, **_kwargs):
        return SimpleNamespace(owner_sub="resource-owner")

    async def attach_uploaded_source(self, *, resource_id, **_kwargs):
        return SimpleNamespace(id=resource_id, document_id=uuid4())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("commit_error", "rollback_error", "preserve_upload"),
    [
        (
            IntegrityError("INSERT", {}, Exception("constraint rejected")),
            None,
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
        ),
        (
            IntegrityError("INSERT", {}, Exception("constraint rejected")),
            RuntimeError("rollback outcome unknown"),
            True,
        ),
    ],
    ids=(
        "confirmed-integrity-rejection-cleans",
        "ambiguous-commit-preserves",
        "rollback-failure-preserves",
    ),
)
async def test_upload_bytes_are_cleaned_only_after_confirmed_rollback(
    monkeypatch, tmp_path, commit_error, rollback_error, preserve_upload
):
    upload_root = tmp_path / "uploads"
    session = _Session(commit_error, rollback_error)
    resource_id = uuid4()
    organization_id = uuid4()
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
    monkeypatch.setattr(learning_resources, "get_path_class", lambda: Path)
    monkeypatch.setattr(
        learning_resources, "write_upload_owner_sub", lambda *_args: None
    )

    def copy_file(source, destination):
        Path(destination).write_bytes(source.read())
        source.seek(0)

    monkeypatch.setattr(learning_resources, "copy_upload_file", copy_file)
    monkeypatch.setattr(
        learning_resources,
        "resolve_uploaded_source",
        lambda directory, _upload_id: str(Path(directory) / "source.pdf"),
    )

    upload = UploadFile(
        filename="source.pdf",
        file=BytesIO(b"%PDF-1.7 test"),
        size=len(b"%PDF-1.7 test"),
    )

    if rollback_error is None:
        expected_error = HTTPException
    else:
        expected_error = RuntimeError
    with pytest.raises(expected_error):
        await learning_resources.upload_learning_resource_source(
            organization_id=organization_id,
            resource_id=resource_id,
            file=upload,
            session=session,
            principal=principal,
            settings=settings,
        )

    assert session.rollback_calls == 1
    upload_dirs = list(upload_root.iterdir()) if upload_root.exists() else []
    if preserve_upload:
        assert len(upload_dirs) == 1
        assert (upload_dirs[0] / "source.pdf").read_bytes() == b"%PDF-1.7 test"
    else:
        assert upload_dirs == []
