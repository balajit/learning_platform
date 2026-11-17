"""Native PyMuPDF ground truth views for verification.

Builds View A of the apples-to-apples diff: a flat list of typed regions
(prose-line, bullet-line, math-run, figure-art, table-grid, caption) derived
only from PyMuPDF primitives — text dict spans, drawings, image rects.
No Docling, no pipeline code: this module is the independent judge.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

BULLET_RE = re.compile(r"^\s*([•○▪●►–-]|\(?[0-9a-zA-Z]+[.)])\s+")
SUB_BULLET_RE = re.compile(r"^\s*[○▪►]\s+")
MATH_HINT_RE = re.compile(r"[Δ∇√∫∑∏∞∂θμρλπ×÷≠≤≥±→←↔∈∀∃_=^]")
GLUED_RE = re.compile(r"^\S+$")


@dataclass
class Region:
    kind: str  # prose-line | bullet-line | math-run | figure-art | table-grid | caption
    bbox: tuple[float, float, float, float]
    text: str = ""
    level: int = 0  # bullet nesting level
    extra: dict = field(default_factory=dict)


@dataclass
class PageView:
    page_no: int
    width: float
    height: float
    regions: list[Region] = field(default_factory=list)
    columns: list[tuple[float, float]] = field(default_factory=list)
    native_text: str = ""
    script_marks: list[tuple[str, str]] = field(default_factory=list)  # (char, super|sub)
    image_rects: list[tuple[float, float, float, float]] = field(default_factory=list)
    drawing_rects: list[tuple[float, float, float, float]] = field(default_factory=list)

    def of_kind(self, kind: str) -> list[Region]:
        return [r for r in self.regions if r.kind == kind]


def _line_text(line: dict) -> str:
    return "".join(str(s.get("text", "")) for s in line.get("spans", []))


def _dominant_size(spans: list[dict]) -> float:
    best_size, best_len = 0.0, -1
    for s in spans:
        text = str(s.get("text", "") or "")
        size = float(s.get("size", 0) or 0)
        if len(text) > best_len:
            best_len, best_size = len(text), size
    return best_size


def extract_page_view(abs_path: str, page_no: int):
    """Build the native ground truth view for one 1-indexed page."""
    import pymupdf

    doc = pymupdf.open(abs_path)
    try:
        page = doc[page_no - 1]
        width, height = float(page.rect.width), float(page.rect.height)
        view = PageView(page_no=page_no, width=width, height=height)

        blocks = page.get_text("dict").get("blocks", [])
        for block in blocks:
            if block.get("type", 0) != 0:  # text blocks only here
                continue
            for line in block.get("lines", []):
                spans = [s for s in line.get("spans", []) if str(s.get("text", ""))]
                if not spans:
                    continue
                text = _line_text(line).strip()
                if not text:
                    continue
                lb = line.get("bbox") or [0, 0, 0, 0]
                bbox = (float(lb[0]), float(lb[1]), float(lb[2]), float(lb[3]))
                size = _dominant_size(spans)
                base = float((spans[0].get("bbox") or [0, 0, 0, 0])[3])
                # Bullet detection from glyph + indent.
                level = 0
                kind = "prose-line"
                if BULLET_RE.match(text):
                    kind = "bullet-line"
                    if SUB_BULLET_RE.match(text):
                        level = 1
                # Math candidacy: symbol hints, size shifts (scripts), or
                # mixed sizes inside the line (inline math alongside prose).
                sizes = {round(float(s.get("size", 0) or 0), 1) for s in spans}
                has_script_geometry = False
                for s in spans:
                    ssize = float(s.get("size", 0) or 0)
                    sbase = float((s.get("bbox") or [0, 0, 0, 0])[3])
                    if size > 0 and ssize <= 0.85 * size and abs(sbase - base) > 0.12 * size:
                        has_script_geometry = True
                        for ch in str(s.get("text", "")):
                            if ch.strip():
                                mark = "super" if base - sbase > 0 else "sub"
                                view.script_marks.append((ch, mark))
                if MATH_HINT_RE.search(text) or has_script_geometry or len(sizes) > 2:
                    kind = "math-run"
                    # A math-run line keeps its bullet level when both apply.
                    if BULLET_RE.match(text):
                        kind = "bullet-line"
                view.regions.append(Region(kind=kind, bbox=bbox, text=text, level=level))
                view.native_text += text + "\n"

        # Column banding from block x-origins (gap-based).
        x0s = sorted(
            {
                round(float((b.get("bbox") or [0, 0, 0, 0])[0]), 1)
                for b in blocks
                if b.get("type", 0) == 0
            }
        )
        bands: list[list[float]] = []
        for x in x0s:
            if bands and x - bands[-1][-1] <= max(40.0, 0.05 * width):
                bands[-1].append(x)
            else:
                bands.append([x])
        # A band spanning a real vertical run counts (mirrors layout._detect_columns).
        ys = [float((b.get("bbox") or [0, 0, 0, 0])[1]) for b in blocks if b.get("type", 0) == 0]
        page_span = (max(ys) - min(ys)) if ys else 0.0
        for band in bands:
            if page_span >= 120.0 or len(bands) == 1:
                view.columns.append((min(band), max(band) + 60.0))

        # Figure art: embedded image rects.
        for info in page.get_images(full=True):
            try:
                for rect in page.get_image_rects(int(info[0])):
                    view.image_rects.append(
                        (float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1))
                    )
                    view.regions.append(
                        Region(
                            kind="figure-art",
                            bbox=(float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)),
                        )
                    )
            except Exception:  # noqa: BLE001 — best effort per image
                continue

        # Table grids: stroked rect drawings.
        for d in page.get_drawings():
            items = d.get("items", [])
            if not any(k == "re" for k, *_ in items):
                continue
            r = d.get("rect")
            if r is None:
                continue
            box = (float(r.x0), float(r.y0), float(r.x1), float(r.y1))
            view.drawing_rects.append(box)
            w, h = box[2] - box[0], box[3] - box[1]
            if w > 30.0 and h > 20.0 and w < 0.95 * width:
                view.regions.append(Region(kind="table-grid", bbox=box))
        return view
    finally:
        doc.close()
