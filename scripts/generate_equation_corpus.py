"""Generate a categorized equation corpus from committed native PDF pages.

The source manifest and page fixtures are repository-local. The generator
does not infer or preserve external document names, and it does not modify the
historical equation fixture. Each record retains enough local provenance to
trace the extracted line back to its fixture and page.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pymupdf

_MATH_SIGNAL = re.compile(
    r"(?:=|→|⇌|<->|->|≤|≥|≠|≈|∫|∑|∂|Δ|\b(?:sin|cos|tan|log|ln)\b|\d\s*[A-Za-z])",
    re.IGNORECASE,
)
_REACTION_SIGNAL = re.compile(r"(?:⇌|<->|(?<!-)→|(?<!-)\->)")
_INEQUALITY_SIGNAL = re.compile(r"(?:≤|≥|≠|≈|\s[<>]\s)")
_TRIG_SIGNAL = re.compile(r"\b(?:sin|cos|tan|log|ln)\b", re.IGNORECASE)
_CALCULUS_SIGNAL = re.compile(r"(?:∫|∑|∂|Δ|\bd\s*[A-Za-z]\s*/\s*d\s*[A-Za-z]\b)")
_VECTOR_SIGNAL = re.compile(
    r"(?:⃗|\bvector\b|\bcomponents?\b|[A-Za-z]\s*[·⋅×]\s*[A-Za-z])",
    re.IGNORECASE,
)
_FRACTION_SIGNAL = re.compile(r"\b\d+\s*/\s*\d+\b")
_RELATION_SIGNAL = re.compile(r"(?:=|→|⇌|<->|->)")


def _kind(text: str) -> str:
    if _REACTION_SIGNAL.search(text) and re.search(r"[A-Z][a-z]?(?:\d|[₂₃₄₅₆₇₈₉])", text):
        return "reaction"
    if _INEQUALITY_SIGNAL.search(text):
        return "inequality"
    if _TRIG_SIGNAL.search(text):
        return "trigonometric"
    if _CALCULUS_SIGNAL.search(text):
        return "calculus"
    if _VECTOR_SIGNAL.search(text):
        return "vector"
    if _FRACTION_SIGNAL.search(text):
        return "fraction"
    if _RELATION_SIGNAL.search(text):
        return "equality_or_relation"
    return "symbolic_expression"


def generate(fixture_root: Path) -> list[dict[str, object]]:
    manifest = json.loads((fixture_root / "source_manifest.json").read_text(encoding="utf-8"))
    records: list[dict[str, object]] = []
    for source in manifest["records"]:
        fixture = str(source["fixture"])
        with pymupdf.open(fixture_root / fixture) as document:
            text = document[0].get_text("text") or ""
        for line_number, line in enumerate(text.splitlines(), start=1):
            value = " ".join(line.split())
            if not value or not _MATH_SIGNAL.search(value):
                continue
            records.append(
                {
                    "source_id": str(source["source_id"]),
                    "fixture": fixture,
                    "page_number": int(source["page_number"]),
                    "line_number": line_number,
                    "kind": _kind(value),
                    "text": value,
                }
            )
    return sorted(
        records,
        key=lambda item: (
            str(item["source_id"]),
            int(item["line_number"]),
            str(item["text"]),
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("fixture_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records = generate(args.fixture_root)
    args.output.write_text(
        json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"generated_records={len(records)}")


if __name__ == "__main__":
    main()
