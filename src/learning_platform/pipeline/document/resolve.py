"""Document pipeline Stage 3 — resolve.

Conflicts → decisions with evidence. Moves lines only between Block
membership (never re-segments geometry):

* Short non-sentence, non-math lines overlapping figure art become typed
  ``FigureLabel``s owned by that figure (replaces ``figure_labels: list[str]``
  + the demote passes). Math shards, prose, and table content never demote.
* Blocks whose lines are all display-math become EQUATION_SET.
* Adjacent HEADING blocks merge (wrapped titles split by SEGMENT).
* Emptied blocks are dropped (art blocks persist even when line-less).

Math/prose recognition reuses the shared heuristics.
"""

from __future__ import annotations

import logging
import re

from learning_platform.pipeline.document.detect import (
    MATH_HINT_RE,
    _is_prose_with_inline_math,
    _mark_stacked_fractions,
)
from learning_platform.pipeline.document.markers import is_stacked_suffix as _is_stacked_suffix
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Detector,
    FigureLabel,
    Line,
    PageLayout,
)
from learning_platform.pipeline.document.profile import (
    ART_OVERLAP_RATIO,
    DEDUPE_IOU_FRAC,
    DEDUPE_SEEN_CAP,
    DEGENERATE_MED_H_PT,
    DEGENERATE_PAGE_H_PT,
    DEGENERATE_PAGE_W_PT,
    EQUATION_BAND_MIN_LINES,
    FIXPOINT_MAX_ITERS,
    FORMULA_LINE_MAX_LEN,
    FRAG_HEAD_MAX_LEN,
    FRAG_TEXT_MAX_LEN,
    FULL_WIDTH_FRACTION,
    FURNITURE_ART_H_RATIO,
    HEAD_SINGLE_MAX_LEN,
    LABEL_DEEP_COVER_FRAC,
    LABEL_INIT_BEST,
    LABEL_MAX_LEN_CHARS,
    LABEL_NEAR_MAX_LEN,
    LABEL_NEAR_MIN_COVER,
    LABEL_NUMERIC_MAX_LEN,
    LABEL_SUBSUME_MAX_ADD,
    LABEL_TINY_MAX_LEN,
    MARGIN_BODY_QUARTILE,
    MARGIN_NOTE_MAX_LEN,
    MARGIN_NOTE_MIN_LEN,
    MERGE_SAME_SIZE_DRIFT_FRAC,
    RAIL_DENSE_MAX_LINES,
    REJOIN_FONT_RATIO_MAX,
    REJOIN_HEADING_MAX_LEN,
    ROLE_CONF_HIGH,
    TABLE_INSET_TOL_PT,
    TABLE_LINE_COVER_FRAC,
    TICK_LABEL_MAX_LEN,
    TINY_SHARD_MAX_LEN,
    TWIN_ROUND_NDIGITS,
    WORD_REMAINDER_MAX_LEN,
    band_merge_gap,
    center_tol,
    centered_width,
    cluster_x_prox,
    cont_gap,
    detect_merge_tol,
    dom_size_floor,
    fill_short,
    frag_host_gap,
    frag_host_xgap,
    frag_overlap,
    frag_shift,
    frag_small,
    frag_xoverlap,
    grid_row_gutter,
    head_pitch,
    label_top_zone,
    margin_band,
    math_band_overlap,
    math_op_gap,
    math_row_band,
    math_stack_gap,
    math_stack_xoverlap,
    near_down,
    near_pad,
    orphan_gap,
    page_med,
    pair_daylight,
    plot_min_side_x,
    plot_min_side_y,
    rejoin_contain_back,
    rejoin_contain_fwd,
    rejoin_fig_bridge,
    rejoin_frag_gap,
    rejoin_gap_ceil,
    rejoin_gap_floor,
    rejoin_head_bump,
    rejoin_head_compat,
    rejoin_head_outdent,
    rejoin_heading_size,
    rejoin_indent,
    rejoin_indent_bump,
    rejoin_list_left,
    rejoin_list_x,
    rejoin_margin,
    rejoin_margin_top,
    rejoin_span_left,
    rejoin_span_right,
    rejoin_swap_floor,
    rejoin_swap_share,
    rejoin_swap_tall,
    rejoin_wrap_gap_min,
    sameline_gutter,
    seam_meet_gutter,
    seam_y_overlap,
    span_order_tol,
    stub_fig_slack,
    touches_gap,
    wide_line,
    wrap_xoverlap,
)
from learning_platform.pipeline.pagewise.scripts import _SENTENCE_RE, _looks_like_math

_LOG = logging.getLogger(__name__)


def _inside_table_region(ln, region_boxes: list) -> bool:
    """True when a line's center sits strictly inside any table lattice.

    Ownership test for the type hierarchy: page → table → row → cell vs
    page → column → block → line. Ink inside a ruled lattice belongs to
    the table subtree, so flow assembly (which only understands the flow
    subtree) must leave it alone for the fold step to claim. Strict
    interior with a 1pt tolerance for rasterization, matching the
    codebase's existing containment idiom.
    """
    try:
        cx = (ln.bbox[0] + ln.bbox[2]) / 2.0
        cy = (ln.bbox[1] + ln.bbox[3]) / 2.0
    except (TypeError, IndexError):
        return False
    return any(
        rb[0] + TABLE_INSET_TOL_PT < cx < rb[2] - TABLE_INSET_TOL_PT
        and rb[1] + TABLE_INSET_TOL_PT < cy < rb[3] - TABLE_INSET_TOL_PT
        for rb in region_boxes
    )


def _table_row_bands(table_regions: list | None) -> list[tuple[tuple, list[tuple]]]:
    """Lattice row walls for the geometry fence: [(region bbox, [(y0, y1)...])].

    Pure detector geometry; malformed regions are skipped. Lets processing
    respect ruled row structure without re-running detection.
    """
    out: list[tuple[tuple, list[tuple]]] = []
    for reg in table_regions or []:
        try:
            rb = reg.get("bbox") if isinstance(reg, dict) else None
            table = reg.get("table") if isinstance(reg, dict) else None
            rows = list(table.rows) if table is not None else []
            bands: list[tuple] = []
            for r in rows:
                x0, y0, x1, y1 = (float(v) for v in r.bbox)
                if y1 > y0:
                    bands.append((y0, y1))
            if rb is not None and bands:
                out.append((tuple(float(v) for v in rb), bands))
        except (TypeError, ValueError, AttributeError):
            continue
    return out


def _lattice_row_key(ln, bands: list) -> tuple[int, int] | None:
    """(region, row) owning a line's center, or None outside any lattice row.

    Row walls come from the ruled grid, never from text geometry: a line
    counts as inside a row only when its center sits inside that row band.
    """
    try:
        cx = (ln.bbox[0] + ln.bbox[2]) / 2.0
        cy = (ln.bbox[1] + ln.bbox[3]) / 2.0
    except (TypeError, IndexError):
        return None
    for ri, (rb, rows) in enumerate(bands):
        if not (rb[0] <= cx <= rb[2] and rb[1] <= cy <= rb[3]):
            continue
        for rj, (ry0, ry1) in enumerate(rows):
            if ry0 <= cy <= ry1:
                return (ri, rj)
        return None
    return None


def resolve_page(
    layout: PageLayout,
    page=None,
    toc_titles=None,
    *,
    extraction_context=None,
    table_regions=None,
) -> PageLayout:
    # Margin notes leave first: rail words fused onto paragraph baselines
    # ('honors', '(not AP®)' beside body text) would otherwise glue to
    # paragraph heads and split them. Chrome is stashed, never dropped.
    _strip_margin_notes(layout)
    _join_same_line_splits(layout)
    # Cross-column/band placement settles before roles: margin notes out,
    # split visual lines rejoined, touching stubs reclaimed across bands,
    # seams stitched. Math groups merge next: the merge gate decides which
    # display-math lines are real equations and demotes the rest back to
    # prose. Formula regions coalesce before that (shattered single-token
    # formulas read as one unit, not shards). Column splits strand
    # touching stubs in the wrong band ('s' denominator lands right of
    # the body band); reclaim them before splitting so fragments rejoin
    # their sentence.
    _reclaim_orphan_stubs(layout)
    _join_cross_column_seams(layout)
    # Reclaimed stubs land beside their sentence after detect's pair scan
    # ran — run it again so stacked denominators ('s' under '...10m')
    # merge with '/' instead of stranding as shards.
    _mark_stacked_fractions(layout)
    # Head lines split BEFORE wrap rejoin: a term head filed in the same
    # block as a wrap ('1.1.A.3 ...' + 'Mastery Objective(s): ...') would
    # otherwise ride the wrap upward or fuse into the open list item.
    # Coordinates (outdent) + font (bold/head pattern) prove the split.
    _split_head_lines(layout)
    # Frame walls split BEFORE any merge: a native line fused across
    # two bordered frames ('Name Notation Symbol Nuclide Half-Life
    # Decay Mode' over DD+EE) must split at the wall first, or every
    # downstream union (wraps, math rows, row tables) inherits the
    # fusion. Walls come from border touch-union frames; the height
    # ratio gate lives in frame_wall_splits (table borders split text
    # rows, fragment-scale rects never do).
    try:
        from learning_platform.pipeline.document.tables import (
            find_frame_boxes,
        )

        _frames = find_frame_boxes(page) if page is not None else []
    except Exception:  # noqa: BLE001 — no frames, no splits
        _frames = []
    _split_at_frame_walls(layout, _frames)
    # Wrap rejoin runs BEFORE splitting: mixed-block splitting is the
    # load-bearing separator — an over-eager prose merge that grabs
    # equation debris is split back apart by math status, while a late
    # rejoin (after demotion erases the math flags) fuses debris into
    # prose permanently (04d-p9, 04g-p3). Demoted lines rejoin as prose
    # only when the prose gates accept them, never by position.
    _rejoin_continuations(layout)
    _coalesce_formula_blocks(layout)
    _split_math_anchors(layout)
    # Row-band orphans rejoin their equation before math assembly
    # judges: a stranded subscript head ('ave.'), denominator ('t') or
    # closer (')') must be in the line for the run to read complete.
    # Runs before grouping so twins dedupe inside the pair and the
    # visual-order judge sees the whole row.
    _reclaim_row_fragments(layout)
    # Table lattice for the ownership rule + row-wall fence below: computed
    # once, shared by both math-assembly passes and the fold. Detector is
    # deterministic, so one call serves all three (no per-pass re-detect).
    from learning_platform.pipeline.document.tables import find_table_regions

    table_regions = (
        list(table_regions)
        if table_regions is not None
        else find_table_regions(page)
        if page is not None
        else []
    )
    _merge_math_groups(layout, table_regions)
    _split_mixed_blocks(layout)
    # Inline shards cluster AFTER math roles settle: sub/superscripts and
    # ratio halves ('ave' onto 'v', 'b' onto 'F', '1' onto 'P') share the
    # sentence band at smaller size or shifted baseline — span coordinates
    # + sizes prove the join, so the sentence stays one line with styled
    # runs instead of scattering. Late like rejoin must be late: running
    # before math grouping redistributes lines across groups, demoting
    # readout shards ('1.32', '20.95') that label-dedupe then drops (07a).
    # Only prose-block lines merge; EQUATION_SET assembly is untouched.
    # Debris-skip was tried here and reverted (it fused trig/equation rows
    # into prose, breaking 04g-p4 recall and 05a-p7): transparency past
    # debris belongs to the wrap-merge lookback only via skipped blocks,
    # never to fragment absorption.
    _join_inline_fragments(layout)
    _enforce_list_heads(layout)
    _merge_list_runs(layout)
    _split_ink_row_bullets(layout)
    # Straddle cut has the final say on block shape: list-run merging
    # would otherwise re-glue a head/tail split across equation rows.
    _split_straddling_blocks(layout)
    _segregate_chrome(layout)
    _coalesce_same_y_row_shards_grid(layout)
    _merge_math_groups(layout, table_regions)
    _fold_table_text(layout, page, table_regions)
    _remark_grid_cells(layout)
    _attach_labels(layout)
    _dedupe_label_flow(layout)
    _segregate_art_chrome(layout)
    _finalize_roles(layout)
    _merge_heading_runs(layout)
    _promote_toc_headings(layout, toc_titles)
    _drop_empty_blocks(layout)
    _order_row_lines(layout)
    _revalidate_line_markers(layout)
    _assign_zones(layout)
    from learning_platform.pipeline.document.segment import attach_table_topologies

    native_tables = ()
    if extraction_context is not None:
        native_tables = getattr(getattr(extraction_context, "evidence", None), "tables", ()) or ()
    attach_table_topologies(layout, native_tables=native_tables)
    return layout


def _assign_zones(layout: PageLayout) -> None:
    """Assign every body block to a layout zone (envelope phase 1).

    TABLE/FIGURE blocks anchor their own zone each (table-zone /
    figure-zone by kind) — side-by-side or stacked tables can never
    share one, which keeps JJ/KK rows and DD/EE tables apart
    downstream. All other body blocks group by x-overlap union
    (strict overlap; touching bands stay separate) into body zones;
    full-width titles merge whatever they touch, harmlessly, since
    anchored zones never merge. Ids order top-to-bottom then
    left-to-right — deterministic. Chrome (non-body section) takes
    no zone; emit only reads body blocks.
    """
    _flow = [
        b for col in layout.columns for b in col.blocks if getattr(b, "section", "body") == "body"
    ]
    _groups: list[list] = []
    _anchored: list = []
    for _b in _flow:
        if _b.kind in (BlockKind.FIGURE, BlockKind.TABLE):
            _anchored.append([_b])
        else:
            _groups.append([_b])
    _parent = list(range(len(_groups)))

    def _find(_i):
        while _parent[_i] != _i:
            _parent[_i] = _parent[_parent[_i]]
            _i = _parent[_i]
        return _i

    for _i in range(len(_groups)):
        for _j in range(_i + 1, len(_groups)):
            _a, _b = _groups[_i][0], _groups[_j][0]
            try:
                _a0, _a1 = float(_a.bbox[0]), float(_a.bbox[2])
                _b0, _b1 = float(_b.bbox[0]), float(_b.bbox[2])
            except (TypeError, ValueError, IndexError):
                continue
            if min(_a1, _b1) - max(_a0, _b0) > 0:
                _ri, _rj = _find(_i), _find(_j)
                if _ri != _rj:
                    _parent[_ri] = _rj
    _merged: dict[int, list] = {}
    for _i in range(len(_groups)):
        _merged.setdefault(_find(_i), []).append(_groups[_i][0])
    _zones: list[tuple] = []
    for _g in _anchored:
        _zones.append(_g)
    _zones.extend(list(_g) for _g in _merged.values())

    def _key(_g):
        try:
            return (min(float(b.bbox[1]) for b in _g), min(float(b.bbox[0]) for b in _g))
        except (TypeError, ValueError, IndexError):
            return (0.0, 0.0)

    for _n, _g in enumerate(sorted(_zones, key=_key)):
        _zid = f"z{_n}"
        for _b in _g:
            try:
                _b.zone_id = _zid
            except (AttributeError, ValueError):
                continue


def _revalidate_line_markers(layout: PageLayout) -> None:
    """Clear stale line-lead marker flags after restructuring.

    Segment stamps is_marker on line-leading bullet spans, but resolve
    joins/splits move spans between lines (a lone 'o' subscript line
    rejoins its symbol line; a '·' unit dot lands mid-row). A marker
    that is no longer its line's first non-blank span cannot be a
    line-leading bullet — clear it so math attach stops treating ink
    as chrome (footnote stars ride the text path, unaffected). Leading
    markers keep their flag; nothing here ever sets one.
    """

    def _sweep(lines) -> None:
        for ln in lines or []:
            _first = True
            for _s in getattr(ln, "spans", []) or []:
                if not (getattr(_s, "text", "") or "").strip():
                    continue
                if not _first and hasattr(_s, "is_marker"):
                    _s.is_marker = False
                _first = False

    for _col in getattr(layout, "columns", []) or []:
        for _blk in getattr(_col, "blocks", []) or []:
            _sweep(getattr(_blk, "lines", []))
            for _row in getattr(_blk, "table_cell_lines", []) or []:
                for _cell in _row or []:
                    _sweep(_cell)


# Repair families for the area-scoped extraction loop (runner.extract_page_layout).
# Each family re-runs only the resolve passes capable of fixing its issue
# class; the loop snapshot-restores every block outside the implicated
# areas, so these passes can never perturb good ink. Unmapped checks are
# flag-only by design (segment-level or typing issues need no resolve).
REPAIR_FAMILIES: dict[str, list[str]] = {
    "split": [
        "_split_mixed_blocks",
        "_split_head_lines",
        "_split_ink_row_bullets",
        "_split_straddling_blocks",
        "_split_math_anchors",
    ],
    "rejoin": [
        "_join_same_line_splits",
        "_join_cross_column_seams",
        "_rejoin_continuations",
        "_reclaim_orphan_stubs",
        "_reclaim_row_fragments",
        "_join_inline_fragments",
    ],
    "math": [
        "_merge_math_groups",
        "_coalesce_formula_blocks",
        "_coalesce_same_y_row_shards_grid",
        "_split_math_anchors",
        "_reclaim_row_fragments",
        "_join_inline_fragments",
    ],
    "list": [
        "_enforce_list_heads",
        "_merge_list_runs",
    ],
}


def repair_blocks(
    layout: PageLayout, families: list[str], table_regions: list | None = None
) -> list[str]:
    """Run scoped repair families on a layout; return executed pass names.

    Best-effort per pass — a repair crash degrades to flag-only, never
    blocks the pipeline (the loop keeps the pre-repair layout on ties).
    The lattice fence travels with repairs: math assembly inside a
    repair receives the same table regions, so scoped repairs can never
    fuse what the main chain keeps apart.
    """
    ran: list[str] = []
    for fam in families:
        for name in REPAIR_FAMILIES.get(fam, ()):
            fn = globals().get(name)
            if not callable(fn):
                continue
            try:
                if name == "_merge_math_groups":
                    fn(layout, table_regions)
                else:
                    fn(layout)
            except Exception:  # noqa: BLE001 — repair never blocks extraction
                _LOG.debug("repair pass %s failed; keeping pre-repair state", name, exc_info=True)
                continue
            ran.append(name)
    return ran


def _median_line_height(lines: list, doc_units: dict | None = None) -> float:
    heights = sorted((ln.bbox[3] - ln.bbox[1]) for ln in lines if ln.bbox[3] > ln.bbox[1])
    return page_med(heights, doc_units, "unit_line", DEGENERATE_MED_H_PT)


def _join_cross_column_seams(layout: PageLayout) -> None:
    """Stitch one visual line chopped across column bands (D4).

    Sliver bands split a single text line into two columns (a stacked
    value straddling the seam: '...of 4' | 's2 , how far ...'). The seam
    reads as a small x-meet (≤12pt gap or overlap — genuine gutters run
    ~40pt+, so real columns never qualify) on a shared y-band, with a
    non-terminal left end and a lowercase/digit right start. A leading
    punct-only line (a comma stranded by the split) does not head a
    sentence: the signal reads from the first line carrying alnum ink,
    and the whole tail block moves (strays stay stray). Vertical
    newspaper flow (right column above, left below) is never stitched —
    same band only.
    """
    for col in layout.columns:
        for block in col.blocks:
            if block.kind != BlockKind.PROSE or not block.lines:
                continue
            # Punct-only strays (a comma stranded by the split, math-flagged
            # or not) ride along: they split back off or drop downstream,
            # both tolerated — only content lines prove the block's role.
            if any(
                (ln.bullet != "none" or ln.is_display_math) and re.search(r"[A-Za-z0-9]", ln.text)
                for ln in block.lines
            ):
                continue
            sig = None
            for ln in block.lines:
                if re.search(r"[A-Za-z0-9]", ln.text):
                    sig = ln
                    break
            if sig is None:
                continue
            m = re.match(r"[^\w]*(\w)", sig.text.strip(), re.UNICODE)
            start = m.group(1) if m else ""
            if not start or (not start.islower() and not start.isdigit()):
                continue
            best = None
            for ocol in layout.columns:
                if ocol is col:
                    continue
                for ob in ocol.blocks:
                    if ob.kind != BlockKind.PROSE or not ob.lines:
                        continue
                    if any(
                        (ln.bullet != "none" or ln.is_display_math)
                        and re.search(r"[A-Za-z0-9]", ln.text)
                        for ln in ob.lines
                    ):
                        continue
                    plast = ob.lines[-1]
                    if (plast.text.rstrip()[-1:] or "") in (".", "!", "?", ":", ";"):
                        continue
                    h = min(sig.bbox[3] - sig.bbox[1], plast.bbox[3] - plast.bbox[1])
                    if h <= 0:
                        continue
                    y_ov = min(sig.bbox[3], plast.bbox[3]) - max(sig.bbox[1], plast.bbox[1])
                    if y_ov < seam_y_overlap(h):
                        continue
                    meet = sig.bbox[0] - plast.bbox[2]
                    _gutter = band_merge_gap(layout.width)
                    _meet_tol = seam_meet_gutter(_gutter)
                    if not -_meet_tol <= meet <= _meet_tol:
                        continue
                    if best is None or abs(meet) < abs(best[0]):
                        best = (meet, ob)
            if best is not None:
                _, target = best
                target.lines.extend(block.lines)
                target.bbox = (
                    min(target.bbox[0], block.bbox[0]),
                    min(target.bbox[1], block.bbox[1]),
                    max(target.bbox[2], block.bbox[2]),
                    max(target.bbox[3], block.bbox[3]),
                )
                block.lines.clear()


def _line_med_size(line) -> float:
    sizes = sorted(s.size for s in line.spans if s.size > 0)
    return sizes[len(sizes) // 2] if sizes else 0.0


def _join_inline_fragments(layout: PageLayout) -> None:
    """Cluster inline math shards into their sentence line (D4/D5).

    Shattered inline tokens ('v' + 'ave', 'F' + 'b', 'P' + '1', 'd'
    over 't') extract as short lines sharing the sentence band — either
    as single-line sliver blocks or as shard lines inside multi-line
    blocks. A fragment line joins the band-sharing prose line it
    touches: y-overlap ≥50%, x-touch (gap ≤6pt) or containment —
    gutters run ~40pt, so real columns never qualify, and the search
    spans columns for side-columned shards ('b' filed bands away from
    its sentence). Evidence is span-typographic (smaller size, shifted
    baseline, math flag, short symbol), never lexical: ordinary words
    are full-size, unshifted, and longer. Hosts are bullet-free prose
    lines; list markers never absorb flow (11a). Merged spans re-sort
    by x, so 'v'+'ave' reads in order inside one line whose runs the
    UI styles inline. Recurses to stability (chains like 'v'+'ave'+'='
    assemble pairwise).
    """
    _head_re = re.compile(r"^\s*\(?[0-9A-Za-z]{1,3}[.)]\s+\S")
    for col in layout.columns:
        cheights = sorted(
            ln.bbox[3] - ln.bbox[1]
            for b in col.blocks
            for ln in b.lines
            if ln.bbox[3] > ln.bbox[1]
        )
        cmed = page_med(
            cheights, getattr(layout, "doc_units", None), "unit_line", DEGENERATE_MED_H_PT
        )

        def _has_stacked_partner(frag) -> bool:
            """True when a math shard belongs to a stacked fraction.

            A numerator with its denominator ('2m' over 's', 'd' over
            't') is a ratio unit the stacked pass assembles — merging
            one half into prose strands the other and uncovers the math
            (04b). Same-band base+subscript ('F' + 'b') never qualifies:
            partners must stack (one strictly below the other).
            """
            for ob in col.blocks:
                if ob.kind not in (BlockKind.PROSE, BlockKind.EQUATION_SET):
                    continue
                for ln in ob.lines:
                    if ln is frag or len(ln.text.strip()) > FRAG_TEXT_MAX_LEN:
                        continue
                    if not (ln.is_display_math or frag.is_display_math):
                        continue
                    narrow = min(frag.bbox[2] - frag.bbox[0], ln.bbox[2] - ln.bbox[0])
                    if narrow <= 0:
                        continue
                    x_ov = min(frag.bbox[2], ln.bbox[2]) - max(frag.bbox[0], ln.bbox[0])
                    if x_ov < frag_xoverlap(narrow):
                        continue
                    gap = ln.bbox[1] - frag.bbox[3]
                    if gap < 0:
                        gap = frag.bbox[1] - ln.bbox[3]
                    if 0.0 <= gap <= frag_host_gap(cmed):
                        return True
            return False

        for _ in range(FIXPOINT_MAX_ITERS):
            changed = False
            for block in list(col.blocks):
                if block not in col.blocks:
                    continue
                if block.kind != BlockKind.PROSE or block.labels:
                    continue
                for frag in list(block.lines):
                    if frag not in block.lines:
                        continue
                    if frag.bullet != "none":
                        continue
                    # Math assembly owns math: a math-flagged fragment is
                    # equation ink (trig words, stacked halves, relations),
                    # never prose wrap. Fusing it into a sentence makes
                    # alphabet soup that short-token recall can never match
                    # (05a p7: 'sin'+'cos' fused → both tokens lost) and
                    # uncovers the math (04b). Only non-math shards merge;
                    # math subscripts ride along when their base does.
                    if frag.is_display_math:
                        continue
                    ftext = frag.text.strip()
                    if not ftext or len(ftext) > FRAG_TEXT_MAX_LEN:
                        continue
                    if _head_re.match(frag.text):
                        continue
                    fmed = _line_med_size(frag)
                    if not fmed:
                        continue
                    # Relation/ratio units stay equation-owned: '=' never
                    # merges into prose (it anchors its equation node), and
                    # a stacked fraction half ('2m' over 's', 'd' over 't')
                    # assembles with its partner instead of stranding into
                    # a sentence (which uncovers the math, 04b). Same-band
                    # base+subscript ('F' + 'b') has no stacked partner and
                    # still merges.
                    if "=" in ftext or "/" in ftext:
                        continue
                    if _has_stacked_partner(frag):
                        continue
                    best = None
                    for ocol in layout.columns:
                        for ob in ocol.blocks:
                            if ob.kind != BlockKind.PROSE or not ob.lines:
                                continue
                            for ln in ob.lines:
                                if ln is frag or ln.bullet != "none":
                                    continue
                                if ln.is_display_math:
                                    continue
                                h = min(frag.bbox[3] - frag.bbox[1], ln.bbox[3] - ln.bbox[1])
                                if h <= 0:
                                    continue
                                y_ov = min(frag.bbox[3], ln.bbox[3]) - max(
                                    frag.bbox[1], ln.bbox[1]
                                )
                                if y_ov < seam_y_overlap(h):
                                    continue
                                if frag.bbox[0] >= ln.bbox[0]:
                                    gap = frag.bbox[0] - ln.bbox[2]
                                else:
                                    gap = ln.bbox[0] - frag.bbox[2]
                                _back = rejoin_contain_back(cmed)
                                _fwd = rejoin_contain_fwd(cmed)
                                contained = (
                                    frag.bbox[0] >= ln.bbox[0] - _back
                                    and frag.bbox[2] <= ln.bbox[2] + _fwd
                                )
                                if not (
                                    contained
                                    or -rejoin_contain_back(cmed) <= gap <= rejoin_frag_gap(cmed)
                                ):
                                    continue
                                hmed = _line_med_size(ln)
                                if not hmed:
                                    continue
                                small = fmed <= frag_small(hmed)
                                shifted = any(
                                    abs(s.baseline_shift) > frag_shift(hmed)
                                    for s in frag.spans
                                    if s.size > 0
                                )
                                sym = (
                                    frag.is_display_math
                                    or len(ftext) <= 2
                                    or bool(MATH_HINT_RE.search(ftext))
                                )
                                if not (small or shifted or sym):
                                    continue
                                if best is None or abs(gap) < abs(best[0]):
                                    best = (gap, ob, ln)
                    if best is None:
                        continue
                    _, host_block, host_line = best
                    # Preserve word boundaries the column split erased: a
                    # real x-gap (>1pt, segment's own rule) means separate
                    # words ('d' + 'velocity', 's' + 'relative') and gets a
                    # space run; touching/overlapping spans are one token
                    # ('v' + 'ave' subscript stays tight). Without this the
                    # merge fuses tokens ('dvelocity') that token recall and
                    # home matching can never see again.
                    if frag.bbox[0] >= host_line.bbox[0]:
                        _gap = frag.bbox[0] - host_line.bbox[2]
                    else:
                        _gap = host_line.bbox[0] - frag.bbox[2]
                    if _gap > frag_host_xgap(fmed):
                        from learning_platform.pipeline.document.models import Span as _Span

                        gx = (
                            (frag.bbox[0] + host_line.bbox[2]) / 2
                            if frag.bbox[0] >= host_line.bbox[0]
                            else (host_line.bbox[0] + frag.bbox[2]) / 2
                        )
                        _gap_span = _Span(
                            text=" ",
                            bbox=(gx, frag.bbox[1], gx, frag.bbox[3]),
                            size=fmed,
                            baseline_shift=0.0,
                            font="",
                            provenance=frag.spans[0].provenance
                            if frag.spans
                            else host_line.spans[0].provenance,
                        )
                    else:
                        _gap_span = None
                    # Positional interleave (never a global re-sort): the
                    # host's span order is resolved reading order — keep
                    # it. Each frag span slots in after the last span at
                    # or below its x0 (0.5pt tolerance keeps touching
                    # spans like native-order 'yd' in place while still
                    # seating genuinely displaced shards like 'v'+'ave').
                    incoming = list(frag.spans)
                    if _gap_span is not None:
                        incoming.append(_gap_span)
                    for s in incoming:
                        k = len(host_line.spans)
                        _tol = span_order_tol(max(getattr(s, "size", 0) or 0.0, 1.0))
                        while k > 0 and host_line.spans[k - 1].bbox[0] > s.bbox[0] + _tol:
                            k -= 1
                        host_line.spans.insert(k, s)
                    host_line.bbox = (
                        min(host_line.bbox[0], frag.bbox[0]),
                        min(host_line.bbox[1], frag.bbox[1]),
                        max(host_line.bbox[2], frag.bbox[2]),
                        max(host_line.bbox[3], frag.bbox[3]),
                    )
                    host_line.symbol_ink = host_line.symbol_ink or frag.symbol_ink
                    host_block.bbox = (
                        min(host_block.bbox[0], block.bbox[0]),
                        min(host_block.bbox[1], block.bbox[1]),
                        max(host_block.bbox[2], block.bbox[2]),
                        max(host_block.bbox[3], block.bbox[3]),
                    )
                    block.lines.remove(frag)
                    changed = True
            if not changed:
                break


def _strip_margin_notes(layout: PageLayout) -> None:
    """Move margin notes out of flow blocks into layout.chrome (D7).

    Rail words sharing a baseline with body text ('honors', '(not AP®)'
    beside the paragraph measure) fuse into paragraph heads at segment
    and split the paragraph in two. They start far left of the body
    measure (≥40pt — hanging indents run ≤20pt), read short (<40 chars),
    and never carry bullets or math. Stashed as rail chrome, like the
    band-based rail lines _segregate_chrome handles later; bullet-bearing
    blocks are untouched (a margin marker is list chrome, not a note).
    """
    chrome: list = []
    for col in layout.columns:
        _med = _median_line_height(
            [ln for b in col.blocks for ln in b.lines], getattr(layout, "doc_units", None)
        )
        _mu = _med if _med > 0 else DEGENERATE_MED_H_PT
        starts = sorted(
            ln.bbox[0]
            for b in col.blocks
            for ln in b.lines
            if len(ln.text.strip()) >= MARGIN_NOTE_MIN_LEN
        )
        if not starts:
            continue
        body_x0 = starts[len(starts) // MARGIN_BODY_QUARTILE]
        # Segment-vetted equation fragments never strip: a short
        # relation-free shard sharing a keep-cluster with a display-math
        # line ('ave.' beside 'd = v') is equation ink the merge gate
        # reclaims downstream — not a rail note. The quartile is text
        # census; art census shifts (released frames, new art) can move
        # it under a shard. Same-cluster membership is segment's own
        # vetting (math ink, x-touch), so sparing it adds no new
        # judgment — just ordering safety before the merge runs.
        _dm_kc = set(
            int(getattr(ln, "keep_cluster", -1))
            for b in col.blocks
            for ln in b.lines
            if getattr(ln, "is_display_math", False) and int(getattr(ln, "keep_cluster", -1)) >= 0
        )
        for b in col.blocks:
            if b.kind != BlockKind.PROSE:
                continue
            if any(ln.bullet != "none" for ln in b.lines):
                continue
            keep = []
            for ln in b.lines:
                t = ln.text.strip()
                if (
                    t
                    and len(t) < MARGIN_NOTE_MAX_LEN
                    and ln.bullet == "none"
                    and not ln.is_display_math
                    and ln.bbox[0] <= body_x0 - rejoin_margin(_mu)
                    and ln.bbox[1] >= rejoin_margin_top(layout.height)
                ):
                    _kc = int(getattr(ln, "keep_cluster", -1))
                    if (
                        _kc >= 0
                        and _kc in _dm_kc
                        and len(t) <= FRAG_TEXT_MAX_LEN
                        and not _RELATION_RE.search(t)
                    ):
                        keep.append(ln)  # equation shard: merge reclaims
                    else:
                        chrome.append(ln)
                else:
                    keep.append(ln)
            b.lines[:] = keep
    if chrome:
        x0 = min(ln.bbox[0] for ln in chrome)
        y0 = min(ln.bbox[1] for ln in chrome)
        x1 = max(ln.bbox[2] for ln in chrome)
        y1 = max(ln.bbox[3] for ln in chrome)
        layout.chrome.append(
            Block(
                kind=BlockKind.PROSE,
                lines=list(chrome),
                bbox=(x0, y0, x1, y1),
                section="rail",
                role_confidence=1.0,
            )
        )


def _join_same_line_splits(layout: PageLayout) -> None:
    """Join one visual line split across adjacent blocks (D4).

    The column split strands a line's tail in the next block when the
    tail starts a new x0 band ('* Some texts suggest dividing by' at
    body x0, its '3 instead...' continuation indented): the tail block
    follows its head with overlapping y and a small x gap. Same-column,
    same-visual-line (y-overlap ≥50% of the smaller height, 0–12pt
    x-gap — gutters run ~40pt+, stacked fractions x-overlap), tail
    opening with no marker. Lines re-sort by (y, x): the tail may sit
    above its head in block order while reading after it.
    """
    for col in layout.columns:
        merged: list[Block] = []
        for block in col.blocks:
            prev = merged[-1] if merged else None
            joined = False
            # Lists never join here: a bulleted run's wraps belong to
            # merge_list_runs (indent/size evidence), not to a visual-line
            # join — gluing flow onto a marker line forges items no
            # native bullet anchors (11a p2). The previous block must
            # carry no bullets; math lines may join (a relation-less
            # fragment demotes to prose, a real equation re-splits by
            # math status — only markers never re-split, split claims
            # them as wraps).
            if (
                prev is not None
                and block.lines
                and block.kind == BlockKind.PROSE
                and prev.kind == BlockKind.PROSE
                and not block.labels
                and all(ln.bullet == "none" for ln in prev.lines)
            ):
                b = block.lines[0]
                if (
                    b.bullet == "none"
                    and not b.is_display_math
                    and all(l.bullet == "none" and not l.is_display_math for l in block.lines)
                ):
                    best, best_ov = None, 0.0
                    for ln in prev.lines:
                        h = min(ln.bbox[3] - ln.bbox[1], b.bbox[3] - b.bbox[1])
                        if h <= 0:
                            continue
                        y_ov = min(ln.bbox[3], b.bbox[3]) - max(ln.bbox[1], b.bbox[1])
                        if y_ov >= seam_y_overlap(h) and y_ov > best_ov:
                            best, best_ov = ln, y_ov
                    if best is not None:
                        left, right = (best, b) if best.bbox[0] <= b.bbox[0] else (b, best)
                        x_gap = right.bbox[0] - left.bbox[2]
                        # A small edge overlap is the same seam (stacked
                        # fraction halves share x0); gutters (~40pt) and
                        # deep overlaps (overprint) never qualify.
                        _gutter = band_merge_gap(layout.width)
                        _sl_tol = sameline_gutter(_gutter)
                        if -_sl_tol <= x_gap <= _sl_tol:
                            prev.lines.extend(block.lines)
                            prev.lines.sort(key=lambda l: (l.bbox[1], l.bbox[0]))
                            prev.bbox = (
                                min(prev.bbox[0], block.bbox[0]),
                                min(prev.bbox[1], block.bbox[1]),
                                max(prev.bbox[2], block.bbox[2]),
                                max(prev.bbox[3], block.bbox[3]),
                            )
                            joined = True
            if not joined:
                merged.append(block)
        col.blocks[:] = merged


def _split_straddling_blocks(layout: PageLayout) -> None:
    """Cut prose/bullet blocks spanning an emitted equation band.

    Grid is ground truth: a block whose lines lie both above and below an
    equation y-band in an overlapping x-range straddles placed math. Emit
    order would read the whole block before the equations. Split into
    head/tail blocks so natural y-order interleaves correctly. Only
    splits around equation bands with x-overlap; short blocks and
    non-overlapping bands never qualify.
    """
    for col in layout.columns:
        eq_bands = [
            (b.bbox[0], b.bbox[1], b.bbox[2], b.bbox[3])
            for b in col.blocks
            if b.kind == BlockKind.EQUATION_SET and b.lines
        ]
        if not eq_bands:
            continue
        out: list = []
        for block in col.blocks:
            if (
                block.kind not in (BlockKind.PROSE, BlockKind.BULLET_LIST)
                or len(block.lines) < EQUATION_BAND_MIN_LINES
            ):
                out.append(block)
                continue
            cut = None
            for ex0, ey0, ex1, ey1 in eq_bands:
                above = [ln for ln in block.lines if ln.bbox[3] <= ey0]
                below = [ln for ln in block.lines if ln.bbox[1] >= ey1]
                if not above or not below:
                    continue
                bx0 = min(ln.bbox[0] for ln in block.lines)
                bx1 = max(ln.bbox[2] for ln in block.lines)
                if min(bx1, ex1) - max(bx0, ex0) <= 0:
                    continue
                # Split at the first below-band line; lines overlapping the
                # band stay with the head (never cut inside a line).
                idx = next(i for i, ln in enumerate(block.lines) if ln.bbox[1] >= ey1)
                if 0 < idx < len(block.lines):
                    cut = idx
                    break
            if cut is None:
                out.append(block)
                continue
            from learning_platform.pipeline.document.models import Block as _Block

            for run in (block.lines[:cut], block.lines[cut:]):
                x0 = min(ln.bbox[0] for ln in run)
                y0 = min(ln.bbox[1] for ln in run)
                x1 = max(ln.bbox[2] for ln in run)
                y1 = max(ln.bbox[3] for ln in run)
                out.append(
                    _Block(
                        kind=block.kind,
                        lines=list(run),
                        bbox=(x0, y0, x1, y1),
                        grid_col=block.grid_col,
                        grid_row0=block.grid_row0,
                        grid_row1=block.grid_row1,
                        section=block.section,
                        role_confidence=block.role_confidence,
                    )
                )
        col.blocks[:] = out


def _split_mixed_blocks(layout: PageLayout) -> None:
    """Split visual blocks into role runs: bullet runs, math lines, prose.

    A visual block often mixes bullets, wrapped continuations, and display
    equations. Wrapped continuations (non-bullet line right after a bullet
    line: small gap plus lowercase start or deeper indent) rejoin their item;
    display-math lines and bullet-status changes open new blocks. Order is
    preserved; nothing is dropped.
    """
    for col in layout.columns:
        out: list[Block] = []
        for block in col.blocks:
            if (
                block.kind
                in (
                    BlockKind.FIGURE,
                    BlockKind.TABLE,
                    BlockKind.HEADING,
                    BlockKind.MATRIXED_GROUP,
                    BlockKind.LINED_FIELD_GROUP,
                )
                or not block.lines
            ):
                out.append(block)
                continue
            med_h = _median_line_height(block.lines, getattr(layout, "doc_units", None))
            runs: list[list] = [[block.lines[0]]]
            prev = block.lines[0]
            min_x0 = min(ln.bbox[0] for ln in block.lines)
            max_x1 = max(ln.bbox[2] for ln in block.lines)
            for ln in block.lines[1:]:
                gap = ln.bbox[1] - prev.bbox[3]
                if ln.is_display_math != prev.is_display_math or (
                    ln.bullet != "none" and prev.bullet == "none" and gap > rejoin_gap_ceil(med_h)
                ):
                    runs.append([ln])
                elif prev.bullet != "none" and ln.bullet == "none" and not ln.is_display_math:
                    # Possible wrapped continuation of the bullet item.
                    starts_lower = ln.text[:1].islower()
                    indented = ln.bbox[0] > prev.bbox[0] + rejoin_indent_bump(med_h)
                    # ...but a short centered line after a section gap is a
                    # lead-in/caption ("Here are some examples:"), not a wrap.
                    centered = (ln.bbox[0] - min_x0) > rejoin_span_left(med_h) and (
                        ln.bbox[2] - ln.bbox[0]
                    ) < centered_width(max_x1 - min_x0)
                    if (
                        gap <= cont_gap(med_h)
                        and (starts_lower or indented)
                        and not (centered and gap > rejoin_gap_ceil(med_h))
                    ):
                        runs[-1].append(ln)
                    else:
                        runs.append([ln])
                elif (
                    ln.bullet != prev.bullet
                    and ln.bullet != "none"
                    and prev.bullet != "none"
                    and gap > rejoin_gap_ceil(med_h)
                ):
                    runs.append([ln])
                else:
                    runs[-1].append(ln)
                prev = ln
            if len(runs) == 1 and block.kind != BlockKind.PROSE:
                out.append(block)
                continue
            for run in runs:
                kind = BlockKind.PROSE
                if all(ln.is_display_math for ln in run):
                    kind = BlockKind.EQUATION_SET
                elif any(ln.bullet != "none" for ln in run):
                    kind = BlockKind.BULLET_LIST
                x0 = min(ln.bbox[0] for ln in run)
                y0 = min(ln.bbox[1] for ln in run)
                x1 = max(ln.bbox[2] for ln in run)
                y1 = max(ln.bbox[3] for ln in run)
                out.append(
                    Block(
                        kind=kind,
                        lines=list(run),
                        bbox=(x0, y0, x1, y1),
                        role_confidence=block.role_confidence,
                    )
                )
        col.blocks[:] = out


def _enforce_list_heads(layout: PageLayout) -> None:
    """List-item discipline (D3): items come only from bullet lines.

    A BULLET_LIST block whose run opens with non-bullet lines (a prose
    head fused above the bullets, an orphan tail) splits: leading
    non-bullets become their own PROSE block instead of item 0. A run
    with no bullet lines at all was never a list — back to PROSE. Wrapped
    continuations and trailing tails are untouched (emit appends them to
    the previous item or resolve already split them).
    """
    for col in layout.columns:
        out: list[Block] = []
        for block in col.blocks:
            if block.kind != BlockKind.BULLET_LIST or not block.lines:
                out.append(block)
                continue
            first_bullet = next(
                (i for i, ln in enumerate(block.lines) if ln.bullet != "none"),
                None,
            )
            if first_bullet is None:
                block.kind = BlockKind.PROSE
                out.append(block)
                continue
            if first_bullet > 0:
                head, tail = block.lines[:first_bullet], block.lines[first_bullet:]
                x0 = min(ln.bbox[0] for ln in head)
                y0 = min(ln.bbox[1] for ln in head)
                x1 = max(ln.bbox[2] for ln in head)
                y1 = max(ln.bbox[3] for ln in head)
                out.append(
                    Block(
                        kind=BlockKind.PROSE,
                        lines=head,
                        bbox=(x0, y0, x1, y1),
                        role_confidence=block.role_confidence,
                    )
                )
                block.lines[:] = tail
                x0 = min(ln.bbox[0] for ln in tail)
                y0 = min(ln.bbox[1] for ln in tail)
                x1 = max(ln.bbox[2] for ln in tail)
                y1 = max(ln.bbox[3] for ln in tail)
                block.bbox = (x0, y0, x1, y1)
            out.append(block)
        col.blocks[:] = out


def _med_span_size(lines: list) -> float:
    sizes = sorted(s.size for ln in lines for s in ln.spans if s.size > 0)
    return sizes[len(sizes) // 2] if sizes else 0.0


def _merge_list_runs(layout: PageLayout) -> None:
    """Rejoin list runs segment split across blocks (D4).

    Segment splits runs at indent/style Evidence that also fires on
    nesting (top marker to sub marker), so one native list arrives as
    several adjacent BULLET_LIST blocks — each emitting its own list
    node, shattering the run. Wrapped continuations stranded in the
    next block's leading PROSE lines strand as orphan paragraphs the
    same way. Merge both cases back:

    * adjacent BULLET_LIST blocks with running-text gaps rejoin;
    * BULLET_LIST blocks separated only by EQUATION_SET blocks rejoin
      (side-by-side worked equations split one run across the gutter);
      the previous line must not end terminally — a list ending in a
      sentence does not continue past an equation;
    * a PROSE block right after a list gives up its leading
      marker-less run (tight gap, same size, compatible x0) to the
      list's tail — emit appends it to the open item.

    Only list-to-list and list-tail wraps merge: equation debris
    ([o =- (sub), 15 m/s (none)] PROSE runs), definition blocks, and
    numbered exercises never qualify, so math keeps its role. A wrap
    that opens daylight (wide gap, new size, far indent) stays its own
    paragraph — the rejoin Evidence mirrors _split_mixed_blocks'.
    """
    for col in layout.columns:
        if not col.blocks:
            continue
        med_h = _median_line_height(
            [ln for b in col.blocks for ln in b.lines], getattr(layout, "doc_units", None)
        )
        out: list[Block] = []
        for block in col.blocks:
            prev = out[-1] if out else None
            if (
                prev is not None
                and prev.kind == BlockKind.BULLET_LIST
                and block.kind == BlockKind.BULLET_LIST
            ):
                gap = block.bbox[1] - prev.bbox[3]
                sa, sb = _med_span_size(prev.lines), _med_span_size(block.lines)
                same_size = (
                    not (sa and sb) or abs(sa - sb) / max(sa, sb) <= MERGE_SAME_SIZE_DRIFT_FRAC
                )
                if -rejoin_gap_floor(med_h) <= gap <= cont_gap(med_h) and same_size:
                    prev.lines.extend(block.lines)
                    prev.bbox = (
                        min(prev.bbox[0], block.bbox[0]),
                        min(prev.bbox[1], block.bbox[1]),
                        max(prev.bbox[2], block.bbox[2]),
                        max(prev.bbox[3], block.bbox[3]),
                    )
                    continue
            if (
                block.kind == BlockKind.BULLET_LIST
                and block.lines
                and (prev is None or prev.kind != BlockKind.BULLET_LIST)
            ):
                anchor = None
                for cand in reversed(out):
                    if cand.kind == BlockKind.BULLET_LIST:
                        anchor = cand
                        break
                    if cand.kind != BlockKind.EQUATION_SET:
                        anchor = None
                        break
                if anchor is not None and anchor.lines:
                    tail, plast = block.lines[0], anchor.lines[-1]
                    if tail.bullet != "none":
                        gap = tail.bbox[1] - anchor.bbox[3]
                        sa, sb = _med_span_size(anchor.lines), _med_span_size(block.lines)
                        same_size = (
                            not (sa and sb)
                            or abs(sa - sb) / max(sa, sb) <= MERGE_SAME_SIZE_DRIFT_FRAC
                        )
                        prev_end = plast.text.rstrip()[-1:] if plast.text else ""
                        if (
                            -rejoin_gap_floor(med_h) <= gap <= cont_gap(med_h)
                            and same_size
                            and prev_end not in (".", "!", "?", ":", ";")
                        ):
                            anchor.lines.extend(block.lines)
                            anchor.bbox = (
                                min(anchor.bbox[0], block.bbox[0]),
                                min(anchor.bbox[1], block.bbox[1]),
                                max(anchor.bbox[2], block.bbox[2]),
                                max(anchor.bbox[3], block.bbox[3]),
                            )
                            continue
            if (
                prev is not None
                and prev.kind == BlockKind.BULLET_LIST
                and block.kind == BlockKind.PROSE
                and block.lines
                and not prev.lines[-1].is_display_math
            ):
                take: list = []
                for ln in block.lines:
                    if ln.bullet != "none" or ln.is_display_math:
                        break
                    take.append(ln)
                if take:
                    tail = prev.lines[-1]
                    gap = take[0].bbox[1] - tail.bbox[3]
                    sa, sb = _med_span_size([tail]), _med_span_size(take)
                    same_size = (
                        not (sa and sb) or abs(sa - sb) / max(sa, sb) <= MERGE_SAME_SIZE_DRIFT_FRAC
                    )
                    x_compat = abs(take[0].bbox[0] - tail.bbox[0]) <= rejoin_list_x(med_h)
                    # A wrap continuation keeps the item's indent (same or
                    # deeper x0) and continues the sentence: a term head at
                    # the body edge ('Tier 2 Vocabulary: ...' outdented
                    # past the bullet column) is a new thought, never a
                    # wrap. Coordinates + font, never content words.
                    x_left_ok = take[0].bbox[0] >= tail.bbox[0] - rejoin_list_left(med_h)
                    head_open = bool(_TERM_HEAD_RE.match(take[0].text.strip()))
                    if (
                        -rejoin_gap_floor(med_h) <= gap <= rejoin_gap_ceil(med_h)
                        and same_size
                        and x_compat
                        and x_left_ok
                        and not head_open
                    ):
                        prev.lines.extend(take)
                        prev.bbox = (
                            min(prev.bbox[0], take[0].bbox[0]),
                            min(prev.bbox[1], take[0].bbox[1]),
                            max(prev.bbox[2], take[-1].bbox[2]),
                            max(prev.bbox[3], take[-1].bbox[3]),
                        )
                        rest = block.lines[len(take) :]
                        if rest:
                            x0 = min(ln.bbox[0] for ln in rest)
                            y0 = min(ln.bbox[1] for ln in rest)
                            x1 = max(ln.bbox[2] for ln in rest)
                            y1 = max(ln.bbox[3] for ln in rest)
                            kind = (
                                BlockKind.BULLET_LIST
                                if any(ln.bullet != "none" for ln in rest)
                                else BlockKind.PROSE
                            )
                            out.append(
                                Block(
                                    kind=kind,
                                    lines=rest,
                                    bbox=(x0, y0, x1, y1),
                                    role_confidence=block.role_confidence,
                                )
                            )
                        continue
            out.append(block)
        col.blocks[:] = out


_RELATION_RE = re.compile(r"[=≠≤≥≈∝≡]")
_OPERATOR_EDGE_RE = re.compile(r"[=+\-−×÷*/∝≈<>≤≥≠≡]$")
_OPERATOR_START_RE = re.compile(r"^[=+\-−×÷*/∝≈<>≤≥≠≡]")


def _strip_text(ln) -> str:
    return ln.text.strip()


def _is_sentence(text: str) -> bool:
    """Generic sentence test (typography, never content).

    2+ letter-words plus terminal period reads as narration, not a
    displayed equation — even with an embedded relation
    ("no y-intercept (b = 0)."). Display math doesn't narrate.
    A trailing closer ("…0).") still counts as terminal.
    """
    t = (text or "").strip()
    tail = t.rstrip(")]}'\"")
    if not tail.endswith("."):
        return False
    # 2+ letter-words: equations rarely narrate ("F = kx" has one);
    # sentences do ("no y-intercept (b = 0)" has no+intercept).
    return len(re.findall(r"[A-Za-z]{2,}", tail[:-1])) >= 2


def _has_operands_both_sides(text: str) -> bool:
    """A displayed equation is relation + operands on BOTH sides.

    The old whole-text operand test passed 'F =' and '=→' (one side empty):
    singleton callouts promoted to equations, shattering prose. Splitting
    on the first relation and demanding ink on each side kills them while
    keeping 'tanθ = 8/6' and '‖F‖ = 25 N'.
    """
    parts = _RELATION_RE.split(text, maxsplit=1)
    if len(parts) != 2:
        return False
    scrub = lambda s: re.sub(r"[=≠≤≥≈∝≡+\-−×÷*/<>()\[\]{}\s]", "", s)
    return bool(scrub(parts[0])) and bool(scrub(parts[1]))


_LEADING_OP_RE = re.compile(r"^[=+\-−×÷*/∝<>≤≥≠≡]+\s*")


def _judge_text(text: str) -> str:
    """Judgment form of a candidate equation: strip ONE leading run of
    dangling operators (a wrapped equation tail like '= d - t = 5') so the
    both-sides test sees the first real relation. Lines not starting with
    an operator are returned unchanged — behavior is identical for them.
    Judgment only; the emitted text keeps its original spans.
    """
    return _LEADING_OP_RE.sub("", text or "", count=1)


def _grid_union_ok(a, c, row_rel=None) -> bool:
    """Grid bounds for any math-line union: same row, or the stacked
    whitelist (adjacent rows, same column, x-overlap decides columns).
    Refused only when BOTH rows carry relation ink — two display rows
    never stack (p6 v=/a=) unless an operator bridges — so a complete
    head keeps its relation-free fraction halves (W keeps its ½).
    Unplaced lines fall back to legacy geometry (None-safe)."""
    try:
        ar, cr = int(getattr(a, "grid_row", -1)), int(getattr(c, "grid_row", -1))
        ac, cc = int(getattr(a, "grid_col", -1)), int(getattr(c, "grid_col", -1))
    except Exception:  # noqa: BLE001 — unplaced lines use legacy gates
        return True
    if ar < 0 or cr < 0:
        return True
    if ar == cr:
        # Column bands can seam mid-equation; same-row joins stay
        # column-blind (gap + y-overlap prove the row).
        return True
    if abs(cr - ar) != 1:
        return False
    if ac >= 0 and cc >= 0 and ac != cc:
        return False
    if row_rel is not None:
        ra, rb = row_rel.get((ac, ar), False), row_rel.get((cc, cr), False)
    else:
        ra, rb = bool(_RELATION_RE.search(a.text or "")), bool(_RELATION_RE.search(c.text or ""))
    if ra and rb:
        ta, tb = (a.text or "").strip(), (c.text or "").strip()
        if _OPERATOR_EDGE_RE.search(ta) or _OPERATOR_START_RE.search(tb):
            return True
        return False
    return True


_PAGE_NUMBER_RE = re.compile(r"^\s*(?:\d{1,4}|Page\s*:?\s*\d+)\s*$", re.IGNORECASE)


def _split_ink_row_bullets(layout: PageLayout) -> None:
    """Unbundle bulleted lines sharing a row with math ink (placement).

    A list block spanning an equation row traps the equation's row-mates
    inside one node: the row can never card left-to-right (W stuck after
    its row instead of between ThisRel and IfW<0). Bulleted lines sharing
    a grid row with a math-flagged line get their own single-line
    BULLET_LIST blocks, so each row-mate becomes its own node with its
    own layout column. Pure-prose rows never split.
    """
    ink_rows: set = set()
    for b in layout.blocks_in_order():
        for ln in b.lines:
            if ln.is_display_math:
                r = int(getattr(ln, "grid_row", -1))
                if r >= 0:
                    ink_rows.add(r)
    if not ink_rows:
        return
    for col in layout.columns:
        out: list = []
        for block in col.blocks:
            if block.kind != BlockKind.BULLET_LIST or len(block.lines) < 2:
                out.append(block)
                continue
            if not any(
                ln.bullet != "none" and int(getattr(ln, "grid_row", -1)) in ink_rows
                for ln in block.lines
            ):
                out.append(block)
                continue
            cur: list = []

            def _flush() -> None:
                if cur:
                    x0 = min(ln.bbox[0] for ln in cur)
                    y0 = min(ln.bbox[1] for ln in cur)
                    x1 = max(ln.bbox[2] for ln in cur)
                    y1 = max(ln.bbox[3] for ln in cur)
                    out.append(
                        Block(
                            kind=BlockKind.BULLET_LIST,
                            lines=list(cur),
                            bbox=(x0, y0, x1, y1),
                            section=block.section,
                        )
                    )
                    cur.clear()

            for ln in block.lines:
                r = int(getattr(ln, "grid_row", -1))
                if ln.bullet != "none" and r in ink_rows:
                    _flush()
                    out.append(
                        Block(
                            kind=BlockKind.BULLET_LIST,
                            lines=[ln],
                            bbox=tuple(ln.bbox),
                            section=block.section,
                        )
                    )
                else:
                    cur.append(ln)
            _flush()
        col.blocks[:] = out


def _order_row_lines(layout: PageLayout) -> None:
    """Coordinate order for lines and blocks (final guarantee).

    Merges (_merge_list_runs, D5) concatenate lines from different blocks
    in y-order, which strands same-band mates x-inverted (W after IfW<0)
    and stacks whole blocks out of visual order. Adjacent pairs swap when
    they share a visual band (y-overlap, same test as segment's row sort)
    but run x-backwards, or when their vertical centers are clearly
    inverted (a tall equation spanning bands orders by its middle, not
    its top edge). Grid rows are advisory only; geometry decides. Blocks
    move by the same rule one level up, so row-mates become consecutive
    in emit order (the UI cards consecutive same-row items). Figure/table
    blocks never move (art placement belongs to the assembler).
    Fixpoint; only genuine inversions move.
    """

    def _needs_swap(a_box, b_box) -> bool:
        """True when b belongs before a: same visual band running
        x-backwards, or vertical centers clearly inverted (tall equation
        spanning bands orders by its middle, not its top edge)."""
        ha = a_box[3] - a_box[1]
        hb = b_box[3] - b_box[1]
        if min(ha, hb) <= 0:
            return False
        _gu = layout.grid_med_h or DEGENERATE_MED_H_PT
        _floor = (
            rejoin_swap_share(min(ha, hb))
            if min(ha, hb) > rejoin_swap_tall(_gu)
            else rejoin_swap_floor(_gu)
        )
        if min(a_box[3], b_box[3]) - max(a_box[1], b_box[1]) >= max(
            _floor, rejoin_swap_share(min(ha, hb))
        ):
            return b_box[0] < a_box[0] - pair_daylight(min(ha, hb))
        return (b_box[1] + b_box[3]) / 2.0 < (a_box[1] + a_box[3]) / 2.0 - pair_daylight(
            min(ha, hb)
        )

    for col in layout.columns:
        for block in col.blocks:
            moved = True
            while moved:
                moved = False
                for i in range(len(block.lines) - 1):
                    a, b = block.lines[i], block.lines[i + 1]
                    if _needs_swap(a.bbox, b.bbox):
                        block.lines[i], block.lines[i + 1] = b, a
                        moved = True
        # Block level: same coordinate rule, one level up. Figure/table
        # blocks never move (art placement belongs to the assembler).

        def _bbox(b) -> tuple | None:
            from learning_platform.pipeline.document.models import BlockKind

            if not b.lines or b.kind in (BlockKind.FIGURE, BlockKind.TABLE):
                return None
            xs0 = min(ln.bbox[0] for ln in b.lines)
            ys0 = min(ln.bbox[1] for ln in b.lines)
            xs1 = max(ln.bbox[2] for ln in b.lines)
            ys1 = max(ln.bbox[3] for ln in b.lines)
            return (xs0, ys0, xs1, ys1)

        moved = True
        while moved:
            moved = False
            for i in range(len(col.blocks) - 1):
                a, b = col.blocks[i], col.blocks[i + 1]
                ba, bb = _bbox(a), _bbox(b)
                if ba is None or bb is None:
                    continue
                if _needs_swap(ba, bb):
                    col.blocks[i], col.blocks[i + 1] = b, a
                    moved = True


def _is_equation_fragment(ln) -> bool:
    """True when a non-math line may be equation payload (D5 admission).

    Relation-less, not a sentence, fewer than two ordinary words
    (narration like 'as area under the curve' never qualifies), and
    carrying equation ink: a marked script, a digit, a non-ASCII glyph,
    or an operator. Word counting skips math alphanumerics (U+1D400
    never matches [A-Za-z]) so 'mv'/'K' stay ink, not words.
    """
    t = ln.text or ""
    if not t.strip() or _RELATION_RE.search(t):
        return False
    if _is_sentence(t):
        return False
    if len(re.findall(r"[A-Za-z]{3,}", t)) >= 2:
        return False
    for s in ln.spans:
        if not s.text.strip():
            continue
        if getattr(s, "script_role", "none") in ("sub", "super"):
            return True
        for ch in s.text:
            if ch.isdigit() or ord(ch) > 127 or ch in "+-−×÷*/^_":
                return True
    return False


def _reclaim_orphan_stubs(layout: PageLayout) -> None:
    """Move touching stubs back to their sentence's column.

    Column banding strands short fragments in a neighboring band (the
    's' denominator at x=433 centers in the far-right band while its
    sentence lives at x=144–430). A lone stub (single line, ≤8 chars,
    non-bullet, non-math) that y-overlaps and x-touches (gap ≤ 4pt) a
    prose line in another column belongs to that sentence: move it there
    (x-ordered), drop the emptied block. Genuine two-column layouts never
    touch across bands (~40pt gutters), so the rule cannot misfire there.
    A stub stacked INSIDE its sentence's span and band (subscript 'b'
    under '...tip of the F', denominator 's' under its value) is the
    same phenomenon without the touch: containment plus a non-terminal
    sentence and a lowercase fragment head proves the join. Stubs stay
    math-free throughout (a math-flagged singleton belongs to equation
    assembly, never prose).
    """
    for col in layout.columns:
        for block in col.blocks:
            if block.kind != BlockKind.PROSE or len(block.lines) != 1:
                continue
            stub = block.lines[0]
            if stub.bullet != "none" or stub.is_display_math:
                continue
            if len(stub.text.strip()) > FRAG_TEXT_MAX_LEN or not stub.text.strip():
                continue
            # Figure-edge words stay with their band: a stub overlapping
            # figure art (expanded by half its own height, never points)
            # is art-adjacent ink, not a stranded sentence fragment.
            _sh = max(stub.bbox[3] - stub.bbox[1], 0.1)
            _hit = False
            for _fb in [b.bbox for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]:
                if (
                    stub.bbox[0] < _fb[2] + stub_fig_slack(_sh)
                    and stub.bbox[2] > _fb[0] - stub_fig_slack(_sh)
                    and stub.bbox[1] < _fb[3] + stub_fig_slack(_sh)
                    and stub.bbox[3] > _fb[1] - stub_fig_slack(_sh)
                ):
                    _hit = True
                    break
            if _hit:
                continue
            head = stub.text.strip()[:1]
            head_ok = not head.isalpha() or head.islower()
            best: tuple = (None, None, float("inf"))
            contained = None
            for ocol in layout.columns:
                if ocol is col:
                    continue
                for ob in ocol.blocks:
                    if ob.kind != BlockKind.PROSE or not ob.lines:
                        continue
                    for ln in ob.lines:
                        if ln.bullet != "none" or ln.is_display_math:
                            continue
                        y_ov = min(stub.bbox[3], ln.bbox[3]) - max(stub.bbox[1], ln.bbox[1])
                        h_min = min(stub.bbox[3] - stub.bbox[1], ln.bbox[3] - ln.bbox[1])
                        if h_min > 0 and y_ov > seam_y_overlap(h_min):
                            gap = min(
                                abs(stub.bbox[0] - ln.bbox[2]), abs(ln.bbox[0] - stub.bbox[2])
                            )
                            if gap <= orphan_gap(h_min) and gap < best[2]:
                                best = (ob, ln, gap)
                        if (
                            contained is None
                            and head_ok
                            and (ln.text.rstrip()[-1:] or "") not in (".", "!", "?", ":", ";")
                            and (
                                stub.bbox[0] >= ln.bbox[0] - rejoin_contain_back(h_min)
                                and stub.bbox[2] <= (ln.bbox[2] + rejoin_contain_fwd(h_min))
                                and stub.bbox[1] < ln.bbox[3]
                                and stub.bbox[3] > ln.bbox[1]
                            )
                        ):
                            contained = ob
            target, _, _ = best
            if target is None:
                target = contained
            if target is None:
                continue
            target.lines.append(stub)
            target.lines.sort(key=lambda l: (l.bbox[1], l.bbox[0]))
            x0 = min(l.bbox[0] for l in target.lines)
            y0 = min(l.bbox[1] for l in target.lines)
            x1 = max(l.bbox[2] for l in target.lines)
            y1 = max(l.bbox[3] for l in target.lines)
            target.bbox = (x0, y0, x1, y1)
            block.lines.clear()


_TERM_HEAD_RE = re.compile(r"^[A-Za-z][^:\n]{0,40}:\s+\S")


def _leading_bold(ln) -> bool:
    for s in ln.spans:
        if s.text.strip():
            return bool(s.is_bold)
    return False


def _all_bold(ln) -> bool:
    inky = [s for s in ln.spans if s.text.strip()]
    return bool(inky) and all(s.is_bold for s in inky)


def _split_at_frame_walls(layout: PageLayout, frames: list) -> None:
    """Split wall-straddling lines at border-frame verticals.

    A frame's outer vertical edge running through a line's x-range
    (with y-overlap, frame tall vs the line per frame_wall_splits)
    proves the line fuses two frames' ink: spans partition by wall
    into fragments, one per side. Model copies (flags ride along);
    unsplittable lines stay whole — splitting never drops ink.
    """
    import bisect

    for col in layout.columns:
        for block in col.blocks:
            out = []
            for ln in block.lines:
                try:
                    x0, y0, x1, y1 = (float(v) for v in ln.bbox)
                    lh = y1 - y0
                except (TypeError, ValueError, IndexError):
                    out.append(ln)
                    continue
                try:
                    from learning_platform.pipeline.document.tables import (
                        frame_wall_splits as _walls,
                    )

                    walls = _walls(ln.bbox, frames, lh)
                except Exception:  # noqa: BLE001 — keep whole line
                    walls = []
                if not walls:
                    out.append(ln)
                    continue
                groups: dict[int, list] = {}
                for s in list(getattr(ln, "spans", []) or []):
                    try:
                        bb = s.bbox
                        cx = (float(bb[0]) + float(bb[2])) / 2.0
                    except (TypeError, IndexError, AttributeError):
                        cx = x0
                    groups.setdefault(bisect.bisect_right(walls, cx), []).append(s)
                if len(groups) < 2:
                    out.append(ln)
                    continue
                for gi in sorted(groups):
                    g = groups[gi]
                    try:
                        xs = [float(s.bbox[0]) for s in g] + [float(s.bbox[2]) for s in g]
                        ys = [float(s.bbox[1]) for s in g] + [float(s.bbox[3]) for s in g]
                        out.append(
                            ln.model_copy(
                                update={
                                    "spans": g,
                                    "bbox": (min(xs), min(ys), max(xs), max(ys)),
                                }
                            )
                        )
                    except Exception:  # noqa: BLE001 — keep survivors
                        out.extend(g and [ln] or [])
            block.lines[:] = out


def _split_head_lines(layout: PageLayout) -> None:
    """Split term-head lines out of prose blocks (D3).

    A term head ('Tier 2 Vocabulary: ...', 'Mastery Objective(s): ...')
    opens with 'Term: definition' (or leading bold / larger size) at the
    body left edge while the previous line sits deeper (wrap/bullet
    indent): coordinates say new thought, font says head. Math lines are
    never heads (a bold math variable like 'd =' is equation debris, not
    a term). Leaving it in
    the block lets the wrap rejoin carry it upward or the list merge fuse
    it into the open item ('Explain ... Tier 2 Vocabulary: ...'). Same-x0
    heads ('Unit:' → 'NGSS:' → 'AP ...' all at the body edge) stay — no
    outdent, no split. Kinds follow _make_block (single all-bold short
    line → HEADING, bullet runs → BULLET_LIST, else PROSE).
    """
    for col in layout.columns:
        out: list[Block] = []
        for block in col.blocks:
            if block.kind != BlockKind.PROSE or len(block.lines) < 2:
                out.append(block)
                continue
            runs: list[list] = [[block.lines[0]]]
            for ln in block.lines[1:]:
                prev = runs[-1][-1]
                prev_size = _line_med_size(prev)
                head = (
                    ln.bullet == "none"
                    and not ln.is_display_math
                    and ln.bbox[0]
                    <= prev.bbox[0] - rejoin_head_outdent(layout.grid_med_h or DEGENERATE_MED_H_PT)
                    and (
                        bool(_TERM_HEAD_RE.match(ln.text.strip()))
                        or _leading_bold(ln)
                        or (prev_size > 0 and _line_med_size(ln) > rejoin_head_bump(prev_size))
                    )
                )
                if head:
                    runs.append([ln])
                else:
                    runs[-1].append(ln)
            if len(runs) == 1:
                out.append(block)
                continue
            for run in runs:
                if (
                    len(run) == 1
                    and run[0].bullet == "none"
                    and len(run[0].text.strip()) < REJOIN_HEADING_MAX_LEN
                    and _all_bold(run[0])
                ):
                    kind = BlockKind.HEADING
                elif any(ln.bullet != "none" for ln in run):
                    kind = BlockKind.BULLET_LIST
                else:
                    kind = BlockKind.PROSE
                x0 = min(ln.bbox[0] for ln in run)
                y0 = min(ln.bbox[1] for ln in run)
                x1 = max(ln.bbox[2] for ln in run)
                y1 = max(ln.bbox[3] for ln in run)
                out.append(
                    Block(
                        kind=kind,
                        lines=run,
                        bbox=(x0, y0, x1, y1),
                        role_confidence=block.role_confidence,
                    )
                )
        col.blocks[:] = out


def _rejoin_continuations(layout: PageLayout) -> None:
    """Merge wrap-tail blocks back into their paragraph (D4).
    A PROSE block that opens lowercase (or digit), sits within a line
    pitch of the previous paragraph, and continues body-measure text is
    a wrapped tail the column split orphaned ('is north.'). The previous
    line must not end terminally (a period ends the sentence; anything
    else continues it). Multi-line tails merge whole (a paragraph split
    mid-flow); an intervening figure, equation set, or debris heading
    does not break the sentence (text wrapping around embedded symbols,
    side-by-side equation debris) — but an intervening prose, list, or
    table block does, as does a real heading. Cross-block by necessity —
    segment cannot see the sentence across the break — but
    evidence-gated: lowercase start is rare except in continuations.
    """
    # Punctuation debris never carries equation structure: a lone ','
    # or '.' flagged math (stacked-fraction fallout) would veto every
    # prose merge around it and split back off after one. Demote
    # single-char wrapping punctuation in flow blocks so the sentence
    # gates see the words; operators, symbols, and equation-set members
    # keep their flags (assembly still owns them).
    for col in layout.columns:
        for block in col.blocks:
            if block.kind != BlockKind.PROSE:
                continue
            for ln in block.lines:
                t = ln.text.strip()
                if ln.is_display_math and len(t) == 1 and t in ",.;:'\"()[]":
                    ln.is_display_math = False
    for col in layout.columns:
        heights = sorted(
            ln.bbox[3] - ln.bbox[1]
            for b in col.blocks
            for ln in b.lines
            if ln.bbox[3] > ln.bbox[1]
        )
        med_h = page_med(
            heights, getattr(layout, "doc_units", None), "unit_line", DEGENERATE_MED_H_PT
        )
        band_w = max(col.x1 - col.x0, 1.0)
        merged: list[Block] = []
        just_merged: set[int] = set()  # blocks extended this pass: their
        # short last line is proven tail, not a distinct short thought.
        for block in col.blocks:
            if (
                block.kind == BlockKind.PROSE
                and block.lines
                and not block.labels
                and all(ln.bullet == "none" and not ln.is_display_math for ln in block.lines)
            ):
                # Nearest clean PROSE block back, over transparent blocks.
                skipped: list[Block] = []
                prev = None
                for cand in reversed(merged):
                    if cand.kind == BlockKind.PROSE:
                        if cand.lines and all(
                            ln.bullet == "none" and not ln.is_display_math for ln in cand.lines
                        ):
                            prev = cand
                        break
                    if cand.kind in (BlockKind.FIGURE, BlockKind.EQUATION_SET):
                        skipped.append(cand)
                        continue
                    if (
                        cand.kind == BlockKind.HEADING
                        and len(cand.lines) == 1
                        and len(cand.lines[0].text.strip()) < HEAD_SINGLE_MAX_LEN
                    ):
                        skipped.append(cand)
                        continue
                    break
                if prev is not None:
                    ok = True
                    for s in skipped:
                        _head_pad = rejoin_contain_fwd(med_h)
                        if s.kind == BlockKind.HEADING and not (
                            s.bbox[2] <= prev.bbox[0] - _head_pad
                            or s.bbox[0] >= prev.bbox[2] + _head_pad
                        ):
                            # A head inside the paragraph measure is a real
                            # head ('Example:'), never debris — no merge.
                            # Debris ('a' variable beside the text) sits
                            # x-disjoint and is transparent.
                            ok = False
                    ln = block.lines[0]
                    plast = prev.lines[-1]
                    gap = ln.bbox[1] - plast.bbox[3]
                    # Wrap evidence reads the text START: a leading comma
                    # or paren ('..., how far', '(there is no ...') wraps
                    # like a lowercase word, so the case test runs on the
                    # first alnum past wrapping punctuation. Math openers
                    # ('= d = ...') are equation debris, never wraps: only
                    # wrapping punct is skipped, never operators. Numbered
                    # heads ('1. ...') are tested on the raw start above
                    # and never reach here. The class includes whitespace
                    # so ', word' tails match (a comma alone never starts
                    # a wrap; the first alnum past wrapping punctuation
                    # plus whitespace is what continues the sentence).
                    _m = re.match(r"[,;:'\"()\[\]\s]*(\w)", ln.text.strip(), re.UNICODE)
                    tail_start = _m.group(1) if _m else ""
                    prev_end = plast.text.rstrip()[-1:] if plast.text else ""
                    # A line ending in ':' is a term head ('magnitude:'),
                    # never a wrap tail — joining it upward fuses two
                    # dictionary entries.
                    tail_is_head = ln.text.rstrip().endswith(":")
                    # So is a line OPENING with one ('velocity of a fluid:
                    # ...' after 'flow: ...'): a wrap continues a sentence,
                    # never opens with 'term: definition'. Mirror of the
                    # above. Numbered openers ('1. ...', 'a) ...') head new
                    # items, never continue a sentence.
                    tail_opens_head = bool(
                        re.match(r"^[A-Za-z][^:\n]{0,40}:\s+\S", ln.text.strip())
                    ) or bool(
                        # Short markers only ('1.', 'a)', 'iv)'): a full
                        # word with a period ('difficult. The ...') opens a
                        # sentence, never a list item.
                        re.match(r"^\s*\(?[0-9A-Za-z]{1,3}[.)]\s+\S", ln.text.strip())
                    )
                    span_ok = (
                        prev.bbox[0] - rejoin_span_left(med_h)
                        <= ln.bbox[0]
                        <= prev.bbox[2] + rejoin_span_right(med_h)
                    )
                    indent_ok = abs(ln.bbox[0] - prev.bbox[0]) <= rejoin_indent(med_h) or (
                        abs(ln.bbox[0] - plast.bbox[0]) <= rejoin_indent(med_h)
                    )
                    # Distinct-line veto (short / centered / typography):
                    # a prev line that never filled its band measure is
                    # complete, not wrapping — joining it upward fuses two
                    # distinct thoughts. Plain length ratio, band-relative.
                    # Exempt only proven tails: a block extended this pass
                    # already demonstrated continuation, so its short last
                    # line is tail, not a boundary. Fonts must match
                    # (dominant size within 15%, same bold flag): a
                    # typography change is a role change, either direction.
                    # Centered short lines are titles/captions, never wrap
                    # parts, either direction. Prose joins only — math/list/
                    # table paths are fenced out above by kind, and the
                    # stacked branch below is untouched.
                    band_w = max(col.x1 - col.x0, 1.0)
                    band_cx = (col.x0 + col.x1) / 2.0
                    prev_short = (plast.bbox[2] - plast.bbox[0]) < fill_short(band_w)
                    tail_short = (ln.bbox[2] - ln.bbox[0]) < fill_short(band_w)

                    def _voice(l: Line) -> tuple:
                        size, bold, font, best_len = 0.0, False, "", -1
                        for s in l.spans or []:
                            if len(s.text or "") > best_len:
                                best_len = len(s.text or "")
                                size = float(s.size or 0.0)
                                bold = bool(getattr(s, "is_bold", False)) or (
                                    "bold" in str(getattr(s, "font", "") or "").lower()
                                )
                                font = str(getattr(s, "font", "") or "")
                        return size, bold, font

                    _psz, _pbold, _pfont = _voice(plast)
                    _tsz, _tbold, _tfont = _voice(ln)
                    fonts_differ = (
                        _psz > 0
                        and _tsz > 0
                        and max(_psz, _tsz) / max(min(_psz, _tsz), 0.1) > REJOIN_FONT_RATIO_MAX
                    ) or (_pbold != _tbold)
                    prev_centered = prev_short and abs(
                        (plast.bbox[0] + plast.bbox[2]) / 2.0 - band_cx
                    ) <= center_tol(band_w)
                    tail_centered = tail_short and abs(
                        (ln.bbox[0] + ln.bbox[2]) / 2.0 - band_cx
                    ) <= center_tol(band_w)
                    distinct_veto = (
                        (prev_short and id(prev) not in just_merged)
                        or fonts_differ
                        or prev_centered
                        or tail_centered
                    )
                    if gap < 0.0:
                        # Same-band wrap around an embedded figure (symbols
                        # mid-line): the figure bridges the x-gap (text runs
                        # into its left edge and resumes past its right),
                        # so x-disjoint text still continues one sentence.
                        # Without a bridging figure, same-band x-disjoint
                        # text is side-by-side columns, never a wrap.
                        narrow = min(ln.bbox[2] - ln.bbox[0], plast.bbox[2] - plast.bbox[0])
                        x_ov = min(ln.bbox[2], plast.bbox[2]) - max(ln.bbox[0], plast.bbox[0])
                        fig_spans = [
                            (s.bbox[0], s.bbox[2]) for s in skipped if s.kind == BlockKind.FIGURE
                        ]
                        _bridge = rejoin_fig_bridge(med_h)
                        bridged = (
                            skipped
                            and fig_spans
                            and all(s.kind == BlockKind.FIGURE for s in skipped)
                            and plast.bbox[2] >= min(f[0] for f in fig_spans) - _bridge
                            and ln.bbox[0] <= max(f[1] for f in fig_spans) + _bridge
                            and plast.bbox[2] < ln.bbox[0]
                        )
                        band_wrap = (
                            skipped
                            and narrow > 0
                            and gap >= rejoin_wrap_gap_min(med_h)
                            and (x_ov >= wrap_xoverlap(narrow) or bridged)
                        )
                    else:
                        band_wrap = False
                    if (
                        ok
                        and tail_start
                        and (tail_start.islower() or tail_start.isdigit())
                        and not tail_is_head
                        and not tail_opens_head
                        and ((0.0 <= gap <= cont_gap(med_h)) or band_wrap)
                        and (span_ok or indent_ok)
                        # A terminal prev only stops the join when the
                        # author broke deliberately: short line (space
                        # left) + fullstop. A full-measure line ending
                        # in a period with a lowercase tail is
                        # abbreviation ink ("e.g."), not a stop.
                        and not (prev_end in (".", "!", "?", ":", ";") and prev_short)
                        and not distinct_veto
                    ):
                        prev.lines.extend(block.lines)
                        just_merged.add(id(prev))
                        prev.bbox = (
                            min(prev.bbox[0], block.bbox[0]),
                            min(prev.bbox[1], block.bbox[1]),
                            max(prev.bbox[2], block.bbox[2]),
                            max(prev.bbox[3], block.bbox[3]),
                        )
                        continue
            # Stacked debris ('b' subscript under '...tip of the F', 's'
            # denominator under its sentence) belongs to the sentence it
            # stacks onto even when that sentence is plain prose: the
            # geometry (suffix-past-end or inside-band) plus a
            # non-terminal previous line proves the join. Prose prevs
            # only reach the stacked branch below — the operator-led
            # branch stays equation-only (a display equation after intro
            # text is its own node, never a wrap tail).
            prev_is_math = bool(
                merged
                and (
                    merged[-1].kind == BlockKind.EQUATION_SET
                    or (
                        merged[-1].kind == BlockKind.PROSE
                        and merged[-1].lines
                        and all(l.is_display_math for l in merged[-1].lines)
                    )
                )
            )
            prev_is_clean_prose = bool(
                merged
                and merged[-1].kind == BlockKind.PROSE
                and merged[-1].lines
                and all(ln.bullet == "none" and not ln.is_display_math for ln in merged[-1].lines)
            )
            if merged and len(block.lines) >= 1 and not block.labels:
                # Dangling equation tail ('+ 0.4444' under 'y = x') or a
                # demoted subscript shard ('2', 'y' the relation gate
                # dropped): the merge gate decides kind only at the end,
                # so the live signal is all-math lines, not the
                # not-yet-assigned EQUATION_SET kind (the kind check alone
                # is a dead branch — finalize_roles runs last).
                ln = block.lines[0]
                prev = merged[-1]
                gap = ln.bbox[1] - prev.bbox[3]
                x_ov = min(prev.bbox[2], ln.bbox[2]) - max(prev.bbox[0], ln.bbox[0])
                # Narrow on purpose: a math flag alone must not fuse two
                # display equations ('dx = vxt' after 'd = v t...' is the
                # next equation, not a tail). Tails dangle an operator
                # at the break or are tiny subscript debris.
                op_start = bool(re.match(r"^[=+\-−×÷*/^]", ln.text.strip()))
                op_end = (
                    bool(re.search(r"[=+\-−×÷*/∝<>≤≥≠]$", prev.lines[-1].text.strip()))
                    if prev.lines
                    else False
                )
                tiny = len(ln.text.strip()) <= TINY_SHARD_MAX_LEN and ln.text.strip().isalnum()
                math_led = ln.is_display_math and (op_start or op_end or tiny)
                # Band-touch, not daylight gap: stacked sub/superscript
                # debris lives INSIDE the equation's y-band (negative
                # gap), dangling operators just below it. Either way the
                # line touches the previous block's band with x-overlap.
                touches = (
                    ln.bbox[1] <= prev.bbox[3] + touches_gap(med_h) and ln.bbox[3] >= prev.bbox[1]
                )
                if len(block.lines) == 1 and x_ov > 0 and touches and math_led and prev_is_math:
                    prev.lines.append(ln)
                    x0 = min(prev.bbox[0], ln.bbox[0])
                    y0 = min(prev.bbox[1], ln.bbox[1])
                    x1 = max(prev.bbox[2], ln.bbox[2])
                    y1 = max(prev.bbox[3], ln.bbox[3])
                    prev.bbox = (x0, y0, x1, y1)
                    continue
                # Stacked-fraction tail block ('s' denominator + its wrap
                # lines stranded as one block): the head fragment sits
                # stacked under the sentence's last line, not at paragraph
                # indent — geometry, not indent, proves the join. Merge the
                # whole tail; ink is never dropped. The sentence may sail
                # past side debris ordered between (subscript shards filed
                # after full-width text): nearest band-sharing clean prose
                # wins, structure (tables, lists, heads) stops the search.
                head = ln.text.strip()
                cands: list = []
                if (prev_is_math or prev_is_clean_prose) and prev.lines:
                    cands.append((prev, prev.lines[-1]))
                if not prev_is_math:
                    seen = 0
                    for cand in reversed(merged):
                        if cand.kind in (
                            BlockKind.TABLE,
                            BlockKind.BULLET_LIST,
                            BlockKind.HEADING,
                        ):
                            break
                        if (
                            cand.kind == BlockKind.PROSE
                            and cand.lines
                            and all(
                                l.bullet == "none" and not l.is_display_math for l in cand.lines
                            )
                        ):
                            for sl in cand.lines:
                                if (
                                    sl.bbox[1] < ln.bbox[3]
                                    and sl.bbox[3] > ln.bbox[1]
                                    and all(sl is not pl for _, pl in cands)
                                ):
                                    cands.append((cand, sl))
                        seen += 1
                        if seen > DEDUPE_SEEN_CAP:
                            break
                attached = False
                # Prose homes keep prose ink: a math-flagged fragment would
                # be re-split into its own equation node (same scatter, new
                # type) — math fragments assemble with math prevs only.
                prose_frag_ok = not any(l.is_display_math for l in block.lines)
                for cblock, pl in cands:
                    if cblock.kind == BlockKind.PROSE and not prose_frag_ok:
                        continue
                    # Stacked denominator INSIDE the sentence span ('s'
                    # under 'm' at x=433 inside x=162-437): the classic
                    # suffix test needs the shard past the line end, which
                    # misses these.
                    stacked_inside = (
                        len(head) <= FRAG_HEAD_MAX_LEN
                        and ln.bbox[0] >= pl.bbox[0] - rejoin_contain_back(med_h)
                        and ln.bbox[2] <= pl.bbox[2] + rejoin_contain_fwd(med_h)
                        and ln.bbox[1] < pl.bbox[3]
                        and ln.bbox[3] > pl.bbox[1]
                    )
                    frag_head = (
                        len(head) <= FRAG_HEAD_MAX_LEN
                        and (not head or not head[0].isalpha() or head[0].islower())
                        and not any(
                            l.is_display_math and len(l.text.strip()) > 2 for l in block.lines
                        )
                        and not any(l.bullet != "none" for l in block.lines)
                        and (_is_stacked_suffix(pl.bbox, ln.bbox, len(head)) or stacked_inside)
                        # Same authorial-intent rule as the wrap join: a
                        # terminal home line only refuses the fragment
                        # when the stop was deliberate (short line, space
                        # left). A full-measure line ending in a period
                        # with fragment ink inside its span is
                        # abbreviation ink ("e.g."), not a stop.
                        and not (
                            (pl.text.rstrip()[-1:] or "") in (".", "!", "?", ":", ";")
                            and (pl.bbox[2] - pl.bbox[0]) < fill_short(band_w)
                        )
                    )
                    if frag_head:
                        cblock.lines.extend(block.lines)
                        cblock.lines.sort(key=lambda l: (l.bbox[1], l.bbox[0]))
                        cblock.bbox = (
                            min(cblock.bbox[0], block.bbox[0]),
                            min(cblock.bbox[1], block.bbox[1]),
                            max(cblock.bbox[2], block.bbox[2]),
                            max(cblock.bbox[3], block.bbox[3]),
                        )
                        attached = True
                        break
                if attached:
                    continue
            merged.append(block)
        col.blocks[:] = merged


def _coalesce_formula_blocks(layout: PageLayout) -> None:
    """Promote short-line formula regions to equation candidacy (D5).

    A display formula shattered into single-token native lines ('t',
    'an', 'tan', '53.1', 'θ', '→', '=') reads as prose shards and math
    shards interleaved — splitting on math-status can never reassemble
    it. When a whole PROSE block is short lines (≤15 chars), carries math
    evidence somewhere (symbol ink, hint glyphs, math shards), holds no
    sentence, and overlaps no figure art, the block IS one formula: mark
    every line display-math so the merge gate assembles it. The relation
    gate still decides equation vs labels; caption stacks ('5N' over
    art, bullet lists) never qualify.
    """
    figs = [b.bbox for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]
    for block in layout.blocks_in_order():
        if block.kind != BlockKind.PROSE or len(block.lines) < 2:
            continue
        if any(len(ln.text.strip()) > FORMULA_LINE_MAX_LEN for ln in block.lines):
            continue
        if any(_is_prose_with_inline_math(ln.text) for ln in block.lines):
            continue
        if any(_is_sentence(ln.text) for ln in block.lines):
            continue
        if not any(
            ln.is_display_math
            or ln.symbol_ink
            or MATH_HINT_RE.search(ln.text)
            or _looks_like_math(ln.text.strip())
            for ln in block.lines
        ):
            continue
        if any(
            any(_overlap(ln.bbox, fb) > ART_OVERLAP_RATIO for fb in figs) for ln in block.lines
        ):
            continue
        for ln in block.lines:
            ln.is_display_math = True


def _coalesce_same_y_row_shards_grid(layout):
    figs = [b.bbox for b in layout.blocks_in_order() if b.kind.value == "figure"]
    shards = []
    for b in layout.blocks_in_order():
        if not b.lines or len(b.lines) != 1:
            continue
        if b.kind.value not in ("prose", "table"):
            continue
        ln = b.lines[0]
        if ln.bullet != "none":
            continue
        _wide_cut = int(wide_line(layout.grid_med_h or DEGENERATE_MED_H_PT))
        if len(ln.text.strip()) > _wide_cut:  # 2x median width via profile
            continue

        from learning_platform.pipeline.document.detect import MATH_HINT_RE
        from learning_platform.pipeline.document.resolve import (
            _has_operands_both_sides,
            _is_sentence,
            _looks_like_math,
            _overlap,
        )

        if _is_sentence(ln.text):
            continue
        if any(_overlap(ln.bbox, fb) > ART_OVERLAP_RATIO for fb in figs):
            continue
        shards.append((b, ln))
    from collections import defaultdict

    by_grid = defaultdict(list)
    for b, ln in shards:
        by_grid[int(getattr(ln, "grid_row", -1))].append((b, ln))
    for grid_row, group in by_grid.items():
        if grid_row < 0 or len(group) < 2:
            continue
        cols = [int(getattr(ln, "grid_col", -1)) for _, ln in group]
        if max(cols) - min(cols) < 1:
            continue
        if not any("=" in (ln.text or "") for _, ln in group):
            continue
        if (
            sum(
                1
                for _, ln in group
                if ln.symbol_ink
                or MATH_HINT_RE.search(ln.text or "")
                or _looks_like_math(ln.text.strip())
                or "=" in (ln.text or "")
            )
            < 2
        ):
            continue
        if sum(1 for _, ln in group if _has_operands_both_sides(ln.text or "")) >= 2:
            continue
        for ob, oln in group:
            oln.is_display_math = True
            oln.symbol_ink = True


def _strip_display_head(ln) -> tuple | None:
    """Split leading prose + trailing coda off a display-math line.

    ``equation to be in y = mx + b form?`` becomes head (prose)
    ``equation to be in``, math ``y = mx + b``, tail (prose) ``form?`` —
    spans are regrouped, never reworded, so original spacing survives.
    Only fires when the head holds >=2 ordinary words with no relation
    ink, the middle is a complete equation (relation with operands on
    both sides), and the tail is a short coda (<=2 words). Genuine
    equations open with math ink; inline mentions have empty heads or
    long narrating tails — both keep the line whole.
    Returns ``(head | None, math, tail | None)``; ``None`` = keep whole.
    """
    spans = list(getattr(ln, "spans", []) or [])
    if not spans:
        return None
    try:
        body = max((s.size for s in spans if s.text.strip()), default=0.0)
    except Exception:  # noqa: BLE001 — no sizes, no strip
        body = 0.0

    def _prose_span(s) -> bool:
        t = str(getattr(s, "text", "") or "")
        if not t.strip() or _RELATION_RE.search(t):
            return False
        if len(re.findall(r"[A-Za-z]{2,}", t)) < 1:
            return False
        f = str(getattr(s, "font", "") or "")
        if "Symbol" in f or "Math" in f or "Cambria" in f:
            return False
        if bool(getattr(s, "is_italic", False)):
            return False
        try:
            if body and float(s.size or 0) < dom_size_floor(body):
                return False
        except Exception:  # noqa: BLE001 — size probe is best effort
            pass
        return getattr(s, "script_role", "none") == "none"

    n = len(spans)
    i = 0
    while i < n and (not str(spans[i].text or "").strip() or _prose_span(spans[i])):
        i += 1
    j = n - 1
    while j >= i and (not str(spans[j].text or "").strip() or _prose_span(spans[j])):
        j -= 1
    if i == 0 or j < i:
        return None
    head, run, tail = spans[:i], spans[i : j + 1], spans[j + 1 :]
    head_text = "".join(s.text for s in head)
    if len(re.findall(r"[A-Za-z]{2,}", head_text)) < 2:
        return None
    if _RELATION_RE.search(head_text) or _looks_like_math(head_text):
        return None
    tail_text = "".join(s.text for s in tail)
    if tail_text.strip() and (
        _RELATION_RE.search(tail_text) or len(re.findall(r"[A-Za-z]{2,}", tail_text)) > 2
    ):
        return None
    run_text = "".join(s.text for s in run)
    if not _RELATION_RE.search(run_text) or not _has_operands_both_sides(run_text):
        return None
    if len(re.findall(r"[A-Za-z]{3,}", run_text)) >= 2:
        return None
    if not any(_RELATION_RE.search(str(getattr(s, "text", "") or "")) for s in run):
        return None
    from learning_platform.pipeline.document.models import Line as _Line

    y0, y1 = ln.bbox[1], ln.bbox[3]

    def _mk(ss, math: bool):
        if not ss:
            return None
        xs = [s.bbox[0] for s in ss] + [s.bbox[2] for s in ss]
        return _Line(
            spans=list(ss),
            bbox=(min(xs), y0, max(xs), y1),
            bullet="none",
            is_display_math=bool(math),
            symbol_ink=ln.symbol_ink,
            reading_index=ln.reading_index,
            stream_index=ln.stream_index,
            grid_col=int(getattr(ln, "grid_col", -1)),
            grid_row=int(getattr(ln, "grid_row", -1)),
        )

    return _mk(head, False), _mk(run, True), _mk(tail, False)


def _reclaim_row_fragments(layout: PageLayout) -> None:
    """Move row-band orphans into their equation line.

    Twin extraction strands ink beside its row: a lowered 't' filed as
    its own line next to its equation ('Δv/t' loses its denominator), a
    closing ')' stranded past the line end ('(...)(t' never closes), a
    subscript shard ('ave.') split off its base row ('v_ave. =' loses
    its head). A short line (few glyphs, no relation of its own, no
    full-size words) that shares a display-math line's y-band and sits
    inside its x-range (or touches its edge within half a line pitch)
    belongs to that equation: first drop spans duplicating the host's
    ink (same text, ≥80% box overlap — the same ink twice), then move
    survivors in with positional interleave (never a re-sort). Hosts are
    display-math lines only; word remainders and relation anchors never
    move. Emptied lines drop downstream. All geography is relative —
    bands, overlaps, and the host's own height — never points.
    """
    for col in layout.columns:
        for block in list(col.blocks):
            if block.kind != BlockKind.PROSE or block not in col.blocks:
                continue
            for frag in list(block.lines):
                if frag not in block.lines:
                    continue
                # Display-math shards ('ave.') ride along: only complete
                # equations stay out, and completeness is a relation, so
                # relation-bearing lines never move. Bullets never move.
                if frag.bullet != "none":
                    continue
                ftext = (frag.text or "").strip()
                if not ftext or len(ftext) > FRAG_TEXT_MAX_LEN:
                    continue
                if _RELATION_RE.search(ftext):
                    continue  # anchors keep their own node
                if not any((s.text or "").strip() for s in frag.spans):
                    continue
                _fh = max(frag.bbox[3] - frag.bbox[1], 0.1)
                best = None
                for ocol in layout.columns:
                    for ob in ocol.blocks:
                        if ob.kind in (
                            BlockKind.FIGURE,
                            BlockKind.TABLE,
                            BlockKind.HEADING,
                            BlockKind.MATRIXED_GROUP,
                            BlockKind.LINED_FIELD_GROUP,
                        ):
                            continue
                        for ln in ob.lines:
                            if ln is frag or not ln.is_display_math:
                                continue
                            if ln.bullet != "none":
                                continue
                            _gc1 = int(getattr(frag, "grid_col", -1))
                            _gc2 = int(getattr(ln, "grid_col", -1))
                            if _gc1 >= 0 and _gc2 >= 0 and _gc1 != _gc2:
                                continue
                            _h = max(ln.bbox[3] - ln.bbox[1], 0.1)
                            _yov = min(frag.bbox[3], ln.bbox[3]) - max(frag.bbox[1], ln.bbox[1])
                            if _yov <= frag_overlap(min(_fh, _h)):
                                continue
                            _ov = min(frag.bbox[2], ln.bbox[2]) - max(frag.bbox[0], ln.bbox[0])
                            _fw = max(frag.bbox[2] - frag.bbox[0], 0.1)
                            if _ov >= frag_overlap(_fw):
                                _score = 0.0
                            else:
                                _gap = (
                                    ln.bbox[0] - frag.bbox[2]
                                    if frag.bbox[0] >= ln.bbox[0]
                                    else frag.bbox[0] - ln.bbox[2]
                                )
                                if _gap < 0 or _gap > frag_overlap(max(_fh, _h)):
                                    continue
                                _score = _gap
                            if best is None or _score < best[0]:
                                best = (_score, ob, ln)
                if best is None:
                    continue
                _, host_block, host_line = best
                # Twin-dedupe inside the pair: drop fragment spans that
                # repeat the host's ink (same text, ≥80% box overlap).
                # Same glyph twice is one glyph; neighbors merely
                # touching ('t t') never overlap and always survive.
                _keep: list = []
                for s in frag.spans:
                    _st = (s.text or "").strip()
                    if not _st:
                        continue
                    _dup = False
                    try:
                        _sx0, _sy0, _sx1, _sy1 = (float(v) for v in s.bbox)
                    except (TypeError, ValueError):
                        _keep.append(s)
                        continue
                    _sa = max(_sx1 - _sx0, 0.0) * max(_sy1 - _sy0, 0.0)
                    for _h in host_line.spans:
                        if (_h.text or "").strip() != _st:
                            continue
                        try:
                            _hx0, _hy0, _hx1, _hy1 = (float(v) for v in _h.bbox)
                        except (TypeError, ValueError):
                            continue
                        _iw = min(_sx1, _hx1) - max(_sx0, _hx0)
                        _ih = min(_sy1, _hy1) - max(_sy0, _hy0)
                        if _iw <= 0 or _ih <= 0:
                            continue
                        _ha = max(_hx1 - _hx0, 0.0) * max(_hy1 - _hy0, 0.0)
                        if (
                            _sa > 0
                            and _ha > 0
                            and (_iw * _ih) >= LABEL_DEEP_COVER_FRAC * min(_sa, _ha)
                        ):
                            _dup = True
                            break
                    if not _dup:
                        _keep.append(s)
                if not _keep:
                    block.lines.remove(frag)
                    continue
                _rtext = "".join((s.text or "") for s in _keep)
                if len(_rtext.strip()) > WORD_REMAINDER_MAX_LEN or _RELATION_RE.search(_rtext):
                    continue
                _hmed = _line_med_size(host_line)
                if any(
                    re.fullmatch(r"[A-Za-z]{3,}", (s.text or "").strip() or " ")
                    and (s.size or 0) > frag_small(_hmed or 0.0)
                    for s in _keep
                    if (s.text or "").strip()
                ):
                    continue  # word remainders never move
                for s in _keep:
                    k = len(host_line.spans)
                    _tol = span_order_tol(max(getattr(s, "size", 0) or 0.0, 1.0))
                    while k > 0 and host_line.spans[k - 1].bbox[0] > s.bbox[0] + _tol:
                        k -= 1
                    host_line.spans.insert(k, s)
                host_line.bbox = (
                    min(host_line.bbox[0], frag.bbox[0]),
                    min(host_line.bbox[1], frag.bbox[1]),
                    max(host_line.bbox[2], frag.bbox[2]),
                    max(host_line.bbox[3], frag.bbox[3]),
                )
                host_block.bbox = (
                    min(host_block.bbox[0], block.bbox[0]),
                    min(host_block.bbox[1], block.bbox[1]),
                    max(host_block.bbox[2], block.bbox[2]),
                    max(host_block.bbox[3], block.bbox[3]),
                )
                block.lines.remove(frag)


def _split_math_anchors(layout: PageLayout) -> None:
    """Split equation ink off prose lines (preserve-or-promote).

    A math symbol (= etc.) is definite evidence — rescan neighbors for
    slipped math ink instead of demanding the whole line prove math.
    Absorb rule is ink-only: script-marked, small-size, symbol-font, or
    relation/operator spans; single text-font letters only when bridged
    between absorbed tokens. Stop at multi-letter text words and sentence
    punctuation. The absorbed run splits out as its own math line (same
    grid cell) and joins normal D5 assembly; remnants stay prose.
    False alarms (anchor with no math ink around it) dissolve.
    """
    import re as _re

    _anchor = _re.compile(r"[=≠≤≥≈∝+\-−×÷*/→]")
    for col in layout.columns:
        for block in col.blocks:
            if block.kind in (
                BlockKind.FIGURE,
                BlockKind.TABLE,
                BlockKind.HEADING,
                BlockKind.MATRIXED_GROUP,
                BlockKind.LINED_FIELD_GROUP,
            ):
                continue
            new_lines: list = []
            for ln in list(block.lines):
                if not ln.spans:
                    new_lines.append(ln)
                    continue
                if ln.is_display_math:
                    # Leading prose stays prose: a display line opening with
                    # ordinary words keeps its head (and short coda) outside
                    # the equation instead of absorbing them as math.
                    _parts = _strip_display_head(ln)
                    if _parts is None:
                        new_lines.append(ln)
                    else:
                        _h, _m, _t = _parts
                        if _h is not None:
                            new_lines.append(_h)
                        new_lines.append(_m)
                        if _t is not None:
                            new_lines.append(_t)
                    continue
                if not _anchor.search(ln.text or ""):
                    new_lines.append(ln)
                    continue
                if _is_sentence(ln.text or ""):
                    # A narrating sentence keeps its inline callout;
                    # trailing-head rescue handles non-sentences (p8).
                    # Still allow a trailing equation tail after a comma.
                    if not _re.search(r",\s*\S{1,8}\s*=?\s*$", ln.text or ""):
                        new_lines.append(ln)
                        continue
                try:
                    body = max((s.size for s in ln.spans if s.text.strip()), default=0.0)
                except Exception:
                    body = 0.0
                spans = list(ln.spans)

                def _core(i: int) -> bool:
                    s = spans[i]
                    t = str(getattr(s, "text", ""))
                    if not t.strip():
                        return False
                    if _anchor.search(t):
                        return True
                    if str(getattr(s, "script_role", "none")) in ("sub", "super", "arrow"):
                        return True
                    try:
                        if body and float(s.size or 0) < dom_size_floor(body):
                            return True
                    except Exception:
                        pass
                    f = str(getattr(s, "font", "") or "")
                    if "Symbol" in f or "Math" in f or "Cambria" in f:
                        return True
                    bare = t.strip()
                    if len(bare) == 1 and not bare.isalnum():
                        return True
                    return False

                # Locate anchor spans; expand each into a run.
                done = False
                for ai in range(len(spans)):
                    if not _anchor.search(str(getattr(spans[ai], "text", ""))):
                        continue
                    lo, hi = ai, ai
                    while lo - 1 >= 0:
                        t = str(getattr(spans[lo - 1], "text", ""))
                        bare = t.strip()
                        if _core(lo - 1):
                            lo -= 1
                            continue
                        if len(bare) == 1 and bare.isalpha() and lo - 2 >= 0 and _core(lo - 2):
                            lo -= 1
                            continue
                        break
                    while hi + 1 < len(spans):
                        t = str(getattr(spans[hi + 1], "text", ""))
                        bare = t.strip()
                        if _core(hi + 1):
                            hi += 1
                            continue
                        if (
                            len(bare) == 1
                            and bare.isalpha()
                            and hi + 2 < len(spans)
                            and _core(hi + 2)
                        ):
                            hi += 1
                            continue
                        break
                    run = spans[lo : hi + 1]
                    run_text = "".join(s.text for s in run)
                    if not _RELATION_RE.search(run_text):
                        continue
                    words = _re.findall(r"[A-Za-z]{3,}", run_text)
                    if len(words) >= 2:
                        continue
                    if not any(_core(k) for k in range(lo, hi + 1)):
                        continue
                    # Trailing-head only: the math run must reach the line
                    # end (modulo closing punct). Mid-line inline mentions
                    # ('p=mv is linear ...', 'Ug=mgh, is useful ...') stay
                    # inline — splitting them shatters narration into
                    # display equations plus fragments.
                    tail = spans[hi + 1 :]
                    if tail and _re.search(r"[A-Za-z0-9]", "".join(s.text for s in tail)):
                        continue
                    # Split: head | math run | tail.
                    from learning_platform.pipeline.document.models import Line as _Line

                    y0, y1 = ln.bbox[1], ln.bbox[3]

                    def _mk(ss, math: bool):
                        if not ss:
                            return None
                        xs = [s.bbox[0] for s in ss] + [s.bbox[2] for s in ss]
                        nl = _Line(
                            spans=list(ss),
                            bbox=(min(xs), y0, max(xs), y1),
                            bullet="none" if math else ln.bullet,
                            is_display_math=bool(math),
                            symbol_ink=ln.symbol_ink,
                            reading_index=ln.reading_index,
                            stream_index=ln.stream_index,
                            grid_col=int(getattr(ln, "grid_col", -1)),
                            grid_row=int(getattr(ln, "grid_row", -1)),
                        )
                        return nl

                    head, tail = spans[:lo], spans[hi + 1 :]
                    # Head keeps prose only when it holds words; stray
                    # markers/operators ride with the math.
                    if head and not _re.search(r"[A-Za-z0-9]", "".join(s.text for s in head)):
                        head = []
                    if head:
                        h = _mk(head, False)
                        if h:
                            new_lines.append(h)
                    m = _mk(run, True)
                    if m:
                        new_lines.append(m)
                    if tail and _re.search(r"[A-Za-z0-9]", "".join(s.text for s in tail)):
                        tln = _mk(tail, False)
                        if tln:
                            new_lines.append(tln)
                    elif tail:
                        tail_text = "".join(s.text for s in tail)
                        if tail_text.strip() and all(
                            ch in ")]}.,;:!?\"'’‘" or not ch.strip() for ch in tail_text
                        ):
                            # Closer-only coda ('.)', ',') splits off as its
                            # own prose line so the equation latex stays
                            # clean; other tails (operators, whitespace)
                            # rejoin the math run as before.
                            tln = _mk(tail, False)
                            if tln:
                                new_lines.append(tln)
                        elif m is not None:
                            # Trailing punct/operators rejoin the math run.
                            m.spans.extend(list(tail))
                    done = True
                    break
                if not done:
                    new_lines.append(ln)
            block.lines[:] = new_lines


def _merge_math_groups(layout: PageLayout, table_regions: list | None = None) -> None:
    """Assemble display equations across sliver bands (D5).

    A typeset equation row shatters across sliver bands ('tan\u03b8 = 8/6 \u2192
    \u03b8 = tan\u207b\u00b9(8/6) = 53.1\u00b0' extracts as a dozen shard lines in four
    blocks): emitting one equation per shard drifts fragments. Assembly is
    geometric, two phases:

    * rows: math lines sharing a y-band (y-overlap) read left-to-right
      (x-sorted). An x-gutter (>25pt) splits the band into separate runs.
    * stacks: row groups stacked with a tiny gap (\u22640.6 line pitch) and
      x-overlap are wrapped equations; a dangling operator at the break
      bridges wider gaps (\u22642 pitches). Order stays top-to-bottom.

    A group without a relation operator (or without operands on both
    sides) is not a displayed equation — its lines drop back
    (prose/labels), killing singleton '=' callouts and unit phrases.
    Only math lines move; prose lines and block membership of demoted
    lines never change. Merged lines land in the leftmost member's
    block; emptied blocks drop downstream.

    Ownership first, geometry as the fence: lines centered strictly
    inside a table lattice belong to the table subtree and are skipped
    here entirely (the fold claims them); of the lines that remain,
    no union may cross lattice row walls of the same region.
    """
    region_boxes: list[tuple] = []
    for reg in table_regions or []:
        try:
            rb = reg.get("bbox") if isinstance(reg, dict) else None
            if rb is not None:
                region_boxes.append(tuple(float(v) for v in rb))
        except (TypeError, ValueError):
            continue
    row_bands = _table_row_bands(table_regions)
    cand_blocks = [
        b
        for b in layout.blocks_in_order()
        if b.kind
        not in (
            BlockKind.FIGURE,
            BlockKind.TABLE,
            BlockKind.HEADING,
            BlockKind.MATRIXED_GROUP,
            BlockKind.LINED_FIELD_GROUP,
        )
    ]
    items: list = []  # (block, line)
    for b in cand_blocks:
        for ln in b.lines:
            if ln.bullet == "none" and ln.is_display_math:
                if _inside_table_region(ln, region_boxes):
                    continue  # table-owned: the fold claims it, never the merge
                items.append((b, ln))
    if not items:
        return
    med_h = _median_line_height([ln for _, ln in items], getattr(layout, "doc_units", None))
    # Keep-cluster admission (defense when flags fail): relation-less prose
    # fragments carrying a segment keep-cluster id rejoin their equation
    # ('2mv2' under 'K=' when the payload line missed every math gate).
    # Segment vetted membership once (math ink in cluster, no bullets,
    # x-touch at relative gutters); re-check here so narration, complete
    # equations, and far-apart strays can never enter as fragments.
    # Provenance rides on reorder_reason so the proof sheet shows every
    # admission firing (anti-masking).
    frag_ids: set = set()
    math_items = [(b, ln) for b, ln in items]
    # Row-relation map over candidate lines: which (col, row) cells carry
    # relation ink. Stacked unions refuse both-relations rows (two display
    # rows never stack); line text alone cannot see row-mates.
    _row_rel: dict = {}
    for _b in cand_blocks:
        for _ln in _b.lines:
            if _RELATION_RE.search(_ln.text or ""):
                _row_rel[
                    (int(getattr(_ln, "grid_col", -1)), int(getattr(_ln, "grid_row", -1)))
                ] = True
    for b in cand_blocks:
        for ln in b.lines:
            if ln.bullet != "none" or ln.is_display_math:
                continue
            if _inside_table_region(ln, region_boxes):
                continue  # table-owned: the fold claims it, never the merge
            kc = int(getattr(ln, "keep_cluster", -1))
            if kc < 0:
                continue
            if not _is_equation_fragment(ln):
                continue
            if not any(
                int(getattr(mln, "keep_cluster", -1)) == kc
                and max(mln.bbox[0] - ln.bbox[2], ln.bbox[0] - mln.bbox[2])
                <= cluster_x_prox(med_h)
                and _grid_union_ok(mln, ln, _row_rel)
                for _, mln in math_items
            ):
                continue
            items.append((b, ln))
            frag_ids.add(id(ln))
    # Lattice row walls gate every union below: lines from different ruled
    # rows of the same table never merge, even when band/stacked geometry
    # and keep-cluster verdicts say otherwise. The grid is ground truth
    # for row structure; the fence holds regardless of branch.
    row_key = {id(ln): _lattice_row_key(ln, row_bands) for _, ln in items}
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    def band(a, b) -> bool:
        h = min(a.bbox[3] - a.bbox[1], b.bbox[3] - b.bbox[1])
        if h <= 0:
            return False
        return min(a.bbox[3], b.bbox[3]) - max(a.bbox[1], b.bbox[1]) > math_band_overlap(h)

    def stacked(same_block: bool, a, b) -> bool:
        # b below a. Cross-block vertical merges fuse separate display
        # equations stacked in consecutive blocks (05a p4): segment blocks
        # already encode those boundaries, so stacking stays within a
        # block. Cross-block assembly is rows only (same band, x-sorted).
        if not same_block:
            return False
        gap = b.bbox[1] - a.bbox[3]
        narrow = min(a.bbox[2] - a.bbox[0], b.bbox[2] - b.bbox[0])
        if narrow <= 0:
            return False
        x_ov = min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0])
        if x_ov < math_stack_xoverlap(narrow):
            return False
        if 0.0 <= gap <= math_stack_gap(med_h):
            return True
        if gap <= math_op_gap(med_h) and (
            _OPERATOR_EDGE_RE.search(_strip_text(a)) or _OPERATOR_START_RE.search(_strip_text(b))
        ):
            return True
        return False

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            bi, a = items[i]
            bj, c = items[j]
            lo, hi = (a, c) if a.bbox[1] <= c.bbox[1] else (c, a)
            # Grid bounds gate every union: same row, or adjacent rows in
            # the same column unless both rows carry relations (the
            # stacked-fraction whitelist; operator bridges lift the veto).
            # Existing band/stacked geometry is permitted only inside that.
            if not _grid_union_ok(a, c, _row_rel):
                continue
            # Lattice row wall (geometry as fence): lines keyed to different
            # ruled rows — or different tables — never merge, not by cluster,
            # band, or stack. Unkeyed (flow) lines merge as before; keyed
            # lines merge only inside their own cell row.
            rk_a, rk_c = row_key.get(id(a)), row_key.get(id(c))
            if rk_a is not None and rk_c is not None and rk_a != rk_c:
                continue
            # Keep-cluster verdict first (computed once in segment from
            # grid placement + relative gaps, math ink only); legacy
            # band/stacked re-derivation covers unclustered lines only.
            ka, kc = int(getattr(a, "keep_cluster", -1)), int(getattr(c, "keep_cluster", -1))
            if ka >= 0 and ka == kc or band(a, c) or stacked(bi is bj, lo, hi):
                union(i, j)
    groups: dict = {}
    for i in range(len(items)):
        groups.setdefault(find(i), []).append(i)
    touched: set = set()
    for members in groups.values():
        members.sort(key=lambda i: items[i][1].bbox[1])
        ys = [items[i][1].bbox[1] for i in members]
        if max(ys) - min(ys) <= math_row_band(med_h):
            # One visual row (superscripts rise, denominators hang, but a
            # wrapped equation starts a full line lower): left-to-right;
            # gutters split columns.
            members.sort(key=lambda i: items[i][1].bbox[0])
            runs: list = [[members[0]]]
            for i in members[1:]:
                prev = items[runs[-1][-1]][1]
                cur = items[i][1]
                _ggap = grid_row_gutter(layout.width or DEGENERATE_PAGE_W_PT)
                if cur.bbox[0] - prev.bbox[2] > _ggap:
                    runs.append([i])
                else:
                    runs[-1].append(i)
        else:
            # Stacked rows read top-to-bottom; a new run opens only when
            # both the accumulated text and the current line are complete
            # equations (relation + operands on both sides) — stacked
            # display rows never glue as fraction halves.
            members.sort(key=lambda i: items[i][1].bbox[1])
            runs = [[members[0]]]
            acc = [members[0]]
            for i in members[1:]:
                cur = items[i][1]
                acc_text = _judge_text("\n".join(items[k][1].text for k in acc))
                rest_text = _judge_text(_strip_text(cur))
                # A row that opens with an operator is a continuation of the
                # accumulated work (a/b = c/d = e/f chains on) — never a
                # split point, however complete it looks alone. Split only
                # when both sides are complete equations AND the new row
                # opens with an operand (genuinely stacked statements).
                rest_opens_op = bool(_LEADING_OP_RE.match(_strip_text(cur).lstrip()))
                if (
                    _RELATION_RE.search(acc_text)
                    and _has_operands_both_sides(acc_text)
                    and _RELATION_RE.search(rest_text)
                    and _has_operands_both_sides(rest_text)
                    and not rest_opens_op
                ):
                    runs.append([i])
                    acc = [i]
                    continue
                runs[-1].append(i)
                acc.append(i)
        for run in runs:
            run_lines = [items[i] for i in run]
            joined = "\n".join(ln.text for _, ln in run_lines)
            # Judge the equation on its core lines only: admitted frags are
            # sub-pieces by construction, and a frag's trailing prose
            # punctuation ('ave.') must not sentence-kill the run the way
            # a narrating sentence ('no y-intercept (b = 0).') kills its own
            # single-line run. Frags still ride into the equation.
            core = "\n".join(ln.text for _, ln in run_lines if id(ln) not in frag_ids)
            judge = _judge_text(core if core.strip() else joined)
            # Visual-order second opinion: extraction can strand a row's
            # head after its tail ('v_ave.' lands right of '= vo + v'),
            # so a relation-led row fails both-sides for want of a left
            # operand it actually has. Judge the x-sorted per-line text
            # too; either order passing admits the run. Sorting an
            # already-ordered line is identity, so ordered rows judge
            # exactly as before — strictly additive, never a demotion.
            _xcore = "\n".join(
                "".join(s.text for s in sorted(ln.spans, key=lambda s: s.bbox[0]))
                for _, ln in run_lines
                if id(ln) not in frag_ids
            )
            if not _xcore.strip():
                _xcore = "\n".join(
                    "".join(s.text for s in sorted(ln.spans, key=lambda s: s.bbox[0]))
                    for _, ln in run_lines
                )
            xjudge = _judge_text(_xcore)
            if (
                _RELATION_RE.search(judge)
                and _has_operands_both_sides(judge)
                and not _is_sentence(judge)
            ) or (
                _RELATION_RE.search(xjudge)
                and _has_operands_both_sides(xjudge)
                and not _is_sentence(xjudge)
            ):
                first_b, first_ln = run_lines[0]
                # Positional interleave: shard lines overlap the host in
                # x, so line-append order strands subscripts at the tail.
                # Insert each span after the last span at/below its x0
                # (0.5pt tolerance keeps ties like '1'/'/' stable).
                spans = []
                for _, ln in run_lines:
                    for s in ln.spans:
                        k = len(spans)
                        _tol = span_order_tol(max(getattr(s, "size", 0) or 0.0, 1.0))
                        while k > 0 and spans[k - 1].bbox[0] > s.bbox[0] + _tol:
                            k -= 1
                        spans.insert(k, s)
                x0 = min(ln.bbox[0] for _, ln in run_lines)
                y0 = min(ln.bbox[1] for _, ln in run_lines)
                x1 = max(ln.bbox[2] for _, ln in run_lines)
                y1 = max(ln.bbox[3] for _, ln in run_lines)
                # Trailing sentence closers ('.)', '.', ',') are coda, not
                # math: peel closer-only spans BEFORE constructing the
                # equation line (pydantic copies the span list, so peeling
                # afterwards would leave them inside the equation). Stops
                # at any span carrying alnum ink, so decimals ('53.1')
                # and word codas stay put. Keeps at least one span: a
                # relation can never be a closer. Trailing whitespace
                # carries no ink and is dropped so it cannot block the peel.
                # A closer matched to a paren opened in-line is math
                # ('(t)' stays whole); only unmatched closers and bare
                # punctuation peel ('...).' still sheds its tail).
                _matched: set = set()
                _stack: list = []
                _pairs = {")": "(", "]": "[", "}": "{"}
                for _si, _ss in enumerate(spans):
                    for _ci, _ch in enumerate(str(getattr(_ss, "text", "") or "")):
                        if _ch in "([{":
                            _stack.append((_ch, _si, _ci))
                        elif _ch in ")]}":
                            if _stack and _stack[-1][0] == _pairs[_ch]:
                                _stack.pop()
                                _matched.add((_si, _ci))
                coda: list = []
                while len(spans) > 1:
                    t = str(getattr(spans[-1], "text", "") or "")
                    if not t.strip():
                        spans.pop()
                        continue
                    if not all(ch in ")]}.,;:!?\"'’‘" for ch in t.strip()):
                        break
                    _si = len(spans) - 1
                    _has_matched = any(
                        (_si, _ci) in _matched for _ci, _ch in enumerate(t) if _ch in ")]}"
                    )
                    if _has_matched:
                        break  # matched closer: math, not coda
                    coda.insert(0, spans.pop())
                if spans:
                    xs = [s.bbox[0] for s in spans] + [s.bbox[2] for s in spans]
                    x0, x1 = min(xs), max(xs)
                nl = Line(
                    spans=spans,
                    bbox=(x0, y0, x1, y1),
                    bullet="none",
                    is_display_math=True,
                    grid_col=int(getattr(first_ln, "grid_col", -1)),
                    grid_row=int(getattr(first_ln, "grid_row", -1)),
                    bars=sorted(
                        {
                            tuple(float(v) for v in b)
                            for _, ln in run_lines
                            for b in getattr(ln, "bars", []) or []
                        }
                    ),
                )
                if any(id(ln) in frag_ids for _, ln in run_lines):
                    nl.reorder_reason = "grid_fallback"
                first_b.lines[first_b.lines.index(first_ln)] = nl
                if coda:
                    # The coda gets its own prose block right after the
                    # equation's block — never inside it. Sharing the block
                    # would flip the block kind back to PROSE downstream
                    # (kind finalizes on all-lines-math) and swallow the
                    # equation into a paragraph node.
                    from learning_platform.pipeline.document.models import Block as _Block

                    cxs = [s.bbox[0] for s in coda] + [s.bbox[2] for s in coda]
                    tail_ln = Line(
                        spans=coda,
                        bbox=(min(cxs), y0, max(cxs), y1),
                        bullet="none",
                        is_display_math=False,
                        symbol_ink=first_ln.symbol_ink,
                        reading_index=first_ln.reading_index,
                        stream_index=first_ln.stream_index,
                        grid_col=int(getattr(first_ln, "grid_col", -1)),
                        grid_row=int(getattr(first_ln, "grid_row", -1)),
                    )
                    tail_block = _Block(
                        kind=BlockKind.PROSE,
                        lines=[tail_ln],
                        bbox=tuple(tail_ln.bbox),
                        grid_col=tail_ln.grid_col,
                        grid_row0=tail_ln.grid_row,
                        grid_row1=tail_ln.grid_row,
                        role_confidence=first_b.role_confidence,
                    )
                    for _col in layout.columns:
                        if first_b in _col.blocks:
                            _col.blocks.insert(_col.blocks.index(first_b) + 1, tail_block)
                            break
                    touched.add(id(first_b))
                first_b.bbox = (
                    min(first_b.bbox[0], x0),
                    min(first_b.bbox[1], y0),
                    max(first_b.bbox[2], x1),
                    max(first_b.bbox[3], y1),
                )
                touched.add(id(first_b))
                for ob, oln in run_lines[1:]:
                    ob.lines.remove(oln)
                    touched.add(id(ob))
            else:
                for ob, oln in run_lines:
                    oln.is_display_math = False
                    touched.add(id(ob))
    for b in layout.blocks_in_order():
        if id(b) not in touched:
            continue
        if b.kind == BlockKind.EQUATION_SET and not all(ln.is_display_math for ln in b.lines):
            b.kind = (
                BlockKind.BULLET_LIST
                if any(ln.bullet != "none" for ln in b.lines)
                else BlockKind.PROSE
            )


def _segregate_chrome(layout: PageLayout) -> None:
    """Move margin chrome out of flow columns into layout.chrome (D7).

    Page numbers, header strips ('Details' / 'Page: N' / 'Unit: X'),
    footer strips ('Class Notes...' / author line), and rail-band lines
    are page furniture, not lesson content — but they are never dropped.
    Chrome lines move out of their flow blocks into section-tagged
    PROSE blocks stashed on the canonical layout; emit only reads body
    columns, so chrome ships nowhere outside the canonical document.
    Content guards (headings, math, bullets, long lines) never move.
    """
    census = getattr(layout, "census", None)
    roles = (census.band_roles if census is not None else []) or []
    rail_ranges = [
        (col.x0, col.x1)
        for i, col in enumerate(layout.columns)
        if i < len(roles) and roles[i] == "rail"
    ]
    # Rail density gate: margin furniture is sparse (a handful of stub
    # lines); a "rail" band carrying dense flow is a narrow content
    # column, not a margin — the census mis-banded it (06j p3: a 28-line
    # article in a 60pt column beside a table). Stashing it would drop
    # the article. Bands over the line budget keep every line.
    rail_ok = []
    _rail_tol = detect_merge_tol(layout.width or DEGENERATE_PAGE_W_PT)
    for x0, x1 in rail_ranges:
        n = sum(
            1
            for b in layout.blocks_in_order()
            for ln in b.lines
            if x0 - _rail_tol <= ln.bbox[0] <= x1 + _rail_tol
        )
        rail_ok.append(n <= RAIL_DENSE_MAX_LINES)

    def section_of(ln) -> str | None:
        # Pass-0 furniture mark (like script_role) — grid+profile, never y literal
        fr = getattr(ln, "furniture_role", "none")
        if fr in ("header", "footer", "rail"):
            # Title rescue still applies: a bold/oversize title is not repeating header
            try:
                _sizes = [s.size for s in ln.spans if s.text.strip() and s.size > 0]
                _med = sorted(
                    s.size
                    for b in layout.blocks_in_order()
                    for l in b.lines
                    for s in l.spans
                    if s.size > 0
                )
                _med = _med[len(_med) // 2] if _med else 0.0
                _all_bold = bool(_sizes) and all(s.is_bold for s in ln.spans if s.text.strip())
                _big = bool(_med) and max(_sizes) > rejoin_heading_size(_med)
                if _all_bold or _big:
                    return None
            except Exception:
                pass
            return fr
        if ln.bullet != "none" or ln.is_display_math:
            return None
        t = ln.text.strip()
        if not t:
            return None
        # Title rescue: a one-off chapter title is not a repeating header.
        # Running heads are regular-weight body size; titles are bold or
        # oversize relative to the page's own median. Never stash those.
        try:
            _sizes = [s.size for s in ln.spans if s.text.strip() and s.size > 0]
            _med = sorted(
                s.size
                for b in layout.blocks_in_order()
                for l in b.lines
                for s in l.spans
                if s.size > 0
            )
            _med = _med[len(_med) // 2] if _med else 0.0
            _all_bold = bool(_sizes) and all(s.is_bold for s in ln.spans if s.text.strip())
            _big = bool(_med) and max(_sizes) > rejoin_heading_size(_med)
            if _all_bold or _big:
                return None
        except Exception:
            pass
        x0, y0, x1, y1 = ln.bbox
        _ph = float(getattr(layout, "height", 0.0) or DEGENERATE_PAGE_H_PT)
        # Margin page numbers: digits-only ('Page: N') in the strips.
        # Strip depth is page-relative (was fixed 45pt).
        in_margin = y0 < margin_band(_ph) or y1 > _ph - margin_band(_ph)
        if in_margin and _PAGE_NUMBER_RE.match(ln.text) and len(t) < MARGIN_NOTE_MAX_LEN:
            return "footer" if y0 > _ph / 2 else "header"
        # Footer strips: short small-type lines in the bottom margin
        # ('Author Name' / 'Class Notes...'). Smaller than the page
        # median, so wrapped body tails (body size) never qualify;
        # headings/math/bullets/long lines already excluded above.
        if y1 > _ph - margin_band(_ph) and len(t) < MARGIN_NOTE_MAX_LEN:
            try:
                _sizes = [s.size for s in ln.spans if s.text.strip() and s.size > 0]
                _med = sorted(
                    s.size
                    for b in layout.blocks_in_order()
                    for l in b.lines
                    for s in l.spans
                    if s.size > 0
                )
                _med = _med[len(_med) // 2] if _med else 0.0
                if _sizes and _med and max(_sizes) < _med:
                    return "footer"
            except Exception:
                pass
        # No y-based fallback — furniture is Pass-0 grid+profile derived in segment (furniture_role), not y literals
        return None
        # Rail band: short lines living in a census rail band. Without a
        # rail band there is no rail furniture: narrow left content
        # (figure captions, side labels) stays in the flow. Dense bands
        # are content columns (density gate above), never furniture.
        if rail_ranges:
            _tol = detect_merge_tol(layout.width or DEGENERATE_PAGE_W_PT)
            if len(t) < MARGIN_NOTE_MAX_LEN and any(
                ok and x0 - _tol <= ln.bbox[0] <= x1 + _tol
                for ok, (x0, x1) in zip(rail_ok, rail_ranges)
            ):
                return "rail"
        return None

    chrome: dict[str, list] = {"header": [], "footer": [], "rail": []}
    for b in layout.blocks_in_order():
        if b.kind in (
            BlockKind.FIGURE,
            BlockKind.TABLE,
            BlockKind.HEADING,
            BlockKind.BULLET_LIST,
            BlockKind.MATRIXED_GROUP,
            BlockKind.LINED_FIELD_GROUP,
        ):
            continue
        keep = []
        for ln in b.lines:
            sec = section_of(ln)
            if sec is None:
                keep.append(ln)
                continue
            chrome[sec].append(ln)
        b.lines[:] = keep
    for sec in ("header", "footer", "rail"):
        if not chrome[sec]:
            continue
        lines = chrome[sec]
        x0 = min(ln.bbox[0] for ln in lines)
        y0 = min(ln.bbox[1] for ln in lines)
        x1 = max(ln.bbox[2] for ln in lines)
        y1 = max(ln.bbox[3] for ln in lines)
        layout.chrome.append(
            Block(
                kind=BlockKind.PROSE,
                lines=list(lines),
                bbox=(x0, y0, x1, y1),
                section=sec,
                role_confidence=1.0,
            )
        )


def _segregate_art_chrome(layout: PageLayout) -> None:
    """Move margin-zone furniture art out of flow into layout.chrome.

    Text furniture stashes to chrome; vector/image art in the same
    margin bands must too (ap_p0001's trademark footer shards,
    chem_p12's full-bleed footer banner). A margin figure is chrome
    only when glyph-scale (box height within furniture multiple of
    the page's own median line height — furniture type runs smaller
    than body) or full-bleed (banner spans the measure); captioned
    and labeled figures never move, and anything tall stays (chem's
    same-zone molecule, the cover logo). Section-tagged FIGURE blocks
    stashed like text chrome; emit reads body only, so chrome ships
    nowhere outside the canonical document. Runs after label
    attachment so captions/labels guard first.
    """
    try:
        _ph = float(getattr(layout, "height", 0.0) or 0.0)
    except (TypeError, ValueError):
        return
    if _ph <= 0:
        return
    try:
        _med = sorted(
            s.size
            for b in layout.blocks_in_order()
            for l in b.lines
            for s in l.spans
            if (s.text or "").strip() and s.size > 0
        )
        _med = _med[len(_med) // 2] if _med else 0.0
    except Exception:  # noqa: BLE001 — no sizes, no art chrome
        return
    if _med <= 0:
        return
    try:
        _w = float(getattr(layout, "width", 0.0) or 0.0)
    except (TypeError, ValueError):
        _w = 0.0
    _band = margin_band(_ph)
    for col in layout.columns:
        keep = []
        for b in col.blocks:
            if (
                b.kind != BlockKind.FIGURE
                or b.section != "body"
                or (b.caption or "").strip()
                or (b.labels or [])
            ):
                keep.append(b)
                continue
            try:
                x0, y0, x1, y1 = (float(v) for v in b.bbox)
            except (TypeError, ValueError):
                keep.append(b)
                continue
            _h, _fw = y1 - y0, x1 - x0
            in_foot = y1 > _ph - _band
            in_head = y0 < _band
            if not (in_foot or in_head):
                keep.append(b)
                continue
            if _h <= FURNITURE_ART_H_RATIO * _med or (_w > 0 and _fw >= FULL_WIDTH_FRACTION * _w):
                b.section = "footer" if in_foot else "header"
                layout.chrome.append(b)
            else:
                keep.append(b)
        col.blocks[:] = keep


def _overlap(a: tuple, b: tuple) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    area = (a[2] - a[0]) * (a[3] - a[1])
    return ((ix1 - ix0) * (iy1 - iy0) / area) if area > 0 else 0.0


def _center_in_box(bb, box) -> bool:
    """Center-in-box ownership test (same idiom as cell homing).

    A line belongs to the table whose box holds its center — the same
    rule assign_cells uses for cells. Boolean geometry, no fraction.
    """
    try:
        _cx = (float(bb[0]) + float(bb[2])) / 2.0
        _cy = (float(bb[1]) + float(bb[3])) / 2.0
        return float(box[0]) <= _cx <= float(box[2]) and float(box[1]) <= _cy <= float(box[3])
    except (TypeError, ValueError, IndexError):
        return False


def _expand_box_for_withheld(box, lines, frac) -> tuple:
    """Grow the fold box to withheld ink that touches it.

    Lines with 0 < cover <= frac intersect the box but fail the
    fraction filter — typically ink overhanging a ruling-derived
    extent (headers wider than their grid). The box grows to their
    union; lines with no intersection never move it (no invention).
    Pure geometry; the caller iterates to a fixed point.
    """
    try:
        _box = [float(v) for v in box]
    except (TypeError, ValueError, IndexError):
        return box
    if len(_box) != 4 or _box[2] <= _box[0] or _box[3] <= _box[1]:
        return box
    _grown = list(_box)
    for _ln in lines or []:
        try:
            _bb = tuple(float(v) for v in _ln.bbox)
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        if len(_bb) != 4 or _bb[2] <= _bb[0] or _bb[3] <= _bb[1]:
            continue
        try:
            _c = _overlap(_bb, tuple(_box))
        except Exception:  # noqa: BLE001 — unscored line, skip
            continue
        if not (0.0 < _c <= frac):
            continue
        _grown[0] = min(_grown[0], _bb[0])
        _grown[1] = min(_grown[1], _bb[1])
        _grown[2] = max(_grown[2], _bb[2])
        _grown[3] = max(_grown[3], _bb[3])
    return tuple(_grown)


def _fold_table_text(layout: PageLayout, page=None, table_regions=None) -> None:
    """Fold text lines strictly inside a confirmed table into the table node.

    Cell text comes from assigning the native lines to lattice cells,
    preserving the pipeline-wide span tokenization the harness compares —
    lattice ``extract()`` text tokenizes differently and breaks coverage.
    A folded line is removed from flow only when assigned to a cell;
    unassigned overlapping lines stay (dropping is worse than duplicating).
    Only confirmed tables (dims known) fold; legacy art tables keep lines.
    Without a page (unit tests) the fold is skipped and extract cells stand.
    Resolved regions may be threaded in (one detection per page); otherwise
    re-detected here.
    """
    from learning_platform.pipeline.document.tables import (
        assign_cells,
        find_table_regions,
        spanning_rows,
        tall_cell_spans,
    )

    tables = [
        b for b in layout.blocks_in_order() if b.kind == BlockKind.TABLE and b.table_rows > 0
    ]
    if not tables or page is None:
        return
    regions = table_regions if table_regions is not None else find_table_regions(page)
    for t in tables:
        reg = None
        for r in regions:
            rb = r["bbox"]
            ix0, iy0 = max(t.bbox[0], rb[0]), max(t.bbox[1], rb[1])
            ix1, iy1 = min(t.bbox[2], rb[2]), min(t.bbox[3], rb[3])
            inter = max(ix1 - ix0, 0.0) * max(iy1 - iy0, 0.0)
            ua = (
                (t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1])
                + (rb[2] - rb[0]) * (rb[3] - rb[1])
                - inter
            )
            if ua > 0 and inter / ua > DEDUPE_IOU_FRAC:
                reg = r
                break
        if reg is None:
            continue
        _flow_lines = [
            ln
            for b in layout.blocks_in_order()
            if b.kind
            not in (
                BlockKind.TABLE,
                BlockKind.LINED_FIELD_GROUP,
                getattr(BlockKind, "MATRIXED_GROUP", "matrixed-group"),
            )
            for ln in b.lines or []
        ]  # LINED_FIELD_GROUP has no re lattice — never fold into TABLE; TABLE is re lattice only
        # Fold admission (compare-driven): a line belongs to the table
        # when its center sits in the box (same idiom as cell homing)
        # OR its cover fraction passes — the old fraction-only filter
        # dropped overhanging ink the homing rules would have placed
        # correctly. The box then grows to withheld ink that touches
        # it (headers wider than their ruling) and admission repeats
        # to a fixed point: each round strictly grows the box over
        # finite ink, so the loop always terminates. Growth gate: only
        # center-OUTSIDE touching lines grow the box. A center-inside
        # line already belongs to the table — stretching the frame to
        # its overhang draws an edge where print has none (Table A
        # header pulled the frame 200.2 to 208.1); the overhang stays
        # fenced ink, recorded as overflow, never lost.
        _fold_box = tuple(float(v) for v in t.bbox)
        while True:

            def _grow_out(_ln) -> bool:
                try:
                    _bb = tuple(float(v) for v in _ln.bbox)
                except (TypeError, ValueError, IndexError, AttributeError):
                    return True  # unscored: the grower skips it safely
                return not _center_in_box(_bb, _fold_box)

            try:
                _grow_cands = [ln for ln in _flow_lines if _grow_out(ln)]
            except (TypeError, AttributeError):
                _grow_cands = list(_flow_lines)
            _grown = _expand_box_for_withheld(_fold_box, _grow_cands, TABLE_LINE_COVER_FRAC)
            try:
                _same = (
                    len(_grown) == 4
                    and len(_fold_box) == 4
                    and all(abs(float(a) - float(b)) <= 0.0 for a, b in zip(_grown, _fold_box))
                )
            except (TypeError, ValueError):
                _same = True
            _fold_box = tuple(float(v) for v in _grown)
            if _same:
                break
        if _fold_box != tuple(float(v) for v in t.bbox):
            try:
                t.bbox = _fold_box
            except Exception:  # noqa: BLE001 — extent stays as detected
                pass

        def _admit(_ln) -> bool:
            try:
                _bb = tuple(float(v) for v in _ln.bbox)
            except (TypeError, ValueError, IndexError, AttributeError):
                return False
            if len(_bb) != 4:
                return False
            if _center_in_box(_bb, _fold_box):
                return True
            try:
                return _overlap(_bb, tuple(float(v) for v in _fold_box)) > TABLE_LINE_COVER_FRAC
            except Exception:  # noqa: BLE001 — unscored line stays out
                return False

        overlapping = [ln for ln in _flow_lines if _admit(ln)]
        # Ink ledger, fold-phase entry: the fold input by value (every
        # overlapping line must land in exactly one fenced cell).
        try:
            from learning_platform.pipeline.document.table_builder import (
                snapshot_ink as _snap_ink,
            )
        except Exception:  # noqa: BLE001 — ledger unavailable, fold stands
            _snap_ink = None
        _fold_before = _snap_ink(overlapping) if _snap_ink else {}
        assigned = assign_cells(reg, overlapping, page)
        if assigned is None:
            continue
        grid, line_grid, done = assigned
        t.table_cells = grid
        t.table_rows, t.table_cols = len(grid), max((len(r) for r in grid), default=0)
        t.table_cell_spans = spanning_rows(reg.get("table"), grid, line_grid)
        # Tall unruled cells: a top-inked run of empties with no print
        # divider across the column spans down (record-only; the grid,
        # the fenced lines, and the ledger census stand unchanged).
        try:
            t.table_cell_rowspans = tall_cell_spans(reg.get("table"), grid, line_grid, page)
        except Exception:  # noqa: BLE001 — no spans, lattice stands
            t.table_cell_rowspans = []
        # Fenced lines ride the block: per-cell Line lists (same shape as
        # the text grid) so emit builds cell content from spans — math
        # flags, fusion, equations — instead of flat strings.
        t.table_cell_lines = line_grid
        # A ruled title/header table keeps header values in the canonical
        # header shell, but header ink is not a body-band line. Preserve the
        # cell values for emission while removing that row from body-line
        # ownership. This is geometry-driven and applies to any column count.
        if len(grid) > 1 and grid and len(grid[0]) > 1:
            _title = str(grid[0][0] or "").strip()
            _title_only = _title and not any(str(v or "").strip() for v in grid[0][1:])
            _header_values = [str(v or "").strip() for v in grid[1]]
            _indexed_data = bool(_header_values) and all(
                value and value[-1].isdigit() and any(char.isalpha() for char in value)
                for value in _header_values
            )
            _header_complete = (
                sum(bool(value) for value in _header_values) >= 2 and not _indexed_data
            )
            if _title_only and _header_complete and len(line_grid) == len(grid):
                line_grid[1] = [[] for _ in line_grid[1]]
        # Ink ledger, fold phase: overlapping input vs fenced cells with
        # span-traced wall fragments, per-cell-box containment, row-box
        # fallback for spanned full-width rows. Report-only: attached
        # to the block, never alters grid, spans, or flow.
        try:
            from learning_platform.pipeline.document.table_builder import (
                audit_ink as _audit_ink,
            )

            _fold_groups: dict = {}
            _fold_boxes: dict = {}
            _fold_universe: list = []
            _reg_rows = list((reg.get("table").rows or []) if reg.get("table") is not None else [])
            for _bi, _brow in enumerate(line_grid or []):
                try:
                    _row_cells = list(_reg_rows[_bi].cells or [])
                except (TypeError, IndexError, AttributeError):
                    _row_cells = []
                try:
                    _row_box = tuple(float(v) for v in _reg_rows[_bi].bbox)
                    _row_box = _row_box if len(_row_box) == 4 else None
                except (TypeError, ValueError, IndexError, AttributeError):
                    _row_box = None
                for _ci, _cl in enumerate(_brow or []):
                    _addr = (_bi, _ci)
                    try:
                        _fold_groups[_addr] = list(_cl or [])
                    except TypeError:
                        _fold_groups[_addr] = []
                    _fold_universe.append(_addr)
                    try:
                        _cb = _row_cells[_ci]
                        _cbox = tuple(float(v) for v in _cb)
                        _cbox = _cbox if len(_cbox) == 4 else None
                    except (TypeError, ValueError, IndexError):
                        _cbox = None
                    if _cbox is not None:
                        _fold_boxes[_addr] = _cbox
            for _sp in t.table_cell_spans or []:
                try:
                    _sr = int(_sp[0])
                except (TypeError, ValueError, IndexError):
                    continue
                _rb = None
                try:
                    _rb = tuple(float(v) for v in _reg_rows[_sr].bbox)
                    _rb = _rb if len(_rb) == 4 else None
                except (TypeError, ValueError, IndexError, AttributeError):
                    _rb = None
                if _rb is not None:
                    _fold_boxes[(_sr, 0)] = _rb
            if _snap_ink is not None:
                _withheld: list = []
                try:
                    for _ln in _flow_lines:
                        try:
                            _bbw = tuple(float(v) for v in _ln.bbox)
                        except (TypeError, ValueError, IndexError, AttributeError):
                            continue
                        if len(_bbw) != 4:
                            continue
                        try:
                            _c = _overlap(_bbw, tuple(float(v) for v in _fold_box))
                        except Exception:  # noqa: BLE001 — unscored
                            continue
                        if _center_in_box(_bbw, _fold_box):
                            continue  # admitted by center, not withheld
                        if 0.0 < _c <= TABLE_LINE_COVER_FRAC:
                            try:
                                _wt = str(_ln.text or "")[:40]
                            except (TypeError, AttributeError):
                                _wt = ""
                            _withheld.append(
                                {"text": _wt, "bbox": list(_bbw), "cover": round(_c, 4)}
                            )
                            if len(_withheld) >= 25:
                                break
                except Exception:  # noqa: BLE001 — withheld is best-effort
                    _withheld = []
                _fold_rep = _audit_ink(
                    dict(_fold_before), _fold_groups, boxes=_fold_boxes, universe=_fold_universe
                )
                _fold_rep["withheld"] = _withheld
                # Image census with ownership: each intersecting image
                # is homed to the cell whose box holds its center (same
                # idiom as line homing); unowned images stay visible
                # with at=null instead of vanishing from the story.
                _fold_rep["images"] = []
                _img_boxes: list = []
                if page is not None:
                    try:
                        for _im in page.get_images(full=True):
                            try:
                                _ib = page.get_image_bbox(_im)
                                _ix = (float(_ib.x0), float(_ib.y0), float(_ib.x1), float(_ib.y1))
                            except Exception:  # noqa: BLE001 — no bbox
                                continue
                            _fb = tuple(float(v) for v in _fold_box)
                            if not (
                                _ix[2] < _fb[0]
                                or _ix[0] > _fb[2]
                                or _ix[3] < _fb[1]
                                or _ix[1] > _fb[3]
                            ):
                                _img_boxes.append(_ix)
                                if len(_img_boxes) >= 10:
                                    break
                    except Exception:  # noqa: BLE001 — image layer best
                        pass
                for _ix in _img_boxes:
                    _owner, _adj = None, []
                    try:
                        _cx = (_ix[0] + _ix[2]) / 2.0
                        _cy = (_ix[1] + _ix[3]) / 2.0
                        for _a, _bx in _fold_boxes.items():
                            if _bx[0] <= _cx <= _bx[2] and _bx[1] <= _cy <= _bx[3]:
                                _owner = _a
                                break
                        if _owner is not None:
                            for _ln in _fold_groups.get(_owner, []) or []:
                                try:
                                    _adj.append(str(_ln.text or "")[:24])
                                except (TypeError, AttributeError):
                                    continue
                                if len(_adj) >= 3:
                                    break
                    except (TypeError, ValueError):
                        _owner, _adj = None, []
                    _fold_rep["images"].append(
                        {"bbox": [round(v, 1) for v in _ix], "at": _owner, "adjacent": _adj}
                    )
                # Residue strokes: glyph-scale vector ink near fenced
                # text (own line-height scale, never points). Ticks and
                # ruling are long; radicals, vincula, and check-marks
                # are short and hug a baseline — recorded, not dropped.
                _fold_rep["residue"] = []
                if page is not None:
                    try:
                        _hs = []
                        for _ls in _fold_groups.values():
                            for _ln in _ls or []:
                                try:
                                    _bb = tuple(float(v) for v in _ln.bbox)
                                except (TypeError, ValueError, IndexError, AttributeError):
                                    continue
                                if len(_bb) == 4 and _bb[3] > _bb[1]:
                                    _hs.append(_bb[3] - _bb[1])
                        _hs.sort()
                        _med = _hs[len(_hs) // 2] if _hs else 0.0
                        if _med > 0:
                            _fb = tuple(float(v) for v in _fold_box)
                            for _dr in page.get_drawings() or []:
                                try:
                                    _items = list(_dr.get("items", []) or [])
                                except (TypeError, AttributeError):
                                    continue
                                for _it in _items:
                                    if not _it:
                                        continue
                                    _sb = None
                                    try:
                                        if _it[0] == "l":
                                            _p0, _p1 = _it[1], _it[2]
                                            _sb = (
                                                min(float(_p0.x), float(_p1.x)),
                                                min(float(_p0.y), float(_p1.y)),
                                                max(float(_p0.x), float(_p1.x)),
                                                max(float(_p0.y), float(_p1.y)),
                                            )
                                        elif _it[0] in ("c", "qu"):
                                            _pts = [
                                                p
                                                for p in _it[1]
                                                if hasattr(p, "x") and hasattr(p, "y")
                                            ]
                                            _xs = [float(p.x) for p in _pts]
                                            _ys = [float(p.y) for p in _pts]
                                            if _xs and _ys:
                                                _sb = (min(_xs), min(_ys), max(_xs), max(_ys))
                                    except (TypeError, ValueError, AttributeError):
                                        continue
                                    if _sb is None:
                                        continue
                                    if not ((_sb[2] - _sb[0]) < _med and (_sb[3] - _sb[1]) < _med):
                                        continue
                                    if (
                                        _sb[2] < _fb[0]
                                        or _sb[0] > _fb[2]
                                        or _sb[3] < _fb[1]
                                        or _sb[1] > _fb[3]
                                    ):
                                        continue
                                    _near_addrs: list = []
                                    _near_texts: list = []
                                    for _ga, _ls in _fold_groups.items():
                                        for _ln in _ls or []:
                                            try:
                                                _lb = tuple(float(v) for v in _ln.bbox)
                                            except (
                                                TypeError,
                                                ValueError,
                                                IndexError,
                                                AttributeError,
                                            ):
                                                continue
                                            if len(_lb) != 4:
                                                continue
                                            _gap_x = max(_lb[0] - _sb[2], _sb[0] - _lb[2], 0.0)
                                            _gap_y = max(_lb[1] - _sb[3], _sb[1] - _lb[3], 0.0)
                                            if _gap_x <= _med and _gap_y <= _med:
                                                if _ga not in _near_addrs:
                                                    _near_addrs.append(_ga)
                                                if len(_near_texts) < 2:
                                                    try:
                                                        _near_texts.append(
                                                            str(_ln.text or "")[:24]
                                                        )
                                                    except (TypeError, AttributeError):
                                                        continue
                                            if len(_near_addrs) >= 3:
                                                break
                                        if len(_near_addrs) >= 3:
                                            break
                                    if _near_addrs:
                                        _fold_rep["residue"].append(
                                            {
                                                "bbox": [round(v, 1) for v in _sb],
                                                "of": _near_addrs,
                                                "line": _near_texts,
                                            }
                                        )
                                        if len(_fold_rep["residue"]) >= 40:
                                            break
                                if len(_fold_rep["residue"]) >= 40:
                                    break
                    except Exception:  # noqa: BLE001 — residue best-effort
                        pass
                # Lane-division evidence: a multi-lane address whose
                # lanes are split by a drawn vertical rule is a real
                # sub-grid the lattice never cut (cell-split territory);
                # undivided lanes need column detection. Rules must span
                # the address's full ink extent — partial ticks never
                # divide. Informational; the audit never cuts rows.
                _fold_rep["divided_lanes"] = []
                try:
                    for _ml in _fold_rep.get("multi_lane", []):
                        _ma = _ml.get("at")
                        _mxs = [float(v) for v in (_ml.get("xs", []) or [])]
                        if len(_mxs) < 2 or _ma not in _fold_groups:
                            continue
                        _mlns = [ln for ln in (_fold_groups.get(_ma, []) or [])]
                        _my0, _my1 = None, None
                        for _ln in _mlns:
                            try:
                                _lb = tuple(float(v) for v in _ln.bbox)
                            except (TypeError, ValueError, IndexError, AttributeError):
                                continue
                            if len(_lb) != 4:
                                continue
                            _my0 = _lb[1] if _my0 is None else min(_my0, _lb[1])
                            _my1 = _lb[3] if _my1 is None else max(_my1, _lb[3])
                        if _my0 is None or not (_my1 > _my0):
                            continue
                        _divs: list = []
                        try:
                            _draws = page.get_drawings() or []
                        except Exception:  # noqa: BLE001 — no vector
                            _draws = []
                        for _dr in _draws:
                            try:
                                _items = list(_dr.get("items", []) or [])
                            except (TypeError, AttributeError):
                                continue
                            for _it in _items:
                                if not _it or _it[0] != "l":
                                    continue
                                try:
                                    _p0, _p1 = _it[1], _it[2]
                                    _vx0 = float(_p0.x)
                                    _vx1 = float(_p1.x)
                                    _vy0 = float(_p0.y)
                                    _vy1 = float(_p1.y)
                                except (TypeError, ValueError, AttributeError):
                                    continue
                                if abs(_vx1 - _vx0) > max(
                                    float(_dr.get("width", 0.0) or 0.0), 1.0
                                ):
                                    continue  # not vertical
                                _vx = (_vx0 + _vx1) / 2.0
                                _inside = False
                                for _xa, _xb in zip(sorted(_mxs), sorted(_mxs)[1:]):
                                    if _xa < _vx < _xb:
                                        _inside = True
                                        break
                                if not _inside:
                                    continue
                                if min(_vy0, _vy1) <= _my0 and max(_vy0, _vy1) >= _my1:
                                    _divs.append(
                                        [
                                            round(_vx, 1),
                                            round(min(_vy0, _vy1), 1),
                                            round(max(_vy0, _vy1), 1),
                                        ]
                                    )
                                    if len(_divs) >= 8:
                                        break
                            if len(_divs) >= 8:
                                break
                        _fold_rep["divided_lanes"].append(
                            {
                                "at": _ma,
                                "lanes": _ml.get("lanes"),
                                "divided": bool(_divs),
                                "dividers": _divs,
                            }
                        )
                except Exception:  # noqa: BLE001 — evidence best-effort
                    pass
                # Lattice column inference: subdivide multi-lane cells
                # whose lanes are separated by evidenced boundaries
                # (drawn verticals, image edges, span-free gutters).
                # Separator runs never cut (within-column alignment).
                # Store is per-address sub-cells; the parent grid, emit,
                # and flow are untouched (ragged unions are a later
                # stage) — the viewer renders the subdivision.
                _fold_rep["subdivided"] = []
                try:
                    from learning_platform.pipeline.document.table_builder import (
                        subdivide_lattice_cell as _subdivide,
                    )

                    for _ml in _fold_rep.get("multi_lane", []):
                        _ma = _ml.get("at")
                        if _ma not in _fold_groups:
                            continue
                        try:
                            _ri, _ci = int(_ma[0]), int(_ma[1])
                        except (TypeError, ValueError, IndexError):
                            continue
                        _cbox = _fold_boxes.get(_ma)
                        if _cbox is None:
                            continue
                        _clns = [ln for ln in (_fold_groups.get(_ma, []) or [])]
                        if len(_clns) < 2:
                            continue
                        _cimgs = []
                        for _im in _fold_rep.get("images", []):
                            try:
                                _ib = tuple(float(v) for v in _im.get("bbox", []))
                            except (TypeError, ValueError):
                                continue
                            if len(_ib) != 4:
                                continue
                            if not (
                                _ib[2] < _cbox[0]
                                or _ib[0] > _cbox[2]
                                or _ib[3] < _cbox[1]
                                or _ib[1] > _cbox[3]
                            ):
                                _cimgs.append(_ib)
                        try:
                            _op = _subdivide(
                                list(_clns),
                                tuple(float(v) for v in _cbox),
                                page=page,
                                image_boxes=_cimgs,
                            )
                        except Exception:  # noqa: BLE001 — no split
                            _op = None
                        if not _op:
                            continue
                        try:
                            _subs = t.table_subcells
                            if not isinstance(_subs, dict):
                                _subs = {}
                                t.table_subcells = _subs
                        except (TypeError, AttributeError):
                            continue
                        _addrs = []
                        _sboxes: dict = {}
                        for _si, _sb in enumerate(_op.get("boxes", [])):
                            _key = (_ri, _ci, int(_si))
                            try:
                                _lns = list(_op.get("items", {}).get(_si, []))
                            except (TypeError, AttributeError):
                                _lns = []
                            try:
                                _sbox = [float(v) for v in _sb]
                            except (TypeError, ValueError):
                                continue
                            if len(_sbox) != 4:
                                continue
                            _subs[_key] = {"box": _sbox, "lines": _lns}
                            _sboxes[_key] = _sbox
                            _addrs.append(_key)
                        if not _addrs:
                            continue
                        # Re-home image and residue evidence to the
                        # sub-boxes that now own the ink (center-in-box,
                        # same idiom as the table-level homing).
                        try:
                            for _im in _fold_rep.get("images", []):
                                try:
                                    if tuple(_im.get("at", ())) != (_ri, _ci):
                                        continue
                                    _bb = [float(v) for v in _im.get("bbox", [])]
                                except (TypeError, ValueError, AttributeError):
                                    continue
                                if len(_bb) != 4:
                                    continue
                                _cx = (_bb[0] + _bb[2]) / 2.0
                                _cy = (_bb[1] + _bb[3]) / 2.0
                                for _sk, _sb in _sboxes.items():
                                    if _sb[0] <= _cx <= _sb[2] and _sb[1] <= _cy <= _sb[3]:
                                        _im["at"] = _sk
                                        break
                            for _rs in _fold_rep.get("residue", []):
                                try:
                                    _of = [tuple(o) for o in (_rs.get("of", []) or [])]
                                except (TypeError, AttributeError):
                                    continue
                                if (_ri, _ci) not in _of:
                                    continue
                                try:
                                    _rb = [float(v) for v in _rs.get("bbox", [])]
                                except (TypeError, ValueError, AttributeError):
                                    continue
                                if len(_rb) != 4:
                                    continue
                                _cx = (_rb[0] + _rb[2]) / 2.0
                                _cy = (_rb[1] + _rb[3]) / 2.0
                                _new_of = []
                                for _sk, _sb in _sboxes.items():
                                    if _sb[0] <= _cx <= _sb[2] and _sb[1] <= _cy <= _sb[3]:
                                        _new_of.append(_sk)
                                if _new_of:
                                    _rs["of"] = _new_of
                        except Exception:  # noqa: BLE001 — keep parent
                            pass
                        _fold_rep["subdivided"].append(
                            {
                                "at": list(_ma) if isinstance(_ma, (tuple, list)) else _ma,
                                "boundaries": _op.get("boundaries", []),
                                "evidence": _op.get("evidence", {}),
                                "subs": _addrs,
                            }
                        )
                except Exception:  # noqa: BLE001 — inference never blocks
                    pass
                t.table_audit = {"fold": _fold_rep}
        except Exception:  # noqa: BLE001 — ledger never blocks the fold
            pass
        # Grid backfill (0.7): the assignment knows each fenced line's
        # true (band, col); stamp it so tree threading can trust
        # grid_row/grid_col instead of the coarse segment id. Indices
        # only — no geometry, no thresholds.
        try:
            for _bi, _brow in enumerate(line_grid):
                for _ci, _lns in enumerate(_brow):
                    for _ln in _lns:
                        try:
                            _ln.grid_row = int(_bi)
                            _ln.grid_col = int(_ci)
                        except Exception:  # noqa: BLE001 — stamp best-effort
                            pass
        except Exception:  # noqa: BLE001 — backfill never blocks resolve
            pass
        # Regrouped lines carry stale script roles from foreign line
        # contexts (marked before the fold). Re-mark each fenced line
        # against its own baseline so emit fusion and the tree see
        # self-consistent marks; size-uniform lines keep their
        # segment verdict inside the helper.
        try:
            from learning_platform.pipeline.document.scripts import (
                mark_line_scripts as _remark,
            )

            for _row in line_grid:
                for _lns in _row:
                    for _ln in _lns:
                        try:
                            _remark(_ln)
                        except Exception:  # noqa: BLE001 — keep stale mark
                            pass
        except Exception:  # noqa: BLE001 — remark never blocks resolve
            pass
        done_ids = {id(ln) for ln in done}
        for b in layout.blocks_in_order():
            if b.kind == BlockKind.TABLE:
                continue
            b.lines[:] = [ln for ln in b.lines if id(ln) not in done_ids]


def _remark_grid_cells(layout: PageLayout) -> None:
    """Post-rebuild cell-scope marking (inferred matrixed groups).

    Cells are whole only after the rebuild stamps grid_row; fragment
    verdicts stand until then. Per (sub-row, slot): alnum-filtered
    regime via the shared applier (uniform cells keep verdicts),
    plus run inheritance for shard-split scripts. Same functions as
    line marking — the population is the only new input. Never blocks
    resolve; Table B steadiness arbitrates scope.
    """
    try:
        from learning_platform.pipeline.document.inferred_grid import (
            slot_index as _slot_index,
        )
        from learning_platform.pipeline.document.scripts import (
            mark_cell_population as _mark_cell,
        )
    except Exception:  # noqa: BLE001 — no marking without the passes
        return
    for b in layout.blocks_in_order():
        try:
            mg = getattr(b, "matrixed_group", None)
        except Exception:  # noqa: BLE001 — next block
            continue
        if mg is None or not bool(getattr(mg, "inferred", False)):
            continue
        try:
            slots = [tuple(x) for x in (getattr(mg, "x_bands", []) or [])]
        except (TypeError, ValueError):
            continue
        if not slots:
            continue
        per: dict = {}
        for ln in getattr(b, "lines", []) or []:
            try:
                ri = int(getattr(ln, "grid_row", -1))
            except (TypeError, ValueError):
                continue
            if ri < 0:
                continue
            try:
                ci = _slot_index(float(ln.bbox[0]), slots)
                if ci is None:
                    continue
            except (TypeError, ValueError, IndexError):
                continue
            per.setdefault((ri, ci), []).append(ln)
        for lns in per.values():
            try:
                spans = [s for ln in lns for s in (ln.spans or [])]
                _mark_cell(spans)
            except Exception:  # noqa: BLE001 — keep fragment verdicts
                continue


def _attach_labels(layout: PageLayout) -> None:
    figures = [b for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]
    if not figures:
        return
    fig_boxes = [f.bbox for f in figures]
    _pad = near_pad(layout.grid_med_h or DEGENERATE_MED_H_PT)
    # Collect table text for generic dedup: figure tick labels that duplicate table/equation need not be figure labels
    table_texts: set[str] = set()
    for b in layout.blocks_in_order():
        if b.kind == BlockKind.TABLE and b.table_cells:
            for row in b.table_cells:
                for c in row:
                    if c:
                        table_texts.add(" ".join(str(c).strip().lower().split()))
                        # also numeric tokens
                        for tok in re.findall(r"[\d\.]+", str(c)):
                            table_texts.add(tok.strip().lower())
        if b.kind == BlockKind.EQUATION_SET:
            for ln in b.lines:
                for tok in re.findall(r"[\d\.]+|[A-Za-z]+", ln.text):
                    table_texts.add(tok.strip().lower())
    consumed: set[int] = set()
    for col in layout.columns:
        for block in col.blocks:
            if block.kind in (
                BlockKind.FIGURE,
                BlockKind.TABLE,
                BlockKind.EQUATION_SET,
                BlockKind.MATRIXED_GROUP,
                BlockKind.LINED_FIELD_GROUP,
            ):
                continue
            keep = []
            for idx, line in enumerate(block.lines):
                # Header-strip lines (y0 < 80: 'Unit: Mathematics' under art
                # reaching the header zone) are furniture, never labels.
                # Captions live on/below their art, never in the header strip.
                if line.bbox[1] < label_top_zone(layout.height):
                    keep.append(line)
                    continue
                # OCR-recovered void text is content by construction, never a
                # label. Attaching it would rebuild the pill-farm anti-pattern
                # (43 labels on one figure) that typed labels replaced.
                if line.spans and all(s.provenance.detector == Detector.OCR for s in line.spans):
                    keep.append(line)
                    continue
                text = line.text.strip()
                # Generic tick filter: pure numeric ticks (7.0, 0.05) that already live in a table are not figure labels for LLM
                nt = " ".join(text.lower().split())
                if nt in table_texts:
                    keep.append(line)
                    continue
                if re.fullmatch(r"[\d\.\s,]+", text) and any(
                    tok in table_texts for tok in re.findall(r"[\d\.]+", text)
                ):
                    keep.append(line)
                    continue
                overlaps = [(_overlap(line.bbox, fb) if fb else 0.0) for fb in fig_boxes]
                best = max(overlaps) if overlaps else 0.0
                # Caption by pattern + adjacency (never containment):
                # a 'Figure/Example/Table N' line next to art belongs to
                # the art, however long the caption runs. Proximity, not
                # enclosure — interior text with no pattern flows on.
                _cap = re.match(r"(?i)^(figure|example|table)\s*\d+", text)
                _near_idx = -1
                if _cap:
                    for i, fb in enumerate(fig_boxes):
                        if (
                            line.bbox[0] >= fb[0] - _pad
                            and line.bbox[1] >= fb[1] - _pad
                            and line.bbox[2] <= fb[2] + _pad
                            and line.bbox[3] <= fb[3] + _pad
                        ):
                            _near_idx = i
                            break
                if _cap and (best > 0 or _near_idx >= 0):
                    owner = (
                        int(max(range(len(figures)), key=lambda i: overlaps[i]))
                        if best > 0 and overlaps
                        else _near_idx
                    )
                    figures[owner].labels.append(
                        FigureLabel(
                            text=text,
                            bbox=line.bbox,
                            overlap=round(best, TWIN_ROUND_NDIGITS),
                        )
                    )
                    consumed.add(id(line))
                    continue
                if (
                    text
                    and len(text) < LABEL_MAX_LEN_CHARS
                    and (not _SENTENCE_RE.search(text) and not _looks_like_math(text))
                ):
                    owner = (
                        int(max(range(len(figures)), key=lambda i: overlaps[i])) if overlaps else 0
                    )
                    if best <= LABEL_NEAR_MIN_COVER and len(text) < LABEL_NEAR_MAX_LEN:
                        for i, fb in enumerate(fig_boxes):
                            if (
                                line.bbox[0] >= fb[0] - _pad
                                and line.bbox[1] >= fb[1] - _pad
                                and line.bbox[2] <= fb[2] + _pad
                                and line.bbox[3] <= fb[3] + _pad
                            ):
                                best, owner = LABEL_INIT_BEST, i
                                break
                    if best > LABEL_NEAR_MIN_COVER:
                        # Drop tick-like labels that duplicate table/equation for LLM — keep only non-redundant figure ink
                        if nt in table_texts or (
                            re.fullmatch(r"[\d\.\s,]+", text)
                            and len(text.strip()) < TICK_LABEL_MAX_LEN
                        ):
                            keep.append(line)
                            continue
                        figures[owner].labels.append(
                            FigureLabel(
                                text=text,
                                bbox=line.bbox,
                                overlap=round(best, TWIN_ROUND_NDIGITS),
                            )
                        )
                        consumed.add(id(line))
                        continue
                keep.append(line)
            block.lines[:] = keep
    # Post-filter: systematic drop of graph tick labels — keep figure image for student, table/equation already in canonical for LLM via grid, not regex on values
    try:
        for fig in figures:
            # Large plot figures (e.g., p3 360×210, p4 360×210) — ticks/axis labels are textual representation of the graph, already in TABLE/EQUATION via grid
            w = fig.bbox[2] - fig.bbox[0] if len(fig.bbox) == 4 else 0
            h = fig.bbox[3] - fig.bbox[1] if len(fig.bbox) == 4 else 0
            is_plot = w > plot_min_side_x(
                layout.width or DEGENERATE_PAGE_W_PT
            ) and h > plot_min_side_y(layout.height or DEGENERATE_PAGE_H_PT)
            if is_plot:
                # Keep legend/caption/part labels; drop only tick-like
                # fragments and table-duplicate text (graph content already
                # in TABLE via grid). Verb legends always survive; word
                # labels survive unless duplicated in table/equation text.
                kept: list[FigureLabel] = []
                for lb in fig.labels:
                    t = lb.text.strip()
                    words = re.findall(r"[A-Za-z]{3,}", t)
                    if len(words) >= 2 and _has_verb(t):
                        kept.append(lb)
                        continue
                    # Fragment-scale only: a full derivation line can be
                    # wordless under the 3-letter rule ('100 in. x 1 ft ...'
                    # — 'in'/'ft' are 2 chars) yet carry real ink (p40).
                    # Drop only tick-scale fragments; longer lines stay as
                    # labels (redundant at worst, never lost).
                    if (not words or re.fullmatch(r"[\d\.\s,]+", t)) and len(
                        t
                    ) <= TICK_LABEL_MAX_LEN:
                        continue
                    nt = re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()
                    # Dedup is safe only when table/equation text covers the
                    # whole label (its words survive in the table node). The
                    # reverse — a table token inside a longer label ('of' in
                    # 'volume of stack = ...') — is not duplication; dropping
                    # it loses words that live nowhere else (p40).
                    dup = False
                    for tt in table_texts:
                        ntt = re.sub(r"[^a-z0-9]+", " ", tt.lower()).strip()
                        if nt and ntt and nt in ntt:
                            dup = True
                            break
                    if not dup:
                        kept.append(lb)
                fig.labels = kept
                continue
            kept: list[FigureLabel] = []
            for lb in fig.labels:
                t = lb.text.strip()
                nt = re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()
                # Same coverage rule as the plot branch above: drop only
                # when table/equation text contains the whole label.
                is_dup = False
                for tt in table_texts:
                    ntt = re.sub(r"[^a-z0-9]+", " ", tt.lower()).strip()
                    if nt and ntt and nt in ntt:
                        is_dup = True
                        break
                if is_dup:
                    continue
                if re.fullmatch(r"[\d\.\s,]+", t) and len(t.strip()) < LABEL_NUMERIC_MAX_LEN:
                    continue
                kept.append(lb)
            fig.labels = kept
            if fig.labels and all(
                re.fullmatch(r"[\d\.\s,]+|[A-Za-z\s\(\)]+", lb.text.strip()) for lb in fig.labels
            ):
                if not any(
                    len(re.findall(r"[A-Za-z]{3,}", lb.text)) >= 2 and _has_verb(lb.text)
                    for lb in fig.labels
                ):
                    # Keep genuine word labels ('Axle'); drop only tick-like
                    # fragments. Wiping everything loses the line from flow
                    # (already consumed above) — data loss, not dedup.
                    fig.labels = [
                        lb for lb in fig.labels if re.findall(r"[A-Za-z]{3,}", lb.text.strip())
                    ]
    except Exception:
        pass


_AUX_VERBS = frozenset(
    {
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "has",
        "have",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "can",
        "could",
        "shall",
        "should",
        "may",
        "might",
        "must",
    }
)


def _has_verb(text: str) -> bool:
    """Auxiliary-verb heuristic: prose asserting something uses one;
    caption fragments ('direction: "to the left",') never do. Decides
    short label-matching lines the sentence regex misreads (it fires on
    any two 3-letter words, verb or not).
    """
    words = re.findall(r"[A-Za-z]+", text.lower())
    return any(w in _AUX_VERBS for w in words)


def _label_norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _dedupe_label_flow(layout: PageLayout) -> None:
    """Label/flow exclusivity (D6): one line, one home.

    Attach consumes caption lines into figure labels, but near-identical
    shards stay in flow ('direction:' vs label 'direction: "to the',
    '5N' vs in-art '5 N'). A short non-sentence flow line subsumed by an
    attached label is the same ink twice — but ONLY near art. A
    body-positioned line ('direction:' wrapping a section head at x=144)
    merely shares words with a caption ('direction:' under an arrow at
    x=416): different ink, both homes legitimate. So dedupe applies
    exclusively inside figure neighborhoods (overlap or near-pad); body
    flow far from all art is never a candidate. Long sentences never
    match (labels cap at 40 chars), so prose mentioning caption words is
    untouched. Tiny debris (≤6 chars: '↑', '10 ←', '5N') near an
    already-labeled figure is diagram ink the figure owns — dropped even
    without a text match, unless it reads as math (equation flow).
    """
    figs = [b for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]
    if not figs:
        return
    fig_boxes = [f.bbox for f in figs]
    labels = [_label_norm(lb.text) for f in figs for lb in f.labels]
    labels = [lb for lb in labels if lb]
    raw_labels = [lb.text for f in figs for lb in f.labels if _label_norm(lb.text)]
    labeled_boxes = [f.bbox for f in figs if f.labels]
    _pad = near_pad(layout.grid_med_h or DEGENERATE_MED_H_PT)
    for b in layout.blocks_in_order():
        if b.kind in (
            BlockKind.FIGURE,
            BlockKind.TABLE,
            BlockKind.HEADING,
            BlockKind.EQUATION_SET,
            BlockKind.MATRIXED_GROUP,
            BlockKind.LINED_FIELD_GROUP,
        ):
            continue
        keep = []
        for ln in b.lines:
            if not _near_any(ln.bbox, fig_boxes, _pad):
                keep.append(ln)
                continue
            text = ln.text.strip()
            # Short caption-shaped lines read as "sentences" to the regex
            # (any two 3-letter words) but carry no verb — the label match
            # is stronger evidence. Prose asserting something uses an
            # auxiliary verb and survives.
            sentence_like = bool(_SENTENCE_RE.search(text)) and (
                len(text) > MARGIN_NOTE_MIN_LEN or _has_verb(text)
            )
            if len(text) <= LABEL_MAX_LEN_CHARS and not sentence_like:
                norm = _label_norm(text)
                squashed = re.sub(r"\s+", "", norm)
                if (
                    labels
                    and squashed
                    and any(squashed in re.sub(r"\s+", "", lb) for lb in labels)
                ):
                    continue
                # Caption plus a few trailing words ('direction: "to the'
                # vs 'direction: "to the left",'): the flow line adds ≤10
                # chars to a label — the same ink, not a mentioning
                # sentence (those add clauses, not fragments). The label
                # must open the flow line: a label appearing mid/end is a
                # mention ('Long Radio Waves' mentions the 'Radio Waves'
                # axis label), and a unit-only label ('MPH') inside a value
                # line ('33 ± 1 MPH') is backwards — the label carries the
                # unit, the flow line carries the value. Only a label with
                # content words (a lowercase run) absorbs flow this way;
                # exact duplicates are still caught above.
                if (
                    labels
                    and squashed
                    and any(
                        squashed.startswith(re.sub(r"\s+", "", lb))
                        and len(squashed) - len(re.sub(r"\s+", "", lb)) <= LABEL_SUBSUME_MAX_ADD
                        and re.search(r"[a-z]", raw)
                        for lb, raw in zip(labels, raw_labels)
                    )
                ):
                    continue
                if (
                    len(text) <= LABEL_TINY_MAX_LEN
                    and labeled_boxes
                    and _near_labeled(ln.bbox, labeled_boxes, _pad)
                ):
                    # Math shards ('FT') are equation flow, not diagram ink:
                    # the attach pass claims them for neither labels nor
                    # prose, and neither does this rule. Word fragments
                    # ('Long' of a split 'Long Radio Waves') stay visible
                    # as flow shards — dropping them loses text the figure
                    # does not carry; only wordless ticks drop here.
                    if not _looks_like_math(text) and not re.findall(r"[A-Za-z]{3,}", text):
                        continue
            keep.append(ln)
        b.lines[:] = keep


def _near_any(box: tuple, boxes: list, pad: float) -> bool:
    for fb in boxes:
        if (
            box[0] >= fb[0] - pad
            and box[1] >= fb[1] - pad
            and box[2] <= fb[2] + pad
            and box[3] <= fb[3] + pad
        ):
            return True
        ix0, iy0 = max(box[0], fb[0]), max(box[1], fb[1])
        ix1, iy1 = min(box[2], fb[2]), min(box[3], fb[3])
        if ix1 > ix0 and iy1 > iy0:
            return True
        # Adjacent (edge within pad): a caption shard beside its figure
        # duplicates all the same without overlapping it. Captions also
        # stack BELOW their art (the p2 'direction:' shard sits 18pt
        # under its figure against a 15pt pad): the downward gap gets
        # 2x pad, every other direction keeps pad.
        if (
            box[0] - fb[2] <= pad
            and fb[0] - box[2] <= pad
            and box[1] - fb[3] <= pad
            and fb[1] - box[3] <= pad
        ):
            return True
        if (
            box[0] - fb[2] <= pad
            and fb[0] - box[2] <= pad
            and 0.0 <= box[1] - fb[3] <= near_down(pad)
            and fb[1] <= box[3]
        ):
            return True
    return False


def _near_labeled(box: tuple, labeled_boxes: list, pad: float) -> bool:
    for fb in labeled_boxes:
        if (
            box[0] >= fb[0] - pad
            and box[1] >= fb[1] - pad
            and box[2] <= fb[2] + pad
            and box[3] <= fb[3] + pad
        ):
            return True
        ix0, iy0 = max(box[0], fb[0]), max(box[1], fb[1])
        ix1, iy1 = min(box[2], fb[2]), min(box[3], fb[3])
        if ix1 > ix0 and iy1 > iy0:
            return True
    return False


def _finalize_roles(layout: PageLayout) -> None:
    for block in layout.blocks_in_order():
        if block.kind in (
            BlockKind.FIGURE,
            BlockKind.TABLE,
            BlockKind.HEADING,
            BlockKind.MATRIXED_GROUP,
            BlockKind.LINED_FIELD_GROUP,
        ):
            continue
        if block.lines and all(ln.is_display_math for ln in block.lines):
            block.kind = BlockKind.EQUATION_SET
            block.role_confidence = ROLE_CONF_HIGH


def _heading_size(block) -> float:
    sizes = sorted(s.size for ln in block.lines for s in ln.spans if s.size > 0)
    return sizes[len(sizes) // 2] if sizes else 0.0


def _merge_heading_runs(layout: PageLayout) -> None:
    """Adjacent headings merge only on compatible evidence (D4).

    SEGMENT splits every heading-like line (wrapped titles rejoin here),
    but blind merging fuses unrelated regions ('Success Criteria:' +
    'Notes:', title + section head, 'Vectors' + 'Vectors'). Merge needs
    the same x-band (unit-relative), the same size class (±15%), and a small gap
    (<1.5 median line height). Byte-identical adjacent headings ('Vectors
    Vectors' doubled across blocks) dedupe to one.
    """
    for col in layout.columns:
        heights = sorted(
            ln.bbox[3] - ln.bbox[1]
            for b in col.blocks
            for ln in b.lines
            if ln.bbox[3] > ln.bbox[1]
        )
        med_h = page_med(
            heights, getattr(layout, "doc_units", None), "unit_line", DEGENERATE_MED_H_PT
        )
        merged: list[Block] = []
        for block in col.blocks:
            if (
                merged
                and merged[-1].kind == BlockKind.HEADING
                and block.kind == BlockKind.HEADING
                and _headings_compatible(merged[-1], block, med_h)
            ):
                prev = merged[-1]
                seen = {l.text.strip() for l in prev.lines}
                fresh = [ln for ln in block.lines if ln.text.strip() not in seen]
                if not fresh:
                    continue  # identical heading doubled across blocks: keep one
                prev.lines.extend(fresh)
                xs = [prev.bbox[0], block.bbox[0]]
                ys = [prev.bbox[1], block.bbox[1]]
                xe = [prev.bbox[2], block.bbox[2]]
                ye = [prev.bbox[3], block.bbox[3]]
                prev.bbox = (min(xs), min(ys), max(xe), max(ye))
            else:
                merged.append(block)
        col.blocks[:] = merged


def _headings_compatible(a, b, med_h: float) -> bool:
    if abs(a.bbox[0] - b.bbox[0]) > rejoin_head_compat(med_h):
        return False
    sa, sb = _heading_size(a), _heading_size(b)
    if sa and sb and abs(sa - sb) / max(sa, sb) > MERGE_SAME_SIZE_DRIFT_FRAC:
        return False
    # Wrapped titles continue within a line pitch; a 19pt gulf is a new
    # region ('Success Criteria:' + 'Notes:', title + section head).
    return (b.bbox[1] - a.bbox[3]) < head_pitch(med_h)


def _promote_toc_headings(layout: PageLayout, toc_titles) -> int:
    """Promote prose blocks the document outline names as headings.

    Native outline (doc.get_toc) is the typesetter's own assertion: a
    PROSE block whose normalized text exactly equals an outline title on
    this page is a missed geometric heading. Exact normalized equality
    only — no similarity threshold, so no new tuning constant. Never
    overrides non-prose kinds; outline-promoted headings carry
    ROLE_CONF_HIGH (below geometry-elected 1.0) so the dry run can tell
    them apart. toc_titles=None (no outline) is a no-op: pure custom.
    """
    if not toc_titles:
        return 0
    wanted = {" ".join(str(t).lower().split()) for t in toc_titles}
    wanted.discard("")
    if not wanted:
        return 0
    promoted = 0
    for block in layout.blocks_in_order():
        if block.kind != BlockKind.PROSE or not block.lines:
            continue
        text = " ".join(ln.text for ln in block.lines)
        if " ".join(text.lower().split()) in wanted:
            block.kind = BlockKind.HEADING
            block.role_confidence = ROLE_CONF_HIGH
            promoted += 1
    return promoted


def _drop_empty_blocks(layout: PageLayout) -> None:
    for col in layout.columns:
        col.blocks[:] = [
            b
            for b in col.blocks
            if b.lines
            or b.kind
            in (
                BlockKind.FIGURE,
                BlockKind.TABLE,
                BlockKind.LINED_FIELD_GROUP,
                getattr(BlockKind, "MATRIXED_GROUP", "matrixed-group"),
            )
        ]  # LINED_FIELD_GROUP persists even when line-less (grid-derived)
