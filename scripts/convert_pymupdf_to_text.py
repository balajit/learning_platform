#!/usr/bin/env python3
"""
Convert a PyMuPDF source-observation JSON file into a readable text file.

The converter reads only pages[].text.rawdict. It does not combine the
dict/words/blocks views because those are alternate representations of the
same page text and would duplicate content.

Output preserves the block, line, span and character sequence stored in
rawdict. It does not infer semantic reading order, reconstruct tables,
interpret equations, describe figures, or invoke the learning_platform
document pipeline.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


EXPECTED_FORMAT = "pymupdf-source-observations"


class ConversionError(Exception):
    """Raised when the source observation file cannot be converted safely."""


def load_observations(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ConversionError(f"Cannot read valid JSON from {path}: {exc}") from exc

    if not isinstance(payload, dict):
        raise ConversionError("Top-level JSON value must be an object.")

    if payload.get("format") != EXPECTED_FORMAT:
        raise ConversionError(
            f"Unsupported source format: {payload.get('format')!r}; "
            f"expected {EXPECTED_FORMAT!r}."
        )

    pages = payload.get("pages")
    if not isinstance(pages, list):
        raise ConversionError("Source file has no valid 'pages' array.")

    return payload


def get_character_text(span: dict[str, Any]) -> str:
    """
    Read the rawdict character sequence without inserting inferred spaces.

    PyMuPDF rawdict spans normally contain chars[]. Each character's 'c'
    value is concatenated exactly in the order supplied by PyMuPDF.
    """
    chars = span.get("chars")

    if isinstance(chars, list):
        pieces: list[str] = []
        for index, char in enumerate(chars):
            if not isinstance(char, dict) or not isinstance(char.get("c"), str):
                raise ConversionError(
                    f"Malformed rawdict character at span character index {index}."
                )
            pieces.append(char["c"])
        return "".join(pieces)

    # Accommodate a rawdict-compatible producer that retained span text
    # instead of character records, while making no attempt to repair it.
    text = span.get("text")
    if isinstance(text, str):
        return text

    raise ConversionError("A rawdict text span contains neither chars nor text.")


def bbox_label(value: Any) -> str:
    if isinstance(value, (list, tuple)) and len(value) == 4:
        return ", ".join(str(part) for part in value)
    return "unavailable"


def render_page(page: dict[str, Any], expected_number: int) -> tuple[str, list[str]]:
    if not isinstance(page, dict):
        raise ConversionError(f"Page entry {expected_number} is not an object.")

    page_number = page.get("page_number_one_based", expected_number)
    text_data = page.get("text")
    if not isinstance(text_data, dict):
        raise ConversionError(f"Page {page_number}: missing text observations.")

    rawdict = text_data.get("rawdict")
    if not isinstance(rawdict, dict):
        raise ConversionError(
            f"Page {page_number}: rawdict is unavailable; refusing to substitute "
            "another extraction representation."
        )

    blocks = rawdict.get("blocks")
    if not isinstance(blocks, list):
        raise ConversionError(f"Page {page_number}: rawdict.blocks is not an array.")

    output = [f"PAGE {page_number}", "=" * (len(f"PAGE {page_number}"))]
    warnings: list[str] = []
    text_block_count = 0
    non_text_block_count = 0

    for block_index, block in enumerate(blocks):
        if not isinstance(block, dict):
            warnings.append(
                f"Page {page_number}, block {block_index}: malformed block skipped."
            )
            continue

        block_type = block.get("type", 0)
        if block_type != 0:
            non_text_block_count += 1
            output.append(
                f"[Non-text block: type={block_type}, "
                f"bbox={bbox_label(block.get('bbox'))}; "
                "refer to the .pymupdf source observations.]"
            )
            continue

        text_block_count += 1
        lines = block.get("lines", [])
        if not isinstance(lines, list):
            warnings.append(
                f"Page {page_number}, text block {block_index}: invalid lines array."
            )
            continue

        for line_index, line in enumerate(lines):
            if not isinstance(line, dict):
                warnings.append(
                    f"Page {page_number}, block {block_index}, "
                    f"line {line_index}: malformed line skipped."
                )
                continue

            spans = line.get("spans", [])
            if not isinstance(spans, list):
                warnings.append(
                    f"Page {page_number}, block {block_index}, "
                    f"line {line_index}: invalid spans array."
                )
                continue

            # Span boundaries are not automatically word boundaries.
            # Concatenate their characters without adding inferred spaces.
            line_text = "".join(
                get_character_text(span)
                for span in spans
                if isinstance(span, dict)
            )
            output.append(line_text)

    if non_text_block_count:
        output.append("")
        output.append(
            f"[Page contains {non_text_block_count} non-text block(s); "
            "their visual content is not transcribed here.]"
        )

    page_errors = page.get("capture_errors", [])
    if page_errors:
        output.append("")
        output.append("[PyMuPDF capture warnings recorded for this page:]")
        for error in page_errors:
            if isinstance(error, dict):
                output.append(
                    f"- {error.get('method', 'unknown method')}: "
                    f"{error.get('error', 'unspecified error')}"
                )

    output.append("")
    output.append(
        f"[Source structure: {text_block_count} text block(s), "
        f"{non_text_block_count} non-text block(s).]"
    )
    output.append("")

    return "\n".join(output), warnings


def convert(source_path: Path, output_path: Path) -> None:
    payload = load_observations(source_path)

    source = payload.get("source", {})
    capture = payload.get("capture", {})
    document = payload.get("document", {})
    pages = payload["pages"]

    output: list[str] = [
        f"TEXT EXTRACTION FROM: {source.get('filename', source_path.name)}",
        f"Source SHA-256: {source.get('sha256', 'not recorded')}",
        f"PyMuPDF version: {capture.get('pymupdf_version', 'not recorded')}",
        f"MuPDF version: {capture.get('mupdf_version', 'not recorded')}",
        f"Page count: {document.get('page_count', len(pages))}",
        "",
        "EXTRACTION NOTES",
        "---------------",
        "Text is read from the rawdict representation only.",
        "The block, line, span and character sequence is retained as stored.",
        "No reading-order sorting or reconstruction is performed.",
        "No words or spaces are inferred between spans.",
        "Tables, equations, figures and diagrams are not semantically interpreted.",
        "Non-text blocks are identified by type and bounding box only.",
        "This output is a readable rendering of PyMuPDF observations,",
        "not a CanonicalDocument and not a verified human transcription.",
        "",
    ]

    warnings: list[str] = []

    for index, page in enumerate(pages, start=1):
        rendered, page_warnings = render_page(page, index)
        output.append(rendered)
        warnings.extend(page_warnings)

    document_errors = payload.get("document_capture_errors", [])
    if document_errors:
        output.extend(["DOCUMENT-LEVEL CAPTURE WARNINGS", "------------------------------"])
        for error in document_errors:
            if isinstance(error, dict):
                output.append(
                    f"- {error.get('method', 'unknown method')}: "
                    f"{error.get('error', 'unspecified error')}"
                )
        output.append("")

    if warnings:
        output.extend(["CONVERSION WARNINGS", "-------------------"])
        output.extend(f"- {warning}" for warning in warnings)
        output.append("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(output), encoding="utf-8")


def default_output_path(source_path: Path) -> Path:
    name = source_path.name
    suffix = ".pdf.pymupdf"
    if name.endswith(suffix):
        return source_path.with_name(name[:-len(suffix)] + ".txt")
    return source_path.with_suffix(".txt")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert PyMuPDF .pymupdf observations into readable text."
    )
    parser.add_argument(
        "input",
        type=Path,
        help="A .pdf.pymupdf file or a directory containing such files.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output .txt path for a single input file. "
             "Not valid when input is a directory.",
    )
    args = parser.parse_args()

    input_path = args.input.resolve()

    if input_path.is_dir():
        if args.output:
            parser.error("--output cannot be used when input is a directory.")
        sources = sorted(input_path.glob("*.pdf.pymupdf"))
        if not sources:
            print(f"No .pdf.pymupdf files found in {input_path}", file=sys.stderr)
            return 1
    elif input_path.is_file():
        sources = [input_path]
    else:
        print(f"Input does not exist: {input_path}", file=sys.stderr)
        return 1

    failures: list[tuple[Path, str]] = []

    for source_path in sources:
        output_path = (
            args.output.resolve()
            if args.output and len(sources) == 1
            else default_output_path(source_path)
        )
        try:
            convert(source_path, output_path)
            print(f"CONVERTED {source_path.name} -> {output_path}")
        except (ConversionError, OSError, TypeError, KeyError) as exc:
            failures.append((source_path, str(exc)))
            print(f"FAILED {source_path.name}: {exc}", file=sys.stderr)

    print(f"\nCompleted: {len(sources) - len(failures)}")
    print(f"Failed: {len(failures)}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
