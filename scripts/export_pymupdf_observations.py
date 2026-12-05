#!/usr/bin/env python3
"""
Export direct PyMuPDF observations for every PDF in a directory.

Output:
    <filename>.pdf.pymupdf

This is a source-observation export, NOT a CanonicalDocument conversion.

The export retains native PyMuPDF text structures, geometry, drawing
descriptions, image references/metadata, links, annotations and bounding-box
logs. It does not perform OCR, semantic interpretation, reading-order repair,
normalization, or learning_platform pipeline processing.

Image binary streams are NOT embedded. Image references and metadata are
captured; embedding image payloads is intentionally left out of this baseline.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz


FORMAT_NAME = "pymupdf-source-observations"
FORMAT_VERSION = 1


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_safe(value: Any) -> Any:
    """Convert PyMuPDF extension values into loss-minimizing JSON values."""
    if isinstance(value, bytes):
        return {
            "__type__": "bytes",
            "encoding": "base64",
            "data": base64.b64encode(value).decode("ascii"),
            "byte_length": len(value),
            "sha256": hashlib.sha256(value).hexdigest(),
        }

    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}

    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    # PyMuPDF geometry types (Rect, Point, Matrix, Quad, etc.) are iterable.
    try:
        return [json_safe(item) for item in value]
    except (TypeError, ValueError):
        return str(value)


def capture_optional(
    obj: Any,
    method_name: str,
    errors: list[dict[str, str]],
    **kwargs: Any,
) -> Any:
    """Capture an observation; record unsupported APIs and runtime errors."""
    method = getattr(obj, method_name, None)

    if method is None:
        errors.append({
            "method": method_name,
            "error": "Method not available in this PyMuPDF version",
        })
        return None

    try:
        return json_safe(method(**kwargs))
    except Exception as exc:
        errors.append({
            "method": method_name,
            "error": f"{type(exc).__name__}: {exc}",
        })
        return None


def capture_page(document: fitz.Document, page: fitz.Page) -> dict[str, Any]:
    errors: list[dict[str, str]] = []

    observations = {
        "page_number_zero_based": page.number,
        "page_number_one_based": page.number + 1,
        "geometry": {
            "rect": json_safe(page.rect),
            "mediabox": json_safe(page.mediabox),
            "cropbox": json_safe(page.cropbox),
            "rotation": page.rotation,
            "transformation_matrix": json_safe(page.transformation_matrix),
            "rotation_matrix": json_safe(page.rotation_matrix),
            "derotation_matrix": json_safe(page.derotation_matrix),
        },
        "text": {
            # sort=False retains the order returned by MuPDF without asking
            # PyMuPDF to apply its additional positional sorting.
            "rawdict": capture_optional(
                page, "get_text", errors, option="rawdict", sort=False
            ),
            "dict": capture_optional(
                page, "get_text", errors, option="dict", sort=False
            ),
            "words": capture_optional(
                page, "get_text", errors, option="words", sort=False
            ),
            "blocks": capture_optional(
                page, "get_text", errors, option="blocks", sort=False
            ),
            "texttrace": capture_optional(page, "get_texttrace", errors),
        },
        "drawings": capture_optional(page, "get_drawings", errors),
        "images": {
            "image_references": capture_optional(
                page, "get_images", errors, full=True
            ),
            "image_info": capture_optional(
                page, "get_image_info", errors, xrefs=True
            ),
        },
        # Fonts are exposed by Document.get_page_fonts(), not Page.
        "fonts": capture_optional(
            document, "get_page_fonts", errors, pno=page.number, full=True
        ),
        "links": capture_optional(page, "get_links", errors),
        "annotations": [],
        "bboxlog": capture_optional(page, "get_bboxlog", errors),
        "capture_errors": errors,
    }

    try:
        annotations = []
        annotation = page.first_annot

        while annotation is not None:
            annotations.append({
                "xref": annotation.xref,
                "type": json_safe(annotation.type),
                "info": json_safe(annotation.info),
                "rect": json_safe(annotation.rect),
                "vertices": json_safe(annotation.vertices),
                "colors": json_safe(annotation.colors),
                "opacity": annotation.opacity,
                "flags": annotation.flags,
            })
            annotation = annotation.next

        observations["annotations"] = annotations
    except Exception as exc:
        observations["capture_errors"].append({
            "method": "annotations",
            "error": f"{type(exc).__name__}: {exc}",
        })

    return observations


def export_pdf(pdf_path: Path, output_path: Path) -> None:
    source_hash = sha256_file(pdf_path)
    document_errors: list[dict[str, str]] = []

    with fitz.open(pdf_path) as document:
        payload = {
            "format": FORMAT_NAME,
            "format_version": FORMAT_VERSION,
            "source": {
                "filename": pdf_path.name,
                "sha256": source_hash,
                "byte_length": pdf_path.stat().st_size,
            },
            "capture": {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "python_version": platform.python_version(),
                "pymupdf_version": fitz.VersionBind,
                "mupdf_version": fitz.VersionFitz,
                "platform": platform.platform(),
            },
            "document": {
                "metadata": json_safe(document.metadata),
                "page_count": document.page_count,
                "is_pdf": document.is_pdf,
                "is_encrypted": document.is_encrypted,
                "permissions": document.permissions,
                "needs_pass": document.needs_pass,
                "is_repaired": document.is_repaired,
                "is_reflowable": document.is_reflowable,
                "version_count": document.version_count,
                "page_labels": capture_optional(
                    document, "get_page_labels", document_errors
                ),
                "toc": capture_optional(
                    document, "get_toc", document_errors, simple=False
                ),
                "embedded_files": capture_optional(
                    document, "embfile_names", document_errors
                ),
            },
            "extraction_policy": {
                "semantic_interpretation": False,
                "ocr": False,
                "reading_order_reconstruction": False,
                "text_normalization": False,
                "canonical_document_conversion": False,
                "image_binary_payloads": "not embedded",
                "notes": [
                    "These are direct PyMuPDF observations.",
                    "Text extraction uses sort=False.",
                    "Native coordinates and character boundaries are retained.",
                    "Image references and metadata are captured, not image streams.",
                    "No learning_platform processing has been applied.",
                    "Capture errors are recorded and must be reviewed.",
                ],
            },
            "pages": [
                capture_page(document, page)
                for page in document
            ],
            "document_capture_errors": document_errors,
        }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as stream:
        json.dump(
            payload,
            stream,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
        stream.write("\n")

    print(
        f"EXPORTED {pdf_path.name} -> {output_path.name} "
        f"({output_path.stat().st_size:,} bytes)"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export direct PyMuPDF source observations."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path("docs/chatgpt/testdata"),
        help="Directory containing source PDFs.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory. Defaults to input directory.",
    )
    args = parser.parse_args()

    input_dir = args.input_dir.resolve()
    output_dir = args.output_dir.resolve() if args.output_dir else input_dir

    if not input_dir.is_dir():
        print(f"ERROR: Input directory not found: {input_dir}")
        return 1

    pdf_files = sorted(input_dir.glob("*.pdf"))
    if not pdf_files:
        print(f"ERROR: No PDF files found in {input_dir}")
        return 1

    print(f"PyMuPDF version: {fitz.VersionBind}")
    print(f"MuPDF version: {fitz.VersionFitz}")
    print(f"Input directory: {input_dir}")
    print(f"Output directory: {output_dir}")
    print(f"PDF files found: {len(pdf_files)}")

    failures = []
    for pdf_path in pdf_files:
        output_path = output_dir / f"{pdf_path.name}.pymupdf"
        try:
            export_pdf(pdf_path, output_path)
        except Exception as exc:
            failures.append({
                "file": pdf_path.name,
                "error": f"{type(exc).__name__}: {exc}",
            })
            print(f"FAILED {pdf_path.name}: {exc}", file=sys.stderr)

    print()
    print(f"Completed: {len(pdf_files) - len(failures)}")
    print(f"Failed: {len(failures)}")

    if failures:
        print(json.dumps(failures, indent=2))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
