"""P4 – Stage 2: archive-backed, page-local reconstruction of P1 layout-list candidates."""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID, uuid5

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    ListItemPayload,
    ListPayload,
    OrderSequence,
    SpatialBounds,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimAssessment,
    ClaimEvidenceReference,
    ClaimMethod,
    ClaimObjectValue,
    ClaimOutputReference,
    ClaimPayload,
    ClaimScope,
    ClaimSet,
    EvidenceCorrelationGroup,
    MaterialClaim,
    claim_value_from_python,
)
from learning_platform.pipeline.v1.integrity import (
    ClaimEvidenceIndex,
    build_claim_evidence_index,
    source_observation_id,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    InventoryReconciliationResult,
    SourceObservationEntry,
    SourceObservationIndex,
    SourceObservationResolver,
    reconcile_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.canonical_document_mould import SealedCanonicalDocument
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    BaselineMappingReport,
    CapturedPage,
    CapturedTextSpan,
    CaptureObservationDocument,
)
from learning_platform.pipeline.v1.specialists.builder import CanonicalDocumentBuilder
from learning_platform.pipeline.v1.specialists.contracts import (
    PageSpecialistResult,
    SourceDisposition,
    SpecialistFinding,
    SpecialistProposal,
    TransformationRecord,
)
from learning_platform.pipeline.v1.specialists.registry import (
    SpecialistDescriptor,
    SpecialistRegistry,
)
from learning_platform.pipeline.v1.specialists.text_flow import TextFlowExecutionResult

_NAMESPACE = UUID("9d6c25a1-87c8-5f27-9d9a-f6db6b2f8a11")
_BULLET = re.compile(r"^\s*([•‣◦▪▫⁃])(?=\s|$)")
_DECIMAL = re.compile(r"^\s*(\d{1,3})([.)])(?=\s|$)")
_UNSUPPORTED_MARKER = re.compile(r"^\s*(?:[A-Za-z]|[ivxlcdmIVXLCDM]{2,})([.)])(?=\s|$)")
_MARKER_ONLY = re.compile(r"^\s*(?:[•‣◦▪▫⁃]|\d{1,3}[.)])\s*$")


def _derived_id(kind: str, *parts: str) -> UUID:
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
    return uuid5(_NAMESPACE, f"p4-list-reconstruction-v1:{kind}:{digest}")


def _normalized(value: str) -> str:
    return " ".join(value.split())


def _captured_source_text(spans: Sequence[CapturedTextSpan]) -> str:
    """Join same-line spans exactly and preserve native line/block boundaries."""
    ordered = sorted(spans, key=lambda span: span.source_address.native_position)
    pieces: list[str] = []
    previous: tuple[int, ...] | None = None
    for span in ordered:
        position = span.source_address.native_position
        if previous is not None:
            if position[:1] != previous[:1]:
                pieces.append("\n\n")
            elif position[:2] != previous[:2]:
                pieces.append("\n")
        pieces.append(span.text)
        previous = position
    return "".join(pieces)


def _marker_source_range(span: CapturedTextSpan, marker: str | None) -> tuple[int, int] | None:
    if marker is None or not span.text:
        return None
    if _MARKER_ONLY.fullmatch(span.text) is not None:
        return (0, len(span.text))
    match = _BULLET.match(span.text)
    token = match.group(1) if match is not None else None
    if match is None:
        match = _DECIMAL.match(span.text)
        token = f"{match.group(1)}{match.group(2)}" if match is not None else None
    if match is None or token != marker:
        return None
    return (0, match.end())


def _item_text_projections(
    item: _MappedItem,
) -> tuple[tuple[CapturedTextSpan, int, int, str], ...] | None:
    """Return content-only projections; marker ranges remain owned by LIST_ITEM."""
    marker_found = item.marker is None
    marker_range_count = 0
    projections: list[tuple[CapturedTextSpan, int, int, str]] = []
    for span in item.spans:
        if not span.text:
            continue
        marker_range = _marker_source_range(span, item.marker)
        if marker_range is not None:
            marker_found = True
            marker_range_count += 1
            start, end = marker_range
            if end < len(span.text):
                projections.append((span, end, len(span.text), span.text[end:]))
        else:
            projections.append((span, 0, len(span.text), span.text))
    if item.marker is not None and marker_range_count != 1:
        return None
    return tuple(projections) if marker_found else None


def _without_marker(value: str) -> str:
    return _normalized(_BULLET.sub("", value, count=1) if _BULLET.match(value)
                       else _DECIMAL.sub("", value, count=1) if _DECIMAL.match(value)
                       else value)


def _marker_info(value: str) -> tuple[str, str, int | None] | None:
    bullet = _BULLET.match(value)
    if bullet is not None:
        return bullet.group(1), "bullet", None
    decimal = _DECIMAL.match(value)
    if decimal is not None:
        return f"{decimal.group(1)}{decimal.group(2)}", "numbered", int(decimal.group(1))
    if _UNSUPPORTED_MARKER.match(value) is not None:
        return "", "unsupported", None
    stripped = value.lstrip()
    if stripped and unicodedata.category(stripped[0])[0] in {"P", "S", "C"}:
        return "", "unsupported", None
    return None


def _source_entry(index: SourceObservationIndex, stable_id: str) -> SourceObservationEntry:
    matches = [
        entry for entry in index.entries
        if entry.reference_kind == "source_address"
        and entry.source_address is not None
        and entry.source_address.stable_id == stable_id
    ]
    if len(matches) != 1:
        raise ValueError(f"P2 must contain exactly one source entry for {stable_id}")
    return matches[0]


def _resolved_record(
    resolved: Mapping[tuple[str, ...], tuple[Any, ...]],
    entry: SourceObservationEntry,
) -> Mapping[str, Any]:
    values = resolved.get(entry.identity_key)
    if values is None:
        raise ValueError(f"P2 resolver did not return {entry.identity_key}")
    records = [
        value for value in values
        if isinstance(value, Mapping) and isinstance(value.get("source_address"), Mapping)
    ]
    if len(records) != 1:
        raise ValueError(f"source {entry.identity_key} did not resolve to one typed record")
    return records[0]


def _layout_collection(
    index: SourceObservationIndex,
    resolved: Mapping[tuple[str, ...], tuple[Any, ...]],
) -> tuple[SourceObservationEntry | None, tuple[Mapping[str, Any], ...]]:
    entries = [
        entry for entry in index.entries
        if entry.reference_kind == "facet_collection" and entry.facet_name == "layout_lists"
    ]
    if not entries:
        return None, ()
    if len(entries) != 1:
        raise ValueError("P2 must contain one document-scoped layout_lists collection")
    values = resolved.get(entries[0].identity_key)
    if values is None or len(values) != 1 or not isinstance(values[0], list):
        raise ValueError("P2 layout_lists collection did not resolve to one archived list")
    if not all(isinstance(record, Mapping) for record in values[0]):
        raise ValueError("P1 layout_lists collection contains a non-mapping record")
    return entries[0], tuple(values[0])


def _item_page(
    item: Mapping[str, Any], chunk: Mapping[str, Any]
) -> int | None:
    item_page = item.get("page")
    if item_page is None:
        item_page = item.get("page_number")
    bbox = item.get("bbox")
    bbox_page: Any = None
    if isinstance(bbox, Sequence) and not isinstance(bbox, (str, bytes)) and len(bbox) == 5:
        bbox_page = bbox[0]
        if type(bbox_page) is not int:
            return None
    if item_page is not None and type(item_page) is not int:
        return None
    if item_page is not None and bbox_page is not None and item_page != bbox_page:
        return None
    value = item_page if item_page is not None else bbox_page
    if value is None:
        start, end = chunk.get("page_start"), chunk.get("page_end")
        if type(start) is int and start == end:
            value = start
    return value if type(value) is int and value >= 1 else None

def _item_bbox(item: Mapping[str, Any], page_number: int) -> tuple[float, float, float, float] | None:
    raw = item.get("bbox")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return None
    if len(raw) == 5:
        if type(raw[0]) is not int or raw[0] != page_number:
            return None
        raw = raw[1:]
    elif len(raw) == 4:
        item_page = item.get("page")
        if item_page is None:
            item_page = item.get("page_number")
        if item_page is not None and (type(item_page) is not int or item_page != page_number):
            return None
    else:
        return None
    try:
        bounds = tuple(float(value) for value in raw)
    except (TypeError, ValueError):
        return None
    if len(bounds) != 4 or not all(math.isfinite(value) for value in bounds):
        return None
    x0, y0, x1, y1 = bounds
    if x1 < x0 or y1 < y0:
        return None
    return x0, y0, x1, y1


def _span_bounds(span: CapturedTextSpan) -> tuple[float, float, float, float] | None:
    return span.bounds


def _same_line_marker(
    spans: Sequence[CapturedTextSpan],
    selected: Sequence[CapturedTextSpan],
) -> CapturedTextSpan | None:
    if not selected:
        return None
    first = min(selected, key=lambda span: span.source_address.native_position)
    first_bounds = _span_bounds(first)
    if first_bounds is None:
        return None
    candidates: list[tuple[float, CapturedTextSpan]] = []
    for span in spans:
        if span in selected or _MARKER_ONLY.fullmatch(span.text) is None:
            continue
        bounds = _span_bounds(span)
        if bounds is None or span.source_address.native_position >= first.source_address.native_position:
            continue
        height = max(first_bounds[3] - first_bounds[1], bounds[3] - bounds[1], 1.0)
        vertical_overlap = min(first_bounds[3], bounds[3]) - max(first_bounds[1], bounds[1])
        gap = first_bounds[0] - bounds[2]
        if vertical_overlap >= 0.5 * height and 0 <= gap <= max(18.0, 1.5 * height):
            candidates.append((gap, span))
    if len(candidates) > 1:
        candidates.sort(key=lambda value: value[0])
        if math.isclose(candidates[0][0], candidates[1][0], abs_tol=0.5):
            return None
    return min(candidates, key=lambda value: value[0])[1] if candidates else None


def _text_matches(source_text: str, item_text: str | None) -> bool:
    if item_text is None or not item_text.strip():
        return False
    source = _normalized(source_text)
    expected = _normalized(item_text)
    return source == expected or _without_marker(source) == expected


def _spans_match_provider_text(
    spans: Sequence[CapturedTextSpan], item_text: str | None
) -> bool:
    if item_text is None or not item_text.strip():
        return False
    source_text = _captured_source_text(spans)
    if _text_matches(source_text, item_text):
        return True
    marker_spans = [span for span in spans if _MARKER_ONLY.fullmatch(span.text)]
    if len(marker_spans) != 1:
        return False
    marker_info = _marker_info(marker_spans[0].text)
    if marker_info is None or marker_info[1] not in {"bullet", "numbered"}:
        return False
    content_text = _captured_source_text([
        span for span in spans if span is not marker_spans[0]
    ])
    return _normalized(content_text) == _without_marker(_normalized(item_text))


def _marker_info_for_spans(
    spans: Sequence[CapturedTextSpan],
) -> tuple[str, str, int | None] | None:
    marker_spans = [span for span in spans if _MARKER_ONLY.fullmatch(span.text)]
    if len(marker_spans) == 1:
        return _marker_info(marker_spans[0].text)
    return _marker_info(_captured_source_text(spans))


def _exact_text_candidates(
    item_text: str,
    spans: Sequence[CapturedTextSpan],
) -> list[tuple[CapturedTextSpan, ...]]:
    expected = _normalized(item_text)
    ordered = sorted(spans, key=lambda span: span.source_address.native_position)
    matches: list[tuple[CapturedTextSpan, ...]] = []
    for start in range(len(ordered)):
        candidate: list[CapturedTextSpan] = []
        for span in ordered[start:]:
            candidate.append(span)
            source_text = _normalized(_captured_source_text(candidate))
            if (
                source_text == expected
                or _without_marker(source_text) == expected
                or _spans_match_provider_text(candidate, item_text)
            ):
                matches.append(tuple(candidate))
                break
            if len(source_text) > len(expected) + 8:
                break
    return matches


def _map_item(
    item: Mapping[str, Any],
    chunk: Mapping[str, Any],
    page_number: int,
    page_spans: Sequence[CapturedTextSpan],
    deferred_ids: set[str],
) -> tuple[CapturedTextSpan, ...] | None:
    item_text_value = item.get("text")
    item_text = item_text_value if isinstance(item_text_value, str) else None
    if item_text is None or not item_text.strip():
        return None
    bbox = _item_bbox(item, page_number)
    selected: list[CapturedTextSpan] = []
    if bbox is not None:
        tolerance = 1.0
        for span in page_spans:
            bounds = _span_bounds(span)
            if bounds is None:
                continue
            if (
                bounds[0] >= bbox[0] - tolerance
                and bounds[1] >= bbox[1] - tolerance
                and bounds[2] <= bbox[2] + tolerance
                and bounds[3] <= bbox[3] + tolerance
            ):
                selected.append(span)
    if selected:
        marker_span = _same_line_marker(page_spans, selected)
        if marker_span is not None:
            selected.append(marker_span)
        selected.sort(key=lambda span: span.source_address.native_position)
        ids = [span.source_address.stable_id for span in selected]
        if len(ids) == len(set(ids)) and set(ids).issubset(deferred_ids):
            source_text = _captured_source_text(selected)
            if _spans_match_provider_text(selected, item_text):
                content_spans = tuple(span for span in selected if span.text)
                if content_spans:
                    return content_spans
    if item_text is None or not item_text.strip():
        return None
    exact = _exact_text_candidates(item_text, page_spans)
    exact = [
        candidate for candidate in exact
        if {span.source_address.stable_id for span in candidate}.issubset(deferred_ids)
    ]
    if len(exact) != 1:
        return None
    candidate = list(exact[0])
    marker_span = _same_line_marker(page_spans, candidate)
    if marker_span is not None:
        candidate.append(marker_span)
    candidate.sort(key=lambda span: span.source_address.native_position)
    ids = [span.source_address.stable_id for span in candidate]
    if len(ids) != len(set(ids)) or not set(ids).issubset(deferred_ids):
        return None
    if not _spans_match_provider_text(candidate, item_text):
        return None
    content_spans = tuple(span for span in candidate if span.text)
    return content_spans or None


@dataclass(frozen=True, slots=True)
class _MappedItem:
    spans: tuple[CapturedTextSpan, ...]
    marker: str | None
    marker_family: str | None
    marker_number: int | None


@dataclass(frozen=True, slots=True)
class _MappedGroup:
    items: tuple[_MappedItem, ...]
    style: Literal["bullet", "numbered"]
    start: int | None


def _classify_group(items: Sequence[_MappedItem]) -> _MappedGroup | None:
    if not items:
        return None
    families = {item.marker_family for item in items}
    if "unsupported" in families or len(families) > 1:
        return None
    if families == {None}:
        return None
    if None in families:
        return None
    family = next(iter(families))
    if family == "bullet":
        return _MappedGroup(tuple(items), "bullet", None)
    if family == "numbered":
        if len(items) < 2:
            return None
        numbers = [item.marker_number for item in items]
        if any(number is None for number in numbers):
            return None
        concrete = [int(number) for number in numbers if number is not None]
        if any(right != left + 1 for left, right in zip(concrete, concrete[1:])):
            return None
        return _MappedGroup(tuple(items), "numbered", concrete[0])
    return None


def _has_nested_or_irregular_structure(
    items: Sequence[Mapping[str, Any]], page_number: int
) -> bool:
    """Reject hierarchy signals this page-local flat-list slice cannot represent."""
    for item in items:
        for key in ("level", "depth", "indent_level", "nesting_level", "nested"):
            value = item.get(key)
            if value not in (None, 0, False, ""):
                return True
        for key in ("parent", "parent_id"):
            if item.get(key) not in (None, ""):
                return True
        if item.get("children"):
            return True
    bboxes = [
        bbox for item in items
        if (bbox := _item_bbox(item, page_number)) is not None
    ]
    if len(bboxes) > 1 and max(box[0] for box in bboxes) - min(box[0] for box in bboxes) > 2.0:
        return True
    return False


def _bounds(spans: Sequence[CapturedTextSpan]) -> SpatialBounds | None:
    bounded = [span for span in spans if span.bounds is not None]
    if not bounded:
        return None
    spaces = {span.coordinate_space for span in bounded}
    if len(spaces) != 1:
        raise ValueError("list item spans use incompatible coordinate spaces")
    return SpatialBounds(
        x0=min(span.bounds[0] for span in bounded if span.bounds is not None),
        y0=min(span.bounds[1] for span in bounded if span.bounds is not None),
        x1=max(span.bounds[2] for span in bounded if span.bounds is not None),
        y1=max(span.bounds[3] for span in bounded if span.bounds is not None),
        coordinate_space=next(iter(spaces)),
    )


def _validate_group_source_order(
    group: _MappedGroup,
    page_spans: Sequence[CapturedTextSpan],
) -> bool:
    """Reject provider order disagreement and interleaved non-empty source text."""
    ordered_page = sorted(page_spans, key=lambda span: span.source_address.native_position)
    positions = {
        span.source_address.stable_id: span.source_address.native_position
        for span in ordered_page
    }
    selected_ids: list[str] = []
    previous_end: tuple[int, ...] | None = None
    for item in group.items:
        item_positions = [span.source_address.native_position for span in item.spans]
        if not item_positions or item_positions != sorted(item_positions):
            return False
        if len({span.source_address.stable_id for span in item.spans}) != len(item.spans):
            return False
        if previous_end is not None and item_positions[0] <= previous_end:
            return False
        previous_end = item_positions[-1]
        selected_ids.extend(span.source_address.stable_id for span in item.spans)
    if not selected_ids or len(selected_ids) != len(set(selected_ids)):
        return False
    selected = set(selected_ids)
    first, last = positions[selected_ids[0]], positions[selected_ids[-1]]
    return all(
        not (first <= span.source_address.native_position <= last and span.text.strip())
        or span.source_address.stable_id in selected
        for span in ordered_page
    )


def _intervening_source_ids(
    left: _MappedGroup,
    right: _MappedGroup,
    page_spans: Sequence[CapturedTextSpan],
) -> set[str]:
    """Return unclaimed non-empty source spans between adjacent provider groups."""
    left_positions = [
        span.source_address.native_position
        for item in left.items for span in item.spans
    ]
    right_positions = [
        span.source_address.native_position
        for item in right.items for span in item.spans
    ]
    if not left_positions or not right_positions:
        return set()
    left_end = max(left_positions)
    right_start = min(right_positions)
    if right_start <= left_end:
        return set()
    claimed_ids = {
        span.source_address.stable_id
        for group in (left, right)
        for item in group.items for span in item.spans
    }
    return {
        span.source_address.stable_id
        for span in page_spans
        if left_end < span.source_address.native_position < right_start
        and span.text.strip()
        and span.source_address.stable_id not in claimed_ids
    }


def _groups_follow_source_order(left: _MappedGroup, right: _MappedGroup) -> bool:
    """Require adjacent provider groups to agree with original RAWDICT order."""
    left_positions = [
        span.source_address.native_position
        for item in left.items for span in item.spans
    ]
    right_positions = [
        span.source_address.native_position
        for item in right.items for span in item.spans
    ]
    return bool(left_positions and right_positions and max(left_positions) < min(right_positions))


def _groups_are_consecutive_numbered(left: _MappedGroup, right: _MappedGroup) -> bool:
    """Whether two provider groups continue the same decimal marker sequence."""
    left_last = left.items[-1].marker_number if left.items else None
    right_first = right.items[0].marker_number if right.items else None
    return (
        left.style == "numbered"
        and right.style == "numbered"
        and left_last is not None
        and right_first == left_last + 1
    )


def _source_order_key(element: DocumentElement) -> tuple[int, ...]:
    positions = [
        address.native_position
        for address in element.source_addresses
        if address.native_position
    ]
    return min(positions) if positions else (2**31,)


def _reconcile_page_root_order(document: CanonicalDocument, page_number: int) -> None:
    by_id = {element.id: element for element in document.nodes}
    page_roots = [
        by_id[root_id] for root_id in document.roots
        if root_id in by_id and by_id[root_id].page_number is not None
    ]
    ordered_page_roots = sorted(
        page_roots,
        key=lambda element: (
            element.page_number or 0,
            _source_order_key(element),
            str(element.id),
        ),
    )
    root_slots = [
        index for index, root_id in enumerate(document.roots)
        if root_id in by_id and by_id[root_id].page_number is not None
    ]
    for index, element in zip(root_slots, ordered_page_roots, strict=True):
        document.roots[index] = element.id
    reading_slots = [
        index for index, root_id in enumerate(document.reading_order.root_ids)
        if root_id in by_id and by_id[root_id].page_number is not None
    ]
    for index, element in zip(reading_slots, ordered_page_roots, strict=True):
        document.reading_order.root_ids[index] = element.id

    current_page_roots = [
        element for element in ordered_page_roots if element.page_number == page_number
    ]
    for sequence, element in enumerate(current_page_roots):
        element.sequence = sequence
    if not current_page_roots:
        return

    old_sequences = [
        item for item in document.reading_order.sequences
        if item.scope == "page"
        and item.page_number == page_number
        and item.origin in {
            "rawdict_block_line_span_sequence",
            "rawdict_source_order_with_list_projection",
        }
    ]
    if len(old_sequences) > 1:
        raise ValueError("page has multiple text/list source-order sequences")
    replacement = OrderSequence(
        sequence_id=str(_derived_id(
            "source-order", str(page_number),
            *(str(element.id) for element in current_page_roots),
        )),
        scope="page",
        page_number=page_number,
        node_ids=[element.id for element in current_page_roots],
        origin="rawdict_source_order_with_list_projection",
        status="source_order",
        evidence={
            "meaning": "physical RAWDICT source order with P1 layout-list projections; not human reading order"
        },
    )
    if old_sequences:
        old = old_sequences[0]
        index = document.reading_order.sequences.index(old)
        document.reading_order.sequences[index] = replacement
    else:
        document.reading_order.sequences.append(replacement)


class ListReconstructionPageResult(PageSpecialistResult):
    """Stage 2 page result with its archive-bound P2 reconciliation."""

    inventory_reconciliation: InventoryReconciliationResult
    unresolved_source_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ListReconstructionInput:
    archive: CaptureArchive
    source_index: SourceObservationIndex
    baseline: SealedCanonicalDocument
    mapping_report: BaselineMappingReport
    capture: CaptureObservationDocument
    text_flow_result: TextFlowExecutionResult


@dataclass(frozen=True, slots=True)
class ListReconstructionExecutionResult:
    page_result: ListReconstructionPageResult
    working_document: CanonicalDocument
    claim_set: ClaimSet
    claim_evidence_index: ClaimEvidenceIndex


class ListReconstructionSpecialist:
    """Build page-local LIST/LIST_ITEM nodes directly from reconciled P1 list evidence."""

    specialist_id = "list_reconstruction"
    version = "1.0"

    def probe(
        self, source_index: SourceObservationIndex, page_number: int
    ) -> SpecialistProposal:
        span_ids = tuple(sorted(
            entry.source_address.stable_id
            for entry in source_index.entries
            if entry.reference_kind == "source_address"
            and entry.source_address is not None
            and entry.source_address.page_number == page_number
            and entry.source_address.element_type == "text_span"
        ))
        facet_entries = [
            entry for entry in source_index.entries
            if entry.reference_kind == "facet_collection" and entry.facet_name == "layout_lists"
        ]
        if facet_entries and span_ids:
            return SpecialistProposal(
                specialist_id=self.specialist_id,
                page_number=page_number,
                status="ambiguous",
                evidence_source_ids=span_ids,
                reasons=("P2 exposes a document-scoped layout_lists collection; archive resolution is required to establish whether it contains items for this page.",),
            )
        coverage = [
            item for item in source_index.coverage
            if item.scope_kind == "document" and item.facet_name == "layout_lists"
        ]
        status: Literal["unsupported", "unavailable", "not_applicable"]
        if any(item.status == "unsupported" for item in coverage):
            status, reason = "unsupported", "the capture profile does not support layout-list metadata"
        elif any(item.status in {"unavailable", "capture_failed", "partial", None} for item in coverage):
            status, reason = "unavailable", "layout-list metadata is incomplete or unavailable"
        elif coverage and all(item.status == "checked_absent" for item in coverage):
            status, reason = "not_applicable", "P1 completed layout-list analysis and reported no list candidates"
        else:
            status, reason = "unavailable", "P2 has no resolvable layout-list collection or conclusive absence"
        return SpecialistProposal(
            specialist_id=self.specialist_id,
            page_number=page_number,
            status=status,
            evidence_source_ids=span_ids,
            reasons=(reason,),
        )

    def run(self, inputs: ListReconstructionInput) -> ListReconstructionExecutionResult:
        # P4 – Stage 2: consume only Stage 1-deferred spans and project them directly as list nodes.
        archive = inputs.archive
        text_flow = inputs.text_flow_result
        page_number = text_flow.page_result.page_number
        if text_flow.page_result.specialist_id != "text_flow" or (
            text_flow.page_result.specialist_version != "1.1"
        ):
            raise ValueError("Stage 2 requires the Stage 1 text_flow v1.1 handoff")
        if not inputs.baseline.verify():
            raise ValueError("sealed CanonicalDocument A failed integrity verification")
        baseline_json = inputs.baseline.canonical_json
        archive_capture = ArchiveToMapperAdapter().to_mapper_input(archive)
        if archive_capture != inputs.capture:
            raise ValueError("specialist capture input differs from the verified sealed archive")
        if inputs.baseline.load_mapping_report() != inputs.mapping_report:
            raise ValueError("mapping report differs from the sealed baseline report")
        if inputs.source_index.archive_id != archive.archive_id:
            raise ValueError("P2 source index belongs to another capture archive")
        if inputs.mapping_report.archive_id != archive.archive_id:
            raise ValueError("baseline mapping report belongs to another capture archive")
        if inputs.mapping_report.source_sha256 != archive.manifest.source_identity.sha256:
            raise ValueError("baseline mapping report source digest differs from the archive")
        working_document = text_flow.working_document
        if working_document.document_id != inputs.capture.document_id:
            raise ValueError("working CanonicalDocument B belongs to another document")
        if (
            working_document.metadata.extraction is None
            or working_document.metadata.extraction.archive_id != archive.archive_id
        ):
            raise ValueError("working CanonicalDocument B is not bound to this capture archive")
        page_matches = [page for page in inputs.capture.pages if page.page_number == page_number]
        if len(page_matches) != 1:
            raise ValueError(f"capture must contain exactly one page {page_number}")
        page: CapturedPage = page_matches[0]
        deferred_ids = set(text_flow.page_result.deferred_list_item_source_ids)
        stage1_disposition_records = text_flow.page_result.source_dispositions
        stage1_dispositions = {
            item.source_id: item for item in stage1_disposition_records
        }
        stage1_unresolved_ids = {
            item.source_id for item in stage1_disposition_records
            if item.disposition == "unresolved"
        }
        if (
            len(stage1_dispositions) != len(stage1_disposition_records)
            or stage1_unresolved_ids != deferred_ids
        ):
            raise ValueError(
                "Stage 1 unresolved dispositions must exactly match its deferred list spans"
            )
        page_spans = tuple(
            span for block in page.text_blocks for span in block.spans
        )
        span_by_id = {span.source_address.stable_id: span for span in page_spans}
        if len(span_by_id) != len(page_spans):
            raise ValueError("page contains duplicate text-span source identities")
        if not deferred_ids.issubset(span_by_id):
            raise ValueError("Stage 1 deferred source IDs are not present in the captured page")
        empty_deferred_ids = {
            source_id for source_id in deferred_ids if not span_by_id[source_id].text
        }
        inventory = next(
            (item for item in working_document.page_element_inventory
             if item.page_number == page_number),
            None,
        )
        if inventory is None:
            raise ValueError(f"working document has no source inventory for page {page_number}")
        inventory_by_id = {item.source_id: item for item in inventory.elements}
        for source_id in deferred_ids:
            if source_id not in inventory_by_id or inventory_by_id[source_id].status != "pending":
                raise ValueError(f"deferred list source {source_id} is missing or already consumed")
        represented_before = {
            address.stable_id
            for element in working_document.nodes
            for address in element.source_addresses
        }
        if represented_before.intersection(deferred_ids):
            raise ValueError("Stage 1 emitted a canonical element for a deferred list source span")

        resolver = SourceObservationResolver()
        resolved = resolver.resolve_entries(archive, inputs.source_index)
        facet_entry, layout_records = _layout_collection(inputs.source_index, resolved)
        reconciliation = reconcile_source_observation_index(archive, inputs.source_index)
        for source_id in deferred_ids:
            entry = _source_entry(inputs.source_index, source_id)
            resolved_span = CapturedTextSpan.model_validate(_resolved_record(resolved, entry))
            if resolved_span != span_by_id[source_id]:
                raise ValueError(f"P2-resolved list source span differs from capture: {source_id}")

        page_groups: list[tuple[Mapping[str, Any], Mapping[str, Any], tuple[Mapping[str, Any], ...]]] = []
        malformed_group = False
        for chunk in layout_records:
            raw_groups = chunk.get("lists", [])
            if not isinstance(raw_groups, Sequence) or isinstance(raw_groups, (str, bytes)):
                malformed_group = True
                continue
            for raw_group in raw_groups:
                if not isinstance(raw_group, Mapping):
                    malformed_group = True
                    continue
                raw_items = raw_group.get("items", [])
                if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
                    malformed_group = True
                    continue
                local_items: list[Mapping[str, Any]] = []
                page_unknown = False
                for raw_item in raw_items:
                    if not isinstance(raw_item, Mapping):
                        page_unknown = True
                        continue
                    item_page = _item_page(raw_item, chunk)
                    if item_page is None:
                        start, end = chunk.get("page_start"), chunk.get("page_end")
                        if type(start) is int and type(end) is int and start <= page_number <= end:
                            page_unknown = True
                    elif item_page == page_number:
                        local_items.append(raw_item)
                if page_unknown:
                    page_groups.append((chunk, raw_group, ()))
                    malformed_group = True
                elif local_items:
                    page_groups.append((chunk, raw_group, tuple(local_items)))

        mapped_groups: list[_MappedGroup] = []
        group_source_sets: list[set[str]] = []
        accepted_group_indexes: list[int] = []
        accepted_provider_group_indexes: list[int] = []
        unsupported_hierarchy = False
        for provider_group_index, (chunk, _raw_group, raw_items) in enumerate(page_groups):
            if not raw_items:
                continue
            mapped_items: list[_MappedItem] = []
            item_valid = True
            for raw_item in raw_items:
                spans = _map_item(raw_item, chunk, page_number, page_spans, deferred_ids)
                if spans is None:
                    item_valid = False
                    break
                marker_info = _marker_info_for_spans(spans)
                marker = marker_info[0] if marker_info is not None and marker_info[1] != "unsupported" else None
                family = marker_info[1] if marker_info is not None else None
                number = marker_info[2] if marker_info is not None else None
                mapped_items.append(_MappedItem(spans, marker, family, number))
            mapped_source_ids = [
                span.source_address.stable_id
                for item in mapped_items for span in item.spans
            ]
            if mapped_source_ids:
                mapped_group_source_ids = set(mapped_source_ids)
                all_group_index = len(group_source_sets)
                group_source_sets.append(mapped_group_source_ids)
            else:
                continue
            if not item_valid or len(mapped_source_ids) != len(mapped_group_source_ids):
                continue
            if _has_nested_or_irregular_structure(raw_items, page_number):
                unsupported_hierarchy = True
                continue
            group = _classify_group(mapped_items)
            if (
                group is None
                or not _validate_group_source_order(group, page_spans)
                or any(_item_text_projections(item) is None for item in group.items)
            ):
                continue
            mapped_groups.append(group)
            accepted_group_indexes.append(all_group_index)
            accepted_provider_group_indexes.append(provider_group_index)

        overlapping_groups: set[int] = set()
        for left in range(len(group_source_sets)):
            for right in range(left + 1, len(group_source_sets)):
                if group_source_sets[left].intersection(group_source_sets[right]):
                    overlapping_groups.update((left, right))
        non_overlapping_groups = [
            (
                accepted_provider_group_indexes[index],
                accepted_group_indexes[index],
                group,
            )
            for index, group in enumerate(mapped_groups)
            if accepted_group_indexes[index] not in overlapping_groups
        ]
        boundary_rejected_group_indexes: set[int] = set()
        boundary_gap_source_ids: set[str] = set()
        source_order_rejected_group_indexes: set[int] = set()
        for left_record, right_record in zip(
            non_overlapping_groups, non_overlapping_groups[1:]
        ):
            left_provider_index, left_source_index, left_group = left_record
            right_provider_index, right_source_index, right_group = right_record
            if right_provider_index != left_provider_index + 1:
                continue
            if not _groups_follow_source_order(left_group, right_group):
                source_order_rejected_group_indexes.update((
                    left_source_index, right_source_index,
                ))
                continue
            if not _groups_are_consecutive_numbered(left_group, right_group):
                continue
            gap_ids = _intervening_source_ids(left_group, right_group, page_spans)
            if gap_ids:
                boundary_rejected_group_indexes.add(left_source_index)
                boundary_gap_source_ids.update(gap_ids)

        boundary_rejected_source_ids = (
            set().union(*(
                group_source_sets[index] for index in boundary_rejected_group_indexes
            ))
            if boundary_rejected_group_indexes else set()
        )
        source_order_rejected_source_ids = (
            set().union(*(
                group_source_sets[index] for index in source_order_rejected_group_indexes
            ))
            if source_order_rejected_group_indexes else set()
        )
        valid_groups = [
            group for index, group in enumerate(mapped_groups)
            if accepted_group_indexes[index] not in overlapping_groups
            and accepted_group_indexes[index] not in boundary_rejected_group_indexes
            and accepted_group_indexes[index] not in source_order_rejected_group_indexes
        ]
        claimed_ids = {
            span.source_address.stable_id
            for group in valid_groups
            for item in group.items for span in item.spans
        }
        if malformed_group:
            findings: list[SpecialistFinding] = [
                SpecialistFinding(
                    code="LIST_LAYOUT_METADATA_INCOMPLETE",
                    severity="warning",
                    message="One or more P1 layout-list groups or item page identities were incomplete.",
                    source_ids=tuple(sorted(deferred_ids)),
                )
            ]
        else:
            findings = []
        if unsupported_hierarchy:
            findings.append(SpecialistFinding(
                code="LIST_NESTING_NOT_SUPPORTED",
                severity="warning",
                message="Nested or irregular indentation evidence was detected; affected provider groups were not flattened into a simple list.",
                source_ids=tuple(sorted(deferred_ids - claimed_ids)),
            ))
        if overlapping_groups:
            findings.append(SpecialistFinding(
                code="LIST_ITEM_SOURCE_OVERLAP",
                severity="warning",
                message="Multiple provider list groups claim the same original text spans; overlapping groups were not projected.",
                source_ids=tuple(sorted(set().union(*(
                    group_source_sets[index] for index in overlapping_groups
                )))),
            ))
        if source_order_rejected_group_indexes:
            findings.append(SpecialistFinding(
                code="LIST_GROUP_SOURCE_ORDER_CONFLICT",
                severity="warning",
                message=(
                    "Adjacent provider list groups disagree with original RAWDICT source order; "
                    "both groups were left unresolved rather than projected in provider order."
                ),
                source_ids=tuple(sorted(source_order_rejected_source_ids)),
            ))
        if boundary_rejected_group_indexes:
            findings.append(SpecialistFinding(
                code="LIST_GROUP_BOUNDARY_SOURCE_GAP",
                severity="warning",
                message=(
                    "A consecutive numbered provider group has unclaimed non-empty source "
                    "text before the next group; the preceding candidate was left unresolved "
                    "because its final item may continue outside the provider metadata."
                ),
                source_ids=tuple(sorted(
                    boundary_rejected_source_ids | boundary_gap_source_ids
                )),
            ))

        builder = CanonicalDocumentBuilder(working_document)
        dispositions: list[SourceDisposition] = []
        for source_id in sorted(empty_deferred_ids):
            builder.mark_source_consumed(page_number, source_id)
            dispositions.append(SourceDisposition(
                source_id=source_id,
                source_kind="text_span",
                disposition="excluded_empty",
                reason="captured deferred list source span contains no text",
            ))
        if empty_deferred_ids:
            findings.append(SpecialistFinding(
                code="LIST_EMPTY_SOURCE_EXCLUDED",
                severity="info",
                message="Empty deferred text spans were accounted for without creating canonical text nodes.",
                source_ids=tuple(sorted(empty_deferred_ids)),
            ))
        transformations: list[TransformationRecord] = []
        output_ids: list[str] = []
        claims: list[MaterialClaim] = []
        layout_observation_id = (
            source_observation_id(archive.archive_id, facet_entry)
            if facet_entry is not None else None
        )
        layout_group_id = f"layout-list-analysis:{archive.archive_id}"
        text_group_id = f"text-page:{archive.archive_id}:{page_number}"

        def evidence_for(source_ids: Sequence[str]) -> tuple[ClaimEvidenceReference, ...]:
            references: list[ClaimEvidenceReference] = []
            if facet_entry is not None and layout_observation_id is not None:
                references.append(ClaimEvidenceReference(
                    reference_id=f"p4:list:layout:{layout_observation_id}",
                    source_kind="archive_observation",
                    evidence_class="derived_observation",
                    independence_group_id=layout_group_id,
                    source_observation_id=layout_observation_id,
                ))
            for source_id in source_ids:
                entry = _source_entry(inputs.source_index, source_id)
                references.append(ClaimEvidenceReference(
                    reference_id=f"p4:list:source:{source_id}",
                    source_kind="archive_observation",
                    evidence_class="direct_source_observation",
                    independence_group_id=text_group_id,
                    source_observation_id=source_observation_id(archive.archive_id, entry),
                ))
            return tuple(references)

        def correlation_groups(
            references: Sequence[ClaimEvidenceReference],
        ) -> tuple[EvidenceCorrelationGroup, ...]:
            grouped: dict[tuple[str, str], list[str]] = {}
            for reference in references:
                group_id = reference.independence_group_id
                if group_id is None:
                    continue
                basis = (
                    "same_source_observation"
                    if group_id == layout_group_id
                    else "same_text_page"
                )
                key = (group_id, basis)
                grouped.setdefault(key, []).append(reference.reference_id)
            return tuple(
                EvidenceCorrelationGroup(
                    group_id=group_id,
                    basis=basis,
                    evidence_reference_ids=tuple(reference_ids),
                )
                for (group_id, basis), reference_ids in sorted(grouped.items())
            )

        def make_claim(
            claim_type: str,
            source_ids: Sequence[str],
            subject: Mapping[str, Any],
            object_value: Mapping[str, Any],
            outputs: Sequence[tuple[str, Sequence[str]]],
        ) -> MaterialClaim:
            references = evidence_for(source_ids)
            if not references:
                raise ValueError("list claims require archive-backed P1/P2 evidence")
            configuration_value = claim_value_from_python({
                "bbox_tolerance_points": 1.0,
                "maximum_item_left_edge_delta_points": 2.0,
                "marker_families": ["bullet", "decimal"],
                "source_text_match": "whitespace-normalized exact or marker-stripped exact",
                "version": self.version,
            })
            if not isinstance(configuration_value, ClaimObjectValue):
                raise TypeError("list-reconstruction method configuration must be an object")
            return MaterialClaim(
                claim_id=_derived_id("claim", claim_type, *sorted(source_ids)),
                claim_type=claim_type,
                owner="p4.list_reconstruction",
                scope=ClaimScope(
                    scope_kind="page",
                    document_id=f"sha256:{archive.manifest.source_identity.sha256}",
                    page_number=page_number,
                ),
                payload=ClaimPayload(
                    subject=claim_value_from_python(dict(subject)),
                    predicate=claim_type,
                    object=claim_value_from_python(dict(object_value)),
                ),
                supporting_evidence=references,
                evidence_correlation_groups=correlation_groups(references),
                method=ClaimMethod.from_configuration(
                    method_id="p4.list_reconstruction.layout_reconciliation",
                    algorithm="pymupdf-layout-list-to-rawdict-span-reconciliation",
                    version=self.version,
                    configuration=configuration_value,
                ),
                assessment=ClaimAssessment(
                    level="TENTATIVE",
                    rationale=(
                        "P1 layout-derived list metadata reconciles to original RAWDICT spans. "
                        "This supports a page-local list candidate but does not establish "
                        "native/tagged semantics or cross-page continuation."
                    ),
                ),
                disposition="accepted_with_qualification",
                canonical_outputs=tuple(
                    ClaimOutputReference(
                        output_id=output_id,
                        parent_lineage=tuple(sorted(lineage)),
                    )
                    for output_id, lineage in outputs
                ),
            )

        # P4 – Stage 2: construct LIST/LIST_ITEM roots and children; no paragraph reclassification.
        for group in valid_groups:
            item_source_ids = [
                tuple(span.source_address.stable_id for span in item.spans)
                for item in group.items
            ]
            all_source_ids = tuple(
                source_id for item_ids in item_source_ids for source_id in item_ids
            )
            item_ids: list[UUID] = []
            segment_ids_by_item: list[list[UUID]] = []
            list_id = _derived_id("list", *all_source_ids)
            list_element = DocumentElement(
                id=list_id,
                type=ElementType.LIST,
                page_number=page_number,
                sequence=0,
                bounds=_bounds(tuple(span for item in group.items for span in item.spans)),
                source_addresses=[
                    span.source_address for item in group.items for span in item.spans
                ],
                payload=ListPayload(style=group.style, start=group.start),
                metadata={
                    "p4_specialist": self.specialist_id,
                    "source_evidence": "p1_layout_lists_reconciled_to_rawdict",
                    "semantic_status": "tentative_candidate",
                    "reading_order_status": "provider_group_order_only",
                },
            )
            builder.add_root(list_element)
            output_ids.append(str(list_id))
            for item_sequence, item in enumerate(group.items):
                source_ids = tuple(span.source_address.stable_id for span in item.spans)
                item_id = _derived_id("list-item", *source_ids)
                item_ids.append(item_id)
                item_projections = _item_text_projections(item)
                if item_projections is None:
                    raise ValueError("accepted list item has no exact marker source range")
                marker_ranges = [
                    {"source_id": span.source_address.stable_id,
                     "start": marker_range[0], "end": marker_range[1]}
                    for span in item.spans
                    if (marker_range := _marker_source_range(span, item.marker)) is not None
                ]
                item_element = DocumentElement(
                    id=item_id,
                    type=ElementType.LIST_ITEM,
                    parent_id=list_id,
                    page_number=page_number,
                    sequence=item_sequence,
                    bounds=_bounds(item.spans),
                    source_addresses=[span.source_address for span in item.spans],
                    payload=ListItemPayload(marker=item.marker),
                    metadata={
                        "p4_specialist": self.specialist_id,
                        "source_native_positions": [
                            list(span.source_address.native_position) for span in item.spans
                        ],
                        "text_ownership": "marker_owned_by_list_item_content_owned_by_text_segments",
                        "marker_source_ranges": marker_ranges,
                    },
                )
                builder.add_child(list_id, item_element)
                output_ids.append(str(item_id))
                segment_ids: list[UUID] = []
                segment_id_by_source: dict[str, UUID] = {}
                for segment_sequence, (
                    span, range_start, range_end, content_text
                ) in enumerate(item_projections):
                    source_id = span.source_address.stable_id
                    segment_id = _derived_id(
                        "text-segment", source_id, str(range_start), str(range_end)
                    )
                    segment_ids.append(segment_id)
                    segment_id_by_source[source_id] = segment_id
                    segment = DocumentElement(
                        id=segment_id,
                        type=ElementType.TEXT_SEGMENT,
                        parent_id=item_id,
                        page_number=page_number,
                        sequence=segment_sequence,
                        bounds=(
                            SpatialBounds(
                                x0=span.bounds[0],
                                y0=span.bounds[1],
                                x1=span.bounds[2],
                                y1=span.bounds[3],
                                coordinate_space=span.coordinate_space,
                            ) if span.bounds is not None else None
                        ),
                        source_addresses=[span.source_address],
                        payload=TextSegmentPayload(text=content_text, style=span.style),
                        metadata={
                            "p4_specialist": self.specialist_id,
                            "source_native_position": list(span.source_address.native_position),
                            "source_text_range": {"start": range_start, "end": range_end},
                            "text_ownership": "content_only_marker_excluded",
                        },
                    )
                    builder.add_child(item_id, segment)
                    output_ids.append(str(segment_id))
                segment_ids_by_item.append(segment_ids)
                for span in item.spans:
                    source_id = span.source_address.stable_id
                    builder.mark_source_consumed(page_number, source_id)
                    if span.text:
                        dispositions.append(SourceDisposition(
                            source_id=source_id,
                            source_kind="text_span",
                            disposition="represented",
                            canonical_target_ids=(
                                str(list_id), str(item_id),
                                *((str(segment_id_by_source[source_id]),)
                                  if source_id in segment_id_by_source else ()),
                            ),
                            reason="original RAWDICT span is represented under a directly created LIST_ITEM",
                        ))
                    else:
                        dispositions.append(SourceDisposition(
                            source_id=source_id,
                            source_kind="text_span",
                            disposition="excluded_empty",
                            reason="captured list-item text span is empty",
                        ))
                claims.append(make_claim(
                    "list_item_membership",
                    source_ids,
                    {"list_id": str(list_id), "item_source_ids": list(source_ids)},
                    {"decision": "member_of_list", "marker": item.marker},
                    ((str(item_id), source_ids), *(
                        (str(segment_id), source_ids) for segment_id in segment_ids
                    )),
                ))
                if item.marker is not None:
                    claims.append(make_claim(
                        "list_marker_interpretation",
                        source_ids,
                        {"item_source_ids": list(source_ids)},
                        {"marker": item.marker, "style": group.style},
                        ((str(item_id), source_ids),),
                    ))
            claims.append(make_claim(
                "list_grouping",
                all_source_ids,
                {"item_source_ids": [list(item_ids) for item_ids in item_source_ids]},
                {"decision": "forms_page_local_list", "style": group.style, "start": group.start},
                ((str(list_id), all_source_ids),),
            ))
            transformations.append(TransformationRecord(
                transformation_id=str(_derived_id("transformation", *all_source_ids)),
                operation="reconstruct_page_local_list",
                rule_version=self.version,
                input_source_ids=all_source_ids,
                output_element_ids=(
                    str(list_id),
                    *(str(item_id) for item_id in item_ids),
                    *(
                        str(segment_id)
                        for segment_ids in segment_ids_by_item
                        for segment_id in segment_ids
                    ),
                ),
                evidence=(
                    "P2 reverse-resolved document-scoped layout_lists collection",
                    "P2 reverse-resolved original RAWDICT text-span observations",
                    "page-local item bbox/text reconciliation",
                ),
            ))

        unresolved_ids = deferred_ids - claimed_ids - empty_deferred_ids
        for source_id in sorted(unresolved_ids):
            if source_id in source_order_rejected_source_ids:
                reason = (
                    "adjacent provider list groups disagree with original RAWDICT source order; "
                    "neither group can be projected in provider order"
                )
            elif source_id in boundary_rejected_source_ids:
                reason = (
                    "a consecutive numbered provider group has intervening unclaimed source "
                    "text, so the preceding candidate's final item cannot be established as complete"
                )
            else:
                reason = (
                    "P1 list-item metadata could not be mapped uniquely to a supported "
                    "page-local list group and original RAWDICT source span"
                )
            dispositions.append(SourceDisposition(
                source_id=source_id,
                source_kind="text_span",
                disposition="unresolved",
                reason=reason,
            ))
        if unresolved_ids:
            findings.append(SpecialistFinding(
                code="LIST_ITEM_SOURCE_UNRESOLVED",
                severity="warning",
                message="Some Stage 1 deferred list spans remain unprojected and unconsumed.",
                source_ids=tuple(sorted(unresolved_ids)),
            ))
        disposition_ids = [item.source_id for item in dispositions]
        if set(disposition_ids) != deferred_ids or len(disposition_ids) != len(deferred_ids):
            raise ValueError("Stage 2 must emit exactly one disposition per Stage 1 deferred span")

        if output_ids:
            _reconcile_page_root_order(working_document, page_number)
        validated_document = builder.validate()
        if not inputs.baseline.verify() or inputs.baseline.canonical_json != baseline_json:
            raise ValueError("CanonicalDocument A changed during list reconstruction")
        claim_set = ClaimSet(claims=tuple(sorted(claims, key=lambda claim: str(claim.claim_id))))
        claim_evidence_index = build_claim_evidence_index(archive, inputs.source_index, claim_set)
        claim_evidence_index.verify_binding(archive, inputs.source_index)
        page_result = ListReconstructionPageResult(
            specialist_id=self.specialist_id,
            specialist_version=self.version,
            page_number=page_number,
            status=(
                "partial" if unresolved_ids else "completed" if dispositions else "not_applicable"
            ),
            source_dispositions=tuple(sorted(dispositions, key=lambda item: item.source_id)),
            transformations=tuple(transformations),
            findings=tuple(findings),
            output_element_ids=tuple(output_ids),
            inventory_reconciliation=reconciliation,
            unresolved_source_ids=tuple(sorted(unresolved_ids)),
        )
        return ListReconstructionExecutionResult(
            page_result=page_result,
            working_document=validated_document,
            claim_set=claim_set,
            claim_evidence_index=claim_evidence_index,
        )


def register_list_reconstruction_specialist(
    registry: SpecialistRegistry,
) -> ListReconstructionSpecialist:
    """Register Stage 2 without creating or owning another CanonicalDocument."""
    specialist = ListReconstructionSpecialist()
    registry.register(SpecialistDescriptor(
        specialist_id=specialist.specialist_id,
        probe=specialist.probe,
        execute=specialist.run,
        version=specialist.version,
        source_element_types=("text_span",),
        facet_names=("layout_lists",),
    ))
    return specialist
