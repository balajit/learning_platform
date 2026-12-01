"""Prepare a repository-local, source-backed M6 page corpus.

The original M6 capture was a one-off operation and its generator was not
committed. This bounded replacement selects the first equation-bearing native
page from each source PDF, copies that page into a repository-local fixture
directory, and records only anonymized local IDs. It deliberately does not
claim equivalence with the historical 1,986-record fixture; callers must
compare regenerated output before changing committed evidence.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pymupdf

_MATH_SIGNAL = re.compile(r"(?:=|→|⇌|<->|->|≤|≥|\b(?:sin|cos|tan)\b|\d\s*[A-Za-z])")


def _is_pdf(path: Path) -> bool:
    try:
        with path.open("rb") as stream:
            return stream.read(5) == b"%PDF-"
    except OSError:
        return False


def _equation_page(document: pymupdf.Document) -> int:
    for page_number, page in enumerate(document):
        if _MATH_SIGNAL.search(page.get_text("text") or ""):
            return page_number
    return 0


def prepare(source_root: Path, output_root: Path) -> dict[str, object]:
    output_root.mkdir(parents=True, exist_ok=True)
    sources = sorted(
        path
        for path in source_root.rglob("*")
        if path.is_file() and path.name != ".DS_Store" and _is_pdf(path)
    )
    records: list[dict[str, object]] = []
    for index, source in enumerate(sources, start=1):
        with pymupdf.open(source) as document:
            page_number = _equation_page(document)
            output_name = f"source_{index:04d}_page_{page_number + 1:04d}.pdf"
            output_path = output_root / output_name
            selected = pymupdf.open()
            selected.insert_pdf(document, from_page=page_number, to_page=page_number)
            selected.save(output_path)
            selected.close()
        records.append(
            {
                "source_id": f"m6-source-{index:04d}",
                "fixture": output_name,
                "page_number": page_number + 1,
                "status": "processed",
            }
        )
    manifest = {
        "schema_version": "m6-local-source-v1",
        "source_count": len(records),
        "records": records,
    }
    (output_root / "source_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output_root", type=Path)
    args = parser.parse_args()
    manifest = prepare(args.source_root, args.output_root)
    print(f"prepared_local_pages={manifest['source_count']}")


if __name__ == "__main__":
    main()
