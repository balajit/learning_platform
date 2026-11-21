"""Document pipeline emit — layout blocks → canonical node dicts (narrow bridge).

The unified model stays authoritative through RESOLVE+VERIFY. EMIT translates
the verified layout into the existing canonical node shape so STRUCTURE can
reuse the unit builder, book assembler, figure hydration, and the UI contract
unchanged (including ``metadata.block_group`` grouping). No information is
invented here: shards stay shards, labels stay labels, tables without provider
grids stay degraded rather than guessed.
"""

from __future__ import annotations

import re
import uuid

from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Detector,
    PageLayout,
)

from learning_platform.pipeline.document.markers import STRIP_RE as _BULLET_STRIP_RE


def _new_id() -> str:
    return str(uuid.uuid4())


def _block_group(block_index: int | str) -> str:
    import hashlib

    return "bg-" + hashlib.sha256(f"doc:{block_index}".encode()).hexdigest()[:8]


def emit_nodes(layout: PageLayout) -> list[dict]:
    """Translate one verified page layout to canonical node dicts."""
    nodes: list[dict] = []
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
                    # Grid lattice: tick lives inside/overlapping a TABLE bbox at same grid_col (p3), or in rail band when no TABLE (p4/p5)
                    for tcol in layout.columns:
                        for tb in tcol.blocks:
                            if tb.kind != BlockKind.TABLE or not tb.table_cells:
                                continue
                            fx0, fy0, fx1, fy1 = block.bbox
                            tx0, ty0, tx1, ty1 = tb.bbox
                            # grid cell vs table bbox
                            inside = fx0 >= tx0 - 2 and fx1 <= tx1 + 2 and fy0 >= ty0 - 2 and fy1 <= ty1 + 2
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
                                if bx0 - 2 <= fx0 <= bx1 + 2:
                                    # many small ticks share same x at band edge, plot is outside
                                    # check if there exists a larger figure outside band on same page
                                    has_outside = any(
                                        b.bbox[0] > bx1 + 2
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
                                if rx0 - 2 <= fx0 <= rx1 + 2:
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
                nodes.append(_lined_field_group_node(layout, block, group, True, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.BULLET_LIST:
                nodes.append(_list_node(layout, block, group, False, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.HEADING:
                nodes.append(_heading_node(layout, block, group, False, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.EQUATION_SET:
                for ln in block.lines:
                    latex = _equation_latex(ln).strip() or ln.text.strip()
                    nodes.append(_equation_node(layout, latex, ln.bbox, group, True, order, column_no=ci))
                    order += 1
            else:
                text = "\n".join(ln.text for ln in block.lines).strip()
                if text:
                    nodes.append(_paragraph_node(layout, block, group, False, order, text=text, column_no=ci))
                    order += 1
    _assign_layout_rows(layout.page_no, nodes)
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
    return nodes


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


def _assign_layout_rows(page_no: int, nodes: list[dict]) -> None:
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

    def _kind_of(i: int) -> str:
        return (nodes[i].get("content") or {}).get("type", "?")

    def peers(i: int, j: int) -> bool:
        r, s = rects[i], rects[j]
        y_ov = min(r[3], s[3]) - max(r[1], s[1])
        # A shared sliver of height is not a row (a 5pt graze paired a
        # full paragraph with a stray fragment and single-linkage dragged
        # the debris field in). Absolute floor + relative share.
        if y_ov < 8.0 or y_ov < 0.4 * min(r[3] - r[1], s[3] - s[1]):
            return False
        # A peer narrower than 15pt is a glyph/fragment, not a side-by-side
        # column (equation debris like '='/'F' shards share baselines and
        # would otherwise clique into 10-member rows).
        if min(r[2] - r[0], s[2] - s[0]) < 15.0:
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
        if x_ov <= 5.0:
            return True
        ti, tj = _kind_of(i), _kind_of(j)
        if ti == "equation" and tj in ("paragraph", "list", "caption"):
            return y_ov >= 0.4 * max(r[3] - r[1], s[3] - s[1])
        if tj == "equation" and ti in ("paragraph", "list", "caption"):
            return y_ov >= 0.4 * max(r[3] - r[1], s[3] - s[1])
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
            if min(_ar[2], r[2]) - max(_ar[0], r[0]) < 0.5 * narrow:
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
            if min(ar[2], r[2]) - max(ar[0], r[0]) < 0.5 * narrow:
                continue
            nh = r[3] - r[1]
            if nh <= 0:
                continue
            gap = ar[1] - r[3] if ni < ai else r[1] - ar[3]
            if not -0.2 * nh <= gap <= 1.5 * nh:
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


def _table_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    """Canonical table node from lattice cells (row-major cleaned text)."""
    cells = block.table_cells or []
    headers = [str(c or "") for c in (cells[0] if cells else [])]
    rows = []
    for line in cells[1:]:
        rows.append({"cells": [{"content": [{"text": str(c or "")}]} for c in line]})
    return {
        "id": _new_id(),
        "parent_id": None,
        "children": [],
        "content": {
            "type": "table",
            "headers": headers,
            "rows": rows,
            "column_count": block.table_cols or len(headers),
            "row_count": len(rows),
            "caption": block.caption,
            "metadata": {},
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


def _lined_field_group_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    """Distinct node for LinedFieldGroup via x-bands (no re lattice)."""
    mg = getattr(block, "lined_group", None) or getattr(block, "matrixed_group", None)
    if mg is not None:
        cells = getattr(mg, "cells", []) or []
        x_bands = getattr(mg, "x_bands", []) or []
        grid_rows = getattr(mg, "grid_rows", []) or []
        headers = [str(c or "") for c in (cells[0] if cells else [])]
        rows: list[dict] = []
        for line in cells[1:]:
            rows.append({"cells": [{"content": [{"text": str(c or "")}]} for c in line]})
        col_count = len(x_bands) or (len(headers) if headers else 0)
        row_count = len(rows)
    else:
        headers, rows, x_bands, grid_rows, col_count, row_count = [], [], [], [], 0, 0
    return {
        "id": _new_id(),
        "parent_id": None,
        "children": [],
        "content": {
            "type": "lined_field_group",
            "headers": headers,
            "rows": rows,
            "column_count": col_count or len(headers),
            "row_count": row_count,
            "x_bands": [list(b) for b in x_bands],
            "grid_rows": list(grid_rows),
            "metadata": {},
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
        "id": _new_id(),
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
        for s in _order_shards_after_base(list(ln.spans)):
            if not s.text:
                continue
            style = _span_style(s)
            _math = _span_is_math(s) or _span_has_math_ink(s)
            if not _math and _line_math and "/" in (s.text or ""):
                # Inline slash fraction in a math-bearing sentence
                # ('5Mg/6', '1/sin'): same ink the display passes never
                # see. Flagged for KaTeX routing; prose lines without math
                # ink elsewhere never qualify (dates, and/or stay text).
                _parts = (s.text or "").strip().split()
                if any(_slash.match(p) for p in _parts if "/" in p):
                    _math = True
            md = {"math": True} if _math else {}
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
                if ab[0] >= bb[2] - 0.5:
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
        if abs(float(getattr(span, "baseline_shift", 0.0) or 0.0)) > 0.05:
            return True
    except Exception:
        pass
    return False


def _paragraph_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, text: str | None = None, column_no: int = 0) -> dict:
    body = text if text is not None else "\n".join(ln.text for ln in block.lines).strip()
    runs = _block_runs(block, sep="\n")
    if not body.strip() and not any(str(r.get("text", "")).strip() for r in runs):
        body = ""
    return {
        "id": _new_id(),
        "parent_id": None,
        "children": [],
        "content": {"type": "paragraph", "text": {"runs": runs}},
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


def _list_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    # Level derived from x (not glyph) — rank of distinct x0s in this block, so 1. x162→0, • x184→1, o x198→2, numbered stays numbered.
    markers = [ln for ln in block.lines if ln.bullet != "none"]
    uniq_x = sorted({round(float(ln.bbox[0]),1) for ln in markers})
    x_to_lvl = {x:i for i,x in enumerate(uniq_x)}
    items: list[dict] = []
    for ln in block.lines:
        runs = _line_runs(ln)
        full = "".join(str(r.get("text", "")) for r in runs)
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
                continue
        # Derived level from x rank — 1. x162→0, • x184→1, o x198→2
        try:
            lvl = x_to_lvl.get(round(float(ln.bbox[0]),1), 1 if ln.bullet == "sub" else 0)
        except Exception:
            lvl = 1 if ln.bullet == "sub" else 0
        items.append({"text": {"runs": runs}, "checked": None,
                      "metadata": {"level": lvl}})
    style = "bullet"  # markers stay in text; level via x, not style
    return {
        "id": _new_id(),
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
        "id": _new_id(),
        "parent_id": None,
        "children": [],
        "content": {"type": "heading", "level": 2, "text": {"runs": runs}, "number": ""},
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
    if text == "\u20d7" or text.endswith("\u20d7"):
        base = text[:-1] if text.endswith("\u20d7") else ""
        inner = _latex_token(base) if base else ""
        return "\\vec{" + inner + "}" if inner else ""
    if text == "\u2212" or text in ("\u2013", "\u2014", "\u2012"):
        return "-"
    return text.translate(_LATEX_ESC)


def _equation_latex(ln) -> str:
    """Build KaTeX from an assembled equation line's span geometry.

    Grouped shards already read left-to-right; this pass recovers the
    vertical structure extraction flattened. Ligature splits ('t' +
    'an') rejoin first; then stacked small pairs and '/'-joined halves
    become \\frac{}{}, small raised spans become ^{}, small lowered spans
    become _{}, and folded vector arrows become \\vec{}. Everything else
    emits literally (joined with spaces — KaTeX ignores them). Unknown
    shapes degrade to literal text, never to invalid LaTeX (the UI
    renders with throwOnError).
    """
    toks: list = []
    for s in ln.spans:
        t = s.text.strip()
        if not t:
            continue
        toks.append({"text": t, "bbox": s.bbox, "size": s.size or 0.0,
                     "role": getattr(s, "script_role", "none"),
                     "font": str(getattr(s, "font", "") or ""),
                     "grow": int(getattr(s, "grid_row", getattr(ln, "grid_row", -1))),
                     "gcol": int(getattr(s, "grid_col", getattr(ln, "grid_col", -1))),
                     "marker": bool(getattr(s, "is_marker", False))})
    if not toks:
        return ""
    # Zero/letter disambiguation (font role + math neighborhood, never
    # content): a lone text-font 'o'/'O' inside a math-font/script-bearing
    # line, adjacent to relation/digit/paren ink, is a mis-mapped zero.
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
                _neigh = ""
                if _i > 0:
                    _neigh += toks[_i - 1].get("text", "")
                if _i + 1 < len(toks):
                    _neigh += toks[_i + 1].get("text", "")
                if re.search(r"[=0-9()\[\]<>≤≥≠≈∝+\-×÷*/]", _neigh):
                    _tk["text"] = "0"
    except Exception:
        pass
    # Relation split: a relation glued inside one native span ('K=')
    # defeats whole-token guards downstream (REL_STOP membership, the
    # base-owner veto). Relations are never inside a math token, so cut
    # them into own tokens with char-count-proportional x-slices of the
    # span bbox. Relative to the span itself; operators stay attached.
    _rel_split: list = []
    for tk in toks:
        parts = [m.group(0) for m in re.finditer(
            r"[=≠≤≥≈∝→<>]|[^\s=≠≤≥≈∝→<>]+", tk["text"])]
        if len(parts) <= 1:
            _rel_split.append(tk)
            continue
        bx0, by0, bx1, by1 = (float(v) for v in tk["bbox"])
        total = sum(len(p) for p in parts) or 1
        x = bx0
        for p in parts:
            w = (bx1 - bx0) * len(p) / total
            _rel_split.append({"text": p, "bbox": (x, by0, x + w, by1),
                               "size": tk["size"], "role": tk["role"],
                               "font": tk.get("font", ""),
                               "grow": tk.get("grow", -1), "gcol": tk.get("gcol", -1),
                               "marker": tk.get("marker", False)})
            x += w
    toks = _rel_split
    if not toks:
        return ""
    # Ligature repair: rejoin same-size, same-baseline ASCII runs that
    # extraction shattered ('t' + 'an' → 'tan'). Script/glyph boundaries
    # (size, baseline, non-ASCII) never merge.
    merged: list = []
    for tk in toks:
        if (merged and re.fullmatch(r"[A-Za-z0-9.]+", tk["text"])
                and re.fullmatch(r"[A-Za-z0-9.]+", merged[-1]["text"])
                and abs(tk["size"] - merged[-1]["size"]) <= 0.05 * max(tk["size"], 1.0)
                and abs(tk["bbox"][1] - merged[-1]["bbox"][1]) <= 1.0
                and abs(tk["bbox"][3] - merged[-1]["bbox"][3]) <= 1.0
                and -1.0 <= tk["bbox"][0] - merged[-1]["bbox"][2] <= 1.0):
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
    sizes = sorted(t["size"] for t in toks if t["size"] > 0)
    ref = sizes[len(sizes) // 2] if sizes else 0.0
    if ref <= 0:
        return " ".join(t["text"] for t in toks)

    def small(t) -> bool:
        return 0 < t["size"] <= 0.8 * ref

    def center(t) -> float:
        return (t["bbox"][1] + t["bbox"][3]) / 2.0

    def height(t) -> float:
        return max(t["bbox"][3] - t["bbox"][1], 0.1)

    def x_overlap(a, b) -> float:
        return min(a["bbox"][2], b["bbox"][2]) - max(a["bbox"][0], b["bbox"][0])

    consumed: set = set()
    fracs: dict = {}  # anchor idx -> {"num": [idx], "den": [idx]}
    REL_STOP = {"=", "→", "<", ">", "≤", "≥", "→"}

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
            if t["bbox"][2] < px0 - 2.0:
                return False  # daylight: not attached
            if t["bbox"][0] > px0:
                continue
            if min(py1, t["bbox"][3]) - max(py0, t["bbox"][1]) <= -1.0:
                continue  # no vertical relation
            if t["size"] < gh:
                continue  # not full-size next to the pair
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
            narrow = min(s["bbox"][2] - s["bbox"][0], t["bbox"][2] - t["bbox"][0])
            if narrow <= 0:
                continue
            if min(s["bbox"][2], t["bbox"][2]) - max(s["bbox"][0], t["bbox"][0]) < 0.5 * narrow:
                continue
            tall = max(s["bbox"][3] - s["bbox"][1], t["bbox"][3] - t["bbox"][1])
            if t["bbox"][1] - s["bbox"][3] > 1.0 * tall:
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
        if s.get("role", "none") != "none" or not small(s):
            continue
        for j, t in enumerate(toks):
            if j in consumed or j == i or not t["text"].strip():
                continue
            if t.get("marker"):
                continue
            if t.get("role", "none") != "none" or not small(t):
                continue
            if center(s) >= center(t):
                continue  # s must ride above t
            narrow = min(s["bbox"][2] - s["bbox"][0],
                         t["bbox"][2] - t["bbox"][0])
            if narrow <= 0:
                continue
            if (min(s["bbox"][2], t["bbox"][2])
                    - max(s["bbox"][0], t["bbox"][0]) < 0.5 * narrow):
                continue
            tall = max(s["bbox"][3] - s["bbox"][1],
                       t["bbox"][3] - t["bbox"][1])
            gap = t["bbox"][1] - s["bbox"][3]
            if not -0.5 * tall <= gap <= 1.0 * tall:
                continue
            if pair_has_base_owner(i, j):
                continue  # script cluster on its base, not a fraction
            consumed.add(i)
            consumed.add(j)
            fracs[i] = {"num": [i], "den": [j]}
            break

    def walk_num(i):
        run: list = []
        edge = toks[i]["bbox"][0]
        j = i - 1
        while j >= 0:
            if j in consumed:
                if toks[j]["bbox"][2] < edge - 10.0:
                    break
                j -= 1
                continue
            t = toks[j]
            if t.get("marker"):
                break  # markers never enter slash fractions
            if not t["text"].strip() or center(t) > center(toks[i]) + 2.0:
                break
            if t["bbox"][2] < edge - 10.0:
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
                if toks[j]["bbox"][0] - edge > 12.0:
                    break
                j += 1
                continue
            t = toks[j]
            if t.get("marker"):
                break  # markers never enter slash fractions
            if not t["text"].strip() or center(t) < center(toks[i]) - 0.15 * height(toks[i]):
                if center(t) < center(toks[i]) - 2.0:
                    break
            if t["bbox"][0] - edge > 12.0:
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
        if s.get("marker"):
            continue
        for j in range(len(toks)):
            if j in consumed or i == j or not small(toks[j]):
                continue
            if toks[j].get("marker"):
                continue
            a, b = toks[i], toks[j]
            if not (b["bbox"][1] >= a["bbox"][3] - 1.0):
                continue
            if b["bbox"][1] - a["bbox"][3] > 4.0:
                continue
            if min(a["bbox"][3], b["bbox"][3]) - max(a["bbox"][1], b["bbox"][1]) > 0.3 * min(height(a), height(b)):
                continue
            if x_overlap(a, b) < 0.5 * min(a["bbox"][2] - a["bbox"][0], b["bbox"][2] - b["bbox"][0]):
                continue
            ca = (a["bbox"][0] + a["bbox"][2]) / 2.0
            cb = (b["bbox"][0] + b["bbox"][2]) / 2.0
            if abs(ca - cb) > 3.0:
                continue
            # A superscript directly above a subscript of the same base
            # ('v²' over 'v_o') is script geometry, not a fraction: if a
            # full-size span sits vertically between them at the same x,
            # it owns both — leave them for script attachment.
            mid_lo, mid_hi = sorted([center(a), center(b)])
            blocked = False
            for m, t in enumerate(toks):
                if m == i or m == j or m in consumed or small(t):
                    continue
                if center(t) > mid_lo and center(t) < mid_hi and x_overlap(t, a) > -2.0 and x_overlap(t, b) > -2.0:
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

        def _bar_side(_above: bool) -> list:
            _idx: list = []
            for _j, _t in enumerate(toks):
                if _j in consumed or not _t["text"].strip():
                    continue
                if _t.get("marker"):
                    continue
                # Marked scripts attach to their base in Pass 2 — they ride
                # inside the frac side, never as halves themselves.
                if _t.get("role", "none") in ("sub", "super"):
                    continue
                _tx = _t["text"].strip()
                if _tx in REL_STOP or _tx in ("/", ",", ";", ":"):
                    continue
                _tb = _t["bbox"]
                _tw = _tb[2] - _tb[0]
                _th2 = max(_tb[3] - _tb[1], 0.1)
                if _tw <= 0:
                    continue
                if min(_tb[2], _bx1) - max(_tb[0], _bx0) < 0.5 * min(_tw, _bw):
                    continue
                if _above:
                    if not (_tb[3] <= _by + 1.0 and 0 <= _by - _tb[3] <= 0.6 * _th2):
                        continue
                elif not (_tb[1] >= _by - 1.0 and 0 <= _tb[1] - _by <= 0.6 * _th2):
                    continue
                _idx.append(_j)
            return _idx

        _num = _bar_side(True)
        _den = _bar_side(False)
        if not _num or not _den:
            continue
        _ntext = "".join(toks[_j]["text"] for _j in _num)
        _dtext = "".join(toks[_j]["text"] for _j in _den)
        if len(_ntext) > 25 or len(_dtext) > 25:
            continue
        if any(c in REL_STOP for c in _ntext + _dtext):
            continue  # terms only; relations stay literal outside
        _combo = _ntext + _dtext
        if not re.search(r"[\d+\-×÷*/^()]", _combo):
            # Tiny alpha stacks ('m'/'s' unit fractions): Unicode-aware —
            # physics ink arrives as math alphanumerics (U+1D400 block),
            # which ASCII [A-Za-z] cannot see.
            if not (len(_ntext) <= 3 and len(_dtext) <= 3
                    and _combo and all(c.isalpha() for c in _combo)):
                continue
        _key = min(_num)
        if _key in fracs:
            continue
        for _j in _num + _den:
            consumed.add(_j)
        fracs[_key] = {"num": sorted(_num), "den": sorted(_den)}

    # Pass 2: scripts attach to the nearest full-size base (scripts follow
    # their base; fraction parts group with their own side).
    group_of: dict = {}
    for key, fr in fracs.items():
        for j in fr["num"]:
            group_of[j] = (key, "num")
        for j in fr["den"]:
            group_of[j] = (key, "den")
    subs: dict = {}
    sups: dict = {}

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
                    float(t.get("size", 0) or 0) > float(toks[k].get("size", 0) or 0) + 0.05):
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
            if t["text"].strip() in REL_STOP or t["text"].strip() in ("/", ",", ";", ":"):
                continue
            if toks[k]["bbox"][0] > t["bbox"][2] + 8.0 or t["bbox"][0] > toks[k]["bbox"][2] + 2.0:
                continue
            ov = x_overlap(toks[k], t)
            if ov > 0:
                score = ov
            else:
                gap = toks[k]["bbox"][0] - t["bbox"][2]
                if gap < 0 or gap > 4.0:
                    continue
                score = -0.001 * gap
            if abs(center(toks[k]) - center(t)) > 0.8 * height(t):
                continue
            if best_score is None or score > best_score:
                best, best_score = m, score
        return best

    for i, s in enumerate(toks):
        if i in consumed or not script_small(s):
            continue
        if s.get("marker"):
            continue  # markers never ride as scripts
        m = base_of(i)
        if m is None:
            continue
        mh = height(toks[m])
        if center(s) < center(toks[m]) - 0.15 * mh:
            side, store = "super", sups
        elif center(s) > center(toks[m]) + 0.15 * mh:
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
            if not script_small(t):
                break
            if group_of.get(j, (None,))[0] is not None:
                break
            if t["bbox"][0] - toks[last]["bbox"][2] > 1.0 * mh:
                break
            mc = center(toks[m])
            if side == "sub" and not (center(t) > mc + 0.15 * mh):
                break
            if side == "super" and not (center(t) < mc - 0.15 * mh):
                break
            run.append(j)
            last = j
        store.setdefault(m, []).extend(run)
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
            if not all(center(toks[j]) < sc - 0.5 for j in num):
                continue
            if not all(center(toks[j]) > sc - 2.0 for j in den):
                continue
            for j in num + den:
                consumed.add(j)
            fracs[i] = {"num": num, "den": den}
    for key, fr in fracs.items():
        for j in fr["num"]:
            group_of[j] = (key, "num")
        for j in fr["den"]:
            group_of[j] = (key, "den")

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
            if not (_oy <= _sb[1] + 1.0 and 0 <= _sb[1] - _oy <= 1.5 * _sh):
                continue
            if min(_ox1, _sb[2] + 1.0) - max(_ox0, _sb[0]) <= 0:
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
                if _ft["bbox"][0] - _prev_x1 > 4.0:
                    break
                if abs(center(_ft) - center(s)) > 0.8 * height(s):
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
            if _tx in REL_STOP or _tx in ("/", ",", ";", ":"):
                break
            if _t["bbox"][0] - _prev_x1 > 4.0:
                break
            if abs(center(_t) - center(s)) > 0.8 * height(s):
                break
            _run.append(j)
            _prev_x1 = _t["bbox"][2]
        if not _run and not _rest:
            continue
        for _j in _run:
            consumed.add(_j)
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

    def render_side(idxs):
        out: list = []
        for j in sorted(idxs):
            if toks[j]["text"] == "/":
                continue
            t = _latex_token(toks[j]["text"])
            if j in subs:
                t += "_{" + "".join(_latex_token(toks[k]["text"]) for k in subs[j]) + "}"
            if j in sups:
                t += "^{" + "".join(_latex_token(toks[k]["text"]) for k in sups[j]) + "}"
            out.append(t)
        return "".join(out)

    def render_rad(rd):
        inner = _latex_token(rd["head"]) if rd["head"] else ""
        for j in sorted(rd["run"]):
            if j in fracs:
                fr = fracs[j]
                inner += "\\frac{" + render_side(fr["num"]) + "}{" + render_side(fr["den"]) + "}"
            else:
                inner += render_side([j])
        return "\\sqrt{" + inner + "}"

    parts: list = []
    _rad_owned: set = set()
    for _rd in rads.values():
        _rad_owned.update(_rd["run"])
    for i, s in enumerate(toks):
        if i in fracs:
            if i in _rad_owned:
                continue  # rendered inside its radical, not standalone
            parts.append("\\frac{" + render_side(fracs[i]["num"]) + "}{" + render_side(fracs[i]["den"]) + "}")
            continue
        if i in rads:
            parts.append(render_rad(rads[i]))
            continue
        if i in consumed:
            continue
        if small(s):
            parts.append(_latex_token(s["text"].strip()))
            continue
        parts.append(render_span(i))
    return " ".join(p for p in parts if p).strip()


def _equation_node(layout: PageLayout, latex: str, bbox: tuple, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    # A bullet-marked line promoted to display math sheds its marker
    # (list chrome, not math): "o 𝑱= ..." renders as "𝑱= ...".
    cleaned = _BULLET_STRIP_RE.sub("", latex).strip() or latex
    return {
        "id": _new_id(),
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
        "metadata": _base_meta(group, anchor, order, BlockKind.EQUATION_SET, 0.8),
    }
