"""Copy and verify source bytes before any PDF provider opens the document."""

from __future__ import annotations

import hashlib
import os
import stat
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from learning_platform.pipeline.v1.admission.processing_limits import ProcessingLimits
from learning_platform.pipeline.v1.admission.source_identity import SourceIdentity

_CHUNK_SIZE = 1024 * 1024
SourceInput = str | os.PathLike[str] | bytes | bytearray | memoryview | BinaryIO


class SourceAdmissionError(ValueError):
    """The source could not be admitted under the declared identity and limits."""


@dataclass(frozen=True, slots=True)
class AdmittedSource:
    """Verified private source copy consumed by the capture operation."""

    path: Path
    identity: SourceIdentity


def _source_chunks(
    source: SourceInput, *, max_source_bytes: int
) -> tuple[str | None, Iterator[bytes]]:
    if isinstance(source, (str, os.PathLike)):
        path = Path(source)
        if not path.is_file():
            raise SourceAdmissionError(f"source is not a regular file: {path}")
        stream = path.open("rb")

        def read_file() -> Iterator[bytes]:
            try:
                while chunk := stream.read(_CHUNK_SIZE):
                    yield chunk
            finally:
                stream.close()

        return path.name, read_file()
    if isinstance(source, (bytes, bytearray, memoryview)):
        observed_size = source.nbytes if isinstance(source, memoryview) else len(source)
        if observed_size > max_source_bytes:
            raise SourceAdmissionError(
                f"source exceeds max_source_bytes ({max_source_bytes})"
            )
        payload = bytes(source)

        def read_bytes() -> Iterator[bytes]:
            for offset in range(0, len(payload), _CHUNK_SIZE):
                yield payload[offset : offset + _CHUNK_SIZE]

        return None, read_bytes()
    if not callable(getattr(source, "read", None)):
        raise TypeError("source must be a path, bytes-like value, or binary stream")

    def read_stream() -> Iterator[bytes]:
        while chunk := source.read(_CHUNK_SIZE):
            if not isinstance(chunk, bytes):
                raise TypeError("source stream must return bytes")
            yield chunk

    return None, read_stream()


def _existing_copy_matches(path: Path, digest: str, size: int) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    hasher = hashlib.sha256()
    observed_size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK_SIZE):
            observed_size += len(chunk)
            hasher.update(chunk)
    return observed_size == size and hasher.hexdigest() == digest


def admit_source(
    source: SourceInput,
    *,
    staging_directory: str | os.PathLike[str],
    limits: ProcessingLimits,
    expected_sha256: str | None = None,
) -> AdmittedSource:
    """Create or reuse a private, read-only source copy identified by its bytes.

    The digest is calculated over the exact bytes copied. The final name is
    content-addressed, publication is exclusive, and an existing destination
    is never overwritten.
    """
    if expected_sha256 is not None:
        normalized_expected = expected_sha256.lower()
        if len(normalized_expected) != 64 or any(
            character not in "0123456789abcdef" for character in normalized_expected
        ):
            raise SourceAdmissionError("expected_sha256 must be a 64-character hexadecimal digest")
    else:
        normalized_expected = None

    directory = Path(staging_directory)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.is_symlink() or not directory.is_dir():
        raise SourceAdmissionError("staging_directory must be a private directory, not a symlink")
    directory_mode = stat.S_IMODE(directory.stat().st_mode)
    if directory_mode & 0o077:
        raise SourceAdmissionError(
            "staging_directory must be private (no group or other permissions)"
        )

    original_filename, chunks = _source_chunks(
        source, max_source_bytes=limits.max_source_bytes
    )
    descriptor, temporary_name = tempfile.mkstemp(prefix=".source-admission-", dir=directory)
    temporary = Path(temporary_name)
    digest = hashlib.sha256()
    size = 0
    try:
        with os.fdopen(descriptor, "wb") as target:
            for chunk in chunks:
                if not isinstance(chunk, bytes):
                    raise TypeError("source must yield bytes")
                size += len(chunk)
                if size > limits.max_source_bytes:
                    raise SourceAdmissionError(
                        f"source exceeds max_source_bytes ({limits.max_source_bytes})"
                    )
                digest.update(chunk)
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())

        source_sha256 = digest.hexdigest()
        if normalized_expected is not None and source_sha256 != normalized_expected:
            raise SourceAdmissionError("source digest does not match expected_sha256")

        destination = directory / f"{source_sha256}.source"
        os.chmod(temporary, 0o400)
        try:
            os.link(temporary, destination)
            directory_fd = os.open(directory, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except FileExistsError:
            if not _existing_copy_matches(destination, source_sha256, size):
                raise SourceAdmissionError(
                    "content-addressed staging destination exists with different bytes"
                )
        identity = SourceIdentity(
            sha256=source_sha256,
            size_bytes=size,
            original_filename=Path(original_filename).name if original_filename else None,
        )
        return AdmittedSource(path=destination, identity=identity)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
