"""Canonical digest helpers for persisted source snapshots and Book inputs."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from learning_platform.models.document import CanonicalDocument, DocumentNode

_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def canonical_source_snapshot_digest(
    *,
    source: str,
    source_type: str | None,
    title: str,
    metadata: Mapping[str, object] | object,
    nodes: Sequence[DocumentNode | Mapping[str, object] | object],
) -> str:
    """Return the same content digest used to identify a stored source snapshot."""

    metadata_json = (
        metadata.model_dump(mode="json") if hasattr(metadata, "model_dump") else dict(metadata)
    )
    node_values: list[dict[str, object]] = []
    for node in nodes:
        node_value = node.model_dump(mode="json") if hasattr(node, "model_dump") else dict(node)
        _strip_image_base64(node_value)
        node_values.append(node_value)
    payload = {
        "source": source,
        "source_type": source_type,
        "title": title,
        "metadata": metadata_json,
        "nodes": node_values,
    }
    return _json_sha256(payload)


def canonical_source_snapshot_digest_for_document(
    document: CanonicalDocument, *, source_type: str | None
) -> str:
    """Digest a canonical document using the persisted snapshot serialization."""

    return canonical_source_snapshot_digest(
        source=document.source,
        source_type=source_type,
        title=document.title,
        metadata=document.metadata,
        nodes=document.nodes,
    )


def book_source_digest(document: CanonicalDocument, nodes: Sequence[DocumentNode]) -> str:
    """Return the existing raw-source-or-canonical-content digest used by Book revisions."""

    extraction = document.metadata.extraction
    if extraction and _SHA256_RE.fullmatch(extraction.source_sha256 or ""):
        return (extraction.source_sha256 or "").lower()
    if _SHA256_RE.fullmatch(document.metadata.checksum or ""):
        return (document.metadata.checksum or "").lower()
    payload = {
        "document_id": str(document.id),
        "source": document.source,
        "nodes": [node.model_dump(mode="json", exclude={"children"}) for node in nodes],
    }
    return _json_sha256(payload)


def book_source_digest_for_document(document: CanonicalDocument) -> str:
    """Compute the assembler's source digest from a hydrated canonical document."""

    occurrences: list[DocumentNode] = []
    seen_objects: set[int] = set()

    def collect(node: DocumentNode) -> None:
        object_id = id(node)
        if object_id in seen_objects:
            return
        seen_objects.add(object_id)
        occurrences.append(node)
        for child in node.children:
            collect(child)

    for node in document.nodes:
        collect(node)
    by_id: dict[object, DocumentNode] = {}
    for node in occurrences:
        existing = by_id.get(node.id)
        if existing is not None and existing is not node:
            raise ValueError(f"distinct canonical source occurrences share node ID {node.id}")
        by_id[node.id] = node
    ordered = sorted(by_id.values(), key=lambda node: (node.page, node.seq, str(node.id)))
    return book_source_digest(document, ordered)


def _strip_image_base64(node: dict[str, object]) -> None:
    content = node.get("content")
    if isinstance(content, dict) and content.get("type") == "figure":
        content.pop("image_base64", None)
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                _strip_image_base64(child)


def _json_sha256(value: Any) -> str:
    serialized = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
