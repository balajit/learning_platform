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
                    latex = _equation_latex(ln).strip() or ln.text.strip()
                    nodes.append(_equation_node(layout, latex, ln.bbox, group, True, order, column_no=ci))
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
        for s in _order_shards_after_base(list(ln.spans)):
            if not s.text:
                continue
            style = _span_style(s)
            md = {"math": True} if (_span_is_math(s) or _span_has_math_ink(s)) else {}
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
                     "role": getattr(s, "script_role", "none")})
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

    # Pass 0: marked SUPER-over-SUB stacks are fractions outright.
    # The marks (row-relative displacement + ratio) already proved the
    # geometry at any point size; only same-x0 and vertical touch are
    # re-checked here, in units of the spans themselves. Legacy passes
    # below keep serving unmarked (full-size) ink.
    for i, s in enumerate(toks):
        if i in consumed or s.get("role") != "super" or not s["text"].strip():
            continue
        for j, t in enumerate(toks):
            if j in consumed or j == i or t.get("role") != "sub" or not t["text"].strip():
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
            consumed.add(i)
            consumed.add(j)
            for k in range(min(i, j) + 1, max(i, j)):
                if toks[k]["text"].strip() == "/":
                    consumed.add(k)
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
        for j in range(len(toks)):
            if j in consumed or i == j or not small(toks[j]):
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

    def base_of(k):
        best, best_score = None, None
        for m, t in enumerate(toks):
            if m in consumed or m == k or small(t):
                continue
            if not t["text"].strip():
                continue
            if t["text"].strip() in REL_STOP or t["text"].strip() in ("/", ",", ";", ":"):
                continue
            if group_of.get(m, (None,))[0] is not None and group_of.get(m) != group_of.get(k):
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
        if i in consumed or not small(s):
            continue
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
            if not small(t):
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

    parts: list = []
    for i, s in enumerate(toks):
        if i in fracs:
            parts.append("\\frac{" + render_side(fracs[i]["num"]) + "}{" + render_side(fracs[i]["den"]) + "}")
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
