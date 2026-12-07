"""Map directly observable PyMuPDF structures into CanonicalDocument v1.

This adapter intentionally does not perform semantic layout reconstruction.
Text blocks remain paragraphs; images remain figures; detected tables retain
their native grid; links and outlines are mapped as links/TOC entries. Drawings,
annotations and widgets without a matching canonical content type remain typed
source observations rather than being guessed into content.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID, uuid5

from learning_platform.models.document import (
    BoundingBox,
    CanTableCell,
    FontInfo,
    InlineStyle,
    Paragraph,
    PositionedLine,
    StyledText,
    TableBlock,
    TableOfContents,
    TableOfContentsEntry,
    TableRow,
    TextRun,
)
from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentNode,
    NativeObjectRecord,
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
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _rect(value: object) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    try:
        if all(hasattr(value, key) for key in ("x0", "y0", "x1", "y1")):
            result = tuple(float(getattr(value, key)) for key in ("x0", "y0", "x1", "y1"))
        else:
            result = tuple(float(value[i]) for i in range(4))  # type: ignore[index]
        return result if len(result) == 4 else None  # type: ignore[return-value]
    except (TypeError, ValueError, IndexError, KeyError):
        return None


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
            page_nodes: list[DocumentNode] = []
            try:
                text_dict = page.get_text("dict")
            except Exception as exc:
                diagnostics.append(f"page {page_number} text capture failed: {type(exc).__name__}")
                text_dict = {}
            for block_index, block in enumerate(_sequence(_mapping(text_dict).get("blocks"))):
                data = _mapping(block)
                block_type = data.get("type", 0)
                source_address = _source(self.document_id, page_number, "text_block", block_index)
                if block_type == 0:
                    content, box = _text_block_content(data)
                    if not any(run.text for run in content.text.runs):
                        continue
                elif block_type == 1:
                    box = _rect(data.get("bbox"))
                    content = None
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
                    from learning_platform.models.document import Figure
                    content = Figure(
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
                    content=content,
                    page_number=page_number,
                    sequence=len(nodes),
                    bounds=_bounds(box),
                    source_addresses=[source_address],
                    metadata={"provider": "pymupdf", "native_block_index": block_index},
                )
                page_nodes.append(node)
                nodes.append(node)

            self._map_tables(page, page_number, nodes, native, diagnostics)
            self._map_words(page, page_number, native, diagnostics)
            self._map_raw_characters(page, page_number, native, diagnostics)
            self._map_images(page, page_number, native, diagnostics)
            self._map_links(page, page_number, nodes, diagnostics)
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
            reading_order=ReadingOrder(root_ids=roots, node_ids=[node.id for node in nodes]),
            native_objects=native,
            diagnostics=diagnostics,
        )

    def _map_tables(self, page: object, page_number: int, nodes: list[DocumentNode],
                    native: list[NativeObjectRecord], diagnostics: list[str]) -> None:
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
            source = _source(self.document_id, page_number, "table", table_index)
            try:
                extracted = table.extract()
                rows: list[TableRow] = []
                for row in _sequence(extracted):
                    cells = [
                        CanTableCell(content=[TextRun(text=str(value or ""))] if value else [])
                        for value in _sequence(row)
                    ]
                    rows.append(TableRow(cells=cells))
                bbox = _rect(_read(table, "bbox"))
                node = DocumentNode(
                    id=_node_id(source),
                    content=TableBlock(
                        rows=rows,
                        row_count=len(rows),
                        column_count=max((len(row.cells) for row in rows), default=0),
                        metadata={"provider": "pymupdf", "table_index": table_index},
                    ),
                    page_number=page_number,
                    sequence=len(nodes),
                    bounds=_bounds(bbox),
                    source_addresses=[source],
                )
                nodes.append(node)
            except Exception as exc:
                native.append(NativeObjectRecord(
                    kind="table_extraction_failure", page_number=page_number,
                    source_address=source, bounds=_bounds(_read(table, "bbox")),
                    payload={"error_type": type(exc).__name__},
                    disposition="extraction_failed",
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
            if not rects:
                native.append(NativeObjectRecord(
                    kind="image_resource", page_number=page_number,
                    source_address=_source(self.document_id, page_number, "image_resource", index),
                    payload={"xref": xref, "raw_image_tuple": _safe_payload(values)},
                    disposition="resource_without_confirmed_placement",
                ))
            for occurrence_index, rect in enumerate(rects):
                native.append(NativeObjectRecord(
                    kind="image_occurrence", page_number=page_number,
                    source_address=_source(self.document_id, page_number, "image_occurrence", index, occurrence_index),
                    bounds=_bounds(rect), payload={"xref": xref, "resource_index": index},
                ))

    def _map_links(self, page: object, page_number: int, nodes: list[DocumentNode],
                   diagnostics: list[str]) -> None:
        getter = _read(page, "get_links")
        if not callable(getter):
            return
        try:
            links = _sequence(getter())
        except Exception as exc:
            diagnostics.append(f"page {page_number} link inventory failed: {type(exc).__name__}")
            return
        from learning_platform.models.document import Link
        for index, raw in enumerate(links):
            data = _mapping(raw)
            source = _source(self.document_id, page_number, "link", index)
            kind = "external" if data.get("uri") else "page"
            target_page = int(data.get("page", -1)) + 1 if isinstance(data.get("page"), int) and data.get("page", -1) >= 0 else 0
            node = DocumentNode(
                id=_node_id(source),
                content=Link(
                    link_type=kind,
                    url=str(data.get("uri") or ""),
                    page_number=target_page,
                    text=StyledText(runs=[TextRun(text=str(data.get("uri") or data.get("nameddest") or ""))]),
                    metadata={"link_kind": data.get("kind"), "named_destination": data.get("nameddest")},
                ),
                page_number=page_number,
                sequence=len(nodes),
                bounds=_bounds(data.get("from")),
                source_addresses=[source],
            )
            nodes.append(node)

    def _map_annotations(self, page: object, page_number: int, native: list[NativeObjectRecord],
                         diagnostics: list[str]) -> None:
        try:
            annotations = _sequence(page.annots()) if callable(_read(page, "annots")) else []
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
            widgets = _sequence(page.widgets()) if callable(_read(page, "widgets")) else []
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
            content=TableOfContents(entries=entries, metadata={"provider": "pymupdf"}),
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
