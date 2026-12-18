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
import re
import uuid
from dataclasses import replace

from learning_platform.pipeline.document import math_helper as _math_helper
from learning_platform.pipeline.document.chemistry_profile import (
    formula_semantic_evidence,
    parse_formula,
    parse_reaction,
    reaction_semantic_evidence,
    validate_reaction,
)
from learning_platform.pipeline.document.inferred_grid import (
    slot_index as _slot_index,
)
from learning_platform.pipeline.document.markers import (
    STRIP_RE as _BULLET_STRIP_RE,
)
from learning_platform.pipeline.document.markers import (
    has_equation_mark,
    is_display_math_line,
)
from learning_platform.pipeline.document.math_reconstruction import (
    reconstruct_equation,
)
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Detector,
    PageLayout,
)
from learning_platform.pipeline.document.problem_graph import (
    ProblemStep,
    build_problem_solution,
    problem_boundary_marker,
    source_backed_problem_groups,
)
from learning_platform.pipeline.document.profile import (
    DEGENERATE_MED_H_PT,
    ROLE_CONF_HIGH,
    arrow_gap_floor,
    arrow_row_gap,
    art_row_overlap,
    figure_band_tol,
    figure_pad,
    merge_overlap,
    peer_floor,
    peer_min_w,
    peer_share,
    peer_x_tol,
    script_shift_tol,
    span_order_tol,
    workspace_gap,
)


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


def emit_nodes(layout: PageLayout) -> list[dict]:
    """Translate one verified page layout to canonical node dicts.

    Single renderer: the PEMDAS tree assembles every equation line.
    """
    nodes: list[dict] = []
    layout.tree_misses = []
    if layout.math_depth_limit is not None:
        for _block in layout.blocks_in_order():
            for _line in _block.lines:
                if _line.math_depth_limit is None:
                    _line.math_depth_limit = layout.math_depth_limit
    order = 0
    for ci, col in enumerate(layout.columns):
        for bi, block in enumerate(col.blocks):
            # Group seed includes the column: bare bi collides across
            # columns (two col-0/bi-0 blocks would card together).
            group = _block_group(f"{ci}:{bi}")
            if block.kind == BlockKind.FIGURE:
                # Keep plot figures even with empty caption/labels; drop tick
                # figures that are part of a TABLE lattice via grid (ticks
                # already in TABLE for LLM) — no pt math for non-math.
                if (
                    not block.caption or str(block.caption).strip() in ("", "-", "--")
                ) and not block.labels:
                    is_tick = False
                    _ftol = figure_band_tol(layout.grid_med_h or DEGENERATE_MED_H_PT)
                    # Grid lattice: tick lives inside/overlapping a TABLE bbox
                    # at the same grid_col (p3), or in a rail band when no
                    # TABLE exists (p4/p5).
                    for tcol in layout.columns:
                        for tb in tcol.blocks:
                            if tb.kind != BlockKind.TABLE or not tb.table_cells:
                                continue
                            fx0, fy0, fx1, fy1 = block.bbox
                            tx0, ty0, tx1, ty1 = tb.bbox
                            # grid cell vs table bbox
                            inside = (
                                fx0 >= tx0 - _ftol
                                and fx1 <= tx1 + _ftol
                                and fy0 >= ty0 - _ftol
                                and fy1 <= ty1 + _ftol
                            )
                            overlap = not (fx1 < tx0 or fx0 > tx1 or fy1 < ty0 or fy0 > ty1)
                            # tick at TABLE's grid_col (left edge) — grid, not w<0.1
                            if (inside or overlap) and block.grid_col == tb.grid_col:
                                is_tick = True
                                break
                        if is_tick:
                            break
                    # Fallback for pages with no TABLE: body band via census (grid), not area — ticks inside body band edge, plot outside.
                    # Connected artwork and raster images are never ticks:
                    # only solitary strokes get the band-fallback verdict.
                    _connected_art = (
                        bool(getattr(block, "art_image", False))
                        or getattr(block, "art_strokes", 0) >= 2
                    )
                    if not is_tick and not _connected_art:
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
                                        for c in layout.columns
                                        for b in c.blocks
                                        if b.kind == BlockKind.FIGURE and b.bbox[2] > b.bbox[0]
                                    )
                                    if has_outside:
                                        is_tick = True
                        except Exception:
                            pass
                    if not is_tick and not _connected_art:
                        try:
                            roles = (layout.census.band_roles if layout.census else []) or []
                            bands = (layout.census.column_bands if layout.census else []) or []
                            for i, r in enumerate(roles):
                                if r != "rail":
                                    continue
                                rx0, rx1 = bands[i] if i < len(bands) else (0, 0)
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
                    table_nodes = _table_nodes(
                        layout,
                        block,
                        group,
                        True,
                        order,
                        column_no=ci,
                    )
                    nodes.extend(table_nodes)
                    order += len(table_nodes)
                else:
                    # No grid (legacy art table): keep art + lines visible.
                    nodes.append(_figure_node(layout, block, group, True, order, column_no=ci))
                    order += 1
                    if block.lines:
                        nodes.append(
                            _paragraph_node(layout, block, group, False, order, column_no=ci)
                        )
                        order += 1
            elif block.kind in (
                BlockKind.LINED_FIELD_GROUP,
                getattr(BlockKind, "MATRIXED_GROUP", "matrixed-group"),
            ):
                if block.matrixed_group is not None and block.matrixed_group.n_rows < 2:
                    nodes.append(_paragraph_node(layout, block, group, False, order, column_no=ci))
                else:
                    nodes.append(
                        _lined_field_group_node(
                            layout,
                            block,
                            group,
                            True,
                            order,
                            column_no=ci,
                            misses=layout.tree_misses,
                        )
                    )
                order += 1
            elif block.kind == BlockKind.BULLET_LIST:
                nodes.append(_list_node(layout, block, group, False, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.HEADING:
                _pairs = [_split_line_for_emit(ln) for ln in block.lines]
                if (
                    block.lines
                    and all(getattr(ln, "math_track", False) for ln in block.lines)
                    and all(
                        is_display_math_line(
                            list(getattr(_w, "spans", None) or []), getattr(_w, "bars", ())
                        )
                        for _, _w in _pairs
                    )
                ):
                    # Math track + display shape on the math remainder:
                    # run typing first (prose head splits off), the display
                    # gate judges the remainder — never the glued whole.
                    # Equation-mark law inside: a remainder with no relation
                    # and no vinculum is running math — the split never
                    # happens and the line emits whole as a paragraph.
                    for _ln, (_head, _w) in zip(block.lines, _pairs):
                        if has_equation_mark(
                            list(getattr(_w, "spans", None) or []), getattr(_w, "bars", ())
                        ):
                            _latex = (
                                _equation_latex(_w, layout.tree_misses).strip() or _w.text.strip()
                            )
                            if _head is not None:
                                order = _emit_merged_paragraph(
                                    _head,
                                    _w,
                                    _latex,
                                    _ln,
                                    layout,
                                    group,
                                    order,
                                    nodes,
                                    column_no=ci,
                                )
                            else:
                                nodes.append(
                                    _equation_node(
                                        layout,
                                        _latex,
                                        _w.bbox,
                                        group,
                                        True,
                                        order,
                                        column_no=ci,
                                        spans=getattr(_w, "spans", ()),
                                        bars=getattr(_w, "bars", ()),
                                        math_metadata=_math_reconstruction_metadata(_w),
                                    )
                                )
                                order += 1
                        else:
                            order = _emit_whole_line_paragraph(
                                _ln, layout, group, order, nodes, column_no=ci
                            )
                else:
                    nodes.append(_heading_node(layout, block, group, False, order, column_no=ci))
                    order += 1
            elif block.kind == BlockKind.EQUATION_SET:
                for ln in block.lines:
                    _head, _w = _split_line_for_emit(ln)
                    if not has_equation_mark(
                        list(getattr(_w, "spans", None) or []), getattr(_w, "bars", ())
                    ):
                        # Unidentified math rides with the text: no split,
                        # one paragraph node for the whole line.
                        order = _emit_whole_line_paragraph(
                            ln, layout, group, order, nodes, column_no=ci
                        )
                        continue
                    _latex = _equation_latex(_w, layout.tree_misses).strip() or _w.text.strip()
                    if _head is not None:
                        # Run typing: prose head + identified math merge
                        # into one paragraph (latex rides inline, never
                        # a sibling equation node).
                        order = _emit_merged_paragraph(
                            _head, _w, _latex, ln, layout, group, order, nodes, column_no=ci
                        )
                        continue
                    nodes.append(
                        _equation_node(
                            layout,
                            _latex,
                            _w.bbox,
                            group,
                            True,
                            order,
                            column_no=ci,
                            spans=getattr(_w, "spans", ()),
                            bars=getattr(_w, "bars", ()),
                            math_metadata=_math_reconstruction_metadata(_w),
                        )
                    )
                    order += 1
            else:
                # Math track, gated by the display-line classifier on the math
                # remainder: run typing first, then every remainder
                # math-tracked AND display-math routes per-line through
                # the equation renderer. The bare all-lines test overreached
                # (p1393: 9 'where…'-sentences became KaTeX English); the
                # classifier keeps prose-with-inline-math in prose while
                # real display lines ('L = …', fraction rows) route out.
                _pairs = [_split_line_for_emit(ln) for ln in block.lines]
                if (
                    block.lines
                    and all(getattr(ln, "math_track", False) for ln in block.lines)
                    and all(
                        is_display_math_line(
                            list(getattr(_w, "spans", None) or []), getattr(_w, "bars", ())
                        )
                        for _, _w in _pairs
                    )
                    and any(
                        has_equation_mark(
                            list(getattr(_w, "spans", None) or []), getattr(_w, "bars", ())
                        )
                        for _, _w in _pairs
                    )
                ):
                    for _ln, (_head, _w) in zip(block.lines, _pairs):
                        if has_equation_mark(
                            list(getattr(_w, "spans", None) or []), getattr(_w, "bars", ())
                        ):
                            _latex = (
                                _equation_latex(_w, layout.tree_misses).strip() or _w.text.strip()
                            )
                            if _head is not None:
                                order = _emit_merged_paragraph(
                                    _head,
                                    _w,
                                    _latex,
                                    _ln,
                                    layout,
                                    group,
                                    order,
                                    nodes,
                                    column_no=ci,
                                )
                            else:
                                nodes.append(
                                    _equation_node(
                                        layout,
                                        _latex,
                                        _w.bbox,
                                        group,
                                        True,
                                        order,
                                        column_no=ci,
                                        spans=getattr(_w, "spans", ()),
                                        bars=getattr(_w, "bars", ()),
                                        math_metadata=_math_reconstruction_metadata(_w),
                                    )
                                )
                                order += 1
                        else:
                            order = _emit_whole_line_paragraph(
                                _ln, layout, group, order, nodes, column_no=ci
                            )
                    continue
                text = "\n".join(ln.text for ln in block.lines).strip()
                if text:
                    explicit_markers = [
                        line
                        for line in block.lines
                        if problem_boundary_marker(
                            {
                                "content": {"type": "paragraph", "text": line.text},
                            }
                        )
                        is not None
                    ]
                    if len(explicit_markers) > 1:
                        # A single source block may contain multiple explicit
                        # example labels. Split only at those source-backed
                        # labels; never split ordinary prose heuristically.
                        for line in block.lines:
                            single = block.model_copy(
                                update={
                                    "lines": [line],
                                    "bbox": line.bbox,
                                }
                            )
                            nodes.append(
                                _paragraph_node(
                                    layout,
                                    single,
                                    group,
                                    False,
                                    order,
                                    text=line.text,
                                    column_no=ci,
                                )
                            )
                            order += 1
                    else:
                        nodes.append(
                            _paragraph_node(
                                layout,
                                block,
                                group,
                                False,
                                order,
                                text=text,
                                column_no=ci,
                            )
                        )
                        order += 1
    _assign_layout_rows(layout.page_no, nodes, layout.grid_med_h or DEGENERATE_MED_H_PT)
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
    block_provenance = {
        _block_group(f"{ci}:{bi}"): _block_provenance(block)
        for ci, column in enumerate(layout.columns)
        for bi, block in enumerate(column.blocks)
    }
    for i, n in enumerate(nodes):
        n["seq"] = i
        _attach_extraction_provenance(
            n, block_provenance.get(n.get("metadata", {}).get("block_group"))
        )
    _attach_problem_solution_metadata(nodes)
    return nodes


def _attach_problem_solution_metadata(nodes: list[dict]) -> None:
    """Attach graphs only to explicit source-backed worked-problem groups."""
    for boundary_id, group_nodes in source_backed_problem_groups(nodes):
        steps: list[ProblemStep] = []
        for index, node in enumerate(group_nodes):
            content = node.get("content", {})
            metadata = node.get("metadata", {})
            references = tuple(
                metadata.get("extraction_source_references", ())
                or metadata.get("source_references", ())
                or ()
            )
            inline_references = tuple(
                str(item) for item in metadata.get("inline_equation_references", ()) or ()
            )
            equation_references = inline_references
            if content.get("type") == "equation" and node.get("id"):
                equation_references = (str(node["id"]),)
            steps.append(
                ProblemStep(
                    step_id=str(node.get("id") or f"emitted-step-{index}"),
                    order=int(node.get("seq", index) or index),
                    kind="equation" if content.get("type") == "equation" else "prose",
                    source_references=references,
                    prose_references=references if content.get("type") != "equation" else (),
                    equation_references=equation_references,
                    content=str(content.get("latex") or content.get("text") or ""),
                    status="observed" if references else "unresolved",
                    diagnostics=() if references else ("missing-source-reference",),
                )
            )
        if steps:
            solution = build_problem_solution(steps)
            anchor = group_nodes[0]
            anchor.setdefault("metadata", {})["problem_solution"] = solution.to_dict()
            anchor["metadata"]["problem_boundary_id"] = boundary_id


def _block_provenance(block: Block) -> tuple[list[str], list[str]]:
    references: list[str] = []
    transformations: list[str] = []
    for line in block.lines:
        for span in line.spans:
            reference = getattr(getattr(span, "provenance", None), "source_reference", None)
            if isinstance(reference, str) and reference not in references:
                references.append(reference)
            for transformation in getattr(span, "transformations", []) or []:
                transformation_id = getattr(transformation, "transformation_id", None)
                if isinstance(transformation_id, str) and transformation_id not in transformations:
                    transformations.append(transformation_id)
    return references, transformations


def _attach_extraction_provenance(
    node: dict,
    fallback: tuple[list[str], list[str]] | None = None,
) -> None:
    """Transfer layout span provenance without copying native evidence."""
    references: list[str] = []
    transformations: list[str] = []

    def visit(value: object) -> None:
        if isinstance(value, dict):
            metadata = value.get("metadata")
            if isinstance(metadata, dict):
                for reference in metadata.get("source_references", []) or []:
                    if isinstance(reference, str) and reference not in references:
                        references.append(reference)
                for transformation in metadata.get("transformation_ids", []) or []:
                    if isinstance(transformation, str) and transformation not in transformations:
                        transformations.append(transformation)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(node.get("content", {}))
    if fallback is not None and not references:
        references.extend(reference for reference in fallback[0] if reference not in references)
    if not transformations and fallback is not None:
        transformations.extend(fallback[1])
    if not references:
        return
    first = references[0]
    node["source"] = {
        "page": int(node.get("page", 0) or 0),
        "element_ref": first,
        "metadata": {
            "extraction_source_references": references,
            "extraction_transformation_ids": transformations,
        },
    }
    node.setdefault("metadata", {})["extraction_source_references"] = references
    if transformations:
        node["metadata"]["extraction_transformation_ids"] = transformations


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
            x1 = max(
                float(pa.get("x", 0.0)) + float(pa.get("width", 0.0)),
                float(cb.get("x", 0.0)) + float(cb.get("width", 0.0)),
            )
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
            "bbox": {"x": x0, "y": top, "width": max(x1 - x0, 0.0), "height": max(gap, 0.0)},
            "style": None,
            "level": 0,
            "metadata": {
                "block_group": group,
                "block_group_anchor": True,
                "block_group_role": "anchor",
                "workspace": True,
                "provenance_status": "synthetic",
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
        if y_ov < peer_floor(_med_rh) or y_ov < peer_share(min(r[3] - r[1], s[3] - s[1])):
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
    arts = [n for n in nodes if (n.get("content") or {}).get("type") in ("figure", "table")]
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

    for art in sorted(
        arts,
        key=lambda n: ((_node_rect(n) or (0, 0, 0, 0))[1], (_node_rect(n) or (0, 0, 0, 0))[0]),
    ):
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


def _base_meta(
    group: str, anchor: bool, order: int, kind: BlockKind, confidence: float, ocr: bool = False
) -> dict:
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
    if any(getattr(line, "bars", None) for line in text_lines):
        return True
    if not require_relation and all(ln.is_display_math for ln in text_lines):
        return True
    try:
        from learning_platform.pipeline.document import resolve as _resolve_mod
    except Exception:  # noqa: BLE001 — typing degrades to text
        return False
    joined = " ".join(ln.text.strip() for ln in text_lines)
    return bool(
        _resolve_mod._RELATION_RE.search(joined)
        and _resolve_mod._has_operands_both_sides(joined)
        and not _resolve_mod._is_sentence(joined)
    )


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


def _topology_cell_projection(block: Block, *, promote_header: bool) -> dict | None:
    """Project logical source cells into canonical row coordinates.

    Topology rows and columns are source coordinates.  When a simple first
    row is promoted, only the row index changes for body cells; source columns
    remain stable so empty header cells cannot shift later columns.
    """
    topology = getattr(block, "table_topology", None)
    if not isinstance(topology, dict):
        return None
    topology_status = str(topology.get("status", "unknown"))
    declared_outcome = str(topology.get("outcome", ""))
    try:
        page_count = int(topology.get("page_count", 1) or 1)
    except (TypeError, ValueError):
        page_count = 0
    unsupported_scope = bool(
        topology.get("nested") or topology.get("multi_page") or page_count > 1
    )
    if unsupported_scope:
        return {
            "headers": [],
            "rows": [],
            "source_columns": 0,
            "header_promoted": False,
            "status": topology_status,
            "observation_status": str(topology.get("observation_status", "unknown")),
            "outcome": "unsupported",
            "findings": list(topology.get("findings") or [])
            + [
                {
                    "code": "unsupported_topology_scope",
                    "message": "nested or multi-page topology is not yet qualified",
                    "coordinates": [],
                    "unresolved": True,
                }
            ],
        }
    if (
        declared_outcome
        in {
            "unsupported",
            "degraded",
            "unverified",
            "resource_unsafe",
            "unresolved",
        }
        and topology_status == "valid"
    ):
        projected_outcome = (
            "preserved_unresolved" if declared_outcome == "unresolved" else declared_outcome
        )
        return {
            "headers": [],
            "rows": [],
            "source_columns": 0,
            "header_promoted": False,
            "status": topology_status,
            "observation_status": str(topology.get("observation_status", "unknown")),
            "outcome": projected_outcome,
            "findings": list(topology.get("findings") or []),
        }
    if topology_status != "valid":
        projected_outcome = {
            "unresolved": "preserved_unresolved",
            "degraded": "degraded",
            "unverified": "unverified",
            "resource_unsafe": "resource_unsafe",
        }.get(declared_outcome, "preserved_unresolved")
        return {
            "headers": [],
            "rows": [],
            "source_columns": 0,
            "header_promoted": False,
            "status": topology_status,
            "observation_status": str(topology.get("observation_status", "unknown")),
            "outcome": projected_outcome,
            "findings": list(topology.get("findings") or []),
        }
    try:
        source_rows = int(topology.get("rows", 0))
        source_columns = int(topology.get("columns", 0))
    except (TypeError, ValueError):
        return None
    logical_cells = list(topology.get("cells") or [])
    if source_rows < 1 or source_columns < 1 or not logical_cells:
        return None

    values = getattr(block, "table_cells", None) or []
    line_rows = getattr(block, "table_cell_lines", None) or []

    def value_at(row: int, column: int) -> str:
        try:
            return str(values[row][column] or "")
        except (IndexError, TypeError):
            return ""

    def lines_at(row: int, column: int) -> list:
        try:
            return list((line_rows[row][column] or []) if line_rows else [])
        except (IndexError, TypeError):
            return []

    cells: list[dict] = []
    for raw in logical_cells:
        try:
            row = int(raw["row"])
            column = int(raw["column"])
            rowspan = max(1, int(raw.get("rowspan", 1)))
            colspan = max(1, int(raw.get("colspan", 1)))
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 <= row < source_rows and 0 <= column < source_columns):
            continue
        content = str(raw.get("content") or "") if "content" in raw else value_at(row, column)
        cells.append(
            {
                "row": row,
                "source_row": int(raw.get("source_row", row)),
                "source_column": column,
                "row_span": rowspan,
                "col_span": colspan,
                "state": str(raw.get("state", "observed_content")),
                "provenance": str(raw.get("provenance", "unresolved")),
                "content": content,
                "lines": lines_at(row, column),
            }
        )
    if not cells:
        return None
    cells.sort(key=lambda cell: (cell["source_row"], cell["source_column"]))

    header_cells = [cell for cell in cells if cell["row"] == 0]
    simple_header = bool(promote_header and header_cells)
    if simple_header:
        simple_header = (
            len(header_cells) == source_columns
            and all(cell["row_span"] == 1 and cell["col_span"] == 1 for cell in header_cells)
            and {cell["source_column"] for cell in header_cells} == set(range(source_columns))
        )
    headers = [""] * source_columns if simple_header else []
    if simple_header:
        for cell in header_cells:
            headers[cell["source_column"]] = cell["content"]

    first_body_row = 1 if simple_header else 0
    projected: list[dict] = []
    for cell in cells:
        source_start = cell["row"]
        source_stop = min(source_rows, source_start + cell["row_span"])
        retained_start = max(first_body_row, source_start)
        retained_stop = source_stop
        if retained_start >= retained_stop:
            continue
        projected_cell = dict(cell)
        projected_cell["row"] = retained_start - first_body_row
        projected_cell["row_span"] = retained_stop - retained_start
        projected.append(projected_cell)
    rows = [
        [cell for cell in projected if cell["row"] == emitted_row]
        for emitted_row in range(max(0, source_rows - first_body_row))
    ]
    return {
        "headers": headers,
        "rows": rows,
        "source_columns": source_columns,
        "header_promoted": simple_header,
        "status": str(topology.get("status", "unknown")),
        "observation_status": str(topology.get("observation_status", "unknown")),
        "outcome": "reconstructed",
        "findings": list(topology.get("findings") or []),
    }


def _remap_topology_rows(topology: object, source_rows: list[int]) -> object:
    """Return a topology restricted to selected rows for a split table shell."""
    if not isinstance(topology, dict):
        return topology
    selected = {row: index for index, row in enumerate(source_rows)}
    if not selected:
        return topology
    remapped = dict(topology)
    remapped["rows"] = len(source_rows)
    remapped_cells = []
    for raw in topology.get("cells") or []:
        try:
            source_row = int(raw["row"])
        except (KeyError, TypeError, ValueError):
            continue
        if source_row not in selected:
            continue
        cell = dict(raw)
        cell["row"] = selected[source_row]
        cell["source_row"] = source_row
        remapped_cells.append(cell)
    remapped["cells"] = remapped_cells
    remapped_physical = []
    for raw in topology.get("physical_cells") or []:
        try:
            source_row = int(raw["row"])
        except (KeyError, TypeError, ValueError):
            continue
        if source_row not in selected:
            continue
        cell = dict(raw)
        cell["row"] = selected[source_row]
        if cell.get("merge_origin") is not None:
            origin_row, origin_column = cell["merge_origin"]
            if origin_row in selected:
                cell["merge_origin"] = [selected[origin_row], origin_column]
            else:
                cell["merge_origin"] = None
        remapped_physical.append(cell)
    remapped["physical_cells"] = remapped_physical
    remapped["source_row_map"] = source_rows
    return remapped


def _table_node(
    layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0
) -> dict:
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
    topology = getattr(block, "table_topology", None)
    topology_payload = topology.to_dict() if hasattr(topology, "to_dict") else topology
    cell_lines = getattr(block, "table_cell_lines", None) or []
    projection = _topology_cell_projection(
        block,
        promote_header=getattr(block, "rowonly_group", None) is None,
    )
    if projection is not None:
        headers = projection["headers"]
        projected_rows = projection["rows"]
        body = [[cell["content"] for cell in row] for row in projected_rows]
        body_lines = [[cell["lines"] for cell in row] for row in projected_rows]
        _source = "rowonly" if getattr(block, "rowonly_group", None) is not None else "lattice"
    elif getattr(block, "rowonly_group", None) is not None:
        headers: list = []
        body = cells
        body_lines = cell_lines
        _source = "rowonly"
    else:
        # Ruled lattices expose their first complete row as table headers.
        # Row-only groups intentionally keep every row as body data because
        # they have no evidence for a header boundary.
        headers = [
            str(value or "") for value in (cells[0] if cells else []) if str(value or "").strip()
        ]
        body = cells[1:] if cells else []
        body_lines = cell_lines[1:] if len(cell_lines) == len(cells) else []
        _source = "lattice"
    rows = []
    # Spanning cells (full-width rows): one cell with colspan, covered
    # cells skipped — same boundary-crosser contract as matrixed grids.
    # Tall cells (unruled runs down): one cell with rowspan, covered
    # cells below skipped the same way.
    _span_at: dict = {}
    _rowspan_at: dict = {}
    _covered: set = set()
    for _span in getattr(block, "table_cell_spans", None) or []:
        try:
            _sr, _ss, _sw = int(_span[0]), int(_span[1]), int(_span[2])
        except (TypeError, ValueError, IndexError):
            continue
        if _sw < 2:
            continue
        _span_at[(_sr, _ss)] = _sw
        for _k in range(1, _sw):
            _covered.add((_sr, _ss + _k))
    for _span in getattr(block, "table_cell_rowspans", None) or []:
        try:
            _sr, _sc, _sh = int(_span[0]), int(_span[1]), int(_span[2])
        except (TypeError, ValueError, IndexError):
            continue
        if _sh < 2:
            continue
        _rowspan_at[(_sr, _sc)] = _sh
        for _k in range(1, _sh):
            _covered.add((_sr + _k, _sc))
    for _ri, line in enumerate(body):
        _cells = []
        for _ci, c in enumerate(line):
            _projected = projected_rows[_ri][_ci] if projection is not None else None
            _source_column = _projected["source_column"] if _projected is not None else _ci
            if projection is None and (_ri, _ci) in _covered:
                continue
            _lns = []
            if _projected is not None:
                _lns = list(_projected["lines"] or [])
            else:
                try:
                    _lns = list(
                        (
                            body_lines[_ri][_source_column]
                            if _source_column < len(body_lines[_ri])
                            else []
                        )
                        or []
                    )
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
            _math_results: list[dict[str, object]] = []
            for _grp in _cell_line_groups(_text_lines):
                # Fusion needs a bar binding or a relation — stacked
                # scripts alone never fuse (same ink, no stamps). Bar-bound
                # halves assemble; everything else stays text runs.
                _grp_bars = [b for ln in _grp for b in (getattr(ln, "bars", None) or [])]
                if (kind == "equation" or _grp_bars) and _grp:
                    _math_line = _grp[0] if len(_grp) == 1 else _merged_cell_line(_grp)
                    try:
                        _lx = _equation_latex(_math_line, layout.tree_misses).strip()
                    except Exception:  # noqa: BLE001 — fall back below
                        _lx = ""
                    # Persist the exact same cached reconstruction used for
                    # LaTeX, including failures and token dispositions. This
                    # is required for canonical table-cell accounting.
                    try:
                        _math_results.append(_math_reconstruction_metadata(_math_line))
                    except Exception as _exc:  # noqa: BLE001 — evidence must remain explicit
                        _math_results.append({
                            "status": "extraction_failure",
                            "diagnostics": [type(_exc).__name__],
                            "latex": "",
                            "node": None,
                        })
                    if _lx:
                        _reads.append(_lx)
                        _parts.append(_lx)
                        continue
                _reads.append(" ".join(_ln.text.strip() for _ln in _grp))
            _latex = " ".join(_parts)
            _meta: dict = {"kind": kind}
            if _math_results:
                _meta["math_reconstruction"] = _math_results
            if _projected is not None:
                _meta["source_coordinates"] = {
                    "row": _projected["source_row"],
                    "column": _projected["source_column"],
                    "row_span": _projected["row_span"],
                    "col_span": _projected["col_span"],
                    "state": _projected["state"],
                    "provenance": _projected["provenance"],
                }
            if topology_payload is not None:
                _meta["table_topology"] = topology_payload
            _sentence = (
                bool(_text_lines)
                and _resolve_mod is not None
                and bool(
                    _resolve_mod._is_sentence(" ".join(ln.text.strip() for ln in _text_lines))
                )
            )
            _upgraded = bool(_latex) and (kind == "equation" or not _sentence)
            if _upgraded:
                # Tree latex is the content for display math and for
                # non-narrating script cells; narrating cells keep span
                # runs (their prose would not survive equation assembly)
                # and record only the script flag. Plain groups ride
                # along natively so the tree never drops ink.
                _content = [{"text": " ".join(_reads), "metadata": {"math": True}}]
                _meta["latex"] = _latex
            elif _lns:
                _content = _block_runs(SimpleNamespace(lines=_lns), sep=" ")
            else:
                _content = [{"text": str(c or "").replace("—", "-")}]
            if kind == "text" and any(
                getattr(x, "script_role", "none") in ("sub", "super")
                for ln in _text_lines
                for x in (ln.spans or [])
            ):
                _meta["has_script"] = True
            _cells.append(
                {
                    "content": _content,
                    "header": False,
                    "col_span": (
                        _projected["col_span"]
                        if _projected is not None
                        else _span_at.get((_ri, _ci), 1)
                    ),
                    "row_span": (
                        _projected["row_span"]
                        if _projected is not None
                        else _rowspan_at.get((_ri, _ci), 1)
                    ),
                    "metadata": _meta,
                }
            )
        rows.append({"cells": _cells})
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:table:{order}"),
        "parent_id": None,
        "children": [],
        "content": {
            "type": "table",
            "headers": headers,
            "rows": rows,
            "column_count": (
                projection["source_columns"]
                if projection is not None
                else block.table_cols or (len(cells[0]) if cells else 0)
            ),
            "row_count": len(rows),
            "caption": block.caption,
            "metadata": {
                "source": _source,
                "table_topology": topology_payload,
                "topology_outcome": projection.get("outcome", "unknown")
                if projection is not None
                else "legacy_compatibility",
                **(
                    {"topology_findings": projection["findings"]}
                    if projection is not None and projection.get("findings")
                    else {}
                ),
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


def _table_nodes(
    layout: PageLayout,
    block: Block,
    group: str,
    anchor: bool,
    order: int,
    column_no: int = 0,
) -> list[dict]:
    """Emit title/header shells separately when a ruled table has both."""
    cells = block.table_cells or []
    if len(cells) < 2 or not cells[0]:
        return [_table_node(layout, block, group, anchor, order, column_no)]
    title = str(cells[0][0] or "").strip()
    rest = [str(value or "").strip() for value in cells[0][1:]]
    has_title_row = len(cells[0]) > 1 and len(cells[1]) > 1 and bool(title) and not any(rest)
    if not has_title_row:
        return [_table_node(layout, block, group, anchor, order, column_no)]
    has_header_row = len(cells) > 1 and any(str(value or "").strip() for value in cells[1])
    header_values = [str(value or "").strip() for value in cells[1]]
    looks_like_indexed_data = bool(header_values) and all(
        value and value[-1].isdigit() and any(char.isalpha() for char in value)
        for value in header_values
    )
    if looks_like_indexed_data:
        has_header_row = False
    if not has_header_row:
        return [_table_node(layout, block, group, anchor, order, column_no)]
    complete_header = (
        len(header_values) == len(cells[0])
        and any(header_values)
        and any(value and not any(char.isdigit() for char in value) for value in header_values)
        and not looks_like_indexed_data
    )
    topology = getattr(block, "table_topology", None)
    if topology is not None and hasattr(topology, "to_dict"):
        topology = topology.to_dict()
    preserve_non_success_topology = isinstance(topology, dict) and (
        str(topology.get("status", "unknown")) != "valid"
        or str(topology.get("outcome", ""))
        in {"unresolved", "degraded", "unverified", "resource_unsafe", "unsupported"}
    )
    split_topology = topology if preserve_non_success_topology else None
    title_cells = [cells[0]] + cells[1:]
    title_lines = list(block.table_cell_lines or [])
    title_block = block.model_copy(
        update={
            "table_cells": title_cells,
            "table_cell_lines": title_lines,
            "table_rows": len(title_cells),
            "table_topology": split_topology,
        }
    )
    header_block = block.model_copy(
        update={
            "table_cells": [[value for value in cells[1] if str(value or "").strip()]]
            if has_header_row
            else [],
            "table_cell_lines": [block.table_cell_lines[1]]
            if has_header_row and len(block.table_cell_lines) == len(cells)
            else [],
            "table_rows": 1 if has_header_row else 0,
            "table_topology": split_topology,
        }
    )
    return [
        _table_node(layout, title_block, group, anchor, order, column_no),
        _table_node(layout, header_block, group, False, order + 1, column_no),
    ]


def _typed_table_rows(
    layout: PageLayout,
    block: Block,
    cells: list,
    x_bands: list[tuple],
    grid_rows: list[int],
    row_bands: list[tuple],
    misses: list | None = None,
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
    # A preceding row is accepted only when matrixed formation explicitly
    # recorded a pre-row merge. A bare adjacent integer is not header evidence
    # and must not compensate for inconsistent row coordinates.
    matrixed_group = getattr(block, "matrixed_group", None)
    classification = (getattr(matrixed_group, "audit", {}) or {}).get("classification", {})
    pre_row = (
        min(grid_rows) - 1 if grid_rows and bool(classification.get("header_inferred")) else -1
    )
    per_cell: dict[tuple[int, int], list] = {}
    for ln in getattr(block, "lines", []) or []:
        rr = int(getattr(ln, "grid_row", -1))
        ri = row_idx.get(rr)
        if ri is None:
            if rr == pre_row and grid_rows:
                ri = 0  # explicitly recorded merged-header pre-row
            else:
                continue
        try:
            ci = _slot_index(float(ln.bbox[0]), x_bands)
            if ci is None:
                continue
        except (TypeError, ValueError, IndexError):
            continue
        per_cell.setdefault((ri, ci), []).append(ln)

    # Script-fragment join (additive grouping repair): extraction can
    # split a raised/lowered script into its own line inside an
    # otherwise correct cell. Same single trigger as the lattice path
    # (shared band, x-touch, role asymmetry) — one logic, two call
    # sites. Geography untouched; only atom boundaries move.
    try:
        from learning_platform.pipeline.document.tables import (
            join_script_fragments as _join_frag,
        )
    except Exception:  # noqa: BLE001 — render the split lines
        _join_frag = None
    if _join_frag is not None:
        for _k, _lns in list(per_cell.items()):
            if len(_lns) < 2:
                continue
            try:
                per_cell[_k] = _join_frag(_lns)
            except Exception:  # noqa: BLE001 — keep the split lines
                continue

    figures = [b for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]

    try:
        from learning_platform.pipeline.document import resolve as _resolve_mod
    except Exception:  # noqa: BLE001 — typing degrades to text, never blocks emit
        _resolve_mod = None

    def _cell_is_equation(text_lines: list, extra_bars=(), misses: list | None = None) -> bool:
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
                        _rules.append((float(_b[0]), float(_b[1]), float(_b[2]), float(_b[3])))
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
                        if _segment_mod._is_fraction_bar(_rules[0], [_merged]):
                            return True
                    else:
                        # Disjoint side-by-side stacks: the tight box
                        # predicate strands on straddling span boxes
                        # (', m' covers both sides of its bar), so the
                        # assembler itself is the admission signal — one
                        # proven frac per vinculum via the same render
                        # path the cell will use, else honest text.
                        try:
                            _trial = _equation_latex(_merged, misses).strip()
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
        return bool(
            _resolve_mod._RELATION_RE.search(joined)
            and _resolve_mod._has_operands_both_sides(joined)
            and not _resolve_mod._is_sentence(joined)
        )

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
        for _r, _s, _w in getattr(_mg, "cell_spans", []) or []:
            _span_w[(int(_r), int(_s))] = max(int(_w), 1)
    except (TypeError, ValueError):
        _span_w = {}
    _span_h: dict[tuple[int, int], int] = {}
    try:
        for _r, _s, _h in getattr(_mg, "row_spans", []) or []:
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
                _own.extend(
                    sorted(
                        per_cell.get((ri + _k, ci), []), key=lambda ln: (ln.bbox[1], ln.bbox[0])
                    )
                )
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
                    rect = (float(x_bands[ci][0]), _blo, float(x_bands[ci][1]), _bhi)
                except (TypeError, ValueError, IndexError):
                    rect = None
            fig = _figure_in_cell(rect)
            text_lines = [ln for ln in lines if ln.text.strip()]
            if _cell_is_equation(text_lines, extra_bars=_cbars, misses=misses):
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
                    _bb for ln in text_lines for _bb in (getattr(ln, "bars", None) or [])
                ]:
                    _k2 = _bar_key(_b)
                    if _k2 is not None:
                        _seen2.add(_k2)
                _nbb = len(_seen2)
                _unresolved.append(
                    {
                        "cell": [int(ri), int(ci)],
                        "stage": "admission" if _nbb <= 1 else "deferred",
                        "bars": [[float(v) for v in b] for b in _cbars],
                    }
                )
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
                _merged_pre = _merged_cell_line(text_lines, extra_bars=_cbars)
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
                    latex = _equation_latex(text_lines[0], misses).strip()
                else:
                    latex = _equation_latex(_merged_pre, misses).strip()
                # Unresolved ledger: a considered bar that did not
                # conclude — admitted but flat (assembly failed), or
                # assembled without structure. Reported per cell, never
                # silent; the transcription gate decides if it matters.
                if getattr(_merged_pre, "bars", None) and "\\frac" not in (latex or ""):
                    _unresolved.append(
                        {
                            "cell": [int(ri), int(ci)],
                            "stage": "assembly",
                            "bars": [[float(v) for v in b] for b in _merged_pre.bars],
                            "latex": latex or "",
                        }
                    )
                content = _block_runs(SimpleNamespace(lines=text_lines), sep=" ")
                meta: dict = {
                    "kind": kind,
                    "latex": latex or None,
                    "math_reconstruction": _math_reconstruction_metadata(
                        _merged_pre if len(text_lines) != 1 else text_lines[0]
                    ),
                }
            elif kind in ("image", "mixed"):
                content = (
                    _block_runs(SimpleNamespace(lines=text_lines), sep=" ") if text_lines else []
                )
                meta = {"kind": kind, "figure": fig}
            else:
                if text_lines:
                    content = _table_cell_runs(text_lines)
                else:
                    fallback = str(cells[ri][ci]) if ci < len(cells[ri]) else ""
                    if fallback.strip() and any(
                        "@" in reference
                        for reference in getattr(layout, "source_line_inventory", [])
                    ):
                        _unresolved.append(
                            {
                                "cell": [int(ri), int(ci)],
                                "stage": "orphan_cached_cell",
                                "reason": "cached-cell-text-without-source-line",
                            }
                        )
                        content = []
                    else:
                        content = []
                meta = {"kind": kind}
                if any(
                    getattr(s, "script_role", "none") in ("sub", "super")
                    for ln in text_lines
                    for s in ln.spans
                ):
                    meta["has_script"] = True
            row_cells.append(
                {
                    "content": content,
                    "header": False,
                    "metadata": meta,
                    "col": ci,
                    "col_span": _w,
                    "row_span": _h,
                }
            )
        typed_rows.append({"cells": row_cells, "is_header": False, "metadata": {}})
    return typed_rows, _unresolved


def _bar_key(bar):
    """Identity of one bar across extraction variants (raw tiles vs
    stitched runs name the same ink with sub-point drift). Shared by
    the merged-line union and the ledger count so both see the same
    bar list. None when unparseable."""
    try:
        return (round(float(bar[0]), 1), round(float(bar[1]), 1), round(float(bar[2]), 1))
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
    for b in [b for ln in text_lines for b in getattr(ln, "bars", []) or []] + [
        b for b in (extra_bars or [])
    ]:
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
    reordered — ink conservation by construction. Stacked scripts join
    the cluster they stack over (x-overlap, not centers) and read
    top-first within it, so a stacked 4-over-2 prints in order.
    Table cells only:
    native extraction often lists same-baseline shards in stream order
    (``d, ,( , )dLh`` for print ``d, d, (L,h)``); the global merge order
    stays untouched (equation assembly owns it).
    """
    from types import SimpleNamespace

    spans = [s for ln in text_lines or [] for s in (ln.spans or [])]
    if not spans:
        return []
    spans = sorted(spans, key=lambda s: (float(s.bbox[1]), float(s.bbox[0])))
    clusters: list = []
    for s in spans:
        try:
            sy0, sy1 = float(s.bbox[1]), float(s.bbox[3])
        except (TypeError, IndexError):
            sy0, sy1 = 0.0, 0.0
        sh = max(sy1 - sy0, 0.0)
        # Stacked scripts join the cluster they stack over (x-overlap),
        # not the one their center matches: a raised digit and a dropped
        # digit at the same x are one stacked unit with the base column
        # below, wherever the centers sit. Same-baseline debris keeps
        # the center test below (unchanged).
        _role = str(getattr(s, "script_role", "none") or "none")
        if _role in ("sub", "super") and sh > 0:
            try:
                _sx0 = float(s.bbox[0])
                _sx1 = float(s.bbox[2])
            except (TypeError, IndexError, AttributeError):
                _sx0 = _sx1 = None
            _joined = False
            if _sx0 is not None:
                _best, _best_ov = -1, 0.0
                for _ci, _cl in enumerate(clusters):
                    try:
                        _cxs = [float(m.bbox[0]) for m in _cl[2]] + [
                            float(m.bbox[2]) for m in _cl[2]
                        ]
                    except (TypeError, IndexError, AttributeError):
                        continue
                    if not _cxs:
                        continue
                    _ovx = min(_sx1, max(_cxs)) - max(_sx0, min(_cxs))
                    _ovy = min(sy1, _cl[1]) - max(sy0, _cl[0])
                    if _ovx > 0 and _ovy > 0 and _ovx > _best_ov:
                        _best, _best_ov = _ci, _ovx
                if _best >= 0:
                    _cl = clusters[_best]
                    _cl[2].append(s)
                    _cl[0] = min(_cl[0], sy0)
                    _cl[1] = max(_cl[1], sy1)
                    if _cl[4] > 0:
                        _cl[4] = min(_cl[4], sh)
                    else:
                        _cl[4] = sh
                    _joined = True
            if _joined:
                continue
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
            if _ov > merge_overlap(_hmin) and abs(_cy - _ccy) <= merge_overlap(_hmin):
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
        # Stacked scripts read top-first: a sub sitting left of the
        # super it stacks under (extractor x-order) still prints after
        # it. Swap adjacent stacked sub-before-super pairs only —
        # same-band sequences keep x-order, base text never moves.
        _swapped = True
        _guard = 0
        while _swapped and _guard <= len(cl) * len(cl):
            _swapped = False
            _guard += 1
            for _k in range(len(cl) - 1):
                _a, _b = cl[_k], cl[_k + 1]
                if (
                    str(getattr(_a, "script_role", "none") or "none") != "sub"
                    or str(getattr(_b, "script_role", "none") or "none") != "super"
                ):
                    continue
                try:
                    _ax0, _ax1 = float(_a.bbox[0]), float(_a.bbox[2])
                    _bx0, _bx1 = float(_b.bbox[0]), float(_b.bbox[2])
                    _ay0, _ay1 = float(_a.bbox[1]), float(_a.bbox[3])
                    _by0, _by1 = float(_b.bbox[1]), float(_b.bbox[3])
                except (TypeError, IndexError, AttributeError):
                    continue
                _ah = max(_ay1 - _ay0, 0.0)
                _bh = max(_by1 - _by0, 0.0)
                if min(_ax1, _bx1) - max(_ax0, _bx0) > 0 and _by1 <= _ay0 + max(_ah, _bh, 0.1):
                    cl[_k], cl[_k + 1] = cl[_k + 1], cl[_k]
                    _swapped = True
        pseudo.append(SimpleNamespace(spans=cl))
    return _block_runs(SimpleNamespace(lines=pseudo), sep=" ")


def _lined_field_group_node(
    layout: PageLayout,
    block: Block,
    group: str,
    anchor: bool,
    order: int,
    column_no: int = 0,
    misses: list | None = None,
) -> dict:
    """MatrixedGroup mapped as a canonical table node.

    The group is a rule-verified compartment grid (open line-drawn table):
    on the canonical document it maps to ``type: table`` built from its
    cell grid, exactly like a lattice TABLE. Grid provenance (x_bands /
    grid_rows, no re lattice) rides in content metadata for audit.
    """
    mg = getattr(block, "lined_group", None) or getattr(block, "matrixed_group", None)
    topology = getattr(block, "table_topology", None)
    topology_payload = topology.to_dict() if hasattr(topology, "to_dict") else topology
    if mg is not None:
        cells = getattr(mg, "cells", []) or []
        x_bands = [tuple(b) for b in (getattr(mg, "x_bands", []) or [])]
        grid_rows = list(getattr(mg, "grid_rows", []) or [])
        row_bands = [tuple(b) for b in (getattr(mg, "row_bands", []) or [])]
        # No header inference: every grid row is body content, styled
        # as-is.
        headers: list = []
        projection = _topology_cell_projection(block, promote_header=False)
        rows, _unresolved_cells = _typed_table_rows(
            layout, block, cells, x_bands, grid_rows, row_bands, misses=misses
        )
        if projection is not None and projection.get("outcome") != "reconstructed":
            rows = []
            _unresolved_cells = [
                {
                    "reason": projection.get("outcome", "unresolved"),
                    "findings": projection.get("findings", []),
                }
            ]
        if projection is not None:
            projected_by_position = {
                (cell["source_row"], cell["source_column"]): cell
                for row in projection["rows"]
                for cell in row
            }
            for row_index, row in enumerate(rows):
                for cell in row["cells"]:
                    projected = projected_by_position.get((row_index, cell.get("col", -1)))
                    if projected is None:
                        continue
                    cell["col_span"] = projected["col_span"]
                    cell["row_span"] = projected["row_span"]
                    cell.setdefault("metadata", {})["source_coordinates"] = {
                        "row": projected["source_row"],
                        "column": projected["source_column"],
                        "row_span": projected["row_span"],
                        "col_span": projected["col_span"],
                        "state": projected["state"],
                        "provenance": projected["provenance"],
                    }
        if any(item.get("stage") == "orphan_cached_cell" for item in _unresolved_cells):
            rows = []
            if isinstance(topology_payload, dict):
                topology_payload = {
                    **topology_payload,
                    "outcome": "unresolved",
                    "findings": [
                        *(topology_payload.get("findings") or []),
                        "cached-cell-text-without-source-line",
                    ],
                }
        col_count = (
            projection["source_columns"]
            if projection is not None
            else len(x_bands) or (len(cells[0]) if cells else 0)
        )
        row_count = len(rows)
        grid = None
        if bool(getattr(mg, "inferred", False)):
            total = sum(max(float(b[1]) - float(b[0]), 0.0) for b in x_bands) or 1.0
            grid = {
                "columns": [
                    {
                        "x0": float(b[0]),
                        "x1": float(b[1]),
                        "weight": max(float(b[1]) - float(b[0]), 0.0) / total,
                    }
                    for b in x_bands
                ],
                "rows": [{"y0": float(r[0]), "y1": float(r[1])} for r in row_bands],
                "rules": {
                    "outer_frame": bool(getattr(mg, "outer_frame", False)),
                    "rows": "observed",
                    "columns": "none",
                    "segments": [
                        [float(s[0]), float(s[1]), float(s[2]), float(s[3]) if len(s) > 3 else 0.0]
                        for s in (getattr(mg, "rule_segments", []) or [])
                    ],
                },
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
            "column_count": col_count,
            "row_count": row_count,
            "caption": "",
            "metadata": {
                "source": "matrixed-group",
                "x_bands": [list(b) for b in x_bands],
                "grid_rows": list(grid_rows),
                **({"grid": grid} if grid is not None else {}),
                "table_topology": topology_payload,
                "topology_outcome": (
                    projection.get("outcome", "unknown")
                    if projection is not None
                    else "legacy_compatibility"
                ),
                **(
                    {"topology_findings": projection["findings"]}
                    if projection is not None and projection.get("findings")
                    else {}
                ),
                **({"unresolved": _unresolved_cells} if _unresolved_cells else {}),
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


def _figure_node(
    layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0
) -> dict:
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
    return bool(spans) and all(s.provenance.detector.value == "ocr" for s in spans)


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

    try:
        from learning_platform.pipeline.document.segment import (
            _bar_below as _bb,
        )
    except ImportError:  # noqa: BLE001 — without geometry, keep x-order
        _bb = None
    _slash = _re.compile(r"^\(?[A-Za-z0-9µθωαβγδλρσφχ\.]+/[A-Za-z0-9µθωαβγδλρσφχ\.]+\)?$")
    for li, ln in enumerate(block.lines):
        if li and sep:
            runs.append({"text": sep})
        _spans = list(ln.spans or [])
        try:
            _bars = list(getattr(ln, "bars", None) or [])
            _ry = float(_bars[0][1]) if _bars else None
        except (TypeError, ValueError, IndexError, AttributeError):
            _ry = None
        if (
            _bb is not None
            and _ry is not None
            and getattr(block, "kind", None) in (BlockKind.PROSE, BlockKind.HEADING)
        ):
            # Denominator-last, prose only: fraction-consumed shards
            # linearize after the numerator (p0069: stacked /2 reads
            # after v0+v; raw x-order interleaves it as +2 v and breaks
            # the prose region's contiguity). Table cells keep native
            # x-order — cell text must never move (tabular truth pins
            # exact strings). Tree input untouched — run text only.
            _above = [s for s in _spans if not _bb(s, _ry)]
            _below = [s for s in _spans if _bb(s, _ry)]
            if _below and _above:
                _spans = _above + _below
        _line_math = any(_span_is_math(s) or _span_has_math_ink(s) for s in _spans)
        _ordered = _order_shards_after_base(list(_spans))
        # Ink-first script fusion: a trailing script rides its base in
        # the same run (10 + super-3 -> 10^{3}), borrowing the shared
        # rule from the math tree. Stored spans are untouched — only
        # the derived runs fuse, and only onto the span that owns them
        # (same base, or a fellow script already fused onto it).
        _bound: dict[int, int] = {}
        if any(getattr(s, "script_role", "none") in ("sub", "super") for s in _ordered):
            for _k, _s in enumerate(_ordered):
                _m = _math_helper.script_base_span(_ordered, _k)
                if _m is not None:
                    _bound[_k] = _m
        _prev_k: int | None = None
        for _k, s in enumerate(_ordered):
            if not s.text:
                continue
            _m = _bound.get(_k)
            if (
                _m is not None
                and runs
                and _prev_k is not None
                and (_m == _prev_k or _bound.get(_prev_k) == _m)
            ):
                _role = str(getattr(s, "script_role", "none"))
                _mark = "^{" if _role == "super" else "_{"
                # Script bodies never carry word spaces: strip extractor
                # padding ('−1 ' -> '−1') so it never lands inside ^{}.
                runs[-1]["text"] += _mark + _latex_token(str(s.text).strip()) + "}"
                _md = runs[-1].get("metadata") or {}
                _md = dict(_md)
                _md["math"] = True
                _add_span_provenance(_md, s)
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
            _add_span_provenance(md, s)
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


def _add_span_provenance(metadata: dict, span: object) -> None:
    provenance = getattr(span, "provenance", None)
    reference = getattr(provenance, "source_reference", None)
    if isinstance(reference, str):
        refs = metadata.setdefault("source_references", [])
        if reference not in refs:
            refs.append(reference)
    transformation_ids = [
        str(item.transformation_id)
        for item in (getattr(span, "transformations", []) or [])
        if isinstance(getattr(item, "transformation_id", None), str)
    ]
    if not transformation_ids:
        return
    ids = metadata.setdefault("transformation_ids", [])
    for transformation_id in transformation_ids:
        if transformation_id not in ids:
            ids.append(transformation_id)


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
                _tol = span_order_tol(
                    max(
                        min(
                            float(getattr(a, "size", 0) or 0.0),
                            float(getattr(b, "size", 0) or 0.0),
                        ),
                        1.0,
                    )
                )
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


def _paragraph_node(
    layout: PageLayout,
    block: Block,
    group: str,
    anchor: bool,
    order: int,
    text: str | None = None,
    column_no: int = 0,
) -> dict:
    body = text if text is not None else "\n".join(ln.text for ln in block.lines).strip()
    runs = _block_runs(block, sep="\n")
    if not body.strip() and not any(str(r.get("text", "")).strip() for r in runs):
        body = ""
    node_id = _new_id(f"p{layout.page_no}:{group}:paragraph:{order}")
    inline_refs = tuple(
        f"{node_id}:inline-equation:{index}"
        for index, run in enumerate(runs)
        if (run.get("metadata") or {}).get("math")
    )
    metadata = _base_meta(
        group, anchor, order, block.kind, block.role_confidence, ocr=_is_ocr_block(block)
    )
    if inline_refs:
        metadata["inline_equation_references"] = list(inline_refs)
    return {
        "id": node_id,
        "parent_id": None,
        "children": [],
        "content": {
            "type": "paragraph",
            "text": {"runs": runs},
            "lines": _positioned_lines(block),
        },
        "page": layout.page_no,
        "seq": order,
        "column_no": column_no,
        "source": {},
        "bbox": _bbox_tuple(block.bbox),
        "style": None,
        "level": 0,
        "metadata": metadata,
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


def _list_node(
    layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0
) -> dict:
    # Level derived from x (not glyph) — rank of distinct x0s in this block, so 1. x162→0, • x184→1, o x198→2, numbered stays numbered.
    markers = [ln for ln in block.lines if ln.bullet != "none"]
    uniq_x = sorted({round(float(ln.bbox[0]), 1) for ln in markers})
    x_to_lvl = {x: i for i, x in enumerate(uniq_x)}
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
            lvl = x_to_lvl.get(round(float(ln.bbox[0]), 1), 1 if ln.bullet == "sub" else 0)
        except Exception:
            lvl = 1 if ln.bullet == "sub" else 0
        items.append(
            {
                "text": {"runs": runs},
                "checked": None,
                "metadata": {"level": lvl},
                "lines": [_positioned_line(ln)],
            }
        )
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


def _heading_node(
    layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0
) -> dict:
    text = " ".join(ln.text.strip() for ln in block.lines).strip()
    runs = _block_runs(block, sep=" ")
    if not text:
        runs = [{"text": ""}]
    return {
        "id": _new_id(f"p{layout.page_no}:{group}:heading:{order}"),
        "parent_id": None,
        "children": [],
        "content": {
            "type": "heading",
            "level": 2,
            "text": {"runs": runs},
            "number": "",
            "lines": _positioned_lines(block),
        },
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
    "→": r"\to",
    "×": r"\times",
    "÷": r"\div",
    "·": r"\cdot",
    "∞": r"\infty",
    "≠": r"\neq",
    "≤": r"\le",
    "≥": r"\ge",
    "±": r"\pm",
    "≈": r"\approx",
    "∝": r"\propto",
    "∈": r"\in",
    "∀": r"\forall",
    "∃": r"\exists",
    "∘": r"\circ",
    "′": r"\prime",
}
_LATEX_ESC = str.maketrans(
    {
        "&": r"\&",
        "%": r"\%",
        "#": r"\#",
        "$": r"\$",
        "~": r"\~",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
    }
)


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


def _line_bbox(spans: list) -> tuple:
    """Union box of spans (exact, no padding)."""
    try:
        _x0 = min(float(s.bbox[0]) for s in spans)
        _y0 = min(float(s.bbox[1]) for s in spans)
        _x1 = max(float(s.bbox[2]) for s in spans)
        _y1 = max(float(s.bbox[3]) for s in spans)
    except (TypeError, ValueError, IndexError, AttributeError):
        return (0.0, 0.0, 0.0, 0.0)
    return (_x0, _y0, _x1, _y1)


def _split_prose_head(spans: list) -> tuple:
    """Leading prose run off an equation-routed line (run typing).

    A line typed equation by its math content can open with a prose
    head ('The equation' before v̄) that whole-line typing glues into
    the latex. The head is leading spans of pure letter-words
    (alpha/space/apostrophe only, never math-claimed) before the first
    math ink (math-claimed span, relation char, or digit). Returns
    (head, rest); (None, spans) when there is no prose head or no math
    remainder — pure math and pure prose pass through untouched.
    Character classes only, no thresholds; blanks ride with the rest
    so no ink moves or drops (caller emits both sides).
    """
    from learning_platform.pipeline.document.markers import (
        _span_math_claim as _claimed,
    )

    _live = list(spans or [])
    _head: list = []
    for _k, _s in enumerate(_live):
        try:
            _t = str(getattr(_s, "text", "") or "")
        except AttributeError:
            break
        if not _t.strip():
            continue  # blanks ride with the rest, never split ink
        if any(ch.isdigit() or ch in "=≠≤≥≈∝≡→<>()+-−×÷*/^_{}" for ch in _t):
            break  # relation/digit/script ink: math has started
        if not all(ch.isalpha() or ch.isspace() or ch == "'" for ch in _t):
            break
        try:
            if bool(_claimed(_s)):
                break  # math-font atom: math has started
        except Exception:  # noqa: BLE001 — ungated is never prose
            break
        _head.append(_s)
    if not _head:
        return None, _live
    _rest = [s for s in _live if all(s is not _h for _h in _head)]
    if not any((str(getattr(s, "text", "") or "").strip()) for s in _rest):
        return None, _live  # prose only: not an equation line at all
    # A head of lone symbols is the equation's own subject ('W = ...'),
    # not narration: prose needs at least one 2+ letter word — the same
    # bar the sentence gate uses, so the two gates never disagree.
    import re as _re

    if not _re.search(r"[A-Za-z]{2,}", "".join(str(getattr(s, "text", "") or "") for s in _head)):
        return None, _live
    return _head, _rest


def _split_line_for_emit(ln) -> tuple:
    """Run-type one line: (head|None, work-line with math remainder).

    Shared by every equation-routed branch (HEADING, EQUATION_SET,
    else math-track) so run typing is one law, not three copies.
    No thresholds: delegates to _split_prose_head; the copy keeps
    math_track/bars/bbox, only spans narrow to the remainder.
    """
    try:
        _head, _rest = _split_prose_head(list(getattr(ln, "spans", None) or []))
    except Exception:  # noqa: BLE001 — split never blocks emit
        return None, ln
    if _head and hasattr(ln, "model_copy"):
        try:
            return _head, ln.model_copy(update={"spans": list(_rest)})
        except Exception:  # noqa: BLE001 — fall through unsplit
            return None, ln
    return None, ln


def _emit_head_paragraph(head, ln, layout, group, order, nodes, column_no: int = 0) -> int:
    """Emit a prose-head paragraph sibling; return the next order.

    Ink conserved: the head's own spans render as paragraph text,
    never latexed; the caller assembles the remainder alone below.
    Never raises past the caller (order unchanged on failure).
    """
    try:
        _hb = _line_bbox(list(head))
        _hl = ln.model_copy(update={"spans": list(head), "bbox": _hb})
        _pb = Block(kind=BlockKind.PROSE, lines=[_hl], bbox=_hb)
        nodes.append(
            _paragraph_node(
                layout, _pb, group, False, order, text=_hl.text.strip(), column_no=column_no
            )
        )
        return order + 1
    except Exception:  # noqa: BLE001 — never blocks emit
        return order


def _emit_whole_line_paragraph(ln, layout, group, order, nodes, column_no: int = 0) -> int:
    """Emit an unidentified-math line as one text node; return next order.

    The equation-mark test failed: no relation, no vinculum — the math
    is running ink (p0044 quantities, lone vectors), so the head split
    never happens and the original line emits whole as a paragraph.
    Ink conserved trivially (every span rides along, none latexed).
    """
    try:
        return _emit_head_paragraph(
            list(getattr(ln, "spans", None) or []),
            ln,
            layout,
            group,
            order,
            nodes,
            column_no=column_no,
        )
    except Exception:  # noqa: BLE001 — never blocks emit
        return order


def _emit_merged_paragraph(
    head, w, latex, ln, layout, group, order, nodes, column_no: int = 0
) -> int:
    """One paragraph node for prose head + identified math (inline run).

    The mark test passed (relation or vinculum), but a prose head
    exists — text with math, never a split. Head runs render as native
    text; the remainder rides as one math run carrying native text plus
    the tree latex in metadata (truth/audit comparisons read text, so
    fixtures keep working; the mapper builds EqRun from metadata).
    Ink conserved: head spans + remainder spans, nothing latexed away.
    """
    try:
        from learning_platform.pipeline.document.segment import (
            _bar_below as _bb,
        )
    except ImportError:  # noqa: BLE001 — without geometry, keep native order
        _bb = None
    try:
        _hb = _line_bbox(list(head))
        _hl = ln.model_copy(update={"spans": list(head), "bbox": _hb})
        _hruns = [dict(r) for r in _line_runs(_hl)]
        # Head spans are prose by construction (the splitter admits only
        # letter-word spans) — whole-line detector painting must not
        # ride along, or the mapper would KaTeX the narration.
        for _r in _hruns:
            try:
                _md = dict(_r.get("metadata") or {})
                _md.pop("math", None)
                _md.pop("latex", None)
                if _md:
                    _r["metadata"] = _md
                else:
                    _r.pop("metadata", None)
            except (AttributeError, TypeError):
                continue
        _rspans = [
            s for s in (getattr(w, "spans", None) or []) if str(getattr(s, "text", "") or "")
        ]
        _bars = list(getattr(w, "bars", ()) or [])
        if _bb is not None and _bars:
            # Denominator-last: fraction-consumed shards linearize after
            # the numerator (p0069: the stacked /2 reads after v0+v;
            # x-order would interleave it as +2 v and break the prose
            # region's contiguity). Tree input untouched — text only.
            try:
                _r0 = float(_bars[0][1])
            except (TypeError, ValueError, IndexError):
                _r0 = None
            if _r0 is not None:
                _above = [s for s in _rspans if not _bb(s, _r0)]
                _below = [s for s in _rspans if _bb(s, _r0)]
                if _below and _above:
                    _rspans = _above + _below
        _mtext = "".join(str(getattr(s, "text", "") or "") for s in _rspans)
        if _mtext.strip():
            _mrun: dict = {
                "text": _mtext,
                "metadata": {
                    "math": True,
                    "latex": latex,
                    "math_reconstruction": _math_reconstruction_metadata(w),
                },
            }
            try:
                _fs = next(s for s in _rspans if str(getattr(s, "text", "") or "").strip())
                _mrun["style"] = _span_style(_fs)
            except Exception:  # noqa: BLE001 — style best-effort only
                pass
            _hruns.append(_mrun)
        _hruns = [r for r in _hruns if str(r.get("text", ""))]
        if not _hruns:
            return order
        _pb = Block(kind=BlockKind.PROSE, lines=[ln], bbox=ln.bbox)
        _node = _paragraph_node(layout, _pb, group, False, order, column_no=column_no)
        _node["content"]["text"] = {"runs": _hruns}
        inline_refs = [
            f"{_node['id']}:inline-equation:{index}"
            for index, run in enumerate(_hruns)
            if (run.get("metadata") or {}).get("math")
        ]
        if inline_refs:
            _node["metadata"]["inline_equation_references"] = inline_refs
        nodes.append(_node)
        return order + 1
    except Exception:  # noqa: BLE001 — never blocks emit
        return order


def _equation_latex(ln, misses: list | None = None) -> str:
    """KaTeX for one equation line, via the single PEMDAS-tree renderer.

    Tokenize the spans and assemble the tree; on failure (or empty
    result) the miss is appended to ``misses`` (bbox, head-text) when a
    collector is given, and the line renders raw text at the call site,
    so output is never lost. Regrouped lines (fenced table lines, merged
    bands: spans from several native lines) read x-with-y — their stream
    order is regrouping order, not print order. Native single-source
    lines keep stream order: blind re-sorting once scrambled stacked
    display equations.
    """
    cached = getattr(ln, "math_reconstruction", None)
    if isinstance(cached, dict) and cached.get("status"):
        latex = str(cached.get("latex", "") or "")
        if latex.strip():
            return latex
        if misses is not None:
            _record_tree_miss(ln, misses)
        return ""
    result = _math_reconstruction_result(ln)
    if result is not None and result.node is not None and result.latex.strip():
        return result.latex
    if result is not None and misses is not None:
        _record_tree_miss(ln, misses)
    return ""


def _record_tree_miss(ln, misses: list) -> None:
    """Record one non-renderable equation result without blocking emission."""
    try:
        bbox = tuple(float(value) for value in ln.bbox)
        head_text = "".join(
            str(getattr(span, "text", "") or "") for span in getattr(ln, "spans", ()) or ()
        )[:40]
        misses.append((bbox, head_text))
    except Exception:  # noqa: BLE001 — ledger never blocks render
        pass


def _math_reconstruction_result(ln):
    """Return the one cached reconstruction used by LaTeX and metadata."""
    cached = getattr(ln, "math_reconstruction", None)
    if isinstance(cached, dict) and cached.get("status"):
        return None
    try:
        _spans = list(ln.spans)
    except (TypeError, AttributeError):
        _spans = []
    try:
        _srcs = set()
        for _s in _spans:
            _pv = getattr(_s, "provenance", None)
            _srcs.add((getattr(_pv, "block_index", -1), getattr(_pv, "line_index", -1)))
        if len(_srcs) > 1:
            _spans = _band_order_spans(_spans)
    except Exception:  # noqa: BLE001 — ordering never blocks render
        pass
    with contextlib.suppress(Exception):  # never blocks render
        _spans = _seat_overlapping_middots(_spans)
    try:
        toks = _math_helper.tokenize(_spans)
        result = reconstruct_equation(
            toks,
            bars=list(getattr(ln, "bars", []) or []),
            fallback_text=str(getattr(ln, "text", "") or ""),
            max_depth=getattr(ln, "math_depth_limit", None),
        )
        source_text = str(getattr(ln, "text", "") or "")
        chemistry_profile = None
        chemistry_classification = None
        semantic_evidence: tuple[str, ...] = ()
        if any(arrow in source_text for arrow in _math_helper.reaction_arrows()):
            reaction = parse_reaction(source_text)
            semantic_evidence = reaction_semantic_evidence(reaction)
            if semantic_evidence:
                chemistry_profile = {
                    "kind": "reaction",
                    "reaction": reaction.to_dict(),
                    "validation": validate_reaction(reaction).to_dict(),
                }
                chemistry_classification = "chemistry_reaction"
        else:
            formula = parse_formula(source_text)
            semantic_evidence = formula_semantic_evidence(formula)
            if semantic_evidence:
                chemistry_profile = {"kind": "formula", "formula": formula.to_dict()}
                chemistry_classification = "chemistry_formula"
        if chemistry_profile is not None:
            result = replace(
                result,
                chemistry_profile=chemistry_profile,
                domain_classification=chemistry_classification,
                domain_evidence=(*result.domain_evidence, *semantic_evidence),
            )
        payload = result.to_dict()
        try:
            ln.math_reconstruction = payload
        except (AttributeError, TypeError):
            pass
        return result
    except Exception as exc:  # noqa: BLE001 — preserve explicit outcome
        try:
            from learning_platform.pipeline.document.math_reconstruction import (
                MathReconstructionResult,
            )

            result = MathReconstructionResult(
                status="extraction_failure",
                fallback_text=str(getattr(ln, "text", "") or ""),
                diagnostics=(type(exc).__name__,),
            )
            ln.math_reconstruction = result.to_dict()
            return result
        except Exception:  # noqa: BLE001 — never block emit
            return None


def _math_reconstruction_metadata(ln) -> dict[str, object]:
    """Return structural math evidence without changing the LaTeX API."""
    try:
        result = _math_reconstruction_result(ln)
        if result is not None:
            return result.to_dict()
        cached = getattr(ln, "math_reconstruction", None)
        return dict(cached) if isinstance(cached, dict) else {}
    except Exception as exc:  # noqa: BLE001 — preserve explicit outcome
        return {
            "status": "extraction_failure",
            "diagnostics": [type(exc).__name__],
            "fallback_text": str(getattr(ln, "text", "") or ""),
            "latex": "",
            "node": None,
        }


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
            _bb = (float(s.bbox[0]), float(s.bbox[1]), float(s.bbox[2]), float(s.bbox[3]))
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
            return (getattr(_pv, "block_index", -1), getattr(_pv, "line_index", -1))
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
            _x0, _y0, _x1, _y1 = (
                float(s.bbox[0]),
                float(s.bbox[1]),
                float(s.bbox[2]),
                float(s.bbox[3]),
            )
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
            _slots.append((s, _k, _x0 + _w * _k / _n, _x0 + _w * (_k + 1) / _n, _y0, _y1, _sk))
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
                    _x0, _y0, _x1, _y1 = (
                        float(s.bbox[0]),
                        float(s.bbox[1]),
                        float(s.bbox[2]),
                        float(s.bbox[3]),
                    )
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


def _equation_node(
    layout: PageLayout,
    latex: str,
    bbox: tuple,
    group: str,
    anchor: bool,
    order: int,
    column_no: int = 0,
    spans: object = (),
    bars: object = (),
    math_metadata: dict[str, object] | None = None,
) -> dict:
    # A bullet-marked line promoted to display math sheds its marker
    # (list chrome, not math): "o 𝑱= ..." renders as "𝑱= ...".
    cleaned = _BULLET_STRIP_RE.sub("", latex).strip() or latex
    members: list[dict] = []
    for sp in spans or []:
        try:
            sb = getattr(sp, "bbox", (0, 0, 0, 0))
            x0, y0, x1, y1 = (float(v) for v in sb)
        except (TypeError, ValueError):
            continue
        if x1 <= x0 or y1 <= y0:
            continue
        role = str(getattr(sp, "script_role", "none") or "none")
        members.append(
            {
                "text": str(getattr(sp, "text", "")),
                "x": x0,
                "y": y0,
                "width": x1 - x0,
                "height": y1 - y0,
                "role": role if role != "none" else "base",
                "size": float(getattr(sp, "size", 0.0) or 0.0),
                "metadata": {
                    "source_references": [getattr(sp, "provenance", None).source_reference]
                    if isinstance(
                        getattr(getattr(sp, "provenance", None), "source_reference", None),
                        str,
                    )
                    else [],
                    "transformation_ids": [
                        str(item.transformation_id)
                        for item in (getattr(sp, "transformations", []) or [])
                        if isinstance(getattr(item, "transformation_id", None), str)
                    ],
                },
            }
        )
    bar_boxes: list[dict] = []
    for b in bars or []:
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
        "metadata": {
            **_base_meta(group, anchor, order, BlockKind.EQUATION_SET, ROLE_CONF_HIGH),
            "member_boxes": members,
            "member_bars": bar_boxes,
            "math_reconstruction": math_metadata
            or {
                "status": "preserved_unresolved",
                "fallback_text": "",
            },
        },
    }


def _env_text(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "".join(
            str(r.get("text", "") if isinstance(r, dict) else r)
            for r in value.get("runs", []) or []
        )
    if isinstance(value, list):
        return "".join(_env_text(v) for v in value)
    return str(value or "")


def _env_box(node: dict):
    try:
        bb = node.get("bbox") or {}
        x0 = float(bb.get("x", 0.0))
        y0 = float(bb.get("y", 0.0))
        return (x0, y0, x0 + float(bb.get("width", 0.0)), y0 + float(bb.get("height", 0.0)))
    except (TypeError, ValueError, AttributeError):
        return None


def emit_page_layout(layout: PageLayout, nodes: list[dict]) -> dict:
    """Layout envelope over canonical nodes: bands, zones, groups.

    Topology pinned, never coordinates: column bands cluster anchored
    zone left edges with relative weights; zones come from resolve's
    block assignment (table/figure-anchored, text grouped); groups
    bind figure-units (caption pattern + adjacency). Narrow screens
    keep groups together; the linear node order is untouched.
    """
    blocks = [b for b in layout.blocks_in_order() if getattr(b, "section", "body") == "body"]
    _bareas: list[tuple] = []
    for _b in blocks:
        try:
            _bb = tuple(float(v) for v in _b.bbox)
            _area = max(_bb[2] - _bb[0], 0.0) * max(_bb[3] - _bb[1], 0.0)
        except (TypeError, ValueError):
            continue
        _bareas.append((_b, _bb, _area))
    _node_block: dict[str, object] = {}
    for _n in nodes:
        _nb = _env_box(_n)
        if _nb is None:
            continue
        _cx, _cy = (_nb[0] + _nb[2]) / 2.0, (_nb[1] + _nb[3]) / 2.0
        _best, _best_area, _near, _near_d = None, None, None, None
        for _b, _bb, _area in _bareas:
            if _bb[0] <= _cx <= _bb[2] and _bb[1] <= _cy <= _bb[3]:
                if _best_area is None or _area < _best_area:
                    _best, _best_area = _b, _area
            else:
                _dx = max(_bb[0] - _cx, _cx - _bb[2], 0.0)
                _dy = max(_bb[1] - _cy, _cy - _bb[3], 0.0)
                _d = _dx + _dy
                if _near_d is None or _d < _near_d:
                    _near, _near_d = _b, _d
        _host = _best if _best is not None else _near
        if _host is not None:
            _node_block[_n.get("id", "")] = _host
    try:
        _W = float(getattr(layout, "width", 0.0) or 0.0)
        _H = float(getattr(layout, "height", 0.0) or 0.0)
    except (TypeError, ValueError):
        _W = _H = 0.0
    try:
        _med = float(getattr(layout, "grid_med_h", 0.0) or 0.0)
    except (TypeError, ValueError):
        _med = 0.0
    if not _med:
        _med = float(DEGENERATE_MED_H_PT)
    _zones: dict[str, dict] = {}
    for _nid, _b in _node_block.items():
        _zid = str(getattr(_b, "zone_id", "") or "")
        if not _zid:
            continue
        _z = _zones.get(_zid)
        if _z is None:
            _k = getattr(_b, "kind", None)
            _kv = str(getattr(_k, "value", _k))
            _z = {
                "id": _zid,
                "role": (
                    "table-zone"
                    if _kv in {"table", "matrixed-group"}
                    else "figure-zone"
                    if str(_k) == "figure"
                    else "body"
                ),
                "node_ids": [],
            }
            _zones[_zid] = _z
        if _nid not in _z["node_ids"]:
            _z["node_ids"].append(_nid)

    def _zbox(_z):
        _xs0, _ys0, _xs1, _ys1 = [], [], [], []
        for _nid in _z["node_ids"]:
            for _n in nodes:
                if _n.get("id") != _nid:
                    continue
                _nb = _env_box(_n)
                if _nb is None:
                    continue
                _xs0.append(_nb[0])
                _ys0.append(_nb[1])
                _xs1.append(_nb[2])
                _ys1.append(_nb[3])
        if not _xs0:
            return None
        return (min(_xs0), min(_ys0), max(_xs1), max(_ys1))

    _zlist = sorted(
        _zones.values(), key=lambda z: (_zbox(z)[1], _zbox(z)[0]) if _zbox(z) else (0, 0)
    )
    zones = [
        {"id": _z["id"], "role": _z["role"], "node_ids": list(_z["node_ids"])} for _z in _zlist
    ]

    _boxes = [(_z["id"], _zbox(_z)) for _z in _zlist]
    # Column bands cluster ANCHORED zone left edges (table/figure
    # zones have crisp x-starts: DD vs EE, JJ vs KK). Starts within
    # a line pitch share a band; fused full-width nodes join by
    # start without merging bands. Bands may overlap (soft gel);
    # unanchored text zones join the nearest by center below.
    _anchored_ids = {_z["id"] for _z in _zlist if _z["role"] != "body"}
    _starts = sorted(
        (
            (_boxes[_i][1][0], _i)
            for _i in range(len(_boxes))
            if _boxes[_i][0] in _anchored_ids and _boxes[_i][1] is not None
        ),
        key=lambda t: t[0],
    )
    _cbands: list[dict] = []
    _band_of: dict[str, str] = {}
    _cur: list = []
    for _x0, _i in _starts:
        if _cur and _x0 - _cur[-1][0] > _med:
            _xs = [_boxes[_k][1] for _, _k in _cur]
            _bx0 = min(_b[0] for _b in _xs)
            _bx1 = max(_b[2] for _b in _xs)
            _cid = f"c{len(_cbands)}"
            _cbands.append(
                {
                    "id": _cid,
                    "x0": round(_bx0, 1),
                    "x1": round(_bx1, 1),
                    "weight": round((_bx1 - _bx0) / _W, 3) if _W > 0 else 0.0,
                }
            )
            for _, _k in _cur:
                _band_of[_boxes[_k][0]] = _cid
            _cur = []
        _cur.append((_x0, _i))
    if _cur:
        _xs = [_boxes[_k][1] for _, _k in _cur]
        _bx0 = min(_b[0] for _b in _xs)
        _bx1 = max(_b[2] for _b in _xs)
        _cid = f"c{len(_cbands)}"
        _cbands.append(
            {
                "id": _cid,
                "x0": round(_bx0, 1),
                "x1": round(_bx1, 1),
                "weight": round((_bx1 - _bx0) / _W, 3) if _W > 0 else 0.0,
            }
        )
        for _, _k in _cur:
            _band_of[_boxes[_k][0]] = _cid
    if not _cbands and _boxes:
        _allb = [_b for _, _b in _boxes if _b is not None]
        if _allb:
            _x0 = min(_b[0] for _b in _allb)
            _x1 = max(_b[2] for _b in _allb)
            _cbands.append(
                {
                    "id": "c0",
                    "x0": round(_x0, 1),
                    "x1": round(_x1, 1),
                    "weight": round((_x1 - _x0) / _W, 3) if _W > 0 else 0.0,
                }
            )
            for _zid, _b in _boxes:
                _band_of[_zid] = "c0"

    for _zid, _zb in _boxes:
        if _zid in _band_of or _zb is None:
            continue
        _cx = (_zb[0] + _zb[2]) / 2.0
        _best, _best_d = None, None
        for _c in _cbands:
            _d = (
                0.0
                if _c["x0"] <= _cx <= _c["x1"]
                else min(abs(_cx - _c["x0"]), abs(_cx - _c["x1"]))
            )
            if _best_d is None or _d < _best_d:
                _best, _best_d = _c["id"], _d
        if _best is not None:
            _band_of[_zid] = _best
    _cbands.sort(key=lambda c: c["x0"])
    _corder = {c["id"]: n for n, c in enumerate(_cbands)}
    zones = [dict(_z, col=_band_of.get(_z["id"], "")) for _z in zones]
    groups: list[dict] = []
    _gid = 0

    def _new_group(_kind, _ids, _links=None):
        nonlocal _gid
        _g = {
            "id": f"g{_gid}",
            "kind": _kind,
            "node_ids": list(dict.fromkeys(_ids)),
            "links": list(_links or []),
        }
        _gid += 1
        groups.append(_g)
        return _g

    try:
        _pad = figure_pad(_H) if _H > 0 else 0.0
    except Exception:  # noqa: BLE001 — no pad, exact adjacency only
        _pad = 0.0
    _figs = [(n, _env_box(n)) for n in nodes if n.get("content", {}).get("type") == "figure"]
    _grouped: set[str] = set()
    for _fn, _fb in _figs:
        if _fb is None:
            continue
        for _n in nodes:
            if _n.get("content", {}).get("type") != "heading":
                continue
            _t = _env_text(_n.get("content", {}).get("text", ""))
            if not re.match(r"(?i)^(figure|example|table)\s*\d+", _t.strip()):
                continue
            _hb = _env_box(_n)
            if _hb is None:
                continue
            if (
                _hb[0] >= _fb[0] - _pad
                and _hb[1] >= _fb[1] - _pad
                and _hb[2] <= _fb[2] + _pad
                and _hb[3] <= _fb[3] + _pad
            ):
                _new_group("figure-unit", [_fn.get("id", ""), _n.get("id", "")])
                _grouped.add(str(_n.get("id", "")))
                break
            _ov = (
                min(_fb[2], _hb[2]) - max(_fb[0], _hb[0])
                if not (_hb[3] < _fb[1] or _hb[1] > _fb[3])
                else 0.0
            )
            _gap = _hb[1] - _fb[3] if _hb[1] >= _fb[3] else _fb[1] - _hb[3]
            if _ov > 0 and 0 <= _gap <= max(_pad, _med):
                _new_group("figure-unit", [_fn.get("id", ""), _n.get("id", "")])
                _grouped.add(str(_n.get("id", "")))
                break
    # Below-left captions: a Figure/Example/Table line sits under the
    # text measure, not under the art (ap_p0069 'Figure 2.38' at x80
    # vs graph at x156-456, 1.2pt below its bottom edge). Pattern +
    # nearest figure strictly above within two pitches groups them;
    # x plays no role (captions align to text, never to art).
    for _n in nodes:
        if _n.get("content", {}).get("type") != "heading":
            continue
        if str(_n.get("id", "")) in _grouped:
            continue
        _t = _env_text(_n.get("content", {}).get("text", ""))
        if not re.match(r"(?i)^(figure|example|table)\s*\d+", _t.strip()):
            continue
        _hb = _env_box(_n)
        if _hb is None:
            continue
        _best, _best_gap = None, None
        for _fn, _fb in _figs:
            if _fb is None or _fb[3] > _hb[1]:
                continue
            _gap = _hb[1] - _fb[3]
            if _gap < 0 or _gap > 2 * _med:
                continue
            if _best_gap is None or _gap < _best_gap:
                _best, _best_gap = _fn, _gap
        if _best is not None:
            _new_group("figure-unit", [_best.get("id", ""), _n.get("id", "")])
    return {"bands": {"cols": _cbands}, "zones": zones, "groups": groups}
