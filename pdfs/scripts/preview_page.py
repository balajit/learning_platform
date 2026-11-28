"""Debug preview: canonical document nodes for one page as standalone HTML.

Usage: preview_page.py <page.pdf> <out.html>
Runs segment -> detect -> resolve -> emit and renders every node in
order: headings, paragraphs (with runs), tables (real <table>),
equations (latex in styled blocks), figures (caption + bbox),
form areas. Debug quality — content and reading order, not product
styling. Never part of the pipeline; reads the repo src in place.
"""
import html
import sys

sys.path.insert(0, "src")

import fitz

from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import (
    clear_furniture_cache,
    segment_page,
)


def _rich_text(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        runs = value.get("runs", [])
        return "".join(str(r.get("text", "") if isinstance(r, dict) else r)
                       for r in runs or [])
    if isinstance(value, list):
        return "".join(_rich_text(v) for v in value)
    return str(value or "")


def _run_html(run: object) -> str:
    """One content run with the document's own style, applied as-is.

    Bold/size/italic/sub/superscript ride from the span style captured
    in canonical content — never inferred, never normalized away.
    """
    if not isinstance(run, dict):
        return html.escape(str(run))
    text = html.escape(str(run.get("text", "")))
    if not text:
        return ""
    style = run.get("style") or {}
    font = (style.get("font") or {}) if isinstance(style, dict) else {}
    try:
        size_px = float(font.get("size") or 0.0) * 96.0 / 72.0
    except (TypeError, ValueError):
        size_px = 0.0
    try:
        shift = float(style.get("baseline_shift") or 0.0)
    except (TypeError, ValueError):
        shift = 0.0
    # Same 1.0pt floor as the page-data test: print-baseline jitter
    # stays flat, script displacement renders raised/lowered.
    if shift > 1.0:
        text = f"<sup>{text}</sup>"
    elif shift < -1.0:
        text = f"<sub>{text}</sub>"
    css = ""
    if size_px > 0:
        css += f"font-size:{size_px:.1f}px;"
    if not css and not font.get("is_bold") and not font.get("is_italic"):
        return text
    if font.get("is_bold"):
        text = f"<b>{text}</b>"
    if font.get("is_italic"):
        text = f"<i>{text}</i>"
    if css:
        return f"<span style=\"{css}\">{text}</span>"
    return text


def _cell_html(cell: object) -> tuple:
    if isinstance(cell, str):
        return html.escape(cell), ""
    if isinstance(cell, dict):
        parts = [_run_html(chunk) for chunk in cell.get("content", []) or []]
        text = "".join(parts).strip() or html.escape(str(cell.get("text", "")))
        try:
            colspan = int(cell.get("col_span", 1) or 1)
        except (TypeError, ValueError):
            colspan = 1
        try:
            rowspan = int(cell.get("row_span", 1) or 1)
        except (TypeError, ValueError):
            rowspan = 1
        attrs = ""
        if colspan > 1:
            attrs += f" colspan=\"{colspan}\""
        if rowspan > 1:
            attrs += f" rowspan=\"{rowspan}\""
        return text, attrs
    return html.escape(str(cell)), ""


def _observed_border(edge_y: float, cb0: float, cb1: float,
                     segments: list) -> float:
    """Print weight of an observed rule on this cell edge, else 0.

    A segment counts when it sits on the edge (within its own print
    weight — the run's own thickness, no constant) and covers at
    least half the cell width. Inferred boundaries have no segments
    and draw nothing: whitespace separates, as on the page.
    """
    if cb1 <= cb0:
        return 0.0
    best = 0.0
    for s in segments or []:
        try:
            sx0, sy, sx1 = float(s[0]), float(s[1]), float(s[2])
            sw = max(float(s[3]) if len(s) > 3 else 0.0, 0.0)
        except (TypeError, ValueError, IndexError):
            continue
        if abs(sy - edge_y) > max(sw, 0.1):
            continue
        ov = min(sx1, cb1) - max(sx0, cb0)
        if ov >= 0.5 * (cb1 - cb0):
            best = max(best, sw)
    return best


def _node_html(node: dict) -> str:
    c = node.get("content", {}) or {}
    t = c.get("type", "?")
    if t == "heading":
        lvl = min(max(int(c.get("level", 2) or 2), 1), 6)
        return f"<h{lvl}>{html.escape(_rich_text(c.get('text', '')))}</h{lvl}>"
    if t == "paragraph":
        return f"<p>{html.escape(_rich_text(c.get('text', '')))}</p>"
    if t == "equation":
        return (f"<div class='eq'>{html.escape(str(c.get('latex', '')))}"
                f"</div>")
    if t == "table":
        # Observed ink draws, inferred structure doesn't: cell borders
        # appear only where a recorded rule segment sits on that edge
        # (print weight honored); everywhere else whitespace separates,
        # as on the page. Text renders with its captured source style.
        # Lattice tables carry no segment census (detected lines are the
        # observed boundaries by construction) and keep full borders.
        meta = c.get("metadata", {}) or {}
        grid = meta.get("grid") or {}
        bands = grid.get("rows") or []
        segs = (grid.get("rules", {}) or {}).get("segments", []) or []
        xb = [tuple(b) for b in (meta.get("x_bands") or [])]
        frame = bool((grid.get("rules", {}) or {}).get("outer_frame", False))
        out = ["<table class=\"tbl\">"] if (bands and frame) else ["<table>"]
        headers = c.get("headers") or []
        if headers:
            out.append("<tr>" + "".join(
                f"<th>{html.escape(str(h))}</th>"
                for h in headers) + "</tr>")
        rows = c.get("rows", []) or []
        for ri, row in enumerate(rows):
            cells = row.get("cells", row) if isinstance(row, dict) else []
            tds = []
            for ci, cell in enumerate(cells):
                text, attrs = _cell_html(cell)
                style = ""
                if bands and xb and ci < len(xb):
                    try:
                        cb0, cb1 = float(xb[ci][0]), float(xb[ci][1])
                        _band = bands[ri] if ri < len(bands) else None
                        y0 = float(_band.get("y0")) if isinstance(_band, dict) else (
                            float(_band[0]) if _band else None)
                    except (TypeError, ValueError, IndexError, AttributeError):
                        cb0, cb1, y0 = None, None, None
                    if y0 is not None and ri > 0:
                        w = _observed_border(y0, cb0, cb1, segs)
                        if w > 0:
                            px = max(1, round(w * 96.0 / 72.0))
                            style += f"border-top:{px}px solid #111;"
                if style:
                    attrs += f" style=\"{style.strip()}\""
                tds.append(f"<td{attrs}>{text}</td>")
            out.append("<tr>" + "".join(tds) + "</tr>")
        cap = c.get("caption", "")
        if cap:
            out.append(f"<caption>{html.escape(str(cap))}</caption>")
        out.append("</table>")
        return "\n".join(out)
    if t == "figure":
        cap = _rich_text(c.get("caption_text", "") or "")
        labels = (c.get("metadata", {}) or {}).get("figure_labels", []) or []
        return ("<div class='fig'>[figure"
                + (f" — {html.escape(cap)}" if cap else "")
                + (f" — labels: {html.escape(', '.join(labels))}"
                   if labels else "")
                + "]</div>")
    if t == "form_area":
        return (f"<div class='form'>[form: "
                f"{html.escape(str(c.get('display_hint', '')))}]</div>")
    if t == "list":
        items = c.get("items", c.get("lines", [])) or []
        lis = "".join(f"<li>{html.escape(str(i))}</li>" for i in items)
        return f"<ul>{lis}</ul>"
    return f"<div class='unk'>[{html.escape(str(t))}]</div>"


CSS = """*{box-sizing:border-box}body{font-family:Georgia,serif;margin:0;
color:#111}.panes{display:flex;height:100vh}.pane{flex:1;overflow:auto;
padding:16px 20px}.pane.pdf{background:#333}.pane.doc{border-left:2px solid
#333}img.page{width:100%;background:#fff}table{border-collapse:collapse;
margin:12px 0}td,th{border:1px solid #999;padding:3px 8px;font-size:14px;
text-align:left}table.tbl{border:2px solid #111;border-collapse:collapse}
table.tbl td,table.tbl th{border-top:none;border-left:none;border-right:none;
border-bottom:none}.eq{background:#f4f4f4;border-left:3px solid #333;
padding:6px 10px;margin:8px 0;font-family:monospace;white-space:pre-wrap}
.fig{border:1px dashed #888;padding:6px 10px;margin:8px 0;color:#555}
.form{border:1px solid #aaa;padding:6px 10px;margin:8px 0;color:#555}
h1,h2,h3{margin:14px 0 6px}p{margin:6px 0}
"""


def main() -> None:
    import base64
    import io

    page_pdf, out_html = sys.argv[1], sys.argv[2]
    clear_furniture_cache()
    doc = fitz.open(page_pdf)
    try:
        pix = doc[0].get_pixmap(dpi=110)
        buf = io.BytesIO(pix.tobytes("png"))
        pdf_img = base64.b64encode(buf.getvalue()).decode()
        lay = segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        nodes = emit_nodes(lay)
    finally:
        doc.close()
    body = "\n".join(_node_html(n) for n in nodes)
    with open(out_html, "w") as f:
        f.write(f"<!doctype html><html><head><meta charset='utf-8'>"
                f"<title>{html.escape(page_pdf)}</title>"
                f"<style>{CSS}</style></head><body>"
                f"<div class='panes'>"
                f"<div class='pane pdf'><img class='page' "
                f"src='data:image/png;base64,{pdf_img}'></div>"
                f"<div class='pane doc'>"
                f"<h1>{html.escape(page_pdf)}</h1>\n{body}\n"
                f"</div></div></body></html>")
    print(f"wrote {out_html} ({len(nodes)} nodes)")


if __name__ == "__main__":
    main()
