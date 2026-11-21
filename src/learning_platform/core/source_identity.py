"""Source identity helpers — stable IDs and source classification.

Single home for document source identity logic.  Previously these lived in
``learning_platform.service``, which forced stages, reporting, and
repositories to import the application service (a layering violation).
Import from here instead; ``service`` re-exports them for compatibility.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import UUID


def is_url_source(path: str) -> bool:
    """Return True when *path* looks like an http(s) URL."""
    from urllib.parse import urlparse as _urlparse

    parsed = _urlparse(path)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def detect_source_type(path: str) -> str | None:
    """Classify *path* as ``file`` | ``url`` | ``s3`` (``None`` when blank)."""
    p = path.strip()
    if not p:
        return None
    low = p.lower()
    if low.startswith(("http://", "https://")):
        return "url"
    if low.startswith("s3://"):
        return "s3"
    return "file"


def stable_doc_id(file_path: str) -> str:
    """Derive a stable document ID from the resolved file path.

    Uses a SHA-256 hex digest of the absolute path so the same file always
    produces the same ID.  For http(s) URLs the URL string itself is hashed
    (no ``Path.resolve()``) so URL doc IDs are ``hash(URL)``.
    """
    if is_url_source(file_path):
        return hashlib.sha256(file_path.encode()).hexdigest()
    resolved = str(Path(file_path).resolve())
    return hashlib.sha256(resolved.encode()).hexdigest()


def document_id_for_path(file_path: str) -> UUID:
    """Return the single canonical document UUID for a file path or URL.

    This is the only document identity in the pipeline: the same path
    always maps to the same document, so books, images, and findings
    for a file share one id with no namespacing or version suffixes.
    """
    return UUID(stable_doc_id(file_path)[:32])
