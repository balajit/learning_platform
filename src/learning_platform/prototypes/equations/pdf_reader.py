"""Capture text, character geometry and visual primitives from a PDF."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pymupdf

from learning_platform.prototypes.equations.models import (
    BBoxLogObservation,
    BlockObservation,
    CharacterObservation,
    DrawingObservation,
    ImageObservation,
    LineObservation,
    PageObservation,
    PdfDocumentObservation,
    SpanObservation,
    TextTraceCharacter,
    TextTraceObservation,
)


def _bbox(value: Any) -> tuple[float, float, float, float] | None:
    try:
        if value is None or len(value) != 4:
            return None
        result = tuple(float(item) for item in value)
    except (TypeError, ValueError):
        return None
    return result if all(map(_finite, result)) else None


def _point(value: Any) -> tuple[float, float] | None:
    try:
        if value is None or len(value) != 2:
            return None
        result = (float(value[0]), float(value[1]))
    except (TypeError, ValueError):
        return None
    return result if all(map(_finite, result)) else None


def _finite(value: float) -> bool:
    return value == value and abs(value) != float("inf")


def _float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if _finite(result) else None


def _text(value: Any) -> str:
    if isinstance(value, int):
        try:
            return chr(value)
        except ValueError:
            return f"U+{value:04X}"
    return str(value or "")


class PyMuPDFEquationReader:
    """Read a PDF as provider observations without reconstructing equations."""

    def read(self, path: Path) -> PdfDocumentObservation:
        source = path.resolve()
        if not source.is_file():
            raise FileNotFoundError(source)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        pages: list[PageObservation] = []
        with pymupdf.open(source) as document:
            for page_index, page in enumerate(document):
                pages.append(self._read_page(page, page_index))
            version = str(
                getattr(pymupdf, "VersionBind", None)
                or getattr(pymupdf, "__version__", "unknown")
            )
            return PdfDocumentObservation(
                source_path=str(source),
                source_sha256=digest,
                page_count=len(document),
                pymupdf_version=version,
                pages=tuple(pages),
            )

    def _read_page(self, page: Any, page_index: int) -> PageObservation:
        raw = page.get_text("rawdict", sort=False)
        blocks: list[BlockObservation] = []
        character_count = 0
        span_stream_parts: list[str] = []
        character_stream_parts: list[str] = []
        for block_index, block in enumerate(raw.get("blocks", [])):
            block_type = int(block.get("type", -1))
            lines: list[LineObservation] = []
            image = None
            if block_type == 0:
                for line_index, line in enumerate(block.get("lines", [])):
                    spans: list[SpanObservation] = []
                    for span_index, span in enumerate(line.get("spans", [])):
                        characters: list[CharacterObservation] = []
                        for char_index, char in enumerate(span.get("chars", [])):
                            characters.append(
                                CharacterObservation(
                                    index=char_index,
                                    value=_text(char.get("c", "")),
                                    bbox=_bbox(char.get("bbox")),
                                    origin=_point(char.get("origin")),
                                )
                            )
                        character_count += len(characters)
                        span_text = "".join(character.value for character in characters)
                        span_stream_parts.append(span_text)
                        character_stream_parts.extend(character.value for character in characters)
                        spans.append(
                            SpanObservation(
                                index=span_index,
                                text=span_text,
                                bbox=_bbox(span.get("bbox")),
                                origin=_point(span.get("origin")),
                                font=str(span.get("font")) if span.get("font") else None,
                                size=_float(span.get("size")),
                                flags=int(span["flags"]) if span.get("flags") is not None else None,
                                color=int(span["color"]) if span.get("color") is not None else None,
                                characters=tuple(characters),
                            )
                        )
                    lines.append(
                        LineObservation(
                            index=line_index,
                            bbox=_bbox(line.get("bbox")),
                            writing_mode=(
                                int(line["wmode"]) if line.get("wmode") is not None else None
                            ),
                            direction=_point(line.get("dir")),
                            spans=tuple(spans),
                        )
                    )
            elif block_type == 1:
                image = ImageObservation(
                    bbox=_bbox(block.get("bbox")),
                    width=int(block["width"]) if block.get("width") is not None else None,
                    height=int(block["height"]) if block.get("height") is not None else None,
                    image_mask=(
                        bool(block["imagemask"]) if block.get("imagemask") is not None else None
                    ),
                )
            blocks.append(
                BlockObservation(
                    index=block_index,
                    block_type=block_type,
                    bbox=_bbox(block.get("bbox")),
                    lines=tuple(lines),
                    image=image,
                )
            )

        drawings: list[DrawingObservation] = []
        for index, drawing in enumerate(page.get_drawings()):
            drawings.append(
                DrawingObservation(
                    index=index,
                    bbox=_bbox(drawing.get("rect")),
                    item_count=len(drawing.get("items", [])),
                    sequence_number=(
                        int(drawing["seqno"]) if drawing.get("seqno") is not None else None
                    ),
                    drawing_type=str(drawing.get("type")) if drawing.get("type") else None,
                    fill=tuple(drawing["fill"]) if drawing.get("fill") else None,
                    color=tuple(drawing["color"]) if drawing.get("color") else None,
                    width=_float(drawing.get("width")),
                )
            )

        bbox_log: list[BBoxLogObservation] = []
        try:
            for index, record in enumerate(page.get_bboxlog()):
                operation = str(record[0]) if record else "unknown"
                rect = record[1] if len(record) > 1 else None
                bbox_log.append(
                    BBoxLogObservation(index=index, operation=operation, bbox=_bbox(rect))
                )
        except (AttributeError, RuntimeError, TypeError, ValueError):
            bbox_log = []

        text_traces: list[TextTraceObservation] = []
        try:
            for index, trace in enumerate(page.get_texttrace()):
                chars = trace.get("chars", [])
                trace_characters = tuple(
                    TextTraceCharacter(
                        value=_text(char[0]),
                        glyph_id=(int(char[1]) if len(char) > 1 and isinstance(char[1], int) else None),
                        origin=(_point(char[2]) if len(char) > 2 else None),
                        bbox=(_bbox(char[3]) if len(char) > 3 else None),
                    )
                    for char in chars
                    if char
                )
                text_traces.append(
                    TextTraceObservation(
                        index=index,
                        font=str(trace.get("font")) if trace.get("font") else None,
                        size=_float(trace.get("size")),
                        sequence_number=(
                            int(trace["seqno"]) if trace.get("seqno") is not None else None
                        ),
                        writing_mode=(
                            int(trace["wmode"]) if trace.get("wmode") is not None else None
                        ),
                        bidi_level=(
                            int(trace["bidi_lvl"]) if trace.get("bidi_lvl") is not None else None
                        ),
                        direction=_point(trace.get("dir")),
                        character_count=len(chars),
                        text="".join(character.value for character in trace_characters),
                        characters=trace_characters,
                    )
                )
        except (AttributeError, RuntimeError, TypeError, ValueError):
            text_traces = []

        images = page.get_images(full=True)
        image_xrefs = tuple(
            int(image[0]) for image in images if image and isinstance(image[0], int)
        )
        words_unsorted = page.get_text("words", sort=False)
        words_sorted = page.get_text("words", sort=True)
        return PageObservation(
            page_index=page_index,
            width=float(page.rect.width),
            height=float(page.rect.height),
            rotation=int(page.rotation),
            text_unsorted=page.get_text("text", sort=False),
            text_sorted=page.get_text("text", sort=True),
            span_stream_text="".join(span_stream_parts),
            character_stream_text="".join(character_stream_parts),
            blocks=tuple(blocks),
            drawings=tuple(drawings),
            bbox_log=tuple(bbox_log),
            text_traces=tuple(text_traces),
            image_xrefs=image_xrefs,
            word_count_unsorted=len(words_unsorted),
            word_count_sorted=len(words_sorted),
            character_count=character_count,
        )
