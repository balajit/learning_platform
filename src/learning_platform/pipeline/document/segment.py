"""Document pipeline Stage 1 — segment.

PyMuPDF spans → Lines (y-bands within column bands) → Blocks (gap/rule/
style separated) + column banding. Geometry only: block *kinds* here are
provisional guesses (prose / bullet-list / heading); figure/table art
regions are recorded as blocks with no lines; DETECT annotates, RESOLVE
assigns final roles. Never drops ink: every span lands in exactly one line.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

from learning_platform.pipeline.document.analytics import record as _arec
from learning_platform.pipeline.document.grid import grid_block_break as _grid_block_break
from learning_platform.pipeline.document.profile import (
    arrow_top_above,
    arrow_top_below,
    arrow_x_overlap,
    art_contain,
    ART_IOU_RATIO,
    art_max_span,
    art_min_h,
    art_min_w,
    art_outlier,
    ART_REGION_OVERLAP_RATIO,
    band_lone,
    band_merge_gap,
    band_pad,
    bar_assign_band,
    block_gap_clamp,
    BODY_SIZE_DRIFT_FRAC,
    break_min,
    break_native,
    cancel_len_max,
    cancel_len_min,
    cancel_steep,
    census_body_x,
    census_rail_x0,
    census_rail_x1,
    CHROME_MAX_LEN,
    col_assign_snap,
    col_assign_tol,
    decoration_gap_tol,
    decoration_over,
    decoration_overlap,
    decoration_tight,
    decoration_under,
    decoration_weight_floor,
    decoration_weight,
    DEGENERATE_MED_H_PT,
    DEGENERATE_PAGE_H_PT,
    DEGENERATE_PAGE_W_PT,
    ART_ROW_GUTTER_RATIO,
    ART_STACK_GAP_RATIO,
    ART_STACK_XOVERLAP_RATIO,
    equation_row_w,
    equation_row_x,
    figure_band_tol,
    figure_pad,
    FULL_WIDTH_FRACTION,
    furniture_body_w,
    furniture_col,
    furniture_foot_top,
    furniture_foot_x,
    furniture_head_top,
    furniture_head_x,
    FURNITURE_LABEL_MAX_CHARS,
    furniture_partner_dist,
    furniture_rail_x,
    furniture_repeat_x,
    furniture_title_top,
    furniture_title_x,
    furniture_top,
    seg_row_vgap_max,
    grid_row_vgap_min,
    grid_row_xoverlap,
    stack_touch_tol,
    head_pitch,
    HEAD_SCAN_WINDOW_CHARS,
    indent_noise,
    indent_subord,
    inset_band,
    INSET_BAND_RATIO,
    LABEL_MAX_LEN_CHARS,
    MARKER_MERGE_X_MAX_PT,
    MARKER_MERGE_X_MIN_PT,
    marker_merge_y,
    MATH_TRACK_ATOM_MAX_LEN,
    MATH_TRACK_CHARS,
    MATRIXED_FURNITURE_TOP_ROWS,
    MATRIXED_MIN_COLS,
    matrixed_overlap,
    merge_overlap,
    MERGE_SAME_SIZE_DRIFT_FRAC,
    merge_space,
    merge_x,
    panel_min_weight_h,
    panel_min_weight_w,
    PROFILE_MIN_GAPS,
    QUORUM_MIN_COUNT,
    rejoin_break_gap,
    rejoin_break_gap_unit,
    rejoin_break_med,
    rejoin_daylight,
    rejoin_gap_ceil,
    rejoin_gap_floor,
    REJOIN_HEADING_MAX_LEN,
    rejoin_heading_size,
    rejoin_indent_step,
    REJOIN_MIN_TEXT_LEN,
    rejoin_samex,
    REJOIN_SIZE_DRIFT_FRAC,
    REJOIN_STUB_MAX_LEN,
    rejoin_style_gap,
    RHYTHM_MAX_RATIO,
    ROLE_CONF_UNRESOLVED,
    row_join_gap,
    rowonly_pad,
    RULE_CROSS_COVER_FRAC,
    rule_cross_edge,
    rule_min_len,
    script_shift_tol,
    script_size_floor,
    sort_same_band_y,
    sort_x_tol,
    stacked_gap_below,
    STACKED_MAX_LEN,
    stacked_x_overlap,
    stitch_tol,
    stroke_slop_limit,
    strike_band,
    strike_center,
    strike_mid,
    strike_overlap,
    TABLE_COVERAGE_MIN_FRAC,
    TABLE_MIN_LINES,
    table_pad,
    TWIN_ROUND_NDIGITS,
    vertical_run_aspect,
    vertical_run_tall,
    vote_x,
    zone_pad,
)

if TYPE_CHECKING:
    from learning_platform.pipeline.document.models import MatrixedGroup

# Cross-page repeating header/footer cache — stores line refs for retroactive marking.
# Keyed (doc_id, normalized text): repeats elect per document, so one
# document's running head never marks another document's body.
# doc_id None is the shared process-global bucket (single-page and
# legacy callers); production passes the document path.
_SEEN_TOP: dict = {}
_SEEN_BOT: dict = {}

def clear_furniture_cache(doc_id=None) -> None:
    if doc_id is None:
        _SEEN_TOP.clear()
        _SEEN_BOT.clear()
        return
    for _c in (_SEEN_TOP, _SEEN_BOT):
        for _k in [k for k in _c
                   if isinstance(_k, tuple) and _k and _k[0] == doc_id]:
            del _c[_k]

def _furniture_keeper(lst: list) -> object | None:
    """Elect the one canonical instance among repeating furniture lines.

    Largest/boldest wins (aligns with the within-page title rule); earliest
    in document order breaks ties, so identical running heads keep their
    first occurrence. Generic: size/bold/order only, never content.
    """
    def _key(pair):
        i, ln = pair
        try:
            sizes = [s.size for s in (ln.spans or [])
                     if (s.text or "").strip() and s.size > 0]
        except Exception:
            sizes = []
        try:
            bold = any(bool(getattr(s, "is_bold", False)) for s in (ln.spans or [])
                       if (s.text or "").strip())
        except Exception:
            bold = False
        return (-(max(sizes) if sizes else 0.0), -int(bold), i)

    if not lst:
        return None
    return sorted(enumerate(lst), key=_key)[0][1]


def _mark_furniture(ln, role: str) -> None:
    ln.furniture_role = role  # type: ignore
    for s in (ln.spans or []):
        s.furniture_role = role  # type: ignore


def _clear_furniture(ln) -> None:
    ln.furniture_role = "none"  # type: ignore
    for s in (ln.spans or []):
        s.furniture_role = "none"  # type: ignore


def finalize_furniture(layouts: list, doc_id=None) -> None:
    """Document-level repetition: a top/bottom candidate repeating on ≥2 pages
    at similar x is furniture — but only after the first occurrence.

    First-wins: the elected keeper (largest/boldest, earliest on ties) keeps
    ``furniture_role="none"`` so the masthead survives once; later repeats
    are marked header/footer and dropped below. Body-positioned lines never
    enter the repetition cache, so chapter/body text is never furniture.
    No y/pt for non-math."""
    # Use _SEEN_TOP/BOT collected during segment: any nt with ≥2
    # x-close entries is repeating — keep one, mark rest, filter via grid
    _fw = (layouts[0].width or DEGENERATE_PAGE_W_PT) if layouts else DEGENERATE_PAGE_W_PT
    for _k, lst in [(k, v) for k, v in list(_SEEN_TOP.items())
                      if doc_id is None or (isinstance(k, tuple) and k
                                             and k[0] == doc_id)]:
        if len(lst) < 2:
            continue
        if not any(abs(a.bbox[0]-b.bbox[0]) < furniture_repeat_x(_fw)
                   for i, a in enumerate(lst) for b in lst[i+1:]):
            continue
        keeper = _furniture_keeper(lst)
        for ln in lst:
            if ln is keeper:
                _clear_furniture(ln)
            else:
                _mark_furniture(ln, "header")
    for _k, lst in [(k, v) for k, v in list(_SEEN_BOT.items())
                      if doc_id is None or (isinstance(k, tuple) and k
                                             and k[0] == doc_id)]:
        if len(lst) < 2:
            continue
        if not any(abs(a.bbox[0]-b.bbox[0]) < furniture_repeat_x(_fw)
                   for i, a in enumerate(lst) for b in lst[i+1:]):
            continue
        keeper = _furniture_keeper(lst)
        for ln in lst:
            if ln is keeper:
                _clear_furniture(ln)
            else:
                _mark_furniture(ln, "footer")
    # Filter via grid/profile repetition — no y/pt, no x<100 literal: header/footer already marked via repetition, drop those lines via grid
    for layout in layouts:
        for col in layout.columns:
            for b in col.blocks:
                b.lines[:] = [ln for ln in b.lines if getattr(ln, "furniture_role", "none") not in ("header","footer")]
        # also drop empty blocks
        for col in layout.columns:
            col.blocks[:] = [b for b in col.blocks if b.lines or b.kind in ("figure","table")]
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Detector,
    Line,
    PageLayout,
    Span,
    SpanProvenance,
)

_LOG = logging.getLogger(__name__)

from learning_platform.pipeline.document.markers import (
    _DOTTED_CODE,
    BULLET_RE,
    PUA_RE,
    STRIP_RE,
    SUB_BULLET_RE,
    _is_o_marker_debris,
    clean_span_text,
    is_stacked_suffix,
    is_symbol_font,
    strip_marker,
)

# A line carrying no left-edge information: pure numbers/symbols
# (diagram labels, axis ticks, '5 15 5 -15 5' innards).
_NUMERIC_RE = re.compile(r"^[\d\s\.\,\+\-\^\_\(\)°×÷∙·/\\]+$")


def _iou(a: tuple, b: tuple) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    inter = (ix1 - ix0) * (iy1 - iy0)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def _classify_bullet(text: str) -> str:
    """Marker legitimacy (D2): font-private glyphs are never markers.

    A line-start PUA glyph cannot carry list meaning: the same codepoint
    is a bullet substitute, a vector arrow, and a wrapped-tail glyph
    across fonts and positions (Calibri U+F072 does all three in one
    document). Markers are ASCII glyphs (• ○ ● ▪ ► – - – o – 1.)) read on
    the cleaned text; nesting comes from the indent fix-up in _to_blocks,
    never from glyph identity. Symbol-font '•' (U+2022, a real bullet)
    still classifies — only private-use codepoints are excluded, and
    cleaning already removed those before this test.
    """
    text = PUA_RE.sub("", text)  # belt-and-braces: hygiene misses never mark
    if _is_o_marker_debris(text):
        return "none"  # shattered subscript ('o x' from v_ox) is debris, not a list
    if BULLET_RE.match(text):
        # A line that IS only a marker ('2.1.B.3' alone — the code with no
        # text) is a section head, not a list item. Emit strips the marker
        # and would serve an empty bullet; heading owns it instead.
        from learning_platform.pipeline.document.markers import strip_marker

        if not strip_marker(text).strip():
            return "none"
        # A dotted curriculum code is a marker only when it heads words
        # ('1.1.A.3 Students ...'): a remainder starting with a digit is a
        # wrapped code list ('...1.1.A.2,' → '1.1.A.3, 1.1.B.1, ...'), i.e.
        # content continuing the previous line at wrap indent — never a
        # new item. Coordinates (indent, tight gap) prove the join later.
        _dot = re.match(r"\s*(?:" + _DOTTED_CODE + ")", text)
        if _dot:
            rest = text[_dot.end():]
            if rest and rest[0].isdigit():
                return "none"
        return "sub" if SUB_BULLET_RE.match(text) else "bullet"
    return "none"


def _y_overlap(a, b) -> float:
    return min(a[3], b[3]) - max(a[1], b[1])


def _line_sort_key(lines: list[Line]):
    """Reading order with wrap priority: lines sharing any y-overlap read
    left-to-right (a sentence wrapping around art, facing columns), stacked
    lines read top-to-bottom. Bubble adjacent y-overlapping lines into x
    order to convergence (line counts are small; correctness first).
    """
    ordered = sorted(lines, key=lambda l: (l.bbox[1], l.bbox[0]))
    while True:
        moved = False
        for i in range(len(ordered) - 1):
            a, b = ordered[i], ordered[i + 1]
            # x-priority only within one visual band: the lines overlap in
            # BOTH axes (a wrap continuation starts inside its head's
            # x-range on a shared baseline). Stacked fragments merely
            # grazing in y ('and a' vs ', at') or sitting side-by-side
            # keep top-to-bottom, left-to-right order.
            h_min = min(a.bbox[3] - a.bbox[1], b.bbox[3] - b.bbox[1])
            x_overlap = b.bbox[0] < a.bbox[2] - sort_x_tol(h_min)
            same_band = (h_min > 0
                         and _y_overlap(a.bbox, b.bbox) > sort_same_band_y(h_min)
                         and x_overlap)
            if same_band and b.bbox[0] < a.bbox[0] - sort_x_tol(h_min):
                ordered[i], ordered[i + 1] = b, a
                moved = True
        if not moved:
            break
    return ordered


def _letter_top_band(bottom: float, span) -> bool:
    """Whether a ghost bottom sits in the target letter's top band.

    Relative gate: the band scales with the TARGET letter's own height
    (no absolute points). An arrow hovering just above its letter falls
    within the top half-height; same-band debris (bullets, tails) sits
    ~a full height down and never matches. Replaces the old ±pt window,
    which missed by fractions of a point on some sizes (03h p5: 0.25pt).
    """
    try:
        top = float(span.bbox[1])
        h = float(span.bbox[3]) - float(span.bbox[1])
        if h <= 0:
            return False
        return (
            (top - arrow_top_above(h))
            <= float(bottom)
            <= (top + arrow_top_below(h))
        )
    except Exception:
        return False


def _fold_vector_arrows(lines: list[Line]) -> None:
    """Fold text-font PUA marks onto the letter below (D2/D5).

    Calibri U+F072 extracts as a bullet substitute, a vector arrow, and a
    wrapped-tail glyph — position decides. A dropped PUA span overlapping
    a single letter just below it (arrow bottom within the letter's top
    band) is the vector arrow over that letter ('d'/'a' in "that d and a
    need to have" carry the arrows as F072 ghosts in neighboring lines):
    append combining U+20D7 (right arrow above) to the letter, so vectors
    survive as ink instead of vanishing (and stranding 'need to have' as
    fake math via symbol_ink, 04d p9). Bullets (line-start, same-band
    followers) and tails never match: the target must be a single
    letter, not the first span of its line, with real x-overlap.
    """
    dropped: list = []
    for ln in lines:
        for s in ln.spans:
            if (s.text == "" and s.bbox[2] > s.bbox[0]
                    and not is_symbol_font(s.font)):
                dropped.append(s)
    if not dropped:
        return
    for a in dropped:
        aw = a.bbox[2] - a.bbox[0]
        if aw <= 0:
            continue
        best = None
        best_ov = 0.0
        best_gap = 0.0
        for ln in lines:
            for si, s in enumerate(ln.spans):
                if si == 0:
                    continue
                st = s.text.strip()
                if len(st) != 1 or not st.isalpha():
                    continue
                if not _letter_top_band(a.bbox[3], s):
                    continue
                ov = min(a.bbox[2], s.bbox[2]) - max(a.bbox[0], s.bbox[0])
                if ov < arrow_x_overlap(aw):
                    continue
                # Nearest-row wins: a far letter with bigger x-overlap
                # must not steal the arrow of the letter directly below
                # it (Table C impulse-J arrow landing on I two rows down).
                # Exact float compare — selection only, never a gate.
                gap = abs(float(a.bbox[3]) - float(s.bbox[1]))
                if best is None or gap < best_gap or (gap == best_gap and ov > best_ov):
                    best, best_ov, best_gap = s, ov, gap
        if best is not None and not best.text.endswith("\u20d7"):
            best.text = best.text + "\u20d7"


def _fold_ghost_arrows(ghosts: list, lines: list[Line]) -> int:
    """Attach PUA-dropped arrow boxes to the letter below (no line stream).

    Ghost-only lines never enter the line stream (they bridge merges and
    scramble order), so their boxes are collected at build and attached
    here positionally: a ghost overlapping a single alpha letter just
    below it (ghost bottom within the letter-top band) is that letter's
    vector arrow (combining U+20D7). Bullets never match: same-band
    marker ghosts sit beside their text, not above a letter's top band
    with x-overlap — and multi-span lines keep the not-first-span rule
    in the legacy fold above. Returns the attach count.
    """
    attached = 0
    for gb in ghosts:
        aw = gb[2] - gb[0]
        if aw <= 0:
            continue
        best, best_ov, best_gap = None, 0.0, 0.0
        for ln in lines:
            for s in ln.spans:
                st = s.text.strip().replace("\u20d7", "")
                if len(st) != 1 or not st.isalpha():
                    continue
                if not _letter_top_band(gb[3], s):
                    continue
                ov = min(gb[2], s.bbox[2]) - max(gb[0], s.bbox[0])
                if ov < arrow_x_overlap(aw):
                    continue
                # Nearest-row wins (same rule as the legacy fold above).
                gap = abs(float(gb[3]) - float(s.bbox[1]))
                if best is None or gap < best_gap or (gap == best_gap and ov > best_ov):
                    best, best_ov, best_gap = s, ov, gap
        if best is not None and not best.text.endswith("\u20d7"):
            best.text = best.text + "\u20d7"
            attached += 1
    return attached


def _fold_overbars(lines: list) -> int:
    """Fold raised dashes over single letters into overbars (v-bar).

    A short dash ('-', '–', '—', '−') riding above one alpha letter —
    x-contained in it, narrower than it, center raised past the script
    tolerance, with no alnum ink flanking BOTH sides at its own height —
    is print's overbar (average velocity v-bar), never a minus (operands
    sit beside a minus at its height; a vinculum spans wider than one
    letter). The dash voids (like PUA ghosts) and the letter gains a
    combining macron (U+0304) the tree renders as \\bar{} — mirroring
    the vector-arrow fold exactly (U+20D7 -> \\vec{}). Same-line only;
    cross-line stacked marks are a different class. Relative geometry
    only: containment, width order, script tolerance, flank classes.
    """
    _DASHES = ("-", "\u2013", "\u2014", "\u2212")
    attached = 0
    for ln in lines or []:
        try:
            spans = list(getattr(ln, "spans", None) or [])
        except TypeError:
            continue
        for di, d in enumerate(spans):
            try:
                _dt = str(getattr(d, "text", "") or "")
            except AttributeError:
                continue
            if _dt.strip() not in _DASHES:
                continue
            if getattr(d, "script_role", "none") not in ("none", None):
                continue  # super/sub scripts are tree ink, never overbars
            try:
                _dx0, _dy0, _dx1, _dy1 = (float(v) for v in d.bbox)
                _dsize = max(float(getattr(d, "size", 0) or 0.0), 1.0)
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
            _dw = _dx1 - _dx0
            if _dw <= 0:
                continue
            _dcx, _dcy = (_dx0 + _dx1) / 2.0, (_dy0 + _dy1) / 2.0
            best = None
            for bi, s in enumerate(spans):
                if bi == di:
                    continue
                try:
                    _st = str(getattr(s, "text", "") or "")
                except AttributeError:
                    continue
                if len(_st.strip()) != 1 or not _st.strip().isalpha():
                    continue
                if getattr(s, "script_role", "none") not in ("none", None):
                    continue  # body letters only: no script-on-script bars
                try:
                    _sx0, _sy0, _sx1, _sy1 = (
                        float(v) for v in s.bbox)
                except (TypeError, ValueError, IndexError, AttributeError):
                    continue
                if _sx1 - _sx0 < _dw:
                    continue  # wider than its letter: minus/vinculum
                if min(_dx1, _sx1) - max(_dx0, _sx0) < 0.5 * _dw:
                    continue  # not carried by this letter
                _scy = (_sy0 + _sy1) / 2.0
                try:
                    _tol = script_shift_tol(_dsize)
                except Exception:  # noqa: BLE001 — tolerance best-effort
                    continue
                if not (_dcy + _tol < _scy):
                    continue  # not raised past tolerance: same-height ink
                if bi > di:
                    continue  # dash precedes its letter: not print order
                if best is None or _sx0 > best[1]:
                    best = (s, _sx0)
            if best is None:
                continue
            _base = best[0]
            # Flank veto: alnum ink ADJACENT on both sides at the dash's
            # height is a binary operator, not an overbar (gap under one
            # dash width counts as adjacent — relative, never points).
            # The base below never counts; only side ink at dash height.
            _left = _right = False
            for s in spans:
                if s is d or s is _base:
                    continue
                try:
                    _st = str(getattr(s, "text", "") or "")
                    _ox0, _oy0, _ox1, _oy1 = (
                        float(v) for v in s.bbox)
                except (TypeError, ValueError, IndexError, AttributeError):
                    continue
                if not any(c.isalnum() for c in _st):
                    continue
                if min(_oy1, _dy1) - max(_oy0, _dy0) <= 0:
                    continue
                if _ox1 <= _dx0 and _dx0 - _ox1 < _dw:
                    _left = True
                if _ox0 >= _dx1 and _ox0 - _dx1 < _dw:
                    _right = True
            if _left and _right:
                continue
            if not _base.text.endswith("\u0304"):
                _base.text = _base.text + "\u0304"
                d.text = ""
                attached += 1
    return attached


def _recover_arrows_from_pixels(page, lines: list) -> int:
    """Arrow policy for pixel-blob recovery (extraction-time).

    For each line already carrying a natively folded vector arrow,
    every bare single body letter is asked about: its above-window
    (proportional to its own box) plus hint "arrow" goes to the
    generic measurer, and measured ink becomes a synthetic \uf072
    span the unchanged Pass-0 + fold machinery consumes. Returns
    the recovered count. Never raises; never mutates ink, only
    appends spans.
    """
    from learning_platform.pipeline.document.pixel_glyphs import (
        PixelGlyphRecovery as _Measurer,
    )
    try:
        rec = _Measurer(page)
    except Exception:  # noqa: BLE001 — construction never blocks
        return 0
    found = 0
    for ln in lines or []:
        try:
            spans = list(getattr(ln, "spans", None) or [])
        except TypeError:
            continue
        if not any(
            str(getattr(s, "text", "") or "").endswith("⃗")
            for s in spans
        ):
            continue  # no sibling precedent: never invent notation
        for s in spans:
            try:
                box = _arrow_pixel_box(rec, s, spans)
            except Exception:  # noqa: BLE001 — one span never blocks
                continue
            if box is None:
                continue
            try:
                pv = getattr(s, "provenance", None)
                ns = Span(
                    text=chr(0xF072),
                    bbox=(round(box[0], 1), round(box[1], 1),
                          round(box[2], 1), round(box[3], 1)),
                    size=float(getattr(s, "size", 0.0) or 0.0),
                    font=str(getattr(s, "font", "") or ""),
                    script_role="none",
                    provenance=SpanProvenance(
                        block_index=int(getattr(pv, "block_index", 0) or 0),
                        line_index=int(getattr(pv, "line_index", 0) or 0),
                        span_index=-1,
                        detector=Detector.SYNTHETIC,
                        confidence=1.0,
                    ),
                )
                ln.spans.append(ns)
                spans.append(ns)
                found += 1
            except (AttributeError, TypeError, ValueError):
                continue
    return found


def _arrow_pixel_box(rec, span, siblings):
    """Measured arrow box above ``span``, or None (policy gates)."""
    try:
        t = str(getattr(span, "text", "") or "")
        bb = (float(span.bbox[0]), float(span.bbox[1]),
              float(span.bbox[2]), float(span.bbox[3]))
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    bare = t.strip()
    if len(bare) != 1 or not bare.isalpha():
        return None  # single letters only, never words or ink
    if bare.endswith("⃗"):
        return None  # already carries its arrow
    if getattr(span, "script_role", "none") != "none":
        return None  # body letters only; scripts never own arrows
    x0, y0, x1, y1 = bb
    w, h = x1 - x0, y1 - y0
    if not (w > 0 and h > 0):
        return None
    for o in siblings or []:
        if o is span:
            continue
        try:
            ot = str(getattr(o, "text", "") or "")
        except Exception:  # noqa: BLE001
            continue
        if chr(0xF072) not in ot and getattr(o, "script_role", "none") != "arrow":
            continue
        try:
            ox0, ox1 = float(o.bbox[0]), float(o.bbox[2])
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        try:
            if min(ox1, x1) - max(ox0, x0) >= arrow_x_overlap(w):
                return None  # a previous pass (or native ink) claimed it
        except Exception:  # noqa: BLE001 — ungated is never admitted
            return None
    return rec.measure_glyph((x0 - w, y0 - 2.0 * h, x1 + w, y0),
                             "arrow", anchor=bb, above=y0)


def _fold_marked_arrows(lines: list[Line]) -> int:
    """Attach Pass-0 ARROW spans to the letter below (scripts-first arrows).

    The legacy fold only sees dropped (emptied) PUA ghosts; detached
    arrows that survive as their own marked lines (vector arrows over
    'd'/'v'/'a') never fold. Marks already proved arrow-ness, so the
    target gate drops the not-first-span rule: any single alpha letter
    below with real x-overlap in the letter-top band owns the arrow
    (combining U+20D7, the established vector mechanism).
    Returns the attach count.
    """
    attached = 0
    for ln in lines:
        for s in ln.spans:
            if getattr(s, "script_role", "none") != "arrow" or not s.text.strip():
                continue
            aw = s.bbox[2] - s.bbox[0]
            if aw <= 0:
                continue
            best, best_ov, best_gap = None, 0.0, 0.0
            for tln in lines:
                for t in tln.spans:
                    st = t.text.strip().replace("\u20d7", "")
                    if len(st) != 1 or not st.isalpha():
                        continue
                    if not _letter_top_band(s.bbox[3], t):
                        continue
                    ov = min(s.bbox[2], t.bbox[2]) - max(s.bbox[0], t.bbox[0])
                    if ov < arrow_x_overlap(aw):
                        continue
                    # Nearest-row wins (same rule as the legacy fold above).
                    gap = abs(float(s.bbox[3]) - float(t.bbox[1]))
                    if best is None or gap < best_gap or (gap == best_gap and ov > best_ov):
                        best, best_ov, best_gap = t, ov, gap
            if best is not None and not best.text.endswith("\u20d7"):
                best.text = best.text + "\u20d7"
                try:
                    _det = getattr(getattr(s, "provenance", None), "detector", None)
                    if getattr(_det, "value", _det) == "synthetic":
                        s.text = ""
                except Exception:
                    pass
                attached += 1
    return attached


def _merge_visual_lines(lines: list[Line]) -> list[Line]:
    """Join native lines sharing one visual baseline into a single Line.

    A single typeset line split by extraction shares its baseline: strong
    y-overlap (>50%) PLUS aligned centers (≤35% of height) plus touching
    x-ranges (gap ≤10pt). Center alignment is what separates a true split
    from stacked content (superscripts, fractions, tight wraps) that merely
    grazes in y — those keep their lines and join (or not) at block level,
    where order, not merging, is the question.
    """
    if len(lines) < 2:
        return lines
    ordered = _line_sort_key(lines)
    out: list[Line] = [ordered[0]]
    for ln in ordered[1:]:
        prev = out[-1]
        # No math/prose merge veto: attempted in two forms (blanket skip,
        # mixed-pairs-only) and both shattered equation-dense pages on the
        # full corpus (04d p2: 8 equations -> 4 with 21 heading shards).
        # Equation rows need mixed merging to assemble (native lines flag
        # inconsistently); the math_track flag survives for downstream
        # routing, which is where segregation belongs.
        y_ov = _y_overlap(prev.bbox, ln.bbox)
        x_gap = ln.bbox[0] - prev.bbox[2]
        h_min = min(prev.bbox[3] - prev.bbox[1], ln.bbox[3] - ln.bbox[1])
        c_prev = (prev.bbox[1] + prev.bbox[3]) / 2.0
        c_ln = (ln.bbox[1] + ln.bbox[3]) / 2.0
        # Same size class only: a full-size base never merges a small
        # stacked piece horizontally ('1' + 'm' stays split for the
        # fraction pass, which owns stacked typography with '/' joins).
        # Space-joins would corrupt both ('walking m', '1 1').
        sp, sl = _size_class(prev), _size_class(ln)
        same_size = not (sp and sl) or abs(sp - sl) / max(sp, sl) <= MERGE_SAME_SIZE_DRIFT_FRAC
        if (h_min > 0 and y_ov > merge_overlap(h_min) and x_gap <= merge_x(h_min)
                and abs(c_ln - c_prev) <= merge_overlap(h_min)
                and same_size
                and prev.bullet == "none" and ln.bullet == "none"):
            prev_text, ln_text = prev.text, ln.text
            if (prev.spans and ln.spans and prev_text[-1:] not in ("", " ", "\t")
                    and ln_text[:1] not in ("", " ", "\t")
                    and x_gap > merge_space(h_min)):
                # A real gap separates words ('1' + ' to the'); overlapping
                # glyphs ('t' + 'an' from one 'tan') join directly.
                mid = ln.spans[0]
                prev.spans.append(Span(text=" ", bbox=mid.bbox, size=mid.size,
                                       font=mid.font, provenance=mid.provenance))
            prev.spans.extend(ln.spans)
            x0 = min(prev.bbox[0], ln.bbox[0]); y0 = min(prev.bbox[1], ln.bbox[1])
            x1 = max(prev.bbox[2], ln.bbox[2]); y1 = max(prev.bbox[3], ln.bbox[3])
            prev.bbox = (x0, y0, x1, y1)
            prev.symbol_ink = prev.symbol_ink or ln.symbol_ink
            # The fused text may now open with a marker: a lone '•' (none
            # on its own — a marker with no text) joined its text ('•' +
            # 'Waves: ...'). Stale none strands it as prose (and into
            # header chrome at the page top). Both inputs were none, so
            # this only upgrades; the o-debris guard inside
            # _classify_bullet keeps shattered subscripts unmarked.
            if prev.bullet == "none":
                prev.bullet = _classify_bullet(prev.text)
        elif (
            # Size-tolerant touching fragments: one visual line shattered
            # into mixed-size pieces ('−' + '10', '10' + 'm'). Same band,
            # touching x-ranges — superscripts and stacked pieces fail the
            # overlap bar and stay for the fraction pass. A lone marker
            # ('•' alone) never merges here: fusing it with subscript
            # debris ('•' + force label 'gF' at 7.7pt) invents a list item
            # native never had. Same-size marker+text still merges above.
            h_min > 0
            and y_ov > marker_merge_y(h_min)
            and MARKER_MERGE_X_MIN_PT <= x_gap <= MARKER_MERGE_X_MAX_PT
            and prev.bullet == "none" and ln.bullet == "none"
            and strip_marker(prev.text).strip() != ""
        ):
            if (prev.spans and ln.spans and prev.text[-1:] not in ("", " ", "\t")
                    and ln.text[:1] not in ("", " ", "\t")
                    and x_gap > merge_space(h_min)):
                mid = ln.spans[0]
                prev.spans.append(Span(text=" ", bbox=mid.bbox, size=mid.size,
                                       font=mid.font, provenance=mid.provenance))
            prev.spans.extend(ln.spans)
            x0 = min(prev.bbox[0], ln.bbox[0]); y0 = min(prev.bbox[1], ln.bbox[1])
            x1 = max(prev.bbox[2], ln.bbox[2]); y1 = max(prev.bbox[3], ln.bbox[3])
            prev.bbox = (x0, y0, x1, y1)
            prev.symbol_ink = prev.symbol_ink or ln.symbol_ink
            # The fused text may now open with a marker: a lone '•' (none
            # on its own — a marker with no text) joined its text ('•' +
            # 'Waves: ...'). Stale none strands it as prose (and into
            # header chrome at the page top). Both inputs were none, so
            # this only upgrades; the o-debris guard inside
            # _classify_bullet keeps shattered subscripts unmarked.
            if prev.bullet == "none":
                prev.bullet = _classify_bullet(prev.text)
        else:
            out.append(ln)
    return out


def _span_style(span: dict) -> tuple[bool, bool]:
    """Bold/italic from the native span flags (bit 4 bold, bit 1 italic).

    The typesetter's own assertion — replaces font-name parsing, which
    breaks on subset prefixes (``ABCDEE+Calibri``) and renamed embeddings.
    Verified identical on both corpora (9872/9872 spans agree).
    """
    try:
        flags = int(span.get("flags", 0) or 0)
    except (TypeError, ValueError):
        return False, False
    return bool(flags & 16), bool(flags & 2)


def _assign_span_words(raw_texts: list[str], words: list,
                       boxes: list | None = None) -> list[list]:
    """Native word boxes per span, in order (unbreakable atoms).

    Line-level exact match gates everything: concatenated raw span texts
    (spaceless) must equal concatenated word texts — else every span gets
    []. A span's boxes then partition its text exactly, so token
    subdivision packs inside word boxes and never crosses one.
    Text alone cannot tell same-text words apart ('s' here vs 's' two
    rows down), so when span boxes are given each word must also
    overlap its span (exact, no thresholds) — otherwise the whole line
    abstains to span boxes (the proven path), never a foreign box.
    """
    key = "".join(re.sub(r"\s+", "", t) for t in raw_texts)
    wkey = "".join(str(w[0]) for w in words)
    if not words or not key or key != wkey:
        return [[] for _ in raw_texts]
    out, wi = [], 0
    for t in raw_texts:
        want = re.sub(r"\s+", "", t)
        acc, boxes_ = "", []
        while wi < len(words) and len(acc) < len(want):
            acc += str(words[wi][0])
            boxes_.append(words[wi])
            wi += 1
        if acc != want:
            return [[] for _ in raw_texts]
        out.append(boxes_)
    if wi != len(words):
        return [[] for _ in raw_texts]
    if boxes is not None:
        try:
            _paired = len(boxes) == len(raw_texts)
        except TypeError:
            _paired = False
        if not _paired:
            return [[] for _ in raw_texts]
        for _sb, _wbxs in zip(boxes, out):
            try:
                _sx0, _sy0, _sx1, _sy1 = (float(v) for v in _sb)
            except (TypeError, ValueError, IndexError):
                return [[] for _ in raw_texts]
            for _w in _wbxs:
                try:
                    _wx0, _wy0, _wx1, _wy1 = (
                        float(_w[1]), float(_w[2]),
                        float(_w[3]), float(_w[4]))
                except (TypeError, ValueError, IndexError):
                    return [[] for _ in raw_texts]
                if not (min(_sx1, _wx1) - max(_sx0, _wx0) > 0
                        and min(_sy1, _wy1) - max(_sy0, _wy0) > 0):
                    return [[] for _ in raw_texts]
    return out


def _span_hex_color(value: object) -> str:
    """Native span color int → display hex; "" when unknown.

    Display-only: callers must never branch layout logic on the result.
    PyMuPDF yields sRGB ints (0xRRGGBB); 0 renders black.
    """
    try:
        if value is None:
            return ""
        if isinstance(value, str):
            v = value.strip()
            return v if v.startswith("#") and len(v) == 7 else ""
        c = int(value) & 0xFFFFFF
        return f"#{c:06X}"
    except Exception:  # noqa: BLE001 — color never blocks segmentation
        return ""


def _horizontal_rules(page) -> list[tuple[float, float, float, float]]:
    """Thin horizontal vector rules, in points: (x0, y, x1, thickness).

    Underlines and strikethroughs are not text attributes in PDFs; they
    are drawn rules. Fraction vincula, table gridlines, and graph axes
    are drawn the same way, so callers must exclude those contexts.
    """
    rules: list[tuple[float, float, float, float]] = []
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 — no vector layer
        return rules
    try:
        _pw = float(page.rect.width)
        _ph = float(page.rect.height)
    except Exception:  # noqa: BLE001 — test doubles carry no rect
        _pw, _ph = DEGENERATE_PAGE_W_PT, DEGENERATE_PAGE_H_PT
    for d in drawings or []:
        width = 0.0
        try:
            width = float(d.get("width", 0.0) or 0.0)
        except (TypeError, ValueError):
            pass
        for item in d.get("items", []) or []:
            if not item:
                continue
            kind = item[0]
            try:
                if kind == "l" and len(item) >= 3:
                    p0, p1 = item[1], item[2]
                    x0, y0 = float(p0.x), float(p0.y)
                    x1, y1 = float(p1.x), float(p1.y)
                elif kind == "re" and len(item) >= 2:
                    r = item[1]
                    x0, y0, x1, y1 = (float(r.x0), float(r.y0),
                                      float(r.x1), float(r.y1))
                    _rh = y1 - y0
                    if d.get("width") is None:
                        # Filled hairline rect (fraction vincula, some
                        # underlines): no stroke width — the rect height
                        # IS the thickness. Panels read large against the
                        # page; hairlines do not.
                        if _rh > panel_min_weight_h(_ph):
                            continue  # filled panel, not a rule
                    elif _rh > stroke_slop_limit(max(width, 0.0)):
                        continue  # tall rect, not a rule
                else:
                    continue
            except (AttributeError, TypeError, ValueError, IndexError):
                continue
            if kind == "l" and abs(y1 - y0) > abs(x1 - x0):
                # Steeper than diagonal: arrow shafts, fraction slashes,
                # diagram strokes — never horizontal rules (verticals
                # already fall out below via the min-length gate; this
                # catches the diagonal middle). Aspect only, no sizes.
                continue
            if x1 < x0:
                x0, x1 = x1, x0
            thick = abs(y1 - y0)
            if width and thick > stroke_slop_limit(width):
                thick = width
            y = (y0 + y1) / 2.0
            if x1 - x0 < rule_min_len(_pw):
                continue  # dots/dashes carry no decoration
            rules.append((x0, y, x1, thick if thick > 0 else width))
    # One rule per stroke: coincident duplicates from layered
    # fills collapse to the widest span. Coincident means the same
    # visible line — same height, same ends, each within a stroke
    # width. Mere x-overlap never merges (a short vinculum touching
    # a long gridline's band in x is two printed lines, not one).
    rules.sort()
    merged: list[tuple[float, float, float, float]] = []
    for x0, y, x1, th in rules:
        if merged:
            _m = merged[-1]
            _mtol = max(_m[3], th)
            if (abs(y - _m[1]) <= _mtol
                    and abs(x0 - _m[0]) <= _mtol
                    and abs(x1 - _m[2]) <= _mtol):
                merged[-1] = (min(_m[0], x0), (_m[1] + y) / 2.0,
                              max(_m[2], x1), max(_m[3], th))
            else:
                merged.append((x0, y, x1, th))
        else:
            merged.append((x0, y, x1, th))
    return merged


def _vertical_rules(page) -> list[tuple[float, float, float, float]]:
    """Thin vertical vector rules: (x, y0, y1, thickness).

    Mirror of :func:`_horizontal_rules` with no absolute sizes: orientation
    by aspect ratio only, stitching tolerance by the runs' own thickness.
    """
    runs: list[tuple[float, float, float, float]] = []
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 — no vector layer
        return runs
    try:
        _pw = float(page.rect.width)
    except Exception:  # noqa: BLE001 — test doubles carry no rect
        _pw = DEGENERATE_PAGE_W_PT
    for d in drawings or []:
        width = d.get("width", 0.0) or 0.0
        try:
            width = float(width)
        except (TypeError, ValueError):
            width = 0.0
        for item in d.get("items", []) or []:
            if not item:
                continue
            kind = item[0]
            try:
                if kind == "l" and len(item) >= 3:
                    p0, p1 = item[1], item[2]
                    x0, y0 = float(p0.x), float(p0.y)
                    x1, y1 = float(p1.x), float(p1.y)
                elif kind == "re" and len(item) >= 2:
                    r = item[1]
                    x0, y0, x1, y1 = (float(r.x0), float(r.y0),
                                      float(r.x1), float(r.y1))
                    _w = x1 - x0
                    if d.get("width") is None:
                        # Filled hairline rect: panel veto scales with the
                        # page width (mirror of the horizontal path).
                        if _w > panel_min_weight_w(_pw):
                            continue  # filled panel, not a rule
                    elif _w > stroke_slop_limit(max(width, 0.0)):
                        continue  # wide rect, not a rule
                else:
                    continue
            except (AttributeError, TypeError, ValueError, IndexError):
                continue
            if y1 < y0:
                y0, y1 = y1, y0
            w = abs(x1 - x0)
            h = y1 - y0
            if h <= w:
                continue  # horizontal or dot: not a vertical run
            # Stub: aspect ratio too close to square to call vertical.
            # Relative (own shape), never an absolute length gate.
            if (h < vertical_run_tall(max(w, width, 0.1))
                and h < vertical_run_aspect(w)):
                continue
            thick = w if w > 0 else width
            x = (x0 + x1) / 2.0
            runs.append((x, y0, y1, thick if thick > 0 else width))
    # Stitch collinear fragments: same x within own thickness, y overlapping
    # or contiguous within own thickness — joint squares at H/V crossings
    # (page8: 0.5pt joints) rejoin into one continuous run.
    runs.sort()
    merged: list[tuple[float, float, float, float]] = []
    for x, y0, y1, th in runs:
        if merged:
            mx, my0, my1, mth = merged[-1]
            tol = max(mth, th)
            if abs(x - mx) <= tol and y0 <= my1 + tol and my0 - tol <= y1:
                merged[-1] = ((mx + x) / 2.0, min(my0, y0),
                              max(my1, y1), max(mth, th))
                continue
        merged.append((x, y0, y1, th))
    return merged


def _seg_hits_inner(
    x0: float, y0: float, x1: float, y1: float,
    bx0: float, by0: float, bx1: float, by1: float,
) -> bool:
    """True when segment P0-P1 passes through a glyph bbox's central band.

    The box shrinks to its middle third on each axis first: underlines hug
    the bottom edge and vector shafts fly past the sides, but a genuine
    cancellation slash goes corner-to-corner through the middle. Pure
    relative geometry — no absolute tolerances.
    """
    ix0 = bx0 + (bx1 - bx0) / 3.0
    ix1 = bx0 + 2.0 * (bx1 - bx0) / 3.0
    iy0 = by0 + (by1 - by0) / 3.0
    iy1 = by0 + 2.0 * (by1 - by0) / 3.0
    if ix1 <= ix0 or iy1 <= iy0:
        return False

    def _inside(px: float, py: float) -> bool:
        return ix0 <= px <= ix1 and iy0 <= py <= iy1

    if _inside(x0, y0) or _inside(x1, y1):
        return True

    def _cross(ax: float, ay: float, bx: float, by_: float,
               cx: float, cy: float, dx: float, dy: float) -> bool:
        d = (bx - ax) * (dy - cy) - (by_ - ay) * (dx - cx)
        if d == 0:
            return False
        t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / d
        u = ((cx - ax) * (by_ - ay) - (cy - ay) * (bx - ax)) / d
        return 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0

    edges = ((ix0, iy0, ix1, iy0), (ix1, iy0, ix1, iy1),
             (ix1, iy1, ix0, iy1), (ix0, iy1, ix0, iy0))
    return any(_cross(x0, y0, x1, y1, *e) for e in edges)


def _cancel_strokes(page, lines: list, med_h: float, skip_boxes=()) -> int:
    """Mark spans struck by diagonal cancellation strokes (t cancels t).

    Collects short steep vector segments — slash-outs, X-crosses — and
    flags every glyph whose central band they cross, except arrow-marked
    spans (vector shafts are drawn ink, not cancellations) and spans
    inside figure/table art. Stroke length and steepness are fractions
    of the page's own median line height; attribution is topological.
    Returns the marked span count.
    """
    if not med_h or med_h <= 0 or not lines:
        return 0
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 — no vector layer
        return 0
    segs: list[tuple[float, float, float, float]] = []
    import math as _math

    for d in drawings or []:
        for item in d.get("items", []) or []:
            if not item or item[0] != "l" or len(item) < 3:
                continue
            try:
                p0, p1 = item[1], item[2]
                sx0, sy0 = float(p0.x), float(p0.y)
                sx1, sy1 = float(p1.x), float(p1.y)
            except (AttributeError, TypeError, ValueError):
                continue
            dx, dy = abs(sx1 - sx0), abs(sy1 - sy0)
            if dy < cancel_steep(dx):
                continue  # near-horizontal: rules, vincula, underlines
            if not (
                cancel_len_min(med_h)
                <= _math.hypot(dx, dy)
                <= cancel_len_max(med_h)
            ):
                continue  # dots and axes, never cancellation slashes
            segs.append((sx0, sy0, sx1, sy1))
    if not segs:
        return 0
    zones = [tuple(float(v) for v in rb) for rb in (skip_boxes or [])]
    marked = 0
    for ln in lines:
        for s in ln.spans:
            if not (s.text or "").strip():
                continue
            if getattr(s, "script_role", "none") == "arrow":
                continue
            try:
                bx0, by0, bx1, by1 = (float(v) for v in s.bbox)
            except (TypeError, ValueError):
                continue
            if bx1 <= bx0 or by1 <= by0:
                continue
            cx, cy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
            if any(z[0] <= cx <= z[2] and z[1] <= cy <= z[3] for z in zones if len(z) == 4):
                continue
            for sg in segs:
                if _seg_hits_inner(*sg, bx0, by0, bx1, by1):
                    s.cancelled = True
                    marked += 1
                    break
    return marked


def _stitch_h(
    frags: list[tuple[float, float, float, float]],
) -> list[tuple[float, float, float, float]]:
    """Re-stitch horizontal fragments into continuous runs.

    :func:`_horizontal_rules` merges only x-adjacent fragments, so Q1/Q2
    segments at the same y never join. Group by y (own-thickness tolerance)
    then join x-contiguous runs (gap <= 2x own thickness: joint squares).
    No absolute sizes.
    """
    groups: list[list[tuple[float, float, float, float]]] = []
    for f in sorted(frags, key=lambda r: r[1]):
        placed = False
        for g in groups:
            tol = max(f[3], g[0][3])
            if abs(f[1] - g[0][1]) <= tol:
                g.append(f)
                placed = True
                break
        if not placed:
            groups.append([f])
    out = []
    for g in groups:
        g.sort()
        cx0, cy, cx1, cth = g[0]
        for x0, y, x1, th in g[1:]:
            tol = stitch_tol(max(cth, th))
            if x0 <= cx1 + tol:
                cx1 = max(cx1, x1)
                cy = (cy + y) / 2.0
                cth = max(cth, th)
            else:
                out.append((cx0, cy, cx1, cth))
                cx0, cy, cx1, cth = x0, y, x1, th
        out.append((cx0, cy, cx1, cth))
    return out


def _stitch_v(
    frags: list[tuple[float, float, float, float]],
) -> list[tuple[float, float, float, float]]:
    """Re-stitch vertical fragments into continuous runs (mirror of _stitch_h)."""
    groups: list[list[tuple[float, float, float, float]]] = []
    for f in sorted(frags, key=lambda r: r[0]):
        placed = False
        for g in groups:
            tol = max(f[3], g[0][3])
            if abs(f[0] - g[0][0]) <= tol:
                g.append(f)
                placed = True
                break
        if not placed:
            groups.append([f])
    out = []
    for g in groups:
        g.sort(key=lambda r: r[1])
        cx, cy0, cy1, cth = g[0]
        for x, y0, y1, th in g[1:]:
            tol = stitch_tol(max(cth, th))
            if y0 <= cy1 + tol:
                cy1 = max(cy1, y1)
                cx = (cx + x) / 2.0
                cth = max(cth, th)
            else:
                out.append((cx, cy0, cy1, cth))
                cx, cy0, cy1, cth = x, y0, y1, th
        out.append((cx, cy0, cy1, cth))
    return out


def _rule_cross_verified(
    cand_bbox: tuple[float, float, float, float],
    h_rules: list[tuple[float, float, float, float]],
    v_rules: list[tuple[float, float, float, float]],
) -> bool:
    """True when rules prove a compartment grid over the candidate union.

    Either arm fires (OR): the classic arm needs >=1 horizontal and >=1
    vertical rule spanning the text union with a strict-inside intersection
    (one H x one V crossing is four boxes — the minimal matrix); the row
    arm needs >=2 full-span (both margins) horizontals with no vertical
    required (row-ruled tables and lined writing areas).

    Thickness/length-blind: spanning is a fraction of the candidate bbox,
    continuity was already established by stitching, intersection is
    topological. Larger k x m grids satisfy the same test.
    """
    cx0, cy0, cx1, cy1 = cand_bbox
    cw, ch = cx1 - cx0, cy1 - cy0
    if cw <= 0 or ch <= 0:
        return False
    spanning_h: list[tuple[float, float, float, float]] = []
    full_h: list[tuple[float, float, float, float]] = []
    for x0, y, x1, _th in h_rules:
        if not (cy0 <= y <= cy1):
            continue
        # H must cover both margins of the candidate (fraction, not points).
        lo_ok = x0 <= cx0 + rule_cross_edge(cw)
        hi_ok = x1 >= cx1 - rule_cross_edge(cw)
        cover = (min(x1, cx1) - max(x0, cx0)) / cw
        if (lo_ok and hi_ok) or cover >= RULE_CROSS_COVER_FRAC:
            spanning_h.append((x0, y, x1, _th))
            if lo_ok and hi_ok:
                full_h.append((x0, y, x1, _th))
    spanning_v: list[tuple[float, float, float, float]] = []
    for x, y0, y1, _th in v_rules:
        if not (cx0 <= x <= cx1):
            continue
        lo_ok = y0 <= cy0 + rule_cross_edge(ch)
        hi_ok = y1 >= cy1 - rule_cross_edge(ch)
        cover = (min(y1, cy1) - max(y0, cy0)) / ch
        if (lo_ok and hi_ok) or cover >= RULE_CROSS_COVER_FRAC:
            spanning_v.append((x, y0, y1, _th))
    if not spanning_h or not spanning_v:
        # OR arm: two full-span horizontals are row structure by themselves.
        # One horizontal plus one vertical crossing makes four boxes (the
        # minimal matrix); two margin-to-margin horizontals prove row bands
        # with no vertical needed (row-ruled tables, lined writing areas).
        # Stitching already merged collinear fragments, so entries are
        # distinct visual lines — no second tolerance invented here.
        return len(full_h) >= 2
    for hx0, hy, hx1, hth in spanning_h:
        for vx, vy0, vy1, vth in spanning_v:
            if hx0 < vx < hx1 and vy0 < hy < vy1:
                return True
            # Joint-square tolerance in the rules' own scale: an
            # intersection within one thickness still counts as a cross.
            tol = max(hth, vth)
            if (hx0 - tol <= vx <= hx1 + tol
                    and vy0 - tol <= hy <= vy1 + tol
                    and cx0 < vx < cx1 and cy0 < hy < cy1):
                return True
    return False


def _bar_above(span, ry: float) -> bool:
    """Span sits tight above the bar (numerator side). Same per-span
    tests the binder uses, factored for reuse: marked scripts by
    displacement, full-size ink by thirds-kiss (padding, not strike).
    No row/grid knowledge — pure span-vs-bar geometry.
    """
    try:
        if not span.text.strip():
            return False
        _ = (span.bbox[0], span.bbox[1], span.bbox[2], span.bbox[3])
    except (TypeError, IndexError, AttributeError):
        return False
    if getattr(span, "script_role", "none") != "none":
        try:
            _stol = decoration_gap_tol(span.size)
            return (span.bbox[3] <= ry + _stol
                    and ry - span.bbox[3] <= decoration_under(span.size))
        except (TypeError, ValueError):
            return False
    try:
        _h = max(span.bbox[3] - span.bbox[1], 0.1)
        _sz = max(float(span.size or 0.0), 0.1)
        _htol = decoration_gap_tol(_sz)
        _kiss = max(_htol, _h / 3.0)
        return (span.bbox[3] <= ry + _kiss
                and -_kiss <= ry - span.bbox[3] <= decoration_tight(_sz))
    except (TypeError, ValueError, IndexError):
        return False


def _bar_below(span, ry: float) -> bool:
    """Span sits tight below the bar (denominator side). Mirror of
    :func:`_bar_above`; same reuse contract.
    """
    try:
        if not span.text.strip():
            return False
        _ = (span.bbox[0], span.bbox[1], span.bbox[2], span.bbox[3])
    except (TypeError, IndexError, AttributeError):
        return False
    if getattr(span, "script_role", "none") != "none":
        try:
            _stol = decoration_gap_tol(span.size)
            return (span.bbox[1] >= ry - _stol
                    and span.bbox[1] - ry <= decoration_over(span.size))
        except (TypeError, ValueError):
            return False
    try:
        _h = max(span.bbox[3] - span.bbox[1], 0.1)
        _sz = max(float(span.size or 0.0), 0.1)
        _htol = decoration_gap_tol(_sz)
        _kiss = max(_htol, _h / 3.0)
        return (span.bbox[1] >= ry - _kiss
                and -_kiss <= span.bbox[1] - ry <= decoration_over(_h))
    except (TypeError, ValueError, IndexError):
        return False


def _is_fraction_bar(rule: tuple[float, float, float, float],
                     lines: list, table_boxes: tuple | None = None,
                     repeated_geoms: set | None = None,
                     border_boxes: tuple | None = None) -> bool:
    """True when ink stacks directly above AND below the rule at
    overlapping x: a stacked-fraction vinculum, never a text
    decoration. Marked script spans count (sub/super halves), and so
    does full-size ink sitting tight to the bar on both sides
    (mv²/r extracts full-size — the bar is the only division
    evidence). Geometry + Pass-0 marks only; no content words.

    Row rule: the above-ink and below-ink must share a grid row. A
    table row-rule has text above and below that belong to different
    rows (it separates them); a vinculum binds halves of one visual
    row. Lines without grid info (test doubles) fall back to the
    geometry verdict so unit fixtures keep working. Length never
    decides: only bounds (ruled-lattice regions via table_boxes),
    repetition (recurring identical geometry via repeated_geoms),
    and tightness vote. Callers without lattice knowledge keep the
    old row veto exactly.
    """
    rx0, ry, rx1, _th = rule
    above_rows: set = set()
    below_rows: set = set()
    for ln in lines:
        try:
            _lr = int(getattr(ln, "grid_row", -1))
        except (TypeError, ValueError):
            _lr = -1
        for s in ln.spans:
            try:
                sx0, _, sx1, _ = s.bbox[0], s.bbox[1], s.bbox[2], s.bbox[3]
            except (TypeError, IndexError, AttributeError):
                continue
            ov = min(sx1, rx1) - max(sx0, rx0)
            if ov < strike_overlap(sx1 - sx0):
                continue
            if _bar_above(s, ry):
                above_rows.add(_lr)
            if _bar_below(s, ry):
                below_rows.add(_lr)
    if not above_rows or not below_rows:
        return False
    if -1 in above_rows or -1 in below_rows:
        return True  # no grid info: geometry verdict stands
    if (above_rows & below_rows) - {-1}:
        return True  # shared row: halves of one visual row (vinculum)
    # Disjoint rows: without lattice knowledge the conservative
    # verdict stands (row veto) — the splitter law needs bounds to
    # judge against, and repetition needs the rule set. Only the
    # lattice-aware binding site passes table_boxes/repeated_geoms.
    # Shared-row True above already keeps working vincula (including
    # recurring ones); the checks below only ever admit what the old
    # veto rejected, never remove what it kept.
    if table_boxes is None and repeated_geoms is None:
        return False
    # Splitter law: a separator runs end to end of a ruled-table
    # region containing it. A short rule is content (vinculum), never
    # structure — tight ink on both sides already established.
    # Inside a ruled box the row veto stands (table behavior frozen).
    # Box-border veto: a rule overlapping a ruled region's top/bottom
    # border stroke is box structure, never a vinculum — even when its
    # center sits exactly on the border (p0036: Example-box top edge
    # binding a quantity-bearing sentence). Rule-relative only: the
    # edge must fall inside the rule's own y-interval widened by its
    # own thickness, with x-overlap on the box. Interior fractions
    # never touch a border, so they pass untouched.
    try:
        _tbs = [tuple(float(v) for v in tb) for tb in (table_boxes or ())]
    except (TypeError, ValueError):
        _tbs = []
    if _tbs:
        try:
            _ccx = (float(rule[0]) + float(rule[2])) / 2.0
            _ccy = float(rule[1])
        except (TypeError, ValueError, IndexError):
            return False
        for _tb in _tbs:
            try:
                if _tb[0] <= _ccx <= _tb[2] and _tb[1] <= _ccy <= _tb[3]:
                    return False
            except (TypeError, IndexError):
                continue
    # Box-border veto (bounds law, no sizes): the rule's own stroke
    # interval against each ruled region's horizontal edges.
    try:
        _bbs = [tuple(float(v) for v in bb)
                for bb in (list(table_boxes or ())
                           + list(border_boxes or ()))]
    except (TypeError, ValueError):
        _bbs = []
    if _bbs:
        try:
            _ry0 = min(float(rule[1]), float(rule[1]) + float(rule[3]))
            _ry1 = max(float(rule[1]), float(rule[1]) + float(rule[3]))
            _rth = max(float(rule[3]), 0.0)
            _rx0, _rx1 = float(rule[0]), float(rule[2])
        except (TypeError, ValueError, IndexError):
            return False
        for _bb in _bbs:
            try:
                _xo = min(_rx1, _bb[2]) - max(_rx0, _bb[0])
                if _xo <= 0:
                    continue
                for _e in (_bb[1], _bb[3]):
                    if _ry0 - _rth <= _e <= _ry1 + _rth:
                        return False
            except (TypeError, IndexError):
                continue
    # Repeated ruling veto: identical rule geometry recurring at
    # distinct y's is a drawn ruling repeating at row pitch (table
    # separators repeat exactly; a vinculum's geometry is unique to
    # its fraction). Exact float equality, no thresholds. Reached
    # only for bars the old veto rejected, so a repeated identical
    # tall fraction degrades exactly as before — never worse.
    try:
        _rg = (float(rule[0]), float(rule[2]))
    except (TypeError, ValueError, IndexError):
        return False
    try:
        if repeated_geoms is not None and _rg in repeated_geoms:
            return False
    except TypeError:
        pass
    # No ruled box claims this rule and its geometry is unique:
    # tight ink on both sides admits it. Length never decides.
    # Only bounds (ruled boxes), repetition (recurring identical
    # geometry), and tightness vote.
    return True


def _mark_text_decorations(page, lines: list,
                           table_boxes: list | None = None,
                           figure_boxes: list | None = None) -> None:
    """Flag underlined / struck-through spans from vector rules.

    A horizontal rule just below a span's baseline underlines it; one
    through its x-height strikes it. Sizes are all relative to the
    span itself, never absolute points. Fraction vincula (marked
    stacks above AND below) and table/figure rules are excluded.
    Display-only output: sets Span flags, changes no structure.
    """
    if not lines:
        return
    rules = _horizontal_rules(page)
    if not rules:
        return
    table_boxes = list(table_boxes or [])
    figure_boxes = list(figure_boxes or [])
    try:
        _pw = float(page.rect.width)
    except Exception:  # noqa: BLE001 — test doubles carry no rect
        _pw = DEGENERATE_PAGE_W_PT

    def _inside_any(box: tuple[float, float, float, float],
                    zones: list) -> bool:
        cx = (box[0] + box[2]) / 2.0
        cy = (box[1] + box[3]) / 2.0
        pad = zone_pad(_pw)
        return any(z[0] - pad <= cx <= z[2] + pad
                   and z[1] - pad <= cy <= z[3] + pad for z in zones)

    bar_rules = [r for r in rules if _is_fraction_bar(r, lines)]
    deco = [r for r in rules if r not in bar_rules]
    for ln in lines:
        for s in ln.spans:
            if not s.text.strip() or s.size <= 0:
                continue
            x0, y0, x1, y1 = (float(v) for v in s.bbox)
            if x1 <= x0:
                continue
            h = max(y1 - y0, 0.1)
            size = float(s.size)
            for rx0, ry, rx1, th in deco:
                _wmax = decoration_weight(size) + decoration_weight_floor(size)
                if th > _wmax:
                    continue  # rule too thick to be text decoration
                ov = min(x1, rx1) - max(x0, rx0)
                if ov < decoration_overlap(x1 - x0):
                    continue
                if _inside_any(
                    (rx0, ry - th, rx1, ry + th),
                    table_boxes,
                ):
                    continue  # gridlines are structure, not decoration
                if _inside_any(
                    (rx0, ry - th, rx1, ry + th),
                    figure_boxes,
                ):
                    continue  # axes/art strokes are not decoration
                # Underline: rule hugs the baseline from below.
                if (y1 - strike_center(size)) <= ry <= (y1 + strike_mid(size)):
                    s.is_underline = True
                    break
                # Strikethrough: rule crosses the x-height middle band.
                mid = (y0 + y1) / 2.0
                if abs(ry - mid) <= strike_band(h):
                    s.is_strikethrough = True
                    break


_MATH_INK_CHARS = frozenset("=≠≤≥≈∝→<>−–—/\\^_")


def _line_math_ink(ln) -> bool:
    """True when a line carries math evidence at segment time (pre-detect).

    Pass-0 script marks, symbol fonts, non-ASCII math glyphs, or
    relation/operator characters. No sizes, no words, no thresholds —
    presence only. Prose never has any of these (bullets are vetoed
    separately at cluster admission).
    """
    for s in ln.spans:
        if not s.text.strip():
            continue
        if getattr(s, "script_role", "none") != "none":
            return True
        if is_symbol_font(s.font):
            return True
        for ch in s.text:
            if ord(ch) > 127 or ch in _MATH_INK_CHARS:
                return True
    return False


def _keep_cluster_ids(lines: list, med_h: float) -> list[int]:
    """Keep-together clusters over grid placement (pure function).

    Union-find on lines: same grid cell + x-touch (gap small relative
    to the page median height), or stacked cells (same column, adjacent
    rows + small relative y-gap + x-overlap of the narrow side). The
    grid cell is the boundary: nothing unions across columns, and
    stacked unions need adjacent rows. A complete equation never stacks
    as a fraction half (numerator-side completeness veto, lifted only
    for a dangling-operator bridge); bullet lines and marker-led lines
    (list `o` markers extraction missed) never join. All gaps relative
    to med_h / line heights — never points. Deterministic in line order.

    Only clusters containing math ink survive (see _line_math_ink);
    pure-prose clusters reset to -1, so prose flow never observes them.
    """
    _MARKERS = ("o", "\u2022", "-", "\u2013", "\u2014", "\u00b7", "\u2219")
    _REL = re.compile(r"[=\u2260\u2264\u2265\u2248\u221d\u2192<>]")
    _OP_EDGE = re.compile(r"[+\-\u2212\u00d7\u00f7*/\u221d]\s*$")
    _OP_START = re.compile(r"^\s*[+\-\u2212\u00d7\u00f7*/\u221d]")

    def _bridged(a: str, b: str) -> bool:
        return bool(_OP_EDGE.search(a or "")) or bool(_OP_START.match(b or ""))

    def _marker_led(ln) -> bool:
        if getattr(ln, "bullet", "none") != "none":
            return True
        for s in ln.spans:
            t = (s.text or "").strip()
            if not t:
                continue
            return t in _MARKERS
        return False

    # Row-relation map: which (col, row) cells carry relation ink. A
    # stacked union is refused when BOTH rows bear relations (two display
    # rows never stack as fraction halves) — but a complete head keeps
    # its relation-free fraction halves (W keeps its ½). Line text alone
    # cannot see this: row 5's `Δx` sliver is relation-free while its
    # row-mate `v=` carries the `=`.
    n = len(lines)
    parent = list(range(n))

    def find(i):
        while parent[i] != parent[parent[i]]:
            parent[i] = parent[parent[i]]
        return parent[i]

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    def _box(i):
        b = lines[i].bbox
        return (float(b[0]), float(b[1]), float(b[2]), float(b[3]))

    mh = med_h if med_h and med_h > 0 else 0.0
    if mh <= 0 or not lines:
        return [-1] * len(lines)
    _led = [_marker_led(ln) for ln in lines]
    _row_rel: dict = {}
    for _ln in lines:
        _rk = (int(getattr(_ln, "grid_col", -1)), int(getattr(_ln, "grid_row", -1)))
        if _REL.search(_ln.text or ""):
            _row_rel[_rk] = True
    for i in range(n):
        bi = _box(i)
        if bi[2] <= bi[0] or bi[3] <= bi[1]:
            continue
        ri = int(getattr(lines[i], "grid_row", -1))
        if ri < 0 or _led[i]:
            continue
        ci = int(getattr(lines[i], "grid_col", -1))
        hi = bi[3] - bi[1]
        for j in range(i + 1, n):
            bj = _box(j)
            if bj[2] <= bj[0] or bj[3] <= bj[1]:
                continue
            if _led[j]:
                continue
            rj = int(getattr(lines[j], "grid_row", -1))
            if rj < 0:
                continue
            cj = int(getattr(lines[j], "grid_col", -1))
            # Same grid row: y-bands already overlap (grid's verdict);
            # bind on x-continuity with a med_h-relative gutter. Column
            # bands can seam mid-equation (W head lands col 0, its halves
            # col 1), so same-row joins stay column-blind — the gap gate
            # plus y-overlap is the column proof here.
            if ri == rj:
                gap = max(bi[0] - bj[2], bj[0] - bi[2])
                if gap <= row_join_gap(mh):
                    union(i, j)
                continue
            # Stacked cells: same column, one row apart, small relative
            # y-gap, x-overlap of the narrow side (fraction halves,
            # script rows). Refused when BOTH rows carry relation ink —
            # two display rows never stack (p6's v=/a= rows) — unless an
            # operator bridges the break. A complete head keeps its
            # relation-free halves (W keeps its ½).
            if abs(rj - ri) != 1:
                continue
            if ci >= 0 and cj >= 0 and ci != cj:
                continue
            lo, hi_b = (bi, bj) if bi[1] <= bj[1] else (bj, bi)
            vgap = hi_b[1] - lo[3]
            if not (
                grid_row_vgap_min(mh)
                <= vgap
                <= seg_row_vgap_max(min(hi, hi_b[3] - hi_b[1]))
            ):
                continue
            narrow = min(lo[2] - lo[0], hi_b[2] - hi_b[0])
            if narrow <= 0:
                continue
            if min(lo[2], hi_b[2]) - max(lo[0], hi_b[0]) >= grid_row_xoverlap(narrow):
                ta, tb = lines[i].text.strip(), lines[j].text.strip()
                _ra = _row_rel.get((ci, ri), False)
                _rb = _row_rel.get((cj, rj), False)
                if _ra and _rb and not _bridged(ta, tb):
                    continue
                union(i, j)
    groups: dict = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    out = [-1] * n
    cid = 0
    for members in groups.values():
        if len(members) < 2:
            continue
        if not any(_line_math_ink(lines[i]) for i in members):
            continue  # prose never clusters
        for i in members:
            out[i] = cid
        cid += 1
    return out


def segment_page(page, doc_units: dict | None = None,
                 doc_id=None) -> PageLayout:
    """Segment one fitz page into a PageLayout."""
    width, height = float(page.rect.width), float(page.rect.height)
    try:
        pno = int(page.number) + 1
    except Exception:  # noqa: BLE001
        pno = 0

    raw_blocks = page.get_text("dict").get("blocks", [])
    text_blocks = [b for b in raw_blocks if b.get("type", 0) == 0]
    raw_index = {id(b): i for i, b in enumerate(raw_blocks)}
    # Native word atoms once per page (raw block/line coordinates): the
    # span loop below matches them to spans by exact text equality.
    # Mock pages (unit tests) may lack word extraction — empty is fallback.
    words_by_line: dict[tuple[int, int], list] = {}
    try:
        word_rows = page.get_text("words") or []
    except Exception:  # noqa: BLE001 — no word layer means no packing
        word_rows = []
    for _w in word_rows:
        try:
            if len(_w) < 8 or not str(_w[4] or "").strip():
                continue
            words_by_line.setdefault(
                (int(_w[5]), int(_w[6])), []).append(
                    [str(_w[4]), float(_w[0]), float(_w[1]),
                     float(_w[2]), float(_w[3])])
        except (TypeError, ValueError, IndexError):
            continue

    # Page size mode up front: the vote filter needs to know what
    # body-size type looks like before any band exists. One vote per
    # native line (span counts would let a multi-span title outshout
    # the body it sits over).
    _line_doms = []
    for b in text_blocks:
        for ln in b.get("lines", []):
            spans = [s for s in ln.get("spans", []) if str(s.get("text", ""))]
            if not spans:
                continue
            dom = max(spans, key=lambda s: len(str(s.get("text", ""))))
            ds = float(dom.get("size", 0) or 0)
            if ds > 0:
                _line_doms.append(ds)
    _line_doms.sort()
    size_med = _line_doms[len(_line_doms) // 2] if _line_doms else 0.0

    def _body_like(ln) -> bool:
        # A short mid-page line votes iff it reads as body type: dominant
        # size within 10% of the page mode and letters/punct only (no
        # digits, no math operators). 'right col body' votes; centered
        # equations ('d = v t', digits), titles (big type), and subscript
        # shards (small type) do not. Narrow-but-real columns survive.
        spans = [s for s in ln.get("spans", []) if str(s.get("text", ""))]
        if not spans:
            return False
        dom = max(spans, key=lambda s: len(str(s.get("text", ""))))
        ds = float(dom.get("size", 0) or 0)
        if not size_med or abs(ds - size_med) / size_med > BODY_SIZE_DRIFT_FRAC:
            return False
        t = "".join(str(s.get("text", "")) for s in spans)
        return bool(re.fullmatch(r"[A-Za-z\s',;:\-.()—–’']+", t))

    # Table lattice up front: lines inside a data-table region read in
    # grid order, not page-column order — they must not vote page bands.
    # Computed once, reused by art placement below.
    from learning_platform.pipeline.document.tables import find_table_regions

    try:
        table_regions = find_table_regions(page)
    except Exception:  # noqa: BLE001 — lattice is best-effort
        table_regions = []
    region_boxes = [reg["bbox"] for reg in table_regions]

    def _native_heading_like(ln, med: float) -> bool:
        # Vote-time twin of _is_heading_like (which runs later on Lines):
        # big type (>1.2x page mode) or an all-bold line is a heading
        # row, never a column left edge. Native spans carry the flags.
        spans = [s for s in ln.get("spans", []) if str(s.get("text", ""))]
        if not spans:
            return False
        sizes = [float(s.get("size", 0) or 0) for s in spans if float(s.get("size", 0) or 0) > 0]
        if sizes and max(sizes) > rejoin_heading_size(med):
            return True
        content = [s for s in spans if str(s.get("text", "")).strip()]
        if content and all("bold" in str(s.get("font", "")).lower() for s in content):
            text = "".join(str(s.get("text", "")) for s in content).strip()
            return (len(text) < REJOIN_HEADING_MAX_LEN
                or not text.endswith((".", "!", "?", ":", ";")))
        return False

    def _inside_table(x0: float, y0: float, x1: float, y1: float) -> bool:
        # Padded: title/caption rows attached to the lattice are grid
        # content too — without the pad they vote a phantom band.
        # Page-relative (was a fixed 30pt).
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        pad = table_pad(height)
        return any(rb[0] - pad <= cx <= rb[2] + pad and rb[1] - pad <= cy <= rb[3] + pad
                   for rb in region_boxes)

    # Art boxes up front (shared with placement below): figure-caption
    # stacks beside art read in attach order, not page-column order —
    # caption/label lines touching art must not vote page bands.
    art_kept, _art_regions, _released_boxes = _collect_art_boxes(
        page, width, height, table_regions)
    fig_zones = [b for b, k, _s, _im, _h, _t in art_kept if k == BlockKind.FIGURE]

    def _near_figure(lb) -> bool:
        pad = figure_pad(height)
        return any(not (lb[2] < fb[0] - pad or lb[0] > fb[2] + pad
                        or lb[3] < fb[1] - pad or lb[1] > fb[3] + pad)
                   for fb in fig_zones)

    # Column bands from line-start x positions (major bands only). Every
    # line votes: the old running filter assumed x-ordered input but lines
    # arrive in block/y order, so a large x0 seen early (page number at
    # x=478) swallowed every smaller start after it (body at x=144 never
    # registered, stubs fell into the rail column and glued across 200pt
    # gaps). Grouping in _merge_bands owns the noise rejection instead.
    flat: list[tuple] = []
    for b in text_blocks:
        for ln in b.get("lines", []):
            lb = ln.get("bbox") or [0, 0, 0, 0]
            flat.append((ln, float(lb[0]), float(lb[1]), float(lb[2]), float(lb[3])))
    all_boxes = [(x0, y0, x1, y1) for _, x0, y0, x1, y1 in flat]

    def _vote_eligible(ln, lb, w) -> bool:
        # Every vote filter except the parallel-flow partner rule
        # (which needs the eligibility table itself).
        if w > FULL_WIDTH_FRACTION * width:
            return False
        if lb[1] < furniture_head_top(height) and lb[0] > furniture_head_x(width):
            return False
        if (lb[1] < furniture_title_top(height)
                and lb[0] > furniture_title_x(width)
                and _native_heading_like(ln, size_med)):
            return False
        if lb[1] > furniture_foot_top(height) and lb[0] > furniture_foot_x(width):
            return False
        if lb[0] > furniture_rail_x(width) and _native_heading_like(ln, size_med):
            return False
        if (w < furniture_body_w(width)
                and lb[0] > furniture_rail_x(width)
                and not _body_like(ln)):
            return False
        raw_t = "".join(s.get("text", "") for s in ln.get("spans", []))
        bare = re.sub(r"\s+", "", raw_t)
        if lb[0] > furniture_rail_x(width) and len(bare) <= FURNITURE_LABEL_MAX_CHARS:
            return False
        if _NUMERIC_RE.match(raw_t.strip()):
            return False
        if _inside_table(lb[0], lb[1], lb[2], lb[3]):
            return False
        if _near_figure(lb):
            return False
        x0, y0, x1, y1 = float(lb[0]), float(lb[1]), float(lb[2]), float(lb[3])
        h = y1 - y0
        if h <= 0:
            return True
        cand = _body_like(ln)
        for ox0, oy0, ox1, oy1 in all_boxes:
            oh = oy1 - oy0
            if oh <= 0:
                continue
            if (ox0 < x0 - vote_x(width)
                and min(y1, oy1) - max(y0, oy0) > sort_same_band_y(min(h, oh))):
                if cand and ox1 + vote_x(width) < x0:
                    continue  # parallel flow, not a wrap
                return False
        return True

    eligible = [
        _vote_eligible(ln, [x0, y0, x1, y1], x1 - x0)
        for ln, x0, y0, x1, y1 in flat
    ]
    starts: list[float] = []
    for i, (ln, x0, y0, x1, y1) in enumerate(flat):
        if not eligible[i]:
            continue
        w, h = x1 - x0, y1 - y0
        # Body-like short lines earn their vote only with an ELIGIBLE
        # parallel-flow partner: another vote-eligible line on the same
        # baseline starting >40pt away. 'right col body' pairs with
        # eligible 'left col body'; 'net cart' pairs only with
        # ineligible label shards ('T', 'F', '=') — no vote, no band.
        if w < furniture_body_w(width) and x0 > furniture_rail_x(width):
            partner = False
            for j, ob in enumerate(all_boxes):
                if not eligible[j] or abs(ob[0] - x0) <= furniture_partner_dist(width):
                    continue
                oy0, oy1, oh = ob[1], ob[3], ob[3] - ob[1]
                if oh <= 0:
                    continue
                if min(y1, oy1) - max(y0, oy0) > sort_same_band_y(min(h, oh)):
                    partner = True
                    break
            if not partner:
                continue
        starts.append(x0)
    starts.sort()
    columns = _merge_bands(starts, width)

    lines: list[Line] = []
    ghost_boxes: list[tuple] = []  # PUA-dropped arrow/bullet boxes (never lines)
    for bi, b in enumerate(text_blocks):
        for li, ln in enumerate(b.get("lines", [])):
            spans = [s for s in ln.get("spans", []) if str(s.get("text", ""))]
            if not spans:
                continue
            line_words = words_by_line.get(
                (raw_index.get(id(b), -1), li), [])
            span_words = _assign_span_words(
                [str(s.get("text", "")) for s in spans], line_words,
                [tuple(s.get("bbox") or (0, 0, 0, 0)) for s in spans])
            lb = ln.get("bbox") or [0, 0, 0, 0]
            box = (float(lb[0]), float(lb[1]), float(lb[2]), float(lb[3]))
            dominant = max(spans, key=lambda s: (len(str(s.get("text", ""))), float(s.get("size", 0) or 0)))
            line_base = float((dominant.get("bbox") or [0, 0, 0, 0])[3])
            out_spans = []
            symbol_ink = False
            for si, s in enumerate(spans):
                sb = s.get("bbox") or [0, 0, 0, 0]
                bold, italic = _span_style(s)
                cleaned, had_symbol = clean_span_text(str(s.get("text", "")), s.get("font"))
                # A private-use codepoint in a TEXT font (Calibri U+F072:
                # bullet substitute, vector arrow, wrapped-tail glyph) is
                # not math evidence by itself — position decides later
                # (_fold_vector_arrows reattaches arrows to their letter).
                # Symbol-font ink still counts (formula typography).
                if is_symbol_font(s.get("font")):
                    symbol_ink = True
                elif had_symbol and cleaned:
                    symbol_ink = True
                out_spans.append(
                    Span(
                        text=cleaned,
                        bbox=(float(sb[0]), float(sb[1]), float(sb[2]), float(sb[3])),
                        size=float(s.get("size", 0) or 0),
                        is_bold=bold,
                        is_italic=italic,
                        baseline_shift=line_base - float(sb[3]),
                        font=str(s.get("font") or ""),
                        color=_span_hex_color(s.get("color")),
                        origin_y=float((s.get("origin") or [0, 0])[1]),
                        word_boxes=span_words[si] if si < len(span_words) else [],
                        provenance=SpanProvenance(
                            block_index=bi, line_index=li, span_index=si,
                            detector=Detector.PYMUPDF, confidence=1.0,
                        ),
                    )
                )
                if not cleaned and had_symbol and not is_symbol_font(s.get("font")):
                    gb = (float(sb[0]), float(sb[1]), float(sb[2]), float(sb[3]))
                    if gb[2] > gb[0] and gb[3] > gb[1]:
                        ghost_boxes.append(gb)
            text = "".join(s.text for s in out_spans)
            if not text.strip():
                continue  # whitespace-only lines (blank spacers) carry no ink
            bullet = _classify_bullet(text)
            lines.append(Line(spans=out_spans, bbox=box, bullet=bullet,
                              symbol_ink=symbol_ink,
                              stream_index=len(lines)))

    _n0 = len(lines)
    # Math-track segregation (pre-merge): a line carrying structural math
    # ink skips prose merging below and passes through intact. Signals are
    # span-local (symbol font, baseline shift vs the line dominant, short
    # strong-char atom) — no row context needed; script roles confirm later
    # downstream. A line travels as a unit: one flagged span flags it all.
    for _ln in lines:
        for _s in _ln.spans or []:
            _tx = str(getattr(_s, "text", "") or "")
            if not _tx.strip():
                continue
            _sz = max(float(getattr(_s, "size", 0) or 0.0), 1.0)
            if is_symbol_font(getattr(_s, "font", "")):
                _ln.math_track = True
                break
            _shift = abs(float(getattr(_s, "baseline_shift", 0.0) or 0.0))
            if _shift > script_shift_tol(_sz):
                _ln.math_track = True
                break
            if (len(_tx.strip()) <= MATH_TRACK_ATOM_MAX_LEN
                    and any(c in MATH_TRACK_CHARS for c in _tx)):
                _ln.math_track = True
                break
    lines = _merge_visual_lines(lines)
    try:
        _arec("merge_visual_lines", "calls")
        _arec("merge_visual_lines", "line_delta", len(lines) - _n0)
    except Exception:  # noqa: BLE001
        pass

    _n0 = len(lines)
    # Fold runs BEFORE marks exist (it feeds them nothing); the
    # mark-driven arrow pass runs after Pass 0 below.
    _fold_vector_arrows(lines)
    _n_ghost = _fold_ghost_arrows(ghost_boxes, lines)
    try:
        _n_overbar = _fold_overbars(lines)
    except Exception:  # noqa: BLE001 — overbars never block segmentation
        _n_overbar = 0
    # Ghost leftovers (unattached PUA spans, blank spacers that rode
    # along) carry no readable ink past the fold — drop them before
    # grid placement so they never found bands or blocks.
    lines = [ln for ln in lines if ln.text.strip()]
    try:
        _arec("fold_vector_arrows", "calls")
        _arec("fold_vector_arrows", "line_delta", len(lines) - _n0)
        _arec("fold_vector_arrows", "ghost_attached", _n_ghost)
        _arec("fold_vector_arrows", "overbar_attached", _n_overbar)
    except Exception:  # noqa: BLE001
        pass

    # Pure-bbox grid placement: every line gets a (col, row) cell from
    # geometry alone. Spans inherit their line's cell plus a marker flag
    # so downstream math gates can enforce grid bounds without re-deriving
    # placement: same-cell ink may combine; cross-cell needs the stacked
    # fraction whitelist; markers never count as math ink.
    try:
        from learning_platform.pipeline.document.grid import build_page_grid as _build_grid
        _g = _build_grid([ln.bbox for ln in lines], width)
        for _i, _ln in enumerate(lines):
            _ln.grid_col = int(_g.col_id[_i]) if _i < len(_g.col_id) else -1
            _ln.grid_row = int(_g.row_id[_i]) if _i < len(_g.row_id) else -1
        _grid_bands = [(float(b[0]), float(b[-1])) for b in _g.col_bands]
        _grid_n_rows, _grid_med_h = len(_g.rows), float(_g.med_h)
    except Exception:  # noqa: BLE001 — grid never blocks segmentation
        _grid_bands, _grid_n_rows, _grid_med_h = [], 0, 0.0
    try:
        _MARK_SET = ("o", "\u2022", "-", "\u2013", "\u2014", "\u00b7", "\u2219")
        for _ln in lines:
            _lead = ""
            for _s in _ln.spans:
                _t = (_s.text or "").strip()
                if _t:
                    _lead = _t
                    break
            _is_mlead = (
                getattr(_ln, "bullet", "none") == "none" and _lead in _MARK_SET
            )
            for _si, _s in enumerate(_ln.spans):
                _s.grid_row = int(getattr(_ln, "grid_row", -1))
                _s.grid_col = int(getattr(_ln, "grid_col", -1))
                _s.is_marker = bool(_is_mlead and _si == 0)
    except Exception:  # noqa: BLE001 — stamping never blocks segmentation
        pass
    # Pass-0 furniture marking via repetition (like script_role): grid+profile, but only if text repeats across pages at similar x.
    # If no text repeats in the top/bottom zone, nothing is furniture — handles books with no header.
    try:
        _hdr_frac = furniture_top(height)
        _ph = height
        _min_row = min(int(getattr(ln, "grid_row", 99)) for ln in lines) if lines else -1
        _max_row = max(int(getattr(ln, "grid_row", -1)) for ln in lines) if lines else -1
        try:
            _all_sizes = sorted(float(s.size) for _l in lines for s in (_l.spans or [])
                                if (s.text or "").strip() and float(s.size or 0.0) > 0)
            _med_size = _all_sizes[len(_all_sizes) // 2] if _all_sizes else 0.0
        except Exception:
            _med_size = 0.0

        def _title_like(_ln) -> bool:
            # Bold or oversize vs the page median (mirrors resolve.py title
            # rescue): a masthead is not a margin label. Generic typography.
            try:
                _sizes = [float(s.size) for s in (_ln.spans or [])
                          if (s.text or "").strip() and float(s.size or 0.0) > 0]
                if not _sizes:
                    return False
                if _med_size and max(_sizes) > rejoin_heading_size(_med_size):
                    return True
                return all(bool(getattr(s, "is_bold", False)) for s in (_ln.spans or [])
                           if (s.text or "").strip())
            except Exception:
                return False

        def _section_label(_idx: int) -> bool:
            # A short colon line introducing dotted-leader entries
            # ('Contents:' before 'Table A ... 605') is a section label,
            # never margin furniture. Generic shape, never content.
            try:
                _t = ((lines[_idx].text or "").strip())
                if not _t.endswith(":") or len(_t) >= LABEL_MAX_LEN_CHARS:
                    return False
                for _nxt in lines[_idx + 1:]:
                    _nt = ((_nxt.text or "").strip())
                    if not _nt:
                        continue
                    return bool(re.search(r"\.{4,}|…", _nt))
                return False
            except Exception:
                return False

        # A rail presumes a main column: when every text band is
        # rail-positioned (a narrow single-column page), the band IS the
        # body — marking its top lines header would eat real content.
        _has_main_band = any(
            x0 >= furniture_col(width) for x0, _x1 in columns
        )
        # Rail-band columns: a rail-positioned band holding only short
        # lines, beside a main body band and without figure art, is a
        # margin rail top to bottom — not just at the top. Prose-length
        # lines or figure art protect the column (margin notes, figure
        # labels); label-only art-free rails are chrome.
        _rail_drop_cols: set[int] = set()
        if _has_main_band:
            _fig_x = [(fb[0], fb[2]) for fb in fig_zones]
            for _ci, (_cx0, _cx1) in enumerate(columns):
                if _cx0 >= furniture_col(width):
                    continue
                _col = [ln for ln in lines
                        if int(getattr(ln, "grid_col", -1)) == _ci
                        and (ln.text or "").strip()]
                if not _col:
                    continue
                if any(len(ln.text.strip()) >= REJOIN_MIN_TEXT_LEN
                       for ln in _col):
                    continue
                if any(not (fx1 < _cx0 or fx0 > _cx1)
                       for fx0, fx1 in _fig_x):
                    continue
                _rail_drop_cols.add(_ci)
        for _li, _ln in enumerate(lines):
            _is_top_candidate  = (_ln.bbox[1] < _hdr_frac
                and len(_ln.text.strip()) < CHROME_MAX_LEN)
            _is_bot_candidate  = (_ln.bbox[3] > _ph - _hdr_frac
                and len(_ln.text.strip()) < CHROME_MAX_LEN)
            role = "none"
            nt = " ".join(_ln.text.strip().lower().split())
            _ntk = (doc_id, nt)
            # Rail header at top (grid_col in rail via profile col_snap) is furniture even without repetition — grid, not x literal.
            # Two guardrails keep real titles: repeats still collapse
            # (first-wins), but a unique bold/oversize masthead or a
            # section label is body content, never a margin label.
            if (
                _is_top_candidate
                and nt
                and _has_main_band
                and _ln.grid_col
                in [
                    i
                    for i, (x0, x1) in enumerate(columns)
                    if x0 < furniture_col(width)
                ]
                and len(_ln.text.strip()) < CHROME_MAX_LEN
            ):
                # use grid col, not x<0.15*width literal — rail band is where grid_col is rail
                _seen = _SEEN_TOP.get(_ntk, [])
                _is_repeat = any(
                    abs(prev.bbox[0] - _ln.bbox[0]) < furniture_repeat_x(width)
                    for prev in _seen
                )
                if _is_repeat or not (_title_like(_ln) or _section_label(_li)):
                    # No-evidence drops stay inside proven rails: a body
                    # column's top line is content even when short, plain,
                    # and unrepeated (p102/103/104/106/107/150 lost problem
                    # text 1pt inside the top zone). Repeats collapse
                    # anywhere; rail membership gates the rest. A list item
                    # is content by construction (p43); section heads
                    # classify 'none', so repeating head furniture still
                    # collapses.
                    _no_ev = (_is_repeat
                              or _ln.grid_col in _rail_drop_cols) \
                        and getattr(_ln, "bullet", "none") == "none"
                    if _no_ev:
                        role = "header"
                _SEEN_TOP.setdefault(_ntk, []).append(_ln)
            elif _is_top_candidate and nt:
                seen = _SEEN_TOP.get(_ntk, [])
                is_repeat = any(
                    abs(prev.bbox[0] - _ln.bbox[0])
                    < furniture_repeat_x(width)
                    for prev in seen
                )
                if is_repeat:
                    # Mark only this line: earlier occurrences stay untouched
                    # until finalize_furniture elects the single keeper, so
                    # the first occurrence is never lost mid-stream.
                    role = "header"
                _SEEN_TOP.setdefault(_ntk, []).append(_ln)
            elif _is_bot_candidate and nt:
                seen = _SEEN_BOT.get(_ntk, [])
                is_repeat = any(
                    abs(prev.bbox[0] - _ln.bbox[0])
                    < furniture_repeat_x(width)
                    for prev in seen
                )
                if is_repeat:
                    # Same first-wins discipline as headers: repeats are
                    # marked here, the keeper is elected at finalize.
                    role = "footer"
                _SEEN_BOT.setdefault(_ntk, []).append(_ln)
            if _ln.grid_col in _rail_drop_cols:
                # Full rail band (mid-page labels too, not just the top
                # header): label-only art-free rail beside a main column.
                # Rides the header role into the same drop below; repeats
                # still collapse first-wins via the cache above.
                role = "header"
            _ln.furniture_role = role  # type: ignore[attr-defined]
            for _s in _ln.spans:
                _s.furniture_role = role  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 — marking never blocks
        pass
    # Generic furniture dedup: topmost grid_row with same normalized text as a
    # later heading is repeating header furniture, not body. Grid + size + position,
    # never string literal — any document's repeating header deduplicates.
    try:
        if lines and _grid_n_rows > 0:
            min_row = min(int(getattr(ln, "grid_row", 99)) for ln in lines)
            # Top furniture band: grid_row == min_row and near page top (profile-relative)
            _furn_frac = furniture_top(height)
            top_h = _furn_frac
            seen: dict[str, list] = {}
            for ln in lines:
                nt = " ".join(ln.text.strip().lower().split())
                if nt:
                    seen.setdefault(nt, []).append(ln)
            for nt, lns in seen.items():
                if len(lns) < 2:
                    continue
                # Keep the largest/boldest as body title, drop top small furniture copies
                lns_sorted = sorted(lns, key=lambda l: (max((s.size for s in l.spans), default=0), any(s.is_bold for s in l.spans)), reverse=True)
                body = lns_sorted[0]
                for dup in lns_sorted[1:]:
                    if int(getattr(dup, "grid_row", -1)) == min_row and dup.bbox[1] < top_h:
                        # Furniture is smaller or non-bold vs body
                        if max((s.size for s in dup.spans), default=0) < max((s.size for s in body.spans), default=0) or not any(s.is_bold for s in dup.spans):
                            dup._furniture = True  # type: ignore[attr-defined]
            lines = [ln for ln in lines if not getattr(ln, "_furniture", False)]
            # Generic furniture via grid/profile repetition — header/footer already marked as furniture_role via repetition, no y/x/len assumption
            try:
                for ln in list(lines):
                    if getattr(ln, "_furniture", False):
                        continue
                    fr = getattr(ln, "furniture_role", "none")
                    if fr in ("header", "footer"):
                        ln._furniture = True  # type: ignore[attr-defined]
                lines = [ln for ln in lines if not getattr(ln, "_furniture", False)]
            except Exception:
                pass
            # Re-stamp grid after furniture drop so row ids stay contiguous
            if len(lines) != len(_g.col_id):  # type: ignore[name-defined]
                try:
                    from learning_platform.pipeline.document.grid import (
                        build_page_grid as _rebuild,
                    )
                    _gr = _rebuild([ln.bbox for ln in lines], width)
                    for _i, _ln in enumerate(lines):
                        _ln.grid_col = int(_gr.col_id[_i]) if _i < len(_gr.col_id) else -1
                        _ln.grid_row = int(_gr.row_id[_i]) if _i < len(_gr.row_id) else -1
                    _grid_bands = [(float(b[0]), float(b[-1])) for b in _gr.col_bands]
                    _grid_n_rows, _grid_med_h = len(_gr.rows), float(_gr.med_h)
                except Exception:
                    pass
    except Exception:  # noqa: BLE001 — furniture never blocks
        pass

    # Pixel-blob arrow recovery (extraction-time, pre-Pass-0): the
    # ARROW POLICY lives here, not in pixel_glyphs. That module only
    # turns (pixels + hint) into a measured box; this site decides
    # which pixels deserve the question - lines already carrying a
    # natively folded arrow (sibling precedent), bare single body
    # letters, windows proportional to the candidate's own box.
    # Measured ink becomes an ordinary \uf072 span, so Pass-0 marking
    # + the marked-arrow fold below run unchanged. Never raises,
    # never invents notation.
    try:
        _arec("pixel_glyph_arrows", "recovered",
              _recover_arrows_from_pixels(page, lines))
    except Exception:  # noqa: BLE001 — recovery never blocks segmentation
        pass

    # Pass 0 — row-relative script marking (scripts first): every span
    # is marked sub/super/arrow/none from row-baseline displacement and
    # size ratio only. Downstream consumes marks; nothing recomputes them.
    # Detached arrows attach right after (marks prove arrow-ness).
    try:
        from learning_platform.pipeline.document.scripts import mark_row_scripts as _mark_scripts
        _script_ev = _mark_scripts(lines)
        try:
            _arec("mark_row_scripts", "calls")
            _arec("mark_row_scripts", "marked",
                  sum(1 for _ln in lines for _s in _ln.spans
                      if getattr(_s, "script_role", "none") != "none"))
            _arec("fold_marked_arrows", "attached", _fold_marked_arrows(lines))
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001 — scripts never block segmentation
        pass
    # Line-local re-mark (0.6): row medians poison lines whose own
    # baseline differs (Table B '9.8s m2' froze 's' as none, and
    # detect consumed it before resolve regrouped). Every line with
    # its own small class is re-judged against its own baseline;
    # size-uniform lines keep the row verdict (helper no-ops).
    try:
        from learning_platform.pipeline.document.scripts import (
            mark_line_scripts as _remark_line,
        )
        for _ln in lines:
            try:
                _remark_line(_ln)
            except Exception:  # noqa: BLE001 — keep row mark
                pass
    except Exception:  # noqa: BLE001 — remark never blocks segmentation
        pass

    # Text decorations (underline / strikethrough) from vector rules.
    # Display-only: flags ride to the UI on spans; they never gate
    # grouping, math, or reading order. Stacked-fraction vincula and
    # table/figure rules are explicitly excluded, never attributed.
    try:
        _mark_text_decorations(page, lines, region_boxes, fig_zones)
        try:
            _arec("mark_text_decorations", "calls")
            _arec("mark_text_decorations", "marked",
                  sum(1 for _ln in lines for _s in _ln.spans
                      if getattr(_s, "is_underline", False)
                      or getattr(_s, "is_strikethrough", False)))
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001 — decorations never block segmentation
        pass

    # Drawn vincula bound to lines (grid-safe division evidence): hairline
    # bars with ink tight above AND below ride on every line they touch,
    # so emit can split band-merged rows (mv²/r) the text gates cannot
    # see. Runs after marks/decorations so _is_fraction_bar observes
    # final geometry; table row-rules fail the gated test there
    # (inside a ruled box, disjoint rows still read as separators;
    # outside every box a short tight rule binds its row's halves).
    try:
        _all_rules = _horizontal_rules(page)
        # Rule-set repetition map: identical bar geometry at distinct
        # y's repeats a drawn ruling at row pitch (see _is_fraction_bar).
        # Best-effort and exact-only; never blocks binding.
        _geom_ys: dict = {}
        try:
            for _rr in _all_rules or []:
                try:
                    _geom_ys.setdefault(
                        (float(_rr[0]), float(_rr[2])), set()).add(
                            float(_rr[1]))
                except (TypeError, ValueError, IndexError):
                    continue
        except Exception:  # noqa: BLE001 — repetition never blocks binding
            _geom_ys = {}
        _repeated = {_g for _g, _ys in _geom_ys.items() if len(_ys) > 1}
        _vins = [r for r in _all_rules if _is_fraction_bar(
            r, lines, region_boxes, _repeated,
            # Figure-box borders are structure too (p0036: Example-box
            # top edge); border veto only, interiors still bind.
            # Released text panels count as bounds as well (their
            # borders are still drawn box structure, never vincula).
            border_boxes=list(fig_zones) + list(_released_boxes)
        )] if _all_rules else []
        if _vins:
            for _ln in lines:
                try:
                    _lx0 = min(s.bbox[0] for s in _ln.spans)
                    _lx1 = max(s.bbox[2] for s in _ln.spans)
                    _ly0 = min(s.bbox[1] for s in _ln.spans)
                    _ly1 = max(s.bbox[3] for s in _ln.spans)
                except ValueError:
                    continue
                _ln.bars = [r for r in _vins
                            if r[0] <= _lx1 and r[2] >= _lx0
                            and _ly0 - bar_assign_band(_grid_med_h)
                            <= r[1] <= _ly1 + bar_assign_band(_grid_med_h)]
    except Exception:  # noqa: BLE001 — bars never block segmentation
        pass

    # Keep-together clusters (math ink only): one grouping pass over grid
    # placement + relative gaps, computed once here. Resolve consumes the
    # ids instead of re-deriving grouping from scratch; prose never
    # clusters (ink-gated inside), so prose flow cannot observe them.
    try:
        _kids = _keep_cluster_ids(lines, _grid_med_h)
        for _ln, _kc in zip(lines, _kids):
            _ln.keep_cluster = int(_kc)
        try:
            _arec("keep_clusters", "calls")
            _arec("keep_clusters", "clustered",
                  sum(1 for _c in _kids if _c >= 0))
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001 — clusters never block segmentation
        pass

    if not lines:
        layout = PageLayout(page_no=pno, width=width, height=height,
                            columns=[Column(x0=0.0, x1=width, blocks=[])])
        _add_art_blocks(page, layout, width, height, table_regions, art_kept)
        layout.census = _take_census(layout)
        _finish_census(layout, table_regions, text_blocks)
        return layout

    # Freeze the seat: global band-sort order, assigned once, never moved
    # downstream (later stages annotate; merges keep the head's index).
    for idx, ln in enumerate(_line_sort_key(lines)):
        ln.reading_index = idx

    heights = sorted(b[3] - b[1] for b in (ln.bbox for ln in lines) if b[3] > b[1])
    med_h = heights[len(heights) // 2] if heights else 0.0
    med_size = sorted(s.size for ln in lines for s in ln.spans if s.size > 0)
    med_size = med_size[len(med_size) // 2] if med_size else 0.0
    if med_h <= 0:
        # Degenerate boxes (zero-height lines): fall back to the page's own
        # type size instead of an absolute point value.
        med_h = med_size
    _demote_subscript_markers(lines, med_size)

    # Diagonal cancellation strokes (t ↦ t slash-outs): short steep vector
    # rules through glyph centers, never near-horizontal rules or art-zone
    # ink. Marks spans cancelled; emit renders \cancel and pairs twins.
    # All bounds are fractions of the page's own median line height.
    try:
        # Skip zones are regions, not strokes: images, table lattices,
        # and connected (>1-stroke) art. A singleton vector stroke is a
        # stroke candidate itself — including the cancellation slashes
        # _cancel_strokes is about to read. Zoning a slash skips the
        # very span it strikes (e_equations eq7 lost its \cancel when
        # the slash's own cluster became a zone). Stroke count rides
        # on the kept entries; nothing new measured here.
        _cancel_zones = [b for b, k, _s, _im, _h, _t in (art_kept or [])
                         if _im or int(_s or 0) >= 2] + region_boxes
        _arec("cancel_strokes", "calls")
        _arec("cancel_strokes", "marked",
              _cancel_strokes(page, lines, med_h, _cancel_zones))
    except Exception:  # noqa: BLE001 — decoration never blocks segmentation
        pass

    # Per-page calibration: the page's own gap valley owns the break
    # threshold (bounded); sparse/unimodal pages fall back to legacy.
    from learning_platform.pipeline.document.profile import calibrate_gaps as _calibrate
    from learning_platform.pipeline.document.profile import calibrate_indent as _cal_indent
    from learning_platform.pipeline.document.profile import calibrate_sizes as _cal_sizes

    _ordered = _line_sort_key(lines)
    _pg_gaps_all = [b.bbox[1] - a.bbox[3] for a, b in zip(_ordered, _ordered[1:])]
    # Exclude art gaps via grid/profile geography: gap that overlaps a FIGURE/TABLE bbox is art, not text leading
    _art_boxes_all = [b for b, k, _s, _im, _h, _t in (art_kept or [])] + region_boxes
    _pg_gaps = []
    for a, b in zip(_ordered, _ordered[1:]):
        gap = b.bbox[1] - a.bbox[3]
        y0, y1 = a.bbox[3], b.bbox[1]
        is_art_gap = any(not (y1 < fb[1] or y0 > fb[3]) and not (b.bbox[2] < fb[0] or b.bbox[0] > fb[2]) for fb in _art_boxes_all) if _art_boxes_all else False
        if not is_art_gap:
            _pg_gaps.append(gap)
    if len(_pg_gaps) < PROFILE_MIN_GAPS and len(_pg_gaps_all) >= PROFILE_MIN_GAPS:
        _pg_gaps = _pg_gaps_all
    _prof = _calibrate(_pg_gaps, med_h)
    _break_override: float | None = None
    if _prof.get("method") == "calibrated":
        _break_override = float(_prof["break_gap"])
    _size_prof = _cal_sizes([s.size for ln in lines for s in ln.spans])
    _marker_x0s = [ln.bbox[0] for ln in lines if ln.bullet != "none"]
    _indent_prof = _cal_indent(_marker_x0s, width, med_h)
    _indent_step = float(_indent_prof.get("indent_step", 0.0) or 0.0) or None
    _col_snap = float(_indent_prof.get("col_snap", 0.0) or 0.0) or None

    # Assign columns; full-width lines read in column 0 at their y position.
    # Short lines prefer the band they START in: a stub ('Details',
    # 'same vector:') centered over the rail band belongs to the body
    # band it starts at, not the narrow band its center falls in.
    # Otherwise stubs glue to rail text across 200pt gaps. Containment by
    # x0 (not center): a line belongs to the column it starts in — center
    # voting strands short wrap tails ('object during a collision.') in a
    # neighboring band, shattering the sentence across columns.
    def col_of(box: tuple) -> int:
        if (box[2] - box[0]) > FULL_WIDTH_FRACTION * width:
            return 0
        _snap = _col_snap if _col_snap else med_h
        for i, (x0, x1) in enumerate(columns):
            if abs(box[0] - x0) <= _snap:
                return i
        _tol = col_assign_tol(_snap)
        for i, (x0, x1) in enumerate(columns):
            if x0 - _tol <= box[0] <= x1 + _tol:
                return i
        cx = (box[0] + box[2]) / 2.0
        best, best_d = 0, float("inf")
        for i, (x0, x1) in enumerate(columns):
            if x0 - _tol <= cx <= x1 + _tol:
                return i
            d = min(abs(cx - x0), abs(cx - x1))
            if d < best_d:
                best, best_d = i, d
        return best

    per_col: list[list[Line]] = [[] for _ in columns] or [[]]
    if not columns:
        columns = [(0.0, width)]
        per_col = [[]]
    line_col: dict[int, int] = {}
    for ln in _line_sort_key(lines):
        ci = col_of(ln.bbox)
        per_col[ci].append(ln)
        line_col[id(ln)] = ci

    # Native-block majority column: a line leaving its block's home band
    # moved for a column reason (wrap tail pulled to a neighbor).
    block_cols: dict[int, list[int]] = {}
    for ln in lines:
        if ln.spans:
            block_cols.setdefault(ln.spans[0].provenance.block_index, []).append(line_col[id(ln)])
    block_home = {bi: max(set(v), key=v.count) for bi, v in block_cols.items()}

    def _is_merged(ln: Line) -> bool:
        seen = {(s.provenance.block_index, s.provenance.line_index) for s in ln.spans}
        return len(seen) > 1

    def _is_equation_row(ln: Line) -> bool:
        # Short centered row (display math, subscript shard): narrow and
        # starting well right of the body edge (tails start at x0≈144).
        w = ln.bbox[2] - ln.bbox[0]
        return w < equation_row_w(width) and ln.bbox[0] > equation_row_x(width)

    for ln in lines:
        if ln.reading_index == ln.stream_index:
            ln.reorder_reason = "none"
        elif _is_merged(ln):
            ln.reorder_reason = "wrap_merge"
        elif _is_equation_row(ln):
            ln.reorder_reason = "equation_row"
        elif ln.spans and line_col[id(ln)] != block_home.get(ln.spans[0].provenance.block_index, line_col[id(ln)]):
            ln.reorder_reason = "column_assign"
        else:
            # Stream order was never visual (block-grouped authoring
            # order vs band reading order) — the move restores it.
            ln.reorder_reason = "native_scramble"

    cols = []
    for (x0, x1), bucket in zip(columns, per_col):
        blocks = _to_blocks(bucket, med_h, med_size, _break_override,
                            _indent_step=_indent_step)
        cols.append(Column(x0=x0, x1=x1, blocks=blocks))
    layout = PageLayout(page_no=pno, width=width, height=height, columns=cols,
                      grid_col_bands=_grid_bands, grid_n_rows=_grid_n_rows,
                      grid_med_h=_grid_med_h,
                      profile_break_gap=float(_prof.get("break_gap", 0.0) or 0.0),
                      profile_wrap_gap=float(_prof.get("wrap_gap", 0.0) or 0.0),
                      profile_method=str(_prof.get("method", "")),
                      profile_sparse=bool(_prof.get("sparse", False)),
                      profile_body_size=float(_size_prof.get("body_size", 0.0) or 0.0),
                      profile_small_size=float(_size_prof.get("small_size", 0.0) or 0.0),
                      profile_size_method=str(_size_prof.get("method", "")),
                      profile_indent_step=float(_indent_prof.get("indent_step", 0.0) or 0.0),
                      profile_col_snap=float(_indent_prof.get("col_snap", 0.0) or 0.0),
                      profile_indent_method=str(_indent_prof.get("method", "")))
    # MatrixedGroup: rule-cross-verified compartment grids (open line-drawn
    # tables). Text proposes, vector rules dispose; real TABLE lattice wins
    # (pull skips built TABLEs; the detector vetoes lattice regions).
    # Matrixed runs BEFORE rowonly: a ruled grid owns its lines, and
    # rowonly's prose-only input then sees true leftovers — so a ruled
    # page is never shredded into column strips (a2_p03: 218 h-rules
    # verify a 220-line full-width grid; rowonly-first double-claimed 65
    # of its lines into 8 column-strip duplicates).
    # Consumed lines MOVE into the group block (single owner) so neither
    # resolve nor emit ever sees them twice.
    try:
        _lg_snap = float(layout.profile_col_snap) if float(layout.profile_col_snap or 0) > 0 else med_h
    except Exception:
        _lg_snap = med_h
    try:
        _lg_groups = _matrixed_groups(lines, table_regions, _lg_snap, page)
        for _lg_group, _lg_lines in _lg_groups:
            _lg_ids = {id(ln) for ln in _lg_lines}
            # Single ownership: pull grouped lines out of every flow block.
            for _col in layout.columns:
                for _b in _col.blocks:
                    if _b.kind in (BlockKind.MATRIXED_GROUP,
                                         BlockKind.TABLE):
                        continue  # never reconsider built groups/tables
                    _b.lines[:] = [ln for ln in _b.lines if id(ln) not in _lg_ids]
                _col.blocks[:] = [b for b in _col.blocks
                                  if b.lines or b.kind in (BlockKind.FIGURE, BlockKind.TABLE)]
            _lg_block = Block(kind=BlockKind.MATRIXED_GROUP, lines=list(_lg_lines),
                              bbox=_lg_group.bbox, matrixed_group=_lg_group,
                              grid_col=min(int(getattr(ln, "grid_col", -1)) for ln in _lg_lines) if _lg_lines else -1,
                              grid_row0=min(int(getattr(ln, "grid_row", -1)) for ln in _lg_lines) if _lg_lines else -1,
                              grid_row1=max(int(getattr(ln, "grid_row", -1)) for ln in _lg_lines) if _lg_lines else -1)
            # Attach to body column (or first) — column placement is via grid x, not y
            _lg_col = 0
            if layout.columns:
                # Prefer the column whose x band overlaps the group's bbox center
                _cx = (_lg_group.bbox[0] + _lg_group.bbox[2]) / 2.0 if _lg_group.bbox[2] > _lg_group.bbox[0] else 0.0
                for _ci, _col in enumerate(layout.columns):
                    _snap = col_assign_snap(width)
                    if _col.x0 - _snap <= _cx <= _col.x1 + _snap:
                        _lg_col = _ci
                        break
                else:
                    _lg_col = max(range(len(layout.columns)), key=lambda i: sum(len(b.lines) for b in layout.columns[i].blocks))
            layout.columns[_lg_col].blocks.append(_lg_block)
            # Keep reading order y-sorted within column
            for _col in layout.columns:
                _col.blocks.sort(key=lambda b: (b.bbox[1], b.bbox[0]))
    except Exception:
        pass
    # Inferred-grid rebuild: a matrixed group with ruled rows but zero
    # interior verticals is a rows-only table with no column ink
    # (Table C): its coarse x-bands give way to data-consensus slots,
    # never to space splitting. Runs before rowonly so pulled
    # header/top lines never leak into prose stacks.
    try:
        _ig_h = _stitch_h(_horizontal_rules(page))
        _ig_h_raw = _horizontal_rules(page)
        _ig_v = _stitch_v(_vertical_rules(page))
        try:
            _ig_etol = col_assign_snap(float(width))
        except (TypeError, ValueError):
            _ig_etol = 0.0
    except Exception:  # noqa: BLE001 — no vector layer, keep grids
        _ig_h, _ig_v, _ig_h_raw, _ig_etol = [], [], [], 0.0
    try:
        for _col in layout.columns:
            for _b in list(_col.blocks):
                if _b.kind != BlockKind.MATRIXED_GROUP:
                    continue
                if _b.matrixed_group is None or bool(
                        getattr(_b.matrixed_group, "inferred", False)):
                    continue
                try:
                    _rebuild_inferred_grid(_b, _ig_h, _ig_h_raw, _ig_v,
                                           layout, _lg_snap,
                                           _ig_etol)
                except Exception:  # noqa: BLE001 — keep verified grid
                    _LOG.debug("inferred grid rebuild failed; keeping MG",
                               exc_info=True)
    except Exception:  # noqa: BLE001 — rebuild never blocks segment
        pass
    # RowonlyMatrixedGroup: single-column row stacks with no stable
    # x-bands (TOC entries, quantity columns). Same single-owner
    # discipline as matrixed groups; real TABLE lattice and figure art
    # win (unclaimable lines are skipped inside the detector).
    try:
        _ro_lines = [ln for _col in layout.columns for _b in _col.blocks
                     if _b.kind == BlockKind.PROSE for ln in _b.lines]
        _ro_art = [b for b, _k, _s, _im, _h, _t in (art_kept or [])]
        _ro_groups = _rowonly_groups(_ro_lines, table_regions, _ro_art, med_h)
        for _ro_group, _ro_group_lines in _ro_groups:
            _ro_ids = {id(ln) for ln in _ro_group_lines}
            for _col in layout.columns:
                for _b in _col.blocks:
                    if _b.kind == BlockKind.TABLE:
                        continue  # never reconsider a built table
                    _b.lines[:] = [ln for ln in _b.lines if id(ln) not in _ro_ids]
                _col.blocks[:] = [b for b in _col.blocks
                                  if b.lines or b.kind in (BlockKind.FIGURE, BlockKind.TABLE)]
            _ro0 = (int(getattr(_ro_group_lines[0], "grid_col", -1))
                    if _ro_group_lines else -1)
            _ro_rows = [int(getattr(ln, "grid_row", -1))
                        for ln in _ro_group_lines]
            _ro_block = Block(kind=BlockKind.TABLE, lines=list(_ro_group_lines),
                              bbox=_ro_group.bbox, table_rows=_ro_group.n_rows,
                              table_cols=1,
                              table_cells=[[t] for t in _ro_group.rows],
                              rowonly_group=_ro_group,
                              grid_col=_ro0,
                              grid_row0=min(_ro_rows) if _ro_rows else -1,
                              grid_row1=max(_ro_rows) if _ro_rows else -1)
            _ro_col = 0
            if layout.columns:
                _cx = ((_ro_group.bbox[0] + _ro_group.bbox[2]) / 2.0
                       if _ro_group.bbox[2] > _ro_group.bbox[0] else 0.0)
                for _ci, _col in enumerate(layout.columns):
                    _snap = col_assign_snap(width)
                    if _col.x0 - _snap <= _cx <= _col.x1 + _snap:
                        _ro_col = _ci
                        break
                else:
                    _ro_col = max(
                        range(len(layout.columns)),
                        key=lambda i: sum(len(b.lines)
                                          for b in layout.columns[i].blocks))
            layout.columns[_ro_col].blocks.append(_ro_block)
            for _col in layout.columns:
                _col.blocks.sort(key=lambda b: (b.bbox[1], b.bbox[0]))
    except Exception:
        _LOG.debug("row-only grouping failed; keeping flow layout", exc_info=True)
    _add_art_blocks(page, layout, width, height, table_regions, art_kept)
    layout.census = _take_census(layout)
    _finish_census(layout, table_regions, text_blocks)
    if isinstance(doc_units, dict) and doc_units:
        layout.doc_units = dict(doc_units)
    return layout


def _finish_census(layout: PageLayout, table_regions, text_blocks) -> None:
    """Table verification + band provenance, frozen into the census."""
    checks = _verify_tables(table_regions, text_blocks)
    layout.census.n_tables_verified = sum(1 for c in checks if c["verified"])
    layout.census.table_checks = checks
    fig_boxes = [b.bbox for col in layout.columns for b in col.blocks
                 if b.kind == BlockKind.FIGURE]
    tab_boxes = [reg["bbox"] for reg in table_regions]
    import re as _re

    all_sizes = sorted(
        s.size for col in layout.columns for b in col.blocks for ln in b.lines
        for s in ln.spans if s.size > 0
    )
    page_med = all_sizes[len(all_sizes) // 2] if all_sizes else 0.0

    def _band_is_inset(col) -> bool:
        # Inset example/text block (06e p2: example at x0≈300 inset from
        # the 144 body edge): a prose band living inside the body's
        # vertical span. Resolve interleaves it in y-order; it is never
        # a page column. Table/figure bands are claimed above.
        if body_col is None or col is body_col:
            return False
        blines = [ln for b in body_col.blocks for ln in b.lines if ln.bbox[3] > ln.bbox[1]]
        clines = [ln for b in col.blocks for ln in b.lines if ln.bbox[3] > ln.bbox[1]]
        if not blines or not clines:
            return False
        blo = min(ln.bbox[1] for ln in blines)
        bhi = max(ln.bbox[3] for ln in blines)
        clo = min(ln.bbox[1] for ln in clines)
        chi = max(ln.bbox[3] for ln in clines)
        if max(0.0, min(bhi, chi) - max(blo, clo)) / max(1.0, chi - clo) < INSET_BAND_RATIO:
            return False
        n = 0
        has_math = False
        from learning_platform.pipeline.document.detect import MATH_HINT_RE as _MHR

        for ln in clines:
            # Detect-independent math signal (census freezes pre-detect):
            # hint glyphs or digit+operator combos.
            t = ln.text.strip()
            if _MHR.search(t) or (re.search(r"\d", t)
                                  and re.search(r"[+\-×÷*/^°=<>]", t)):
                has_math = True
            if not ln.spans:
                continue
            dom = max(ln.spans, key=lambda s: len(s.text))
            if (page_med and abs(dom.size - page_med) / page_med <= MERGE_SAME_SIZE_DRIFT_FRAC
                    and _re.fullmatch(r"[A-Za-z\s',;:\-.()—–’']+", ln.text.strip())):
                n += 1
        # Prose inset (worked example) or math inset (solution steps):
        # either way resolve interleaves it in y-order. A figure-less
        # band of pure labels with no math signal stays unexplained.
        return n >= 2 or has_math

    roles: list[str] = []
    line_counts = [sum(len(b.lines) for b in col.blocks) for col in layout.columns]
    if len(layout.columns) == 1:
        # One band holds the whole page flow (Contents pages,
        # single-column layouts): furniture separation is resolve's
        # job (rail/header bbox rules), not a band split.
        layout.census.band_roles = ["body"]
        return
    body_idx = -1
    _rail_x0 = census_rail_x0(layout.width)
    _rail_x1 = census_rail_x1(layout.width)
    _body_x = census_body_x(layout.width)
    # Detected rail edge: the rightmost x1 among rail-shaped bands. The
    # mixed-band test keys off this page-measured edge, never a fixed
    # point. No rail band → the width-relative rail shape (same ruler
    # as the rail test itself).
    _rail_edge = max(
        [c.x1 for c in layout.columns
         if c.x0 < _rail_x0 and c.x1 <= _rail_x1],
        default=_rail_x1)
    for col in layout.columns:
        if col.x0 < _rail_x0 and col.x1 <= _rail_x1:
            continue  # rail-shaped bands never own body, even when their
            # vote pad spans the body edge (footer votes stretch the band)
    if body_idx < 0:
        # No dominant band claimed body: the body is where most ink
        # lives. Table/formula bands start right of the left third, so
        # they can never win this.
        cands = [(line_counts[i], i) for i, col in enumerate(layout.columns)
                 if col.x0 < _body_x
                 and not (col.x0 < _rail_x0 and col.x1 <= _rail_x1)]
        if cands:
            body_idx = max(cands)[1]
    body_col = layout.columns[body_idx] if 0 <= body_idx < len(layout.columns) else None
    for i, col in enumerate(layout.columns):
        _band_tol = figure_band_tol(layout.grid_med_h or DEGENERATE_MED_H_PT)
        bw = max(1.0, col.x1 - col.x0)
        xs = [ln.bbox[0] for b in col.blocks for ln in b.lines]
        if col.x0 < _rail_x0 and col.x1 <= _rail_x1:
            roles.append("rail")
        elif (any(x < _rail_x0 for x in xs)
                and any(x >= _rail_edge for x in xs)):
            # Mixed band: rail furniture + content left edges glued by one
            # vote chain. The split sits at the detected rail edge, so a
            # title starting just inside the rail band still reads mixed
            # at any page size. Seats hold; RESOLVE owns the split.
            roles.append("mixed")
        elif i == body_idx:
            roles.append("body")
        elif col.x0 > _body_x and any(
                max(0.0, min(col.x1, rb[2]) - max(col.x0, rb[0])) >= inset_band(bw)
                for rb in tab_boxes):
            roles.append("table")
        elif any(max(0.0, min(col.x1, fb[2]) - max(col.x0, fb[0])) >= inset_band(bw)
                 or col.x0 - _band_tol <= (fb[0] + fb[2]) / 2.0 <= col.x1 + _band_tol
                 for fb in fig_boxes):
            roles.append("figure")
        elif _band_is_inset(col):
            roles.append("inset")
        else:
            roles.append("unexplained")
    layout.census.band_roles = roles


def _take_census(layout: PageLayout) -> PageCensus:
    """Freeze the page census: counts stored once, verified downstream."""
    from learning_platform.pipeline.document.models import BlockKind, PageCensus

    lines_per, blocks_per, bands = [], [], []
    n_text = n_blocks = n_figs = n_tabs = n_bul = n_sym = n_re = 0
    reasons: dict[str, int] = {}
    for col in layout.columns:
        bands.append((col.x0, col.x1))
        n_bl = len(col.blocks)
        n_ln = sum(len(b.lines) for b in col.blocks)
        lines_per.append(n_ln)
        blocks_per.append(n_bl)
        n_blocks += n_bl
        n_text += n_ln
        for b in col.blocks:
            if b.kind == BlockKind.FIGURE:
                n_figs += 1
            elif b.kind == BlockKind.TABLE:
                n_tabs += 1
            for ln in b.lines:
                if ln.bullet != "none":
                    n_bul += 1
                if ln.symbol_ink:
                    n_sym += 1
                if ln.reading_index != ln.stream_index:
                    n_re += 1
                    reasons[ln.reorder_reason] = reasons.get(ln.reorder_reason, 0) + 1
    return PageCensus(
        n_columns=len(layout.columns),
        lines_per_column=lines_per,
        blocks_per_column=blocks_per,
        n_text_lines=n_text,
        n_blocks=n_blocks,
        n_figures=n_figs,
        n_tables=n_tabs,
        n_bullets=n_bul,
        n_symbol_lines=n_sym,
        n_reordered=n_re,
        reorder_reasons=reasons,
        column_bands=bands,
    )


def _merge_bands(starts: list[float], width: float) -> list[tuple[float, float]]:
    if not starts:
        return [(0.0, width)]
    groups: list[list[float]] = [[starts[0]]]
    for x in starts[1:]:
        if x - groups[-1][-1] <= band_merge_gap(width):
            groups[-1].append(x)
        else:
            groups.append([x])
    kept = [g for g in groups if len(g) >= 2]
    # A lone band far from the rest is a real sparse column (single-line
    # columns on test pages); a lone band near a kept band is indent noise.
    for g in groups:
        if len(g) != 1:
            continue
        if all(abs(g[0] - x) > band_lone(width) for kept_band in kept for x in kept_band):
            kept.append(g)
    if not kept:
        return [(min(starts), max(starts) + band_pad(width))]
    bands = [(min(g), max(g) + band_pad(width)) for g in kept]
    bands.sort()
    clamped: list[tuple[float, float]] = []
    for i, (x0, x1) in enumerate(bands):
        if i + 1 < len(bands):
            x1 = min(x1, bands[i + 1][0] - art_contain(width))
        clamped.append((x0, x1))
    return clamped


def _to_blocks(bucket: list[Line], med_h: float, med_size: float, break_override: float | None = None, _indent_step: float | None = None) -> list[Block]:
    # Bucket-local reading order: the global sort interleaves other
    # columns' lines between wrap fragments, breaking the adjacency the
    # x-priority bubble needs. Re-sort within the column.
    bucket = _line_sort_key(bucket)
    _fix_indent_subordination(bucket, _indent_step)
    if not bucket:
        return []
    gaps = [b.bbox[1] - a.bbox[3] for a, b in zip(bucket, bucket[1:])]
    # Text leading via grid: gap that spans a figure/table row is art, not text — grid will break art
    # Use bucket-local grid_row delta: art gaps have grid_row jump >1 + figure between, not 5×
    art_gaps_idx = set()
    for idx, (a, b) in enumerate(zip(bucket, bucket[1:])):
        if abs(int(getattr(b, "grid_row", -1)) - int(getattr(a, "grid_row", -1))) > 1:
            # Check if any figure/table sits between these text rows via y
            y0, y1 = a.bbox[3], b.bbox[1]
            # For bucket, use its own lines' grid, not page art boxes here; rely on grid jump
            art_gaps_idx.add(idx)
    text_gaps = [g for i, g in enumerate(gaps) if i not in art_gaps_idx]
    gaps_for_med = text_gaps if len(text_gaps) >= PROFILE_MIN_GAPS else gaps
    # Few-gap buckets have no usable median: fall back to line height so
    # a 78pt gulf between two stubs (summary prompt + footer) still
    # breaks instead of becoming its own median. Medians of 1–3 samples
    # are noise, not leading. A median far above line height means a
    # sparse column (scattered strays), not wide leading — cap it, or
    # nothing in the column ever splits.
    med_gap = (
        sorted(gaps_for_med)[len(gaps_for_med) // 2]
        if len(gaps_for_med) >= PROFILE_MIN_GAPS
        else med_h
    )
    med_gap = med_gap or med_h
    if med_gap > block_gap_clamp(med_h):
        med_gap = med_h
    blocks: list[Block] = []
    current: list[Line] = []

    def flush() -> None:
        if current:
            blocks.append(_make_block(current, med_size))
            current.clear()

    prev: Line | None = None
    prev_heading = False
    for ln in bucket:
        if prev is None:
            current.append(ln)
            prev, prev_heading = ln, _is_heading_like(ln, med_size)
            continue
        gap = ln.bbox[1] - prev.bbox[3]
        heading_like = _is_heading_like(ln, med_size)
        # A heading line always starts a fresh block; the line after a
        # heading starts another (wrapped multi-line titles re-merge in
        # RESOLVE, which owns cross-line role decisions).
        if heading_like or (prev_heading and not heading_like):
            flush()
            current.append(ln)
        elif _break_definition(prev, ln, med_h):
            flush()
            current.append(ln)
        elif any(_TERM_COLON_RE.match(l.text.strip()) and any(s.is_bold for s in l.spans) for l in current) and _has_bold_label_generic(ln):
            # Block holds a definition; next definition label starts new block even when prev is a continuation tail (e.g. "3.C" tail before "Mastery:")
            flush()
            current.append(ln)
        elif _same_paragraph(prev, ln, med_h):
            current.append(ln)
        elif (
            _break_gap(gap, med_h, med_gap, break_override)
            or _break_indent(prev, ln, _indent_step)
            or _break_marker(prev, ln, med_h)
            or _break_style(prev, ln, med_h)
            or _break_native(prev, ln, gap, med_h, med_gap, break_override)
        ):
            flush()
            current.append(ln)
        else:
            current.append(ln)
        prev, prev_heading = ln, heading_like
    flush()
    return blocks


def _native_bi(line: Line) -> int:
    if line.spans:
        try:
            return int(line.spans[0].provenance.block_index)
        except (ValueError, TypeError):
            return -1
    return -1


def _break_native(prev: Line, ln: Line, gap: float, med_h: float, med_gap: float, break_override: float | None = None) -> bool:
    """Respect the author's paragraph boundary (D4).

    Two weak evidences make a break: PyMuPDF split the lines into
    different native blocks AND the leading widens even slightly. Tight,
    uniform lines keep together (wrapped paragraphs PyMuPDF happened to
    split); bullet runs never break here (markers are positive
    continuation evidence owned by list grouping).
    """
    if prev.bullet != "none" or ln.bullet != "none":
        return False
    if _looks_stacked(prev, ln, med_h):
        return False
    if _native_bi(prev) == _native_bi(ln):
        return False
    # A stub line (column header, orphaned tail, 'Unit:' band head) is
    # never a paragraph continuation: 'Details' + body head, a tail + next
    # head, or 'Unit: X' + standards line always break even when the
    # leading looks tight. Stacked fraction pieces exempt (one typeset
    # unit). 35 chars covers band heads without touching wrapped prose
    # (paragraph lines run long; dialogue/poetry stanzas break per-line,
    # which matches their paragraphing).
    if len(prev.text.strip()) < REJOIN_MIN_TEXT_LEN or len(ln.text.strip()) < REJOIN_MIN_TEXT_LEN:
        return True
    if break_override:
        return gap > max(break_native(break_override), rejoin_break_med(med_h))
    return gap > max(rejoin_break_gap_unit(med_gap), rejoin_break_med(med_h))


def _size_class(line: Line) -> float:
    # Dropped-PUA ghost spans (empty text, stale size) carry no
    # typography: a 9.1pt ghost median-blocks a body line from merging
    # its same-size visual continuation ('and a' + 'need to have').
    sizes = sorted(s.size for s in line.spans if s.size > 0 and s.text != "")
    return sizes[len(sizes) // 2] if sizes else 0.0


def _looks_stacked(a: Line, b: Line, med_h: float) -> bool:
    """Two tiny overlapping lines are one stacked fraction, not two stubs.

    The stub veto / native-boundary break must not fire between a
    fraction's numerator and denominator ('m'/'s', 1–3 chars, x-overlapped,
    touching baselines): they are one typeset unit the fraction pass will
    join with '/'. Same evidence as detect._stacked_pair, minus the figure
    guard (segment has no art yet — figures never overlap text lines that
    tightly outside diagrams, and the guard re-checks in detect).
    """
    if a.bullet != "none" or b.bullet != "none":
        return False
    ta, tb = a.text.strip(), b.text.strip()
    if not ta or not tb or len(ta) > STACKED_MAX_LEN or len(tb) > STACKED_MAX_LEN:
        return False
    gap = b.bbox[1] - a.bbox[3]
    if not -rejoin_gap_floor(med_h) <= gap <= stacked_gap_below(med_h):
        return False
    narrow = min(a.bbox[2] - a.bbox[0], b.bbox[2] - b.bbox[0])
    if narrow <= 0:
        return False
    x_ov = min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0])
    return x_ov >= stacked_x_overlap(narrow)


def _same_paragraph(prev: Line, ln: Line, med_h: float) -> bool:
    """Continuation evidence overrides every break: same x0, same size
    class, tight gap, no marker change, neither heading-like. A paragraph's
    lines never split — orphaned tails come from violating this. Stubs
    veto: a short line is a header/tail, never mid-paragraph glue, so
    across native blocks it always breaks ('Details' + body head).
    """
    if prev.bullet != ln.bullet:
        return False
    # A wrap continuation overlaps its predecessor in y (the sentence
    # bends around art): x-position may jump, but y-overlap plus tight
    # geometry (same size, gap ≤ a line) still means one paragraph. A
    # stacked suffix (denominator 's' under sentence-ending '...10m')
    # joins regardless of size — overlap geometry, not style.
    if _y_overlap(prev.bbox, ln.bbox) > 0:
        if is_stacked_suffix(prev.bbox, ln.bbox, len(ln.text.strip())):
            return True
        # Same-baseline daylight: a line starting far right of its
        # predecessor's end (>20pt gap) is a separate column's caption,
        # not a wrap continuation (side-by-side captions share a baseline
        # but never a sentence). Wrap continuations start at/near the
        # left edge or touch the predecessor; stacked suffixes returned
        # above. Parallel columns never share a bucket, so this guard
        # cannot split genuine flow.
        if ln.bbox[0] > prev.bbox[2] + rejoin_daylight(med_h):
            return False
        a, b = _size_class(prev), _size_class(ln)
        if a and b and abs(a - b) / max(a, b) > REJOIN_SIZE_DRIFT_FRAC:
            return False
        return (ln.bbox[1] - prev.bbox[3]) <= rejoin_gap_ceil(med_h)
    if abs(ln.bbox[0] - prev.bbox[0]) > rejoin_samex(med_h):
        return False
    if (len(prev.text.strip()) < REJOIN_MIN_TEXT_LEN
        or len(ln.text.strip()) < REJOIN_MIN_TEXT_LEN):
        if _looks_stacked(prev, ln, med_h):
            return True
        if _native_bi(prev) != _native_bi(ln):
            return False
    a, b = _size_class(prev), _size_class(ln)
    if a and b and abs(a - b) / max(a, b) > REJOIN_SIZE_DRIFT_FRAC:
        return False
    gap = ln.bbox[1] - prev.bbox[3]
    return -rejoin_gap_floor(med_h) <= gap <= head_pitch(med_h)


def _break_gap(gap: float, med_h: float, med_gap: float, break_override: float | None = None) -> bool:
    if break_override:
        return gap > max(break_override, rejoin_break_med(med_h))
    return gap > max(rejoin_break_gap(med_gap), rejoin_break_med(med_h))


def _line_med_h(*lines: Line) -> float:
    """Median line height of the given lines — page-derived unit for gates
    that only see a line pair or bucket (never an absolute fallback)."""
    hs = sorted(ln.bbox[3] - ln.bbox[1] for ln in lines if ln.bbox[3] > ln.bbox[1])
    return hs[len(hs) // 2] if hs else 0.0


def _break_indent(prev: Line, ln: Line, _indent_step: float | None = None) -> bool:
    # A first-line indent (right jump) opens a new paragraph; a hanging
    # outdent does not by itself (wrapped math, captions).
    # Calibrated when the page offers marker columns, else 1.5x the pair's
    # own median line height (legacy 15.0 at 10pt leading, now page-derived).
    _step = _indent_step or rejoin_indent_step(_line_med_h(prev, ln))
    return bool(_step > 0) and ln.bbox[0] - prev.bbox[0] > _step


def _break_marker(prev: Line, ln: Line, med_h: float) -> bool:
    if ln.bullet == "none" or prev.bullet != "none":
        return False
    return (ln.bbox[1] - prev.bbox[3]) > break_min(med_h)


def _has_bold_label_generic(ln) -> bool:
    """Generic definition label: bold term with ':' + content, grid-aware."""
    t = (ln.text or "").strip()
    if ":" not in t:
        return False
    for s in ln.spans:
        if s.text.strip() and s.is_bold and ":" in s.text:
            return True
        if s.text.strip() and s.is_bold:
            before = t.split(":", 1)[0]
            if before and any(
                ss.is_bold
                for ss in ln.spans
                if before.strip()[:HEAD_SCAN_WINDOW_CHARS] in ss.text
            ):
                return True
            break
    return _TERM_COLON_RE.match(t) is not None and any(s.is_bold for s in ln.spans)


# Generic definition term: leading bold label ending with ':' + content.
# Length not capped to 40 — curriculum labels like "NGSS Standards/MA ..."
# are legitimate terms. Any characters except newline/colon before the
# first colon, then content.
_TERM_COLON_RE = re.compile(r"^[^\n:]{1,80}:\s+\S")


def _break_definition(prev: Line, ln: Line, med_h: float) -> bool:
    """A glossary entry opens after a glossary entry (D4).

    Generic: two consecutive lines each with a leading label "Term:" (bold
    label span ending with ':' + content) at same grid_col are distinct
    definition rows, not one paragraph. Gap gate is grid/profile relative
    (≤1×med_h is wrap); bold-label evidence overrides the gap heuristic so
    5 definition rows like Unit:/NGSS:/AP:/Mastery: split regardless of
    tight leading.
    """
    if prev.bullet != "none" or ln.bullet != "none":
        return False
    if prev.is_display_math or ln.is_display_math:
        return False
    # Bold-label signal: leading span is_bold and text contains ':' — the
    # grid/profile container for a definition term (covers "Unit:", "NGSS
    # Standards/MA Curriculum Frameworks (2016):", etc.).
    def _has_bold_label(ln_: Line) -> bool:
        t = ln_.text.strip()
        if ":" not in t:
            return False
        # First colon separates term from definition; term part must have
        # a bold span.
        for s in ln_.spans:
            if s.text.strip() and s.is_bold and ":" in s.text:
                return True
            if s.text.strip() and s.is_bold:
                # Bold term without colon yet — check combined text up to colon
                before = t.split(":", 1)[0]
                if before and any(
                    ss.is_bold
                    for ss in ln_.spans
                    if before.strip()[:HEAD_SCAN_WINDOW_CHARS] in ss.text
                ):
                    return True
                break
        return _TERM_COLON_RE.match(t) is not None and any(s.is_bold for s in ln_.spans)
    if not _has_bold_label(prev) or not _has_bold_label(ln):
        return False
    # Same grid column relativity — definition rows align vertically.
    if int(getattr(prev, "grid_col", -1)) != int(getattr(ln, "grid_col", -1)):
        return False
    gap = ln.bbox[1] - prev.bbox[3]
    # Definition rows split even at tight leading (gap ≤1×med_h still breaks
    # when both sides carry bold-label evidence); only overlapping lines stay.
    if gap < -stack_touch_tol(med_h):
        return False
    return True


def _break_style(prev: Line, ln: Line, med_h: float) -> bool:
    """Size/bold change is a boundary — except inside formula ink, where a
    stacked fraction's pieces legitimately change size across a tiny gap."""
    if prev.symbol_ink or ln.symbol_ink:
        return False
    if (ln.bbox[1] - prev.bbox[3]) <= rejoin_style_gap(med_h):
        return False
    a, b = _size_class(prev), _size_class(ln)
    if a and b and abs(a - b) / max(a, b) > MERGE_SAME_SIZE_DRIFT_FRAC:
        return True
    pa = all(s.is_bold for s in prev.spans if s.text.strip())
    la = all(s.is_bold for s in ln.spans if s.text.strip())
    return bool(pa != la and (pa or la))


def _demote_subscript_markers(lines: list[Line], med_size: float) -> None:
    """A marker whose content Pass 0 marked sub/super is diagram ink, not a list.

    Force labels ('• gF') and shattered subscripts ('• v') fuse a real
    '•' with formula debris — serving them as list items invents
    structure native never had and strands the ink from its figure.
    Relative only: when every content span past the marker carries a
    Pass-0 script mark, the marker cannot open an item. Unmarked
    content ('• e' at body size) is untouched. med_size is kept as a
    fallback for lines Pass 0 never saw (unplaced rows).
    """
    floor = script_size_floor(med_size) if med_size else 0.0
    for ln in lines:
        if ln.bullet == "none":
            continue
        m = STRIP_RE.match(ln.text)
        rest_start = m.end() if m else 0
        if not ln.text[rest_start:].strip():
            continue  # marker-only line; owned elsewhere
        pos = 0
        rest_small = True
        saw_ink = False
        for s in ln.spans:
            end = pos + len(s.text)
            if end > rest_start and s.text.strip():
                saw_ink = True
                marked = getattr(s, "script_role", "none") in ("sub", "super")
                unplaced = int(getattr(ln, "grid_row", -1)) < 0
                if not marked and (unplaced or not floor or s.size >= floor):
                    rest_small = False
                    break
            pos = end
        if saw_ink and rest_small:
            ln.bullet = "none"


def _fix_indent_subordination(bucket: list[Line], indent_step: float | None = None) -> None:
    """Same glyph, deeper x0 = sub-bullet (D2) — derived from x, not glyph.

    Uses profile indent_step (page-derived from marker x0 clusters) when
    available, else 1.5x the bucket's own median line height (legacy 15.0
    at 10pt leading, now page-derived). Level is simply (x - base)/step, so
    1. at x162, • at 184, o at 198 become levels 0/1/2 via x, not glyph.
    Keeps original marker text (1. stays numbered) — level is derived.
    """
    markers = [ln for ln in bucket if ln.bullet != "none"]
    if not markers:
        return
    base = min(ln.bbox[0] for ln in markers)
    _med = _line_med_h(*bucket)
    step = (
        float(indent_step)
        if indent_step and indent_step > indent_noise(_med)
        else rejoin_indent_step(_med)
    )
    for ln in markers:
        d = ln.bbox[0] - base
        # Derived level, but keep bullet field as is — emit derives level from x directly
        # Only ensure o/• at deeper x stay bullet-marked (don't demote)
        if d > indent_subord(step) and ln.bullet == "bullet":
            ln.bullet = "sub"


def _is_heading_like(line: Line, med_size: float) -> bool:
    if not line.spans:
        return False
    text = line.text.strip()
    # A bare section code ('2.1.B.3' alone on its line) is a section head.
    # Glyph-only lines ('•', 'o', PUA) are not — they stay out of headings.
    if text and not strip_marker(line.text).strip():
        if re.fullmatch(r"[\w.():\- ]*\d[\w.():\- ]*", text):
            return True
    # A bare colon label ('Answer:', 'Note:') is a label head, not prose:
    # short, single term, nothing after the colon. Term-with-definition
    # lines ('Unit: Mathematics', 'vector: ...') stay prose — the content
    # after the colon proves body text. Labels stay transparent to wrap
    # rejoins (the sentence flows around them); definitions never do.
    if re.fullmatch(r"[A-Z][A-Za-z]{0,24}:", text):
        return True
    sizes = [s.size for s in line.spans if s.size > 0]
    if not sizes:
        return False
    big = max(sizes) > rejoin_heading_size(med_size)
    text = line.text.strip()
    all_bold = all(s.is_bold for s in line.spans)
    # A fully-bold line is a heading unless it reads as a body sentence
    # (long + terminal punctuation). The old 80-char cap demoted real
    # subsection titles ("Slopes, y-Intercepts, ...", 82 chars).
    bold_title = all_bold and (
        len(text) < REJOIN_HEADING_MAX_LEN or not text.endswith((".", "!", "?", ":", ";"))
    )
    return bool(big or bold_title)


def _make_block(lines: list[Line], med_size: float) -> Block:
    x0 = min(ln.bbox[0] for ln in lines)
    y0 = min(ln.bbox[1] for ln in lines)
    x1 = max(ln.bbox[2] for ln in lines)
    y1 = max(ln.bbox[3] for ln in lines)
    if all(ln.bullet != "none" for ln in lines):
        kind = BlockKind.BULLET_LIST
    elif len(lines) == 1 and _is_heading_like(lines[0], med_size):
        kind = BlockKind.HEADING
    else:
        kind = BlockKind.PROSE
    return Block(kind=kind, lines=list(lines), bbox=(x0, y0, x1, y1),
                 grid_col=min(getattr(ln, "grid_col", -1) for ln in lines),
                 grid_row0=min(getattr(ln, "grid_row", -1) for ln in lines),
                 grid_row1=max(getattr(ln, "grid_row", -1) for ln in lines))


def _arrow_endpoints(items) -> tuple | None:
    """Type a straight-shaft callout arrow: (tip, tail) or None.

    An arrow drawing is line-only ink: a 3-segment closed triangle
    (the head) capping an elongated shaft, the longest segment
    dominating the head's perimeter. Tip is the triangle vertex
    farthest from the shaft's attach end; tail is the shaft's far
    endpoint. Endpoint equality is exact (shared vector points);
    size relations are ratios only — never points.
    """
    import math as _math

    try:
        segs = []
        for _it in items or []:
            if not _it or _it[0] != "l" or len(_it) < 3:
                return None  # curved shafts don't type
            try:
                _p0, _p1 = _it[1], _it[2]
                segs.append((float(_p0.x), float(_p0.y),
                             float(_p1.x), float(_p1.y)))
            except (AttributeError, TypeError, ValueError):
                return None
    except Exception:  # noqa: BLE001 — untyped ink stays untyped
        return None
    if len(segs) < 4:
        return None
    _pts = [(s[0], s[1]) for s in segs] + [(s[2], s[3]) for s in segs]
    _tri = None
    for _i in range(len(segs)):
        for _j in range(_i + 1, len(segs)):
            for _k in range(_j + 1, len(segs)):
                _ends = [segs[_i], segs[_j], segs[_k]]
                _vs = set()
                for _s in _ends:
                    _vs.add((_s[0], _s[1]))
                    _vs.add((_s[2], _s[3]))
                if len(_vs) == 3:
                    _tri = _ends
                    break
            if _tri is not None:
                break
        if _tri is not None:
            break
    if _tri is None:
        return None
    _verts = list({(_s[0], _s[1]) for _s in _tri}
                  | {(_s[2], _s[3]) for _s in _tri})
    _per = sum(_math.hypot(_verts[(n + 1) % 3][0] - _verts[n][0],
                           _verts[(n + 1) % 3][1] - _verts[n][1])
               for n in range(3))
    _rest = [s for s in segs if s not in _tri]
    if not _rest:
        return None
    _shaft = max(_rest,
                 key=lambda s: _math.hypot(s[2] - s[0], s[3] - s[1]))
    _slen = _math.hypot(_shaft[2] - _shaft[0], _shaft[3] - _shaft[1])
    if _slen <= _per:
        return None  # head must not dominate the shaft
    _cx = sum(v[0] for v in _verts) / 3.0
    _cy = sum(v[1] for v in _verts) / 3.0
    _e0, _e1 = (_shaft[0], _shaft[1]), (_shaft[2], _shaft[3])
    _d0 = _math.hypot(_cx - _e0[0], _cy - _e0[1])
    _d1 = _math.hypot(_cx - _e1[0], _cy - _e1[1])
    _attach, _far = (_e0, _e1) if _d0 <= _d1 else (_e1, _e0)
    _tip = max(_verts,
               key=lambda v: _math.hypot(v[0] - _attach[0],
                                         v[1] - _attach[1]))
    return (_tip, _far)


def _collect_art_boxes(page, width: float, height: float,
                       table_regions) -> tuple[list, list, list]:
    """Gather art regions (no column assignment).

    Figures are art regions: raster images (minus glyphs) plus
    clustered non-rule vector ink — never border rects. Shared by the
    vote-exclusion zones and _add_art_blocks placement, so the
    lattice/drawings census runs once per page. Returns (kept,
    region_boxes, released): kept are (box, kind, stroke_count,
    has_image) art entries; released are ruled borders (text flows;
    borders still count as bounds downstream). Lattice regions own
    real tables separately.
    """
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 — no vector layer
        drawings = []
    boxes: list[tuple[float, float, float, float]] = []
    for d in drawings or []:
        if not any(k == "re" for k, *_ in d.get("items", [])):
            continue
        r = d.get("rect")
        if r is None:
            continue
        box = (float(r.x0), float(r.y0), float(r.x1), float(r.y1))
        w, h = box[2] - box[0], box[3] - box[1]
        if (w > art_min_w(width)
            and h > art_min_h(height)
            and w < art_max_span(width)
            and h < art_max_span(height)):
            if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
                continue  # page-bleed rect: off-page print edge, ignore
            boxes.append(box)

    def strictly_contains(outer: tuple, inner: tuple) -> bool:
        return (
            outer != inner
            and outer[0] <= inner[0] + art_contain(width)
            and outer[1] <= inner[1] + art_contain(height)
            and outer[2] >= inner[2] - art_contain(width)
            and outer[3] >= inner[3] - art_contain(height)
        )

    from learning_platform.pipeline.document.tables import find_table_regions

    if table_regions is None:
        table_regions = find_table_regions(page)
    region_boxes = [reg["bbox"] for reg in table_regions]

    def inside_table(box: tuple) -> bool:
        for rb in region_boxes:
            if (box[0] >= rb[0] - art_contain(width)
                    and box[1] >= rb[1] - art_contain(height)
                    and box[2] <= rb[2] + art_contain(width)
                    and box[3] <= rb[3] + art_contain(height)):
                return True
        return False

    boxes = [b for b in boxes if not inside_table(b)]
    # Border identity outlives the table filter: cell/grid rects stay
    # bounds (bar veto) and never leaves, even though frames and art
    # candidacy ignore table interiors from here on.
    _all_borders = list(boxes)
    for _br in drawings or []:
        try:
            _bd = _br.get("rect")
            if _bd is None:
                continue
            _bbx = (float(_bd.x0), float(_bd.y0),
                    float(_bd.x1), float(_bd.y1))
        except (TypeError, ValueError, AttributeError):
            continue
        if not any(_k == "re" for _k in
                   [k for k, *_ in _br.get("items", []) or []]):
            continue
        if _bbx not in _all_borders:
            _all_borders.append(_bbx)

    # Keep large plot figures (e.g., p4 360×210) even if otherwise filtered — grid, not w/h pt, but large vs small via page median is art
    # Large vs small via page's own figure size median, not fixed pt
    try:
        _all_figs = [b for b in boxes] + [b for b,_ in []]
        # Large plot is outlier vs many 1.4×7 ticks — keep it
        if boxes:
            _areas = sorted((b[2]-b[0])*(b[3]-b[1]) for b in boxes)
            _med = _areas[len(_areas)//2] if _areas else 0
            # Keep any box with area >5× median (plot vs ticks) — grid/profile, not fixed pt
            if _med and any(a > art_outlier(_med) for a in _areas):
                # Large plot will be kept via lone, not filtered as table frame
                pass
    except Exception:
        pass

    # Bordered panels are never figures themselves: a ruled rect that
    # contains other ruled rects is a frame (structure, not art) and a
    # lone ruled rect is a text panel or note box. Either way the rect
    # is bounds only — art inside (images, vector clusters) carries its
    # own region below. Lattice regions own real tables separately.
    imaged: list[tuple[float, float, float, float]] = []
    try:
        from learning_platform.pipeline.document.markers import is_glyph_image

        for info in page.get_images(full=True):
            if is_glyph_image(info):
                continue
            for rect in page.get_image_rects(int(info[0])):
                box = (float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1))
                # An image strictly inside a table lattice is cell content
                # (e.g. symbol glyphs), not a standalone figure.
                if not inside_table(box):
                    imaged.append(box)
    except Exception:  # noqa: BLE001 — best effort
        pass
    # Figures are art regions, never border rects (replacement design):
    # a ruled border is bounds only, even when it frames art. Frames
    # resolve first (outermost in): a frame holding art is dropped (its
    # art is kept separately); a frame holding only text/rules is
    # released (text flows). What remains are lone rects, judged by
    # interior evidence exactly like lone boxes below.
    try:
        _rules = _horizontal_rules(page)
    except Exception:  # noqa: BLE001 — no rule layer
        _rules = []
    try:
        _vrules = _vertical_rules(page)
    except Exception:  # noqa: BLE001 — no vertical layer
        _vrules = []
    try:
        from learning_platform.pipeline.document.profile import (
            rule_min_len as _rule_min_len,
        )
        try:
            _pw0 = float(page.rect.width)
        except (TypeError, ValueError, AttributeError):
            _pw0 = 0.0
        _min_len = _rule_min_len(_pw0) if _pw0 > 0 else 0.0
    except Exception:  # noqa: BLE001 — no dust gate without profile
        _min_len = 0.0

    def _is_rule(_bb: tuple[float, float, float, float]) -> bool:
        try:
            _mx0, _my0, _mx1, _my1 = (float(v) for v in _bb)
        except (TypeError, ValueError):
            return False
        _mw, _mh = _mx1 - _mx0, _my1 - _my0
        if _min_len > 0 and _mw < _min_len and _mh < _min_len:
            return True  # vector dust carries no art ink
        _mid = (_my0 + _my1) / 2.0
        for _r in _rules or []:
            try:
                _rx0, _ry, _rx1, _rth = (float(v) for v in _r)
            except (TypeError, ValueError, IndexError):
                continue
            if _ry <= _mid <= _ry + max(_rth, 0.0) and min(
                    _mx1, _rx1) - max(_mx0, _rx0) > 0:
                return True
        _midx = (_mx0 + _mx1) / 2.0
        for _r in _vrules or []:
            try:
                _vx, _vy0, _vy1, _vth = (float(v) for v in _r)
            except (TypeError, ValueError, IndexError):
                continue
            if _vx <= _midx <= _vx + max(_vth, 0.0) and min(
                    _my1, _vy1) - max(_my0, _vy0) > 0:
                return True
        return False

    try:
        _drawn: list[tuple[float, float, float, float]] = []
        _draw_src: list = []  # parallel: source drawing per _drawn entry
        for _d in drawings or []:
            try:
                _r = _d.get("rect")
                if _r is None:
                    continue
                _drawn.append((float(_r.x0), float(_r.y0),
                               float(_r.x1), float(_r.y1)))
                _draw_src.append(_d)
            except (TypeError, ValueError, AttributeError):
                continue
    except Exception:  # noqa: BLE001 — no vector layer
        _drawn = []
        _draw_src = []

    # Cancel-claimed strokes are text markup, never art (eq7 slash):
    # a steep short slash through a text line's central band belongs
    # to the text it strikes. Same gates + geometry _cancel_strokes
    # uses (profile steep/length laws, central-band crossing), read
    # off the native text layer here so the claim holds before Line
    # objects exist. Claimed boxes never enter _leaf below.
    _markup_boxes: set[tuple[float, float, float, float]] = set()
    try:
        _tbands: list[tuple[float, float, float, float]] = []
        _tsizes: list[float] = []
        try:
            _td = page.get_text("dict")
        except Exception:  # noqa: BLE001 — no text layer
            _td = {}
        for _tb in (_td.get("blocks", []) or []):
            for _tl in (_tb.get("lines", []) or []):
                _xs = []
                for _ts in (_tl.get("spans", []) or []):
                    try:
                        _tt = str(_ts.get("text", "") or "")
                    except Exception:  # noqa: BLE001 — bad span
                        continue
                    if not _tt.strip():
                        continue
                    try:
                        _sb = _ts.get("bbox")
                        _sx0, _sy0, _sx1, _sy1 = (float(v) for v in _sb)
                        _sz = float(_ts.get("size", 0) or 0)
                    except (TypeError, ValueError):
                        continue
                    _xs.append((_sx0, _sy0, _sx1, _sy1))
                    if _sz > 0:
                        _tsizes.append(_sz)
                if _xs:
                    _tbands.append((min(x[0] for x in _xs),
                                    min(x[1] for x in _xs),
                                    max(x[2] for x in _xs),
                                    max(x[3] for x in _xs)))
        _tmed = sorted(_tsizes)[len(_tsizes) // 2] if _tsizes else 0.0
        if _tbands and _tmed > 0:
            import math as _math
            for _d in drawings or []:
                try:
                    _bb = _d.get("rect")
                    if _bb is None:
                        continue
                    _bbox = (float(_bb.x0), float(_bb.y0),
                             float(_bb.x1), float(_bb.y1))
                    _items = _d.get("items", []) or []
                except (TypeError, ValueError, AttributeError):
                    continue
                for _it in _items:
                    if not _it or _it[0] != "l" or len(_it) < 3:
                        continue
                    try:
                        _p0, _p1 = _it[1], _it[2]
                        _ax0, _ay0 = float(_p0.x), float(_p0.y)
                        _ax1, _ay1 = float(_p1.x), float(_p1.y)
                    except (AttributeError, TypeError, ValueError):
                        continue
                    _dx, _dy = abs(_ax1 - _ax0), abs(_ay1 - _ay0)
                    if _dy < cancel_steep(_dx):
                        continue  # near-horizontal: rules, not slashes
                    if not (cancel_len_min(_tmed)
                            <= _math.hypot(_dx, _dy)
                            <= cancel_len_max(_tmed)):
                        continue  # dots and axes, never cancellations
                    if any(_seg_hits_inner(_ax0, _ay0, _ax1, _ay1, *_tb)
                           for _tb in _tbands):
                        _markup_boxes.add(_bbox)
                        break
    except Exception:  # noqa: BLE001 — markup filter never blocks art
        _markup_boxes = set()

    def _holds_art(_box: tuple[float, float, float, float]) -> bool:
        # Raster art or non-rule vector ink strictly inside (the box's
        # own border never counts; rules never count).
        if any(strictly_contains(_box, _img) for _img in imaged):
            return True
        for _dr in _drawn:
            if _dr == _box:
                continue
            if strictly_contains(_box, _dr) and not (
                    strictly_contains(_dr, _box)):
                if _is_rule(_dr):
                    continue
                return True
        return False

    released: list[tuple[float, float, float, float]] = []
    _work = list(boxes)
    _changed = True
    while _changed:
        _changed = False
        for _b in list(_work):
            if not any(_o != _b and strictly_contains(_b, _o)
                       for _o in _work):
                continue
            _work.remove(_b)
            _changed = True
            if not _holds_art(_b):
                released.append(_b)  # text/rules only: flows as text
            # Art-bearing frames drop: the art regions below carry them.
    # Borders are never figures — not even art-backed ones. The art
    # inside (images, vector clusters) carries its own tight region;
    # the border rect only ever counts as bounds (bar veto). Every
    # surviving border releases here.
    for box in _work:
        try:
            if (box[0] < 0 or box[1] < 0 or box[2] > width
                    or box[3] > height):
                continue  # page-bleed rect: off-page, ignore entirely
        except (TypeError, IndexError):
            pass
        released.append(box)
    # Vector-ink clusters: leaf non-rule drawings grouped by proximity
    # (transitive closure over padded overlap — page-relative slop, no
    # absolute points). Rules never cluster (vincula/underlines/grid
    # are structure); containers never cluster (borders are bounds).
    # Each cluster is one art region; singletons count — a lone vector
    # stroke is ink, and the rule set is the arbiter that keeps
    # hairlines out.
    _leaf: list[tuple[float, float, float, float]] = []
    _leaf_di: list[int] = []  # parallel: source drawing index per leaf
    for _di, _dr in enumerate(_drawn):
        if _is_rule(_dr):
            continue
        if _dr in _all_borders:
            continue  # border rects are bounds, never strokes
        if _dr in _markup_boxes:
            continue  # cancel-claimed: text markup, never art
        # (table-interior grid rects included: the lattice provider,
        # not art candidacy, owns everything inside a table region)
        try:
            _dw, _dh = float(_dr[2]) - float(_dr[0]), float(_dr[3]) - float(_dr[1])
        except (TypeError, ValueError, IndexError):
            continue
        _mn = min(_dw, _dh)
        _mx = max(_dw, _dh)
        if _mn > 0 and _mx / _mn >= 50.0:
            # Hairline rect: a 50:1 sliver is linear ink, never 2-D
            # art. Dimensionless aspect — no tuned sizes: bonds, arrows
            # and swatches all sit far below it, page rules, vincula
            # and underlines far above. Assembled clusters re-check
            # below (dashed rules union into slivers too).
            continue
        # Containers are bounds, not art: a rect holding other ink is
        # a border/frame, never a leaf stroke.
        _container = any(
            _o != _dr and strictly_contains(_dr, _o)
            for _o in _drawn)
        if not _container:
            _container = any(strictly_contains(_dr, _im)
                             for _im in imaged)
        if _container:
            continue
        _leaf.append(_dr)
        _leaf_di.append(_di)
    try:
        _px = art_contain(width)
        _py = art_contain(height)
    except Exception:  # noqa: BLE001 — zero slop, exact overlap only
        _px = _py = 0.0
    _parent = list(range(len(_leaf)))

    def _find(_i: int) -> int:
        while _parent[_i] != _i:
            _parent[_i] = _parent[_parent[_i]]
            _i = _parent[_i]
        return _i

    def _union(_i: int, _j: int) -> None:
        _ri, _rj = _find(_i), _find(_j)
        if _ri != _rj:
            _parent[_ri] = _rj

    for _i in range(len(_leaf)):
        for _j in range(_i + 1, len(_leaf)):
            _a, _b = _leaf[_i], _leaf[_j]
            # Connected ink joins (touching counts: strokes meet at
            # shared points); co-paneled ink joins (a border scopes its
            # contents even when dotted/dashed). Both are geometric,
            # never measured.
            _touch = (min(_a[2], _b[2]) - max(_a[0], _b[0]) >= 0
                      and min(_a[3], _b[3]) - max(_a[1], _b[1]) >= 0)
            if not _touch:
                _touch = any(
                    strictly_contains(_bx, _a)
                    and strictly_contains(_bx, _b)
                    for _bx in boxes)
            if _touch:
                _union(_i, _j)
            elif (min(_a[2] + _px, _b[2] + _px)
                    - max(_a[0] - _px, _b[0] - _px) > 0
                    and min(_a[3] + _py, _b[3] + _py)
                    - max(_a[1] - _py, _b[1] - _py) > 0):
                _union(_i, _j)
    _groups: dict[int, list[int]] = {}
    for _i in range(len(_leaf)):
        _groups.setdefault(_find(_i), []).append(_i)
    _cluster_items: list[tuple[tuple, list]] = []
    for _members in _groups.values():
        _xs0 = [_leaf[_i][0] for _i in _members]
        _ys0 = [_leaf[_i][1] for _i in _members]
        _xs1 = [_leaf[_i][2] for _i in _members]
        _ys1 = [_leaf[_i][3] for _i in _members]
        _bx0, _by0, _bx1, _by1 = (min(_xs0), min(_ys0),
                                  max(_xs1), max(_ys1))
        _bw, _bh = _bx1 - _bx0, _by1 - _by0
        _bmn, _bmx = ((min(_bw, _bh), max(_bw, _bh))
                      if _bw > 0 and _bh > 0 else (0.0, max(_bw, _bh)))
        if _bmn > 0 and _bmx / _bmn >= 50.0:
            continue  # assembled hairline (dashed/dotted rule):
            # linear ink all the way down, never 2-D art. Same
            # dimensionless aspect law as the per-stroke gate.
        _cluster_items.append(((_bx0, _by0, _bx1, _by1),
                              list(_members)))

    # Row/stack assembly for vector shards (cover-logo grammar): shards
    # of one visual share a y-band with small gutters (logo wordmark,
    # 'College' row, split 'Physics' halves) or stack with a tiny gap
    # and x-overlap (logo mark over wordmark, footer trademark rows).
    # Same grammar as equation-row assembly, med-relative throughout
    # — never points. Raster images never merge by proximity (each
    # image is one figure by construction); only the imageless
    # clusters below assemble.
    try:
        _art_med = float(_tmed) if _tmed > 0 else 0.0
    except (NameError, TypeError, ValueError):  # noqa: BLE001
        _art_med = 0.0
    if not _art_med:
        _art_med = float(DEGENERATE_MED_H_PT)
    _gutter = ART_ROW_GUTTER_RATIO * _art_med
    _mparent = list(range(len(_cluster_items)))

    def _mfind(_i):
        while _mparent[_i] != _i:
            _mparent[_i] = _mparent[_mparent[_i]]
            _i = _mparent[_i]
        return _i

    def _munion(_i, _j):
        _ri, _rj = _mfind(_i), _mfind(_j)
        if _ri != _rj:
            _mparent[_ri] = _rj

    for _i in range(len(_cluster_items)):
        for _j in range(_i + 1, len(_cluster_items)):
            _a = _cluster_items[_i][0]
            _b = _cluster_items[_j][0]
            _yov = min(_a[3], _b[3]) - max(_a[1], _b[1])
            _xov = min(_a[2], _b[2]) - max(_a[0], _b[0])
            if _yov > 0:
                _xgap = max(_b[0] - _a[2], _a[0] - _b[2])
                if _xgap <= _gutter:
                    _munion(_i, _j)
                    continue
            _ygap = max(_b[1] - _a[3], _a[1] - _b[3])
            # Stacked parts of one visual (logo mark over wordmark,
            # footer trademark rows): tiny gap plus major x-overlap.
            # Art spacing runs looser than math stacks, so the gap
            # allows ART_STACK_GAP_RATIO pitches; the overlap fraction
            # is what keeps stacked but separate neighbors apart.
            # Measured: logo 10.1, footer rows 3.2 merge; no fixture
            # pair splits wrongly.
            _narrow = min(_a[2] - _a[0], _b[2] - _b[0])
            if (0 <= _ygap <= ART_STACK_GAP_RATIO * _art_med
                    and _narrow > 0
                    and _xov >= ART_STACK_XOVERLAP_RATIO * _narrow):
                _munion(_i, _j)
    _mgroups: dict[int, list[int]] = {}
    for _i in range(len(_cluster_items)):
        _mgroups.setdefault(_mfind(_i), []).append(_i)
    _merged_items: list[tuple[tuple, list]] = []
    for _ms in _mgroups.values():
        if len(_ms) == 1:
            _merged_items.append(_cluster_items[_ms[0]])
            continue
        _ux0 = min(_cluster_items[_i][0][0] for _i in _ms)
        _uy0 = min(_cluster_items[_i][0][1] for _i in _ms)
        _ux1 = max(_cluster_items[_i][0][2] for _i in _ms)
        _uy1 = max(_cluster_items[_i][0][3] for _i in _ms)
        _um: list = []
        for _i in _ms:
            _um.extend(_cluster_items[_i][1])
        _merged_items.append(((_ux0, _uy0, _ux1, _uy1), _um))
    _cluster_items = _merged_items
    # Callout-arrow typing: a merged group from exactly one drawing
    # with shaft-plus-head geometry types as an arrow (tip, tail).
    # Multi-drawing groups never type (merged art is a scene, not a
    # stroke); untyped groups flow on exactly as before.
    _arrow_of: dict[int, tuple] = {}
    for _ci, (_cb, _cm) in enumerate(_cluster_items):
        try:
            _ds = {_leaf_di[_m] for _m in _cm}
        except (IndexError, TypeError):
            continue
        if len(_ds) != 1:
            continue
        try:
            _dd = _draw_src[next(iter(_ds))]
            _items = _dd.get("items", []) or []
        except (IndexError, AttributeError, TypeError):
            continue
        _a = _arrow_endpoints(_items)
        if _a is not None:
            _arrow_of[_ci] = _a
    # Annotation absorption: imageless shards touching or overlapping
    # a raster image belong to that image's figure (chem bond/arrow
    # bits on molecule art) — never orphan figures. Owner is max
    # overlap, touching counts; absorbed boxes union into the image
    # entry. Images never absorb each other, and untouched shards
    # still stand alone below.
    _absorbed: dict[int, list] = {}
    _solo: list[tuple[tuple, list, object]] = []
    for _ci, (_b, _m) in enumerate(_cluster_items):
        _best, _best_area = -1, -1.0
        for _ii, _im in enumerate(imaged):
            _ix = min(_b[2], _im[2]) - max(_b[0], _im[0])
            _iy = min(_b[3], _im[3]) - max(_b[1], _im[1])
            if _ix < 0 or _iy < 0:
                continue  # daylight: separate figures
            if _ix * _iy > _best_area:
                _best, _best_area = _ii, _ix * _iy
        if _best < 0:
            # Arrow identity rides the solo entry (absorbed strokes
            # join the image's figure and lose stroke identity).
            _solo.append((_b, _m, _arrow_of.get(_ci)))
        else:
            _absorbed.setdefault(_best, []).append((_b, _m))
    _img_items: list[tuple[tuple, list]] = []
    for _ii, _im in enumerate(imaged):
        _ab = _absorbed.get(_ii, [])
        if not _ab:
            _img_items.append((_im, []))
            continue
        _ux0 = min([_im[0]] + [_b[0] for _b, _ in _ab])
        _uy0 = min([_im[1]] + [_b[1] for _b, _ in _ab])
        _ux1 = max([_im[2]] + [_b[2] for _b, _ in _ab])
        _uy1 = max([_im[3]] + [_b[3] for _b, _ in _ab])
        _um: list = []
        for _b, _m in _ab:
            _um.extend(_m)
        _img_items.append(((_ux0, _uy0, _ux1, _uy1), _um))
    _cluster_items = _solo

    def iou(a: tuple, b: tuple) -> float:
        ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
        ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
        if ix1 <= ix0 or iy1 <= iy0:
            return 0.0
        inter = (ix1 - ix0) * (iy1 - iy0)
        ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
        return inter / ua if ua > 0 else 0.0

    # Art regions only: raster images plus clustered vector ink.
    # Border rects are bounds, never figures; frames resolved above;
    # the lattice provider owns real tables (region_boxes), so the
    # old-path frame table kind is gone — kept entries are FIGURE.
    # Provenance rides along (stroke count, image flag) so emit's
    # tick-drop fires only on solitary strokes, never on connected
    # artwork or raster images.
    cands: list = (
        [(b, BlockKind.FIGURE, 2, 0, True, (), ()) for b, _m in _img_items]
        + [(b, BlockKind.FIGURE, 0, len(_m), False,
            (_a[0] if _a else ()), (_a[1] if _a else ()))
           for b, _m, _a in _cluster_items]
    )
    cands.sort(key=lambda c: -c[2])
    kept: list = []
    for box, kind, _rank, _strokes, _img, _head, _tail in cands:
        dup = False
        for i, (kb, _kk, _ks, _ki, _kh, _kt) in enumerate(kept):
            if iou(box, kb) > ART_IOU_RATIO:
                kbx = (min(kb[0], box[0]), min(kb[1], box[1]),
                       max(kb[2], box[2]), max(kb[3], box[3]))
                kept[i] = (kbx, _kk, _ks + _strokes,
                           _ki or _img,
                           _kh or _head, _kt or _tail)
                dup = True
                break
        if not dup:
            kept.append((box, kind, _strokes, _img, _head, _tail))
    return kept, region_boxes, released


def _verify_tables(table_regions, text_blocks) -> list[dict]:
    """Verify each lattice region carries real grid ink.

    A ruled lattice with empty cells (diagram frames, panel rulings) is
    structure, not a data table. Verified = cell-text coverage ≥25% AND
    ≥2 native text lines inside the region. Evidence per region, so the
    gate can fail on phantom tables instead of serving them.
    """
    from learning_platform.pipeline.document.tables import cleaned_cells

    out = []
    for reg in table_regions:
        rb = reg["bbox"]
        n_inside = 0
        for b in text_blocks:
            for ln in b.get("lines", []):
                lb = ln.get("bbox") or [0, 0, 0, 0]
                cx, cy = (lb[0] + lb[2]) / 2.0, (lb[1] + lb[3]) / 2.0
                if rb[0] <= cx <= rb[2] and rb[1] <= cy <= rb[3]:
                    if "".join(s.get("text", "") for s in ln.get("spans", [])).strip():
                        n_inside += 1
        try:
            grid = cleaned_cells(reg)
        except Exception:  # noqa: BLE001 — extraction best effort
            grid = []
        total = max(1, int(reg.get("rows", 0)) * max(1, int(reg.get("cols", 0)))
                    or sum(len(r) for r in grid) or 1)
        nonempty = sum(1 for row in grid for c in row if str(c).strip())
        coverage = nonempty / total if total else 0.0
        verified = bool(coverage >= TABLE_COVERAGE_MIN_FRAC and n_inside >= TABLE_MIN_LINES)
        out.append({"bbox": [round(float(v), 1) for v in rb],
                    "rows": int(reg.get("rows", 0)), "cols": int(reg.get("cols", 0)),
                    "coverage": round(coverage, TWIN_ROUND_NDIGITS), "n_lines": n_inside,
                    "verified": verified})
    return out


def _is_sentence_lite(text: str) -> bool:
    """Two akin words before a terminal period: prose, not a stub."""
    t = (text or "").strip()
    if not t.endswith("."):
        return False
    return len(re.findall(r"[A-Za-z]{2,}", t[:-1])) >= 2


def _stub_ok(ln) -> bool:
    """A stub cell: short, non-sentence, non-bullet text.

    Shared by matrixed and row-only grouping: stubs are labels, values,
    and fragments — never sentences, never list items.
    """
    if getattr(ln, "bullet", "none") != "none":
        return False
    t = (ln.text or "").strip()
    if not t or len(t) > REJOIN_STUB_MAX_LEN:
        return False
    return not _is_sentence_lite(t)


def _matrixed_group(
    lines: list,
    table_regions,
    col_snap: float,
    page=None,
    h_rules: list | None = None,
    v_rules: list | None = None,
) -> tuple[MatrixedGroup | None, list]:
    """First verified MatrixedGroup, or (None, []).

    Compatibility wrapper: real pages can hold several grids (page8 has
    two). Prefer :func:`_matrixed_groups`; this returns its first hit so
    existing callers keep working.
    """
    groups = _matrixed_groups(lines, table_regions, col_snap, page,
                              h_rules, v_rules)
    if not groups:
        return None, []
    return groups[0]


def _matrixed_groups(
    lines: list,
    table_regions,
    col_snap: float,
    page=None,
    h_rules: list | None = None,
    v_rules: list | None = None,
) -> list[tuple[MatrixedGroup, list]]:
    """Rule-cross-verified compartment grids (open line-drawn tables).

    Text proposes (systematic row/column repetition), vector rules dispose:
    a candidate fires only when >=1 continuous horizontal and >=1 continuous
    vertical rule span its text union and intersect strictly inside it
    (1H x 1V = 4 boxes minimum). Two aligned number rows with no rules
    propose but never verify. Closed ``re`` lattice regions (real TABLEs)
    always win: any candidate overlapping one is skipped.

    Thickness/length-blind: spanning is a bbox fraction, stitching tolerance
    is the runs' own thickness, intersection is topological.
    Returns a list of (group, involved_lines); callers must move (not copy)
    the lines into the group block so each Line has a single owner.
    """
    try:
        from learning_platform.pipeline.document.models import MatrixedGroup
    except Exception:
        return []
    if not lines:
        return []
    table_regions = table_regions or []
    # No profile snap: derive from the page's own line heights (column
    # x-proximity at the scale of a line step, never absolute points).
    snap = float(col_snap) if col_snap and col_snap > 0 else _line_med_h(*lines) or 0.0
    if h_rules is None or v_rules is None:
        if page is None:
            return []
        try:
            h_rules = _horizontal_rules(page)
            v_rules = _vertical_rules(page)
        except Exception:
            return []
    # Stitch fragments into continuous runs: same-y H segments (Q1/Q2
    # dividers interleave in x-sort) and same-x V segments split by the
    # H joint must rejoin before spanning is measured.
    try:
        h_rules = _stitch_h(list(h_rules or []))
        v_rules = _stitch_v(list(v_rules or []))
    except Exception:
        pass

    by_row: dict[int, list] = {}
    for ln in lines:
        r = int(getattr(ln, "grid_row", -1))
        if r >= 0:
            by_row.setdefault(r, []).append(ln)
    if not by_row:
        return []

    def _cols_of(lns: list) -> list[int]:
        return sorted({int(getattr(ln, "grid_col", -1)) for ln in lns
                       if int(getattr(ln, "grid_col", -1)) >= 0})

    def _x_center_for(col_id: int, lns: list) -> float | None:
        xs = [ln.bbox[0] for ln in lns
              if int(getattr(ln, "grid_col", -1)) == col_id]
        return (sum(xs) / len(xs)) if xs else None

    # Candidate headers: >=3 distinct x-bands of stub cells (systematic,
    # not coincidental). Furniture rows at grid 0-2 never head a group.
    out: list[tuple[MatrixedGroup, list]] = []
    claimed: set[int] = set()
    headers: list[tuple[int, list[int], list, list]] = []
    for r in sorted(by_row.keys()):
        if r < MATRIXED_FURNITURE_TOP_ROWS:
            continue
        lns = by_row[r]
        if len(lns) < 2 or not all(_stub_ok(ln) for ln in lns):
            continue
        cols = _cols_of(lns)
        if len(cols) >= MATRIXED_MIN_COLS:
            # Header may split across two adjacent grid rows (page8:
            # 'Desired Constant' above 'Quantity Equation (Known) Measured').
            # Absorb the row above when it holds >=2 stubs sharing bands.
            pre: list = []
            pr = r - 1
            if pr in by_row and pr >= MATRIXED_FURNITURE_TOP_ROWS:
                plns = by_row[pr]
                if (len(plns) >= 2 and all(_stub_ok(ln) for ln in plns)
                        and not any(id(ln) in claimed for ln in plns)):
                    pcols = _cols_of(plns)
                    if len(pcols) >= 2:
                        shared_pre = sum(
                            1 for c in pcols
                            if c in cols or any(
                                abs((_x_center_for(c, plns) or 0.0)
                                    - (_x_center_for(c0, lns) or 0.0)) <= snap
                                for c0 in cols
                                if _x_center_for(c, plns) is not None
                                and _x_center_for(c0, lns) is not None))
                        if shared_pre >= 2:
                            pre = list(plns)
                            cols = sorted(set(cols) | set(pcols))
            headers.append((r, cols, pre + list(lns), pre))
    for header_row, cols0, row0, pre in headers:
        if any(id(ln) in claimed for ln in row0):
            continue
        # Contiguous data rows only (dr == 1): a sentence, bullet, or long
        # line closes the group — the body must not leak in (page8 Q stems).
        data_rows: list[int] = []
        r = header_row + 1
        while r in by_row:
            lns = by_row[r]
            if (not lns or len(lns) < 1
                    or not all(_stub_ok(ln) for ln in lns)):
                break
            shared = 0
            for c in _cols_of(lns):
                xc = _x_center_for(c, lns)
                if xc is None:
                    continue
                if c in cols0:
                    shared += 1
                    continue
                for c0 in cols0:
                    xc0 = _x_center_for(c0, row0)
                    if xc0 is not None and abs(xc - xc0) <= snap:
                        shared += 1
                        break
            if shared < 2:
                break
            if any(id(ln) in claimed for ln in lns):
                break
            data_rows.append(r)
            r += 1
        if not data_rows:
            continue
        cand_lines = list(row0)
        for dr in data_rows:
            cand_lines.extend(by_row[dr])
        try:
            cx0 = min(float(ln.bbox[0]) for ln in cand_lines)
            cy0 = min(float(ln.bbox[1]) for ln in cand_lines)
            cx1 = max(float(ln.bbox[2]) for ln in cand_lines)
            cy1 = max(float(ln.bbox[3]) for ln in cand_lines)
        except Exception:
            continue
        cand_bbox = (cx0, cy0, cx1, cy1)
        # Real TABLEs win: overlap with a verified lattice region vetoes.
        vetoed = False
        for reg in table_regions:
            try:
                rb = reg.get("bbox") if isinstance(reg, dict) else reg
                if rb is None:
                    continue
                if not (float(rb[3]) < cy0 or float(rb[1]) > cy1):
                    # Same band: check x overlap too (fraction of candidate).
                    ov = (min(float(rb[2]), cx1) - max(float(rb[0]), cx0))
                    if ov > matrixed_overlap(cx1 - cx0):
                        vetoed = True
                        break
            except Exception:
                continue
        if vetoed:
            continue
        # 2x2 minimum: header + >=1 data row, >=2 filled columns.
        if len(data_rows) < 1:
            continue
        if not _rule_cross_verified(cand_bbox, h_rules or [], v_rules or []):
            continue  # aligned text with no dividing rules: stay flow
        for ln in cand_lines:
            claimed.add(id(ln))
        # Build columns as distinct grid_col ids involved (sorted by x).
        all_cols = sorted(set(cols0) | {
            int(getattr(ln, "grid_col", -1)) for dr in data_rows
            for ln in by_row[dr] if int(getattr(ln, "grid_col", -1)) >= 0})
        x_bands: list[tuple[float, float]] = []
        col_to_idx: dict[int, int] = {}
        for c in all_cols:
            lns = [ln for ln in cand_lines if int(getattr(ln, "grid_col", -1)) == c]
            if not lns:
                continue
            bx0 = min(float(ln.bbox[0]) for ln in lns)
            bx1 = max(float(ln.bbox[2]) for ln in lns)
            x_bands.append((bx0, bx1))
            col_to_idx[c] = len(x_bands) - 1
        if len(x_bands) < 2:
            for ln in cand_lines:
                claimed.discard(id(ln))
            continue
        grid_rows = (([header_row - 1] if pre else []) + [header_row]
                     + data_rows)
        row_bands = [(min(float(ln.bbox[1]) for ln in by_row[r]),
                      max(float(ln.bbox[3]) for ln in by_row[r]))
                     for r in grid_rows]
        cells: list[list[str]] = [["" for _ in x_bands] for _ in grid_rows]
        row_idx = {r: i for i, r in enumerate(grid_rows)}
        for ln in cand_lines:
            rr = int(getattr(ln, "grid_row", -1))
            cc = int(getattr(ln, "grid_col", -1))
            if rr not in row_idx:
                continue
            ci = col_to_idx.get(cc)
            if ci is None:
                xc = float(ln.bbox[0])
                ci = min(range(len(x_bands)),
                         key=lambda i: abs(x_bands[i][0] - xc))
                if abs(x_bands[ci][0] - xc) > snap:
                    continue
            ri = row_idx[rr]
            txt = ln.text.strip()
            cells[ri][ci] = (cells[ri][ci] + " " + txt).strip() if cells[ri][ci] else txt
        # Two-tier header: a split header row (page8 'Desired Constant'
        # above 'Quantity Equation (Known) Measured') merges per column
        # into the header row so the canonical table has no blank heads.
        if pre and len(cells) >= 2:
            merged_head = [
                (cells[0][i] + " " + cells[1][i]).strip()
                for i in range(len(x_bands))
            ]
            cells = [merged_head] + cells[2:]
            grid_rows = grid_rows[1:]
            row_bands = row_bands[1:]
        try:
            bx0 = min(b[0] for b in x_bands)
            bx1 = max(b[1] for b in x_bands)
            by0 = min(b[0] for b in row_bands)
            by1 = max(b[1] for b in row_bands)
        except Exception:
            bx0, bx1, by0, by1 = cx0, cx1, cy0, cy1
        group = MatrixedGroup(bbox=(bx0, by0, bx1, by1), x_bands=x_bands,
                              grid_rows=grid_rows, row_bands=row_bands,
                              cells=cells)
        out.append((group, cand_lines))
    return out


# A stub value never ends with one of these: prepositions, conjunctions,
# articles, auxiliaries, relativizers, or a trailing comma/colon/hyphen.
# A run line ending with one hands its meaning to the next line — a wrap
# junction inside one paragraph, not a boundary between stacked rows.
# (Whole-line single words like variable 'a' are exempt: the carry word
# must be the tail of a longer line, never the entire stub.)
_WRAP_CARRY = frozenset({
    "to", "of", "or", "and", "with", "for", "the", "a", "an", "that",
    "in", "on", "as", "is", "are", "by", "at", "from", "within", "into",
    "over", "under", "per", "via", "than", "then", "so", "but", "if",
    "i.e.", "e.g.", "ie", "eg",
})


def _is_cut_junction(prev_ln, next_ln) -> bool:
    """True when the next line continues the previous line's sentence.

    Page-relative typography, no positions: a carry-word/comma tail plus
    a lowercase continuation means one wrapped paragraph (02b definitions,
    02f asides), never two stacked rows. True stacks (codes, quantities,
    symbols, measurements) end in nouns/numbers/symbols.
    """
    pt = (prev_ln.text or "").strip()
    nt = (next_ln.text or "").strip()
    if not pt or not nt:
        return False
    words = pt.split()
    if not words:
        return False
    last = words[-1].lower().strip("()\"'.,;:!?")
    if len(pt) <= len(words[-1]):
        return False  # whole line is the word: a variable, not an article
    if last not in _WRAP_CARRY and pt[-1] not in ",;:-":
        return False
    for ch in nt:
        if ch.isalpha():
            return ch.islower()
    return False


def _lane_count(piece: list) -> int:
    """Number of x-lanes in the segment (left-edge clustering).

    Two lines share a lane when their left edges differ by no more than
    the run's own median line height — decimal-aligned numbers, uniform
    stubs, and jittered starts stay together; margin glue from different
    blocks (01d) and stray chars (02d) split apart. A stack reuses lanes
    (one lane, or two for unit/symbol pairs); debris puts every line in
    its own lane. Relative to the run's own geometry, never points.
    """
    try:
        xs = sorted(float(ln.bbox[0]) for ln in piece)
        hs = sorted(float(ln.bbox[3]) - float(ln.bbox[1]) for ln in piece
                    if float(ln.bbox[3]) > float(ln.bbox[1]))
        mh = hs[len(hs) // 2] if hs else 0.0
    except (TypeError, IndexError, ValueError):
        return 1
    if mh <= 0:
        return 1
    lanes = 1
    for a, b in zip(xs, xs[1:], strict=False):
        if b - a > mh:
            lanes += 1
    return lanes
    ivs = sorted((float(ln.bbox[0]), float(ln.bbox[2])) for ln in piece)
    lanes, cur_hi = 1, ivs[0][1]
    for x0, x1 in ivs[1:]:
        if x0 > cur_hi:
            lanes += 1
            cur_hi = x1
        else:
            cur_hi = max(cur_hi, x1)
    return lanes


def _mg_interior_verticals(bbox, v_rules) -> bool:
    """True when a vertical rule crosses the group's middle strictly inside.

    Frame edges ride the bbox boundary (strict inequality excludes them);
    only a divider crossing the vertical middle counts. A short tick that
    never spans the middle is debris, not a column separator.
    """
    try:
        gx0, gy0, gx1, gy1 = (float(v) for v in bbox)
    except (TypeError, ValueError):
        return True  # unknown geometry: keep the verified grid
    if gx1 <= gx0 or gy1 <= gy0:
        return True
    midy = (gy0 + gy1) / 2.0
    for rule in v_rules or []:
        try:
            x, y0, y1 = float(rule[0]), float(rule[1]), float(rule[2])
        except (TypeError, ValueError, IndexError):
            continue
        if gx0 < x < gx1 and y0 < midy < y1:
            return True
    return False


def _rule_levels(h_rules, bx0: float, bx1: float) -> list[float]:
    """Rule y-levels with a midpoint inside the group x-range.

    Levels cluster by the rules' own thickness (data's print weight, no
    constant): coincident sub-rules from tiled underlines share a level.
    """
    ys: list[tuple[float, float]] = []
    for rule in h_rules or []:
        try:
            x0, y, x1, th = (float(rule[0]), float(rule[1]),
                             float(rule[2]), float(rule[3]))
        except (TypeError, ValueError, IndexError):
            continue
        if bx0 <= (x0 + x1) / 2.0 <= bx1:
            ys.append((y, max(th, 0.0)))
    ys.sort()
    levels: list[float] = []
    for y, th in ys:
        if levels and abs(y - levels[-1]) <= max(th, 0.0):
            continue
        levels.append(y)
    return levels


def _comma_join_boxes(boxes: list) -> list:
    """Merge daylight runs bridged by a bare comma (intra-cell pair joiner).

    's , s-'-style unit pairs print daylight around the comma, but the
    comma proves one cell — punctuation never starts a column, so a
    lone comma run unconditionally joins its neighbors (no distance
    gate: the gutter consensus, not a threshold, decides columns).
    Unions keep every span (ink conservation).
    """
    runs = sorted(boxes, key=lambda t: (t[0], t[1]))
    out: list = []
    i = 0
    while i < len(runs):
        x0, x1, members = runs[i]
        if len(members) == 1 and (getattr(members[0], "text", "") or "").strip() == ",":
            if out and i + 1 < len(runs):
                px0, px1, pm = out[-1]
                nx0, nx1, nm = runs[i + 1]
                out[-1] = (px0, nx1, pm + members + nm)
                i += 2
                continue
            if out:
                px0, px1, pm = out[-1]
                out[-1] = (px0, x1, pm + members)
                i += 1
                continue
            if i + 1 < len(runs):
                nx0, nx1, nm = runs[i + 1]
                out.append((x0, nx1, members + nm))
                i += 2
                continue
        out.append((x0, x1, members))
        i += 1
    return out


def _trim_empty_edge_levels(levels, lo_li, hi_li, pool, center_y):
    """Shrink a level window past outer intervals holding no usable ink.

    Pure helper for the edge-chrome rule: a leading/trailing rule with
    no ink before the next rule is frame chrome, not a table row.
    Returns (lo, hi) level indices; NaN centers never count as ink.
    Callers keep bands aligned by level index, never by position.
    """
    import math

    _centers = []
    for ln in pool:
        try:
            cy = float(center_y(ln))
        except (TypeError, ValueError):
            continue
        if not math.isnan(cy):
            _centers.append(cy)
    if not _centers:
        return lo_li, hi_li  # no usable positions: unknown, not empty

    def _has_ink(a, b):
        return any(a < cy <= b for cy in _centers)

    lo, hi = lo_li, hi_li
    while lo + 1 < hi and not _has_ink(levels[lo], levels[lo + 1]):
        lo += 1
    while hi - 1 > lo and not _has_ink(levels[hi - 1], levels[hi]):
        hi -= 1
    return lo, hi


def _rebuild_inferred_grid(block, h_rules, h_raw, v_rules, layout, snap,
                         edge_tol) -> bool:
    """Rebuild a column-less matrixed group on data-consensus slots.

    Gate: ruled rows with zero interior verticals (columns have no ink).
    Row bands come from h-rule levels; slots from a global vertical-edge
    consensus over content boxes (never spaces); boxes land by
    containment, boundary-crossers become colspans, recurrent interior
    edges split sub-columns. Header/top bands the group missed are
    pulled in under single ownership. Two tolerances, both existing:
    snap (line-step scale) for frame/row checks, edge_tol (column-
    assign x snap) for boundary clustering. Returns True when rebuilt.
    """
    from learning_platform.pipeline.document import inferred_grid as _ig

    mg = getattr(block, "matrixed_group", None)
    if mg is None:
        return False
    try:
        bx0, by0, bx1, by1 = (float(v) for v in mg.bbox)
    except (TypeError, ValueError):
        return False
    if _mg_interior_verticals(mg.bbox, v_rules):
        return False  # real grid: the verified bands stand
    try:
        tol = float(snap) if snap and float(snap) > 0 else 0.0
        edge_tol = float(edge_tol) if edge_tol and float(edge_tol) > 0 else 0.0
    except (TypeError, ValueError):
        tol, edge_tol = 0.0, 0.0
    if tol <= 0 or edge_tol <= 0:
        return False
    levels = _rule_levels(h_rules, bx0, bx1)
    if len(levels) < 2:
        return False
    # Bottom edge: content past the last rule (luminous intensity) has no
    # closing rule. The verified group's own extent bounds the table —
    # that bbox survived rule verification and furniture vetoes already.
    if by1 > levels[-1]:
        levels = list(levels) + [by1]

    def _center_y(ln) -> float:
        try:
            return (float(ln.bbox[1]) + float(ln.bbox[3])) / 2.0
        except (TypeError, IndexError):
            return float("nan")

    def _center_x(ln) -> float:
        try:
            return (float(ln.bbox[0]) + float(ln.bbox[2])) / 2.0
        except (TypeError, IndexError):
            return float("nan")

    def _usable(ln) -> bool:
        try:
            if not (ln.text or "").strip():
                return False
        except AttributeError:
            return False
        if getattr(ln, "furniture_role", "none") != "none":
            return False
        cx = _center_x(ln)
        return bx0 <= cx <= bx1

    owned = [ln for ln in (block.lines or []) if _usable(ln)]
    # Pullable: same-band lines from prose/heading blocks (header and
    # top rows the group missed). TABLE/FIGURE/matrixed/lined groups
    # and equation sets are never reconsidered.
    _pull_kinds = (BlockKind.PROSE, BlockKind.HEADING, BlockKind.BULLET_LIST)
    extra: list = []
    for _col in layout.columns:
        for _b in _col.blocks:
            if _b is block or _b.kind not in _pull_kinds:
                continue
            for ln in _b.lines or []:
                if _usable(ln):
                    extra.append((_b, ln))
    pool = list(owned) + [ln for _, ln in extra]

    # ---- Clean-slate grid (user rule): end-to-end rules are the rows.
    # 1. TRUE ROWS: a level whose raw segments jointly cover the content
    #    width (chain test, edge_tol) is a row boundary, full stop. Rows
    #    split directly at those levels — no band/group/sub-row tiers.
    # 2. COLUMNS: global edge consensus over row contents (existing).
    # 3. PARTIALS: a non-boundary run spanning >=1 full slot width splits
    #    only the slots it covers (sub-rows); uncovered slots span with
    #    pooled ink. Runs contained in one slot (vincula, minus, ticks)
    #    are cell-internal — never a boundary.
    # 4. FRAME: outer levels bounding empty intervals are chrome.
    # Horizontal structure from lines (+slot geometry) only — ink never
    # creates or destroys a row.
    all_bands: list[list] = []
    all_bids: list[int] = []
    for i in range(1, len(levels)):
        members = [ln for ln in pool
                   if levels[i - 1] < _center_y(ln) <= levels[i]]
        if members:
            all_bands.append(members)
            all_bids.append(i - 1)
    if not all_bands:
        return False
    _span_xs: list[float] = []
    for members in all_bands:
        for ln in members:
            for s in ln.spans or []:
                if (s.text or "").strip():
                    try:
                        _span_xs.append(float(s.bbox[0]))
                        _span_xs.append(float(s.bbox[2]))
                    except (TypeError, IndexError):
                        continue
    if not _span_xs:
        return False
    _cx0, _cx1 = min(_span_xs), max(_span_xs)
    # Runs/segments per level (lines only): stitched runs plus the raw
    # tile segments behind them. Single source of truth for tile votes,
    # boundary tests and scoped splits below.
    _runs_at: dict[int, list] = {}
    _segs_at: dict[int, list] = {}
    for li in range(len(levels)):
        _ly = float(levels[li])
        _runs_at[li] = [r for r in (h_rules or [])
                        if abs(float(r[1]) - _ly) <= max(float(r[3]), 0.0)
                        and bx0 <= (float(r[0]) + float(r[2])) / 2.0 <= bx1]
        _ss: list[tuple[float, float]] = []
        for rule in h_raw or []:
            try:
                rx0, ry, rx1, rth = (float(rule[0]), float(rule[1]),
                                    float(rule[2]), float(rule[3]))
            except (TypeError, ValueError, IndexError):
                continue
            if rx1 - rx0 <= 0:
                continue
            if abs(ry - _ly) > max(rth, 0.0):
                continue
            if not (bx0 <= (rx0 + rx1) / 2.0 <= bx1):
                continue
            _ss.append((rx0, rx1))
        _ss.sort()
        _segs_at[li] = _ss
    # Joint cover (chain test): segments bridging the content width with
    # only edge_tol daylight are one end-to-end rule, tiled or solid.
    def _joint_cover(li) -> bool:
        _cur, _ok = _cx0, False
        for sx0, sx1 in _segs_at.get(li, []):
            if sx0 > _cur + edge_tol:
                break
            _cur = max(_cur, sx1)
        else:
            _ok = _cur >= _cx1 - edge_tol
        return _ok
    _level_edges: dict[int, list[float]] = {}
    for li in range(len(levels)):
        _level_edges[li] = sorted(
            {max(sx0, _cx0) for sx0, _ in _segs_at.get(li, [])} |
            {min(sx1, _cx1) for _, sx1 in _segs_at.get(li, [])}) \
            if _joint_cover(li) else []
    # Frame trim (user rule): outer levels bounding empty intervals are
    # chrome. Then the table extent: rows intersecting the verified
    # group plus >=2-line neighbors (titles/footnotes stay out).
    _tlo, _thi = _trim_empty_edge_levels(levels, 0, len(levels) - 1,
                                         pool, _center_y)
    _hard = {li for li in range(_tlo, _thi + 1) if _level_edges.get(li)}
    _bounds = sorted(set([_tlo] + sorted(_hard) + [_thi]))
    rows: list = []  # (top_li, bot_li, members)
    for k in range(len(_bounds) - 1):
        t, b = _bounds[k], _bounds[k + 1]
        members = [ln for ln in pool
                   if levels[t] < _center_y(ln) <= levels[b]]
        if members:
            rows.append((t, b, members))
    if not rows:
        return False
    core = [ri for ri, (_, _, members) in enumerate(rows)
            if any(by0 <= _center_y(ln) <= by1 for ln in members)]
    if not core:
        return False
    lo, hi = min(core), max(core)
    while lo - 1 >= 0 and len(rows[lo - 1][2]) >= 2:
        lo -= 1
    while hi + 1 < len(rows) and len(rows[hi + 1][2]) >= 2:
        hi += 1
    rows = rows[lo:hi + 1]
    while len(rows) > 1 and len(rows[0][2]) < 2:
        rows.pop(0)
    while len(rows) > 1 and len(rows[-1][2]) < 2:
        rows.pop()
    if not rows:
        return False
    # Dropped edge chrome, for the record (trimmed levels excluded from
    # emitted rule segments below).
    _dropped_edge_levels = (
        [float(levels[li]) for li in range(0, _tlo)]
        + [float(levels[li]) for li in range(_thi + 1, len(levels))])

    row_boxes: list[list] = []
    for _t, _b, members in rows:
        items: list = []
        for ln in members:
            for s in ln.spans or []:
                if (s.text or "").strip():
                    try:
                        items.append((float(s.bbox[0]), float(s.bbox[2]), s))
                    except (TypeError, IndexError):
                        continue
        items = _comma_join_boxes([(x0, x1, [p]) for x0, x1, p in items])
        row_boxes.append(items)
    if not any(row_boxes):
        return False
    xs = [x for row in row_boxes for x, _, _ in row]
    xs += [x for row in row_boxes for _, x, _ in row]
    # Tile-edge votes per row (own top/bottom levels only).
    row_rule_xs: list[list[float]] = []
    for _t, _b, _ in rows:
        row_rule_xs.append(_level_edges.get(_t, [])
                           + _level_edges.get(_b, []))
    res = _ig.infer_slots(row_boxes, min(xs), max(xs), edge_tol,
                          row_rule_xs=row_rule_xs)
    slots = res["slots"]
    if len(slots) < 2:
        return False  # no columns evidenced: keep the verified grid

    assign, spans = res["assign"], res["spans"]
    # union_slot maps each union (by id) to its leftmost slot.
    union_slot: dict[int, int] = {}
    for row in assign:
        for si, payloads in enumerate(row):
            for u in payloads:
                union_slot[id(u)] = si
    # ---- Scoped splits (user rule step 3): a partial run filling
    # one-or-more full column widths splits only those columns.
    def _run_slots(rx0, rx1) -> set:
        out: set = set()
        for si, (sa, sb) in enumerate(slots):
            try:
                _ov = min(float(rx1), float(sb)) - max(float(rx0), float(sa))
            except (TypeError, ValueError):
                continue
            if _ov > edge_tol:
                out.add(si)
        return out

    _soft_runs: dict = {}
    # Nearest-level attribution for splits: each stitched run votes a
    # soft cut only at its own level. Inclusive buckets (_runs_at)
    # bleed fat neighbors into thin levels (name divider 0.48pt into
    # the 0.44pt-distant vinculum level), promoting vincula to cuts.
    # Votes, tile edges, and drawn segments keep the inclusive buckets;
    # only the split decision uses attribution.
    _own_runs: dict[int, list] = {}
    if levels:
        for r in (h_rules or []):
            try:
                rx0, ry, rx1, rth = (float(r[0]), float(r[1]),
                                     float(r[2]), float(r[3]))
            except (TypeError, ValueError, IndexError):
                continue
            if rx1 - rx0 <= 0:
                continue
            if not (bx0 <= (rx0 + rx1) / 2.0 <= bx1):
                continue
            try:
                _bi = min(range(len(levels)),
                          key=lambda li: abs(float(levels[li]) - ry))
            except (TypeError, ValueError):
                continue
            _own_runs.setdefault(_bi, []).append(r)
    for li in range(_tlo, _thi + 1):
        if li in _hard:
            continue
        _sr = []
        for r in _own_runs.get(li, []):
            try:
                rx0, rx1 = float(r[0]), float(r[2])
            except (TypeError, ValueError, IndexError):
                continue
            if len(_run_slots(rx0, rx1)) >= 2:
                _sr.append((rx0, rx1))
        if _sr:
            _soft_runs[li] = _sr
    # else: internal-only level (or no runs): never a boundary.

    # Sub-rows: soft levels strictly inside a row split it; a cut applies
    # per column by slot overlap (lines-only scope). Uncovered columns
    # always span the cut (rowspan, pooled ink) — no ink votes. Rows
    # never merge across hard boundaries: cuts live strictly inside one
    # row, so cross-row spanning is structurally impossible.
    #
    # Bar-side assignment (cell scope): a line carrying bound vincula
    # (ln.bars, observed pre-rebuild) joins the sub-row holding its
    # bar, not the one holding its center — a stacked stack never
    # straddles a soft cut. Same-row only; bars from adjacent rows
    # never pull. Lines without bars keep the center rule verbatim.
    def _assign_subrow(ln, cy, _edges):
        _ci = next((c for c in range(len(_edges) - 1)
                    if levels[_edges[c]] < cy <= levels[_edges[c + 1]]),
                   None)
        _best, _bd = None, None
        try:
            _cy = float(cy)
        except (TypeError, ValueError):
            return _ci
        for _br in getattr(ln, "bars", None) or []:
            try:
                _ry = float(_br[1])
            except (TypeError, ValueError, IndexError):
                continue
            _bi = next((c for c in range(len(_edges) - 1)
                        if levels[_edges[c]] < _ry <= levels[_edges[c + 1]]),
                       None)
            if _bi is None or _bi == _ci:
                continue
            _d = abs(_ry - _cy)
            if _bd is None or _d < _bd:
                _best, _bd = _bi, _d
        return _best if _best is not None else _ci
    _subrows: list = []  # (top_li, bot_li, member lines)
    _sub_row: list = []  # row idx per sub-row
    for ri, (_t, _b, members) in enumerate(rows):
        _cuts = sorted({li for li in _soft_runs if _t < li < _b})
        _edges = [_t] + _cuts + [_b]
        _buckets: dict = {}
        for ln in members:
            _cy = _center_y(ln)
            _ai = _assign_subrow(ln, _cy, _edges)
            if _ai is not None:
                _buckets.setdefault(_ai, []).append(ln)
        for c in range(len(_edges) - 1):
            _mem = _buckets.get(c, [])
            if _mem:
                _subrows.append((_edges[c], _edges[c + 1], _mem))
                _sub_row.append(ri)
    nsub = len(_subrows)
    if not nsub:
        return False

    def _cut_applies(sri, si) -> bool:
        # Soft cut between sub-row sri-1 and sri: the cut level is the
        # top edge of sub-row sri. Applies iff a soft run there overlaps
        # the slot.
        _li = _subrows[sri][0]
        for rx0, rx1 in _soft_runs.get(_li, []):
            try:
                _ov = min(float(rx1), slots[si][1]) - max(float(rx0), slots[si][0])
            except (TypeError, ValueError):
                continue
            if _ov > edge_tol:
                return True
        return False

    # Rowspan: walk sub-rows per slot; merge across cuts that do not
    # apply in that slot. Hard boundaries never appear inside a row, so
    # cross-row spanning is impossible; row identity still forces the
    # split (structural, not voted).
    _row_spans: list = []
    _span_top: dict = {}
    for si in range(len(slots)):
        top = 0
        for sri in range(nsub):
            if sri > 0 and (_sub_row[sri] != _sub_row[sri - 1]
                             or _cut_applies(sri, si)):
                if sri - top > 1:
                    _row_spans.append((top, si, sri - top))
                top = sri
            _span_top[(sri, si)] = top
        if nsub - top > 1:
            _row_spans.append((top, si, nsub - top))
    _cell_h = {(r, c): h for r, c, h in _row_spans}
    # Per-row unions (infer order parallels rows 1:1).
    def _row_unions(ri):
        return list(row_boxes[ri])
    # Colspan records already reference rows; the survivor is the row's
    # topmost sub-row topping a cell in that slot.
    _sub_of_row: dict = {}
    for sri, ri in enumerate(_sub_row):
        _sub_of_row.setdefault(ri, []).append(sri)
    _sub_spans = []
    for r, s, w in spans:
        try:
            _ri, _si, _w = int(r), int(s), int(w)
        except (TypeError, ValueError):
            continue
        if not (0 <= _ri < len(row_boxes) and 0 <= _si < len(slots)):
            continue
        _tops = [sri for sri in _sub_of_row.get(_ri, [])
                 if _span_top.get((sri, _si), sri) == sri]
        if not _tops:
            continue  # row fully covered here: no survivor to widen
        _sub_spans.append((min(_tops), _si, _w))
    new_cells: list[list[str]] = [["" for _ in slots] for _ in range(nsub)]
    for sri in range(nsub):
        for si in range(len(slots)):
            if _span_top.get((sri, si), sri) != sri:
                continue  # filler under a rowspan survivor
            h = _cell_h.get((sri, si), 1)
            spans_pool = []
            for k in range(h):
                if sri + k >= nsub:
                    break
                _ra, _rz, _rmem = _subrows[sri + k]
                _ri = _sub_row[sri + k]
                for ln in _rmem:
                    for s in ln.spans or []:
                        # Slot via the row's unions (identity scan); the
                        # sub-row owns only its member lines, so soft cuts
                        # are respected even when a union spans the cut.
                        for _, _, u in _row_unions(_ri):
                            if any(sp is s for sp in u):
                                if union_slot.get(id(u)) == si:
                                    spans_pool.append(s)
                                break
            spans_pool.sort(key=lambda s: (float(s.bbox[0]), float(s.bbox[1])))
            new_cells[sri][si] = "".join((s.text or "") for s in spans_pool)
    new_lines: list = []
    pulled_ids: set[int] = set()
    for sri, (_a, _z, members) in enumerate(_subrows):
        _ri = _sub_row[sri]
        # Emit lines: whole lines stay whole; multi-slot lines split.
        # grid_row stamps the sub-row (visual row after soft splits).
        for ln in members:
            touched: dict[int, list] = {}
            for s in ln.spans or []:
                # find this span's union slot
                for _, _, u in _row_unions(_ri):
                    if any(sp is s for sp in u):
                        si = union_slot.get(id(u))
                        if si is not None:
                            touched.setdefault(si, []).append(s)
                        break
            if len(touched) <= 1:
                ln.grid_row = sri
                new_lines.append(ln)
                pulled_ids.add(id(ln))
            else:
                for si in sorted(touched):
                    part = sorted(touched[si],
                                  key=lambda s: (float(s.bbox[0]),
                                                 float(s.bbox[1])))
                    xs0 = [float(s.bbox[0]) for s in part]
                    xs1 = [float(s.bbox[2]) for s in part]
                    ys0 = [float(s.bbox[1]) for s in part]
                    ys1 = [float(s.bbox[3]) for s in part]
                    new_lines.append(Line(
                        spans=list(part),
                        bbox=(min(xs0), min(ys0), max(xs1), max(ys1)),
                        grid_row=sri, grid_col=int(getattr(ln, "grid_col", -1)),
                        is_display_math=bool(getattr(ln, "is_display_math", False)),
                        has_math=bool(getattr(ln, "has_math", False)),
                        symbol_ink=bool(getattr(ln, "symbol_ink", False)),
                        reading_index=int(getattr(ln, "reading_index", -1)),
                        stream_index=int(getattr(ln, "stream_index", -1)),
                        bars=[b for b in (getattr(ln, "bars", []) or [])
                              if min(xs0) <= (b[0] + b[2]) / 2.0 <= max(xs1)]))
                pulled_ids.add(id(ln))
    # Move pulled lines out of their source blocks (single owner).
    for _col in layout.columns:
        for _b in _col.blocks:
            if _b is block or _b.kind == BlockKind.TABLE:
                continue
            _b.lines[:] = [ln for ln in _b.lines if id(ln) not in pulled_ids]
        _col.blocks[:] = [b for b in _col.blocks
                          if b.lines or b.kind in (BlockKind.FIGURE,
                                                   BlockKind.TABLE)]
    new_lines.sort(key=lambda ln: (float(ln.bbox[1]), float(ln.bbox[0])))
    try:
        xs0 = [float(ln.bbox[0]) for ln in new_lines]
        xs1 = [float(ln.bbox[2]) for ln in new_lines]
        ys0 = [float(ln.bbox[1]) for ln in new_lines]
        ys1 = [float(ln.bbox[3]) for ln in new_lines]
    except (TypeError, IndexError):
        return False
    mg.x_bands = [(float(a), float(b)) for a, b in slots]
    mg.cells = new_cells
    mg.grid_rows = list(range(nsub))
    mg.row_bands = [(float(levels[_subrows[sri][0]]),
                     float(levels[_subrows[sri][1]]))
                    for sri in range(nsub)]
    mg.cell_spans = [(int(r), int(s), int(w)) for r, s, w in _sub_spans
                     if 0 <= r < len(new_cells) and 0 <= s < len(slots)]
    # Rowspan records (top sub-row, slot, height): uncovered columns
    # always span soft cuts (lines-only scope, pooled ink).
    mg.row_spans = [(int(r), int(s), int(h)) for r, s, h in _row_spans]
    # Cell bar map (the ledger's evidence end): stitched runs strictly
    # inside a sub-row band belong to the cells they overlap. Cut
    # levels are sub-row edges by construction, so dividers belong to
    # no cell; internal levels hold vincula. Nearest-level attribution
    # (above) keeps fat neighbors out. Bar-less pre-rebuild binding
    # leaves halves split; the map reunites them at admission.
    _cell_bars: dict = {}
    for sri, (_sa, _sb, _smem) in enumerate(_subrows):
        for li in range(_sa + 1, _sb):
            for r in _own_runs.get(li, []):
                try:
                    rx0, ry, rx1 = float(r[0]), float(r[1]), float(r[2])
                    _rth = float(r[3])
                except (TypeError, ValueError, IndexError):
                    continue
                for si in _run_slots(rx0, rx1):
                    _cell_bars.setdefault((int(sri), int(si)), []).append(
                        (rx0, ry, rx1, _rth))
    mg.cell_bars = _cell_bars
    mg.inferred = True
    # Observed rule segments in the used row range (trimmed edges
    # excluded): the UI draws exactly these, never inferred interiors.
    _seg_lo = max(rows[0][0], _tlo)
    _seg_hi = min(rows[-1][1], _thi)
    mg.rule_segments = []
    for li in range(_seg_lo, _seg_hi + 1):
        try:
            _ly = float(levels[li])
        except (TypeError, ValueError, IndexError):
            continue
        for r in _runs_at.get(li, []):
            try:
                mg.rule_segments.append((float(r[0]), _ly, float(r[2])))
            except (TypeError, ValueError, IndexError):
                continue
    # Outer frame: the grid's own bbox boundary. The extractor drops the
    # hairline frame rects (no vertical rules survive), but the framed
    # look is observed on the page — the UI draws the bbox edge, never
    # any inferred interior.
    mg.outer_frame = True
    block.lines = new_lines
    block.bbox = (min(xs0), min(ys0), max(xs1), max(ys1))
    block.grid_row0 = 0
    block.grid_row1 = nsub - 1
    return True


def _rowonly_groups(lines: list, table_regions, art_boxes, med_h: float) -> list:
    """Single-column row stacks with no stable x subdivision.

    The row-only sibling of :func:`_matrixed_groups`: runs of stub lines
    sharing one grid column over contiguous grid rows (TOC entries,
    quantity columns, stacked labels). No ruled lattice is required and
    none is inferred — row structure alone, verified by stub geometry,
    is the evidence. Real TABLE lattice wins: lines inside a detected
    region are never claimed. Figure art wins too: labels sitting on or
    beside art stay with their figure.
    Returns a list of (RowonlyMatrixedGroup, involved lines); callers
    must move the lines (single owner) exactly like matrixed groups.

    Wrap hygiene: a run split by cut junctions (carry-word tail plus
    lowercase continuation) is one wrapped paragraph, not a stack —
    segments keep only uncut stretches. Lane veto: a segment where every
    line sits in its own x-lane (left edges more than a line height
    apart) is diagonal debris across positions, never a stack; true
    stacks reuse one lane and two-lane unit/symbol blocks reuse two.
    Rhythm veto: a stack is rhythmic — its largest consecutive y-gap is
    at most 4x its smallest (00a/A2 keepers <=2.7x, 01d/s3 debris
    >=6.1x). All relative to the run's own geometry, never points.
    """
    from learning_platform.pipeline.document.models import RowonlyMatrixedGroup

    if not lines:
        return []
    try:
        regions = [tuple(float(v) for v in reg.get("bbox", []))
                   for reg in (table_regions or []) if isinstance(reg, dict)]
    except (TypeError, ValueError):
        regions = []
    try:
        pad = rowonly_pad(float(med_h)) if med_h and med_h > 0 else 0.0
        art = [tuple(float(v) for v in b) for b in (art_boxes or [])]
    except (TypeError, ValueError):
        art, pad = [], 0.0

    def _inside_any(ln, boxes) -> bool:
        try:
            cx = (ln.bbox[0] + ln.bbox[2]) / 2.0
            cy = (ln.bbox[1] + ln.bbox[3]) / 2.0
        except (TypeError, IndexError):
            return True
        return any(b[0] - pad <= cx <= b[2] + pad and b[1] - pad <= cy <= b[3] + pad
                   for b in boxes if len(b) == 4)

    by_col: dict[int, list] = {}
    for ln in lines:
        c = int(getattr(ln, "grid_col", -1))
        if c < 0:
            continue
        if getattr(ln, "is_display_math", False):
            continue
        if getattr(ln, "symbol_ink", False):
            continue
        if getattr(ln, "furniture_role", "none") != "none":
            continue
        if not _stub_ok(ln):
            continue
        by_col.setdefault(c, []).append(ln)

    out: list = []
    for col in sorted(by_col):
        lns = sorted(by_col[col],
                     key=lambda ln: (int(getattr(ln, "grid_row", -1)), ln.bbox[1]))
        run: list = []
        last_row: int = -1
        for ln in lns:
            r = int(getattr(ln, "grid_row", -1))
            if r < 0:
                if len(run) >= QUORUM_MIN_COUNT:
                    out.append(run)
                run, last_row = [], -1
                continue
            if _inside_any(ln, regions) or _inside_any(ln, art):
                if len(run) >= QUORUM_MIN_COUNT:
                    out.append(run)
                run, last_row = [], -1
                continue
            if run and r != last_row + 1:
                if len(run) >= QUORUM_MIN_COUNT:
                    out.append(run)
                run, last_row = [], -1
            run.append(ln)
            last_row = r
        if len(run) >= QUORUM_MIN_COUNT:
            out.append(run)
    groups: list = []
    for run in out:
        seg: list = [run[0]]
        segs: list = []
        for prev_ln, cur_ln in zip(run, run[1:], strict=False):
            if _is_cut_junction(prev_ln, cur_ln):
                segs.append(seg)
                seg = [cur_ln]
            else:
                seg.append(cur_ln)
        segs.append(seg)
        for piece in segs:
            if len(piece) < QUORUM_MIN_COUNT:
                continue
            try:
                if _lane_count(piece) >= len(piece):
                    continue  # every line its own lane: debris, not a stack
                _ys = sorted(float(ln.bbox[1]) for ln in piece)
                _gaps = [b - a for a, b in zip(_ys, _ys[1:], strict=False)]
            except (TypeError, IndexError, ValueError):
                continue
            if len(_gaps) >= 2:
                _mn = min(_gaps)
                if _mn <= 0 or max(_gaps) / _mn > RHYTHM_MAX_RATIO:
                    continue  # arrhythmic pitch: debris, not a stack
            grid_rows = [int(getattr(ln, "grid_row", -1)) for ln in piece]
            grid_rows = [int(getattr(ln, "grid_row", -1)) for ln in piece]
            row_bands = [(float(ln.bbox[1]), float(ln.bbox[3])) for ln in piece]
            texts = [ln.text.strip() for ln in piece]
            bx0 = min(float(ln.bbox[0]) for ln in piece)
            by0 = min(float(ln.bbox[1]) for ln in piece)
            bx1 = max(float(ln.bbox[2]) for ln in piece)
            by1 = max(float(ln.bbox[3]) for ln in piece)
            groups.append((RowonlyMatrixedGroup(
                bbox=(bx0, by0, bx1, by1), grid_rows=grid_rows,
                row_bands=row_bands, rows=texts), list(piece)))
    return groups


# MatrixedGroup helper alias handled via direct call above


def _add_art_blocks(page, layout: PageLayout, width: float, height: float,
                    table_regions=None, art_kept=None) -> None:
    """Record figure-art and table-grid regions as line-less blocks.

    Detection only — DETECT annotates, RESOLVE attaches prose/labels.
    Art blocks join the column containing their center (never rail).
    """
    from learning_platform.pipeline.document.tables import cleaned_cells

    if table_regions is None:
        from learning_platform.pipeline.document.tables import find_table_regions

        table_regions = find_table_regions(page)
    region_boxes = [reg["bbox"] for reg in table_regions]
    kept = art_kept if art_kept is not None else _collect_art_boxes(
        page, width, height, table_regions)[0]
    # Panel hygiene (generic): an art box must contain art. Drop image
    # boxes strictly inside a larger kept art region — the region render
    # already covers them (inset magnifiers excepted; rare, noted).
    # Border rects never arrive here: _collect_art_boxes releases them
    # (bounds only), so every kept box is image or vector ink by
    # construction.
    def strictly_inside(inner: tuple, outer: tuple) -> bool:
        _xtol = art_contain(width)
        _ytol = art_contain(height)
        return (
            inner != outer
            and inner[0] >= outer[0] - _xtol
            and inner[1] >= outer[1] - _ytol
            and inner[2] <= outer[2] + _xtol
            and inner[3] <= outer[3] + _ytol
        )

    # No TABLE kind arrives anymore (frames release upstream; the
    # lattice provider owns real tables), so no normalization needed.
    kept2: list = []
    for box, kind, _strokes, _img, _head, _tail in kept:
        if kind == BlockKind.FIGURE and any(
            strictly_inside(box, kb)
            for kb, kk, _s, _i, _h, _t in kept if kb != box and kk == BlockKind.FIGURE
        ):
            continue  # inner image covered by its art's render
        kept2.append((box, kind, _strokes, _img, _head, _tail))
    def _art_column(box: tuple) -> int:
        # Art belongs to the column its center falls in — never default
        # to column 0 (rail). A figure at x=365 centered in the body is
        # body art; dumping it in the rail column scrambles reading order
        # (p6 debris figure landed in col0).
        if not layout.columns:
            return 0
        cx = (box[0] + box[2]) / 2.0
        _snap = col_assign_snap(width)
        for i, col in enumerate(layout.columns):
            if col.x0 - _snap <= cx <= col.x1 + _snap:
                return i
        best, best_d = 0, float("inf")
        for i, col in enumerate(layout.columns):
            d = min(abs(cx - col.x0), abs(cx - col.x1))
            if d < best_d:
                best, best_d = i, d
        return best

    for box, kind, _strokes, _img, _head, _tail in kept2:
        rows, cols, cells = 0, 0, []
        if kind == BlockKind.TABLE:
            for reg in table_regions:
                if _iou(box, reg["bbox"]) > ART_REGION_OVERLAP_RATIO:
                    rows, cols = reg["rows"], reg["cols"]
                    cells = cleaned_cells(reg)
                    break
        layout.columns[_art_column(box)].blocks.append(
            Block(kind=kind, bbox=box, role_confidence=ROLE_CONF_UNRESOLVED, unresolved=True,
                   table_rows=rows, table_cols=cols, table_cells=cells,
                   art_strokes=int(_strokes or 0), art_image=bool(_img),
                   arrow_head=tuple(float(v) for v in (_head or ())),
                   arrow_tail=tuple(float(v) for v in (_tail or ()))))
    for reg in table_regions:
        if not any(_iou(reg["bbox"], kb) > ART_REGION_OVERLAP_RATIO for kb, _kk, _ks, _ki, _kh, _kt in kept):
            layout.columns[_art_column(reg["bbox"])].blocks.append(
                Block(kind=BlockKind.TABLE, bbox=reg["bbox"],
                       role_confidence=ROLE_CONF_UNRESOLVED, unresolved=True,
                       table_rows=reg["rows"], table_cols=reg["cols"],
                       table_cells=cleaned_cells(reg))
            )
    if not layout.columns:
        return
    # Reading order within every column: art blocks appended after text
    # must interleave by position (mid-page figures belong with the text
    # around them, not trailing the column). Text blocks arrive y-ordered
    # from _to_blocks; the sort merges art in without disturbing that.
    for col in layout.columns:
        col.blocks.sort(key=lambda b: (b.bbox[1], b.bbox[0]))
