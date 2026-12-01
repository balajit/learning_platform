"""Per-page calibration profile (preprocessing owns the numbers).

Replaces bank-tuned absolute multipliers with page-measured thresholds.
Downstream gates read the profile; hardcoded values survive only as
safety bounds. Sparse pages (<8 gaps) or inseparable distributions fall
back to the legacy formula exactly, so clean bank pages are unaffected.

Display color never enters: calibration uses geometry (gaps, heights,
sizes) only.
"""

from __future__ import annotations


def calibrate_gaps(gaps: list[float], med_h: float) -> dict:
    """Split a page's inter-line gaps into wrap-mode vs break-mode.

    Returns {"wrap_gap", "break_gap", "sparse", "method"}. 1D two-cluster
    (Otsu-equivalent on sorted gaps: best split minimizing within-cluster
    variance). Falls back to the legacy formula when evidence is thin.
    All bounds are fractions of the page's own median line height — no
    absolute points. An empty page (no line height to calibrate from)
    reports method "empty" with unset zeros; callers treat it as
    uncalibrated.
    """
    if not med_h or med_h <= 0:
        return {"wrap_gap": 0.0, "break_gap": 0.0, "sparse": True, "method": "empty"}
    legacy = max(1.5 * (sorted(gaps)[len(gaps) // 2] if gaps else med_h), 0.6 * med_h)
    if len(gaps) < 8:
        return {"wrap_gap": med_h, "break_gap": legacy, "sparse": True, "method": "fallback"}
    vals = sorted(gaps)
    best_i, best_cost = -1, float("inf")
    for i in range(3, len(vals) - 3):
        lo, hi = vals[:i], vals[i:]
        mlo = sum(lo) / len(lo)
        mhi = sum(hi) / len(hi)
        cost = sum((v - mlo) ** 2 for v in lo) + sum((v - mhi) ** 2 for v in hi)
        if cost < best_cost:
            best_cost, best_i = cost, i
    if best_i < 0:
        return {"wrap_gap": med_h, "break_gap": legacy, "sparse": True, "method": "fallback"}
    lo, hi = vals[:best_i], vals[best_i:]
    mlo = sum(lo) / len(lo)
    mhi = sum(hi) / len(hi)
    # Inseparable (unimodal leading): keep legacy break, wrap stays a line-step.
    if mhi < 1.3 * mlo or mhi > 8.0 * med_h:
        return {"wrap_gap": med_h, "break_gap": legacy, "sparse": False, "method": "legacy"}
    wrap = min(mlo, 1.0 * med_h)
    break_gap = min(max((mlo + mhi) / 2.0, 0.6 * med_h), 3.0 * med_h)
    return {"wrap_gap": wrap, "break_gap": break_gap, "sparse": False, "method": "calibrated"}


def calibrate_sizes(sizes: list[float]) -> dict:
    """Split a page's type sizes into body vs small classes.

    Uses the largest relative gap in sorted unique sizes. Bimodal pages
    (12pt + 7.92pt like Review2 p5) split themselves; uniform pages yield
    no small class. No fixed ratio.
    Returns {"body_size", "small_size" (0.0 when none), "method"}.
    """
    vals = sorted({float(s) for s in sizes if s and s > 0})
    if len(vals) < 2:
        body = vals[0] if vals else 0.0
        return {"body_size": body, "small_size": 0.0, "method": "fallback"}
    best_i, best_gap = -1, 0.0
    for i in range(len(vals) - 1):
        lo = vals[i]
        if lo <= 0:
            continue
        gap = (vals[i + 1] - lo) / lo
        if gap > best_gap:
            best_gap, best_i = gap, i
    # Inseparable (continuous sizes): no small class.
    if best_i < 0 or best_gap < 0.08:
        return {"body_size": vals[-1], "small_size": 0.0, "method": "legacy"}
    small = vals[best_i]
    body = vals[-1]
    return {"body_size": body, "small_size": small, "method": "calibrated"}


FURNITURE_TOP_RATIO = 0.12  # Top margin for repeating header furniture (page-height relative)


def furniture_top(page_h: float) -> float:
    """Furniture top margin from live page height, in points."""
    return FURNITURE_TOP_RATIO * max(float(page_h or 0.0), 1.0)


# ---------------------------------------------------------------------------
# Central tuning registry — the ratification list.
#
# Every hardcoded geometry/text threshold in the pipeline lives here with its
# current value, grouped by stage. Pure move: values are byte-identical to
# what each call site used before. Ratify per constant: keep, convert to a
# page-unit multiple, or delete. Call sites import from here; no stage may
# define its own scale afterward.
# ---------------------------------------------------------------------------

# -- Fallback scales (phantom units): used only when a page carries no
# measurable ink. Pages with no lines/sizes are marked degenerate and skip
# geometry-gated work instead of inventing a 10pt world.
DEGENERATE_MED_H_PT = 10.0
DEGENERATE_MED_SIZE_PT = 10.0
DEGENERATE_PAGE_W_PT = 612.0
DEGENERATE_PAGE_H_PT = 792.0


# Median with document fallback: page ink first, then the document-level
# units the runner measured, then the phantom. Empty pages no longer
# invent a 10pt world when the document knows better.
def page_med(vals: list, doc_units, key: str, phantom: float) -> float:
    """Page median with document fallback, in points."""
    vs = sorted(v for v in (vals or []) if v and v > 0)
    if vs:
        return float(vs[len(vs) // 2])
    if isinstance(doc_units, dict):
        try:
            v = float(doc_units.get(key, 0) or 0)
        except (TypeError, ValueError):
            v = 0.0
        if v > 0:
            return v
    return float(phantom)


# -- segment: furniture vote. Page-relative fractions (reference: 72/90pt
# top margins @ 842pt height, 150/200/400pt columns @ 595pt width — fractions
# reproduce the reference exactly on same-size pages and scale with the
# page elsewhere). Top offenders for page-size generalization, fixed here.
FURNITURE_HEAD_TOP_RATIO = 72.0 / 842.0


def furniture_head_top(page_h: float) -> float:
    """Head zone top from live page height, in points."""
    return FURNITURE_HEAD_TOP_RATIO * max(float(page_h or 0.0), 1.0)


FURNITURE_HEAD_X_RATIO = 150.0 / 595.0


def furniture_head_x(page_w: float) -> float:
    """Head zone x from live page width, in points."""
    return FURNITURE_HEAD_X_RATIO * max(float(page_w or 0.0), 1.0)


FURNITURE_TITLE_TOP_RATIO = 90.0 / 842.0


def furniture_title_top(page_h: float) -> float:
    """Title zone top from live page height, in points."""
    return FURNITURE_TITLE_TOP_RATIO * max(float(page_h or 0.0), 1.0)


FURNITURE_TITLE_X_RATIO = 200.0 / 595.0


def furniture_title_x(page_w: float) -> float:
    """Title zone x from live page width, in points."""
    return FURNITURE_TITLE_X_RATIO * max(float(page_w or 0.0), 1.0)


FURNITURE_FOOT_TOP_RATIO = 750.0 / 842.0


def furniture_foot_top(page_h: float) -> float:
    """Footer zone top from live page height, in points."""
    return FURNITURE_FOOT_TOP_RATIO * max(float(page_h or 0.0), 1.0)


FURNITURE_FOOT_X_RATIO = 400.0 / 595.0


def furniture_foot_x(page_w: float) -> float:
    """Footer zone x from live page width, in points."""
    return FURNITURE_FOOT_X_RATIO * max(float(page_w or 0.0), 1.0)


FURNITURE_RAIL_X_RATIO = 150.0 / 595.0


def furniture_rail_x(page_w: float) -> float:
    """Rail zone x from live page width, in points."""
    return FURNITURE_RAIL_X_RATIO * max(float(page_w or 0.0), 1.0)


FURNITURE_LABEL_MAX_CHARS = 8
FURNITURE_BODY_W_RATIO = 0.30


def furniture_body_w(page_w: float) -> float:
    """Body width cap from live page width, in points."""
    return FURNITURE_BODY_W_RATIO * max(float(page_w or 0.0), 1.0)


# Vote-geometry x tolerances (20pt column-parallel slop, 40pt partner
# distance @ 595pt width).
FURNITURE_PARTNER_DIST_RATIO = 40.0 / 595.0


def furniture_partner_dist(page_w: float) -> float:
    """Partner distance from live page width, in points."""
    return FURNITURE_PARTNER_DIST_RATIO * max(float(page_w or 0.0), 1.0)


VOTE_X_RATIO = 20.0 / 595.0


def vote_x(width: float) -> float:
    """Vote x-window from live page width, in points."""
    return VOTE_X_RATIO * max(float(width or 0.0), 1.0)


# -- segment: census column bands (Cornell geography, page-relative).
# Rail = band starting in the left sixth and ending before the first
# third; body candidates start left of one-third width. CHECK/MIXED
# constants stay absolute pending the document-specificity debate.
CENSUS_RAIL_X0_RATIO = 100.0 / 595.0


def census_rail_x0(page_w: float) -> float:
    """Census rail x0 from live page width, in points."""
    return CENSUS_RAIL_X0_RATIO * max(float(page_w or 0.0), 1.0)


CENSUS_RAIL_X1_RATIO = 170.0 / 595.0


def census_rail_x1(page_w: float) -> float:
    """Census rail x1 from live page width, in points."""
    return CENSUS_RAIL_X1_RATIO * max(float(page_w or 0.0), 1.0)


CENSUS_BODY_X_RATIO = 200.0 / 595.0


def census_body_x(page_w: float) -> float:
    """Census body x from live page width, in points."""
    return CENSUS_BODY_X_RATIO * max(float(page_w or 0.0), 1.0)


# Float-equality dust for size strictness tests (t.size > k.size + eps):
# float precision, not a page measurement — universal like the
# rasterization epsilon. Never relativize: a ratio would turn a dust
# guard into a 5% strictness gate and break script/base discrimination.
FLOAT_EQ_EPS_PT = 0.05

# -- segment: band/column merge steps (page-width relative).
# Divisors kept as measured (595 A4-width provenance on bands).
BAND_MERGE_GAP_RATIO = 40.0 / 595.0


def band_merge_gap(page_w: float) -> float:
    """Band-merge gap from live page width, in points."""
    return BAND_MERGE_GAP_RATIO * max(float(page_w or 0.0), 1.0)


BAND_PAD_RATIO = 60.0 / 595.0


def band_pad(page_w: float) -> float:
    """Band pad from live page width, in points."""
    return BAND_PAD_RATIO * max(float(page_w or 0.0), 1.0)


BAND_LONE_RATIO = 80.0 / 595.0


def band_lone(page_w: float) -> float:
    """Lone-band reach from live page width, in points."""
    return BAND_LONE_RATIO * max(float(page_w or 0.0), 1.0)


# Column-assign snap scales with the page, like column gaps.
COL_ASSIGN_SNAP_RATIO = 2.0 / 612.0


def col_assign_snap(page_w: float) -> float:
    """Column-assign snap from live page width, in points."""
    return COL_ASSIGN_SNAP_RATIO * max(float(page_w or 0.0), 1.0)


COL_ASSIGN_TOL_RATIO = 0.2


def col_assign_tol(snap: float) -> float:
    """Column-assign tolerance from the live snap, in points."""
    return COL_ASSIGN_TOL_RATIO * max(float(snap or 0.0), 0.1)


# Zone-containment pad scales with the page width, like column snap
# (same 2pt-at-Letter value, different gate: box-boundary tolerance).
ZONE_PAD_RATIO = 2.0 / 612.0


def zone_pad(page_w: float) -> float:
    """Zone pad from live page width, in points."""
    return ZONE_PAD_RATIO * max(float(page_w or 0.0), 1.0)


# -- paragraph join gates (multiples of the in-scope line-height unit;
# x-gaps about text flow anchor to the same ruler the codebase already
# uses for column snap). Tight-biased: missed wraps flag visibly,
# bad joins corrupt silently.
REJOIN_SPAN_LEFT_RATIO = 3.5


def rejoin_span_left(med_h: float) -> float:
    """Span-left bound from live line height, in points."""
    return REJOIN_SPAN_LEFT_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_SPAN_RIGHT_RATIO = 1.0


def rejoin_span_right(med_h: float) -> float:
    """Span-right bound from live line height, in points."""
    return REJOIN_SPAN_RIGHT_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_INDENT_RATIO = 2.0


def rejoin_indent(med_h: float) -> float:
    """Indent bound from live line height, in points."""
    return REJOIN_INDENT_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_SAMEX_RATIO = 0.5


def rejoin_samex(med_h: float) -> float:
    """Same-x bound from live line height, in points."""
    return REJOIN_SAMEX_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_GAP_CEIL_RATIO = 1.0


def rejoin_gap_ceil(med_h: float) -> float:
    """Gap ceiling from live line height, in points."""
    return REJOIN_GAP_CEIL_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_GAP_FLOOR_RATIO = 0.1


def rejoin_gap_floor(med_h: float) -> float:
    """Gap floor from live line height, in points."""
    return REJOIN_GAP_FLOOR_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_FONT_RATIO_MAX = 1.15
REJOIN_DAYLIGHT_RATIO = 2.0


def rejoin_daylight(med_h: float) -> float:
    """Daylight bound from live line height, in points."""
    return REJOIN_DAYLIGHT_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_MARGIN_RATIO = 4.0


def rejoin_margin(mu: float) -> float:
    """Margin bound from the live unit, in points."""
    return REJOIN_MARGIN_RATIO * max(float(mu or 0.0), 1.0)


REJOIN_MARGIN_TOP_RATIO = 45.0 / 842.0


def rejoin_margin_top(page_h: float) -> float:
    """Top margin bound from live page height, in points."""
    return REJOIN_MARGIN_TOP_RATIO * max(float(page_h or 0.0), 1.0)


REJOIN_LIST_X_RATIO = 3.5


def rejoin_list_x(med_h: float) -> float:
    """List x-compat bound from live line height, in points."""
    return REJOIN_LIST_X_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_LIST_LEFT_RATIO = 0.5


def rejoin_list_left(med_h: float) -> float:
    """List left-edge bound from live line height, in points."""
    return REJOIN_LIST_LEFT_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_HEAD_OUTDENT_RATIO = 0.75


def rejoin_head_outdent(med_h: float) -> float:
    """Head outdent bound from live line height, in points."""
    return REJOIN_HEAD_OUTDENT_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_HEAD_COMPAT_RATIO = 1.0


def rejoin_head_compat(med_h: float) -> float:
    """Head compat bound from live line height, in points."""
    return REJOIN_HEAD_COMPAT_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_CONTAIN_BACK_RATIO = 0.2


def rejoin_contain_back(h: float) -> float:
    """Containment back-slack from live height, in points."""
    return REJOIN_CONTAIN_BACK_RATIO * max(float(h or 0.0), 0.1)


REJOIN_CONTAIN_FWD_RATIO = 0.5


def rejoin_contain_fwd(h: float) -> float:
    """Containment fwd-slack from live height, in points."""
    return REJOIN_CONTAIN_FWD_RATIO * max(float(h or 0.0), 0.1)


REJOIN_FRAG_GAP_RATIO = 0.6


def rejoin_frag_gap(cmed: float) -> float:
    """Fragment gap ceiling from live height, in points."""
    return REJOIN_FRAG_GAP_RATIO * max(float(cmed or 0.0), 1.0)


REJOIN_SUFFIX_X_RATIO = 0.4


def rejoin_suffix_x(narrow: float) -> float:
    """Suffix x-reach from live width, in points."""
    return REJOIN_SUFFIX_X_RATIO * max(float(narrow or 0.0), 0.1)


REJOIN_INDENT_BUMP_RATIO = 0.2


def rejoin_indent_bump(med_h: float) -> float:
    """Indent-bump bound from live line height, in points."""
    return REJOIN_INDENT_BUMP_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_MIN_TEXT_LEN = 35
REJOIN_SIZE_DRIFT_FRAC = 0.10
REJOIN_INDENT_STEP_RATIO = 1.5


def rejoin_indent_step(med_h: float) -> float:
    """Indent-step bound from live line height, in points."""
    return REJOIN_INDENT_STEP_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_BREAK_GAP_RATIO = 1.5


def rejoin_break_gap(med_gap: float) -> float:
    """Break gap bound from live median gap, in points."""
    return REJOIN_BREAK_GAP_RATIO * max(float(med_gap or 0.0), 1.0)


REJOIN_BREAK_MED_RATIO = 0.6


def rejoin_break_med(med_h: float) -> float:
    """Break median bound from live line height, in points."""
    return REJOIN_BREAK_MED_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_STYLE_GAP_RATIO = 0.5


def rejoin_style_gap(med_h: float) -> float:
    """Style gap bound from live line height, in points."""
    return REJOIN_STYLE_GAP_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_HEADING_SIZE_RATIO = 1.2


def rejoin_heading_size(med: float) -> float:
    """Heading size bound from live median size, in points."""
    return REJOIN_HEADING_SIZE_RATIO * max(float(med or 0.0), 1.0)


REJOIN_HEADING_MAX_LEN = 100
REJOIN_STUB_MAX_LEN = 30

# -- line/arrow geometry. Sub-line slop anchors to the involved boxes
# (own height/width) or the in-scope line-height unit; sub-line
# precision epsilons stay small fractions of type, never points.
MERGE_X_RATIO = 1.0


def merge_x(h_min: float) -> float:
    """Merge x-gap from live height, in points."""
    return MERGE_X_RATIO * max(float(h_min or 0.0), 1.0)


MERGE_SPACE_RATIO = 0.1


def merge_space(h_min: float) -> float:
    """Merge space-gap floor from live height, in points."""
    return MERGE_SPACE_RATIO * max(float(h_min or 0.0), 1.0)


SEAM_MEET_GUTTER_RATIO = 0.3


def seam_meet_gutter(gutter: float) -> float:
    """Seam meet tolerance from the live gutter, in points."""
    return SEAM_MEET_GUTTER_RATIO * max(float(gutter or 0.0), 0.1)


SAMELINE_GUTTER_RATIO = 0.3


def sameline_gutter(gutter: float) -> float:
    """Sameline gutter share from the live gutter, in points."""
    return SAMELINE_GUTTER_RATIO * max(float(gutter or 0.0), 0.1)


ORPHAN_GAP_RATIO = 0.4


def orphan_gap(h_min: float) -> float:
    """Orphan gap ceiling from live height, in points."""
    return ORPHAN_GAP_RATIO * max(float(h_min or 0.0), 0.1)


PAIR_DAYLIGHT_RATIO = 0.2


def pair_daylight(h: float) -> float:
    """Pair daylight bound from live height, in points."""
    return PAIR_DAYLIGHT_RATIO * max(float(h or 0.0), 0.1)


PAIR_VOVL_RATIO = 0.1


def pair_vovl(gh: float) -> float:
    """Pair vertical overlap from live height, in points."""
    return PAIR_VOVL_RATIO * max(float(gh or 0.0), 0.1)


NEAR_PAD_RATIO = 1.5


def near_pad(med_h: float) -> float:
    """Near pad from live line height, in points."""
    return NEAR_PAD_RATIO * max(float(med_h or 0.0), 1.0)


SORT_X_TOL_RATIO = 0.2


def sort_x_tol(h_min: float) -> float:
    """Sort x tolerance from live height, in points."""
    return SORT_X_TOL_RATIO * max(float(h_min or 0.0), 0.1)


FIGURE_BAND_TOL_RATIO = 0.2


def figure_band_tol(med_h: float) -> float:
    """Figure band tolerance from live line height, in points."""
    return FIGURE_BAND_TOL_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_FIG_BRIDGE_RATIO = 1.0


def rejoin_fig_bridge(med_h: float) -> float:
    """Figure-bridge bound from live line height, in points."""
    return REJOIN_FIG_BRIDGE_RATIO * max(float(med_h or 0.0), 1.0)


REJOIN_SWAP_FLOOR_RATIO = 0.75


def rejoin_swap_floor(gu: float) -> float:
    """Swap floor from the live unit, in points."""
    return REJOIN_SWAP_FLOOR_RATIO * max(float(gu or 0.0), 1.0)


REJOIN_SWAP_TALL_RATIO = 2.0


def rejoin_swap_tall(gu: float) -> float:
    """Swap tall bound from the live unit, in points."""
    return REJOIN_SWAP_TALL_RATIO * max(float(gu or 0.0), 1.0)


# -- segment: furniture repeat matching (cross-page x-alignment).
# Page-relative where the page width is in scope; the cross-page
# finalize pass compares x across pages: page-width ruler via the first
# layout (all pages share the size in practice). 12pt at Letter width.
FURNITURE_REPEAT_X_RATIO = 12.0 / 612.0


def furniture_repeat_x(page_w: float) -> float:
    """Furniture repeat x-tol from live page width, in points."""
    return FURNITURE_REPEAT_X_RATIO * max(float(page_w or 0.0), 1.0)


FURNITURE_COL_RATIO = 0.15


def furniture_col(page_w: float) -> float:
    """Column threshold from live page width, in points."""
    return FURNITURE_COL_RATIO * max(float(page_w or 0.0), 1.0)


# -- segment: marker/text merge gate (same-band, touching x-ranges).
MARKER_MERGE_Y_RATIO = 0.6


def marker_merge_y(h_min: float) -> float:
    """Marker-merge y-overlap from live height, in points."""
    return MARKER_MERGE_Y_RATIO * max(float(h_min or 0.0), 0.1)


# Marker-text x-gap window: absolute pending a host-size ruler.
# FALSIFIED 2026-11-23: scaling by the fragments' own h_min breaks real
# merges ('10'+'m' at h=6.3, gap 3.85; 's'+'.' shards) — gaps between
# small fragments carry word spaces laid out at body size, not fragment
# size. The correct ruler is the host line's body size, which is not in
# scope here; until then the absolute window stays.
MARKER_MERGE_X_MIN_PT = -1.0
MARKER_MERGE_X_MAX_PT = 4.0
# -- segment: vector rule extraction (own-shape ratios; panel veto scales
# with the page dimension along the thickness axis, stroke tolerance
# scales with the nominal stroke itself).
# Filled panels read large against the page; rules are hairlines.
# Letter-equivalent: 1.5pt against 792pt height / 612pt width.
PANEL_MIN_WEIGHT_H_RATIO = 1.5 / 792.0


def panel_min_weight_h(page_h: float) -> float:
    """Panel min weight from live page height, in points."""
    return PANEL_MIN_WEIGHT_H_RATIO * max(float(page_h or 0.0), 1.0)


PANEL_MIN_WEIGHT_W_RATIO = 1.5 / 612.0


def panel_min_weight_w(page_w: float) -> float:
    """Panel min weight from live page width, in points."""
    return PANEL_MIN_WEIGHT_W_RATIO * max(float(page_w or 0.0), 1.0)


RULE_MIN_LEN_RATIO = 3.0 / 612.0


def rule_min_len(page_w: float) -> float:
    """Rule min length from live page width, in points."""
    return RULE_MIN_LEN_RATIO * max(float(page_w or 0.0), 1.0)


RULE_CROSS_EDGE_RATIO = 0.2


def rule_cross_edge(cw: float) -> float:
    """Rule cross edge share from live width, in points."""
    return RULE_CROSS_EDGE_RATIO * max(float(cw or 0.0), 0.1)


STITCH_TOL_RATIO = 2.0


def stitch_tol(th: float) -> float:
    """Stitch tolerance from live thickness, in points."""
    return STITCH_TOL_RATIO * max(float(th or 0.0), 0.1)


VERTICAL_RUN_TALL_RATIO = 3.0


def vertical_run_tall(w: float) -> float:
    """Vertical-run tall gate from live width, in points."""
    return VERTICAL_RUN_TALL_RATIO * max(float(w or 0.0), 0.1)


VERTICAL_RUN_ASPECT_RATIO = 2.0


def vertical_run_aspect(w: float) -> float:
    """Vertical-run aspect gate from live width, in points."""
    return VERTICAL_RUN_ASPECT_RATIO * max(float(w or 0.0), 0.1)


# -- segment: cancellation-stroke geometry (own-shape + line-height).
CANCEL_STEEP_RATIO = 0.5


def cancel_steep(dx: float) -> float:
    """Cancellation steepness floor from live run, in points."""
    return CANCEL_STEEP_RATIO * max(float(dx or 0.0), 0.1)


CANCEL_LEN_MIN_RATIO = 0.3


def cancel_len_min(med_h: float) -> float:
    """Cancellation length floor from live height, in points."""
    return CANCEL_LEN_MIN_RATIO * max(float(med_h or 0.0), 0.1)


CANCEL_LEN_MAX_RATIO = 4.0


def cancel_len_max(med_h: float) -> float:
    """Cancellation length ceiling from live height, in points."""
    return CANCEL_LEN_MAX_RATIO * max(float(med_h or 0.0), 0.1)


# -- segment: text-decoration rules (all span-size relative now).
# Weight floor folds into the fraction (0.5pt at 12pt type): verified
# flag-identical corpus-wide (12 sub-threshold disagreements at 4-5pt
# spans, none surviving the overlap/touch/zone chain).
# Rule-to-ink touch pad, in units of the span's own size (same ruler as
# every neighboring gate here): 1pt at 12pt type. The rule must
# essentially touch the span edge; reach beyond touch stays relative.
DECORATION_GAP_RATIO = 1.0 / 12.0


def decoration_gap_tol(size: float) -> float:
    """Rule-to-ink touch pad from live span size, in points."""
    return DECORATION_GAP_RATIO * max(float(size or 0.0), 1.0)


DECORATION_UNDER_RATIO = 0.6


def decoration_under(size: float) -> float:
    """Underline reach below baseline from live size, in points."""
    return DECORATION_UNDER_RATIO * max(float(size or 0.0), 0.1)


DECORATION_TIGHT_RATIO = 0.45


def decoration_tight(size: float) -> float:
    """Tight underline depth from live size, in points."""
    return DECORATION_TIGHT_RATIO * max(float(size or 0.0), 0.1)


DECORATION_OVER_RATIO = 0.6


def decoration_over(h: float) -> float:
    """Overline/strike reach from live height, in points."""
    return DECORATION_OVER_RATIO * max(float(h or 0.0), 0.1)


DECORATION_WEIGHT_RATIO = 0.15


def decoration_weight(size: float) -> float:
    """Decoration weight cap from live size, in points."""
    return DECORATION_WEIGHT_RATIO * max(float(size or 0.0), 1.0)


DECORATION_WEIGHT_FLOOR_RATIO = 0.5 / 12.0


def decoration_weight_floor(size: float) -> float:
    """Weight floor from live size, in points."""
    return DECORATION_WEIGHT_FLOOR_RATIO * max(float(size or 0.0), 1.0)


DECORATION_OVERLAP_RATIO = 0.5


def decoration_overlap(w: float) -> float:
    """Overlap floor from live width, in points."""
    return DECORATION_OVERLAP_RATIO * max(float(w or 0.0), 0.1)


STRIKE_CENTER_RATIO = 0.1


def strike_center(size: float) -> float:
    """Underline center band from live size, in points."""
    return STRIKE_CENTER_RATIO * max(float(size or 0.0), 0.1)


STRIKE_MID_RATIO = 0.45


def strike_mid(size: float) -> float:
    """Underline mid band from live size, in points."""
    return STRIKE_MID_RATIO * max(float(size or 0.0), 0.1)


STRIKE_BAND_RATIO = 0.22


def strike_band(h: float) -> float:
    """Strikethrough band from live height, in points."""
    return STRIKE_BAND_RATIO * max(float(h or 0.0), 0.1)


STRIKE_OVERLAP_RATIO = 0.4


def strike_overlap(w: float) -> float:
    """Strike overlap floor from live width, in points."""
    return STRIKE_OVERLAP_RATIO * max(float(w or 0.0), 0.1)


# -- segment: grid-row grouping (page line-height unit).
SEG_ROW_VGAP_MAX_RATIO = 1.0


def seg_row_vgap_max(med_h: float) -> float:
    """Segment row-group v-gap ceiling from live height, in points.
    Distinct from grid_row_vgap_max (1.5): tighter grouping window."""
    return SEG_ROW_VGAP_MAX_RATIO * max(float(med_h or 0.0), 1.0)


ROW_JOIN_GAP_RATIO = 2.0


def row_join_gap(mh: float) -> float:
    """Row-join gap ceiling from live height, in points."""
    return ROW_JOIN_GAP_RATIO * max(float(mh or 0.0), 1.0)


BLOCK_GAP_CLAMP_RATIO = 2.0


def block_gap_clamp(med_h: float) -> float:
    """Block-gap clamp from live line height, in points."""
    return BLOCK_GAP_CLAMP_RATIO * max(float(med_h or 0.0), 1.0)


# -- segment: calibration + misc gates.
# Body-size drift is a relative size comparison (scale-free ratio),
# like merge drift and script-best gap — no page input exists. Stays.
BODY_SIZE_DRIFT_FRAC = 0.10
TABLE_PAD_RATIO = 0.04


def table_pad(h: float) -> float:
    """Table pad from live height, in points."""
    return TABLE_PAD_RATIO * max(float(h or 0.0), 1.0)


def table_local_pad(
    width: float,
    height: float,
    *,
    stroke: float = 0.0,
    cell: float = 0.0,
    fallback: float = 0.0,
) -> float:
    """Return a table tolerance from measurements in the table's own region.

    Stroke and cell measurements take precedence.  The local region scale is
    only a bounded fallback, so small tables do not inherit a page-sized pad.
    ``fallback`` is retained for providers that expose no local geometry.
    """
    values = [
        value
        for value in (
            abs(float(stroke or 0.0)) * 2.0,
            abs(float(cell or 0.0)) * 0.08,
        )
        if value > 0
    ]
    try:
        local = min(abs(float(width)), abs(float(height))) * 0.01
    except (TypeError, ValueError):
        local = 0.0
    if local > 0:
        values.append(local)
    try:
        supplied = abs(float(fallback or 0.0))
    except (TypeError, ValueError):
        supplied = 0.0
    if supplied > 0:
        values.append(supplied)
    return max(0.5, min(values)) if values else 0.5


FIGURE_PAD_RATIO = 0.018


def figure_pad(h: float) -> float:
    """Figure pad from live height, in points."""
    return FIGURE_PAD_RATIO * max(float(h or 0.0), 1.0)


PROFILE_MIN_GAPS = 4
BREAK_NATIVE_RATIO = 0.67


def break_native(break_override: float) -> float:
    """Break native bound from the live override, in points."""
    return BREAK_NATIVE_RATIO * max(float(break_override or 0.0), 1.0)


BREAK_MIN_RATIO = 1.0


def break_min(med_h: float) -> float:
    """Break minimum from live line height, in points."""
    return BREAK_MIN_RATIO * max(float(med_h or 0.0), 1.0)


HEAD_SCAN_WINDOW_CHARS = 10
SCRIPT_SIZE_RATIO = 0.8


def script_size_floor(med_size: float) -> float:
    """Small-type floor from the page median size, in points."""
    return SCRIPT_SIZE_RATIO * max(float(med_size or 0.0), 1.0)


MERGE_OVERLAP_RATIO = 0.5


def merge_overlap(h_min: float) -> float:
    """Merge y-overlap floor from live height, in points."""
    return MERGE_OVERLAP_RATIO * max(float(h_min or 0.0), 0.1)


# -- segment: merge/size/shape misc gates.
INDENT_NOISE_RATIO = 0.1


def indent_noise(med: float) -> float:
    """Indent noise floor from live size, in points."""
    return INDENT_NOISE_RATIO * max(float(med or 0.0), 1.0)


INDENT_SUBORD_RATIO = 0.7


def indent_subord(step: float) -> float:
    """Subordinate indent from live step, in points."""
    return INDENT_SUBORD_RATIO * max(float(step or 0.0), 0.1)


# -- segment: art-box filters (page fractions; containment slop is a
# 1pt raster tolerance, absolute pending debate).
ART_MIN_W_RATIO = 0.04


def art_min_w(page_w: float) -> float:
    """Art min width from live page width, in points."""
    return ART_MIN_W_RATIO * max(float(page_w or 0.0), 1.0)


ART_MIN_H_RATIO = 0.025


def art_min_h(page_h: float) -> float:
    """Art min height from live page height, in points."""
    return ART_MIN_H_RATIO * max(float(page_h or 0.0), 1.0)


ART_MAX_SPAN_RATIO = 0.95


def art_max_span(d: float) -> float:
    """Art max span from live page dim, in points."""
    return ART_MAX_SPAN_RATIO * max(float(d or 0.0), 1.0)


# Box-containment slop, per axis (x against page width, y against page
# height — the DETECT_MERGE per-axis precedent): 1pt at Letter.
ART_CONTAIN_RATIO = 1.0 / 612.0


def art_contain(d: float) -> float:
    """Art containment slop from live page dim, in points."""
    return ART_CONTAIN_RATIO * max(float(d or 0.0), 1.0)


ART_OUTLIER_RATIO = 5.0


def art_outlier(med: float) -> float:
    """Art outlier bound from live median area, in points^2."""
    return ART_OUTLIER_RATIO * max(float(med or 0.0), 0.1)


ART_REGION_OVERLAP_RATIO = 0.5
# -- segment: table/matrix verification + rowonly grouping (ratified:
# coverage is a fraction, MIN_LINES a count — no page input exists).
TABLE_COVERAGE_MIN_FRAC = 0.25
TABLE_MIN_LINES = 2
ROWONLY_PAD_RATIO = 0.5


def rowonly_pad(med_h: float) -> float:
    """Row-only pad from live line height, in points."""
    return ROWONLY_PAD_RATIO * max(float(med_h or 0.0), 0.1)


RHYTHM_MAX_RATIO = 4.0
MATRIXED_FURNITURE_TOP_ROWS = 3
MATRIXED_OVERLAP_RATIO = 0.3


def matrixed_overlap(w: float) -> float:
    """Matrixed overlap floor from live width, in points."""
    return MATRIXED_OVERLAP_RATIO * max(float(w or 0.0), 0.1)


# -- shared: bare-count quorums (at least N discrete items).
QUORUM_MIN_COUNT = 3
PAIR_MIN_COUNT = 2
# -- shared: short-text caps (character counts, scale-free).
FRAG_TEXT_MAX_LEN = 8
FRAG_HEAD_MAX_LEN = 8
NEAR_DOWN_RATIO = 2.0


def near_down(pad: float) -> float:
    """Near-below reach from the live pad, in points."""
    return NEAR_DOWN_RATIO * max(float(pad or 0.0), 0.1)


FRAC_BASE_MAX_LEN = 6
TINY_SHARD_MAX_LEN = 2
WORD_REMAINDER_MAX_LEN = 4
SENTENCE_MIN_WORDS = 3
WORD_MIN_LEN = 3
DEBRIS_MAX_LEN = 120
DEBRIS_OPERATOR_MAX_LEN = 40
HEAD_SINGLE_MAX_LEN = 15

# -- shared: role confidence (explicit judgment, reviewed with checks).
CENTERED_WIDTH_RATIO = 0.5


def centered_width(span: float) -> float:
    """Centered width cap from live span, in points."""
    return CENTERED_WIDTH_RATIO * max(float(span or 0.0), 1.0)


CLUSTER_X_PROX_RATIO = 0.5


def cluster_x_prox(med_h: float) -> float:
    """Cluster x-proximity from live line height, in points."""
    return CLUSTER_X_PROX_RATIO * max(float(med_h or 0.0), 1.0)


CONT_GAP_RATIO = 1.5


def cont_gap(med_h: float) -> float:
    """Continuation gap ceiling from live line height, in points."""
    return CONT_GAP_RATIO * max(float(med_h or 0.0), 1.0)


FRAG_SHIFT_RATIO = 0.1


def frag_shift(hmed: float) -> float:
    """Frag shift bound from live height, in points."""
    return FRAG_SHIFT_RATIO * max(float(hmed or 0.0), 1.0)


FRAG_SMALL_RATIO = 0.9


def frag_small(hmed: float) -> float:
    """Frag small-size ceiling from live height, in points."""
    return FRAG_SMALL_RATIO * max(float(hmed or 0.0), 1.0)


FRAG_XOVERLAP_RATIO = 0.5


def frag_xoverlap(narrow: float) -> float:
    """Frag x-overlap floor from live narrow width, in points."""
    return FRAG_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


FRAG_HOST_GAP_RATIO = 1.0


def frag_host_gap(cmed: float) -> float:
    """Frag-host gap ceiling from live height, in points."""
    return FRAG_HOST_GAP_RATIO * max(float(cmed or 0.0), 1.0)


# Word-gap test between a fragment and its host line, in units of the
# fragment line's own median size (">1pt" at body type).
FRAG_HOST_XGAP_RATIO = 1.0 / 12.0


def frag_host_xgap(fmed: float) -> float:
    """Frag-host x-gap from live median size, in points."""
    return FRAG_HOST_XGAP_RATIO * max(float(fmed or 0.0), 1.0)


ROLE_CONF_UNRESOLVED = 0.6
ROLE_CONF_MID = 0.7
ROLE_CONF_HIGH = 0.8
# -- resolve: label/figure attach + dedupe gates.
LABEL_TOP_ZONE_RATIO = 80.0 / 842.0


def label_top_zone(page_h: float) -> float:
    """Label top zone from live page height, in points."""
    return LABEL_TOP_ZONE_RATIO * max(float(page_h or 0.0), 1.0)


LABEL_DEEP_COVER_FRAC = 0.8
LABEL_DEEP_MIN_LEN = 10
LABEL_NEAR_MIN_COVER = 0.5
LABEL_NEAR_MAX_LEN = 25
LABEL_SUBSUME_MAX_ADD = 10
LABEL_NUMERIC_MAX_LEN = 12
# Plot-size floor, per axis against the layout dims: 100pt at Letter.
PLOT_MIN_SIDE_X_RATIO = 100.0 / 612.0


def plot_min_side_x(page_w: float) -> float:
    """Plot min side from live page width, in points."""
    return PLOT_MIN_SIDE_X_RATIO * max(float(page_w or 0.0), 1.0)


PLOT_MIN_SIDE_Y_RATIO = 100.0 / 792.0


def plot_min_side_y(page_h: float) -> float:
    """Plot min side from live page height, in points."""
    return PLOT_MIN_SIDE_Y_RATIO * max(float(page_h or 0.0), 1.0)


RAIL_DENSE_MAX_LINES = 12
MARGIN_NOTE_MAX_LEN = 40
MARGIN_NOTE_MIN_LEN = 30
MARGIN_BODY_QUARTILE = 4
# Line-vs-cell cover is a normalized overlap ratio — scale-free, stays.
TABLE_LINE_COVER_FRAC = 0.9
FORMULA_LINE_MAX_LEN = 15

# -- resolve: math-row runs + band tests (line-height multiples).
# (Row-run x-gap now unified with GRID_ROW_GUTTER_FRAC — same gate,
# same value; the pending-debate absolute is gone.)
MATH_BAND_OVERLAP_RATIO = 0.5


def math_band_overlap(h: float) -> float:
    """Math band overlap from live height, in points."""
    return MATH_BAND_OVERLAP_RATIO * max(float(h or 0.0), 0.1)


MATH_STACK_XOVERLAP_RATIO = 0.5


def math_stack_xoverlap(narrow: float) -> float:
    """Math x-overlap floor from live narrow width, in points."""
    return MATH_STACK_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


MATH_STACK_GAP_RATIO = 0.6


def math_stack_gap(med_h: float) -> float:
    """Math stack gap from live line height, in points."""
    return MATH_STACK_GAP_RATIO * max(float(med_h or 0.0), 1.0)


MATH_OP_GAP_RATIO = 2.0


def math_op_gap(med_h: float) -> float:
    """Math op gap from live line height, in points."""
    return MATH_OP_GAP_RATIO * max(float(med_h or 0.0), 1.0)


MATH_ROW_BAND_RATIO = 1.0


def math_row_band(med_h: float) -> float:
    """Math row band from live line height, in points."""
    return MATH_ROW_BAND_RATIO * max(float(med_h or 0.0), 1.0)


EQUATION_BAND_MIN_LINES = 3
FIXPOINT_MAX_ITERS = 6
# Insertion-sort x0 ties, in units of the incoming span's own size:
# sub-point jitter never reorders, real offsets always do.
SPAN_ORDER_RATIO = 0.5 / 12.0


def span_order_tol(size: float) -> float:
    """Span-order tie tolerance from live size, in points."""
    return SPAN_ORDER_RATIO * max(float(size or 0.0), 1.0)


HEAD_PITCH_RATIO = 1.0


def head_pitch(med_h: float) -> float:
    """Head pitch bound from live line height, in points."""
    return HEAD_PITCH_RATIO * max(float(med_h or 0.0), 1.0)


HEADER_WIDE_LINE_RATIO = 2.5


def header_wide_line(med_h: float) -> float:
    """Wide-line bound from live line height, in points."""
    return HEADER_WIDE_LINE_RATIO * max(float(med_h or 0.0), 1.0)


WIDE_LINE_RATIO = 2.0


def wide_line(med_h: float) -> float:
    """Wide-line bound from live line height, in points."""
    return WIDE_LINE_RATIO * max(float(med_h or 0.0), 1.0)


LABEL_TINY_MAX_LEN = 6
LABEL_INIT_BEST = 0.6
TICK_LABEL_MAX_LEN = 10
MARGIN_BAND_RATIO = 0.06
# Furniture art: a margin-zone figure is chrome only when glyph-scale
# (furniture type runs smaller than the body median; the box analog
# allows bearings) or full-bleed (banner/rules span the measure).
# Height multiple of the page's own median line height — no points.
FURNITURE_ART_H_RATIO = 1.5
# Art row/stack assembly: same-band shards join across gutters this
# wide; stacked parts join across gaps this tall with major x-overlap.
# Multiples of the page's own median line height — never points.
ART_ROW_GUTTER_RATIO = 2.0
ART_STACK_GAP_RATIO = 1.5
ART_STACK_XOVERLAP_RATIO = 0.5


def margin_band(page_h: float) -> float:
    """Margin band from live page height, in points."""
    return MARGIN_BAND_RATIO * max(float(page_h or 0.0), 1.0)


REJOIN_SWAP_SHARE_RATIO = 0.4


def rejoin_swap_share(h: float) -> float:
    """Swap share floor from live height, in points."""
    return REJOIN_SWAP_SHARE_RATIO * max(float(h or 0.0), 1.0)


STUB_FIG_SLACK_RATIO = 0.5


def stub_fig_slack(sh: float) -> float:
    """Stub-figure slack from live height, in points."""
    return STUB_FIG_SLACK_RATIO * max(float(sh or 0.0), 0.1)


FILL_SHORT_RATIO = 0.7


def fill_short(band_w: float) -> float:
    """Fill-short cap from live band width, in points."""
    return FILL_SHORT_RATIO * max(float(band_w or 0.0), 1.0)


REJOIN_WRAP_GAP_MIN_RATIO = -1.5


def rejoin_wrap_gap_min(med_h: float) -> float:
    """Wrap gap floor from live line height, in points (may be negative)."""
    return REJOIN_WRAP_GAP_MIN_RATIO * max(float(med_h or 0.0), 1.0)


WRAP_XOVERLAP_RATIO = 0.5


def wrap_xoverlap(narrow: float) -> float:
    """Wrap x-overlap from live narrow width, in points."""
    return WRAP_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


TOUCHES_GAP_RATIO = 0.5


def touches_gap(med_h: float) -> float:
    """Touches gap from live line height, in points."""
    return TOUCHES_GAP_RATIO * max(float(med_h or 0.0), 1.0)


ART_OVERLAP_RATIO = 0.3
# Prose-vs-script size floor, in units of the line's own body size:
# 0.5pt at 12pt type. A span smaller than body by this fraction reads
# as script ink, not prose.
DOM_SIZE_NOISE_RATIO = 0.5 / 12.0


def dom_size_floor(body: float) -> float:
    """Prose-vs-script size floor: body minus the noise ratio, in points."""
    return max(float(body or 0.0), 1.0) * (1.0 - DOM_SIZE_NOISE_RATIO)


FRAG_OVERLAP_RATIO = 0.5


def frag_overlap(h: float) -> float:
    """Frag overlap floor from live height, in points."""
    return FRAG_OVERLAP_RATIO * max(float(h or 0.0), 0.1)


# -- emit: row + stacked-fraction geometry (unit/box-relative; the
# small absolutes stay absolute pending debate — stacked micro-ink
# doesn't scale with type the way body text does).
PEER_SHARE_RATIO = 0.4


def peer_share(h: float) -> float:
    """Peer share from live height, in points."""
    return PEER_SHARE_RATIO * max(float(h or 0.0), 0.1)


ART_ROW_OVERLAP_RATIO = 0.5


def art_row_overlap(narrow: float) -> float:
    """Art row overlap from live narrow width, in points."""
    return ART_ROW_OVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


ARROW_GAP_FLOOR_RATIO = -0.2


def arrow_gap_floor(nh: float) -> float:
    """Arrow row-gap floor from live height, in points (may be negative)."""
    return ARROW_GAP_FLOOR_RATIO * max(float(nh or 0.0), 0.1)


ARROW_ROW_GAP_RATIO = 1.5


def arrow_row_gap(nh: float) -> float:
    """Arrow row-gap ceiling from live height, in points."""
    return ARROW_ROW_GAP_RATIO * max(float(nh or 0.0), 0.1)


# Measurable baseline shift, in units of the span's own size:
# 0.05pt at 12pt type. Below this a span reads unshifted.
SCRIPT_SHIFT_MIN_RATIO = 0.05 / 12.0


def script_shift_tol(size: float) -> float:
    """Shift floor from the span's own size, in points."""
    return SCRIPT_SHIFT_MIN_RATIO * max(float(size or 0.0), 1.0)


FUSED_SIZE_DRIFT_RATIO = 0.05


def fused_size_drift(size: float) -> float:
    """Fused size-drift cap from live size, in points."""
    return FUSED_SIZE_DRIFT_RATIO * max(float(size or 0.0), 1.0)


# Token fusion alignment mirrors the size gate: same fraction of the
# run's own size (1pt at 12pt type).
TOKEN_ALIGN_RATIO = 1.0 / 12.0


def token_align_tol(size: float) -> float:
    """Fusion/binding touch tolerance from live type size, in points."""
    return TOKEN_ALIGN_RATIO * max(float(size or 0.0), 1.0)


SMALL_SIZE_RATIO = 0.8


def small_size(ref: float) -> float:
    """Small-size ceiling from live reference size, in points."""
    return SMALL_SIZE_RATIO * max(float(ref or 0.0), 1.0)


WALK_CENTER_STRICT_RATIO = 0.15


def walk_center_strict(h: float) -> float:
    """Walk center strictness from live height, in points."""
    return WALK_CENTER_STRICT_RATIO * max(float(h or 0.0), 0.1)


STACK_HALF_XOVERLAP_RATIO = 0.5


def stack_half_xoverlap(narrow: float) -> float:
    """Half x-overlap floor from live narrow width, in points."""
    return STACK_HALF_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


STACK_HALF_GAP_RATIO = 1.0


def stack_half_gap(tall: float) -> float:
    """Half gap ceiling from live tall height, in points."""
    return STACK_HALF_GAP_RATIO * max(float(tall or 0.0), 0.1)


STACK_PAIR_GAP_MIN_RATIO = -0.5


def stack_pair_gap_min(tall: float) -> float:
    """Pair gap floor from live height, in points (may be negative)."""
    return STACK_PAIR_GAP_MIN_RATIO * max(float(tall or 0.0), 0.1)


STACK_PAIR_GAP_MAX_RATIO = 1.0


def stack_pair_gap_max(tall: float) -> float:
    """Pair gap ceiling from live height, in points."""
    return STACK_PAIR_GAP_MAX_RATIO * max(float(tall or 0.0), 0.1)


# X-alignment of a stacked numerator over its denominator (single glyphs):
# scales with the glyphs' own size, like token alignment.
STACK_NUM_X_RATIO = 1.5 / 12.0


def stack_num_x_tol(med_size: float) -> float:
    """Stacked-numerator x-alignment bound from live size, in points."""
    return STACK_NUM_X_RATIO * max(float(med_size or 0.0), 1.0)


# Numerator-may-rise-above-denominator bound, in line heights.
STACK_ABOVE_RATIO = 3.0 / 12.0


def stack_above_tol(med_h: float) -> float:
    """Numerator rise bound from live line height, in points."""
    return STACK_ABOVE_RATIO * max(float(med_h or 0.0), 1.0)


# Script-to-base gap ceiling, computed from the base glyph's own
# measured size: the 0.5 ratio is the corpus measurement (max 0.443
# across 253 binds on both books, headroom without reaching neighbors;
# replaces a flat 4.0pt that broke small-type binds). The size argument
# is live page ink, never a stored number — the profile holds the logic,
# the page supplies the scale.
SCRIPT_GAP_RATIO = 0.5


def script_gap_ceiling(base_size: float) -> float:
    """Largest x-gap that still binds a script to its base, in points."""
    return SCRIPT_GAP_RATIO * max(float(base_size or 0.0), 1.0)


STACK_VOVL_RATIO = 0.3


def stack_vovl(short: float) -> float:
    """Vertical-overlap ceiling from live short side, in points."""
    return STACK_VOVL_RATIO * max(float(short or 0.0), 0.1)


STACK_XOVERLAP_RATIO = 0.5


def stack_xoverlap(narrow: float) -> float:
    """X-overlap floor from live narrow width, in points."""
    return STACK_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


# Stacked-halves center alignment, in row-median sizes.
STACK_CENTER_RATIO = 3.0 / 12.0


def stack_center_tol(ref: float) -> float:
    """Stacked-halves center bound from live row size, in points."""
    return STACK_CENTER_RATIO * max(float(ref or 0.0), 1.0)


CENTER_ALIGN_RATIO = 0.8


def center_align(h: float) -> float:
    """Center-alignment tolerance from live height, in points."""
    return CENTER_ALIGN_RATIO * max(float(h or 0.0), 0.1)


# Radical bar touch + reach, and radicand run gap: ratios of the
# root glyph's own height (the scale both paths already use nearby).
RADICAL_OVERBAR_RATIO = 1.0 / 12.0


def radical_overbar_tol(root_h: float) -> float:
    """Radical bar touch/reach from live root height, in points."""
    return RADICAL_OVERBAR_RATIO * max(float(root_h or 0.0), 0.1)


RADICAL_RUN_GAP_RATIO = 4.0 / 12.0


def radical_run_gap(root_h: float) -> float:
    """Radicand run gap from live root height, in points."""
    return RADICAL_RUN_GAP_RATIO * max(float(root_h or 0.0), 0.1)


RADICAL_OVERBAR_GAP_RATIO = 1.5


def radical_overbar_gap(root_h: float) -> float:
    """Radical overbar gap from live root height, in points."""
    return RADICAL_OVERBAR_GAP_RATIO * max(float(root_h or 0.0), 0.1)


# Script-geometry ratios: displacement down/up from the base edge,
# x-overlap to own the base, overhang past the script edge, and the
# cluster-gap ceiling — all in units of the live base/script heights.
SCRIPT_OVERHANG_RATIO = 0.5


def script_overhang_tol(w: float) -> float:
    """Overhang veto from live width, in points."""
    return SCRIPT_OVERHANG_RATIO * max(float(w or 0.0), 0.1)


SCRIPT_XOVERLAP_RATIO = 0.5


def script_xoverlap_tol(w: float) -> float:
    """X-overlap floor from live width, in points."""
    return SCRIPT_XOVERLAP_RATIO * max(float(w or 0.0), 0.1)


SCRIPT_DISPLACE_RATIO = 0.5


def script_displace_tol(base_h: float) -> float:
    """Baseline displacement floor from live base height, in points."""
    return SCRIPT_DISPLACE_RATIO * max(float(base_h or 0.0), 0.1)


SCRIPT_CLUSTER_GAP_RATIO = 1.0


def script_cluster_gap(th: float) -> float:
    """Cluster-gap ceiling from live thickness, in points."""
    return SCRIPT_CLUSTER_GAP_RATIO * max(float(th or 0.0), 0.1)


BAR_SIDE_GAP_RATIO = 0.6


def bar_side_gap(h: float) -> float:
    """Bar side gap from live height, in points."""
    return BAR_SIDE_GAP_RATIO * max(float(h or 0.0), 0.1)


BAR_CENTER_GAP_RATIO = 1.0


def bar_center_gap(h: float) -> float:
    """Bar center gap from live height, in points."""
    return BAR_CENTER_GAP_RATIO * max(float(h or 0.0), 0.1)


SLASH_HALF_MAX_LEN = 3
# Fraction-blocker x-overlap floor: near-touch (negative = small gap
# allowed) counts as blocking, scaled to type like the touch tolerance.
SLASH_BLOCKER_XOVERLAP_RATIO = -2.0 / 12.0


def slash_blocker_tol(ref: float) -> float:
    """Blocker overlap floor from live row size, in points (may be negative)."""
    return SLASH_BLOCKER_XOVERLAP_RATIO * max(float(ref or 0.0), 1.0)


MATH_NONBODY_RATIO = 0.85


def math_nonbody(dom: float) -> float:
    """Nonbody size ceiling from live dominant size, in points."""
    return MATH_NONBODY_RATIO * max(float(dom or 0.0), 1.0)


MATH_SHIFT_RATIO = 0.12


def math_shift(dom: float) -> float:
    """Math shift floor from live dominant size, in points."""
    return MATH_SHIFT_RATIO * max(float(dom or 0.0), 1.0)


DET_CONF_HIGH = 0.7
DET_CONF_MID = 0.6
DET_CONF_LOW = 0.55
SUFFIX_GAP_RATIO = 1.0


def suffix_gap(cmed: float) -> float:
    """Suffix gap ceiling from live height, in points."""
    return SUFFIX_GAP_RATIO * max(float(cmed or 0.0), 1.0)


SUFFIX_GAP_FLOOR_RATIO = -0.5


def suffix_gap_floor(med_h: float) -> float:
    """Suffix gap floor from live height, in points."""
    return SUFFIX_GAP_FLOOR_RATIO * max(float(med_h or 0.0), 0.1)


# Suffix-denominator vertical slack, in column-median line height
# (same scale as the gap gate below): 1pt at 12pt leading.
SUFFIX_DENOM_SLACK_RATIO = 1.0 / 12.0


def suffix_denom_slack(cmed: float) -> float:
    """Suffix-denominator slack from live height, in points."""
    return SUFFIX_DENOM_SLACK_RATIO * max(float(cmed or 0.0), 1.0)


MATH_SHARD_BAND_RATIO = 0.3


def math_shard_band(h: float) -> float:
    """Shard band share from live height, in points."""
    return MATH_SHARD_BAND_RATIO * max(float(h or 0.0), 0.1)


# Subscript-shard x-reach, in units of the smaller line height
# (same scale as the band gate two lines above): 12pt / -2pt at 12pt type.
# Subscript-shard x-reach, in units of the smaller line height
# (same scale as the band gate two lines above): 12pt / -2pt at 12pt type.
SUBSCRIPT_X_MAX_RATIO = 1.0


def subscript_x_max(h: float) -> float:
    """Subscript-shard x-reach from live height, in points."""
    return SUBSCRIPT_X_MAX_RATIO * max(float(h or 0.0), 0.1)


SUBSCRIPT_X_MIN_RATIO = -2.0 / 12.0


def subscript_x_min(h: float) -> float:
    """Subscript-shard x floor from live height, in points."""
    return SUBSCRIPT_X_MIN_RATIO * max(float(h or 0.0), 0.1)


# Blocker x-overlap veto, in row-median size units like the small-size
# gate above: -2pt at 12pt type.
SUBSCRIPT_PAIR_XOVERLAP_RATIO = -2.0 / 12.0


def subscript_pair_xoverlap(ref: float) -> float:
    """Subscript-pair veto from live size, in points."""
    return SUBSCRIPT_PAIR_XOVERLAP_RATIO * max(float(ref or 0.0), 0.1)


# Ruled-rect merge halo, per axis: cells sharing borders merge even
# with hairline gaps. 2pt at Letter size, scaled per page dimension.
DETECT_MERGE_RATIO = 2.0 / 612.0


def detect_merge_tol(d: float) -> float:
    """Ruled-rect merge halo from live page dim, in points."""
    return DETECT_MERGE_RATIO * max(float(d or 0.0), 1.0)


# Grid cover is an area ratio and role confidence a belief — both
# scale-free, stay as-is.
TABLE_GRID_MIN_COVER = 0.3
TABLE_ROLE_CONF = 0.85
DETECT_PANEL_MIN_H_RATIO = 0.025


def detect_panel_min_h(page_h: float) -> float:
    """Panel min height from live page height, in points."""
    return DETECT_PANEL_MIN_H_RATIO * max(float(page_h or 0.0), 1.0)


# Textless-figure area floor, as a fraction of page area (40x40pt at
# Letter size): filters diagram specks, keeps real panels.
FIGURE_PANEL_MIN_AREA_FRAC = 1600.0 / (612.0 * 792.0)
# Figure overlap is a normalized area ratio — scale-free, stays.
FIGURE_OVERLAP_FRAC = 0.3
STACKED_PAIR_XOVERLAP_RATIO = 0.5


def stacked_pair_xoverlap(narrow: float) -> float:
    """Stacked-pair x-overlap from live narrow width, in points."""
    return STACKED_PAIR_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


STACKED_PAIR_GAP_RATIO = 1.0


def stacked_pair_gap(tall: float) -> float:
    """Stacked-pair gap ceiling from live height, in points."""
    return STACKED_PAIR_GAP_RATIO * max(float(tall or 0.0), 0.1)


STACKED_FULLSIZE_RATIO = 0.7


def stacked_fullsize(med_size: float) -> float:
    """Fullsize floor from live median size, in points."""
    return STACKED_FULLSIZE_RATIO * max(float(med_size or 0.0), 1.0)


# Slash-fraction half bands, in slash heights: the numerator must
# clear the bar, the denominator must sit near/below it.
FRAC_NUM_BAND_RATIO = 0.5 / 12.0


def frac_num_band(ref: float) -> float:
    """Slash-fraction numerator band from live slash height, in points."""
    return FRAC_NUM_BAND_RATIO * max(float(ref or 0.0), 0.1)


FRAC_DEN_BAND_RATIO = 2.0 / 12.0


def frac_den_band(ref: float) -> float:
    """Slash-fraction denominator band from live slash height, in points."""
    return FRAC_DEN_BAND_RATIO * max(float(ref or 0.0), 0.1)


ROWREL_YOVERLAP_RATIO = 0.3


def rowrel_yoverlap(h: float) -> float:
    """Row-relation y-overlap from live height, in points."""
    return ROWREL_YOVERLAP_RATIO * max(float(h or 0.0), 0.1)


GHOST_ARROW_GAP_RATIO = 0.5


def ghost_arrow_gap(qh: float) -> float:
    """Ghost-arrow gap ceiling from live height, in points."""
    return GHOST_ARROW_GAP_RATIO * max(float(qh or 0.0), 0.1)


ABSORB_OVERLAP_RATIO = 0.3


def absorb_overlap(h: float) -> float:
    """Absorb overlap floor from live height, in points."""
    return ABSORB_OVERLAP_RATIO * max(float(h or 0.0), 0.1)


# -- grid: column/row structure (page-geometry, not type-relative).
# Each bound is a function of live page/line measurements; the ratio
# beside it records the Letter-equivalent derivation. 40/595 divisors
# below are kept as measured (A4-width provenance), not "fixed".
GRID_COL_GAP_RATIO = 40.0 / 612.0


def grid_col_gap(page_w: float) -> float:
    """Column-start x-gap from live page width, in points."""
    return GRID_COL_GAP_RATIO * max(float(page_w or 0.0), 1.0)


def grid_local_gap(
    widths: list[float] | None = None,
    gaps: list[float] | None = None,
    *,
    fallback: float = 0.0,
) -> float:
    """Estimate a column gutter from the current region, not page width."""
    values = sorted(abs(float(value)) for value in (gaps or []) if value and value > 0)
    if values:
        return values[len(values) // 2] * 0.8
    cell_widths = sorted(abs(float(value)) for value in (widths or []) if value and value > 0)
    if cell_widths:
        return cell_widths[len(cell_widths) // 2] * 0.25
    try:
        return max(0.5, abs(float(fallback)))
    except (TypeError, ValueError):
        return 0.5


GRID_ROW_OVERLAP_RATIO = 0.4


def grid_row_overlap(h: float) -> float:
    """Row y-overlap floor from live height, in points."""
    return GRID_ROW_OVERLAP_RATIO * max(float(h or 0.0), 0.1)


GRID_STACK_GAP_RATIO = 0.8


def grid_stack_gap(med_h: float) -> float:
    """Stacked y-gap ceiling from live line height, in points."""
    return GRID_STACK_GAP_RATIO * max(float(med_h or 0.0), 1.0)


# Same-row x-join tolerance scales with the page, like column gaps.
GRID_ROW_GUTTER_RATIO = 25.0 / 612.0


def grid_row_gutter(page_w: float) -> float:
    """Same-row x-join tolerance from live page width, in points."""
    return GRID_ROW_GUTTER_RATIO * max(float(page_w or 0.0), 1.0)


# Touching ink may overlap a hair: computed from live line height, same
# med_h basis as the stacked upper bound below (1pt at 12pt type).
GRID_STACK_TOUCH_RATIO = 1.0 / 12.0


def stack_touch_tol(med_h: float) -> float:
    """Stack touch/overlap tolerance from live line height, in points."""
    return GRID_STACK_TOUCH_RATIO * max(float(med_h or 0.0), 1.0)


# 12pt left / 2pt right at 12pt body — indented starts belong to the
# band; the tight right edge is rounding-scale. Same med_h basis as the
# pipeline's indent gate.
GRID_BAND_LEFT_RATIO = 12.0 / 12.0


def grid_band_left(med_h: float) -> float:
    """Band left tolerance from live line height, in points."""
    return GRID_BAND_LEFT_RATIO * max(float(med_h or 0.0), 1.0)


GRID_BAND_RIGHT_RATIO = 2.0 / 12.0


def grid_band_right(med_h: float) -> float:
    """Band right tolerance from live line height, in points."""
    return GRID_BAND_RIGHT_RATIO * max(float(med_h or 0.0), 1.0)


GRID_ROW_BREAK_COUNT = 3
GRID_ROW_BREAK_RATIO = 2.0


def grid_row_break(med_h: float) -> float:
    """Row-break y-gap from live line height, in points."""
    return GRID_ROW_BREAK_RATIO * max(float(med_h or 0.0), 1.0)


def adaptive_row_break(gaps: list[float] | None, med_h: float) -> float:
    """Choose a row-break gap from the local gap distribution.

    The largest meaningful gap separates row groups.  With no separation
    evidence, retain the existing line-height fallback for compatibility.
    """
    vals = sorted(float(value) for value in (gaps or []) if value >= 0)
    if len(vals) < 2:
        return grid_row_break(med_h)
    deltas = [(b - a, b) for a, b in zip(vals, vals[1:])]
    delta, upper = max(deltas, key=lambda item: item[0])
    if delta <= max(float(med_h or 0.0) * 0.25, 0.5):
        return grid_row_break(med_h)
    return max(upper, float(med_h or 0.0))


GRID_ROW_VGAP_MIN_RATIO = -0.5


def grid_row_vgap_min(med_h: float) -> float:
    """Row-adjacent v-gap floor from live line height, in points."""
    return GRID_ROW_VGAP_MIN_RATIO * max(float(med_h or 0.0), 1.0)


GRID_ROW_ADJACENT_VGAP_MAX_RATIO = 1.5


def grid_row_vgap_max(med_h: float) -> float:
    """Row-adjacent v-gap ceiling from live line height, in points."""
    return GRID_ROW_ADJACENT_VGAP_MAX_RATIO * max(float(med_h or 0.0), 1.0)


GRID_ROW_XOVERLAP_RATIO = 0.5


def grid_row_xoverlap(narrow: float) -> float:
    """Row x-overlap floor from live narrow width, in points."""
    return GRID_ROW_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


# Wrap-continuation x-window scales with the page, like column gaps.
GRID_ROW_ADJACENT_LEFT_RATIO = 40.0 / 612.0


def grid_row_adj_left(page_w: float) -> float:
    """Wrap x-window left from live page width, in points."""
    return GRID_ROW_ADJACENT_LEFT_RATIO * max(float(page_w or 0.0), 1.0)


GRID_ROW_ADJACENT_RIGHT_RATIO = 10.0 / 612.0


def grid_row_adj_right(page_w: float) -> float:
    """Wrap x-window right from live page width, in points."""
    return GRID_ROW_ADJACENT_RIGHT_RATIO * max(float(page_w or 0.0), 1.0)


# -- tables: frame veto + cell ownership (page fractions + counts).
# -- tables: lattice ownership (ratified 2026-11-23 — all scale-free).
# FRAME_SPAN / PROSE_STUB / CELL_COVER compare fractions-to-fractions
# (spans and overlaps are already normalized); MAX_ROWS / MIN_LINES /
# STUB_MAX_LEN are counts; ROLE_CONF is a confidence. No page input
# exists for any of them, so they stay as ratios, not functions.
# Only BORDER_MARGIN scales with the page (edge hug in points).
TABLE_FRAME_SPAN_FRAC = 0.5
TABLE_FRAME_MAX_ROWS = 3
TABLE_PROSE_STUB_FRAC = 0.5
TABLE_BORDER_MARGIN_RATIO = 0.02


def table_border_margin(d: float) -> float:
    """Page-border hug margin from live page dim, in points."""
    return TABLE_BORDER_MARGIN_RATIO * max(float(d or 0.0), 1.0)


TABLE_STUB_MAX_LEN = 30  # char count, scale-free
# Cell cover is a normalized overlap ratio — scale-free, stays.
TABLE_CELL_COVER_FRAC = 0.4
# -- verify/runner budgets (counts, same on every document).
VERIFY_MAX_EVIDENCE = 3
RUNNER_MAX_ATTEMPTS = 3
MATH_SCORE_GAP_WEIGHT = 0.001
MATH_GHOST_LEFT_RATIO = 0.25


def math_ghost_left(gh: float) -> float:
    """Ghost left keep from live height, in points."""
    return MATH_GHOST_LEFT_RATIO * max(float(gh or 0.0), 0.1)


MATH_GHOST_VOVL_RATIO = -0.1


def math_ghost_vovl(gh: float) -> float:
    """Ghost vertical overlap from live height, in points (may be negative)."""
    return MATH_GHOST_VOVL_RATIO * max(float(gh or 0.0), 0.1)


# Stroke-width tolerance as a fraction of the nominal width itself
# (was an absolute +0.5pt pad; identical at 1pt strokes).
STROKE_SLOP_RATIO = 0.5


def stroke_slop_limit(w: float) -> float:
    """Stroke-width clamp ceiling: nominal width plus slop, in points.
    No floor — a zero nominal width stays zero (callers guard)."""
    return float(w or 0.0) * (1.0 + STROKE_SLOP_RATIO)


REJOIN_BREAK_GAP_UNIT_RATIO = 1.0


def rejoin_break_gap_unit(med_gap: float) -> float:
    """Break unit gap bound from live median gap, in points."""
    return REJOIN_BREAK_GAP_UNIT_RATIO * max(float(med_gap or 0.0), 1.0)


REJOIN_HEAD_BUMP_RATIO = 1.08


def rejoin_head_bump(prev_size: float) -> float:
    """Head-bump bound from the live previous size, in points."""
    return REJOIN_HEAD_BUMP_RATIO * max(float(prev_size or 0.0), 1.0)


CENTER_TOL_RATIO = 0.1


def center_tol(band_w: float) -> float:
    """Center tolerance from live band width, in points."""
    return CENTER_TOL_RATIO * max(float(band_w or 0.0), 1.0)


DEDUPE_SEEN_CAP = 10
DEDUPE_IOU_FRAC = 0.5
TWIN_ROUND_NDIGITS = 3
# NOTE: SCRIPT_DISPLACE_PITCH (0.15) deleted here 2026-11-22 — dead
# alias (imported + aliased in scripts.py, never called), zero uses.
# Largest-relative-gap floor for the row's body/small split: a relative
# gap below 8% is noise, not a size class. Already scale-free (the gap
# itself is a ratio); the rename records that, no behavior change.
SCRIPT_BEST_GAP_FRAC = 0.08
SCRIPT_NOISE_QUANTILE = 0.9
SCRIPT_NOISE_FLOOR_RATIO = 0.05


def script_noise_floor(dom: float) -> float:
    """Body-text noise floor from the row's dominant size, in points."""
    return SCRIPT_NOISE_FLOOR_RATIO * max(float(dom or 0.0), 1.0)


SCRIPT_TAIL_MAX_LEN = 4
# Math-track segregation (pre-merge): a line rides the math track when
# any span fires a structural signal — symbol font, real baseline shift,
# or a strong math char inside a short atom (prose lines carrying '/' in
# URLs and parentheticals stay prose: the 12-char atom cap measured at
# 100% precision on AP p808, 0 false claims; spaced relations like
# 'v = 2ad' stay prose-track until the math track learns line patterns).
MATH_TRACK_CHARS = frozenset("=≠≤≥→<>+−*/^√∫∑∂∞±×÷≡")
MATH_TRACK_ATOM_MAX_LEN = 12
# Display-line verdict share: fraction of a line's ink that must be
# math-claimed for a relation-less line to read as display math.
# Scale-free share — no page input exists. Stays.
DISPLAY_SHARE_MIN_FRAC = 0.5
# Longest lowercase run still compatible with math: 'ave', 'sin' pass
# ('sin' is 3); 'where', 'electron' fail. Char count, scale-free. Stays.
DISPLAY_WORD_RUN_MIN_LEN = 4
MARKER_TAIL_MAX_LEN = 4  # char count, scale-free
MARKER_XOVERLAP_RATIO = 0.5


def marker_xoverlap(narrow: float) -> float:
    """Marker x-overlap from live narrow width, in points."""
    return MARKER_XOVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


MARKER_YOVERLAP_RATIO = 0.3


def marker_yoverlap(h: float) -> float:
    """Marker y-overlap from live height, in points."""
    return MARKER_YOVERLAP_RATIO * max(float(h or 0.0), 0.1)


# Glyph-image raster cap, in PIXELS (not points): image XObject dims are
# resolution-dependent, no page/type ruler applies. A sub-10px raster
# cannot be a figure. Stays absolute by unit, renamed to say so.
MARKER_DOT_MAX_PX = 10
# Stacked-suffix end tolerance, in units of the suffix's own height
# (same ruler as the overlap gates below): 4pt at 12pt type.
# Verified zero-flip across 16,330 line pairs on 6 AP pages.
MARKER_END_TOL_RATIO = 4.0 / 12.0


def marker_end_tol(h: float) -> float:
    """Marker end tolerance from live height, in points."""
    return MARKER_END_TOL_RATIO * max(float(h or 0.0), 0.1)


CHECK_KEEP_FRAC = 0.95
CHECK_COVER_FRAC = 0.8
# Drift tolerance as a fraction of page diagonal (Letter diag ≈1000.9):
# an equation node 120pt from its ink on Letter. run_page derives the
# points value per page; the dict default below stays the Letter value.
CHECK_DRIFT_MAX_FRAC = 120.0 / 1000.9
CHECK_SENT_MIN_LEN = 15
CHECK_RAIL_MAX_LINES = 10
CHECK_TABLE_MIN_COVER = 0.25
CHECK_MIN_EVIDENCE = 3
CHECK_GLUE_FLOOR = 4
CHECK_GLUE_DEFAULT = 3
CHECK_VOTE_MIN = 3
CHECK_VOTE_FRAC = 0.05
CHECK_VOTE_FLOOR = 30
# 1pt at Letter width — member proximity scales with the page.
CHECK_BAND_X_TOL_FRAC = 1.0 / 612.0
# 1pt at Letter width — page-edge grace scales with the page.
CHECK_PAGE_BOUNDS_TOL_FRAC = 1.0 / 612.0
CHECK_RAIL_WIDTH_FRAC = 0.25
CHECK_SHORT_TEXT_MAX = 25
CHECK_OVERLAP_FRAC = 0.5
# 2pt slop at 12pt body — center-coincidence tolerance scales with ink.
CHECK_CENTER_SLOP_FRAC = 2.0 / 12.0
# 12pt at Letter width — same-column splinter tolerance scales with page.
CHECK_RUN_GAP_FRAC = 12.0 / 612.0
# 12pt at Letter height — fallback line pitch when a view has no regions.
CHECK_PITCH_FALLBACK_FRAC = 12.0 / 792.0
CHECK_PARA_GAP_MULT = 1.5
CHECK_SPLIT_GAP_MULT = 0.5
# 100pt at Letter width — a column gutter is hundreds of points, an
# indent tens; the fraction scales gutters with the page.
CHECK_SPLIT_GAP_FRAC = 100.0 / 612.0
CHECK_NEEDLE_MAX_LEN = 4
CHECK_ORPHAN_SHARE_FRAC = 0.3
CHECK_ART_COVER_MIN = 0.2
CHECK_PASS_SCORE = 0.9
CHECK_DEGRADED_SCORE = 0.6
CHECK_MATCH_NDIGITS = 1
CHECK_RUN_WINDOW = 5
CHECK_TOK_OVERLAP_FRAC = 0.6
CHECK_TOK_SHARE_FRAC = 0.5
CHECK_LABEL_TOK_MAX = 12
CHECK_SEQ_SLACK_MAX = 10
# -- keep-group ratios (scale-free; no page measurement applies).
# Listed for ratification, unchanged.
SORT_SAME_BAND_Y_RATIO = 0.4


def sort_same_band_y(h_min: float) -> float:
    """Sort band overlap from live height, in points."""
    return SORT_SAME_BAND_Y_RATIO * max(float(h_min or 0.0), 0.1)


MERGE_SAME_SIZE_DRIFT_FRAC = 0.15
RULE_CROSS_COVER_FRAC = 0.6
ARROW_TOP_ABOVE_RATIO = 0.8


def arrow_top_above(h: float) -> float:
    """Arrow top-above reach from live height, in points."""
    return ARROW_TOP_ABOVE_RATIO * max(float(h or 0.0), 0.1)


ARROW_TOP_BELOW_RATIO = 0.5


def arrow_top_below(h: float) -> float:
    """Arrow top-below reach from live height, in points."""
    return ARROW_TOP_BELOW_RATIO * max(float(h or 0.0), 0.1)


ARROW_X_OVERLAP_RATIO = 0.4


def arrow_x_overlap(aw: float) -> float:
    """Arrow x-overlap floor from live width, in points."""
    return ARROW_X_OVERLAP_RATIO * max(float(aw or 0.0), 0.1)


BAR_ASSIGN_BAND_RATIO = 1.5


def bar_assign_band(med_h: float) -> float:
    """Bar assign band from live line height, in points."""
    return BAR_ASSIGN_BAND_RATIO * max(float(med_h or 0.0), 1.0)


STACKED_X_OVERLAP_RATIO = 0.4


def stacked_x_overlap(narrow: float) -> float:
    """Stacked x-overlap from live narrow width, in points."""
    return STACKED_X_OVERLAP_RATIO * max(float(narrow or 0.0), 0.1)


STACKED_GAP_BELOW_RATIO = 0.8


def stacked_gap_below(ah: float) -> float:
    """Gap-below ceiling from live height, in points."""
    return STACKED_GAP_BELOW_RATIO * max(float(ah or 0.0), 0.1)


STACKED_MAX_LEN = 8
EQUATION_ROW_W_RATIO = 0.5


def equation_row_w(page_w: float) -> float:
    """Equation-row width cap from live page width, in points."""
    return EQUATION_ROW_W_RATIO * max(float(page_w or 0.0), 1.0)


EQUATION_ROW_X_RATIO = 0.3


def equation_row_x(page_w: float) -> float:
    """Equation-row x floor from live page width, in points."""
    return EQUATION_ROW_X_RATIO * max(float(page_w or 0.0), 1.0)


FULL_WIDTH_FRACTION = 0.7
INSET_BAND_RATIO = 0.4


def inset_band(bw: float) -> float:
    """Inset band share from live width, in points."""
    return INSET_BAND_RATIO * max(float(bw or 0.0), 1.0)


ART_IOU_RATIO = 0.7

# -- detect: stacked-fraction pairing (slop as a line-height multiple).
STACKED_SUFFIX_LEN = 25
STACKED_TIGHT_LEN_MAX = 4
STACKED_ALPHA_LEN_MAX = 3

# -- ocr provider: recognizer score gate (unitless RapidOCR confidence).
OCR_MIN_SCORE_FRAC = 0.3
OCR_RENDER_SCALE = 2.0

# -- resolve: table/ownership guards. Near-pad scales with type
# (1.5 line-heights at the caller's grid median); inset stays an
# Table-region inset stays an absolute rasterization epsilon.
# FALSIFIED 2026-11-23: region-relative inset loosens the fence for large
# regions (210-wide region: inset 0.34 vs 1.0), flipping edge lines from
# outside to inside and breaking test_fence_allows_borderline_same_row.
# Coordinate precision is physical (points are 1/72in regardless of page
# size), so a page-scaled epsilon is the wrong ruler; the measurable
# precision source (grid line width) is not in scope here.
TABLE_INSET_TOL_PT = 1.0
SEAM_Y_OVERLAP_RATIO = 0.5


def seam_y_overlap(h: float) -> float:
    """Seam y-overlap from live height, in points."""
    return SEAM_Y_OVERLAP_RATIO * max(float(h or 0.0), 0.1)


LABEL_MAX_LEN_CHARS = 40

# -- emit: layout rows (peer floor/width/x-tol as multiples of the
# page grid median) + slash-walk/base binds (multiples of the anchor
# token's own height). Relative share + absolute floor preserved.
PEER_FLOOR_RATIO = 0.75


def peer_floor(med_h: float) -> float:
    """Peer y-overlap floor from live line height, in points."""
    return PEER_FLOOR_RATIO * max(float(med_h or 0.0), 1.0)


PEER_MIN_W_RATIO = 1.5


def peer_min_w(med_h: float) -> float:
    """Peer min width from live line height, in points."""
    return PEER_MIN_W_RATIO * max(float(med_h or 0.0), 1.0)


PEER_X_TOL_RATIO = 0.5


def peer_x_tol(med_h: float) -> float:
    """Peer x tolerance from live line height, in points."""
    return PEER_X_TOL_RATIO * max(float(med_h or 0.0), 1.0)


WALK_NUM_EDGE_RATIO = 1.0


def walk_num_edge(h: float) -> float:
    """Numerator walk edge from live height, in points."""
    return WALK_NUM_EDGE_RATIO * max(float(h or 0.0), 0.1)


WALK_DEN_EDGE_RATIO = 1.0


def walk_den_edge(h: float) -> float:
    """Denominator walk edge from live height, in points."""
    return WALK_DEN_EDGE_RATIO * max(float(h or 0.0), 0.1)


WALK_CENTER_TOL_RATIO = 0.2


def walk_center_tol(h: float) -> float:
    """Walk center tolerance from live height, in points."""
    return WALK_CENTER_TOL_RATIO * max(float(h or 0.0), 0.1)


WALK_SIDE_STRICT_RATIO = 0.05


def walk_side_strict(h: float) -> float:
    """Walk side strictness from live height, in points."""
    return WALK_SIDE_STRICT_RATIO * max(float(h or 0.0), 0.1)


BASE_BACK_RATIO = 0.1


def base_back(h: float) -> float:
    """Base back-reach from live height, in points."""
    return BASE_BACK_RATIO * max(float(h or 0.0), 0.1)


BASE_GAP_RATIO = 0.4


def base_gap(h: float) -> float:
    """Base gap ceiling from live height, in points."""
    return BASE_GAP_RATIO * max(float(h or 0.0), 0.1)


BASE_DAYLIGHT_RATIO = 0.75


def base_daylight(h: float) -> float:
    """Base daylight bound from live height, in points."""
    return BASE_DAYLIGHT_RATIO * max(float(h or 0.0), 0.1)


BASE_FAR_RATIO = 0.2


def base_far(h: float) -> float:
    """Base far bound from live height, in points."""
    return BASE_FAR_RATIO * max(float(h or 0.0), 0.1)


BASE_FAR_GAP_RATIO = 0.4


def base_far_gap(h: float) -> float:
    """Base far-gap ceiling from live height, in points."""
    return BASE_FAR_GAP_RATIO * max(float(h or 0.0), 0.1)


WORKSPACE_GAP_RATIO = 3.0


def workspace_gap(med: float) -> float:
    """Workspace gap from live median, in points."""
    return WORKSPACE_GAP_RATIO * max(float(med or 0.0), 1.0)


# -- checks: chrome edges (page-height fractions, shared with the
# furniture vote) + art-area filter (page-area fraction).
CHROME_FOOT_RATIO = 70.0 / 842.0


def chrome_foot(page_h: float) -> float:
    """Chrome footer line from live page height, in points."""
    return CHROME_FOOT_RATIO * max(float(page_h or 0.0), 1.0)


CHROME_MAX_LEN = 80
ART_MIN_AREA_RATIO = 600.0 / (595.0 * 842.0)


def art_min_area(page_w: float, page_h: float) -> float:
    """Art min area from live page dims, in points^2."""
    return ART_MIN_AREA_RATIO * max(float(page_w or 0.0), 1.0) * max(float(page_h or 0.0), 1.0)


class PageUnits:
    """The page's own rulers, measured once before any detector runs.

    unit_line: median line height (geometry ruler).
    unit_glyph: dominant span size (typography ruler).
    unit_pitch: median consecutive-row gap (leading ruler).
    degenerate: True when the page carries no measurable ink — stages skip
    geometry-gated work instead of inventing a scale.
    """

    def __init__(
        self,
        unit_line: float = 0.0,
        unit_glyph: float = 0.0,
        unit_pitch: float = 0.0,
        degenerate: bool = False,
    ):
        self.unit_line = unit_line
        self.unit_glyph = unit_glyph
        self.unit_pitch = unit_pitch
        self.degenerate = degenerate

    def __bool__(self) -> bool:
        return not self.degenerate


def compute_page_units(
    line_heights: list[float], sizes: list[float], gaps: list[float]
) -> PageUnits:
    """Measure the page's own units from native ink (profile step 1).
    RESERVED ENTRY POINT for the document-global calibration pass:
    currently uncalled (stages measure locally instead). Do not delete —
    wire callers here when that pass lands.

    Medians throughout — never means, never constants. Empty ink yields a
    degenerate marker; callers skip gated work instead of falling back to
    phantom points.
    """

    def _med(vals: list[float]) -> float:
        vals = sorted(v for v in vals if v and v > 0)
        return vals[len(vals) // 2] if vals else 0.0

    unit_line = _med(line_heights)
    unit_glyph = _med(sizes)
    unit_pitch = _med(gaps)
    if unit_line <= 0 and unit_glyph <= 0:
        return PageUnits(degenerate=True)
    if unit_line <= 0:
        unit_line = unit_glyph
    return PageUnits(unit_line=unit_line, unit_glyph=unit_glyph, unit_pitch=unit_pitch)


def calibrate_indent(marker_x0s: list[float], width: float, med_h: float = 0.0) -> dict:
    """Derive indent/col-snap steps from the page's own marker columns.

    Clusters marker x0s; the smallest positive inter-cluster step owns the
    indent threshold. Clustering tolerance, noise floor, and snap cap are
    all fractions of the page's own median line height (and page width) —
    no absolute points. Sparse pages, or pages with no line height to
    calibrate from, fall back (0.0 = unset → downstream derives from its
    own lines).
    """
    if not med_h or med_h <= 0:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    xs = sorted(float(x) for x in marker_x0s)
    if len(xs) < 3:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    clusters: list[list[float]] = [[xs[0]]]
    for x in xs[1:]:
        if x - clusters[-1][-1] <= max(0.5 * med_h, 0.01 * width):
            clusters[-1].append(x)
        else:
            clusters.append([x])
    centers = sorted(sum(c) / len(c) for c in clusters if c)
    if len(centers) < 2:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    steps = sorted(b - a for a, b in zip(centers, centers[1:]) if b > a)
    steps = [s for s in steps if s > 0.1 * med_h]
    if not steps:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    indent = steps[0]
    return {
        "indent_step": float(indent),
        "col_snap": float(min(indent / 2.0, med_h)),
        "method": "calibrated",
    }
