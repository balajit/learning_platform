"""Archive-backed page-local text flow and conservative paragraph composition."""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any, Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    OrderSequence,
    SourceAddress,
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
    CapturedTextBlock,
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

_NAMESPACE = UUID("bdc52e6c-50b2-5d6f-89aa-7d9f2c3b5b32")


class TextLineBoundaryDecision(BaseModel):
    """One evidence-backed decision for an adjacent pair of native text lines."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    previous_block_source_id: str = Field(min_length=1)
    current_block_source_id: str = Field(min_length=1)
    previous_line_index: int = Field(ge=0)
    current_line_index: int = Field(ge=0)
    decision: Literal["join_candidate", "preserve_separate_flow_units"]
    reason: str = Field(min_length=1)
    previous_span_ids: tuple[str, ...]
    current_span_ids: tuple[str, ...]


class TextLineGroup(BaseModel):
    """A conservative line group; status does not assert heading/list semantics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    line_indices: tuple[int, ...]
    span_ids: tuple[str, ...]
    grouping_status: str = Field(min_length=1)
    boundary_reason: str | None = None
    boundary_decisions: tuple[TextLineBoundaryDecision, ...] = ()
    evidence: tuple[str, ...] = ()


class TextFlowPageResult(PageSpecialistResult):
    """Text-specialist result with line/paragraph candidate diagnostics."""

    line_groups: tuple[TextLineGroup, ...] = ()
    deferred_list_item_source_ids: tuple[str, ...] = ()
    inventory_reconciliation: InventoryReconciliationResult


@dataclass(frozen=True, slots=True)
class TextFlowExecutionResult:
    """Intermediate page result plus the one shared CanonicalDocument B instance."""

    page_result: TextFlowPageResult
    working_document: CanonicalDocument
    claim_set: ClaimSet
    claim_evidence_index: ClaimEvidenceIndex


@dataclass(frozen=True, slots=True)
class TextFlowInput:
    archive: CaptureArchive
    source_index: SourceObservationIndex
    baseline: SealedCanonicalDocument
    mapping_report: BaselineMappingReport
    capture: CaptureObservationDocument
    working_document: CanonicalDocument
    page_number: int
    reserved_source_ids: tuple[str, ...] = ()


def _derived_id(kind: str, *parts: str) -> UUID:
    digest = hashlib.sha256("\\x1f".join(parts).encode("utf-8")).hexdigest()
    return uuid5(_NAMESPACE, f"text-flow-v1:{kind}:{digest}")


def _source_entry(index: SourceObservationIndex, source: SourceAddress) -> SourceObservationEntry:
    matches = [
        item for item in index.entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.stable_id == source.stable_id
    ]
    if len(matches) != 1:
        raise ValueError(f"P2 must contain exactly one entry for source {source.stable_id}")
    return matches[0]


def _resolved_record(
    resolved: Mapping[tuple[str, ...], tuple[Any, ...]], entry: SourceObservationEntry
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


def _bounds(spans: tuple[CapturedTextSpan, ...]) -> SpatialBounds | None:
    boxes = [item.bounds for item in spans if item.bounds is not None]
    if not boxes:
        return None
    spaces = {item.coordinate_space for item in spans if item.bounds is not None}
    if len(spaces) != 1:
        raise ValueError("text spans in one paragraph use incompatible coordinate spaces")
    return SpatialBounds(
        x0=min(item[0] for item in boxes), y0=min(item[1] for item in boxes),
        x1=max(item[2] for item in boxes), y1=max(item[3] for item in boxes),
        coordinate_space=next(iter(spaces)),
    )


def _line_box(
    spans: tuple[CapturedTextSpan, ...], line: Mapping[str, Any] | None
) -> tuple[float, float, float, float] | None:
    if line is not None and isinstance(line.get("bounds"), (list, tuple)) and len(line["bounds"]) == 4:
        bounds = line["bounds"]
        return float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3])
    boxes = [item.bounds for item in spans if item.bounds is not None]
    if not boxes:
        return None
    return (
        float(min(item[0] for item in boxes)),
        float(min(item[1] for item in boxes)),
        float(max(item[2] for item in boxes)),
        float(max(item[3] for item in boxes)),
    )


def _can_join_lines(
    previous: tuple[float, float, float, float] | None,
    current: tuple[float, float, float, float] | None,
    previous_meta: Mapping[str, Any] | None,
    current_meta: Mapping[str, Any] | None,
) -> tuple[bool, str]:
    if previous is None or current is None:
        return False, "line geometry unavailable; preserve separate flow units"
    if previous_meta is None or current_meta is None:
        return False, "line direction metadata unavailable; preserve separate flow units"
    if previous_meta.get("direction") != current_meta.get("direction"):
        return False, "line directions differ"
    if previous_meta.get("writing_mode") != current_meta.get("writing_mode"):
        return False, "line writing modes differ"
    previous_height = max(0.0, previous[3] - previous[1])
    current_height = max(0.0, current[3] - current[1])
    reference_height = max(previous_height, current_height)
    if reference_height <= 0:
        return False, "line height is not measurable"
    vertical_gap = current[1] - previous[3]
    if vertical_gap < -0.25 * reference_height or vertical_gap > 1.5 * reference_height:
        return False, "vertical line gap exceeds conservative paragraph continuity bound"
    if abs(current[0] - previous[0]) > 0.75 * reference_height:
        return False, "left-edge displacement suggests a new paragraph or indentation"
    return True, "same block, compatible direction, baseline geometry and line spacing"


def compose_text_lines(block: CapturedTextBlock) -> tuple[TextLineGroup, ...]:
    """Group spans by native RAWDICT line identity, then join only supported neighbors."""
    by_line: dict[int, list[CapturedTextSpan]] = defaultdict(list)
    seen_span_ids: set[str] = set()
    for span in block.spans:
        position = span.source_address.native_position
        if len(position) != 3:
            raise ValueError("text-span native_position must be (block, line, span)")
        block_index, line_index, _ = position
        if not block.source_address.native_position or block_index != block.source_address.native_position[0]:
            raise ValueError("text span belongs to a different native text block")
        if span.source_address.stable_id in seen_span_ids:
            raise ValueError("text block contains duplicate text-span source identity")
        seen_span_ids.add(span.source_address.stable_id)
        by_line[line_index].append(span)
    line_meta = {
        int(item.get("line_index", -1)): item
        for item in block.line_geometry
        if isinstance(item, Mapping)
    }
    line_records: list[tuple[int, tuple[CapturedTextSpan, ...], tuple[float, float, float, float] | None, Mapping[str, Any] | None]] = []
    for line_index in sorted(by_line):
        spans = tuple(sorted(by_line[line_index], key=lambda item: item.source_address.native_position[2]))
        meta = line_meta.get(line_index)
        line_records.append((line_index, spans, _line_box(spans, meta), meta))
    if not line_records:
        return ()
    heights = [box[3] - box[1] for _, _, box, _ in line_records if box and box[3] > box[1]]
    typical_height = median(heights) if heights else 0.0
    groups: list[list[tuple[int, tuple[CapturedTextSpan, ...], tuple[float, float, float, float] | None, Mapping[str, Any] | None]]] = []
    boundary_reasons: list[str] = []
    decisions_by_group: list[list[TextLineBoundaryDecision]] = []
    for record in line_records:
        if not groups:
            groups.append([record])
            boundary_reasons.append("first line in native block")
            decisions_by_group.append([])
            continue
        previous_record = groups[-1][-1]
        if record[0] != previous_record[0] + 1:
            join, reason = (
                False,
                "one or more intervening native lines are owned by another specialist",
            )
        else:
            join, reason = _can_join_lines(
                previous_record[2], record[2], previous_record[3], record[3]
            )
        decision = TextLineBoundaryDecision(
            previous_block_source_id=block.source_address.stable_id,
            current_block_source_id=block.source_address.stable_id,
            previous_line_index=previous_record[0],
            current_line_index=record[0],
            decision="join_candidate" if join else "preserve_separate_flow_units",
            reason=reason,
            previous_span_ids=tuple(item.source_address.stable_id for item in previous_record[1]),
            current_span_ids=tuple(item.source_address.stable_id for item in record[1]),
        )
        if join:
            groups[-1].append(record)
            boundary_reasons[-1] = reason
            decisions_by_group[-1].append(decision)
        else:
            groups.append([record])
            boundary_reasons.append(reason)
            decisions_by_group.append([decision])
    results: list[TextLineGroup] = []
    for group_index, group in enumerate(groups):
        spans = tuple(span for item in group for span in item[1])
        results.append(TextLineGroup(
            line_indices=tuple(item[0] for item in group),
            span_ids=tuple(item.source_address.stable_id for item in spans),
            grouping_status="multi_line_candidate" if len(group) > 1 else "single_line_flow_unit",
            boundary_reason=boundary_reasons[group_index],
            boundary_decisions=tuple(decisions_by_group[group_index]),
            evidence=(
                "native RAWDICT block and line indices",
                "line geometry, direction and writing mode",
                f"typical line height: {typical_height:.4f}" if typical_height else "line height unavailable",
                boundary_reasons[group_index],
                "adjacent lines satisfy conservative continuity rule" if len(group) > 1
                else "no cross-line merge asserted",
            ),
        ))
    return tuple(results)


def _layout_list_item_bbox(
    item: Mapping[str, Any], chunk_record: Mapping[str, Any], page_number: int
) -> tuple[float, float, float, float] | None:
    raw_bbox = item.get("bbox")
    if not isinstance(raw_bbox, Sequence) or isinstance(raw_bbox, (str, bytes)):
        return None
    if len(raw_bbox) == 5:
        bbox_page = raw_bbox[0]
        raw_bbox = raw_bbox[1:]
    elif len(raw_bbox) == 4:
        bbox_page = None
    else:
        return None

    item_page = item.get("page")
    if item_page is None:
        item_page = item.get("page_number")
    if item_page is None:
        item_page = bbox_page
    if item_page is None:
        page_start = chunk_record.get("page_start")
        page_end = chunk_record.get("page_end")
        item_page = page_start if page_start == page_end else None
    if type(item_page) is not int or item_page != page_number:
        return None

    try:
        bounds = tuple(float(value) for value in raw_bbox)
    except (TypeError, ValueError):
        return None
    if len(bounds) != 4 or not all(value == value and abs(value) != float("inf") for value in bounds):
        return None
    x0, y0, x1, y1 = bounds
    if x1 < x0 or y1 < y0:
        return None
    return (x0, y0, x1, y1)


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


def _layout_list_span_ids(
    layout_records: Sequence[Mapping[str, Any]],
    page_number: int,
    spans: Sequence[CapturedTextSpan],
) -> set[str]:
    """Reserve RAWDICT spans for direct Stage 2 projection when P1 reports list content.

    Item bboxes/text are conservative ownership hints, not final semantic proof.
    Stage 2 must reconcile item metadata to exact original spans before creating
    LIST_ITEM nodes. Incomplete provider item metadata reserves the affected page
    as unresolved rather than allowing a paragraph to be created by default.
    """
    reserved: set[str] = set()
    for chunk_record in layout_records:
        raw_groups = chunk_record.get("lists", [])
        if not isinstance(raw_groups, Sequence) or isinstance(raw_groups, (str, bytes)):
            raw_groups = ()
        types = chunk_record.get("types", [])
        provider_reports_list = (
            isinstance(types, Sequence)
            and not isinstance(types, (str, bytes))
            and "list" in types
        )
        page_start = chunk_record.get("page_start")
        page_end = chunk_record.get("page_end")
        chunk_covers_page = (
            type(page_start) is int
            and type(page_end) is int
            and page_start <= page_number <= page_end
        )
        item_count = 0
        has_unmapped_item = False
        for group in raw_groups:
            if not isinstance(group, Mapping):
                continue
            raw_items = group.get("items", [])
            if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
                continue
            for item in raw_items:
                if not isinstance(item, Mapping):
                    continue
                item_count += 1
                raw_bbox = item.get("bbox")
                item_page = item.get("page", item.get("page_number"))
                if item_page is None and isinstance(raw_bbox, Sequence) and not isinstance(
                    raw_bbox, (str, bytes)
                ) and len(raw_bbox) == 5:
                    item_page = raw_bbox[0]
                if item_page is None:
                    item_page = page_start if page_start == page_end else None
                if item_page is not None:
                    if type(item_page) is not int:
                        has_unmapped_item = True
                        continue
                    if item_page != page_number:
                        continue
                if item_page is None:
                    has_unmapped_item = True
                    continue

                # P4 – Stage 1: keep candidate ownership local until its full
                # provider text is reconciled; a partial bbox hit is not a complete
                # reservation for a wrapped list item.
                item_reserved: set[str] = set()
                item_bbox = _layout_list_item_bbox(item, chunk_record, page_number)
                if item_bbox is not None:
                    tolerance = 1.0
                    matched_line_keys: set[tuple[int, int]] = set()
                    for span in spans:
                        if span.bounds is None:
                            continue
                        x0, y0, x1, y1 = span.bounds
                        if (
                            x0 >= item_bbox[0] - tolerance
                            and y0 >= item_bbox[1] - tolerance
                            and x1 <= item_bbox[2] + tolerance
                            and y1 <= item_bbox[3] + tolerance
                        ):
                            item_reserved.add(span.source_address.stable_id)
                            position = span.source_address.native_position
                            if len(position) == 3:
                                matched_line_keys.add((position[0], position[1]))
                    # A marker can be a separate span just outside the provider's
                    # item bbox while sharing the same native RAWDICT line.
                    for span in spans:
                        position = span.source_address.native_position
                        if len(position) == 3 and (position[0], position[1]) in matched_line_keys:
                            item_reserved.add(span.source_address.stable_id)

                item_text = item.get("text")
                if not isinstance(item_text, str) or not item_text.strip():
                    has_unmapped_item = True
                    continue
                normalized_item = " ".join(item_text.split())

                def matches_provider_text(source_ids: set[str]) -> bool:
                    source_text = " ".join(_captured_source_text([
                        span for span in spans
                        if span.source_address.stable_id in source_ids
                    ]).split())
                    without_marker = re.sub(
                        r"^\s*(?:[•‣◦▪▫⁃]|\d{1,3}[.)])\s*",
                        "",
                        source_text,
                        count=1,
                    )
                    if source_text == normalized_item or without_marker == normalized_item:
                        return True
                    marker_spans = [
                        span for span in spans
                        if span.source_address.stable_id in source_ids
                        and re.fullmatch(r" *(?:[•‣◦▪▫⁃]|[0-9]{1,3}[.)]) *", span.text)
                    ]
                    if len(marker_spans) != 1:
                        return False
                    content_text = " ".join(_captured_source_text([
                        span for span in spans
                        if span.source_address.stable_id in source_ids
                        and span is not marker_spans[0]
                    ]).split())
                    expected_content = re.sub(
                        r"^ *(?:[•‣◦▪▫⁃]|[0-9]{1,3}[.)]) *",
                        "",
                        normalized_item,
                        count=1,
                    )
                    return content_text == expected_content

                if not item_reserved or not matches_provider_text(item_reserved):
                    # Exact contiguous text matching is also required when bbox
                    # geometry captures only the first line of a wrapped item.
                    ordered_spans = sorted(
                        spans, key=lambda span: span.source_address.native_position
                    )
                    exact_candidates: list[set[str]] = []
                    for start_index in range(len(ordered_spans)):
                        candidate_spans: list[CapturedTextSpan] = []
                        for candidate in ordered_spans[start_index:]:
                            candidate_spans.append(candidate)
                            candidate_text = " ".join(
                                _captured_source_text(candidate_spans).split()
                            )
                            without_marker = re.sub(
                                r"^\s*(?:[•‣◦▪▫⁃]|\d{1,3}[.)])\s*",
                                "",
                                candidate_text,
                                count=1,
                            )
                            if (
                                candidate_text == normalized_item
                                or without_marker == normalized_item
                                or matches_provider_text({
                                    span.source_address.stable_id
                                    for span in candidate_spans
                                })
                            ):
                                exact_candidates.append({
                                    span.source_address.stable_id for span in candidate_spans
                                })
                                break
                            if len(candidate_text) > len(normalized_item) + 8:
                                break
                    item_reserved = (
                        exact_candidates[0] if len(exact_candidates) == 1 else set()
                    )

                if item_reserved and matches_provider_text(item_reserved):
                    reserved.update(item_reserved)
                else:
                    has_unmapped_item = True

        # PyMuPDF can report a list type while omitting usable item details. Do
        # not turn the affected text into a paragraph by default; defer the page
        # to Stage 2 with explicit unresolved source dispositions.
        if provider_reports_list and chunk_covers_page and (
            item_count == 0 or has_unmapped_item
        ):
            reserved.update(span.source_address.stable_id for span in spans)
    return reserved

def _resolved_layout_list_records(
    source_index: SourceObservationIndex,
    resolved: Mapping[tuple[str, ...], tuple[Any, ...]],
) -> tuple[Mapping[str, Any], ...]:
    entries = [
        item for item in source_index.entries
        if item.reference_kind == "facet_collection" and item.facet_name == "layout_lists"
    ]
    if not entries:
        return ()
    if len(entries) != 1:
        raise ValueError("P2 must contain one document-scoped layout_lists collection")
    values = resolved.get(entries[0].identity_key)
    if values is None or len(values) != 1 or not isinstance(values[0], list):
        raise ValueError("P2 layout_lists collection did not resolve to one archived list")
    if not all(isinstance(item, Mapping) for item in values[0]):
        raise ValueError("P1 layout_lists collection contains a non-mapping chunk record")
    return tuple(values[0])


class TextFlowSpecialist:
    """First P4 specialist: exact span preservation plus conservative page-local flow."""

    specialist_id = "text_flow"
    version = "1.1"

    def probe(
        self, source_index: SourceObservationIndex, page_number: int
    ) -> SpecialistProposal:
        span_ids = tuple(sorted(
            source_address.stable_id
            for item in source_index.entries
            if item.reference_kind == "source_address"
            and (source_address := item.source_address) is not None
            and source_address.page_number == page_number
            and source_address.element_type == "text_span"
        ))
        if span_ids:
            return SpecialistProposal(
                specialist_id=self.specialist_id, page_number=page_number,
                status="applicable",
                evidence_source_ids=span_ids,
                reasons=("P2 contains archive-resolvable text-span source observations",),
            )
        coverage = [
            item for item in source_index.coverage
            if item.scope_kind == "page" and item.page_number == page_number
            and item.facet_name in {"text", "rawdict", "text_page"}
        ]
        status: Literal["unsupported", "unavailable", "not_applicable"]
        if any(item.status == "unsupported" for item in coverage):
            status, reason = "unsupported", "the selected capture profile does not support the text facet"
        elif any(item.status in {"unavailable", "capture_failed", None} for item in coverage):
            status, reason = "unavailable", "text evidence was not successfully captured for this page"
        elif coverage and all(item.status in {"checked_absent", "not_applicable"} for item in coverage):
            status, reason = "not_applicable", "the text facet completed and reported no text observations"
        else:
            status, reason = "unavailable", "P2 has no text spans and no conclusive successful-empty text outcome"
        return SpecialistProposal(
            specialist_id=self.specialist_id, page_number=page_number,
            status=status, reasons=(reason,),
        )

    def run(self, inputs: TextFlowInput) -> TextFlowExecutionResult:
        archive = inputs.archive
        if not inputs.baseline.verify():
            raise ValueError("sealed CanonicalDocument A failed integrity verification")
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
        baseline_document = inputs.baseline.load_document()
        if baseline_document.document_id != inputs.working_document.document_id:
            raise ValueError("CanonicalDocument A and B must share logical document identity")
        if inputs.working_document.metadata.extraction is None or (
            inputs.working_document.metadata.extraction.archive_id != archive.archive_id
        ):
            raise ValueError("working CanonicalDocument B is not bound to this capture archive")
        if inputs.working_document.document_id != inputs.capture.document_id:
            raise ValueError("working CanonicalDocument B belongs to another document")
        page_matches = [item for item in inputs.capture.pages if item.page_number == inputs.page_number]
        if len(page_matches) != 1:
            raise ValueError(f"capture must contain exactly one page {inputs.page_number}")
        page = page_matches[0]
        resolver = SourceObservationResolver()
        resolved = resolver.resolve_entries(archive, inputs.source_index)
        layout_list_records = _resolved_layout_list_records(inputs.source_index, resolved)
        deferred_list_item_source_ids = _layout_list_span_ids(
            layout_list_records,
            inputs.page_number,
            tuple(span for block in page.text_blocks for span in block.spans),
        )
        reconciliation = reconcile_source_observation_index(archive, inputs.source_index)
        mapping_by_source = {
            item.source_reference_id: item for item in inputs.mapping_report.observations
        }
        builder = CanonicalDocumentBuilder(inputs.working_document)
        dispositions: list[SourceDisposition] = []
        transformations: list[TransformationRecord] = []
        findings: list[SpecialistFinding] = []
        line_groups: list[TextLineGroup] = []
        paragraph_ids: list[UUID] = []
        output_ids: list[str] = []
        paragraph_by_line: dict[tuple[str, int], UUID] = {}
        paragraph_lineage_by_id: dict[str, tuple[str, ...]] = {}
        boundary_decisions: list[TextLineBoundaryDecision] = []
        block_edges: list[tuple[str, int, tuple[str, ...], int, tuple[str, ...]]] = []
        p3_boundary_claims: list[MaterialClaim] = []
        expected_span_ids: set[str] = set()
        declared_span_ids = {
            item.stable_id for item in page.source_elements
            if item.element_type == "text_span"
        }
        indexed_span_ids = {
            item.source_address.stable_id for item in inputs.source_index.entries
            if item.reference_kind == "source_address"
            and item.source_address is not None
            and item.source_address.page_number == inputs.page_number
            and item.source_address.element_type == "text_span"
        }
        if declared_span_ids != indexed_span_ids:
            raise ValueError("P2 text-span inventory differs from the page's declared source elements")
        if not set(inputs.reserved_source_ids).issubset(declared_span_ids):
            raise ValueError("table reservation references text spans outside the captured page inventory")

        for block in sorted(page.text_blocks, key=lambda item: item.source_address.native_position):
            block_entry = _source_entry(inputs.source_index, block.source_address)
            resolved_block = CapturedTextBlock.model_validate(_resolved_record(resolved, block_entry))
            block_mapping = mapping_by_source.get(block.source_address.stable_id)
            if block_mapping is None or block_mapping.disposition != "unsupported_by_mapping_contract":
                raise ValueError("baseline mapping report does not account for the captured text block")
            if resolved_block != block:
                raise ValueError("resolved P2 text block differs from mapper input page observation")
            builder.mark_source_consumed(inputs.page_number, block.source_address.stable_id)
            span_records: list[CapturedTextSpan] = []
            for span in resolved_block.spans:
                if span.source_address.stable_id in expected_span_ids:
                    raise ValueError("page contains duplicate text-span source identity")
                expected_span_ids.add(span.source_address.stable_id)
                entry = _source_entry(inputs.source_index, span.source_address)
                resolved_span = CapturedTextSpan.model_validate(_resolved_record(resolved, entry))
                if resolved_span != span:
                    raise ValueError("resolved P2 text span differs from its containing block")
                baseline_mapping = mapping_by_source.get(span.source_address.stable_id)
                expected_baseline_disposition = (
                    "intentionally_excluded" if not span.text else "unsupported_by_mapping_contract"
                )
                if baseline_mapping is None or baseline_mapping.disposition != expected_baseline_disposition:
                    raise ValueError("baseline mapping report does not account for the captured text span")
                span_records.append(resolved_span)
            for span in span_records:
                if span.source_address.stable_id in inputs.reserved_source_ids:
                    dispositions.append(SourceDisposition(
                        source_id=span.source_address.stable_id,
                        source_kind="text_span",
                        disposition="unresolved",
                        reason="source span is reserved for accepted P4 table-cell ownership",
                    ))
                    continue
                if span.source_address.stable_id in deferred_list_item_source_ids:
                    # P4 – Stage 1: reserve provider-classified list content for direct Stage 2 construction.
                    dispositions.append(SourceDisposition(
                        source_id=span.source_address.stable_id,
                        source_kind="text_span",
                        disposition="unresolved",
                        reason=(
                            "P1 PyMuPDF layout-list metadata places this span in a list-item "
                            "bbox; reserve it for direct P4 Stage 2 LIST_ITEM projection"
                        ),
                    ))
            flow_block = resolved_block.model_copy(update={
                "spans": [
                    span for span in span_records
                    if span.source_address.stable_id not in deferred_list_item_source_ids
                    and span.source_address.stable_id not in inputs.reserved_source_ids
                ],
            })
            groups = compose_text_lines(flow_block)
            line_groups.extend(groups)
            boundary_decisions.extend(
                decision for group in groups for decision in group.boundary_decisions
            )
            if groups:
                first_group, last_group = groups[0], groups[-1]
                block_edges.append((
                    block.source_address.stable_id,
                    first_group.line_indices[0],
                    tuple(
                        span_id for span_id in first_group.span_ids
                        if span_id in {
                            item.source_address.stable_id
                            for item in block.spans
                            if item.source_address.native_position[1] == first_group.line_indices[0]
                        }
                    ),
                    last_group.line_indices[-1],
                    tuple(
                        span_id for span_id in last_group.span_ids
                        if span_id in {
                            item.source_address.stable_id
                            for item in block.spans
                            if item.source_address.native_position[1] == last_group.line_indices[-1]
                        }
                    ),
                ))
            else:
                # Keep an empty block edge as a barrier so a list-only native block
                # cannot make the preceding and following prose blocks appear adjacent.
                block_edges.append((block.source_address.stable_id, -1, (), -1, ()))
            for group in groups:
                if group.boundary_reason is not None and (
                    "unavailable" in group.boundary_reason or "not measurable" in group.boundary_reason
                ):
                    findings.append(SpecialistFinding(
                        code="TEXT_BOUNDARY_UNRESOLVED", severity="warning",
                        message=group.boundary_reason,
                        source_ids=group.span_ids,
                    ))
            span_by_id = {item.source_address.stable_id: item for item in span_records}
            for group in groups:
                group_spans = tuple(span_by_id[item] for item in group.span_ids)
                nonempty = tuple(item for item in group_spans if item.text)
                for span in group_spans:
                    builder.mark_source_consumed(inputs.page_number, span.source_address.stable_id)
                if not nonempty:
                    for span in group_spans:
                        dispositions.append(SourceDisposition(
                            source_id=span.source_address.stable_id, source_kind="text_span",
                            disposition="excluded_empty", reason="captured text span is empty",
                        ))
                    continue
                paragraph_id = _derived_id(
                    "paragraph", inputs.capture.document_id, str(inputs.page_number),
                    block.source_address.stable_id,
                    *(item.source_address.stable_id for item in nonempty),
                )
                paragraph = DocumentElement(
                    id=paragraph_id, type=ElementType.PARAGRAPH,
                    page_number=inputs.page_number, sequence=len(paragraph_ids),
                    bounds=_bounds(nonempty),
                    source_addresses=[item.source_address for item in nonempty],
                    metadata={
                        "p4_specialist": self.specialist_id,
                        "flow_unit": "paragraph_candidate",
                        "grouping_status": group.grouping_status,
                        "native_block_source_id": block.source_address.stable_id,
                        "native_line_indices": list(group.line_indices),
                        "reading_order_status": "source_order_only",
                    },
                )
                builder.add_root(paragraph)
                segment_elements: list[DocumentElement] = []
                for sequence, span in enumerate(nonempty):
                    segment_id = _derived_id("segment", span.source_address.stable_id)
                    segment = DocumentElement(
                        id=segment_id, type=ElementType.TEXT_SEGMENT,
                        parent_id=paragraph_id, page_number=inputs.page_number,
                        sequence=sequence,
                        bounds=(SpatialBounds(
                            x0=span.bounds[0], y0=span.bounds[1],
                            x1=span.bounds[2], y1=span.bounds[3],
                            coordinate_space=span.coordinate_space,
                        ) if span.bounds is not None else None),
                        source_addresses=[span.source_address],
                        payload=TextSegmentPayload(text=span.text, style=span.style),
                        metadata={
                            "p4_specialist": self.specialist_id,
                            "source_native_position": list(span.source_address.native_position),
                            "text_preservation": "exact_captured_span_text",
                        },
                    )
                    builder.add_child(paragraph_id, segment)
                    segment_elements.append(segment)
                    output_ids.append(str(segment.id))
                paragraph_ids.append(paragraph_id)
                paragraph_lineage_by_id[str(paragraph_id)] = tuple(
                    item.source_address.stable_id for item in nonempty
                )
                for line_index in group.line_indices:
                    paragraph_by_line[(block.source_address.stable_id, line_index)] = paragraph_id
                output_ids.append(str(paragraph_id))
                source_ids = tuple(item.source_address.stable_id for item in nonempty)
                for span in nonempty:
                    dispositions.append(SourceDisposition(
                        source_id=span.source_address.stable_id, source_kind="text_span",
                        disposition="represented",
                        canonical_target_ids=(str(paragraph_id), str(_derived_id("segment", span.source_address.stable_id))),
                        reason="exact captured span text is represented by a source-bound text segment",
                    ))
                transformations.append(TransformationRecord(
                    transformation_id=str(_derived_id("transformation", *source_ids)),
                    operation="compose_paragraph_candidate", rule_version=self.version,
                    input_source_ids=source_ids,
                    output_element_ids=(str(paragraph_id), *(str(item.id) for item in segment_elements)),
                    evidence=(
                        "P2 reverse-resolved text-span SourceAddress records",
                        "captured RAWDICT block/line/span hierarchy",
                        "page-local geometry and writing direction",
                    ),
                ))

        if expected_span_ids != declared_span_ids:
            raise ValueError("typed text blocks do not expose every declared text-span source unit")
        if inputs.reserved_source_ids:
            findings.append(SpecialistFinding(
                code="TEXT_SPANS_RESERVED_FOR_TABLE_CELLS",
                severity="info",
                message="Accepted table topology reserved exact source spans for table-cell composition.",
                source_ids=tuple(sorted(inputs.reserved_source_ids)),
            ))
        if deferred_list_item_source_ids:
            findings.append(SpecialistFinding(
                code="TEXT_SPANS_RESERVED_FOR_LIST_SPECIALIST",
                severity="info",
                message=(
                    "P1 layout-list metadata reserved source spans for direct Stage 2 "
                    "LIST_ITEM construction; no paragraph candidate was created for them."
                ),
                source_ids=tuple(sorted(deferred_list_item_source_ids)),
            ))

        for previous_edge, current_edge in zip(block_edges, block_edges[1:]):
            previous_block_id, _first_prev, _first_prev_ids, last_prev, last_prev_ids = previous_edge
            current_block_id, first_current, first_current_ids, _last_current, _last_current_ids = current_edge
            if last_prev_ids and first_current_ids:
                boundary_decisions.append(TextLineBoundaryDecision(
                    previous_block_source_id=previous_block_id,
                    current_block_source_id=current_block_id,
                    previous_line_index=last_prev,
                    current_line_index=first_current,
                    decision="preserve_separate_flow_units",
                    reason=(
                        "native RAWDICT text block boundary; cross-block composition is not asserted"
                    ),
                    previous_span_ids=last_prev_ids,
                    current_span_ids=first_current_ids,
                ))

        # P3 records each material line-boundary decision independently from the
        # P4 output. These are qualified candidate interpretations, not claims of
        # semantic paragraph truth or human reading order.
        page_independence_group_id = (
            f"text-page:{archive.archive_id}:{inputs.page_number}"
        )
        for decision in boundary_decisions:
            source_ids = tuple(dict.fromkeys((
                *decision.previous_span_ids, *decision.current_span_ids,
            )))
            evidence_references: list[ClaimEvidenceReference] = []
            for source_id in source_ids:
                source_entry = next((
                    item for item in inputs.source_index.entries
                    if item.reference_kind == "source_address"
                    and item.source_address is not None
                    and item.source_address.stable_id == source_id
                ), None)
                if source_entry is None:
                    raise ValueError(f"P2 has no text evidence for P3 boundary source {source_id}")
                observation_id = source_observation_id(archive.archive_id, source_entry)
                evidence_references.append(ClaimEvidenceReference(
                    reference_id=(
                        f"p4:text-flow:{source_id}:boundary:"
                        f"{decision.current_block_source_id}:{decision.current_line_index}"
                    ),
                    source_kind="archive_observation",
                    evidence_class="direct_source_observation",
                    independence_group_id=page_independence_group_id,
                    source_observation_id=observation_id,
                ))
            claim_id = _derived_id(
                "boundary-claim", inputs.capture.document_id, str(inputs.page_number),
                decision.previous_block_source_id, decision.current_block_source_id,
                decision.decision, str(decision.previous_line_index),
                str(decision.current_line_index), *source_ids,
            )
            configuration = claim_value_from_python({
                "maximum_vertical_gap_in_line_heights": 1.5,
                "maximum_left_edge_displacement_in_line_heights": 0.75,
                "maximum_negative_overlap_in_line_heights": 0.25,
                "rule_version": self.version,
                "direction_and_writing_mode_must_match": True,
                "missing_geometry_policy": "preserve_separate_flow_units",
                "cross_native_block_composition": "not_attempted",
            })
            if not isinstance(configuration, ClaimObjectValue):
                raise TypeError("text-flow claim configuration must be an object")
            affected_outputs = tuple(dict.fromkeys(
                str(paragraph_by_line[(block_id, line_index)])
                for block_id, line_index in (
                    (decision.previous_block_source_id, decision.previous_line_index),
                    (decision.current_block_source_id, decision.current_line_index),
                )
                if (block_id, line_index) in paragraph_by_line
            ))
            p3_boundary_claims.append(MaterialClaim(
                claim_id=claim_id,
                claim_type="text_flow_boundary",
                owner="p4.text_flow",
                scope=ClaimScope(
                    scope_kind="page",
                    document_id=f"sha256:{archive.manifest.source_identity.sha256}",
                    page_number=inputs.page_number,
                ),
                payload=ClaimPayload(
                    subject=claim_value_from_python({
                        "previous_block_source_id": decision.previous_block_source_id,
                        "previous_line_index": decision.previous_line_index,
                        "previous_line_span_ids": list(decision.previous_span_ids),
                        "current_block_source_id": decision.current_block_source_id,
                        "current_line_index": decision.current_line_index,
                        "current_line_span_ids": list(decision.current_span_ids),
                    }),
                    predicate="text_flow_boundary_decision",
                    object=claim_value_from_python({
                        "decision": decision.decision,
                        "reason": decision.reason,
                        "status": "candidate_only",
                    }),
                ),
                supporting_evidence=tuple(evidence_references),
                evidence_correlation_groups=(EvidenceCorrelationGroup(
                    group_id=page_independence_group_id,
                    basis="same_text_page",
                    evidence_reference_ids=tuple(
                        item.reference_id for item in evidence_references
                    ),
                ),),
                method=ClaimMethod.from_configuration(
                    method_id="p4.text_flow.boundary",
                    algorithm="native-rawdict-line-geometry-continuity",
                    version=self.version,
                    configuration=configuration,
                ),
                assessment=ClaimAssessment(
                    level="TENTATIVE",
                    rationale=(
                        "This records a deterministic page-local candidate flow decision "
                        "from native RAWDICT line geometry and direction. It does not "
                        "establish semantic paragraph boundaries or human reading order."
                    ),
                ),
                disposition="accepted_with_qualification",
                canonical_outputs=tuple(
                    ClaimOutputReference(
                        output_id=output_id,
                        parent_lineage=paragraph_lineage_by_id[output_id],
                    )
                    for output_id in affected_outputs
                ),
            ))
        actual_span_ids = {item.source_id for item in dispositions}
        if actual_span_ids != expected_span_ids or len(dispositions) != len(expected_span_ids):
            raise ValueError("text specialist did not emit exactly one disposition per captured span")
        if page.text_blocks and not paragraph_ids and not deferred_list_item_source_ids:
            findings.append(SpecialistFinding(
                code="TEXT_NO_NONEMPTY_SPANS", severity="info",
                message="Text blocks were captured but contained no non-empty text spans.",
                source_ids=tuple(item.source_address.stable_id for item in page.text_blocks),
            ))
        sequence_id = str(_derived_id(
            "order-sequence", inputs.capture.document_id, str(inputs.page_number),
            *map(str, paragraph_ids),
        ))
        if paragraph_ids:
            inputs.working_document.reading_order.sequences.append(OrderSequence(
                sequence_id=sequence_id, scope="page", page_number=inputs.page_number,
                node_ids=paragraph_ids, origin="rawdict_block_line_span_sequence",
                status="source_order",
                evidence={"meaning": "provider source sequence; not asserted as human reading order"},
            ))
        working_document = builder.validate()
        if not inputs.baseline.verify():
            raise ValueError("CanonicalDocument A changed during specialist execution")
        claim_set = ClaimSet(
            claims=tuple(sorted(p3_boundary_claims, key=lambda item: str(item.claim_id)))
        )
        claim_evidence_index = build_claim_evidence_index(
            archive, inputs.source_index, claim_set
        )
        claim_evidence_index.verify_binding(archive, inputs.source_index)
        page_result = TextFlowPageResult(
            specialist_id=self.specialist_id, specialist_version=self.version,
            page_number=inputs.page_number,
            status="partial" if (deferred_list_item_source_ids or inputs.reserved_source_ids) else "completed",
            source_dispositions=tuple(sorted(dispositions, key=lambda item: item.source_id)),
            transformations=tuple(transformations), findings=tuple(findings),
            output_element_ids=tuple(output_ids), line_groups=tuple(line_groups),
            deferred_list_item_source_ids=tuple(sorted(deferred_list_item_source_ids)),
            inventory_reconciliation=reconciliation,
        )
        return TextFlowExecutionResult(
            page_result=page_result,
            working_document=working_document,
            claim_set=claim_set,
            claim_evidence_index=claim_evidence_index,
        )


def register_text_flow_specialist(registry: SpecialistRegistry) -> TextFlowSpecialist:
    """Register the first integrated P4 family without creating another B document."""
    specialist = TextFlowSpecialist()
    registry.register(SpecialistDescriptor(
        specialist_id=specialist.specialist_id,
        probe=specialist.probe,
        execute=specialist.run,
        version=specialist.version,
        source_element_types=("text_span",),
        facet_names=("text", "rawdict", "text_page", "layout_lists"),
    ))
    return specialist
