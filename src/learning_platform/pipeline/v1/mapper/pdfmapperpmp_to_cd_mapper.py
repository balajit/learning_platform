"""Build the immutable source-grounded CanonicalDocument baseline from PyMuPDF.

This direct projection is the reference mould for later specialized
CanonicalDocument snapshots. It preserves the source observations exposed by
the mapper, their source addresses, native evidence, geometry and provider
ordering without promoting unverified extraction order or semantic guesses.
Specialist stages derive their own immutable canonical outputs and reconcile
them against this baseline; they never mutate or replace it.
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from uuid import UUID, uuid5

from learning_platform.models.v1.document import (
    CanonicalDocument, DocumentElement, DocumentMetadata, ElementType,
    ImagePayload, NativeObjectRecord, OrderSequence, PageGeometry, PageRecord,
    ReadingOrder, SourceAddress, SpatialBounds, TableOfContentsPayload,
    TocEntryPayload, TextSegmentPayload,
)

_NAMESPACE = UUID("4f8eec6e-c250-5ec4-8c45-4c3c9b0c1a11")


def _read(value: object, name: str, default: Any = None) -> Any:
    try:
        return getattr(value, name)
    except Exception:  # provider objects can invalidate optional accessors
        return default


def _sequence(value: object) -> list[Any]:
    if isinstance(value, (str, bytes, bytearray, Mapping)) or value is None:
        return []
    if isinstance(value, Iterable):
        return list(value)
    return []


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _number(value: object, default: float = 0.0) -> float:
    if isinstance(value, (int, float, str)):
        try:
            return float(value)
        except ValueError:
            return default
    return default


def _rect(value: object) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    try:
        if all(hasattr(value, key) for key in ("x0", "y0", "x1", "y1")):
            result = tuple(float(getattr(value, key)) for key in ("x0", "y0", "x1", "y1"))
        else:
            raw_coordinates = _sequence(value)
            if len(raw_coordinates) < 4:
                return None
            coordinates = [_number(raw_coordinates[i], float("nan")) for i in range(4)]
            if any(coordinate != coordinate for coordinate in coordinates):
                return None
            result = tuple(coordinates)
        if len(result) != 4:
            return None
        return (result[0], result[1], result[2], result[3])
    except (TypeError, ValueError, IndexError, KeyError):
        return None


def _rects_match(
    left: tuple[float, float, float, float] | None,
    right: tuple[float, float, float, float] | None,
    tolerance: float = 0.5,
) -> bool:
    return left is not None and right is not None and all(
        abs(a - b) <= tolerance for a, b in zip(left, right)
    )


def _rect_contains(outer: tuple[float, float, float, float],
                   inner: tuple[float, float, float, float],
                   tolerance: float = 0.5) -> bool:
    return (
        inner[0] >= outer[0] - tolerance
        and inner[1] >= outer[1] - tolerance
        and inner[2] <= outer[2] + tolerance
        and inner[3] <= outer[3] + tolerance
    )


def _rect_intersects(a: tuple[float, float, float, float],
                     b: tuple[float, float, float, float]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _bounds(value: object) -> SpatialBounds | None:
    rect = _rect(value)
    if rect is None:
        return None
    return SpatialBounds(x0=rect[0], y0=rect[1], x1=rect[2], y1=rect[3])


def _stable_id(document_id: str, page: int | None, kind: str, position: tuple[int, ...]) -> str:
    return f"pymupdf:{document_id}:{page if page is not None else 'document'}:{kind}:{'.'.join(map(str, position))}"


def _source(document_id: str, page: int | None, kind: str, *position: int) -> SourceAddress:
    native_position = tuple(position)
    return SourceAddress(
        provider="pymupdf",
        document_id=document_id,
        page_number=page,
        element_type=kind,
        native_position=native_position,
        stable_id=_stable_id(document_id, page, kind, native_position),
    )


def _node_id(source: SourceAddress) -> UUID:
    return uuid5(_NAMESPACE, source.stable_id)


def _span_style(span: Mapping[str, Any]) -> dict[str, Any]:
    flags = int(span.get("flags") or 0)
    color = span.get("color")
    return {
        "font": str(span.get("font") or ""), "size": _number(span.get("size")),
        "bold": bool(flags & 16), "italic": bool(flags & 2),
        "color": f"#{int(color):06x}" if isinstance(color, int) and color >= 0 else None,
        "font_flags": flags, "font_char_flags": span.get("char_flags"),
        "ascender": span.get("ascender"), "descender": span.get("descender"),
        "origin": _safe_payload(span.get("origin")),
    }


def _text_block_elements(
    block: Mapping[str, Any], *, document_id: str, page_number: int,
    block_index: int, sequence_start: int,
) -> tuple[list[DocumentElement], tuple[float, float, float, float] | None]:
    """Map one text block to a paragraph and its ordered, styled span elements."""
    box = _rect(block.get("bbox"))
    paragraph_source = _source(document_id, page_number, "text_block", block_index)
    paragraph_id = _node_id(paragraph_source)
    children: list[DocumentElement] = []
    child_ids: list[UUID] = []
    line_geometry: list[dict[str, Any]] = []
    sequence = sequence_start + 1
    text_parts: list[str] = []
    for line_index, line in enumerate(_sequence(block.get("lines"))):
        line_data = _mapping(line)
        line_box = _rect(line_data.get("bbox"))
        line_geometry.append({
            "line_index": line_index, "bounds": list(line_box) if line_box else None,
            "direction": _safe_payload(line_data.get("dir")),
            "writing_mode": line_data.get("wmode"),
        })
        for span_index, span in enumerate(_sequence(line_data.get("spans"))):
            data = _mapping(span)
            text = str(data.get("text") or "")
            if not text:
                continue
            address = _source(
                document_id, page_number, "text_span", block_index, line_index, span_index
            )
            child = DocumentElement(
                id=_node_id(address), type=ElementType.TEXT_SEGMENT,
                parent_id=paragraph_id,
                payload=TextSegmentPayload(text=text, style=_span_style(data)),
                page_number=page_number, sequence=sequence,
                bounds=_bounds(data.get("bbox")), source_addresses=[address],
                metadata={
                    "provider": "pymupdf", "native_block_index": block_index,
                    "native_line_index": line_index, "native_span_index": span_index,
                },
            )
            sequence += 1
            children.append(child)
            child_ids.append(child.id)
            text_parts.append(text)
    if not "".join(text_parts).strip():
        return [], box
    paragraph = DocumentElement(
        id=paragraph_id, type=ElementType.PARAGRAPH, child_ids=child_ids,
        page_number=page_number, sequence=sequence_start, bounds=_bounds(box),
        source_addresses=[paragraph_source],
        metadata={
            "provider": "pymupdf", "native_block_index": block_index,
            "provider_block_type": block.get("type", 0),
            "projection_status": "provisional_source_text_block",
            "semantic_classification": "not_established",
            "sequence_semantics": "inventory_emission_index_not_reading_order",
            "line_geometry": line_geometry,
        },
    )
    return [paragraph, *children], box

def _safe_payload(value: object) -> Any:
    """Convert provider values to JSON-compatible diagnostic/source payloads."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Mapping):
        return {str(k): _safe_payload(v) for k, v in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_safe_payload(v) for v in value]
    rect = _rect(value)
    if rect is not None:
        return list(rect)
    if hasattr(value, "x") and hasattr(value, "y"):
        return [_number(_read(value, "x")), _number(_read(value, "y"))]
    if isinstance(value, (bytes, bytearray)):
        return {"byte_length": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    return {"provider_type": type(value).__name__, "representation": str(value)[:500]}


class PdfMapperPmpToCdMapper:
    """Deterministic adapter for a PyMuPDF Document-like object."""

    def __init__(self, *, document_id: str | None = None, source: str = "") -> None:
        if not document_id and not source:
            raise ValueError("document_id or a stable source identifier is required")
        self.document_id = document_id or hashlib.sha256(source.encode()).hexdigest()[:32]
        self.source = source

    def map_document(self, document: object) -> CanonicalDocument:
        elements: list[DocumentElement] = []
        pages: list[PageRecord] = []
        native: list[NativeObjectRecord] = []
        diagnostics: list[str] = []
        page_sequences: list[OrderSequence] = []
        metadata_raw = _mapping(_read(document, "metadata", {}))
        page_count = int(_read(document, "page_count", 0) or 0)
        if page_count == 0:
            try:
                page_count = len(document)  # type: ignore[arg-type]
            except (TypeError, AttributeError):
                page_count = 0

        for page_index in range(page_count):
            try:
                page = document.load_page(page_index)  # type: ignore[attr-defined]
            except Exception as exc:
                diagnostics.append(f"page {page_index + 1} could not be loaded: {type(exc).__name__}")
                continue
            page_number = page_index + 1
            rect = _rect(_read(page, "rect")) or (0.0, 0.0, 0.0, 0.0)
            pages.append(PageRecord(
                page_number=page_number,
                geometry=PageGeometry(
                    width=rect[2] - rect[0], height=rect[3] - rect[1],
                    rotation=int(_read(page, "rotation", 0) or 0),
                    media_box=_rect(_read(page, "mediabox")),
                    crop_box=_rect(_read(page, "cropbox")),
                ),
                source_address=_source(self.document_id, page_number, "page"),
            ))
            try:
                text_dict = page.get_text("dict")
            except Exception as exc:
                diagnostics.append(f"page {page_number} text capture failed: {type(exc).__name__}")
                text_dict = {}
            text_blocks = _sequence(_mapping(text_dict).get("blocks"))
            try:
                raw_blocks = _sequence(_mapping(page.get_text("rawdict")).get("blocks"))
            except Exception as exc:
                raw_blocks = []
                diagnostics.append(f"page {page_number} rawdict block-order capture failed: {type(exc).__name__}")
            aligned = len(raw_blocks) == len(text_blocks) and all(
                _mapping(r).get("type", 0) == _mapping(d).get("type", 0)
                and _rects_match(_rect(_mapping(r).get("bbox")), _rect(_mapping(d).get("bbox")))
                for r, d in zip(raw_blocks, text_blocks)
            )
            for index, raw in enumerate(raw_blocks):
                data = _mapping(raw)
                native.append(NativeObjectRecord(
                    kind="rawdict_block_order", page_number=page_number,
                    source_address=_source(self.document_id, page_number, "rawdict_block", index),
                    bounds=_bounds(data.get("bbox")),
                    payload={"block_index": index, "block_type": data.get("type", 0)},
                    disposition="retained_as_source_observation",
                ))
            self._map_tables(page, page_number, text_blocks, native, diagnostics)
            page_roots: list[UUID] = []
            for block_index, block in enumerate(text_blocks):
                data = _mapping(block)
                kind = data.get("type", 0)
                source = _source(self.document_id, page_number, "text_block", block_index)
                if kind == 0:
                    mapped, _ = _text_block_elements(
                        data, document_id=self.document_id, page_number=page_number,
                        block_index=block_index, sequence_start=len(elements),
                    )
                    if mapped:
                        elements.extend(mapped)
                        page_roots.append(mapped[0].id)
                elif kind == 1:
                    box = _rect(data.get("bbox"))
                    image_bytes = data.get("image")
                    image_meta: dict[str, Any] = {
                        "extension": data.get("ext"), "width": data.get("width"),
                        "height": data.get("height"), "colorspace": data.get("colorspace"),
                        "xres": data.get("xres"), "yres": data.get("yres"),
                    }
                    if isinstance(image_bytes, (bytes, bytearray)):
                        image_meta.update({
                            "sha256": hashlib.sha256(image_bytes).hexdigest(),
                            "byte_length": len(image_bytes),
                        })
                    xref = data.get("number")
                    image_source = _source(self.document_id, page_number, "image_block", block_index)
                    figure = DocumentElement(
                        id=_node_id(source), type=ElementType.FIGURE,
                        child_ids=[_node_id(image_source)], page_number=page_number,
                        sequence=len(elements), bounds=_bounds(box), source_addresses=[source],
                        metadata={
                            "provider": "pymupdf", "native_block_index": block_index,
                            "source_image": image_meta, "xref": xref,
                            "container_role": "source_image_wrapper",
                            "semantic_classification": "not_established",
                        },
                    )
                    image = DocumentElement(
                        id=_node_id(image_source), type=ElementType.IMAGE,
                        parent_id=figure.id,
                        payload=ImagePayload(
                            resource_id=f"pymupdf-xref:{xref}" if xref is not None else None,
                            media_type=f"image/{str(data.get('ext')).lower()}" if data.get("ext") else None,
                        ),
                        page_number=page_number, sequence=len(elements) + 1,
                        bounds=_bounds(box), source_addresses=[image_source],
                        metadata={"provider": "pymupdf", "image": image_meta},
                    )
                    elements.extend([figure, image])
                    page_roots.append(figure.id)
                else:
                    native.append(NativeObjectRecord(
                        kind=f"pymupdf_text_dict_block_{kind}", page_number=page_number,
                        source_address=source, bounds=_bounds(data.get("bbox")),
                        payload=dict(_safe_payload(data)),
                    ))
            if page_roots:
                page_sequences.append(OrderSequence(
                    sequence_id=f"page-{page_number}-pymupdf-block-order",
                    scope="page", page_number=page_number, node_ids=page_roots,
                    origin="pymupdf_rawdict_block_order" if aligned
                    else "pymupdf_dict_block_order_alignment_unverified",
                    status="source_order",
                    evidence={
                        "authoritative_api": "Page.get_text('rawdict')" if aligned
                        else "Page.get_text('dict')",
                        "dict_block_count": len(text_blocks), "rawdict_block_count": len(raw_blocks),
                        "block_index_alignment": aligned,
                        "meaning": "provider extraction sequence; not verified visual reading order",
                    },
                ))
            self._map_words(page, page_number, native, diagnostics)
            self._map_raw_characters(page, page_number, native, diagnostics)
            self._map_text_trace_order(page, page_number, native, diagnostics)
            self._map_paint_order(page, page_number, native, diagnostics)
            self._map_images(page, page_number, native, diagnostics)
            self._map_links(page, page_number, native, diagnostics)
            self._map_annotations(page, page_number, native, diagnostics)
            self._map_widgets(page, page_number, native, diagnostics)
            self._map_drawings(page, page_number, native, diagnostics)

        self._map_toc(document, elements, diagnostics)
        roots = [element.id for element in elements if element.parent_id is None]
        metadata = DocumentMetadata(
            title=str(metadata_raw.get("title") or ""),
            author=str(metadata_raw.get("author") or ""),
            subject=str(metadata_raw.get("subject") or ""),
            keywords=[x.strip() for x in str(metadata_raw.get("keywords") or "").split(",") if x.strip()],
            creation_date=str(metadata_raw.get("creationDate") or ""),
            modification_date=str(metadata_raw.get("modDate") or ""),
            page_count=page_count, file_type="pdf",
            custom={"pymupdf_metadata": _safe_payload(metadata_raw)},
        )
        return CanonicalDocument(
            document_id=self.document_id, source=self.source, metadata=metadata,
            pages=pages, roots=roots, nodes=elements,
            reading_order=ReadingOrder(
                root_ids=roots, node_ids=[], sequences=page_sequences, status="not_established"
            ),
            native_objects=native, diagnostics=diagnostics,
        )

    def _map_tables(
        self,
        page: object,
        page_number: int,
        text_blocks: list[Any],
        native: list[NativeObjectRecord],
        diagnostics: list[str],
    ) -> None:
        """Capture table candidates without duplicating canonical text.

        SD-10/11 treat find_tables() output as candidate boundary/topology
        evidence. SD-12 requires supported topology and source-observation
        ownership before text can be projected into cells. This mapper has no
        adjudication input, so it preserves candidate geometry and candidate
        block/cell relationships as native evidence and leaves the original
        text blocks as the sole canonical text projection.
        """
        finder = _read(page, "find_tables")
        if not callable(finder):
            return
        try:
            found = finder()
            tables = _sequence(_read(found, "tables", found))
        except Exception as exc:
            diagnostics.append(f"page {page_number} table detection failed: {type(exc).__name__}")
            return

        for table_index, table in enumerate(tables):
            source = _source(self.document_id, page_number, "table_candidate", table_index)
            bbox = _rect(_read(table, "bbox"))
            try:
                extracted = _sequence(table.extract())
            except Exception as exc:
                extracted = []
                diagnostics.append(
                    f"page {page_number} table candidate {table_index} text projection failed: "
                    f"{type(exc).__name__}"
                )

            cell_bounds: list[list[tuple[float, float, float, float] | None]] = []
            native_rows = _sequence(_read(table, "rows"))
            row_count = max(len(native_rows), len(extracted))
            for row_index in range(row_count):
                row_obj = native_rows[row_index] if row_index < len(native_rows) else None
                row_cells = _sequence(_read(row_obj, "cells"))
                extracted_row = _sequence(extracted[row_index]) if row_index < len(extracted) else []
                width = max(len(row_cells), len(extracted_row))
                cell_bounds.append([
                    _rect(row_cells[col]) if col < len(row_cells) else None
                    for col in range(width)
                ])

            ownership_candidates: list[dict[str, Any]] = []
            for block_index, block in enumerate(text_blocks):
                data = _mapping(block)
                if data.get("type", 0) != 0:
                    continue
                block_box = _rect(data.get("bbox"))
                if block_box is None:
                    continue
                intersects_table = bool(bbox and _rect_intersects(bbox, block_box))
                cell_relations: list[dict[str, Any]] = []
                for row_index, row in enumerate(cell_bounds):
                    for col_index, cell_box in enumerate(row):
                        if cell_box and _rect_intersects(cell_box, block_box):
                            relation = (
                                "contained" if _rect_contains(cell_box, block_box)
                                else "intersects"
                            )
                            cell_relations.append({
                                "row_index": row_index,
                                "column_index": col_index,
                                "relation": relation,
                            })
                if intersects_table or cell_relations:
                    block_source = _source(self.document_id, page_number, "text_block", block_index)
                    ownership_candidates.append({
                        "source_address": block_source.model_dump(mode="json"),
                        "block_index": block_index,
                        "block_bounds": list(block_box),
                        "candidate_cell_relations": cell_relations,
                        "ownership_status": "unresolved_candidate_only",
                    })

            native.append(NativeObjectRecord(
                kind="table_candidate",
                page_number=page_number,
                source_address=source,
                bounds=_bounds(bbox),
                payload={
                    "table_candidate_index": table_index,
                    "candidate_cell_bounds": [
                        [list(cell) if cell else None for cell in row]
                        for row in cell_bounds
                    ],
                    "candidate_row_count": len(cell_bounds),
                    "candidate_column_counts": [len(row) for row in cell_bounds],
                    "candidate_cell_order_origin": "pymupdf_table_rows_then_row_cells",
                    "native_text_projection": _safe_payload(extracted),
                    "text_ownership_candidates": ownership_candidates,
                    "topology_status": "native_candidate_not_adjudicated",
                    "content_ownership_status": "unresolved",
                    "canonical_text_policy": (
                        "original_page_text_blocks_remain_authoritative_until_cell_ownership_is_supported"
                    ),
                },
                disposition="unresolved_candidate",
            ))

    def _map_words(self, page: object, page_number: int, native: list[NativeObjectRecord],
                   diagnostics: list[str]) -> None:
        getter = _read(page, "get_text")
        if not callable(getter):
            return
        try:
            words = _sequence(getter("words"))
        except Exception as exc:
            diagnostics.append(f"page {page_number} word inventory failed: {type(exc).__name__}")
            return
        for index, word in enumerate(words):
            values = _sequence(word)
            if len(values) < 5:
                continue
            try:
                block_no = int(values[5]) if len(values) > 5 else -1
                line_no = int(values[6]) if len(values) > 6 else -1
                word_no = int(values[7]) if len(values) > 7 else index
            except (TypeError, ValueError):
                block_no = line_no = -1
                word_no = index
            native.append(NativeObjectRecord(
                kind="word",
                page_number=page_number,
                source_address=_source(self.document_id, page_number, "word",
                                       max(block_no, 0), max(line_no, 0), max(word_no, 0)),
                bounds=_bounds(values[:4]),
                payload={"text": str(values[4] or ""), "block_index": block_no,
                         "line_index": line_no, "word_index": word_no},
            ))

    def _map_raw_characters(self, page: object, page_number: int,
                            native: list[NativeObjectRecord],
                            diagnostics: list[str]) -> None:
        getter = _read(page, "get_text")
        if not callable(getter):
            return
        try:
            raw = _mapping(getter("rawdict"))
        except Exception as exc:
            diagnostics.append(f"page {page_number} character inventory failed: {type(exc).__name__}")
            return
        for block_index, block in enumerate(_sequence(raw.get("blocks"))):
            block_data = _mapping(block)
            if block_data.get("type", 0) != 0:
                continue
            for line_index, line in enumerate(_sequence(block_data.get("lines"))):
                for span_index, span in enumerate(_sequence(_mapping(line).get("spans"))):
                    span_data = _mapping(span)
                    for char_index, character in enumerate(_sequence(span_data.get("chars"))):
                        char_data = _mapping(character)
                        native.append(NativeObjectRecord(
                            kind="character",
                            page_number=page_number,
                            source_address=_source(self.document_id, page_number, "character",
                                                   block_index, line_index, span_index, char_index),
                            bounds=_bounds(char_data.get("bbox")),
                            payload={
                                "character": str(char_data.get("c") or ""),
                                "origin": _safe_payload(char_data.get("origin")),
                                "font": span_data.get("font"),
                                "size": span_data.get("size"),
                                "flags": span_data.get("flags"),
                            },
                        ))

    def _map_text_trace_order(
        self,
        page: object,
        page_number: int,
        native: list[NativeObjectRecord],
        diagnostics: list[str],
    ) -> None:
        """Preserve text paint-run order separately from extraction/reading order."""
        getter = _read(page, "get_texttrace")
        if not callable(getter):
            return
        try:
            traces = _sequence(getter())
        except Exception as exc:
            diagnostics.append(f"page {page_number} text-trace capture failed: {type(exc).__name__}")
            return
        for index, trace in enumerate(traces):
            data = _mapping(trace)
            chars = _sequence(data.get("chars"))
            native.append(NativeObjectRecord(
                kind="text_trace_paint_order",
                page_number=page_number,
                source_address=_source(self.document_id, page_number, "text_trace", index),
                bounds=_bounds(data.get("bbox")),
                payload={
                    "trace_index": index,
                    "paint_sequence_number": data.get("seqno"),
                    "character_observation_count": len(chars),
                    "font": data.get("font"),
                    "size": data.get("size"),
                    "writing_mode": data.get("wmode"),
                    "direction": _safe_payload(data.get("dir")),
                },
                disposition="retained_as_source_observation",
            ))

    def _map_paint_order(
        self,
        page: object,
        page_number: int,
        native: list[NativeObjectRecord],
        diagnostics: list[str],
    ) -> None:
        """Preserve bbox-log paint-operation order without treating it as reading order."""
        getter = _read(page, "get_bboxlog")
        if not callable(getter):
            return
        try:
            operations = _sequence(getter())
        except Exception as exc:
            diagnostics.append(f"page {page_number} paint-order capture failed: {type(exc).__name__}")
            return
        for index, operation in enumerate(operations):
            values = _sequence(operation)
            object_type = values[0] if values else None
            bounds = _rect(values[1]) if len(values) > 1 else None
            layer = values[2] if len(values) > 2 else None
            native.append(NativeObjectRecord(
                kind="paint_operation_order",
                page_number=page_number,
                source_address=_source(self.document_id, page_number, "paint_operation", index),
                bounds=_bounds(bounds),
                payload={
                    "paint_index": index,
                    "object_type": object_type,
                    "layer": layer,
                },
                disposition="retained_as_source_observation",
            ))

    def _map_images(self, page: object, page_number: int, native: list[NativeObjectRecord],
                    diagnostics: list[str]) -> None:
        getter = _read(page, "get_images")
        if not callable(getter):
            return
        try:
            images = _sequence(getter(full=True))
        except Exception as exc:
            diagnostics.append(f"page {page_number} image inventory failed: {type(exc).__name__}")
            return
        for index, image in enumerate(images):
            values = _sequence(image)
            xref = int(values[0]) if values and isinstance(values[0], (int, float)) else None
            rects: list[Any] = []
            if xref is not None:
                get_rects = _read(page, "get_image_rects")
                if callable(get_rects):
                    try:
                        rects = _sequence(get_rects(xref))
                    except Exception:
                        rects = []
            native.append(NativeObjectRecord(
                kind="image_resource", page_number=page_number,
                source_address=_source(self.document_id, page_number, "image_resource", index),
                payload={"xref": xref, "raw_image_tuple": _safe_payload(values)},
                disposition=("retained_as_source_observation" if rects
                             else "resource_without_confirmed_placement"),
            ))
            for occurrence_index, rect in enumerate(rects):
                native.append(NativeObjectRecord(
                    kind="image_occurrence", page_number=page_number,
                    source_address=_source(self.document_id, page_number, "image_occurrence", index, occurrence_index),
                    bounds=_bounds(rect), payload={"xref": xref, "resource_index": index},
                ))

    def _map_links(
        self,
        page: object,
        page_number: int,
        native: list[NativeObjectRecord],
        diagnostics: list[str],
    ) -> None:
        getter = _read(page, "get_links")
        if not callable(getter):
            return
        try:
            links = _sequence(getter())
        except Exception as exc:
            diagnostics.append(f"page {page_number} link inventory failed: {type(exc).__name__}")
            return
        for index, raw in enumerate(links):
            data = _mapping(raw)
            source = _source(self.document_id, page_number, "link", index)
            native.append(NativeObjectRecord(
                kind="link",
                page_number=page_number,
                source_address=source,
                bounds=_bounds(data.get("from")),
                payload={
                    "link_kind": data.get("kind"),
                    "uri": data.get("uri"),
                    "target_page_zero_based": data.get("page"),
                    "named_destination": data.get("nameddest"),
                    "source_payload": _safe_payload(data),
                },
                disposition="retained_as_source_observation",
            ))

    def _map_annotations(self, page: object, page_number: int, native: list[NativeObjectRecord],
                         diagnostics: list[str]) -> None:
        try:
            annots_getter = _read(page, "annots")
            annotations = _sequence(annots_getter()) if callable(annots_getter) else []
            for index, annot in enumerate(annotations):
                info = _read(annot, "info", {})
                native.append(NativeObjectRecord(
                    kind="annotation", page_number=page_number,
                    source_address=_source(self.document_id, page_number, "annotation", index),
                    bounds=_bounds(_read(annot, "rect")),
                    payload={"type": _read(annot, "type"), "info": _safe_payload(info),
                             "flags": _read(annot, "flags")},
                ))
        except Exception as exc:
            diagnostics.append(f"page {page_number} annotation inventory failed: {type(exc).__name__}")

    def _map_widgets(self, page: object, page_number: int, native: list[NativeObjectRecord],
                     diagnostics: list[str]) -> None:
        try:
            widgets_getter = _read(page, "widgets")
            widgets = _sequence(widgets_getter()) if callable(widgets_getter) else []
            for index, widget in enumerate(widgets):
                native.append(NativeObjectRecord(
                    kind="widget", page_number=page_number,
                    source_address=_source(self.document_id, page_number, "widget", index),
                    bounds=_bounds(_read(widget, "rect")),
                    payload={
                        "field_name": _read(widget, "field_name"),
                        "field_value": _safe_payload(_read(widget, "field_value")),
                        "field_type": _safe_payload(_read(widget, "field_type")),
                        "field_flags": _read(widget, "field_flags"),
                    },
                ))
        except Exception as exc:
            diagnostics.append(f"page {page_number} widget inventory failed: {type(exc).__name__}")

    def _map_drawings(self, page: object, page_number: int, native: list[NativeObjectRecord],
                      diagnostics: list[str]) -> None:
        getter = _read(page, "get_drawings")
        if not callable(getter):
            return
        try:
            drawings = _sequence(getter())
            for index, drawing in enumerate(drawings):
                data = _mapping(drawing)
                native.append(NativeObjectRecord(
                    kind="drawing", page_number=page_number,
                    source_address=_source(self.document_id, page_number, "drawing", index),
                    bounds=_bounds(data.get("rect")),
                    payload=dict(_safe_payload(data)),
                    disposition="retained_as_source_observation",
                ))
        except Exception as exc:
            diagnostics.append(f"page {page_number} drawing inventory failed: {type(exc).__name__}")

    def _map_toc(
        self, document: object, elements: list[DocumentElement], diagnostics: list[str]
    ) -> None:
        getter = _read(document, "get_toc")
        if not callable(getter):
            return
        try:
            try:
                toc = _sequence(getter(simple=False))
            except TypeError:
                toc = _sequence(getter())
        except Exception as exc:
            diagnostics.append(f"document outline capture failed: {type(exc).__name__}")
            return
        if not toc:
            return
        source = _source(self.document_id, None, "document_toc")
        toc_id = _node_id(source)
        entries: list[DocumentElement] = []
        for index, row in enumerate(toc):
            values = _sequence(row)
            if len(values) < 3:
                continue
            try:
                level, page_number = max(int(values[0] or 1), 1), max(int(values[2] or 1), 1)
            except (TypeError, ValueError):
                diagnostics.append(f"document outline entry {index} has invalid level or page number")
                continue
            address = _source(self.document_id, None, "document_toc_entry", index)
            entries.append(DocumentElement(
                id=_node_id(address), type=ElementType.TOC_ENTRY, parent_id=toc_id,
                payload=TocEntryPayload(label=str(values[1] or ""), page_number=page_number),
                sequence=len(elements) + len(entries) + 1, source_addresses=[address],
                metadata={
                    "provider": "pymupdf", "outline_index": index,
                    "indent_level": level - 1, "source_entry": _safe_payload(values),
                },
            ))
        if not entries:
            return
        elements.append(DocumentElement(
            id=toc_id, type=ElementType.TABLE_OF_CONTENTS,
            payload=TableOfContentsPayload(title=None),
            child_ids=[entry.id for entry in entries], sequence=len(elements),
            source_addresses=[source],
            metadata={
                "provider": "pymupdf", "source_entries": _safe_payload(toc),
                "source_api": "Document.get_toc(simple=False)",
            },
        ))
        elements.extend(entries)

def map_pymupdf_document(document: object, *, document_id: str | None = None,
                         source: str = "") -> CanonicalDocument:
    """Convenience function for a PyMuPDF Document or compatible test double."""
    return PdfMapperPmpToCdMapper(document_id=document_id, source=source).map_document(document)
