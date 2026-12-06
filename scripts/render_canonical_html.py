"""Render canonical pipeline output as a self-contained HTML proof sheet.

Reads a PDF straight through the document pipeline (segment -> detect ->
resolve -> emit, up to a chosen stage) and spits out one HTML file per run:
page renders with overlay boxes for every line/block, plus the extracted
runs, roles, and flags behind each box. No app, no API, no DB, no cache.

Usage:
    .venv/bin/python scripts/render_canonical_html.py <pdf> [--pages 11 | 5-8 | all]
        [--stage segment|detect|resolve|emit] [--dpi 110] [-o out.html]

Defaults: --pages all --stage emit, output to output/<stem>_<pages>_<stage>.html
"""

# This legacy proof-sheet script intentionally contains long HTML/CSS literals.
# Its executable/style diagnostics remain enabled below.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import base64
import html as _html
import io
import sys
from pathlib import Path


def _parse_pages(spec: str, n_pages: int) -> list[int]:
    spec = (spec or "all").strip().lower()
    if spec == "all":
        return list(range(n_pages))
    out: list[int] = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            lo, hi = int(a) - 1, int(b) - 1
            out.extend(range(max(0, lo), min(n_pages, hi + 1)))
        else:
            i = int(chunk) - 1
            if 0 <= i < n_pages:
                out.append(i)
    return sorted(set(out))


def _run_layout(abs_path: str, page_no0: int, stage: str, pre_layout=None):
    import pymupdf as fitz  # noqa: PLC0415  (local dep, same as pipeline)

    from learning_platform.pipeline.document import detect as detect_mod  # noqa: PLC0415
    from learning_platform.pipeline.document import emit as emit_mod  # noqa: PLC0415
    from learning_platform.pipeline.document import resolve as resolve_mod  # noqa: PLC0415
    from learning_platform.pipeline.document import segment as segment_mod  # noqa: PLC0415

    doc = fitz.open(abs_path)
    try:
        page = doc[page_no0]
        layout = pre_layout if pre_layout is not None else segment_mod.segment_page(page)
        if stage in ("detect", "resolve", "emit"):
            layout = detect_mod.detect_page(layout, page)
        if stage in ("resolve", "emit"):
            layout = resolve_mod.resolve_page(layout, page)
        nodes: list = []
        if stage == "emit":
            nodes = emit_mod.emit_nodes(layout)
        pix = page.get_pixmap(dpi=110)
        buf = io.BytesIO(pix.tobytes("png"))
        img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        # Figure/table thumbnails clipped from the page render (display
        # only): lets the rendered-output column show images grouped with
        # their text. Capped per page; never blocks the proof sheet.
        thumbs: dict = {}
        try:
            # Prioritize large figures (plot) via grid area, not order — ticks are 1.4×7, plot is 360×210
            figs = [
                (b.bbox, b)
                for col in layout.columns
                for b in col.blocks
                if str(getattr(b.kind, "value", b.kind)) in ("figure", "table")
            ]
            # Sort by area descending so large plot gets thumb even when many small ticks
            figs.sort(
                key=lambda x: (x[0][2] - x[0][0]) * (x[0][3] - x[0][1]) if len(x[0]) == 4 else 0,
                reverse=True,
            )
            n_art = 0
            for bbox, _b in figs:
                if n_art >= 10:
                    break
                try:
                    bx0, by0, bx1, by1 = (float(v) for v in bbox)
                except (TypeError, ValueError):
                    continue
                if bx1 <= bx0 or by1 <= by0:
                    continue
                try:
                    clip = fitz.Rect(bx0, by0, bx1, by1)
                    tpix = page.get_pixmap(dpi=70, clip=clip)
                    tbuf = io.BytesIO(tpix.tobytes("png"))
                    thumbs[(round(bx0, 1), round(by0, 1), round(bx1, 1), round(by1, 1))] = (
                        base64.b64encode(tbuf.getvalue()).decode("ascii")
                    )
                    n_art += 1
                except Exception:  # noqa: BLE001 — thumbnails are optional
                    continue
        except Exception:  # noqa: BLE001
            thumbs = {}
        return layout, nodes, page.rect.width, page.rect.height, img_b64, thumbs
    finally:
        doc.close()


def _pct(box, w: float, h: float) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = (float(v) for v in box)
    return (
        100.0 * x0 / w,
        100.0 * y0 / h,
        100.0 * max(x1 - x0, 1.0) / w,
        100.0 * max(y1 - y0, 1.0) / h,
    )


_KIND_COLOR = {
    "prose": "rgba(59,130,246,0.55)",
    "bullet-list": "rgba(16,185,129,0.55)",
    "equation-set": "rgba(239,68,68,0.55)",
    "figure": "rgba(168,85,247,0.55)",
    "table": "rgba(245,158,11,0.55)",
    "caption": "rgba(107,114,128,0.55)",
    "heading": "rgba(236,72,153,0.55)",
}


def _esc(t: object) -> str:
    return _html.escape("" if t is None else str(t), quote=True)


def _page_section(
    page_no1: int,
    layout,
    nodes: list,
    w: float,
    h: float,
    img_b64: str,
    stage: str,
    thumbs: dict | None = None,
) -> str:
    parts: list[str] = []
    parts.append(f"<section class='page' id='p{page_no1}'>")
    parts.append(
        f"<h2>page {page_no1} <span class='dim'>({w:.0f}×{h:.0f}pt · stage={_esc(stage)})</span></h2>"
    )

    # census / profile header
    census = getattr(layout, "census", None)
    if census is not None:
        parts.append(
            "<div class='meta'>columns={} lines={} blocks={} reordered={} reasons={} "
            "grid_bands={} grid_rows={} profile={}/{}/{}</div>".format(
                len(layout.columns),
                sum(len(b.lines) for c in layout.columns for b in c.blocks),
                sum(len(c.blocks) for c in layout.columns),
                getattr(census, "n_reordered", "?"),
                _esc(dict(getattr(census, "reorder_reasons", {}) or {})),
                _esc([round(float(v), 1) for b in (layout.grid_col_bands or []) for v in b]),
                getattr(layout, "grid_n_rows", "?"),
                _esc(getattr(layout, "profile_method", "")),
                round(float(getattr(layout, "profile_break_gap", 0.0) or 0.0), 1),
                round(float(getattr(layout, "profile_wrap_gap", 0.0) or 0.0), 1),
            )
        )

    parts.append("<div class='pwrap'>")
    parts.append(
        f"<div class='pimg'><img src='data:image/png;base64,{img_b64}' "
        f"alt='page {page_no1} render'/><div class='overlay'>"
    )
    lid = 0
    for ci, col in enumerate(layout.columns):
        for bi, block in enumerate(col.blocks):
            kind = str(getattr(block.kind, "value", block.kind))
            for _li, ln in enumerate(block.lines):
                l, t, ww, hh = _pct(ln.bbox, w, h)
                tip = (
                    f"L{lid} col={ci} blk={bi} kind={kind} bullet={ln.bullet} "
                    f"math={ln.is_display_math} grid=({ln.grid_col},{ln.grid_row}) "
                    f"cluster={int(getattr(ln, 'keep_cluster', -1))} "
                    f"read={ln.reading_index} stream={ln.stream_index} reason={ln.reorder_reason} "
                    f"text={ln.text[:120]}"
                )
                parts.append(
                    f"<div class='ln k-{_esc(kind)}' data-lid='{lid}' title='{_esc(tip)}' "
                    f"style='left:{l:.2f}%;top:{t:.2f}%;width:{ww:.2f}%;height:{hh:.2f}%;"
                    f"border-color:{_KIND_COLOR.get(kind, 'rgba(0,0,0,0.5)')}'>"
                    f"<span class='tag'>{lid}</span></div>"
                )
                lid += 1
    # Figure/table art boxes (line-less blocks): drawn with continuing ids
    # so images are inspectable and grouped with their text in the UI.
    art_blocks: list = []
    for ci, col in enumerate(layout.columns):
        for bi, block in enumerate(col.blocks):
            kind = str(getattr(block.kind, "value", block.kind))
            if kind not in ("figure", "table"):
                continue
            try:
                bx0, by0, bx1, by1 = (float(v) for v in block.bbox)
            except (TypeError, ValueError):
                continue
            if bx1 <= bx0 or by1 <= by0:
                continue
            art_blocks.append((ci, bi, block, kind))
            l, t, ww, hh = _pct((bx0, by0, bx1, by1), w, h)
            nlab = len(getattr(block, "labels", []) or [])
            tip = (
                f"F{lid} col={ci} blk={bi} kind={kind} labels={nlab} "
                f"caption={(block.caption or '')[:80]}"
            )
            parts.append(
                f"<div class='ln k-{_esc(kind)}' data-lid='{lid}' title='{_esc(tip)}' "
                f"style='left:{l:.2f}%;top:{t:.2f}%;width:{ww:.2f}%;height:{hh:.2f}%;"
                f"border-color:{_KIND_COLOR.get(kind, 'rgba(0,0,0,0.5)')}'>"
                f"<span class='tag'>F{lid}</span></div>"
            )
            lid += 1
    parts.append("</div></div>")  # overlay, pimg

    # detail panel (populated on click) + rendered output column
    parts.append(
        f"<div class='detail' id='detail-{page_no1}'><em>Click a numbered box to inspect its spans, "
        "roles, and emitted runs.</em></div>"
    )
    if stage == "emit":
        parts.append(_render_output(nodes, thumbs))
    parts.append("</div>")  # pwrap

    # hidden per-line payload for the inspector
    lid = 0
    for ci, col in enumerate(layout.columns):
        for bi, block in enumerate(col.blocks):
            kind = str(getattr(block.kind, "value", block.kind))
            for ln in block.lines:
                rows = []
                for s in ln.spans:
                    rows.append(
                        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td>"
                        "<td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                            _esc(s.text),
                            round(float(s.bbox[0]), 1),
                            round(float(s.bbox[1]), 1),
                            round(float(s.size or 0), 1),
                            _esc(s.font),
                            _esc(s.color or "-"),
                            _esc(getattr(s, "script_role", "none")),
                            "U" if getattr(s, "is_underline", False) else "",
                            "S" if getattr(s, "is_strikethrough", False) else "",
                        )
                    )
                # emitted content for the parent block (emit stage only)
                runs_html = ""
                if nodes:
                    runs_html = _emitted_for_bbox(nodes, ln.bbox)
                parts.append(
                    f"<div class='ldata' id='ld-{page_no1}-{lid}' "
                    f"data-kind='{_esc(kind)}' data-col='{ci}' data-blk='{bi}' "
                    f"data-bullet='{_esc(ln.bullet)}' data-math='{ln.is_display_math}' "
                    f"data-grid='{ln.grid_col},{ln.grid_row}' "
                    f"data-cluster='{int(getattr(ln, 'keep_cluster', -1))}' "
                    f"data-read='{ln.reading_index}' data-stream='{ln.stream_index}' "
                    f"data-reason='{_esc(ln.reorder_reason)}' "
                    f"data-text='{_esc(ln.text)}'>"
                    f"<table><tr><th>span</th><th>x0</th><th>y0</th><th>size</th>"
                    f"<th>font</th><th>color</th><th>role</th><th>U</th><th>S</th></tr>{''.join(rows)}</table>"
                    f"{runs_html}</div>"
                )
                lid += 1
    # Figure/table payloads (labels, caption, thumbnail, emitted node).
    _thumbs = thumbs or {}
    for ci, bi, block, kind in art_blocks:
        try:
            _bx0, _by0, _bx1, _by1 = (float(v) for v in block.bbox)
        except (TypeError, ValueError):
            continue
        _key = (round(_bx0, 1), round(_by0, 1), round(_bx1, 1), round(_by1, 1))
        _lab_rows = "".join(
            "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                _esc(lb.text),
                round(float(lb.bbox[0]), 1),
                round(float(lb.bbox[1]), 1),
                _esc(getattr(lb, "overlap", "")),
            )
            for lb in (getattr(block, "labels", []) or [])
        )
        _thumb = (
            f"<div><img src='data:image/png;base64,{_thumbs[_key]}' "
            f"style='max-width:100%' alt='figure render'/></div>"
            if _key in _thumbs
            else ""
        )
        _fruns = _emitted_for_bbox(nodes, block.bbox) if nodes else ""
        parts.append(
            f"<div class='ldata' id='ld-{page_no1}-{lid}' "
            f"data-kind='{_esc(kind)}' data-col='{ci}' data-blk='{bi}' "
            f"data-bullet='none' data-math='False' "
            f"data-grid='{int(getattr(block, 'grid_col', -1))},{int(getattr(block, 'grid_row0', -1))}' "
            f"data-cluster='-1' "
            f"data-read='-1' data-stream='-1' "
            f"data-reason='art' "
            f"data-text='{_esc(block.caption or '')}'>"
            f"{_thumb}"
            f"<div class='runs'><b>caption</b>: <code>{_esc(block.caption or '-')}</code></div>"
            f"<div class='runs'><b>labels ({len(getattr(block, 'labels', []) or [])})</b>:"
            f"<table><tr><th>text</th><th>x0</th><th>y0</th><th>overlap</th></tr>{_lab_rows}</table></div>"
            f"{_fruns}</div>"
        )
        lid += 1
    parts.append("</section>")
    return "\n".join(parts)


def _lane_row_groups(lines):
    """Group positioned content lines into visual rows with lanes.

    Generic geometry, no document policy: lines sharing a grid row (or
    a heavily overlapping y-band) form a row; within a row, x-disjoint
    lines (or distinct grid columns) are separate lanes ordered left
    to right. Returns a list of rows; each row is a list of lanes;
    each lane is a list of line dicts.
    """
    items = []
    for ln in lines or []:
        if not isinstance(ln, dict):
            continue
        bb = ln.get("bbox") or {}
        try:
            x0 = float(bb.get("x", 0))
            y0 = float(bb.get("y", 0))
            w = float(bb.get("width", 0))
            h = float(bb.get("height", 0))
        except (TypeError, ValueError):
            continue
        items.append(
            {
                "x0": x0,
                "y0": y0,
                "x1": x0 + w,
                "y1": y0 + h,
                "grid_col": ln.get("grid_col", -1),
                "grid_row": ln.get("grid_row", -1),
                "runs": ln.get("runs") or [],
            }
        )
    items.sort(key=lambda d: (d["y0"], d["x0"]))
    rows: list[list[dict]] = []
    for it in items:
        placed = False
        for row in rows:
            ry0 = min(r["y0"] for r in row)
            ry1 = max(r["y1"] for r in row)
            same_grid = it["grid_row"] != -1 and all(r["grid_row"] == it["grid_row"] for r in row)
            ov = min(it["y1"], ry1) - max(it["y0"], ry0)
            same_band = ov >= 0.5 * min(max(it["y1"] - it["y0"], 0.1), max(ry1 - ry0, 0.1))
            if same_grid or same_band:
                row.append(it)
                placed = True
                break
        if not placed:
            rows.append([it])
    grouped = []
    for row in rows:
        row.sort(key=lambda d: d["x0"])
        lanes: list[list[dict]] = []
        for it in row:
            if lanes and _lane_split(lanes[-1][-1], it):
                lanes.append([it])
            elif lanes:
                lanes[-1].append(it)
            else:
                lanes.append([it])
        grouped.append(lanes)
    return grouped


def _lane_split(a: dict, b: dict) -> bool:
    """True when two row-mates sit in different lanes: distinct grid
    columns, or horizontally disjoint boxes (2pt rounding tolerance)."""
    if a["grid_col"] != -1 and b["grid_col"] != -1:
        return a["grid_col"] != b["grid_col"]
    return b["x0"] >= a["x1"] - 2.0 or a["x0"] >= b["x1"] - 2.0


def _laned_html(lines) -> str | None:
    """Side-by-side HTML for row-paired lanes, else None.

    Returns None unless at least one visual row holds multiple lanes,
    so single-lane nodes keep their exact current rendering.
    """
    rows = _lane_row_groups(lines)
    if not any(len(lanes) > 1 for lanes in rows):
        return None
    parts = []
    for lanes in rows:
        if len(lanes) == 1:
            body = " ".join(
                "".join(_run_span(r) for r in ln["runs"] if isinstance(r, dict)) for ln in lanes[0]
            )
            parts.append(f"<div>{body}</div>")
        else:
            cells = "".join(
                "<div>{}</div>".format(
                    " ".join(
                        "".join(_run_span(r) for r in ln["runs"] if isinstance(r, dict))
                        for ln in lane
                    )
                )
                for lane in lanes
            )
            parts.append(
                f"<div style='display:grid;grid-template-columns:"
                f"repeat({len(lanes)},1fr);gap:4px 16px'>{cells}</div>"
            )
    return "".join(parts)


def _run_span(r: dict) -> str:
    """One emitted run as a styled <span> (UI-faithful, offline-safe).

    Honors bold/italic/underline/strike, color, and sub/sup from either
    explicit flags or baseline_shift thresholds (frontend rule: < -0.5
    sub, > 0.5 super). Display-only: no layout logic here.
    """
    style = r.get("style") or {}
    font = style.get("font") or {}
    css: list[str] = []
    if font.get("is_bold"):
        css.append("font-weight:bold")
    if font.get("is_italic"):
        css.append("font-style:italic")
    deco: list[str] = []
    if font.get("is_underline"):
        deco.append("underline")
    if font.get("is_strikethrough"):
        deco.append("line-through")
    if (r.get("metadata") or {}).get("cancelled") and "line-through" not in deco:
        # Diagonal cancellation strike (t cancels t): same rendering
        # as a text strike so the proof sheet shows what was written.
        deco.append("line-through")
    if deco:
        css.append("text-decoration:" + " ".join(deco))
    if font.get("color"):
        css.append("color:" + str(font.get("color")))
    try:
        shift = float(style.get("baseline_shift", 0.0) or 0.0)
    except (TypeError, ValueError):
        shift = 0.0
    tag = "span"
    if style.get("is_subscript") or shift < -0.5:
        tag = "sub"
    elif style.get("is_superscript") or shift > 0.5:
        tag = "sup"
    text = _esc(r.get("text", ""))
    if not text:
        return ""
    return "<{0}{1}>{2}</{0}>".format(
        tag,
        f" style='{';'.join(css)}'" if css else "",
        text,
    )


def _render_output(nodes: list, thumbs: dict | None = None) -> str:
    """Rendered output column: nodes in emit order as book-like HTML.

    This is what the pipeline produced (text/lists/equations), without
    the source page image — the directly comparable "output" view.
    """
    if not nodes:
        return "<div class='rendered'><h3>rendered output</h3><em>no nodes (non-emit stage?)</em></div>"
    parts: list[str] = [
        f"<div class='rendered'><h3>rendered output</h3><div class='dim'>{len(nodes)} nodes</div>"
    ]

    def _place_tag(n: dict) -> str:
        md = n.get("metadata") or {}
        if md.get("placement"):
            return " <span class='dim'>[{} · group={}]</span>".format(
                _esc(md.get("placement")), _esc(md.get("block_group"))
            )
        return ""

    for n in nodes:
        content = n.get("content") or {}
        ntype = content.get("type", "?")
        if ntype == "table":
            meta = n.get("metadata") or {}
            nb = n.get("bbox") or {}
            img = ""
            try:
                nx0 = float(nb.get("x", 0))
                ny0 = float(nb.get("y", 0))
                nx1 = nx0 + float(nb.get("width", 0))
                ny1 = ny0 + float(nb.get("height", 0))
                nkey = (round(nx0, 1), round(ny0, 1), round(nx1, 1), round(ny1, 1))
                if thumbs and nkey in thumbs:
                    img = (
                        f"<div><img src='data:image/png;base64,"
                        f"{thumbs[nkey]}' "
                        f"style='max-width:100%' alt='{ntype} render'/>"
                        f"</div>"
                    )
            except (TypeError, ValueError, AttributeError):
                pass
            cm = content.get("metadata") or {}
            trows: list[str] = []
            headers = content.get("headers") or []
            if headers:
                trows.append("<tr>{}</tr>".format("".join(f"<th>{_esc(h)}</th>" for h in headers)))
            for row in content.get("rows") or []:
                if row.get("is_header") and headers:
                    continue  # header row already rendered as <th> above
                cells = []
                for cell in row.get("cells") or []:
                    cmeta = cell.get("metadata") or {}
                    kind = cmeta.get("kind", "text")
                    runs = cell.get("content") or []
                    body = "".join(_run_span(r) for r in runs if isinstance(r, dict))
                    if not body:
                        body = "<span class='dim'>—</span>"
                    extra = ""
                    if cmeta.get("latex"):
                        extra += f"<div class='dim'>tex: {_katex(cmeta['latex'])}</div>"
                    if (cmeta.get("figure") or {}).get("caption"):
                        extra += f"<div class='dim'>fig: {_esc(cmeta['figure']['caption'])}</div>"
                    cells.append(f"<td><span class='dim'>[{_esc(kind)}]</span> {body}{extra}</td>")
                trows.append(f"<tr>{''.join(cells)}</tr>")
            src = _esc(cm.get("source", ""))
            parts.append(
                "<div class='eq'><b>table</b> "
                f"<span class='dim'>group={_esc(meta.get('block_group'))} "
                f"src={src}</span>{img}"
                f"<table class='grid'>{''.join(trows)}</table></div>"
            )
        elif ntype == "figure":
            meta = n.get("metadata") or {}
            nb = n.get("bbox") or {}
            img = ""
            try:
                nx0 = float(nb.get("x", 0))
                ny0 = float(nb.get("y", 0))
                nx1 = nx0 + float(nb.get("width", 0))
                ny1 = ny0 + float(nb.get("height", 0))
                nkey = (round(nx0, 1), round(ny0, 1), round(nx1, 1), round(ny1, 1))
                if thumbs and nkey in thumbs:
                    img = (
                        f"<div><img src='data:image/png;base64,{thumbs[nkey]}' "
                        f"style='max-width:100%' alt='{ntype} render'/></div>"
                    )
            except (TypeError, ValueError, AttributeError):
                pass
            labels = (content.get("metadata") or {}).get("figure_labels") or []
            parts.append(
                "<div class='eq'><b>{}</b> <span class='dim'>group={} {}</span>{}"
                "<div class='dim'>caption: {}</div>"
                "<div class='dim'>labels: {}</div></div>".format(
                    _esc(ntype),
                    _esc(meta.get("block_group")),
                    _esc("figure-neighbor" if meta.get("placement") else ""),
                    img,
                    _esc(content.get("caption_text") or "-"),
                    _esc(", ".join(labels) if labels else "-"),
                )
            )
        elif ntype == "form_area":
            hint = content.get("display_hint") or ""
            cmeta = content.get("metadata") or {}
            try:
                est = int(cmeta.get("estimated_lines", 3) or 3)
            except (TypeError, ValueError):
                est = 3
            est = max(1, min(est, 20))
            ruled = "".join("<div class='wline'>&nbsp;</div>" for _ in range(est))
            parts.append(
                f"<div class='abox'><b>answer space</b> "
                f"<span class='dim'>{_esc(hint)} · ~{est} lines</span>"
                f"{ruled}</div>" + _place_tag(n)
            )
        elif ntype == "equation":
            parts.append(
                "<div class='eq'>{} {}{}</div>".format(
                    _katex(content.get("latex", "")),
                    "<div class='dim'>label: {}</div>".format(_esc(content.get("label", "")))
                    if content.get("label")
                    else "",
                    _place_tag(n),
                )
            )
        elif ntype == "list":
            # x-derived levels — marker already in text (1., •, o), indent via x, no extra list bullet to avoid ••
            parts.append("<div class='out-list'>")
            for it in content.get("items", []) or []:
                text = it.get("text") or {}
                runs = text.get("runs", []) or []
                lvl = int((it.get("metadata") or {}).get("level", 0) or 0)
                indent = f"margin-left:{lvl * 18}px"
                laned = _laned_html(it.get("lines"))
                if laned is None:
                    parts.append(
                        f"<div style='{indent}'> {''.join(_run_span(r) for r in runs if isinstance(r, dict))}</div>"
                    )
                else:
                    parts.append(f"<div style='{indent}'>{laned}</div>")
            parts.append("</div>" + _place_tag(n))
        elif ntype in ("heading", "caption"):
            text = content.get("text") or {}
            runs = text.get("runs", []) or []
            laned = _laned_html(content.get("lines")) if ntype == "heading" else None
            if laned is None:
                parts.append(
                    "<h4>{}</h4>".format(
                        "".join(_run_span(r) for r in runs if isinstance(r, dict))
                    )
                    + _place_tag(n)
                )
            else:
                parts.append(f"<h4>{laned}</h4>" + _place_tag(n))
        else:
            text = content.get("text") or {}
            runs = text.get("runs", []) or []
            if isinstance(text, dict) and not runs and text.get("text"):
                parts.append("<p>{}</p>".format(_esc(text.get("text"))) + _place_tag(n))
            else:
                laned = _laned_html(content.get("lines"))
                if laned is None:
                    parts.append(
                        "<p>{}</p>".format(
                            "".join(_run_span(r) for r in runs if isinstance(r, dict))
                        )
                        + _place_tag(n)
                    )
                else:
                    parts.append(f"<div>{laned}</div>" + _place_tag(n))
    parts.append("</div>")
    return "".join(parts)


def _emitted_for_bbox(nodes: list, bbox) -> str:
    """Render emitted node content overlapping a layout line bbox.

    Covers paragraph/heading text runs, equation latex + grouping
    metadata (block_group, layout_row/col), and list items. Matched by
    bbox overlap instead of group ids so slivers that failed to unite
    still show what the book actually got.
    """
    x0, y0, x1, y1 = (float(v) for v in bbox)

    def _node_box(n: dict) -> list:
        # emit uses {"x","y","width","height"} dicts; be liberal.
        b = n.get("bbox") or {}
        if isinstance(b, dict):
            x = float(b.get("x", 0))
            y = float(b.get("y", 0))
            return [x, y, x + float(b.get("width", 0)), y + float(b.get("height", 0))]
        try:
            return [float(v) for v in b]
        except (TypeError, ValueError):
            return [0.0, 0.0, 0.0, 0.0]

    def _overlaps(nb: list) -> bool:
        nx0, ny0, nx1, ny1 = nb
        return not (nx1 < x0 or nx0 > x1 or ny1 < y0 or ny0 > y1)

    def _run_row(r: dict) -> str:
        style = r.get("style") or {}
        font = style.get("font") or {}
        meta = r.get("metadata") or style.get("metadata") or {}
        return "<tr><td>{}</td><td>{}</td><td>{}{}{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            _esc(r.get("text", "")),
            _esc(font.get("name", "")),
            "B" if font.get("is_bold") else "",
            "I" if font.get("is_italic") else "",
            (" sub" if math_sub(r) else "") + (" sup" if math_sup(r) else ""),
            _esc(font.get("color", "") or "-"),
            "MATH" if meta.get("math") else "",
            _esc(r.get("link_target", "") or ""),
        )

    def _runs_table(runs: list, title: str) -> str:
        runs = [r for r in runs if isinstance(r, dict)]
        if not runs:
            return ""
        return (
            f"<div class='runs'><b>{_esc(title)}</b> (bbox overlap):"
            "<table><tr><th>text</th><th>font</th><th>style</th>"
            "<th>color</th><th>math</th><th>link</th></tr>{}</table></div>".format(
                "".join(_run_row(r) for r in runs)
            )
        )

    out: list[str] = []
    for n in nodes:
        if not _overlaps(_node_box(n)):
            continue
        content = n.get("content") or {}
        ntype = content.get("type", "?")
        md = n.get("metadata") or {}
        head = (
            "<div class='runs'><b>emitted {} node</b> group={} row={} col={} kind={}</div>".format(
                _esc(ntype),
                _esc(md.get("block_group")),
                _esc(md.get("layout_row")),
                _esc(md.get("layout_col")),
                _esc(md.get("v3_kind")),
            )
        )
        if ntype == "equation":
            out.append(
                head
                + "<div class='runs latex'>latex: {}</div>".format(
                    _katex(content.get("latex", ""))
                )
            )
        elif ntype == "list":
            first = True
            for it in content.get("items", []) or []:
                text = it.get("text") or {}
                lvl = (it.get("metadata") or {}).get("level")
                out.append(
                    (head if first else "")
                    + _runs_table(text.get("runs", []), f"list item (level {lvl})")
                )
                first = False
        else:
            text = content.get("text") or {}
            out.append(head + _runs_table(text.get("runs", []), "text runs"))
    return "".join(out)


def math_sub(r: dict) -> bool:
    return bool((r.get("style") or {}).get("is_subscript"))


def math_sup(r: dict) -> bool:
    return bool((r.get("style") or {}).get("is_superscript"))


_CSS = """
body{font-family:ui-sans-serif,system-ui,sans-serif;background:#f4f6f8;color:#111827;margin:0;padding:16px}
h1{font-size:20px}h2{font-size:16px;margin:18px 0 6px}.dim{color:#6b7280;font-weight:normal;font-size:13px}
.meta{font-family:ui-monospace,monospace;font-size:12px;background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:8px 10px;margin:6px 0}
.pwrap{display:flex;gap:16px;align-items:flex-start}
.pimg{position:relative;flex:0 1 auto;max-width:760px;box-shadow:0 1px 6px rgba(0,0,0,.18);background:#fff}
.pimg img{display:block;width:100%}
.overlay{position:absolute;inset:0}
.ln{position:absolute;border:1.5px solid;box-sizing:border-box;cursor:pointer;background:rgba(255,255,255,0.06)}
.ln .tag{position:absolute;top:-3px;left:-3px;font-size:9px;background:#111827;color:#fff;border-radius:4px;padding:0 3px;line-height:1.5}
.ln.sel{outline:3px solid #111827;background:rgba(255,255,0,0.12)}
.detail{flex:1 1 340px;min-width:300px;max-height:900px;overflow:auto;background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:10px 12px;font-size:13px;position:sticky;top:12px}
.detail table{border-collapse:collapse;width:100%;font-size:12px;margin-top:6px}
.detail td,.detail th{border:1px solid #e5e7eb;padding:2px 5px;text-align:left;font-family:ui-monospace,monospace}
.detail th{background:#f3f4f6}
.runs{margin-top:8px;border-top:1px dashed #d1d5db;padding-top:6px}
.ldata{display:none}
.rendered{flex:1 1 340px;min-width:300px;max-height:900px;overflow:auto;background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:10px 12px;font-size:14px;position:sticky;top:12px}
.rendered h3{margin:0 0 2px;font-size:14px}.rendered h4{margin:10px 0 4px;font-size:14px}
.rendered p{margin:4px 0}
.rendered .eq{margin:6px 0;padding:6px 8px;background:#f9fafb;
border:1px solid #e5e7eb;border-radius:6px;
font-size:calc(15px * var(--eq-zoom,1));overflow-x:auto}
.rendered .eq .eqtex{font-size:1em}
.rendered table.grid td .eqtex{font-size:calc(1em * var(--eq-zoom,1))}
.rendered ul.out-list{margin:4px 0;padding-left:22px}
.rendered table.grid{border-collapse:collapse;margin:6px 0;font-size:13px}
.rendered table.grid th,.rendered table.grid td{border:1px solid #d1d5db;
padding:3px 7px;text-align:left;vertical-align:top}
.rendered .abox{border:2px dashed #94a3b8;border-radius:8px;
padding:6px 8px;margin:6px 0;background:#f8fafc}
.rendered .wline{border-bottom:1px solid #cbd5e1;height:22px}
body.hide-pimg .pimg{display:none}
body.hide-detail .detail{display:none}
body.hide-pimg .rendered,body.hide-detail .rendered{flex:1 1 auto;max-height:none}
.toolbar{position:sticky;top:0;background:#f4f6f8;padding:8px 0;z-index:5}
.toolbar label{margin-right:14px;font-size:13px}
section.page{border-top:2px solid #e5e7eb;margin-top:10px}
.k-prose{border-style:solid}.k-bullet-list{border-style:solid}.k-equation-set{border-style:double;border-width:3px}
.k-figure{border-style:dashed}.k-table{border-style:dotted}.k-caption{border-style:dotted}.k-heading{border-style:solid;border-width:3px}
body.hide-lines .ln{display:none}
body.hide-tags .tag{display:none}
table.dry-hist{border-collapse:collapse;font-size:12px;margin:6px 0;background:#fff}
table.dry-hist td,table.dry-hist th{border:1px solid #e5e7eb;padding:2px 8px;
text-align:left;font-family:ui-monospace,monospace}
table.dry-hist th{background:#f3f4f6}
.ln.culprit-fail{border:2px solid #dc2626;background:rgba(220,38,38,0.08)}
.ln.culprit-degraded{border:2px solid #d97706;background:rgba(217,119,6,0.08)}
.ln.culprit-region{border:2px dashed #2563eb;background:none}
.kmath{font-size:1.12em}
.kmath .katex-display{margin:0}
code.eqtex{color:#6b7280;font-size:0.86em}
"""

_KATEX_BASE = "https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/"
_KATEX_HEAD = (
    '<link rel="stylesheet" href="' + _KATEX_BASE + 'katex.min.css">\n'
    '<script defer src="' + _KATEX_BASE + 'katex.min.js"></script>\n'
    '<script defer src="' + _KATEX_BASE + 'katex-auto-render.min.js">'
    "</script>\n"
)

_KATEX_INIT = """
<script>
window.addEventListener('load', function() {
  if (window.renderMathInElement) {
    renderMathInElement(document.body, {
      delimiters: [{left: '\\\\(', right: '\\\\)', display: false}],
      throwOnError: false
    });
  }
});
</script>
"""


def _katex(latex: object) -> str:
    """Typeset math plus its source: rendered KaTeX span followed by the
    raw source in <code> (proof needs both; the render degrades to
    source when offline or on parse errors)."""
    src = _esc(latex or "")
    if not str(latex or "").strip():
        return f"<code class='eqtex'>{src}</code>"
    return f"<span class='kmath'>\\({_esc(latex)}\\)</span> <code class='eqtex'>{src}</code>"


_JS = """
document.addEventListener('click', (ev) => {
  const box = ev.target.closest('.ln');
  document.querySelectorAll('.ln.sel').forEach(el => el.classList.remove('sel'));
  if (!box) return;
  box.classList.add('sel');
  const sec = box.closest('section.page');
  const pid = sec.id.replace(/^p/, '');
  const lid = box.getAttribute('data-lid');
  const src = document.getElementById('ld-' + pid + '-' + lid);
  const dst = sec.querySelector('.detail');
  if (!src || !dst) return;
  dst.innerHTML =
    '<b>line ' + lid + '</b> kind=' + src.dataset.kind +
    ' bullet=' + src.dataset.bullet + ' math=' + src.dataset.math +
    ' grid=(' + src.dataset.grid + ') cluster=' + src.dataset.cluster +
    ' read=' + src.dataset.read +
    ' stream=' + src.dataset.stream + ' reason=' + src.dataset.reason +
    '<div style="margin:4px 0">text: <code>' + (src.dataset.text || '').slice(0, 300) + '</code></div>' +
    src.innerHTML;
});
function toggle(cls, on) { document.body.classList.toggle(cls, !on); }
var eqZoom = 1;
function eqZoomBy(f) {
  eqZoom = Math.min(3, Math.max(0.75, eqZoom * f));
  document.querySelectorAll('.rendered').forEach(function(el) {
    el.style.setProperty('--eq-zoom', eqZoom);
  });
  var lab = document.getElementById('eqzoom-lab');
  if (lab) lab.textContent = Math.round(eqZoom * 100) + '%';
}
function eqZoomReset() {
  eqZoom = 1;
  document.querySelectorAll('.rendered').forEach(function(el) {
    el.style.setProperty('--eq-zoom', 1);
  });
  var lab = document.getElementById('eqzoom-lab');
  if (lab) lab.textContent = '100%';
}
"""


def _dry_run_main(abs_path: str, idxs: list[int], out: Path, args) -> int:
    """Extraction-loop dry run: per-page loop history + culprit overlays.

    Read-only (no DB writes): runs extract_page_layout on each page in
    order — mirroring production, keeper state accumulating as the real
    pipeline sees it — then renders the improvement story (attempt table,
    culprit node boxes, native region boxes, finding messages) for
    human verification before the loop ships with persistence.
    """
    import pymupdf as fitz  # noqa: PLC0415

    from learning_platform.pipeline.document import emit as emit_mod  # noqa: PLC0415
    from learning_platform.pipeline.document import segment as segment_mod  # noqa: PLC0415
    from learning_platform.pipeline.document.runner import extract_page_layout  # noqa: PLC0415
    from learning_platform.verification.ground_truth import extract_page_view  # noqa: PLC0415

    segment_mod.clear_furniture_cache()
    sections = []
    doc = fitz.open(abs_path)
    try:
        w, h = float(doc[0].rect.width), float(doc[0].rect.height)
        for i in idxs:
            page = doc[i]
            best, history = extract_page_layout(page, abs_path)
            nodes = emit_mod.emit_nodes(best)
            view = extract_page_view(abs_path, i + 1)
            pix = page.get_pixmap(dpi=110)
            buf = io.BytesIO(pix.tobytes("png"))
            img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            sections.append(_dry_run_section(i + 1, best, history, nodes, w, h, img_b64, view))
            att = [(hh["attempt"], hh["issues"]) for hh in history]
            print(f"page {i + 1}: attempts={att}", flush=True)
    finally:
        doc.close()

    title = f"{_esc(Path(abs_path).name)} — extraction dry run (pages {args.pages})"
    html_doc = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{title}</title><style>{_CSS}</style>{_KATEX_HEAD}</head><body>"
        f"<h1>{title}</h1>"
        "<div class='meta'>Loop: segment→verify, area-scoped repairs, max 3 attempts. "
        "Red = fail finding, amber = degraded, blue dashed = implicated native region. "
        "Attempt history shows the improvement story per page.</div>"
        + "\n".join(sections)
        + f"<script>{_JS}</script>"
        + _KATEX_INIT
        + "</body></html>"
    )
    out.write_text(html_doc, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size // 1024} KiB)", flush=True)
    return 0


def _dry_run_section(
    page_no1: int, layout, history: list, nodes: list, w: float, h: float, img_b64: str, view
) -> str:
    """One dry-run page: attempt table, culprit overlay, finding messages."""
    parts: list[str] = []
    parts.append(f"<section class='page' id='p{page_no1}'>")
    n_issues = history[-1]["issues"] if history else -1
    parts.append(
        f"<h2>page {page_no1} <span class='dim'>final issues={n_issues} "
        f"attempts={len(history)}</span></h2>"
    )
    # Attempt history table.
    parts.append(
        "<table class='dry-hist'><tr><th>att</th><th>issues</th><th>families</th>"
        "<th>blocks</th><th>passes</th><th>guard</th><th>ink</th></tr>"
    )
    for hh in history:
        fams = ",".join(hh.get("families", [])) or "—"
        blks = ",".join(str(b) for b in hh.get("blocks", [])) or "—"
        guard_bits = []
        for k in ("migrated", "reverted_splits", "rescued", "restructured"):
            v = hh.get(k) or []
            if v:
                guard_bits.append(f"{k}={','.join(str(x) for x in v)}")
        guard = ";".join(guard_bits) or ("—" if hh["attempt"] == 1 else "clean")
        parts.append(
            f"<tr><td>{hh['attempt']}</td><td><b>{hh['issues']}</b></td>"
            f"<td>{_esc(fams)}</td><td>{_esc(blks)}</td>"
            f"<td>{len(hh.get('passes', []))}</td>"
            f"<td>{_esc(guard)}</td>"
            f"<td>{'ok' if hh.get('ink_ok', True) else '<b>DROPPED</b>'}</td></tr>"
        )
    parts.append("</table>")
    # Culprit overlay: finding node boxes + implicated native regions.
    node_box = {}
    for n in nodes:
        if isinstance(n, dict) and n.get("id") is not None:
            node_box[str(n["id"])] = n.get("bbox")
    sev_of: dict[str, str] = {}
    msg_of: dict[str, list[str]] = {}
    for f in getattr(layout, "findings", []) or []:
        sev = getattr(f, "severity", "")
        if sev not in ("fail", "degraded"):
            continue
        label = (
            f"{getattr(f, 'check', '')}/{getattr(f, 'subkind', '') or '—'}: "
            f"{getattr(f, 'evidence', '')}"
        )
        for nid in getattr(f, "node_ids", []) or []:
            sev_of[str(nid)] = "fail" if sev == "fail" else sev_of.get(str(nid), "degraded")
            msg_of.setdefault(str(nid), []).append(label)
    parts.append(
        "<div class='pwrap'><div class='pimg'>"
        f"<img src='data:image/png;base64,{img_b64}' alt='page {page_no1} render'/>"
        "<div class='overlay'>"
    )
    for nid, sev in sev_of.items():
        b = node_box.get(nid)
        if not b:
            continue
        try:
            if isinstance(b, dict):
                x, y, ww, hh = (float(b.get(k, 0)) for k in ("x", "y", "width", "height"))
            else:
                x0, y0, x1, y1 = (float(v) for v in b)
                x, y, ww, hh = x0, y0, x1 - x0, y1 - y0
        except (TypeError, ValueError):
            continue
        if ww <= 0 or hh <= 0:
            continue
        l, t, pw, ph = _pct((x, y, x + ww, y + hh), w, h)
        tip = f"{nid[:8]} [{sev}] " + " | ".join(msg_of[nid][:2])
        cls = "culprit-fail" if sev == "fail" else "culprit-degraded"
        parts.append(
            f"<div class='ln {cls}' title='{_esc(tip)}' "
            f"style='left:{l:.2f}%;top:{t:.2f}%;width:{pw:.2f}%;height:{ph:.2f}%;'>"
            f"<span class='tag'>{_esc(nid[:6])}</span></div>"
        )
    rid_seen: set[int] = set()
    for f in getattr(layout, "findings", []) or []:
        for ri in getattr(f, "region_ids", []) or []:
            if ri in rid_seen:
                continue
            rid_seen.add(ri)
            if not (0 <= ri < len(view.regions)):
                continue
            r = view.regions[ri]
            try:
                bx0, by0, bx1, by1 = (float(v) for v in r.bbox)
            except (TypeError, ValueError):
                continue
            l, t, pw, ph = _pct((bx0, by0, bx1, by1), w, h)
            parts.append(
                f"<div class='ln culprit-region' "
                f"title='{_esc('native region ' + str(ri) + ': ' + r.text[:80])}' "
                f"style='left:{l:.2f}%;top:{t:.2f}%;width:{pw:.2f}%;height:{ph:.2f}%;'></div>"
            )
    parts.append("</div></div>")
    # Finding messages.
    parts.append("<div class='detail'><b>findings</b><table>")
    for f in getattr(layout, "findings", []) or []:
        sev = getattr(f, "severity", "")
        if sev not in ("fail", "degraded"):
            continue
        nids = ",".join(str(i)[:6] for i in (getattr(f, "node_ids", []) or []))
        parts.append(
            f"<tr><td>{_esc(sev)}</td><td>{_esc(getattr(f, 'check', ''))}</td>"
            f"<td>{_esc(getattr(f, 'subkind', '') or '—')}</td>"
            f"<td>blk {getattr(f, 'block_index', -1)}</td>"
            f"<td>{_esc(nids)}</td><td>{_esc(getattr(f, 'evidence', ''))}</td></tr>"
        )
    parts.append("</table></div></div></section>")
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", help="absolute or relative PDF path")
    ap.add_argument("--pages", default="all", help="e.g. 11, 5-8, or all (1-based)")
    ap.add_argument("--stage", default="emit", choices=["segment", "detect", "resolve", "emit"])
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("-o", "--out", default=None, help="output HTML path")
    ap.add_argument(
        "--math-tree",
        action="store_true",
        help="render equations via the PEMDAS tree (else legacy)",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="extraction-loop dry run: segment→verify with area-scoped "
        "repairs (max 3 attempts), rendering per-attempt improvement, "
        "culprit overlays, and finding messages. No DB writes.",
    )
    args = ap.parse_args(argv)

    import pymupdf as fitz  # noqa: PLC0415

    abs_path = str(Path(args.pdf).expanduser().resolve())
    doc = fitz.open(abs_path)
    try:
        idxs = _parse_pages(args.pages, len(doc))
    finally:
        doc.close()
    if not idxs:
        print("no pages selected", file=sys.stderr)
        return 2

    stem = Path(abs_path).stem.replace(" ", "_")
    tag = "dryrun" if args.dry_run else args.stage
    out = Path(args.out) if args.out else Path("output") / f"{stem}_p{args.pages}_{tag}.html"
    out.parent.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        return _dry_run_main(abs_path, idxs, out, args)

    # Document-level furniture via repetition: segment all first, then finalize across pages, then detect/resolve
    # If no text repeats in top/bottom zone, nothing is furniture — handles books with no header.
    from learning_platform.pipeline.document import segment as _seg_mod

    _seg_mod.clear_furniture_cache()
    # Pre-segment to populate repetition cache (also builds layouts)
    pre_layouts = {}
    doc = fitz.open(abs_path)
    try:
        for i in idxs:
            page = doc[i]
            pre_layouts[i] = _seg_mod.segment_page(page)
    finally:
        doc.close()
    # Finalize repetition: any top/bottom text that appears on ≥2 pages at similar x becomes header/footer for all
    _seg_mod.finalize_furniture(list(pre_layouts.values()))
    sections = []
    for i in idxs:
        layout, nodes, w, h, img, thumbs = _run_layout(
            abs_path, i, args.stage, pre_layout=pre_layouts.get(i)
        )
        sections.append(_page_section(i + 1, layout, nodes, w, h, img, args.stage, thumbs))
        print(
            f"page {i + 1}: lines="
            f"{sum(len(b.lines) for c in layout.columns for b in c.blocks)} "
            f"nodes={len(nodes)}",
            flush=True,
        )

    title = f"{_esc(Path(abs_path).name)} — {args.stage} (pages {args.pages})"
    html_doc = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{title}</title><style>{_CSS}</style>{_KATEX_HEAD}</head><body>"
        f"<h1>{title}</h1>"
        "<div class='toolbar'>"
        "<label><input type='checkbox' checked onchange=\"toggle('hide-lines', this.checked)\"> line boxes</label>"
        "<label><input type='checkbox' checked onchange=\"toggle('hide-tags', this.checked)\"> tags</label>"
        "<label><input type='checkbox' checked "
        "onchange=\"toggle('hide-pimg', this.checked)\"> source page</label>"
        "<label><input type='checkbox' checked "
        "onchange=\"toggle('hide-detail', this.checked)\"> inspector</label>"
        "<span class='dim'>equations: <button onclick='eqZoomBy(1.25)'>A+</button>"
        "<button onclick='eqZoomBy(0.8)'>A&minus;</button>"
        "<button onclick='eqZoomReset()'>reset</button>"
        " <span id='eqzoom-lab'>100%</span></span>"
        "<span class='dim'>click a numbered box to inspect spans, roles, emitted runs "
        "(uncheck source page / inspector to expand the rendered output)</span>"
        "</div>" + "\n".join(sections) + f"<script>{_JS}</script>" + _KATEX_INIT + "</body></html>"
    )
    out.write_text(html_doc, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size // 1024} KiB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
