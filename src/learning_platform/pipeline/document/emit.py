"""Document pipeline emit — layout blocks → canonical node dicts (narrow bridge).

The unified model stays authoritative through RESOLVE+VERIFY. EMIT translates
the verified layout into the existing canonical node shape so STRUCTURE can
reuse the unit builder, book assembler, figure hydration, and the UI contract
unchanged (including ``metadata.block_group`` grouping). No information is
invented here: shards stay shards, labels stay labels, tables without provider
grids stay degraded rather than guessed.
"""

from __future__ import annotations

import contextlib
import os
import re
import uuid

from learning_platform.pipeline.document import math_helper as _math_helper
from learning_platform.pipeline.document.inferred_grid import (
    slot_index as _slot_index,
)
from learning_platform.pipeline.document.markers import STRIP_RE as _BULLET_STRIP_RE
from learning_platform.pipeline.document.markers import is_display_math_line
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Detector,
    PageLayout,
)
from learning_platform.pipeline.document.profile import (
    arrow_gap_floor,
    arrow_row_gap,
    art_row_overlap,
    bar_center_gap,
    merge_overlap,
    bar_side_gap,
    base_back,
    base_daylight,
    base_far_gap,
    base_far,
    base_gap,
    center_align,
    DEGENERATE_MED_H_PT,
    figure_band_tol,
    FLOAT_EQ_EPS_PT,
    fused_size_drift,
    stack_touch_tol,
    LABEL_NEAR_MAX_LEN,
    MATH_SCORE_GAP_WEIGHT,
    pair_daylight,
    pair_vovl,
    peer_floor,
    peer_min_w,
    peer_share,
    peer_x_tol,
    QUORUM_MIN_COUNT,
    radical_overbar_gap,
    radical_overbar_tol,
    radical_run_gap,
    ROLE_CONF_HIGH,
    script_displace_tol,
    script_overhang_tol,
    script_shift_tol,
    script_xoverlap_tol,
    slash_blocker_tol,
    SLASH_HALF_MAX_LEN,
    small_size,
    span_order_tol,
    stack_center_tol,
    stack_half_gap,
    stack_half_xoverlap,
    stack_pair_gap_max,
    stack_pair_gap_min,
    stack_vovl,
    stack_xoverlap,
    token_align_tol,
    walk_center_strict,
    walk_center_tol,
    walk_den_edge,
    walk_num_edge,
    walk_side_strict,
    WORD_MIN_LEN,
    workspace_gap,
    script_gap_ceiling,
)

#: Env flag selecting the PEMDAS-tree equation renderer. Off by default:
#: ``LEARNING_PLATFORM_MATH_TREE=1`` routes equation lines through
#: ``math_helper.parse_equation`` with fallback to the legacy renderer
#: on any failure, so output is never lost.
_MATH_TREE_ENV = "LEARNING_PLATFORM_MATH_TREE"


def _use_math_tree(explicit: bool | None = None) -> bool:
    """True when the tree renderer is selected (explicit flag wins)."""
    if explicit is not None:
        return explicit
    return os.environ.get(_MATH_TREE_ENV, "") != "0"


def _new_id(seed: str | None = None) -> str:
    """Emit ids deterministic per (page, area, kind, order) when seeded.

    Same layout in → same ids out, so culprit node refs stay trackable
    across extraction attempts. Unseeded calls keep uuid4 randomness.
    """
    if seed is None:
        return str(uuid.uuid4())
    return str(uuid.uuid5(uuid.NAMESPACE_URL, seed))


def _block_group(block_index: int | str) -> str:
    import hashlib

    return "bg-" + hashlib.sha256(f"doc:{block_index}".encode()).hexdigest()[:8]


def emit_nodes(layout: PageLayout, *, math_tree: bool | None = None) -> list[dict]:
    """Translate one verified page layout to canonical node dicts.

    ``math_tree`` selects the equation renderer: True forces the
    PEMDAS-tree path, False forces legacy, None (default) follows the
    ``LEARNING_PLATFORM_MATH_TREE`` env flag (on unless "0").
    """
    nodes: list[dict] = []
    use_tree = _use_math_tree(math_tree)
    order = 0
    for ci, col in enumerate(layout.columns):
        for bi, block in enumerate(col.blocks):
            # Group seed includes the column: bare bi collides across
            # columns (two col-0/bi-0 blocks would card together).
            group = _block_group(f"{ci}:{bi}")
            anchor = block.kind in (BlockKind.FIGURE, BlockKind.TABLE, BlockKind.EQUATION_SET)
            if block.kind == BlockKind.FIGURE:
                # Keep plot figures even with empty caption/labels; drop tick figures that are part of a TABLE lattice via grid (ticks already in TABLE for LLM) — no pt math for non-math
                if (not block.caption or str(block.caption).strip() in ("", "-", "--")) and not block.labels:
                    is_tick = False
                    _ftol = figure_band_tol(layout.grid_med_h or DEGENERATE_MED_H_PT)
                    # Grid lattice: tick lives inside/overlapping a TABLE bbox at same grid_col (p3), or in rail band when no TABLE (p4/p5)
                    for tcol in layout.columns:
                        for tb in tcol.blocks:
                            if tb.kind != BlockKind.TABLE or not tb.table_cells:
                                continue
                            fx0, fy0, fx1, fy1 = block.bbox
                            tx0, ty0, tx1, ty1 = tb.bbox
                            # grid cell vs table bbox
                            inside = (fx0 >= tx0 - _ftol and fx1 <= tx1 + _ftol
                                        and fy0 >= ty0 - _ftol and fy1 <= ty1 + _ftol)
                            overlap = not (fx1 < tx0 or fx0 > tx1 or fy1 < ty0 or fy0 > ty1)
                            # tick at TABLE's grid_col (left edge) — grid, not w<0.1
                            if (inside or overlap) and block.grid_col == tb.grid_col:
                                is_tick = True
                                break
                        if is_tick:
                            break
                    # Fallback for pages with no TABLE: body band via census (grid), not area — ticks inside body band edge, plot outside
                    if not is_tick:
                        try:
                            roles = (layout.census.band_roles if layout.census else []) or []
                            bands = (layout.census.column_bands if layout.census else []) or []
                            body_x = None
                            for i, r in enumerate(roles):
                                if r == "body" and i < len(bands):
                                    body_x = bands[i]
                                    break
                            if body_x:
                                bx0, bx1 = body_x
                                fx0 = block.bbox[0]
                                # tick at body left edge (x≈132) inside band, plot at x167 outside band — grid, not area
                                if bx0 - _ftol <= fx0 <= bx1 + _ftol:
                                    # many small ticks share same x at band edge, plot is outside
                                    # check if there exists a larger figure outside band on same page
                                    has_outside = any(
                                        b.bbox[0] > bx1 + _ftol
                                        for c in layout.columns for b in c.blocks
                                        if b.kind == BlockKind.FIGURE and b.bbox[2] > b.bbox[0]
                                    )
                                    if has_outside:
                                        is_tick = True
                        except Exception:
                            pass
                    if not is_tick:
                        try:
                            roles = (layout.census.band_roles if layout.census else []) or []
                            bands = (layout.census.column_bands if layout.census else []) or []
                            for i, r in enumerate(roles):
                                if r != "rail":
                                    continue
                                rx0, rx1 = bands[i] if i < len(bands) else (0,0)
                                fx0 = block.bbox[0]
                                if rx0 - _ftol <= fx0 <= rx1 + _ftol:
                                    is_tick = True
                                    break
                        except Exception:
                            pass
                    if is_tick:
                        continue
                nodes.append(_figure_node(layout, block, group, True, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.TABLE:
                if block.table_rows > 0 and block.table_cells:
                    # Lattice table: real table node from the grid extract.
                    nodes.append(_table_node(layout, block, group, True, order, column_no=ci))
                    order += 1
                else:
                    # No grid (legacy art table): keep art + lines visible.
                    nodes.append(_figure_node(layout, block, group, True, order, column_no=ci))
                    order += 1
                    if block.lines:
                        nodes.append(_paragraph_node(layout, block, group, False, order, column_no=ci))
                        order += 1
            elif block.kind in (BlockKind.LINED_FIELD_GROUP, getattr(BlockKind, "MATRIXED_GROUP", "matrixed-group")):
                nodes.append(_lined_field_group_node(
                    layout, block, group, True, order, column_no=ci,
                    math_tree=use_tree))
                order += 1
            elif block.kind == BlockKind.BULLET_LIST:
                nodes.append(_list_node(layout, block, group, False, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.HEADING:
                if (block.lines and all(getattr(ln, "math_track", False) for ln in block.lines)
                        and all(is_display_math_line(list(getattr(ln, "spans", None) or []),
                                                     getattr(ln, "bars", ())) for ln in block.lines)):
                    # Math track + display shape: every line carries math ink
                    # AND reads as display math (relation or math-majority
                    # without prose words). The heading label is a fallback
                    # misclassification. Route per-line through the equation
                    # renderer (text fallback mirrors EQUATION_SET below).
                    # Prose-with-inline-math stays a heading: the display
                    # gate (not bare math-track) decides.
                    for ln in block.lines:
                        latex = (_equation_latex(ln, math_tree=use_tree).strip()
                                 or ln.text.strip())
                        nodes.append(_equation_node(
                            layout, latex, ln.bbox, group, True, order,
                            column_no=ci, spans=getattr(ln, "spans", ()),
                            bars=getattr(ln, "bars", ())))
                        order += 1
                else:
                    nodes.append(_heading_node(layout, block, group, False, order, column_no=ci))
                    order += 1
            elif block.kind == BlockKind.EQUATION_SET:
                for ln in block.lines:
                    latex = (_equation_latex(ln, math_tree=use_tree).strip()
                             or ln.text.strip())
                    nodes.append(_equation_node(layout, latex, ln.bbox, group, True, order,
                                                   column_no=ci, spans=getattr(ln, "spans", ()),
                                                   bars=getattr(ln, "bars", ())))
                    order += 1
            else:
                # Math track, gated by the display-line classifier: every
                # line math-tracked AND display-math routes per-line through
                # the equation renderer. The bare all-lines test overreached
                # (p1393: 9 'where…'-sentences became KaTeX English); the
                # classifier keeps prose-with-inline-math in prose while
                # real display lines ('L = …', fraction rows) route out.
                if (block.lines and all(getattr(ln, "math_track", False) for ln in block.lines)
                        and all(is_display_math_line(
                            list(getattr(ln, "spans", None) or []),
                            getattr(ln, "bars", ())) for ln in block.lines)):
                    for ln in block.lines:
                        latex = (_equation_latex(ln, math_tree=use_tree).strip()
                                 or ln.text.strip())
                        nodes.append(_equation_node(
                            layout, latex, ln.bbox, group, True, order,
                            column_no=ci, spans=getattr(ln, "spans", ()),
                            bars=getattr(ln, "bars", ())))
                        order += 1
                    continue
                text = "\n".join(ln.text for ln in block.lines).strip()
                if text:
                    nodes.append(_paragraph_node(layout, block, group, False, order, text=text, column_no=ci))
                    order += 1
    _assign_layout_rows(layout.page_no, nodes, layout.grid_med_h or DEGENERATE_MED_H_PT)
    _link_table_title_headers(nodes)
    _order_nodes_by_row(nodes)
    _group_figure_neighbors(nodes)
    # Every group needs an anchor for UI co-rendering; single-node groups
    # anchor trivially on their only node.
    seen_anchor: set[str] = set()
    for n in nodes:
        if n["metadata"].get("block_group_anchor"):
            seen_anchor.add(n["metadata"]["block_group"])
    for n in nodes:
        g = n["metadata"]["block_group"]
        if g not in seen_anchor:
            n["metadata"]["block_group_anchor"] = True
            n["metadata"]["block_group_role"] = "anchor"
            seen_anchor.add(g)
    _insert_workspace_boxes(layout, nodes)
    for i, n in enumerate(nodes):
        n["seq"] = i
    return nodes


def _insert_workspace_boxes(layout: PageLayout, nodes: list[dict]) -> None:
    """Mint answer-space nodes for large vertical blanks (placement only).

    Gaps are measured in visual (y-sorted) order — node list order is
    column-major and can lead with rail/footer blocks, so order-adjacent
    pairs are not necessarily page-adjacent. Each qualifying blank gets
    one box inserted immediately before the node that follows the blank
    on the page; existing nodes never move. A gap qualifies at >=3x the
    page's median line pitch (layout grid metric, never node bbox sizes:
    multi-line list/table bboxes would skew it), so paragraph leading
    never qualifies. Page margins (above the first / below the last
    content) never qualify, and a blank occupied by figure art is art,
    not work space. Each box carries ``estimated_lines`` so the UI
    renders a proportionally sized input.
    """
    if len(nodes) < 2:
        return
    try:
        med = float(getattr(layout, "grid_med_h", 0.0) or 0.0)
    except (TypeError, ValueError):
        med = 0.0
    if med <= 0:
        heights = sorted(
            float((n.get("bbox") or {}).get("height", 0.0))
            for n in nodes
            if float((n.get("bbox") or {}).get("height", 0.0)) > 0
        )
        med = heights[len(heights) // 2] if heights else 0.0
    if med <= 0:
        return
    figs = []
    for n in nodes:
        if (n.get("content") or {}).get("type") == "figure":
            r = _node_rect(n)
            if r is not None:
                figs.append(r)
    def _top(n: dict) -> float:
        try:
            return float((n.get("bbox") or {}).get("y", 0.0))
        except (TypeError, ValueError):
            return 0.0

    def _bottom(n: dict) -> float:
        try:
            b = n.get("bbox") or {}
            return float(b.get("y", 0.0)) + float(b.get("height", 0.0))
        except (TypeError, ValueError):
            return 0.0

    ordered = sorted(nodes, key=_top)
    for prev, cur in zip(ordered, ordered[1:], strict=False):
        top, bottom = _bottom(prev), _top(cur)
        gap = bottom - top
        if gap < workspace_gap(med):
            continue
        if any(fy0 < bottom and fy1 > top for _, fy0, _, fy1 in figs):
            continue
        try:
            pa, cb = prev.get("bbox") or {}, cur.get("bbox") or {}
            x0 = min(float(pa.get("x", 0.0)), float(cb.get("x", 0.0)))
            x1 = max(float(pa.get("x", 0.0)) + float(pa.get("width", 0.0)),
                     float(cb.get("x", 0.0)) + float(cb.get("width", 0.0)))
        except (TypeError, ValueError):
            continue
        est = max(1, round(gap / med))
        group = _block_group(f"workspace:{prev.get('page', 0)}:{round(top, 1)}")
        box = {
            "id": _new_id(f"{group}:workspace"),
            "parent_id": None,
            "children": [],
            "content": {
                "type": "form_area",
                "display_hint": "answer_box",
                "metadata": {
                    "estimated_lines": est,
                    "gap_pt": round(gap, 1),
                },
            },
            "page": cur.get("page", prev.get("page", 0)),
            "seq": int(cur.get("seq", 0)),
            "column_no": prev.get("column_no", cur.get("column_no", 0)),
            "source": {},
            "bbox": {"x": x0, "y": top,
                     "width": max(x1 - x0, 0.0), "height": max(gap, 0.0)},
            "style": None,
            "level": 0,
            "metadata": {
                "block_group": group,
                "block_group_anchor": True,
                "block_group_role": "anchor",
                "workspace": True,
            },
        }
        try:
            nodes.insert(nodes.index(cur), box)
        except ValueError:  # pragma: no cover — identity lookup, defensive
            continue


def _order_nodes_by_row(nodes: list[dict]) -> None:
    """Row-major node order (placement, not typing).

    Only shared layout_row mates are ever repositioned: they gather
    consecutively, x-ordered, at their row's top (so the UI cards
    consecutive same-row items left-to-right). Everything else keeps
    stable top-to-bottom order by its own y0 — including figure-neighbor
    cards (the card groups them, the sequence never re-homes placed
    ink) and orphan figures (which slot at their own y). Columns never
    interleave. Anchors are assigned after this, so the row-major first
    member anchors.
    """
    tops: dict = {}
    for n in nodes:
        row = (n.get("metadata") or {}).get("layout_row") or ""
        if not row:
            continue
        try:
            y0 = float((n.get("bbox") or {})["y"])
        except (KeyError, TypeError, ValueError):
            continue
        if y0 < tops.get(row, float("inf")):
            tops[row] = y0

    def _key(n: dict) -> tuple:
        b = n.get("bbox") or {}
        try:
            x0 = float(b.get("x", 0.0))
            y0 = float(b.get("y", 0.0))
        except (TypeError, ValueError):
            x0, y0 = 0.0, 0.0
        try:
            col = int(n.get("column_no", 0))
        except (TypeError, ValueError):
            col = 0
        row = (n.get("metadata") or {}).get("layout_row") or ""
        if row and row in tops:
            return (col, tops[row], x0)
        return (col, y0, 0.0)

    nodes.sort(key=_key)


def _node_rect(n: dict) -> tuple | None:
    b = n.get("bbox") or {}
    try:
        x, y, w, h = float(b["x"]), float(b["y"]), float(b["width"]), float(b["height"])
    except (KeyError, TypeError, ValueError):
        return None
    if w <= 0 or h <= 0:
        return None
    return (x, y, x + w, y + h)


def _assign_layout_rows(page_no: int, nodes: list[dict], grid_med_h: float = 0.0) -> None:
    """Stamp side-by-side peers with a shared layout_row id + layout_col.

    Generic position rule (no document policy): two nodes are row peers
    when their vertical ranges overlap ≥40% of the smaller height AND they
    are horizontally disjoint (x-overlap ≤ 5pt, neither contains the other
    — containment is figure/label or cell/table, not a row), except an
    equation overlapping same-band text, which is the middle of its row.
    Connected components become a row: stable ids top-to-bottom, columns
    left to right. Row mates share a block_group so the UI cards them
    together; the row grid itself renders from layout_row/col.
    """
    rects = [_node_rect(n) for n in nodes]
    _med_rh = grid_med_h or DEGENERATE_MED_H_PT

    def _kind_of(i: int) -> str:
        return (nodes[i].get("content") or {}).get("type", "?")

    def peers(i: int, j: int) -> bool:
        r, s = rects[i], rects[j]
        y_ov = min(r[3], s[3]) - max(r[1], s[1])
        # A shared sliver of height is not a row (a 5pt graze paired a
        # full paragraph with a stray fragment and single-linkage dragged
        # the debris field in). Absolute floor + relative share.
        if (y_ov < peer_floor(_med_rh)
            or y_ov < peer_share(min(r[3] - r[1], s[3] - s[1]))):
            return False
        # A peer narrower than 15pt is a glyph/fragment, not a side-by-side
        # column (equation debris like '='/'F' shards share baselines and
        # would otherwise clique into 10-member rows).
        if min(r[2] - r[0], s[2] - s[0]) < peer_min_w(_med_rh):
            return False
        # Horizontally disjoint (5pt tolerance for rounding). Any real
        # x-overlap usually means stacked/contained content — containment
        # is figure/label or cell/table, never a side-by-side row.
        # Exception: an equation overlapping same-band text is the middle
        # of its row (W between its label and right-column bullets), not
        # a non-peer. Equation↔text only; figures, tables, headings, and
        # stacked equations still never peer through overlap. Straddle
        # veto: a tall list spanning the equation's band is stacked
        # content, not a row-mate — both must substantially share the band.
        x_ov = min(r[2], s[2]) - max(r[0], s[0])
        if x_ov <= peer_x_tol(_med_rh):
            return True
        ti, tj = _kind_of(i), _kind_of(j)
        if ti == "equation" and tj in ("paragraph", "list", "caption"):
            return y_ov >= peer_share(max(r[3] - r[1], s[3] - s[1]))
        if tj == "equation" and ti in ("paragraph", "list", "caption"):
            return y_ov >= peer_share(max(r[3] - r[1], s[3] - s[1]))
        return False

    order = sorted(
        (i for i, r in enumerate(rects) if r is not None),
        key=lambda i: (rects[i][1], rects[i][0]),  # noqa — guarded above
    )
    # Complete-linkage grouping (not union-find): a node joins a row only
    # when peer with EVERY member. Single-linkage chains fragments across
    # the page (A-B-C-D at one baseline becomes a 12-member "row").
    rows: list[list[int]] = []
    for i in order:
        r = rects[i]
        assert r is not None
        placed = False
        for row in rows:
            if all(peers(i, j) for j in row if rects[j] is not None):
                row.append(i)
                placed = True
                break
        if not placed:
            rows.append([i])
    rows = [g for g in rows if len(g) > 1]
    for k, members in enumerate(rows):
        row_id = f"p{page_no}r{k}"
        group = _block_group(f"row:{page_no}:{k}")
        ordered = sorted(members, key=lambda i: rects[i][0])  # left → right
        for c, i in enumerate(ordered):
            meta = nodes[i].setdefault("metadata", {})
            meta["layout_row"] = row_id
            meta["layout_col"] = c
            meta["block_group"] = group


def _group_figure_neighbors(nodes: list[dict]) -> None:
    """Share a figure/table's block_group with adjacent text (placement).

    Runs on final node order: only the text nodes immediately above and
    below a figure (nearest in sequence) can join it, and only when the
    geometry agrees (same x-band, small relative y-gap, no overlap with
    any figure, singleton unrowed text). Adjacency in final order plus
    geometry means the pair is consecutive, so the UI can actually card
    them — grouping never reaches across strangers and never disturbs
    reading order (the sort already ran). Each text node joins at most
    one figure; figures stay anchor. Relative geometry only.
    """
    arts = [n for n in nodes
            if (n.get("content") or {}).get("type") in ("figure", "table")]
    if not arts:
        return
    taken: set = set()
    art_rects = []
    index_of = {id(n): i for i, n in enumerate(nodes)}
    for _a in arts:
        _ar = _node_rect(_a)
        if _ar is not None:
            art_rects.append(_ar)

    def overlaps_art(r: tuple) -> bool:
        for _ar in art_rects:
            narrow = min(_ar[2] - _ar[0], r[2] - r[0])
            if narrow <= 0:
                continue
            if min(_ar[2], r[2]) - max(_ar[0], r[0]) < art_row_overlap(narrow):
                continue
            if min(_ar[3], r[3]) - max(_ar[1], r[1]) > 0:
                return True
        return False

    def eligible(n: dict) -> bool:
        if n is None or id(n) in taken:
            return False
        if (n.get("content") or {}).get("type") in ("figure", "table", "heading"):
            return False
        md = n.get("metadata") or {}
        if md.get("layout_row"):
            return False
        grp = md.get("block_group")
        if sum(1 for m in nodes if (m.get("metadata") or {}).get("block_group") == grp) != 1:
            return False
        r = _node_rect(n)
        if r is None:
            return False
        # Text overlapping any figure is already co-located with it;
        # neighbor-join is for adjacent text only (never re-home placed ink).
        if overlaps_art(r):
            return False
        return True

    for art in sorted(arts, key=lambda n: ((_node_rect(n) or (0, 0, 0, 0))[1],
                                           (_node_rect(n) or (0, 0, 0, 0))[0])):
        ar = _node_rect(art)
        if ar is None:
            continue
        # Adjacent nodes only: grouping must preserve consecutiveness so
        # the UI card actually forms (above neighbor first, then below).
        ai = index_of.get(id(art))
        if ai is None:
            continue
        for ni in (ai - 1, ai + 1):
            if ni < 0 or ni >= len(nodes):
                continue
            n = nodes[ni]
            if not eligible(n):
                continue
            r = _node_rect(n)
            assert r is not None
            narrow = min(ar[2] - ar[0], r[2] - r[0])
            if narrow <= 0:
                continue
            if min(ar[2], r[2]) - max(ar[0], r[0]) < art_row_overlap(narrow):
                continue
            nh = r[3] - r[1]
            if nh <= 0:
                continue
            gap = ar[1] - r[3] if ni < ai else r[1] - ar[3]
            if not arrow_gap_floor(nh) <= gap <= arrow_row_gap(nh):
                continue
            art_group = (art.get("metadata") or {}).get("block_group")
            mate_md = n.setdefault("metadata", {})
            mate_md["block_group"] = art_group
            mate_md["block_group_role"] = "member"
            mate_md["placement"] = "figure-neighbor"
            taken.add(id(n))
            break


def _base_meta(group: str, anchor: bool, order: int, kind: BlockKind, confidence: float, ocr: bool = False) -> dict:
    meta = {
        "block_group": group,
        "block_group_anchor": anchor,
        "block_group_role": "anchor" if anchor else "member",
        "v3_kind": kind.value,
        "v3_confidence": confidence,
    }
    if ocr:
        meta["v3_ocr"] = True
    return meta


def _bbox_tuple(bbox: tuple) -> dict:
    x0, y0, x1, y1 = bbox
    return {"x": x0, "y": y0, "width": max(x1 - x0, 0.0), "height": max(y1 - y0, 0.0)}


def _cell_is_equation(text_lines: list, require_relation: bool = False) -> bool:
    """Lattice-cell version of the matrixed display-math rule.

    Same rule the merge gate uses (borrowed from resolve, never
    redefined): every line display math, or a relation with operands
    on both sides that is not a narrating sentence. Content-free
    cells never qualify. Lattice passes require_relation: bare
    math-track lines (plain numbers, dashes, lone symbols) are cell
    VALUES, not display equations — only a real relation earns the
    equation kind. Matrixed keeps the unmodified rule.
    """
    if not text_lines:
        return False
    if not require_relation and all(ln.is_display_math for ln in text_lines):
        return True
    try:
        from learning_platform.pipeline.document import resolve as _resolve_mod
    except Exception:  # noqa: BLE001 — typing degrades to text
        return False
    joined = " ".join(ln.text.strip() for ln in text_lines)
    return bool(_resolve_mod._RELATION_RE.search(joined)
                and _resolve_mod._has_operands_both_sides(joined)
                and not _resolve_mod._is_sentence(joined))


def _cell_line_groups(lns: list) -> list[list]:
    """Partition a cell's lines into assembly groups.

    Lines sharing a bound bar tuple assemble together (numerator and
    denominator halves of one drawn fraction); everything else stays
    a singleton. Groups order by print baseline bands (y-overlapping
    lines keep segment order — a raised exponent line must not sort
    above the base it annotates); disjoint bands order top-first.
    Same overlap rule as the fence sorter: one reading order
    everywhere. Ordering and measured boxes only — no thresholds.
    """
    rep = list(range(len(lns)))
    keyed: dict[tuple, list] = {}
    for i, ln in enumerate(lns):
        try:
            bars = list(getattr(ln, "bars", []) or [])
        except Exception:  # noqa: BLE001
            bars = []
        for b in bars:
            try:
                keyed.setdefault(tuple(float(v) for v in b), []).append(i)
            except (TypeError, ValueError):
                continue
    for idxs in keyed.values():
        for j in idxs[1:]:
            a, c = rep[idxs[0]], rep[j]
            while rep[a] != a:
                a = rep[a]
            while rep[c] != c:
                c = rep[c]
            if a != c:
                rep[c] = a
    bred = list(range(len(lns)))
    for i in range(len(lns)):
        for j in range(i + 1, len(lns)):
            try:
                ab, cb = lns[i].bbox, lns[j].bbox
            except (TypeError, IndexError, AttributeError):
                continue
            if ab[1] <= cb[3] and cb[1] <= ab[3]:
                a, c = bred[i], bred[j]
                while bred[a] != a:
                    a = bred[a]
                while bred[c] != c:
                    c = bred[c]
                if a != c:
                    bred[c] = a
    canon = []
    for k in range(len(lns)):
        r = bred[k]
        while bred[r] != r:
            r = bred[r]
        canon.append(r)
    buckets: dict[int, list] = {}
    for k, r in enumerate(canon):
        buckets.setdefault(r, []).append(k)
    tops = {}
    for r, idxs in buckets.items():
        top = None
        for k in idxs:
            try:
                y = float(lns[k].bbox[1])
            except (TypeError, IndexError, AttributeError):
                continue
            if top is None or y < top:
                top = y
        tops[r] = top if top is not None else 0.0
    # Disjoint bands always differ in min-y0 (touching ranges
    # overlap by the exact test above), so y0 alone orders bands;
    # the segment index only breaks impossible ties deterministically.
    order = sorted(buckets, key=lambda r: (tops[r], min(buckets[r])))
    groups = []
    for r in order:
        groups.append([lns[k] for k in sorted(buckets[r])])
    return groups


def _link_table_title_headers(nodes: list) -> None:
    """Link split lattice bands without promoting cells (0.5).

    Ruled tables often segment as a title band + data band + a
    header-only band (Table B: 22-row data node, 1-row header node).
    The bands stay separate nodes — no cell is promoted to a header
    or title anywhere — but each carries the other's id in content
    metadata so downstream can co-render: a header-only table node
    points at its data sibling and vice versa. Same-page adjacent
    table nodes only; figure nodes and row-only groups never link.
    """
    tabs = [n for n in nodes
            if n.get("content", {}).get("type") == "table"]
    for a, b in zip(tabs, tabs[1:]):
        try:
            ca, cb = a.get("content", {}), b.get("content", {})
            ar, br = bool(ca.get("rows")), bool(cb.get("rows"))
            if ar == br:
                continue
            data, head = (b, a) if ar else (a, b)
            dc, hc = data.get("content", {}), head.get("content", {})
            if not hc.get("headers"):
                continue
            if dc.get("metadata", {}).get("title_headers_from"):
                continue
            dc.setdefault("metadata", {})["title_headers_from"] = head.get("id")
            hc.setdefault("metadata", {})["data_table"] = data.get("id")
        except Exception:  # noqa: BLE001 — linkage never blocks emit
            continue


def _table_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    """Canonical table node from lattice cells (row-major cleaned text).

    Row-only groups (single-column row stacks with no lattice) emit with
    empty headers: every row is body content, never a promoted header —
    the first row is data, and promoting it would silently drop it.
    Cells with fenced lines build runs from spans (math flags, fusion,
    inline equations via _block_runs) instead of flat strings; cells
    without lines keep the string fallback, so nothing regresses.
    Every cell is typed equation|text by the shared display-math rule
    (borrowed, same as matrixed groups) and script-bearing cells also
    render through the math tree — the math owner — with the latex in
    cell metadata. Lattice art stays out of scope (no cell boxes are
    threaded; matrixed keeps figure overlap): kinds here are equation
    and text only.
    """
    from types import SimpleNamespace
    try:
        from learning_platform.pipeline.document import resolve as _resolve_mod
    except Exception:  # noqa: BLE001 — sentence test degrades to runs
        _resolve_mod = None

    cells = block.table_cells or []
    cell_lines = getattr(block, "table_cell_lines", None) or []
    if getattr(block, "rowonly_group", None) is not None:
        headers: list = []
        body = cells
        body_lines = cell_lines
        _source = "rowonly"
    else:
        headers = [str(c or "") for c in (cells[0] if cells else [])]
        body = cells[1:]
        body_lines = cell_lines[1:] if len(cell_lines) == len(cells) else []
        _source = "lattice"
    rows = []
    for _ri, line in enumerate(body):
        _cells = []
        for _ci, c in enumerate(line):
            _lns = []
            try:
                _lns = list((body_lines[_ri][_ci] if _ci < len(body_lines[_ri]) else []) or [])
            except (IndexError, TypeError):
                _lns = []
            _text_lines = [ln for ln in _lns if ln.text.strip()]
            if _cell_is_equation(_text_lines, require_relation=True):
                kind = "equation"
            else:
                kind = "text"
            # Group-aware tree latex (the math owner): bar-bound halves
            # merge (one drawn fraction), singleton lines assemble
            # alone so their order survives — blind x-sorting once
            # scrambled Table B planetary-style unit rows. Plain
            # groups stay native text: the tree must never drop ink
            # (Table B coulomb cell lost its words the moment prose
            # lines left the render scope).
            _reads = []
            _parts = []
            for _grp in _cell_line_groups(_text_lines):
                _gscripts = any(
                    getattr(x, "script_role", "none") in ("sub", "super")
                    for _ln in _grp for x in (_ln.spans or []))
                if (kind == "equation" or _gscripts) and _grp:
                    try:
                        if len(_grp) == 1:
                            _lx = _equation_latex(
                                _grp[0], math_tree=True).strip()
                        else:
                            _lx = _equation_latex(
                                _merged_cell_line(_grp),
                                math_tree=True).strip()
                    except Exception:  # noqa: BLE001 — fall back below
                        _lx = ""
                    if _lx:
                        _reads.append(_lx)
                        _parts.append(_lx)
                        continue
                _reads.append(" ".join(
                    _ln.text.strip() for _ln in _grp))
            _latex = " ".join(_parts)
            _meta: dict = {"kind": kind}
            _sentence = bool(_text_lines) and _resolve_mod is not None and bool(
                _resolve_mod._is_sentence(
                    " ".join(ln.text.strip() for ln in _text_lines)))
            _upgraded = bool(_latex) and (
                kind == "equation" or not _sentence)
            if _upgraded:
                # Tree latex is the content for display math and for
                # non-narrating script cells; narrating cells keep span
                # runs (their prose would not survive equation assembly)
                # and record only the script flag. Plain groups ride
                # along natively so the tree never drops ink.
                _content = [{"text": " ".join(_reads),
                             "metadata": {"math": True}}]
                _meta["latex"] = _latex
            elif _lns:
                _content = _block_runs(SimpleNamespace(lines=_lns), sep=" ")
            else:
                _content = [{"text": str(c or "")}]
            if kind == "text" and any(
                    getattr(x, "script_role", "none") in ("sub", "super")
                    for ln in _text_lines for x in (ln.spans or [])):
                _meta["has_script"] = True
            _cells.append({"content": _content, "header": False,
                           "metadata": _meta})
        rows.append({"cells": _cells})
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:table:{order}"),
        "parent_id": None,
        "children": [],
        "content": {
            "type": "table",
            "headers": headers,
            "rows": rows,
            "column_count": block.table_cols or len(headers),
            "row_count": len(rows),
            "caption": block.caption,
            "metadata": {"source": _source},
        },
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(block.bbox),
        "style": None,
        "level": 0,
        "metadata": _base_meta(group, anchor, order, block.kind, block.role_confidence),
    }


def _typed_table_rows(
    layout: PageLayout,
    block: Block,
    cells: list,
    x_bands: list[tuple],
    grid_rows: list[int],
    row_bands: list[tuple],
    math_tree: bool = False,
) -> list[dict]:
    """Typed cell content for a matrixed (line-drawn) grid.

    Each cell maps to one of ``text`` | ``equation`` | ``image`` | ``mixed``:

    * ``equation`` — every assigned line is display math; content runs plus
      ``latex`` in cell metadata (same KaTeX path as equation nodes).
    * ``image`` — a figure block overlaps the cell rect and the cell holds
      no text lines; the figure caption/labels ride in cell metadata.
    * ``mixed`` — text lines plus overlapping figure art.
    * ``text`` — everything else, including chemical formulas: inline
      sub/superscripts and symbol ink survive as math-flagged runs via
      :func:`_block_runs`, so ``Fe``, ``H₂O``-style content keeps its
      typography instead of flattening to plain text.
    """
    from types import SimpleNamespace

    from learning_platform.pipeline.document.models import BlockKind

    row_idx = {r: i for i, r in enumerate(grid_rows)}
    # Lines from the merged two-tier header carry the pre-row's grid id
    # (one below the first stored grid row); they belong to row 0.
    pre_row = min(grid_rows) - 1 if grid_rows else -1
    per_cell: dict[tuple[int, int], list] = {}
    for ln in getattr(block, "lines", []) or []:
        rr = int(getattr(ln, "grid_row", -1))
        ri = row_idx.get(rr)
        if ri is None:
            if rr == pre_row and grid_rows:
                ri = 0  # merged two-tier header lines carry the pre-row id
            else:
                continue
        try:
            ci = _slot_index(float(ln.bbox[0]), x_bands)
            if ci is None:
                continue
        except (TypeError, ValueError, IndexError):
            continue
        per_cell.setdefault((ri, ci), []).append(ln)

    figures = [b for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]

    try:
        from learning_platform.pipeline.document import resolve as _resolve_mod
    except Exception:  # noqa: BLE001 — typing degrades to text, never blocks emit
        _resolve_mod = None

    def _cell_is_equation(text_lines: list, extra_bars=()) -> bool:
        if not text_lines:
            return False
        if all(ln.is_display_math for ln in text_lines):
            return True
        # Bar-bound stack: a bound vinculum with tight ink above and
        # below (the same predicate the segment binder used, evaluated
        # on the merged cell line) — stacked halves form \frac via
        # _merged_cell_line + _equation_latex. extra_bars carries the
        # cell map (geometric bars the pre-rebuild binder missed when
        # halves sat in different coarse rows); merged sharing is
        # trivially true, tightness decides. Phase 2 bar-side
        # assignment guarantees the halves share this cell.
        try:
            from learning_platform.pipeline.document import (
                segment as _segment_mod,
            )
        except Exception:  # noqa: BLE001 — typing degrades to text
            _segment_mod = None
        if _segment_mod is not None:
            try:
                _merged = _merged_cell_line(text_lines, extra_bars=extra_bars)
                _bbars = list(getattr(_merged, "bars", []) or [])
                # One vinculum, or disjoint side-by-side vincula (N/C
                # and V/m pooling in one cell): the assembler proves
                # one stack per bar through the shared bar paths.
                # Nested or vertically stacked mega-fractions (bars
                # sharing x-range or y-band) stay text until the tree
                # proves multi-stack assembly — admitting them now
                # emits confident mis-nestings (\frac{A^{2}}{m}
                # \frac{·}{2·} ...), worse than honest flat text.
                # Pure interval logic on bar geometry; no thresholds.
                _rules: list = []
                try:
                    for _b in _bbars:
                        _rules.append((float(_b[0]), float(_b[1]),
                                       float(_b[2]), float(_b[3])))
                except (TypeError, ValueError, IndexError):
                    _rules = []
                _stacks_ok = bool(_rules)
                for _a in range(len(_rules)):
                    for _c in range(_a + 1, len(_rules)):
                        _ax0, _ay, _ax1, _at = _rules[_a]
                        _cx0, _cy, _cx1, _ct = _rules[_c]
                        if not (_ay <= _cy + _ct and _cy <= _ay + _at):
                            _stacks_ok = False  # different vinculum rows
                        if max(_ax0, _cx0) < min(_ax1, _cx1):
                            _stacks_ok = False  # shared x-range: nested
                if _stacks_ok and _rules:
                    if len(_rules) == 1:
                        if _segment_mod._is_fraction_bar(_rules[0],
                                                        [_merged]):
                            return True
                    else:
                        # Disjoint side-by-side stacks: the tight box
                        # predicate strands on straddling span boxes
                        # (', m' covers both sides of its bar), so the
                        # assembler itself is the admission signal — one
                        # proven frac per vinculum via the same render
                        # path the cell will use, else honest text.
                        try:
                            _trial = _equation_latex(
                                _merged,
                                math_tree=math_tree).strip()
                        except Exception:  # noqa: BLE001 — trial fails: text
                            _trial = ""
                        if _trial.count("\\frac{") >= len(_rules):
                            return True
            except Exception:  # noqa: BLE001 — never blocks typing
                pass
        # Display-math lines stayed home (group owns its ink): admit by the
        # same rule the merge gate uses — relation with operands on both
        # sides, never a narrating sentence.
        if _resolve_mod is None:
            return False
        joined = " ".join(ln.text.strip() for ln in text_lines)
        return bool(_resolve_mod._RELATION_RE.search(joined)
                    and _resolve_mod._has_operands_both_sides(joined)
                    and not _resolve_mod._is_sentence(joined))

    def _figure_in_cell(rect: tuple | None) -> dict | None:
        if rect is None:
            return None
        for fig in figures:
            try:
                fx0, fy0, fx1, fy1 = (float(v) for v in fig.bbox)
            except (TypeError, ValueError):
                continue
            cx, cy = (fx0 + fx1) / 2.0, (fy0 + fy1) / 2.0
            if rect[0] <= cx <= rect[2] and rect[1] <= cy <= rect[3]:
                return {
                    "bbox": [fx0, fy0, fx1, fy1],
                    "caption": fig.caption or "",
                    "labels": [lb.text for lb in (fig.labels or [])],
                }
        return None

    typed_rows: list[dict] = []
    n_cols = max(len(x_bands), max((len(r) for r in cells), default=0))
    _unresolved: list = []
    _mg = getattr(block, "lined_group", None) or getattr(block, "matrixed_group", None)
    _span_w: dict[tuple[int, int], int] = {}
    try:
        for _r, _s, _w in (getattr(_mg, "cell_spans", []) or []):
            _span_w[(int(_r), int(_s))] = max(int(_w), 1)
    except (TypeError, ValueError):
        _span_w = {}
    _span_h: dict[tuple[int, int], int] = {}
    try:
        for _r, _s, _h in (getattr(_mg, "row_spans", []) or []):
            _span_h[(int(_r), int(_s))] = max(int(_h), 1)
    except (TypeError, ValueError):
        _span_h = {}
    _covered: set[tuple[int, int]] = set()
    for (_r, _s), _w in _span_w.items():
        for _k in range(1, _w):
            _covered.add((_r, _s + _k))
    for (_r, _s), _h in _span_h.items():
        for _k in range(1, _h):
            _covered.add((_r + _k, _s))
    for ri in range(len(cells)):
        row_cells: list[dict] = []
        band = row_bands[ri] if ri < len(row_bands) else None
        for ci in range(n_cols):
            if (ri, ci) in _covered:
                continue  # filler under a span survivor
            _w = _span_w.get((ri, ci), 1)
            _h = _span_h.get((ri, ci), 1)
            # Rowspan survivors pool the spanned sub-rows' lines (finest
            # keying stays (grid_row, slot); the survivor owns them all).
            _own: list = []
            for _k in range(_h):
                _own.extend(sorted(per_cell.get((ri + _k, ci), []),
                                   key=lambda ln: (ln.bbox[1], ln.bbox[0])))
            lines = _own
            # Cell-map bars pool with the lines (a vinculum may sit in
            # a covered sub-row while the survivor tops the span).
            _cbars: list = []
            try:
                _cmap = getattr(_mg, "cell_bars", None) or {}
            except Exception:  # noqa: BLE001 — no map, lines only
                _cmap = {}
            for _k in range(_h):
                try:
                    _cbars.extend(_cmap.get((int(ri + _k), int(ci)), []) or [])
                except (TypeError, ValueError):
                    continue
            rect = None
            if ci < len(x_bands) and band is not None:
                try:
                    _blo = float(band[0])
                    _bhi_no = ri + _h - 1
                    if _bhi_no < len(row_bands):
                        _bhi = float(row_bands[_bhi_no][1])
                    else:
                        _bhi = float(band[1])
                    rect = (float(x_bands[ci][0]), _blo,
                            float(x_bands[ci][1]), _bhi)
                except (TypeError, ValueError, IndexError):
                    rect = None
            fig = _figure_in_cell(rect)
            text_lines = [ln for ln in lines if ln.text.strip()]
            if _cell_is_equation(text_lines, extra_bars=_cbars):
                kind = "equation"
            elif fig is not None and not text_lines:
                kind = "image"
            elif fig is not None:
                kind = "mixed"
            else:
                kind = "text"
            if _cbars and kind == "text":
                # Cell-claimed bars only: a map bar the verdict rejected
                # is a genuine admission failure. Stray ln.bars (a
                # neighbor row's bar riding a line) that the verdict
                # correctly rejects stay silent, as before the ledger.
                # Count distinct bars the way merged lines do.
                _seen2: set = set()
                for _b in list(_cbars) + [
                        _bb for ln in text_lines
                        for _bb in (getattr(ln, "bars", None) or [])]:
                    _k2 = _bar_key(_b)
                    if _k2 is not None:
                        _seen2.add(_k2)
                _nbb = len(_seen2)
                _unresolved.append({
                    "cell": [int(ri), int(ci)],
                    "stage": "admission" if _nbb <= 1 else "deferred",
                    "bars": [[float(v) for v in b] for b in _cbars],
                })
            if kind == "equation":
                # Fraction halves often extract as separate lines
                # ('1' over '2' of 1/2): interleave spans positionally
                # into one line — the same assembly the merge gate
                # performs — so stacked halves form \frac instead of
                # drifting as siblings ('1 mv2 2'). Bar-owned stacks
                # assemble from geometry alone (fragment marks earned
                # against foreign baselines would block base-hood and
                # land the stack's own ink flat, e.g. 's2' for s²);
                # stripping runs on copies — shared spans keep their
                # marks for the content runs below.
                _merged_pre = _merged_cell_line(text_lines,
                                                extra_bars=_cbars)
                if getattr(_merged_pre, "bars", None):
                    _asm_spans = []
                    for _s in _merged_pre.spans or []:
                        try:
                            _c = _s.model_copy()
                        except Exception:  # noqa: BLE001 — plain spans
                            try:
                                import copy as _copymod
                                _c = _copymod.copy(_s)
                            except Exception:  # noqa: BLE001 — keep as is
                                _c = _s
                        if hasattr(_c, "script_role"):
                            _c.script_role = "none"
                        _asm_spans.append(_c)
                    _merged_pre.spans = _asm_spans
                if len(text_lines) == 1:
                    latex = _equation_latex(text_lines[0], math_tree=math_tree).strip()
                else:
                    latex = _equation_latex(
                        _merged_pre, math_tree=math_tree).strip()
                # Unresolved ledger: a considered bar that did not
                # conclude — admitted but flat (assembly failed), or
                # assembled without structure. Reported per cell, never
                # silent; the transcription gate decides if it matters.
                if getattr(_merged_pre, "bars", None) and "\\frac" not in (latex or ""):
                    _unresolved.append({
                        "cell": [int(ri), int(ci)],
                        "stage": "assembly",
                        "bars": [[float(v) for v in b]
                                 for b in _merged_pre.bars],
                        "latex": latex or "",
                    })
                content = _block_runs(SimpleNamespace(lines=text_lines), sep=" ")
                meta: dict = {"kind": kind, "latex": latex or None}
            elif kind in ("image", "mixed"):
                content = (_block_runs(SimpleNamespace(lines=text_lines), sep=" ")
                           if text_lines else [])
                meta = {"kind": kind, "figure": fig}
            else:
                if text_lines:
                    content = _table_cell_runs(text_lines)
                else:
                    fallback = str(cells[ri][ci]) if ci < len(cells[ri]) else ""
                    content = [{"text": fallback}]
                meta = {"kind": kind}
                if any(getattr(s, "script_role", "none") in ("sub", "super")
                       for ln in text_lines for s in ln.spans):
                    meta["has_script"] = True
            row_cells.append({
                "content": content,
                "header": ri == 0,
                "metadata": meta,
                "col": ci,
                "col_span": _w,
                "row_span": _h,
            })
        typed_rows.append({"cells": row_cells, "is_header": ri == 0, "metadata": {}})
    return typed_rows, _unresolved


def _bar_key(bar):
    """Identity of one bar across extraction variants (raw tiles vs
    stitched runs name the same ink with sub-point drift). Shared by
    the merged-line union and the ledger count so both see the same
    bar list. None when unparseable."""
    try:
        return (round(float(bar[0]), 1), round(float(bar[1]), 1),
                round(float(bar[2]), 1))
    except (TypeError, ValueError, IndexError):
        return None


def _merged_cell_line(text_lines: list, extra_bars=()) -> object:
    """One synthetic line from a cell's lines (span-level assembly).

    Stable x-order: spans sort by x0 with stream order breaking ties, so
    a script shard extracted before its base still seats after it. Order
    alone decides — no distance thresholds — mirroring the merge gate's
    intent so stacked fraction halves share one line for ``_equation_latex``.
    extra_bars (the cell map) ride alongside line-bound bars so admission
    sees bars the pre-rebuild binder missed; same tuples, one union.
    """
    from types import SimpleNamespace

    ordered: list = []
    for ln in text_lines:
        ordered.extend(ln.spans)
    spans = sorted(ordered, key=lambda s: s.bbox[0])
    first = text_lines[0]
    xs = [s.bbox[0] for s in spans] + [s.bbox[2] for s in spans]
    ys = [s.bbox[1] for s in spans] + [s.bbox[3] for s in spans]
    # One rule, one entry: line-bound bars (raw tiles) and map bars
    # (stitched runs) name the same ink with sub-point y drift —
    # dedupe by rounded geometry so the single-stack gate counts
    # vincula, not extraction variants.
    _seen: set = set()
    _bars: list = []
    for b in ([b for ln in text_lines for b in getattr(ln, "bars", []) or []]
              + [b for b in (extra_bars or [])]):
        try:
            _t = tuple(float(v) for v in b)
        except (TypeError, ValueError):
            continue
        _k = _bar_key(b)
        if _k is not None and _k in _seen:
            continue
        if _k is not None:
            _seen.add(_k)
        _bars.append(_t)
    return SimpleNamespace(
        spans=spans,
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        grid_row=int(getattr(first, "grid_row", -1)),
        grid_col=int(getattr(first, "grid_col", -1)),
        bars=sorted(_bars),
    )


def _table_cell_runs(text_lines: list) -> list[dict]:
    """Runs for one table cell with print-order spans.

    Pool the cell's line spans; cluster by y-overlap (same baseline);
    stable x-sort within clusters; clusters in y order. Same spans,
    reordered — ink conservation by construction. Table cells only:
    native extraction often lists same-baseline shards in stream order
    (``d, ,( , )dLh`` for print ``d, d, (L,h)``); the global merge order
    stays untouched (equation assembly owns it).
    """
    from types import SimpleNamespace

    spans = [s for ln in text_lines or [] for s in (ln.spans or [])]
    if not spans:
        return []
    spans = sorted(spans,
                   key=lambda s: (float(s.bbox[1]), float(s.bbox[0])))
    clusters: list = []
    for s in spans:
        try:
            sy0, sy1 = float(s.bbox[1]), float(s.bbox[3])
        except (TypeError, IndexError):
            sy0, sy1 = 0.0, 0.0
        sh = max(sy1 - sy0, 0.0)
        # Same-baseline join mirrors the visual-line merge gate
        # (ratified: overlap past half the min height PLUS aligned
        # centers). Overlap alone merges stacked numerator/denominator
        # lines ('N V' over 'C , m' -> fused 'NC', dropping the token
        # boundary the line structure preserves); centers are what
        # separate a true split from stacked content.
        if clusters and sh > 0 and clusters[-1][4] > 0:
            _ov = min(sy1, clusters[-1][1]) - max(sy0, clusters[-1][0])
            _hmin = min(sh, clusters[-1][4])
            _cy = (sy0 + sy1) / 2.0
            _ccy = (clusters[-1][0] + clusters[-1][1]) / 2.0
            if (_ov > merge_overlap(_hmin)
                    and abs(_cy - _ccy) <= merge_overlap(_hmin)):
                clusters[-1][2].append(s)
                clusters[-1][0] = min(clusters[-1][0], sy0)
                clusters[-1][1] = max(clusters[-1][1], sy1)
                clusters[-1][4] = _hmin
                continue
        clusters.append([sy0, sy1, [s], sh, sh])
    pseudo = []
    for _, _, cl, _, _ in clusters:
        if not cl:
            continue  # safety: never emit empty separator lines
        cl = sorted(cl, key=lambda s: float(s.bbox[0]))
        pseudo.append(SimpleNamespace(spans=cl))
    return _block_runs(SimpleNamespace(lines=pseudo), sep=" ")


def _lined_field_group_node(
    layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0,
    math_tree: bool = False,
) -> dict:
    """MatrixedGroup mapped as a canonical table node.

    The group is a rule-verified compartment grid (open line-drawn table):
    on the canonical document it maps to ``type: table`` built from its
    cell grid, exactly like a lattice TABLE. Grid provenance (x_bands /
    grid_rows, no re lattice) rides in content metadata for audit.
    """
    mg = getattr(block, "lined_group", None) or getattr(block, "matrixed_group", None)
    if mg is not None:
        cells = getattr(mg, "cells", []) or []
        x_bands = [tuple(b) for b in (getattr(mg, "x_bands", []) or [])]
        grid_rows = list(getattr(mg, "grid_rows", []) or [])
        row_bands = [tuple(b) for b in (getattr(mg, "row_bands", []) or [])]
        headers = [str(c or "") for c in (cells[0] if cells else [])]
        rows, _unresolved_cells = _typed_table_rows(
            layout, block, cells, x_bands, grid_rows, row_bands,
            math_tree=math_tree)
        col_count = len(x_bands) or (len(headers) if headers else 0)
        row_count = len(rows)
        grid = None
        if bool(getattr(mg, "inferred", False)):
            total = sum(max(float(b[1]) - float(b[0]), 0.0) for b in x_bands) or 1.0
            grid = {
                "columns": [{"x0": float(b[0]), "x1": float(b[1]),
                             "weight": max(float(b[1]) - float(b[0]), 0.0) / total}
                            for b in x_bands],
                "rows": [{"y0": float(r[0]), "y1": float(r[1])} for r in row_bands],
                "rules": {"outer_frame": bool(getattr(mg, "outer_frame", False)),
                          "rows": "observed", "columns": "none",
                          "segments": [[float(s[0]), float(s[1]), float(s[2])]
                                       for s in (getattr(mg, "rule_segments", []) or [])]},
                "provenance": {"columns": "inferred", "rows": "ruled"},
            }
    else:
        headers, rows, x_bands, grid_rows, col_count, row_count = [], [], [], [], 0, 0
        grid = None
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:fieldgroup:{order}"),
        "parent_id": None,
        "children": [],
        "content": {
            "type": "table",
            "headers": headers,
            "rows": rows,
            "column_count": col_count or len(headers),
            "row_count": row_count,
            "caption": "",
            "metadata": {
                "source": "matrixed-group",
                "x_bands": [list(b) for b in x_bands],
                "grid_rows": list(grid_rows),
                **({"grid": grid} if grid is not None else {}),
                **({"unresolved": _unresolved_cells}
                   if _unresolved_cells else {}),
            },
        },
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(block.bbox),
        "style": None,
        "level": 0,
        "metadata": _base_meta(group, anchor, order, block.kind, block.role_confidence),
    }


def _figure_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:figure:{order}"),
        "parent_id": None,
        "children": [],
        "content": {
            "type": "figure",
            "caption_text": block.caption,
            "metadata": {
                "figure_labels": [lb.text for lb in block.labels],
            },
        },
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(block.bbox),
        "style": None,
        "level": 0,
        "metadata": _base_meta(group, anchor, order, block.kind, block.role_confidence),
    }


def _is_ocr_block(block) -> bool:
    spans = [s for ln in block.lines for s in ln.spans]
    return bool(spans) and all(
        s.provenance.detector.value == "ocr" for s in spans
    )


def _span_is_math(span) -> bool:
    """Span-level math flag (symbol/equation typography at extract time)."""
    try:
        det = span.provenance.detector
    except AttributeError:
        return False
    return det == Detector.MATH or getattr(det, "value", "") == "math"


def _span_style(span) -> dict:
    font: dict = {
        "name": span.font or "",
        "size": float(span.size or 0.0),
        "is_bold": bool(span.is_bold),
        "is_italic": bool(span.is_italic),
        "is_underline": bool(getattr(span, "is_underline", False)),
        "is_strikethrough": bool(getattr(span, "is_strikethrough", False)),
    }
    # Display-only: color rides to the UI, never gates coalescing beyond
    # exact-style equality (same as bold/italic today).
    color = str(getattr(span, "color", "") or "")
    if color:
        font["color"] = color
    return {
        "font": font,
        "baseline_shift": float(span.baseline_shift or 0.0),
    }


def _block_runs(block: Block, sep: str = "\n") -> list[dict]:
    """Inline runs for one block: one run per style-uniform span run.

    Coordinates + sizes survive to the UI as style (sub/sup via
    baseline_shift, small math via size, bold/italic) so a sentence with
    inline symbols ('v_ave = d/t', 'F_b', 'Fe') stays one paragraph node
    with mixed-style words — never scattered into shard nodes. Adjacent
    same-style spans coalesce, so clean prose still emits ~1 run/line.
    """
    runs: list[dict] = []
    import re as _re
    _slash = _re.compile(r"^\(?[A-Za-z0-9µθωαβγδλρσφχ\.]+/[A-Za-z0-9µθωαβγδλρσφχ\.]+\)?$")
    for li, ln in enumerate(block.lines):
        if li and sep:
            runs.append({"text": sep})
        _line_math = any(_span_is_math(s) or _span_has_math_ink(s) for s in ln.spans)
        _ordered = _order_shards_after_base(list(ln.spans))
        # Ink-first script fusion: a trailing script rides its base in
        # the same run (10 + super-3 -> 10^{3}), borrowing the shared
        # rule from the math tree. Stored spans are untouched — only
        # the derived runs fuse, and only onto the span that owns them
        # (same base, or a fellow script already fused onto it).
        _bound: dict[int, int] = {}
        if any(getattr(s, "script_role", "none") in ("sub", "super")
               for s in _ordered):
            for _k, _s in enumerate(_ordered):
                _m = _math_helper.script_base_span(_ordered, _k)
                if _m is not None:
                    _bound[_k] = _m
        _prev_k: int | None = None
        for _k, s in enumerate(_ordered):
            if not s.text:
                continue
            _m = _bound.get(_k)
            if (_m is not None and runs and _prev_k is not None
                    and (_m == _prev_k
                         or _bound.get(_prev_k) == _m)):
                _role = str(getattr(s, "script_role", "none"))
                _mark = "^{" if _role == "super" else "_{"
                # Script bodies never carry word spaces: strip extractor
                # padding ('−1 ' -> '−1') so it never lands inside ^{}.
                runs[-1]["text"] += _mark + _latex_token(
                    str(s.text).strip()) + "}"
                _md = runs[-1].get("metadata") or {}
                _md = dict(_md)
                _md["math"] = True
                runs[-1]["metadata"] = _md
                _prev_k = _k
                continue
            _prev_k = _k
            style = _span_style(s)
            _math = _span_is_math(s) or _span_has_math_ink(s)
            _cancelled = bool(getattr(s, "cancelled", False))
            if not _math and _line_math and "/" in (s.text or ""):
                # Inline slash fraction in a math-bearing sentence
                # ('5Mg/6', '1/sin'): same ink the display passes never
                # see. Flagged for KaTeX routing; prose lines without math
                # ink elsewhere never qualify (dates, and/or stay text).
                _parts = (s.text or "").strip().split()
                if any(_slash.match(p) for p in _parts if "/" in p):
                    _math = True
            md = {"math": True} if _math else {}
            if _cancelled:
                md = dict(md)
                md["cancelled"] = True
            if runs and runs[-1].get("text") not in ("", "\n", " "):
                prev = runs[-1]
                if prev.get("style") == style and prev.get("metadata", {}) == md:
                    prev["text"] += s.text
                    continue
            run: dict = {"text": s.text, "style": style}
            if md:
                run["metadata"] = md
            runs.append(run)
    return [r for r in runs if r.get("text")] or [{"text": ""}]


def _is_script_shard(span) -> bool:
    """Pass-0 SUB/SUPER shard (relative size/position proven, never points)."""
    return getattr(span, "script_role", "none") in ("sub", "super")


def _order_shards_after_base(spans: list) -> list:
    """Seat script shards after the base they belong to (reading order).

    Generic positional rule: a marked SUB/SUPER shard that sits fully
    right of an unmarked neighbor but precedes it in stream order is
    reseated after that neighbor (native extraction often lists the
    shard first: 'x,v' for v_x). Shards left of their base (prescripts),
    unmarked pairs ('yd'), and anything overlapping are untouched —
    only strictly-right, strictly-before shards move, stably.
    """
    spans = list(spans)
    for _ in range(max(1, len(spans))):
        moved = False
        for i in range(len(spans) - 1):
            a, b = spans[i], spans[i + 1]
            try:
                ta = str(getattr(a, "text", "") or "")
                tb = str(getattr(b, "text", "") or "")
                if not ta.strip() or not tb.strip():
                    continue
                if not _is_script_shard(a) or _is_script_shard(b):
                    continue
                ab, bb = a.bbox, b.bbox
                _tol = span_order_tol(max(
                    min(float(getattr(a, "size", 0) or 0.0),
                        float(getattr(b, "size", 0) or 0.0)), 1.0))
                if ab[0] >= bb[2] - _tol:
                    spans[i], spans[i + 1] = b, a
                    moved = True
            except Exception:
                continue
        if not moved:
            break
    return spans


def _span_has_math_ink(span) -> bool:
    """Inline math evidence for the UI routing flag.

    Combining vector arrows, Pass-0 script marks, and row-relative
    baseline shifts are structural math ink (never font points or
    content words): the frontend renders flagged runs through KaTeX
    instead of raw HTML, where body fonts cannot place the marks.
    """
    try:
        t = str(getattr(span, "text", "") or "")
        if "\u20d7" in t:
            return True
        if getattr(span, "script_role", "none") in ("sub", "super", "arrow"):
            return True
        _shift = abs(float(getattr(span, "baseline_shift", 0.0) or 0.0))
        _size = max(float(getattr(span, "size", 0) or 0.0), 1.0)
        if _shift > script_shift_tol(_size):
            return True
    except Exception:
        pass
    return False


def _positioned_line(ln) -> dict:
    """One line's placement record (printer-driver fidelity).

    Same runs the UI already consumes, plus the line's source bbox and
    grid cell — so renderers can place lanes/rows back where the ink
    was instead of flowing one flattened stream. Additive: existing
    ``runs`` are untouched.
    """
    return {
        "bbox": _bbox_tuple(ln.bbox),
        "grid_col": int(getattr(ln, "grid_col", -1)),
        "grid_row": int(getattr(ln, "grid_row", -1)),
        "runs": _line_runs(ln),
    }


def _positioned_lines(block) -> list[dict]:
    """Placement records for every line in a block (see _positioned_line)."""
    return [_positioned_line(ln) for ln in block.lines]


def _paragraph_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, text: str | None = None, column_no: int = 0) -> dict:
    body = text if text is not None else "\n".join(ln.text for ln in block.lines).strip()
    runs = _block_runs(block, sep="\n")
    if not body.strip() and not any(str(r.get("text", "")).strip() for r in runs):
        body = ""
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:paragraph:{order}"),
        "parent_id": None,
        "children": [],
        "content": {"type": "paragraph", "text": {"runs": runs},
                    "lines": _positioned_lines(block)},
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(block.bbox),
        "style": None,
        "level": 0,
        "metadata": _base_meta(group, anchor, order, block.kind, block.role_confidence,
                               ocr=_is_ocr_block(block)),
    }


def _line_runs(ln) -> list[dict]:
    """Styled runs for one line (list items keep color/bold like paragraphs)."""
    pseudo = Block(kind=BlockKind.PROSE, lines=[ln], bbox=ln.bbox)
    runs = _block_runs(pseudo, sep="")
    return [dict(r) for r in runs if str(r.get("text", ""))] or [{"text": ln.text}]


def _strip_leading_runs(runs: list[dict], n_chars: int) -> list[dict]:
    """Remove n_chars from the front of a run sequence (bullet markers)."""
    out: list[dict] = []
    remaining = n_chars
    for r in runs:
        t = str(r.get("text", ""))
        if remaining > 0:
            if len(t) <= remaining:
                remaining -= len(t)
                continue
            r = dict(r)
            r["text"] = t[remaining:]
            remaining = 0
        out.append(r)
    while out and not str(out[0].get("text", "")).strip():
        out.pop(0)
    if out:
        out[0] = dict(out[0])
        out[0]["text"] = str(out[0].get("text", "")).lstrip()
    return [r for r in out if str(r.get("text", ""))] or [{"text": ""}]


# Bullet-glyph strip for list item text (structure rides on level
# metadata, not chrome). Glyphs only — numbered markers (1., (a)),
# circled numbers, and dotted codes keep their text: they carry
# order semantics. Narrower than markers.STRIP_RE by design.
_LIST_BULLET_STRIP_RE = re.compile(r"^\s*(?:[-•○●▪►–]|o(?=\s))\s+")


def _list_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    # Level derived from x (not glyph) — rank of distinct x0s in this block, so 1. x162→0, • x184→1, o x198→2, numbered stays numbered.
    markers = [ln for ln in block.lines if ln.bullet != "none"]
    uniq_x = sorted({round(float(ln.bbox[0]),1) for ln in markers})
    x_to_lvl = {x:i for i,x in enumerate(uniq_x)}
    items: list[dict] = []
    for ln in block.lines:
        runs = _line_runs(ln)
        full = "".join(str(r.get("text", "")) for r in runs)
        # Strip bullet glyphs (-, •, o) from item text — structure rides
        # on level metadata, not chrome. Numbered markers (1., (a))
        # stay: they carry order semantics, not just decoration.
        stripped = _LIST_BULLET_STRIP_RE.sub("", full, count=1)
        if stripped != full:
            drop = len(full) - len(stripped)
            kept_runs: list[dict] = []
            for r in runs:
                if drop <= 0:
                    kept_runs.append(r)
                    continue
                t = str(r.get("text", ""))
                if len(t) <= drop:
                    drop -= len(t)
                    continue
                r = dict(r)
                r["text"] = t[drop:]
                drop = 0
                kept_runs.append(r)
            runs = kept_runs
            full = stripped
        # Keep original marker (1., •, o) in text — don't strip, so numbered stays 1. and bullet stays •/o via x-derived level
        stripped = full.strip()
        if not stripped:
            continue
        # Only strip if we will rely on list style; keep marker in runs for x-derived rendering
        # For wrapped continuations (bullet none), append to previous item
        if ln.bullet == "none" and items:
            prev = items[-1]["text"]["runs"]
            if prev and isinstance(prev[-1], dict):
                prev[-1]["text"] = str(prev[-1].get("text", "")) + " "
                prev.extend(runs)
                items[-1].setdefault("lines", []).append(_positioned_line(ln))
                continue
        # Derived level from x rank — 1. x162→0, • x184→1, o x198→2
        try:
            lvl = x_to_lvl.get(round(float(ln.bbox[0]),1), 1 if ln.bullet == "sub" else 0)
        except Exception:
            lvl = 1 if ln.bullet == "sub" else 0
        items.append({"text": {"runs": runs}, "checked": None,
                      "metadata": {"level": lvl},
                      "lines": [_positioned_line(ln)]})
    style = "bullet"  # markers stay in text; level via x, not style
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:list:{order}"),
        "parent_id": None,
        "children": [],
        "content": {"type": "list", "style": style, "items": items},
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(block.bbox),
        "style": None,
        "level": 0,
        "metadata": _base_meta(group, anchor, order, block.kind, block.role_confidence),
    }


def _heading_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    text = " ".join(ln.text.strip() for ln in block.lines).strip()
    runs = _block_runs(block, sep=" ")
    if not text:
        runs = [{"text": ""}]
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:heading:{order}"),
        "parent_id": None,
        "children": [],
        "content": {"type": "heading", "level": 2, "text": {"runs": runs}, "number": "",
                    "lines": _positioned_lines(block)},
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(block.bbox),
        "style": None,
        "level": 2,
        "metadata": _base_meta(group, anchor, order, block.kind, block.role_confidence),
    }


_LATEX_TRIG = {"sin", "cos", "tan", "sec", "csc", "cot", "log", "ln"}
_LATEX_CMD = {
    "→": r"\to", "×": r"\times", "÷": r"\div", "·": r"\cdot",
    "∞": r"\infty", "≠": r"\neq", "≤": r"\le", "≥": r"\ge",
    "±": r"\pm", "≈": r"\approx", "∝": r"\propto", "∈": r"\in",
    "∀": r"\forall", "∃": r"\exists", "∘": r"\circ", "′": r"\prime",
}
_LATEX_ESC = str.maketrans({"&": r"\&", "%": r"\%", "#": r"\#",
                            "$": r"\$", "~": r"\~", "_": r"\_",
                            "{": r"\{", "}": r"\}"})


def _latex_token(text: str) -> str:
    """Map one span's text to safe KaTeX: commands for operators that
    need them, trig words to operators, literals everywhere else (Greek
    and symbols render directly; check-side strips structure anyway)."""
    if text in _LATEX_TRIG:
        return "\\" + text
    if text in _LATEX_CMD:
        return _LATEX_CMD[text]
    if text == "°":
        return r"\circ"
    if text[:1] in _math_helper._MINUS:
        # Leading minus variants fold to ASCII, same as the
        # lone-sign rule below: the recorded term sign must be
        # ASCII (math helper operator-ink norm), including inside
        # fused scripts (Table A 10^{x} exponents otherwise keep
        # print U+2212).
        return "-" + _latex_token(text[1:])
    if text == "\u20d7" or text.endswith("\u20d7"):
        base = text[:-1] if text.endswith("\u20d7") else ""
        inner = _latex_token(base) if base else ""
        return "\\vec{" + inner + "}" if inner else ""
    if text == "\u2212" or text in ("\u2013", "\u2014", "\u2012"):
        return "-"
    return text.translate(_LATEX_ESC)


def _band_order_spans(spans: list) -> list:
    """x-with-y reading order for one line's spans (0.4).

    Bands are y-overlap connected components (exact test, no
    tolerance — same rule as the fence sorter): a raised exponent
    shares its base's band and keeps stream position; disjoint
    bands order top-first. Within a band spans go left-to-right
    (stable: stream order breaks x ties, so prescripts and shard
    reseats upstream are never undone). Pure-x sorting scrambled
    multi-band cells; pure-stream order strands regrouped spans
    (the × between − and 11 in Table B common cells).
    """
    n = len(spans)
    if n < 2:
        return list(spans)
    try:
        boxes = [tuple(float(v) for v in s.bbox) for s in spans]
    except (TypeError, ValueError, AttributeError):
        return list(spans)
    rep = list(range(n))
    for i in range(n):
        for j in range(i + 1, n):
            a, c = boxes[i], boxes[j]
            if a[1] <= c[3] and c[1] <= a[3]:
                ra, rc = rep[i], rep[j]
                while rep[ra] != ra:
                    ra = rep[ra]
                while rep[rc] != rc:
                    rc = rep[rc]
                if ra != rc:
                    rep[rc] = ra
    canon = []
    for k in range(n):
        r = rep[k]
        while rep[r] != r:
            r = rep[r]
        canon.append(r)
    tops: dict[int, float] = {}
    for k, r in enumerate(canon):
        y = boxes[k][1]
        if r not in tops or y < tops[r]:
            tops[r] = y
    bands: dict[int, list] = {}
    for k, r in enumerate(canon):
        bands.setdefault(r, []).append(k)
    order = []
    for r in sorted(bands, key=lambda r: (tops[r], min(bands[r]))):
        order.extend(sorted(bands[r], key=lambda k: (boxes[k][0], k)))
    return [spans[k] for k in order]


def _equation_latex(ln, *, math_tree: bool = False) -> str:
    """KaTeX for one equation line, via the selected renderer.

    Tree path first when ``math_tree`` is set: tokenize the spans and
    assemble the PEMDAS tree; any failure (or empty result) falls back
    to the legacy renderer so output is never lost. Regrouped lines
    (fenced table lines, merged bands: spans from several native
    lines) read x-with-y — their stream order is regrouping order,
    not print order. Native single-source lines keep stream order:
    blind re-sorting once scrambled stacked display equations.
    """
    try:
        _spans = list(ln.spans)
    except (TypeError, AttributeError):
        _spans = []
    try:
        _srcs = set()
        for _s in _spans:
            _pv = getattr(_s, "provenance", None)
            _srcs.add((getattr(_pv, "block_index", -1),
                       getattr(_pv, "line_index", -1)))
        if len(_srcs) > 1:
            _spans = _band_order_spans(_spans)
    except Exception:  # noqa: BLE001 — ordering never blocks render
        pass
    with contextlib.suppress(Exception):  # never blocks render
        _spans = _seat_overlapping_middots(_spans)
    if math_tree:
        try:
            toks = _math_helper.tokenize(_spans)
            node = _math_helper.parse_equation(
                toks, bars=list(getattr(ln, "bars", []) or []))
            if node is not None:
                text = node.to_latex()
                if text.strip():
                    return text
        except Exception:  # noqa: BLE001 — tree path never breaks emit
            pass
    return _equation_latex_legacy(ln)


_OVERLAPPED_MIDDOTS = frozenset({"\u00b7", "\u2219", "\u22c5", "\u2022", "\uf0d7"})


def _seat_overlapping_middots(spans: list) -> list:
    """Replace an overlapped space with the middot glyph over it.

    One printed middot extracted twice: once as a space char inside a
    word span ('kg m'), once as the glyph itself on the same box. The
    space is replaced in place ('kg·m', same span, same box) and the
    duplicate glyph span dropped. Fused words with no space ('kgm' +
    glyph) seat at the nearest interior char boundary, same span,
    same box. In-place (never split) so x-sorting keeps the word
    whole: splitting let a stacked denominator sort between the
    pieces ('T', 'A', '·', 'm' — Table B row 6 lost its frac), while
    one span keeps token adjacency ('T', '·', 'm', then 'A'), which
    both splitters already cut proportionally. Only middots
    overlapping a same-line word seat — interior boundaries and alpha
    words only for inserts (digits never take dots), everything else,
    including standalone spaced middots and digit-grouping spaces
    with no overlapping glyph, passes through untouched.
    Returns a new list; inputs are never mutated (model copies).
    """
    try:
        _live = [s for s in (spans or []) if s is not None]
    except TypeError:
        return spans
    if len(_live) < 2:
        return spans
    _dots: list = []
    for s in _live:
        try:
            _t = str(getattr(s, "text", "") or "")
            _bb = (float(s.bbox[0]), float(s.bbox[1]),
                   float(s.bbox[2]), float(s.bbox[3]))
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        if len(_t.strip()) == 1 and _t.strip() in _OVERLAPPED_MIDDOTS:
            _dots.append((s, _bb))
    if not _dots:
        return spans
    # Pass 1: locate overlapped spaces: collect every space slot with
    # its provenance, then claim same-line dots first. Double
    # extraction is per-line ink, so a dot belongs to its own line's
    # space; cross-line claims are fallback only (stacked cell lines
    # legitimately split a dot onto its own line). Pass 1b (below)
    # seats leftover dots inside spaceless alpha words ('kgm' +
    # glyph, no space char to replace). Pass 2 builds output, so a
    # middot consumed by an earlier span never reappears later.
    def _pvkey(_s):
        try:
            _pv = getattr(_s, "provenance", None)
            return (getattr(_pv, "block_index", -1),
                    getattr(_pv, "line_index", -1))
        except Exception:  # noqa: BLE001 — unknown provenance: shared key
            return (-1, -1)
    _dotkey = [_pvkey(_ds) for _ds, _db in _dots]
    _slots: list = []
    for s in _live:
        try:
            _t = str(getattr(s, "text", "") or "")
        except AttributeError:
            continue
        if " " not in _t:
            continue
        try:
            _x0, _y0, _x1, _y1 = (float(s.bbox[0]), float(s.bbox[1]),
                                  float(s.bbox[2]), float(s.bbox[3]))
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        _w = _x1 - _x0
        if not (_w > 0):
            continue
        _n = len(list(_t))
        _sk = _pvkey(s)
        for _k, _ch in enumerate(list(_t)):
            if _ch != " ":
                continue
            _slots.append((s, _k, _x0 + _w * _k / _n,
                           _x0 + _w * (_k + 1) / _n, _y0, _y1, _sk))
    _cuts: dict = {}
    _used: set = set()
    for _same_first in (True, False):
        for _s, _k, _sx0, _sx1, _y0, _y1, _sk in _slots:
            if any(_kk == _k for _kk, _dd in _cuts.get(id(_s), [])):
                continue
            for _di, (_ds, _db) in enumerate(_dots):
                if _di in _used:
                    continue
                if (_dotkey[_di] == _sk) != _same_first:
                    continue
                try:
                    _cx = (_db[0] + _db[2]) / 2.0
                except (TypeError, ValueError, IndexError):
                    continue
                if not (_sx0 <= _cx <= _sx1):
                    continue
                if not (_db[1] < _y1 and _y0 < _db[3]):
                    continue
                _cuts.setdefault(id(_s), []).append((_k, _di))
                _used.add(_di)
                break
    # Pass 1b: fused words. A dot with no space slot seats at the
    # nearest interior char boundary of the alpha word it overlaps
    # ('kgm' -> 'kg·m', same span, same box — never split, so
    # x-sorting keeps the word whole). Interior only (edge dots
    # belong to neighbors); alpha only (digits never take dots —
    # decimals stay decimals); same-line overlap like pass 1.
    # Proportional boundaries, no thresholds.
    _inserts: dict = {}
    for _same_first in (True, False):
        for _di, (_ds, _db) in enumerate(_dots):
            if _di in _used:
                continue
            try:
                _cx = (_db[0] + _db[2]) / 2.0
            except (TypeError, ValueError, IndexError):
                continue
            for s in _live:
                if any(id(s) == id(_d[0]) for _d in _dots):
                    continue
                if (_dotkey[_di] == _pvkey(s)) != _same_first:
                    continue
                try:
                    _t = str(getattr(s, "text", "") or "")
                except AttributeError:
                    continue
                if " " in _t or not _t.isalpha():
                    continue
                try:
                    _x0, _y0, _x1, _y1 = (float(s.bbox[0]), float(s.bbox[1]),
                                          float(s.bbox[2]), float(s.bbox[3]))
                except (TypeError, ValueError, IndexError, AttributeError):
                    continue
                if not (_x0 <= _cx <= _x1):
                    continue
                if not (_db[1] < _y1 and _y0 < _db[3]):
                    continue
                _n = len(list(_t))
                if _n < 2:
                    continue
                _pos = (_cx - _x0) / (_x1 - _x0) * _n if _x1 > _x0 else -1
                _at = int(_pos + 0.5)
                if not (1 <= _at <= _n - 1):
                    continue
                _inserts.setdefault(id(s), []).append((_at, _di))
                _used.add(_di)
                break
    _consumed = {id(_dots[_di][0]) for _di in _used}
    _out: list = []
    for s in _live:
        if any(id(s) == _sid for _sid in _consumed):
            continue
        try:
            _t = str(getattr(s, "text", "") or "")
        except AttributeError:
            _out.append(s)
            continue
        _plan = _cuts.get(id(s))
        _ins = _inserts.get(id(s))
        if not _plan and not _ins:
            _out.append(s)
            continue
        _chars = list(_t)
        for _k, _di in sorted(_plan or []):
            try:
                _chars[_k] = "·"
            except IndexError:
                continue
        for _k, _di in sorted(_ins or [], reverse=True):
            try:
                _chars[_k:_k] = ["·"]
            except (IndexError, TypeError):
                continue
        try:
            _out.append(s.model_copy(update={"text": "".join(_chars)}))
        except AttributeError:
            return list(spans)
    return _out


def _equation_latex_legacy(ln) -> str:
    """Build KaTeX from an assembled equation line's span geometry.

    Grouped shards already read left-to-right; this pass recovers the
    vertical structure extraction flattened. Ligature splits ('t' +
    'an') rejoin first; then stacked small pairs and '/'-joined halves
    become \\frac{}{}, small raised spans become ^{}, small lowered spans
    become _{}, and folded vector arrows become \\vec{}. Parenthesized
    factors lock first (PEMDAS: innermost '('...')' binds atomic, so
    '(t)' is one unit and a bare 't' elsewhere stays a different token).
    Everything else emits literally (joined with spaces — KaTeX ignores
    them). Unknown shapes degrade to literal text, never to invalid
    LaTeX (the UI renders with throwOnError).
    """
    toks: list = []
    try:
        _lspans = list(ln.spans)
    except (TypeError, AttributeError):
        _lspans = []
    try:
        _lsrcs = set()
        for _s in _lspans:
            _pv = getattr(_s, "provenance", None)
            _lsrcs.add((getattr(_pv, "block_index", -1),
                        getattr(_pv, "line_index", -1)))
        if len(_lsrcs) > 1:
            _lspans = _band_order_spans(_lspans)
    except Exception:  # noqa: BLE001 — ordering never blocks render
        pass
    with contextlib.suppress(Exception):  # never blocks render
        _lspans = _seat_overlapping_middots(_lspans)
    # Bar-split assembly (shared path): a bound bar with stacked halves
    # on one line assembles \frac{}{} directly — the bar is the
    # identification, no super/sub pairing required. Applies to
    # regrouped multi-source lines only (merged cell/band lines whose
    # stream order is regrouping order, hostile to positional pairing);
    # native single-source lines keep the pairing path their battery
    # proves (subscripts attach against whole-line context the split
    # would re-baseline away: '(v_o+v)/2' stays whole).
    # Halves are the spans strictly above/below the bar overlapping its
    # x-range; EVERY text span must land on a half (pure stack lines
    # only — relations ride the normal path below). Each half assembles
    # through this same function (scripts within halves keep working).
    # Multi-bar lines keep current behavior (mega-nesting is separate).
    _multi_src = False
    try:
        _multi_src = len(_lsrcs) > 1
    except Exception:  # noqa: BLE001 — unknown provenance: no split
        _multi_src = False
    _bb: list = []
    if _multi_src:
        try:
            _bb = [b for b in (list(getattr(ln, "bars", []) or [])
                               ) if b is not None]
        except Exception:  # noqa: BLE001 — no bars, normal path
            _bb = []
    if len(_bb) == 1:
        try:
            _br0, _bry, _br1 = (float(_bb[0][0]), float(_bb[0][1]),
                                float(_bb[0][2]))
            _above = [s for s in _lspans
                      if (s.text or "").strip()
                      and (float(s.bbox[1]) + float(s.bbox[3])) / 2.0 < _bry
                      and min(float(s.bbox[2]), _br1) - max(float(s.bbox[0]), _br0) > 0]
            _below = [s for s in _lspans
                      if (s.text or "").strip()
                      and (float(s.bbox[1]) + float(s.bbox[3])) / 2.0 > _bry
                      and min(float(s.bbox[2]), _br1) - max(float(s.bbox[0]), _br0) > 0]
            _covered = len(_above) + len(_below)
            _texted = sum(1 for s in _lspans if (s.text or "").strip())
            if _above and _below and _covered >= _texted and _texted > 0:
                from types import SimpleNamespace
                _num = _equation_latex_legacy(
                    SimpleNamespace(spans=_above,
                                    grid_row=getattr(ln, "grid_row", -1),
                                    grid_col=getattr(ln, "grid_col", -1)))
                _den = _equation_latex_legacy(
                    SimpleNamespace(spans=_below,
                                    grid_row=getattr(ln, "grid_row", -1),
                                    grid_col=getattr(ln, "grid_col", -1)))
                if _num.strip() and _den.strip():
                    return ("\\frac{" + _num.strip() + "}{"
                            + _den.strip() + "}")
        except Exception:  # noqa: BLE001 — fall through to normal path
            pass
    for s in _lspans:
        t = s.text.strip()
        if not t:
            continue
        toks.append({"text": t, "bbox": s.bbox, "size": s.size or 0.0,
                     "role": getattr(s, "script_role", "none"),
                     "cancelled": bool(getattr(s, "cancelled", False)),
                     "font": str(getattr(s, "font", "") or ""),
                     "grow": int(getattr(s, "grid_row", getattr(ln, "grid_row", -1))),
                     "gcol": int(getattr(s, "grid_col", getattr(ln, "grid_col", -1))),
                     "marker": bool(getattr(s, "is_marker", False))})
    if not toks:
        return ""
    # Zero/letter disambiguation (font role + math neighborhood, never
    # content): a lone text-font 'o'/'O' inside a math-font/script-bearing
    # line, adjacent to same-baseline relation/digit/paren ink, is a
    # mis-mapped zero (a raised digit neighbor lives on another
    # baseline and never evidences it). Same contract as the tree
    # tokenizer; both paths must agree or the gate splits.
    try:
        _has_math_sib = any("symbol" in str(t.get("font", "")).lower()
                            or "math" in str(t.get("font", "")).lower()
                            or "cambria" in str(t.get("font", "")).lower()
                            or t.get("role", "none") in ("sub", "super")
                            for t in toks)
        if _has_math_sib:
            for _i, _tk in enumerate(toks):
                if _tk.get("text", "").strip() not in ("o", "O"):
                    continue
                _f = str(_tk.get("font", "") or "")
                if "symbol" in _f.lower() or "math" in _f.lower() or "cambria" in _f.lower():
                    continue  # genuine math-italic letter
                # Subscript o on a single symbol base (ε₀, μ₀): same
                # clause as the tree tokenizer — standalone symbol
                # lines only; inside formulas it stays o.
                if _tk.get("role", "none") in ("sub", "super") and _i > 0:
                    _pv = toks[_i - 1]
                    _btx = (_pv.get("text", "") or "").strip()
                    _seen = {(t.get("text", "") or "").strip()
                             for t in toks}
                    if (_pv.get("role", "none") == "none"
                            and len(_btx) == 1 and _btx.isalpha()
                            and not _btx.isascii()
                            and _seen <= {_btx, "o", "O"}):
                        _tk["text"] = "0"
                        continue
                _ntx = ""
                if _i > 0 and toks[_i - 1].get("role", "none") == "none":
                    _ntx += toks[_i - 1].get("text", "")
                if _i + 1 < len(toks) \
                        and toks[_i + 1].get("role", "none") == "none":
                    _ntx += toks[_i + 1].get("text", "")
                if re.search(r"[=0-9()\[\]<>≤≥≠≈∝≡+\-×÷*/]", _ntx):
                    _tk["text"] = "0"
    except Exception:
        pass
    # Relation/paren split: a relation glued inside one native span ('K=')
    # defeats whole-token guards downstream (REL_STOP membership, the
    # base-owner veto). Relations are never inside a math token, so cut
    # them into own tokens with char-count-proportional x-slices of the
    # span bbox. Relative to the span itself; operators stay attached.
    # Parens split the same way: a paren is never inside a math token,
    # and the lock pass below needs '(' / ')' as own tokens to bind
    # parenthesized groups into atomic units. Middle dots split too:
    # fused native '··' (both separators of 'm²·s·K⁴' in one span)
    # must reach assembly as two '·' tokens (tree parity).
    _rel_split: list = []
    for tk in toks:
        parts = [m.group(0) for m in re.finditer(
            r"[=≠≤≥≈∝→<>()·⋅]|[^\s=≠≤≥≈∝→<>()·⋅]+", tk["text"])]
        if len(parts) <= 1:
            _rel_split.append(tk)
            continue
        if any(p in ("(", ")") for p in parts) and any(
                p.isalpha() and len(p) >= WORD_MIN_LEN for p in parts):
            # Prose-glued paren ('(Remember'): splitting would let the
            # ligature pass fuse across the span boundary into the next
            # word ('Rememberthat'). Words never form math groups, so
            # keep the span whole and the paren literal, as before.
            # Short ink ('(t)', '(at)', '(8)', 'd)') still splits.
            # Span-internal runs collapse: the rest of the pipeline joins
            # tokens with single spaces, so '.  (Remember' reads '. ('.
            _tk2 = dict(tk)
            _tk2["text"] = " ".join(tk["text"].split())
            _rel_split.append(_tk2)
            continue
        bx0, by0, bx1, by1 = (float(v) for v in tk["bbox"])
        total = sum(len(p) for p in parts) or 1
        x = bx0
        for p in parts:
            w = (bx1 - bx0) * len(p) / total
            _rel_split.append({"text": p, "bbox": (x, by0, x + w, by1),
                               "size": tk["size"], "role": tk["role"],
                               "cancelled": tk.get("cancelled", False),
                               "font": tk.get("font", ""),
                               "grow": tk.get("grow", -1), "gcol": tk.get("gcol", -1),
                               "marker": tk.get("marker", False)})
            x += w
    toks = _rel_split
    if not toks:
        return ""
    # Compound-unit joiner: a hyphen between single letters with
    # ligature-tight gaps is a joiner ('N-m/sec', 'kg-m'), never
    # subtraction — typeset minuses carry word spaces, joiners don't.
    # Fuse to one token so walks, bar sides, and rendering keep the unit
    # atomic ('N-m' can never drift into 'N - m'). Multi-letter runs
    # ('kgm', 'sec') already fuse in ligature repair below; digits never
    # fuse ('x-1', '10-2' stay arithmetic).
    _fused: list = []
    for tk in toks:
        _fused.append(dict(tk))
        _tol = (token_align_tol(_fused[-3].get("size", 0.0) or 0.0)
                if len(_fused) >= 3 else 0.0)
        while (len(_fused) >= QUORUM_MIN_COUNT
                and _fused[-2]["text"].strip() in ("-", "−")
                and len(_fused[-3]["text"].strip()) == 1
                and _fused[-3]["text"].strip().isalpha()
                and len(_fused[-1]["text"].strip()) == 1
                and _fused[-1]["text"].strip().isalpha()
                and not _fused[-3].get("marker") and not _fused[-2].get("marker")
                and not _fused[-1].get("marker")
                and _fused[-3].get("role", "none") == "none"
                and _fused[-2].get("role", "none") == "none"
                and _fused[-1].get("role", "none") == "none"
                and abs(_fused[-2]["size"] - _fused[-3]["size"])
                <= fused_size_drift(_fused[-3]["size"])
                and abs(_fused[-1]["size"] - _fused[-3]["size"])
                <= fused_size_drift(_fused[-3]["size"])
                and abs(_fused[-2]["bbox"][1] - _fused[-3]["bbox"][1]) <= _tol
                and abs(_fused[-2]["bbox"][3] - _fused[-3]["bbox"][3]) <= _tol
                and abs(_fused[-1]["bbox"][1] - _fused[-3]["bbox"][1]) <= _tol
                and abs(_fused[-1]["bbox"][3] - _fused[-3]["bbox"][3]) <= _tol
                and -_tol
                <= _fused[-2]["bbox"][0] - _fused[-3]["bbox"][2] <= _tol
                and -_tol
                <= _fused[-1]["bbox"][0] - _fused[-2]["bbox"][2] <= _tol):
            _c, _h, _a = _fused.pop(), _fused.pop(), _fused.pop()
            _fused.append({
                "text": _a["text"].strip() + _h["text"].strip() + _c["text"].strip(),
                "bbox": (min(_a["bbox"][0], _c["bbox"][0]),
                          min(_a["bbox"][1], _c["bbox"][1]),
                          max(_a["bbox"][2], _c["bbox"][2]),
                          max(_a["bbox"][3], _c["bbox"][3])),
                "size": _a["size"], "role": "none",
                "cancelled": bool(_a.get("cancelled") or _h.get("cancelled")
                                   or _c.get("cancelled")),
                "font": _a.get("font", ""), "grow": _a.get("grow", -1),
                "gcol": _a.get("gcol", -1), "marker": False,
            })
    toks = _fused
    # Ligature repair: rejoin same-size, same-baseline ASCII runs that
    # extraction shattered ('t' + 'an' → 'tan'). Script/glyph boundaries
    # (size, baseline, non-ASCII) never merge.
    merged: list = []
    for tk in toks:
        _tolm = token_align_tol(tk["size"])
        if (merged and re.fullmatch(r"[A-Za-z0-9.]+", tk["text"])
                and re.fullmatch(r"[A-Za-z0-9.]+", merged[-1]["text"])
                and abs(tk["size"] - merged[-1]["size"])
                <= fused_size_drift(tk["size"])
                and abs(tk["bbox"][1] - merged[-1]["bbox"][1]) <= _tolm
                and abs(tk["bbox"][3] - merged[-1]["bbox"][3]) <= _tolm
                and -_tolm
                <= tk["bbox"][0] - merged[-1]["bbox"][2] <= _tolm):
            merged[-1]["text"] += tk["text"]
            merged[-1]["bbox"] = (
                min(merged[-1]["bbox"][0], tk["bbox"][0]),
                min(merged[-1]["bbox"][1], tk["bbox"][1]),
                max(merged[-1]["bbox"][2], tk["bbox"][2]),
                max(merged[-1]["bbox"][3], tk["bbox"][3]),
            )
        else:
            merged.append(dict(tk))
    toks = merged
    # Fused-separator interleave (row-15 ··, tree parity): same ordinal
    # reorder as the tree tokenizer — same-band groups spanning across
    # other-band ink (J above the bar), back by x-center, exact-zero
    # touch/overlap, no thresholds.
    def _lbb(_t):
        try:
            return tuple(_t.get("bbox", (0, 0, 0, 0)))
        except AttributeError:
            return (0, 0, 0, 0)
    def _lcx(_t) -> float:
        try:
            _b = tuple(_t.get("bbox", (0, 0, 0, 0)))
            return (float(_b[0]) + float(_b[2])) / 2.0
        except (TypeError, ValueError, IndexError):
            return 0.0
    _runs: list = []
    for _i, _t in enumerate(toks):
        _placed = False
        for _r in reversed(_runs):
            try:
                _ab, _bbx = tuple(toks[_r[-1]].get("bbox", (0, 0, 0, 0))), tuple(_t.get("bbox", (0, 0, 0, 0)))
                _x = min(float(_ab[2]), float(_bbx[2])) - max(float(_ab[0]), float(_bbx[0]))
                _y = min(float(_ab[3]), float(_bbx[3])) - max(float(_ab[1]), float(_bbx[1]))
            except (TypeError, ValueError, IndexError):
                continue
            if _y > 0 and _x >= 0:
                _r.append(_i)
                _placed = True
                break
        if not _placed:
            _runs.append([_i])
    _fixed = list(toks)
    for _g in _runs:
        if sum(1 for _i in _g if (toks[_i].get("text") or "").strip() == "·") < 2:
            continue
        try:
            _order = sorted(_g, key=lambda _i: _lcx(toks[_i]))
        except (TypeError, ValueError, IndexError):
            continue
        _vals = [_fixed[_i] for _i in _order]
        for _slot, _v in zip(_g, _vals):
            _fixed[_slot] = _v
    toks = _fixed
    sizes = sorted(t["size"] for t in toks if t["size"] > 0)
    ref = sizes[len(sizes) // 2] if sizes else 0.0
    if ref <= 0:
        return " ".join(t["text"] for t in toks)

    def small(t) -> bool:
        return 0 < t["size"] <= small_size(ref)

    def center(t) -> float:
        return (t["bbox"][1] + t["bbox"][3]) / 2.0

    def height(t) -> float:
        return max(t["bbox"][3] - t["bbox"][1], 0.1)

    def x_overlap(a, b) -> float:
        return min(a["bbox"][2], b["bbox"][2]) - max(a["bbox"][0], b["bbox"][0])

    consumed: set = set()
    fracs: dict = {}  # anchor idx -> {"num": [idx], "den": [idx]}
    subs: dict = {}  # base idx -> [script idx] (Pass 1b direct binds + Pass 2)
    sups: dict = {}  # (declared early: bar-side binds before Pass 2 runs)
    REL_STOP = {"=", "→", "<", ">", "≤", "≥", "→", "≡"}
    _no_half = frozenset(("/", ",", ";", ":"))

    def _is_half(t) -> bool:
        """A fraction half is body ink, never an operator or punctuation.

        Sizes coincide across roles (a unit 'm/s' sets m, / and s all
        small), so size can never decide this — the glyph class does:
        relations, operators and punctuation may anchor a fraction but
        never serve as its numerator or denominator. Parens are
        punctuation too: locked groups join fractions whole (see the
        paren-lock pass), never one glyph at a time.
        """
        tx = (t.get("text") or "").strip()
        return bool(tx) and tx not in REL_STOP and tx not in _no_half \
            and tx not in ("(", ")")

    # Paren lock (PEMDAS: parentheses bind tightest). Match '(' with ')'
    # innermost-first into atomic groups: a parenthesized factor is one
    # locked unit ('(t)' stays together; the bare 't' elsewhere is a
    # different token), and no later pass may split a group or reach
    # across its boundary. Only non-empty, relation-free inners lock —
    # an unmatched paren or one spanning a relation is a line-wrap or
    # extraction artifact and stays literal, exactly as before.
    _paren_close: dict = {}  # opener idx -> closer idx
    _paren_open: dict = {}  # closer idx -> opener idx
    _paren_inner: dict = {}  # opener idx -> member idxs between parens
    _stack: list = []
    for _pi, _pt in enumerate(toks):
        _px = (_pt.get("text") or "").strip()
        if _px == "(":
            _stack.append(_pi)
        elif _px == ")":
            if not _stack:
                continue  # stray closer stays literal
            _op = _stack.pop()
            if any((_pt2.get("text") or "").strip() in REL_STOP
                   for _pt2 in toks[_op + 1:_pi]):
                continue  # relation inside: merged rows, not one unit
            if not "".join(_pt2.get("text", "") for _pt2 in toks[_op + 1:_pi]).strip():
                continue  # empty () stays literal
            _paren_close[_op] = _pi
            _paren_open[_pi] = _op
            _paren_inner[_op] = list(range(_op + 1, _pi))
    # Unmatched openers left on the stack stay literal — nothing to do.
    _pgroup: dict = {}  # idx -> innermost group opener (None = ungrouped)
    for _k in range(len(toks)):
        _cands = [_op for _op, _cl in _paren_close.items() if _op <= _k <= _cl]
        _pgroup[_k] = max(_cands) if _cands else None
    _absorbed: set = set()  # group idxs claimed whole by slash/radical walks

    def _group_box(op):
        """Bounding box of a locked group (opener through closer)."""
        _x0 = _y0 = float("inf")
        _x1 = _y1 = float("-inf")
        for _mm in range(op, _paren_close[op] + 1):
            try:
                _bx0, _by0, _bx1, _by1 = (float(v) for v in toks[_mm]["bbox"])
            except (TypeError, ValueError):
                continue
            _x0, _y0 = min(_x0, _bx0), min(_y0, _by0)
            _x1, _y1 = max(_x1, _bx1), max(_y1, _by1)
        if _x0 == float("inf"):
            _x0 = _y0 = _x1 = _y1 = 0.0
        return (_x0, _y0, _x1, _y1)

    def _side_text(j):
        """Raw text of a frac-side index, expanding locked groups whole."""
        if j in _paren_close:
            return "(" + "".join(toks[_m].get("text", "")
                                  for _m in _paren_inner[j]) + ")"
        return toks[j].get("text", "")

    def pair_has_base_owner(i, j) -> bool:
        """True when a full-size alphanumeric token ends right where the
        super/sub pair starts: the pair rides that base letter (v_f^2 —
        subscript f, superscript 2), it is not a stacked fraction. The
        base must share the pair's grid cell and x-touch it (≤2pt
        daylight at most) with vertical overlap, and be full-size next
        to the pair's glyphs. Relations, operators, parens and markers
        never own scripts ('K = 1/2…' still fractions; row-start pairs
        have no owner). Geometric + character-class only; no content."""
        lo = min(i, j)
        px0 = min(toks[i]["bbox"][0], toks[j]["bbox"][0])
        py0 = min(toks[i]["bbox"][1], toks[j]["bbox"][1])
        py1 = max(toks[i]["bbox"][3], toks[j]["bbox"][3])
        gh = max(toks[i]["bbox"][3] - toks[i]["bbox"][1],
                 toks[j]["bbox"][3] - toks[j]["bbox"][1], 0.1)
        for k in range(lo - 1, -1, -1):
            t = toks[k]
            if not t["text"].strip():
                continue
            if t.get("marker"):
                return False  # list markers never own scripts
            if t.get("role", "none") != "none":
                continue  # scripts never own scripts
            # Unicode-aware: base letters arrive as math alphanumerics
            # (U+1D400 block), which ASCII [A-Za-z0-9] cannot see.
            if not any(ch.isalnum() for ch in t["text"]):
                return False  # operator/relation/paren boundary
            if _pgroup.get(k) != _pgroup.get(lo):
                return False  # owner must live in the pair's own group
            if t["bbox"][2] < px0 - pair_daylight(gh):
                return False  # daylight: not attached
            if t["bbox"][0] > px0:
                continue
            if min(py1, t["bbox"][3]) - max(py0, t["bbox"][1]) <= -pair_vovl(gh):
                continue  # no vertical relation
            try:
                _msz = float(t.get("size", 0) or 0.0)
            except (TypeError, ValueError):
                _msz = 0.0
            if not (_msz > small_size(ref)):
                continue  # need a full-size base: small ink never owns
            return True
        return False

    # Pass 0: marked SUPER-over-SUB stacks are fractions outright.
    # The marks (row-relative displacement + ratio) already proved the
    # geometry at any point size; only same-x0 and vertical touch are
    # re-checked here, in units of the spans themselves. Legacy passes
    # below keep serving unmarked (full-size) ink.
    for i, s in enumerate(toks):
        if i in consumed or s.get("role") != "super" or not s["text"].strip():
            continue
        if s.get("marker"):
            continue  # markers never form fraction halves
        for j, t in enumerate(toks):
            if j in consumed or j == i or t.get("role") != "sub" or not t["text"].strip():
                continue
            if t.get("marker"):
                continue
            if t["bbox"][1] < s["bbox"][1]:
                continue  # denominator hangs below its numerator
            if _pgroup.get(i) != _pgroup.get(j):
                continue  # never pair across a locked paren group
            narrow = min(s["bbox"][2] - s["bbox"][0], t["bbox"][2] - t["bbox"][0])
            if narrow <= 0:
                continue
            if (
                min(s["bbox"][2], t["bbox"][2]) - max(s["bbox"][0], t["bbox"][0])
                < stack_half_xoverlap(narrow)
            ):
                continue
            tall = max(s["bbox"][3] - s["bbox"][1], t["bbox"][3] - t["bbox"][1])
            if t["bbox"][1] - s["bbox"][3] > stack_half_gap(tall):
                continue
            if pair_has_base_owner(i, j):
                continue  # script cluster on its base, not a fraction
            consumed.add(i)
            consumed.add(j)
            for k in range(min(i, j) + 1, max(i, j)):
                if toks[k]["text"].strip() == "/":
                    consumed.add(k)
            fracs[i] = {"num": [i], "den": [j]}
            break

    # Pass 0b: unmarked stacked small pairs are fractions too (Bernoulli
    # 1/2 halves arrive role=none when Pass-0 marks miss them). Same-x0
    # vertical touch, both small next to the row; no alnum base owner.
    # Stricter than the marked pass: small size required (full-size
    # stacks belong to detect's line-level stacked logic) and same-x0
    # overlap (side-by-side script clusters like v_o,x never qualify).
    # Same owner veto, same relative geometry.
    for i, s in enumerate(toks):
        if i in consumed or not s["text"].strip():
            continue
        if s.get("marker"):
            continue  # markers never form fraction halves
        if not _is_half(s):
            continue
        if s.get("role", "none") != "none" or not small(s):
            continue
        for j, t in enumerate(toks):
            if j in consumed or j == i or not t["text"].strip():
                continue
            if t.get("marker"):
                continue
            if not _is_half(t):
                continue
            if t.get("role", "none") != "none" or not small(t):
                continue
            if center(s) >= center(t):
                continue  # s must ride above t
            if _pgroup.get(i) != _pgroup.get(j):
                continue  # never pair across a locked paren group
            narrow = min(s["bbox"][2] - s["bbox"][0],
                         t["bbox"][2] - t["bbox"][0])
            if narrow <= 0:
                continue
            if (min(s["bbox"][2], t["bbox"][2])
                    - max(s["bbox"][0], t["bbox"][0]) < stack_half_xoverlap(narrow)):
                continue
            tall = max(s["bbox"][3] - s["bbox"][1],
                       t["bbox"][3] - t["bbox"][1])
            gap = t["bbox"][1] - s["bbox"][3]
            if not stack_pair_gap_min(tall) <= gap <= stack_pair_gap_max(tall):
                continue
            if pair_has_base_owner(i, j):
                continue  # script cluster on its base, not a fraction
            consumed.add(i)
            consumed.add(j)
            fracs[i] = {"num": [i], "den": [j]}
            break

    def _claim_side_run(idxs):
        """Consume a validated frac/radical side, expanding locked-group
        openers to the whole group (claimed whole, never split). Only
        called after the side validates, so failed walks claim nothing."""
        for _j in idxs:
            consumed.add(_j)
            if _j in _paren_close:
                for _mm in range(_j, _paren_close[_j] + 1):
                    consumed.add(_mm)
                    _absorbed.add(_mm)

    def walk_num(i):
        run: list = []
        edge = toks[i]["bbox"][0]
        j = i - 1
        while j >= 0:
            if j in consumed:
                if toks[j]["bbox"][2] < edge - walk_num_edge(height(toks[i])):
                    break
                j -= 1
                continue
            # Locked paren groups are atomic operands: a whole group to
            # the left joins the numerator together ('(a+b)/c'), never
            # split. Partly-claimed groups and stray parens end the run.
            _jx = toks[j]["text"].strip()
            if _jx == ")":
                _op2 = _paren_open.get(j)
                if _op2 is None:
                    break
                _members = list(range(_op2, j + 1))
                if any(mm in consumed for mm in _members):
                    break
                run.append(_op2)
                edge = toks[_op2]["bbox"][0]
                j = _op2 - 1
                continue
            if _jx == "(":
                break
            t = toks[j]
            if t.get("marker"):
                break  # markers never enter slash fractions
            if (not t["text"].strip()
                    or center(t) > center(toks[i]) + walk_center_tol(height(toks[i]))):
                break
            if t["bbox"][2] < edge - walk_num_edge(height(toks[i])):
                break
            tx = t["text"].strip()
            if tx in REL_STOP or tx in ("/", ",", ";", ":"):
                break
            if small(t):
                # Scripts and stacked halves never belong to a slash
                # numerator (stacked small pairs are handled separately).
                break
            if tx in ("+", "-", "−"):
                k = j - 1
                while k >= 0 and not toks[k]["text"].strip():
                    k -= 1
                if k < 0 or toks[k]["text"].strip() in REL_STOP | {"(", "+", "-", "−"}:
                    run.append(j)
                break
            run.append(j)
            edge = t["bbox"][0]
            j -= 1
        run.reverse()
        return run

    def walk_den(i):
        run: list = []
        edge = toks[i]["bbox"][2]
        j = i + 1
        while j < len(toks):
            if j in consumed:
                if toks[j]["bbox"][0] - edge > walk_den_edge(height(toks[i])):
                    break
                j += 1
                continue
            # Locked groups join whole on this side too ('10/(2)'):
            # a parenthesized factor right after '/' is that side's
            # operand, never split ink. Stray parens end the run.
            _jx = toks[j]["text"].strip()
            if _jx == "(" and j in _paren_close:
                _members = list(range(j, _paren_close[j] + 1))
                if any(mm in consumed for mm in _members):
                    break
                run.append(j)
                edge = toks[_paren_close[j]]["bbox"][2]
                j = _paren_close[j] + 1
                continue
            if _jx in ("(", ")"):
                break
            t = toks[j]
            if t.get("marker"):
                break  # markers never enter slash fractions
            if (not t["text"].strip()
                or center(t) < center(toks[i]) - walk_center_strict(height(toks[i]))):
                if center(t) < center(toks[i]) - walk_center_tol(height(toks[i])):
                    break
            if t["bbox"][0] - edge > walk_den_edge(height(toks[i])):
                break
            tx = t["text"].strip()
            if tx in REL_STOP or tx in ("/", ",", ";", ":"):
                break
            if small(t):
                break
            if tx in ("+", "-", "−"):
                break
            run.append(j)
            edge = t["bbox"][2]
            j += 1
        return run

    # Pass 1: stacked small pairs with no slash ('1' over '2' of ½).
    # Runs before scripts so fraction halves are never misread as
    # superscripts/subscripts of a neighbor.
    for i, s in enumerate(toks):
        if i in consumed or not small(s):
            continue
        if s.get("marker") or not _is_half(s):
            continue  # markers and operators never form fraction halves
        for j in range(len(toks)):
            if j in consumed or i == j or not small(toks[j]):
                continue
            if toks[j].get("marker") or not _is_half(toks[j]):
                continue
            a, b = toks[i], toks[j]
            if not (b["bbox"][1] >= a["bbox"][3] - stack_touch_tol(ref)):
                continue
            if b["bbox"][1] - a["bbox"][3] > script_gap_ceiling(ref):
                continue
            if (
                min(a["bbox"][3], b["bbox"][3]) - max(a["bbox"][1], b["bbox"][1])
                > stack_vovl(min(height(a), height(b)))
            ):
                continue
            if (
                x_overlap(a, b)
                < stack_xoverlap(
                    min(
                        a["bbox"][2] - a["bbox"][0], b["bbox"][2] - b["bbox"][0]
                    )
                )
            ):
                continue
            ca = (a["bbox"][0] + a["bbox"][2]) / 2.0
            cb = (b["bbox"][0] + b["bbox"][2]) / 2.0
            if abs(ca - cb) > stack_center_tol(ref):
                continue
            if _pgroup.get(i) != _pgroup.get(j):
                continue  # never pair across a locked paren group
            if (s.get("role", "none") in ("sub", "super")
                    or toks[j].get("role", "none") in ("sub", "super")) \
                    and pair_has_base_owner(i, j):
                continue  # marked scripts with a touching base ride
                # it (v_0^2), never a stacked fraction; unmarked
                # halves (5 of 5½) keep pairing beside coefficients
            # A superscript directly above a subscript of the same base
            # ('v²' over 'v_o') is script geometry, not a fraction: if a
            # full-size span sits vertically between them at the same x,
            # it owns both — leave them for script attachment.
            mid_lo, mid_hi = sorted([center(a), center(b)])
            blocked = False
            for m, t in enumerate(toks):
                if m == i or m == j or m in consumed or small(t):
                    continue
                if (
                    center(t) > mid_lo
                    and center(t) < mid_hi
                    and x_overlap(t, a) > slash_blocker_tol(ref)
                    and x_overlap(t, b) > slash_blocker_tol(ref)
                ):
                    blocked = True
                    break
            if blocked:
                continue
            consumed.add(i)
            consumed.add(j)
            for k in range(min(i, j) + 1, max(i, j)):
                if toks[k]["text"].strip() == "/":
                    consumed.add(k)
            fracs[i] = {"num": [i], "den": [j]}
            break

    def _script_base_in_bar(k):
        """Full-size alnum band-mate this script binds to, or -1.

        The token must sit visibly dropped (sub: its top edge a good
        half glyph below the base top) or raised (bottom edge above the
        base bottom) beside the base — the human-eye reading of a script,
        robust to padded boxes whose centers coincide. Same-baseline
        small ink (decimals) never qualifies, nor do operators and
        punct. The mate must reach this same bar, tying both to one
        fraction side. All relative to ink heights, never points.
        """
        _tk = toks[k]
        try:
            _kx0, _ky0, _kx1, _ky1 = (float(v) for v in _tk["bbox"])
        except (TypeError, ValueError):
            return -1
        _kh = max(_ky1 - _ky0, 0.1)
        for _m, _tm in enumerate(toks):
            if _m == k or _m in consumed or not (_tm.get("text") or "").strip():
                continue
            if _tm.get("marker") or small(_tm):
                continue  # need a full-size base
            _mtx = (_tm.get("text") or "").strip()
            if not any(ch.isalnum() for ch in _mtx):
                continue  # operators never own scripts
            try:
                _mx0, _my0, _mx1, _my1 = (float(v) for v in _tm["bbox"])
            except (TypeError, ValueError):
                continue
            if min(_ky1, _my1) - max(_ky0, _my0) <= 0:
                continue  # band-mates share the band
            if (min(_kx1, _mx1) - max(_kx0, _mx0)
                    <= -script_overhang_tol(min(_kh, max(_my1 - _my0, 0.1)))):
                continue  # x-touch or overlap (gap under half ink height)
            _sub = _ky0 >= _my0 + script_displace_tol(_kh)
            _sup = _ky1 <= _my1 - script_displace_tol(_kh)
            if not (_sub or _sup):
                continue  # same baseline: body ink, not a script
            if min(_mx1, _bx1) - max(_mx0, _bx0) < script_xoverlap_tol(min(_mx1 - _mx0, _bw)):
                continue  # mate must reach this same bar
            return _m
        return -1

    # Pass 1b: drawn vincula split band-merged rows ('mv²/r' whose halves
    # overlap one y-band, so no stacked pair ever forms). Runs BEFORE
    # scripts so a numerator script ('2' above the bar) joins its own
    # side instead of being consumed first and left outside the frac.
    # A hairline bar with ink tight above AND below at overlapping x is
    # near-certain division: the bar's own x-range scopes the join (same
    # column by construction, never reaches across strangers).
    for _bx0, _by, _bx1, _bth in sorted(getattr(ln, "bars", []) or [],
                                        key=lambda r: (r[1], r[0])):
        _bw = _bx1 - _bx0
        if _bw <= 0:
            continue

        def _bar_side(_above: bool, _bx0=_bx0, _by=_by, _bx1=_bx1,
                      _bw=_bw) -> list:
            _idx: list = []
            _marked: list = []

            def _tight_on_side(_tx, _tb, _th2) -> bool:
                if _above:
                    _tight = (_tb[3] <= _by + token_align_tol(_th2)
                              and 0 <= _by - _tb[3] <= bar_side_gap(_th2))
                    # Padded boxes (leading-space spans) dip below the bar
                    # while the ink sits above it: judge the glyph zone by
                    # top edge + center instead of the padded bottom edge.
                    # Radicals never ride sides (Pass 5 owns them).
                    _tc = (_tb[1] + _tb[3]) / 2.0
                    _pad = (not _tx.startswith("√") and _tb[1] < _by
                            and _tc < _by and _by - _tc <= bar_center_gap(_th2))
                    return bool(_tight or _pad)
                _tight = (_tb[1] >= _by - token_align_tol(_th2)
                          and 0 <= _tb[1] - _by <= bar_side_gap(_th2))
                _tc = (_tb[1] + _tb[3]) / 2.0
                _pad = (not _tx.startswith("√") and _tb[3] > _by
                        and _tc > _by and _tc - _by <= bar_center_gap(_th2))
                return bool(_tight or _pad)

            def _same_side_base(_k, _side) -> int:
                """Admitted unmarked base the marked script trails, or -1.

                A superscript must rise above its base's top (a
                subscript: drop below its base's bottom); without that,
                demand corroboration — strictly smaller size — else
                same-baseline body ink would read as a script. All
                existing profile tolerances, no new numerics.
                """
                try:
                    _kx0, _ky0, _kx1, _ky1 = (float(v) for v in toks[_k]["bbox"])
                except (TypeError, ValueError):
                    return -1
                _kh = max(_ky1 - _ky0, 0.1)
                for _m in _side:
                    if _m == _k:
                        continue
                    _tm = toks[_m]
                    if _tm.get("role", "none") in ("sub", "super"):
                        continue  # scripts never own scripts
                    _mtx = (_tm.get("text") or "").strip()
                    if not _mtx or not any(ch.isalnum() for ch in _mtx):
                        continue  # operators never own scripts
                    if _pgroup.get(_m) != _pgroup.get(_k):
                        continue
                    try:
                        _mx0, _my0, _mx1, _my1 = (float(v) for v in _tm["bbox"])
                    except (TypeError, ValueError):
                        continue
                    if (min(_kx1, _mx1) - max(_kx0, _mx0)
                            <= -script_overhang_tol(min(
                                _kh, max(_my1 - _my0, 0.1)))):
                        continue  # x-touch or overlap
                    try:
                        _ksize = float(toks[_k].get("size", 0) or 0.0)
                        _msize = float(_tm.get("size", 0) or 0.0)
                    except (TypeError, ValueError):
                        _ksize, _msize = 0.0, 0.0
                    _raised = _ky0 < _my0 - FLOAT_EQ_EPS_PT
                    _lowered = _ky1 > _my1 + FLOAT_EQ_EPS_PT
                    _smaller = (_ksize > 0 and _msize > 0
                                and _ksize + FLOAT_EQ_EPS_PT < _msize)
                    _sub = (_ky0 >= _my0 + script_displace_tol(_kh)
                            and (_lowered or _smaller))
                    _sup = (_ky1 <= _my1 - script_displace_tol(_kh)
                            and (_raised or _smaller))
                    if not (_sub or _sup):
                        continue  # same baseline, uncorroborated: body ink
                    return _m
                return -1

            for _j, _t in enumerate(toks):
                if _j in consumed or not _t["text"].strip():
                    continue
                if _t.get("marker"):
                    continue
                if _pgroup.get(_j) is not None:
                    # Locked group: admit whole or not at all, judged on
                    # the group's own bbox ('-2(8)' over '-10' stays one
                    # numerator). Members defer to their innermost opener;
                    # an opener inside an admitted outer group is covered.
                    if _pgroup.get(_j) != _j:
                        continue
                    if any(_a in _paren_close and _a <= _j <= _paren_close[_a]
                           for _a in _idx):
                        continue
                    _gb = _group_box(_j)
                    _gw = _gb[2] - _gb[0]
                    _gh = max(_gb[3] - _gb[1], 0.1)
                    if _gw <= 0:
                        continue
                    if (
                        min(_gb[2], _bx1) - max(_gb[0], _bx0)
                        < script_xoverlap_tol(min(_gw, _bw))
                    ):
                        continue
                    if _above:
                        if not (_gb[3] <= _by + token_align_tol(_gh)
                                and 0 <= _by - _gb[3] <= bar_side_gap(_gh)):
                            continue
                    elif not (_gb[1] >= _by - token_align_tol(_gh)
                             and 0 <= _gb[1] - _by <= bar_side_gap(_gh)):
                        continue
                    _idx.append(_j)
                    continue
                # Marked scripts ride a same-side base instead of joining
                # as halves ('2' rides its denominator 's'); with no
                # same-side base they join the side themselves ('m' is
                # the numerator). A verified bar's own evidence (tight
                # ink both sides, x-scoped) substitutes for body-ink
                # evidence — the bar never dissolves for role marks.
                # Deferred past unmarked ink so mates admit first.
                if _t.get("role", "none") in ("sub", "super"):
                    _marked.append(_j)
                    continue
                if small(_t):
                    _mb = _script_base_in_bar(_j)
                    if _mb >= 0:
                        _sb = toks[_j]["bbox"]
                        if (_sb[1] + _sb[3]) / 2.0 >= (toks[_mb]["bbox"][1]
                                                       + toks[_mb]["bbox"][3]) / 2.0:
                            subs.setdefault(_mb, []).append(_j)
                        else:
                            sups.setdefault(_mb, []).append(_j)
                        consumed.add(_j)
                        continue
                _tx = _t["text"].strip()
                if _tx in REL_STOP or _tx in ("/", ",", ";", ":", "(", ")"):
                    continue
                _tb = _t["bbox"]
                _tw = _tb[2] - _tb[0]
                _th2 = max(_tb[3] - _tb[1], 0.1)
                if _tw <= 0:
                    continue
                if min(_tb[2], _bx1) - max(_tb[0], _bx0) < script_xoverlap_tol(min(_tw, _bw)):
                    continue
                if not _tight_on_side(_tx, _tb, _th2):
                    continue
                _idx.append(_j)
            for _j in _marked:
                # Same-side base bond first: a marked script trailing an
                # admitted base rides it (subs/sups render on the side's
                # glyph); otherwise it joins the side as its own half.
                # Side membership is checked first: a numerator never
                # bonds into the denominator's side (or vice versa) no
                # matter how script-like it looks next to a mate there.
                _t = toks[_j]
                _tx = _t["text"].strip()
                if _tx in REL_STOP or _tx in ("/", ",", ";", ":", "(", ")"):
                    continue
                _tb = _t["bbox"]
                _tw = _tb[2] - _tb[0]
                _th2 = max(_tb[3] - _tb[1], 0.1)
                if _tw <= 0:
                    continue
                if min(_tb[2], _bx1) - max(_tb[0], _bx0) < script_xoverlap_tol(min(_tw, _bw)):
                    continue
                if not _tight_on_side(_tx, _tb, _th2):
                    continue
                _mbond = _same_side_base(_j, _idx)
                if _mbond >= 0:
                    _sb = _t["bbox"]
                    _tb2 = toks[_mbond]["bbox"]
                    if (_sb[1] + _sb[3]) / 2.0 >= (_tb2[1] + _tb2[3]) / 2.0:
                        subs.setdefault(_mbond, []).append(_j)
                    else:
                        sups.setdefault(_mbond, []).append(_j)
                    consumed.add(_j)
                    continue
                _idx.append(_j)
            return _idx

        _num = _bar_side(True)
        _den = _bar_side(False)
        if not _num or not _den:
            continue
        _ntext = "".join(_side_text(_j) for _j in _num)
        _dtext = "".join(_side_text(_j) for _j in _den)
        if len(_ntext) > LABEL_NEAR_MAX_LEN or len(_dtext) > LABEL_NEAR_MAX_LEN:
            continue
        if any(c in REL_STOP for c in _ntext + _dtext):
            continue  # terms only; relations stay literal outside
        _combo = _ntext + _dtext
        # U+2212 minus is operator ink (the extractor's preferred minus);
        # without it a side like 'v−v' reads as bare letters.
        if not re.search(r"[\d+\-−×÷*/^()]", _combo):
            # Tiny alpha stacks ('m'/'s' unit fractions): Unicode-aware —
            # physics ink arrives as math alphanumerics (U+1D400 block),
            # which ASCII [A-Za-z] cannot see.
            if not (len(_ntext) <= SLASH_HALF_MAX_LEN and len(_dtext) <= SLASH_HALF_MAX_LEN
                    and _combo and all(c.isalpha() for c in _combo)):
                continue
        _key = min(_num)
        if _key in fracs:
            continue
        _claim_side_run(_num + _den)
        fracs[_key] = {"num": sorted(_num), "den": sorted(_den)}

    # Pass 2: scripts attach to the nearest full-size base (scripts follow
    # their base; fraction parts group with their own side).
    group_of: dict = {}
    for key, fr in fracs.items():
        for j in fr["num"]:
            group_of[j] = (key, "num")
        for j in fr["den"]:
            group_of[j] = (key, "den")

    def script_small(t) -> bool:
        # Pass-0 marks proved relative displacement; honor them even when
        # the line median collapses onto script size (script-heavy rows
        # like united W equations, where size-ratio small() goes blind).
        # Only used for script attach/router decisions below — Pass 1,
        # walks, and literal fallback keep the size-based predicate.
        return small(t) or t.get("role", "none") in ("sub", "super")

    def base_of(k):
        best, best_score = None, None
        for m, t in enumerate(toks):
            if m == k:
                continue
            # Script-marked ink can still own a strictly smaller script
            # (numerator 'mv' rides above the row baseline, but owns its
            # own '2' above it). Size-ladder only; same-size or larger
            # scripts never stack.
            if script_small(t) and not (
                    float(t.get("size", 0)
                    or 0) > float(toks[k].get("size", 0)
                    or 0) + FLOAT_EQ_EPS_PT):  # float dust, never relative
                continue
            # Consumed ink can own only same-side scripts (numerator '2'
            # rides 'v' inside the frac); other consumed ink cannot.
            # Geometric checks below filter the rest.
            if m in consumed:
                _gm, _gk = group_of.get(m), group_of.get(k)
                if _gm is None:
                    continue
                if _gk is not None and _gm != _gk:
                    continue
            if not t["text"].strip():
                continue
            if t.get("marker") or toks[k].get("marker"):
                continue  # markers never own or ride as scripts
            # Direction: a script trails its base in x. A candidate
            # starting at/after the script's right edge is ink the
            # script precedes, never its base (p52 denominator f
            # bound the numerator-row minus standing right of it).
            # FLOAT_EQ_EPS_PT is the existing float-dust gate.
            if (t["bbox"][0] + FLOAT_EQ_EPS_PT
                    >= toks[k]["bbox"][2]):
                continue
            _mtx = t["text"].strip()
            if _mtx in ("(", ")"):
                # Only a group closer can own, and only a script sitting
                # right after ')' binding to the whole unit ('(OH)2').
                # Openers, stray parens never own.
                if _paren_open.get(m) is None:
                    continue
                if not (toks[k]["bbox"][0] >= t["bbox"][2] - base_back(height(t))
                        and toks[k]["bbox"][0] - t["bbox"][2] <= base_gap(height(t))):
                    continue
            elif _pgroup.get(m) != _pgroup.get(k):
                continue  # owner must live in the script's own group
            if t["text"].strip() in REL_STOP or t["text"].strip() in ("/", ",", ";", ":"):
                continue
            if (toks[k]["bbox"][0] > t["bbox"][2] + base_daylight(height(t))
                    or t["bbox"][0] > toks[k]["bbox"][2] + base_far(height(t))):
                continue
            ov = x_overlap(toks[k], t)
            if ov > 0:
                score = ov
            else:
                gap = toks[k]["bbox"][0] - t["bbox"][2]
                if gap < 0 or gap > base_far_gap(height(t)):
                    continue
                score = -MATH_SCORE_GAP_WEIGHT * gap
            if abs(center(toks[k]) - center(t)) > center_align(height(t)):
                continue
            # Superscript validation (mirrors the tree ladder): a
            # super-claim must rise above the base's top (sub-claim:
            # drop below its bottom) or be strictly smaller — else
            # the candidate is skipped, never bound. Side mirrors the
            # center rule below (strict center decides).
            try:
                _ksz = float(toks[k].get("size", 0) or 0.0)
                _msz = float(t.get("size", 0) or 0.0)
            except (TypeError, ValueError):
                _ksz = _msz = 0.0
            _csmaller = (_ksz > 0 and _msz > 0
                         and _ksz + FLOAT_EQ_EPS_PT < _msz)
            if center(toks[k]) > center(t):
                if not (toks[k]["bbox"][3] > t["bbox"][3] + FLOAT_EQ_EPS_PT
                        or _csmaller):
                    continue
            elif not (toks[k]["bbox"][1] < t["bbox"][1] - FLOAT_EQ_EPS_PT
                      or _csmaller):
                continue
            if best_score is None or score > best_score:
                best, best_score = m, score
        return best

    for i, s in enumerate(toks):
        if i in consumed or not script_small(s):
            continue
        if s.get("marker"):
            continue  # markers never ride as scripts
        if s["text"].strip() in ("(", ")"):
            continue  # parens never ride as scripts
        m = base_of(i)
        if m is None:
            continue
        # A closer base means the whole unit owns the script: store
        # under the opener, judge geometry off the ')' (group edge).
        mkey = _paren_open.get(m, m)
        mh = height(toks[m])
        if center(s) < center(toks[m]) - walk_center_strict(mh):
            side, store = "super", sups
        elif center(s) > center(toks[m]) + walk_center_strict(mh):
            side, store = "sub", subs
        else:
            continue
        # A subscript cluster ('o', ',', 'x' of v_o,x) reads as one
        # script unit: extend over contiguous same-side small spans
        # (blanks ride along). Stops at full-size ink, fraction-owned
        # spans, or daylight — all relative to the base height.
        run = [i]
        last = i
        for j in range(i + 1, len(toks)):
            if j in consumed:
                break
            t = toks[j]
            if not t["text"].strip():
                run.append(j)
                continue
            if t["text"].strip() in ("(", ")"):
                break  # cluster runs never cross paren ink
            if _pgroup.get(j) != _pgroup.get(mkey):
                break  # cluster runs never cross a group boundary
            if not script_small(t):
                break
            if group_of.get(j, (None,))[0] is not None:
                break
            if t["bbox"][0] - toks[last]["bbox"][2] > walk_den_edge(mh):
                break
            mc = center(toks[m])
            if side == "sub" and not (center(t) > mc + walk_center_strict(mh)):
                break
            if side == "super" and not (center(t) < mc - walk_center_strict(mh)):
                break
            run.append(j)
            last = j
        store.setdefault(mkey, []).extend(run)
        consumed.update(run)

    # Pass 3: '/' anchors from stacked joins ('8/6'). Script spans are
    # already consumed above, so numerator/denominator walks only ever
    # see full-size ink; anything else stays a literal '/'.
    for i, s in enumerate(toks):
        if s["text"] != "/" or i in consumed:
            continue
        num = walk_num(i)
        den = walk_den(i)
        if num and den:
            sc = center(s)
            if not all(center(toks[j]) < sc - walk_side_strict(height(s)) for j in num):
                continue
            if not all(center(toks[j]) > sc - walk_center_tol(height(s)) for j in den):
                continue
            _claim_side_run(num + den)
            fracs[i] = {"num": num, "den": den}
    for key, fr in fracs.items():
        for j in fr["num"]:
            group_of[j] = (key, "num")
        for j in fr["den"]:
            group_of[j] = (key, "den")

    # Box ledger: same ink extracted twice shares one exact box (a
    # vinculum arrives once as a drawn bar and again as '/' on the
    # denominator's own bbox). When a fraction claims a member, its
    # same-box '/' mates are that same ink — consume them so they never
    # emit as stray operators. Exact boxes only, never ratios: inline
    # slashes sit between operands (no box-mate), slash-anchored fracs
    # keep their key, and grouped ink stays governed by group logic.
    _box_ledger: dict = {}
    for _bi, _bt in enumerate(toks):
        try:
            _box_ledger.setdefault(
                tuple(float(v) for v in _bt["bbox"]), []).append(_bi)
        except (TypeError, ValueError):
            continue
    for _fr in fracs.values():
        for _m in _fr["num"] + _fr["den"]:
            try:
                _bkey = tuple(float(v) for v in toks[_m]["bbox"])
            except (TypeError, ValueError):
                continue
            for _o in _box_ledger.get(_bkey, ()):
                if _o in consumed or _o in fracs:
                    continue
                if _pgroup.get(_o) is not None:
                    continue
                if toks[_o]["text"].strip() == "/":
                    consumed.add(_o)

    # Pass 5: radical scope from drawn overbars ('√(GM/r)' whose bar
    # sits ABOVE the radicand, never between). For an unconsumed √
    # token with an overbar overhead, the radicand is √'s own tail
    # plus the maximal x-touching run after it — fraction units count
    # whole, relations/punct/markers/daylight end it. A bare '√'
    # without an overbar (inline '√2gh') keeps legacy literal form.
    rads: dict = {}  # anchor idx -> {"head": str, "run": [idx]}
    for i, s in enumerate(toks):
        if i in consumed or i in fracs or not s["text"].strip():
            continue
        if s.get("marker") or script_small(s):
            continue
        _st = s["text"].strip()
        if not _st.startswith("√"):
            continue
        _rest = _st[1:].strip()
        _sb = s["bbox"]
        _sh = max(_sb[3] - _sb[1], 0.1)
        _over = False
        for (_ox0, _oy, _ox1, _oth) in getattr(ln, "bars", []) or []:
            if not (_oy <= _sb[1] + radical_overbar_tol(_sh)
                and 0 <= _sb[1] - _oy <= radical_overbar_gap(_sh)):
                continue
            if min(_ox1, _sb[2] + radical_overbar_tol(_sh)) - max(_ox0, _sb[0]) <= 0:
                continue  # the bar must reach this √ run, not a stranger's
            _over = True
            break
        if not _over:
            continue
        _run: list = []
        _prev_x1 = _sb[2]
        for j in range(i + 1, len(toks)):
            if j in fracs:
                _ft = toks[j]
                _fx1 = _ft["bbox"][2]
                for _k in fracs[j]["num"] + fracs[j]["den"]:
                    _fx1 = max(_fx1, toks[_k]["bbox"][2])
                if _ft["bbox"][0] - _prev_x1 > radical_run_gap(_sh):
                    break
                if abs(center(_ft) - center(s)) > center_align(height(s)):
                    break
                _run.append(j)
                _prev_x1 = max(_fx1, _prev_x1)
                continue
            if j in consumed:
                break
            _t = toks[j]
            if not _t["text"].strip() or _t.get("marker"):
                break
            _tx = _t["text"].strip()
            # Locked groups join whole ('√(GM/r)' keeps its unit) or not
            # at all; stray parens end the radicand instead of leaking in.
            if _tx == "(" and j in _paren_close:
                _members = list(range(j, _paren_close[j] + 1))
                if any(mm in consumed for mm in _members):
                    break
                _run.append(j)
                _prev_x1 = max(_prev_x1, toks[_paren_close[j]]["bbox"][2])
                continue
            if _tx in REL_STOP or _tx in ("/", ",", ";", ":", "(", ")"):
                break
            if _t["bbox"][0] - _prev_x1 > radical_run_gap(_sh):
                break
            if abs(center(_t) - center(s)) > center_align(height(s)):
                break
            _run.append(j)
            _prev_x1 = _t["bbox"][2]
        if not _run and not _rest:
            continue
        _claim_side_run(_run)
        consumed.add(i)
        rads[i] = {"head": _rest, "run": list(_run)}

    def render_span(i):
        t = toks[i]["text"]
        tok = _latex_token(t)
        if i in subs:
            tok += "_{" + "".join(_latex_token(toks[j]["text"]) for j in subs[i]) + "}"
        if i in sups:
            tok += "^{" + "".join(_latex_token(toks[j]["text"]) for j in sups[i]) + "}"
        return tok

    def render_side(idxs, _self=None):
        """Render one frac side. _self is the anchor whose side this is:
        the anchor renders as its own glyph inside its own frac (stacked
        halves double as numerator), while a *different* anchor found
        here is a nested frac and renders whole.
        """
        out: list = []
        for j in sorted(idxs):
            if toks[j]["text"] == "/":
                continue
            if j in _paren_close and j in _top_openers:
                out.append(_render_group(j))
                continue
            if j in _paren_owned:
                # Member without its opener in this side: an inner frac
                # renders whole through the normal per-index path; any
                # other member renders as glyph + scripts, consumed or
                # not. That is safe because side members render nowhere
                # else: top-level and group iteration skip consumed ink,
                # and scripts never attach to consumed members, so no
                # double-render is possible. (Skipping consumed members
                # here is what produced empty \frac{}{}.)
                if j in fracs and j != _self:
                    r = _render_index(j)
                    if r is not None:
                        out.append(_wrap_cancel(*r))
                    continue
                t = _latex_token(toks[j]["text"])
                if j in subs:
                    t += "_{" + "".join(_latex_token(toks[k]["text"]) for k in subs[j]) + "}"
                if j in sups:
                    t += "^{" + "".join(_latex_token(toks[k]["text"]) for k in sups[j]) + "}"
                out.append(t)
                continue
            t = _latex_token(toks[j]["text"])
            if j in subs:
                t += "_{" + "".join(_latex_token(toks[k]["text"]) for k in subs[j]) + "}"
            if j in sups:
                t += "^{" + "".join(_latex_token(toks[k]["text"]) for k in sups[j]) + "}"
            out.append(t)
        return "".join(out)

    def _wrap_cancel(text: str, idxs: list[int]) -> str:
        """Wrap a rendered piece in \\cancel when any of its tokens was
        struck through. Pairs (t cancels t) are implied: every struck
        token renders cancelled, so twins visually cancel each other."""
        if text and any(toks[j].get("cancelled", False) for j in idxs
                        if 0 <= j < len(toks)):
            return "\\cancel{" + text + "}"
        return text

    def render_rad(rd):
        inner = _latex_token(rd["head"]) if rd["head"] else ""
        for j in sorted(rd["run"]):
            if j in fracs:
                fr = fracs[j]
                inner += ("\\frac{" + render_side(fr["num"], j)
                          + "}{" + render_side(fr["den"], j) + "}")
            else:
                inner += render_side([j])
        return "\\sqrt{" + inner + "}"

    parts: list[tuple[list[int], str]] = []
    _rad_owned: set = set()
    for _rd in rads.values():
        _rad_owned.update(_rd["run"])
    # Every member/closer renders through its opener's group, never
    # standalone; nested openers render through their outer group.
    # Only top-level (uncontained) openers emit groups standalone.
    _paren_owned: set = set()
    for _op, _cl in _paren_close.items():
        _paren_owned.add(_cl)
        _paren_owned.update(_paren_inner[_op])
    _paren_owned.update(_paren_close.keys())
    _top_openers: set = set(_paren_close)
    for _a in _paren_close:
        for _b in _paren_close:
            if _a != _b and _a in _paren_inner[_b]:
                _top_openers.discard(_a)

    def _emit(text: str, idxs: list[int]) -> None:
        if text:
            parts.append((list(idxs), text))

    def _render_index(k, _force=False):
        """Render one token index like the top-level loop below.

        Returns (text, idxs) or None when the index is claimed elsewhere.
        ``_force`` renders walk/radical-absorbed members inside their group
        (claimed whole, never double-rendered); script-consumed members
        still defer to their base's sub/superscript.
        """
        s = toks[k]
        if k in fracs:
            if k in _rad_owned:
                return None  # rendered inside its radical, not standalone
            fr = fracs[k]
            return ("\\frac{" + render_side(fr["num"], k) + "}{" + render_side(fr["den"], k) + "}",
                    [k] + list(fr["num"]) + list(fr["den"]))
        if k in rads:
            return (render_rad(rads[k]), list(rads[k]["run"]))
        if k in consumed and not (_force and k in _absorbed):
            return None
        if small(s):
            return (_latex_token(s["text"].strip()), [k])
        return (render_span(k), [k] + list(subs.get(k, [])) + list(sups.get(k, [])))

    def _render_group(op):
        """Render a locked paren group as one tight unit: '(' + inner + ')'.

        Inner indices render exactly like top level (fractions, scripts,
        nested groups, per-token cancellation); a trailing script bound to
        the closer rides the whole unit ('(OH)2' → '(OH)_{2}').
        """
        bits: list[str] = []
        inner = _paren_inner[op]
        kpos = 0
        while kpos < len(inner):
            k = inner[kpos]
            if k in _paren_close:
                bits.append(_render_group(k))
                kpos = inner.index(_paren_close[k]) + 1
                continue
            # Direct members always render here (nested members are
            # jumped over above); top-level/render_side skips keep them
            # from ever emitting twice.
            r = _render_index(k, True)
            if r is not None:
                bits.append(_wrap_cancel(*r))
            kpos += 1
        text = "(" + " ".join(b for b in bits if b) + ")"
        for _side, _store in (("_{", subs), ("^{", sups)):
            if op in _store:
                _idxs = list(_store[op])
                _inner_t = "".join(_latex_token(toks[_j]["text"]) for _j in _idxs)
                text += _side + _wrap_cancel(_inner_t, _idxs) + "}"
        return text

    for i, _s in enumerate(toks):
        if i in _top_openers and i not in consumed:
            _emit(_render_group(i), [])
            continue
        if i in _paren_owned:
            continue
        # _render_index is frac/rad-first internally, so consumed anchors
        # still emit while claimed members stay silent.
        r = _render_index(i)
        if r is not None:
            _emit(*r)
    latex = " ".join(
        _wrap_cancel(text, idxs) for idxs, text in parts if text
    ).strip()
    return latex


def _equation_node(layout: PageLayout, latex: str, bbox: tuple, group: str,
                   anchor: bool, order: int, column_no: int = 0, spans: object = (),
                   bars: object = ()) -> dict:
    # A bullet-marked line promoted to display math sheds its marker
    # (list chrome, not math): "o 𝑱= ..." renders as "𝑱= ...".
    cleaned = _BULLET_STRIP_RE.sub("", latex).strip() or latex
    members: list[dict] = []
    for sp in (spans or []):
        try:
            sb = getattr(sp, "bbox", (0, 0, 0, 0))
            x0, y0, x1, y1 = (float(v) for v in sb)
        except (TypeError, ValueError):
            continue
        if x1 <= x0 or y1 <= y0:
            continue
        role = str(getattr(sp, "script_role", "none") or "none")
        members.append({"text": str(getattr(sp, "text", "")),
                        "x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0,
                        "role": role if role != "none" else "base",
                        "size": float(getattr(sp, "size", 0.0) or 0.0)})
    bar_boxes: list[dict] = []
    for b in (bars or []):
        try:
            x0, y0, x1, y1 = (float(v) for v in b)
        except (TypeError, ValueError):
            continue
        if x1 > x0 and y1 > y0:
            bar_boxes.append({"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0})
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:equation:{order}"),
        "parent_id": None,
        "children": [],
        "content": {"type": "equation", "latex": cleaned, "is_block": True},
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(bbox),
        "style": None,
        "level": 0,
        "metadata": {**_base_meta(group, anchor, order, BlockKind.EQUATION_SET, ROLE_CONF_HIGH),
                     "member_boxes": members, "member_bars": bar_boxes},
    }
