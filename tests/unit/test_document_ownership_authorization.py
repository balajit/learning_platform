"""Fail-closed authorization tests for legacy document ownership evidence."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from learning_platform.api.routes.documents_common import (
    authorize_persisted_document_owner,
    authorize_upload_owner,
    user_subject,
)


def test_user_subject_rejects_present_but_malformed_sub_without_id_fallback() -> None:
    with pytest.raises(HTTPException) as exc:
        user_subject({"sub": " ", "id": 42})
    assert exc.value.status_code == 401


@pytest.mark.parametrize("marker", ["", "  ", "subject\n", "x" * 256, "bad\x00subject"])
def test_upload_owner_marker_rejects_malformed_values(tmp_path: Path, marker: str) -> None:
    upload_dir = tmp_path / "upload"
    upload_dir.mkdir()
    (upload_dir / ".owner_sub").write_text(marker, encoding="utf-8")
    with pytest.raises(HTTPException) as exc:
        authorize_upload_owner(upload_dir, {"sub": "subject"})
    assert exc.value.status_code == 403


def test_upload_owner_marker_rejects_symlink(tmp_path: Path) -> None:
    upload_dir = tmp_path / "upload"
    upload_dir.mkdir()
    target = tmp_path / "owner"
    target.write_text("subject", encoding="utf-8")
    (upload_dir / ".owner_sub").symlink_to(target)
    with pytest.raises(HTTPException) as exc:
        authorize_upload_owner(upload_dir, {"sub": "subject"})
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_persisted_document_owner_supports_sync_and_async_repository_results() -> None:
    doc_id = uuid4()
    for result in (
        SimpleNamespace(owner_sub="subject"),
        AsyncMock(return_value=SimpleNamespace(owner_sub="subject"))(),
    ):
        repository = SimpleNamespace(find_by_id=lambda _doc_id, value=result: value)
        with patch(
            "learning_platform.api.routes.documents_common.get_document_repository_class",
            return_value=lambda _session: repository,
        ):
            assert await authorize_persisted_document_owner(
                AsyncMock(), doc_id, {"sub": "subject"}
            )


@pytest.mark.asyncio
async def test_persisted_document_owner_rejects_malformed_owner() -> None:
    repository = SimpleNamespace(
        find_by_id=AsyncMock(return_value=SimpleNamespace(owner_sub="subject\n"))
    )
    with (
        patch(
            "learning_platform.api.routes.documents_common.get_document_repository_class",
            return_value=lambda _session: repository,
        ),
        pytest.raises(HTTPException) as exc,
    ):
        await authorize_persisted_document_owner(
            AsyncMock(), uuid4(), {"sub": "subject"}
        )
    assert exc.value.status_code == 403
