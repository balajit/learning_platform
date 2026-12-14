"""Behavioral tests for immutable archive write, reload and digest validation."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from learning_platform.pipeline.v1.admission import ProcessingLimits, SourceIdentity
from learning_platform.pipeline.v1.capture.archive import (
    CaptureArchiveAsset,
    CaptureAssetReference,
    CaptureManifest,
    build_capture_archive,
    load_capture_archive,
)
from learning_platform.pipeline.v1.capture.contracts import (
    CaptureEvidence,
    CapturePageOutcome,
    CaptureProfile,
    CaptureRuntime,
)


def _profile() -> CaptureProfile:
    return CaptureProfile(
        profile_id="native",
        profile_version="1",
        api_calls=("get_text:rawdict",),
        required_facets=("text",),
        limits=ProcessingLimits(
            max_source_bytes=1000,
            max_pages=5,
            max_text_bytes=1000,
            max_drawings_per_page=100,
            max_image_bytes=10000,
            max_image_width=1000,
            max_image_height=1000,
            max_image_pixels=1000000,
            max_page_seconds=10,
            max_worker_rss_bytes=1000000,
            max_document_seconds=30,
            max_document_worker_rss_bytes=1000000,
            max_total_rss_bytes=2000000,
            max_workers=1,
            max_queue_depth=1,
            max_temp_storage_bytes=1000000,
            max_retries=0,
            page_chunk_size=1,
        ),
    )


def _archive(*, assets: tuple[CaptureArchiveAsset, ...] = ()):
    payload = {"mapper_input": {"document_id": "doc-1", "source": "x.pdf"}, "page_observations": []}
    asset_refs = tuple({
        asset.reference.sha256: asset.reference.model_dump(mode="json")
        for asset in assets
    }.values())
    evidence = CaptureEvidence(
        mapper_input=payload["mapper_input"],
        page_observations=tuple(payload["page_observations"]),
        asset_references=asset_refs,
    )
    source_identity = SourceIdentity(sha256="a" * 64, size_bytes=20)
    profile = _profile()
    runtime = CaptureRuntime(
        python_version="3.12.0",
        pymupdf_version="2.2.0",
        mupdf_version="1.26.0",
    )
    capture_identity = source_identity.capture_identity(
        capture_schema_version="1",
        capture_profile_id=profile.profile_id,
        capture_profile_version=profile.profile_version,
        pymupdf_version=runtime.pymupdf_version,
        mupdf_version=runtime.mupdf_version,
        python_version=runtime.python_version,
        configuration=profile.capture_identity_configuration(),
    )
    return build_capture_archive(
        capture_identity=capture_identity,
        source_identity=source_identity,
        profile=profile,
        runtime=runtime,
        expected_page_count=1,
        page_outcomes=(CapturePageOutcome(page_index=0, status="captured", extraction_id="page-1"),),
        evidence=evidence,
        assets=assets,
    )


@pytest.mark.parametrize("profile_version", ("1", "2", "3"))
def test_legacy_profile_identity_configuration_omits_unset_table_attempts(
    profile_version: str,
) -> None:
    profile = _profile().model_copy(update={"profile_version": profile_version})
    expected_configuration = profile.model_dump(mode="json")
    assert expected_configuration["table_attempts"] is None
    expected_configuration.pop("table_attempts")

    assert profile.capture_identity_configuration() == expected_configuration


def test_profile_identity_configuration_keeps_declared_table_attempts() -> None:
    for profile_version, table_attempts in (
        ("3", ("baseline_default",)),
        ("4", ("baseline_default", "lines_layout_disabled")),
    ):
        profile = _profile().model_copy(update={
            "profile_version": profile_version,
            "table_attempts": table_attempts,
        })

        assert profile.capture_identity_configuration() == profile.model_dump(mode="json")


def test_manifest_rejects_capture_identity_not_bound_to_source_and_profile() -> None:
    archive = _archive()
    manifest_data = archive.manifest.model_dump(mode="python")
    manifest_data["capture_identity"] = "b" * 64

    with pytest.raises(ValidationError, match="capture_identity does not match"):
        CaptureManifest.model_validate(manifest_data)


def test_manifest_rejects_runtime_change_without_new_capture_identity() -> None:
    archive = _archive()
    manifest_data = archive.manifest.model_dump(mode="python")
    manifest_data["runtime"]["pymupdf_version"] = "2.2.1"

    with pytest.raises(ValidationError, match="capture_identity does not match"):
        CaptureManifest.model_validate(manifest_data)


def test_archive_write_reload_preserves_evidence_and_verifies_assets(tmp_path) -> None:
    binary = b"image bytes"
    digest = hashlib.sha256(binary).hexdigest()
    reference = CaptureAssetReference(
        sha256=digest,
        relative_path=f"assets/{digest}",
        byte_size=len(binary),
        media_type="image/png",
    )
    archive = _archive(assets=(CaptureArchiveAsset(reference=reference, payload=binary),))
    destination = tmp_path / "capture"

    published_path = archive.write(destination)
    loaded = load_capture_archive(published_path)

    assert published_path == destination
    assert published_path.is_dir()
    assert loaded.manifest == archive.manifest
    assert loaded.evidence == archive.evidence
    assert loaded.assets[0].payload == binary
    assert loaded.manifest_id == archive.manifest_id


def test_archive_is_immutable_and_never_overwrites_existing_destination(tmp_path) -> None:
    archive = _archive()
    destination = tmp_path / "capture"
    archive.write(destination)

    with pytest.raises(FileExistsError):
        archive.write(destination)

    assert load_capture_archive(destination).manifest_id == archive.manifest_id


def test_archive_rejects_tampered_evidence_and_asset_bytes(tmp_path) -> None:
    archive = _archive()
    destination = tmp_path / "capture"
    archive.write(destination)
    (destination / "evidence.json").write_text('{"mapper_input":{} }', encoding="utf-8")

    with pytest.raises(ValueError, match="evidence digest"):
        load_capture_archive(destination)


def test_archive_rejects_tampered_asset_bytes_after_reload(tmp_path) -> None:
    binary = b"original image bytes"
    digest = hashlib.sha256(binary).hexdigest()
    reference = CaptureAssetReference(
        sha256=digest,
        relative_path=f"assets/{digest}",
        byte_size=len(binary),
        media_type="image/png",
    )
    archive = _archive(assets=(CaptureArchiveAsset(reference=reference, payload=binary),))
    destination = tmp_path / "capture-with-image"
    archive.write(destination)

    asset_path = destination / reference.relative_path
    destination.chmod(0o700)
    (destination / "assets").chmod(0o700)
    asset_path.chmod(0o600)
    asset_path.write_bytes(b"tampered image bytes")

    with pytest.raises(ValueError, match="asset digest"):
        load_capture_archive(destination)


def test_archive_deduplicates_identical_asset_payloads() -> None:
    binary = b"deduplicated"
    digest = hashlib.sha256(binary).hexdigest()
    reference = CaptureAssetReference(
        sha256=digest,
        relative_path=f"assets/{digest}",
        byte_size=len(binary),
        media_type="image/png",
    )
    asset = CaptureArchiveAsset(reference=reference, payload=binary)
    archive = _archive(assets=(asset, asset))
    assert len(archive.assets) == 1
    assert len(archive.manifest.asset_references) == 1


def test_archive_rejects_asset_path_traversal() -> None:
    digest = "a" * 64
    with pytest.raises(ValidationError):
        CaptureAssetReference(
            sha256=digest,
            relative_path=f"assets/../{digest}",
            byte_size=1,
        )

def test_archive_lock_is_removed_when_temporary_directory_creation_fails(tmp_path, monkeypatch) -> None:
    import learning_platform.pipeline.v1.capture.archive as archive_module

    archive = _archive()
    destination = tmp_path / "capture"
    real_mkdtemp = archive_module.tempfile.mkdtemp

    def fail_mkdtemp(*args, **kwargs):
        raise OSError("simulated temp directory creation failure")

    monkeypatch.setattr(archive_module.tempfile, "mkdtemp", fail_mkdtemp)
    with pytest.raises(OSError, match="simulated temp directory"):
        archive.write(destination)

    lock = tmp_path / ".capture.lock"
    assert not lock.exists()
    assert not destination.exists()
    monkeypatch.setattr(archive_module.tempfile, "mkdtemp", real_mkdtemp)


def test_archive_reports_rollback_failure_instead_of_suppressing_it(tmp_path, monkeypatch) -> None:
    import learning_platform.pipeline.v1.capture.archive as archive_module

    archive = _archive()
    destination = tmp_path / "capture"
    real_write_file = archive_module._write_file
    real_rmtree = archive_module.shutil.rmtree

    def fail_evidence_write(path, payload):
        if path.name == "evidence.json":
            raise OSError("simulated evidence write failure")
        return real_write_file(path, payload)

    def fail_cleanup(path, *args, **kwargs):
        raise OSError("simulated rollback failure")

    monkeypatch.setattr(archive_module, "_write_file", fail_evidence_write)
    monkeypatch.setattr(archive_module.shutil, "rmtree", fail_cleanup)
    with pytest.raises(RuntimeError, match="archive rollback incomplete"):
        archive.write(destination)

    assert not destination.exists()
    assert not (tmp_path / ".capture.lock").exists()
    assert list(tmp_path.glob(".capture-*"))
    # Explicitly remove the deliberately stranded fixture so the test leaves no debris.
    monkeypatch.setattr(archive_module.shutil, "rmtree", real_rmtree)
    for path in tmp_path.glob(".capture-*"):
        if path.is_dir():
            for root, directories, files in os.walk(path):
                os.chmod(root, 0o700)
                for filename in files:
                    os.chmod(Path(root) / filename, 0o600)
            real_rmtree(path)
    (tmp_path / ".capture.lock").unlink(missing_ok=True)
