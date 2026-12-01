"""Capture one PyMuPDF page without changing downstream layout behavior."""

from __future__ import annotations

import base64
import hashlib
import json
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any, Literal, Protocol, cast

from learning_platform.pipeline.document.extraction.limits import (
    ExtractionLimits,
    limit_failure,
)
from learning_platform.pipeline.document.extraction.models import (
    BBox,
    BoundingBox,
    CoordinateSystem,
    CoverageStatus,
    DocumentExtraction,
    ElementInventory,
    ExtractionCoverage,
    ExtractionFailure,
    OcrRegionOutcome,
    PageExtraction,
    PageExtractionContext,
    PageGeometry,
    PageSpatialPartition,
    RawCharacter,
    RawDrawing,
    RawImage,
    RawImageOccurrence,
    RawImageResource,
    RawLine,
    RawNativeObject,
    RawSpan,
    RawTable,
    RawTableCell,
    RawTextBlock,
    RawWord,
    SourceReference,
    TextRepresentation,
    TextTransformation,
)
from learning_platform.pipeline.document.markers import clean_span_text, decode_pi_slots


class _PageRect(Protocol):
    width: float
    height: float


_MUPDF_COORDINATES = CoordinateSystem(
    name="mupdf-top-left-y-down-unrotated",
    origin="top-left",
    axis_y="down",
    unit="point",
)
_PDF_COORDINATES = CoordinateSystem(
    name="pdf-bottom-left-y-up",
    origin="bottom-left",
    axis_y="up",
    unit="point",
)


def _matrix(value: object) -> tuple[float, float, float, float, float, float] | None:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) >= 6:
        try:
            return tuple(float(value[index]) for index in range(6))  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    if all(hasattr(value, name) for name in ("a", "b", "c", "d", "e", "f")):
        try:
            return tuple(float(getattr(value, name)) for name in ("a", "b", "c", "d", "e", "f"))  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    return None


def _geometry_box(value: object, coordinate_system: CoordinateSystem) -> BoundingBox | None:
    box = _bbox(value)
    return BoundingBox(values=box, coordinate_system=coordinate_system) if box else None


def _page_geometry(page: object, warnings: list[str]) -> PageGeometry:
    """Capture source page boxes and the native-to-working coordinate contract."""
    try:
        page_rect = cast("_Page", page).rect
        width = float(page_rect.width)
        height = float(page_rect.height)
    except Exception as exc:  # noqa: BLE001 — malformed geometry is explicit
        warnings.append(f"geometry capture failed: {exc!r}")
        width = height = 0.0
        page_rect = None
    try:
        media_values = _bbox(cast("_Page", page).mediabox)
    except Exception as exc:  # noqa: BLE001 — optional page boxes vary by provider
        warnings.append(f"mediabox capture failed: {exc!r}")
        media_values = None
    source_width = media_values[2] - media_values[0] if media_values else width
    source_height = media_values[3] - media_values[1] if media_values else height

    def _read_box(name: str) -> BoundingBox | None:
        try:
            coordinate_system = (
                _PDF_COORDINATES if name in {"mediabox", "cropbox"} else _MUPDF_COORDINATES
            )
            return _geometry_box(getattr(page, name), coordinate_system)
        except Exception as exc:  # noqa: BLE001 — optional page boxes vary by provider
            warnings.append(f"{name} capture failed: {exc!r}")
            return None

    try:
        rotation = int(getattr(page, "rotation", 0) or 0) % 360
    except (TypeError, ValueError):
        rotation = 0
        warnings.append("page rotation is unavailable or invalid")

    def _read_matrix(name: str) -> tuple[float, float, float, float, float, float] | None:
        try:
            return _matrix(getattr(page, name))
        except Exception as exc:  # noqa: BLE001 — optional page matrices
            warnings.append(f"{name} capture failed: {exc!r}")
            return None

    return PageGeometry(
        media_box=_read_box("mediabox"),
        crop_box=_read_box("cropbox"),
        page_rect=BoundingBox(
            values=_bbox(page_rect) or (0.0, 0.0, width, height),
            coordinate_system=CoordinateSystem(
                name="mupdf-top-left-y-down-displayed",
                origin="top-left",
                axis_y="down",
                unit="point",
            ),
        ),
        width=width,
        height=height,
        source_width=source_width,
        source_height=source_height,
        rotation=rotation,
        transformation_matrix=_read_matrix("transformation_matrix"),
        rotation_matrix=_read_matrix("rotation_matrix"),
        derotation_matrix=_read_matrix("derotation_matrix"),
        coordinate_origin="top-left",
        coordinate_unit="point",
        original_coordinate_system=_PDF_COORDINATES,
        normalized_coordinate_system=_MUPDF_COORDINATES,
        display_coordinate_system=CoordinateSystem(
            name="mupdf-top-left-y-down-displayed",
            origin="top-left",
            axis_y="down",
            unit="point",
        ),
    )


class _Page(Protocol):
    number: int
    rect: _PageRect
    mediabox: object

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
            return tuple(float(getattr(value, name)) for name in ("x0", "y0", "x1", "y1"))  # type: ignore[return-value]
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


def _transformation(
    source_reference: SourceReference,
    transformation_type: str,
    original_value: str,
    resulting_value: str,
    reason: str,
    algorithm: str,
    algorithm_version: str,
    confidence: float | None = None,
) -> TextTransformation:
    payload = {
        "source_reference": source_reference.stable_id,
        "transformation_type": transformation_type,
        "original_value": original_value,
        "resulting_value": resulting_value,
        "reason": reason,
        "algorithm": algorithm,
        "algorithm_version": algorithm_version,
        "confidence": confidence,
    }
    transformation_id = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
    return TextTransformation(
        transformation_id=transformation_id,
        source_reference=source_reference,
        transformation_type=transformation_type,
        original_value=original_value,
        resulting_value=resulting_value,
        reason=reason,
        algorithm=algorithm,
        algorithm_version=algorithm_version,
        confidence=confidence,
    )


def _text_representation(
    raw_text: str,
    font: str | None,
    source_reference: SourceReference,
) -> TextRepresentation:
    normalized = unicodedata.normalize("NFKC", raw_text)
    transformations: list[TextTransformation] = []
    if normalized != raw_text:
        if len(normalized) == len(raw_text) and all(
            left.isspace() and right.isspace()
            for left, right in zip(raw_text, normalized, strict=True)
            if left != right
        ):
            normalization_type = "whitespace_normalization"
            normalization_reason = "normalize provider whitespace to ordinary Unicode spaces"
        elif any(ord(char) > 0xFFFF for char in raw_text) or "\ufb00" <= raw_text <= "\ufb06":
            normalization_type = "ligature_normalization"
            normalization_reason = "expand a Unicode compatibility ligature"
        else:
            normalization_type = "unicode_normalization"
            normalization_reason = "canonical Unicode compatibility normalization"
        transformations.append(
            _transformation(
                source_reference,
                normalization_type,
                raw_text,
                normalized,
                normalization_reason,
                "unicodedata.normalize",
                "NFKC",
            )
        )
    if "\ufffd" in raw_text:
        transformations.append(
            _transformation(
                source_reference,
                "invalid_glyph_handling",
                raw_text,
                normalized,
                "provider replacement characters indicate unavailable source glyph bytes",
                "capture_invalid_glyph",
                "1",
            )
        )
    decoded, had_private = clean_span_text(normalized, font)
    if decoded != normalized:
        transformation_type = (
            "font_specific_decoding"
            if "symbol" in str(font or "").lower()
            else "private_use_handling"
        )
        transformations.append(
            _transformation(
                source_reference,
                transformation_type,
                normalized,
                decoded,
                "preserve known font mapping; do not guess unknown glyphs",
                "clean_span_text",
                "1",
                1.0 if "symbol" in str(font or "").lower() else None,
            )
        )
    pi_decoded, had_pi = decode_pi_slots(decoded, font)
    if had_pi:
        transformations.append(
            _transformation(
                source_reference,
                "font_specific_decoding",
                decoded,
                pi_decoded,
                "map raster-convicted MathematicalPi slots and remove unknown slots",
                "decode_pi_slots",
                "1",
                1.0,
            )
        )
    mapping_status = "direct_unicode"
    limitation = None
    if had_pi or had_private:
        mapping_status = (
            "known_font_mapping" if "symbol" in str(font or "").lower() or had_pi else "unresolved"
        )
        if mapping_status == "unresolved":
            limitation = (
                "unknown private-use glyphs were removed; positional recovery is "
                "performed only by downstream geometry"
            )
    return TextRepresentation(
        raw_text=raw_text,
        normalized_text=normalized,
        display_text=pi_decoded,
        mapping_status=mapping_status,
        transformations=tuple(transformations),
        limitation=limitation,
    )


def derive_text_representation(
    raw_text: str,
    font: str | None = None,
    source_reference: SourceReference | None = None,
) -> TextRepresentation:
    """Derive text without requiring a native capture context."""
    representation = _text_representation(
        raw_text,
        font,
        source_reference
        or SourceReference(
            document_id="unavailable",
            page_number=0,
            element_type="text",
            extraction_id="unavailable",
        ),
    )
    if source_reference is not None:
        return representation
    if not representation.transformations:
        return representation.model_copy(
            update={
                "limitation": (
                    "native extraction context unavailable; no stable source reference "
                    "was captured"
                )
            }
        )
    return representation.model_copy(
        update={
            "transformations": tuple(
                item.model_copy(update={"source_reference": None})
                for item in representation.transformations
            ),
            "limitation": (
                representation.limitation
                or "native extraction context unavailable; source reference was not captured"
            ),
        }
    )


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
        overlap = max(0.0, min(wx1, sx1) - max(wx0, sx0)) * max(0.0, min(wy1, sy1) - max(wy0, sy0))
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


def _reference(
    document_id: str, page_number: int, element_type: str, extraction_id: str, *position: int
) -> SourceReference:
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
            output.append(
                {
                    "type": block.get("type"),
                    "bbox": _json_safe(block.get("bbox")),
                }
            )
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
        return (), ExtractionCoverage(
            facet=kind,
            status=CoverageStatus.UNSUPPORTED,
            detail=f"Page.{method_name} is unavailable",
        )
    try:
        records = list(method() or [])
    except Exception as exc:  # noqa: BLE001 — capture records are best effort
        warnings.append(f"{kind} capture failed: {exc!r}")
        return (), ExtractionCoverage(
            facet=kind, status=CoverageStatus.FAILED, detail=type(exc).__name__
        )
    output: list[RawNativeObject] = []
    for index, record in enumerate(records):
        if isinstance(record, Mapping):
            payload: object = record
        else:
            names = (
                "type",
                "xref",
                "rect",
                "info",
                "vertices",
                "colors",
                "opacity",
                "flags",
                "field_name",
                "field_value",
                "field_type",
                "field_flags",
                "text_font",
                "text_fontsize",
                "choice_values",
                "is_signed",
            )
            payload = {
                name: _json_safe(getattr(record, name, None))
                for name in names
                if hasattr(record, name)
            }
        bbox_value = (
            record.get("from")
            if isinstance(record, Mapping) and kind == "link"
            else record.get("rect")
            if isinstance(record, Mapping)
            else getattr(record, "rect", None)
        )
        output.append(
            RawNativeObject(
                kind=kind,
                bbox=_bbox(bbox_value),
                metadata_json=_canonical(payload),
                source_reference=_reference(document_id, page_number, kind, "pending", index),
            )
        )
    status = CoverageStatus.OBSERVED if records else CoverageStatus.ABSENT
    return tuple(output), ExtractionCoverage(facet=kind, status=status)


def _image_records(
    page: object,
    document_id: str,
    page_number: int,
    extraction_id: str,
    warnings: list[str],
    limits=None,
) -> tuple[
    list[RawImage],
    list[RawImageResource],
    list[RawImageOccurrence],
    tuple[ExtractionCoverage, ...],
]:
    resources: dict[int, RawImageResource] = {}
    resource_references: dict[int, SourceReference] = {}
    legacy: list[RawImage] = []
    occurrences: list[RawImageOccurrence] = []
    coverage: list[ExtractionCoverage] = []
    try:
        get_images = getattr(page, "get_images", None)
        if get_images is None:
            raise AttributeError("Page.get_images is unavailable")
        rows = list(get_images(full=True) or [])
    except AttributeError:
        coverage.append(
            ExtractionCoverage(
                facet="images",
                status=CoverageStatus.UNSUPPORTED,
                detail="Page.get_images is unavailable",
            )
        )
        return legacy, list(resources.values()), occurrences, tuple(coverage)
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"images capture failed: {exc!r}")
        coverage.append(
            ExtractionCoverage(
                facet="images",
                status=CoverageStatus.FAILED,
                detail=type(exc).__name__,
            )
        )
        return legacy, list(resources.values()), occurrences, tuple(coverage)

    unique_keys = {
        (
            list(row)[0]
            if isinstance(row, Sequence) and list(row) and isinstance(list(row)[0], int)
            else -(index + 1)
        )
        for index, row in enumerate(rows)
    }
    if limits is not None and limits.max_images is not None:
        if len(unique_keys) > limits.max_images:
            refusal = limit_failure("max_images", limits.max_images, len(unique_keys))
            page._image_resource_failure = refusal
            coverage.append(
                ExtractionCoverage(
                    facet="images",
                    status=CoverageStatus.FAILED,
                    detail="image resource admission limit exceeded",
                )
            )
            return legacy, list(resources.values()), occurrences, tuple(coverage)

    info_rows: list[object] = []
    get_info = getattr(page, "get_image_info", None)
    if get_info is None:
        coverage.append(
            ExtractionCoverage(
                facet="image_info",
                status=CoverageStatus.UNSUPPORTED,
                detail="Page.get_image_info is unavailable",
            )
        )
    else:
        try:
            info_rows = list(get_info(xrefs=True) or [])
            coverage.append(
                ExtractionCoverage(
                    facet="image_info",
                    status=CoverageStatus.OBSERVED if info_rows else CoverageStatus.ABSENT,
                )
            )
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"image info capture failed: {exc!r}")
            coverage.append(
                ExtractionCoverage(
                    facet="image_info",
                    status=CoverageStatus.FAILED,
                    detail=type(exc).__name__,
                )
            )

    parent = getattr(page, "parent", None)
    extract_image = getattr(parent, "extract_image", None)
    extraction_failed = False
    resource_failures: dict[int, str] = {}
    seen_resources: set[int] = set()
    observed_bytes = 0
    for index, row in enumerate(rows):
        values = list(row) if isinstance(row, Sequence) else []
        xref = values[0] if values and isinstance(values[0], int) else None
        smask = values[1] if len(values) > 1 and isinstance(values[1], int) else None
        width = values[2] if len(values) > 2 and isinstance(values[2], int) else None
        height = values[3] if len(values) > 3 and isinstance(values[3], int) else None
        info = next(
            (item for item in info_rows if isinstance(item, Mapping) and item.get("xref") == xref),
            {},
        )
        resource_key = xref if xref is not None else -(index + 1)
        if resource_key in seen_resources:
            continue
        seen_resources.add(resource_key)
        image_bytes: str | None = None
        image_sha256: str | None = None
        image_format: str | None = None
        colorspace: str | None = None
        alpha: bool | None = None
        failure: str | None = None
        if extract_image is None:
            failure = "Document.extract_image is unavailable"
        elif xref is None:
            failure = "image_resource_xref_unavailable"
        elif xref is not None:
            try:
                extracted = extract_image(xref) or {}
                data = extracted.get("image") if isinstance(extracted, Mapping) else None
                if isinstance(data, bytes):
                    if (
                        limits is not None
                        and limits.max_image_bytes is not None
                        and observed_bytes + len(data) > limits.max_image_bytes
                    ):
                        failure = json.dumps(
                            limit_failure(
                                "max_image_bytes",
                                limits.max_image_bytes,
                                observed_bytes + len(data),
                            ),
                            sort_keys=True,
                        )
                    else:
                        image_bytes = base64.b64encode(data).decode("ascii")
                        image_sha256 = hashlib.sha256(data).hexdigest()
                        observed_bytes += len(data)
                else:
                    failure = "image_payload_unavailable"
                if isinstance(extracted, Mapping):
                    image_format = str(extracted.get("ext")) if extracted.get("ext") else None
                    colorspace = (
                        str(extracted.get("colorspace")) if extracted.get("colorspace") else None
                    )
                    alpha = bool(extracted.get("smask")) if "smask" in extracted else None
            except Exception as exc:  # noqa: BLE001
                failure = type(exc).__name__
                warnings.append(f"image extraction failed for xref {xref}: {exc!r}")
        extraction_failed |= failure is not None
        if failure is not None and xref is not None:
            resource_failures[xref] = failure
        resource_info = dict(info) if isinstance(info, Mapping) else {}
        legacy.append(
            RawImage(
                xref=xref,
                smask=smask,
                width=width,
                height=height,
                rects=(),
                metadata_json=_canonical(row),
                source_reference=_reference(
                    document_id, page_number, "image", extraction_id, index
                ),
            )
        )
        resources[resource_key] = RawImageResource(
            xref=xref,
            smask=smask,
            width=(
                int(resource_info["width"])
                if isinstance(resource_info.get("width"), int)
                else width
            ),
            height=(
                int(resource_info["height"])
                if isinstance(resource_info.get("height"), int)
                else height
            ),
            image_format=image_format,
            colorspace=(
                str(resource_info["cs-name"]) if resource_info.get("cs-name") else colorspace
            ),
            alpha=(bool(resource_info["has-mask"]) if "has-mask" in resource_info else alpha),
            image_sha256=image_sha256,
            image_bytes_base64=image_bytes,
            metadata_json=_canonical(resource_info),
            source_reference=_reference(
                document_id,
                page_number,
                "image_resource",
                extraction_id,
                index,
            ),
            extraction_failure=failure,
        )
        resource_references[resource_key] = resources[resource_key].source_reference

    get_rects = getattr(page, "get_image_rects", None)
    occurrence_rows = info_rows or rows
    placement_failure: str | None = None
    if not info_rows and get_rects is None:
        placement_failure = "image_placement_api_unavailable"
    for index, row in enumerate(occurrence_rows):
        info = row if isinstance(row, Mapping) else {}
        values = list(row) if isinstance(row, Sequence) else []
        xref = (
            info.get("xref")
            if isinstance(info.get("xref"), int)
            else (values[0] if values and isinstance(values[0], int) else None)
        )
        rect_values: list[BBox | None] = []
        if info_rows:
            bbox = _bbox(info.get("bbox"))
            if bbox is not None:
                rect_values = [bbox]
        elif get_rects is not None and xref is not None:
            try:
                rect_values = [
                    item for item in (_bbox(value) for value in (get_rects(xref) or [])) if item
                ]
            except Exception as exc:  # noqa: BLE001
                placement_failure = type(exc).__name__
                warnings.append(f"image placement capture failed at {index}: {exc!r}")
        if not rect_values and _bbox(info.get("bbox")) is not None:
            bbox = _bbox(info.get("bbox"))
            if bbox is not None:
                rect_values = [bbox]
        if not rect_values:
            rect_values = [None]
        for occurrence_index, rect in enumerate(rect_values):
            occurrence_info = dict(info)
            matrix = occurrence_info.pop("transform", None)
            occurrences.append(
                RawImageOccurrence(
                    xref=xref,
                    bbox=rect,
                    matrix_json=_canonical(matrix) if matrix is not None else None,
                    metadata_json=_canonical(occurrence_info),
                    resource_reference=(
                        resource_references.get(xref) if xref is not None else None
                    ),
                    source_reference=_reference(
                        document_id,
                        page_number,
                        "image_occurrence",
                        extraction_id,
                        index,
                        occurrence_index,
                    ),
                    extraction_failure=(resource_failures.get(xref) if xref is not None else None)
                    or placement_failure
                    or (
                        "image_resource_unavailable"
                        if xref not in resource_references
                        else "image_placement_unavailable"
                        if rect is None
                        else None
                    ),
                )
            )
    coverage.append(
        ExtractionCoverage(
            facet="image_extraction",
            status=CoverageStatus.FAILED
            if extraction_failed
            else (CoverageStatus.OBSERVED if resources else CoverageStatus.ABSENT),
            detail="one or more image resources failed" if extraction_failed else None,
        )
    )
    coverage.append(
        ExtractionCoverage(
            facet="image_occurrences",
            status=CoverageStatus.OBSERVED if occurrences else CoverageStatus.ABSENT,
        )
    )
    coverage.append(
        ExtractionCoverage(
            facet="image_placement",
            status=(
                CoverageStatus.FAILED
                if placement_failure
                else CoverageStatus.OBSERVED
                if occurrences
                else CoverageStatus.ABSENT
            ),
            detail=placement_failure,
        )
    )
    return legacy, list(resources.values()), occurrences, tuple(coverage)


def _drawing_spatial_partitions(
    drawings: list[RawDrawing],
    page_number: int,
    limit: int | None,
) -> tuple[PageSpatialPartition, ...]:
    """Partition retained drawings for bounded downstream page work."""
    if limit is None or limit <= 0 or len(drawings) <= limit:
        return ()
    ordered = sorted(
        (drawing for drawing in drawings if drawing.bbox is not None),
        key=lambda drawing: (
            float(drawing.bbox[1]),
            float(drawing.bbox[0]),
            drawing.source_reference.stable_id,
        ),
    )
    partitions: list[PageSpatialPartition] = []
    for ordinal, start in enumerate(range(0, len(ordered), limit)):
        group = ordered[start : start + limit]
        if not group:
            continue
        bbox = (
            min(float(item.bbox[0]) for item in group),
            min(float(item.bbox[1]) for item in group),
            max(float(item.bbox[2]) for item in group),
            max(float(item.bbox[3]) for item in group),
        )
        references = tuple(item.source_reference.stable_id for item in group)
        partition_id = hashlib.sha256(
            _canonical(
                {
                    "page": page_number,
                    "ordinal": ordinal,
                    "bbox": bbox,
                    "source_references": references,
                }
            ).encode("utf-8")
        ).hexdigest()
        partitions.append(
            PageSpatialPartition(
                partition_id=partition_id,
                page_number=page_number,
                ordinal=ordinal,
                bbox=bbox,
                source_references=references,
            )
        )
    return tuple(partitions)


def _table_records(
    page: object,
    document_id: str,
    page_number: int,
    extraction_id: str,
    warnings: list[str],
    raw_blocks: Sequence[Mapping[str, Any]],
    limits: ExtractionLimits | None = None,
    regions_override: Sequence[dict] | None = None,
    observations_override: Sequence[dict] | None = None,
    owner_identity: str = "unknown-source",
) -> tuple[list[RawTable], ExtractionCoverage]:
    try:
        if not hasattr(page, "find_tables"):
            return [], ExtractionCoverage(
                facet="tables",
                status=CoverageStatus.UNSUPPORTED,
                detail="Page.find_tables is unavailable",
            )

        if regions_override is None or observations_override is None:
            from learning_platform.pipeline.document.tables import inspect_table_regions

            regions, observations = inspect_table_regions(
                page,
                raise_errors=True,
                owner_identity=owner_identity,
                max_candidates=(limits.max_table_candidates if limits is not None else None),
            )
        else:
            regions = list(regions_override)
            observations = list(observations_override)
        page._table_regions_cache = list(regions)
        page._table_observations_cache = list(observations)
        provider_refusal = next(
            (
                diagnostic
                for observation in observations
                for diagnostic in (observation.get("diagnostics") or ())
                if isinstance(diagnostic, dict)
                and diagnostic.get("code") == "RESOURCE_LIMIT_EXCEEDED"
            ),
            None,
        )
        if provider_refusal is not None:
            page._table_resource_failure = provider_refusal
            return [], ExtractionCoverage(
                facet="tables",
                status=CoverageStatus.FAILED,
                detail="table candidate admission limit exceeded",
            )
        if limits is not None and limits.max_table_candidates is not None:
            if len(regions) > limits.max_table_candidates:
                page._table_resource_failure = limit_failure(
                    "max_table_candidates", limits.max_table_candidates, len(regions)
                )
                return [], ExtractionCoverage(
                    facet="tables",
                    status=CoverageStatus.FAILED,
                    detail="table candidate admission limit exceeded",
                )
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"table capture failed: {exc!r}")
        return [], ExtractionCoverage(
            facet="tables", status=CoverageStatus.FAILED, detail=type(exc).__name__
        )
    tables: list[RawTable] = []
    for table_index, region in enumerate(regions):
        table = region.get("table")
        table_ref = _reference(document_id, page_number, "table", extraction_id, table_index)
        raw_grid: list[list[object]] = []
        table_warnings: list[str] = []
        extraction_succeeded = False
        row_count = int(region.get("rows", 0) or 0)
        column_count = int(region.get("cols", 0) or 0)
        try:
            if table is None:
                raise ValueError("table object is unavailable")
            raw_grid = list(table.extract() or [])
            extraction_succeeded = True
        except Exception as exc:  # noqa: BLE001
            table_warnings.append(type(exc).__name__)
        native_cells = list(getattr(table, "cells", []) or [])
        cells: list[RawTableCell] = []
        for row_index in range(row_count):
            for column_index in range(column_count):
                flat_index = row_index * column_count + column_index
                native_cell = native_cells[flat_index] if flat_index < len(native_cells) else None
                cell_box = _bbox(native_cell)
                raw_value: object = (
                    raw_grid[row_index][column_index]
                    if row_index < len(raw_grid) and column_index < len(raw_grid[row_index])
                    else None
                )
                raw_text = raw_value if isinstance(raw_value, str) else None
                status: Literal[
                    "extracted",
                    "empty_source_cell",
                    "no_extractable_text",
                    "extraction_failed",
                    "geometry_inferred",
                ]
                if not extraction_succeeded:
                    status = "extraction_failed"
                elif cell_box is None:
                    status = "geometry_inferred"
                elif raw_grid and not raw_text:
                    status = "empty_source_cell" if raw_value == "" else "no_extractable_text"
                elif not raw_grid:
                    status = "no_extractable_text"
                else:
                    status = "extracted"
                source_references: list[SourceReference] = []
                if cell_box is not None:
                    for block_index, block in enumerate(raw_blocks):
                        if block.get("type", 0) != 0:
                            continue
                        for line_index, line in enumerate(block.get("lines", []) or []):
                            for span_index, span in enumerate(line.get("spans", []) or []):
                                span_box = _bbox(span.get("bbox"))
                                if span_box is None:
                                    continue
                                overlap = max(
                                    0.0,
                                    min(cell_box[2], span_box[2]) - max(cell_box[0], span_box[0]),
                                ) * max(
                                    0.0,
                                    min(cell_box[3], span_box[3]) - max(cell_box[1], span_box[1]),
                                )
                                if overlap > 0.0:
                                    source_references.append(
                                        _reference(
                                            document_id,
                                            page_number,
                                            "span",
                                            extraction_id,
                                            block_index,
                                            line_index,
                                            span_index,
                                        )
                                    )
                cells.append(
                    RawTableCell(
                        row_index=row_index,
                        column_index=column_index,
                        bbox=cell_box,
                        raw_text=raw_text,
                        extracted_text=raw_text,
                        status=status,
                        merged=None,
                        merge_origin=None,
                        source_references=tuple(source_references),
                    )
                )
        tables.append(
            RawTable(
                bbox=_bbox(region.get("bbox")),
                row_count=row_count,
                column_count=column_count,
                detection_method="custom_lattice_find_tables_lines_strict",
                confidence=None,
                cells=tuple(cells),
                extraction_warnings=tuple(table_warnings),
                metadata_json=_canonical({"region": region.get("bbox")}),
                source_reference=table_ref,
            )
        )
    return tables, ExtractionCoverage(
        facet="tables",
        status=CoverageStatus.OBSERVED if tables else CoverageStatus.ABSENT,
    )


def capture_page(
    page: _Page,
    document_id: str,
    page_number: int | None = None,
    *,
    limits: ExtractionLimits | None = None,
    table_regions_override: Sequence[dict] | None = None,
    table_observations_override: Sequence[dict] | None = None,
    table_observation_owner: str = "unknown-source",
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
            else str(version)
            if version
            else None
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
    geometry = _page_geometry(page, warnings)

    try:
        raw_dict = page.get_text("rawdict") or {}
        raw_blocks = list(raw_dict.get("blocks", []))
        raw_coverage = ExtractionCoverage(facet="rawdict", status=CoverageStatus.OBSERVED)
    except Exception as exc:  # noqa: BLE001 — preserve failed facet explicitly
        raw_blocks = []
        raw_coverage = ExtractionCoverage(
            facet="rawdict", status=CoverageStatus.FAILED, detail=type(exc).__name__
        )
        warnings.append(f"rawdict capture failed: {exc!r}")
    try:
        dict_data = page.get_text("dict") or {}
        dict_blocks = list(dict_data.get("blocks", []))
        dict_coverage = ExtractionCoverage(facet="dict", status=CoverageStatus.OBSERVED)
    except Exception as exc:  # noqa: BLE001
        dict_blocks = []
        dict_coverage = ExtractionCoverage(
            facet="dict", status=CoverageStatus.FAILED, detail=type(exc).__name__
        )
        warnings.append(f"dict capture failed: {exc!r}")
    try:
        word_rows = list(page.get_text("words") or [])
        words_coverage = ExtractionCoverage(facet="words", status=CoverageStatus.OBSERVED)
    except Exception as exc:  # noqa: BLE001
        word_rows = []
        words_coverage = ExtractionCoverage(
            facet="words", status=CoverageStatus.FAILED, detail=type(exc).__name__
        )
        warnings.append(f"words capture failed: {exc!r}")

    image_rows, image_resources, image_occurrences, image_coverages = _image_records(
        page,
        document_id,
        page_number,
        "pending",
        warnings,
        limits,
    )
    image_records = [json.loads(item.metadata_json) for item in image_rows]

    try:
        drawing_rows = list(page.get_drawings() or [])
        drawing_coverage = ExtractionCoverage(
            facet="drawings",
            status=CoverageStatus.OBSERVED if drawing_rows else CoverageStatus.ABSENT,
        )
    except Exception as exc:  # noqa: BLE001
        drawing_rows = []
        drawing_coverage = ExtractionCoverage(
            facet="drawings", status=CoverageStatus.FAILED, detail=type(exc).__name__
        )
        warnings.append(f"drawings capture failed: {exc!r}")

    links, link_coverage = _native_records(
        page, "get_links", "link", document_id, page_number, warnings
    )
    annotations, annotation_coverage = _native_records(
        page, "annots", "annotation", document_id, page_number, warnings
    )
    widgets, widget_coverage = _native_records(
        page, "widgets", "widget", document_id, page_number, warnings
    )
    tables, table_coverage = _table_records(
        page,
        document_id,
        page_number,
        "pending",
        warnings,
        raw_blocks,
        limits,
        table_regions_override,
        table_observations_override,
        table_observation_owner,
    )

    identity_payload = {
        "coordinate_system": geometry.normalized_coordinate_system.name,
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
        "image_resources": [
            {
                "metadata": json.loads(item.metadata_json),
                "sha256": item.image_sha256,
                "failure": item.extraction_failure,
            }
            for item in image_resources
        ],
        "image_occurrences": [
            {
                "metadata": json.loads(item.metadata_json),
                "bbox": item.bbox,
                "matrix": item.matrix_json,
                "failure": item.extraction_failure,
            }
            for item in image_occurrences
        ],
        "drawings": _json_safe(drawing_rows),
        "tables": [
            {
                "metadata": json.loads(item.metadata_json),
                "rows": item.row_count,
                "columns": item.column_count,
                "cells": [cell.model_dump(mode="json") for cell in item.cells],
                "warnings": item.extraction_warnings,
            }
            for item in tables
        ],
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
                    character_reference = _reference(
                        document_id,
                        page_number,
                        "character",
                        extraction_id,
                        block_index,
                        line_index,
                        span_index,
                        char_index,
                    )
                    character_representation = (
                        _text_representation(
                            raw_char["c"], raw_span.get("font"), character_reference
                        )
                        if isinstance(raw_char.get("c"), str)
                        else None
                    )
                    chars.append(
                        RawCharacter(
                            text=raw_char.get("c") if isinstance(raw_char.get("c"), str) else None,
                            raw_text=raw_char.get("c")
                            if isinstance(raw_char.get("c"), str)
                            else None,
                            normalized_text=(
                                character_representation.normalized_text
                                if character_representation
                                else None
                            ),
                            display_text=(
                                character_representation.display_text
                                if character_representation
                                else None
                            ),
                            bbox=_bbox(raw_char.get("bbox")),
                            origin=_point(raw_char.get("origin")),
                            synthetic=raw_char.get("synthetic")
                            if isinstance(raw_char.get("synthetic"), bool)
                            else None,
                            source_reference=character_reference,
                            text_representation=character_representation,
                        )
                    )
                span_representation = (
                    _text_representation(
                        str(dict_span.get("text")),
                        raw_span.get("font") if isinstance(raw_span.get("font"), str) else None,
                        _reference(
                            document_id,
                            page_number,
                            "span",
                            extraction_id,
                            block_index,
                            line_index,
                            span_index,
                        ),
                    )
                    if isinstance(dict_span.get("text"), str)
                    else None
                )
                spans.append(
                    RawSpan(
                        text=dict_span.get("text")
                        if isinstance(dict_span.get("text"), str)
                        else None,
                        raw_text=(
                            dict_span.get("text")
                            if isinstance(dict_span.get("text"), str)
                            else None
                        ),
                        normalized_text=(
                            span_representation.normalized_text if span_representation else None
                        ),
                        display_text=(
                            span_representation.display_text if span_representation else None
                        ),
                        font=raw_span.get("font")
                        if isinstance(raw_span.get("font"), str)
                        else None,
                        size=(
                            float(raw_span["size"])
                            if isinstance(raw_span.get("size"), (int, float))
                            else None
                        ),
                        bbox=_bbox(raw_span.get("bbox")),
                        origin=_point(raw_span.get("origin")),
                        writing_direction=_point(raw_line.get("dir")),
                        flags=(
                            int(raw_span["flags"])
                            if isinstance(raw_span.get("flags"), int)
                            else None
                        ),
                        color=(
                            int(raw_span["color"])
                            if isinstance(raw_span.get("color"), int)
                            else None
                        ),
                        char_flags=(
                            int(raw_span["char_flags"])
                            if isinstance(raw_span.get("char_flags"), int)
                            else None
                        ),
                        alpha=(
                            int(raw_span["alpha"])
                            if isinstance(raw_span.get("alpha"), int)
                            else None
                        ),
                        ascender=(
                            float(raw_span["ascender"])
                            if isinstance(raw_span.get("ascender"), (int, float))
                            else None
                        ),
                        descender=(
                            float(raw_span["descender"])
                            if isinstance(raw_span.get("descender"), (int, float))
                            else None
                        ),
                        rendering_metadata_json=_canonical(
                            {
                                key: raw_span[key]
                                for key in (
                                    "flags",
                                    "color",
                                    "char_flags",
                                    "alpha",
                                    "ascender",
                                    "descender",
                                )
                                if key in raw_span
                            }
                        ),
                        characters=tuple(chars),
                        source_reference=_reference(
                            document_id,
                            page_number,
                            "span",
                            extraction_id,
                            block_index,
                            line_index,
                            span_index,
                        ),
                        text_representation=span_representation,
                    )
                )
            lines.append(
                RawLine(
                    bbox=_bbox(raw_line.get("bbox")),
                    writing_mode=(
                        raw_line.get("wmode") if isinstance(raw_line.get("wmode"), int) else None
                    ),
                    writing_direction=_point(raw_line.get("dir")),
                    spans=tuple(spans),
                    source_reference=_reference(
                        document_id, page_number, "line", extraction_id, block_index, line_index
                    ),
                )
            )
        text_blocks.append(
            RawTextBlock(
                bbox=_bbox(raw_block.get("bbox")),
                block_type=raw_block.get("type")
                if isinstance(raw_block.get("type"), int)
                else None,
                lines=tuple(lines),
                source_reference=_reference(
                    document_id, page_number, "text_block", extraction_id, block_index
                ),
            )
        )

    words: list[RawWord] = []
    for row_index, row in enumerate(word_rows):
        word_block_index: int | None = (
            int(row[5]) if len(row) > 5 and isinstance(row[5], int) else None
        )
        word_line_index: int | None = (
            int(row[6]) if len(row) > 6 and isinstance(row[6], int) else None
        )
        word_index: int = int(row[7]) if len(row) > 7 and isinstance(row[7], int) else row_index
        position = (
            (word_block_index, word_line_index, word_index)
            if word_block_index is not None and word_line_index is not None
            else (row_index,)
        )
        word_reference = _reference(document_id, page_number, "word", extraction_id, *position)
        word_representation = (
            _text_representation(row[4], None, word_reference)
            if len(row) > 4 and isinstance(row[4], str)
            else None
        )
        words.append(
            RawWord(
                text=row[4] if len(row) > 4 and isinstance(row[4], str) else None,
                raw_text=row[4] if len(row) > 4 and isinstance(row[4], str) else None,
                normalized_text=(
                    word_representation.normalized_text if word_representation else None
                ),
                display_text=(word_representation.display_text if word_representation else None),
                bbox=_bbox(row[:4]) if len(row) >= 4 else None,
                block_index=word_block_index,
                line_index=word_line_index,
                word_index=word_index,
                span_reference=_word_span_reference(
                    raw_blocks, row, document_id, page_number, extraction_id
                ),
                source_reference=word_reference,
                text_representation=word_representation,
            )
        )

    image_models = [
        item.model_copy(
            update={
                "source_reference": item.source_reference.model_copy(
                    update={"extraction_id": extraction_id},
                ),
                "rects": tuple(
                    occurrence.bbox
                    for occurrence in image_occurrences
                    if occurrence.xref == item.xref and occurrence.bbox is not None
                ),
            }
        )
        for item in image_rows
    ]
    image_resource_models = [
        item.model_copy(
            update={
                "source_reference": item.source_reference.model_copy(
                    update={"extraction_id": extraction_id},
                ),
            }
        )
        for item in image_resources
    ]
    resource_references_by_xref = {
        item.xref: item.source_reference for item in image_resource_models if item.xref is not None
    }
    image_occurrence_models = [
        item.model_copy(
            update={
                "source_reference": item.source_reference.model_copy(
                    update={"extraction_id": extraction_id},
                ),
                "resource_reference": resource_references_by_xref.get(item.xref),
            }
        )
        for item in image_occurrences
    ]

    drawing_models = tuple(
        RawDrawing(
            bbox=_bbox(row.get("rect")) if isinstance(row, Mapping) else None,
            drawing_type=(
                str(row.get("type")) if isinstance(row, Mapping) and row.get("type") else None
            ),
            color_json=_canonical(row.get("color")) if isinstance(row, Mapping) else None,
            fill_json=_canonical(row.get("fill")) if isinstance(row, Mapping) else None,
            line_width=(
                float(row["width"])
                if isinstance(row, Mapping) and isinstance(row.get("width"), (int, float))
                else None
            ),
            opacity=(
                float(row["opacity"])
                if isinstance(row, Mapping) and isinstance(row.get("opacity"), (int, float))
                else None
            ),
            fill_opacity=(
                float(row["fill_opacity"])
                if isinstance(row, Mapping) and isinstance(row.get("fill_opacity"), (int, float))
                else None
            ),
            close_path=(
                bool(row["closePath"])
                if isinstance(row, Mapping) and isinstance(row.get("closePath"), bool)
                else None
            ),
            items_json=_canonical(row.get("items", [])) if isinstance(row, Mapping) else "[]",
            metadata_json=_canonical(row),
            source_reference=_reference(document_id, page_number, "drawing", extraction_id, index),
        )
        for index, row in enumerate(drawing_rows)
    )
    spatial_partitions = _drawing_spatial_partitions(
        list(drawing_models),
        page_number,
        limits.max_drawings if limits is not None else None,
    )

    table_models = [
        item.model_copy(
            update={
                "source_reference": item.source_reference.model_copy(
                    update={"extraction_id": extraction_id},
                ),
                "cells": tuple(
                    cell.model_copy(
                        update={
                            "source_references": tuple(
                                reference.model_copy(update={"extraction_id": extraction_id})
                                for reference in cell.source_references
                            ),
                        }
                    )
                    for cell in item.cells
                ),
            }
        )
        for item in tables
    ]

    text_block_count = len(text_blocks)
    span_count = sum(len(line.spans) for block in text_blocks for line in block.lines)
    character_count = sum(
        len(span.characters)
        for block in text_blocks
        for line in block.lines
        for span in line.spans
    )
    all_coverages = (
        raw_coverage,
        dict_coverage,
        words_coverage,
        *image_coverages,
        drawing_coverage,
        link_coverage,
        annotation_coverage,
        widget_coverage,
        table_coverage,
    )
    failure_code_by_facet = {
        "rawdict": "TEXT_EXTRACTION_FAILED",
        "dict": "TEXT_EXTRACTION_FAILED",
        "words": "TEXT_EXTRACTION_FAILED",
        "image_extraction": "IMAGE_EXTRACTION_FAILED",
        "drawings": "DRAWING_EXTRACTION_FAILED",
        "tables": "TABLE_EXTRACTION_FAILED",
    }
    failures = tuple(
        ExtractionFailure(
            code=failure_code_by_facet.get(coverage.facet, "SERIALIZATION_FAILED"),
            stage="capture",
            message=coverage.detail or f"{coverage.facet} capture failed",
            page_number=page_number,
        )
        for coverage in all_coverages
        if coverage.status == CoverageStatus.FAILED
    )
    unsupported_count = sum(
        coverage.status == CoverageStatus.UNSUPPORTED for coverage in all_coverages
    )
    failed_count = sum(coverage.status == CoverageStatus.FAILED for coverage in all_coverages)
    inventory = ElementInventory(
        text_blocks=text_block_count,
        text_spans=span_count,
        characters=character_count,
        words=len(words),
        images=len(image_resource_models),
        image_occurrences=len(image_occurrence_models),
        drawings=len(drawing_models),
        tables=len(table_models),
        table_cells=sum(len(table.cells) for table in table_models),
        links=len(links),
        annotations=len(annotations),
        widgets=len(widgets),
        unsupported_elements=unsupported_count,
        failed_elements=failed_count
        + sum(
            cell.status == "extraction_failed" for table in table_models for cell in table.cells
        ),
        unsupported_facets=unsupported_count,
        failed_facets=failed_count,
    )

    limit_failures: list[ExtractionFailure] = []
    if isinstance(getattr(page, "_table_resource_failure", None), dict):
        limit_failures.append(
            ExtractionFailure(
                code="RESOURCE_LIMIT_EXCEEDED",
                stage="table_admission",
                message=json.dumps(page._table_resource_failure, sort_keys=True),
                page_number=page_number,
                recoverable=False,
            )
        )
    if isinstance(getattr(page, "_image_resource_failure", None), dict):
        limit_failures.append(
            ExtractionFailure(
                code="RESOURCE_LIMIT_EXCEEDED",
                stage="image_admission",
                message=json.dumps(page._image_resource_failure, sort_keys=True),
                page_number=page_number,
                recoverable=False,
            )
        )
    for resource in image_resource_models:
        if not resource.extraction_failure:
            continue
        try:
            payload = json.loads(resource.extraction_failure)
        except (TypeError, json.JSONDecodeError):
            continue
        if payload.get("code") == "RESOURCE_LIMIT_EXCEEDED":
            limit_failures.append(
                ExtractionFailure(
                    code="RESOURCE_LIMIT_EXCEEDED",
                    stage="image_admission",
                    message=json.dumps(payload, sort_keys=True),
                    page_number=page_number,
                    recoverable=False,
                )
            )
    observed_limits = {
        "max_text_characters": sum(
            len(char.text or "")
            for block in text_blocks
            for line in block.lines
            for span in line.spans
            for char in span.characters
        ),
        "max_images": len(image_resource_models),
        "max_image_bytes": sum(
            len(base64.b64decode(resource.image_bytes_base64))
            for resource in image_resource_models
            if resource.image_bytes_base64
        ),
        "max_drawings": len(drawing_models),
        "max_ocr_regions": 0,
    }
    for name, observed in observed_limits.items():
        configured = getattr(limits, name, None) if limits is not None else None
        if configured is not None and observed > configured:
            limit_failures.append(
                ExtractionFailure(
                    code="RESOURCE_LIMIT_EXCEEDED",
                    stage="capture",
                    message=json.dumps(limit_failure(name, configured, observed), sort_keys=True),
                    page_number=page_number,
                    recoverable=False,
                )
            )
    failures = failures + tuple(limit_failures)

    def _rebind(records: tuple[RawNativeObject, ...]) -> tuple[RawNativeObject, ...]:
        return tuple(
            item.model_copy(
                update={
                    "source_reference": item.source_reference.model_copy(
                        update={"extraction_id": extraction_id}
                    )
                }
            )
            for item in records
        )

    evidence = PageExtraction(
        coordinate_system=geometry.normalized_coordinate_system.name,
        provider_version=provider_version,
        engine_version=engine_version,
        document_id=document_id,
        page_number=page_number,
        geometry=geometry,
        extraction_id=extraction_id,
        text_blocks=tuple(text_blocks),
        words=tuple(words),
        images=tuple(image_models),
        image_resources=tuple(image_resource_models),
        image_occurrences=tuple(image_occurrence_models),
        drawings=drawing_models,
        spatial_partitions=spatial_partitions,
        tables=tuple(table_models),
        links=_rebind(links),
        annotations=_rebind(annotations),
        widgets=_rebind(widgets),
        transformations=tuple(
            transformation
            for block in text_blocks
            for line in block.lines
            for span in line.spans
            if span.text_representation is not None
            for transformation in span.text_representation.transformations
        ),
        coverage=(
            ExtractionCoverage(
                facet="page_geometry",
                status=(
                    CoverageStatus.OBSERVED
                    if geometry.width > 0 and geometry.height > 0
                    else CoverageStatus.FAILED
                ),
            ),
            *all_coverages,
        ),
        extraction_warnings=tuple(warnings),
        inventory=inventory,
        failures=failures,
        ocr_regions=tuple(
            OcrRegionOutcome.model_validate(item)
            for item in getattr(page, "_ocr_region_outcomes", [])
            if isinstance(item, dict)
        ),
    )
    return PageExtractionContext(
        evidence=evidence,
        dict_blocks_json=_canonical(_safe_text_blocks(dict_blocks)),
        words_json=_canonical(word_rows),
        math_depth_limit=(limits.max_math_depth if limits is not None else None),
        table_reconstruction_limits=(
            limits.table_reconstruction_limits() if limits is not None else None
        ),
    )


def _document_facet(
    document: object,
    attribute: str,
    method: str | None,
    facet: str,
    warnings: list[str],
) -> tuple[str, ExtractionCoverage]:
    try:
        value = (
            getattr(document, attribute, None) if method is None else getattr(document, method)()
        )
        return _canonical(value), ExtractionCoverage(
            facet=facet,
            status=CoverageStatus.OBSERVED if value else CoverageStatus.ABSENT,
        )
    except AttributeError:
        default = "{}" if facet in {"named_destinations", "optional_content"} else "[]"
        return default, ExtractionCoverage(
            facet=facet,
            status=CoverageStatus.UNSUPPORTED,
            detail=f"Document.{method or attribute} is unavailable",
        )
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"{facet} capture failed: {exc!r}")
        default = "{}" if facet in {"named_destinations", "optional_content"} else "[]"
        return default, ExtractionCoverage(
            facet=facet,
            status=CoverageStatus.FAILED,
            detail=type(exc).__name__,
        )


def capture_document(
    document: object,
    document_id: str,
    *,
    pages: Sequence[object] | None = None,
    limits: ExtractionLimits | None = None,
) -> DocumentExtraction:
    """Capture document declarations and optionally all page-native evidence."""
    warnings: list[str] = []
    try:
        import pymupdf

        version = getattr(pymupdf, "version", None)
        provider_version = (
            str(version[0])
            if isinstance(version, (tuple, list)) and version
            else str(version)
            if version
            else None
        )
        engine_version = str(getattr(pymupdf, "mupdf_version", "")) or None
    except Exception:  # noqa: BLE001
        provider_version = None
        engine_version = None

    native_document = cast("Any", document)
    try:
        page_count = int(native_document.page_count)
    except Exception as exc:  # noqa: BLE001
        page_count = 0
        warnings.append(f"page count capture failed: {exc!r}")

    metadata_json, metadata_coverage = _document_facet(
        document,
        "metadata",
        None,
        "metadata",
        warnings,
    )
    toc_json, toc_coverage = _document_facet(
        document,
        "get_toc",
        "get_toc",
        "table_of_contents",
        warnings,
    )
    embedded_files_json, embedded_coverage = _document_facet(
        document,
        "embfile_names",
        "embfile_names",
        "embedded_files",
        warnings,
    )
    named_destinations_json, destinations_coverage = _document_facet(
        document,
        "resolve_names",
        "resolve_names",
        "named_destinations",
        warnings,
    )
    optional_content_json, optional_content_coverage = _document_facet(
        document,
        "get_ocgs",
        "get_ocgs",
        "optional_content",
        warnings,
    )
    try:
        security = {
            "is_encrypted": native_document.is_encrypted,
            "permissions": native_document.permissions,
        }
        security_json = _canonical(security)
        security_coverage = ExtractionCoverage(facet="security", status=CoverageStatus.OBSERVED)
    except AttributeError:
        security_json = "{}"
        security_coverage = ExtractionCoverage(
            facet="security",
            status=CoverageStatus.UNSUPPORTED,
        )
    except Exception as exc:  # noqa: BLE001
        security_json = "{}"
        warnings.append(f"security capture failed: {exc!r}")
        security_coverage = ExtractionCoverage(
            facet="security",
            status=CoverageStatus.FAILED,
            detail=type(exc).__name__,
        )

    captured_pages: tuple[PageExtraction, ...] = ()
    page_coverage = ExtractionCoverage(facet="pages", status=CoverageStatus.ABSENT)
    page_failures: list[dict[str, object]] = []
    requested_pages = pages
    if (
        limits is not None
        and limits.max_pages is not None
        and requested_pages is not None
        and len(requested_pages) > limits.max_pages
    ):
        page_failures.append(
            limit_failure(
                "max_pages",
                limits.max_pages,
                len(requested_pages),
            )
        )
        requested_pages = []
    if requested_pages is None:
        try:
            requested_pages = [native_document[index] for index in range(page_count)]
        except Exception as exc:  # noqa: BLE001
            requested_pages = []
            warnings.append(f"page enumeration failed: {exc!r}")
            page_failures.append({"reason": type(exc).__name__})
    if requested_pages is not None:
        page_records: list[PageExtraction] = []
        source_pages: set[int] = set()
        for index, page in enumerate(requested_pages):
            raw_page_number = getattr(page, "number", None)
            if not isinstance(raw_page_number, int) or isinstance(raw_page_number, bool):
                page_failures.append(
                    {
                        "page_number": None,
                        "source_page_identity": "missing",
                        "reason": "explicit page has no source page number",
                    }
                )
                continue
            source_page_number = raw_page_number + 1
            if source_page_number < 1:
                page_failures.append(
                    {
                        "page_number": source_page_number,
                        "source_page_identity": "invalid",
                        "reason": "source page number must be positive",
                    }
                )
                continue
            if source_page_number in source_pages:
                page_failures.append(
                    {
                        "page_number": source_page_number,
                        "source_page_identity": "duplicate",
                        "reason": "duplicate source page identity in explicit subset",
                    }
                )
                continue
            source_pages.add(source_page_number)
            try:
                page_records.append(
                    capture_page(
                        cast("_Page", page),
                        document_id,
                        source_page_number,
                        limits=limits,
                    ).evidence,
                )
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"page {source_page_number} capture failed: {exc!r}")
                page_failures.append(
                    {
                        "page_number": source_page_number,
                        "reason": type(exc).__name__,
                    }
                )
        captured_pages = tuple(page_records)
        page_coverage = ExtractionCoverage(
            facet="pages",
            status=(
                CoverageStatus.OBSERVED
                if len(captured_pages) == page_count
                else CoverageStatus.PARTIAL
                if captured_pages
                else CoverageStatus.FAILED
                if page_count
                else CoverageStatus.OBSERVED
            ),
            detail=(
                f"{len(captured_pages)} of {page_count} pages captured"
                if len(captured_pages) != page_count
                else None
            ),
        )

    unique_resources: dict[tuple[str, str | int], RawImageResource] = {}
    for page in captured_pages:
        for resource in page.image_resources:
            key = (
                (
                    "xref",
                    resource.xref,
                )
                if resource.xref is not None
                else (
                    "reference",
                    resource.source_reference.stable_id,
                )
            )
            unique_resources.setdefault(key, resource)

    return DocumentExtraction(
        provider_version=provider_version,
        engine_version=engine_version,
        document_id=document_id,
        page_count=page_count,
        metadata_json=metadata_json,
        toc_json=toc_json,
        embedded_files_json=embedded_files_json,
        named_destinations_json=named_destinations_json,
        optional_content_json=optional_content_json,
        security_json=security_json,
        image_resources=tuple(unique_resources.values()),
        pages=captured_pages,
        page_failures_json=_canonical(page_failures),
        coverage=(
            metadata_coverage,
            toc_coverage,
            embedded_coverage,
            destinations_coverage,
            optional_content_coverage,
            security_coverage,
            page_coverage,
        ),
        extraction_warnings=tuple(warnings),
    )
