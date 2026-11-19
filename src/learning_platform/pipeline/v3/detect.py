"""Pipeline 3 Stage 2 — detect (spec §4).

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

from learning_platform.pipeline.v3.markers import is_stacked_suffix, is_symbol_font
from learning_platform.pipeline.v3.models import (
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


class FindTablesProvider:
    """Native lattice tables via PyMuPDF find_tables (no ML, no new dep).

    Default table structure provider: line-strict strategies + ≥2×2 filter
    (see tables.find_table_regions). The drawing-grid provider stays as a
    fallback for pages where find_tables finds nothing.
    """

    def grids(self, page) -> list[dict]:
        from learning_platform.pipeline.v3.tables import find_table_regions

        regs = find_table_regions(page)
        if regs:
            return regs
        return DrawingGridProvider().grids(page)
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
            if w > 30.0 and h > 20.0:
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


def detect_page(
    layout: PageLayout,
    page,
    ocr: OcrProvider | None = None,
    tables: TableStructureProvider | None = None,
) -> PageLayout:
    """Annotate math candidacy + confirm art blocks. Never moves lines."""
    tables = tables or FindTablesProvider()
    _mark_math_lines(layout)
    _mark_stacked_fractions(layout)
    _flag_math_debris(layout)
    _flag_lone_symbol_shards(layout)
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
        if block.kind in (BlockKind.FIGURE, BlockKind.TABLE):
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
        if block.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING):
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
              if b.kind not in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING)]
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
    for block in layout.blocks_in_order():
        if block.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING):
            continue
        if len(block.lines) < 2:
            continue
        heights = sorted(ln.bbox[3] - ln.bbox[1] for ln in block.lines if ln.bbox[3] > ln.bbox[1])
        med_h = (heights[len(heights) // 2] or 10.0) if heights else 10.0
        merged: list = [block.lines[0]]
        for ln in block.lines[1:]:
            prev = merged[-1]
            if _stacked_pair(prev, ln, med_h, figs):
                from learning_platform.pipeline.v3.models import Span as _Span

                slash = _Span(text="/", bbox=ln.bbox, size=_size_of(prev))
                prev.spans.extend([slash, *ln.spans])
                _absorb_fraction_base(merged, prev)
                x0 = min(prev.bbox[0], ln.bbox[0]); y0 = min(prev.bbox[1], ln.bbox[1])
                x1 = max(prev.bbox[2], ln.bbox[2]); y1 = max(prev.bbox[3], ln.bbox[3])
                prev.bbox = (x0, y0, x1, y1)
                prev.is_display_math = True
                prev.symbol_ink = True
            else:
                merged.append(ln)
        # Rewrite texts: stacked pieces join with '/' (vinculum = division).
        block.lines[:] = merged
    # Cross-block pairs: sliver banding strands numerator and denominator
    # in adjacent blocks ('2' | 's', 'd' | 't'). Same gates, same '/'
    # join — a fraction split by a column seam is still a fraction.
    # Pairs only (last line of one block + first line of the next);
    # emptied blocks drop downstream with the other clears. The sweep is
    # page-wide (not per-column): a seam can strand the halves in
    # different sliver bands ('2 m' in one band, stacked 's' in the
    # next). Real columns never stack-align (no x-overlap across a
    # ~40pt gutter), so the pair geometry itself is the column proof.
    order = layout.blocks_in_order()
    cheights = sorted(ln.bbox[3] - ln.bbox[1]
                      for b in order for ln in b.lines
                      if ln.bbox[3] > ln.bbox[1])
    cmed = (cheights[len(cheights) // 2] or 10.0) if cheights else 10.0
    for a, b in zip(order, order[1:]):
        if not a.lines or not b.lines:
            continue
        if a.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING):
            continue
        if b.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.HEADING):
            continue
        if _stacked_pair(a.lines[-1], b.lines[0], cmed, figs):
                prev = a.lines[-1]
                ln = b.lines[0]
                from learning_platform.pipeline.v3.models import Span as _Span

                slash = _Span(text="/", bbox=ln.bbox, size=_size_of(prev))
                prev.spans.extend([slash, *ln.spans])
                x0 = min(prev.bbox[0], ln.bbox[0]); y0 = min(prev.bbox[1], ln.bbox[1])
                x1 = max(prev.bbox[2], ln.bbox[2]); y1 = max(prev.bbox[3], ln.bbox[3])
                prev.bbox = (x0, y0, x1, y1)
                prev.is_display_math = True
                prev.symbol_ink = True
                a.bbox = (
                    min(a.bbox[0], b.bbox[0]), min(a.bbox[1], b.bbox[1]),
                    max(a.bbox[2], b.bbox[2]), max(a.bbox[3], b.bbox[3]),
                )
                del b.lines[0]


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
    from learning_platform.pipeline.v3.models import Span as _Span

    frac.spans[0:0] = [*base.spans, _Span(text=" ", bbox=base.bbox, size=_size_of(base))]
    x0 = min(base.bbox[0], frac.bbox[0]); y0 = min(base.bbox[1], frac.bbox[1])
    x1 = max(base.bbox[2], frac.bbox[2]); y1 = max(base.bbox[3], frac.bbox[3])
    frac.bbox = (x0, y0, x1, y1)
    del merged[-2]


def _size_of(line) -> float:
    sizes = sorted(s.size for s in line.spans if s.size > 0)
    return sizes[len(sizes) // 2] if sizes else 10.0


def _stacked_pair(a, b, med_h: float, figs: list) -> bool:
    if a.bullet != "none" or b.bullet != "none":
        return False
    if a.is_display_math or b.is_display_math:
        return False
    ta, tb = a.text.strip(), b.text.strip()
    if not ta or not tb:
        return False
    # Suffix form first: a denominator stacked onto a fused sentence line
    # has a meaningless union-box gap — overlap geometry is the signal.
    # (Tight-gap form is computed after the gap guard below.)
    if is_stacked_suffix(a.bbox, b.bbox, len(tb)):
        for fb in figs:
            if _overlap(a.bbox, fb) > 0.3 or _overlap(b.bbox, fb) > 0.3:
                return False
        return True
    gap = b.bbox[1] - a.bbox[3]
    if not -1.0 <= gap <= 0.8 * med_h:
        return False
    narrow = min(a.bbox[2] - a.bbox[0], b.bbox[2] - b.bbox[0])
    if narrow <= 0:
        return False
    x_ov = min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0])
    if x_ov < 0.5 * narrow:
        return False
    # A stacked single glyph ('s' under sentence-ending '...10m') is a
    # fraction denominator, not a caption — even when its partner is a
    # prose line. Length and prose guards lift for touching stacks (gap ≤
    # 0; the figure guard below still applies); a glyph floating below
    # with daylight ('Second'/'y') is a caption stack and still routes to
    # labels. Suffix form covers denominators stacked onto a fused
    # sentence line (union boxes hide the original gap).
    tight_suffix = (
        min(len(ta), len(tb)) <= 4 and x_ov >= 0.5 * narrow
        and gap <= 0.0 and b.bbox[0] <= a.bbox[2] + 4.0
    ) or is_stacked_suffix(a.bbox, b.bbox, len(tb))
    if tight_suffix:
        pass
    elif len(ta) > 25 or len(tb) > 25:
        return False
    elif _is_prose_with_inline_math(ta) or _is_prose_with_inline_math(tb):
        return False
    else:
        # Fraction pieces: digits/operators, or tiny alpha stacks ('m'/'s'
        # beside a full-size '1' — unit fractions extract as small letters).
        # Longer alpha stacks ('Second'/'y') are wrapped words, never division.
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
    from learning_platform.pipeline.v3.models import Block, Line, Span, SpanProvenance
    from learning_platform.pipeline.v3.models import BlockKind as _Kind
    from learning_platform.pipeline.v3.models import Detector as _Det
    from learning_platform.pipeline.v3.models import FigureLabel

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
        from learning_platform.pipeline.v3.ocr_provider import TorchRapidOcrProvider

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
        if block.kind not in (BlockKind.FIGURE, BlockKind.TABLE):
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
