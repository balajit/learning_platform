"""Immutable, content-addressed archive for V1 source observations."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.admission.source_identity import SourceIdentity
from learning_platform.pipeline.v1.capture.contracts import (
    CaptureEvidence,
    CapturePageOutcome,
    CaptureProfile,
    CaptureRuntime,
)


def _raise_walk_error(error: OSError) -> None:
    raise error

def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


class CaptureAssetReference(BaseModel):
    """Safe content-addressed path for one captured binary asset."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sha256: str = Field(min_length=64, max_length=64)
    relative_path: str
    byte_size: int = Field(ge=0)
    media_type: str | None = None

    @model_validator(mode="after")
    def validate_reference(self) -> CaptureAssetReference:
        if any(character not in "0123456789abcdef" for character in self.sha256):
            raise ValueError("asset sha256 must be lowercase hexadecimal")
        expected = f"assets/{self.sha256}"
        if self.relative_path != expected:
            raise ValueError("asset path must be its content-addressed assets/<sha256> path")
        return self


@dataclass(frozen=True, slots=True)
class CaptureArchiveAsset:
    """Binary asset bytes kept outside the JSON evidence document."""

    reference: CaptureAssetReference
    payload: bytes


class CaptureManifest(BaseModel):
    """Auditable capture identity, runtime, page outcomes and evidence digest."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    archive_schema_version: str = "1"
    capture_identity: str = Field(min_length=64, max_length=64)
    source_identity: SourceIdentity
    profile: CaptureProfile
    runtime: CaptureRuntime
    expected_page_count: int = Field(ge=0)
    page_outcomes: tuple[CapturePageOutcome, ...]
    asset_references: tuple[CaptureAssetReference, ...] = ()
    evidence_sha256: str = Field(min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_manifest(self) -> CaptureManifest:
        indexes = [outcome.page_index for outcome in self.page_outcomes]
        expected = list(range(self.expected_page_count))
        if sorted(indexes) != expected:
            raise ValueError("manifest must contain exactly one outcome for every physical page")
        if len({asset.sha256 for asset in self.asset_references}) != len(self.asset_references):
            raise ValueError("manifest asset digests must be unique")
        if any(character not in "0123456789abcdef" for character in self.evidence_sha256):
            raise ValueError("evidence_sha256 must be lowercase hexadecimal")
        if any(character not in "0123456789abcdef" for character in self.capture_identity):
            raise ValueError("capture_identity must be lowercase hexadecimal")

        configuration = self.profile.model_dump(mode="json")
        # Profile-v1/v2/v3 archives predate the explicit table-attempt policy.
        # Preserve their original capture identity when loading immutable archives.
        if self.profile.profile_version in {"1", "2", "3"} and self.profile.table_attempts is None:
            configuration.pop("table_attempts", None)
        expected_identity = self.source_identity.capture_identity(
            capture_schema_version=self.archive_schema_version,
            capture_profile_id=self.profile.profile_id,
            capture_profile_version=self.profile.profile_version,
            pymupdf_version=self.runtime.pymupdf_version,
            mupdf_version=self.runtime.mupdf_version,
            python_version=self.runtime.python_version,
            configuration=configuration,
        )
        if self.capture_identity != expected_identity:
            raise ValueError(
                "capture_identity does not match source, profile, runtime and configuration"
            )
        return self


@dataclass(frozen=True, slots=True)
class CaptureArchive:
    """A sealed manifest, typed evidence payload and verified binary assets."""

    manifest: CaptureManifest
    evidence: CaptureEvidence
    assets: tuple[CaptureArchiveAsset, ...] = ()

    @property
    def archive_id(self) -> str:
        return self.manifest.capture_identity

    @property
    def manifest_id(self) -> str:
        return _sha256(self.manifest_json().encode("utf-8"))

    def manifest_json(self) -> str:
        return _canonical_json(self.manifest.model_dump(mode="json"))

    def evidence_json(self) -> str:
        return _canonical_json(self.evidence.model_dump(mode="json"))

    def verify(self) -> None:
        """Verify capture identity, evidence, assets and manifest references."""
        CaptureManifest.model_validate(self.manifest.model_dump(mode="python"))
        evidence_bytes = self.evidence_json().encode("utf-8")
        if _sha256(evidence_bytes) != self.manifest.evidence_sha256:
            raise ValueError("evidence digest does not match capture manifest")
        supplied_digests = [item.reference.sha256 for item in self.assets]
        if len(set(supplied_digests)) != len(supplied_digests):
            raise ValueError("archive contains duplicate asset payload identities")
        references = {item.sha256: item for item in self.manifest.asset_references}
        supplied = {item.reference.sha256: item for item in self.assets}
        if set(references) != set(supplied):
            raise ValueError("archive assets do not match manifest asset references")
        for digest, asset in supplied.items():
            _validate_asset(asset)
            if references[digest] != asset.reference:
                raise ValueError(f"asset reference mismatch for {digest}")

    def write(
        self,
        output_directory: str | os.PathLike[str],
        *,
        pre_publish_check: Callable[[], None] | None = None,
    ) -> Path:
        """Atomically publish an absent archive directory without overwriting.

        An optional guard runs after all temporary files are written and fsynced,
        but before the atomic rename makes the archive visible.
        """
        self.verify()
        target = Path(output_directory)
        parent = target.parent
        if not parent.is_dir():
            raise FileNotFoundError(f"archive parent does not exist: {parent}")
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"archive destination already exists: {target}")

        lock_path = parent / f".{target.name}.lock"
        try:
            lock_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise FileExistsError(f"archive publication is already in progress: {target}") from exc

        temporary: Path | None = None
        original_error: BaseException | None = None
        try:
            # mkdtemp is inside the transaction: failure must release the lock.
            temporary = Path(tempfile.mkdtemp(prefix=f".{target.name}-", dir=parent))
            with os.fdopen(lock_fd, "w", encoding="utf-8") as lock_stream:
                lock_fd = -1
                lock_stream.write(self.manifest_id)
                lock_stream.flush()
                os.fsync(lock_stream.fileno())
            (temporary / "assets").mkdir()
            _write_file(temporary / "manifest.json", self.manifest_json().encode("utf-8"))
            _write_file(temporary / "evidence.json", self.evidence_json().encode("utf-8"))
            for asset in self.assets:
                path = _safe_asset_path(temporary, asset.reference.relative_path)
                path.parent.mkdir(parents=True, exist_ok=True)
                _write_file(path, asset.payload)
                os.chmod(path, 0o400)
            if pre_publish_check is not None:
                pre_publish_check()
            os.chmod(temporary / "assets", 0o500)
            os.chmod(temporary, 0o500)
            _fsync_directory(temporary / "assets")
            _fsync_directory(temporary)
            os.rename(temporary, target)
            temporary = None
            _fsync_directory(parent)
            return target
        except BaseException as exc:
            original_error = exc
            raise
        finally:
            cleanup_errors: list[OSError] = []
            if lock_fd >= 0:
                try:
                    os.close(lock_fd)
                except OSError as exc:
                    cleanup_errors.append(exc)
            if temporary is not None and temporary.exists():
                try:
                    # Files/directories may already be read-only.
                    for root, _directories, files in os.walk(
                        temporary,
                        onerror=_raise_walk_error,
                    ):
                        os.chmod(root, 0o700)
                        for filename in files:
                            os.chmod(Path(root) / filename, 0o600)
                    shutil.rmtree(temporary)
                except OSError as exc:
                    cleanup_errors.append(exc)
            try:
                lock_path.unlink(missing_ok=True)
            except OSError as exc:
                cleanup_errors.append(exc)
            if cleanup_errors:
                detail = "; ".join(str(error) for error in cleanup_errors)
                if original_error is not None:
                    raise RuntimeError(
                        "archive rollback incomplete after "
                        f"{type(original_error).__name__}: {detail}"
                    ) from original_error
                raise RuntimeError(f"archive cleanup failed: {detail}") from cleanup_errors[0]



def build_capture_archive(
    *,
    capture_identity: str,
    source_identity: SourceIdentity,
    profile: CaptureProfile,
    runtime: CaptureRuntime,
    expected_page_count: int,
    page_outcomes: tuple[CapturePageOutcome, ...],
    evidence: CaptureEvidence,
    assets: tuple[CaptureArchiveAsset, ...] = (),
) -> CaptureArchive:
    """Build a deterministic archive, deduplicating assets by verified digest."""
    unique_assets: dict[str, CaptureArchiveAsset] = {}
    for asset in assets:
        _validate_asset(asset)
        existing = unique_assets.get(asset.reference.sha256)
        if existing is not None and (
            existing.payload != asset.payload or existing.reference != asset.reference
        ):
            raise ValueError(f"conflicting payloads or references for asset {asset.reference.sha256}")
        unique_assets.setdefault(asset.reference.sha256, asset)

    evidence_bytes = _canonical_json(evidence.model_dump(mode="json")).encode("utf-8")
    manifest = CaptureManifest(
        capture_identity=capture_identity,
        source_identity=source_identity,
        profile=profile,
        runtime=runtime,
        expected_page_count=expected_page_count,
        page_outcomes=tuple(sorted(page_outcomes, key=lambda item: item.page_index)),
        asset_references=tuple(
            unique_assets[key].reference for key in sorted(unique_assets)
        ),
        evidence_sha256=_sha256(evidence_bytes),
    )
    archive = CaptureArchive(
        manifest=manifest,
        evidence=evidence,
        assets=tuple(unique_assets[key] for key in sorted(unique_assets)),
    )
    archive.verify()
    return archive


def load_capture_archive(input_directory: str | os.PathLike[str]) -> CaptureArchive:
    """Load and cryptographically verify one previously sealed archive."""
    root = Path(input_directory)
    if not root.is_dir() or root.is_symlink():
        raise FileNotFoundError(f"capture archive directory does not exist: {root}")
    manifest_path = root / "manifest.json"
    evidence_path = root / "evidence.json"
    assets_directory = root / "assets"
    if (
        manifest_path.is_symlink()
        or evidence_path.is_symlink()
        or not manifest_path.is_file()
        or not evidence_path.is_file()
        or assets_directory.is_symlink()
        or not assets_directory.is_dir()
    ):
        raise ValueError("capture archive contains missing or unsafe manifest/evidence/assets paths")
    manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    evidence_data = json.loads(evidence_path.read_text(encoding="utf-8"))
    manifest = CaptureManifest.model_validate(manifest_data)
    evidence = CaptureEvidence.model_validate(evidence_data)
    assets: list[CaptureArchiveAsset] = []
    for reference in manifest.asset_references:
        path = _safe_asset_path(root, reference.relative_path)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"capture asset is missing or unsafe: {reference.relative_path}")
        payload = path.read_bytes()
        asset = CaptureArchiveAsset(reference=reference, payload=payload)
        _validate_asset(asset)
        assets.append(asset)
    archive = CaptureArchive(manifest=manifest, evidence=evidence, assets=tuple(assets))
    archive.verify()
    return archive


def _validate_asset(asset: CaptureArchiveAsset) -> None:
    if _sha256(asset.payload) != asset.reference.sha256:
        raise ValueError("asset digest does not match its payload")
    if len(asset.payload) != asset.reference.byte_size:
        raise ValueError("asset byte size does not match its payload")


def _safe_asset_path(root: Path, relative_path: str) -> Path:
    relative = PurePosixPath(relative_path)
    if relative.is_absolute() or ".." in relative.parts or len(relative.parts) != 2:
        raise ValueError("unsafe capture asset path")
    if relative.parts[0] != "assets":
        raise ValueError("capture asset must be stored under assets/")
    path = root.joinpath(*relative.parts)
    if path.resolve().parent != (root / "assets").resolve():
        raise ValueError("capture asset path escapes archive")
    return path


def _write_file(path: Path, payload: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
