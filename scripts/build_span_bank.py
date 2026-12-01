"""Build the real-document fixture bank for pipeline tests.

Extracts raw native spans (text/bbox/size/font/origin) for a pinned
set of math-bearing pages into tests/fixtures/span_bank/*.json.
Tests assert structural properties over the bank — never synthetic
hand-built lines, never golden outputs frozen from the code.

Usage: .venv/bin/python scripts/build_span_bank.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "fixtures" / "span_bank"

CORPUS = "/Users/rajani/Documents/Adhu/AP-physics1/mrbigler"
PAGES = [
    (f"{CORPUS}/Notes-Physics-1.pdf", 155),
    (f"{CORPUS}/Notes-Physics-1.pdf", 158),
    (f"{CORPUS}/Notes-Physics-1.pdf", 160),
    (f"{CORPUS}/04d_Equations of Motion.pdf", 9),
    (f"{CORPUS}/05a_Projectile Motion.pdf", 4),
    (f"{CORPUS}/04a_Linear Motion, Speed & Velocity.pdf", 5),
    ("/Users/rajani/workspace/apps/master-it-backend/uploads/798/03h_Vectors.pdf", 6),
    (f"{CORPUS}/08c_Torque.pdf", 6),
    (f"{CORPUS}/02h_Graphical Solutions & Linearization.pdf", 5),
    (f"{CORPUS}/09c_Universal Gravitation.pdf", 1),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for abs_path, pno in PAGES:
        doc = pymupdf.open(abs_path)
        page = doc[pno - 1]
        lines = []
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                spans = []
                for s in l.get("spans", []):
                    if not s.get("text", ""):
                        continue
                    sb = s.get("bbox") or [0, 0, 0, 0]
                    og = s.get("origin") or [0, 0]
                    spans.append(
                        {
                            "text": s.get("text", ""),
                            "bbox": [round(float(v), 1) for v in sb],
                            "size": round(float(s.get("size", 0) or 0), 1),
                            "font": str(s.get("font", "")),
                            "origin": [round(float(og[0]), 1), round(float(og[1]), 1)],
                        }
                    )
                if not spans:
                    continue
                lb = l.get("bbox") or [0, 0, 0, 0]
                lines.append(
                    {
                        "bbox": [round(float(v), 1) for v in lb],
                        "spans": spans,
                    }
                )
        doc.close()
        tag = Path(abs_path).stem[:3].lower().replace("-", "")
        out = OUT / f"{tag}_p{pno}.json"
        out.write_text(
            json.dumps({"doc": Path(abs_path).name, "page": pno, "lines": lines}, indent=1)
        )
        print(f"{out.name}: {len(lines)} native lines")


if __name__ == "__main__":
    main()
