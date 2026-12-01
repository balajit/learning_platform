"""Versioned, immutable serialization for native extraction evidence.

The archive is intentionally separate from the learning-content projection. It
keeps metadata and evidence JSON-compatible while placing binary assets beside
the JSON under content-addressed paths.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime  # noqa: TC003 — Pydantic resolves this runtime annotation
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from learning_platform.pipeline.document.extraction.models import (
    AssetReference,
    DocumentExtraction,
    EvidenceModel,
    RawImageResource,
)


class PageOutcome(EvidenceModel):
    """Auditable outcome for one requested source page."""

    page_number: int
    status: Literal["captured", "failed", "unavailable"]
    extraction_id: str | None = None
    reason: str | None = None


class ExtractionManifest(EvidenceModel):
    """Run metadata for one immutable extraction archive."""

    archive_schema_version: str = "1"
    document_id: str
    source_sha256: str | None = None
    source_filename: str | None = None
    source_size: int | None = Field(default=None, ge=0)
    page_count: int
    pymupdf_version: str | None = None
    mupdf_version: str | None = None
    python_version: str | None = None
    extraction_schema_version: str
    extraction_configuration: dict[str, Any] = Field(default_factory=dict)
    normalization_version: str | None = None
    ocr_provider: str | None = None
    ocr_provider_version: str | None = None
    pipeline_version: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    page_outcomes: tuple[PageOutcome, ...] = ()
    extraction_warnings: tuple[str, ...] = ()
    evidence_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class ArchiveAsset:
    """Binary payload kept outside the Pydantic evidence document."""

    reference: AssetReference
    payload: bytes


@dataclass(frozen=True, slots=True)
class ExtractionArchive:
    """Complete archive package ready for filesystem serialization."""

    manifest: ExtractionManifest
    evidence: DocumentExtraction
    assets: tuple[ArchiveAsset, ...] = ()

    @property
    def manifest_id(self) -> str:
        return hashlib.sha256(self.manifest_json().encode("utf-8")).hexdigest()

    @property
    def archive_id(self) -> str:
        payload = f"{self.manifest_id}:{self.manifest.evidence_sha256 or ''}"
        return hashlib.sha256(payload.encode("ascii")).hexdigest()

    def manifest_json(self) -> str:
        return _canonical_json(self.manifest.model_dump(mode="json"))

    def evidence_json(self) -> str:
        return self.evidence.canonical_json()

    def write(self, output_directory: str | Path) -> Path:
        """Atomically create an absent archive directory."""
        target = Path(output_directory)
        parent = target.parent
        if not parent.is_dir():
            raise FileNotFoundError(f"archive parent does not exist: {parent}")
        if target.exists():
            raise FileExistsError(f"archive destination already exists: {target}")

        temporary = Path(tempfile.mkdtemp(prefix=f".{target.name}-", dir=parent))
        try:
            (temporary / "assets").mkdir()
            _write_text(temporary / "manifest.json", self.manifest_json())
            _write_text(temporary / "evidence.json", self.evidence_json())
            for asset in self.assets:
                _validate_asset(asset)
                path = temporary / asset.reference.relative_path
                _validate_asset_path(temporary, path)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(asset.payload)
            os.replace(temporary, target)
        except Exception:
            shutil.rmtree(temporary, ignore_errors=True)
            raise
        return target


def load_extraction_archive(input_directory: str | Path) -> ExtractionArchive:
    """Read and verify one serialized extraction archive."""
    root = Path(input_directory)
    if not root.is_dir():
        raise FileNotFoundError(f"archive directory does not exist: {root}")
    manifest = ExtractionManifest.model_validate(_read_json(root / "manifest.json"))
    evidence = DocumentExtraction.model_validate(_read_json(root / "evidence.json"))
    if evidence.evidence_digest() != manifest.evidence_sha256:
        raise ValueError("evidence digest does not match the archive manifest")

    assets_by_digest: dict[str, ArchiveAsset] = {}
    for resource in _image_resources(evidence):
        reference = resource.asset_reference
        if reference is None:
            if resource.image_bytes_base64 is not None:
                raise ValueError("archive evidence contains inline image bytes")
            continue
        path = root / reference.relative_path
        _validate_asset_path(root, path)
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != reference.sha256:
            raise ValueError(f"asset digest does not match {reference.relative_path}")
        if reference.byte_size is not None and len(payload) != reference.byte_size:
            raise ValueError(f"asset size does not match {reference.relative_path}")
        asset = ArchiveAsset(reference=reference, payload=payload)
        _validate_asset(asset)
        existing = assets_by_digest.get(reference.sha256)
        if existing is not None and existing.payload != payload:
            raise ValueError(f"conflicting payloads for asset {reference.sha256}")
        assets_by_digest.setdefault(reference.sha256, asset)
    return ExtractionArchive(
        manifest=manifest,
        evidence=evidence,
        assets=tuple(assets_by_digest[key] for key in sorted(assets_by_digest)),
    )


def build_extraction_archive(
    evidence: DocumentExtraction,
    *,
    source_bytes: bytes | None = None,
    source_sha256: str | None = None,
    source_filename: str | None = None,
    source_size: int | None = None,
    extraction_configuration: dict[str, Any] | None = None,
    normalization_version: str | None = None,
    ocr_provider: str | None = None,
    ocr_provider_version: str | None = None,
    pipeline_version: str | None = None,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
) -> ExtractionArchive:
    """Build a deterministic archive and externalize embedded image payloads."""
    if source_bytes is not None:
        calculated_sha256 = hashlib.sha256(source_bytes).hexdigest()
        if source_sha256 is not None and source_sha256 != calculated_sha256:
            raise ValueError("source_sha256 does not match source_bytes")
        source_sha256 = calculated_sha256
        source_size = len(source_bytes)
    elif source_size is not None and source_size < 0:
        raise ValueError("source_size must be non-negative")

    assets: dict[str, ArchiveAsset] = {}

    def externalize(resource: RawImageResource) -> RawImageResource:
        if resource.image_bytes_base64 is None:
            return resource
        try:
            payload = base64.b64decode(resource.image_bytes_base64, validate=True)
        except Exception as exc:
            raise ValueError("image asset is not valid base64") from exc
        digest = hashlib.sha256(payload).hexdigest()
        if resource.image_sha256 is not None and resource.image_sha256 != digest:
            raise ValueError("image asset digest does not match its payload")
        reference = AssetReference(
            asset_id=f"sha256:{digest}",
            sha256=digest,
            relative_path=f"assets/{digest}",
            media_type=_image_media_type(resource.image_format),
            byte_size=len(payload),
        )
        existing = assets.get(digest)
        if existing is not None and existing.payload != payload:
            raise ValueError(f"conflicting payloads for image digest {digest}")
        assets.setdefault(digest, ArchiveAsset(reference=reference, payload=payload))
        return resource.model_copy(
            update={
                "image_sha256": digest,
                "image_bytes_base64": None,
                "asset_reference": reference,
            }
        )

    document_resources = tuple(externalize(item) for item in evidence.image_resources)
    pages = tuple(
        page.model_copy(
            update={
                "image_resources": tuple(externalize(item) for item in page.image_resources),
            }
        )
        for page in evidence.pages
    )
    archived_evidence = evidence.model_copy(
        update={
            "image_resources": document_resources,
            "pages": pages,
        }
    )
    page_outcomes_by_number = {
        page.page_number: PageOutcome(
            page_number=page.page_number,
            status="captured",
            extraction_id=page.extraction_id,
        )
        for page in archived_evidence.pages
    }
    failures = _json_list(archived_evidence.page_failures_json)
    for item in failures:
        if not isinstance(item, dict) or not isinstance(item.get("page_number"), int):
            continue
        page_number = int(item["page_number"])
        if 1 <= page_number <= archived_evidence.page_count:
            page_outcomes_by_number[page_number] = PageOutcome(
                page_number=page_number,
                status="failed",
                reason=str(item.get("reason")) if item.get("reason") else None,
            )
    page_outcomes = tuple(
        page_outcomes_by_number.get(
            page_number,
            PageOutcome(page_number=page_number, status="unavailable"),
        )
        for page_number in range(1, archived_evidence.page_count + 1)
    )
    manifest = ExtractionManifest(
        document_id=archived_evidence.document_id,
        source_sha256=source_sha256,
        source_filename=_safe_filename(source_filename),
        source_size=source_size,
        page_count=archived_evidence.page_count,
        pymupdf_version=archived_evidence.provider_version,
        mupdf_version=archived_evidence.engine_version,
        python_version=platform.python_version(),
        extraction_schema_version=archived_evidence.schema_version,
        extraction_configuration=extraction_configuration or {},
        normalization_version=normalization_version,
        ocr_provider=ocr_provider,
        ocr_provider_version=ocr_provider_version,
        pipeline_version=pipeline_version,
        started_at=started_at,
        completed_at=completed_at,
        page_outcomes=page_outcomes,
        extraction_warnings=archived_evidence.extraction_warnings,
        evidence_sha256=archived_evidence.evidence_digest(),
    )
    return ExtractionArchive(
        manifest=manifest,
        evidence=archived_evidence,
        assets=tuple(assets[key] for key in sorted(assets)),
    )


def _canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _write_text(path: Path, value: str) -> None:
    path.write_text(value + "\n", encoding="utf-8", newline="\n")


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _validate_asset(asset: ArchiveAsset) -> None:
    if hashlib.sha256(asset.payload).hexdigest() != asset.reference.sha256:
        raise ValueError(f"asset payload does not match {asset.reference.sha256}")
    if asset.reference.asset_id != f"sha256:{asset.reference.sha256}":
        raise ValueError("asset identity must be sha256:<sha256>")
    if asset.reference.relative_path != f"assets/{asset.reference.sha256}":
        raise ValueError("asset path must be assets/<sha256>")


def _validate_asset_path(root: Path, path: Path) -> None:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError("asset path escapes the archive directory") from exc


def _image_resources(evidence: DocumentExtraction) -> tuple[RawImageResource, ...]:
    return evidence.image_resources + tuple(
        resource for page in evidence.pages for resource in page.image_resources
    )


def _safe_filename(value: str | None) -> str | None:
    if value is None:
        return None
    name = value.replace("\\", "/").rsplit("/", 1)[-1]
    return name if name and name not in {".", ".."} else None


def _image_media_type(image_format: str | None) -> str | None:
    if image_format is None:
        return None
    normalized = image_format.lower().lstrip(".")
    return {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "jp2": "image/jp2",
        "jpx": "image/jp2",
        "webp": "image/webp",
    }.get(normalized, f"image/{normalized}" if normalized else None)


def _json_list(value: str) -> list[object]:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return []
    return parsed if isinstance(parsed, list) else []
