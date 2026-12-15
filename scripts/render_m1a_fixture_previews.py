from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pymupdf


_FIXTURES = (
    ("e_equations.pdf", 366_753, "780f457a53fc6fad960002f33cd1cf4742cbfa6ec8ffdbdfcdaaf86ad84409a7"),
    ("chem_p12.pdf", 311_854, "24700179f5a8697015399ca20d06fb38f97ee5395c89abdb64d4b52cf08da0d1"),
    ("t_quantities.pdf", 436_824, "e42e4a0d4dc8a13a471225c92d148725b666de2a6e81d6bfc6d7b127d56f8767"),
    ("bigler_p314.pdf", 384_719, "7ecf2699a73d859799af1feb4e1cfbe43bcfc18227a59d131726367f11f85e43"),
    ("t_periodic.pdf", 260_384, "dfd48fcd06cf7488669cf64a7c7016834ceb11191e7190b7e9a8b607410b066d"),
    ("a2_p09.pdf", 438_277, "2cf64007efb498af9ffb6d99022a352ff8c0edd9b435d079bbd8d45f95d54a11"),
    ("a2_p19.pdf", 226_617, "c4f232dd0c780a468e431a67594547e3408ef1cc5e8147158d605a6d791dcea4"),
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render hash-pinned M1-A fixture pages for independent visual adjudication."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/m1a-visual-previews"),
    )
    parser.add_argument(
        "--fixture-dir",
        type=Path,
        default=Path("tests/unit/fixtures/pdfs"),
    )
    parser.add_argument("--scale", type=float, default=2.0)
    args = parser.parse_args()
    if args.scale <= 0:
        parser.error("--scale must be positive")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, object]] = []
    for filename, expected_size, expected_sha256 in _FIXTURES:
        source = args.fixture_dir / filename
        data = source.read_bytes()
        actual_sha256 = hashlib.sha256(data).hexdigest()
        if len(data) != expected_size or actual_sha256 != expected_sha256:
            raise SystemExit(
                f"{filename}: fixture identity mismatch; refusing to render an unpinned source"
            )

        with pymupdf.open(source) as document:
            if document.page_count != 1:
                raise SystemExit(
                    f"{filename}: expected one physical page, got {document.page_count}"
                )
            page = document.load_page(0)
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(args.scale, args.scale),
                alpha=False,
                annots=True,
            )
            output = args.output_dir / f"{Path(filename).stem}.png"
            pixmap.save(output)
            records.append({
                "fixture": filename,
                "physical_page_number": 1,
                "byte_length": len(data),
                "sha256": actual_sha256,
                "render_scale": args.scale,
                "render_width_px": pixmap.width,
                "render_height_px": pixmap.height,
                "preview": output.name,
                "visual_region_status": "not_adjudicated",
            })

    manifest = {
        "purpose": "human visual review only; not a P1 capture stream or geometry oracle",
        "renderer": "PyMuPDF page.get_pixmap",
        "fixtures": records,
    }
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
