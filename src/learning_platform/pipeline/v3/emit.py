"""Pipeline 3 emit — layout blocks → canonical node dicts (narrow bridge).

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

from learning_platform.pipeline.v3.models import (
    Block,
    BlockKind,
    Detector,
    PageLayout,
)

from learning_platform.pipeline.v3.markers import STRIP_RE as _BULLET_STRIP_RE


def _new_id() -> str:
    return str(uuid.uuid4())


def _block_group(block_index: int | str) -> str:
    import hashlib

    return "bg-" + hashlib.sha256(f"v3:{block_index}".encode()).hexdigest()[:8]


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
            elif block.kind == BlockKind.BULLET_LIST:
                nodes.append(_list_node(layout, block, group, False, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.HEADING:
                nodes.append(_heading_node(layout, block, group, False, order, column_no=ci))
                order += 1
            elif block.kind == BlockKind.EQUATION_SET:
                for ln in block.lines:
                    nodes.append(_equation_node(layout, ln.text.strip(), ln.bbox, group, True, order, column_no=ci))
                    order += 1
            else:
                text = "\n".join(ln.text for ln in block.lines).strip()
                if text:
                    nodes.append(_paragraph_node(layout, block, group, False, order, text=text, column_no=ci))
                    order += 1
    _assign_layout_rows(layout.page_no, nodes)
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
    — containment is figure/label or cell/table, not a row). Connected
    components become a row: stable ids top-to-bottom, columns left to
    right. Row mates share a block_group so the UI cards them together;
    the row grid itself renders from layout_row/col.
    """
    rects = [_node_rect(n) for n in nodes]

    def peers(r: tuple, s: tuple) -> bool:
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
        # x-overlap means stacked/contained content, never a side-by-side
        # row — this one rule excludes figure/label and cell/table pairs.
        x_ov = min(r[2], s[2]) - max(r[0], s[0])
        return x_ov <= 5.0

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
            if all(peers(r, rects[j]) for j in row if rects[j] is not None):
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
    return {
        "font": {
            "name": span.font or "",
            "size": float(span.size or 0.0),
            "is_bold": bool(span.is_bold),
            "is_italic": bool(span.is_italic),
        },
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
    for li, ln in enumerate(block.lines):
        if li and sep:
            runs.append({"text": sep})
        for s in ln.spans:
            if not s.text:
                continue
            style = _span_style(s)
            md = {"math": True} if _span_is_math(s) else {}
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


def _list_node(layout: PageLayout, block: Block, group: str, anchor: bool, order: int, column_no: int = 0) -> dict:
    # Wrapped continuations (non-bullet lines inside the run) append to the
    # previous item instead of becoming orphan items. Sub-bullets (indented
    # markers) keep their level so the UI can nest them; the level travels
    # in item metadata (assembler flattens it to item_levels, like runs).
    items: list[dict] = []
    for ln in block.lines:
        stripped = _BULLET_STRIP_RE.sub("", ln.text).strip()
        if not stripped:
            continue
        if ln.bullet == "none" and items:
            prev = items[-1]["text"]["runs"]
            if prev and isinstance(prev[-1], dict):
                prev[-1]["text"] = (prev[-1].get("text", "") + " " + stripped).strip()
                continue
        level = 1 if ln.bullet == "sub" else 0
        items.append({"text": {"runs": [{"text": stripped}]}, "checked": None,
                      "metadata": {"level": level}})
    numbered = sum(1 for ln in block.lines if re.match(r"^\s*\(?[0-9a-zA-Z]+[.)]\s+", ln.text))
    style = "numbered" if numbered > len(block.lines) / 2 else "bullet"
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
