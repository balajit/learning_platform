"""Native PyMuPDF ground truth views for verification.

Builds View A of the apples-to-apples diff: a flat list of typed regions
(prose-line, bullet-line, math-run, figure-art, table-grid, caption) derived
only from PyMuPDF primitives — text dict spans, drawings, image rects.
No Docling, no pipeline code: this module is the independent judge.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from learning_platform.pipeline.document.markers import (
    PUA_RE,
    SUB_BULLET_RE,
    clean_span_text,
    is_bullet_line,
)

MATH_HINT_RE = re.compile(r"[Δ∇√∫∑∏∞∂θμρλπ×÷≠≤≥±→←↔∈∀∃_=^]")
# A marker with no text ('•' alone, '5.' alone): split from its item by
# extraction. Never bare 'o' (subscript-debris ambiguity, see above).
_LONE_MARKER_RE = re.compile(r"^\s*(?:[•○●▪►–-]|\((?:\d+|[a-zA-Z])[.)]|\d+[.)]|[a-zA-Z][.)])\s*$")
GLUED_RE = re.compile(r"^\S+$")

# Fonts whose glyphs are symbols, not text: a PUA codepoint or an odd
# glyph here is formula typography (Greek/math), never a list marker.
_SYMBOL_FONTS = ("symbol", "zapfdingbats", "wingdings", "webdings")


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
    """Native line text through the pipeline's own PUA hygiene.

    The judge must read what the pipeline reads: font-private codepoints
    remapped by font role (Symbol → Greek) or dropped (text-font arrows),
    never raw. Otherwise the judge demands ink ('\\uf044x') the pipeline
    correctly serves as ('Δx'), failing its own symmetric comparison.
    """
    parts = []
    for s in line.get("spans", []):
        cleaned, _ = clean_span_text(str(s.get("text", "")), s.get("font"))
        parts.append(cleaned)
    return "".join(parts)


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
        for bi, block in enumerate(blocks):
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
                # Bullet detection from glyph + indent. A line-start
                # private-use codepoint is never a marker (font-private
                # glyph, not list meaning — see markers.clean_span_text).
                level = 0
                kind = "prose-line"
                stripped = text.lstrip()
                starts_pua = bool(stripped[:1]) and "\ue000" <= stripped[0] <= "\uf8ff"
                # Shared predicate with the pipeline (markers.is_bullet_line):
                # font-private glyphs never mark, and bare-'o' debris lines
                # ('o +', 'o x' subscript shards) are formula ink, not items.
                if is_bullet_line(text):
                    kind = "bullet-line"
                    if SUB_BULLET_RE.match(text):
                        level = 1
                # Math candidacy: symbol hints, size shifts (scripts),
                # mixed sizes inside the line (inline math alongside prose),
                # Symbol-font spans (Greek/math glyphs decode as PUA), or
                # any private-use codepoint (font-private symbol, never prose).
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
                # Mixed sizes on one line are formula typography even when the
                # dominant span is itself the small one (fraction pieces,
                # isolated sub/superscripts like an 8.4pt 'r' beside 12pt text).
                # Whitespace-only spans are ignored: a trailing space set in a
                # different size (titles) is layout, not formula typography.
                content_sizes = {
                    round(float(s.get("size", 0) or 0), 1)
                    for s in spans
                    if str(s.get("text", "")).strip()
                }
                mixed_sizes = (
                    len(content_sizes) >= 2
                    and min(content_sizes) > 0
                    and min(content_sizes) / max(content_sizes) <= 0.85
                )
                # Bullet legitimacy, shared with the marker check above (and
                # the pipeline): font-private glyphs never mark, bare-'o'
                # debris never lists — a math line that merely starts with
                # a real marker keeps math-run.
                stripped = text.lstrip()
                starts_pua = bool(stripped[:1]) and "\ue000" <= stripped[0] <= "\uf8ff"
                legit_bullet = is_bullet_line(text)
                if (
                    MATH_HINT_RE.search(text)
                    or has_script_geometry
                    or mixed_sizes
                    or len(sizes) > 2
                ):
                    kind = "math-run"
                    # A math-run line keeps its bullet level when both apply.
                    if legit_bullet:
                        kind = "bullet-line"
                else:
                    fonts = [(s.get("font") or "").lower() for s in spans]
                    symbol_font = any(any(sym in f for sym in _SYMBOL_FONTS) for f in fonts)
                    if symbol_font:
                        # Symbol-font glyphs decode as PUA: formula ink.
                        kind = "math-run"
                        if legit_bullet:
                            kind = "bullet-line"
                    elif PUA_RE.search(text):
                        # Text-font PUA is a dead marker/arrow glyph, not
                        # math: the pipeline strips it before classifying,
                        # so the judge reads the stripped line as prose.
                        # (A PUA '.'/'o' bullet substitute is structure the
                        # pipeline deliberately drops — symmetric judgment.)
                        kind = "prose-line"
                view.regions.append(
                    Region(
                        kind=kind,
                        bbox=bbox,
                        text=text,
                        level=level,
                        extra={"block": bi, "size": size},
                    )
                )
                view.native_text += text + "\n"

        # Lone markers read as prose here (a '•' with no text is not a
        # bullet-line by itself); orphan-marker adoption below decides.
        for r in view.regions:
            if r.kind != "prose-line" and _LONE_MARKER_RE.match(r.text):
                r.kind = "prose-line"

        # Orphan-marker adoption: a lone marker line ('•' alone, '5.' alone)
        # split from its text by extraction is one visual item — the
        # pipeline fuses them and serves a list item (or an equation
        # node), so the judge reads them fused too: the follower inherits
        # bullet-line status and the marker line retires. Bare 'o' never
        # adopts (shattered-subscript ambiguity: a lone 'o' + 'x' is
        # debris, not an item — the same line _classify_bullet's o-debris
        # guard draws). Both halves must be body-size: a subscript-scale
        # lone dot ('•' at 6.3pt) plus a fragment ('1,') is shattered
        # formula, not an item (11a p2). Math-run followers adopt too
        # ('• E=mc²' is a bulleted equation): equation-owned bullets are
        # excused in check_lists and the equations check owns the math.
        body_all = sorted(
            r.extra.get("size", 0)
            for r in view.regions
            if r.kind == "prose-line" and r.extra.get("size", 0) > 0
        )
        body_med = body_all[len(body_all) // 2] if body_all else 0.0

        def _body_size(r) -> bool:
            s = r.extra.get("size", 0)
            return not (body_med > 0 and 0 < s < 0.8 * body_med)

        adopted: list[Region] = []
        skip_next = False
        for i, r in enumerate(view.regions):
            if skip_next:
                skip_next = False
                continue
            nxt = view.regions[i + 1] if i + 1 < len(view.regions) else None
            if (
                nxt is not None
                and r.kind == "prose-line"
                and nxt.kind in ("prose-line", "math-run")
                and r.extra.get("block") == nxt.extra.get("block")
                and _LONE_MARKER_RE.match(r.text)
                and _body_size(r)
                and _body_size(nxt)
                # A lone operator ('=' ) is diagram debris, not an
                # item's text, and a symbol pair ('A B') is formula
                # shatter: the follower must carry a word. Real items
                # are words ('Waves: ...'); symbols ('• 42' as a full
                # item) are vanishingly rare and stay flagged.
                and re.search(r"[A-Za-z]", nxt.text)
                and re.search(r"[A-Za-z]{3,}", nxt.text)
            ):
                nxt = Region(
                    kind="bullet-line",
                    bbox=nxt.bbox,
                    text=nxt.text,
                    level=nxt.level,
                    extra=dict(nxt.extra),
                )
                adopted.append(nxt)
                skip_next = True
            else:
                adopted.append(r)
        view.regions[:] = adopted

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

        # Figure art: embedded image rects (glyph-substitute rasters excluded).
        from learning_platform.pipeline.document.markers import is_glyph_image

        for info in page.get_images(full=True):
            if is_glyph_image(info):
                continue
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
