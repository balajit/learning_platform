"""Chemistry-aware text polish for pagewise deep-capture merges.

Three defects, one module:

1. **Flattened scripts** — ``1s²`` arrives as ``1s 2``.  PyMuPDF span
   geometry (smaller size + raised/lowered baseline) recovers
   superscripts/subscripts as unicode characters, which render correctly
   everywhere with zero downstream changes.
2. **Table/text duplication** — the same grid content appears as a
   ``TableBlock`` *and* as loose text nodes.  Text fully contained in a
   same-page table is dropped.
3. **Diagram label junk** — vector-figure annotations (``k J + e mol``)
   leak into prose.  Short fragments overlapping a figure are demoted to
   figure labels instead of flowing as sentences.

All functions are conservative: when geometry and text do not align, the
input is returned unchanged.
"""

from __future__ import annotations

import logging
import re

_LOG = logging.getLogger(__name__)

_SUPER_MAP = str.maketrans(
    "0123456789+-=()n",
    "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ",
)
_SUB_MAP = str.maketrans(
    "0123456789+-=()aeohklmnpstx",
    "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₕₖₗₘₙₚₛₜₓ",
)

# Reverse maps: script char back to base char (for the no-corruption check).
_SUPER_BACK = {v: k for k, v in _SUPER_MAP.items()}
_SUB_BACK = {v: k for k, v in _SUB_MAP.items()}
_DEMARK_MAP = str.maketrans({**_SUPER_BACK, **_SUB_BACK})

_SENTENCE_RE = re.compile(r"[a-z]{3,}\s+[a-z]{3,}")


_CMP_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2026": "...",
        "\u00a0": " ",
    }
)


def _collapse(value: str) -> str:
    return re.sub(r"\s+", "", value or "").translate(_CMP_MAP)


def _span_script_kind(span: dict, line_size: float, line_base: float) -> str | None:
    """Return 'super'/'sub'/None from span size + baseline offset."""
    size = float(span.get("size", 0) or 0)
    if size <= 0 or line_size <= 0:
        return None
    if size > 0.85 * line_size:
        return None
    bbox = span.get("bbox") or [0, 0, 0, 0]
    base = float(bbox[3])
    if line_base - base > 0.12 * line_size:
        return "super"
    if base - line_base > 0.12 * line_size:
        return "sub"
    # Bottom-aligned small spans: textbook subscripts are often set small
    # on the baseline ("P1", "m3") rather than dropped below it.  Small
    # capitals ("M ass" letterspaced small caps) share this geometry, so
    # only digit runs qualify — letters keep their case-sensitive meaning.
    import re

    if base - line_base > -0.05 * line_size and re.fullmatch(
        r"\d+", str(span.get("text", "") or "").strip()
    ):
        return "sub"
    return None


def _map_chars(text: str, kind: str | None) -> str:
    if kind == "super":
        return text.translate(_SUPER_MAP)
    if kind == "sub":
        return text.translate(_SUB_MAP)
    return text


def recover_line_text(line: dict) -> str | None:
    """Rebuild one PyMuPDF line with scripts marked, or None if unclear."""
    spans = [s for s in line.get("spans", []) if str(s.get("text", ""))]
    if not spans:
        return None
    dominant = max(spans, key=lambda s: len(str(s.get("text", ""))))
    line_size = float(dominant.get("size", 0) or 0)
    line_base = float((dominant.get("bbox") or [0, 0, 0, 0])[3])
    parts: list[str] = []
    prev_x1: float | None = None
    prev_text = ""
    prev_kind: str | None = None
    for span in spans:
        text = str(span.get("text", ""))
        kind = _span_script_kind(span, line_size, line_base)
        mapped = _map_chars(text, kind)
        bbox = span.get("bbox") or [0, 0, 0, 0]
        if prev_x1 is not None and text:
            gap = float(bbox[0]) - prev_x1
            if not prev_text.endswith((" ", "\t")) and not text.startswith((" ", "\t")):
                script_join = (kind is not None or prev_kind is not None) and gap < (
                    0.25 * line_size
                )
                if not script_join and gap > 0.05 * line_size:
                    parts.append(" ")
                elif prev_kind is not None and kind is None and text[:1].isdigit():
                    # Chemistry token boundary: a script terminates its
                    # group and orbital groups open with the shell digit
                    # ("1s²|2s²", never "H₂|O").  Glyphs are glued in the
                    # PDF; the size change is the only separator.
                    parts.append(" ")
        parts.append(mapped)
        prev_x1 = float(bbox[2])
        prev_text = text
        prev_kind = kind
    return "".join(parts)


def recover_node_text(page: object, bbox_points: tuple, text: str) -> str:
    """Re-mark scripts in *text* using span geometry inside *bbox_points*."""
    if not text or not text.strip():
        return text
    x0, y0, x1, y1 = bbox_points
    pad = 2.0
    lines: list[dict] = []
    try:
        blocks = page.get_text("dict").get("blocks", [])  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 — geometry unavailable; keep original
        return text
    for block in blocks:
        for line in block.get("lines", []):
            lb = line.get("bbox") or [0, 0, 0, 0]
            if lb[2] < x0 - pad or lb[0] > x1 + pad or lb[3] < y0 - pad or lb[1] > y1 + pad:
                continue
            lines.append(line)
    if not lines:
        return text
    lines.sort(
        key=lambda ln: (float(ln.get("bbox", [0] * 4)[1]), float(ln.get("bbox", [0] * 4)[0]))
    )
    rebuilt = _join_lines([recover_line_text(ln) for ln in lines])
    if not rebuilt:
        return text
    # Safety: mapped back to base chars, the rebuild must equal the input
    # (also demarked, so already-polished rows can still gain spacing).
    # Span geometry then owns spacing: Docling inserts phantom spaces at
    # size changes ("1s 2"), while glyph gaps show script glue ("1s²")
    # versus real word gaps ("2s² 2p²").
    demarked = rebuilt.translate(_DEMARK_MAP)
    if _collapse(demarked) != _collapse(text.translate(_DEMARK_MAP)):
        # Tolerant path: the region stream carries bullets Docling strips
        # ("• Flow Rate (m 3 /s)") and phantom spacing around size changes.
        # When the char sequences match ignoring bullets and all spacing,
        # the rebuild is the same text with true spacing and scripts.
        if _nospace_match(demarked, text.translate(_DEMARK_MAP)):
            return rebuilt
        return text
    return rebuilt


def _nospace_match(rebuilt: str, original: str) -> bool:
    """True when *rebuilt* is *original* up to bullets and spacing.

    Strips leading bullet glyphs (the region stream keeps "•" markers that
    list items drop) and compares with all whitespace removed.  Character
    identity is still exact — only bullets and spacing may differ — so a
    match cannot scramble text, it only adopts the geometry's spacing and
    script marks.
    """
    import re

    stripped = re.sub(r"^[•○●·▪►\-–—\s]+", "", rebuilt)
    nospace = lambda s: re.sub(r"\s+", "", s)
    return bool(nospace(stripped)) and nospace(stripped) == nospace(original)


def recover_table_cells(
    page: object, table_bbox: tuple, cell_texts: list[str]
) -> list[str | None]:
    """Re-mark scripts in table cells via the table region's span stream."""
    try:
        char_stream = _region_char_stream(page, table_bbox)
    except Exception:  # noqa: BLE001 — keep original cells
        return [None] * len(cell_texts)
    if not char_stream:
        return [None] * len(cell_texts)
    plain = "".join(ch for ch, _, _ in char_stream)
    out: list[str | None] = []
    cursor = 0
    for cell in cell_texts:
        target = _collapse(cell)
        if not target:
            out.append(None)
            continue
        match_at = _find_subsequence(plain, target, cursor)
        if match_at is None:
            match_at = _find_subsequence(plain, target, 0)
        if match_at is None:
            out.append(None)
            continue
        start, end = match_at
        kinds = [kind for _, kind, _ in char_stream[start:end]]
        out.append(_apply_kinds(cell, kinds))
        cursor = end
    return out


def _apply_kinds(original: str, kinds: list[str | None]) -> str:
    """Re-emit *original* (spacing intact), marking chars per *kinds*."""
    out: list[str] = []
    ki = 0
    for ch in original:
        if ch.strip() and ki < len(kinds):
            out.append(_mark_char(ch, kinds[ki]))
            ki += 1
        else:
            out.append(ch)
    return "".join(out)


def _join_lines(parts: list[str | None]) -> str:
    """Join line texts, folding line-break hyphenation (``configu-ration``).

    A trailing hyphen joins with the next line when the next line opens
    with a lowercase letter.  Real compounds (``electron-dot``) keep
    their hyphen: the hyphen there is mid-line, not trailing.
    """
    texts = [p for p in parts if p]
    if not texts:
        return ""
    out = [texts[0]]
    for prev, cur in zip(texts, texts[1:], strict=False):
        stripped = cur.lstrip()
        if prev.endswith(("-", "\u00ad")) and stripped[:1].islower():
            out[-1] = out[-1][:-1] + stripped
        else:
            out.append(cur)
    return " ".join(out)


def _region_char_stream(page: object, bbox_points: tuple) -> list[tuple[str, str | None, dict]]:
    """Flattened (char, script-kind, span) stream for a region, in order."""
    x0, y0, x1, y1 = bbox_points
    pad = 2.0
    stream: list[tuple[str, str | None, dict]] = []
    blocks = page.get_text("dict").get("blocks", [])  # type: ignore[union-attr]
    lines: list[dict] = []
    for block in blocks:
        for line in block.get("lines", []):
            lb = line.get("bbox") or [0, 0, 0, 0]
            if lb[2] < x0 - pad or lb[0] > x1 + pad or lb[3] < y0 - pad or lb[1] > y1 + pad:
                continue
            lines.append(line)
    lines.sort(
        key=lambda ln: (float(ln.get("bbox", [0] * 4)[1]), float(ln.get("bbox", [0] * 4)[0]))
    )
    for line in lines:
        spans = [s for s in line.get("spans", []) if str(s.get("text", ""))]
        if not spans:
            continue
        dominant = max(spans, key=lambda s: len(str(s.get("text", ""))))
        line_size = float(dominant.get("size", 0) or 0)
        line_base = float((dominant.get("bbox") or [0, 0, 0, 0])[3])
        for span in spans:
            kind = _span_script_kind(span, line_size, line_base)
            for ch in str(span.get("text", "")):
                if ch.strip():
                    stream.append((ch, kind, span))
    return stream


def _find_subsequence(haystack: str, needle: str, start: int) -> tuple[int, int] | None:
    idx = haystack.find(needle, start)
    if idx < 0:
        return None
    return idx, idx + len(needle)


def _mark_char(ch: str, kind: str | None) -> str:
    return _map_chars(ch, kind)


def polish_page_nodes(page: object, nodes: list[dict]) -> list[dict]:
    """Apply script recovery, table dedup, and figure-label demotion.

    *page* is the matching batch-PDF page (same geometry as the source).
    Operates on dumped canonical node dicts; returns the polished list.
    """
    # 0. Recover scripts across line-fragment clusters (shattered lines
    #    keep base and script in separate nodes — per-node recovery alone
    #    can never rejoin them).
    recover_cluster_scripts(page, nodes)

    # 1. Script recovery for text-bearing nodes and table cells.
    for node in nodes:
        if not isinstance(node, dict):
            continue
        box = _node_box(node)
        if box is None:
            continue
        content = node.get("content", {})
        ctype = content.get("type")
        if ctype in ("paragraph", "text_item", "text", "heading", "equation", "list"):
            _recover_content_text(page, box, content)
        elif ctype in ("code", "code_block"):
            code = _node_code_text(content)
            if code.strip():
                marked = recover_node_text(page, box, code)
                if marked == code:
                    marked = _fallback_math_scripts(code)
                if marked != code:
                    content["code"] = marked
        elif ctype == "table":
            _recover_table_block(page, box, content)

    # 2. Drop prose fully contained in same-page tables.
    table_texts: list[str] = []
    for node in nodes:
        if isinstance(node, dict) and node.get("content", {}).get("type") == "table":
            table_texts.extend(_table_strings(node["content"]))
    nodes = drop_table_duplicates(nodes, table_texts)

    # 2b. Drop exact-duplicate prose (Docling sometimes emits the same
    # paragraph twice at different positions).
    nodes = drop_exact_duplicates(nodes)

    # 2b2. Sanitize equations: drop OCR-crumb "equations" (digit-only
    # fragments Docling split off real math) and collapse dot-leader
    # filler runs (U_g's 20x "\cdot \quad" pairs) to a single \cdots.
    nodes = sanitize_equations(nodes)

    # 2b2b. Remap math-like code blocks (Docling labels red-ink FRQ
    # derivations as CodeItem: "slope =", "M =").  As CodeBlocks they
    # render as Copy boxes and shatter formulas; as equations they join
    # the math flow.  Runs on dumped dicts so re-polish fixes old rows.
    nodes = remap_math_code_blocks(nodes)

    # 2b2c. Spaceless OCR blobs: Docling's picture-crop OCR drops spaces
    # ("Thestudentscreateagraphwith"), duplicating body prose as glued
    # shards.  Without spaces the sentence check can't recognize prose,
    # so the demote passes would file them as figure labels, and the
    # promote pass would mistake slope-bearing blobs for equations.
    # Drop them FIRST: glued blobs are never good labels, and the spaced
    # originals stay in the flow.  Restricted to picture-parented
    # fragments — chemistry tokens ("1s²2s²") and spaced prose untouched.
    nodes = drop_spaceless_ocr_blobs(nodes)

    # 2b2d. Cross-type math dedup ("5Mg" as text + "5Mg" as equation are
    # the same OCR'd formula twice, not two facts), same-line math
    # coalescing ("Fr=" + "6sin₀" on one visual line rejoin) and
    # lone-fragment promotion ("slope =", "= 7.9N", "6sin₀" render as
    # math, not scattered prose shards).
    nodes = drop_cross_type_math_duplicates(nodes)
    nodes = coalesce_math_fragments(nodes)
    nodes = promote_lone_math_fragments(nodes)

    # 2b3. Flag vector-struck content (Word strikethroughs, \cancel
    # slashes) so mis-OCRed cancelled terms are marked, not trusted.
    try:
        mark_struck_nodes(page, nodes)
    except Exception:  # noqa: BLE001 — strike marking is best-effort
        _LOG.debug("strike marking failed; continuing unmarked")

    # 2c. Column-major reading order (multi-column pages otherwise
    # interleave: left-column captions land after right-column prose).
    nodes = order_columns(nodes)

    # 2c2. Rejoin wrapped diagram annotations split across OCR lines
    # (``Second y`` / ``For`` / ``projectile``) so the demote passes and
    # note assembly see one fragment, not four.
    nodes = coalesce_label_fragments(nodes)

    # 3. Layout structure: multi-column regions as tables (order- and
    # spacing-preserving), ruled/filled boxes as note boxes.  Runs before
    # demote so note captions are still present as text.
    from learning_platform.pipeline.pagewise.layout import layout_page

    try:
        nodes = layout_page(page, nodes)
    except Exception:  # noqa: BLE001 — layout is best-effort
        _LOG.debug("layout failed for page; keeping polished nodes")

    # 4. Demote diagram-label fragments onto their figure.
    nodes = demote_figure_labels(nodes)

    # 5. Demote picture-parented text (graphic-embedded nav buttons like
    # CONTENTS, equation fragments, diagram labels) onto figures.
    nodes = demote_picture_children(nodes)

    # 6. Block groups: stamp spatially-coherent content groups (figure +
    # caption/labels/adjacent equations, derivation chains) so the UI can
    # render them as one card instead of scattered rows.
    try:
        nodes = assign_block_groups(nodes)
    except Exception:  # noqa: BLE001 — grouping is additive, never blocks
        _LOG.debug("block grouping failed; continuing ungrouped")
    return nodes


def recover_list_items(page: object, box: tuple, item_texts: list[str]) -> list[str]:
    """Recover scripts per list item via line-to-item assignment.

    A list box spans many lines (plus occasionally a neighbor's inline
    equation), so recovering the whole box against one item always fails
    the identity check and subscripts (``P1``, ``m 3 /s``) survive.  Each
    item instead claims the contiguous run of region lines it best
    matches (ratio >= 0.8, each line claimed once) and is recovered from
    that subset only.  Unmatched items keep their original text — the
    identity guard still forbids scrambling.
    """
    import difflib

    if not item_texts or not any(t.strip() for t in item_texts):
        return item_texts
    try:
        blocks = page.get_text("dict").get("blocks", [])  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 — geometry unavailable; keep original
        return item_texts
    x0, y0, x1, y1 = box
    pad = 2.0
    lines: list[tuple[tuple, str]] = []
    for block in blocks:
        for line in block.get("lines", []):
            lb = line.get("bbox") or [0, 0, 0, 0]
            if lb[2] < x0 - pad or lb[0] > x1 + pad or lb[3] < y0 - pad or lb[1] > y1 + pad:
                continue
            text = "".join(str(s.get("text", "")) for s in line.get("spans", []))
            if text.strip():
                lines.append((tuple(lb), text))
    lines.sort(key=lambda ln: (ln[0][1], ln[0][0]))
    if not lines:
        return item_texts

    def coll(s: str) -> str:
        return _collapse(s.translate(_DEMARK_MAP))

    claimed = [False] * len(lines)
    out = list(item_texts)
    for idx, item in enumerate(item_texts):
        target = coll(item)
        if not target:
            continue
        best: tuple[float, int, int] | None = None
        for start in range(len(lines)):
            if claimed[start]:
                continue
            run = ""
            for end in range(start, len(lines)):
                if claimed[end]:
                    break
                run += (" " if run else "") + coll(lines[end][1])
                ratio = difflib.SequenceMatcher(None, target, run).ratio()
                if best is None or ratio > best[0]:
                    best = (ratio, start, end)
                if ratio >= 0.99:
                    break
        if best is None or best[0] < 0.8:
            continue
        _, start, end = best
        for k in range(start, end + 1):
            claimed[k] = True
        boxes = [lines[k][0] for k in range(start, end + 1)]
        union = (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
        marked = recover_node_text(page, union, item)
        if marked != item and _nospace_match(
            marked.translate(_DEMARK_MAP), item.translate(_DEMARK_MAP)
        ):
            out[idx] = marked
    return out


def _line_angle_deg(items: list) -> float | None:
    """Angle of a single-segment drawing line in degrees, or None."""
    import math

    if len(items) != 1:
        return None
    first = items[0]
    if not first or first[0] != "l" or len(first) < 3:
        return None
    p0, p1 = first[1], first[2]
    dx, dy = p1.x - p0.x, p1.y - p0.y
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return None
    return abs(math.degrees(math.atan2(dy, dx)))


def mark_struck_nodes(page: object, nodes: list[dict]) -> int:
    """Flag nodes crossed by strikethrough/cancel strokes.

    Native-digital PDFs draw Word strikethroughs (full-width horizontal
    mid-band lines) and LaTeX ``\\cancel`` slashes (diagonals) as vector
    paths.  When such a stroke crosses a text/equation node's middle third
    the content is struck in the original — OCR typically misreads it
    (struck ``ρ`` becomes ``R``, ``½`` becomes ``2``), so the node is
    marked ``struck_through: true`` instead of being silently trusted.
    Short horizontal rules (fraction vincula, table rules at cell edges)
    never qualify: horizontals must span most of the node width, and only
    diagonals of real length count.
    """
    try:
        drawings = page.get_drawings()  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 — no vector layer; nothing to mark
        return 0
    strokes: list[tuple] = []
    for d in drawings or []:
        angle = _line_angle_deg(d.get("items", []))
        if angle is None:
            continue
        r = d.get("rect")
        if r is None:
            continue
        strokes.append((float(r.x0), float(r.y0), float(r.x1), float(r.y1), angle))
    if not strokes:
        return 0
    marked = 0
    for node in nodes:
        if not isinstance(node, dict):
            continue
        if node.get("content", {}).get("type") not in (
            "text_item",
            "paragraph",
            "text",
            "heading",
            "equation",
            "list",
        ):
            continue
        box = _node_box(node)
        if box is None:
            continue
        x0, y0, x1, y1 = box
        width = x1 - x0
        height = y1 - y0
        if width <= 0 or height <= 0:
            continue
        mid_lo, mid_hi = y0 + height / 3.0, y0 + 2.0 * height / 3.0
        struck = False
        for sx0, sy0, sx1, sy1, angle in strokes:
            if sy1 < mid_lo or sy0 > mid_hi:
                continue
            if sx1 < x0 or sx0 > x1:
                continue
            if angle < 10.0:
                # Horizontal: only full-width mid-band rules (Word-style
                # strikethrough).  Fraction bars and cell rules are short
                # or edge-placed.
                if (min(sx1, x1) - max(sx0, x0)) > 0.7 * width and y0 + height * 0.4 < (
                    sy0 + sy1
                ) / 2 < y0 + height * 0.6:
                    struck = True
                    break
            elif (sx1 - sx0) > 0.25 * width:
                # Diagonal cancel slash of real length.
                struck = True
                break
        if struck:
            node.setdefault("metadata", {})["struck_through"] = True
            marked += 1
    return marked


def assign_block_groups(nodes: list[dict]) -> list[dict]:
    """Stamp spatially-coherent block groups for UI co-rendering.

    The UI renders a flat node list, so a figure, its caption/labels and
    the adjacent derivation scatter into unrelated rows (diagram words
    like ``Spring Scale`` land pages away from the diagram).  Nodes that
    are vertically adjacent (gap under ~2.5 lines) or overlap a common
    figure region share one ``metadata.block_group`` id; the figure (or
    first equation/table of the run) is marked ``block_group_anchor``.
    Headings, tables and figures start a new group after closing the
    previous one, so groups track the original visual blocks (``Figure
    2`` + apparatus + ``Table 1`` stay distinct).  Additive metadata
    only — reading order and content are untouched.
    """
    import uuid as _uuid

    if not nodes:
        return nodes
    boxes = [_node_box(n) if isinstance(n, dict) else None for n in nodes]
    heights = sorted(b[3] - b[1] for b in boxes if b is not None and b[3] > b[1])
    med_h = heights[len(heights) // 2] if heights else 12.0
    med_h = med_h or 12.0
    gap_tol = 2.5 * med_h

    def anchor_type(node: dict) -> str:
        return str(node.get("content", {}).get("type", ""))

    group_id: str | None = None
    group_last_bottom: float | None = None
    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            continue
        ctype = anchor_type(node)
        box = boxes[idx]
        if group_id is None or ctype in ("heading", "table", "figure", "page_break"):
            group_id = f"bg-{_uuid.uuid4().hex[:8]}"
            group_last_bottom = None
        else:
            gap: float | None = None
            if box is not None and group_last_bottom is not None:
                gap = box[1] - group_last_bottom
            if gap is not None and gap > gap_tol:
                group_id = f"bg-{_uuid.uuid4().hex[:8]}"
                group_last_bottom = None
        meta = node.setdefault("metadata", {})
        if group_id is not None and "block_group" not in meta:
            meta["block_group"] = group_id
        if box is not None:
            group_last_bottom = (
                box[3] if group_last_bottom is None else max(group_last_bottom, box[3])
            )
    # Mark one anchor per group: prefer figure, else table, else equation.
    by_group: dict[str, list[int]] = {}
    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            continue
        gid = (node.get("metadata", {}) or {}).get("block_group")
        if isinstance(gid, str):
            by_group.setdefault(gid, []).append(idx)
    for gid, members in by_group.items():
        anchor = members[0]
        for rank in ("figure", "table", "equation"):
            for m in members:
                n = nodes[m]
                if isinstance(n, dict) and n.get("content", {}).get("type") == rank:
                    anchor = m
                    break
            else:
                continue
            break
        anchor_node = nodes[anchor]
        if isinstance(anchor_node, dict):
            anchor_node.setdefault("metadata", {})["block_group_anchor"] = True
            anchor_node["metadata"].setdefault("block_group_role", "anchor")
    return nodes


def _recover_content_text(page: object, box: tuple, content: dict) -> None:
    if content.get("type") == "equation":
        latex = content.get("latex", "")
        if isinstance(latex, str) and latex.strip():
            marked = recover_node_text(page, box, latex)
            if marked == latex:
                marked = _fallback_math_scripts(latex)
            if marked != latex:
                content["latex"] = marked
        return
    if content.get("type") == "list":
        items = content.get("items", [])
        texts = []
        for item in items:
            runs = (item.get("text") or {}).get("runs", [])
            texts.append("".join(r.get("text", "") for r in runs if isinstance(r, dict)))
        if not any(t.strip() for t in texts):
            return
        try:
            recovered = recover_list_items(page, box, texts)
        except Exception:  # noqa: BLE001 — per-item recovery is best-effort
            return
        if recovered == texts:
            return
        for item, new_text in zip(items, recovered, strict=False):
            if new_text == "".join(
                r.get("text", "")
                for r in (item.get("text") or {}).get("runs", [])
                if isinstance(r, dict)
            ):
                continue
            _set_node_text({"content": item}, new_text)
        return
    runs = (content.get("text") or {}).get("runs", [])
    texts = [r.get("text", "") for r in runs if isinstance(r, dict)]
    if not any(t.strip() for t in texts):
        return
    joined = "".join(texts)
    marked = recover_node_text(page, box, joined)
    if marked == joined and len(joined.strip()) < 60 and not _SENTENCE_RE.search(joined):
        # Raster/handwritten math shards ("y2-y1") in plain text nodes:
        # same-size subscripts defeat geometry, so the digit fallback
        # owns them.  Prose sentences are excluded above.
        marked = _fallback_math_scripts(joined)
    if marked != joined:
        _redistribute_runs(runs, marked)


def _redistribute_runs(runs: list, new_text: str) -> None:
    """Spread *new_text* across runs proportionally (markers may shift length)."""
    total = sum(len(str(r.get("text", ""))) for r in runs if isinstance(r, dict))
    if total <= 0:
        return
    pos = 0
    for i, run in enumerate(runs):
        if not isinstance(run, dict):
            continue
        if i == len(runs) - 1:
            run["text"] = new_text[pos:]
        else:
            share = max(1, round(len(str(run.get("text", ""))) / total * len(new_text)))
            run["text"] = new_text[pos : pos + share]
            pos += share


def _recover_table_block(page: object, box: tuple, content: dict) -> None:
    rows = content.get("rows", [])
    cell_texts: list[str] = []
    cells: list[dict] = []
    for row in rows:
        for cell in row.get("cells", []):
            runs = cell.get("content", []) if isinstance(cell, dict) else []
            text = "".join(r.get("text", "") for r in runs if isinstance(r, dict))
            cell_texts.append(text)
            cells.append(cell)
    marked = recover_table_cells(page, box, cell_texts)
    for cell, new in zip(cells, marked, strict=True):
        runs = cell.get("content", []) if isinstance(cell, dict) else []
        if new is not None and new != "".join(
            r.get("text", "") for r in runs if isinstance(r, dict)
        ):
            _redistribute_runs(runs, new)
    headers = content.get("headers", [])
    if headers:
        hmarked = recover_table_cells(page, box, [str(h) for h in headers])
        content["headers"] = [
            new if new is not None else old for old, new in zip(headers, hmarked, strict=False)
        ]


def _table_strings(content: dict) -> list[str]:
    out: list[str] = list(content.get("headers", []) or [])
    for row in content.get("rows", []):
        for cell in row.get("cells", []):
            runs = cell.get("content", []) if isinstance(cell, dict) else []
            out.append("".join(r.get("text", "") for r in runs if isinstance(r, dict)))
    return out


def drop_table_duplicates(nodes: list[dict], table_texts: list[str]) -> list[dict]:
    """Drop text nodes fully contained in same-page table content."""
    if not table_texts:
        return nodes
    corpus = _collapse(" ".join(table_texts))
    if not corpus:
        return nodes
    kept: list[dict] = []
    for node in nodes:
        content = node.get("content", {}) if isinstance(node, dict) else {}
        if content.get("type") in ("text_item", "paragraph", "text"):
            text = _node_plain_text(content)
            if len(_collapse(text)) >= 10 and _collapse(text) in corpus:
                continue
        kept.append(node)
    return kept


def recover_cluster_scripts(page: object, nodes: list[dict]) -> None:
    """Re-mark scripts across same-line text nodes, redistributing in place.

    Node ids are preserved (annotations reference them); only run texts
    change.  Clusters are y-bands split on wide x-gaps (column breaks).
    """
    cands: list[dict] = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        if node.get("content", {}).get("type") not in (
            "paragraph",
            "text_item",
            "text",
            "heading",
        ):
            continue
        box = _node_box(node)
        text = _node_plain_text(node.get("content", {}))
        if box is None or not text.strip():
            continue
        cands.append(node)
    if len(cands) < 2:
        return
    heights = sorted(_box_height(_node_box(n)) for n in cands)
    med_h = heights[len(heights) // 2] or 1.0
    ordered = sorted(cands, key=lambda n: (_box_y0(_node_box(n)), _box_x0(_node_box(n))))
    groups: list[list[dict]] = []
    for node in ordered:
        box = _node_box(node) or (0, 0, 0, 0)
        prev_y0 = _box_y0(_node_box(groups[-1][0])) if groups else None
        if groups and prev_y0 is not None and abs(box[1] - prev_y0) <= 0.5 * med_h:
            groups[-1].append(node)
        else:
            groups.append([node])
    for group in groups:
        _recover_group(page, group, med_h)


def _box_height(box: tuple | None) -> float:
    return (box[3] - box[1]) if box else 0.0


def _box_y0(box: tuple | None) -> float:
    return box[1] if box else 0.0


def _box_x0(box: tuple | None) -> float:
    return box[0] if box else 0.0


def _recover_group(page: object, group: list[dict], med_h: float) -> None:
    by_x = sorted(group, key=lambda n: ((_node_box(n)) or (0, 0, 0, 0))[0])
    # Split column breaks: wide gaps start a new line-group.
    lines: list[list[dict]] = [[by_x[0]]]
    for node in by_x[1:]:
        prev_box = _node_box(lines[-1][-1]) or (0, 0, 0, 0)
        box = _node_box(node) or (0, 0, 0, 0)
        if box[0] - prev_box[2] > 1.0 * med_h:
            lines.append([node])
        else:
            lines[-1].append(node)
    for line_nodes in lines:
        if len(line_nodes) < 2:
            continue
        boxes = [(_node_box(n) or (0, 0, 0, 0)) for n in line_nodes]
        union = (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
        # Tight join: node boundaries carry no spacing info (single-node
        # text keeps per-node spacing from geometry).
        joined = "".join(_node_plain_text(n.get("content", {})) for n in line_nodes)
        marked = recover_node_text(page, union, joined)
        if marked == joined:
            continue
        _redistribute_text(line_nodes, joined, marked)


def _redistribute_text(nodes: list[dict], joined: str, marked: str) -> None:
    """Write *marked* back across nodes proportionally to collapsed length."""
    collapsed_lengths = [len(_collapse(_node_plain_text(n.get("content", {})))) for n in nodes]
    total = sum(collapsed_lengths)
    if total <= 0:
        return
    # Map collapsed-char positions (whitespace-insensitive) to marked chars.
    # Nodes were space-joined; restore one separator between neighbours.
    marked_chars = list(marked)
    pos = 0
    last = len(nodes) - 1
    for idx, (node, clen) in enumerate(zip(nodes, collapsed_lengths, strict=False)):
        if clen <= 0:
            continue
        share = max(1, round(clen / total * sum(1 for _ in _collapse(marked))))
        # Walk marked chars, skipping whitespace, taking `share` non-space chars.
        taken: list[str] = []
        taken_collapsed = 0
        while pos < len(marked_chars) and taken_collapsed < share:
            ch = marked_chars[pos]
            pos += 1
            taken.append(ch)
            if ch.strip():
                taken_collapsed += 1
        # Absorb immediately following whitespace.
        while pos < len(marked_chars) and not marked_chars[pos].strip():
            taken.append(marked_chars[pos])
            pos += 1
        text = "".join(taken)
        if idx == 0:
            text = text.lstrip()
        if idx == last:
            text = text.rstrip()
        _set_node_text(node, text)


def _set_node_text(node: dict, text: str) -> None:
    content = node.get("content", {})
    runs_holder = content.get("text", {})
    if isinstance(runs_holder, dict) and isinstance(runs_holder.get("runs"), list):
        runs = runs_holder["runs"]
        _redistribute_runs(runs, text)
    elif isinstance(content.get("text"), str):
        content["text"] = text


def _node_plain_text(content: dict) -> str:
    text = content.get("text", "")
    if isinstance(text, str):
        return text
    if isinstance(text, dict):
        runs = text.get("runs", [])
        return "".join(r.get("text", "") for r in runs if isinstance(r, dict))
    return ""


def _dedup_text(content: dict) -> str:
    """Comparable text for any content type (lists join items, tables join cells)."""
    ctype = content.get("type")
    if ctype == "list":
        parts = []
        for item in content.get("items", []) or []:
            if not isinstance(item, dict):
                continue
            text = item.get("text", "")
            if isinstance(text, dict):
                runs = text.get("runs", [])
                text = "".join(r.get("text", "") for r in runs if isinstance(r, dict))
            if text:
                parts.append(str(text))
        return " ".join(parts)
    if ctype == "table":
        return " ".join(_table_strings(content))
    return _node_plain_text(content)


def drop_exact_duplicates(nodes: list[dict]) -> list[dict]:
    """Drop repeated nodes with identical content (same page).

    Adapter output lists every node top-level and relinked under its
    parent, so pre-polish lists still carry nested copies (flatten dedupes
    by id, but belt-and-braces here); OCR/shard passes also repeat
    formulas and figures.  The key covers every content type: prose by
    collapsed text + box, lists by joined items, equations by collapsed
    latex, figures by source ref + box.
    """
    seen: set[tuple] = set()
    kept: list[dict] = []
    for node in nodes:
        content = node.get("content", {}) if isinstance(node, dict) else {}
        ctype = content.get("type")
        box = _node_box(node)
        geo = (
            (
                round(box[0], 1),
                round(box[1], 1),
                round(box[2], 1),
                round(box[3], 1),
            )
            if box
            else None
        )
        if ctype in ("text_item", "paragraph", "text", "heading", "list", "table"):
            text = _collapse(_dedup_text(content))
            # Byte-identical repeats (same text + same box) are always
            # junk, even when short ("Objectives" emitted twice at one spot).
            key = (ctype, text, geo)
            if text and key in seen:
                continue
            if text and (geo is not None or len(text) > 20):
                seen.add(key)
        elif ctype == "equation":
            latex = _collapse(str(content.get("latex") or ""))
            key = (ctype, latex, geo)
            if latex and key in seen:
                continue
            if latex:
                seen.add(key)
        elif ctype == "figure":
            meta = node.get("metadata", {}) if isinstance(node, dict) else {}
            ref = str(meta.get("docling_self_ref") or "")
            key = (ctype, ref, geo)
            # Only dedupe when the figure is identifiable; two genuinely
            # distinct figures without refs or boxes must both survive.
            if (ref or geo is not None) and key in seen:
                continue
            if ref or geo is not None:
                seen.add(key)
        elif ctype in ("page_header", "page_footer"):
            text = _collapse(_dedup_text(content))
            key = (ctype, text)
            if text and key in seen:
                continue
            if text:
                seen.add(key)
        kept.append(node)
    return kept


def sanitize_equations(nodes: list[dict]) -> list[dict]:
    """Drop OCR-crumb equations and collapse dot-leader filler runs.

    Docling's formula detector fires on page numbers, subscript shards and
    leader dots inside raster images ("1 1 2 2", "U_g = ... \\cdot \\quad
    \\cdot \\quad ...").  Crumbs with no letters and no math operators carry
    no meaning — drop them.  Runs of 4+ ``\\cdot``/``\\quad`` fillers are
    dot leaders, not math — collapse to one ``\\cdots``.
    """
    import re

    kept: list[dict] = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        content = node.get("content", {})
        if content.get("type") != "equation":
            kept.append(node)
            continue
        latex = str(content.get("latex") or "")
        collapsed = re.sub(r"(?:\\cdot|\\quad)(?:\s*(?:\\cdot|\\quad)){3,}", r"\\cdots", latex)
        if collapsed != latex:
            content = dict(content, latex=collapsed)
            node = dict(node, content=content)
            latex = collapsed
        nospace = re.sub(r"\s+", "", latex)
        if nospace and len(nospace) < 30 and re.fullmatch(r"[\d.,;:'\"()\-+]+", nospace):
            continue
        kept.append(node)
    return kept


def _node_code_text(content: dict) -> str:
    code = content.get("code", "")
    return code if isinstance(code, str) else ""


def _looks_like_math_code_text(text: str) -> bool:
    """Dict-level twin of the mapper's CodeItem heuristic (re-polish path)."""
    import re

    if not text or not text.strip():
        return False
    t = text.strip()
    if len(t) > 200:
        return False
    if re.search(
        r"(?m)^\s*(def |import |from |return |class |function |const |let |var |#include|//|->|```)",
        t,
    ):
        return False
    if re.search(r"[{};\"]", t):
        return False
    if "=" in t:
        return True
    return bool(re.search(r"\b(sin|cos|tan|slope)\b", t))


def remap_math_code_blocks(nodes: list[dict]) -> list[dict]:
    """Convert math-like code dicts to equation dicts (in place shape)."""
    out = []
    for node in nodes:
        if not isinstance(node, dict):
            out.append(node)
            continue
        content = node.get("content", {})
        if content.get("type") in ("code", "code_block") and _looks_like_math_code_text(
            _node_code_text(content)
        ):
            node = dict(node)
            node["content"] = {
                "type": "equation",
                "latex": _node_code_text(content),
                "is_block": True,
            }
        out.append(node)
    return out


def _is_math_fragment(node: dict) -> bool:
    if not isinstance(node, dict):
        return False
    content = node.get("content", {})
    ctype = content.get("type")
    if ctype == "equation":
        return True
    if ctype in ("code", "code_block") and _looks_like_math_code_text(_node_code_text(content)):
        return True
    if ctype in ("text_item", "paragraph", "text"):
        import re

        t = _node_plain_text(content).strip()
        if not t or len(t) > 60:
            return False
        if "=" in t:
            return True
        if re.search(r"\b(sin|cos|tan|slope)\b", t):
            return True
        # Bare variable+number shards ("FT", "5Mg", "6sin") split off a
        # formula — letters/digits/operators only, no sentence.
        if re.fullmatch(r"[A-Za-z0-9α-ωΑ-ΩθμρΔ×·\-+/*^_() .]+", t) and re.search(
            r"[A-Za-zα-ωΑ-ΩθμρΔ]", t
        ):
            return not bool(_SENTENCE_RE.search(t))
    return False


def drop_cross_type_math_duplicates(nodes: list[dict]) -> list[dict]:
    """Drop same-formula repeats regardless of node type.

    Docling emits one formula several ways (``5Mg`` as text_item *and*
    as equation); the type-aware exact dedup keeps both, so the UI shows
    the formula twice.  Collapsed latex/text equality means same formula
    — keep the first (prefer equation), drop repeats.
    """
    seen: set[str] = set()
    kept: list[dict] = []
    for node in nodes:
        if isinstance(node, dict) and _is_math_fragment(node):
            content = node.get("content", {})
            raw = (
                str(content.get("latex", ""))
                if content.get("type") == "equation"
                else (
                    _node_code_text(content)
                    if content.get("type") in ("code", "code_block")
                    else _node_plain_text(content)
                )
            )
            key = _collapse(raw.translate(_DEMARK_MAP))
            if key and key in seen:
                continue
            if key:
                seen.add(key)
        kept.append(node)
    return kept


def coalesce_math_fragments(nodes: list[dict]) -> list[dict]:
    """Rejoin one visual line of shattered math into a single equation.

    Handwritten/red-ink formulas OCR as shards (``FT`` / ``=`` /
    ``5Mg/6sin``) on the same y-band with small x-gaps.  Consecutive
    math fragments sharing a line merge (space-joined, union box); the
    survivor becomes an equation.  Distinct lines never merge (different
    y-bands), and runs without a relation/operator never merge (avoids
    gluing ``Slope`` + ``Axle`` diagram labels into fake math).
    """
    import re

    if len(nodes) < 2:
        return nodes
    heights = sorted(
        (_node_box(n) or (0, 0, 0, 10))[3] - (_node_box(n) or (0, 0, 0, 10))[1]
        for n in nodes
        if isinstance(n, dict) and _node_box(n) is not None
    )
    med_h = heights[len(heights) // 2] if heights else 10.0
    med_h = med_h or 10.0
    out: list[dict] = []
    i = 0
    while i < len(nodes):
        node = nodes[i]
        if not (isinstance(node, dict) and _is_math_fragment(node)):
            out.append(node)
            i += 1
            continue
        run = [i]
        j = i + 1
        while j < len(nodes):
            nxt = nodes[j]
            if not (isinstance(nxt, dict) and _is_math_fragment(nxt)):
                break
            prev_box = _node_box(nodes[run[-1]]) or (0, 0, 0, 0)
            box = _node_box(nxt) or (0, 0, 0, 0)
            same_line = abs(box[1] - prev_box[1]) <= 0.8 * med_h
            gap = box[0] - prev_box[2]
            if not (same_line and -2.0 <= gap <= 3.0 * med_h):
                break
            run.append(j)
            j += 1
        if len(run) < 2:
            out.append(node)
            i += 1
            continue
        # Docling emits same-line shards out of x-order ("5Mg" before
        # "Fr="); sort by left edge so the joined equation reads correctly.
        last = run[-1]
        run = sorted(run, key=lambda k: (_node_box(nodes[k]) or (0, 0, 0, 0))[0])
        parts: list[str] = []
        for k in run:
            c = nodes[k].get("content", {})
            if c.get("type") == "equation":
                parts.append(str(c.get("latex", "")))
            elif c.get("type") in ("code", "code_block"):
                parts.append(_node_code_text(c))
            else:
                parts.append(_node_plain_text(c))
        combined = " ".join(p.strip() for p in parts if p.strip()).strip()
        if not re.search(r"[=<>+\-/*^_]|\\frac|sin|cos|slope", combined):
            # No relation/operator — probably stacked labels, not math.
            out.append(node)
            i += 1
            continue
        boxes = [_node_box(nodes[k]) or (0, 0, 0, 0) for k in run]
        union = (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
        first = nodes[run[0]]
        first["bbox"] = {
            "x": union[0],
            "y": union[1],
            "width": union[2] - union[0],
            "height": union[3] - union[1],
        }
        first["content"] = {"type": "equation", "latex": combined, "is_block": True}
        out.append(first)
        i = last + 1
    return out


def promote_lone_math_fragments(nodes: list[dict]) -> list[dict]:
    """Promote lone ``name =`` shards to equations.

    Annotated derivations stack one relation per visual line (``slope =``
    over its fraction, ``M =``, ``= 7.9N``).  Same-line coalescing can't
    join those, leaving derivation steps as scattered prose shards that
    the UI renders as stray paragraphs.  Any short non-sentence math
    shard (``=``, ``sin``/``slope``, digit-led ``5Mg``, ``FT``,
    subscript-bearing ``y₂-y₁`` — captions excluded) promotes to an
    equation so it renders as math in the reading flow.
    """
    out = []
    for node in nodes:
        if isinstance(node, dict) and node.get("content", {}).get("type") in (
            "text_item",
            "paragraph",
            "text",
        ):
            t = _node_plain_text(node.get("content", {})).strip()
            if (
                len(t) < 80
                and not _SENTENCE_RE.search(t)
                and _node_box(node) is not None
                and _looks_like_math(t)
            ):
                node = dict(node)
                node["content"] = {"type": "equation", "latex": t, "is_block": True}
        out.append(node)
    return out


def drop_spaceless_ocr_blobs(nodes: list[dict]) -> list[dict]:
    """Drop glued picture-OCR duplicates (no spaces, too long for a label).

    Picture-crop OCR sometimes emits body prose with all spaces missing
    (``Thestudentscreateagraphwith``, ``massMofthemeterstick.``) alongside
    the spaced originals.  A spaceless fragment longer than a real label
    is never a diagram annotation — it is a duplicate that the sentence
    check cannot recognize (no spaces) and the demote passes would file
    as a figure label.  Only picture-parented fragments qualify, so
    chemistry tokens and flow prose are untouched.
    """
    kept = []
    for node in nodes:
        if isinstance(node, dict):
            meta = node.get("metadata", {}) or {}
            if str(meta.get("docling_parent_ref") or "").startswith("#/pictures/"):
                ctype = node.get("content", {}).get("type")
                if ctype in ("text_item", "paragraph", "text"):
                    t = _node_plain_text(node.get("content", {})).strip()
                    if len(t) > 10 and " " not in t:
                        continue
        kept.append(node)
    return kept


def _fallback_math_scripts(text: str) -> str:
    """Subscript trailing digits after letters inside math fragments.

    Geometry recovery needs PyMuPDF size differences; raster/handwritten
    subscripts (``y2``, ``x1``) often arrive same-size so geometry keeps
    them flat.  In math fragments (equations, ``name =`` shards — never
    prose sentences) ``letter+digits`` is a subscript with overwhelming
    probability (``y2-y1`` → ``y₂-y₁``); decimals (``3.0``), parens
    (``5(10)``) and years are untouched (digit runs not led by a letter).
    Letter-letter pairs (``FT``, ``Mg``, ``kg``) are deliberately left
    alone — ``Mg`` is magnesium, ``kg`` a unit, and ``FT`` needs baseline
    evidence to split safely.
    """
    import re

    def sub_digits(m: re.Match) -> str:
        return m.group(1) + m.group(2).translate(_SUB_MAP)

    return re.sub(r"([A-Za-zα-ωΑ-ΩθμρΔ])([0-9]{1,2})", sub_digits, text)


def _is_pure_symbol(text: str) -> bool:
    """Single-letter diagram symbols (``P₂``, ``x``, ``ν``) never merge.

    Wrapped annotations split across OCR lines (``Second y`` / ``For`` /
    ``projectile``) need rejoining, but stacked point labels must stay
    distinct — merging ``P₁`` + ``P₂`` would corrupt the diagram key.
    """
    import re

    return bool(re.fullmatch(r"[A-Za-zα-ωΑ-ΩνρΔθλμπσφω_][₁₂₃₄₅₆₇₈₉₀¹²³0-9]?", text.strip()))


def coalesce_label_fragments(nodes: list[dict]) -> list[dict]:
    """Join wrapped diagram annotations split across OCR lines.

    Docling OCR emits one text node per visual line, so a right-margin
    annotation arrives as ``Second y`` / ``For`` / ``projectile`` /
    ``motion par`` — four labels instead of one.  Picture-parented short
    fragments that stack vertically with aligned left edges and small gaps
    are re-joined (space-separated, union box) so the demote passes store
    one label.  Pure symbols and figure-mismatched pairs never merge.
    """
    import re

    def eligible(n: dict) -> bool:
        if not isinstance(n, dict):
            return False
        c = n.get("content", {})
        if c.get("type") not in ("text_item", "paragraph", "text"):
            return False
        meta = n.get("metadata", {}) or {}
        if not str(meta.get("docling_parent_ref") or "").startswith("#/pictures/"):
            return False
        t = _node_plain_text(c).strip()
        if not t or len(t) >= 25 or _node_box(n) is None:
            return False
        return True

    idx = [i for i, n in enumerate(nodes) if eligible(n)]
    if len(idx) < 2:
        return nodes
    figures = [
        n for n in nodes if isinstance(n, dict) and n.get("content", {}).get("type") == "figure"
    ]
    fig_boxes = [_node_box(f) for f in figures]

    def owner(node: dict) -> int:
        box = _node_box(node)
        best, best_i = -1.0, -1
        for i, fb in enumerate(fig_boxes):
            if not fb or box is None:
                continue
            s = _overlap_ratio(box, fb)
            if s > best:
                best, best_i = s, i
        return best_i

    def text_of(n: dict) -> str:
        return _node_plain_text(n.get("content", {})).strip()

    order = sorted(
        idx,
        key=lambda i: (
            (_node_box(nodes[i]) or (0, 0, 0, 0))[1],
            (_node_box(nodes[i]) or (0, 0, 0, 0))[0],
        ),
    )
    groups: list[list[int]] = []
    for i in order:
        placed = False
        if groups:
            j = groups[-1][-1]
            bi = _node_box(nodes[i]) or (0, 0, 0, 0)
            bj = _node_box(nodes[j]) or (0, 0, 0, 0)
            gap = bi[1] - bj[3]
            med_h = max(bi[3] - bi[1], bj[3] - bj[1], 1.0)
            combined = " ".join([text_of(nodes[k]) for k in groups[-1]] + [text_of(nodes[i])])
            if (
                owner(nodes[i]) == owner(nodes[j])
                and abs(bi[0] - bj[0]) <= 20.0
                and 0.0 <= gap <= 1.5 * med_h
                and len(combined) < 60
                and not _is_pure_symbol(text_of(nodes[i]))
                and not _is_pure_symbol(text_of(nodes[j]))
                and not re.search(r"[.!?;:]$", text_of(nodes[j]))
            ):
                groups[-1].append(i)
                placed = True
        if not placed:
            groups.append([i])

    absorb: set[int] = set()
    for g in groups:
        if len(g) < 2:
            continue
        first = nodes[g[0]]
        parts = [text_of(nodes[k]) for k in g]
        boxes = [_node_box(nodes[k]) or (0, 0, 0, 0) for k in g]
        union = (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
        first["bbox"] = {
            "x": union[0],
            "y": union[1],
            "width": union[2] - union[0],
            "height": union[3] - union[1],
        }
        content = first.get("content", {})
        text = content.get("text", {})
        joined = " ".join(parts)
        if isinstance(text, dict) and isinstance(text.get("runs"), list) and text["runs"]:
            text["runs"][0]["text"] = joined
            for r in text["runs"][1:]:
                r["text"] = ""
        else:
            content["text"] = joined
        absorb.update(g[1:])
    if not absorb:
        return nodes
    return [n for i, n in enumerate(nodes) if i not in absorb]


def demote_picture_children(nodes: list[dict]) -> list[dict]:
    """Move graphic-embedded text onto the nearest figure.

    Docling parents text found inside graphics under ``#/pictures/*``
    (nav buttons, diagram labels, equation fragments, sidebar art text).
    Short fragments join the figure's labels; longer passages stay as
    prose so sidebars are not lost.  The cutoff is 40 chars: real labels
    ("Spring Scale", "Horizontal axis:") are far shorter, while lesson
    prose that happens to be picture-parented on scanned pages
    ("Use Table 2 to record ...", 60+ chars) stays in the reading flow.
    Math shards never demote — derivation steps belong to the flow.
    """
    figures = [
        n for n in nodes if isinstance(n, dict) and n.get("content", {}).get("type") == "figure"
    ]
    if not figures:
        return nodes
    kept: list[dict] = []
    for node in nodes:
        content = node.get("content", {}) if isinstance(node, dict) else {}
        parent = ""
        if isinstance(node, dict):
            parent = str((node.get("metadata", {}) or {}).get("docling_parent_ref", ""))
        if content.get("type") in ("text_item", "paragraph", "text") and parent.startswith(
            "#/pictures/"
        ):
            text = _node_plain_text(content)
            if len(text) < 40 and not _looks_like_math(text):
                box = _node_box(node)
                owner = node
                best = -1.0
                if box is not None:
                    for fig in figures:
                        fb = _node_box(fig)
                        if not fb:
                            continue
                        score = _overlap_ratio(box, fb)
                        if score > best:
                            best = score
                            owner = fig
                else:
                    owner = figures[0]
                if owner is not node:
                    meta = owner.setdefault("metadata", {})
                    labels = meta.setdefault("figure_labels", [])
                    if text.strip() and text.strip() not in labels:
                        labels.append(text.strip())
                    continue
        kept.append(node)
    return kept


def order_columns(nodes: list[dict]) -> list[dict]:
    """Sort nodes into column-major reading order.

    Nodes cluster by horizontal position; narrow columns sort left to
    right, each top to bottom.  Full-width nodes (width > 70% of the
    page) sort in the first column by vertical position.
    """
    positioned: list[tuple[dict, tuple | None]] = [
        (n, _node_box(n) if isinstance(n, dict) else None) for n in nodes
    ]
    with_box = [(n, b) for n, b in positioned if b is not None]
    without_box = [n for n, b in positioned if b is None]
    if not with_box:
        return nodes
    page_w = max(b[2] for _, b in with_box) or 1.0
    starts: list[float] = []
    current_max_right = float("-inf")
    for _, b in sorted(with_box, key=lambda nb: nb[1][0]):
        if (b[2] - b[0]) > 0.7 * page_w:
            continue
        if not starts or b[0] - current_max_right > 0.05 * page_w:
            starts.append(b[0])
            current_max_right = b[2]
        else:
            current_max_right = max(current_max_right, b[2])
    starts.sort()

    def column_of(b: tuple) -> int:
        if (b[2] - b[0]) > 0.7 * page_w:
            return 0
        col = 0
        for s in starts[1:]:
            if b[0] >= s - 1e-9:
                col += 1
        return col

    with_box.sort(key=lambda nb: (column_of(nb[1]), nb[1][1], nb[1][0]))
    ordered = [n for n, _ in with_box]
    # Geometry-less nodes keep their relative order at the end.
    ordered.extend(without_box)
    # Stable: figures/tables without overlap stay where the sort puts them.
    return ordered


def _looks_like_math(text: str) -> bool:
    """True when a short fragment is math content, not a diagram label.

    Relation/operator-bearing fragments (``p₁ = p₂``, ``R = 0.20 m``,
    ``½ρv²``) are derivation steps — demoting them to figure labels
    hides them from the reading flow.  Bare ``+``/``-`` do not qualify
    (label cruft like ``k J + e mol``); neither do pure symbols (``P₂``,
    ``x``) or plain annotations (``y or h``, ``Fig 12.6a``).

    Annotated-derivation pages also split equations into bare shards
    (``5Mg``, ``6sinθ``, ``FT``) that carry no ``=``.  Function words
    (``sin``/``slope``), digit-led glued tokens (``5Mg`` — diagram
    measures like ``60 cm`` always have a space) and bare capital pairs
    (``FT`` = flattened ``F_T``) are math, not labels.
    """
    import re

    if not text or not text.strip():
        return False
    t = text.strip()
    if _is_pure_symbol(t):
        # Single-letter diagram symbols ("P₂", "x") are labels, even
        # though recovery marks them with subscripts.
        return False
    # Sentence veto (generic typography, not content): a fragment reading
    # as a sentence — 3+ letter-words and terminal period — is prose even
    # when it embeds a relation ("no y-intercept (b = 0)."). Equations
    # don't narrate. Stripped of the trailing period first so parenthetical
    # closers ("…0).") still count.
    _tail = t.rstrip(")]}'\"")
    if _tail.endswith("."):
        core = _tail[:-1].strip()
        # 2+ letter-words: equations rarely narrate ("F = kx" has one);
        # sentences do ("no y-intercept (b = 0)" has no+intercept).
        if len(re.findall(r"[A-Za-z]{2,}", core)) >= 2:
            return False
    if re.search(r"[=√∫∑∂∏∞^_]|\\(?:frac|sqrt|rho|Delta|cdot|times|div)", t):
        return True
    if re.search(r"[½¼¾]", t):
        return True
    if re.search(r"(?i)(sin|cos|tan|slope)", t):
        return True
    if re.fullmatch(r"\d+[A-Za-zα-ωΑ-ΩθμρΔ]+[0-9₁₂₃₄₅₆₇₈₉₀¹²³]*", t):
        return True
    if re.fullmatch(r"[A-Z]{2}", t):
        return True
    # Sub/superscript-bearing shards ("y₂-y₁", "x₂-x₁", "sin₀") only
    # exist because script recovery marked them — they are math that was
    # flattened in the source.  Captions ("Figure₂", "Table₁") excluded.
    if re.search(r"[₀₁₂₃₄₅₆₇₈₉₁₂₃⁴⁵⁶⁷⁸⁹⁰⁺⁻₌₊₋₍₎ₐₑₒₕₖₗₘₙₚₛₜₓ]", t):
        if not re.match(r"(?i)^(figure|table)\s*.?$", t):
            return True
    return False


def demote_figure_labels(nodes: list[dict]) -> list[dict]:
    """Move short fragments overlapping figures onto the figure as labels."""
    figures = [
        n for n in nodes if isinstance(n, dict) and n.get("content", {}).get("type") == "figure"
    ]
    if not figures:
        return nodes
    fig_boxes = [_node_box(f) for f in figures]
    kept: list[dict] = []
    for node in nodes:
        content = node.get("content", {}) if isinstance(node, dict) else {}
        if content.get("type") in ("text_item", "paragraph", "text"):
            text = _node_plain_text(content)
            box = _node_box(node)
            if (
                box is not None
                and len(text) < 80
                and not _SENTENCE_RE.search(text)
                and not _looks_like_math(text)
            ):
                overlaps = [(_overlap_ratio(box, fb) if fb else 0.0) for fb in fig_boxes]
                best = max(overlaps) if overlaps else 0.0
                if best <= 0.5:
                    # Callouts sit just outside the art (``Spring Scale``,
                    # ``Meterstick`` with leader lines) — zero overlap but
                    # inside an expanded frame.  Only short non-sentence
                    # shards qualify, so body prose never demotes.
                    best = 0.0
                    for fb in fig_boxes:
                        if not fb:
                            continue
                        pad = 15.0
                        if (
                            box[0] >= fb[0] - pad
                            and box[1] >= fb[1] - pad
                            and box[2] <= fb[2] + pad
                            and box[3] <= fb[3] + pad
                            and len(text) < 25
                        ):
                            best = 0.6
                            break
                if best > 0.5:
                    owner = max(
                        figures,
                        key=lambda f: _overlap_ratio(box, _node_box(f) or (0, 0, 0, 0)),
                    )
                    meta = owner.setdefault("metadata", {})
                    labels = meta.setdefault("figure_labels", [])
                    if text.strip() and text.strip() not in labels:
                        labels.append(text.strip())
                    continue
        kept.append(node)
    return kept


def _node_box(node: dict) -> tuple | None:
    bbox = node.get("bbox") or {}
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        # Scan-path form: [x0, y0, x1, y1] in points.
        try:
            x0, y0, x1, y1 = (float(v) for v in bbox)
        except (TypeError, ValueError):
            return None
        if x1 <= x0 or y1 <= y0:
            return None
        return (x0, y0, x1, y1)
    if not isinstance(bbox, dict):
        return None
    try:
        x = float(bbox.get("x", 0))
        y = float(bbox.get("y", 0))
        w = float(bbox.get("width", 0))
        h = float(bbox.get("height", 0))
        if w <= 0 or h <= 0:
            return None
        return (x, y, x + w, y + h)
    except (TypeError, ValueError):
        return None


def _overlap_ratio(inner: tuple, outer: tuple) -> float:
    ix0 = max(inner[0], outer[0])
    iy0 = max(inner[1], outer[1])
    ix1 = min(inner[2], outer[2])
    iy1 = min(inner[3], outer[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    area = (inner[2] - inner[0]) * (inner[3] - inner[1])
    if area <= 0:
        return 0.0
    return (ix1 - ix0) * (iy1 - iy0) / area
