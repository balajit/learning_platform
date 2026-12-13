"""P4 – Stage 3: conservative page-local footnote candidate detection and association."""

from __future__ import annotations

import hashlib
import math
import re
import statistics
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    FootnoteAssociation,
)
from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimAlternative,
    ClaimAlternativeSetSemantics,
    ClaimAssessment,
    ClaimDispositionDetail,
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
    SpecialistFinding,
    SpecialistProposal,
)
from learning_platform.pipeline.v1.specialists.list_reconstruction import (
    ListReconstructionExecutionResult,
)
from learning_platform.pipeline.v1.specialists.registry import (
    SpecialistDescriptor,
    SpecialistRegistry,
)
from learning_platform.pipeline.v1.specialists.text_flow import TextFlowExecutionResult

_NAMESPACE = UUID("5b9f0d2e-62a5-5e5c-9d58-5df8e39e2f17")
# PyMuPDF's TextPage span flag is retained verbatim by P1. Bit 0 is
# TEXT_FONT_SUPERSCRIPT; no provider objects or live PDF calls are used here.
_PYMUPDF_TEXT_FONT_SUPERSCRIPT = 1
_MARKER = re.compile(r"^\s*(?P<label>\d{1,3}|[*†‡])\s*$")
_UNICODE_SUPERSCRIPT_SUFFIX = re.compile(r"(?P<label>[⁰¹²³⁴⁵⁶⁷⁸⁹]+)\s*$")
_BODY = re.compile(r"^\s*(?P<label>\d{1,3}|[*†‡])(?P<punct>[.)])?\s+(?=\S)")
_BODY_PREFIX = re.compile(r"^\s*(?P<label>\d{1,3}|[*†‡])(?P<punct>[.)])?")
_NOTE_SECTION = re.compile(
    r"(?:footnotes?|endnotes?|notes)(?:\s+(?:and|&)\s+(?:footnotes?|endnotes?))?[:.]?",
    re.IGNORECASE,
)
_END_PUNCTUATION = frozenset(".,;:!?)]}")


def _derived_id(kind: str, *parts: str) -> UUID:
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
    return uuid5(_NAMESPACE, f"p4-footnote-reconstruction-v1:{kind}:{digest}")


def _label_key(value: str) -> str:
    """Normalize only for comparison; exact source text is retained separately."""
    return unicodedata.normalize("NFKC", value).strip()


def _source_entry(index: SourceObservationIndex, stable_id: str) -> SourceObservationEntry:
    matches = [
        item for item in index.entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.stable_id == stable_id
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


def _span_size(span: CapturedTextSpan) -> float | None:
    value = span.style.get("size")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return None
    return float(value)


def _span_flags(span: CapturedTextSpan) -> int:
    value = span.style.get("flags")
    return value if type(value) is int and value >= 0 else 0


def _join_source_spans(spans: Sequence[CapturedTextSpan]) -> str:
    ordered = sorted(spans, key=lambda item: item.source_address.native_position)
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


def _marker_range(text: str) -> tuple[str, int, int, str] | None:
    match = _MARKER.fullmatch(text)
    if match is not None:
        start, end = match.span("label")
        return _label_key(match.group("label")), start, end, "span_label"
    # Unicode superscript digits can occur inside an otherwise ordinary text span.
    # Their exact code-point range is retained; only the comparison label is normalized.
    match = _UNICODE_SUPERSCRIPT_SUFFIX.search(text)
    if match is not None:
        start, end = match.span("label")
        return _label_key(match.group("label")), start, end, "unicode_superscript_character"
    return None


def _source_order(addresses: Sequence[Any]) -> tuple[int, ...]:
    positions = [
        address.native_position for address in addresses
        if address.native_position
    ]
    return min(positions) if positions else ()


def _bounds(span: CapturedTextSpan) -> tuple[float, float, float, float] | None:
    return span.bounds


def _is_ltr_horizontal_line(
    span: CapturedTextSpan,
    line_geometry: Mapping[tuple[int, int], Mapping[str, Any]],
) -> bool:
    position = span.source_address.native_position
    if len(position) < 2:
        return False
    line = line_geometry.get((position[0], position[1]))
    if line is None or line.get("writing_mode") != 0:
        return False
    direction = line.get("direction")
    if not isinstance(direction, (list, tuple)) or len(direction) != 2:
        return False
    dx, dy = direction
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in direction):
        return False
    return math.isclose(float(dx), 1.0, abs_tol=1e-4) and math.isclose(
        float(dy), 0.0, abs_tol=1e-4
    )


class FootnoteCandidate(BaseModel):
    """A source-bound candidate; it does not assert that the source is a footnote."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=1)
    candidate_kind: Literal["marker", "note_body"]
    page_number: int = Field(ge=1)
    label: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    source_start: int = Field(ge=0)
    source_end: int = Field(gt=0)
    source_ids: tuple[str, ...] = Field(min_length=1)
    canonical_element_id: UUID
    native_position: tuple[int, ...]
    bounds: tuple[float, float, float, float] | None = None
    font_size: float | None = None
    signals: tuple[str, ...] = ()
    preceding_punctuation: bool = False

    @model_validator(mode="after")
    def validate_candidate_identity(self) -> FootnoteCandidate:
        if self.source_end <= self.source_start:
            raise ValueError("footnote candidate source range must be non-empty")
        if self.source_id not in self.source_ids:
            raise ValueError("footnote candidate source_id must be included in source_ids")
        if len(set(self.source_ids)) != len(self.source_ids):
            raise ValueError("footnote candidate source IDs must be unique")
        return self


class FootnoteAssociationDecision(BaseModel):
    """One candidate marker/body pairing, including unresolved pair hypotheses."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    marker_candidate_id: str = Field(min_length=1)
    note_body_candidate_id: str = Field(min_length=1)
    status: Literal["established", "ambiguous"]
    reason: str = Field(min_length=1)
    association_id: str | None = None

    @model_validator(mode="after")
    def validate_association_id(self) -> FootnoteAssociationDecision:
        if self.status == "established" and not self.association_id:
            raise ValueError("established footnote pair requires a canonical association ID")
        if self.status == "ambiguous" and self.association_id is not None:
            raise ValueError("ambiguous footnote pair cannot create a canonical association")
        return self


class FootnoteCandidateDisposition(BaseModel):
    """Exactly one terminal outcome for each derived Stage 3 candidate."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=1)
    disposition: Literal["associated", "ambiguous", "unpaired"]
    reason: str = Field(min_length=1)


class FootnotePageResult(PageSpecialistResult):
    """Page-local candidate and relationship evidence, separate from source-span ownership."""

    marker_candidates: tuple[FootnoteCandidate, ...] = ()
    note_body_candidates: tuple[FootnoteCandidate, ...] = ()
    association_decisions: tuple[FootnoteAssociationDecision, ...] = ()
    candidate_dispositions: tuple[FootnoteCandidateDisposition, ...] = ()
    footnote_association_ids: tuple[str, ...] = ()
    inventory_reconciliation: InventoryReconciliationResult

    @model_validator(mode="after")
    def validate_candidate_accounting(self) -> FootnotePageResult:
        candidates = (*self.marker_candidates, *self.note_body_candidates)
        candidate_ids = [item.candidate_id for item in candidates]
        disposition_ids = [item.candidate_id for item in self.candidate_dispositions]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("Stage 3 candidate IDs must be unique")
        if len(disposition_ids) != len(set(disposition_ids)):
            raise ValueError("Stage 3 candidate dispositions must be unique")
        if set(candidate_ids) != set(disposition_ids):
            raise ValueError("every Stage 3 candidate must have exactly one disposition")
        marker_ids = {item.candidate_id for item in self.marker_candidates}
        body_ids = {item.candidate_id for item in self.note_body_candidates}
        for decision in self.association_decisions:
            if decision.marker_candidate_id not in marker_ids:
                raise ValueError("footnote decision references an unknown marker candidate")
            if decision.note_body_candidate_id not in body_ids:
                raise ValueError("footnote decision references an unknown note-body candidate")
        association_ids = [
            item.association_id for item in self.association_decisions
            if item.status == "established"
        ]
        if len(association_ids) != len(set(association_ids)):
            raise ValueError("Stage 3 emitted duplicate established association IDs")
        if set(association_ids) != set(self.footnote_association_ids):
            raise ValueError("Stage 3 association IDs differ from established pair decisions")
        return self


@dataclass(frozen=True, slots=True)
class FootnoteReconstructionInput:
    archive: CaptureArchive
    source_index: SourceObservationIndex
    baseline: SealedCanonicalDocument
    mapping_report: BaselineMappingReport
    capture: CaptureObservationDocument
    text_flow_result: TextFlowExecutionResult
    list_reconstruction_result: ListReconstructionExecutionResult | None = None


@dataclass(frozen=True, slots=True)
class FootnoteReconstructionExecutionResult:
    page_result: FootnotePageResult
    working_document: CanonicalDocument
    claim_set: ClaimSet
    claim_evidence_index: ClaimEvidenceIndex


class FootnoteReconstructionSpecialist:
    """Conservative page-local marker/note association over sealed P1/P2 evidence."""

    specialist_id = "footnote_reconstruction"
    version = "1.0"
    _bottom_region_start = 0.70
    _bottom_region_end = 0.96
    _small_text_ratio = 0.90
    _raised_text_ratio = 0.85
    _minimum_raise_points = 1.0

    def probe(
        self, source_index: SourceObservationIndex, page_number: int
    ) -> SpecialistProposal:
        span_ids = tuple(sorted(
            address.stable_id
            for entry in source_index.entries
            if entry.reference_kind == "source_address"
            and (address := entry.source_address) is not None
            and address.page_number == page_number
            and address.element_type == "text_span"
        ))
        if span_ids:
            return SpecialistProposal(
                specialist_id=self.specialist_id,
                page_number=page_number,
                status="applicable",
                evidence_source_ids=span_ids,
                reasons=("P2 contains archive-resolvable page text spans for footnote candidate analysis",),
            )
        coverage = [
            item for item in source_index.coverage
            if item.scope_kind == "page" and item.page_number == page_number
            and item.facet_name == "text"
        ]
        if any(item.status == "unsupported" for item in coverage):
            status, reason = "unsupported", "the capture profile does not support page text evidence"
        elif any(item.status in {"unavailable", "capture_failed", "partial", None} for item in coverage):
            status, reason = "unavailable", "page text evidence was not successfully captured"
        elif coverage and all(item.status == "checked_absent" for item in coverage):
            status, reason = "not_applicable", "page text capture completed with no text observations"
        else:
            status, reason = "unavailable", "P2 has no text spans and no conclusive successful-empty outcome"
        return SpecialistProposal(
            specialist_id=self.specialist_id,
            page_number=page_number,
            status=status,
            reasons=(reason,),
        )

    def run(self, inputs: FootnoteReconstructionInput) -> FootnoteReconstructionExecutionResult:
        archive = inputs.archive
        text_flow = inputs.text_flow_result
        page_number = text_flow.page_result.page_number
        if text_flow.page_result.specialist_id != "text_flow" or (
            text_flow.page_result.specialist_version != "1.1"
        ):
            raise ValueError("Stage 3 requires the Stage 1 text_flow v1.1 handoff")
        if not inputs.baseline.verify():
            raise ValueError("sealed CanonicalDocument A failed integrity verification")
        baseline_json = inputs.baseline.canonical_json
        if ArchiveToMapperAdapter().to_mapper_input(archive) != inputs.capture:
            raise ValueError("specialist capture input differs from the verified sealed archive")
        if inputs.baseline.load_mapping_report() != inputs.mapping_report:
            raise ValueError("mapping report differs from the sealed baseline report")
        if inputs.source_index.archive_id != archive.archive_id:
            raise ValueError("P2 source index belongs to another capture archive")
        if inputs.mapping_report.archive_id != archive.archive_id:
            raise ValueError("baseline mapping report belongs to another capture archive")
        if inputs.mapping_report.source_sha256 != archive.manifest.source_identity.sha256:
            raise ValueError("baseline mapping report source digest differs from the archive")
        if text_flow.working_document.document_id != inputs.capture.document_id:
            raise ValueError("Stage 1 working document belongs to another source document")
        deferred_ids = set(text_flow.page_result.deferred_list_item_source_ids)
        if deferred_ids and inputs.list_reconstruction_result is None:
            raise ValueError("Stage 3 requires Stage 2 to account for Stage 1 deferred list spans")
        if inputs.list_reconstruction_result is not None:
            list_result = inputs.list_reconstruction_result
            if (
                list_result.page_result.specialist_id != "list_reconstruction"
                or list_result.page_result.specialist_version != "1.0"
            ):
                raise ValueError("Stage 3 requires the Stage 2 list_reconstruction v1.0 handoff")
            if list_result.page_result.page_number != page_number:
                raise ValueError("Stage 2 and Stage 1 handoffs must identify the same physical page")
            working_document = list_result.working_document
            stage2_records = list_result.page_result.source_dispositions
            stage2_by_id = {item.source_id: item for item in stage2_records}
            if len(stage2_by_id) != len(stage2_records) or set(stage2_by_id) != deferred_ids:
                raise ValueError("Stage 2 dispositions must exactly account for Stage 1 deferred list spans")
        else:
            working_document = text_flow.working_document
            stage2_by_id = {}
        if working_document.document_id != inputs.capture.document_id:
            raise ValueError("working CanonicalDocument B belongs to another source document")
        if (
            working_document.metadata.extraction is None
            or working_document.metadata.extraction.archive_id != archive.archive_id
        ):
            raise ValueError("working CanonicalDocument B is not bound to this capture archive")

        page_matches = [item for item in inputs.capture.pages if item.page_number == page_number]
        if len(page_matches) != 1:
            raise ValueError(f"capture must contain exactly one physical page {page_number}")
        page: CapturedPage = page_matches[0]
        page_spans = tuple(span for block in page.text_blocks for span in block.spans)
        span_by_id = {span.source_address.stable_id: span for span in page_spans}
        if len(span_by_id) != len(page_spans):
            raise ValueError("captured page contains duplicate text-span source identities")
        declared_span_ids = {
            item.stable_id for item in page.source_elements
            if item.element_type == "text_span"
        }
        if set(span_by_id) != declared_span_ids:
            raise ValueError("P1 text-span inventory differs from captured RAWDICT text spans")

        stage1_records = text_flow.page_result.source_dispositions
        stage1_by_id = {item.source_id: item for item in stage1_records}
        if len(stage1_by_id) != len(stage1_records) or set(stage1_by_id) != declared_span_ids:
            raise ValueError("Stage 1 must account for every page text span exactly once")

        resolver = SourceObservationResolver()
        resolved = resolver.resolve_entries(archive, inputs.source_index)
        for span in page_spans:
            entry = _source_entry(inputs.source_index, span.source_address.stable_id)
            resolved_span = CapturedTextSpan.model_validate(_resolved_record(resolved, entry))
            if resolved_span != span:
                raise ValueError(
                    f"P2-resolved source span differs from captured page evidence: "
                    f"{span.source_address.stable_id}"
                )
        reconciliation = reconcile_source_observation_index(archive, inputs.source_index)
        if text_flow.page_result.inventory_reconciliation != reconciliation:
            raise ValueError("Stage 1 inventory reconciliation differs from the current P2 index")
        if (
            inputs.list_reconstruction_result is not None
            and inputs.list_reconstruction_result.page_result.inventory_reconciliation != reconciliation
        ):
            raise ValueError("Stage 2 inventory reconciliation differs from the current P2 index")

        by_id = {item.id: item for item in working_document.nodes}
        stage1_nodes = {item.id: item for item in text_flow.working_document.nodes}
        if any(by_id.get(element_id) != element for element_id, element in stage1_nodes.items()):
            raise ValueError("Stage 2 changed or removed a Stage 1 canonical element")
        segment_by_source: dict[str, DocumentElement] = {}
        paragraph_by_source: dict[str, DocumentElement] = {}
        for element in working_document.nodes:
            if element.page_number != page_number:
                continue
            if element.type is ElementType.PARAGRAPH:
                for address in element.source_addresses:
                    if address.stable_id in span_by_id:
                        previous = paragraph_by_source.setdefault(address.stable_id, element)
                        if previous.id != element.id:
                            raise ValueError("one text source span is owned by multiple paragraphs")
            elif element.type is ElementType.TEXT_SEGMENT and len(element.source_addresses) == 1:
                source_id = element.source_addresses[0].stable_id
                parent = by_id.get(element.parent_id) if element.parent_id is not None else None
                if source_id in span_by_id and parent is not None and parent.type is ElementType.PARAGRAPH:
                    previous = segment_by_source.setdefault(source_id, element)
                    if previous.id != element.id:
                        raise ValueError("one text source span is projected to multiple paragraph segments")

        represented_ids = {
            source_id for source_id, disposition in stage1_by_id.items()
            if disposition.disposition == "represented"
        }
        represented_ids.update(
            source_id for source_id, disposition in stage2_by_id.items()
            if disposition.disposition == "represented"
        )
        builder = CanonicalDocumentBuilder(working_document)
        marker_candidates: list[FootnoteCandidate] = []
        note_body_candidates: list[FootnoteCandidate] = []
        findings: list[SpecialistFinding] = []

        sizes = [
            size for span in page_spans
            if span.text and (size := _span_size(span)) is not None
        ]
        median_size = statistics.median(sizes) if sizes else None
        page_height = page.geometry.height
        page_geometry_usable = (
            page.geometry.rotation % 360 == 0
            and page_height > 0
            and page.geometry.coordinate_space == "mupdf-top-left-y-down-unrotated"
        )
        if not page_geometry_usable:
            findings.append(SpecialistFinding(
                code="FOOTNOTE_PAGE_GEOMETRY_UNSUITABLE",
                severity="warning",
                message=(
                    "Page rotation or coordinate metadata prevents reliable bottom-region "
                    "assessment; note-body candidates are not associated on this page."
                ),
                source_ids=tuple(sorted(declared_span_ids)),
            ))

        line_geometry_by_position: dict[tuple[int, int], Mapping[str, Any]] = {}
        for block in page.text_blocks:
            block_position = block.source_address.native_position
            if not block_position:
                continue
            for line in block.line_geometry:
                line_index = line.get("line_index")
                if isinstance(line_index, int):
                    line_geometry_by_position[(block_position[0], line_index)] = line
        non_ltr_or_vertical_source_ids: set[str] = set()

        spans_by_line: dict[tuple[int, int], list[CapturedTextSpan]] = defaultdict(list)
        for span in page_spans:
            position = span.source_address.native_position
            if len(position) >= 2:
                spans_by_line[(position[0], position[1])].append(span)
        for line_spans in spans_by_line.values():
            line_spans.sort(key=lambda item: item.source_address.native_position)

        for source_id, span in sorted(
            span_by_id.items(), key=lambda item: item[1].source_address.native_position
        ):
            segment = segment_by_source.get(source_id)
            paragraph = paragraph_by_source.get(source_id)
            if source_id not in represented_ids or segment is None or paragraph is None:
                continue
            if not _is_ltr_horizontal_line(span, line_geometry_by_position):
                non_ltr_or_vertical_source_ids.add(source_id)
                continue
            if getattr(segment.payload, "text", None) != span.text:
                raise ValueError("Stage 1 text segment differs from its exact P1 source span")
            marker_range = _marker_range(span.text)
            if marker_range is None:
                continue
            label, start, end, marker_shape = marker_range
            position = span.source_address.native_position
            line_spans = spans_by_line.get((position[0], position[1]), [])
            previous_spans = [
                item for item in line_spans
                if item.source_address.native_position < position
                and item.source_address.stable_id in paragraph_by_source
                and paragraph_by_source[item.source_address.stable_id].id == paragraph.id
            ]
            previous = previous_spans[-1] if previous_spans else None
            native_superscript = bool(_span_flags(span) & _PYMUPDF_TEXT_FONT_SUPERSCRIPT)
            geometric_raise = False
            if previous is not None:
                current_size = _span_size(span)
                previous_size = _span_size(previous)
                if (
                    current_size is not None
                    and previous_size is not None
                    and current_size <= previous_size * self._raised_text_ratio
                    and span.bounds is not None
                    and previous.bounds is not None
                    and span.bounds[3] <= previous.bounds[3] - self._minimum_raise_points
                ):
                    geometric_raise = True
            signals = tuple(
                signal for signal, enabled in (
                    ("unicode_superscript_character", marker_shape == "unicode_superscript_character"),
                    ("native_superscript_flag", native_superscript),
                    ("raised_small_span_geometry", geometric_raise),
                ) if enabled
            )
            if not signals:
                continue
            marker_prefix = span.text[:start].rstrip()
            preceding_character = (
                marker_prefix[-1] if marker_prefix else (
                    previous.text.rstrip()[-1]
                    if previous is not None and previous.text.rstrip() else ""
                )
            )
            preceding_punctuation = preceding_character in _END_PUNCTUATION
            candidate_id = str(_derived_id(
                "marker_candidate", source_id, str(start), str(end), self.version
            ))
            marker_candidates.append(FootnoteCandidate(
                candidate_id=candidate_id,
                candidate_kind="marker",
                page_number=page_number,
                label=label,
                source_id=source_id,
                source_start=start,
                source_end=end,
                source_ids=(source_id,),
                canonical_element_id=segment.id,
                native_position=position,
                bounds=_bounds(span),
                font_size=_span_size(span),
                signals=signals,
                preceding_punctuation=preceding_punctuation,
            ))

        paragraphs = [
            item for item in working_document.nodes
            if item.type is ElementType.PARAGRAPH and item.page_number == page_number
        ]
        note_section_headings: list[tuple[tuple[int, ...], tuple[float, float, float, float]]] = []
        if page_geometry_usable:
            for heading in paragraphs:
                heading_spans = [
                    span_by_id[address.stable_id]
                    for address in heading.source_addresses
                    if address.stable_id in span_by_id
                ]
                if (
                    not heading_spans
                    or len(heading_spans) != len(heading.source_addresses)
                    or any(
                        span.source_address.stable_id not in represented_ids
                        or span.source_address.stable_id not in segment_by_source
                        for span in heading_spans
                    )
                ):
                    continue
                if not all(
                    _is_ltr_horizontal_line(span, line_geometry_by_position)
                    for span in heading_spans
                ):
                    non_ltr_or_vertical_source_ids.update(
                        span.source_address.stable_id for span in heading_spans
                    )
                    continue
                heading_text = " ".join(_join_source_spans(heading_spans).split())
                if _NOTE_SECTION.fullmatch(heading_text) is None:
                    continue
                first_heading_span = min(
                    heading_spans, key=lambda item: item.source_address.native_position
                )
                heading_bounds = (
                    (
                        heading.bounds.x0, heading.bounds.y0,
                        heading.bounds.x1, heading.bounds.y1,
                    )
                    if heading.bounds is not None else first_heading_span.bounds
                )
                if heading_bounds is not None:
                    note_section_headings.append((
                        _source_order(heading.source_addresses), heading_bounds
                    ))
        for paragraph in paragraphs:
            parent = by_id.get(paragraph.parent_id) if paragraph.parent_id is not None else None
            if parent is not None and parent.type is ElementType.LIST_ITEM:
                continue
            paragraph_spans = [
                span_by_id[address.stable_id]
                for address in paragraph.source_addresses
                if address.stable_id in span_by_id
            ]
            if not paragraph_spans or len(paragraph_spans) != len(paragraph.source_addresses):
                continue
            if not all(
                _is_ltr_horizontal_line(span, line_geometry_by_position)
                for span in paragraph_spans
            ):
                non_ltr_or_vertical_source_ids.update(
                    span.source_address.stable_id for span in paragraph_spans
                )
                continue
            ordered_spans = sorted(
                paragraph_spans, key=lambda item: item.source_address.native_position
            )
            if any(
                span.source_address.stable_id not in represented_ids
                or span.source_address.stable_id not in segment_by_source
                for span in ordered_spans
            ):
                continue
            paragraph_text = _join_source_spans(ordered_spans)
            body_match = _BODY.match(paragraph_text)
            if body_match is None or not page_geometry_usable or median_size is None:
                continue
            first_span = ordered_spans[0]
            prefix_match = _BODY_PREFIX.match(first_span.text)
            if prefix_match is None or _label_key(prefix_match.group("label")) != (
                _label_key(body_match.group("label"))
            ):
                continue
            paragraph_sizes = [
                size for span in ordered_spans
                if (size := _span_size(span)) is not None
            ]
            paragraph_size = statistics.median(paragraph_sizes) if paragraph_sizes else None
            paragraph_bounds = (
                (
                    paragraph.bounds.x0, paragraph.bounds.y0,
                    paragraph.bounds.x1, paragraph.bounds.y1,
                )
                if paragraph.bounds is not None else first_span.bounds
            )
            if paragraph_bounds is None:
                continue
            body_y = paragraph_bounds[1]
            small_bottom_note = (
                paragraph_size is not None
                and median_size is not None
                and paragraph_size <= median_size * self._small_text_ratio
                and page_height * self._bottom_region_start
                <= body_y
                <= page_height * self._bottom_region_end
            )
            body_position = _source_order(paragraph.source_addresses)
            explicit_note_section = any(
                heading_position < body_position
                and body_y > heading_bounds[1]
                and abs(paragraph_bounds[0] - heading_bounds[0])
                <= max(8.0, page.geometry.width * 0.03)
                for heading_position, heading_bounds in note_section_headings
            )
            if not (small_bottom_note or explicit_note_section):
                continue
            label_start = prefix_match.start("label")
            label_end = (
                prefix_match.end("punct")
                if prefix_match.group("punct") is not None
                else prefix_match.end("label")
            )
            source_ids = tuple(span.source_address.stable_id for span in ordered_spans)
            candidate_id = str(_derived_id(
                "note_body_candidate",
                str(paragraph.id),
                first_span.source_address.stable_id,
                str(label_start),
                str(label_end),
                *source_ids,
                self.version,
            ))
            note_body_candidates.append(FootnoteCandidate(
                candidate_id=candidate_id,
                candidate_kind="note_body",
                page_number=page_number,
                label=_label_key(body_match.group("label")),
                source_id=first_span.source_address.stable_id,
                source_start=label_start,
                source_end=label_end,
                source_ids=source_ids,
                canonical_element_id=paragraph.id,
                native_position=_source_order(paragraph.source_addresses),
                bounds=paragraph_bounds,
                font_size=paragraph_size,
                signals=(
                    "leading_label",
                    *(("small_text", "page_bottom_region") if small_bottom_note else ()),
                    *(("explicit_note_section_heading",) if explicit_note_section else ()),
                ),
            ))

        markers_by_label: dict[str, list[FootnoteCandidate]] = defaultdict(list)
        bodies_by_label: dict[str, list[FootnoteCandidate]] = defaultdict(list)
        for candidate in marker_candidates:
            markers_by_label[candidate.label].append(candidate)
        for candidate in note_body_candidates:
            bodies_by_label[candidate.label].append(candidate)

        decisions: list[FootnoteAssociationDecision] = []
        established_associations: list[FootnoteAssociation] = []
        ambiguous_marker_ids: set[str] = set()
        ambiguous_body_ids: set[str] = set()
        associated_marker_ids: set[str] = set()
        associated_body_ids: set[str] = set()
        for marker in marker_candidates:
            matching_bodies = bodies_by_label.get(marker.label, [])
            if not matching_bodies:
                continue
            matching_markers = markers_by_label[marker.label]
            for body in matching_bodies:
                ordered = marker.native_position < body.native_position
                vertical = (
                    marker.bounds is not None
                    and body.bounds is not None
                    and body.bounds[1] > marker.bounds[1]
                )
                disjoint_sources = not set(marker.source_ids).intersection(body.source_ids)
                marker_shape_supported = any(
                    signal in {"unicode_superscript_character", "raised_small_span_geometry"}
                    for signal in marker.signals
                )
                unique_pair = len(matching_markers) == 1 and len(matching_bodies) == 1
                if (
                    unique_pair and ordered and vertical and disjoint_sources
                    and marker_shape_supported and marker.preceding_punctuation
                ):
                    association_id = str(_derived_id(
                        "association", marker.candidate_id, body.candidate_id, self.version
                    ))
                    relation = FootnoteAssociation(
                        association_id=association_id,
                        marker_element_id=marker.canonical_element_id,
                        marker_source_id=marker.source_id,
                        marker_start=marker.source_start,
                        marker_end=marker.source_end,
                        marker_text=span_by_id[marker.source_id].text[
                            marker.source_start:marker.source_end
                        ],
                        note_body_element_id=body.canonical_element_id,
                        note_body_source_ids=body.source_ids,
                        page_number=page_number,
                        evidence_source_ids=tuple(dict.fromkeys(
                            (marker.source_id, *body.source_ids)
                        )),
                        rule_version=self.version,
                    )
                    builder.add_footnote_association(relation)
                    established_associations.append(relation)
                    associated_marker_ids.add(marker.candidate_id)
                    associated_body_ids.add(body.candidate_id)
                    decisions.append(FootnoteAssociationDecision(
                        marker_candidate_id=marker.candidate_id,
                        note_body_candidate_id=body.candidate_id,
                        status="established",
                        reason=(
                            "unique exact label match; superscript signal; source order and "
                            "vertical placement agree; marker follows punctuation"
                        ),
                        association_id=association_id,
                    ))
                else:
                    ambiguous_marker_ids.add(marker.candidate_id)
                    ambiguous_body_ids.add(body.candidate_id)
                    reasons = []
                    if not unique_pair:
                        reasons.append("multiple same-label marker or note-body candidates")
                    if not ordered:
                        reasons.append("note-body source order does not follow the marker")
                    if not vertical:
                        reasons.append("note-body geometry is not below the marker")
                    if not disjoint_sources:
                        reasons.append("marker and note body overlap in source ownership")
                    if not marker_shape_supported:
                        reasons.append(
                            "native script flag is not corroborated by raised geometry or "
                            "an explicit Unicode superscript character"
                        )
                    if not marker.preceding_punctuation:
                        reasons.append(
                            "marker context is compatible with a superscript/exponent and "
                            "does not provide a strong footnote boundary"
                        )
                    decisions.append(FootnoteAssociationDecision(
                        marker_candidate_id=marker.candidate_id,
                        note_body_candidate_id=body.candidate_id,
                        status="ambiguous",
                        reason="; ".join(reasons) or "local evidence does not establish a unique pair",
                    ))

        candidate_dispositions: list[FootnoteCandidateDisposition] = []
        for candidate in (*marker_candidates, *note_body_candidates):
            if candidate.candidate_id in associated_marker_ids or (
                candidate.candidate_id in associated_body_ids
            ):
                disposition, reason = (
                    "associated",
                    "one unique page-local marker/note-body relationship was established",
                )
            elif candidate.candidate_id in ambiguous_marker_ids or (
                candidate.candidate_id in ambiguous_body_ids
            ):
                disposition, reason = (
                    "ambiguous",
                    "one or more same-label page-local pairings remain competing hypotheses",
                )
            else:
                disposition, reason = (
                    "unpaired",
                    "no matching page-local counterpart was established; cross-page resolution is deferred",
                )
            candidate_dispositions.append(FootnoteCandidateDisposition(
                candidate_id=candidate.candidate_id,
                disposition=disposition,
                reason=reason,
            ))

        if non_ltr_or_vertical_source_ids:
            findings.append(SpecialistFinding(
                code="FOOTNOTE_NON_LTR_OR_VERTICAL_TEXT_UNRESOLVED",
                severity="info",
                message=(
                    "Text with vertical, rotated or right-to-left line progression is retained "
                    "in Stage 1 source content but excluded from this LTR page-local association rule."
                ),
                source_ids=tuple(sorted(non_ltr_or_vertical_source_ids)),
            ))
        if ambiguous_marker_ids or ambiguous_body_ids:
            findings.append(SpecialistFinding(
                code="FOOTNOTE_LOCAL_ASSOCIATION_AMBIGUOUS",
                severity="warning",
                message=(
                    "Matching marker/note-body candidates remain ambiguous; no canonical "
                    "association was created for those pairs."
                ),
                source_ids=tuple(sorted({
                    source_id
                    for candidate in (*marker_candidates, *note_body_candidates)
                    if candidate.candidate_id in ambiguous_marker_ids | ambiguous_body_ids
                    for source_id in candidate.source_ids
                })),
            ))
        unpaired_markers = [
            item for item in marker_candidates
            if item.candidate_id not in associated_marker_ids | ambiguous_marker_ids
        ]
        unpaired_bodies = [
            item for item in note_body_candidates
            if item.candidate_id not in associated_body_ids | ambiguous_body_ids
        ]
        if unpaired_markers:
            findings.append(SpecialistFinding(
                code="FOOTNOTE_MARKER_UNPAIRED",
                severity="info",
                message=(
                    "Superscript-shaped marker candidates have no matching note body on this page; "
                    "they remain ordinary source text and may be reviewed by P5."
                ),
                source_ids=tuple(sorted(item.source_id for item in unpaired_markers)),
            ))
        if unpaired_bodies:
            findings.append(SpecialistFinding(
                code="FOOTNOTE_NOTE_BODY_UNPAIRED",
                severity="info",
                message=(
                    "Leading-label note-body candidates have no matching marker on this page; "
                    "they remain ordinary source content and may be reviewed by P5."
                ),
                source_ids=tuple(sorted({
                    source_id for item in unpaired_bodies for source_id in item.source_ids
                })),
            ))

        claims = self._claims(
            archive=archive,
            source_index=inputs.source_index,
            page_number=page_number,
            markers=marker_candidates,
            bodies=note_body_candidates,
            decisions=decisions,
            dispositions=candidate_dispositions,
        )
        claim_set = ClaimSet(claims=tuple(sorted(claims, key=lambda item: str(item.claim_id))))
        claim_evidence_index = build_claim_evidence_index(
            archive, inputs.source_index, claim_set
        )
        claim_evidence_index.verify_binding(archive, inputs.source_index)

        validated_document = builder.validate()
        if not inputs.baseline.verify() or inputs.baseline.canonical_json != baseline_json:
            raise ValueError("CanonicalDocument A changed during footnote reconstruction")
        unresolved = any(item.disposition != "associated" for item in candidate_dispositions)
        status: Literal["completed", "partial", "not_applicable"] = (
            "partial" if unresolved else "completed" if candidate_dispositions else "not_applicable"
        )
        page_result = FootnotePageResult(
            specialist_id=self.specialist_id,
            specialist_version=self.version,
            page_number=page_number,
            status=status,
            findings=tuple(findings),
            marker_candidates=tuple(marker_candidates),
            note_body_candidates=tuple(note_body_candidates),
            association_decisions=tuple(decisions),
            candidate_dispositions=tuple(candidate_dispositions),
            footnote_association_ids=tuple(
                item.association_id for item in established_associations
            ),
            inventory_reconciliation=reconciliation,
        )
        return FootnoteReconstructionExecutionResult(
            page_result=page_result,
            working_document=validated_document,
            claim_set=claim_set,
            claim_evidence_index=claim_evidence_index,
        )

    def _claims(
        self,
        *,
        archive: CaptureArchive,
        source_index: SourceObservationIndex,
        page_number: int,
        markers: Sequence[FootnoteCandidate],
        bodies: Sequence[FootnoteCandidate],
        decisions: Sequence[FootnoteAssociationDecision],
        dispositions: Sequence[FootnoteCandidateDisposition],
    ) -> list[MaterialClaim]:
        text_group_id = f"footnote-text-page:{archive.archive_id}:{page_number}"
        claims: list[MaterialClaim] = []
        marker_by_id = {item.candidate_id: item for item in markers}
        body_by_id = {item.candidate_id: item for item in bodies}

        def evidence(source_ids: Sequence[str], token: str) -> tuple[ClaimEvidenceReference, ...]:
            references: list[ClaimEvidenceReference] = []
            for source_id in dict.fromkeys(source_ids):
                entry = _source_entry(source_index, source_id)
                references.append(ClaimEvidenceReference(
                    reference_id=f"p4:footnote:{token}:{source_id}",
                    source_kind="archive_observation",
                    evidence_class="direct_source_observation",
                    independence_group_id=text_group_id,
                    source_observation_id=source_observation_id(archive.archive_id, entry),
                ))
            return tuple(references)

        def groups(references: Sequence[ClaimEvidenceReference]) -> tuple[EvidenceCorrelationGroup, ...]:
            if not references:
                return ()
            return (EvidenceCorrelationGroup(
                group_id=text_group_id,
                basis="same_text_page",
                evidence_reference_ids=tuple(item.reference_id for item in references),
            ),)

        def method() -> ClaimMethod:
            configuration = claim_value_from_python({
                "bottom_region_end": self._bottom_region_end,
                "bottom_region_start": self._bottom_region_start,
                "marker_families": ["decimal", "asterisk", "dagger", "double_dagger"],
                "raised_text_ratio": self._raised_text_ratio,
                "small_text_ratio": self._small_text_ratio,
                "version": self.version,
            })
            if not isinstance(configuration, ClaimObjectValue):
                raise TypeError("footnote method configuration must be an object")
            return ClaimMethod.from_configuration(
                method_id="p4.footnote.page_local_association",
                algorithm="unique_label_sequence_geometry_reconciliation",
                version=self.version,
                configuration=configuration,
            )

        def payload(
            subject: Mapping[str, Any],
            object_value: Mapping[str, Any],
            predicate: str = "footnote_local_association",
        ) -> ClaimPayload:
            return ClaimPayload(
                subject=claim_value_from_python(dict(subject)),
                predicate=predicate,
                object=claim_value_from_python(dict(object_value)),
            )

        for decision in decisions:
            marker = marker_by_id[decision.marker_candidate_id]
            body = body_by_id[decision.note_body_candidate_id]
            source_ids = (marker.source_id, *body.source_ids)
            if decision.status == "established":
                refs = evidence(source_ids, f"established:{marker.candidate_id}:{body.candidate_id}")
                claims.append(MaterialClaim(
                    claim_id=_derived_id("claim", "established", marker.candidate_id, body.candidate_id),
                    claim_type="footnote_local_association",
                    owner="p4.footnote_reconstruction",
                    scope=ClaimScope(
                        scope_kind="page",
                        document_id=f"sha256:{archive.manifest.source_identity.sha256}",
                        page_number=page_number,
                    ),
                    payload=payload(
                        {"marker_candidate_id": marker.candidate_id, "marker_source_id": marker.source_id},
                        {"decision": "refers_to_note_body", "note_body_candidate_id": body.candidate_id},
                    ),
                    supporting_evidence=refs,
                    evidence_correlation_groups=groups(refs),
                    method=method(),
                    assessment=ClaimAssessment(
                        level="STRONGLY_SUPPORTED",
                        rationale=decision.reason,
                    ),
                    disposition="accepted_with_qualification",
                    canonical_outputs=(ClaimOutputReference(
                        output_id=decision.association_id or "",
                        parent_lineage=tuple(dict.fromkeys(source_ids)),
                    ),),
                ))
            else:
                base_refs = evidence(source_ids, f"ambiguous-base:{marker.candidate_id}:{body.candidate_id}")
                association_refs = evidence(
                    source_ids, f"ambiguous-pair:{marker.candidate_id}:{body.candidate_id}"
                )
                non_footnote_refs = evidence(
                    (marker.source_id,), f"ambiguous-not-footnote:{marker.candidate_id}:{body.candidate_id}"
                )
                all_refs = (*base_refs, *association_refs, *non_footnote_refs)
                alternatives = (
                    ClaimAlternative(
                        alternative_id=f"association:{body.candidate_id}",
                        payload=payload(
                            {"marker_candidate_id": marker.candidate_id},
                            {"decision": "refers_to_note_body", "note_body_candidate_id": body.candidate_id},
                        ),
                        rationale="The exact marker label matches this same-page note-body candidate.",
                        supporting_evidence=association_refs,
                    ),
                    ClaimAlternative(
                        alternative_id=f"not-established:{marker.candidate_id}",
                        payload=payload(
                            {"marker_candidate_id": marker.candidate_id},
                            {"decision": "not_established_as_footnote"},
                        ),
                        rationale=(
                            "The superscript may be mathematical/scientific script or another "
                            "typographic use; local evidence does not establish footnote intent."
                        ),
                        supporting_evidence=non_footnote_refs,
                    ),
                )
                claims.append(MaterialClaim(
                    claim_id=_derived_id("claim", "ambiguous", marker.candidate_id, body.candidate_id),
                    claim_type="footnote_local_association",
                    owner="p4.footnote_reconstruction",
                    scope=ClaimScope(
                        scope_kind="page",
                        document_id=f"sha256:{archive.manifest.source_identity.sha256}",
                        page_number=page_number,
                    ),
                    payload=payload(
                        {"marker_candidate_id": marker.candidate_id},
                        {"decision": "ambiguous", "note_body_candidate_id": body.candidate_id},
                    ),
                    supporting_evidence=base_refs,
                    alternatives=alternatives,
                    alternative_set=ClaimAlternativeSetSemantics(
                        relationship="exclusive", is_exhaustive=False
                    ),
                    evidence_correlation_groups=groups(all_refs),
                    method=method(),
                    assessment=ClaimAssessment(
                        level="UNRESOLVED",
                        rationale=decision.reason,
                    ),
                    disposition="alternatives_preserved",
                ))

        disposition_by_id = {item.candidate_id: item for item in dispositions}
        for candidate in (*markers, *bodies):
            disposition = disposition_by_id[candidate.candidate_id]
            if disposition.disposition != "unpaired":
                continue
            refs = evidence(candidate.source_ids, f"unpaired:{candidate.candidate_id}")
            claims.append(MaterialClaim(
                claim_id=_derived_id("claim", "unpaired", candidate.candidate_id),
                claim_type="footnote_candidate",
                owner="p4.footnote_reconstruction",
                scope=ClaimScope(
                    scope_kind="page",
                    document_id=f"sha256:{archive.manifest.source_identity.sha256}",
                    page_number=page_number,
                ),
                payload=payload(
                    {"candidate_id": candidate.candidate_id, "candidate_kind": candidate.candidate_kind},
                    {"decision": "unpaired_on_this_page"},
                    predicate="footnote_candidate_disposition",
                ),
                supporting_evidence=refs,
                evidence_correlation_groups=groups(refs),
                method=method(),
                assessment=ClaimAssessment(
                    level="UNASSESSED",
                    rationale="No same-page counterpart was established; no relationship is asserted.",
                ),
                disposition="abstained",
                disposition_detail=ClaimDispositionDetail(
                    reason_code="no_page_local_match",
                    explanation=disposition.reason,
                    required_evidence=("a matching page-local marker/body label and source context",),
                    next_action="Preserve the candidate; cross-page and document-wide resolution is deferred to P5.",
                ),
            ))
        return claims


def register_footnote_reconstruction_specialist(
    registry: SpecialistRegistry,
) -> FootnoteReconstructionSpecialist:
    """Register Stage 3 without creating or owning another CanonicalDocument."""
    specialist = FootnoteReconstructionSpecialist()
    registry.register(SpecialistDescriptor(
        specialist_id=specialist.specialist_id,
        probe=specialist.probe,
        execute=specialist.run,
        version=specialist.version,
        source_element_types=("text_span",),
        facet_names=("text", "rawdict", "text_page"),
    ))
    return specialist
