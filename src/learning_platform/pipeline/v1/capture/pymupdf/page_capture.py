"""Isolated, serializable page observations captured from a live PyMuPDF session."""

from __future__ import annotations

import base64
import hashlib
import math
import time
from collections.abc import Mapping, Sequence
from typing import Any

import pymupdf

from learning_platform.pipeline.v1.capture.pymupdf.table_capture import (
    TABLE_ATTEMPT_NAMES,
    capture_table_attempts,
)

from learning_platform.models.v1.document import (
    NativeObjectRecord,
    PageGeometry,
    SourceAddress,
    SpatialBounds,
)
from learning_platform.pipeline.v1.capture.contracts import (
    CapturedFacetOutcome,
    CapturePageOutcome,
    CaptureProfile,
    PageCaptureResult,
    PageWorkItem,
)
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    CapturedPage,
    CapturedTextBlock,
    CapturedTextSpan,
)


def _stable_address(document_id: str, page_number: int, element_type: str, *position: int) -> SourceAddress:
    native = tuple(position)
    suffix = ".".join(str(item) for item in native) if native else "root"
    return SourceAddress(
        provider="pymupdf",
        document_id=document_id,
        page_number=page_number,
        element_type=element_type,
        native_position=native,
        stable_id=f"pymupdf:{document_id}:{page_number}:{element_type}:{suffix}",
    )


def _finite_number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _box(value: Any) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    try:
        if all(hasattr(value, key) for key in ("x0", "y0", "x1", "y1")):
            raw_x0, raw_y0, raw_x1, raw_y1 = (
                getattr(value, key) for key in ("x0", "y0", "x1", "y1")
            )
        else:
            if len(value) != 4:
                return None
            raw_x0, raw_y0, raw_x1, raw_y1 = (value[index] for index in range(4))
    except (TypeError, ValueError, IndexError, KeyError):
        return None

    x0 = _finite_number(raw_x0)
    y0 = _finite_number(raw_y0)
    x1 = _finite_number(raw_x1)
    y1 = _finite_number(raw_y1)
    if x0 is None or y0 is None or x1 is None or y1 is None:
        return None
    if x1 < x0 or y1 < y0:
        return None
    return (x0, y0, x1, y1)


def _spatial_bounds(value: Any) -> SpatialBounds | None:
    box = _box(value)
    if box is None:
        return None
    return SpatialBounds(
        x0=box[0],
        y0=box[1],
        x1=box[2],
        y1=box[3],
        coordinate_space="mupdf-top-left-y-down-unrotated",
    )


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, bytes):
        return {"sha256": hashlib.sha256(value).hexdigest(), "byte_size": len(value)}
    # PyMuPDF Point/Quad values are iterable in some releases but not registered
    # as Sequence in all supported versions. Preserve their coordinates explicitly
    # so nested drawing primitives remain geometrically usable after JSON archiving.
    if all(hasattr(value, key) for key in ("x", "y")):
        return [_json_safe(getattr(value, "x")), _json_safe(getattr(value, "y"))]
    quad_names = ("ul", "ur", "ll", "lr")
    if all(hasattr(value, key) for key in quad_names):
        return [_json_safe(getattr(value, key)) for key in quad_names]
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_json_safe(item) for item in value]
    box = _box(value)
    if box is not None:
        return list(box)
    if hasattr(value, "__iter__"):
        try:
            return [_json_safe(item) for item in value]
        except TypeError:
            pass
    return {"unavailable_type": type(value).__name__}


def _native_record(
    *, document_id: str, page_number: int, kind: str, position: tuple[int, ...],
    payload: dict[str, Any], bounds: Any = None,
) -> NativeObjectRecord:
    return NativeObjectRecord(
        kind=kind,
        page_number=page_number,
        source_address=_stable_address(document_id, page_number, kind, *position),
        bounds=_spatial_bounds(bounds),
        payload=payload,
    )


def _asset_record(payload: bytes, media_type: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
    digest = hashlib.sha256(payload).hexdigest()
    return (
        {"sha256": digest, "media_type": media_type, "byte_size": len(payload)},
        {
            "sha256": digest,
            "media_type": media_type,
            "byte_size": len(payload),
            "base64": base64.b64encode(payload).decode("ascii"),
        },
    )


class PyMuPDFPageCaptureWorker:
    """Capture one page and return only Pydantic/JSON-compatible observations."""

    def capture_page(self, document: Any, work_item: PageWorkItem, profile: CaptureProfile) -> PageCaptureResult:
        page_number = work_item.page_number
        document_id = f"sha256:{work_item.source_sha256}"
        facets: list[CapturedFacetOutcome] = []
        failures: list[dict[str, Any]] = []
        native_objects: list[NativeObjectRecord] = []
        source_elements: list[SourceAddress] = []
        assets: dict[str, dict[str, Any]] = {}
        asset_payloads: dict[str, dict[str, Any]] = {}
        image_bytes_total = 0
        raw_observations: dict[str, Any] = {}
        text_blocks: list[CapturedTextBlock] = []
        blocks: list[Any] = []
        image_resources: list[Any] = []
        image_occurrence_index = 0
        page_started = time.monotonic()
        image_only_text_unavailable = False

        def store_image_asset(
            image_bytes: bytes, media_type: str | None, width_value: Any = None, height_value: Any = None
        ) -> str | None:
            nonlocal image_bytes_total
            width_number = _finite_number(width_value)
            height_number = _finite_number(height_value)
            width = int(width_number) if width_number is not None and width_number >= 0 else None
            height = int(height_number) if height_number is not None and height_number >= 0 else None
            if width is not None and width > profile.limits.max_image_width:
                failures.append({"facet": "images", "error": "image_width_limit_exceeded", "width": width})
                return None
            if height is not None and height > profile.limits.max_image_height:
                failures.append({"facet": "images", "error": "image_height_limit_exceeded", "height": height})
                return None
            if width is not None and height is not None and width * height > profile.limits.max_image_pixels:
                failures.append({"facet": "images", "error": "image_pixel_limit_exceeded", "pixels": width * height})
                return None
            digest = hashlib.sha256(image_bytes).hexdigest()
            if digest in assets:
                return digest
            if image_bytes_total + len(image_bytes) > profile.limits.max_image_bytes:
                failures.append({
                    "facet": "images",
                    "error": "image_byte_limit_exceeded",
                    "configured": profile.limits.max_image_bytes,
                    "observed": image_bytes_total + len(image_bytes),
                })
                return None
            reference, payload = _asset_record(image_bytes, media_type)
            image_bytes_total += len(image_bytes)
            assets[digest] = reference
            asset_payloads[digest] = payload
            return digest

        try:
            page = document.load_page(work_item.page_index)
            crop_box = _box(getattr(page, "cropbox", None))
            media_box = _box(getattr(page, "mediabox", None))
            page_rect = _box(getattr(page, "rect", None))
            width = (crop_box[2] - crop_box[0]) if crop_box else (
                page_rect[2] - page_rect[0] if page_rect else 0.0
            )
            height = (crop_box[3] - crop_box[1]) if crop_box else (
                page_rect[3] - page_rect[1] if page_rect else 0.0
            )
            rotation = int(getattr(page, "rotation", 0) or 0) % 360
            if width <= 0 or height <= 0:
                raise ValueError("page geometry is unavailable or non-positive")
            geometry = PageGeometry(
                width=width,
                height=height,
                rotation=rotation,
                coordinate_space="mupdf-top-left-y-down-unrotated",
            )
            page_address = _stable_address(document_id, page_number, "page")
            facets.append(CapturedFacetOutcome(facet="geometry", status="observed"))
            raw_observations["geometry"] = {
                "page_rect_displayed": page_rect,
                "page_rect_coordinate_space": "mupdf-top-left-y-down-displayed",
                "media_box_pdf": media_box,
                "media_box_coordinate_space": "pdf-bottom-left-y-up",
                "crop_box_pdf": crop_box,
                "crop_box_coordinate_space": "pdf-bottom-left-y-up",
                "rotation_degrees": rotation,
                "text_coordinate_space": "mupdf-top-left-y-down-unrotated",
            }

            flags = 0
            for flag_name in profile.text_flags:
                flags |= int(getattr(pymupdf, flag_name))
            try:
                raw_text = page.get_text("rawdict", flags=flags, sort=profile.sort_text)
                blocks = raw_text.get("blocks", []) if isinstance(raw_text, Mapping) else []
                for block_index, block in enumerate(blocks):
                    if not isinstance(block, Mapping) or block.get("type", 0) != 0:
                        continue
                    block_address = _stable_address(document_id, page_number, "text_block", block_index)
                    source_elements.append(block_address)
                    spans: list[CapturedTextSpan] = []
                    line_geometry: list[dict[str, Any]] = []
                    for line_index, line in enumerate(block.get("lines", []) or []):
                        line_geometry.append({
                            "line_index": line_index,
                            "bounds": _json_safe(line.get("bbox")),
                            "direction": _json_safe(line.get("dir")),
                            "writing_mode": line.get("wmode"),
                        })
                        for span_index, span in enumerate(line.get("spans", []) or []):
                            chars = span.get("chars", []) or []
                            text = str(span.get("text") or "".join(
                                str(character.get("c") or "")
                                for character in chars if isinstance(character, Mapping)
                            ))
                            span_address = _stable_address(
                                document_id, page_number, "text_span",
                                block_index, line_index, span_index,
                            )
                            source_elements.append(span_address)
                            style = {
                                key: _json_safe(value)
                                for key, value in span.items()
                                if key not in {"text", "chars", "bbox"}
                            }
                            spans.append(CapturedTextSpan(
                                source_address=span_address,
                                text=text,
                                bounds=_box(span.get("bbox")),
                                coordinate_space="mupdf-top-left-y-down-unrotated",
                                style=style,
                            ))
                    text_blocks.append(CapturedTextBlock(
                        source_address=block_address,
                        bounds=_box(block.get("bbox")),
                        coordinate_space="mupdf-top-left-y-down-unrotated",
                        spans=spans,
                        line_geometry=line_geometry,
                        native_block_type=int(block.get("type", 0)),
                    ))
                text_bytes = sum(
                    len(span.text.encode("utf-8"))
                    for block in text_blocks for span in block.spans
                )
                if text_bytes > profile.limits.max_text_bytes:
                    source_elements.clear()
                    text_blocks.clear()
                    failures.append({
                        "facet": "text",
                        "error": "text_byte_limit_exceeded",
                        "configured": profile.limits.max_text_bytes,
                        "observed": text_bytes,
                    })
                    facets.append(CapturedFacetOutcome(
                        facet="text",
                        status="partial",
                        detail="page text exceeded the configured byte budget",
                    ))
                else:
                    raw_observations["text_rawdict"] = _json_safe(raw_text)
                    facets.append(CapturedFacetOutcome(
                        facet="text",
                        status="observed" if text_blocks else "checked_absent",
                    ))
            except Exception as exc:
                facets.append(CapturedFacetOutcome(
                    facet="text", status="capture_failed", detail=type(exc).__name__
                ))
                failures.append({"facet": "text", "error": type(exc).__name__, "message": str(exc)})

            try:
                image_resources = list(page.get_images(full=True) or [])
                for resource_index, resource in enumerate(image_resources):
                    xref = int(resource[0])
                    asset_digest: str | None = ""
                    try:
                        extracted = document.extract_image(xref)
                        image_bytes = extracted.get("image")
                        if isinstance(image_bytes, bytes):
                            asset_digest = store_image_asset(
                                image_bytes,
                                f"image/{str(extracted.get('ext') or 'bin').lower()}",
                                extracted.get("width"),
                                extracted.get("height"),
                            ) or ""
                    except Exception as exc:
                        failures.append({
                            "facet": "images", "resource_xref": xref, "error": type(exc).__name__
                        })
                    native_objects.append(_native_record(
                        document_id=document_id,
                        page_number=page_number,
                        kind="image_resource",
                        position=(resource_index,),
                        payload={
                            "xref": xref,
                            "resource": _json_safe(resource),
                            "asset_sha256": asset_digest or None,
                        },
                    ))
                for block_index, block in enumerate(blocks):
                    if isinstance(block, Mapping) and block.get("type") == 1:
                        image_bytes = block.get("image")
                        occurrence_asset_digest: str | None = None
                        if isinstance(image_bytes, bytes):
                            occurrence_asset_digest = store_image_asset(
                                image_bytes,
                                f"image/{str(block.get('ext') or 'bin').lower()}",
                                block.get("width"),
                                block.get("height"),
                            )
                        native_objects.append(_native_record(
                            document_id=document_id,
                            page_number=page_number,
                            kind="image_occurrence",
                            position=(image_occurrence_index,),
                            payload={
                                "block_index": block_index,
                                "asset_sha256": occurrence_asset_digest,
                                "width": block.get("width"),
                                "height": block.get("height"),
                                "transform": _json_safe(block.get("transform")),
                            },
                            bounds=block.get("bbox"),
                        ))
                        image_occurrence_index += 1
                image_capture_incomplete = any(
                    failure.get("facet") == "images" for failure in failures
                )
                image_evidence_present = bool(image_resources or image_occurrence_index)
                facets.append(CapturedFacetOutcome(
                    facet="images",
                    status="partial" if image_capture_incomplete else (
                        "observed" if image_evidence_present else "checked_absent"
                    ),
                    detail=(
                        "one or more image resources or payloads could not be fully captured"
                        if image_capture_incomplete else None
                    ),
                ))
                if not text_blocks and image_evidence_present:
                    for facet_index, facet_outcome in enumerate(facets):
                        if (
                            facet_outcome.facet == "text"
                            and facet_outcome.status == "checked_absent"
                        ):
                            image_only_text_unavailable = True
                            facets[facet_index] = CapturedFacetOutcome(
                                facet="text",
                                status="unavailable",
                                detail="image evidence is present but native text is absent; OCR is out of scope",
                            )
            except Exception as exc:
                facets.append(CapturedFacetOutcome(
                    facet="images", status="capture_failed", detail=type(exc).__name__
                ))
                failures.append({"facet": "images", "error": type(exc).__name__, "message": str(exc)})

            try:
                drawings = list(page.get_drawings(extended=True) or [])
                limit = profile.limits.max_drawings_per_page
                for index, drawing in enumerate(drawings[:limit]):
                    payload = _json_safe(drawing)
                    native_objects.append(_native_record(
                        document_id=document_id,
                        page_number=page_number,
                        kind="drawing",
                        position=(index,),
                        payload=payload if isinstance(payload, dict) else {"value": payload},
                        bounds=(
                            drawing.get("rect")
                            if drawing.get("rect") is not None
                            else drawing.get("scissor")
                        ) if isinstance(drawing, Mapping) else None,
                    ))
                status = "partial" if len(drawings) > limit else (
                    "observed" if drawings else "checked_absent"
                )
                facets.append(CapturedFacetOutcome(facet="drawings", status=status))
                if len(drawings) > limit:
                    failures.append({
                        "facet": "drawings",
                        "error": "resource_limit_exceeded",
                        "observed": len(drawings),
                        "limit": limit,
                    })
            except Exception as exc:
                facets.append(CapturedFacetOutcome(
                    facet="drawings", status="capture_failed", detail=type(exc).__name__
                ))
                failures.append({"facet": "drawings", "error": type(exc).__name__, "message": str(exc)})

            for facet_name, method_name, kind in (
                ("links", "get_links", "link"),
                ("annotations", "annots", "annotation"),
                ("widgets", "widgets", "widget"),
            ):
                method = getattr(page, method_name, None)
                if not callable(method):
                    facets.append(CapturedFacetOutcome(facet=facet_name, status="unsupported"))
                    continue
                try:
                    values = list((method(layers=True) if facet_name == "bboxlog" else method()) or [])
                    for index, value in enumerate(values):
                        if isinstance(value, Mapping):
                            record = {
                                str(name): _json_safe(field_value)
                                for name, field_value in value.items()
                            }
                        else:
                            record = {
                                name: _json_safe(getattr(value, name))
                                for name in (
                                    "type", "xref", "rect", "info", "vertices", "colors",
                                    "opacity", "flags", "field_name", "field_value",
                                    "field_type", "field_flags",
                                )
                                if hasattr(value, name)
                            }
                        native_objects.append(_native_record(
                            document_id=document_id,
                            page_number=page_number,
                            kind=kind,
                            position=(index,),
                            payload=record,
                            bounds=record.get("rect", record.get("from")),
                        ))
                    facets.append(CapturedFacetOutcome(
                        facet=facet_name, status="observed" if values else "checked_absent"
                    ))
                except Exception as exc:
                    facets.append(CapturedFacetOutcome(
                        facet=facet_name, status="capture_failed", detail=type(exc).__name__
                    ))
                    failures.append({
                        "facet": facet_name,
                        "error": type(exc).__name__,
                        "message": str(exc),
                    })

            for facet_name, method_name in (
                ("texttrace", "get_texttrace"),
                ("bboxlog", "get_bboxlog"),
            ):
                method = getattr(page, method_name, None)
                if not callable(method):
                    facets.append(CapturedFacetOutcome(facet=facet_name, status="unsupported"))
                    continue
                try:
                    values = list(method() or [])
                    raw_observations[facet_name] = _json_safe(values)
                    facets.append(CapturedFacetOutcome(
                        facet=facet_name, status="observed" if values else "checked_absent"
                    ))
                except Exception as exc:
                    facets.append(CapturedFacetOutcome(
                        facet=facet_name, status="capture_failed", detail=type(exc).__name__
                    ))
                    failures.append({
                        "facet": facet_name,
                        "error": type(exc).__name__,
                        "message": str(exc),
                    })

            if "tables" in (*profile.required_facets, *profile.optional_facets):
                try:
                    table_evidence = capture_table_attempts(
                        page,
                        pymupdf_version=str(
                            getattr(pymupdf, "VersionBind", getattr(pymupdf, "__version__", "unknown"))
                        ),
                        mupdf_version=str(getattr(pymupdf, "VersionFitz", "unknown")),
                        attempt_names=profile.table_attempts or TABLE_ATTEMPT_NAMES,
                    )
                    raw_observations["tables"] = table_evidence
                    facets.append(CapturedFacetOutcome(
                        facet="tables",
                        status=table_evidence["status"],
                        detail=(
                            "one or more native table attempts failed"
                            if table_evidence["status"] == "partial" else None
                        ),
                    ))
                    if table_evidence["status"] in {"partial", "capture_failed"}:
                        failures.append({
                            "facet": "tables",
                            "error": "table_attempt_capture_incomplete",
                            "failed_attempts": [
                                item["attempt_id"] for item in table_evidence["attempts"]
                                if item["status"] == "failed"
                            ],
                        })
                except Exception as exc:
                    raw_observations["tables"] = {
                        "schema_version": "1",
                        "status": "capture_failed",
                        "attempt_count": 0,
                        "attempts": [],
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                    facets.append(CapturedFacetOutcome(
                        facet="tables", status="capture_failed", detail=type(exc).__name__
                    ))
                    failures.append({
                        "facet": "tables",
                        "error": type(exc).__name__,
                        "message": str(exc),
                    })

            for observation in native_objects:
                source_elements.append(observation.source_address)

            captured_page = CapturedPage(
                page_number=page_number,
                geometry=geometry,
                source_address=page_address,
                source_elements=source_elements,
                text_blocks=text_blocks,
                native_objects=native_objects,
                outcome="captured",
            )
            raw_observations["asset_references"] = list(assets.values())
            raw_observations["asset_payloads"] = list(asset_payloads.values())
            raw_observations["provider_api_calls"] = list(profile.api_calls)
            raw_observations["facets"] = [item.model_dump(mode="json") for item in facets]

            required_failed = {
                item.facet for item in facets
                if item.status in {"capture_failed", "unavailable", "unsupported", "partial"}
            } & set(profile.required_facets)
            if image_only_text_unavailable:
                # An image-only page is a valid captured source page. Its text
                # facet remains explicitly unavailable because OCR is excluded.
                required_failed.discard("text")
            elapsed = time.monotonic() - page_started
            if elapsed > profile.limits.max_page_seconds:
                failures.append({
                    "facet": "page",
                    "error": "page_time_limit_exceeded",
                    "configured_seconds": profile.limits.max_page_seconds,
                    "observed_seconds": elapsed,
                })
                required_failed.add("page_time_budget")
            if required_failed:
                # Preserve independently successful native observations even though
                # this page is ineligible for baseline mapping.
                raw_observations["native_objects"] = [
                    item.model_dump(mode="json") for item in native_objects
                ]
                return PageCaptureResult(
                    work_item=work_item,
                    outcome=CapturePageOutcome(
                        page_index=work_item.page_index,
                        status="failed",
                        reason=f"required capture facets failed: {', '.join(sorted(required_failed))}",
                    ),
                    raw_observations=raw_observations,
                    facets=tuple(facets),
                    asset_digests=tuple(sorted(assets)),
                    failures=tuple(failures),
                )

            return PageCaptureResult(
                work_item=work_item,
                outcome=CapturePageOutcome(
                    page_index=work_item.page_index,
                    status="captured",
                    extraction_id=work_item.work_id,
                ),
                mapper_page=captured_page.model_dump(mode="json"),
                raw_observations=raw_observations,
                facets=tuple(facets),
                asset_digests=tuple(sorted(assets)),
                failures=tuple(failures),
            )
        except Exception as exc:
            # A later provider failure must not discard native records already captured.
            raw_observations["native_objects"] = [
                item.model_dump(mode="json") for item in native_objects
            ]
            return PageCaptureResult(
                work_item=work_item,
                outcome=CapturePageOutcome(
                    page_index=work_item.page_index,
                    status="failed",
                    reason=f"{type(exc).__name__}: {exc}",
                ),
                raw_observations=raw_observations,
                facets=tuple(facets),
                asset_digests=tuple(sorted(assets)),
                failures=tuple([*failures, {"error": type(exc).__name__, "message": str(exc)}]),
            )
