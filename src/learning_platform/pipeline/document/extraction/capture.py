"""Capture one PyMuPDF page without changing downstream layout behavior."""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any, Literal, Protocol

from learning_platform.pipeline.document.extraction.models import (
    BBox,
    CoverageStatus,
    ExtractionCoverage,
    PageExtraction,
    PageExtractionContext,
    PageGeometry,
    RawCharacter,
    RawDrawing,
    RawImage,
    RawLine,
    RawNativeObject,
    RawSpan,
    RawTextBlock,
    RawWord,
    SourceReference,
)


class _PageRect(Protocol):
    width: float
    height: float


class _Page(Protocol):
    number: int
    rect: _PageRect

    def get_text(self, kind: str) -> Any: ...

    def get_images(self, full: bool = False) -> Any: ...

    def get_drawings(self) -> Any: ...


def _point(value: object) -> tuple[float, float] | None:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) >= 2:
        try:
            return (float(value[0]), float(value[1]))
        except (TypeError, ValueError):
            return None
    if hasattr(value, "x") and hasattr(value, "y"):
        try:
            return (float(value.x), float(value.y))
        except (TypeError, ValueError):
            return None
    return None


def _bbox(value: object) -> BBox | None:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) >= 4:
        try:
            return tuple(float(value[i]) for i in range(4))  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    if all(hasattr(value, name) for name in ("x0", "y0", "x1", "y1")):
        try:
            return tuple(
                float(getattr(value, name))
                for name in ("x0", "y0", "x1", "y1")
            )  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    return None


def _json_safe(value: object) -> object:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return {"__bytes_base64__": base64.b64encode(value).decode("ascii")}
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [_json_safe(item) for item in value]
    point = _point(value)
    if point is not None and not _bbox(value):
        return list(point)
    box = _bbox(value)
    if box is not None:
        return list(box)
    if hasattr(value, "__dict__"):
        return {str(key): _json_safe(item) for key, item in vars(value).items()}
    return {"__unavailable_type__": type(value).__name__}


def _canonical(value: object) -> str:
    return json.dumps(_json_safe(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _word_span_reference(
    raw_blocks: list[dict[str, Any]],
    word: object,
    document_id: str,
    page_number: int,
    extraction_id: str,
) -> SourceReference | None:
    if not isinstance(word, Sequence) or len(word) < 7:
        return None
    try:
        block_index = int(word[5])
        line_index = int(word[6])
        word_box = _bbox(word[:4])
        word_text = str(word[4] or "")
    except (TypeError, ValueError):
        return None
    if word_box is None or block_index >= len(raw_blocks):
        return None
    lines = raw_blocks[block_index].get("lines", []) or []
    if line_index >= len(lines):
        return None
    wx0, wy0, wx1, wy1 = word_box
    candidates: list[int] = []
    for span_index, span in enumerate(lines[line_index].get("spans", []) or []):
        span_box = _bbox(span.get("bbox"))
        if span_box is None:
            continue
        sx0, sy0, sx1, sy1 = span_box
        overlap = max(0.0, min(wx1, sx1) - max(wx0, sx0)) * max(
            0.0, min(wy1, sy1) - max(wy0, sy0)
        )
        if overlap <= 0.0:
            continue
        span_text = str(span.get("text") or "")
        if not span_text:
            span_text = "".join(
                str(char.get("c") or "")
                for char in span.get("chars", []) or []
                if isinstance(char, Mapping)
            )
        if word_text and word_text not in span_text:
            continue
        candidates.append(span_index)
    if len(candidates) != 1:
        return None
    return _reference(
        document_id,
        page_number,
        "span",
        extraction_id,
        block_index,
        line_index,
        candidates[0],
    )


def _reference(document_id: str, page_number: int, element_type: str,
               extraction_id: str, *position: int) -> SourceReference:
    return SourceReference(
        document_id=document_id,
        page_number=page_number,
        element_type=element_type,
        native_position=tuple(position),
        extraction_id=extraction_id,
    )


def _safe_text_blocks(raw_blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the legacy dict shape while excluding binary image payloads."""
    output: list[dict[str, Any]] = []
    for block in raw_blocks:
        if block.get("type", 0) != 0:
            output.append({
                "type": block.get("type"),
                "bbox": _json_safe(block.get("bbox")),
            })
            continue
        output.append(_json_safe(block))  # type: ignore[arg-type]
    return output


def _native_records(
    page: object,
    method_name: str,
    kind: Literal["link", "annotation", "widget"],
    document_id: str,
    page_number: int,
    warnings: list[str],
) -> tuple[tuple[RawNativeObject, ...], ExtractionCoverage]:
    method = getattr(page, method_name, None)
    if method is None:
        return (), ExtractionCoverage(facet=kind, status=CoverageStatus.UNSUPPORTED,
                                      detail=f"Page.{method_name} is unavailable")
    try:
        records = list(method() or [])
    except Exception as exc:  # noqa: BLE001 — capture records are best effort
        warnings.append(f"{kind} capture failed: {exc!r}")
        return (), ExtractionCoverage(facet=kind, status=CoverageStatus.FAILED,
                                      detail=type(exc).__name__)
    output: list[RawNativeObject] = []
    for index, record in enumerate(records):
        payload: object = record
        if not isinstance(record, Mapping):
            payload = {
                "info": getattr(record, "info", None),
                "rect": getattr(record, "rect", None),
                "xref": getattr(record, "xref", None),
            }
        bbox_value = (
            record.get("from")
            if isinstance(record, Mapping)
            else getattr(record, "rect", None)
        )
        output.append(RawNativeObject(
            kind=kind,
            bbox=_bbox(bbox_value),
            metadata_json=_canonical(payload),
            source_reference=_reference(document_id, page_number, kind, "pending", index),
        ))
    status = CoverageStatus.OBSERVED if records else CoverageStatus.ABSENT
    return tuple(output), ExtractionCoverage(facet=kind, status=status)


def capture_page(
    page: _Page,
    document_id: str,
    page_number: int | None = None,
) -> PageExtractionContext:
    """Capture coordinated native page inputs and immutable evidence.

    PyMuPDF has no stable identifier for every text, drawing, or annotation
    occurrence. Positional references are therefore explicitly scoped to the
    deterministic capture identity and never rely on Python object identity.
    """
    warnings: list[str] = []
    warnings.append(
        "native occurrence identifiers are unavailable; positional references are capture-local"
    )
    try:
        import pymupdf

        version = getattr(pymupdf, "version", None)
        provider_version = (
            str(version[0])
            if isinstance(version, (tuple, list)) and version
            else str(version) if version else None
        )
        engine_version = str(getattr(pymupdf, "mupdf_version", "")) or None
    except Exception:  # noqa: BLE001 — provider identity remains explicit unknown
        provider_version = None
        engine_version = None
    if page_number is None:
        try:
            page_number = int(page.number) + 1
        except Exception:  # noqa: BLE001 — page mocks may not expose number
            page_number = 0
    try:
        geometry = PageGeometry(width=float(page.rect.width), height=float(page.rect.height))
    except Exception as exc:  # noqa: BLE001 — malformed page geometry is explicit
        warnings.append(f"geometry capture failed: {exc!r}")
        geometry = PageGeometry(width=0.0, height=0.0)

    try:
        raw_dict = page.get_text("rawdict") or {}
        raw_blocks = list(raw_dict.get("blocks", []))
        raw_coverage = ExtractionCoverage(facet="rawdict", status=CoverageStatus.OBSERVED)
    except Exception as exc:  # noqa: BLE001 — preserve failed facet explicitly
        raw_blocks = []
        raw_coverage = ExtractionCoverage(facet="rawdict", status=CoverageStatus.FAILED,
                                          detail=type(exc).__name__)
        warnings.append(f"rawdict capture failed: {exc!r}")
    try:
        dict_data = page.get_text("dict") or {}
        dict_blocks = list(dict_data.get("blocks", []))
        dict_coverage = ExtractionCoverage(facet="dict", status=CoverageStatus.OBSERVED)
    except Exception as exc:  # noqa: BLE001
        dict_blocks = []
        dict_coverage = ExtractionCoverage(facet="dict", status=CoverageStatus.FAILED,
                                           detail=type(exc).__name__)
        warnings.append(f"dict capture failed: {exc!r}")
    try:
        word_rows = list(page.get_text("words") or [])
        words_coverage = ExtractionCoverage(facet="words", status=CoverageStatus.OBSERVED)
    except Exception as exc:  # noqa: BLE001
        word_rows = []
        words_coverage = ExtractionCoverage(facet="words", status=CoverageStatus.FAILED,
                                            detail=type(exc).__name__)
        warnings.append(f"words capture failed: {exc!r}")

    image_coverage: ExtractionCoverage
    try:
        image_rows = list(page.get_images(full=True) or [])
        image_records: list[dict[str, Any]] = []
        for index, row in enumerate(image_rows):
            rects: list[BBox] = []
            xref = row[0] if isinstance(row, Sequence) and row else None
            get_rects = getattr(page, "get_image_rects", None)
            if get_rects is not None and xref is not None:
                try:
                    rects = [
                        box for box in (_bbox(item) for item in (get_rects(xref) or [])) if box
                    ]
                except Exception as exc:  # noqa: BLE001
                    warnings.append(f"image placement capture failed at {index}: {exc!r}")
            image_records.append({"row": _json_safe(row), "rects": rects})
        image_coverage = ExtractionCoverage(
            facet="images",
            status=CoverageStatus.OBSERVED if image_rows else CoverageStatus.ABSENT,
        )
    except Exception as exc:  # noqa: BLE001
        image_rows, image_records = [], []
        image_coverage = ExtractionCoverage(facet="images", status=CoverageStatus.FAILED,
                                             detail=type(exc).__name__)
        warnings.append(f"images capture failed: {exc!r}")

    try:
        drawing_rows = list(page.get_drawings() or [])
        drawing_coverage = ExtractionCoverage(
            facet="drawings",
            status=CoverageStatus.OBSERVED if drawing_rows else CoverageStatus.ABSENT,
        )
    except Exception as exc:  # noqa: BLE001
        drawing_rows = []
        drawing_coverage = ExtractionCoverage(facet="drawings", status=CoverageStatus.FAILED,
                                              detail=type(exc).__name__)
        warnings.append(f"drawings capture failed: {exc!r}")

    links, link_coverage = _native_records(page, "get_links", "link", document_id,
                                           page_number, warnings)
    annotations, annotation_coverage = _native_records(page, "annots", "annotation", document_id,
                                                        page_number, warnings)
    widgets, widget_coverage = _native_records(page, "widgets", "widget", document_id,
                                                page_number, warnings)

    identity_payload = {
        "coordinate_system": "mupdf-top-left-y-down",
        "provider": "pymupdf",
        "provider_version": provider_version,
        "engine_version": engine_version,
        "document_id": document_id,
        "page_number": page_number,
        "geometry": geometry.model_dump(mode="json"),
        "rawdict": _json_safe(raw_blocks),
        "dict": _safe_text_blocks(dict_blocks),
        "words": _json_safe(word_rows),
        "images": image_records,
        "drawings": _json_safe(drawing_rows),
        "links": [json.loads(item.metadata_json) for item in links],
        "annotations": [json.loads(item.metadata_json) for item in annotations],
        "widgets": [json.loads(item.metadata_json) for item in widgets],
    }
    extraction_id = hashlib.sha256(_canonical(identity_payload).encode("utf-8")).hexdigest()

    text_blocks: list[RawTextBlock] = []
    for block_index, raw_block in enumerate(raw_blocks):
        if raw_block.get("type", 0) != 0:
            continue
        dict_block = dict_blocks[block_index] if block_index < len(dict_blocks) else {}
        raw_lines = raw_block.get("lines", []) or []
        dict_lines = dict_block.get("lines", []) or [] if isinstance(dict_block, Mapping) else []
        lines: list[RawLine] = []
        for line_index, raw_line in enumerate(raw_lines):
            dict_line = dict_lines[line_index] if line_index < len(dict_lines) else {}
            raw_spans = raw_line.get("spans", []) or []
            dict_spans = dict_line.get("spans", []) or [] if isinstance(dict_line, Mapping) else []
            spans: list[RawSpan] = []
            for span_index, raw_span in enumerate(raw_spans):
                dict_span = dict_spans[span_index] if span_index < len(dict_spans) else {}
                chars: list[RawCharacter] = []
                for char_index, raw_char in enumerate(raw_span.get("chars", []) or []):
                    chars.append(RawCharacter(
                        text=raw_char.get("c") if isinstance(raw_char.get("c"), str) else None,
                        bbox=_bbox(raw_char.get("bbox")),
                        origin=_point(raw_char.get("origin")),
                        synthetic=raw_char.get("synthetic")
                        if isinstance(raw_char.get("synthetic"), bool) else None,
                        source_reference=_reference(document_id, page_number, "character",
                                                    extraction_id, block_index, line_index,
                                                    span_index, char_index),
                    ))
                spans.append(RawSpan(
                    text=dict_span.get("text") if isinstance(dict_span.get("text"), str) else None,
                    font=raw_span.get("font") if isinstance(raw_span.get("font"), str) else None,
                    size=(
                        float(raw_span["size"])
                        if isinstance(raw_span.get("size"), (int, float))
                        else None
                    ),
                    bbox=_bbox(raw_span.get("bbox")),
                    origin=_point(raw_span.get("origin")),
                    writing_direction=_point(raw_line.get("dir")),
                    characters=tuple(chars),
                    source_reference=_reference(document_id, page_number, "span", extraction_id,
                                                block_index, line_index, span_index),
                ))
            lines.append(RawLine(
                bbox=_bbox(raw_line.get("bbox")),
                writing_mode=(
                    raw_line.get("wmode")
                    if isinstance(raw_line.get("wmode"), int)
                    else None
                ),
                writing_direction=_point(raw_line.get("dir")),
                spans=tuple(spans),
                source_reference=_reference(document_id, page_number, "line", extraction_id,
                                            block_index, line_index),
            ))
        text_blocks.append(RawTextBlock(
            bbox=_bbox(raw_block.get("bbox")),
            block_type=raw_block.get("type") if isinstance(raw_block.get("type"), int) else None,
            lines=tuple(lines),
            source_reference=_reference(document_id, page_number, "text_block", extraction_id,
                                        block_index),
        ))

    words: list[RawWord] = []
    for row_index, row in enumerate(word_rows):
        word_block_index: int | None = (
            int(row[5]) if len(row) > 5 and isinstance(row[5], int) else None
        )
        word_line_index: int | None = (
            int(row[6]) if len(row) > 6 and isinstance(row[6], int) else None
        )
        word_index: int = (
            int(row[7]) if len(row) > 7 and isinstance(row[7], int) else row_index
        )
        position = (
            (word_block_index, word_line_index, word_index)
            if word_block_index is not None and word_line_index is not None
            else (row_index,)
        )
        words.append(RawWord(
            text=row[4] if len(row) > 4 and isinstance(row[4], str) else None,
            bbox=_bbox(row[:4]) if len(row) >= 4 else None,
            block_index=word_block_index,
            line_index=word_line_index,
            word_index=word_index,
            span_reference=_word_span_reference(
                raw_blocks, row, document_id, page_number, extraction_id
            ),
            source_reference=_reference(
                document_id, page_number, "word", extraction_id, *position
            ),
        ))

    image_models: list[RawImage] = []
    for index, record in enumerate(image_records):
        row = image_rows[index]
        values = list(row) if isinstance(row, Sequence) else []
        image_models.append(RawImage(
            xref=values[0] if len(values) > 0 and isinstance(values[0], int) else None,
            smask=values[1] if len(values) > 1 and isinstance(values[1], int) else None,
            width=values[2] if len(values) > 2 and isinstance(values[2], int) else None,
            height=values[3] if len(values) > 3 and isinstance(values[3], int) else None,
            rects=tuple(record["rects"]),
            metadata_json=_canonical(record["row"]),
            source_reference=_reference(document_id, page_number, "image", extraction_id, index),
        ))

    drawing_models = tuple(
        RawDrawing(
            bbox=_bbox(row.get("rect")) if isinstance(row, Mapping) else None,
            metadata_json=_canonical(row),
            source_reference=_reference(document_id, page_number, "drawing", extraction_id, index),
        )
        for index, row in enumerate(drawing_rows)
    )

    def _rebind(records: tuple[RawNativeObject, ...]) -> tuple[RawNativeObject, ...]:
        return tuple(
            item.model_copy(update={
                "source_reference": item.source_reference.model_copy(
                    update={"extraction_id": extraction_id}
                )
            })
            for item in records
        )

    evidence = PageExtraction(
        coordinate_system="mupdf-top-left-y-down",
        provider_version=provider_version,
        engine_version=engine_version,
        document_id=document_id,
        page_number=page_number,
        geometry=geometry,
        extraction_id=extraction_id,
        text_blocks=tuple(text_blocks),
        words=tuple(words),
        images=tuple(image_models),
        drawings=drawing_models,
        links=_rebind(links),
        annotations=_rebind(annotations),
        widgets=_rebind(widgets),
        coverage=(raw_coverage, dict_coverage, words_coverage, image_coverage,
                  drawing_coverage, link_coverage, annotation_coverage, widget_coverage),
        extraction_warnings=tuple(warnings),
    )
    return PageExtractionContext(
        evidence=evidence,
        dict_blocks_json=_canonical(_safe_text_blocks(dict_blocks)),
        words_json=_canonical(word_rows),
    )
