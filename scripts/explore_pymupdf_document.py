#!/usr/bin/env python3
"""Capture whole-document PyMuPDF observations for spatial/order exploration.

This is an investigation tool, not a mapper or reading-order implementation.
It records provider observations and API-derived views separately. It does not
construct CanonicalDocument elements, infer semantic roles, or decide order.

Examples:
  uv run python scripts/explore_pymupdf_document.py docs/chatgpt/testdata --recursive
  uv run python scripts/explore_pymupdf_document.py sample.pdf
  uv run python scripts/explore_pymupdf_document.py sample.pdf --profile full --render-pages

JSON contains text and structural metadata but never embeds binary payloads.
Binary values are represented by byte length and SHA-256. Page renders are
optional and written separately for visual comparison.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import platform
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pymupdf as fitz

FORMAT_NAME = "pymupdf-document-exploration"
FORMAT_VERSION = 1


def safe(value: Any, *, depth: int = 0) -> Any:
    """Convert PyMuPDF values to bounded JSON-compatible evidence."""
    if depth > 30:
        return {"status": "DEPTH_LIMIT"}
    if isinstance(value, bytes):
        return {
            "type": "bytes",
            "length": len(value),
            "sha256": hashlib.sha256(value).hexdigest(),
        }
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(k): safe(v, depth=depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(v, depth=depth + 1) for v in value]
    # PyMuPDF geometry and other sequence-like wrappers.
    try:
        return [safe(v, depth=depth + 1) for v in value]
    except (TypeError, ValueError, RuntimeError):
        return str(value)


def probe(call: Callable[[], Any]) -> dict[str, Any]:
    try:
        return {"status": "AVAILABLE", "value": safe(call())}
    except AttributeError as exc:
        return {"status": "UNAVAILABLE", "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        return {
            "status": "FAILED",
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
        }


def signature(obj: Any, name: str) -> dict[str, Any]:
    method = getattr(obj, name, None)
    if method is None:
        return {"status": "UNAVAILABLE"}
    try:
        return {"status": "AVAILABLE", "signature": str(inspect.signature(method))}
    except (TypeError, ValueError) as exc:
        return {"status": "SIGNATURE_UNAVAILABLE", "error": str(exc)}


def public_api(obj: Any) -> dict[str, Any]:
    """Record exposed public callable/property names for this runtime."""
    result: dict[str, Any] = {}
    for name in sorted(n for n in dir(obj) if not n.startswith("_")):
        try:
            member = getattr(obj, name)
            if callable(member):
                result[name] = signature(obj, name)
            elif isinstance(member, (str, int, float, bool, type(None), bytes, dict, list, tuple)):
                result[name] = {"status": "PROPERTY", "value": safe(member)}
            else:
                # Avoid recursively walking linked PyMuPDF objects such as
                # Page.parent -> Document -> pages -> Page.
                result[name] = {"status": "PROPERTY", "type": type(member).__name__}
        except Exception as exc:
            result[name] = {"status": "ACCESS_FAILED", "error": f"{type(exc).__name__}: {exc}"}
    return result


def parse_pages(value: str) -> list[int]:
    selected: list[int] = []
    try:
        for token in value.split(","):
            token = token.strip()
            if "-" in token:
                first, last = map(int, token.split("-", 1))
                if first < 1 or last < first:
                    raise ValueError(token)
                selected.extend(range(first - 1, last))
            else:
                number = int(token)
                if number < 1:
                    raise ValueError(token)
                selected.append(number - 1)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid one-based page selection: {value}") from exc
    return list(dict.fromkeys(selected))


def page_probe(page: Any, profile: str) -> dict[str, Any]:
    """Capture all selected page-level views without reconciling them."""
    result: dict[str, Any] = {
        "page_number_zero_based": page.number,
        "page_number_one_based": page.number + 1,
        "geometry": {
            name: probe(lambda name=name: getattr(page, name))
            for name in (
                "rect", "bound", "mediabox", "cropbox", "cropbox_position",
                "rotation", "transformation_matrix", "rotation_matrix",
                "derotation_matrix", "number",
            )
        },
        "text": {},
        "objects": {},
        "order_evidence": {},
    }

    # Structured text representations. dict/rawdict are the primary rich
    # representations; words/blocks retain provider indices and coordinates.
    text_modes = ("dict", "rawdict", "words", "blocks")
    if profile == "full":
        text_modes += ("json", "html", "xhtml", "xml")
    for mode in text_modes:
        result["text"][mode] = probe(
            lambda mode=mode: page.get_text(mode, sort=False)
        )

    # TextPage-independent APIs and their output are kept distinct.
    result["text"]["search_api_signature"] = signature(page, "search_for")

    # Resource inventories and displayed occurrences are not interchangeable.
    for name, call in (
        ("images_resources_full", lambda: page.get_images(full=True)),
        ("images_occurrences", lambda: page.get_image_info(xrefs=True)),
        ("fonts_resources_full", lambda: page.get_fonts(full=True)),
        ("xobjects", lambda: page.get_xobjects()),
        ("contents_xrefs", lambda: page.get_contents()),
        ("drawings_basic", lambda: page.get_drawings()),
        ("drawings_extended", lambda: page.get_drawings(extended=True)),
        ("links", lambda: page.get_links()),
        ("annotations", lambda: [
            {
                "xref": annot.xref,
                "type": annot.type,
                "rect": annot.rect,
                "info": annot.info,
                "flags": annot.flags,
                "vertices": getattr(annot, "vertices", None),
                "border": getattr(annot, "border", None),
                "colors": getattr(annot, "colors", None),
                "opacity": getattr(annot, "opacity", None),
            }
            for annot in (page.annots() or [])
        ]),
        ("widgets", lambda: [
            {
                name: getattr(widget, name, None)
                for name in (
                    "xref", "field_name", "field_label", "field_value",
                    "field_type", "field_type_string", "field_flags",
                    "rect", "text_font", "text_fontsize", "text_color",
                    "fill_color", "border_color", "border_width",
                    "button_states",
                )
            }
            for widget in (page.widgets() or [])
        ]),
        ("table_finder", lambda: _table_finder(page)),
    ):
        result["objects"][name] = probe(call)

    # These APIs expose distinct orderings; none is named "reading order".
    for name, call in (
        ("text_trace", lambda: page.get_texttrace()),
        ("bbox_log", lambda: page.get_bboxlog(layers=True)),
        ("bbox_log_without_layers", lambda: page.get_bboxlog()),
        ("text_blocks_unsorted", lambda: page.get_text("blocks", sort=False)),
        ("text_blocks_sorted", lambda: page.get_text("blocks", sort=True)),
        ("words_unsorted", lambda: page.get_text("words", sort=False)),
        ("words_sorted", lambda: page.get_text("words", sort=True)),
    ):
        result["order_evidence"][name] = probe(call)

    # Record signatures for methods relevant to page structure, text, geometry,
    # rendering and navigation. Full API inventory is available in --profile full.
    method_names = (
        "get_text", "get_text_blocks", "get_text_words", "get_textpage",
        "get_texttrace", "get_bboxlog", "get_drawings", "cluster_drawings",
        "find_tables", "get_images", "get_image_info", "get_image_rects",
        "get_fonts", "get_xobjects", "get_contents", "get_links",
        "annots", "widgets", "get_pixmap", "get_svg_image", "apply_redactions",
    )
    result["api_signatures"] = {name: signature(page, name) for name in method_names}
    if profile == "full":
        result["public_api"] = public_api(page)
    return result


def _table_finder(page: Any) -> dict[str, Any]:
    """Capture find_tables result, preserving table/row/cell topology."""
    finder = page.find_tables()
    tables = []
    for table_index, table in enumerate(getattr(finder, "tables", []) or []):
        rows = []
        for row_index, row in enumerate(getattr(table, "rows", []) or []):
            rows.append({
                "row_index": row_index,
                "cells": safe(getattr(row, "cells", [])),
            })
        tables.append({
            "table_index": table_index,
            "bbox": safe(getattr(table, "bbox", None)),
            "row_count": len(rows),
            "column_count": getattr(table, "col_count", None),
            "rows": rows,
            "extract": probe(lambda table=table: table.extract()),
            "header": probe(lambda table=table: getattr(table, "header", None)),
        })
    return {
        "tables": tables,
        "table_count": len(tables),
        "strategy": safe(getattr(finder, "settings", None)),
    }


def document_probe(document: Any, pdf: Path, profile: str, pages: list[int] | None,
                   output_dir: Path, render_pages: bool) -> dict[str, Any]:
    version = str(getattr(fitz, "VersionBind", getattr(fitz, "pymupdf_version", "unknown")))
    selected = list(range(document.page_count)) if pages is None else pages
    invalid = [p + 1 for p in selected if p < 0 or p >= document.page_count]
    if invalid:
        raise ValueError(f"Pages {invalid} outside valid range 1-{document.page_count}")

    doc_info: dict[str, Any] = {
        "metadata": probe(lambda: document.metadata),
        "metadata_xml": probe(lambda: document.get_xml_metadata()),
        "toc_simple": probe(lambda: document.get_toc()),
        "toc_detailed": probe(lambda: document.get_toc(simple=False)),
        "page_labels": probe(lambda: document.get_page_labels()),
        "permissions": probe(lambda: document.permissions),
        "needs_pass": probe(lambda: document.needs_pass),
        "is_encrypted": probe(lambda: document.is_encrypted),
        "is_repaired": probe(lambda: document.is_repaired),
        "is_pdf": probe(lambda: document.is_pdf),
        "is_reflowable": probe(lambda: document.is_reflowable),
        "chapter_count": probe(lambda: document.chapter_count),
        "outline": probe(lambda: document.outline),
        "embedded_files": probe(lambda: _embedded_files(document)),
        "page_fonts": probe(lambda: [
            {"page": i + 1, "fonts": safe(document.get_page_fonts(i, full=True))}
            for i in range(document.page_count)
        ]),
        "page_images": probe(lambda: [
            {"page": i + 1, "images": safe(document.get_page_images(i, full=True))}
            for i in range(document.page_count)
        ]),
        "xref_length": probe(lambda: document.xref_length()),
        "trailer": probe(lambda: document.xref_object(-1, compressed=False)),
    }
    if profile == "full":
        doc_info["public_api"] = public_api(document)
        # Object dictionaries are useful for relating page resources and
        # content streams. Streams themselves are not decoded into this JSON.
        doc_info["xref_objects"] = probe(lambda: [
            {"xref": xref, "object": document.xref_object(xref, compressed=False),
             "is_stream": document.xref_is_stream(xref)}
            for xref in range(1, document.xref_length())
        ])

    pages_out = []
    for page_index in selected:
        page = document[page_index]
        record = page_probe(page, profile)
        if render_pages:
            try:
                pix = page.get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False, annots=True)
                render_dir = output_dir / f"{pdf.stem}.pages"
                render_dir.mkdir(parents=True, exist_ok=True)
                path = render_dir / f"page-{page_index + 1:04d}.png"
                path.write_bytes(pix.tobytes("png"))
                record["render"] = {
                    "status": "SAVED", "path": str(path),
                    "width": pix.width, "height": pix.height,
                    "byte_length": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            except Exception as exc:
                record["render"] = {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}
        pages_out.append(record)

    return {
        "format": FORMAT_NAME,
        "format_version": FORMAT_VERSION,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "path": str(pdf.resolve()),
            "name": pdf.name,
            "byte_length": pdf.stat().st_size,
            "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
            "page_count": document.page_count,
        },
        "runtime": {
            "python": sys.version,
            "platform": platform.platform(),
            "pymupdf_version": version,
            "mupdf_version": getattr(fitz, "VersionFitz", getattr(fitz, "mupdf_version", None)),
            "profile": profile,
        },
        "capture_policy": {
            "purpose": "whole-document evidence exploration for spatial, structural and reading-order analysis",
            "direct_observations_and_provider_views": True,
            "derived_semantic_interpretation": False,
            "reading_order_reconstruction": False,
            "canonical_document_construction": False,
            "ocr": False,
            "binary_payloads": "represented by length and SHA-256; not embedded",
            "coordinates": "native API values preserved; page geometry and transforms recorded separately",
            "ordering": "provider order, sorted extraction order, text trace and paint order captured separately",
        },
        "document": doc_info,
        "pages": pages_out,
    }


def _embedded_files(document: Any) -> list[dict[str, Any]]:
    records = []
    for index in range(document.embfile_count()):
        info = document.embfile_info(index)
        name = info.get("name") or f"embedded-{index}"
        data = document.embfile_get(index)
        records.append({
            "index": index,
            "info": safe(info),
            "payload": {"byte_length": len(data), "sha256": hashlib.sha256(data).hexdigest()},
        })
    return records


def pdf_inputs(path: Path, recursive: bool) -> list[Path]:
    if path.is_file():
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"Input is not a PDF: {path}")
        return [path]
    if not path.is_dir():
        raise FileNotFoundError(path)
    pattern = "**/*.pdf" if recursive else "*.pdf"
    return sorted(p for p in path.glob(pattern) if p.is_file())


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Capture whole-document PyMuPDF evidence for spatial and order exploration."
    )
    parser.add_argument("input", nargs="?", type=Path, default=Path("docs/chatgpt/testdata"),
                        help="PDF file or directory (default: docs/chatgpt/testdata)")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("artifacts/pymupdf-document-exploration-v1"))
    parser.add_argument("--profile", choices=("focused", "full"), default="focused")
    parser.add_argument("--pages", type=parse_pages,
                        help="One-based page numbers/ranges; omit to process every page")
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--render-pages", action="store_true",
                        help="Save one PNG per page for visual comparison")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    inputs = pdf_inputs(args.input, args.recursive)
    if not inputs:
        print(f"No PDF files found: {args.input}", file=sys.stderr)
        return 2
    args.output_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    for pdf in inputs:
        try:
            with fitz.open(pdf) as document:
                result = document_probe(
                    document, pdf, args.profile, args.pages,
                    args.output_dir, args.render_pages,
                )
            if args.input.is_dir():
                relative = pdf.relative_to(args.input)
                output = args.output_dir / relative.parent / f"{pdf.stem}.{args.profile}.pymupdf-document.json"
            else:
                output = args.output_dir / f"{pdf.stem}.{args.profile}.pymupdf-document.json"
            output.parent.mkdir(parents=True, exist_ok=True)
            if args.pages is not None:
                suffix = "pages-" + "-".join(str(p + 1) for p in args.pages)
                output = output.with_name(f"{output.stem}.{suffix}{output.suffix}")
            if output.exists() and not args.overwrite:
                raise FileExistsError(f"Refusing to overwrite {output}; pass --overwrite")
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                              encoding="utf-8")
            print(f"EXPORTED {pdf.name}: {len(result['pages'])} pages -> {output}")
        except Exception as exc:
            failures += 1
            print(f"FAILED {pdf}: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
