"""Behavioral tests for archive-derived source observation identity and resolution."""

from __future__ import annotations

import hashlib
import json
import random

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
    CapturedFacetOutcome,
    CaptureEvidence,
    CapturePageOutcome,
    CaptureProfile,
    CaptureRuntime,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationResolver,
    build_source_observation_index,
    reconcile_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    PdfMapperPmpToCdMapper,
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
    page_status_overrides: dict[str, str] | None = None,
    image_occurrence_count: int = 1,
    profile_version: str = "1",
) -> CaptureArchive:
    source_sha = "a" * 64
    document_id = f"sha256:{source_sha}"
    page_address = _address("page-1", "page")
    block_address = _address("block-0", "text_block", position=(0,))
    span_address = _address("span-0-0-0", "text_span", position=(0, 0, 0))
    resource_address = _address("resource-0", "image_resource", position=(0,))
    occurrence_addresses = [
        _address(
            f"occurrence-{index}", "image_occurrence", position=(index,)
        )
        for index in range(image_occurrence_count)
    ]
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
        *[
            {
                "kind": "image_occurrence",
                "page_number": 1,
                "source_address": address,
                "bounds": None,
                "payload": {
                    "asset_sha256": asset_reference.sha256 if asset_reference else None
                },
                "disposition": "retained_as_source_observation",
            }
            for address in occurrence_addresses
        ],
    ]
    if reverse_mapping_order:
        native_objects = [dict(reversed(list(item.items()))) for item in native_objects]

    page_source_elements = [
        block_address, span_address, resource_address, *occurrence_addresses
    ]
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
    if page_status_overrides:
        for facet_outcome in page_facets:
            override = page_status_overrides.get(str(facet_outcome["facet"]))
            if override is not None:
                facet_outcome["status"] = override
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
    legacy_native_profile = profile_version in {"4", "5"}
    if legacy_native_profile:
        # Profile-v4/v5 archives predate extended drawing and layered bboxlog capture.
        page_facets.append({"facet": "tables", "status": "checked_absent"})
        page_observation["tables"] = {"attempts": []}
        document_observations = ({**document_observations[0], "layout_lists": []},)
        document_facets = (*document_facets, CapturedFacetOutcome(
            facet="layout_lists", status="checked_absent"
        ))
    evidence = CaptureEvidence(
        mapper_input=mapper_input,
        document_observations=document_observations,
        page_observations=(page_observation,),
        asset_references=(
            (asset_reference.model_dump(mode="json"),) if asset_reference else ()
        ),
        document_facets=document_facets,
    )
    legacy_api_calls = (
        "Document.metadata",
        "Document.get_toc",
        "Document.get_page_labels",
        "Page.rect",
        "Page.mediabox",
        "Page.cropbox",
        "Page.rotation",
        "Page.get_text(rawdict, sort=False)",
        "Document.to_chunks()" if profile_version == "4" else "Document.to_chunks(use_ocr=False)",
        "Page.get_images(full=True)",
        "Document.extract_image(xref)",
        "Page.get_drawings",
        "Page.get_links",
        "Page.annots",
        "Page.widgets",
        "Page.get_texttrace",
        "Page.get_bboxlog",
        "Page.find_tables() [attempts: baseline_default]",
    )
    profile = CaptureProfile(
        profile_id="pymupdf-native" if legacy_native_profile else "test-profile",
        profile_version=profile_version,
        api_calls=legacy_api_calls if legacy_native_profile else ("get_text:rawdict",),
        text_flags=(
            ("TEXT_PRESERVE_WHITESPACE", "TEXT_PRESERVE_LIGATURES", "TEXT_PRESERVE_IMAGES")
            if legacy_native_profile else ()
        ),
        table_attempts=("baseline_default",) if legacy_native_profile else None,
        required_facets=("geometry", "text"),
        optional_facets=(
            "metadata", "navigation", "page_labels", "images", "drawings",
            "links", "annotations", "widgets", "texttrace", "bboxlog",
            *(("layout_lists", "tables") if legacy_native_profile else ()),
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
        configuration=profile.capture_identity_configuration(),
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

def _archive_with_mapper_input(
    archive: CaptureArchive, mapper_input: dict[str, object]
) -> CaptureArchive:
    evidence = archive.evidence.model_copy(update={"mapper_input": mapper_input})
    return build_capture_archive(
        capture_identity=archive.manifest.capture_identity,
        source_identity=archive.manifest.source_identity,
        profile=archive.manifest.profile,
        runtime=archive.manifest.runtime,
        expected_page_count=archive.manifest.expected_page_count,
        page_outcomes=archive.manifest.page_outcomes,
        evidence=evidence,
        assets=archive.assets,
    )


def _rebuild_archive_with_evidence(
    archive: CaptureArchive, evidence: CaptureEvidence
) -> CaptureArchive:
    return build_capture_archive(
        capture_identity=archive.manifest.capture_identity,
        source_identity=archive.manifest.source_identity,
        profile=archive.manifest.profile,
        runtime=archive.manifest.runtime,
        expected_page_count=archive.manifest.expected_page_count,
        page_outcomes=archive.manifest.page_outcomes,
        evidence=evidence,
        assets=archive.assets,
    )


@pytest.mark.parametrize("invalid_page_index", [0.0, True, "0"])
def test_page_envelope_rejects_non_integer_physical_page_index(
    invalid_page_index: object,
) -> None:
    archive = _archive(asset_payload=None)
    page_observation = json.loads(
        json.dumps(archive.evidence.page_observations[0])
    )
    page_observation["page_outcome"]["page_index"] = invalid_page_index
    evidence = archive.evidence.model_copy(
        update={"page_observations": (page_observation,)}
    )

    with pytest.raises(
        ValueError,
        match="page observation envelope has an invalid physical page index",
    ):
        build_source_observation_index(_rebuild_archive_with_evidence(archive, evidence))


@pytest.mark.parametrize("document_observations", [(), ({"metadata": {}}, {"metadata": {}})])
def test_document_observation_record_cardinality_is_exact(
    document_observations: tuple[dict[str, object], ...],
) -> None:
    archive = _archive(asset_payload=None)
    evidence = archive.evidence.model_copy(
        update={"document_observations": document_observations}
    )

    with pytest.raises(
        ValueError,
        match="exactly one document observation record",
    ):
        build_source_observation_index(_rebuild_archive_with_evidence(archive, evidence))


def test_page_facet_outcome_rejects_non_mapping_entry() -> None:
    archive = _archive(asset_payload=None)
    page_observation = json.loads(
        json.dumps(archive.evidence.page_observations[0])
    )
    page_observation["facets"][0] = "text"
    evidence = archive.evidence.model_copy(
        update={"page_observations": (page_observation,)}
    )

    with pytest.raises(
        ValueError,
        match="page 1 facet outcome at index 0 is not a mapping",
    ):
        build_source_observation_index(_rebuild_archive_with_evidence(archive, evidence))


def _permute_nested_mapping_keys(value: object, rng: random.Random) -> object:
    if isinstance(value, dict):
        pairs = list(value.items())
        rng.shuffle(pairs)
        return {
            key: _permute_nested_mapping_keys(child, rng)
            for key, child in pairs
        }
    if isinstance(value, list):
        return [_permute_nested_mapping_keys(child, rng) for child in value]
    if isinstance(value, tuple):
        return tuple(_permute_nested_mapping_keys(child, rng) for child in value)
    return value


def _archive_with_permuted_mapping_keys(
    archive: CaptureArchive, seed: int
) -> CaptureArchive:
    rng = random.Random(seed)
    evidence = archive.evidence.model_copy(update={
        "mapper_input": _permute_nested_mapping_keys(
            archive.evidence.mapper_input, rng
        ),
        "document_observations": _permute_nested_mapping_keys(
            archive.evidence.document_observations, rng
        ),
        "page_observations": _permute_nested_mapping_keys(
            archive.evidence.page_observations, rng
        ),
        "asset_references": _permute_nested_mapping_keys(
            archive.evidence.asset_references, rng
        ),
    })
    return _rebuild_archive_with_evidence(archive, evidence)


def _archive_with_repeated_text_projection(archive: CaptureArchive) -> CaptureArchive:
    mapper_input = json.loads(json.dumps(archive.evidence.mapper_input))
    page = mapper_input["pages"][0]
    repeated_address = _address(
        "span-0-0-1", "text_span", position=(0, 0, 1)
    )
    page["text_blocks"][0]["spans"].append({
        "source_address": repeated_address,
        "text": "source text",
        "bounds": [0, 0, 20, 10],
        "coordinate_space": "mupdf-top-left-y-down-unrotated",
        "style": {},
    })
    page["source_elements"].append(repeated_address)

    page_observations = json.loads(
        json.dumps(archive.evidence.page_observations)
    )
    raw_spans = page_observations[0]["text_rawdict"]["blocks"][0]["lines"][0]["spans"]
    raw_spans.append({
        "text": "source text",
        "chars": [{"c": "s"}, {"c": "o"}, {"c": "u"}, {"c": "r"}, {"c": "c"}, {"c": "e"}],
    })
    evidence = archive.evidence.model_copy(update={
        "mapper_input": mapper_input,
        "page_observations": tuple(page_observations),
    })
    return _rebuild_archive_with_evidence(archive, evidence)


def test_source_address_identity_resolves_typed_record_and_retained_raw_text() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)
    entry = next(
        item for item in index.entries
        if item.source_address is not None and item.source_address.stable_id == "span-0-0-0"
    )

    resolved = SourceObservationResolver().resolve_entry(archive, index, entry)

    typed_records = [
        value for value in resolved
        if isinstance(value, dict) and "source_address" in value
    ]
    address_aliases = [
        value for value in resolved
        if isinstance(value, dict) and value.get("stable_id") == "span-0-0-0"
    ]
    raw_span = next(
        value for value in resolved
        if isinstance(value, dict) and value.get("chars")
    )
    assert len(resolved) == 3
    assert len(typed_records) == 1
    assert SourceAddress.model_validate(typed_records[0]["source_address"]) == entry.source_address
    assert len(address_aliases) == 1
    assert raw_span["text"] == "source text"
    assert {item.role for item in entry.evidence_locations} == {
        "identity",
        "reference",
        "supporting",
    }

def test_alias_locations_are_one_source_identity_not_duplicate_observations() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)
    block_entries = [
        item for item in index.entries
        if item.source_address is not None and item.source_address.stable_id == "block-0"
    ]

    assert len(block_entries) == 1
    assert len([
        loc for loc in block_entries[0].evidence_locations if loc.role == "identity"
    ]) == 1
    assert len([
        loc for loc in block_entries[0].evidence_locations if loc.role == "reference"
    ]) == 1
    assert next(
        loc.path for loc in block_entries[0].evidence_locations if loc.role == "identity"
    ) == "/pages/0/text_blocks/0"
    assert next(
        loc.path for loc in block_entries[0].evidence_locations if loc.role == "reference"
    ) == "/pages/0/source_elements/0"

def test_source_index_uses_physical_page_number_when_earlier_page_failed() -> None:
    archive = _archive(asset_payload=None)
    mapper_input = json.loads(json.dumps(archive.evidence.mapper_input))
    page = mapper_input["pages"][0]
    page["page_number"] = 2

    def move_address(address: dict[str, object]) -> None:
        address["page_number"] = 2

    move_address(page["source_address"])
    for address in page["source_elements"]:
        move_address(address)
    for block in page["text_blocks"]:
        move_address(block["source_address"])
        for span in block["spans"]:
            move_address(span["source_address"])
    for native in page["native_objects"]:
        native["page_number"] = 2
        move_address(native["source_address"])

    mapper_input["expected_page_count"] = 2
    mapper_input["page_outcomes"] = [
        {"page_number": 1, "status": "failed", "extraction_id": None, "reason": "worker failure"},
        {"page_number": 2, "status": "captured", "extraction_id": "page-2", "reason": None},
    ]
    failed_outcome = CapturePageOutcome(
        page_index=0, status="failed", extraction_id=None, reason="worker failure"
    )
    captured_outcome = CapturePageOutcome(
        page_index=1, status="captured", extraction_id="page-2"
    )
    failed_envelope = {
        "page_outcome": failed_outcome.model_dump(mode="json"),
        "facets": [
            {"facet": facet, "status": "capture_failed", "detail": "worker failure"}
            for facet in (
                "geometry", "text", "images", "drawings", "links",
                "annotations", "widgets", "texttrace", "bboxlog",
            )
        ],
    }
    captured_envelope = dict(archive.evidence.page_observations[0])
    captured_envelope["page_outcome"] = captured_outcome.model_dump(mode="json")
    evidence = archive.evidence.model_copy(update={
        "mapper_input": mapper_input,
        "page_observations": (failed_envelope, captured_envelope),
    })
    two_page_archive = build_capture_archive(
        capture_identity=archive.manifest.capture_identity,
        source_identity=archive.manifest.source_identity,
        profile=archive.manifest.profile,
        runtime=archive.manifest.runtime,
        expected_page_count=2,
        page_outcomes=(failed_outcome, captured_outcome),
        evidence=evidence,
        assets=(),
    )

    index = build_source_observation_index(two_page_archive)

    page_entry = next(
        entry for entry in index.entries
        if entry.source_address is not None and entry.source_address.element_type == "page"
    )
    assert page_entry.page_number == 2
    assert next(
        item.status for item in index.coverage
        if item.scope_kind == "page" and item.page_number == 1 and item.facet_name == "text"
    ) == "capture_failed"
    assert next(
        item.status for item in index.coverage
        if item.scope_kind == "page" and item.page_number == 2 and item.facet_name == "text"
    ) == "observed"


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("page_record_out_of_range", "mapper_input contains an invalid physical page number"),
        ("text_block_address", "page scope differs from its owning record"),
        ("text_span_address", "page scope differs from its owning record"),
        ("native_page_number", "page_number differs from its owning scope"),
        ("native_kind", "family differs from its typed record"),
        ("source_element_alias", "source_elements alias does not belong"),
        ("document_native_page_number", "page_number differs from its owning scope"),
    ],
)
def test_source_address_owner_scope_and_family_mismatches_fail_closed(
    mutation: str, message: str
) -> None:
    archive = _archive(asset_payload=None)
    mapper_input = json.loads(json.dumps(archive.evidence.mapper_input))
    page = mapper_input["pages"][0]
    if mutation == "page_record_out_of_range":
        page["page_number"] = 2
    elif mutation == "text_block_address":
        page["text_blocks"][0]["source_address"]["page_number"] = 2
    elif mutation == "text_span_address":
        page["text_blocks"][0]["spans"][0]["source_address"]["page_number"] = 2
    elif mutation == "native_page_number":
        page["native_objects"][0]["page_number"] = 2
    elif mutation == "native_kind":
        page["native_objects"][0]["kind"] = "drawing"
    elif mutation == "source_element_alias":
        page["source_elements"][0]["page_number"] = 2
    else:
        mapper_input["document_native_objects"][0]["page_number"] = 1

    malformed_archive = _archive_with_mapper_input(archive, mapper_input)
    with pytest.raises(ValueError, match=message):
        build_source_observation_index(malformed_archive)


def test_every_source_elements_alias_is_required_and_unique() -> None:
    archive = _archive(asset_payload=None)
    original_mapper_input = json.loads(json.dumps(archive.evidence.mapper_input))
    aliases = original_mapper_input["pages"][0]["source_elements"]
    assert len(aliases) >= 3

    for alias_index in range(len(aliases)):
        missing_input = json.loads(json.dumps(original_mapper_input))
        del missing_input["pages"][0]["source_elements"][alias_index]
        with pytest.raises(
            ValueError,
            match="page source_elements aliases must cover every typed non-page observation",
        ):
            build_source_observation_index(
                _archive_with_mapper_input(archive, missing_input)
            )

        duplicate_input = json.loads(json.dumps(original_mapper_input))
        duplicate = duplicate_input["pages"][0]["source_elements"][alias_index]
        duplicate_input["pages"][0]["source_elements"].append(duplicate)
        with pytest.raises(ValueError, match="duplicate source_elements alias"):
            build_source_observation_index(
                _archive_with_mapper_input(archive, duplicate_input)
            )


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

def test_shared_image_asset_preserves_one_resource_and_many_occurrences(tmp_path) -> None:
    for occurrence_count in (0, 1, 2, 4):
        archive = _archive(image_occurrence_count=occurrence_count)
        reloaded = load_capture_archive(
            archive.write(tmp_path / f"shared-image-family-{occurrence_count}")
        )
        index = build_source_observation_index(reloaded)
        resolved = SourceObservationResolver().resolve_entries(reloaded, index)

        resources = [
            entry for entry in index.entries
            if entry.source_address is not None
            and entry.source_address.element_type == "image_resource"
        ]
        occurrences = [
            entry for entry in index.entries
            if entry.source_address is not None
            and entry.source_address.element_type == "image_occurrence"
        ]
        assets = [entry for entry in index.entries if entry.reference_kind == "asset"]

        assert len(resources) == 1
        assert len(occurrences) == occurrence_count
        assert len({
            entry.source_address.stable_id
            for entry in occurrences
            if entry.source_address is not None
        }) == occurrence_count
        assert len(assets) == 1
        assert assets[0].asset_reference is not None
        asset_digest = assets[0].asset_reference.sha256
        resource_record = next(
            value for value in resolved[resources[0].identity_key]
            if isinstance(value, dict) and value.get("kind") == "image_resource"
        )
        assert resource_record["payload"]["asset_sha256"] == asset_digest
        occurrence_records = [
            next(
                value for value in resolved[entry.identity_key]
                if isinstance(value, dict) and value.get("kind") == "image_occurrence"
            )
            for entry in occurrences
        ]
        assert {
            record["payload"]["asset_sha256"] for record in occurrence_records
        } == ({asset_digest} if occurrence_count else set())
        assert reloaded.assets[0].reference.sha256 == asset_digest
        assert reloaded.assets[0].payload in resolved[assets[0].identity_key]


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


@pytest.mark.parametrize("profile_version", ("4", "5"))
def test_profile_v4_v5_archives_reload_and_remain_p2_resolvable(
    tmp_path, profile_version: str,
) -> None:
    archive = _archive(asset_payload=None, profile_version=profile_version)
    archive_path = archive.write(tmp_path / f"capture-v{profile_version}")
    reloaded = load_capture_archive(archive_path)

    assert reloaded.manifest.profile.profile_version == profile_version
    assert "Page.get_drawings" in reloaded.manifest.profile.api_calls
    assert "Page.get_bboxlog" in reloaded.manifest.profile.api_calls
    assert not any("extended=True" in item for item in reloaded.manifest.profile.api_calls)
    assert not any("layers=True" in item for item in reloaded.manifest.profile.api_calls)
    if profile_version == "4":
        assert "Document.to_chunks()" in reloaded.manifest.profile.api_calls
    else:
        assert "Document.to_chunks(use_ocr=False)" in reloaded.manifest.profile.api_calls

    index = build_source_observation_index(reloaded)
    reconciliation = reconcile_source_observation_index(reloaded, index)
    assert reconciliation.findings == ()
    assert reconciliation.verified_entry_count == len(index.entries)

    bboxlog_entry = next(
        item for item in index.entries
        if item.reference_kind == "facet_collection" and item.facet_name == "bboxlog"
    )
    resolved = SourceObservationResolver().resolve_entry(reloaded, index, bboxlog_entry)
    assert resolved[0] == [["fill-text", [0, 0, 20, 10]]]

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

def test_index_generation_is_invariant_under_generated_nested_mapping_permutations() -> None:
    archive = _archive()
    expected = build_source_observation_index(archive)
    expected_evidence_digest = archive.manifest.evidence_sha256

    for seed in range(64):
        permuted_archive = _archive_with_permuted_mapping_keys(archive, seed)
        actual = build_source_observation_index(permuted_archive)

        assert permuted_archive.archive_id == archive.archive_id
        assert permuted_archive.manifest.evidence_sha256 == expected_evidence_digest
        assert actual.index_sha256 == expected.index_sha256
        assert actual.model_dump(mode="json") == expected.model_dump(mode="json")


def test_resolver_rejects_a_dangling_source_location() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)
    entry = next(
        item for item in index.entries
        if item.source_address is not None and item.source_address.stable_id == "block-0"
    )
    identity_location = next(
        location for location in entry.evidence_locations if location.role == "identity"
    )
    broken = entry.model_copy(update={
        "evidence_locations": (
            identity_location.model_copy(update={"path": "/pages/99"}),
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

def test_capture_inventory_mapping_report_and_page_progress_remain_distinct() -> None:
    archive = _archive_with_repeated_text_projection(_archive())
    index = build_source_observation_index(archive)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(archive)
    mapped = PdfMapperPmpToCdMapper().map_document(mapper_input)

    indexed_sources = {
        entry.source_address.stable_id: entry
        for entry in index.entries
        if entry.source_address is not None
    }
    mapping_by_source = {
        item.source_reference_id: item
        for item in mapped.mapping_report.observations
    }
    assert set(mapping_by_source) == set(indexed_sources)

    raw_block = archive.evidence.page_observations[0]["text_rawdict"]["blocks"][0]
    raw_lines = raw_block["lines"]
    raw_spans = [
        span for line in raw_lines for span in line["spans"]
    ]
    assert len(raw_spans) == 2
    assert all(span["chars"] for span in raw_spans)

    text_span_ids = {
        stable_id for stable_id, entry in indexed_sources.items()
        if entry.family == "text_span"
    }
    assert text_span_ids == {"span-0-0-0", "span-0-0-1"}
    assert indexed_sources["block-0"].family == "text_block"
    assert not any(
        entry.family in {"text_line", "text_character", "text_word"}
        for entry in index.entries
    )

    page_progress_ids = {
        item.source_id for item in mapped.document.page_element_inventory[0].elements
    }
    captured_page_aliases = {
        SourceAddress.model_validate(item).stable_id
        for item in archive.evidence.mapper_input["pages"][0]["source_elements"]
    }
    assert page_progress_ids == captured_page_aliases
    assert page_progress_ids.issubset(set(indexed_sources))
    assert "document-metadata" not in page_progress_ids

    for stable_id in {"block-0", "span-0-0-0", "span-0-0-1"}:
        mapping = mapping_by_source[stable_id]
        assert mapping.disposition == "unsupported_by_mapping_contract"
        assert mapping.canonical_target_ids == ()
    page_mapping = mapping_by_source["page-1"]
    metadata_mapping = mapping_by_source["document-metadata"]
    assert page_mapping.disposition == "mapped"
    assert len(page_mapping.canonical_target_ids) == 1
    assert metadata_mapping.disposition == "mapped"
    assert len(metadata_mapping.canonical_target_ids) == 1

    # Raw collection and asset observations belong to the capture inventory,
    # not to the mapper's source-to-CanonicalDocument fidelity report.
    assert any(entry.reference_kind == "facet_collection" for entry in index.entries)
    assert any(entry.reference_kind == "asset" for entry in index.entries)
    assert len(index.entries) > len(mapped.mapping_report.observations)
    assert mapped.document.nodes == []


def test_index_builds_from_reloaded_sealed_archive(tmp_path) -> None:
    archive = _archive()
    archive_path = archive.write(tmp_path / "sealed-capture")
    reloaded = load_capture_archive(archive_path)

    index = build_source_observation_index(reloaded)

    assert index.archive_id == reloaded.archive_id
    assert index.entries
    assert any(item.source_address is not None for item in index.entries)
    resolved = SourceObservationResolver().resolve_entries(reloaded, index)
    assert set(resolved) == {entry.identity_key for entry in index.entries}
    for entry in index.entries:
        values = resolved[entry.identity_key]
        assert values
        if entry.reference_kind == "source_address":
            typed_records = [
                value for value in values
                if isinstance(value, dict) and "source_address" in value
            ]
            assert len(typed_records) == 1
            assert SourceAddress.model_validate(
                typed_records[0]["source_address"]
            ) == entry.source_address
        elif entry.reference_kind == "asset":
            assert entry.asset_reference is not None
            assert entry.asset_reference.sha256 in {
                asset.reference.sha256 for asset in reloaded.assets
            }
            assert reloaded.assets[0].payload in values
        else:
            assert isinstance(values[0], list) and values[0]

def test_resolve_entries_resolves_complete_inventory_with_archive_evidence() -> None:
    archive = _archive()
    index = build_source_observation_index(archive)

    resolved = SourceObservationResolver().resolve_entries(archive, index)

    assert set(resolved) == {entry.identity_key for entry in index.entries}
    metadata_entry = next(
        entry for entry in index.entries
        if entry.source_address is not None
        and entry.source_address.element_type == "document_metadata"
    )
    metadata_values = resolved[metadata_entry.identity_key]
    assert {} in metadata_values
    assert any(
        isinstance(value, dict)
        and value.get("kind") == "document_metadata"
        and value.get("payload") == {}
        for value in metadata_values
    )
    asset_entry = next(
        entry for entry in index.entries if entry.reference_kind == "asset"
    )
    assert archive.assets[0].payload in resolved[asset_entry.identity_key]
    span_entry = next(
        entry for entry in index.entries
        if entry.source_address is not None
        and entry.source_address.element_type == "text_span"
    )
    assert any(
        isinstance(value, dict) and value.get("text") == "source text"
        for value in resolved[span_entry.identity_key]
    )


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
    typed_record = next(
        value for value in resolved
        if isinstance(value, dict) and value.get("kind") == "document_metadata"
    )
    assert typed_record["payload"] == {}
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


def _rehash_index(index, *, entries=None, findings=None):
    selected_entries = index.entries if entries is None else entries
    payload = {
        "archive_id": index.archive_id,
        "entries": [
            item.model_dump(mode="json")
            for item in sorted(selected_entries, key=lambda item: item.identity_key)
        ],
        "coverage": [
            item.model_dump(mode="json")
            for item in sorted(
                index.coverage,
                key=lambda item: (item.scope_kind, item.page_number or 0, item.facet_name),
            )
        ],
    }
    digest = hashlib.sha256(
        json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    updates = {"entries": selected_entries, "index_sha256": digest}
    if findings is not None:
        updates["findings"] = findings
    return index.model_copy(update=updates)


def test_resolver_rejects_a_self_consistent_but_incomplete_index() -> None:
    archive = _archive(asset_payload=None)
    index = build_source_observation_index(archive)
    incomplete = _rehash_index(index, entries=index.entries[:-1])

    with pytest.raises(ValueError, match="complete archive-derived inventory"):
        SourceObservationResolver().verify_index(archive, incomplete)


def test_resolver_checks_findings_even_though_the_frozen_digest_excludes_them() -> None:
    archive = _archive(asset_payload=None, omit_page_facet="drawings")
    index = build_source_observation_index(archive)
    assert index.findings

    tampered = _rehash_index(index, findings=())

    with pytest.raises(ValueError, match="complete archive-derived inventory"):
        SourceObservationResolver().verify_index(archive, tampered)


def test_conflicting_duplicate_asset_identity_is_rejected_in_either_order() -> None:
    archive = _archive()
    valid_asset = archive.assets[0]
    conflicting_reference = CaptureAssetReference(
        sha256=valid_asset.reference.sha256,
        relative_path=valid_asset.reference.relative_path,
        byte_size=valid_asset.reference.byte_size,
        media_type="image/jpeg",
    )
    conflicting_asset = CaptureArchiveAsset(
        reference=conflicting_reference,
        payload=valid_asset.payload,
    )

    for assets in (
        (conflicting_asset, valid_asset),
        (valid_asset, conflicting_asset),
    ):
        duplicate_archive = CaptureArchive(
            manifest=archive.manifest,
            evidence=archive.evidence,
            assets=assets,
        )
        with pytest.raises(ValueError, match="duplicate asset payload identities"):
            duplicate_archive.verify()
        with pytest.raises(ValueError, match="duplicate archive asset identity"):
            build_source_observation_index(duplicate_archive)


def test_inventory_reconciliation_result_reports_verified_index_and_coverage() -> None:
    archive = _archive(asset_payload=None, omit_page_facet="drawings")
    index = build_source_observation_index(archive)

    result = reconcile_source_observation_index(archive, index)

    assert result.archive_id == archive.archive_id
    assert result.index_sha256 == index.index_sha256
    assert result.identity_resolution == "verified"
    assert result.verified_entry_count == len(index.entries)
    assert result.coverage == index.coverage
    assert result.findings == index.findings


def test_profile_coverage_preserves_all_eight_p1_facet_statuses() -> None:
    archive = _archive(
        asset_payload=None,
        empty_collections=True,
        page_status_overrides={
            "images": "partial",
            "drawings": "unavailable",
            "links": "checked_absent",
            "annotations": "not_applicable",
            "widgets": "not_checked",
            "texttrace": "capture_failed",
        },
    )

    index = build_source_observation_index(archive)
    statuses = {item.status for item in index.coverage}

    assert statuses == {
        "observed",
        "checked_absent",
        "partial",
        "capture_failed",
        "unsupported",
        "unavailable",
        "not_applicable",
        "not_checked",
    }


def test_failed_page_remains_failed_coverage_not_zero_observations() -> None:
    archive = _archive(asset_payload=None)
    failed_outcome = CapturePageOutcome(
        page_index=0,
        status="failed",
        extraction_id=None,
        reason="worker failure",
    )
    mapper_input = dict(archive.evidence.mapper_input)
    mapper_input["pages"] = []
    mapper_input["page_outcomes"] = [{
        "page_number": 1,
        "status": "failed",
        "extraction_id": None,
        "reason": "worker failure",
    }]
    page_envelope = dict(archive.evidence.page_observations[0])
    page_envelope["page_outcome"] = failed_outcome.model_dump(mode="json")
    page_envelope["facets"] = [
        {"facet": facet, "status": "capture_failed", "detail": "worker failure"}
        for facet in (
            "geometry",
            "text",
            "images",
            "drawings",
            "links",
            "annotations",
            "widgets",
            "texttrace",
            "bboxlog",
        )
    ]
    for raw_collection in ("text_rawdict", "texttrace", "bboxlog"):
        page_envelope.pop(raw_collection, None)
    evidence = archive.evidence.model_copy(update={
        "mapper_input": mapper_input,
        "page_observations": (page_envelope,),
    })
    failed_archive = build_capture_archive(
        capture_identity=archive.manifest.capture_identity,
        source_identity=archive.manifest.source_identity,
        profile=archive.manifest.profile,
        runtime=archive.manifest.runtime,
        expected_page_count=1,
        page_outcomes=(failed_outcome,),
        evidence=evidence,
        assets=(),
    )

    index = build_source_observation_index(failed_archive)
    page_coverage = {
        item.facet_name: item.status
        for item in index.coverage
        if item.scope_kind == "page" and item.page_number == 1
    }

    assert page_coverage == {
        "geometry": "capture_failed",
        "text": "capture_failed",
        "images": "capture_failed",
        "drawings": "capture_failed",
        "links": "capture_failed",
        "annotations": "capture_failed",
        "widgets": "capture_failed",
        "texttrace": "capture_failed",
        "bboxlog": "capture_failed",
    }
    assert not any(
        item.scope_kind == "page" and item.reference_kind == "source_address"
        for item in index.entries
    )
    assert not any(
        item.scope_kind == "page" and item.reference_kind == "facet_collection"
        for item in index.entries
    )


def test_missing_source_elements_alias_for_typed_page_record_is_rejected() -> None:
    archive = _archive(asset_payload=None)
    mapper_input = dict(archive.evidence.mapper_input)
    page = dict(mapper_input["pages"][0])
    page["source_elements"] = page["source_elements"][1:]
    mapper_input["pages"] = [page]
    evidence = archive.evidence.model_copy(update={"mapper_input": mapper_input})
    incomplete_archive = build_capture_archive(
        capture_identity=archive.manifest.capture_identity,
        source_identity=archive.manifest.source_identity,
        profile=archive.manifest.profile,
        runtime=archive.manifest.runtime,
        expected_page_count=archive.manifest.expected_page_count,
        page_outcomes=archive.manifest.page_outcomes,
        evidence=evidence,
        assets=archive.assets,
    )

    with pytest.raises(ValueError, match="source_elements aliases must cover"):
        build_source_observation_index(incomplete_archive)


def test_source_address_like_metadata_is_not_promoted_to_typed_observation() -> None:
    archive = _archive(asset_payload=None)
    mapper_input = dict(archive.evidence.mapper_input)
    mapper_input["metadata"] = {
        "source_address": _address("metadata-spoof", "annotation"),
    }
    evidence = archive.evidence.model_copy(update={"mapper_input": mapper_input})
    archive_with_metadata = build_capture_archive(
        capture_identity=archive.manifest.capture_identity,
        source_identity=archive.manifest.source_identity,
        profile=archive.manifest.profile,
        runtime=archive.manifest.runtime,
        expected_page_count=archive.manifest.expected_page_count,
        page_outcomes=archive.manifest.page_outcomes,
        evidence=evidence,
        assets=archive.assets,
    )

    index = build_source_observation_index(archive_with_metadata)

    assert not any(
        item.source_address is not None
        and item.source_address.stable_id == "metadata-spoof"
        for item in index.entries
    )


def test_nonempty_raw_facet_conflicts_with_not_checked_coverage() -> None:
    archive = _archive(
        asset_payload=None,
        page_status_overrides={"texttrace": "not_checked"},
    )

    with pytest.raises(ValueError, match="texttrace collection is non-empty"):
        build_source_observation_index(archive)


def test_archive_missing_a_physical_page_envelope_is_rejected() -> None:
    archive = _archive(asset_payload=None)
    evidence = archive.evidence.model_copy(update={"page_observations": ()})
    incomplete_archive = build_capture_archive(
        capture_identity=archive.manifest.capture_identity,
        source_identity=archive.manifest.source_identity,
        profile=archive.manifest.profile,
        runtime=archive.manifest.runtime,
        expected_page_count=archive.manifest.expected_page_count,
        page_outcomes=archive.manifest.page_outcomes,
        evidence=evidence,
        assets=archive.assets,
    )

    with pytest.raises(ValueError, match="exactly one page observation envelope"):
        build_source_observation_index(incomplete_archive)
