"""Deterministically regenerate M6 candidates from local page fixtures only.

This is a conservative replacement for the missing historical generator. It
emits flow-equation candidates from the committed local page corpus and never
stores external source paths or document identifiers in the fixture output.
The result must be compared with the historical fixture before any adoption.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pymupdf

_MATH_SIGNAL = re.compile(r"(?:=|→|⇌|<->|->|≤|≥|\b(?:sin|cos|tan)\b|\d\s*[A-Za-z])")
_FORMULA_SIGNAL = re.compile(r"\b[A-Z][a-z]?(?:[₀₁₂₃₄₅₆₇₈₉0-9]|[A-Z][a-z]?)+")


def _kind(text: str) -> str:
    compact = " ".join(text.split())
    if _MATH_SIGNAL.search(compact):
        return (
            "equation"
            if any(symbol in compact for symbol in ("=", "→", "⇌", "->", "<->"))
            else "formula"
        )
    if _FORMULA_SIGNAL.search(compact):
        return "formula"
    return "mixed_content"


def regenerate(fixture_root: Path) -> list[dict[str, str]]:
    manifest = json.loads((fixture_root / "source_manifest.json").read_text(encoding="utf-8"))
    records: list[dict[str, str]] = []
    for source in manifest["records"]:
        path = fixture_root / str(source["fixture"])
        with pymupdf.open(path) as document:
            text = document[0].get_text("text") or ""
        for line in text.splitlines():
            value = " ".join(line.split())
            if not value or not _MATH_SIGNAL.search(value) and not _FORMULA_SIGNAL.search(value):
                continue
            records.append(
                {
                    "container": "flow_equation",
                    "kind": _kind(value),
                    "text": value,
                }
            )
    records.sort(key=lambda item: (item["container"], item["kind"], item["text"]))
    return records


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("fixture_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records = regenerate(args.fixture_root)
    args.output.write_text(
        json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"regenerated_records={len(records)}")


if __name__ == "__main__":
    main()
