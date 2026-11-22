"""Document pipeline Stage 2 — detect.

Annotates layout regions WITHOUT re-segmenting: OCR for image-only areas,
table structure from providers, figure art confirmation, math candidacy
from span typography. Disagreements are recorded as conflicts
(``unresolved=True``, confidence lowered) — RESOLVE decides, never detection.

Providers keep Docling fenced: it backs the default implementations on day
one; the interfaces allow direct replacements (RapidOCR, own grid detector)
without touching stages.
"""

from __future__ import annotations

import logging
import re
from typing import Protocol

from learning_platform.pipeline.document.analytics import record as _arec
from learning_platform.pipeline.document.markers import is_stacked_suffix, is_symbol_font
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Detector,
    PageLayout,
)

_LOG = logging.getLogger(__name__)

MATH_HINT_RE = re.compile(r"[Δ∇√∫∑∏∞∂θμρλπ×÷≠≤≥±→←∈∀∃_=^]")

# A line carrying no sentence: pure number/operator soup ('8', '= 53.1',
# '+0.27 10−6') or a lone trig function ('tan'). Such lines are equation
# debris or display math, never prose — but letter-bearing captions
# ('magnitude 10', '5 N', '1.1.A.3') must not match: letters disqualify
# (except the trig-function whitelist), and '.'/','/':' are not operators
# (standards codes, page refs stay prose).
_SOUP_RE = re.compile(r"^[\d\s.,+\-×÷*/^°()=]+$")
_TRIG_RE = re.compile(r"^(sin|cos|tan|log|ln)$", re.IGNORECASE)
# Embedded-measurement operators: a short line with digits and one of
# these is a measurement ('"up", +90°'), not prose. '.'/':' excluded
# ('Page: 160', '1.1.A.3' stay prose).
_MEASURE_OP_RE = re.compile(r"[+\-×÷*/^°=θλπμρ±→←]")


def english_line_filter(text: str) -> bool:
    """Keep-line policy for English documents.

    The multilingual recognizer misreads diagram strokes as CJK ideographs;
    a line of pure CJK is such a misread, never real content here (Greek
    and math symbols pass through). This is a pipeline-level assumption
    about the document collection — stated here, not in the provider.
    """
    return not all("\u4e00" <= ch <= "\u9fff" for ch in text if not ch.isspace())


class OcrProvider(Protocol):
    """OCR an image region. Docling-backed by default; replaceable."""

    def ocr_region(self, image_bytes: bytes) -> list[tuple[str, tuple[float, float, float, float]]]:
        """Return (text, bbox-in-region-coords) lines. Empty means nothing found."""
        ...


class TableStructureProvider(Protocol):
    """Recover table grids. TableFormer-backed by default; replaceable."""

    def grids(self, page) -> list[dict]:
        """Return [{'bbox': (x0,y0,x1,y1), 'rows': int, 'cols': int}] in points."""
        ...


class DrawingGridProvider:
    """Stroked-rect grid regions (no row/col dims) for pages where the
    ruled-lattice detector finds nothing.

    Fill-shaded tables (A2 p3 Hooke: cell backgrounds are fills, not
    stroked rules) never yield a ruled lattice by construction — the
    text-sniffing strategies over-segment wrapped text, so line-only
    strategies stay mandatory. This provider recovers bbox-level grid
    regions from stroked rects so art confirmation still has geometry;
    dims stay 0 and only bbox overlap is ever consumed downstream.
    """

    def grids(self, page) -> list[dict]:
        try:
            drawings = page.get_drawings()
        except Exception:  # noqa: BLE001
            return []
        rects = []
        for d in drawings or []:
            if not any(k == "re" for k, *_ in d.get("items", [])):
                continue
            r = d.get("rect")
            if r is None:
                continue
            w, h = float(r.x1 - r.x0), float(r.y1 - r.y0)
            try:
                _pw, _ph = float(page.rect.width), float(page.rect.height)
            except Exception:
                _pw, _ph = 612.0, 792.0
            if w > 0.04 * _pw and h > 0.025 * _ph:
                rects.append((float(r.x0), float(r.y0), float(r.x1), float(r.y1)))
        # Merge overlapping rects into grid regions (cells share borders).
        merged: list[list[float]] = []
        for box in sorted(rects, key=lambda b: (b[1], b[0])):
            placed = False
            for m in merged:
                if not (box[2] < m[0] - 2.0 or box[0] > m[2] + 2.0 or box[3] < m[1] - 2.0 or box[1] > m[3] + 2.0):
                    m[0], m[1] = min(m[0], box[0]), min(m[1], box[1])
                    m[2], m[3] = max(m[2], box[2]), max(m[3], box[3])
                    placed = True
                    break
            if not placed:
                merged.append([box[0], box[1], box[2], box[3]])
        return [{"bbox": tuple(m), "rows": 0, "cols": 0} for m in merged]


class FindTablesProvider:
    """Native lattice tables via PyMuPDF find_tables (no ML, no new dep).

    Default table structure provider: line-strict strategies with the
    lattice detector's structural frame veto (see tables.find_table_regions).
    The drawing-grid provider stays as a fallback for pages where
    find_tables finds nothing.
    """

    def grids(self, page) -> list[dict]:
        from learning_platform.pipeline.document.tables import find_table_regions

        regs = find_table_regions(page)
        if regs:
            return regs
        return DrawingGridProvider().grids(page)


def detect_page(
    layout: PageLayout,
    page,
    ocr: OcrProvider | None = None,
    tables: TableStructureProvider | None = None,
) -> PageLayout:
    """Annotate math candidacy + confirm art blocks. Never moves lines."""
    tables = tables or FindTablesProvider()
    for _name, _fn in (
        ("mark_math_lines", _mark_math_lines),
        ("mark_stacked_fractions", _mark_stacked_fractions),
        ("flag_math_debris", _flag_math_debris),
        ("flag_lone_symbol_shards", _flag_lone_symbol_shards),
        ("flag_subscript_shards", _flag_subscript_shards),
    ):
        _before = sum(
            1 for b in layout.blocks_in_order() for ln in b.lines
            if getattr(ln, "is_display_math", False)
        )
        _fn(layout)
        try:
            _arec(_name, "calls")
            _after = sum(
                1 for b in layout.blocks_in_order() for ln in b.lines
                if getattr(ln, "is_display_math", False)
            )
            _arec(_name, "math_delta", _after - _before)
        except Exception:  # noqa: BLE001 — analytics never blocks
            pass
    _confirm_art_blocks(layout, page, tables)
    _ocr_textless_pages(layout, page, ocr)
    return layout


def _is_prose_with_inline_math(text: str) -> bool:
    """True when a line is prose carrying inline math, not display math.

    A line like "the Force or radius (sin or cos) no matter the angle" is
    a sentence that *mentions* math; promoting the whole line to a display
    equation (as the o10 "slope is the spring constant (F = kx)..." line
    would be) destroys the sentence. Three-plus ordinary words means prose.
    """
    scrubbed = re.sub(r"[Δ∇√∫∑∏∞∂θμρλπ×÷≠≤≥±→←∈∀∃_=^+\-*/\\()0-9.,;:!?\"'’‘]", " ", text)
    words = [w for w in scrubbed.split() if re.fullmatch(r"[A-Za-z]{3,}", w)]
    return len(words) >= 3


def _mark_math_lines(layout: PageLayout) -> None:
    for block in layout.blocks_in_order():
        if block.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.MATRIXED_GROUP):
            continue
        for line in block.lines:
            if line.bullet != "none" or not line.spans:
                continue
            text = line.text
            if len(text.strip()) > 120 or _is_prose_with_inline_math(text):
                continue
            # A dangling-operator led line ('+ 0.4444', '= 7.9N') is a
            # wrapped equation tail, not prose — flag it so the merge gate
            # can bridge it to its equation (same block) or rejoin can
            # (across blocks). Bullets already skipped above; em-dash
            # lead-ins stay prose.
            if re.match(r"^[=+\-×÷*/^]", text.strip()) and len(text.strip()) < 40:
                line.is_display_math = True
                for s in line.spans:
                    if s.provenance.detector == Detector.PYMUPDF:
                        s.provenance = s.provenance.model_copy(
                            update={"detector": Detector.MATH, "confidence": 0.6}
                        )
                continue
            # Whitespace-only spans carry no typography: a trailing space
            # set in another size (titles) must not read as mixed sizes.
            # Single-char spans (footnote '*', unit shards) carry no size
            # signal either: 'direction*.' promoted to display math on a
            # bogus 3-size count. Fall back to all spans when nothing else.
            content = [s for s in line.spans if s.text.strip() and s.size > 0]
            multi = [s for s in content if len(s.text.strip()) > 1]
            content = multi or content
            sizes = {round(s.size, 1) for s in content}
            dom = max(sizes) if sizes else 0.0
            # Only SMALLER shifted spans count (sub/superscripts). A
            # same-size shifted span is a layout artifact (raised label,
            # legend glyph), not formula typography — counting it promoted
            # callouts like 'in lbs.' to display equations.
            shifted = sum(
                1 for s in content
                if s.size <= 0.85 * dom
                and abs(s.baseline_shift) > 0.12 * dom
            )
            symbol_font = any(is_symbol_font(s.font) for s in line.spans if s.font)
            if (MATH_HINT_RE.search(text) or shifted > 0 or len(sizes) > 2
                    or symbol_font or line.symbol_ink):
                line.is_display_math = True
                for s in line.spans:
                    if s.provenance.detector == Detector.PYMUPDF:
                        s.provenance = s.provenance.model_copy(
                            update={"detector": Detector.MATH, "confidence": 0.7}
                        )
            if not line.is_display_math:
                # Script-only slivers: every non-space span is alphanumeric
                # and at least one carries a Pass-0 script mark — the
                # equation payload whose relation sits on a sibling line
                # ('2mv2' under 'K='). The single-char discard above exists
                # for size counting (footnote '*' promotion); marked
                # scripts ARE the signal here. Unmarked singles ('*', 'a')
                # fail the mark gate; relations/operators ('=', '/') fail
                # the alnum gate. Relative geometry only (marks + classes).
                rest = [s for s in line.spans if s.text.strip()]
                if (rest and any(getattr(s, "script_role", "none") in ("sub", "super")
                                 for s in rest)
                        and all(all(ch.isalnum() for ch in s.text if not ch.isspace())
                                for s in rest)):
                    line.is_display_math = True
                    for s in line.spans:
                        if s.provenance.detector == Detector.PYMUPDF:
                            s.provenance = s.provenance.model_copy(
                                update={"detector": Detector.MATH, "confidence": 0.6}
                            )


def _is_math_debris(text: str) -> bool:
    """True when a short non-prose line is equation debris, not a sentence.

    Pure number/operator soup ('8', '= 53.1', '0'), lone trig functions
    ('tan'), and embedded measurements ('"up", +90°': digits + operator
    with fewer than 3 ordinary words) are measurements, never prose.
    Letter-bearing lines ('magnitude 10', '5 N', '1.1.A.3', 'Page: 160')
    never match — the prose gate above already excluded real sentences,
    and this must not re-admit captions.
    """
    t = text.strip()
    if not t:
        return False
    if _SOUP_RE.match(t):
        return True
    if _TRIG_RE.match(t):
        return True
    words = [w for w in re.sub(r"[0-9]", " ", t).split() if re.fullmatch(r"[A-Za-z]{3,}", w)]
    return len(words) < 3 and bool(re.search(r"\d", t)) and bool(_MEASURE_OP_RE.search(t))


def _flag_math_debris(layout: PageLayout) -> None:
    """Flag equation debris AFTER stacked merges (never before).

    Pure soup ('8', '= 53.1'), lone trig funcs ('tan'), and embedded
    measurements ('"up", +90°') get math flags — but only after
    _mark_stacked_fractions had its chance, since flagging digits first
    would block genuine fraction rejoins (pairs require both unflagged).
    Prose was excluded by the typography pass shape: sentences and
    >120-char lines never reach debris candidacy.
    """
    for block in layout.blocks_in_order():
        if block.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP):
            continue
        for line in block.lines:
            if line.is_display_math or line.bullet != "none" or not line.spans:
                continue
            text = line.text
            if len(text.strip()) > 120 or _is_prose_with_inline_math(text):
                continue
            if _is_math_debris(text):
                line.is_display_math = True
                for s in line.spans:
                    if s.provenance.detector == Detector.PYMUPDF:
                        s.provenance = s.provenance.model_copy(
                            update={"detector": Detector.MATH, "confidence": 0.6}
                        )


def _flag_lone_symbol_shards(layout: PageLayout) -> None:
    """Flag single-letter subscript shards sitting with math ('x'/'y').

    A lone 'x' line inside a block that already holds a math line is a
    subscript shard, not prose — but only then ('J F v' blocks keep
    theirs). Shattered 'v_ox' extracts as 'o x,': single letter pairs
    with an optional second letter count too ('a'-article orphans are
    the accepted residual — a lone article inside a math block is rarer
    than a subscript shard). Single pass over the frozen math flags, so
    no cascade.
    """
    blocks = [b for b in layout.blocks_in_order()
              if b.kind not in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP)]
    has_math = [any(ln.is_display_math for ln in b.lines) for b in blocks]
    for bi, block in enumerate(blocks):
        # Neighbor context: a shattered subscript often sits in its own
        # single-line block (b10 'x' between math blocks b9/b11), so the
        # block itself may hold no math. Adjacent blocks count.
        nearby = has_math[bi] or (bi > 0 and has_math[bi - 1]) or (
            bi + 1 < len(blocks) and has_math[bi + 1])
        if not nearby:
            continue
        for line in block.lines:
            if line.is_display_math or line.bullet != "none":
                continue
            t = line.text.strip()
            if re.fullmatch(r"[A-Za-z](\s+[A-Za-z])?[,.;:]?", t):
                line.is_display_math = True
                for s in line.spans:
                    if s.provenance.detector == Detector.PYMUPDF:
                        s.provenance = s.provenance.model_copy(
                            update={"detector": Detector.MATH, "confidence": 0.55}
                        )


def _flag_subscript_shards(layout: PageLayout) -> None:
    """Flag Pass-0-marked single glyphs sitting in an equation row as math.

    A subscript shard ('o' of a_o stranded below its equation, 04d p9)
    extracts as its own line. Relative only: every span carries a
    Pass-0 sub/super mark, the text is one glyph, and the line shares
    its grid row with a display-math line. No size ratios, no overlap
    fractions. Figure-overlapping glyphs stay labels (diagram callouts
    live on art). Detected once, after stacked pairing had its chance.
    """
    figs = [b.bbox for b in layout.blocks_in_order()
            if b.kind == BlockKind.FIGURE]
    math_lines = [ln for b in layout.blocks_in_order()
                  if b.kind not in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP)
                  for ln in b.lines
                  if ln.is_display_math and ln.bullet == "none"]
    if not math_lines:
        return
    for b in layout.blocks_in_order():
        if b.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP):
            continue
        for ln in b.lines:
            if ln.is_display_math or ln.bullet != "none":
                continue
            t = ln.text.strip()
            if not re.fullmatch(r"[A-Za-z0-9][,.;:]?", t):
                continue
            spans = [s for s in ln.spans if s.text.strip()]
            if not spans or not all(
                getattr(s, "script_role", "none") in ("sub", "super") for s in spans
            ):
                continue  # full-size singles are prose ('a', 'I'); marks decide
            hit = False
            for ml in math_lines:
                if ml is ln:
                    continue
                h = min(ln.bbox[3] - ln.bbox[1], ml.bbox[3] - ml.bbox[1])
                if h <= 0:
                    continue
                if min(ln.bbox[3], ml.bbox[3]) - max(ln.bbox[1], ml.bbox[1]) <= 0.3 * h:
                    continue  # must share the equation band
                gap = ln.bbox[0] - ml.bbox[2]
                if ln.bbox[0] >= ml.bbox[0] and ln.bbox[2] <= ml.bbox[2] + 12.0:
                    gap = 0.0  # inside or at the edge counts as touching
                if gap < -2.0 or gap > 12.0:
                    continue
                hit = True
                break
            if hit and any(_overlap(ln.bbox, fb) > 0.3 for fb in figs):
                continue  # diagram callout, not a shard
            if hit:
                ln.is_display_math = True
                for s in ln.spans:
                    if s.provenance.detector == Detector.PYMUPDF:
                        s.provenance = s.provenance.model_copy(
                            update={"detector": Detector.MATH, "confidence": 0.55}
                        )


def _overlap(a: tuple, b: tuple) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    area = (a[2] - a[0]) * (a[3] - a[1])
    return ((ix1 - ix0) * (iy1 - iy0) / area) if area > 0 else 0.0


def _mark_stacked_fractions(layout: PageLayout) -> None:
    """Rejoin same-size stacked fractions into one inline-math line (D5).

    A typeset stacked fraction whose pieces share one size (no script
    geometry) extracts as two short centered lines ('8' over '6'). Left
    separate they shatter into prose shards; joined as 'num/den' the line
    reads as inline math inside its paragraph (or a display equation when
    a relation survives the merge gate). Only pairs: x-overlapped, tiny
    gap, short, non-sentence, digit/operator-bearing, clear of figure art
    (diagram labels like stacked '5N' callouts are labels, not division).
    """
    figs = [b.bbox for b in layout.blocks_in_order()
            if b.kind == BlockKind.FIGURE]
    # Row-relation map over the whole page: two relation-bearing rows
    # never stack as fraction halves (seen through relation-free slivers).
    _row_rel: dict = {}
    for _b in layout.blocks_in_order():
        for _ln in _b.lines:
            if re.search(r"[=\u2260\u2264\u2265\u2248\u221d\u2192<>]", _ln.text or ""):
                _row_rel[(int(getattr(_ln, "grid_col", -1)),
                          int(getattr(_ln, "grid_row", -1)))] = True
    for block in layout.blocks_in_order():
        if block.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP):
            continue
        if len(block.lines) < 2:
            continue
        heights = sorted(ln.bbox[3] - ln.bbox[1] for ln in block.lines if ln.bbox[3] > ln.bbox[1])
        med_h = (heights[len(heights) // 2] or 10.0) if heights else 10.0
        sizes = sorted(_size_of(ln) for ln in block.lines if _size_of(ln) > 0)
        med_size = (sizes[len(sizes) // 2] or 10.0) if sizes else 10.0
        merged: list = [block.lines[0]]
        for ln in block.lines[1:]:
            prev = merged[-1]
            if _subscript_cluster(layout.blocks_in_order(), ln, ln.bbox[0]):
                merged.append(ln)
                continue
            if _stacked_pair(prev, ln, med_h, figs, med_size, _row_rel):
                from learning_platform.pipeline.document.models import Span as _Span

                slash = _Span(text="/", bbox=ln.bbox, size=_size_of(prev),
                                grid_row=int(getattr(prev, "grid_row", -1)),
                                grid_col=int(getattr(prev, "grid_col", -1)))
                prev.spans.extend([slash, *ln.spans])
                _absorb_fraction_base(merged, prev)
                x0 = min(prev.bbox[0], ln.bbox[0]); y0 = min(prev.bbox[1], ln.bbox[1])
                x1 = max(prev.bbox[2], ln.bbox[2]); y1 = max(prev.bbox[3], ln.bbox[3])
                prev.bbox = (x0, y0, x1, y1)
                prev.is_display_math = True
                prev.symbol_ink = True
                try:
                    _bb = {tuple(float(v) for v in b) for b in (getattr(prev, "bars", []) or [])}
                    _bb.update(tuple(float(v) for v in b) for b in (getattr(ln, "bars", []) or []))
                    prev.bars = sorted(_bb)
                except Exception:  # noqa: BLE001 — bars never block detection
                    pass
            else:
                merged.append(ln)
        # Rewrite texts: stacked pieces join with '/' (vinculum = division).
        block.lines[:] = merged
    # Cross-block pairs: sliver banding strands numerator and denominator
    # in different blocks — often NON-adjacent in reading order (an
    # equation row shatters across sliver bands: 'θ= 8' | '→' | 'θ=' |
    # '8' | '6' each land apart). Same gates, same '/' join — a fraction
    # split by a column seam is still a fraction. Band-wide search: any
    # short line (≤8 chars, one side is always a fragment) seeks its
    # stacked partner in any other block within the line pitch. Real
    # columns never stack-align (no x-overlap across a ~40pt gutter), so
    # the pair geometry itself is the column proof. Each line joins at
    # most one pair; emptied blocks drop downstream with the other clears.
    order = layout.blocks_in_order()
    cheights = sorted(ln.bbox[3] - ln.bbox[1]
                      for b in order for ln in b.lines
                      if ln.bbox[3] > ln.bbox[1])
    cmed = (cheights[len(cheights) // 2] or 10.0) if cheights else 10.0
    # Span-level numerators: segment may fuse an equation row into one
    # line ('d = v t + 1 a t2'), stranding the numerator as an inline
    # SUPER span while the denominator extracts below as its own SUB
    # line. Merge the denominator into the host line right after its
    # numerator span (slash = division). Demand-driven: only when a
    # SUB single-glyph line shares the row and x0 with a SUPER span —
    # marks and grid decide, never sizes. No line is split or reordered.
    from learning_platform.pipeline.document.models import Span as _Span
    for b in order:
        if b.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP):
            continue
        for ln in list(b.lines):
            if len(ln.text.strip()) > 8:
                continue
            dspans = [s for s in ln.spans if s.text.strip()]
            if not dspans or not all(
                getattr(s, "script_role", "none") == "sub" for s in dspans
            ):
                continue
            dx0 = ln.bbox[0]
            drow = int(getattr(ln, "grid_row", -1))
            if drow < 0:
                continue
            for ob in order:
                if ob.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP):
                    continue
                for oln in list(ob.lines):
                    if oln is ln:
                        continue
                    orow = int(getattr(oln, "grid_row", -1))
                    if orow < 0 or abs(orow - drow) > 1:
                        continue  # adjacent rows: a hanging denominator
                    # overlaps the next band; the marks carry the relation
                    if int(getattr(oln, "grid_col", -1)) >= 0 and int(getattr(ln, "grid_col", -1)) >= 0 \
                            and int(getattr(oln, "grid_col", -1)) != int(getattr(ln, "grid_col", -1)):
                        continue  # grid bounds: same column only
                    if any(getattr(_s, "is_marker", False) for _s in oln.spans) \
                            or any(getattr(_s, "is_marker", False) for _s in ln.spans):
                        continue  # markers never join fraction ink
                    for si, s in enumerate(list(oln.spans)):
                        if not s.text.strip() or getattr(s, "script_role", "none") != "super":
                            continue
                        if abs(s.bbox[0] - dx0) > 1.5:
                            continue
                        if not (s.bbox[1] <= ln.bbox[1] + 1.0 and s.bbox[3] >= ln.bbox[1] - 3.0):
                            continue  # numerator sits above, touching the denominator
                        # Fraction-shaped only: single glyphs on both sides,
                        # with a digit in the pair or an equation host ('='
                        # or math-flagged). A prose SUPER glyph over a
                        # subscript ('m' over 's2') is never division.
                        if len(s.text.strip()) != 1 or len(ln.text.strip()) != 1:
                            continue
                        if not (re.search(r"[0-9]", s.text + ln.text)
                                or "=" in oln.text or oln.is_display_math):
                            continue
                        # A stack glued to a base letter is that letter's
                        # script cluster (v_o^2), never a standalone
                        # fraction — the shared cluster veto decides.
                        if _subscript_cluster(order, ln, s.bbox[0]):
                            continue
                        if any(_overlap(ln.bbox, fb) > 0.3 for fb in figs):
                            continue
                        slash = _Span(text="/", bbox=ln.bbox, size=s.size,
                                        grid_row=int(getattr(oln, "grid_row", -1)),
                                        grid_col=int(getattr(oln, "grid_col", -1)))
                        oln.spans[si + 1:si + 1] = [slash, *ln.spans]
                        x0 = min(oln.bbox[0], ln.bbox[0]); y0 = min(oln.bbox[1], ln.bbox[1])
                        x1 = max(oln.bbox[2], ln.bbox[2]); y1 = max(oln.bbox[3], ln.bbox[3])
                        oln.bbox = (x0, y0, x1, y1)
                        oln.is_display_math = True
                        oln.symbol_ink = True
                        try:
                            _bb = {tuple(float(v) for v in b) for b in (getattr(oln, "bars", []) or [])}
                            _bb.update(tuple(float(v) for v in b) for b in (getattr(ln, "bars", []) or []))
                            oln.bars = sorted(_bb)
                        except Exception:  # noqa: BLE001 — bars never block detection
                            pass
                        b.lines.remove(ln)
                        break
                    else:
                        continue
                    break
    csizes = sorted(_size_of(ln) for b in order for ln in b.lines
                    if _size_of(ln) > 0)
    cmed_size = (csizes[len(csizes) // 2] or 10.0) if csizes else 10.0
    cands: list = []
    shorts: list = []
    for b in order:
        if b.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP):
            continue
        for ln in b.lines:
            if not ln.text.strip():
                continue
            cands.append((b, ln))
            if len(ln.text.strip()) <= 8:
                shorts.append((b, ln))
    consumed: set = set()
    for b, ln in cands:
        if id(ln) in consumed or not ln.text.strip():
            continue
        if len(ln.text.strip()) > 25:
            # Long sentences pair only as suffix denominators onto them
            # (is_stacked_suffix inside _stacked_pair); the daylight path
            # already rejects prose. Skip the scan, keep it cheap.
            pass
        best = None
        for ob, oln in shorts:
            if ob is b or id(oln) in consumed or oln is ln:
                continue
            if not oln.text.strip():
                continue
            # b below a only: the denominator sits under its numerator.
            if oln.bbox[1] < ln.bbox[1] - 1.0:
                continue
            if oln.bbox[1] - ln.bbox[3] > cmed:
                continue
            if _subscript_cluster(order, oln, oln.bbox[0]):
                continue
            if _stacked_pair(ln, oln, cmed, figs, cmed_size, _row_rel):
                best = (ob, oln)
                break
        if best is None:
            continue
        ob, oln = best
        from learning_platform.pipeline.document.models import Span as _Span

        slash = _Span(text="/", bbox=oln.bbox, size=_size_of(ln),
                        grid_row=int(getattr(ln, "grid_row", -1)),
                        grid_col=int(getattr(ln, "grid_col", -1)))
        ln.spans.extend([slash, *oln.spans])
        x0 = min(ln.bbox[0], oln.bbox[0]); y0 = min(ln.bbox[1], oln.bbox[1])
        x1 = max(ln.bbox[2], oln.bbox[2]); y1 = max(ln.bbox[3], oln.bbox[3])
        ln.bbox = (x0, y0, x1, y1)
        ln.is_display_math = True
        ln.symbol_ink = True
        try:
            _bb = {tuple(float(v) for v in b) for b in (getattr(ln, "bars", []) or [])}
            _bb.update(tuple(float(v) for v in b) for b in (getattr(oln, "bars", []) or []))
            ln.bars = sorted(_bb)
        except Exception:  # noqa: BLE001 — bars never block detection
            pass
        b.bbox = (
            min(b.bbox[0], ob.bbox[0]), min(b.bbox[1], ob.bbox[1]),
            max(b.bbox[2], ob.bbox[2]), max(b.bbox[3], ob.bbox[3]),
        )
        ob.lines.remove(oln)
        consumed.add(id(ln))
        consumed.add(id(oln))


def _absorb_fraction_base(merged: list, frac) -> None:
    """Prepend an immediately-preceding full-size base token ('1' + 'm/s').

    An inline stacked fraction reads 'base num/den' ('1 m/s'): the base is
    its own native line (full size, ≤6 chars, touching x-gap, y-overlap).
    Absorbing it here (space-joined) keeps the fraction whole instead of
    stranding '1' as a shard that later glues to the wrong neighbor.
    """
    if len(merged) < 2:
        return
    base = merged[-2]
    if base is merged[-1]:
        return
    if base.bullet != "none" or base.is_display_math:
        return
    bt = base.text.strip()
    if not bt or len(bt) > 6 or _is_prose_with_inline_math(bt):
        return
    gap = frac.bbox[0] - base.bbox[2]
    y_ov = min(base.bbox[3], frac.bbox[3]) - max(base.bbox[1], frac.bbox[1])
    h_min = min(base.bbox[3] - base.bbox[1], frac.bbox[3] - frac.bbox[1])
    if not (h_min > 0 and -2.0 <= gap <= 4.0 and y_ov > 0.3 * h_min):
        return
    from learning_platform.pipeline.document.models import Span as _Span

    frac.spans[0:0] = [*base.spans, _Span(text=" ", bbox=base.bbox, size=_size_of(base))]
    x0 = min(base.bbox[0], frac.bbox[0]); y0 = min(base.bbox[1], frac.bbox[1])
    x1 = max(base.bbox[2], frac.bbox[2]); y1 = max(base.bbox[3], frac.bbox[3])
    frac.bbox = (x0, y0, x1, y1)
    try:
        _bb = {tuple(float(v) for v in b) for b in (getattr(frac, "bars", []) or [])}
        _bb.update(tuple(float(v) for v in b) for b in (getattr(base, "bars", []) or []))
        frac.bars = sorted(_bb)
    except Exception:  # noqa: BLE001 — bars never block detection
        pass
    del merged[-2]


def _size_of(line) -> float:
    sizes = sorted(s.size for s in line.spans if s.size > 0)
    return sizes[len(sizes) // 2] if sizes else 10.0


def _line_med_size_nonnempty(ln) -> float:
    sizes = sorted(s.size for s in ln.spans if s.size > 0 and s.text.strip())
    return sizes[len(sizes) // 2] if sizes else 0.0


def _pass0_fraction_stack(a, b) -> bool:
    """SUPER-over-SUB same-x0 pair from Pass-0 marks. Relative only.

    The numerator rides above its row baseline, the denominator hangs
    below it, sharing x0 with vertical touch. Sizes never consulted:
    6.3pt and 8.9pt halves mark identically. Same-level pairs ('o'
    over 'x' subscript clusters, both SUB) are never fractions.
    """
    try:
        sa = [s for s in a.spans if s.text.strip()]
        sb = [s for s in b.spans if s.text.strip()]
        if not sa or not sb:
            return False
        if not all(getattr(s, "script_role", "none") == "super" for s in sa):
            return False
        if not all(getattr(s, "script_role", "none") == "sub" for s in sb):
            return False
        narrow = min(a.bbox[2] - a.bbox[0], b.bbox[2] - b.bbox[0])
        if narrow <= 0:
            return False
        if min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0]) < 0.5 * narrow:
            return False
        if a.bbox[1] > b.bbox[1]:
            return False
        tall = max(a.bbox[3] - a.bbox[1], b.bbox[3] - b.bbox[1])
        return (b.bbox[1] - a.bbox[3]) <= 1.0 * tall
    except Exception:  # noqa: BLE001 — marks never break detection
        return False


def _subscript_cluster(order, denom, stack_x0: float) -> bool:
    """True when a marked-SUB denominator line is a script cluster, not a
    fraction half: a full-size single letter sits left-adjacent in its
    own band (v_o^2 — the 'o' hangs under 'v', the SUPER '2' rides the
    same base). Standalone stacks ('1' over '2' between operators) have
    no base letter and still pair. Pure position + marks, never sizes:
    the base must share the denominator's band and touch its left.
    """
    dspans = [s for s in denom.spans if s.text.strip()]
    if len(dspans) != 1:
        return False
    if getattr(dspans[0], "script_role", "none") != "sub":
        return False
    y0 = min(s.bbox[1] for s in dspans)
    y1 = max(s.bbox[3] for s in dspans)
    if y1 <= y0:
        return False
    for ob in order:
        if ob.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING, BlockKind.MATRIXED_GROUP):
            continue
        for oln in ob.lines:
            for q in oln.spans:
                qt = q.text.strip().replace("\u20d7", "")
                if not qt or getattr(q, "script_role", "none") != "none":
                    continue
                if len(qt) != 1 or not qt.isalpha():
                    continue
                if q.bbox[2] > stack_x0:
                    continue
                qh = q.bbox[3] - q.bbox[1]
                if qh <= 0 or stack_x0 - q.bbox[2] > 0.5 * qh:
                    continue
                if min(q.bbox[3], y1) - max(q.bbox[1], y0) <= 0.4 * min(qh, y1 - y0):
                    continue
                return True
    return False


def _stacked_pair(a, b, med_h: float, figs: list, med_size: float = 0.0,
                  row_rel: dict | None = None) -> bool:
    """Stacked fraction halves: SUPER-over-SUB at the same x0 with touch.

    Geometry first (Pass-0 marks when present, legacy gap/x-overlap
    otherwise — never absolute sizes); text labels (relation veto,
    length, prose, combo) and the figure guard still dispose.
    row_rel maps (grid_col, grid_row) → True when the row carries
    relation ink: two relation-bearing rows never stack (p6 v=/a=
    display rows, seen through their relation-free slivers); a complete
    head keeps its relation-free halves (W keeps its ½). Without the map
    each line speaks for itself (both-lines-bear-relations veto only).
    """
    if a.bullet != "none" or b.bullet != "none":
        return False
    # Marker-led lines (list `o` extraction missed as bullet) are labels,
    # never fraction halves: their leading glyph must not become ink.
    for _ln in (a, b):
        for _s in _ln.spans:
            _t = (_s.text or "").strip()
            if not _t:
                continue
            if getattr(_s, "is_marker", False):
                return False
            break
    ta, tb = a.text.strip(), b.text.strip()
    if not ta or not tb:
        return False
    # Grid bounds: stacked halves sit in adjacent rows. Same-row pairs
    # and column seams route to row logic, never stacking.
    _ar, _br = int(getattr(a, "grid_row", -1)), int(getattr(b, "grid_row", -1))
    _ac, _bc = int(getattr(a, "grid_col", -1)), int(getattr(b, "grid_col", -1))
    if _ar >= 0 and _br >= 0 and _ac >= 0 and _bc >= 0:
        if _ac != _bc or abs(_br - _ar) != 1:
            return False
    # Two relation-bearing rows never stack as fraction halves (p6's
    # v=/a= display rows); a complete head keeps its relation-free
    # halves (W keeps its ½). Row-mates count: a sliver like `Δx` is
    # relation-free while its row-mate `v=` is not — the row map (when
    # supplied) carries that; otherwise each line speaks for itself.
    # Lifted only for a dangling-operator bridge.
    _rel = re.search(r"[=→<>≤≥]", tb)
    if _rel and re.search(r"[A-Za-z0-9]", tb[:_rel.start()]) and re.search(r"[A-Za-z0-9]", tb[_rel.end():]):
        return False
    _OP_EDGE = re.compile(r"[+\-\u2212\u00d7\u00f7*/\u221d]\s*$")
    _OP_START = re.compile(r"^\s*[+\-\u2212\u00d7\u00f7*/\u221d]")
    _bridged = bool(_OP_EDGE.search(ta)) or bool(_OP_START.match(tb))
    if not _bridged:
        if row_rel is not None:
            _ra = row_rel.get((_ac, _ar), False)
            _rb = row_rel.get((_bc, _br), False)
        else:
            _pat = re.compile(r"[=\u2260\u2264\u2265\u2248\u221d\u2192<>]")
            _ra, _rb = bool(_pat.search(ta)), bool(_pat.search(tb))
        if _ra and _rb:
            return False
    # Pass-0 marks prove the stack at any size: a SUPER numerator over a
    # SUB denominator at the same x0 with vertical touch is a fraction.
    # Skips the suffix/fullsize/math-flag/gap gates below; the text
    # labels and the figure guard still apply.
    _marked = _pass0_fraction_stack(a, b)
    _suffix, fullsize = False, False
    if _marked:
        narrow = min(a.bbox[2] - a.bbox[0], b.bbox[2] - b.bbox[0])
        if narrow <= 0:
            return False
        x_ov = min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0])
        gap = b.bbox[1] - a.bbox[3]
    else:
        # Suffix form first: a denominator stacked onto a fused sentence
        # line has a meaningless union-box gap — overlap geometry is the
        # signal. Suffix pairs are full-size ink; small stacks are
        # super/subscripts owned by inline assembly, never division.
        sa, sb = _line_med_size_nonnempty(a), _line_med_size_nonnempty(b)
        fullsize = (
            med_size > 0 and sa >= 0.7 * med_size and sb >= 0.7 * med_size
        )
        _suffix = is_stacked_suffix(a.bbox, b.bbox, len(tb))
        if _suffix and fullsize:
            for fb in figs:
                if _overlap(a.bbox, fb) > 0.3 or _overlap(b.bbox, fb) > 0.3:
                    return False
            return True
        # Math flags gate daylight pairs (equation debris must not fuse),
        # but not full-size touching stacks. Small stacks stay gated.
        if (a.is_display_math or b.is_display_math) and not fullsize:
            return False
        gap = b.bbox[1] - a.bbox[3]
        narrow = min(a.bbox[2] - a.bbox[0], b.bbox[2] - b.bbox[0])
        if narrow <= 0:
            return False
        x_ov = min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0])
        # Overlap-tolerant floor: a denominator hanging mostly below its
        # row overlaps it deeply (gap < -1). Same-band side-by-side lines
        # are x-disjoint (or long/prose-guarded) — x-overlap plus the
        # tight/combo gates below stay the real guards.
        if not -0.5 * med_h <= gap <= 0.8 * med_h:
            return False
        if x_ov < 0.5 * narrow:
            return False
        # Same-band interleave is not stacking: a denominator candidate
        # deep inside its numerator's band at shifted x-centers is a
        # subscript shard in the same row (subscript clusters share the
        # sentence band), never a stacked half. True stacks share
        # x-centers or stand clear below; suffix geometry already
        # proved stacking. Relative to the pair's own width, never points.
        _ca = (a.bbox[0] + a.bbox[2]) / 2.0
        _cb = (b.bbox[0] + b.bbox[2]) / 2.0
        _ah = a.bbox[3] - a.bbox[1]
        _bh = b.bbox[3] - b.bbox[1]
        if (not _suffix and gap < 0.0
                and min(a.bbox[3], b.bbox[3]) - max(a.bbox[1], b.bbox[1]) > 0.3 * min(_ah, _bh)
                and abs(_ca - _cb) > 0.5 * narrow):
            return False
    # A stacked single glyph ('s' under sentence-ending '...10m') is a
    # fraction denominator, not a caption — even when its partner is a
    # prose line. Length and prose guards lift for touching stacks (gap
    # ≤ 0; the figure guard below still applies); a glyph floating below
    # with daylight ('Second'/'y') is a caption stack and still routes to
    # labels.
    # Same-band shards share y with their host (a stacked suffix hangs
    # below its row); true halves only touch. Relative to the pair's
    # own height, never points.
    y_ovl = min(a.bbox[3], b.bbox[3]) - max(a.bbox[1], b.bbox[1])
    y_tol = 0.15 * min(a.bbox[3] - a.bbox[1], b.bbox[3] - b.bbox[1])
    tight_suffix = (
        min(len(ta), len(tb)) <= 4 and x_ov >= 0.5 * narrow
        and gap <= 0.0 and b.bbox[0] <= a.bbox[2] + 4.0
        and (y_ovl <= y_tol or _suffix)
    )
    if tight_suffix:
        pass
    elif len(ta) > 25 or len(tb) > 25:
        return False
    elif _is_prose_with_inline_math(ta) or _is_prose_with_inline_math(tb):
        return False
    else:
        # Fraction pieces: digits/operators, or tiny alpha stacks
        # ('m'/'s' beside a full-size '1' — unit fractions extract as small
        # letters). Longer alpha stacks ('Second'/'y') are wrapped
        # words, never division.
        combo = ta + tb
        if not re.search(r"[\d+\-×÷*/^()]", combo):
            if not (len(ta) <= 3 and len(tb) <= 3
                    and re.fullmatch(r"[A-Za-z]+", combo)):
                return False
    for fb in figs:
        if _overlap(a.bbox, fb) > 0.3 or _overlap(b.bbox, fb) > 0.3:
            return False
    return True


def _ocr_textless_pages(layout: PageLayout, page, ocr: OcrProvider | None) -> None:
    """OCR image regions that hold no native text (scans, embedded panels).

    Native ink always wins where it exists — OCR only fills voids. A figure
    region whose bbox intersects no text line is rendered and OCRed, and the
    recovered lines become a PROSE block right after the figure. On a fully
    textless page every figure is a void, so scans are covered as a special
    case. Spans carry detector=OCR with the recognizer score as confidence.
    """
    from learning_platform.pipeline.document.models import Block, Line, Span, SpanProvenance
    from learning_platform.pipeline.document.models import BlockKind as _Kind
    from learning_platform.pipeline.document.models import Detector as _Det
    from learning_platform.pipeline.document.models import FigureLabel

    if any(b.lines for b in layout.blocks_in_order()):
        text_boxes = [
            ln.bbox for b in layout.blocks_in_order() for ln in b.lines
        ]
    else:
        text_boxes = []
    figures = [b for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]
    figures = [b for b in figures if (b.bbox[2] - b.bbox[0]) * (b.bbox[3] - b.bbox[1]) > 40.0 * 40.0]
    # Only voids: a figure overlapping native text needs no OCR.
    voids = [
        b for b in figures
        if not any(_overlap(ln_box, b.bbox) > 0.0 for ln_box in text_boxes)
    ]
    if not voids:
        return
    if ocr is None:
        from learning_platform.pipeline.document.ocr_provider import TorchRapidOcrProvider

        ocr = TorchRapidOcrProvider(line_filter=english_line_filter)
    try:
        import pymupdf
    except Exception:  # noqa: BLE001 — no renderer, no OCR
        return
    scale = 2.0
    for fig in voids:
        try:
            pix = page.get_pixmap(
                matrix=pymupdf.Matrix(scale, scale),
                clip=pymupdf.Rect(*fig.bbox),
            )
            png = pix.tobytes("png")
            found = ocr.ocr_region(png)
        except Exception:  # noqa: BLE001 — OCR failure degrades, never blocks
            _LOG.debug("OCR failed for figure region", exc_info=True)
            continue
        if not found:
            continue
        lines: list[Line] = []
        labels: list[tuple[str, tuple]] = []
        for text, (x0, y0, x1, y1) in found:
            box = (
                fig.bbox[0] + x0 / scale, fig.bbox[1] + y0 / scale,
                fig.bbox[0] + x1 / scale, fig.bbox[1] + y1 / scale,
            )
            # OCR lines earn prose: sentence-like text flows; diagram
            # fragments (panel numbers, point labels, symbol soup) are figure
            # labels, never paragraphs. OCR confusions (θ→0) then land in
            # labels — small blast radius — instead of corrupting sentences.
            if _is_prose_with_inline_math(text):
                span = Span(
                    text=text, bbox=box, size=10.0,
                    provenance=SpanProvenance(detector=_Det.OCR, confidence=0.7),
                )
                lines.append(Line(spans=[span], bbox=box))
            elif text.strip():
                labels.append((text.strip(), box))
        for text, box in labels:
            fig.labels.append(FigureLabel(text=text, bbox=box, overlap=1.0))
        if not lines:
            continue
        if not lines:
            continue
        xs = [ln.bbox[0] for ln in lines] + [ln.bbox[2] for ln in lines]
        ys = [ln.bbox[1] for ln in lines] + [ln.bbox[3] for ln in lines]
        block = Block(
            kind=_Kind.PROSE, lines=lines,
            bbox=(min(xs), min(ys), max(xs), max(ys)),
            role_confidence=0.6,
        )
        for col in layout.columns:
            if fig in col.blocks:
                col.blocks.insert(col.blocks.index(fig) + 1, block)
                break


def _confirm_art_blocks(layout: PageLayout, page, tables: TableStructureProvider) -> None:
    try:
        grids = tables.grids(page)
    except Exception:  # noqa: BLE001 — provider failure degrades, never blocks
        _LOG.debug("table provider failed; art blocks stay unresolved")
        return
    for block in layout.blocks_in_order():
        if block.kind not in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.MATRIXED_GROUP):
            continue
        bx = block.bbox
        area = max((bx[2] - bx[0]) * (bx[3] - bx[1]), 1.0)
        best = 0.0
        for g in grids:
            gb = g.get("bbox") or (0, 0, 0, 0)
            ix0, iy0 = max(bx[0], gb[0]), max(bx[1], gb[1])
            ix1, iy1 = min(bx[2], gb[2]), min(bx[3], gb[3])
            if ix1 > ix0 and iy1 > iy0:
                best = max(best, (ix1 - ix0) * (iy1 - iy0) / area)
        if block.kind == BlockKind.TABLE and best > 0.3:
            block.role_confidence = max(block.role_confidence, 0.85)
            block.unresolved = False
