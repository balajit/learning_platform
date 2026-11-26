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


def _cell_text(cell: object) -> str:
    if isinstance(cell, str):
        return cell
    if isinstance(cell, dict):
        parts: list[str] = []
        for chunk in cell.get("content", []) or []:
            if isinstance(chunk, dict):
                parts.append(str(chunk.get("text", "")))
            else:
                parts.append(str(chunk))
        return " ".join(p for p in parts if p).strip() or cell.get("text", "")
    return str(cell)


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
        out = ["<table>"]
        headers = c.get("headers") or []
        if headers:
            out.append("<tr>" + "".join(
                f"<th>{html.escape(_cell_text(h))}</th>"
                for h in headers) + "</tr>")
        for row in c.get("rows", []) or []:
            cells = row.get("cells", row) if isinstance(row, dict) else []
            out.append("<tr>" + "".join(
                f"<td>{html.escape(_cell_text(cell))}</td>"
                for cell in cells) + "</tr>")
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
text-align:left}.eq{background:#f4f4f4;border-left:3px solid #333;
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
