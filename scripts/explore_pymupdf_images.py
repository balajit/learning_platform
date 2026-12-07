#!/usr/bin/env python3
"""Explore PyMuPDF image, figure, and vector-drawing APIs.

Investigation utility for PD-13..PD-17. It captures direct observations and
separate API-derived projections; it does not classify semantic figures,
associate captions, or construct CanonicalDocument nodes.

Examples:
  uv run python scripts/explore_pymupdf_images.py docs/chatgpt/testdata --recursive
  uv run python scripts/explore_pymupdf_images.py docs/chatgpt/testdata/a2_p09.pdf --pages 1
  uv run python scripts/explore_pymupdf_images.py docs/chatgpt/testdata --profile focused --extract-assets

Image payloads are written as separate files only with --extract-assets. JSON
records their xrefs, hashes, dimensions, masks, placements, and extraction
outcomes. Page coordinates are retained as returned by each API; no implicit
rotation or component-orientation normalization is applied.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import inspect
import json
import platform
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf as fitz

FORMAT_NAME = "pymupdf-image-exploration"
FORMAT_VERSION = 1


def safe(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"type": "bytes", "length": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    try:
        return [safe(v) for v in value]
    except (TypeError, ValueError):
        return str(value)


def outcome(call) -> dict[str, Any]:
    try:
        return {"status": "AVAILABLE", "value": safe(call())}
    except AttributeError as exc:
        return {"status": "UNAVAILABLE", "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        return {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()}


def attr(obj: Any, name: str) -> dict[str, Any]:
    return outcome(lambda: getattr(obj, name))


def method_signature(obj: Any, name: str) -> dict[str, Any]:
    method = getattr(obj, name, None)
    if method is None:
        return {"status": "UNAVAILABLE"}
    try:
        return {"status": "AVAILABLE", "signature": str(inspect.signature(method))}
    except (TypeError, ValueError) as exc:
        return {"status": "SIGNATURE_UNAVAILABLE", "error": f"{type(exc).__name__}: {exc}"}


def parse_pages(value: str) -> list[int]:
    pages: list[int] = []
    try:
        for token in value.split(","):
            token = token.strip()
            if "-" in token:
                a, b = map(int, token.split("-", 1))
                if a < 1 or b < a:
                    raise ValueError(token)
                pages.extend(range(a - 1, b))
            else:
                n = int(token)
                if n < 1:
                    raise ValueError(token)
                pages.append(n - 1)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid one-based page selection: {value}") from exc
    return list(dict.fromkeys(pages))


def save_asset(data: bytes, path: Path) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"status": "SAVED", "path": str(path), "byte_length": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def extract_xref(document: fitz.Document, xref: int, smask: int, asset_dir: Path | None, stem: str) -> dict[str, Any]:
    """Probe extract_image and Pixmap reconstruction independently."""
    result: dict[str, Any] = {"xref": xref, "smask_xref": smask}
    extracted = outcome(lambda: document.extract_image(xref)) if xref > 0 else {"status": "NOT_APPLICABLE", "reason": "xref is zero (often inline or non-addressable image)"}
    if extracted["status"] == "AVAILABLE":
        info = extracted.pop("value")
        binary = info.pop("image", None)
        result["extract_image"] = {"status": "AVAILABLE", "metadata": safe(info)}
        if isinstance(binary, bytes):
            result["extract_image"]["payload"] = {
                "byte_length": len(binary), "sha256": hashlib.sha256(binary).hexdigest()
            }
            if asset_dir is not None:
                ext = str(info.get("ext") or "bin")
                result["extract_image"]["asset"] = save_asset(binary, asset_dir / f"{stem}.xref-{xref}.{ext}")
    else:
        result["extract_image"] = extracted

    if xref <= 0:
        result["pixmap"] = {"status": "NOT_APPLICABLE"}
        return result

    pixmap_result = outcome(lambda: fitz.Pixmap(document, xref))
    if pixmap_result["status"] != "AVAILABLE":
        result["pixmap"] = pixmap_result
        return result
    pix = pixmap_result.pop("value")
    # Recreate the Pixmap because safe() serializes extension objects rather
    # than returning them; actual native object is acquired in this block.
    try:
        pixmap = fitz.Pixmap(document, xref)
        result["pixmap"] = {
            "status": "AVAILABLE",
            "width": pixmap.width,
            "height": pixmap.height,
            "n": pixmap.n,
            "alpha": pixmap.alpha,
            "colorspace": str(pixmap.colorspace),
            "stride": pixmap.stride,
            "samples_length": len(pixmap.samples),
            "samples_sha256": hashlib.sha256(pixmap.samples).hexdigest(),
        }
        if asset_dir is not None:
            png = pixmap.tobytes("png")
            result["pixmap"]["asset"] = save_asset(png, asset_dir / f"{stem}.xref-{xref}.pixmap.png")
        if smask > 0:
            try:
                mask = fitz.Pixmap(document, smask)
                result["soft_mask"] = {
                    "status": "AVAILABLE", "xref": smask,
                    "width": mask.width, "height": mask.height, "n": mask.n,
                    "samples_length": len(mask.samples),
                    "samples_sha256": hashlib.sha256(mask.samples).hexdigest(),
                }
                if asset_dir is not None:
                    result["soft_mask"]["asset"] = save_asset(mask.tobytes("png"), asset_dir / f"{stem}.xref-{xref}.smask-{smask}.png")
                try:
                    combined = fitz.Pixmap(pixmap, mask)
                    result["masked_reconstruction"] = {
                        "status": "AVAILABLE", "width": combined.width,
                        "height": combined.height, "n": combined.n, "alpha": combined.alpha,
                    }
                    if asset_dir is not None:
                        result["masked_reconstruction"]["asset"] = save_asset(
                            combined.tobytes("png"), asset_dir / f"{stem}.xref-{xref}.with-smask.png"
                        )
                except Exception as exc:
                    result["masked_reconstruction"] = {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}
            except Exception as exc:
                result["soft_mask"] = {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        result["pixmap"] = {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()}
    return result


def capture_image_block(block: dict[str, Any], index: int, asset_dir: Path | None, stem: str) -> dict[str, Any]:
    image = block.get("image")
    result = {k: safe(v) for k, v in block.items() if k != "image"}
    if isinstance(image, bytes):
        result["payload"] = {"byte_length": len(image), "sha256": hashlib.sha256(image).hexdigest()}
        if asset_dir is not None:
            ext = str(block.get("ext") or "bin")
            result["asset"] = save_asset(image, asset_dir / f"{stem}.textdict-block-{index}.{ext}")
    else:
        result["payload"] = {"status": "UNAVAILABLE"}
    return result


def capture_page(document: fitz.Document, page: fitz.Page, profile: str, extract_assets: bool, output_dir: Path, pdf_stem: str) -> dict[str, Any]:
    page_stem = f"{pdf_stem}.page-{page.number + 1}"
    asset_dir = output_dir / f"{pdf_stem}.assets" if extract_assets else None
    result: dict[str, Any] = {
        "page_number_zero_based": page.number,
        "page_number_one_based": page.number + 1,
        "coordinate_context": {
            "page_rect": safe(page.rect), "mediabox": safe(page.mediabox),
            "cropbox": safe(page.cropbox), "rotation": page.rotation,
            "transformation_matrix": safe(page.transformation_matrix),
            "rotation_matrix": safe(page.rotation_matrix),
            "derotation_matrix": safe(page.derotation_matrix),
            "policy": "Native coordinates are preserved; page rotation and any component-local transform are not applied to source observations.",
        },
    }

    # Occurrence-oriented API: one record per displayed occurrence where xrefs
    # can be resolved. xref=0 is retained rather than discarded.
    image_info = outcome(lambda: page.get_image_info(xrefs=True))
    result["image_info_occurrences"] = image_info

    # Resource-oriented API: image resources referenced by the page, possibly
    # including resources not visibly painted. Do not equate with occurrences.
    images = outcome(lambda: page.get_images(full=True))
    result["image_resources"] = images
    resource_rows: list[dict[str, Any]] = []
    xrefs: dict[int, int] = {}
    if images["status"] == "AVAILABLE":
        for row in images["value"]:
            vals = list(row) if isinstance(row, (list, tuple)) else []
            record = {"raw": safe(row)}
            if vals:
                xref = int(vals[0])
                smask = int(vals[1]) if len(vals) > 1 and isinstance(vals[1], (int, float)) else 0
                record["xref"] = xref
                record["smask_xref"] = smask
                xrefs[xref] = smask
                record["xref_object"] = outcome(lambda xref=xref: document.xref_object(xref, compressed=False)) if xref > 0 else {"status": "NOT_APPLICABLE"}
                record["smask_key"] = outcome(lambda xref=xref: document.xref_get_key(xref, "SMask")) if xref > 0 else {"status": "NOT_APPLICABLE"}
                record["image_mask_key"] = outcome(lambda xref=xref: document.xref_get_key(xref, "ImageMask")) if xref > 0 else {"status": "NOT_APPLICABLE"}
                record["colorspace_key"] = outcome(lambda xref=xref: document.xref_get_key(xref, "ColorSpace")) if xref > 0 else {"status": "NOT_APPLICABLE"}
            resource_rows.append(record)
    result["image_resources_detailed"] = resource_rows

    # Explicit placements are per resource xref. transform=True preserves the
    # placement matrix returned by PyMuPDF alongside each rectangle.
    placements: list[dict[str, Any]] = []
    for xref in sorted(xrefs):
        placements.append({
            "xref": xref,
            "rectangles": outcome(lambda xref=xref: page.get_image_rects(xref, transform=False)),
            "rectangles_with_transform": outcome(lambda xref=xref: page.get_image_rects(xref, transform=True)),
        })
    result["image_placements_by_xref"] = placements

    # Text dictionary image blocks expose the image bytes and placement bbox;
    # retain a payload digest, not an unbounded base64 blob in the JSON record.
    textdict = outcome(lambda: page.get_text("dict", sort=False))
    if textdict["status"] == "AVAILABLE":
        blocks = textdict.pop("value").get("blocks", [])
        image_blocks = [b for b in blocks if b.get("type") == 1]
        result["text_dictionary_image_blocks"] = {
            "status": "AVAILABLE", "count": len(image_blocks),
            "blocks": [capture_image_block(b, i, asset_dir, page_stem) for i, b in enumerate(image_blocks)],
        }
    else:
        result["text_dictionary_image_blocks"] = textdict

    # Vector drawings are retained as independent page observations. The
    # summary makes visual/structural comparison possible without assigning
    # semantic meaning to a path, fill, stroke, or rectangle.
    drawings = outcome(lambda: page.get_drawings(extended=True))
    if drawings["status"] == "FAILED" or drawings["status"] == "UNAVAILABLE":
        drawings = outcome(lambda: page.get_drawings())
    result["drawings"] = drawings
    if drawings["status"] == "AVAILABLE":
        items = drawings["value"]
        result["drawing_summary"] = {
            "count": len(items),
            "items": [{
                "index": i, "type": d.get("type"), "rect": safe(d.get("rect")),
                "seqno": d.get("seqno"), "layer": d.get("layer"),
                "closePath": d.get("closePath"), "fill": safe(d.get("fill")),
                "color": safe(d.get("color")), "width": d.get("width"),
                "lineCap": safe(d.get("lineCap")), "lineJoin": d.get("lineJoin"),
                "dashes": d.get("dashes"), "even_odd": d.get("even_odd"),
                "item_count": len(d.get("items", [])),
                "items": safe(d.get("items", [])),
            } for i, d in enumerate(items)],
        }

    if profile == "full":
        result["bboxlog"] = outcome(lambda: page.get_bboxlog(layers=True))
        result["texttrace"] = outcome(lambda: page.get_texttrace())
        result["svg"] = outcome(lambda: page.get_svg_image(text_as_path=False))
        result["links"] = outcome(lambda: page.get_links())
        result["annotations"] = outcome(lambda: [
            {"xref": a.xref, "type": safe(a.type), "rect": safe(a.rect), "info": safe(a.info), "vertices": safe(a.vertices)}
            for a in (lambda: list(page.annots() or []))()
        ])

    # Decode each distinct nonzero image xref once, while retaining every
    # occurrence/placement separately above. This is not a figure detector.
    decoded = []
    for xref, smask in sorted(xrefs.items()):
        decoded.append(extract_xref(document, xref, smask, asset_dir, page_stem))
    result["decoded_image_resources"] = decoded

    # A direct page render is a visual reference, not a semantic extraction.
    if extract_assets:
        try:
            pix = page.get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False, annots=True)
            result["page_render"] = save_asset(pix.tobytes("png"), asset_dir / f"{page_stem}.render.png")
        except Exception as exc:
            result["page_render"] = {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}
    return result


def explore(pdf: Path, pages: list[int] | None, profile: str, extract_assets: bool, output_dir: Path, allow_other_version: bool) -> dict[str, Any]:
    with fitz.open(pdf) as document:
        version = str(getattr(fitz, "VersionBind", getattr(fitz, "pymupdf_version", "unknown")))
        if not version.startswith("2.2") and not allow_other_version:
            raise RuntimeError(f"This exploration targets PyMuPDF 2.2.x; active binding is {version!r}. Use --allow-other-version only for a non-qualification API smoke test.")
        selected = list(range(document.page_count)) if pages is None else pages
        invalid = [p + 1 for p in selected if p < 0 or p >= document.page_count]
        if invalid:
            raise ValueError(f"Pages {invalid} outside valid range 1-{document.page_count}")
        doc_api = ["extract_image", "xref_object", "xref_get_key", "xref_is_stream", "xref_stream", "get_page_images", "get_page_fonts"]
        page_api = ["get_images", "get_image_info", "get_image_rects", "get_text", "get_drawings", "get_bboxlog", "get_texttrace", "get_svg_image", "get_pixmap"]
        return {
            "format": FORMAT_NAME, "format_version": FORMAT_VERSION,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "source": {"path": str(pdf.resolve()), "name": pdf.name, "byte_length": pdf.stat().st_size,
                       "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), "page_count": document.page_count,
                       "metadata": safe(document.metadata)},
            "runtime": {"python": sys.version, "platform": platform.platform(),
                        "pymupdf_version": version,
                        "mupdf_version": getattr(fitz, "VersionFitz", getattr(fitz, "mupdf_version", None)),
                        "document_api_signatures": {n: method_signature(document, n) for n in doc_api},
                        "page_api_signatures": {n: method_signature(document[0], n) for n in page_api} if document.page_count else {},
                        "profile": profile},
            "capture_policy": {
                "direct_observations": ["get_images(full=True)", "get_image_info(xrefs=True)", "get_image_rects", "get_drawings", "page geometry"],
                "derived_projections": ["extract_image", "Pixmap decoding", "soft-mask reconstruction", "SVG page export", "page raster render"],
                "semantic_interpretation": False, "ocr": False, "caption_association": False,
                "figure_classification": False, "reading_order_reconstruction": False,
                "coordinates": "native page API coordinates; rotation matrices retained separately",
                "resource_vs_occurrence": "image resources and displayed occurrences are recorded separately",
                "mask_policy": "SMask and ImageMask dictionary evidence retained; Pixmap soft-mask composition attempted independently",
                "binary_policy": "payloads are not embedded in JSON; --extract-assets writes decoded payloads and renders as files",
            },
            "pages": [capture_page(document, document[p], profile, extract_assets, output_dir, pdf.stem) for p in selected],
        }


def pdf_inputs(path: Path, recursive: bool) -> list[Path]:
    if path.is_file():
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"Input is not a PDF: {path}")
        return [path]
    if not path.is_dir():
        raise FileNotFoundError(path)
    return sorted(p for p in path.glob("**/*.pdf" if recursive else "*.pdf") if p.is_file())


def main() -> int:
    parser = argparse.ArgumentParser(description="Explore PyMuPDF image and vector APIs for PD-13..PD-17")
    parser.add_argument("input", nargs="?", type=Path, default=Path("docs/chatgpt/testdata"), help="PDF file or directory (default: docs/chatgpt/testdata)")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/pymupdf-image-exploration-v1"))
    parser.add_argument("--profile", choices=("focused", "full"), default="focused")
    parser.add_argument("--pages", type=parse_pages, help="One-based page numbers/ranges, e.g. 1,3-5")
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--extract-assets", action="store_true", help="Write decoded images, mask reconstructions, and page renders beside JSON")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--allow-other-version", action="store_true", help="Permit a non-2.2 runtime for API smoke testing; output remains explicitly version-tagged")
    args = parser.parse_args()
    inputs = pdf_inputs(args.input, args.recursive)
    if not inputs:
        print(f"No PDF files found: {args.input}", file=sys.stderr)
        return 2
    args.output_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    for pdf in inputs:
        try:
            result = explore(pdf, args.pages, args.profile, args.extract_assets, args.output_dir, args.allow_other_version)
            out = args.output_dir / f"{pdf.stem}.{args.profile}.pymupdf-images.json"
            if out.exists() and not args.overwrite:
                raise FileExistsError(f"Refusing to overwrite {out}; pass --overwrite")
            out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            image_count = sum(len(p.get("decoded_image_resources", [])) for p in result["pages"])
            occurrence_count = sum(len(p.get("image_info_occurrences", {}).get("value") or []) for p in result["pages"] if p.get("image_info_occurrences", {}).get("status") == "AVAILABLE")
            drawing_count = sum(p.get("drawing_summary", {}).get("count", 0) for p in result["pages"])
            print(f"EXPORTED {pdf.name}: {len(result['pages'])} pages, {image_count} image resources, {occurrence_count} occurrences, {drawing_count} drawing paths -> {out}")
        except Exception as exc:
            failures += 1
            print(f"FAILED {pdf}: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 1 if failures else 0

if __name__ == "__main__":
    raise SystemExit(main())
