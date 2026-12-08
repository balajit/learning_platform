"""Map directly observable PyMuPDF structures into CanonicalDocument v1.

This adapter preserves source observations and provider extraction order without
claiming that enumeration is verified visual reading order. Text blocks remain
the authoritative canonical text projection; table candidates and links remain
native observations until their structural ownership is supported. Images and
outlines retain their existing canonical representations.
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from uuid import UUID, uuid5

from learning_platform.models.document import (
    BoundingBox,
    Figure,
    FontInfo,
    InlineStyle,
    Paragraph,
    PositionedLine,
    StyledText,
    TableOfContents,
    TableOfContentsEntry,
    TextRun,
)
from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentNode,
    NativeObjectRecord,
    OrderSequence,
    PageGeometry,
    PageRecord,
    ReadingOrder,
    SourceAddress,
    SpatialBounds,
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


def _text_run(span: Mapping[str, Any]) -> TextRun:
    text = str(span.get("text") or "")
    flags = int(span.get("flags") or 0)
    font_name = str(span.get("font") or "")
    size = _number(span.get("size"))
    color = span.get("color")
    color_text = f"#{int(color):06x}" if isinstance(color, int) and color >= 0 else ""
    return TextRun(
        text=text,
        style=InlineStyle(
            font=FontInfo(
                name=font_name,
                size=size,
                is_bold=bool(flags & 16),
                is_italic=bool(flags & 2),
                color=color_text,
            ),
        ),
        metadata={
            "font_flags": flags,
            "font_char_flags": span.get("char_flags"),
            "ascender": span.get("ascender"),
            "descender": span.get("descender"),
            "origin": span.get("origin"),
        },
    )


def _text_block_content(block: Mapping[str, Any]) -> tuple[Paragraph, tuple[float, float, float, float] | None]:
    runs: list[TextRun] = []
    positioned_lines: list[PositionedLine] = []
    block_box = _rect(block.get("bbox"))
    for line in _sequence(block.get("lines")):
        line_data = _mapping(line)
        line_runs = [_text_run(_mapping(span)) for span in _sequence(line_data.get("spans"))]
        runs.extend(line_runs)
        line_box = _rect(line_data.get("bbox"))
        positioned_lines.append(
            PositionedLine(
                bbox=BoundingBox(
                    x=line_box[0] if line_box else 0.0,
                    y=line_box[1] if line_box else 0.0,
                    width=(line_box[2] - line_box[0]) if line_box else 0.0,
                    height=(line_box[3] - line_box[1]) if line_box else 0.0,
                ),
                runs=[
                    {
                        "text": run.text,
                        "font": run.style.font.name,
                        "size": run.style.font.size,
                        "bold": run.style.font.is_bold,
                        "italic": run.style.font.is_italic,
                    }
                    for run in line_runs
                ],
            )
        )
    return Paragraph(
        text=StyledText(runs=runs),
        lines=positioned_lines,
        metadata={"provider_block_type": block.get("type", 0)},
    ), block_box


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
        nodes: list[DocumentNode] = []
        pages: list[PageRecord] = []
        native: list[NativeObjectRecord] = []
        diagnostics: list[str] = []
        page_order_sequences: list[OrderSequence] = []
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
            rect = _rect(_read(page, "rect"))
            rect = rect or (0.0, 0.0, 0.0, 0.0)
            page_source = _source(self.document_id, page_number, "page")
            pages.append(
                PageRecord(
                    page_number=page_number,
                    geometry=PageGeometry(
                        width=rect[2] - rect[0],
                        height=rect[3] - rect[1],
                        rotation=int(_read(page, "rotation", 0) or 0),
                        media_box=_rect(_read(page, "mediabox")),
                        crop_box=_rect(_read(page, "cropbox")),
                    ),
                    source_address=page_source,
                )
            )
            try:
                text_dict = page.get_text("dict")
            except Exception as exc:
                diagnostics.append(f"page {page_number} text capture failed: {type(exc).__name__}")
                text_dict = {}
            text_blocks = _sequence(_mapping(text_dict).get("blocks"))
            try:
                rawdict_blocks = _sequence(_mapping(page.get_text("rawdict")).get("blocks"))
            except Exception as exc:
                rawdict_blocks = []
                diagnostics.append(
                    f"page {page_number} rawdict block-order capture failed: {type(exc).__name__}"
                )
            rawdict_alignment = (
                len(rawdict_blocks) == len(text_blocks)
                and all(
                    _mapping(raw_block).get("type", 0) == _mapping(dict_block).get("type", 0)
                    and _rects_match(
                        _rect(_mapping(raw_block).get("bbox")),
                        _rect(_mapping(dict_block).get("bbox")),
                    )
                    for raw_block, dict_block in zip(rawdict_blocks, text_blocks)
                )
            )
            for raw_index, raw_block in enumerate(rawdict_blocks):
                raw_data = _mapping(raw_block)
                native.append(NativeObjectRecord(
                    kind="rawdict_block_order",
                    page_number=page_number,
                    source_address=_source(self.document_id, page_number, "rawdict_block", raw_index),
                    bounds=_bounds(raw_data.get("bbox")),
                    payload={"block_index": raw_index, "block_type": raw_data.get("type", 0)},
                    disposition="retained_as_source_observation",
                ))
            self._map_tables(page, page_number, text_blocks, native, diagnostics)
            page_source_order: list[UUID] = []

            for block_index, block in enumerate(text_blocks):
                data = _mapping(block)
                block_type = data.get("type", 0)
                source_address = _source(self.document_id, page_number, "text_block", block_index)
                node_content: Paragraph | Figure
                if block_type == 0:
                    node_content, box = _text_block_content(data)
                    if not any(run.text for run in node_content.text.runs):
                        continue
                elif block_type == 1:
                    box = _rect(data.get("bbox"))
                    image_bytes = data.get("image")
                    image_meta = {
                        "extension": data.get("ext"),
                        "width": data.get("width"),
                        "height": data.get("height"),
                        "colorspace": data.get("colorspace"),
                        "xres": data.get("xres"),
                        "yres": data.get("yres"),
                    }
                    if isinstance(image_bytes, (bytes, bytearray)):
                        image_meta["sha256"] = hashlib.sha256(image_bytes).hexdigest()
                        image_meta["byte_length"] = len(image_bytes)
                    node_content = Figure(
                        width=_number(data.get("width")),
                        height=_number(data.get("height")),
                        format=str(data.get("ext") or ""),
                        metadata={"source_image": image_meta, "xref": data.get("number")},
                    )
                else:
                    native.append(
                        NativeObjectRecord(
                            kind=f"pymupdf_text_dict_block_{block_type}",
                            page_number=page_number,
                            source_address=source_address,
                            bounds=_bounds(data.get("bbox")),
                            payload=dict(_safe_payload(data)),
                        )
                    )
                    continue
                node = DocumentNode(
                    id=_node_id(source_address),
                    content=node_content,
                    page_number=page_number,
                    sequence=len(nodes),
                    bounds=_bounds(box),
                    source_addresses=[source_address],
                    metadata={"provider": "pymupdf", "native_block_index": block_index,
                              "sequence_semantics": "inventory_emission_index_not_reading_order"},
                )
                nodes.append(node)
                page_source_order.append(node.id)

            if page_source_order:
                page_order_sequences.append(OrderSequence(
                    sequence_id=f"page-{page_number}-pymupdf-block-order",
                    scope="page",
                    page_number=page_number,
                    node_ids=page_source_order,
                    origin=("pymupdf_rawdict_block_order" if rawdict_alignment
                            else "pymupdf_dict_block_order_alignment_unverified"),
                    status="source_order",
                    evidence={
                        "authoritative_api": "Page.get_text('rawdict')" if rawdict_alignment
                                             else "Page.get_text('dict')",
                        "dict_block_count": len(text_blocks),
                        "rawdict_block_count": len(rawdict_blocks),
                        "block_index_alignment": rawdict_alignment,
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

        self._map_toc(document, nodes, diagnostics)
        roots = [node.id for node in nodes if node.parent_id is None]
        metadata = ExistingMetadata(
            title=str(metadata_raw.get("title") or ""),
            author=str(metadata_raw.get("author") or ""),
            subject=str(metadata_raw.get("subject") or ""),
            keywords=[part.strip() for part in str(metadata_raw.get("keywords") or "").split(",") if part.strip()],
            creation_date=str(metadata_raw.get("creationDate") or ""),
            modification_date=str(metadata_raw.get("modDate") or ""),
            page_count=page_count,
            file_type="pdf",
            custom={"pymupdf_metadata": _safe_payload(metadata_raw)},
        )
        return CanonicalDocument(
            document_id=self.document_id,
            source=self.source,
            metadata=metadata,
            pages=pages,
            roots=roots,
            nodes=nodes,
            reading_order=ReadingOrder(root_ids=roots, node_ids=[], sequences=page_order_sequences,
                                       status="not_established"),
            native_objects=native,
            diagnostics=diagnostics,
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

    def _map_toc(self, document: object, nodes: list[DocumentNode], diagnostics: list[str]) -> None:
        getter = _read(document, "get_toc")
        if not callable(getter):
            return
        try:
            # The extended form includes provider destination details (xref,
            # destination point, zoom, URI, etc.). Keep those observations in
            # metadata while projecting the stable label/page/hierarchy fields.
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
        entries = []
        for row in toc:
            values = _sequence(row)
            if len(values) >= 3:
                entries.append(TableOfContentsEntry(
                    label=str(values[1] or ""),
                    page_number=int(values[2] or 0),
                    indent_level=max(int(values[0] or 1) - 1, 0),
                ))
        node = DocumentNode(
            id=_node_id(source),
            content=TableOfContents(
                entries=entries,
                metadata={
                    "provider": "pymupdf",
                    "source_entries": _safe_payload(toc),
                    "source_api": "Document.get_toc(simple=False)",
                },
            ),
            sequence=len(nodes),
            source_addresses=[source],
        )
        nodes.append(node)


# Avoid a module-level import alias collision with the canonical v1 model.
from learning_platform.models.document import DocumentMetadata as ExistingMetadata


def map_pymupdf_document(document: object, *, document_id: str | None = None,
                         source: str = "") -> CanonicalDocument:
    """Convenience function for a PyMuPDF Document or compatible test double."""
    return PdfMapperPmpToCdMapper(document_id=document_id, source=source).map_document(document)
