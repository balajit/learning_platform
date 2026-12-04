"""Bounded storage helpers for Resource-scoped PDF source uploads."""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid5

from learning_platform.api.routes.documents_common import write_upload_owner_sub
from learning_platform.security import InvalidPathError, sanitize_filename

_RESOURCE_UPLOAD_NAMESPACE = UUID("c49b42d8-bb27-5e2f-a19a-32d56b2a8f21")
_COPY_CHUNK_BYTES = 1024 * 1024
_LOG = logging.getLogger(__name__)


class ResourceUploadValidationError(ValueError):
    """The upload does not satisfy the Resource source contract."""


class ResourceUploadUnsupportedTypeError(ResourceUploadValidationError):
    """The declared media type or filename extension is not PDF."""


class ResourceUploadTooLargeError(ResourceUploadValidationError):
    """The actual streamed byte count exceeds the configured limit."""


class ResourceUploadStorageError(OSError):
    """Resource upload staging or promotion failed."""


@dataclass(frozen=True)
class StagedResourceUpload:
    staging_dir: Path
    filename: str
    byte_count: int
    content_sha256: str


def normalize_idempotency_key(value: str | None) -> str:
    """Validate and normalize the required opaque idempotency key."""
    if value is None:
        raise ResourceUploadValidationError("Idempotency-Key is required")
    normalized = value.strip()
    if not 1 <= len(normalized) <= 128:
        raise ResourceUploadValidationError("Idempotency-Key must contain 1..128 characters")
    if any(ord(character) < 0x20 or ord(character) > 0x7E for character in normalized):
        raise ResourceUploadValidationError("Idempotency-Key must contain printable ASCII")
    return normalized


def idempotency_key_sha256(value: str) -> str:
    """Return the persisted digest; never persist or log the raw key."""
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def resource_upload_id(resource_id: UUID, key_digest: str) -> UUID:
    """Derive a stable storage correlation ID scoped to one Resource and key."""
    return uuid5(_RESOURCE_UPLOAD_NAMESPACE, f"{resource_id}:{key_digest}")


def validate_resource_pdf_filename(filename: str | None) -> str:
    """Validate a client filename without accepting POSIX or Windows paths."""
    if not filename:
        raise ResourceUploadValidationError("No filename provided")
    if "/" in filename or "\\" in filename:
        raise ResourceUploadValidationError("Filename must not include path components")
    if any(unicodedata.category(character) == "Cc" for character in filename):
        raise ResourceUploadValidationError("Filename contains control characters")
    try:
        safe = sanitize_filename(filename)
    except InvalidPathError as exc:
        raise ResourceUploadValidationError("Invalid filename") from exc
    if len(safe) > 512:
        raise ResourceUploadValidationError("Filename exceeds 512 characters")
    if not safe.lower().endswith(".pdf"):
        raise ResourceUploadUnsupportedTypeError("Only PDF files are accepted")
    return safe


def normalize_pdf_media_type(value: str | None) -> str:
    """Validate the declared media type and return the canonical stored type."""
    media_type = (value or "").split(";", 1)[0].strip().lower()
    if media_type not in {"application/pdf", "application/octet-stream"}:
        raise ResourceUploadUnsupportedTypeError("Only PDF media types are accepted")
    return "application/pdf"


def _fsync_directory(directory: Path) -> None:
    """Persist directory-entry changes on POSIX filesystems.

    Windows does not expose a portable directory-fsync operation through
    Python's os API; file contents are still fsynced on every platform.
    """
    if os.name != "posix":
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    descriptor = os.open(directory, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def stage_resource_pdf(
    source: BinaryIO,
    *,
    upload_root: Path,
    filename: str,
    owner_sub: str,
    max_bytes: int,
) -> StagedResourceUpload:
    """Copy, bound, and fingerprint a PDF into a unique staging directory."""
    staging_dir: Path | None = None
    try:
        root = upload_root.resolve()
        root.mkdir(parents=True, exist_ok=True)
        staging_dir = Path(tempfile.mkdtemp(prefix=".resource-source-stage-", dir=root))
        write_upload_owner_sub(staging_dir, owner_sub)
        # Persist marker contents and staged directory entries before promotion.
        with (staging_dir / ".owner_sub").open("rb+") as marker:
            os.fsync(marker.fileno())
        destination = staging_dir / filename
        digest = hashlib.sha256()
        header = bytearray()
        byte_count = 0
        source.seek(0)
        with destination.open("xb") as target:
            while True:
                chunk = source.read(_COPY_CHUNK_BYTES)
                if not chunk:
                    break
                byte_count += len(chunk)
                if byte_count > max_bytes:
                    raise ResourceUploadTooLargeError(
                        "Uploaded source exceeds the configured size limit"
                    )
                if len(header) < 1024:
                    header.extend(chunk[: 1024 - len(header)])
                digest.update(chunk)
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())
        _fsync_directory(staging_dir)
        if byte_count == 0:
            raise ResourceUploadValidationError("Uploaded source is empty")
        if b"%PDF-" not in header:
            raise ResourceUploadValidationError("Uploaded source is not a valid PDF file")
        return StagedResourceUpload(
            staging_dir=staging_dir,
            filename=filename,
            byte_count=byte_count,
            content_sha256=digest.hexdigest(),
        )
    except Exception:
        if staging_dir is not None:
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise


def promote_resource_upload(
    staging_dir: Path, *, upload_root: Path, upload_id: UUID
) -> Path:
    """Atomically promote a staged directory to its deterministic final location.

    The caller must first hold the Resource row lock and establish that no
    committed receipt exists for this Resource.
    """
    root = upload_root.resolve()
    staging_resolved = staging_dir.resolve()
    final_dir = root / str(upload_id)
    if (
        staging_dir.is_symlink()
        or staging_resolved.parent != root
        or not staging_resolved.is_dir()
        or final_dir.parent != root
        or final_dir.is_symlink()
    ):
        raise ResourceUploadStorageError("Unsafe Resource upload destination")
    try:
        if final_dir.exists():
            if final_dir.is_dir():
                shutil.rmtree(final_dir)
            else:
                final_dir.unlink()
        os.replace(staging_dir, final_dir)
        # The database receipt is committed only after this directory entry is
        # durable, avoiding a committed reference to a rename lost on crash.
        _fsync_directory(root)
    except OSError as exc:
        raise ResourceUploadStorageError("Unable to persist uploaded source") from exc
    return final_dir


def remove_resource_upload(path: Path | None) -> None:
    """Best-effort removal of an unreferenced staging or final directory."""
    if path is None or path.is_symlink():
        return
    if path.exists() and path.is_dir():
        try:
            shutil.rmtree(path, ignore_errors=True)
        except Exception:
            _LOG.warning(
                "Unable to remove an unreferenced Resource upload directory",
                exc_info=True,
            )
