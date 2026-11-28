"""Table- and figure-vs-print verification across pages + HTML report.

Usage: verify_table.py <report.html> <page1.pdf> [@pageno] [<page2.pdf> [@pageno] ...]
Page number follows its pdf with @ (default 0): verify_table.py out.html a2_p16.pdf chap08.pdf@28

Per page: runs the pipeline once, writes the comparison viewer HTML
(page image + extracted tables and figures), verifies every table and
figure node against print (glyphs + ruling + image/vector art
straight from the page) plus the viewer==product cross-check.
Report lists failures with links to the per-page comparison HTML and
extracted-vs-original counts. Report-only; exit 0 iff every table
and figure on every page passes.
"""
import html
import os
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "pdfs/scripts")

from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.models import BlockKind
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import (
    clear_furniture_cache,
    segment_page,
)
from learning_platform.verification.figure_verify import verify_figures_page
from learning_platform.verification.table_verify import verify_table_page
from table_driver import KATEX_HEAD, collect_tables, render_html

import fitz


def _parse_args(argv):
    pages = []
    pending = None
    for a in argv:
        if a.startswith("@"):
            if pending is not None:
                pages.append((pending, int(a[1:])))
                pending = None
        else:
            if pending is not None:
                pages.append((pending, 0))
            pending = a
    if pending is not None:
        pages.append((pending, 0))
    return pages


def _node_latex_table(node):
    """Node grid HTML: equation cells rendered as KaTeX, rest as text."""
    out = ["<table class='grid'>"]
    for r in node.get("content", {}).get("rows", []) or []:
        tds = []
        for c in (r.get("cells", []) or []):
            if not isinstance(c, dict):
                continue
            try:
                md = c.get("metadata", {}) or {}
                if md.get("kind") == "equation" and md.get("latex"):
                    body = "\\(" + str(md["latex"]) + "\\)"
                else:
                    body = "<br>".join(html.escape(str(p.get("text", "")))
                                       for p in (c.get("content", []) or [])
                                       if isinstance(p, dict))
                attrs = ""
                if int(c.get("col_span", 1) or 1) > 1:
                    attrs += f" colspan='{int(c['col_span'])}'"
                tds.append(f"<td{attrs}>{body}</td>")
            except (TypeError, ValueError):
                continue
        out.append("<tr>" + "".join(tds) + "</tr>")
    out.append("</table>")
    return "\n".join(out)


CSS = """body{font-family:Georgia,serif;margin:0;color:#111;padding:16px 24px;max-width:1100px}
table{border-collapse:collapse;margin:8px 0}td,th{border:1px solid #999;padding:3px 10px;font-size:13px;text-align:left;vertical-align:top}
.pass{color:#0a0}.fail{color:#c00}.skip{color:#888}h2{margin-top:26px}.ev{font-family:monospace;font-size:12px}
"""


def main() -> int:
    report_html = sys.argv[1]
    outdir = os.path.dirname(os.path.abspath(report_html))
    pages = _parse_args(sys.argv[2:])
    if not pages:
        print("usage: verify_table.py <report.html> <page.pdf> [@pageno] ...")
        return 2
    all_ok, sections = True, []
    totals = {"tables": 0, "figures": 0, "pass": 0, "fail": 0}
    for page_pdf, pageno in pages:
        tag = os.path.basename(page_pdf).replace(".pdf", "") + f"_p{pageno}"
        viewer_name = f"verify-{tag}.html"
        clear_furniture_cache()
        doc = fitz.open(page_pdf)
        try:
            import base64
            import io
            page = doc[pageno]
            pix = page.get_pixmap(dpi=110)
            img = base64.b64encode(io.BytesIO(pix.tobytes("png")).getvalue()).decode()
            prect = tuple(float(v) for v in page.rect)
            lay = segment_page(page)
            detect_page(lay, page)
            lay = resolve_page(lay, page)
            nodes = emit_nodes(lay)
            tables = collect_tables(lay)
            fignodes = [n for n in nodes
                        if n.get("content", {}).get("type") == "figure"]
        finally:
            doc.close()
        with open(os.path.join(outdir, viewer_name), "w") as f:
            f.write(render_html(page_pdf, pageno, tables, img, prect,
                                figures=fignodes))
        rep = verify_table_page(page_pdf, pageno, nodes, tables)
        frep = verify_figures_page(page_pdf, pageno, nodes)
        ok = rep["verdict"] == "pass" and frep["verdict"] in ("pass", "skip")
        all_ok = all_ok and ok
        totals["tables"] += len(rep["tables"])
        totals["figures"] += len(frep["figures"])
        totals["pass" if ok else "fail"] += 1
        c = rep.get("counts", {}).get("extracted", {})
        o = rep.get("counts", {}).get("original", {})
        sec = [f"<h2>{html.escape(page_pdf)} p{pageno} — "
               f"<span class='{'pass' if ok else 'fail'}'>{rep['verdict']}</span> "
               f"<a href='{viewer_name}'>comparison view</a></h2>",
               f"<div>extracted: {c.get('tables', 0)} tables, {c.get('cells', 0)} cells, "
               f"{c.get('lines', 0)} fenced lines, {c.get('chars', 0)} chars"
               f" · original: {o.get('glyphs', 0)} glyphs, {o.get('print_lines', 0)} print lines, "
               f"{o.get('ruled_grids', 0)} ruled grids</div>"]
        _nboxes = []
        for _n in nodes:
            if _n.get("content", {}).get("type") != "table":
                continue
            try:
                _b = _n.get("bbox", {})
                _nboxes.append((_n, (float(_b.get("x", 0)), float(_b.get("y", 0)),
                                     float(_b.get("x", 0)) + float(_b.get("width", 0)),
                                     float(_b.get("y", 0)) + float(_b.get("height", 0)))))
            except (TypeError, ValueError, AttributeError):
                continue
        for t in rep["tables"]:
            cls = t["verdict"]
            sec.append(f"<h3>table {t.get('table')} {t.get('bbox', '')} — "
                       f"<span class='{cls}'>{cls}</span></h3>")
            _tb = t.get("bbox") or ()
            _best, _biou = None, 0.0
            for _n, _nb in _nboxes:
                try:
                    _ix = max(0.0, min(_tb[2], _nb[2]) - max(_tb[0], _nb[0]))
                    _iy = max(0.0, min(_tb[3], _nb[3]) - max(_tb[1], _nb[1]))
                    _ua = (max(_tb[2] - _tb[0], 0.0) * max(_tb[3] - _tb[1], 0.0)
                           + max(_nb[2] - _nb[0], 0.0) * max(_nb[3] - _nb[1], 0.0)
                           - _ix * _iy)
                    _s = (_ix * _iy / _ua) if _ua > 0 else 0.0
                except (TypeError, IndexError):
                    _s = 0.0
                if _s > _biou:
                    _best, _biou = _n, _s
            if _best is not None and _biou > 0.5:
                sec.append(_node_latex_table(_best) + "<p><i>node grid (equations rendered)</i></p>")
            for name, (st, ev) in t.get("checks", {}).items():
                sec.append(f"<div><b>{html.escape(name)}</b> "
                           f"<span class='{st}'>{st}</span> "
                           f"<span class='ev'>{html.escape(ev[:400])}</span></div>")
        for f in frep["figures"]:
            cls = f["verdict"]
            sec.append(f"<h3>figure {f.get('figure')} {f.get('bbox', '')} — "
                       f"<span class='{cls}'>{cls}</span></h3>")
            if f.get("caption_print") or f.get("caption_node"):
                sec.append(
                    f"<div>print caption: <span class='ev'>"
                    f"{html.escape(str(f.get('caption_print', ''))[:200])}</span><br>"
                    f"node caption: <span class='ev'>"
                    f"{html.escape(str(f.get('caption_node', ''))[:200])}</span></div>")
            for name, (st, ev) in f.get("checks", {}).items():
                sec.append(f"<div><b>{html.escape(name)}</b> "
                           f"<span class='{st}'>{st}</span> "
                           f"<span class='ev'>{html.escape(ev[:400])}</span></div>")
        sections.append("\n".join(sec))
        print(f"{page_pdf} p{pageno}: tables={rep['verdict']} "
              f"figures={frep['verdict']} "
              f"({len(rep['tables'])} tables, {len(frep['figures'])} figures)")
    with open(report_html, "w") as f:
        f.write(f"<html><head><style>{CSS}</style>{KATEX_HEAD}</head><body>"
                f"<h1>table+figure verification: {totals['pass']}/{totals['pass'] + totals['fail']} pages pass, "
                f"{totals['tables']} tables, {totals['figures']} figures</h1>"
                + "\n".join(sections) + "</body></html>")
    print(f"wrote {report_html}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
