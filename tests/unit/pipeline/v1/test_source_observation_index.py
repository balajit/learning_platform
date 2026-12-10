"""Behavioral tests for archive-derived source observation identity and resolution."""

from __future__ import annotations

import hashlib

import pytest

from learning_platform.models.v1.document import SourceAddress
from learning_platform.pipeline.v1.admission import ProcessingLimits, SourceIdentity
from learning_platform.pipeline.v1.capture.archive import (
    CaptureArchive,
    CaptureArchiveAsset,
    CaptureAssetReference,
    build_capture_archive,
    load_capture_archive,
)
from learning_platform.pipeline.v1.capture.contracts import (
    CaptureEvidence,
    CapturedFacetOutcome,
    CapturePageOutcome,
    CaptureProfile,
    CaptureRuntime,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationResolver,
    build_source_observation_index,
)

def _address(
    stable_id: str,
    element_type: str,
    *,
    page_number: int | None = 1,
    position: tuple[int, ...] = (),
) -> dict[str, object]:
    return SourceAddress(
        provider="pymupdf",
        document_id="sha256:" + "a" * 64,
        page_number=page_number,
        element_type=element_type,
        native_position=position,
        stable_id=stable_id,
    ).model_dump(mode="json")

def _archive(
    *,
    runtime_version: str = "1.26.0",
    asset_payload: bytes | None = b"shared-image",
    empty_collections: bool = False,
    omit_page_facet: str | None = None,
    conflicting_source_identity: bool = False,
    reverse_mapping_order: bool = False,
) -> CaptureArchive:
    source_sha = "a" * 64
    document_id = f"sha256:{source_sha}"
    page_address = _address("page-1", "page")
    block_address = _address("block-0", "text_block", position=(0,))
    span_address = _address("span-0-0-0", "text_span", position=(0, 0, 0))
    resource_address = _address("resource-0", "image_resource", position=(0,))
    occurrence_address = _address("occurrence-0", "image_occurrence", position=(0,))
    metadata_address = _address("document-metadata", "document_metadata", page_number=None)

    if conflicting_source_identity:
        duplicate = dict(block_address)
        duplicate["element_type"] = "drawing"
        duplicate["native_position"] = [1]
    else:
        duplicate = None

    binary = asset_payload
    asset = None
    asset_reference = None
    if binary is not None:
        digest = hashlib.sha256(binary).hexdigest()
        asset_reference = CaptureAssetReference(
            sha256=digest,
            relative_path=f"assets/{digest}",
            byte_size=len(binary),
            media_type="image/png",
        )
        asset = CaptureArchiveAsset(reference=asset_reference, payload=binary)

    native_objects = [
        {
            "kind": "image_resource",
            "page_number": 1,
            "source_address": resource_address,
            "bounds": None,
            "payload": {"asset_sha256": asset_reference.sha256 if asset_reference else None},
            "disposition": "retained_as_source_observation",
        },
        {
            "kind": "image_occurrence",
            "page_number": 1,
            "source_address": occurrence_address,
            "bounds": None,
            "payload": {"asset_sha256": asset_reference.sha256 if asset_reference else None},
            "disposition": "retained_as_source_observation",
        },
    ]
    if reverse_mapping_order:
        native_objects = [dict(reversed(list(item.items()))) for item in native_objects]

    page_source_elements = [block_address, span_address, resource_address, occurrence_address]
    if duplicate is not None:
        page_source_elements.append(duplicate)
    page = {
        "page_number": 1,
        "geometry": {
            "width": 300,
            "height": 400,
            "rotation": 0,
            "coordinate_space": "mupdf-top-left-y-down",
        },
        "source_address": page_address,
        "source_elements": page_source_elements,
        "text_blocks": [{
            "source_address": block_address,
            "bounds": [0, 0, 20, 10],
            "coordinate_space": "mupdf-top-left-y-down-unrotated",
            "spans": [{
                "source_address": span_address,
                "text": "source text",
                "bounds": [0, 0, 20, 10],
                "coordinate_space": "mupdf-top-left-y-down-unrotated",
                "style": {},
            }],
            "line_geometry": [],
            "native_block_type": 0,
        }],
        "native_objects": native_objects,
        "outcome": "captured",
    }
    mapper_input = {
        "contract_version": "1.0",
        "document_id": document_id,
        "source": "fixture.pdf",
        "source_sha256": source_sha,
        "archive_id": "",
        "manifest_id": "",
        "source_size": 12,
        "page_outcomes": [{
            "page_number": 1,
            "status": "captured",
            "extraction_id": "page-1",
            "reason": None,
        }],
        "capture_status": "complete",
        "mapper_profile": "test-profile",
        "metadata": {},
        "expected_page_count": 1,
        "pages": [page],
        "document_native_objects": [{
            "kind": "document_metadata",
            "page_number": None,
            "source_address": metadata_address,
            "bounds": None,
            "payload": {},
            "disposition": "retained_as_source_observation",
        }],
        "diagnostics": [],
    }
    if reverse_mapping_order:
        mapper_input = dict(reversed(list(mapper_input.items())))

    page_facets = [
        {"facet": "geometry", "status": "observed"},
        {"facet": "text", "status": "observed"},
        {"facet": "images", "status": "observed"},
        {"facet": "drawings", "status": "checked_absent"},
        {"facet": "links", "status": "checked_absent"},
        {"facet": "annotations", "status": "checked_absent"},
        {"facet": "widgets", "status": "checked_absent"},
        {
            "facet": "texttrace",
            "status": "checked_absent" if empty_collections else "observed",
        },
        {
            "facet": "bboxlog",
            "status": "checked_absent" if empty_collections else "observed",
        },
    ]
    if omit_page_facet is not None:
        page_facets = [item for item in page_facets if item["facet"] != omit_page_facet]
    page_observation = {
        "page_outcome": {
            "page_index": 0,
            "status": "captured",
            "extraction_id": "page-1",
            "reason": None,
        },
        "facets": page_facets,
        "text_rawdict": {
            "blocks": [{
                "type": 0,
                "lines": [{
                    "spans": [{"text": "source text", "chars": [{"c": "s"}]}],
                }],
            }],
        },
        "texttrace": [] if empty_collections else [{"type": "fill"}],
        "bboxlog": [] if empty_collections else [["fill-text", [0, 0, 20, 10]]],
    }
    document_observations = ({
        "metadata": {},
        "navigation": {
            "outline": [],
            "page_labels": [] if empty_collections else [{"startpage": 0, "prefix": "A"}],
        },
    },)
    document_facets = (
        CapturedFacetOutcome(facet="metadata", status="checked_absent"),
        CapturedFacetOutcome(facet="navigation", status="checked_absent"),
        CapturedFacetOutcome(
            facet="page_labels",
            status="checked_absent" if empty_collections else "observed",
        ),
    )
    evidence = CaptureEvidence(
        mapper_input=mapper_input,
        document_observations=document_observations,
        page_observations=(page_observation,),
        asset_references=(
            (asset_reference.model_dump(mode="json"),) if asset_reference else ()
        ),
        document_facets=document_facets,
    )
    profile = CaptureProfile(
        profile_id="test-profile",
        profile_version="1",
        api_calls=("get_text:rawdict",),
        required_facets=("geometry", "text"),
        optional_facets=(
            "metadata", "navigation", "page_labels", "images", "drawings",
            "links", "annotations", "widgets", "texttrace", "bboxlog",
        ),
        unsupported_facets=("ocr",),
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
    runtime = CaptureRuntime(
        python_version="3.12.0",
        pymupdf_version=runtime_version,
        mupdf_version=runtime_version,
    )
    source_identity = SourceIdentity(sha256=source_sha, size_bytes=12)
    capture_identity = source_identity.capture_identity(
        capture_schema_version="1",
        capture_profile_id=profile.profile_id,
        capture_profile_version=profile.profile_version,
        pymupdf_version=runtime.pymupdf_version,
        mupdf_version=runtime.mupdf_version,
        python_version=runtime.python_version,
        configuration=profile.model_dump(mode="json"),
    )
    return build_capture_archive(
        capture_identity=capture_identity,
        source_identity=source_identity,
        profile=profile,
        runtime=runtime,
        expected_page_count=1,
        page_outcomes=(
            CapturePageOutcome(page_index=0, status="captured", extraction_id="page-1"),
        ),
        evidence=evidence,
        assets=(asset,) if asset else (),
    )

def test_source_address_identity_resolves_typed_record_and_retained_raw_text() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)
    entry = next(
        item for item in index.entries
        if item.source_address is not None and item.source_address.stable_id == "span-0-0-0"
    )

    resolved = SourceObservationResolver().resolve_entry(archive, index, entry)

    assert len(resolved) == 3
    assert SourceAddress.model_validate(resolved[0]).stable_id == "span-0-0-0"
    assert SourceAddress.model_validate(resolved[1]).stable_id == "span-0-0-0"
    assert resolved[2]["text"] == "source text"
    assert {item.role for item in entry.evidence_locations} == {"identity", "supporting"}

def test_alias_locations_are_one_source_identity_not_duplicate_observations() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)
    block_entries = [
        item for item in index.entries
        if item.source_address is not None and item.source_address.stable_id == "block-0"
    ]

    assert len(block_entries) == 1
    assert len([loc for loc in block_entries[0].evidence_locations if loc.role == "identity"]) == 2

def test_conflicting_duplicate_stable_id_fails_closed() -> None:
    archive = _archive(conflicting_source_identity=True)

    with pytest.raises(ValueError, match="conflicting SourceAddress"):
        build_source_observation_index(archive)

def test_asset_identity_is_archive_wide_while_resource_and_occurrence_remain_distinct() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)
    asset_entries = [item for item in index.entries if item.reference_kind == "asset"]
    image_observations = [
        item for item in index.entries
        if item.source_address is not None
        and item.source_address.element_type in {"image_resource", "image_occurrence"}
    ]

    assert len(asset_entries) == 1
    assert len(image_observations) == 2
    resolved = SourceObservationResolver().resolve_entry(archive, index, asset_entries[0])
    assert b"shared-image" in resolved
    assert {item.role for item in asset_entries[0].evidence_locations} == {"reference", "payload"}

def test_nonempty_raw_facets_have_collection_identity_without_member_identity() -> None:
    archive = _archive(asset_payload=None)
    index = build_source_observation_index(archive)
    collections = {
        (item.scope_kind, item.page_number, item.facet_name): item
        for item in index.entries if item.reference_kind == "facet_collection"
    }

    assert set(collections) == {
        ("document", None, "page_labels"),
        ("page", 1, "texttrace"),
        ("page", 1, "bboxlog"),
    }
    for entry in collections.values():
        resolved = SourceObservationResolver().resolve_entry(archive, index, entry)
        assert len(resolved[0]) > 0

def test_empty_successful_collections_are_checked_absent_not_indexed() -> None:
    archive = _archive(asset_payload=None, empty_collections=True)
    index = build_source_observation_index(archive)

    assert not any(item.reference_kind == "facet_collection" for item in index.entries)
    statuses = {
        (item.scope_kind, item.page_number, item.facet_name): item.status
        for item in index.coverage
    }
    assert statuses[("document", None, "page_labels")] == "checked_absent"
    assert statuses[("page", 1, "texttrace")] == "checked_absent"
    assert statuses[("page", 1, "bboxlog")] == "checked_absent"

def test_missing_facet_outcome_remains_a_finding_not_checked_absent() -> None:
    archive = _archive(asset_payload=None, omit_page_facet="drawings")
    index = build_source_observation_index(archive)
    coverage = next(
        item for item in index.coverage
        if item.scope_kind == "page" and item.page_number == 1 and item.facet_name == "drawings"
    )

    assert coverage.status is None
    assert any(
        item.code == "missing_facet_outcome" and item.facet_name == "drawings"
        for item in index.findings
    )

def test_index_digest_is_stable_under_mapping_key_order() -> None:
    first = build_source_observation_index(_archive(reverse_mapping_order=False))
    second = build_source_observation_index(_archive(reverse_mapping_order=True))

    assert first.index_sha256 == second.index_sha256
    assert first.model_dump(mode="json") == second.model_dump(mode="json")

def test_resolver_rejects_a_dangling_source_location() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)
    entry = next(
        item for item in index.entries
        if item.source_address is not None and item.source_address.stable_id == "block-0"
    )
    broken = entry.model_copy(update={
        "evidence_locations": (
            entry.evidence_locations[0].model_copy(update={"path": "/pages/99/source_address"}),
        ),
    })

    with pytest.raises(ValueError, match="does not resolve"):
        SourceObservationResolver()._resolve_entry_verified(archive, broken)

def test_source_stable_ids_are_archive_scoped() -> None:
    first_archive = _archive()
    second_archive = _archive(runtime_version="1.26.1")
    first = build_source_observation_index(first_archive)
    second = build_source_observation_index(second_archive)
    first_entry = next(
        item for item in first.entries
        if item.source_address is not None and item.source_address.stable_id == "block-0"
    )
    second_entry = next(
        item for item in second.entries
        if item.source_address is not None and item.source_address.stable_id == "block-0"
    )

    assert first.archive_id != second.archive_id
    assert first_entry.identity_key == second_entry.identity_key
    with pytest.raises(ValueError, match="different archive"):
        SourceObservationResolver().resolve_entry(first_archive, second, second_entry)

def test_profile_level_unsupported_facet_is_visible_without_page_rows() -> None:
    index = build_source_observation_index(_archive(asset_payload=None))
    ocr = next(item for item in index.coverage if item.facet_name == "ocr")

    assert ocr.scope_kind == "document"
    assert ocr.profile_policy == "unsupported"
    assert ocr.status == "unsupported"

def test_index_builds_from_reloaded_sealed_archive(tmp_path) -> None:
    archive = _archive()
    archive_path = archive.write(tmp_path / "sealed-capture")
    reloaded = load_capture_archive(archive_path)

    index = build_source_observation_index(reloaded)

    assert index.archive_id == reloaded.archive_id
    assert index.entries
    assert any(item.source_address is not None for item in index.entries)
    SourceObservationResolver().verify_index(reloaded, index)

def test_document_metadata_source_resolves_its_raw_document_fact_alias() -> None:
    archive = _archive(asset_payload=None)
    index = build_source_observation_index(archive)
    entry = next(
        item for item in index.entries
        if item.source_address is not None
        and item.source_address.element_type == "document_metadata"
    )

    resolved = SourceObservationResolver().resolve_entry(archive, index, entry)

    assert len(resolved) == 2
    assert {} in resolved
    assert any(
        isinstance(value, dict)
        and value.get("stable_id") == entry.source_address.stable_id
        for value in resolved
    )
    assert {item.role for item in entry.evidence_locations} == {
        "identity",
        "supporting",
    }



def test_resolver_rejects_index_mutation_without_a_matching_digest() -> None:
    archive = _archive(asset_payload=None)
    index = build_source_observation_index(archive)
    tampered = index.model_copy(update={"archive_id": "b" * 64})

    with pytest.raises(ValueError, match="digest does not match"):
        SourceObservationResolver().verify_index(archive, tampered)
