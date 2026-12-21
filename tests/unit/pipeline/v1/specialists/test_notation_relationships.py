from __future__ import annotations

import atexit
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from collections import OrderedDict, defaultdict
from copy import deepcopy
from functools import wraps
from pathlib import Path
from statistics import median
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pymupdf
import pytest

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    DocumentMetadata,
    ElementType,
    EquationPayload,
    ExtractionBinding,
    ListItemPayload,
    ListPayload,
    PageRecord,
    ReadingOrder,
    SpatialBounds,
    TableCellPayload,
    TablePayload,
    TableRowPayload,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import (
    CaptureArchive,
    load_capture_archive,
)
from learning_platform.pipeline.v1.capture.contracts import CaptureProfile
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import (
    create_pymupdf_capture_profile,
    pymupdf_runtime,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationIndex,
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import CapturedTextSpan
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    NotationToken,
    _has_complete_grammar_coverage,
    _lexical_alternatives,
    build_notation_candidate_set,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    _digest as _notation_candidate_digest,
)
from learning_platform.pipeline.v1.specialists.notation_claims import (
    NotationClaimStageInput,
    build_notation_claims,
    run_notation_claim_stage,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationEnumerationLimitError,
    PageSpatialMap,
    SpatialObservation,
    build_page_spatial_map,
    correlate_glyph_observations,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    SD05_PRODUCTION_ADMISSION,
    parse_notation_tokens,
)
from learning_platform.pipeline.v1.specialists.notation_policy import (
    build_notation_policy_context,
    default_notation_policy_manifest,
    resolve_effective_math_policy,
)
from learning_platform.pipeline.v1.specialists.notation_reconstruction import (
    _build_joint_graph,
    _geometry_seed_specs,
)
from learning_platform.pipeline.v1.specialists.notation_reconstruction import (
    reconstruct_notation_jointly as _reconstruct_notation_jointly,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationOwnerReference,
    NotationRelationshipCandidate,
    NotationRelationshipGraph,
    NotationScopeQualification,
    _drawing_candidate_evidence,
    _drawing_parent_index,
    _glyph_local_pair_measurements,
    _relationship_enumeration_report,
    _relationship_graph_identity_digest,
    build_notation_relationship_graph,
    require_global_resolution_scope,
)
from learning_platform.pipeline.v1.specialists.notation_resolver import (
    NeutralScriptAttachmentCandidate,
    NeutralScriptBaseCandidate,
    NotationComponentRoleAssignment,
    NotationDirectComponentReference,
    NotationResolutionResult,
    NotationStructureHypothesis,
    _function_argument_list_role_positions,
    _neutral_script_attachment_candidates,
    _p3_claims_by_candidate,
    _structure,
    _structure_hypotheses,
    _validate_structure_ownership,
)
from learning_platform.pipeline.v1.specialists.notation_resolver import (
    _digest as _resolver_digest,
)
from learning_platform.pipeline.v1.specialists.notation_resolver import (
    resolve_notation_candidates as _resolve_notation_candidates,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    PageLayoutMap,
    PageLayoutTraversal,
    build_page_layout_map,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    _digest as _page_layout_digest,
)

_claim_inputs_by_archive: dict[str, tuple[CaptureArchive, SourceObservationIndex]] = {}
_CLAIM_INPUTS_MAX = 16
_CAPTURE_MAP_CACHE_MAX_UNPINNED = 4
_CAPTURE_CACHE_MEMORY_BYTES = 1_000_000_000
_DOWNSTREAM_CACHE_MAX = 8
_capture_map_cache: OrderedDict[
    str, tuple[CaptureArchive, SourceObservationIndex, PageSpatialMap]
] = OrderedDict()
_capture_cache_bytes: int = 0
_pinned_capture_map_cache_keys: set[str] = set()
_downstream_cache: OrderedDict[
    str, tuple[Any, Any, Any]
] = OrderedDict()
_default_source_pdf_bytes: bytes | None = None


_test_timings: list[tuple[str, float]] = []


def time_test(func):
    """Decorator that times a test function and records its duration."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            _test_timings.append((func.__name__, elapsed))

    return wrapper


def _report_test_timings() -> None:
    """Report the 20 slowest instrumented tests when the process exits."""
    _test_timings.sort(key=lambda item: -item[1])
    print("\n" + "=" * 70)
    print("SLOWEST TESTS (test_notation_relationships.py)")
    print("=" * 70)
    for name, elapsed in _test_timings[:20]:
        print(f"  {elapsed:7.3f}s  {name}")
    print("=" * 70)


atexit.register(_report_test_timings)


def _store_claim_inputs(
    archive_id: str, archive: CaptureArchive, source_index: SourceObservationIndex
) -> None:
    """Store claim inputs with a bounded eviction policy to cap parent-process RSS."""
    _claim_inputs_by_archive.pop(archive_id, None)
    _claim_inputs_by_archive[archive_id] = (archive, source_index)
    while len(_claim_inputs_by_archive) > _CLAIM_INPUTS_MAX:
        oldest_id = next(iter(_claim_inputs_by_archive))
        _claim_inputs_by_archive.pop(oldest_id, None)


def _drop_claim_inputs_for_archive(archive_id: str) -> None:
    """Drop claim inputs unless a pinned cache entry still references this archive.

    Coordinated with capture-cache eviction so that releasing a cached capture
    entry also releases its claim inputs, unless a pinned entry still needs them.
    """
    if any(
        entry[0].archive_id == archive_id
        for entry in _capture_map_cache.values()
    ):
        return
    _claim_inputs_by_archive.pop(archive_id, None)


def _pdf_hash(source: Path) -> str:
    """Return a digest of the PDF's current bytes for content-correct identity."""
    return hashlib.sha256(source.read_bytes()).hexdigest()


def _estimate_entry_bytes(
    archive: CaptureArchive, source_index: SourceObservationIndex, spatial_map: PageSpatialMap
) -> int:
    """Rough in-memory byte estimate for one cached capture entry."""
    try:
        total = len(archive.evidence_json().encode("utf-8"))
    except (AttributeError, TypeError):
        total = 1_000_000  # conservative default for non-archive objects
    try:
        total += len(json.dumps(source_index.model_dump(mode="json")).encode("utf-8"))
    except (AttributeError, TypeError):
        total += 100_000
    try:
        observations = spatial_map.observations
    except (AttributeError, TypeError):
        observations = ()
    for observation in observations:
        try:
            total += len(json.dumps(observation.model_dump(mode="json")).encode("utf-8"))
        except (AttributeError, TypeError):
            total += 10_000
    return total


def _evict_by_memory(budget_bytes: int) -> None:
    """Evict least-recently-used unpinned cache entries until under the byte budget."""
    global _capture_cache_bytes
    while (
        _capture_cache_bytes > budget_bytes
        and len(_capture_map_cache) > len(_pinned_capture_map_cache_keys)
    ):
        evicted_key = next(
            key for key in _capture_map_cache
            if key not in _pinned_capture_map_cache_keys
        )
        evicted_entry = _capture_map_cache.pop(evicted_key)
        _capture_cache_bytes -= _estimate_entry_bytes(
            evicted_entry[0], evicted_entry[1], evicted_entry[2]
        )
        _drop_claim_inputs_for_archive(evicted_entry[0].archive_id)


def _remove_capture_map(cache_key: str) -> None:
    global _capture_cache_bytes
    entry = _capture_map_cache.pop(cache_key, None)
    _pinned_capture_map_cache_keys.discard(cache_key)
    if entry is None:
        return
    _capture_cache_bytes -= _estimate_entry_bytes(entry[0], entry[1], entry[2])
    _drop_claim_inputs_for_archive(entry[0].archive_id)


def _policy_inputs(spatial_map, relationship_graph):
    manifest = default_notation_policy_manifest()
    context = build_notation_policy_context(spatial_map, relationship_graph, manifest)
    return context, manifest


def resolve_notation_candidates(spatial_map, relationship_graph, candidate_set):
    context, manifest = _policy_inputs(spatial_map, relationship_graph)
    claim_stage_result = None
    if len(candidate_set.candidates) == len(candidate_set.terminal_dispositions):
        claim_inputs = _claim_inputs_by_archive.get(spatial_map.archive_id)
        if claim_inputs is not None:
            archive, source_index = claim_inputs
            claim_stage_result = run_notation_claim_stage(NotationClaimStageInput(
                archive=archive,
                source_index=source_index,
                candidate_set=candidate_set,
            ))
    return _resolve_notation_candidates(
        spatial_map, relationship_graph, candidate_set,
        policy_context=context, policy_manifest=manifest,
        claim_stage_result=claim_stage_result,
    )


def reconstruct_notation_jointly(spatial_map, relationship_graph, candidate_set, resolution_result, **kwargs):
    context, manifest = _policy_inputs(spatial_map, relationship_graph)
    return _reconstruct_notation_jointly(
        spatial_map, relationship_graph, candidate_set, resolution_result,
        policy_context=context, policy_manifest=manifest, **kwargs,
    )


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=5,
        max_text_bytes=100_000,
        max_drawings_per_page=500,
        max_image_bytes=2_000_000,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=60.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=120.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


def _source_pdf(path: Path) -> None:
    global _default_source_pdf_bytes
    if _default_source_pdf_bytes is None:
        document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
        page = document.new_page(width=360, height=220)
        page.insert_text((30, 50), "x = y + 2", fontsize=12)
        page.insert_text((30, 100), "a = b + 3", fontsize=12)
        page.draw_line((30, 120), (160, 120), color=(0, 0, 0), width=1)
        _default_source_pdf_bytes = document.tobytes()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
        document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    path.write_bytes(_default_source_pdf_bytes)


def _document_with_owners(
    archive: CaptureArchive,
    *,
    one_owner: bool,
    bind_drawings: bool = False,
    separate_span_owners: bool = False,
) -> CanonicalDocument:
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    page = capture.pages[0]
    spans: list[CapturedTextSpan] = [
        span
        for block in page.text_blocks
        for span in block.spans
    ]
    grouped: dict[tuple[int, ...], list[CapturedTextSpan]] = defaultdict(list)
    for span in spans:
        # Native positions include the provider span index. Paragraph ownership
        # must not split separate spans that belong to the same provider line:
        # a base and its raised script can be emitted as distinct spans there.
        # Group by the enclosing block/line position, preserving separate
        # provider blocks and lines as distinct paragraph owners.
        native_position = span.source_address.native_position
        line_position = native_position[:-1] if len(native_position) > 1 else native_position
        owner_position = (
            native_position if separate_span_owners else line_position
        )
        grouped[owner_position].append(span)

    owner_groups = [spans] if one_owner else list(grouped.values())
    nodes: list[DocumentElement] = []
    roots: list[UUID] = []
    owner_elements: dict[UUID, DocumentElement] = {}
    for group_index, owner_spans in enumerate(owner_groups):
        owner_id = uuid4()
        child_ids: list[UUID] = []
        paragraph = DocumentElement(
            id=owner_id,
            type=ElementType.PARAGRAPH,
            page_number=page.page_number,
            sequence=group_index,
            child_ids=[],
        )
        for sequence, span in enumerate(owner_spans):
            child_id = uuid4()
            child_ids.append(child_id)
            nodes.append(DocumentElement(
                id=child_id,
                type=ElementType.TEXT_SEGMENT,
                parent_id=owner_id,
                page_number=page.page_number,
                sequence=sequence,
                payload=TextSegmentPayload(text=span.text),
                source_addresses=[span.source_address],
            ))
        paragraph.child_ids = child_ids
        nodes.append(paragraph)
        roots.append(owner_id)
        owner_elements[owner_id] = paragraph

    if bind_drawings:
        if not one_owner:
            raise ValueError("drawing binding helper requires one explicit owner")
        source_index = build_source_observation_index(archive)
        for entry in source_index.entries:
            address = entry.source_address
            if (
                entry.reference_kind != "source_address"
                or address is None
                or address.element_type != "drawing"
                or address.page_number != page.page_number
            ):
                continue
            owner_elements[roots[0]].source_addresses.append(address)

    return CanonicalDocument(
        document_id=capture.document_id,
        metadata=DocumentMetadata(
            extraction=ExtractionBinding(archive_id=archive.archive_id)
        ),
        pages=[PageRecord(
            page_number=page.page_number,
            geometry=page.geometry,
            source_address=page.source_address,
        )],
        roots=roots,
        nodes=nodes,
        reading_order=ReadingOrder(root_ids=roots),
    )


def _prose_equation_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=420, height=160)
    page.insert_text(
        (24, 50), "The value is x = y + 2 for all values.", fontsize=12
    )
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _fraction_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=240, height=160)
    page.insert_text((110, 48), "3", fontsize=12)
    page.insert_text((110, 92), "4", fontsize=12)
    page.draw_line((104, 65), (122, 65), color=(0, 0, 0), width=0.8)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _competing_fraction_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=240, height=160)
    page.insert_text((110, 48), "3", fontsize=12)
    page.insert_text((110, 92), "4", fontsize=12)
    page.draw_line((104, 62), (122, 62), color=(0, 0, 0), width=0.8)
    page.draw_line((104, 68), (122, 68), color=(0, 0, 0), width=0.8)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _ambiguous_fraction_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=240, height=160)
    page.insert_text((105, 48), "3", fontsize=12)
    page.insert_text((117, 48), "5", fontsize=12)
    page.insert_text((110, 92), "4", fontsize=12)
    page.draw_line((101, 65), (130, 65), color=(0, 0, 0), width=0.8)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _script_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=240, height=120)
    page.insert_htmlbox(
        pymupdf.Rect(24, 24, 210, 90),
        "<p style='font-size:18pt; margin:0'>x + y<sup>23</sup></p>",
    )
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _retype_single_owner(
    document: CanonicalDocument,
    owner_type: ElementType,
    *,
    display_equation: bool = False,
) -> CanonicalDocument:
    owner = next(
        item for item in document.nodes if item.type is ElementType.PARAGRAPH
    )
    children = list(owner.child_ids)
    page_number = owner.page_number
    if owner_type is ElementType.PARAGRAPH:
        return document
    if owner_type is ElementType.LIST_ITEM:
        list_id = uuid4()
        container = DocumentElement(
            id=list_id,
            type=ElementType.LIST,
            page_number=page_number,
            sequence=0,
            child_ids=[owner.id],
            payload=ListPayload(style="bullet"),
        )
        replacement = DocumentElement(
            id=owner.id,
            type=ElementType.LIST_ITEM,
            parent_id=list_id,
            page_number=page_number,
            sequence=0,
            child_ids=children,
            payload=ListItemPayload(marker="•"),
            source_addresses=list(owner.source_addresses),
        )
        roots = [list_id]
        inserted = [container, replacement]
    elif owner_type is ElementType.TABLE_CELL:
        table_id, row_id = uuid4(), uuid4()
        table = DocumentElement(
            id=table_id,
            type=ElementType.TABLE,
            page_number=page_number,
            sequence=0,
            child_ids=[row_id],
            payload=TablePayload(layout="grid"),
        )
        row = DocumentElement(
            id=row_id,
            type=ElementType.TABLE_ROW,
            parent_id=table_id,
            page_number=page_number,
            sequence=0,
            child_ids=[owner.id],
            payload=TableRowPayload(row_index=0),
        )
        replacement = DocumentElement(
            id=owner.id,
            type=ElementType.TABLE_CELL,
            parent_id=row_id,
            page_number=page_number,
            sequence=0,
            child_ids=children,
            payload=TableCellPayload(row_index=0, column_index=0),
            source_addresses=list(owner.source_addresses),
        )
        roots = [table_id]
        inserted = [table, row, replacement]
    elif owner_type is ElementType.EQUATION:
        child_nodes = [
            item for item in document.nodes if item.id in set(children)
        ]
        if len(child_nodes) != len(children) or any(
            item.type is not ElementType.TEXT_SEGMENT
            or not isinstance(item.payload, TextSegmentPayload)
            for item in child_nodes
        ):
            raise ValueError("equation fixture requires direct text-segment children")
        replacement = DocumentElement(
            id=owner.id,
            type=ElementType.EQUATION,
            page_number=page_number,
            sequence=0,
            child_ids=[],
            payload=EquationPayload(
                plain_text="".join(item.payload.text for item in child_nodes),
                display=display_equation,
            ),
            source_addresses=[
                *owner.source_addresses,
                *(address for item in child_nodes for address in item.source_addresses),
            ],
        )
        roots = [owner.id]
        inserted = [replacement]
    else:
        raise ValueError(f"unsupported test owner type: {owner_type}")

    removed_ids = (
        {owner.id, *children}
        if owner_type is ElementType.EQUATION
        else {owner.id}
    )
    existing = [item for item in document.nodes if item.id not in removed_ids]
    data = document.model_dump(mode="python")
    data["nodes"] = [*inserted, *existing]
    data["roots"] = roots
    data["reading_order"] = ReadingOrder(root_ids=roots)
    return CanonicalDocument.model_validate(data)


def _capture_cache_key(
    source: Path,
    profile: CaptureProfile,
    *,
    page_number: int,
    source_pdf_sha256: str | None = None,
) -> str:
    identity = {
        "source_pdf_sha256": (
            source_pdf_sha256
            if source_pdf_sha256 is not None
            else _pdf_hash(source)
        ),
        "capture_profile": profile.capture_identity_configuration(),
        "runtime": pymupdf_runtime().model_dump(mode="json"),
        "page_number": page_number,
    }
    payload = json.dumps(
        identity,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _remember_capture_map(
    cache_key: str,
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    spatial_map: PageSpatialMap,
    *,
    retain: bool,
) -> None:
    global _capture_cache_bytes
    # Remove any existing entry for this key to avoid double-counting bytes.
    if cache_key in _capture_map_cache:
        old_entry = _capture_map_cache.pop(cache_key)
        _capture_cache_bytes -= _estimate_entry_bytes(
            old_entry[0], old_entry[1], old_entry[2]
        )
        _drop_claim_inputs_for_archive(old_entry[0].archive_id)
    _capture_map_cache[cache_key] = (archive, source_index, spatial_map)
    _capture_map_cache.move_to_end(cache_key)
    entry_bytes = _estimate_entry_bytes(archive, source_index, spatial_map)
    _capture_cache_bytes += entry_bytes
    if retain:
        _pinned_capture_map_cache_keys.add(cache_key)
    # Enforce count bound on unpinned entries.
    while sum(
        key not in _pinned_capture_map_cache_keys for key in _capture_map_cache
    ) > _CAPTURE_MAP_CACHE_MAX_UNPINNED:
        evicted_key = next(
            key for key in _capture_map_cache
            if key not in _pinned_capture_map_cache_keys
        )
        evicted_entry = _capture_map_cache.pop(evicted_key)
        _capture_cache_bytes -= _estimate_entry_bytes(
            evicted_entry[0], evicted_entry[1], evicted_entry[2]
        )
        _drop_claim_inputs_for_archive(evicted_entry[0].archive_id)
    # Enforce memory budget on unpinned entries.
    _evict_by_memory(_CAPTURE_CACHE_MEMORY_BYTES)


def _cached_captured_map(
    source: Path,
    tmp_path: Path,
    *,
    retain: bool = False,
    limits: ProcessingLimits | None = None,
) -> tuple[CaptureArchive, PageSpatialMap]:
    if limits is None:
        limits = _limits()
    profile = create_pymupdf_capture_profile(limits)
    page_number = 1
    source_pdf_sha256 = _pdf_hash(source)
    cache_key = _capture_cache_key(
        source,
        profile,
        page_number=page_number,
        source_pdf_sha256=source_pdf_sha256,
    )
    cached = _capture_map_cache.get(cache_key)
    if cached is not None:
        _capture_map_cache.move_to_end(cache_key)
        if retain:
            _pinned_capture_map_cache_keys.add(cache_key)
        archive, source_index, spatial_map = cached
        _store_claim_inputs(archive.archive_id, archive, source_index)
        return archive, spatial_map

    admitted = admit_source(
        source,
        staging_directory=tmp_path / f"admitted-{source_pdf_sha256[:16]}",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / f"archive-{source_pdf_sha256[:16]}",
    )
    archive = load_capture_archive(capture_run.archive_path)
    source_index = build_source_observation_index(archive)
    spatial_map = build_page_spatial_map(archive, source_index, page_number)
    _remember_capture_map(
        cache_key, archive, source_index, spatial_map, retain=retain
    )
    _store_claim_inputs(archive.archive_id, archive, source_index)
    return archive, spatial_map


def _captured_map(tmp_path: Path) -> tuple[CaptureArchive, PageSpatialMap]:
    source = tmp_path / "notation-relationships.pdf"
    _source_pdf(source)
    return _cached_captured_map(source, tmp_path, retain=True)


def _capture_spatial_map(
    source: Path, tmp_path: Path
) -> tuple[CaptureArchive, PageSpatialMap]:
    return _cached_captured_map(source, tmp_path)


def _downstream_cache_key(
    spatial_map: PageSpatialMap,
    document: CanonicalDocument,
) -> str:
    identity = {
        "spatial_map": spatial_map.model_dump(mode="json"),
        "canonical_document": document.model_dump(mode="json"),
    }
    payload = json.dumps(
        identity,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _cached_downstream(
    spatial_map: PageSpatialMap,
    document: CanonicalDocument,
) -> tuple[Any, Any, Any]:
    """Cache results only when both the spatial map and canonical document match."""
    key = _downstream_cache_key(spatial_map, document)
    cached = _downstream_cache.get(key)
    if cached is not None:
        _downstream_cache.move_to_end(key)
        return cached
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    result = (layout_map, graph, candidate_set)
    _downstream_cache[key] = result
    _downstream_cache.move_to_end(key)
    while len(_downstream_cache) > _DOWNSTREAM_CACHE_MAX:
        _downstream_cache.popitem(last=False)
    return result


@time_test
def test_capture_map_cache_pins_default_and_bounds_other_entries() -> None:
    global _capture_cache_bytes
    original_cache = _capture_map_cache.copy()
    original_claim_inputs = dict(_claim_inputs_by_archive)
    original_pinned_keys = set(_pinned_capture_map_cache_keys)
    original_cache_bytes = _capture_cache_bytes
    try:
        _capture_map_cache.clear()
        _claim_inputs_by_archive.clear()
        _pinned_capture_map_cache_keys.clear()
        _capture_cache_bytes = 0

        def remember(key: str, *, retain: bool = False) -> None:
            archive = cast("CaptureArchive", SimpleNamespace(archive_id=key))
            source_index = cast("SourceObservationIndex", object())
            spatial_map = cast("PageSpatialMap", object())
            _remember_capture_map(
                key, archive, source_index, spatial_map, retain=retain
            )
            _store_claim_inputs(key, archive, source_index)

        for index in range(_CAPTURE_MAP_CACHE_MAX_UNPINNED + 1):
            remember(f"entry-{index}")
        assert tuple(_capture_map_cache) == (
            "entry-1", "entry-2", "entry-3", "entry-4"
        )
        # Evicted claim inputs must also be released from the side map.
        assert "entry-0" not in _claim_inputs_by_archive

        remember("default", retain=True)
        for index in range(5, 10):
            remember(f"entry-{index}")

        assert "default" in _capture_map_cache
        assert _pinned_capture_map_cache_keys == {"default"}
        assert sum(
            key not in _pinned_capture_map_cache_keys
            for key in _capture_map_cache
        ) == _CAPTURE_MAP_CACHE_MAX_UNPINNED
        assert len(_capture_map_cache) == _CAPTURE_MAP_CACHE_MAX_UNPINNED + 1
        # Pinned entry retains its claim inputs; evicted ones do not.
        assert "default" in _claim_inputs_by_archive
        assert "entry-1" not in _claim_inputs_by_archive
    finally:
        _capture_map_cache.clear()
        _capture_map_cache.update(original_cache)
        _claim_inputs_by_archive.clear()
        _claim_inputs_by_archive.update(
            {k: v for k, v in original_claim_inputs.items()}
        )
        _pinned_capture_map_cache_keys.clear()
        _pinned_capture_map_cache_keys.update(original_pinned_keys)
        _capture_cache_bytes = original_cache_bytes


@time_test
def test_downstream_cache_identity_includes_document_ownership(
    tmp_path: Path,
) -> None:
    original_downstream_cache = _downstream_cache.copy()
    try:
        _downstream_cache.clear()
        archive, spatial_map = _captured_map(tmp_path)
        single_owner_document = _document_with_owners(archive, one_owner=True)
        multiple_owner_document = _document_with_owners(archive, one_owner=False)
        assert single_owner_document.document_id == multiple_owner_document.document_id

        single_result = _cached_downstream(spatial_map, single_owner_document)
        multiple_result = _cached_downstream(spatial_map, multiple_owner_document)
        assert single_result[1] is not multiple_result[1]

        def attributed_paragraph_ids(graph: NotationRelationshipGraph) -> set[str]:
            return {
                attribution.owner_path[-1].element_id
                for attribution in graph.owner_attributions
                if (
                    attribution.status == "attributed"
                    and attribution.owner_path
                    and attribution.owner_path[-1].element_type == "paragraph"
                )
            }

        assert len(attributed_paragraph_ids(single_result[1])) == 1
        assert len(attributed_paragraph_ids(multiple_result[1])) == 2
    finally:
        _downstream_cache.clear()
        _downstream_cache.update(original_downstream_cache)


@time_test
def test_capture_map_cache_reuses_pdf_bytes_and_separates_distinct_content(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    global _capture_cache_bytes
    original_cache = _capture_map_cache.copy()
    original_claim_inputs = dict(_claim_inputs_by_archive)
    original_pinned_keys = set(_pinned_capture_map_cache_keys)
    original_cache_bytes = _capture_cache_bytes
    first_source = tmp_path / "cache-first.pdf"
    identical_source = tmp_path / "cache-identical.pdf"
    different_source = tmp_path / "cache-different.pdf"

    def write_pdf(path: Path, text: str) -> None:
        document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
        page = document.new_page(width=320, height=180)
        page.insert_text((32, 64), text, fontname="korea", fontsize=18)
        document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
        document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    marker = uuid4().hex
    write_pdf(first_source, f"cache-{marker}")
    identical_source.write_bytes(first_source.read_bytes())
    write_pdf(different_source, f"cache-different-{marker}")

    profile = create_pymupdf_capture_profile(_limits())
    replacement_source = tmp_path / "cache-replacement.pdf"
    write_pdf(replacement_source, f"before-{marker}")
    original_stat = replacement_source.stat()
    original_key = _capture_cache_key(
        replacement_source, profile, page_number=1
    )
    write_pdf(replacement_source, f"after-{marker}")
    os.utime(
        replacement_source,
        ns=(replacement_source.stat().st_atime_ns, original_stat.st_mtime_ns),
    )
    replacement_key = _capture_cache_key(
        replacement_source, profile, page_number=1
    )
    assert replacement_key != original_key

    default_source_a = tmp_path / "default-source-a.pdf"
    default_source_b = tmp_path / "default-source-b.pdf"
    _source_pdf(default_source_a)
    _source_pdf(default_source_b)
    default_key = _capture_cache_key(default_source_a, profile, page_number=1)
    assert default_key == _capture_cache_key(
        default_source_b, profile, page_number=1
    )
    first_key = _capture_cache_key(first_source, profile, page_number=1)
    identical_key = _capture_cache_key(identical_source, profile, page_number=1)
    different_key = _capture_cache_key(different_source, profile, page_number=1)
    assert first_key == identical_key
    assert first_key != different_key

    capture_calls = 0
    original_capture = capture_pdf_to_archive

    def counted_capture(*args, **kwargs):
        nonlocal capture_calls
        capture_calls += 1
        return original_capture(*args, **kwargs)

    monkeypatch.setitem(globals(), "capture_pdf_to_archive", counted_capture)
    default_work_a = tmp_path / "default-capture-a"
    default_work_b = tmp_path / "default-capture-b"
    first_work = tmp_path / "first-capture"
    second_work = tmp_path / "identical-capture"
    different_work = tmp_path / "different-capture"
    for work_directory in (
        default_work_a, default_work_b, first_work, second_work, different_work,
    ):
        work_directory.mkdir()

    _capture_map_cache.clear()
    _claim_inputs_by_archive.clear()
    _pinned_capture_map_cache_keys.clear()
    _capture_cache_bytes = 0
    try:
        default_archive, default_map = _captured_map(default_work_a)
        assert capture_calls == 1
        _claim_inputs_by_archive.pop(default_archive.archive_id)
        repeated_default_archive, repeated_default_map = _captured_map(default_work_b)
        assert capture_calls == 1
        assert repeated_default_archive is default_archive
        assert repeated_default_map is default_map
        assert _claim_inputs_by_archive[default_archive.archive_id][0] is default_archive

        first_archive, first_map = _cached_captured_map(first_source, first_work)
        assert capture_calls == 2

        _claim_inputs_by_archive.pop(first_archive.archive_id)
        identical_archive, identical_map = _cached_captured_map(
            identical_source, second_work
        )
        assert capture_calls == 2
        assert identical_archive is first_archive
        assert identical_map is first_map
        assert _claim_inputs_by_archive[first_archive.archive_id][0] is first_archive

        different_archive, _different_map = _cached_captured_map(
            different_source, different_work
        )
        assert capture_calls == 3
        assert different_archive.archive_id != first_archive.archive_id
    finally:
        for key in tuple(_capture_map_cache):
            _remove_capture_map(key)
        _capture_map_cache.update(original_cache)
        _claim_inputs_by_archive.clear()
        _claim_inputs_by_archive.update(original_claim_inputs)
        _pinned_capture_map_cache_keys.update(original_pinned_keys)
        _capture_cache_bytes = original_cache_bytes


def _line_of_sight_control_pdf(path: Path, *, blocker_count: int) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=240, height=180)
    page.insert_text((40, 80), "AB", fontname="cour", fontsize=12)
    # A vertical English glyph is a separate provider block/owner. Its captured
    # bounds cross the center-to-center segment between A and B.
    for index, character in enumerate("XY"[:blocker_count]):
        page.insert_text(
            (47 + index, 80), character, fontname="cour", fontsize=12, rotate=90
        )
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _non_line_of_sight_control_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=240, height=180)
    page.insert_text((40, 80), "AB", fontname="cour", fontsize=12)
    page.insert_text((40, 110), "CD", fontname="cour", fontsize=12)
    # This rotated English glyph lies between the A/C centers. Cross-line
    # projection overlap must remain a non-LOS candidate, not be suppressed.
    page.insert_text((43.6, 95), "Z", fontname="cour", fontsize=12, rotate=90)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _vertical_drawing_control_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=240, height=180)
    page.insert_text((40, 80), "AB", fontname="cour", fontsize=12)
    page.draw_line((43.6, 60), (43.6, 90), color=(0, 0, 0), width=1)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _sd18_multi_column_control_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=420, height=230)
    for position, text in (
        ((30, 40), "LEFT TOP"),
        ((30, 90), "LEFT BOTTOM"),
        ((250, 40), "RIGHT TOP"),
        ((250, 90), "RIGHT BOTTOM"),
        (
            (30, 160),
            "SPANNING BAND CONTENT ACROSS BOTH COLUMNS WITH A LONG TITLE",
        ),
    ):
        page.insert_text(position, text, fontname="cour", fontsize=10)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.



def _mixed_size_row_bridge_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=260, height=150)
    page.insert_text((40, 48), "AB", fontname="cour", fontsize=8)
    page.insert_text((40, 92), "CD", fontname="cour", fontsize=18)
    # This captured rectangle intersects both text bands. It is geometric
    # evidence only; the row producer must preserve both maximal memberships.
    page.draw_rect(pymupdf.Rect(35, 35, 62, 82), color=(0, 0, 0), width=0.8)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.



def _cross_owner_row_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=360, height=120)
    page.insert_text((30, 50), "LEFT", fontname="cour", fontsize=12)
    page.insert_text((220, 50), "RIGHT", fontname="cour", fontsize=12)
    page.insert_text((30, 90), "LOWER", fontname="cour", fontsize=12)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.



def _edge_contact_and_corner_geometry_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=180, height=150)
    page.draw_rect(pymupdf.Rect(30, 30, 40, 40), color=None, fill=(0, 0, 0))
    page.draw_rect(pymupdf.Rect(40, 30, 50, 40), color=None, fill=(0, 0, 0))
    page.draw_rect(pymupdf.Rect(65, 60, 75, 70), color=None, fill=(0, 0, 0))
    page.draw_rect(pymupdf.Rect(30, 40, 40, 50), color=None, fill=(0, 0, 0))
    page.insert_text((20, 125), "ANCHOR", fontname="cour", fontsize=10)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _assert_candidate_p2_locators(
    candidate: NotationRelationshipCandidate, spatial_map: PageSpatialMap
) -> None:
    observations = {
        item.observation_id: item for item in spatial_map.observations
    }
    observation_ids = (
        candidate.source_observation_id,
        candidate.target_observation_id,
        *candidate.intervening_observation_ids,
    )
    for observation_id in observation_ids:
        observation = observations[observation_id]
        assert observation.source_address_id is not None
        assert observation.locator.p2_identity_key == (
            "source", observation.source_address_id,
        )
        assert observation.locator.evidence_location is not None
        assert observation.locator.nested_path



@time_test
def test_texttrace_and_rawdict_character_locators_are_not_positionally_joined(
    tmp_path: Path,
) -> None:
    """Negative control: the two character streams have separate P2 identities."""
    archive, spatial_map = _captured_map(tmp_path)
    rawdict_characters = [
        item for item in spatial_map.observations
        if item.kind == "text_character"
    ]
    texttrace_characters = [
        item for item in spatial_map.observations
        if item.kind == "text_trace_character"
    ]
    assert rawdict_characters
    assert texttrace_characters

    rawdict_locators = {
        (item.locator.p2_identity_key, item.locator.evidence_location.model_dump_json(),
         item.locator.nested_path)
        for item in rawdict_characters
    }
    texttrace_locators = {
        (item.locator.p2_identity_key, item.locator.evidence_location.model_dump_json(),
         item.locator.nested_path)
        for item in texttrace_characters
    }
    assert rawdict_locators.isdisjoint(texttrace_locators)

    rawdict_parent_keys = {item.locator.p2_identity_key for item in rawdict_characters}
    trace_parent_keys = {item.locator.p2_identity_key for item in texttrace_characters}
    assert rawdict_parent_keys
    assert trace_parent_keys
    assert rawdict_parent_keys.isdisjoint(trace_parent_keys)
    assert all(key[0] == "source" for key in rawdict_parent_keys)
    assert all(
        key[0] == "facet" and key[-1] == "texttrace"
        for key in trace_parent_keys
    )
    assert all(
        len(item.locator.nested_path) == 2
        and item.locator.nested_path[0] == "chars"
        for item in rawdict_characters
    )
    assert all(
        len(item.locator.nested_path) == 3
        and item.locator.nested_path[1] == "chars"
        for item in texttrace_characters
    )

    # Deliberately construct the tempting but invalid positional pairing. Even
    # where zip() yields pairs, the paired observations resolve through distinct
    # P2 identities and archive locations; the pair index is not provenance.
    positional_pairs = tuple(zip(rawdict_characters, texttrace_characters))
    assert positional_pairs
    assert all(
        left.locator.p2_identity_key != right.locator.p2_identity_key
        and left.locator.evidence_location != right.locator.evidence_location
        for left, right in positional_pairs
    )

    # Reordering one stream cannot alter the other's locator identity set.
    reordered_rawdict = tuple(reversed(rawdict_characters))
    assert {
        (item.locator.p2_identity_key, item.locator.evidence_location.model_dump_json(),
         item.locator.nested_path)
        for item in reordered_rawdict
    } == rawdict_locators
    assert {
        (item.locator.p2_identity_key, item.locator.evidence_location.model_dump_json(),
         item.locator.nested_path)
        for item in texttrace_characters
    } == texttrace_locators
    assert spatial_map.archive_id == archive.archive_id


@time_test
def test_non_text_observations_require_explicit_canonical_source_ownership(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    index = build_source_observation_index(archive)
    drawing_entries = [
        item for item in index.entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.element_type == "drawing"
    ]
    assert drawing_entries
    drawing_address = drawing_entries[0].source_address
    assert drawing_address is not None

    paragraph = next(
        item for item in document.nodes if item.type is ElementType.PARAGRAPH
    )
    layout_map = build_page_layout_map(spatial_map)
    source_observation_ids = tuple(
        item.observation_id for item in spatial_map.observations
    )
    drawing_observation_payloads = tuple(
        item.model_dump_json() for item in spatial_map.observations
        if item.kind in {"drawing", "drawing_context", "drawing_component"}
    )
    unowned_graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    unowned_binding = next(
        item for item in unowned_graph.drawing_owner_bindings
        if item.source_address_id == drawing_address.stable_id
    )
    assert unowned_binding.status == "unbound"

    paragraph.source_addresses.append(drawing_address)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    assert tuple(
        item.observation_id for item in spatial_map.observations
    ) == source_observation_ids
    assert tuple(
        item.model_dump_json() for item in spatial_map.observations
        if item.kind in {"drawing", "drawing_context", "drawing_component"}
    ) == drawing_observation_payloads
    attributions = {
        item.observation_id: item for item in graph.owner_attributions
    }
    drawing_components = [
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.source_address_id == drawing_address.stable_id
    ]
    assert drawing_components
    for observation in drawing_components:
        attribution = attributions[observation.observation_id]
        assert attribution.status == "attributed"
        assert attribution.basis == "canonical_source_address"
        assert attribution.source_address_id == drawing_address.stable_id
        assert attribution.owner_path[-1].element_id == str(paragraph.id)

    bindings = [
        item for item in graph.drawing_owner_bindings
        if item.source_address_id == drawing_address.stable_id
    ]
    assert len(bindings) == 1
    assert bindings[0].status == "bound"
    assert bindings[0].observation_ids == unowned_binding.observation_ids
    assert bindings[0].reason_code == "exact_canonical_source_address"
    assert set(bindings[0].observation_ids) == {
        item.observation_id for item in spatial_map.observations
        if item.source_address_id == drawing_address.stable_id
        and item.kind in {"drawing", "drawing_context", "drawing_component"}
    }
    assert all(
        item.locator.nested_path
        for item in drawing_components
    )
    restored_graph = type(graph).model_validate_json(graph.model_dump_json())
    assert restored_graph.verify_identity()
    assert restored_graph.drawing_owner_bindings == graph.drawing_owner_bindings

    unbound = [
        item for item in graph.owner_attributions
        if item.status == "unattributed" and item.source_address_id is not None
    ]
    assert all(item.basis == "source_address_not_bound" for item in unbound)
    assert tuple(sorted(item.observation_id for item in unbound)) == tuple(
        item for item in graph.unowned_observation_ids
        if next(
            value for value in graph.owner_attributions
            if value.observation_id == item
        ).source_address_id is not None
    )


@time_test
def test_missing_drawing_owner_mapping_is_explicit_and_preserves_every_observation(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )

    drawing_observations = [
        item for item in spatial_map.observations
        if item.kind in {"drawing", "drawing_context", "drawing_component"}
        and item.source_address_id is not None
    ]
    assert drawing_observations
    bindings = {item.source_address_id: item for item in graph.drawing_owner_bindings}
    for source_address_id in {item.source_address_id for item in drawing_observations}:
        binding = bindings[source_address_id]
        assert binding.status == "unbound"
        assert binding.reason_code == "canonical_source_address_missing"
        assert binding.owner_path == ()
        assert set(binding.observation_ids) == {
            item.observation_id for item in drawing_observations
            if item.source_address_id == source_address_id
        }
    assert {
        item.observation_id for item in drawing_observations
    }.issubset(set(graph.unowned_observation_ids))


@time_test
def test_multiple_and_conflicting_drawing_owner_links_fail_closed(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    index = build_source_observation_index(archive)
    drawing_address = next(
        item.source_address for item in index.entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.element_type == "drawing"
    )
    assert drawing_address is not None
    layout_map = build_page_layout_map(spatial_map)

    multiple_document = _document_with_owners(archive, one_owner=False)
    multiple_paragraphs = [
        item for item in multiple_document.nodes
        if item.type is ElementType.PARAGRAPH
    ]
    assert len(multiple_paragraphs) > 1
    for paragraph in multiple_paragraphs:
        paragraph.source_addresses.append(drawing_address)
    multiple_graph = build_notation_relationship_graph(
        spatial_map, multiple_document, layout_map=layout_map
    )
    multiple = next(
        item for item in multiple_graph.drawing_owner_bindings
        if item.source_address_id == drawing_address.stable_id
    )
    assert multiple.status == "multiple"
    assert multiple.reason_code == "multiple_canonical_owner_paths"
    assert not multiple.owner_path
    assert set(multiple.observation_ids).issubset(
        set(multiple_graph.unowned_observation_ids)
    )

    conflicting_document = _document_with_owners(archive, one_owner=False)
    conflicting_paragraphs = [
        item for item in conflicting_document.nodes
        if item.type is ElementType.PARAGRAPH
    ]
    conflicting_paragraphs[0].source_addresses.append(drawing_address)
    conflicting_paragraphs[1].source_addresses.append(
        drawing_address.model_copy(update={"native_position": (999,)})
    )
    conflicting_graph = build_notation_relationship_graph(
        spatial_map, conflicting_document, layout_map=layout_map
    )
    conflicting = next(
        item for item in conflicting_graph.drawing_owner_bindings
        if item.source_address_id == drawing_address.stable_id
    )
    assert conflicting.status == "conflicting"
    assert conflicting.reason_code == "conflicting_source_address_identity"
    assert not conflicting.owner_path
    assert set(conflicting.observation_ids).issubset(
        set(conflicting_graph.unowned_observation_ids)
    )


@time_test
def test_exact_drawing_link_wins_over_overlapping_owner_geometry_and_is_order_stable(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=False)
    paragraphs = [
        item for item in document.nodes if item.type is ElementType.PARAGRAPH
    ]
    assert len(paragraphs) > 1
    for paragraph in paragraphs:
        paragraph.bounds = SpatialBounds(
            x0=0, y0=0, x1=360, y1=220,
            coordinate_space="mupdf-top-left-y-down-unrotated",
        )
    drawing_address = next(
        item.source_address for item in build_source_observation_index(archive).entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.element_type == "drawing"
    )
    assert drawing_address is not None
    paragraphs[0].source_addresses.append(drawing_address)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    binding = next(
        item for item in graph.drawing_owner_bindings
        if item.source_address_id == drawing_address.stable_id
    )
    assert binding.status == "bound"
    assert binding.owner_path[-1].element_id == str(paragraphs[0].id)

    shuffled_map = PageSpatialMap.model_validate({
        **spatial_map.model_dump(mode="python"),
        "observations": list(reversed(spatial_map.observations)),
    })
    shuffled_document = document.model_copy(update={
        "nodes": list(reversed(document.nodes)),
    })
    shuffled_graph = build_notation_relationship_graph(
        shuffled_map,
        shuffled_document,
        layout_map=build_page_layout_map(shuffled_map),
    )
    assert shuffled_graph.drawing_owner_bindings == graph.drawing_owner_bindings


@time_test
def test_geometry_derived_table_drawing_link_is_not_owner_authority(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    drawing_address = next(
        item.source_address for item in build_source_observation_index(archive).entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.element_type == "drawing"
    )
    assert drawing_address is not None
    owner = next(item for item in document.nodes if item.type is ElementType.PARAGRAPH)
    geometry_owner_container = DocumentElement(
        id=uuid4(),
        type=ElementType.SECTION,
        page_number=spatial_map.page_number,
        child_ids=[owner.id],
        metadata={"p4_specialist": "table_reconstruction"},
    )
    owner.parent_id = geometry_owner_container.id
    document.roots = [geometry_owner_container.id]
    document.reading_order = ReadingOrder(root_ids=[geometry_owner_container.id])
    document.nodes.append(geometry_owner_container)
    owner.source_addresses.append(drawing_address)
    document = CanonicalDocument.model_validate(document.model_dump(mode="python"))

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    binding = next(
        item for item in graph.drawing_owner_bindings
        if item.source_address_id == drawing_address.stable_id
    )
    assert binding.status == "unbound"
    assert binding.reason_code == "geometric_table_assignment_rejected"
    assert not binding.owner_path




@time_test
def test_unowned_text_observations_receive_explicit_page_root_block_scope(
    tmp_path: Path,
) -> None:
    source = tmp_path / "page-root-equation.pdf"
    _source_pdf(source)
    archive, spatial_map = _captured_map(tmp_path)
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    document = CanonicalDocument(
        document_id=capture.document_id,
        metadata=DocumentMetadata(
            extraction=ExtractionBinding(archive_id=archive.archive_id)
        ),
        pages=[PageRecord(
            page_number=spatial_map.page_number,
            geometry=capture.pages[0].geometry,
            source_address=capture.pages[0].source_address,
        )],
        roots=[],
        nodes=[],
        reading_order=ReadingOrder(root_ids=[]),
    )
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    text_observations = [
        item for item in spatial_map.observations
        if item.kind == "text_character" and item.source_address_id is not None
    ]
    attributions = {item.observation_id: item for item in graph.owner_attributions}
    assert text_observations
    for observation in text_observations:
        attribution = attributions[observation.observation_id]
        assert attribution.status == "attributed"
        assert attribution.basis == "page_root_scope"
        assert len(attribution.owner_path) == 1
        assert attribution.owner_path[0].element_type == "page_root"
        assert attribution.owner_path[0].element_id.startswith("page:1:block:")

    candidates = build_notation_candidate_set(spatial_map, graph)
    assert candidates.tokens
    assert all(token.owner_path[-1].element_type == "page_root" for token in candidates.tokens)
    resolution = resolve_notation_candidates(spatial_map, graph, candidates)
    joint = reconstruct_notation_jointly(spatial_map, graph, candidates, resolution)
    assert joint.artifacts
    assert all(artifact.owner_path[-1].element_type == "page_root" for artifact in joint.artifacts)


@time_test
def test_notation_candidates_preserve_source_tokens_and_lexical_alternatives(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    first = build_notation_candidate_set(spatial_map, graph)
    second = build_notation_candidate_set(spatial_map, graph)
    assert first == second
    assert first.tokens
    assert first.candidates
    assert all(token.source_observation_ids for token in first.tokens)
    assert all(token.source_address_ids for token in first.tokens)

    identifiers = [
        token for token in first.tokens
        if token.text in {"x", "y"}
    ]
    assert identifiers
    assert all(
        {item.kind for item in token.alternatives}
        == {"single_symbol_candidate", "identifier_candidate", "prose_candidate"}
        for token in identifiers
    )
    recognized = [
        item for item in first.candidates if item.outcome == "recognized"
    ]
    grammar_debug = [
        (
            item.outcome, item.failure_code, item.grammar_production_ids,
            item.grammar_root_node_id, item.grammar_root_node_ids, item.diagnostics,
        )
        for item in first.candidates
    ]
    assert recognized, f"candidate grammar diagnostics: {grammar_debug}"
    assert len(recognized) == 2, f"expected one recognized candidate per equation: {grammar_debug}"
    assert all(
        "sd05.equation.equality.v1" in item.grammar_production_ids
        for item in recognized
    )
    # '=' must take the Equation grammar path only. A second Content -> Relation
    # derivation for the same glyph is a grammar ambiguity, not a classifier issue.
    assert all(
        "sd05.content.relation.v1" not in item.grammar_production_ids
        and "sd05.relation.binary.v1" not in item.grammar_production_ids
        for item in recognized
    )
    assert all(
        set(item.grammar_evidence_token_ids).issubset(item.token_ids)
        and item.grammar_production_ids
        for item in recognized
    )
    assert all(
        "no page geometry used" in diagnostic
        for item in recognized for diagnostic in item.diagnostics
    )


@time_test
def test_sd05_candidates_bind_to_p3_claims_and_preserve_ambiguity(
    tmp_path: Path,
) -> None:
    source = tmp_path / "ambiguous-function.pdf"
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=360, height=160)
    page.insert_text((24, 50), "f(x)", fontsize=12)
    document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    source_index = build_source_observation_index(archive)
    page_document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, page_document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    claims, evidence_index = build_notation_claims(
        archive=archive,
        source_index=source_index,
        candidate_set=candidate_set,
    )

    assert len(claims.claims) == len(candidate_set.candidates) == 1
    assert len(candidate_set.terminal_dispositions) == 1
    assert candidate_set.terminal_dispositions[0].disposition == "ambiguous"
    claim = claims.claims[0]
    assert claim.claim_type == "notation_syntax_recognition"
    assert claim.disposition == "alternatives_preserved"
    assert claim.assessment.level == "UNRESOLVED"
    assert len(claim.alternatives) >= 2
    assert claim.scope.scope_kind == "region"
    assert claim.scope.target_id == candidate_set.candidates[0].candidate_id
    assert claim.supporting_evidence
    evidence_index.verify_binding(archive, source_index)


@time_test
def test_notation_total_token_limit_preserves_inventory_and_terminal_outcomes(
    tmp_path: Path,
) -> None:
    source = tmp_path / "notation-token-limit.pdf"
    _source_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(
        spatial_map, graph, max_tokens=1
    )

    assert len(candidate_set.tokens) > 1
    assert candidate_set.candidates
    assert all(item.outcome == "resource_limit_exceeded" for item in candidate_set.candidates)
    assert all(
        any(
            event.stage == "earley" and event.limit_name == "max_total_tokens"
            for event in item.grammar_limit_events
        )
        for item in candidate_set.candidates
    )
    assert len(candidate_set.terminal_dispositions) == len(candidate_set.candidates)
    token_observations = {
        source_id for token in candidate_set.tokens for source_id in token.source_observation_ids
    }
    assert token_observations.isdisjoint(candidate_set.unconsumed_observation_ids)
    assert token_observations | set(candidate_set.unconsumed_observation_ids) == set(
        candidate_set.source_text_observation_ids
    )
    assert set(candidate_set.source_text_observation_ids) == {
        item.observation_id for item in spatial_map.observations
        if item.kind == "text_character"
    }


@time_test
def test_sd05_compositional_grammar_extracts_inline_math_subregion_and_ranges(
    tmp_path: Path,
) -> None:
    source = tmp_path / "inline-prose-equation.pdf"
    _prose_equation_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)

    assert candidate_set.tokens
    assert len(candidate_set.terminal_dispositions) == len(candidate_set.candidates)
    assert len({item.terminal_unit_id for item in candidate_set.terminal_dispositions}) == len(candidate_set.candidates)
    assert all(
        token.source_range_unit == "rawdict_span_character_index"
        and token.source_range_address_id in token.source_address_ids
        and token.source_range_end > token.source_range_start
        for token in candidate_set.tokens
    )
    partial = [
        item for item in candidate_set.candidates
        if item.outcome == "partially_recognized"
    ]
    assert partial
    candidate = partial[0]
    token_text_by_id = {
        item.token_id: item.text for item in candidate_set.tokens
    }
    partial_math_text = {
        token_text_by_id[token_id]
        for token_id in candidate.grammar_partial_token_ids
    }
    assert {"x", "=", "y", "+", "2"}.issubset(partial_math_text)
    assert not set(candidate.grammar_evidence_token_ids) & set(
        candidate.grammar_partial_token_ids
    )
    assert {"The", "value", "is", "for", "all"}.issubset(
        {token_text_by_id[token_id] for token_id in candidate.unconsumed_token_ids}
    )
    assert candidate.parse_alternatives
    assert candidate.grammar_version
    assert candidate.convention_profile_version
    assert candidate.parser_version


@time_test
def test_sd05_text_grammar_recognizes_equations_and_basic_expressions(
    tmp_path: Path,
) -> None:
    _archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(_archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    base = build_notation_candidate_set(spatial_map, graph).tokens[0]

    def make_tokens(parts: tuple[str, ...], *, spaced: bool = False) -> list[NotationToken]:
        tokens: list[NotationToken] = []
        for index, part in enumerate(parts):
            address_id = f"grammar-test-address-{len(tokens)}"
            token_identity = len(tokens) + 1
            source_position = index * (2 if spaced else 1)
            tokens.append(base.model_copy(update={
                "token_id": f"{token_identity:064x}",
                "source_address_ids": (address_id,),
                "source_observation_ids": (f"{token_identity + 100:064x}",),
                "source_order_start": (0, 0, source_position),
                "source_order_end": (0, 0, source_position),
                "source_range_address_id": address_id,
                "source_range_start": 0,
                "source_range_end": max(1, len(part)),
                "text": part,
                "alternatives": _lexical_alternatives(part),
                "script_position_evidence_ids": (),
                "script_position_measurement_status": "unavailable",
                "correspondence_ids": (),
            }))
            if spaced and index + 1 < len(parts):
                whitespace_index = index * 2 + 1
                whitespace_identity = len(tokens) + 1
                whitespace_address = f"grammar-test-address-{len(tokens)}"
                tokens.append(base.model_copy(update={
                    "token_id": f"{whitespace_identity:064x}",
                    "source_address_ids": (whitespace_address,),
                    "source_observation_ids": (f"{whitespace_identity + 100:064x}",),
                    "source_order_start": (0, 0, whitespace_index),
                    "source_order_end": (0, 0, whitespace_index),
                    "source_range_address_id": whitespace_address,
                    "source_range_start": 0,
                    "source_range_end": 1,
                    "text": " ",
                    "alternatives": _lexical_alternatives(" "),
                    "script_position_evidence_ids": (),
                    "script_position_measurement_status": "unavailable",
                    "correspondence_ids": (),
                }))
        return tokens

    def parsed(parts: tuple[str, ...], *, spaced: bool = False):
        tokens = make_tokens(parts, spaced=spaced)
        result = parse_notation_tokens(tokens, admission_context="document_root")
        production_ids = tuple(sorted({
            production_id for alternative in result.alternatives
            for production_id in alternative.production_ids
        }))
        return tokens, result, production_ids

    cases = (
        (("x", "=", "5"), "sd05.equation.equality.v1"),
        (("F", "=", "ma"), "sd05.equation.equality.v1"),
        (("a", "+", "b"), "sd05.expression.additive.binary.v1"),
        (("3", "/", "4"), "sd05.expression.multiplicative.division.right.v1"),
        (("x", "²"), "sd05.expression.script_attachment.postfix_list.v1"),
        (("√", "x"), "sd05.expression.radical.v1"),
        (("y", "23"), "sd05.expression.juxtaposition.v1"),
    )
    for parts, expected_production in cases:
        _tokens, result, production_ids = parsed(parts)
        assert expected_production in production_ids
        assert result.alternatives

    # The versioned V1 unit vocabulary marks m/kg as unit alternatives. They
    # must not be promoted to generic variable juxtaposition or script
    # productions merely because a numeral is adjacent or raised.
    assert "unit_candidate" in {
        item.kind for item in _lexical_alternatives("m")
    }
    for unit_expression in (("m", "2"), ("m", "²"), ("kg", "2")):
        _tokens, _result, production_ids = parsed(unit_expression)
        assert "sd05.expression.juxtaposition.v1" not in production_ids
        assert not any("script_attachment" in item for item in production_ids)

    prose_with_equation, prose_result, prose_productions = parsed(
        ("The", "formula", "is", "x", "=", "y", "+", "2"),
        spaced=True,
    )
    assert "sd05.equation.equality.v1" in prose_productions
    evidence_ids = tuple(dict.fromkeys(
        token_id for alternative in prose_result.alternatives
        if "sd05.equation.equality.v1" in alternative.production_ids
        for token_id in alternative.token_ids
    ))
    assert {item.text for item in prose_with_equation if item.token_id in evidence_ids} == {
        "x", "=", "y", "+", "2",
    }
    assert not _has_complete_grammar_coverage(
        prose_with_equation, prose_productions, evidence_ids
    )
    complete_equation, complete_result, complete_productions = parsed(
        ("x", "=", "y", "+", "2")
    )
    assert _has_complete_grammar_coverage(
        complete_equation, complete_productions, complete_result.complete_root_token_ids
    )

    for incomplete in (
        ("x", "="), ("=", "5"), ("a", "+"), ("y", " ", "23")
    ):
        _tokens, result, _production_ids = parsed(incomplete)
        assert not result.complete_root_token_ids


@pytest.mark.parametrize(
    ("case_name", "source_text", "expected_projection_ids", "base_production_id"),
    (
        (
            "parenthesized-additive",
            "(a+b)′",
            {"sd05.expression.grouped.v1", "sd05.expression.additive.binary.v1"},
            "sd05.expression.grouped.v1",
        ),
        (
            "bracketed-additive",
            "[a+b]′",
            {"sd05.expression.grouped.bracket.v1", "sd05.expression.additive.binary.v1"},
            "sd05.expression.grouped.bracket.v1",
        ),
        (
            "left-associated-additive",
            "(a+b+c)′",
            {"sd05.expression.grouped.v1", "sd05.expression.additive.binary.v1"},
            "sd05.expression.grouped.v1",
        ),
        (
            "right-associated-additive",
            "(a+b+c)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.additive.binary.right.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "function-application",
            "sin(x)′",
            {
                "sd05.function.application.v1",
                "sd05.function.argument_list.single.v1",
            },
            "sd05.function.application.v1",
        ),
        (
            "function-application-pair",
            "sin(x,y)′",
            {
                "sd05.function.application.v1",
                "sd05.function.argument_list.pair.v1",
            },
            "sd05.function.application.v1",
        ),
        (
            "function-application-nary",
            "sin(x,y,z)′",
            {
                "sd05.function.application.v1",
                "sd05.function.argument_list.pair.v1",
                "sd05.function.argument_list.nary.v1",
            },
            "sd05.function.application.v1",
        ),
        (
            "nested-function-arguments",
            "sin(x,cos(y,z) )′",
            {
                "sd05.function.application.v1",
                "sd05.function.argument_list.pair.v1",
            },
            "sd05.function.application.v1",
        ),
        (
            "ambiguous-function-application",
            "a(x)′",
            {"sd05.function.application.ambiguous.v1"},
            "sd05.function.application.ambiguous.v1",
        ),
        (
            "nested-function-additive",
            "sin(a+b)′",
            {
                "sd05.function.application.v1",
                "sd05.expression.additive.binary.v1",
            },
            "sd05.function.application.v1",
        ),
        (
            "additive-with-number",
            "(x+1)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.additive.binary.v1",
                "sd05.primary.number.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "implicit-multiplication",
            "(2x)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.juxtaposition.standard.v1",
                "sd05.expression.juxtaposition.v1",
                "sd05.primary.number.v1",
                "sd05.expression.adjacent.identifier.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "explicit-multiplication",
            "(x*y)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.multiplicative.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "division-base",
            "(3/4)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.multiplicative.division.right.v1",
                "sd05.primary.number.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "unary-composite",
            "(-x)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.unary.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "power-and-number",
            "(x^2+1)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.additive.binary.v1",
                "sd05.expression.power.v1",
                "sd05.primary.number.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "superscript-composite",
            "(x²+1)′",
            {
                "sd05.expression.grouped.v1",
                "sd05.expression.additive.binary.v1",
                "sd05.expression.script_attachment.unary_postfix_list.v1",
                "sd05.script_operand_list.single.v1",
            },
            "sd05.expression.grouped.v1",
        ),
        (
            "function-pair-with-number",
            "sin(x,2)′",
            {
                "sd05.function.application.v1",
                "sd05.function.argument_list.pair.v1",
                "sd05.primary.number.v1",
            },
            "sd05.function.application.v1",
        ),
        (
            "function-pair-with-product",
            "sin(x*y,z)′",
            {
                "sd05.function.application.v1",
                "sd05.function.argument_list.pair.v1",
                "sd05.expression.multiplicative.v1",
            },
            "sd05.function.application.v1",
        ),
    ),
)
@time_test
def test_prime_composite_bases_project_exact_g08_ownership(
    tmp_path: Path,
    case_name: str,
    source_text: str,
    expected_projection_ids: set[str],
    base_production_id: str,
) -> None:
    source = tmp_path / f"composite-prime-{case_name}.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=420, height=180)
    page.insert_text((32, 64), source_text, fontname="korea", fontsize=18)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    reconstruction = reconstruct_notation_jointly(
        spatial_map, graph, candidate_set, resolution
    )

    prime_candidates = [
        candidate for candidate in candidate_set.candidates
        if "notation.prime.postfix.v1" in candidate.grammar_production_ids
    ]
    assert prime_candidates, {
        "tokens": [(item.text, item.token_id) for item in candidate_set.tokens],
        "candidate_productions": [
            item.grammar_production_ids for item in candidate_set.candidates
        ],
    }
    ownership_by_id = {
        item.hypothesis_id: item for item in resolution.ownership_validations
    }
    projected_roots = {
        item.root_production_id: item
        for item in resolution.structure_hypotheses
        if item.origin_kind == "grammar_root"
    }
    parse_node_rows: list[tuple[str, str, tuple[str, ...], tuple[str, ...]]] = []
    for candidate in prime_candidates:
        for alternative in candidate.parse_alternatives:
            pending = [alternative.get("root")]
            while pending:
                parse_node = pending.pop()
                if not isinstance(parse_node, dict):
                    continue
                rhs_children = parse_node.get(
                    "rhs_children", parse_node.get("children", ())
                )
                if not isinstance(rhs_children, (list, tuple)):
                    continue
                production_id = str(parse_node.get("production_id", ""))
                token_ids = tuple(parse_node.get("token_ids", ()))
                child_production_ids = tuple(
                    str(item.get("production_id", ""))
                    for item in rhs_children if isinstance(item, dict)
                )
                if production_id in expected_projection_ids | {
                    "notation.prime.postfix.v1",
                    "sd05.function.argument_list.single.v1",
                    "sd05.function.argument_list.pair.v1",
                    "sd05.function.argument_list.nary.v1",
                    "sd05.lexical.identifier_alternative.v1",
                }:
                    parse_node_rows.append((
                        production_id, str(parse_node.get("kind", "")),
                        token_ids, child_production_ids,
                    ))
                pending.extend(reversed(rhs_children))
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    assert expected_projection_ids.issubset(projected_roots), {
        "projected_root_ids": sorted(projected_roots),
        "hypotheses": [
            (
                item.root_production_id,
                item.disposition,
                ownership_by_id[item.hypothesis_id].disposition
                if item.hypothesis_id in ownership_by_id else None,
                ownership_by_id[item.hypothesis_id].reason_codes
                if item.hypothesis_id in ownership_by_id else (),
            )
            for item in resolution.structure_hypotheses
            if item.grammar_candidate_ids
            and any(item.grammar_candidate_ids[0] == candidate.candidate_id
                    for candidate in prime_candidates)
        ],
        "unsupported_subtrees": [
            (
                item.grammar_production_ids,
                "".join(
                    token.text for token in sorted(
                        (tokens_by_id[token_id] for token_id in item.source_token_ids),
                        key=lambda token: token.source_order_start,
                    )
                ),
            )
            for item in resolution.decisions
            if item.structure_kind == "unsupported_pattern"
        ],
        "parse_productions": [
            alternative.get("production_ids")
            for candidate in prime_candidates
            for alternative in candidate.parse_alternatives
        ],
        "parse_nodes": parse_node_rows,
    }
    prime_roots = [
        item for item in resolution.structure_hypotheses
        if item.origin_kind == "grammar_root"
        and item.root_production_id == "notation.prime.postfix.v1"
    ]
    assert prime_roots
    hypotheses_by_id = {
        item.hypothesis_id: item for item in resolution.structure_hypotheses
    }
    base_root_ids = {
        item.reference_id
        for root in prime_roots
        for item in root.direct_components
        if item.role == "prime_base"
    }
    assert base_root_ids
    assert base_root_ids.issubset(hypotheses_by_id), {
        "missing_base_hypothesis_ids": sorted(base_root_ids - set(hypotheses_by_id)),
        "unresolved_hypotheses": [
            (
                item.root_production_id,
                validation.disposition,
                validation.reason_codes,
                tuple(
                    violation.model_dump(mode="json")
                    for violation in validation.violations
                ),
            )
            for item in resolution.structure_hypotheses
            for validation in (ownership_by_id[item.hypothesis_id],)
            if validation.disposition != "valid"
        ],
    }
    actual_base_production_ids = {
        hypotheses_by_id[item].root_production_id for item in base_root_ids
    }
    allowed_base_production_ids = {base_production_id}
    if base_production_id in {
        "sd05.function.application.v1",
        "sd05.function.application.ambiguous.v1",
    }:
        allowed_base_production_ids.update({
            "sd05.function.application.v1",
            "sd05.function.application.ambiguous.v1",
        })
    assert base_production_id in actual_base_production_ids
    assert actual_base_production_ids.issubset(allowed_base_production_ids)
    assert all(
        item.reference_kind == "child_hypothesis"
        and not item.source_token_ids
        and not item.source_observation_ids
        and not item.claim_coverage
        for root in prime_roots
        for item in root.direct_components
        if item.role == "prime_base"
    )

    ownership_by_id = {
        item.hypothesis_id: item for item in resolution.ownership_validations
    }
    projected_production_ids = expected_projection_ids | {
        "notation.prime.postfix.v1",
        "sd05.lexical.identifier_alternative.v1",
        "sd05.function.argument_list.single.v1",
        "sd05.function.argument_list.pair.v1",
        "sd05.function.argument_list.nary.v1",
    }
    for hypothesis in resolution.structure_hypotheses:
        if hypothesis.root_production_id not in projected_production_ids:
            continue
        assert ownership_by_id[hypothesis.hypothesis_id].disposition == "valid"
        assert hypothesis.grammar_root_node_id
        assert _resolver_digest(hypothesis.identity_payload()) == hypothesis.hypothesis_id
        assert hypothesis.root_production_id in hypothesis.grammar_production_ids
        admission = SD05_PRODUCTION_ADMISSION[hypothesis.root_production_id]
        rhs_roles = admission.rhs_role_map.positions
        expected_component_roles = {
            item.role
            for item in rhs_roles
            if item.position_kind in {"token", "child"}
        }
        assert {
            item.role for item in hypothesis.direct_components
        } == expected_component_roles
        position_by_role = {
            item.role: item for item in rhs_roles
            if item.position_kind in {"token", "child"}
        }
        assert all(
            item.reference_kind == (
                "token" if position_by_role[item.role].position_kind == "token"
                else "child_hypothesis"
            )
            or (
                position_by_role[item.role].child_component_kind == "role_only_projection"
                and item.reference_kind == "token"
            )
            for item in hypothesis.direct_components
        )
        assert {
            (item.component_id, item.component_kind, item.role, item.ordinal)
            for item in hypothesis.role_assignments
        } == {
            (item.reference_id, item.reference_kind, item.role, item.ordinal)
            for item in hypothesis.direct_components
        }
        expected_marker_roles = {
            item.role for item in rhs_roles if item.position_kind == "marker"
        }
        assert {item.role for item in hypothesis.marker_role_references} == expected_marker_roles
        assert len(hypothesis.recursive_source_token_ids) == len(
            set(hypothesis.recursive_source_token_ids)
        )
        assert all(
            not item.source_token_ids
            and not item.source_observation_ids
            and not item.claim_coverage
            for item in hypothesis.direct_components
            if item.reference_kind == "child_hypothesis"
        )

    for root in prime_roots:
        prime_candidate = next(
            item for item in candidate_set.candidates
            if item.candidate_id in root.grammar_candidate_ids
        )
        significant_candidate_token_ids = {
            token.token_id for token in candidate_set.tokens
            if token.token_id in prime_candidate.token_ids and not token.text.isspace()
        }
        assert set(root.recursive_source_token_ids) == significant_candidate_token_ids
        assert len(root.recursive_source_token_ids) == len(
            set(root.recursive_source_token_ids)
        )
        expected_observation_ids = {
            observation_id for token in candidate_set.tokens
            if token.token_id in root.recursive_source_token_ids
            for observation_id in token.source_observation_ids
        }
        assert set(root.source_observation_ids) == expected_observation_ids
    assert any(
        "notation.prime.postfix.v1" in interpretation.grammar_production_ids
        for artifact in reconstruction.artifacts
        for interpretation in artifact.interpretations
    )
    reconstructed_source = "".join(
        token.text for token in sorted(
            candidate_set.tokens, key=lambda token: token.source_order_start
        )
    )
    assert reconstructed_source == source_text
    assert any(
        artifact.source_text == source_text for artifact in reconstruction.artifacts
    )
    assert all(
        "derivative" not in production_id
        for root in prime_roots
        for production_id in root.grammar_production_ids
    )

    argument_list_ids = {
        "sd05.function.argument_list.single.v1",
        "sd05.function.argument_list.pair.v1",
        "sd05.function.argument_list.nary.v1",
    }
    requested_list_ids = expected_projection_ids.intersection(argument_list_ids)
    if "sd05.function.argument_list.nary.v1" in requested_list_ids:
        requested_list_ids = {"sd05.function.argument_list.nary.v1"}
    elif not requested_list_ids:
        requested_list_ids = {"sd05.function.argument_list.single.v1"}
    selected_function_root = next((
        function_root
        for prime_root in prime_roots
        for base_reference in prime_root.direct_components
        if base_reference.role == "prime_base"
        and base_reference.reference_kind == "child_hypothesis"
        for function_root in (hypotheses_by_id[base_reference.reference_id],)
        if function_root.root_production_id in {
            "sd05.function.application.v1",
            "sd05.function.application.ambiguous.v1",
        }
        and any(
            reference.role == "function_argument_list"
            and reference.reference_kind == "child_hypothesis"
            and hypotheses_by_id[reference.reference_id].root_production_id
            in requested_list_ids
            for reference in function_root.direct_components
        )
    ), None)
    selected_hypothesis_ids: set[str] = set()

    def collect_selected_hypotheses(hypothesis: NotationStructureHypothesis) -> None:
        if hypothesis.hypothesis_id in selected_hypothesis_ids:
            return
        selected_hypothesis_ids.add(hypothesis.hypothesis_id)
        for reference in hypothesis.direct_components:
            if reference.reference_kind == "child_hypothesis":
                collect_selected_hypotheses(hypotheses_by_id[reference.reference_id])

    if selected_function_root is not None:
        collect_selected_hypotheses(selected_function_root)
    argument_lists = [
        item for item in resolution.structure_hypotheses
        if item.hypothesis_id in selected_hypothesis_ids
        and item.root_production_id in argument_list_ids
    ]
    argument_token_by_id = {
        item.token_id: item for item in candidate_set.tokens
    }

    def ordered_argument_leaves(
        argument_list: NotationStructureHypothesis,
    ) -> tuple[NotationStructureHypothesis, ...]:
        children_by_role = {
            reference.role: hypotheses_by_id[reference.reference_id]
            for reference in argument_list.direct_components
            if reference.reference_kind == "child_hypothesis"
        }
        direct_arguments = [
            reference for reference in argument_list.direct_components
            if reference.role == "function_argument"
        ]
        direct_arguments.sort(
            key=lambda reference: (
                reference.ordinal if reference.ordinal is not None else -1,
                min(
                    argument_token_by_id[token_id].source_order_start
                    for token_id in hypotheses_by_id[
                        reference.reference_id
                    ].recursive_source_token_ids
                ),
            )
        )
        nested_list = children_by_role.get("function_argument_list")
        nested_arguments = (
            ordered_argument_leaves(nested_list)
            if nested_list is not None else ()
        )
        return (*nested_arguments, *(
            hypotheses_by_id[reference.reference_id]
            for reference in direct_arguments
        ))

    def argument_text(
        hypothesis: NotationStructureHypothesis,
    ) -> str:
        ordered_tokens = sorted(
            (
                argument_token_by_id[token_id]
                for token_id in hypothesis.recursive_source_token_ids
            ),
            key=lambda token: token.source_order_start,
        )
        return "".join(token.text for token in ordered_tokens)

    separator_token_ids: list[str] = []
    ordered_argument_texts_by_list: dict[str, tuple[str, ...]] = {}
    for argument_list in argument_lists:
        production_id = argument_list.root_production_id
        assert production_id in argument_list_ids
        role_positions = SD05_PRODUCTION_ADMISSION[
            production_id
        ].rhs_role_map.positions
        expected_separator_count = sum(
            item.position_kind == "marker"
            and item.role == "argument_separator"
            for item in role_positions
        )
        separators = [
            marker for marker in argument_list.marker_role_references
            if marker.role == "argument_separator"
        ]
        assert len(separators) == expected_separator_count
        assert argument_list.direct_marker_token_ids == tuple(
            item.source_token_id for item in separators
            if item.source_token_id is not None
        )
        for separator in separators:
            assert separator.source_token_id is not None
            separator_token_ids.append(separator.source_token_id)
            assert argument_token_by_id[separator.source_token_id].text == ","
            assert separator.consuming
            assert separator.claim_coverage
            assert {
                token_id
                for coverage in separator.claim_coverage
                for token_id in coverage.covered_token_ids
            } == {separator.source_token_id}
            assert separator.source_token_id in argument_list.recursive_source_token_ids
            assert separator.source_token_id not in argument_list.direct_operand_token_ids
        ordered_arguments = ordered_argument_leaves(argument_list)
        if production_id == "sd05.function.argument_list.single.v1":
            assert len(ordered_arguments) == 1
        elif production_id == "sd05.function.argument_list.pair.v1":
            direct_argument_ordinals = sorted(
                item.ordinal for item in argument_list.direct_components
                if item.role == "function_argument"
            )
            assert direct_argument_ordinals == [0, 1]
            assert len(ordered_arguments) == 2
        else:
            assert len(ordered_arguments) >= 2
        argument_texts = tuple(argument_text(argument) for argument in ordered_arguments)
        ordered_argument_texts_by_list[argument_list.hypothesis_id] = tuple(
            argument_texts
        )

    expected_argument_count = {
        "function-application": 1,
        "function-application-pair": 2,
        "function-application-nary": 3,
        "nested-function-arguments": 2,
    }.get(case_name)
    if expected_argument_count is not None:
        assert len(set(separator_token_ids)) == len(separator_token_ids)
        source_tokens = sorted(
            candidate_set.tokens,
            key=lambda token: token.source_order_start,
        )
        reconstructed_source = "".join(token.text for token in source_tokens)
        assert reconstructed_source == source_text
        assert any(
            artifact.source_text == source_text
            for artifact in reconstruction.artifacts
        )
        assert len(separator_token_ids) == source_text.count(",")
        assert any(
            len(argument_texts) == expected_argument_count
            for argument_texts in ordered_argument_texts_by_list.values()
        )
        expected_argument_orders = {
            "function-application": {("x",)},
            "function-application-pair": {("x", "y")},
            "function-application-nary": {("x", "y"), ("x", "y", "z")},
            "nested-function-arguments": {
                ("x", "cos(y,z)"), ("y", "z"),
            },
        }[case_name]
        assert expected_argument_orders.issubset(
            set(ordered_argument_texts_by_list.values())
        )
        assert all(
            item.claim_coverage
            for argument_list in argument_lists
            for item in argument_list.marker_role_references
            if item.role == "argument_separator"
        )
        if case_name == "function-application-pair":
            pair_list = next(
                item for item in argument_lists
                if item.root_production_id == "sd05.function.argument_list.pair.v1"
            )
            argument_references = sorted(
                (
                    item for item in pair_list.direct_components
                    if item.role == "function_argument"
                ),
                key=lambda item: item.ordinal if item.ordinal is not None else -1,
            )
            first_reference, second_reference = argument_references
            duplicated_reference = second_reference.model_copy(update={
                "reference_id": first_reference.reference_id,
            })
            second_assignment = next(
                item for item in pair_list.role_assignments
                if item.role == "function_argument" and item.ordinal == 1
            )
            assignment_payload = {
                "component_id": first_reference.reference_id,
                "component_kind": "child_hypothesis",
                "role": "function_argument",
                "ordinal": 1,
                "disposition": "accepted",
                "rule_id": pair_list.root_production_id,
            }
            duplicated_assignment = second_assignment.model_copy(update={
                "component_id": first_reference.reference_id,
                "assignment_id": _resolver_digest(assignment_payload),
            })
            duplicate_template = pair_list.model_copy(update={
                "hypothesis_id": "0" * 64,
                "direct_components": tuple(
                    duplicated_reference if item is second_reference else item
                    for item in pair_list.direct_components
                ),
                "role_assignments": tuple(
                    duplicated_assignment if item is second_assignment else item
                    for item in pair_list.role_assignments
                ),
            })
            duplicated_pair_list = NotationStructureHypothesis.model_validate({
                **duplicate_template.model_dump(mode="python"),
                "hypothesis_id": _resolver_digest(
                    duplicate_template.identity_payload()
                ),
            })
            archive, source_index = _claim_inputs_by_archive[spatial_map.archive_id]
            claim_stage = run_notation_claim_stage(NotationClaimStageInput(
                archive=archive,
                source_index=source_index,
                candidate_set=candidate_set,
            ))
            claims_by_candidate = _p3_claims_by_candidate(
                claim_stage, spatial_map, candidate_set
            )
            ownership = _validate_structure_ownership(
                duplicated_pair_list.hypothesis_id,
                {
                    **hypotheses_by_id,
                    duplicated_pair_list.hypothesis_id: duplicated_pair_list,
                },
                argument_token_by_id,
                {item.observation_id: item for item in spatial_map.observations},
                {
                    item.observation_id: item.owner_path
                    for item in graph.owner_attributions
                },
                candidate_set,
                claims_by_candidate,
                {item.report_id: item for item in graph.enumeration_reports},
                (duplicated_pair_list.hypothesis_id,),
            )
            assert ownership.disposition == "invalid"
            assert "leaf_overlap" in ownership.reason_codes


@time_test
def test_unsupported_argument_list_production_is_not_projected() -> None:
    assert _function_argument_list_role_positions(
        "function.argument_list.unsupported.v1"
    ) is None


@pytest.mark.parametrize(
    ("case_name", "source_text"),
    (
        ("missing-comma", "sin(x y)′"),
        ("leading-comma", "sin(,x)′"),
        ("trailing-comma", "sin(x,)′"),
        ("repeated-comma", "sin(x,,y)′"),
    ),
)
@time_test
def test_function_argument_lists_reject_missing_or_misplaced_separators(
    tmp_path: Path,
    case_name: str,
    source_text: str,
) -> None:
    source = tmp_path / f"invalid-argument-separators-{case_name}.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=420, height=180)
    page.insert_text((32, 64), source_text, fontname="korea", fontsize=18)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)

    assert candidate_set.candidates
    assert all(item.outcome != "recognized" for item in candidate_set.candidates)
    assert not any(
        item.root_production_id in {
            "sd05.function.argument_list.pair.v1",
            "sd05.function.argument_list.nary.v1",
            "notation.prime.postfix.v1",
        }
        for item in resolution.structure_hypotheses
    )


@time_test
def test_unsupported_prime_subtree_emits_source_scoped_incomplete_decision(
    tmp_path: Path,
) -> None:
    source = tmp_path / "unsupported-composite-prime.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=320, height=180)
    page.insert_text((32, 64), "(a/bc)′", fontname="korea", fontsize=18)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    unsupported_production_id = (
        "sd05.expression.multiplicative.division.single_letter_product.v1"
    )
    assert any(
        unsupported_production_id in candidate.grammar_production_ids
        and "notation.prime.postfix.v1" in candidate.grammar_production_ids
        for candidate in candidate_set.candidates
    )
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    assert any(
        item.origin_kind == "grammar_root"
        and item.root_production_id == "notation.prime.postfix.v1"
        for item in resolution.structure_hypotheses
    )
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    issues = [
        item for item in resolution.decisions
        if item.structure_kind == "unsupported_pattern"
        and item.disposition == "unresolved"
        and unsupported_production_id in item.grammar_production_ids
    ]
    assert issues
    assert all(
        "".join(tokens_by_id[token_id].text for token_id in item.source_token_ids)
        == "a/bc"
        for item in issues
    )
    assert all(
        item.evidence_token_ids == item.source_token_ids
        and item.evidence_observation_ids == item.source_observation_ids
        for item in issues
    )


@time_test
def test_rejected_function_root_does_not_publish_projected_descendants(
    tmp_path: Path,
) -> None:
    source = tmp_path / "malformed-composite-function-parent.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=420, height=180)
    page.insert_text((32, 64), "sin(a+b)′", fontname="korea", fontsize=18)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    original_candidate_set = build_notation_candidate_set(spatial_map, graph)
    prime_token_id = next(
        item.token_id for item in original_candidate_set.tokens if item.text == "′"
    )
    changed_candidate_ids: set[str] = set()
    changed_candidates = []

    def contains_additive(value: object) -> bool:
        if isinstance(value, dict):
            if value.get("production_id") in {
                "sd05.expression.additive.binary.v1",
                "sd05.expression.additive.binary.right.v1",
            }:
                return True
            return any(contains_additive(child) for child in value.values())
        if isinstance(value, (list, tuple)):
            return any(contains_additive(child) for child in value)
        return False

    def corrupt_function_parent(value: object) -> int:
        if isinstance(value, dict):
            changed = 0
            if (
                value.get("production_id") in {
                    "sd05.function.application.v1",
                    "sd05.function.application.ambiguous.v1",
                }
                and contains_additive(value.get("rhs_children", ()))
            ):
                token_ids = list(value.get("token_ids", ()))
                if prime_token_id not in token_ids:
                    value["token_ids"] = [*token_ids, prime_token_id]
                    changed += 1
            for child in value.values():
                changed += corrupt_function_parent(child)
            return changed
        if isinstance(value, (list, tuple)):
            return sum(corrupt_function_parent(child) for child in value)
        return 0

    total_mutations = 0
    for candidate in original_candidate_set.candidates:
        alternatives = deepcopy(candidate.parse_alternatives)
        changed_alternatives = tuple(
            {**alternative, "root": root}
            if (root := alternative.get("root")) is not None
            and corrupt_function_parent(root)
            else alternative
            for alternative in alternatives
        )
        # Count only alternatives that actually contain the deliberately
        # corrupted parent, without mutating the already edited copies again.
        changed_alternatives_count = sum(
            1 for before, after in zip(
                candidate.parse_alternatives, changed_alternatives, strict=True
            )
            if before != after
        )
        if changed_alternatives_count:
            total_mutations += changed_alternatives_count
            changed_candidate_ids.add(candidate.candidate_id)
            changed_candidates.append(candidate.model_copy(update={
                "parse_alternatives": changed_alternatives,
            }))
        else:
            changed_candidates.append(candidate)

    assert total_mutations > 0
    candidate_payload = {
        "archive_id": original_candidate_set.archive_id,
        "source_index_sha256": original_candidate_set.source_index_sha256,
        "relationship_graph_id": original_candidate_set.relationship_graph_id,
        "page_number": original_candidate_set.page_number,
        "tokens": [item.model_dump(mode="json") for item in original_candidate_set.tokens],
        "candidates": [item.model_dump(mode="json") for item in changed_candidates],
        "terminal_dispositions": [
            item.model_dump(mode="json")
            for item in original_candidate_set.terminal_dispositions
        ],
        "source_text_observation_ids": list(
            original_candidate_set.source_text_observation_ids
        ),
        "unconsumed_observation_ids": list(
            original_candidate_set.unconsumed_observation_ids
        ),
        "rule_version": original_candidate_set.rule_version,
    }
    candidate_set = original_candidate_set.model_copy(update={
        "candidate_set_id": _notation_candidate_digest(candidate_payload),
        "candidates": tuple(changed_candidates),
    })
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)

    assert not any(
        item.grammar_candidate_ids
        and set(item.grammar_candidate_ids).intersection(changed_candidate_ids)
        and item.root_production_id in {
            "sd05.lexical.identifier_alternative.v1",
            "sd05.function.argument_list.single.v1",
            "sd05.function.argument_list.pair.v1",
            "sd05.function.argument_list.nary.v1",
            "sd05.function.application.v1",
            "sd05.function.application.ambiguous.v1",
            "notation.prime.postfix.v1",
        }
        for item in resolution.structure_hypotheses
    )


@time_test
def test_notation_candidates_reject_cross_page_relationship_graphs(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    wrong_page = graph.model_copy(update={"page_number": graph.page_number + 1})
    with pytest.raises(ValueError, match="another archived page"):
        build_notation_candidate_set(spatial_map, wrong_page)


@time_test
def test_relationship_graph_is_deterministic_and_keeps_neutral_measurements(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)

    result = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    repeated = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    assert result == repeated
    assert result.graph_id == repeated.graph_id
    assert result.script_positions
    assert result.candidates
    assert result.scope_qualification.page_boundary_status == "established"
    assert result.scope_qualification.canonical_owner_boundary_status == "established"
    assert result.scope_qualification.layout_map_id == layout_map.page_layout_id
    assert result.scope_qualification.reading_order_status == document.reading_order.status
    assert (
        result.scope_qualification.page_layout_traversal_disposition
        == layout_map.traversal.disposition
    )
    assert result.scope_qualification.global_resolution_eligible
    assert not result.scope_qualification.blocking_reasons
    require_global_resolution_scope(result)
    assert any(item.relationship_kind == "provider_sequence" for item in result.candidates)
    assert any(
        item.candidate_basis == "non_line_of_sight_geometry"
        for item in result.candidates
    )
    trace_ids = {
        item.observation_id
        for item in spatial_map.observations
        if item.kind == "text_trace_character"
    }
    assert trace_ids
    assert trace_ids.issubset(set(result.unowned_observation_ids))
    assert all(
        item.source_observation_id not in trace_ids
        and item.target_observation_id not in trace_ids
        for item in result.candidates
    )
    assert all(item.owner_path for item in result.candidates)
    layout_regions_by_observation = {
        item.observation_id: item.region_candidate_ids
        for item in layout_map.spatial_elements
    }
    traversal_indices = {
        item.region_candidate_id: item.sequence_index
        for item in layout_map.traversal.entries
    }
    columns_by_region: dict[str, list[str]] = defaultdict(list)
    for entry in layout_map.traversal.entries:
        if entry.column_candidate_id is not None:
            columns_by_region[entry.region_candidate_id].append(
                entry.column_candidate_id
            )
    assert any(
        item.source_page_regions or item.target_page_regions
        for item in result.candidates
    )
    for candidate in result.candidates:
        assert tuple(
            item.region_candidate_id for item in candidate.source_page_regions
        ) == tuple(sorted(layout_regions_by_observation[candidate.source_observation_id]))
        assert tuple(
            item.region_candidate_id for item in candidate.target_page_regions
        ) == tuple(sorted(layout_regions_by_observation[candidate.target_observation_id]))
        for reference in (
            *candidate.source_page_regions,
            *candidate.target_page_regions,
        ):
            assert reference.traversal_index == traversal_indices.get(
                reference.region_candidate_id
            )
            assert reference.column_candidate_ids == tuple(sorted(
                columns_by_region.get(reference.region_candidate_id, ())
            ))
    assert type(result).model_validate_json(result.model_dump_json()) == result



@pytest.mark.parametrize(
    ("blocker_count", "expected_visibility"),
    [(0, "clear"), (1, "blocked"), (2, "blocked")],
)
@time_test
def test_writing_direction_adjacency_records_clear_and_intervening_p2_observations(
    tmp_path: Path,
    blocker_count: int,
    expected_visibility: str,
) -> None:
    source = tmp_path / f"los-control-{blocker_count}.pdf"
    _line_of_sight_control_pdf(source, blocker_count=blocker_count)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=False)
    layout_map = build_page_layout_map(spatial_map)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    endpoints = {
        item.observation_id
        for item in spatial_map.observations
        if item.kind == "text_character" and item.text in {"A", "B"}
    }
    assert len(endpoints) == 2
    candidate = next(
        item for item in graph.candidates
        if item.relationship_kind == "writing_direction_adjacency"
        and {item.source_observation_id, item.target_observation_id} == endpoints
    )
    blocker_ids = {
        item.observation_id
        for item in spatial_map.observations
        if item.kind == "text_character" and item.text in {"X", "Y"}
    }

    assert len(blocker_ids) == blocker_count
    assert candidate.candidate_basis == "line_of_sight"
    assert candidate.visibility == expected_visibility
    assert set(candidate.intervening_observation_ids) == blocker_ids
    _assert_candidate_p2_locators(candidate, spatial_map)

    attributions = {
        item.observation_id: item for item in graph.owner_attributions
    }
    assert attributions[candidate.source_observation_id].owner_path == candidate.owner_path
    assert attributions[candidate.target_observation_id].owner_path == candidate.owner_path
    for blocker_id in blocker_ids:
        assert attributions[blocker_id].owner_path
        assert attributions[blocker_id].owner_path != candidate.owner_path



@time_test
def test_provider_sequence_retains_source_order_when_glyph_geometry_is_missing(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    target = next(
        item for item in spatial_map.observations
        if item.kind == "text_character"
        and item.text == "="
        and item.source_order[:2] == (0, 0)
    )
    observations = tuple(
        item.model_copy(update={"origin": None, "bounds": None})
        if item.observation_id == target.observation_id
        else item
        for item in spatial_map.observations
    )
    changed_map = spatial_map.model_copy(update={"observations": observations})
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(changed_map)

    graph = build_notation_relationship_graph(
        changed_map, document, layout_map=layout_map
    )
    sequence_edges = [
        item for item in graph.candidates
        if item.relationship_kind == "provider_sequence"
        and target.observation_id in {
            item.source_observation_id, item.target_observation_id,
        }
    ]

    assert len(sequence_edges) == 2
    assert target.observation_id in graph.unmeasured_character_ids
    assert all(item.coordinate_space is None for item in sequence_edges)
    _assert_candidate_p2_locators(sequence_edges[0], changed_map)


@time_test
def test_provider_sequence_abstains_for_a_line_with_incomplete_source_order(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    target = next(
        item for item in spatial_map.observations
        if item.kind == "text_character"
        and item.text == "="
        and item.source_order[:2] == (0, 0)
    )
    line_key = target.source_order[:2]
    observations = tuple(
        item.model_copy(update={"source_order": line_key})
        if item.observation_id == target.observation_id
        else item
        for item in spatial_map.observations
    )
    changed_map = spatial_map.model_copy(update={"observations": observations})
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(changed_map)

    graph = build_notation_relationship_graph(
        changed_map, document, layout_map=layout_map
    )
    observations_by_id = {
        item.observation_id: item for item in changed_map.observations
    }
    line_edges = [
        item for item in graph.candidates
        if item.relationship_kind == "provider_sequence"
        and observations_by_id[item.source_observation_id].source_order[:2] == line_key
        and observations_by_id[item.target_observation_id].source_order[:2] == line_key
    ]

    assert not line_edges
    assert target.observation_id in graph.unmeasured_character_ids


@time_test
def test_cross_line_projection_candidate_survives_a_blocked_direct_segment(
    tmp_path: Path,
) -> None:
    source = tmp_path / "non-los-control.pdf"
    _non_line_of_sight_control_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    characters = {
        item.text: item
        for item in spatial_map.observations
        if item.kind == "text_character" and item.text in {"A", "C", "Z"}
    }
    a, c, blocker = characters["A"], characters["C"], characters["Z"]
    assert a.bounds is not None and c.bounds is not None and blocker.bounds is not None
    a_center = (
        (a.bounds[0] + a.bounds[2]) / 2,
        (a.bounds[1] + a.bounds[3]) / 2,
    )
    c_center = (
        (c.bounds[0] + c.bounds[2]) / 2,
        (c.bounds[1] + c.bounds[3]) / 2,
    )
    midpoint = (
        (a_center[0] + c_center[0]) / 2,
        (a_center[1] + c_center[1]) / 2,
    )
    assert blocker.bounds[0] <= midpoint[0] <= blocker.bounds[2]
    assert blocker.bounds[1] <= midpoint[1] <= blocker.bounds[3]

    candidate = next(
        item for item in graph.candidates
        if item.relationship_kind == "cross_line_projection_overlap"
        and {item.source_observation_id, item.target_observation_id}
        == {a.observation_id, c.observation_id}
    )
    assert candidate.candidate_basis == "non_line_of_sight_geometry"
    assert candidate.visibility == "not_evaluated"
    assert not candidate.intervening_observation_ids
    _assert_candidate_p2_locators(candidate, spatial_map)


@time_test
def test_vertical_drawing_primitive_is_not_filtered_by_page_axis_extent(
    tmp_path: Path,
) -> None:
    source = tmp_path / "vertical-drawing-control.pdf"
    _vertical_drawing_control_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    layout_map = build_page_layout_map(spatial_map)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    drawing = next(
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    )
    character = next(
        item for item in spatial_map.observations
        if item.kind == "text_character" and item.text == "A"
    )
    candidate = next(
        item for item in graph.candidates
        if item.relationship_kind == "cross_line_projection_overlap"
        and item.source_observation_id == drawing.observation_id
        and item.target_observation_id == character.observation_id
    )

    assert candidate.measurements["along_axis_overlap"] == pytest.approx(0.0)
    assert candidate.measurements["drawing_along_extent"] == pytest.approx(0.0)
    assert candidate.measurements["drawing_normal_extent"] == pytest.approx(30.0)
    _assert_candidate_p2_locators(candidate, spatial_map)


@time_test
def test_sd18_multi_column_and_spanning_region_context_is_reused_by_graph(
    tmp_path: Path,
) -> None:
    source = tmp_path / "sd18-multi-column-control.pdf"
    _sd18_multi_column_control_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)

    assert len(layout_map.column_candidates) == 2
    assert layout_map.traversal.disposition == "ordered"
    spanning_entry = next(
        item for item in layout_map.traversal.entries
        if item.ordering_basis == "spanning_band"
    )
    region_by_id = {
        item.candidate_id: item for item in layout_map.region_candidates
    }
    spanning_region = region_by_id[spanning_entry.region_candidate_id]
    spanning_members = set(spanning_region.component_observation_ids)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    assert graph.layout_map_id == layout_map.page_layout_id
    assert (
        graph.scope_qualification.page_layout_traversal_disposition
        == layout_map.traversal.disposition
    )
    assert len(layout_map.observation_accounting) == len(spatial_map.observations)

    spanning_candidates = [
        item for item in graph.candidates
        if item.source_observation_id in spanning_members
        and item.target_observation_id in spanning_members
    ]
    assert spanning_candidates
    for candidate in spanning_candidates:
        assert candidate.source_page_regions
        assert candidate.target_page_regions
        assert all(
            reference.region_candidate_id == spanning_entry.region_candidate_id
            and reference.traversal_index == spanning_entry.sequence_index
            and not reference.column_candidate_ids
            for reference in (
                *candidate.source_page_regions,
                *candidate.target_page_regions,
            )
        )

    column_ids = {item.column_candidate_id for item in layout_map.column_candidates}
    graph_column_ids = {
        column_id
        for candidate in graph.candidates
        for reference in (
            *candidate.source_page_regions,
            *candidate.target_page_regions,
        )
        for column_id in reference.column_candidate_ids
    }
    assert graph_column_ids == column_ids
    _assert_candidate_p2_locators(spanning_candidates[0], spatial_map)



@time_test
def test_notation_candidates_keep_cross_region_edges_within_the_same_owner(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)

    result = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    cross_region_candidates = [
        item for item in result.candidates
        if item.source_page_regions
        and item.target_page_regions
        and {
            reference.region_candidate_id
            for reference in item.source_page_regions
        }.isdisjoint({
            reference.region_candidate_id
            for reference in item.target_page_regions
        })
    ]
    assert cross_region_candidates
    assert all(
        item.owner_path == cross_region_candidates[0].owner_path
        for item in cross_region_candidates
    )
    assert result.scope_qualification.global_resolution_eligible


@time_test
def test_unresolved_page_traversal_is_context_not_a_notation_gate(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    text_blocks = sorted(
        (
            item for item in spatial_map.observations
            if item.kind == "text_block" and item.source_order
        ),
        key=lambda item: item.source_order,
    )
    assert len(text_blocks) >= 2
    changed_block_index = text_blocks[1].source_order[0]
    observations = tuple(
        item.model_copy(update={
            "coordinate_space": "independent-local-coordinate-space",
        })
        if item.kind in {"text_block", "text_span", "text_character"}
        and item.source_order
        and item.source_order[0] == changed_block_index
        else item
        for item in spatial_map.observations
    )
    mixed_spatial_map = spatial_map.model_copy(
        update={"observations": observations}
    )
    layout_map = build_page_layout_map(mixed_spatial_map)

    assert layout_map.traversal.disposition == "unresolved"
    result = build_notation_relationship_graph(
        mixed_spatial_map, document, layout_map=layout_map
    )

    assert result.candidates
    assert (
        result.scope_qualification.page_layout_traversal_disposition
        == "unresolved"
    )
    assert result.scope_qualification.region_coverage_disposition == "partial"
    assert "traversal_unresolved" in result.scope_qualification.region_coverage_reasons
    assert result.scope_qualification.global_resolution_eligible


@time_test
def test_relationship_candidates_never_cross_existing_paragraph_owners(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=False)
    layout_map = build_page_layout_map(spatial_map)

    result = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    assert result.candidates
    assert all(
        item.owner_path[0].element_type == "paragraph"
        for item in result.candidates
    )
    assert all(item.owner_path[0].element_id for item in result.candidates)
    assert not any(
        item.relationship_kind == "cross_line_projection_overlap"
        for item in result.candidates
    )


@time_test
def test_relationship_candidate_limit_fails_without_returning_partial_graph(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)

    with pytest.raises(NotationEnumerationLimitError) as captured:
        build_notation_relationship_graph(
            spatial_map, document, layout_map=layout_map, max_candidate_edges=1
        )
    assert captured.value.report.complete is False
    assert captured.value.report.reason_code == "candidate_edge_budget_exhausted"


@time_test
def test_layout_map_must_match_exact_spatial_observation_inventory(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    observations = list(spatial_map.observations)
    observations[0] = observations[0].model_copy(
        update={"observation_id": "9" * 64}
    )
    mismatched_spatial_map = spatial_map.model_copy(
        update={"observations": tuple(observations)}
    )

    with pytest.raises(ValueError, match="observation inventory differs"):
        build_notation_relationship_graph(
            mismatched_spatial_map, document, layout_map=layout_map
        )


@time_test
def test_layout_map_must_match_exact_spatial_page_frame(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    assert spatial_map.page_frame is not None
    changed_frame = spatial_map.page_frame.model_copy(
        update={"rotation_degrees": 90}
    )
    mismatched_spatial_map = spatial_map.model_copy(
        update={"page_frame": changed_frame}
    )

    with pytest.raises(ValueError, match="page frame differs"):
        build_notation_relationship_graph(
            mismatched_spatial_map, document, layout_map=layout_map
        )



@time_test
def test_fraction_resolver_requires_sd05_grammar_candidate_before_using_geometry(
    tmp_path: Path,
) -> None:
    source = tmp_path / "fraction-owner.pdf"
    _fraction_pdf(source)
    archive, spatial_map = _cached_captured_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)

    # M2 preserves the numerator and denominator as independent lexical
    # operand candidates; only M3 combines them with the neutral bar geometry.
    assert all(item.outcome != "recognized" for item in candidate_set.candidates)
    assert sum(
        len(item.lexical_operand_candidate_token_ids)
        for item in candidate_set.candidates
    ) == 2
    fractions = [
        item for item in result.structures if item.structure_kind == "fraction"
    ]
    assert len(fractions) == 1
    fraction = fractions[0]
    assert len(fraction.notation_candidate_ids) == 2
    assert len(fraction.numerator_token_ids) == 1
    assert len(fraction.denominator_token_ids) == 1
    accepted_fraction_decisions = [
        item for item in result.decisions
        if item.structure_kind == "fraction" and item.disposition == "accepted"
    ]
    assert len(accepted_fraction_decisions) == 1
    assert set(accepted_fraction_decisions[0].notation_candidate_ids) == set(
        fraction.notation_candidate_ids
    )
    fraction_hypothesis = next(
        item for item in result.structure_hypotheses
        if item.projected_structure_id == fraction.structure_id
    )
    ownership = next(
        item for item in result.ownership_validations
        if item.hypothesis_id == fraction_hypothesis.hypothesis_id
    )
    assert ownership.disposition == "valid"
    assert set(ownership.recursive_source_token_ids) == set(fraction.component_token_ids)
    assert {
        item.role for item in fraction_hypothesis.direct_components
    } == {"fraction_numerator", "fraction_denominator"}
    assert all(
        item.reference_kind == "token"
        and item.claim_coverage
        and set(item.source_token_ids).issubset({
            token_id
            for coverage in item.claim_coverage
            for token_id in coverage.covered_token_ids
        })
        for item in fraction_hypothesis.direct_components
    )
    assert [
        item.role for item in fraction_hypothesis.marker_role_references
    ] == ["fraction_bar"]
    assert all(
        item.geometry_evidence_id == item.source_observation_id
        for item in fraction_hypothesis.marker_role_references
    )
    reloaded_result = type(result).model_validate_json(result.model_dump_json())
    assert reloaded_result == result

    policy_context, policy_manifest = _policy_inputs(spatial_map, graph)
    claimless_result = _resolve_notation_candidates(
        spatial_map,
        graph,
        candidate_set,
        policy_context=policy_context,
        policy_manifest=policy_manifest,
    )
    assert not claimless_result.structures
    assert claimless_result.ownership_validations[0].disposition == "incomplete"
    assert "claim_coverage_incomplete" in claimless_result.ownership_validations[0].reason_codes

    # The neutral drawing-to-character relationships are retained unchanged.
    bar_ids = {
        item.observation_id
        for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    }
    projection_edges = [
        item for item in graph.candidates
        if item.relationship_kind == "cross_line_projection_overlap"
        and item.source_observation_id in bar_ids
    ]
    assert projection_edges


@time_test
def test_fraction_ownership_allows_nested_children_but_rejects_sibling_leaf_overlap(
    tmp_path: Path,
) -> None:
    source = tmp_path / "nested-fraction-ownership.pdf"
    document_pdf = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document_pdf.new_page(width=260, height=210)
    page.insert_text((120, 45), "a", fontsize=12)
    page.insert_text((120, 76), "b", fontsize=12)
    page.draw_line((112, 58), (128, 58), color=(0, 0, 0), width=0.8)
    page.insert_text((120, 150), "c", fontsize=12)
    page.draw_line((108, 108), (132, 108), color=(0, 0, 0), width=0.8)
    document_pdf.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document_pdf.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True, bind_drawings=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    tokens_by_text = {item.text: item for item in candidate_set.tokens}
    assert {"a", "b", "c"}.issubset(tokens_by_text)
    bars = sorted(
        (
            item for item in spatial_map.observations
            if item.kind == "drawing_component"
            and item.attributes.get("provider_component_kind") == "l"
        ),
        key=lambda item: item.bounds[1] if item.bounds is not None else 0.0,
    )
    assert len(bars) == 2
    claim_stage_result = run_notation_claim_stage(NotationClaimStageInput(
        archive=archive,
        source_index=build_source_observation_index(archive),
        candidate_set=candidate_set,
    ))
    claims_by_candidate = _p3_claims_by_candidate(
        claim_stage_result, spatial_map, candidate_set
    )
    assert claims_by_candidate is not None
    grammar_candidate_ids = tuple(sorted(
        item.candidate_id for item in candidate_set.candidates
    ))
    grammar_production_ids = tuple(sorted({
        production_id for item in candidate_set.candidates
        for production_id in item.grammar_production_ids
    })) or ("source_backed_expression_candidate",)
    owner_path = tokens_by_text["a"].owner_path

    def structure(numerator: str, denominator: str, bar_id: str) -> object:
        numerator_token = tokens_by_text[numerator]
        denominator_token = tokens_by_text[denominator]
        return _structure(
            kind="fraction",
            owner_path=owner_path,
            observation_ids=(
                *numerator_token.source_observation_ids,
                *denominator_token.source_observation_ids,
                bar_id,
            ),
            token_ids=(numerator_token.token_id, denominator_token.token_id),
            numerator_token_ids=(numerator_token.token_id,),
            denominator_token_ids=(denominator_token.token_id,),
            rule_id="source_backed_fraction_ownership_fixture",
            notation_candidate_ids=grammar_candidate_ids,
            grammar_production_ids=grammar_production_ids,
        )

    inner_structure = structure(
        "a", "b", bars[0].observation_id
    )
    outer_structure = structure(
        "a", "c", bars[1].observation_id
    )
    hypotheses = _structure_hypotheses(
        (inner_structure, outer_structure),
        spatial_map,
        graph,
        candidate_set,
        claims_by_candidate,
    )
    inner = next(
        item for item in hypotheses
        if item.projected_structure_id == inner_structure.structure_id
    )
    flat_outer = next(
        item for item in hypotheses
        if item.projected_structure_id == outer_structure.structure_id
    )
    outer_denominator = next(
        item for item in flat_outer.direct_components
        if item.role == "fraction_denominator"
    )
    child_reference = NotationDirectComponentReference(
        role="fraction_numerator",
        ordinal=None,
        reference_kind="child_hypothesis",
        reference_id=inner.hypothesis_id,
        source_token_ids=(),
        source_observation_ids=(),
        claim_coverage=(),
    )
    child_assignment_payload = {
        "component_id": inner.hypothesis_id,
        "component_kind": "child_hypothesis",
        "role": "fraction_numerator",
        "ordinal": None,
        "disposition": "accepted",
    }
    child_assignment = NotationComponentRoleAssignment(
        assignment_id=_resolver_digest(child_assignment_payload),
        component_id=inner.hypothesis_id,
        component_kind="child_hypothesis",
        role="fraction_numerator",
        disposition="accepted",
    )
    outer_payload = flat_outer.model_dump(mode="json", exclude={"hypothesis_id"})
    outer_payload.update({
        "projected_structure_id": None,
        "direct_components": [
            child_reference.model_dump(mode="json"),
            outer_denominator.model_dump(mode="json"),
        ],
        "role_assignments": [
            child_assignment.model_dump(mode="json"),
            *(
                item.model_dump(mode="json") for item in flat_outer.role_assignments
                if item.role == "fraction_denominator"
            ),
        ],
        "direct_operand_token_ids": (tokens_by_text["c"].token_id,),
        "recursive_source_token_ids": tuple(
            item.token_id for item in candidate_set.tokens
            if item.token_id in {
                tokens_by_text["a"].token_id,
                tokens_by_text["b"].token_id,
                tokens_by_text["c"].token_id,
            }
        ),
        "source_observation_ids": tuple(sorted({
            *inner.source_observation_ids,
            *outer_denominator.source_observation_ids,
            *flat_outer.marker_observation_ids,
        })),
        "claim_ids": tuple(sorted({
            *inner.claim_ids,
            *(str(item.claim_id) for item in outer_denominator.claim_coverage),
        })),
        "disposition": "candidate",
    })
    nested_outer = NotationStructureHypothesis.model_validate({
        "hypothesis_id": _resolver_digest(outer_payload),
        **outer_payload,
    })
    nested_hypotheses = {
        item.hypothesis_id: item for item in (inner, nested_outer)
    }
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    observations_by_id = {item.observation_id: item for item in spatial_map.observations}
    owner_paths_by_observation = {
        item.observation_id: item.owner_path
        for item in graph.owner_attributions
        if item.status == "attributed"
    }
    reports_by_id = {item.report_id: item for item in graph.enumeration_reports}
    selected_ids = tuple(sorted(nested_hypotheses))

    nested_results = {
        hypothesis_id: _validate_structure_ownership(
            hypothesis_id,
            nested_hypotheses,
            tokens_by_id,
            observations_by_id,
            owner_paths_by_observation,
            candidate_set,
            claims_by_candidate,
            reports_by_id,
            selected_ids,
        )
        for hypothesis_id in selected_ids
    }

    assert all(item.disposition == "valid" for item in nested_results.values())
    assert nested_results[nested_outer.hypothesis_id].recursive_source_token_ids == tuple(
        item.token_id for item in candidate_set.tokens
        if item.token_id in {
            tokens_by_text["a"].token_id,
            tokens_by_text["b"].token_id,
            tokens_by_text["c"].token_id,
        }
    )
    assert nested_outer.direct_operand_token_ids == (tokens_by_text["c"].token_id,)
    assert not next(
        item for item in nested_outer.direct_components
        if item.reference_kind == "child_hypothesis"
    ).claim_coverage

    competing_hypotheses = {
        item.hypothesis_id: item for item in (inner, nested_outer, flat_outer)
    }
    competing_result = _validate_structure_ownership(
        nested_outer.hypothesis_id,
        competing_hypotheses,
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        reports_by_id,
        tuple(sorted(competing_hypotheses)),
    )
    assert competing_result.disposition == "invalid"
    assert "leaf_overlap" in competing_result.reason_codes

    policy_context, policy_manifest = _policy_inputs(spatial_map, graph)
    projection_resolution = NotationResolutionResult(
        resolution_id="d" * 64,
        archive_id=archive.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        relationship_graph_id=graph.graph_id,
        candidate_set_id=candidate_set.candidate_set_id,
        structure_hypotheses=tuple(sorted(
            nested_hypotheses.values(), key=lambda item: item.hypothesis_id
        )),
        ownership_validations=tuple(sorted(
            nested_results.values(), key=lambda item: item.hypothesis_id
        )),
        policy_context_digest=policy_context.context_digest,
        policy_manifest_sha256=policy_manifest.manifest_sha256,
    )
    graph_candidate = candidate_set.candidates[0]
    graph_candidate_tokens = tuple(
        item for item in candidate_set.tokens
        if item.token_id in graph_candidate.token_ids
    )
    projected_graph = _build_joint_graph(
        graph_candidate,
        spatial_map=spatial_map,
        candidate_tokens=graph_candidate_tokens,
        candidate_set=candidate_set,
        relationship_graph=graph,
        resolution_result=projection_resolution,
        interpretations=(),
        geometry_requests=(),
        unprocessed_candidate_ids=(),
    )
    projected_nodes_by_hypothesis = {
        hypothesis.hypothesis_id: next(
            node for node in projected_graph.nodes
            if node.kind == "structure_hypothesis"
            and hypothesis.hypothesis_id in node.evidence_ids
        )
        for hypothesis in nested_hypotheses.values()
    }
    outer_node_id = projected_nodes_by_hypothesis[nested_outer.hypothesis_id].node_id
    inner_node_id = projected_nodes_by_hypothesis[inner.hypothesis_id].node_id
    assert any(
        item.kind == "direct_component_role"
        and item.source_node_id == outer_node_id
        and item.target_node_id == inner_node_id
        for item in projected_graph.edges
    )
    assert any(
        item.kind == "recursive_containment"
        and item.source_node_id == outer_node_id
        and item.target_node_id == inner_node_id
        for item in projected_graph.edges
    )
    assert not any(node.kind == "resolved_structure" for node in projected_graph.nodes)

    duplicated_role_structure = structure(
        "a", "a", bars[1].observation_id
    )
    duplicated_role_hypothesis = _structure_hypotheses(
        (duplicated_role_structure,),
        spatial_map,
        graph,
        candidate_set,
        claims_by_candidate,
    )[0]
    duplicated_role_validation = _validate_structure_ownership(
        duplicated_role_hypothesis.hypothesis_id,
        {duplicated_role_hypothesis.hypothesis_id: duplicated_role_hypothesis},
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        reports_by_id,
        (duplicated_role_hypothesis.hypothesis_id,),
    )
    assert duplicated_role_validation.disposition == "invalid"
    assert "duplicate_direct_token_owner" in duplicated_role_validation.reason_codes

    second_parent_payload = nested_outer.model_dump(
        mode="json", exclude={"hypothesis_id"}
    )
    second_parent_payload["reason_codes"] = ("competing_parent_hypothesis",)
    second_parent = NotationStructureHypothesis.model_validate({
        "hypothesis_id": _resolver_digest(second_parent_payload),
        **second_parent_payload,
    })
    multiple_parent_hypotheses = {
        item.hypothesis_id: item for item in (inner, nested_outer, second_parent)
    }
    multiple_parent_validation = _validate_structure_ownership(
        inner.hypothesis_id,
        multiple_parent_hypotheses,
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        reports_by_id,
        tuple(sorted(multiple_parent_hypotheses)),
    )
    assert multiple_parent_validation.disposition == "invalid"
    assert "multiple_child_parents" in multiple_parent_validation.reason_codes

    cycle_a_id = "a" * 64
    cycle_b_id = "b" * 64
    inner_denominator = next(
        item for item in inner.direct_components
        if item.role == "fraction_denominator"
    )
    cycle_source_observation_ids = tuple(sorted({
        *inner_denominator.source_observation_ids,
        *outer_denominator.source_observation_ids,
        *inner.marker_observation_ids,
        *flat_outer.marker_observation_ids,
    }))
    cycle_claim_ids = tuple(sorted({
        *(
            str(item.claim_id) for item in inner_denominator.claim_coverage
        ),
        *(
            str(item.claim_id) for item in outer_denominator.claim_coverage
        ),
    }))

    def cycle_reference(child_id: str) -> NotationDirectComponentReference:
        return NotationDirectComponentReference(
            role="fraction_numerator",
            reference_kind="child_hypothesis",
            reference_id=child_id,
            source_token_ids=(),
            source_observation_ids=(),
            claim_coverage=(),
        )

    def cycle_assignment(child_id: str) -> NotationComponentRoleAssignment:
        assignment_payload = {
            "component_id": child_id,
            "component_kind": "child_hypothesis",
            "role": "fraction_numerator",
            "ordinal": None,
            "disposition": "accepted",
        }
        return NotationComponentRoleAssignment(
            assignment_id=_resolver_digest(assignment_payload),
            component_id=child_id,
            component_kind="child_hypothesis",
            role="fraction_numerator",
            disposition="accepted",
        )

    cycle_a = inner.model_copy(update={
        "hypothesis_id": cycle_a_id,
        "projected_structure_id": None,
        "direct_components": (
            cycle_reference(cycle_b_id), inner_denominator,
        ),
        "role_assignments": (
            cycle_assignment(cycle_b_id),
            next(
                item for item in inner.role_assignments
                if item.role == "fraction_denominator"
            ),
        ),
        "direct_operand_token_ids": (tokens_by_text["b"].token_id,),
        "recursive_source_token_ids": (
            tokens_by_text["b"].token_id, tokens_by_text["c"].token_id,
        ),
        "source_observation_ids": cycle_source_observation_ids,
        "claim_ids": cycle_claim_ids,
    })
    cycle_b = nested_outer.model_copy(update={
        "hypothesis_id": cycle_b_id,
        "direct_components": (
            cycle_reference(cycle_a_id), outer_denominator,
        ),
        "role_assignments": (
            cycle_assignment(cycle_a_id),
            next(
                item for item in nested_outer.role_assignments
                if item.role == "fraction_denominator"
            ),
        ),
        "direct_operand_token_ids": (tokens_by_text["c"].token_id,),
        "recursive_source_token_ids": (
            tokens_by_text["b"].token_id, tokens_by_text["c"].token_id,
        ),
        "source_observation_ids": cycle_source_observation_ids,
        "claim_ids": cycle_claim_ids,
    })
    cycle_hypotheses = {cycle_a_id: cycle_a, cycle_b_id: cycle_b}
    cycle_validation = _validate_structure_ownership(
        cycle_a_id,
        cycle_hypotheses,
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        reports_by_id,
        (cycle_a_id, cycle_b_id),
    )
    assert cycle_validation.disposition == "incomplete"
    assert "active_cycle" in cycle_validation.reason_codes

    missing_child_id = "f" * 64
    missing_reference = NotationDirectComponentReference(
        role="fraction_numerator",
        reference_kind="child_hypothesis",
        reference_id=missing_child_id,
        source_token_ids=(),
        source_observation_ids=(),
        claim_coverage=(),
    )
    missing_assignment_payload = {
        "component_id": missing_child_id,
        "component_kind": "child_hypothesis",
        "role": "fraction_numerator",
        "ordinal": None,
        "disposition": "accepted",
    }
    missing_parent_payload = flat_outer.model_dump(
        mode="json", exclude={"hypothesis_id"}
    )
    missing_parent_payload.update({
        "projected_structure_id": None,
        "direct_components": [
            missing_reference.model_dump(mode="json"),
            outer_denominator.model_dump(mode="json"),
        ],
        "role_assignments": [
            NotationComponentRoleAssignment(
                assignment_id=_resolver_digest(missing_assignment_payload),
                component_id=missing_child_id,
                component_kind="child_hypothesis",
                role="fraction_numerator",
                disposition="accepted",
            ).model_dump(mode="json"),
            next(
                item.model_dump(mode="json") for item in flat_outer.role_assignments
                if item.role == "fraction_denominator"
            ),
        ],
        "direct_operand_token_ids": (tokens_by_text["c"].token_id,),
        "recursive_source_token_ids": (tokens_by_text["c"].token_id,),
        "source_observation_ids": tuple(sorted({
            *outer_denominator.source_observation_ids,
            *flat_outer.marker_observation_ids,
        })),
        "claim_ids": tuple(sorted(
            str(item.claim_id) for item in outer_denominator.claim_coverage
        )),
    })
    missing_parent = NotationStructureHypothesis.model_validate({
        "hypothesis_id": _resolver_digest(missing_parent_payload),
        **missing_parent_payload,
    })
    missing_validation = _validate_structure_ownership(
        missing_parent.hypothesis_id,
        {missing_parent.hypothesis_id: missing_parent},
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        reports_by_id,
        (missing_parent.hypothesis_id,),
    )
    assert missing_validation.disposition == "incomplete"
    assert "missing_child" in missing_validation.reason_codes

    incomplete_report = _relationship_enumeration_report(
        spatial_map,
        producer_id="notation_row_hypotheses",
        attempted_count=0,
        emitted_candidate_ids=(),
        last_examined_candidate_key=None,
        next_unprocessed_candidate_key=("frontier",),
        limit_value=0,
        complete=False,
        reason_code="row_hypothesis_budget_exhausted",
    )
    incomplete_payload = flat_outer.model_dump(
        mode="json", exclude={"hypothesis_id"}
    )
    incomplete_payload["projected_structure_id"] = None
    incomplete_payload["enumeration_report_ids"] = (incomplete_report.report_id,)
    incomplete_hypothesis = NotationStructureHypothesis.model_validate({
        "hypothesis_id": _resolver_digest(incomplete_payload),
        **incomplete_payload,
    })
    incomplete_validation = _validate_structure_ownership(
        incomplete_hypothesis.hypothesis_id,
        {incomplete_hypothesis.hypothesis_id: incomplete_hypothesis},
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        {**reports_by_id, incomplete_report.report_id: incomplete_report},
        (incomplete_hypothesis.hypothesis_id,),
    )
    assert incomplete_validation.disposition == "incomplete"
    assert "enumeration_incomplete" in incomplete_validation.reason_codes

    invalid_scope_payload = nested_outer.model_dump(
        mode="json", exclude={"hypothesis_id"}
    )
    invalid_scope_payload.update({
        "owner_path": [
            NotationOwnerReference(
                element_id="another-owner", element_type="equation"
            ).model_dump(mode="json")
        ],
        "coordinate_space": "another-coordinate-space",
        "page_number": spatial_map.page_number + 1,
    })
    invalid_scope = NotationStructureHypothesis.model_validate({
        "hypothesis_id": _resolver_digest(invalid_scope_payload),
        **invalid_scope_payload,
    })
    invalid_scope_hypotheses = {
        inner.hypothesis_id: inner,
        invalid_scope.hypothesis_id: invalid_scope,
    }
    invalid_scope_validation = _validate_structure_ownership(
        invalid_scope.hypothesis_id,
        invalid_scope_hypotheses,
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        reports_by_id,
        tuple(sorted(invalid_scope_hypotheses)),
    )
    assert invalid_scope_validation.disposition == "invalid"
    assert "owner_mismatch" in invalid_scope_validation.reason_codes
    assert "coordinate_mismatch" in invalid_scope_validation.reason_codes
    assert "schema_mismatch" in invalid_scope_validation.reason_codes


@time_test
def test_script_resolver_abstains_without_source_supported_measurement_uncertainty(
    tmp_path: Path,
) -> None:
    source = tmp_path / "script-owner.pdf"
    _script_pdf(source)
    archive, spatial_map = _cached_captured_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)
    grammar_candidates = [
        item for item in candidate_set.candidates
        if (
            "sd05.expression.script_attachment.v1" in item.grammar_production_ids
            or "sd05.expression.juxtaposition.v1" in item.grammar_production_ids
        )
    ]
    assert grammar_candidates
    assert any(
        {"y", "23"}.issubset({
            token.text for token in candidate_set.tokens
            if token.token_id in item.grammar_evidence_token_ids
        })
        for item in grammar_candidates
    )

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)

    assert not any(
        item.structure_kind == "script_attachment"
        for item in result.structures
    )
    script_decisions = [
        item for item in result.decisions
        if item.structure_kind == "script_attachment"
    ]
    assert script_decisions
    assert all(item.disposition == "unresolved" for item in script_decisions)
    assert all(
        "no source-supported baseline reference and measurement-uncertainty bound"
        in item.reason
        for item in script_decisions
    )
    assert all(
        item.measurement_uncertainty_status == "unavailable"
        and item.position_classification_status == "unqualified"
        for item in graph.script_positions
    )


@time_test
def test_sd06_horizontal_baseline_raised_lowered_measurement_contract(
    tmp_path: Path,
) -> None:
    """Qualify signed offsets only after proving one captured provider line."""
    repository_root = Path(__file__).resolve().parents[5]
    suite = (
        repository_root
        / "tests"
        / "fixtures"
        / "notation_pdf_generator"
        / "m1b_sd06_controlled_suite.json"
    )
    generated = tmp_path / "generated"
    subprocess.run(
        [
            sys.executable,
            str(repository_root / "scripts" / "generate_notation_test_pdfs.py"),
            "--input",
            str(suite),
            "--output-dir",
            str(generated),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    source = generated / "horizontal_baseline_raised_lowered.pdf"
    archive, spatial_map = _cached_captured_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)

    observations = {
        item.text: item
        for item in spatial_map.observations
        if item.kind == "text_character" and item.text is not None
    }
    required = set("abcdef2i")
    assert required <= observations.keys()
    selected = {character: observations[character] for character in required}

    # This is the crucial fixture validity gate: separate provider lines must
    # fail the test rather than silently produce a plausible measurement set.
    provider_lines = {
        item.source_order[:2] for item in selected.values()
    }
    assert len(provider_lines) == 1, (
        "ordinary, raised and lowered characters must share one provider "
        f"block/line; captured provider identifiers were {sorted(provider_lines)}"
    )
    assert all(len(item.source_order) >= 4 for item in selected.values())

    positions = {
        item.observation_id: item for item in graph.script_positions
    }
    selected_positions = {
        character: positions[observation.observation_id]
        for character, observation in selected.items()
    }
    owner_paths = {
        position.owner_path for position in selected_positions.values()
    }
    coordinate_spaces = {
        position.coordinate_space for position in selected_positions.values()
    }
    assert len(owner_paths) == 1
    assert len(coordinate_spaces) == 1
    assert all(observation.origin is not None for observation in selected.values())
    assert all(observation.bounds is not None for observation in selected.values())

    # Independently establish the expected baseline from only the ordinary
    # source glyphs. Raised/lowered glyphs do not participate in this oracle.
    direction = next(iter(selected_positions.values())).writing_direction
    assert direction == pytest.approx((1.0, 0.0), abs=1e-6)
    ordinary_normals = [
        observation.origin[0] * -direction[1]
        + observation.origin[1] * direction[0]
        for character, observation in selected.items()
        if character in set("abcdef") and observation.origin is not None
    ]
    expected_baseline = float(median(ordinary_normals))

    for character, observation in selected.items():
        position = selected_positions[character]
        assert observation.origin is not None
        assert observation.bounds is not None

        expected_along = (
            observation.origin[0] * direction[0]
            + observation.origin[1] * direction[1]
        )
        expected_normal = (
            observation.origin[0] * -direction[1]
            + observation.origin[1] * direction[0]
        )
        assert position.along_origin == pytest.approx(expected_along)
        assert position.normal_origin == pytest.approx(expected_normal)

        x0, y0, x1, y1 = observation.bounds
        projected = [
            (
                x * direction[0] + y * direction[1],
                x * -direction[1] + y * direction[0],
            )
            for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1))
        ]
        assert position.along_bounds == pytest.approx((
            min(point[0] for point in projected),
            max(point[0] for point in projected),
        ))
        assert position.normal_bounds == pytest.approx((
            min(point[1] for point in projected),
            max(point[1] for point in projected),
        ))
        assert position.line_origin_reference_normal == pytest.approx(
            expected_baseline
        )
        assert position.normal_offset_from_line_reference == pytest.approx(
            expected_normal - expected_baseline
        )

    raised_offsets = [
        selected_positions[character].normal_offset_from_line_reference
        for character in "2"
    ]
    lowered_offsets = [
        selected_positions[character].normal_offset_from_line_reference
        for character in "i"
    ]
    assert all(offset < 0 for offset in raised_offsets)
    assert all(offset > 0 for offset in lowered_offsets)
    assert all(
        selected_positions[character].normal_offset_from_line_reference
        == pytest.approx(0, abs=0.25)
        for character in "abcdef"
    )


@time_test
def test_sd06_preserves_rotated_latin_writing_direction_and_local_axes(
    tmp_path: Path,
) -> None:
    """M0-generated rotated runs must retain distinct captured line-local bases."""
    repository_root = Path(__file__).resolve().parents[5]
    suite = (
        repository_root
        / "tests"
        / "fixtures"
        / "notation_pdf_generator"
        / "m1b_sd06_controlled_suite.json"
    )
    generated = tmp_path / "generated"
    subprocess.run(
        [
            sys.executable,
            str(repository_root / "scripts" / "generate_notation_test_pdfs.py"),
            "--input",
            str(suite),
            "--output-dir",
            str(generated),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    directions: list[tuple[float, float]] = []
    for case_id in ("rotated_latin_90", "rotated_latin_270"):
        source = generated / f"{case_id}.pdf"
        archive, spatial_map = _cached_captured_map(source, tmp_path)
        document = _document_with_owners(archive, one_owner=True)
        layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)

        assert graph.layout_map_id == layout_map.page_layout_id
        assert (
            graph.scope_qualification.page_layout_traversal_disposition
            == layout_map.traversal.disposition
        )
        assert graph.candidates
        assert graph.script_positions
        assert not graph.unmeasured_character_ids
        for position in graph.script_positions:
            assert abs(position.writing_direction[0]) < 1e-6
            assert abs(abs(position.writing_direction[1]) - 1.0) < 1e-6
            assert position.writing_mode is not None
            assert position.coordinate_space
            assert position.along_bounds[0] <= position.along_bounds[1]
            assert position.normal_bounds[0] <= position.normal_bounds[1]
            assert position.native_span_flags is None or type(position.native_span_flags) is int
        directions.append(graph.script_positions[0].writing_direction)

    # Opposite text rotations must not collapse to the same hard-coded basis.
    assert sum(a * b for a, b in zip(*directions, strict=True)) < -0.99


@time_test
def test_equation_corpus_pdf_retains_scripts_without_unqualified_attachment(
    tmp_path: Path,
) -> None:
    source = (
        Path(__file__).resolve().parents[5]
        / "docs"
        / "chatgpt"
        / "testdata"
        / "equation-processing-prototype-v1.pdf"
    )
    assert source.is_file()
    custom_limits = _limits().model_copy(update={
        "max_pages": 100,
        "max_temp_storage_bytes": 100_000_000,
    })
    archive, spatial_map = _cached_captured_map(source, tmp_path, limits=custom_limits)
    document = _document_with_owners(archive, one_owner=False)
    layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)

    token_by_id = {item.token_id: item for item in candidate_set.tokens}
    script_decisions = [
        item for item in result.decisions
        if item.structure_kind == "script_attachment"
    ]
    assert not any(
        item.structure_kind == "script_attachment"
        for item in result.structures
    )
    assert script_decisions
    assert all(item.disposition == "unresolved" for item in script_decisions)
    assert all(
        "no source-supported baseline reference and measurement-uncertainty bound"
        in item.reason
        for item in script_decisions
    )
    assert graph.script_positions
    assert all(
        item.measurement_uncertainty_status == "unavailable"
        and item.position_classification_status == "unqualified"
        for item in graph.script_positions
    )
    assert any(item.text in {"2", "3"} for item in token_by_id.values())



@time_test
def test_notation_resolver_rejects_tampered_candidate_lineage(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    token = candidate_set.tokens[0].model_copy(update={
        "source_observation_ids": ("f" * 64,),
    })
    tampered = candidate_set.model_copy(update={
        "tokens": (token, *candidate_set.tokens[1:]),
    })
    policy_context, policy_manifest = _policy_inputs(spatial_map, graph)

    with pytest.raises(ValueError, match="identity does not match its contents"):
        _resolve_notation_candidates(
            spatial_map,
            graph,
            tampered,
            policy_context=policy_context,
            policy_manifest=policy_manifest,
        )


@time_test
def test_notation_resolver_fails_closed_when_global_scope_is_blocked(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    blocked_scope = NotationScopeQualification(
        layout_map_id=graph.layout_map_id,
        reading_order_status=graph.scope_qualification.reading_order_status,
        page_layout_traversal_disposition=(
            graph.scope_qualification.page_layout_traversal_disposition
        ),
        page_boundary_status="established",
        canonical_owner_boundary_status="unresolved",
        global_resolution_eligible=False,
        blocking_reasons=("canonical-owner-boundary-unresolved",),
    )
    blocked_payload = graph.model_dump(mode="json")
    blocked_payload.pop("graph_id")
    blocked_payload["scope_qualification"] = blocked_scope.model_dump(mode="json")
    blocked_graph = NotationRelationshipGraph.model_validate({
        **blocked_payload,
        "graph_id": _relationship_graph_identity_digest(blocked_payload),
    })
    blocked_candidate_set = build_notation_candidate_set(
        spatial_map, blocked_graph
    )

    with pytest.raises(ValueError, match="global notation resolution is blocked"):
        resolve_notation_candidates(
            spatial_map, blocked_graph, blocked_candidate_set
        )



@time_test
def test_notation_resolver_does_not_mark_grammar_recognized_equations_unsupported(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)

    assert any(item.outcome == "recognized" for item in candidate_set.candidates)
    assert not any(
        item.structure_kind == "unsupported_pattern"
        and item.disposition == "unsupported"
        for item in result.decisions
    )



@time_test
def test_fraction_resolver_preserves_ambiguous_geometry_without_sd05_candidate(
    tmp_path: Path,
) -> None:
    source = tmp_path / "ambiguous-fraction-owner.pdf"
    _ambiguous_fraction_pdf(source)
    archive, spatial_map = _cached_captured_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)

    assert not any(
        item.structure_kind == "fraction" for item in result.structures
    )
    assert any(
        item.structure_kind == "fraction" and item.disposition == "ambiguous"
        for item in result.decisions
    )
    assert any(
        item.relationship_kind == "cross_line_projection_overlap"
        for item in graph.candidates
    )


@time_test
def test_fraction_resolver_does_not_claim_unowned_drawing_components(
    tmp_path: Path,
) -> None:
    source = tmp_path / "unowned-fraction-owner.pdf"
    _fraction_pdf(source)
    archive, spatial_map = _cached_captured_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)

    assert not any(
        item.structure_kind == "fraction" for item in result.structures
    )
    bar_ids = {
        item.observation_id
        for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    }
    assert bar_ids
    assert bar_ids.issubset(set(graph.unowned_observation_ids))
    assert not any(
        item.source_observation_id in bar_ids
        and item.relationship_kind == "cross_line_projection_overlap"
        for item in graph.candidates
    )



@time_test
def test_lexical_alternatives_distinguish_scripts_from_math_symbols() -> None:
    assert {
        item.kind for item in _lexical_alternatives("²")
    } == {"script_character_candidate"}
    assert {
        item.kind for item in _lexical_alternatives("ᵢ")
    } == {"script_character_candidate"}
    assert {
        item.kind for item in _lexical_alternatives("∞")
    } == {"operator_candidate"}
    assert {
        item.kind for item in _lexical_alternatives("½")
    } == {"single_symbol_candidate"}



@time_test
def test_notation_resolver_rejects_tampered_relationship_graph_identity(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    tampered_graph = graph.model_copy(update={
        "candidates": graph.candidates[:-1],
    })

    assert not tampered_graph.verify_identity()
    with pytest.raises(ValueError, match="relationship graph identity"):
        resolve_notation_candidates(spatial_map, tampered_graph, candidate_set)



@pytest.mark.parametrize(
    ("owner_type", "expected_owner_type"),
    [
        (ElementType.PARAGRAPH, "paragraph"),
        (ElementType.LIST_ITEM, "list_item"),
        (ElementType.TABLE_CELL, "table_cell"),
    ],
)
@time_test
def test_explicit_source_address_attribution_supports_canonical_content_owners(
    tmp_path: Path,
    owner_type: ElementType,
    expected_owner_type: str,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    document = _retype_single_owner(document, owner_type)
    layout_map = build_page_layout_map(spatial_map)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    text_spans = [
        item for item in spatial_map.observations if item.kind == "text_span"
    ]
    drawing_components = [
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
    ]
    assert text_spans
    assert drawing_components
    attribution_by_id = {
        item.observation_id: item for item in graph.owner_attributions
    }
    assert all(
        attribution_by_id[item.observation_id].status == "attributed"
        and attribution_by_id[item.observation_id].basis == "canonical_source_address"
        and attribution_by_id[item.observation_id].owner_path[-1].element_type
        == expected_owner_type
        for item in text_spans
    )
    assert all(
        attribution_by_id[item.observation_id].status == "attributed"
        and attribution_by_id[item.observation_id].basis == "canonical_source_address"
        and attribution_by_id[item.observation_id].owner_path[-1].element_type
        == expected_owner_type
        for item in drawing_components
    )



@time_test
def test_fraction_resolver_preserves_competing_bar_geometry_without_sd05_candidate(
    tmp_path: Path,
) -> None:
    source = tmp_path / "competing-fractions.pdf"
    _competing_fraction_pdf(source)
    archive, spatial_map = _cached_captured_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)

    assert not any(
        item.structure_kind == "fraction" for item in result.structures
    )
    competing_decisions = [
        item for item in result.decisions
        if item.structure_kind == "fraction" and item.disposition == "ambiguous"
    ]
    assert len(competing_decisions) == 1
    assert "multiple candidate strokes" in competing_decisions[0].reason
    bar_ids = {
        item.observation_id
        for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    }
    assert bar_ids
    assert all(
        any(
            edge.relationship_kind == "cross_line_projection_overlap"
            and edge.source_observation_id == bar_id
            for edge in graph.candidates
        )
        for bar_id in bar_ids
    )


def _capture_m1b_generated_case(
    tmp_path: Path,
    case_id: str,
    *,
    one_owner: bool = True,
    separate_span_owners: bool = False,
) -> tuple[CaptureArchive, PageSpatialMap, CanonicalDocument, NotationRelationshipGraph]:
    repository_root = Path(__file__).resolve().parents[5]
    suite = (
        repository_root
        / "tests"
        / "fixtures"
        / "notation_pdf_generator"
        / "m1b_sd06_controlled_suite.json"
    )
    generated = tmp_path / "generated"
    subprocess.run(
        [
            sys.executable,
            str(repository_root / "scripts" / "generate_notation_test_pdfs.py"),
            "--input", str(suite),
            "--output-dir", str(generated),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    limits = _limits()
    source = generated / f"{case_id}.pdf"
    archive, spatial_map = _cached_captured_map(source, tmp_path, limits=limits)
    document = _document_with_owners(
        archive,
        one_owner=one_owner,
        separate_span_owners=separate_span_owners,
    )
    layout_map, graph = _cached_downstream(spatial_map, document)[:2]
    return archive, spatial_map, document, graph


def _characters_by_text(spatial_map: PageSpatialMap) -> dict[str, SpatialObservation]:
    return {
        item.text: item
        for item in spatial_map.observations
        if item.kind == "text_character" and item.text is not None
    }


def _normal_origin(
    origin: tuple[float, float],
    direction: tuple[float, float],
) -> float:
    return origin[0] * -direction[1] + origin[1] * direction[0]


@time_test
def test_sd06_mixed_font_sizes_preserve_one_horizontal_baseline(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "mixed_font_sizes_same_baseline"
    )
    selected = _characters_by_text(spatial_map)
    assert set("abcd") <= selected.keys()
    observations = {char: selected[char] for char in "abcd"}
    assert len({item.source_order[:2] for item in observations.values()}) == 1
    assert len({item.coordinate_space for item in observations.values()}) == 1
    assert all(item.origin is not None and item.bounds is not None for item in observations.values())

    positions = {
        item.observation_id: item for item in graph.script_positions
    }
    measured = {
        char: positions[item.observation_id]
        for char, item in observations.items()
    }
    assert len({item.owner_path for item in measured.values()}) == 1
    assert len({item.coordinate_space for item in measured.values()}) == 1
    direction = next(iter(measured.values())).writing_direction
    assert direction == pytest.approx((1.0, 0.0), abs=1e-6)

    expected_baseline = median(
        _normal_origin(item.origin, direction)
        for item in observations.values()
        if item.origin is not None
    )
    for char, observation in observations.items():
        position = measured[char]
        assert position.line_origin_reference_normal == pytest.approx(expected_baseline)
        assert position.normal_offset_from_line_reference == pytest.approx(
            _normal_origin(observation.origin, direction) - expected_baseline
        )
        assert abs(position.normal_offset_from_line_reference) <= 0.5


@time_test
def test_sd06_multi_character_raised_and_lowered_groups_keep_signed_offsets(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "multi_character_raised_lowered_groups"
    )
    selected = _characters_by_text(spatial_map)
    required = set("abcdef123ijk")
    assert required <= selected.keys()
    observations = {char: selected[char] for char in required}
    assert len({item.source_order[:2] for item in observations.values()}) == 1
    assert len({item.coordinate_space for item in observations.values()}) == 1
    assert all(item.origin is not None and item.bounds is not None for item in observations.values())

    positions = {
        item.observation_id: item for item in graph.script_positions
    }
    measured = {
        char: positions[item.observation_id]
        for char, item in observations.items()
    }
    assert len({item.owner_path for item in measured.values()}) == 1
    direction = next(iter(measured.values())).writing_direction
    ordinary_reference = median(
        _normal_origin(observations[char].origin, direction)
        for char in "abcdef"
        if observations[char].origin is not None
    )
    assert all(
        measured[char].line_origin_reference_normal == pytest.approx(ordinary_reference)
        for char in required
    )
    assert all(
        measured[char].normal_offset_from_line_reference < 0
        for char in "123"
    )
    assert all(
        measured[char].normal_offset_from_line_reference > 0
        for char in "ijk"
    )
    assert all(
        abs(measured[char].normal_offset_from_line_reference) <= 0.5
        for char in "abcdef"
    )


@time_test
def test_sd06_neutral_base_group_candidates_do_not_require_sd05_grammar(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "multi_character_raised_lowered_groups"
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)

    # Preserve the exact source tokenization while removing every SD-05 grammar
    # candidate. Recompute the candidate-set identity rather than passing a
    # deliberately inconsistent fixture to the resolver.
    grammar_free_payload = {
        "archive_id": candidate_set.archive_id,
        "source_index_sha256": candidate_set.source_index_sha256,
        "relationship_graph_id": candidate_set.relationship_graph_id,
        "page_number": candidate_set.page_number,
        "tokens": [
            item.model_dump(mode="json") for item in candidate_set.tokens
        ],
        "candidates": [],
        "terminal_dispositions": [
            item.model_dump(mode="json")
            for item in candidate_set.terminal_dispositions
        ],
        "source_text_observation_ids": list(candidate_set.source_text_observation_ids),
        "unconsumed_observation_ids": candidate_set.unconsumed_observation_ids,
        "rule_version": candidate_set.rule_version,
    }
    grammar_free_candidate_set = candidate_set.model_copy(update={
        "candidate_set_id": _notation_candidate_digest(grammar_free_payload),
        "candidates": (),
    })

    result = resolve_notation_candidates(
        spatial_map, graph, grammar_free_candidate_set
    )

    assert result.script_attachment_candidates
    raised_group = next(
        item for item in result.script_attachment_candidates
        if item.position == "raised"
        and tuple(
            token.text
            for token in candidate_set.tokens
            if token.token_id in item.script_token_ids
        ) == ("123",)
    )
    assert raised_group.disposition == "ambiguous"
    assert any(
        tuple(
            token.text for token in candidate_set.tokens
            if token.token_id in base.token_ids
        ) == ("abcdef",)
        and len(base.source_observation_ids) == 6
        for base in raised_group.base_candidates
    )
    assert raised_group.coordinate_space is not None
    assert raised_group.writing_direction == pytest.approx((1.0, 0.0))
    assert raised_group.measurement_status == "unqualified"
    assert resolve_notation_candidates(
        spatial_map, graph, grammar_free_candidate_set
    ).script_attachment_candidates == result.script_attachment_candidates
    # Neutral candidates are not promoted into accepted structures or SD-05
    # decisions merely because their geometric position is measurable.
    assert not result.structures
    assert not any(
        item.structure_kind == "script_attachment"
        for item in result.decisions
    )


@pytest.mark.parametrize(
    ("base_count", "expected_emitted_count", "complete"),
    [(255, 255, True), (256, 256, True), (257, 256, False)],
)
@time_test
def test_script_group_cap_preserves_prefix_and_exact_frontier(
    tmp_path: Path,
    base_count: int,
    expected_emitted_count: int,
    complete: bool,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    template = build_notation_candidate_set(spatial_map, graph).tokens[0]
    source_address_id = template.source_address_ids[0]
    owner_path = template.owner_path
    tokens: list[NotationToken] = []
    positions: list[SimpleNamespace] = []
    for index in range(base_count + 1):
        script_token = index == base_count
        token_id = f"{index + 1:064x}"
        observation_id = f"{index + 1001:064x}"
        text = "²" if script_token else "+"
        tokens.append(template.model_copy(update={
            "token_id": token_id,
            "source_observation_ids": (observation_id,),
            "source_order_start": (0, 0, index),
            "source_order_end": (0, 0, index),
            "source_range_start": index,
            "source_range_end": index + 1,
            "source_range_address_id": source_address_id,
            "source_address_ids": (source_address_id,),
            "text": text,
            "alternatives": _lexical_alternatives(text),
            "script_position_evidence_ids": (observation_id,) if script_token else (),
            "script_position_measurement_status": "unqualified",
        }))
        if script_token:
            positions.append(SimpleNamespace(
                observation_id=observation_id,
                coordinate_space="synthetic-test-space",
                writing_direction=(1.0, 0.0),
                writing_mode=None,
                normal_offset_from_line_reference=-1.0,
                normal_origin=-1.0,
                along_bounds=(float(index), float(index + 1)),
            ))

    edges = [
        SimpleNamespace(
            candidate_id=f"{index + 2001:064x}",
            relationship_kind="provider_sequence",
            source_observation_id=tokens[index].source_observation_ids[-1],
            target_observation_id=tokens[index + 1].source_observation_ids[0],
            owner_path=owner_path,
        )
        for index in range(len(tokens) - 1)
    ]
    enumeration_graph = SimpleNamespace(
        script_positions=tuple(positions),
        candidates=tuple(edges),
        enumeration_reports=graph.enumeration_reports,
    )
    candidate_set = SimpleNamespace(
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        tokens=tuple(tokens),
    )

    attachments, reports = _neutral_script_attachment_candidates(
        enumeration_graph, candidate_set
    )

    script_token_id = tokens[-1].token_id
    attachment = next(
        item for item in attachments
        if item.script_token_ids == (script_token_id,)
    )
    assert attachment.vertical_role == "upper"
    assert attachment.vertical_role_basis == "unicode_script"
    lower_script_token = tokens[-1].model_copy(update={
        "text": "ₓ",
        "alternatives": _lexical_alternatives("ₓ"),
    })
    mixed_script_token = tokens[-1].model_copy(update={
        "text": "⁺₂",
        "alternatives": _lexical_alternatives("⁺₂"),
    })
    assert lower_script_token.script_vertical_role == "lower"
    assert mixed_script_token.script_vertical_role is None
    report = next(
        item for item in reports
        if item.report_id in attachment.enumeration_report_ids
    )
    assert len(attachment.base_candidates) == expected_emitted_count
    assert report.emitted_count == expected_emitted_count
    assert report.emitted_candidate_ids == tuple(
        item.candidate_id for item in attachment.base_candidates
    )
    assert report.complete is complete
    if complete:
        assert attachment.disposition == "ambiguous"
        assert report.next_unprocessed_candidate_key is None
        assert report.reason_code is None
    else:
        assert attachment.disposition == "unresolved"
        assert report.limit_name == "max_base_alternatives_per_script_group"
        assert report.limit_value == 256
        assert report.attempted_count == 257
        assert report.last_examined_candidate_key is not None
        assert report.next_unprocessed_candidate_key is not None
        assert report.next_unprocessed_candidate_key[-1] == tokens[base_count - 1].token_id


@time_test
def test_script_group_rejects_mixed_coordinate_frames_across_owner_lines(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    template = build_notation_candidate_set(spatial_map, graph).tokens[0]
    source_address_id = template.source_address_ids[0]
    specifications = (
        ("x", (0, 0, 0), "coordinate-frame-a", 0.0),
        ("²", (0, 1, 0), "coordinate-frame-a", -1.0),
        ("ₓ", (0, 2, 0), "coordinate-frame-b", -1.0),
    )
    tokens: list[NotationToken] = []
    positions: list[SimpleNamespace] = []
    for index, (text, source_order, coordinate_space, normal_offset) in enumerate(
        specifications
    ):
        token_id = f"{index + 1:064x}"
        observation_id = f"{index + 3001:064x}"
        tokens.append(template.model_copy(update={
            "token_id": token_id,
            "source_observation_ids": (observation_id,),
            "source_order_start": source_order,
            "source_order_end": source_order,
            "source_range_start": index,
            "source_range_end": index + 1,
            "source_range_address_id": source_address_id,
            "source_address_ids": (source_address_id,),
            "text": text,
            "alternatives": _lexical_alternatives(text),
            "script_position_evidence_ids": (observation_id,),
            "script_position_measurement_status": "unqualified",
        }))
        positions.append(SimpleNamespace(
            observation_id=observation_id,
            coordinate_space=coordinate_space,
            writing_direction=(1.0, 0.0),
            writing_mode=None,
            normal_offset_from_line_reference=normal_offset,
            normal_origin=normal_offset,
            along_bounds=(float(index), float(index + 1)),
        ))
    edges = tuple(
        SimpleNamespace(
            candidate_id=f"{index + 4001:064x}",
            relationship_kind="provider_sequence",
            source_observation_id=tokens[index].source_observation_ids[0],
            target_observation_id=tokens[index + 1].source_observation_ids[0],
            owner_path=template.owner_path,
        )
        for index in range(len(tokens) - 1)
    )
    relationship_evidence = SimpleNamespace(
        script_positions=tuple(positions),
        candidates=edges,
        enumeration_reports=graph.enumeration_reports,
    )
    source_candidates = SimpleNamespace(
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        tokens=tuple(tokens),
    )

    attachments, _reports = _neutral_script_attachment_candidates(
        relationship_evidence, source_candidates
    )

    upper_token_id, lower_token_id = tokens[1].token_id, tokens[2].token_id
    assert tokens[1].source_order_start[:2] != tokens[2].source_order_start[:2]
    assert tokens[1].owner_path == tokens[2].owner_path
    assert any(item.script_token_ids == (upper_token_id,) for item in attachments)
    assert any(item.script_token_ids == (lower_token_id,) for item in attachments)
    assert not any(
        set(item.script_token_ids) == {upper_token_id, lower_token_id}
        for item in attachments
    )


@time_test
def test_text_marker_observations_share_one_consuming_owner(
    tmp_path: Path,
) -> None:
    source = tmp_path / "repeated-text-marker-observations.pdf"
    document_pdf = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document_pdf.new_page(width=260, height=180)
    page.insert_text((100, 45), "a", fontsize=12)
    page.insert_text((100, 100), "b", fontsize=12)
    page.insert_text((20, 72), "xyz", fontsize=12)
    document_pdf.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document_pdf.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    tokens_by_text = {item.text: item for item in candidate_set.tokens}
    numerator = tokens_by_text["a"]
    denominator = tokens_by_text["b"]
    marker = tokens_by_text["xyz"]
    assert len(marker.source_observation_ids) > 1

    claim_stage_result = run_notation_claim_stage(NotationClaimStageInput(
        archive=archive,
        source_index=build_source_observation_index(archive),
        candidate_set=candidate_set,
    ))
    claims_by_candidate = _p3_claims_by_candidate(
        claim_stage_result, spatial_map, candidate_set
    )
    assert claims_by_candidate is not None
    grammar_candidate_ids = tuple(sorted(
        item.candidate_id for item in candidate_set.candidates
    ))
    grammar_production_ids = tuple(sorted({
        production_id for item in candidate_set.candidates
        for production_id in item.grammar_production_ids
    })) or ("source_backed_expression_candidate",)
    structure = _structure(
        kind="fraction",
        owner_path=numerator.owner_path,
        observation_ids=(
            *numerator.source_observation_ids,
            *denominator.source_observation_ids,
            *marker.source_observation_ids,
        ),
        token_ids=(numerator.token_id, denominator.token_id),
        numerator_token_ids=(numerator.token_id,),
        denominator_token_ids=(denominator.token_id,),
        rule_id="repeated_text_marker_ownership_fixture",
        notation_candidate_ids=grammar_candidate_ids,
        grammar_production_ids=grammar_production_ids,
    )
    hypothesis = _structure_hypotheses(
        (structure,), spatial_map, graph, candidate_set, claims_by_candidate
    )[0]
    marker_references = [
        item for item in hypothesis.marker_role_references
        if item.source_token_id == marker.token_id
    ]
    assert len(marker_references) == len(marker.source_observation_ids)
    assert all(item.geometry_evidence_id is None for item in marker_references)
    assert hypothesis.direct_marker_token_ids == (marker.token_id,)

    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    observations_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    owner_paths_by_observation = {
        item.observation_id: item.owner_path
        for item in graph.owner_attributions
        if item.status == "attributed"
    }
    reports_by_id = {item.report_id: item for item in graph.enumeration_reports}
    ownership = _validate_structure_ownership(
        hypothesis.hypothesis_id,
        {hypothesis.hypothesis_id: hypothesis},
        tokens_by_id,
        observations_by_id,
        owner_paths_by_observation,
        candidate_set,
        claims_by_candidate,
        reports_by_id,
        (hypothesis.hypothesis_id,),
    )

    assert ownership.disposition == "valid"
    assert set(ownership.recursive_source_token_ids) == {
        numerator.token_id, denominator.token_id, marker.token_id,
    }


@time_test
def test_sd06_nested_script_candidates_preserve_parent_child_lineage(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "nested_script_candidate"
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    result = resolve_notation_candidates(spatial_map, graph, candidate_set)
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}

    def texts(token_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(tokens_by_id[item].text for item in token_ids)

    parent = next(
        item for item in result.script_attachment_candidates
        if texts(item.script_token_ids) == ("a",)
    )
    child = next(
        item for item in result.script_attachment_candidates
        if texts(item.script_token_ids) == ("b",)
    )
    assert parent.position == "raised"
    assert parent.disposition == "ambiguous"
    assert {
        texts(item.token_ids) for item in parent.base_candidates
    } == {("x",), ("b",)}

    assert child.position == "raised"
    assert child.disposition == "ambiguous"
    child_base = next(
        item for item in child.base_candidates
        if texts(item.token_ids) == ("a",)
    )
    assert texts(child_base.token_ids) == ("a",)
    assert child_base.relative_position == "lowered"
    assert child_base.parent_attachment_candidate_ids == (parent.candidate_id,)
    assert not result.structures
    assert resolve_notation_candidates(
        spatial_map, graph, candidate_set
    ).script_attachment_candidates == result.script_attachment_candidates


@time_test
def test_sd06_nested_script_candidates_support_opposite_global_position(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "nested_script_opposite_side_candidate"
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    result = resolve_notation_candidates(spatial_map, graph, candidate_set)
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    parent = next(
        item for item in result.script_attachment_candidates
        if tuple(tokens_by_id[token_id].text for token_id in item.script_token_ids)
        == ("a",)
    )
    child = next(
        item for item in result.script_attachment_candidates
        if tuple(tokens_by_id[token_id].text for token_id in item.script_token_ids)
        == ("b",)
    )

    assert parent.position == "raised"
    assert child.position == "lowered"
    assert child.disposition == "ambiguous"
    child_base = next(
        item for item in child.base_candidates
        if tuple(
            tokens_by_id[token_id].text for token_id in item.token_ids
        ) == ("a",)
    )
    assert tuple(
        tokens_by_id[token_id].text
        for token_id in child_base.token_ids
    ) == ("a",)
    assert child_base.relative_position == "lowered"
    assert child_base.parent_attachment_candidate_ids == (
        parent.candidate_id,
    )


@time_test
def test_sd06_nested_script_hierarchy_does_not_cross_owner_boundaries(
    tmp_path: Path,
) -> None:
    # The external base is in a separate provider block/owner. The script
    # owner also contains ordinary baseline text ("yz") so its local line
    # reference is established; whitespace separates that text from "ab".
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path,
        "nested_script_owner_boundary_negative",
        one_owner=False,
        separate_span_owners=False,
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    tokens_by_text = {item.text: item for item in candidate_set.tokens}
    assert {"x", "yz", " ", "ab"} <= tokens_by_text.keys()
    assert tokens_by_text["x"].owner_path != tokens_by_text["ab"].owner_path
    assert tokens_by_text["yz"].owner_path == tokens_by_text["ab"].owner_path

    result = resolve_notation_candidates(spatial_map, graph, candidate_set)
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    script_groups = [
        tuple(tokens_by_id[token_id].text for token_id in item.script_token_ids)
        for item in result.script_attachment_candidates
    ]

    # The local "yz" text establishes the reference; the external "x"
    # remains in another owner and cannot become the base of raised "ab".
    assert ("ab",) in script_groups
    ab_candidate = next(
        item for item in result.script_attachment_candidates
        if tuple(tokens_by_id[token_id].text for token_id in item.script_token_ids)
        == ("ab",)
    )
    assert all(
        tokens_by_id[token_id].owner_path == ab_candidate.owner_path
        for base in ab_candidate.base_candidates
        for token_id in base.token_ids
    )
    assert all(
        tokens_by_text["x"].token_id not in base.token_ids
        for base in ab_candidate.base_candidates
    )
    assert not result.structures


@time_test
def test_sd06_same_level_adjacent_scripts_remain_one_group_not_nested(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "nested_script_same_level_negative"
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    result = resolve_notation_candidates(spatial_map, graph, candidate_set)
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    script_groups = [
        tuple(tokens_by_id[token_id].text for token_id in item.script_token_ids)
        for item in result.script_attachment_candidates
    ]

    # Adjacent alphabetic characters are intentionally tokenized as one
    # whole token, so this checks grouping semantics without prescribing a
    # character-level token segmentation.
    assert ("ab",) in script_groups
    assert ("a",) not in script_groups
    assert ("b",) not in script_groups
    candidates_by_id = {
        item.candidate_id: item for item in result.script_attachment_candidates
    }
    for candidate in result.script_attachment_candidates:
        for base in candidate.base_candidates:
            for parent_id in base.parent_attachment_candidate_ids:
                parent = candidates_by_id[parent_id]
                assert set(parent.script_token_ids).issubset(base.token_ids)
    assert not result.structures


@time_test
def test_sd06_nested_script_with_competing_parent_preserves_ambiguity(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "nested_script_candidate"
    )
    characters = _characters_by_text(spatial_map)
    child_observation = characters["b"]
    alternative_base = characters["x"]
    predecessor_edges = [
        edge for edge in graph.candidates
        if edge.relationship_kind == "provider_sequence"
        and edge.target_observation_id == child_observation.observation_id
    ]
    assert len(predecessor_edges) == 1
    duplicate = predecessor_edges[0].model_copy(update={
        "candidate_id": "b" * 64,
        "source_observation_id": alternative_base.observation_id,
    })
    payload = graph.model_dump(mode="json")
    payload.pop("graph_id")
    payload["candidates"] = sorted(
        [
            *payload["candidates"],
            duplicate.model_dump(mode="json"),
        ],
        key=lambda item: item["candidate_id"],
    )
    ambiguous_graph = NotationRelationshipGraph.model_validate({
        **payload,
        "graph_id": _relationship_graph_identity_digest(payload),
    })
    candidate_set = build_notation_candidate_set(spatial_map, ambiguous_graph)
    result = resolve_notation_candidates(
        spatial_map, ambiguous_graph, candidate_set
    )
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}

    def texts(token_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(tokens_by_id[item].text for item in token_ids)

    parent = next(
        item for item in result.script_attachment_candidates
        if texts(item.script_token_ids) == ("a",)
    )
    child = next(
        item for item in result.script_attachment_candidates
        if texts(item.script_token_ids) == ("b",)
    )
    assert child.disposition == "ambiguous"
    assert {
        texts(item.token_ids) for item in child.base_candidates
    } == {("a",), ("x",), ("x", "a")}
    nested_alternative = next(
        item for item in child.base_candidates
        if texts(item.token_ids) == ("a",)
    )
    assert nested_alternative.parent_attachment_candidate_ids == (
        parent.candidate_id,
    )
    assert not result.structures


@time_test
def test_sd06_incompletely_measured_token_cannot_become_a_base_candidate(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "multi_character_raised_lowered_groups"
    )
    characters = _characters_by_text(spatial_map)
    missing_base_observation_id = characters["a"].observation_id
    payload = graph.model_dump(mode="json")
    payload.pop("graph_id")
    payload["script_positions"] = [
        item for item in payload["script_positions"]
        if item["observation_id"] != missing_base_observation_id
    ]
    payload["unmeasured_character_ids"] = sorted({
        *payload["unmeasured_character_ids"], missing_base_observation_id
    })
    payload["measurement_dispositions"] = sorted(
        [
            *payload["measurement_dispositions"],
            {
                "observation_id": missing_base_observation_id,
                "reason": "missing_origin",
                "detail": "test removes this character from the measured position inventory",
            },
        ],
        key=lambda item: item["observation_id"],
    )
    incomplete_graph = NotationRelationshipGraph.model_validate({
        **payload,
        "graph_id": _relationship_graph_identity_digest(payload),
    })
    candidate_set = build_notation_candidate_set(spatial_map, incomplete_graph)
    result = resolve_notation_candidates(spatial_map, incomplete_graph, candidate_set)
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    raised_candidates = [
        item for item in result.script_attachment_candidates
        if item.position == "raised"
        and "".join(
            tokens_by_id[token_id].text for token_id in item.script_token_ids
        ) == "123"
    ]
    assert raised_candidates
    assert any(
        missing_base_observation_id in base.source_observation_ids
        and not base.measurements
        for candidate in raised_candidates
        for base in candidate.base_candidates
    )


@pytest.mark.parametrize(
    ("offset", "expected_position"),
    [
        (-0.5, "raised"), (-0.500001, "raised"),
        (0.5, "lowered"), (0.500001, "lowered"),
    ],
)
@time_test
def test_sd06_neutral_baseline_band_has_explicit_inclusive_boundary(
    tmp_path: Path,
    offset: float,
    expected_position: str | None,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "horizontal_baseline_raised_lowered"
    )
    original_candidate_set = build_notation_candidate_set(spatial_map, graph)
    script_token = next(
        item for item in original_candidate_set.tokens if item.text == "2"
    )
    target_observation_id = script_token.source_observation_ids[0]
    payload = graph.model_dump(mode="json")
    payload.pop("graph_id")
    updated_positions = []
    for item in payload["script_positions"]:
        if item["observation_id"] == target_observation_id:
            item = {
                **item,
                "normal_origin": item["line_origin_reference_normal"] + offset,
                "normal_offset_from_line_reference": offset,
            }
        updated_positions.append(item)
    payload["script_positions"] = updated_positions
    adjusted_graph = NotationRelationshipGraph.model_validate({
        **payload,
        "graph_id": _relationship_graph_identity_digest(payload),
    })
    candidate_set = build_notation_candidate_set(spatial_map, adjusted_graph)
    result = resolve_notation_candidates(spatial_map, adjusted_graph, candidate_set)
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    target_candidates = [
        item for item in result.script_attachment_candidates
        if "".join(
            tokens_by_id[token_id].text for token_id in item.script_token_ids
        ) == "2"
    ]
    assert len(target_candidates) == 1
    assert target_candidates[0].position == expected_position


@time_test
def test_sd06_dominant_span_size_reference_resists_script_population_skew(
    tmp_path: Path,
) -> None:
    """A large displaced script run must not pull the ordinary baseline reference."""
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "median_reference_skew_challenge"
    )
    selected = _characters_by_text(spatial_map)
    required = set("abc12345678i")
    assert required <= selected.keys()
    observations = {char: selected[char] for char in required}
    assert len({item.source_order[:2] for item in observations.values()}) == 1

    positions = {
        item.observation_id: item for item in graph.script_positions
    }
    measured = {
        char: positions[item.observation_id]
        for char, item in observations.items()
    }
    direction = next(iter(measured.values())).writing_direction
    ordinary_reference = median(
        _normal_origin(observations[char].origin, direction)
        for char in "abc"
        if observations[char].origin is not None
    )
    all_character_reference = median(
        _normal_origin(item.origin, direction)
        for item in observations.values()
        if item.origin is not None
    )
    graph_reference = next(iter(measured.values())).line_origin_reference_normal

    # The ordinary source run uses the largest captured span size. Its
    # baseline remains stable even when the displaced script population has
    # more characters than the ordinary population.
    assert graph_reference == pytest.approx(ordinary_reference)
    assert abs(graph_reference - all_character_reference) > 1.0


@pytest.mark.parametrize("missing_evidence", ["origin", "bounds", "direction", "zero_direction"])
@time_test
def test_sd06_missing_or_invalid_geometry_is_left_unmeasured(
    tmp_path: Path,
    missing_evidence: str,
) -> None:
    _archive, spatial_map, document, _graph = _capture_m1b_generated_case(
        tmp_path, "horizontal_baseline_raised_lowered"
    )
    selected = _characters_by_text(spatial_map)
    target = selected["2"]
    observations = list(spatial_map.observations)
    if missing_evidence in {"origin", "bounds"}:
        observations = [
            item.model_copy(update={missing_evidence: None})
            if item.observation_id == target.observation_id else item
            for item in observations
        ]
    else:
        changed = []
        for item in observations:
            if item.kind != "text_block" or not item.source_order:
                changed.append(item)
                continue
            attributes = dict(item.attributes)
            line_geometry = [
                dict(line) for line in attributes.get("line_geometry", [])
            ]
            for line in line_geometry:
                if missing_evidence == "direction":
                    line.pop("direction", None)
                else:
                    line["direction"] = [0.0, 0.0]
            attributes["line_geometry"] = line_geometry
            changed.append(item.model_copy(update={"attributes": attributes}))
        observations = changed

    changed_map = spatial_map.model_copy(
        update={"observations": tuple(observations)}
    )
    layout_map = build_page_layout_map(changed_map)
    graph = build_notation_relationship_graph(
        changed_map, document, layout_map=layout_map
    )
    measured_ids = {item.observation_id for item in graph.script_positions}
    unmeasured_ids = set(graph.unmeasured_character_ids)

    if missing_evidence in {"origin", "bounds"}:
        assert target.observation_id in unmeasured_ids
        assert target.observation_id not in measured_ids
    else:
        character_ids = {
            item.observation_id for item in changed_map.observations
            if item.kind == "text_character"
        }
        assert character_ids <= unmeasured_ids
        assert not (character_ids & measured_ids)


@time_test
def test_sd06_conflicting_direction_records_are_not_silently_selected(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, document, _graph = _capture_m1b_generated_case(
        tmp_path, "horizontal_baseline_raised_lowered"
    )
    observations = []
    for item in spatial_map.observations:
        if item.kind != "text_block" or not item.source_order:
            observations.append(item)
            continue
        attributes = dict(item.attributes)
        line_geometry = [
            dict(line) for line in attributes.get("line_geometry", [])
        ]
        if line_geometry:
            contradictory = dict(line_geometry[0])
            direction = contradictory.get("direction", [1.0, 0.0])
            contradictory["direction"] = [-direction[0], -direction[1]]
            line_geometry.append(contradictory)
        attributes["line_geometry"] = line_geometry
        observations.append(item.model_copy(update={"attributes": attributes}))
    changed_map = spatial_map.model_copy(
        update={"observations": tuple(observations)}
    )
    layout_map = build_page_layout_map(changed_map)
    graph = build_notation_relationship_graph(
        changed_map, document, layout_map=layout_map
    )
    character_ids = {
        item.observation_id for item in changed_map.observations
        if item.kind == "text_character"
    }
    assert character_ids <= set(graph.unmeasured_character_ids)
    assert not character_ids.intersection(
        item.observation_id for item in graph.script_positions
    )


@time_test
def test_sd06_negative_controls_keep_geometry_separate_from_semantic_roles(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "semantic_negative_controls"
    )
    selected = [
        item for item in spatial_map.observations
        if item.kind == "text_character" and item.text in {"1", "s", "t", "2"}
    ]
    assert selected
    assert len({item.source_order[:2] for item in selected}) == 1
    positions = {
        item.observation_id: item for item in graph.script_positions
    }
    raised = [
        positions[item.observation_id]
        for item in selected
        if item.observation_id in positions
        and positions[item.observation_id].normal_offset_from_line_reference < -0.5
    ]
    assert raised
    assert all(
        not hasattr(position, "semantic_role")
        and not hasattr(position, "exponent_role")
        and not hasattr(position, "subscript_role")
        for position in graph.script_positions
    )
    serialized = graph.model_dump(mode="json")
    assert "semantic_role" not in serialized
    assert "exponent_role" not in serialized
    assert "subscript_role" not in serialized


@time_test
def test_sd06_ambiguous_base_predecessors_abstain_instead_of_selecting_one(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, document, graph = _capture_m1b_generated_case(
        tmp_path, "ambiguous_base_candidate"
    )
    characters = _characters_by_text(spatial_map)
    script_observation = characters["2"]
    alternative_base = characters["x"]
    predecessor_edges = [
        edge for edge in graph.candidates
        if edge.relationship_kind == "provider_sequence"
        and edge.target_observation_id == script_observation.observation_id
    ]
    assert len(predecessor_edges) == 1
    duplicate = predecessor_edges[0].model_copy(update={
        "candidate_id": "a" * 64,
        "source_observation_id": alternative_base.observation_id,
    })
    payload = graph.model_dump(mode="json")
    payload.pop("graph_id")
    payload["candidates"] = [
        *payload["candidates"],
        duplicate.model_dump(mode="json"),
    ]
    # Graph identity is computed over candidates in canonical candidate-ID
    # order; model_validate enforces that same canonical serialization.
    payload["candidates"] = sorted(
        payload["candidates"], key=lambda item: item["candidate_id"]
    )
    ambiguous_graph = NotationRelationshipGraph.model_validate({
        **payload,
        "graph_id": _relationship_graph_identity_digest(payload),
    })
    candidate_set = build_notation_candidate_set(spatial_map, ambiguous_graph)
    result = resolve_notation_candidates(
        spatial_map, ambiguous_graph, candidate_set
    )
    script_decisions = [
        item for item in result.decisions
        if item.structure_kind == "script_attachment"
        and script_observation.observation_id in item.source_observation_ids
    ]
    # The target script is stopped at the measurement-qualification gate.
    # Predecessor ambiguity belongs to the neutral candidate layer below; it
    # must not be emitted as an ambiguous semantic relation decision.
    assert len(script_decisions) == 1
    script_decision = script_decisions[0]
    assert script_decision.disposition == "unresolved"
    assert (
        "no source-supported baseline reference and measurement-uncertainty bound"
        in script_decision.reason
    )
    neutral_candidates = [
        item for item in result.script_attachment_candidates
        if script_observation.observation_id in item.script_observation_ids
    ]
    assert len(neutral_candidates) == 1
    assert neutral_candidates[0].disposition == "ambiguous"
    tokens_by_id = {
        token.token_id: token
        for token in candidate_set.tokens
    }
    neutral_base_texts = {
        "".join(tokens_by_id[token_id].text for token_id in base.token_ids)
        for base in neutral_candidates[0].base_candidates
    }
    assert {"x", "y"} <= neutral_base_texts
    assert not result.structures


@time_test
def test_sd06_owner_boundary_prevents_cross_owner_script_attachment(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path,
        "owner_boundary_script_candidate",
        one_owner=False,
    )
    characters = _characters_by_text(spatial_map)
    characters_of_interest = (characters["y"], characters["2"])
    attributions = {
        item.observation_id: item for item in graph.owner_attributions
    }
    owner_paths = {
        attributions[item.observation_id].owner_path
        for item in characters_of_interest
    }
    source_address_ids = {
        attributions[item.observation_id].source_address_id
        for item in characters_of_interest
    }
    assert len(source_address_ids) == 2
    assert len(owner_paths) == 2
    assert not any(
        edge.relationship_kind == "provider_sequence"
        and edge.source_observation_id == characters["y"].observation_id
        and edge.target_observation_id == characters["2"].observation_id
        for edge in graph.candidates
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    result = resolve_notation_candidates(spatial_map, graph, candidate_set)
    assert not result.structures
    assert not any(
        item.disposition == "accepted"
        and item.structure_kind == "script_attachment"
        for item in result.decisions
    )
    assert not any(
        characters["2"].observation_id in candidate.script_observation_ids
        and any(
            characters["y"].observation_id in base.source_observation_ids
            for base in candidate.base_candidates
        )
        for candidate in result.script_attachment_candidates
    )


@time_test
def test_sd06_rotated_text_projects_origins_and_bounds_in_both_directions(
    tmp_path: Path,
) -> None:
    repository_root = Path(__file__).resolve().parents[5]
    suite = (
        repository_root
        / "tests"
        / "fixtures"
        / "notation_pdf_generator"
        / "m1b_sd06_controlled_suite.json"
    )
    generated = tmp_path / "generated"
    subprocess.run(
        [
            sys.executable,
            str(repository_root / "scripts" / "generate_notation_test_pdfs.py"),
            "--input", str(suite),
            "--output-dir", str(generated),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    for case_id in ("rotated_latin_90", "rotated_latin_270"):
        source = generated / f"{case_id}.pdf"
        archive, spatial_map = _cached_captured_map(source, tmp_path)
        document = _document_with_owners(archive, one_owner=True)
        layout_map, graph, candidate_set = _cached_downstream(spatial_map, document)
        characters = [
            item for item in spatial_map.observations
            if item.kind == "text_character"
        ]
        assert characters
        assert len({item.source_order[:2] for item in characters}) == 1
        positions = {
            item.observation_id: item for item in graph.script_positions
        }
        assert set(item.observation_id for item in characters) <= positions.keys()
        direction = next(iter(positions.values())).writing_direction
        assert direction[0] == pytest.approx(0.0, abs=1e-6)
        assert abs(direction[1]) == pytest.approx(1.0, abs=1e-6)
        expected_reference = median(
            _normal_origin(item.origin, direction)
            for item in characters if item.origin is not None
        )
        for observation in characters:
            position = positions[observation.observation_id]
            assert observation.origin is not None and observation.bounds is not None
            assert position.along_origin == pytest.approx(
                observation.origin[0] * direction[0]
                + observation.origin[1] * direction[1]
            )
            assert position.normal_origin == pytest.approx(
                _normal_origin(observation.origin, direction)
            )
            assert position.line_origin_reference_normal == pytest.approx(
                expected_reference
            )
            assert position.normal_offset_from_line_reference == pytest.approx(
                _normal_origin(observation.origin, direction) - expected_reference
            )
            x0, y0, x1, y1 = observation.bounds
            projected = [
                (
                    x * direction[0] + y * direction[1],
                    x * -direction[1] + y * direction[0],
                )
                for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1))
            ]
            assert position.along_bounds == pytest.approx((
                min(point[0] for point in projected),
                max(point[0] for point in projected),
            ))
            assert position.normal_bounds == pytest.approx((
                min(point[1] for point in projected),
                max(point[1] for point in projected),
            ))


@pytest.mark.parametrize("contradiction", ["origin_outside_bbox", "reversed_bbox"])
@time_test
def test_sd06_contradictory_origin_or_bbox_evidence_is_not_measured(
    tmp_path: Path,
    contradiction: str,
) -> None:
    _archive, spatial_map, document, _graph = _capture_m1b_generated_case(
        tmp_path, "horizontal_baseline_raised_lowered"
    )
    target = _characters_by_text(spatial_map)["2"]
    observations = []
    for item in spatial_map.observations:
        if item.observation_id != target.observation_id:
            observations.append(item)
        elif contradiction == "origin_outside_bbox":
            observations.append(item.model_copy(update={"origin": (10_000.0, 10_000.0)}))
        else:
            assert item.bounds is not None
            x0, y0, x1, y1 = item.bounds
            observations.append(item.model_copy(update={"bounds": (x1, y1, x0, y0)}))
    changed_map = spatial_map.model_copy(
        update={"observations": tuple(observations)}
    )
    # Page-layout construction validates component bounds as an upstream contract.
    # Keep that map based on the original valid capture; this test injects malformed
    # geometry specifically at the notation-relationship boundary.
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        changed_map, document, layout_map=layout_map
    )
    assert target.observation_id in set(graph.unmeasured_character_ids)
    assert target.observation_id not in {
        item.observation_id for item in graph.script_positions
    }


@pytest.mark.parametrize(
    "case_id",
    [
        "footnote_negative_control",
        "ordinal_negative_control",
        "unit_negative_control",
    ],
)
@time_test
def test_sd06_semantic_negative_controls_do_not_resolve_geometry_alone(
    tmp_path: Path,
    case_id: str,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, case_id
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    result = resolve_notation_candidates(spatial_map, graph, candidate_set)
    assert not any(
        item.structure_kind == "script_attachment"
        for item in result.structures
    )
    if case_id == "unit_negative_control":
        assert "unit_candidate" in {
            alternative.kind
            for token in candidate_set.tokens if token.text == "m"
            for alternative in token.alternatives
        }
        assert all(
            "sd05.expression.juxtaposition.v1" not in item.grammar_production_ids
            and "sd05.expression.script_attachment.v1" not in item.grammar_production_ids
            for item in candidate_set.candidates
        )
        assert any(
            "unit lexical alternative preserved"
            in diagnostic
            for item in candidate_set.candidates
            for diagnostic in item.diagnostics
        )


@pytest.mark.parametrize(
    ("missing_evidence", "expected_reason"),
    [
        ("source_order", "missing_source_order"),
        ("coordinate_space", "missing_coordinate_space"),
        ("origin", "missing_origin"),
        ("bounds", "missing_bounds"),
        ("direction", "missing_or_conflicting_line_basis"),
        ("writing_mode", "missing_or_conflicting_line_basis"),
    ],
)
@time_test
def test_sd06_measurement_abstentions_have_reason_specific_identity_bound_dispositions(
    tmp_path: Path,
    missing_evidence: str,
    expected_reason: str,
) -> None:
    _archive, spatial_map, document, _graph = _capture_m1b_generated_case(
        tmp_path, "horizontal_baseline_raised_lowered"
    )
    target = _characters_by_text(spatial_map)["2"]
    observations = []
    for item in spatial_map.observations:
        if item.observation_id == target.observation_id:
            if missing_evidence == "source_order":
                item = item.model_copy(update={"source_order": ()})
            elif missing_evidence == "coordinate_space":
                item = item.model_copy(update={"coordinate_space": None})
            elif missing_evidence == "origin":
                item = item.model_copy(update={"origin": None})
            elif missing_evidence == "bounds":
                item = item.model_copy(update={"bounds": None})
        if missing_evidence in {"direction", "writing_mode"} and item.kind == "text_block":
            attributes = dict(item.attributes)
            line_geometry = [
                dict(line) for line in attributes.get("line_geometry", [])
            ]
            for line in line_geometry:
                line.pop(missing_evidence, None)
            attributes["line_geometry"] = line_geometry
            item = item.model_copy(update={"attributes": attributes})
        observations.append(item)

    changed_map = spatial_map.model_copy(update={"observations": tuple(observations)})
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        changed_map, document, layout_map=layout_map
    )
    dispositions = {
        item.observation_id: item for item in graph.measurement_dispositions
    }
    assert target.observation_id in dispositions
    assert dispositions[target.observation_id].reason == expected_reason
    assert target.observation_id in graph.unmeasured_character_ids
    assert graph.verify_identity()


@time_test
def test_sd06_position_measurements_retain_unqualified_reference_provenance(
    tmp_path: Path,
) -> None:
    _archive, spatial_map, _document, graph = _capture_m1b_generated_case(
        tmp_path, "mixed_font_sizes_same_baseline"
    )
    assert graph.script_positions
    assert all(
        item.measurement_uncertainty_status == "unavailable"
        and item.position_classification_status == "unqualified"
        and item.baseline_reference_method == "largest_span_font_size_cohort_median"
        and item.baseline_reference_observation_ids
        for item in graph.script_positions
    )

    observations = []
    for item in spatial_map.observations:
        if item.kind == "text_span":
            attributes = dict(item.attributes)
            style = dict(attributes.get("style", {}))
            style.pop("size", None)
            attributes["style"] = style
            item = item.model_copy(update={"attributes": attributes})
        observations.append(item)
    changed_map = spatial_map.model_copy(update={"observations": tuple(observations)})
    layout_map = build_page_layout_map(changed_map)
    changed_graph = build_notation_relationship_graph(
        changed_map, _document, layout_map=layout_map
    )
    assert changed_graph.script_positions
    assert all(
        item.baseline_reference_method == "all_character_median_unqualified"
        and item.measurement_uncertainty_status == "unavailable"
        and item.position_classification_status == "unqualified"
        for item in changed_graph.script_positions
    )
    assert all(
        item.baseline_reference_observation_ids
        for item in changed_graph.script_positions
    )
    assert changed_graph.verify_identity()


@time_test
def test_sd06_explicit_vertical_wmode_uses_local_axis_but_remains_unqualified(
    tmp_path: Path,
) -> None:
    """Synthetic line metadata checks basis math; it is not native-vertical qualification."""
    _archive, spatial_map, document, _graph = _capture_m1b_generated_case(
        tmp_path, "horizontal_baseline_raised_lowered"
    )
    observations = []
    for item in spatial_map.observations:
        if item.kind == "text_block":
            attributes = dict(item.attributes)
            line_geometry = [
                dict(line) for line in attributes.get("line_geometry", [])
            ]
            for line in line_geometry:
                line["direction"] = [0.0, 1.0]
                line["writing_mode"] = 1
            attributes["line_geometry"] = line_geometry
            item = item.model_copy(update={"attributes": attributes})
        observations.append(item)
    changed_map = spatial_map.model_copy(update={"observations": tuple(observations)})
    layout_map = build_page_layout_map(changed_map)
    graph = build_notation_relationship_graph(
        changed_map, document, layout_map=layout_map
    )
    assert graph.script_positions
    observations_by_id = {
        item.observation_id: item for item in changed_map.observations
    }
    for position in graph.script_positions:
        source = observations_by_id[position.observation_id]
        assert source.origin is not None
        assert position.writing_mode == 1
        assert position.writing_direction == pytest.approx((0.0, 1.0))
        assert position.along_origin == pytest.approx(source.origin[1])
        assert position.normal_origin == pytest.approx(-source.origin[0])
        assert position.position_classification_status == "unqualified"
        assert position.measurement_uncertainty_status == "unavailable"



@time_test
def test_c1_emits_page_relative_and_continuous_alignment_candidates_with_p2_provenance(
    tmp_path: Path,
) -> None:
    source = tmp_path / "c1-page-geometry.pdf"
    _sd18_multi_column_control_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    above_below = [
        item for item in graph.page_geometry_candidates
        if item.relationship_kind == "page_above_below"
    ]
    alignment = [
        item for item in graph.page_geometry_candidates
        if item.relationship_kind == "alignment_edge_proximity"
    ]
    assert above_below
    assert alignment
    assert spatial_map.page_frame is not None
    assert spatial_map.page_frame.page_rect_coordinate_space is not None
    assert spatial_map.page_frame.text_coordinate_space == "mupdf-top-left-y-down-unrotated"
    assert all(
        item.coordinate_space == spatial_map.page_frame.text_coordinate_space
        and item.measurement_labels["page_vertical_order"] == "source_above_target"
        and "vertical_interval_gap" in item.measurements
        and "horizontal_interval_overlap" in item.measurements
        for item in above_below
    )
    assert any(
        item.measurement_labels["exact_x_min_edge_alignment"] == "true"
        or item.measurement_labels["exact_x_max_edge_alignment"] == "true"
        for item in alignment
    )
    assert any(item.measurements["rectangle_separation"] > 0 for item in alignment)
    assert all(
        item.measurements["rectangle_separation"] >= 0
        and "x_min_edge_delta" in item.measurements
        and "x_max_edge_delta" in item.measurements
        and "y_min_edge_delta" in item.measurements
        and "y_max_edge_delta" in item.measurements
        and "nearest_edge_pair" in item.measurement_labels
        for item in alignment
    )
    observations_by_id = {item.observation_id: item for item in spatial_map.observations}
    for candidate in (*above_below, *alignment):
        for observation_id in (candidate.source_observation_id, candidate.target_observation_id):
            observation = observations_by_id[observation_id]
            assert observation.locator.p2_identity_key
            assert observation.locator.evidence_location is not None
            assert observation.locator.nested_path
    assert graph.verify_identity()
    changed_measurements = {
        **alignment[0].measurements,
        "rectangle_separation": alignment[0].measurements["rectangle_separation"] + 1.0,
    }
    tampered_geometry = alignment[0].model_copy(update={
        "measurements": changed_measurements,
    })
    tampered_graph = graph.model_copy(update={
        "page_geometry_candidates": tuple(
            tampered_geometry if item.candidate_id == alignment[0].candidate_id else item
            for item in graph.page_geometry_candidates
        ),
    })
    assert not tampered_graph.verify_identity()


@time_test
def test_c1_abstains_page_relative_relations_when_page_frame_is_incompatible(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    assert spatial_map.page_frame is not None
    assert spatial_map.page_geometry is not None
    # Preserve the geometry captured in the archive and the canonical document.
    # An absent text-frame label is valid metadata, but cannot qualify page-y
    # relations because the builder requires the exact captured y-down frame.
    unavailable_text_frame = spatial_map.page_frame.model_copy(update={
        "text_coordinate_space": None,
    })
    incompatible_map = type(spatial_map).model_validate({
        **spatial_map.model_dump(mode="python"),
        "page_frame": unavailable_text_frame,
    })
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(incompatible_map)
    graph = build_notation_relationship_graph(
        incompatible_map, document, layout_map=layout_map
    )
    assert not any(
        item.relationship_kind == "page_above_below"
        for item in graph.page_geometry_candidates
    )
    assert any(
        item.relationship_kind == "alignment_edge_proximity"
        for item in graph.page_geometry_candidates
    )


@time_test
def test_c2_row_hypotheses_preserve_mixed_size_bridge_membership_and_pairwise_geometry(
    tmp_path: Path,
) -> None:
    source = tmp_path / "mixed-size-row-bridge.pdf"
    _mixed_size_row_bridge_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    characters = {
        item.text: item for item in spatial_map.observations
        if item.kind == "text_character" and item.text in {"A", "B", "C", "D"}
    }
    assert set(characters) == {"A", "B", "C", "D"}
    drawing_components = [
        item for item in spatial_map.observations
        if item.kind == "drawing_component" and item.bounds is not None
    ]
    assert drawing_components
    bridge = max(
        drawing_components,
        key=lambda item: item.bounds[3] - item.bounds[1] if item.bounds else 0,
    )
    bridge_memberships = [
        item for item in graph.row_hypotheses
        if bridge.observation_id in item.member_observation_ids
    ]
    assert len(bridge_memberships) >= 2
    assert all(
        item.ambiguity_status == "competing_memberships"
        for item in bridge_memberships
    )
    assert all(item.owner_scope == "single_owner" for item in bridge_memberships)
    span_sizes = {
        item.attributes.get("style", {}).get("size")
        for item in spatial_map.observations
        if item.kind == "text_span" and isinstance(item.attributes.get("style"), dict)
    }
    assert 8 in span_sizes and 18 in span_sizes
    assert any(
        characters["A"].observation_id in item.member_observation_ids
        and characters["B"].observation_id in item.member_observation_ids
        for item in bridge_memberships
    )
    assert any(
        characters["C"].observation_id in item.member_observation_ids
        and characters["D"].observation_id in item.member_observation_ids
        for item in bridge_memberships
    )
    for hypothesis in bridge_memberships:
        expected_pair_count = len(hypothesis.interval_groups) * (
            len(hypothesis.interval_groups) - 1
        ) // 2
        assert len(hypothesis.pairwise_measurements) == expected_pair_count
        grouped_members = tuple(sorted(
            member_id
            for group in hypothesis.interval_groups
            for member_id in group.member_observation_ids
        ))
        assert grouped_members == hypothesis.member_observation_ids
        assert all(
            pair.normal_interval_overlap_upper > 0
            and pair.disposition in {"confirmed", "ambiguous"}
            for pair in hypothesis.pairwise_measurements
        )
        assert all(
            item.locator.nested_path
            and item.locator.p2_identity_key
            for observation_id in hypothesis.member_observation_ids
            for item in spatial_map.observations
            if item.observation_id == observation_id
        )


@time_test
def test_c1_c2_geometry_comparison_budget_fails_without_partial_graph(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    with pytest.raises(NotationEnumerationLimitError, match="max_geometry_comparisons"):
        build_notation_relationship_graph(
            spatial_map,
            document,
            layout_map=layout_map,
            max_geometry_comparisons=1,
        )



@time_test
def test_c1_c2_page_geometry_and_row_hypotheses_preserve_page_context_across_owners(
    tmp_path: Path,
) -> None:
    source = tmp_path / "cross-owner-row.pdf"
    _cross_owner_row_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=False)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    text_owner_paths = {
        item.owner_path
        for item in graph.owner_attributions
        if item.status == "attributed"
        and item.observation_id in {
            observation.observation_id for observation in spatial_map.observations
            if observation.kind == "text_character"
        }
    }
    assert len(text_owner_paths) >= 2
    cross_owner_geometry = [
        item for item in graph.page_geometry_candidates
        if item.source_owner_path != item.target_owner_path
    ]
    assert cross_owner_geometry
    assert any(
        item.relationship_kind == "alignment_edge_proximity"
        for item in cross_owner_geometry
    )
    assert any(
        item.relationship_kind == "page_above_below"
        for item in cross_owner_geometry
    )
    assert all(item.owner_scope == "single_owner" for item in graph.row_hypotheses)
    assert all(
        set(item.member_observation_ids).issubset(
            set(next(
                frame.contributing_observation_ids
                for frame in graph.writing_frames
                if frame.frame_id == item.writing_frame_id
            ))
        )
        for item in graph.row_hypotheses
    )

    # Page geometry may cross owners; equation-candidate edges remain bounded.
    attribution_by_id = {
        item.observation_id: item for item in graph.owner_attributions
    }
    assert all(
        attribution_by_id[item.source_observation_id].owner_path
        == attribution_by_id[item.target_observation_id].owner_path
        for item in graph.candidates
    )



@time_test
def test_c1_page_relative_relations_use_page_axes_for_rotated_english_text(
    tmp_path: Path,
) -> None:
    source = tmp_path / "c1-rotated-english.pdf"
    _non_line_of_sight_control_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    rotated_ids = {
        item.observation_id for item in spatial_map.observations
        if item.kind == "text_character" and item.text == "Z"
    }
    assert rotated_ids
    assert any(
        item.relationship_kind == "page_above_below"
        and (item.source_observation_id in rotated_ids or item.target_observation_id in rotated_ids)
        and item.measurement_labels["page_vertical_order"] == "source_above_target"
        for item in graph.page_geometry_candidates
    )



@time_test
def test_c1_edge_contact_and_diagonal_corner_proximity_keep_exact_measurements(
    tmp_path: Path,
) -> None:
    source = tmp_path / "edge-contact-corner.pdf"
    _edge_contact_and_corner_geometry_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    components = [
        item for item in spatial_map.observations
        if item.kind == "drawing_component" and item.bounds is not None
    ]
    assert len(components) >= 4
    left = next(item for item in components if item.bounds == (30.0, 30.0, 40.0, 40.0))
    touching = next(item for item in components if item.bounds == (40.0, 30.0, 50.0, 40.0))
    corner = next(item for item in components if item.bounds == (65.0, 60.0, 75.0, 70.0))
    below = next(item for item in components if item.bounds == (30.0, 40.0, 40.0, 50.0))
    contact = next(
        item for item in graph.page_geometry_candidates
        if item.relationship_kind == "alignment_edge_proximity"
        and {item.source_observation_id, item.target_observation_id}
        == {left.observation_id, touching.observation_id}
    )
    assert contact.measurements["horizontal_interval_overlap"] == 0
    assert contact.measurements["vertical_interval_overlap"] > 0
    assert contact.measurement_labels["nearest_edge_pair"] in {
        "source_x_max_to_target_x_min", "target_x_max_to_source_x_min",
    }
    vertical_contact = next(
        item for item in graph.page_geometry_candidates
        if item.relationship_kind == "page_above_below"
        and {item.source_observation_id, item.target_observation_id}
        == {left.observation_id, below.observation_id}
    )
    assert vertical_contact.measurements["vertical_interval_gap"] == 0
    assert vertical_contact.measurements["vertical_interval_overlap"] == 0
    assert not any(
        {left.observation_id, below.observation_id}.issubset(
            set(hypothesis.member_observation_ids)
        )
        for hypothesis in graph.row_hypotheses
    )
    diagonal = next(
        item for item in graph.page_geometry_candidates
        if item.relationship_kind == "alignment_edge_proximity"
        and corner.observation_id in {
            item.source_observation_id, item.target_observation_id,
        }
        and item.measurement_labels["neighbor_search_axes"] == "diagonal"
    )
    assert diagonal.measurements["horizontal_interval_overlap"] < 0
    assert diagonal.measurements["vertical_interval_overlap"] < 0
    assert diagonal.measurements["rectangle_separation"] > 0
    assert "+" in diagonal.measurement_labels["nearest_edge_pair"]



@time_test
def test_g02_correspondence_is_exact_reversible_and_iteration_order_invariant(
    tmp_path: Path,
) -> None:
    _archive, spatial_map = _captured_map(tmp_path)
    result = correlate_glyph_observations(spatial_map)
    correspondences, unmatched_raw, unmatched_trace, report = result

    assert report.complete
    assert report.producer_id == "notation_observation_correspondence"
    assert len({item.correspondence_id for item in correspondences}) == len(correspondences)
    assert all(
        item.disposition in {"unique_exact_candidate", "ambiguous"}
        for item in correspondences
    )
    assert not (
        {value for item in correspondences for value in item.rawdict_observation_ids}
        & set(unmatched_raw)
    )
    assert not (
        {value for item in correspondences for value in item.trace_observation_ids}
        & set(unmatched_trace)
    )

    shuffled = spatial_map.model_copy(
        update={"observations": tuple(reversed(spatial_map.observations))}
    )
    assert correlate_glyph_observations(shuffled) == result

    document = _document_with_owners(_archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    known_correspondence_ids = {
        item.correspondence_id for item in graph.correspondences
    }
    assert all(
        set(token.correspondence_ids).issubset(known_correspondence_ids)
        for token in candidate_set.tokens
    )


@time_test
def test_g02_correspondence_budget_aborts_without_partial_publication(
    tmp_path: Path,
) -> None:
    _archive, spatial_map = _captured_map(tmp_path)
    with pytest.raises(NotationEnumerationLimitError) as captured:
        correlate_glyph_observations(
            spatial_map, max_geometry_comparisons=1
        )
    assert captured.value.report.complete is False
    assert captured.value.report.reason_code == "comparison_budget_exhausted"
    assert captured.value.report.next_unprocessed_candidate_key is not None




@time_test
def test_g03_glyph_local_pair_measurements_are_bounded_and_source_derived(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    available = [
        item for item in spatial_map.observations
        if item.kind == "text_character"
        and item.glyph_geometry is not None
        and item.glyph_geometry.status == "available"
    ]
    assert available
    assert graph.writing_frames
    assert {
        item.producer_id for item in graph.enumeration_reports
    } == {"notation_observation_correspondence", "notation_row_hypotheses"}
    assert all(item.complete for item in graph.enumeration_reports)
    frame_ids = {item.frame_id for item in graph.writing_frames if item.status == "available"}
    assert frame_ids
    assert all(
        frame.condition_number is not None
        and frame.relative_numeric_error_bound is not None
        and frame.relative_numeric_error_bound < 1.0
        and frame.absolute_numeric_error_bound is not None
        for frame in graph.writing_frames if frame.status == "available"
    )
    assert any(
        item.common_writing_frame_id in frame_ids
        for item in graph.script_positions
    )
    assert all(
        group.normal_min_error_bound >= 0
        and group.normal_max_error_bound >= 0
        for row in graph.row_hypotheses for group in row.interval_groups
    )
    local_pairs = [
        item for item in graph.page_geometry_candidates
        if item.measurement_labels.get("glyph_local_frame_status") == "available"
    ]
    assert local_pairs
    assert all(
        item.measurements["glyph_local_relative_numeric_error_bound"] < 1.0
        and item.measurements["glyph_local_u_lower"] <= item.measurements["glyph_local_u"]
        <= item.measurements["glyph_local_u_upper"]
        and item.measurements["glyph_local_v_lower"] <= item.measurements["glyph_local_v"]
        <= item.measurements["glyph_local_v_upper"]
        for item in local_pairs
    )

    selected = None
    for base in available:
        for child in available:
            if base.observation_id == child.observation_id:
                continue
            values, labels = _glyph_local_pair_measurements(base, child)
            if labels.get("glyph_local_frame_status") == "available":
                selected = (base, child, values)
                break
        if selected is not None:
            break
    assert selected is not None
    base, child, original = selected
    angle = 0.37
    scale = 2.75
    cosine, sine = math.cos(angle), math.sin(angle)

    def transformed(observation):
        geometry = observation.glyph_geometry
        assert geometry is not None and geometry.corners_ul_ur_ll_lr is not None
        corners = tuple(
            (
                scale * (x * cosine - y * sine) + 1200.0,
                scale * (x * sine + y * cosine) - 340.0,
            )
            for x, y in geometry.corners_ul_ur_ll_lr
        )
        return observation.model_copy(update={
            "glyph_geometry": geometry.model_copy(update={
                "corners_ul_ur_ll_lr": corners,
            })
        })

    transformed_values, transformed_labels = _glyph_local_pair_measurements(
        transformed(base), transformed(child)
    )
    assert transformed_labels["glyph_local_frame_status"] == "available"
    for key in (
        "glyph_local_u", "glyph_local_v",
        "child_to_base_width_ratio", "child_to_base_height_ratio",
    ):
        assert transformed_values[key] == pytest.approx(original[key], rel=1e-9, abs=1e-9)


@time_test
def test_g04_policy_context_is_immutable_and_missing_font_metrics_are_unavailable(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    manifest = default_notation_policy_manifest()
    context = build_notation_policy_context(spatial_map, graph, manifest)
    policy = resolve_effective_math_policy(
        context, manifest,
        structure_family_id="script",
        role_ordered_font_face_keys=("SomeSubsetFont", "SomeSubsetFont"),
        owner_path=next(
            item.owner_path for item in graph.owner_attributions
            if item.status == "attributed" and item.owner_path
        ),
        source_reference_digest="a" * 64,
    )

    assert context.relationship_graph_id == graph.graph_id
    assert context.manifest_sha256 == manifest.manifest_sha256
    assert policy.family_id == "script"
    assert policy.font_profile_id == manifest.default_font_profile_id
    assert policy.metric_evidence_status == "unavailable"
    assert policy.decision_mode == "evidence_only"
    assert not manifest.font_aliases
    assert not manifest.qualified_threshold_set_refs
    assert len(manifest.font_profiles) == 1
    assert manifest.font_profiles[0].metric_evidence_status == "unavailable"
    rule_id = next(
        item.rule_id for item in manifest.rule_definitions
        if item.family_id == "script"
    )
    unavailable = policy.evaluate(
        rule_id, ("observation",), {"normal_offset": None},
        units={"normal_offset": "glyph_height"},
    )
    measured = policy.evaluate(
        rule_id, ("observation",), {"normal_offset": 0.25},
        units={"normal_offset": "glyph_height"},
    )
    assert unavailable.disposition == "unknown"
    assert measured.disposition == "evidence_only"
    assert measured.metric_evidence_status == "unavailable"




@time_test
def test_g02_retains_ligature_one_to_many_and_many_to_one_alternatives(
    tmp_path: Path,
) -> None:
    _archive, spatial_map = _captured_map(tmp_path)
    observations = list(spatial_map.observations)
    raw = next(item for item in observations if item.kind == "text_character")
    trace = sorted(
        (item for item in observations if item.kind == "text_trace_character"),
        key=lambda item: (item.locator.p2_identity_key, item.source_order),
    )
    trace_pair = next(
        (left, right)
        for left, right in zip(trace, trace[1:])
        if left.locator.p2_identity_key == right.locator.p2_identity_key
        and left.locator.nested_path[0] == right.locator.nested_path[0]
        and right.source_order[1] == left.source_order[1] + 1
        and left.origin is not None and right.bounds is not None
        and left.bounds is not None
    )
    left, right = trace_pair
    trace_font = left.attributes.get("font")
    assert isinstance(trace_font, str)
    union = (
        min(left.bounds[0], right.bounds[0]),
        min(left.bounds[1], right.bounds[1]),
        max(left.bounds[2], right.bounds[2]),
        max(left.bounds[3], right.bounds[3]),
    )
    raw_ligature = raw.model_copy(update={
        "text": "fi",
        "origin": left.origin,
        "bounds": union,
        "coordinate_space": left.coordinate_space,
        "attributes": {**raw.attributes, "rawdict_font_name": trace_font},
    })
    replacements = {
        raw.observation_id: raw_ligature,
        left.observation_id: left.model_copy(update={"text": "f"}),
        right.observation_id: right.model_copy(update={"text": "i"}),
    }
    one_to_many_map = spatial_map.model_copy(update={
        "observations": tuple(replacements.get(item.observation_id, item) for item in observations)
    })
    one_to_many = correlate_glyph_observations(one_to_many_map)[0]
    assert any(
        item.cardinality == "one_to_many"
        and item.rawdict_observation_ids == (raw.observation_id,)
        and set(item.trace_observation_ids) == {left.observation_id, right.observation_id}
        for item in one_to_many
    )

    raw_characters = sorted(
        (item for item in observations if item.kind == "text_character"),
        key=lambda item: (item.source_address_id or "", item.source_order),
    )
    raw_pair = next(
        (first, second)
        for first, second in zip(raw_characters, raw_characters[1:])
        if first.source_address_id == second.source_address_id
        and first.source_order[:3] == second.source_order[:3]
        and second.source_order[-1] == first.source_order[-1] + 1
        and first.origin is not None and second.bounds is not None
        and first.bounds is not None
    )
    first, second = raw_pair
    raw_font = raw.attributes.get("rawdict_font_name")
    if not isinstance(raw_font, str):
        raw_font = trace_font
    raw_union = (
        min(first.bounds[0], second.bounds[0]),
        min(first.bounds[1], second.bounds[1]),
        max(first.bounds[2], second.bounds[2]),
        max(first.bounds[3], second.bounds[3]),
    )
    trace_ligature = left.model_copy(update={
        "text": "fi",
        "origin": first.origin,
        "bounds": raw_union,
        "coordinate_space": first.coordinate_space,
        "attributes": {**left.attributes, "font": raw_font},
    })
    many_to_one_replacements = {
        first.observation_id: first.model_copy(update={
            "text": "f",
            "attributes": {**first.attributes, "rawdict_font_name": raw_font},
        }),
        second.observation_id: second.model_copy(update={
            "text": "i",
            "attributes": {**second.attributes, "rawdict_font_name": raw_font},
        }),
        left.observation_id: trace_ligature,
    }
    many_to_one_map = spatial_map.model_copy(update={
        "observations": tuple(
            many_to_one_replacements.get(item.observation_id, item)
            for item in observations
        )
    })
    many_to_one = correlate_glyph_observations(many_to_one_map)[0]
    assert any(
        item.cardinality == "many_to_one"
        and set(item.rawdict_observation_ids) == {first.observation_id, second.observation_id}
        and item.trace_observation_ids == (left.observation_id,)
        for item in many_to_one
    )


@time_test
def test_g02_preserves_competing_exact_alternatives_without_selecting_a_winner(
    tmp_path: Path,
) -> None:
    _archive, spatial_map = _captured_map(tmp_path)
    observations = list(spatial_map.observations)
    raw = next(item for item in observations if item.kind == "text_character")
    raw_font = raw.attributes.get("rawdict_font_name")
    assert isinstance(raw_font, str)
    trace = [
        item for item in observations if item.kind == "text_trace_character"
    ][:2]
    assert len(trace) == 2
    replacements = {
        item.observation_id: item.model_copy(update={
            "text": raw.text,
            "origin": raw.origin,
            "bounds": raw.bounds,
            "coordinate_space": raw.coordinate_space,
            "attributes": {**item.attributes, "font": raw_font},
        })
        for item in trace
    }
    ambiguous_map = spatial_map.model_copy(update={
        "observations": tuple(replacements.get(item.observation_id, item) for item in observations)
    })
    correspondences = correlate_glyph_observations(ambiguous_map)[0]
    ambiguous = next(
        item for item in correspondences
        if raw.observation_id in item.rawdict_observation_ids
        and set(trace_item.observation_id for trace_item in trace).issubset(
            set(item.trace_observation_ids)
        )
    )
    assert ambiguous.disposition == "ambiguous"
    assert len(ambiguous.alternatives) >= 2


def _layout_map_with_overlapping_region(layout_map: PageLayoutMap) -> PageLayoutMap:
    if layout_map.traversal.disposition == "observation_unavailable":
        raise ValueError("overlapping-region fixture requires available source hierarchy")
    source_region = next(
        item for item in layout_map.region_candidates
        if len(item.component_observation_ids) >= 2
    )
    second_anchor = next(
        item for item in source_region.component_observation_ids
        if item != source_region.anchor_observation_id
    )
    overlapping_region_id = _page_layout_digest({
        "archive_id": layout_map.archive_id,
        "source_index_sha256": layout_map.source_index_sha256,
        "page_number": layout_map.page_number,
        "anchor_observation_id": second_anchor,
        "component_observation_ids": source_region.component_observation_ids,
        "grouping_basis": source_region.grouping_basis,
        "rule_version": layout_map.rule_version,
    })
    overlapping_region = source_region.model_copy(update={
        "candidate_id": overlapping_region_id,
        "anchor_observation_id": second_anchor,
    })
    members = set(source_region.component_observation_ids)
    spatial_elements = tuple(
        item.model_copy(update={
            "region_candidate_ids": tuple(sorted({
                *item.region_candidate_ids, overlapping_region_id,
            })),
        }) if item.observation_id in members else item
        for item in layout_map.spatial_elements
    )
    observation_accounting = tuple(
        item.model_copy(update={
            "region_candidate_ids": tuple(sorted({
                *item.region_candidate_ids, overlapping_region_id,
            })),
        }) if item.observation_id in members else item
        for item in layout_map.observation_accounting
    )
    unresolved_region_ids = tuple(sorted({
        *layout_map.traversal.unresolved_region_candidate_ids,
        overlapping_region_id,
    }))
    traversal_disposition = (
        "partial" if layout_map.traversal.disposition == "ordered"
        else layout_map.traversal.disposition
    )
    traversal = layout_map.traversal.model_copy(update={
        "disposition": traversal_disposition,
        "unresolved_region_candidate_ids": unresolved_region_ids,
    })
    region_candidates = (*layout_map.region_candidates, overlapping_region)
    identity_payload = {
        "archive_id": layout_map.archive_id,
        "source_index_sha256": layout_map.source_index_sha256,
        "page_number": layout_map.page_number,
        "page_geometry": (
            layout_map.page_geometry.model_dump(mode="json")
            if layout_map.page_geometry is not None else None
        ),
        "page_frame": (
            layout_map.page_frame.model_dump(mode="json")
            if layout_map.page_frame is not None else None
        ),
        "spatial_elements": [item.model_dump(mode="json") for item in spatial_elements],
        "region_candidates": [item.model_dump(mode="json") for item in region_candidates],
        "column_candidates": [
            item.model_dump(mode="json") for item in layout_map.column_candidates
        ],
        "traversal": traversal.model_dump(mode="json"),
        "spatial_relationships": [
            item.model_dump(mode="json") for item in layout_map.spatial_relationships
        ],
        "canonical_region_references": [
            item.model_dump(mode="json")
            for item in layout_map.canonical_region_references
        ],
        "observation_accounting": [
            item.model_dump(mode="json") for item in observation_accounting
        ],
        "disposition": "partial",
        "producer": layout_map.producer,
        "rule_version": layout_map.rule_version,
    }
    return PageLayoutMap.model_validate({
        **layout_map.model_dump(mode="python"),
        "page_layout_id": _page_layout_digest(identity_payload),
        "spatial_elements": spatial_elements,
        "region_candidates": region_candidates,
        "traversal": traversal,
        "observation_accounting": observation_accounting,
        "disposition": "partial",
    })


@time_test
def test_relationship_graph_preserves_overlapping_region_memberships_and_row_union(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = _layout_map_with_overlapping_region(
        build_page_layout_map(spatial_map)
    )

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    region = layout_map.region_candidates[-1]
    observation_id = region.component_observation_ids[0]
    expected_memberships = next(
        set(item.region_candidate_ids)
        for item in layout_map.spatial_elements
        if item.observation_id == observation_id
    )
    references = tuple(
        reference.region_candidate_id
        for member_id, reference in graph.observation_page_regions
        if member_id == observation_id
    )
    assert set(references) == expected_memberships
    assert graph.observation_page_regions == tuple(sorted(
        graph.observation_page_regions,
        key=lambda item: (
            item[0], item[1].region_candidate_id,
            -1 if item[1].traversal_index is None else item[1].traversal_index,
            item[1].column_candidate_ids,
        ),
    ))
    for row in graph.row_hypotheses:
        expected_regions = tuple(sorted({
            reference.region_candidate_id
            for member_id, reference in graph.observation_page_regions
            if member_id in row.member_observation_ids
        }))
        assert row.page_region_candidate_ids == expected_regions
    assert graph.verify_identity()


@time_test
def test_region_and_row_provenance_change_request_and_joint_node_identity(
    tmp_path: Path,
) -> None:
    source = tmp_path / "region-row-identity.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=320, height=180)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    page.insert_text((32, 112), "y = 2", fontsize=12)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    base_layout = build_page_layout_map(spatial_map)
    overlap_layout = _layout_map_with_overlapping_region(base_layout)

    def run(layout_map, source_map=spatial_map):
        graph = build_notation_relationship_graph(
            source_map, document, layout_map=layout_map
        )
        candidate_set = build_notation_candidate_set(source_map, graph)
        resolution = resolve_notation_candidates(source_map, graph, candidate_set)
        result = reconstruct_notation_jointly(
            source_map, graph, candidate_set, resolution
        )
        nodes = tuple(
            node
            for artifact in result.artifacts
            if artifact.joint_graph is not None
            for node in artifact.joint_graph.nodes
            if node.kind == "geometry_candidate"
            and node.geometry_kind == "row_hypothesis"
        )
        return result, nodes

    base_result, base_nodes = run(base_layout)
    overlap_result, overlap_nodes = run(overlap_layout)
    base_requests = {
        (
            item.component_role, item.geometry_kind, item.token_ids,
            item.source_observation_ids, item.coordinate_space,
        ): item
        for item in base_result.geometry_seeded_parse_requests
        if item.geometry_kind == "row_hypothesis"
    }
    overlap_requests = {
        (
            item.component_role, item.geometry_kind, item.token_ids,
            item.source_observation_ids, item.coordinate_space,
        ): item
        for item in overlap_result.geometry_seeded_parse_requests
        if item.geometry_kind == "row_hypothesis"
    }
    shared_request_keys = set(base_requests) & set(overlap_requests)
    changed_request_pairs = [
        (base_requests[key], overlap_requests[key])
        for key in shared_request_keys
        if base_requests[key].page_region_candidate_ids
        != overlap_requests[key].page_region_candidate_ids
    ]
    assert changed_request_pairs
    for before, after in changed_request_pairs:
        assert before.request_id != after.request_id
        assert before.row_hypothesis_ids != after.row_hypothesis_ids

    base_nodes_by_key = {
        (
            item.geometry_kind, item.role, item.source_token_ids,
            item.source_observation_ids,
        ): item
        for item in base_nodes
    }
    overlap_nodes_by_key = {
        (
            item.geometry_kind, item.role, item.source_token_ids,
            item.source_observation_ids,
        ): item
        for item in overlap_nodes
    }
    shared_node_keys = set(base_nodes_by_key) & set(overlap_nodes_by_key)
    changed_node_pairs = [
        (base_nodes_by_key[key], overlap_nodes_by_key[key])
        for key in shared_node_keys
        if base_nodes_by_key[key].page_region_candidate_ids
        != overlap_nodes_by_key[key].page_region_candidate_ids
    ]
    assert changed_node_pairs
    for before, after in changed_node_pairs:
        assert before.node_id != after.node_id
        assert before.row_hypothesis_ids != after.row_hypothesis_ids
        assert before.coordinate_space == after.coordinate_space

    alternate_space_map = spatial_map.model_copy(update={
        "observations": tuple(
            item.model_copy(update={
                "coordinate_space": "alternate-local-coordinate-space",
            })
            for item in spatial_map.observations
        ),
    })
    alternate_space_layout = build_page_layout_map(alternate_space_map)
    alternate_space_result, alternate_space_nodes = run(
        alternate_space_layout, alternate_space_map
    )
    alternate_space_requests = {
        (
            item.component_role, item.geometry_kind, item.token_ids,
            item.source_observation_ids,
        ): item
        for item in alternate_space_result.geometry_seeded_parse_requests
        if item.geometry_kind == "row_hypothesis"
    }
    base_requests_by_source = {
        (
            item.component_role, item.geometry_kind, item.token_ids,
            item.source_observation_ids,
        ): item
        for item in base_result.geometry_seeded_parse_requests
        if item.geometry_kind == "row_hypothesis"
    }
    coordinate_request_pairs = [
        (base_requests_by_source[key], alternate_space_requests[key])
        for key in set(base_requests_by_source) & set(alternate_space_requests)
        if base_requests_by_source[key].coordinate_space
        != alternate_space_requests[key].coordinate_space
    ]
    assert coordinate_request_pairs
    assert all(
        before.request_id != after.request_id
        and after.coordinate_space == "alternate-local-coordinate-space"
        for before, after in coordinate_request_pairs
    )
    alternate_nodes_by_key = {
        (
            item.geometry_kind, item.role, item.source_token_ids,
            item.source_observation_ids,
        ): item
        for item in alternate_space_nodes
    }
    coordinate_node_pairs = [
        (base_nodes_by_key[key], alternate_nodes_by_key[key])
        for key in set(base_nodes_by_key) & set(alternate_nodes_by_key)
        if base_nodes_by_key[key].coordinate_space
        != alternate_nodes_by_key[key].coordinate_space
    ]
    assert coordinate_node_pairs
    assert all(
        before.node_id != after.node_id
        and after.coordinate_space == "alternate-local-coordinate-space"
        for before, after in coordinate_node_pairs
    )


@pytest.mark.parametrize("owner_scope", ["cross_owner", "contains_unattributed"])
@time_test
def test_row_hypotheses_with_mixed_or_missing_ownership_do_not_seed_requests(
    tmp_path: Path,
    owner_scope: str,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    row = graph.row_hypotheses[0]
    contextual_row = row.model_copy(update={"owner_scope": owner_scope})
    contextual_graph = graph.model_copy(update={
        "row_hypotheses": tuple(
            contextual_row if item.hypothesis_id == row.hypothesis_id else item
            for item in graph.row_hypotheses
        ),
    })

    specs = _geometry_seed_specs(
        spatial_map, contextual_graph, candidate_set, resolution
    )

    assert any(spec["candidate_id"] != row.hypothesis_id for spec in specs)
    assert not any(
        spec["geometry_kind"] == "row_hypothesis"
        and spec["candidate_id"] == row.hypothesis_id
        for spec in specs
    )


@time_test
def test_identical_geometry_in_distinct_owners_never_shares_a_seed(
    tmp_path: Path,
) -> None:
    source = tmp_path / "overlapping-owner-geometry.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=320, height=140)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=False)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    owner_by_observation = {
        item.observation_id: item for item in graph.owner_attributions
    }
    coincident_pairs = [
        (left.observation_id, right.observation_id)
        for index, left in enumerate(spatial_map.observations)
        for right in spatial_map.observations[index + 1:]
        if left.kind == "text_character"
        and right.kind == "text_character"
        and left.text == right.text
        and left.bounds == right.bounds
        and owner_by_observation[left.observation_id].owner_path
        != owner_by_observation[right.observation_id].owner_path
    ]
    assert coincident_pairs

    specs = _geometry_seed_specs(
        spatial_map, graph, candidate_set, resolution
    )

    for spec in specs:
        owner_key = tuple(
            (item.element_id, item.element_type) for item in spec["owner_path"]
        )
        assert all(
            owner_by_observation[observation_id].status == "attributed"
            and tuple(
                (item.element_id, item.element_type)
                for item in owner_by_observation[observation_id].owner_path
            ) == owner_key
            for observation_id in spec["source_observation_ids"]
        )
    assert not any(
        left_id in spec["source_observation_ids"]
        and right_id in spec["source_observation_ids"]
        for spec in specs
        for left_id, right_id in coincident_pairs
    )


@time_test
def test_geometry_request_spans_multiple_rows_and_regions_with_one_owner_and_frame(
    tmp_path: Path,
) -> None:
    source = tmp_path / "multi-row-scope.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=320, height=180)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    page.insert_text((32, 112), "y = 2", fontsize=12)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    observation_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    region_ids_by_observation: dict[str, set[str]] = defaultdict(set)
    for observation_id, reference in graph.observation_page_regions:
        region_ids_by_observation[observation_id].add(reference.region_candidate_id)
    text_row_members = [
        (row, observation_by_id[observation_id])
        for row in graph.row_hypotheses
        for observation_id in row.member_observation_ids
        if observation_id in observation_by_id
        and observation_by_id[observation_id].kind == "text_character"
        and region_ids_by_observation.get(observation_id)
    ]
    pair = next(
        (
            (left_row, left_observation, right_row, right_observation)
            for left_row, left_observation in text_row_members
            for right_row, right_observation in text_row_members
            if left_row.hypothesis_id != right_row.hypothesis_id
            and left_observation.coordinate_space == right_observation.coordinate_space
            and region_ids_by_observation[left_observation.observation_id].isdisjoint(
                region_ids_by_observation[right_observation.observation_id]
            )
        ),
        None,
    )
    assert pair is not None
    _left_row, left_observation, _right_row, right_observation = pair
    token_by_observation = {
        observation_id: token
        for token in candidate_set.tokens
        for observation_id in token.source_observation_ids
    }
    base_token = token_by_observation[left_observation.observation_id]
    script_token = token_by_observation[right_observation.observation_id]
    base_candidate = NeutralScriptBaseCandidate(
        candidate_id="b" * 64,
        token_ids=(base_token.token_id,),
        source_observation_ids=(left_observation.observation_id,),
        candidate_edge_ids=("c" * 64,),
        relative_position="raised",
    )
    script_candidate = NeutralScriptAttachmentCandidate(
        candidate_id="a" * 64,
        owner_path=base_token.owner_path,
        script_token_ids=(script_token.token_id,),
        script_observation_ids=(right_observation.observation_id,),
        position="raised",
        coordinate_space=left_observation.coordinate_space,
        writing_direction=(1.0, 0.0),
        disposition="candidate",
        base_candidates=(base_candidate,),
        rule_id="test_source_order_candidate",
        reason="test-only source-backed hypothesis across two rows",
    )
    resolution = resolution.model_copy(update={
        "script_attachment_candidates": (
            *resolution.script_attachment_candidates, script_candidate,
        ),
    })

    result = reconstruct_notation_jointly(
        spatial_map, graph, candidate_set, resolution
    )

    request = next(
        item for item in result.geometry_seeded_parse_requests
        if item.geometry_candidate_id == script_candidate.candidate_id
        and item.component_role == "attachment"
    )
    assert len(request.row_hypothesis_ids) >= 2
    assert len(request.page_region_candidate_ids) >= 2
    assert request.coordinate_space == left_observation.coordinate_space
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    assert request.token_ids == tuple(sorted(
        request.token_ids,
        key=lambda token_id: (tokens_by_id[token_id].source_order_start, token_id),
    ))


@time_test
def test_geometry_request_budget_retains_processed_requests_and_marks_partial_coverage(
    tmp_path: Path,
) -> None:
    source = tmp_path / "bounded-region-requests.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=320, height=180)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    page.insert_text((32, 112), "y = 2", fontsize=12)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    assert len(_geometry_seed_specs(
        spatial_map, graph, candidate_set, resolution
    )) > 1

    result = reconstruct_notation_jointly(
        spatial_map,
        graph,
        candidate_set,
        resolution,
        max_geometry_seeded_parse_requests=1,
    )

    assert len(result.geometry_seeded_parse_requests) == 1
    assert result.unprocessed_geometry_candidate_ids
    assert result.resource_limit_exceeded
    assert result.region_coverage_disposition == "partial"
    assert "region_hypothesis_budget_exhausted" in result.region_coverage_reasons


@time_test
def test_region_coverage_is_unavailable_without_blocking_local_candidates(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map).model_copy(update={
        "disposition": "observation_unavailable",
        "traversal": PageLayoutTraversal(disposition="observation_unavailable"),
    })

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    assert graph.candidates
    assert graph.scope_qualification.region_coverage_disposition == "unavailable"
    assert "layout_observation_unavailable" in graph.scope_qualification.region_coverage_reasons
    assert graph.scope_qualification.global_resolution_eligible


@time_test
def test_row_budget_exhaustion_preserves_emitted_hypotheses_and_marks_partial_coverage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    baseline = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    assert baseline.row_hypotheses
    processed_row = baseline.row_hypotheses[0]
    report = _relationship_enumeration_report(
        spatial_map,
        producer_id="notation_row_hypotheses",
        attempted_count=11,
        emitted_candidate_ids=(processed_row.hypothesis_id,),
        last_examined_candidate_key=processed_row.member_observation_ids,
        next_unprocessed_candidate_key=("frontier",),
        limit_value=10,
        complete=False,
        reason_code="row_hypothesis_budget_exhausted",
    )

    def exhaust_row_budget(*_args, **_kwargs):
        raise NotationEnumerationLimitError(
            report, partial_results=(processed_row,)
        )

    monkeypatch.setattr(
        "learning_platform.pipeline.v1.specialists.notation_relationships._row_hypotheses_for_group",
        exhaust_row_budget,
    )
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    assert processed_row.hypothesis_id in {
        item.hypothesis_id for item in graph.row_hypotheses
    }
    incomplete = next(
        item for item in graph.enumeration_reports
        if item.producer_id == "notation_row_hypotheses"
    )
    assert not incomplete.complete
    assert incomplete.next_unprocessed_candidate_key == ("frontier",)
    assert graph.scope_qualification.region_coverage_disposition == "partial"
    assert "region_hypothesis_budget_exhausted" in graph.scope_qualification.region_coverage_reasons


@time_test
def test_relationship_graph_membership_is_deterministic_under_shuffled_inputs(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    baseline = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    baseline_candidates = build_notation_candidate_set(spatial_map, baseline)
    baseline_resolution = resolve_notation_candidates(
        spatial_map, baseline, baseline_candidates
    )
    baseline_reconstruction = reconstruct_notation_jointly(
        spatial_map, baseline, baseline_candidates, baseline_resolution
    )
    shuffled_spatial_map = spatial_map.model_copy(update={
        "observations": tuple(reversed(spatial_map.observations)),
    })
    shuffled_layout_map = layout_map.model_copy(update={
        "spatial_elements": tuple(reversed(layout_map.spatial_elements)),
        "observation_accounting": tuple(reversed(layout_map.observation_accounting)),
    })

    shuffled = build_notation_relationship_graph(
        shuffled_spatial_map, document, layout_map=shuffled_layout_map
    )
    shuffled_candidates = build_notation_candidate_set(shuffled_spatial_map, shuffled)
    shuffled_resolution = resolve_notation_candidates(
        shuffled_spatial_map, shuffled, shuffled_candidates
    )
    shuffled_reconstruction = reconstruct_notation_jointly(
        shuffled_spatial_map, shuffled, shuffled_candidates, shuffled_resolution
    )

    assert shuffled.graph_id == baseline.graph_id
    assert shuffled.observation_page_regions == baseline.observation_page_regions
    assert shuffled.row_hypotheses == baseline.row_hypotheses
    assert shuffled_candidates == baseline_candidates
    assert (
        shuffled_reconstruction.geometry_seeded_parse_requests
        == baseline_reconstruction.geometry_seeded_parse_requests
    )
    baseline_joint_nodes = tuple(sorted(
        (
            node.model_dump(mode="json")
            for artifact in baseline_reconstruction.artifacts
            if artifact.joint_graph is not None
            for node in artifact.joint_graph.nodes
        ),
        key=lambda item: item["node_id"],
    ))
    shuffled_joint_nodes = tuple(sorted(
        (
            node.model_dump(mode="json")
            for artifact in shuffled_reconstruction.artifacts
            if artifact.joint_graph is not None
            for node in artifact.joint_graph.nodes
        ),
        key=lambda item: item["node_id"],
    ))
    assert shuffled_joint_nodes == baseline_joint_nodes


@time_test
def test_drawing_line_candidates_retain_exact_parent_paint_context_without_seqno_join(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    component = next(
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    )
    parent_by_component, unavailable = _drawing_parent_index(spatial_map)
    parent = parent_by_component[component.observation_id]
    assert component.observation_id not in unavailable
    assert parent.source_address_id == component.source_address_id
    assert parent.locator.p2_identity_key == component.locator.p2_identity_key
    assert parent.locator.evidence_location == component.locator.evidence_location
    assert component.locator.nested_path[:2] == ("payload", "items")
    assert type(component.locator.nested_path[2]) is int
    assert component.attributes.get("width") is None

    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    line_edges = [
        item for item in graph.candidates
        if item.source_observation_id == component.observation_id
        and item.relationship_kind == "cross_line_projection_overlap"
    ]
    assert line_edges
    line_edge = line_edges[0]
    assert line_edge.source_parent_drawing_observation_id == parent.observation_id
    assert line_edge.source_parent_provenance_status == "available"
    assert line_edge.measurements["line_dx"] == pytest.approx(130.0)
    assert line_edge.measurements["line_dy"] == 0.0
    assert line_edge.measurements["line_length"] == pytest.approx(130.0)
    assert line_edge.measurements["drawing_along_extent"] == pytest.approx(130.0)
    assert line_edge.measurements["drawing_normal_extent"] == 0.0
    assert line_edge.measurement_labels["line_projection_basis"] == (
        "existing_text_line_direction_and_normal"
    )
    assert line_edge.measurements["line_unit_x"] == pytest.approx(1.0)
    assert line_edge.measurements["line_unit_y"] == 0.0
    assert line_edge.measurements["provider_stroke_width"] == pytest.approx(
        float(parent.attributes["width"])
    )
    assert line_edge.measurement_labels["source_parent_paint_context"] == (
        "exact_drawing_observation_reference"
    )
    assert "width" in line_edge.measurement_labels["source_parent_paint_fields"]
    assert line_edge.measurement_labels["source_parent_source_address_id"] == (
        parent.source_address_id
    )
    assert json.loads(line_edge.measurement_labels["source_parent_p2_identity_key"]) == (
        list(parent.locator.p2_identity_key)
    )
    assert json.loads(line_edge.measurement_labels["source_parent_evidence_location"]) == (
        parent.locator.evidence_location.model_dump(mode="json")
    )
    assert line_edge.measurement_labels["source_component_index"] == str(
        component.locator.nested_path[2]
    )
    assert "width" not in component.attributes
    page_geometry_edge = next(
        item for item in graph.page_geometry_candidates
        if component.observation_id in {
            item.source_observation_id, item.target_observation_id,
        }
    )
    if page_geometry_edge.source_observation_id == component.observation_id:
        assert page_geometry_edge.source_parent_drawing_observation_id == parent.observation_id
        assert page_geometry_edge.measurement_labels["source_component_points_basis"] == (
            "provider_line_endpoints"
        )
    else:
        assert page_geometry_edge.target_parent_drawing_observation_id == parent.observation_id
        assert page_geometry_edge.measurement_labels["target_component_points_basis"] == (
            "provider_line_endpoints"
        )

    bboxlog_sequences = {
        item.attributes.get("paint_sequence")
        for item in spatial_map.observations
        if item.kind == "bboxlog_event"
    }
    changed_parent = parent.model_copy(update={
        "attributes": {**parent.attributes, "seqno": 999_999},
    })
    changed_spatial_map = spatial_map.model_copy(update={
        "observations": tuple(
            changed_parent if item.observation_id == parent.observation_id else item
            for item in spatial_map.observations
        ),
    })
    changed_parent_index, changed_reasons = _drawing_parent_index(changed_spatial_map)
    assert changed_reasons == unavailable
    assert changed_parent_index[component.observation_id].observation_id == parent.observation_id
    assert 999_999 not in bboxlog_sequences
    changed_graph = build_notation_relationship_graph(
        changed_spatial_map,
        document,
        layout_map=build_page_layout_map(changed_spatial_map),
    )
    assert changed_graph.graph_id == graph.graph_id

    changed_width_parent = parent.model_copy(update={
        "attributes": {**parent.attributes, "width": 1.7},
    })
    changed_width_map = spatial_map.model_copy(update={
        "observations": tuple(
            changed_width_parent if item.observation_id == parent.observation_id else item
            for item in spatial_map.observations
        ),
    })
    changed_width_graph = build_notation_relationship_graph(
        changed_width_map,
        document,
        layout_map=build_page_layout_map(changed_width_map),
    )
    changed_width_edge = next(
        item for item in changed_width_graph.candidates
        if item.source_observation_id == component.observation_id
        and item.relationship_kind == "cross_line_projection_overlap"
    )
    assert changed_width_edge.measurements["provider_stroke_width"] == pytest.approx(1.7)
    assert changed_width_graph.graph_id != graph.graph_id


@time_test
def test_drawing_parent_lookup_rejects_missing_and_duplicate_parents_without_dropping_children(
    tmp_path: Path,
) -> None:
    _archive, spatial_map = _captured_map(tmp_path)
    component = next(
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
    )
    parent_by_component, _reasons = _drawing_parent_index(spatial_map)
    parent = parent_by_component[component.observation_id]

    missing_parent_map = spatial_map.model_copy(update={
        "observations": tuple(
            item for item in spatial_map.observations
            if item.observation_id != parent.observation_id
        ),
    })
    missing_index, missing_reasons = _drawing_parent_index(missing_parent_map)
    assert any(
        item.observation_id == component.observation_id
        for item in missing_parent_map.observations
    )
    assert component.observation_id not in missing_index
    assert missing_reasons[component.observation_id] == "drawing_parent_not_found"

    duplicate_parent = parent.model_copy(update={"observation_id": "f" * 64})
    duplicate_parent_map = spatial_map.model_copy(update={
        "observations": (*spatial_map.observations, duplicate_parent),
    })
    duplicate_index, duplicate_reasons = _drawing_parent_index(duplicate_parent_map)
    assert component.observation_id not in duplicate_index
    assert duplicate_reasons[component.observation_id] == "drawing_parent_ambiguous"

    text_character = next(
        item for item in spatial_map.observations if item.kind == "text_character"
    )
    _values, missing_labels, missing_parent_references = _drawing_candidate_evidence(
        component,
        text_character,
        measurements={},
        measurement_labels={},
        drawing_parent_by_component=missing_index,
        drawing_parent_unavailable_reasons=missing_reasons,
    )
    assert missing_parent_references[:2] == (None, "unavailable")
    assert missing_labels["source_parent_unavailable_reason"] == "drawing_parent_not_found"
    _values, duplicate_labels, duplicate_parent_references = _drawing_candidate_evidence(
        component,
        text_character,
        measurements={},
        measurement_labels={},
        drawing_parent_by_component=duplicate_index,
        drawing_parent_unavailable_reasons=duplicate_reasons,
    )
    assert duplicate_parent_references[:2] == (None, "unavailable")
    assert duplicate_labels["source_parent_unavailable_reason"] == "drawing_parent_ambiguous"


@time_test
def test_same_bounds_drawing_records_keep_distinct_exact_parents(tmp_path: Path) -> None:
    source = tmp_path / "same-bounds-drawings.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=240, height=160)
    page.draw_line((40, 70), (180, 70), color=(0, 0, 0), width=0.5)
    page.draw_line((40, 70), (180, 70), color=(0, 0, 0), width=1.5)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    _archive, spatial_map = _capture_spatial_map(source, tmp_path)

    components = [
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    ]
    assert len(components) >= 2
    parent_by_component, reasons = _drawing_parent_index(spatial_map)
    same_bounds_pair = next(
        (left, right) for index, left in enumerate(components)
        for right in components[index + 1:]
        if left.bounds == right.bounds
        and parent_by_component[left.observation_id].observation_id
        != parent_by_component[right.observation_id].observation_id
    )
    left, right = same_bounds_pair
    left_parent = parent_by_component[left.observation_id]
    right_parent = parent_by_component[right.observation_id]
    assert left_parent.source_address_id != right_parent.source_address_id
    assert left_parent.locator.p2_identity_key != right_parent.locator.p2_identity_key
    assert left_parent.attributes["width"] == pytest.approx(0.5)
    assert right_parent.attributes["width"] == pytest.approx(1.5)
    assert not reasons


@time_test
def test_degenerate_lines_and_non_line_primitives_keep_neutral_measurement_bases(
    tmp_path: Path,
) -> None:
    _archive, spatial_map = _captured_map(tmp_path)
    line = next(
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    )
    parent_by_component, reasons = _drawing_parent_index(spatial_map)
    parent = parent_by_component[line.observation_id]
    text_character = next(
        item for item in spatial_map.observations if item.kind == "text_character"
    )

    line_values, line_labels, _parents = _drawing_candidate_evidence(
        line,
        text_character,
        measurements={},
        measurement_labels={},
        drawing_parent_by_component=parent_by_component,
        drawing_parent_unavailable_reasons=reasons,
        text_direction=(1.0, 0.0),
    )
    assert line.bounds is not None and line.bounds[1] == line.bounds[3]
    assert line_values["line_length"] > 0.0
    assert line_values["drawing_normal_extent"] == 0.0
    assert line_labels["line_points_basis"] == "provider_line_endpoints"
    assert line_labels["provider_stroke_width_basis"] == "exact_parent_drawing_width"

    line_points = line.attributes["provider_component_points"]
    zero_point = line_points[0]
    degenerate_line = line.model_copy(update={
        "bounds": (zero_point[0], zero_point[1], zero_point[0], zero_point[1]),
        "attributes": {
            **line.attributes,
            "provider_component_points": [zero_point, zero_point],
        },
    })
    degenerate_values, _degenerate_labels, _parents = _drawing_candidate_evidence(
        degenerate_line,
        text_character,
        measurements={},
        measurement_labels={},
        drawing_parent_by_component=parent_by_component,
        drawing_parent_unavailable_reasons=reasons,
        text_direction=(1.0, 0.0),
    )
    assert degenerate_values["line_length"] == 0.0
    assert "line_unit_x" not in degenerate_values
    assert "line_unit_y" not in degenerate_values

    parent_without_width = parent.model_copy(update={
        "attributes": {
            key: value for key, value in parent.attributes.items()
            if key != "width"
        },
    })
    missing_width_values, missing_width_labels, _parents = _drawing_candidate_evidence(
        line,
        text_character,
        measurements={},
        measurement_labels={},
        drawing_parent_by_component={line.observation_id: parent_without_width},
        drawing_parent_unavailable_reasons={},
        text_direction=(1.0, 0.0),
    )
    assert "provider_stroke_width" not in missing_width_values
    assert missing_width_labels["provider_stroke_width_status"] == "unavailable"

    cubic = line.model_copy(update={
        "bounds": (0.0, 0.0, 12.0, 8.0),
        "attributes": {
            **line.attributes,
            "provider_component_kind": "c",
            "provider_component_points": [
                [0.0, 0.0], [3.0, 8.0], [9.0, 8.0], [12.0, 0.0],
            ],
            "bounds_basis": "control_point_envelope",
        },
    })
    _cubic_values, cubic_labels, _parents = _drawing_candidate_evidence(
        cubic, text_character, measurements={}, measurement_labels={},
        drawing_parent_by_component={cubic.observation_id: parent},
        drawing_parent_unavailable_reasons={},
    )
    assert cubic_labels["source_bounds_basis"] == "control_point_envelope"
    assert cubic_labels["source_component_points_basis"] == "provider_cubic_control_points"

    thin_rectangle = line.model_copy(update={
        "bounds": (0.0, 0.0, 20.0, 0.6),
        "attributes": {
            **line.attributes,
            "provider_component_kind": "re",
            "provider_component_points": None,
            "bounds_basis": "provider_primitive_geometry",
        },
    })
    rectangle_values, rectangle_labels, _parents = _drawing_candidate_evidence(
        thin_rectangle, text_character, measurements={}, measurement_labels={},
        drawing_parent_by_component={thin_rectangle.observation_id: parent},
        drawing_parent_unavailable_reasons={},
    )
    assert rectangle_labels["source_primitive_kind"] == "re"
    assert rectangle_values["source_rectangle_width"] == 20.0
    assert rectangle_values["source_rectangle_height"] == pytest.approx(0.6)
    assert "line_dx" not in rectangle_values

    ordered_corners = [[1.0, 2.0], [5.0, 3.0], [2.0, 7.0], [6.0, 8.0]]
    quadrilateral = line.model_copy(update={
        "bounds": (1.0, 2.0, 6.0, 8.0),
        "attributes": {
            **line.attributes,
            "provider_component_kind": "qu",
            "provider_component_points": ordered_corners,
            "bounds_basis": "provider_primitive_geometry",
        },
    })
    quad_values, quad_labels, _parents = _drawing_candidate_evidence(
        quadrilateral, text_character, measurements={}, measurement_labels={},
        drawing_parent_by_component={quadrilateral.observation_id: parent},
        drawing_parent_unavailable_reasons={},
    )
    assert quadrilateral.attributes["provider_component_points"] == ordered_corners
    assert quad_labels["source_quad_corner_order"] == "ul,ur,ll,lr"
    assert quad_values["source_quad_aabb_width"] == 5.0
    assert quad_values["source_quad_aabb_height"] == 6.0


@time_test
def test_unowned_drawing_inside_text_bounds_remains_page_context_only(
    tmp_path: Path,
) -> None:
    source = tmp_path / "unowned-rule-in-prose.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=240, height=140)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    page.draw_line((32, 45), (70, 45), color=(0, 0, 0), width=0.8)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )

    component = next(
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
    )
    text_bounds = [
        item.bounds for item in spatial_map.observations
        if item.kind == "text_character" and item.bounds is not None
    ]
    assert text_bounds and component.bounds is not None
    assert any(
        min(component.bounds[2], bounds[2]) >= max(component.bounds[0], bounds[0])
        and min(component.bounds[3], bounds[3]) >= max(component.bounds[1], bounds[1])
        for bounds in text_bounds
    )
    attribution = next(
        item for item in graph.owner_attributions
        if item.observation_id == component.observation_id
    )
    assert attribution.status == "unattributed"
    assert component.observation_id in graph.unowned_observation_ids
    assert not any(
        item.source_observation_id == component.observation_id
        or item.target_observation_id == component.observation_id
        for item in graph.candidates
    )
    assert any(
        item.source_observation_id == component.observation_id
        or item.target_observation_id == component.observation_id
        for item in graph.page_geometry_candidates
    )


@time_test
def test_drawing_and_text_with_overlapping_geometry_do_not_cross_canonical_owners(
    tmp_path: Path,
) -> None:
    source = tmp_path / "drawing-cross-owner-overlap.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=240, height=140)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    page.insert_text((32, 52), "x = 1", fontsize=12)
    page.draw_line((32, 45), (70, 45), color=(0, 0, 0), width=0.8)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=False)
    paragraph_nodes = sorted(
        (item for item in document.nodes if item.type is ElementType.PARAGRAPH),
        key=lambda item: item.sequence,
    )
    assert len(paragraph_nodes) == 2
    source_index = build_source_observation_index(archive)
    drawing_address = next(
        entry.source_address for entry in source_index.entries
        if entry.reference_kind == "source_address"
        and entry.source_address is not None
        and entry.source_address.element_type == "drawing"
    )
    bound_document = document.model_copy(update={
        "nodes": tuple(
            item.model_copy(update={
                "source_addresses": (*item.source_addresses, drawing_address),
            }) if item.id == paragraph_nodes[0].id else item
            for item in document.nodes
        ),
    })
    graph = build_notation_relationship_graph(
        spatial_map,
        bound_document,
        layout_map=build_page_layout_map(spatial_map),
    )
    owner_by_observation = {
        item.observation_id: item for item in graph.owner_attributions
    }
    line_component = next(
        item for item in spatial_map.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    )
    line_owner = owner_by_observation[line_component.observation_id]
    coincident_other_owner = [
        item for item in spatial_map.observations
        if item.kind == "text_character"
        and item.bounds is not None
        and line_component.bounds is not None
        and min(item.bounds[2], line_component.bounds[2])
        >= max(item.bounds[0], line_component.bounds[0])
        and min(item.bounds[3], line_component.bounds[3])
        >= max(item.bounds[1], line_component.bounds[1])
        and owner_by_observation[item.observation_id].owner_path
        != line_owner.owner_path
    ]
    assert coincident_other_owner

    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    specs = _geometry_seed_specs(spatial_map, graph, candidate_set, resolution)
    other_owner_observation_ids = {
        item.observation_id for item in coincident_other_owner
    }
    assert not any(
        line_component.observation_id in spec["source_observation_ids"]
        and other_owner_observation_ids.intersection(spec["source_observation_ids"])
        for spec in specs
    )
    assert all(
        all(
            owner_by_observation[observation_id].status == "attributed"
            and owner_by_observation[observation_id].owner_path == spec["owner_path"]
            for observation_id in spec["source_observation_ids"]
        )
        for spec in specs
    )


@pytest.mark.parametrize("scene", ["table_border", "underline", "minus_sign"])
@time_test
def test_rule_shaped_drawings_remain_neutral_candidates(
    tmp_path: Path,
    scene: str,
) -> None:
    source = tmp_path / f"neutral-{scene}.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=300, height=160)
    if scene == "table_border":
        page.insert_text((32, 48), "a   b", fontsize=12)
        page.insert_text((32, 88), "c   d", fontsize=12)
        page.draw_line((24, 64), (140, 64), color=(0, 0, 0), width=0.8)
    elif scene == "underline":
        page.insert_text((32, 52), "speed", fontsize=12)
        page.draw_line((30, 55), (80, 55), color=(0, 0, 0), width=0.8)
    else:
        page.insert_text((32, 52), "x   y", fontsize=12)
        page.draw_line((53, 47), (62, 47), color=(0, 0, 0), width=0.8)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    drawing_component_ids = {
        item.observation_id for item in spatial_map.observations
        if item.kind == "drawing_component"
    }
    neutral_edges = [
        item for item in graph.candidates
        if item.source_observation_id in drawing_component_ids
        or item.target_observation_id in drawing_component_ids
    ]
    assert neutral_edges
    assert all(
        item.relationship_kind in {
            "cross_line_projection_overlap", "bounds_overlap_candidate",
        }
        and item.candidate_basis == "non_line_of_sight_geometry"
        for item in neutral_edges
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    text_character_ids = {
        item.observation_id for item in spatial_map.observations
        if item.kind == "text_character"
    }
    assert all(
        set(token.source_observation_ids).issubset(text_character_ids)
        for token in candidate_set.tokens
    )


@pytest.mark.parametrize(
    ("expression", "expected_base_productions"),
    (
        ("(a+b)′", ("sd05.expression.grouped.v1",)),
        ("a(x)′", (
            "sd05.function.application.v1",
            "sd05.function.application.ambiguous.v1",
        )),
    ),
)
@time_test
def test_prime_projection_owns_grouped_additive_and_function_bases(
    tmp_path: Path,
    expression: str,
    expected_base_productions: tuple[str, ...],
) -> None:
    source = tmp_path / "composite-prime-base.pdf"
    document = pymupdf.open()  # type: ignore[no-untyped-call]
    page = document.new_page(width=420, height=180)
    page.insert_text((40, 70), expression, fontname="korea", fontsize=18)
    document.save(source)  # type: ignore[no-untyped-call]
    document.close()  # type: ignore[no-untyped-call]

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document_model = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document_model, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)

    hypotheses = {item.hypothesis_id: item for item in resolution.structure_hypotheses}
    prime = next(
        item for item in hypotheses.values()
        if item.root_production_id == "notation.prime.postfix.v1"
    )
    base_reference = next(
        item for item in prime.direct_components
        if item.role == "prime_base"
    )
    assert base_reference.reference_kind == "child_hypothesis"
    base = hypotheses[base_reference.reference_id]
    assert base.root_production_id in expected_base_productions
    assert base.structure_kind == (
        "fence" if expected_base_productions == ("sd05.expression.grouped.v1",)
        else "function_application"
    )
    assert set(base.recursive_source_token_ids).issubset(
        set(prime.recursive_source_token_ids)
    )
    assert base.claim_ids
    assert set(prime.claim_ids).issuperset(base.claim_ids)

    if expected_base_productions == ("sd05.expression.grouped.v1",):
        expression_reference = next(
            item for item in base.direct_components
            if item.role == "general_expression"
        )
        additive = hypotheses[expression_reference.reference_id]
        assert additive.root_production_id in {
            "sd05.expression.additive.binary.v1",
            "sd05.expression.additive.binary.right.v1",
        }
        assert additive.structure_kind == "nary_expression"
        assert {item.role for item in additive.direct_components} == {
            "additive_left_operand", "additive_right_operand",
        }
        assert len(additive.marker_role_references) == 1
        assert additive.marker_role_references[0].role == "additive_operator"
    else:
        name_role = (
            "function_name"
            if base.root_production_id == "sd05.function.application.v1"
            else "identifier"
        )
        assert {item.role for item in base.direct_components} == {
            name_role, "function_argument_list",
        }
        assert {item.role for item in base.marker_role_references} == {
            "delimiter_open", "delimiter_close",
        }

    validations = {item.hypothesis_id: item for item in resolution.ownership_validations}
    assert validations[prime.hypothesis_id].disposition == "valid"
    assert validations[base.hypothesis_id].disposition == "valid"
