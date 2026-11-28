"""Driver + viewer for the table-generation stage.

Usage: table_driver.py <page.pdf> <out.html> [pageno=0]

Runs segment -> detect -> resolve (page-level layout stays untouched),
collects every TABLE block (the grid builder's output), prints a
terminal report, and writes a standalone HTML viewer:

  1. Page image with table-extent overlays (structure on print).
  2. Accurate structural <table> per grid (rows x cols, colspan/rowspan
     from table_cell_spans), cells filled with the actual cell text.
  3. Row view (record per row, cells joined) — currently OFF.

Raw text only — no normalization, no header inference. Never part of
the pipeline; reads the repo src in place.
"""
import html
import sys

sys.path.insert(0, "src")

import fitz

from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.models import BlockKind
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import (
    clear_furniture_cache,
    segment_page,
)


def _lines_of(cell_lines):
    try:
        return list(cell_lines or [])
    except TypeError:
        return []


def _line_text(ln):
    try:
        return str(ln.text)
    except AttributeError:
        return str(ln) if isinstance(ln, str) else ""


def _line_bbox(ln):
    try:
        x0, y0, x1, y1 = (float(v) for v in ln.bbox)
        return (x0, y0, x1, y1)
    except (TypeError, ValueError, IndexError, AttributeError):
        return None


def collect_tables(layout):
    """TABLE + matrixed-group blocks with grid data, in page order."""
    out = []
    for b in layout.blocks_in_order():
        kind = getattr(b, "kind", None)
        if kind == BlockKind.TABLE:
            out.append({
                "source": "lattice",
                "bbox": tuple(float(v) for v in b.bbox),
                "rows": int(getattr(b, "table_rows", 0) or 0),
                "cols": int(getattr(b, "table_cols", 0) or 0),
                "cells": getattr(b, "table_cells", None) or [],
                "cell_lines": getattr(b, "table_cell_lines", None) or [],
                "spans": list(getattr(b, "table_cell_spans", None) or []),
                "rowspans": list(getattr(b, "table_cell_rowspans", None) or []),
                "audit": dict(getattr(b, "table_audit", None) or {}),
                "subcells": dict(getattr(b, "table_subcells", None) or {}),
            })
        elif kind == BlockKind.MATRIXED_GROUP:
            mg = getattr(b, "matrixed_group", None)
            if mg is None:
                continue
            grows = list(getattr(mg, "grid_rows", None) or [])
            cells = [list(r) for r in (getattr(mg, "cells", None) or [])]
            nrows = len(cells) or len(grows)
            try:
                ncols = len(getattr(mg, "x_bands", None) or []) or max(
                    (len(r) for r in cells), default=0)
            except TypeError:
                ncols = max((len(r) for r in cells), default=0)
            rpos = {g: i for i, g in enumerate(grows)} if grows else {}
            # Same homing as emit (left edge vs the table's own slots —
            # page-grid stamps are not table column indices) plus the
            # same fragment join, so the viewer can never disagree
            # with the product it claims to show.
            try:
                from learning_platform.pipeline.document.inferred_grid import (
                    slot_index as _slot_index,
                )
            except Exception:  # noqa: BLE001 — fall back to stamps
                _slot_index = None
            try:
                from learning_platform.pipeline.document.tables import (
                    join_script_fragments as _join_frag,
                )
            except Exception:  # noqa: BLE001 — show the split lines
                _join_frag = None
            _slots = [tuple(x) for x in (getattr(mg, "x_bands", None) or [])]
            _pre = min(grows) - 1 if grows else -1
            grid = [[[] for _ in range(ncols)] for _ in range(nrows)]
            for ln in getattr(b, "lines", None) or []:
                try:
                    gr = int(getattr(ln, "grid_row", -1))
                except (TypeError, ValueError):
                    continue
                ri = rpos.get(gr)
                if ri is None:
                    if gr == _pre and grows:
                        ri = 0
                    else:
                        continue
                try:
                    ci = (_slot_index(float(ln.bbox[0]), _slots)
                          if _slot_index is not None else None)
                except (TypeError, ValueError, IndexError):
                    ci = None
                if ci is None or not (0 <= ci < ncols):
                    continue
                grid[ri][ci].append(ln)
            if _join_frag is not None:
                for _ri in range(nrows):
                    for _ci in range(ncols):
                        if len(grid[_ri][_ci]) > 1:
                            try:
                                grid[_ri][_ci] = _join_frag(grid[_ri][_ci])
                            except Exception:  # noqa: BLE001 — show split
                                continue
            out.append({
                "source": "matrixed",
                "bbox": tuple(float(v) for v in b.bbox),
                "rows": nrows,
                "cols": ncols,
                "cells": cells,
                "cell_lines": grid,
                "spans": [],
                "rowspans": [tuple(int(v) for v in s) for s in (
                    getattr(mg, "row_spans", None) or [])
                    if len(tuple(s)) > 2],
            })
    return out


def report(tables):
    print(f"tables: {len(tables)}")
    total_lines, total_cells = 0, 0
    for i, t in enumerate(tables):
        x0, y0, x1, y1 = t["bbox"]
        nlines = sum(len(_lines_of(c)) for row in t["cell_lines"]
                     for c in (row if isinstance(row, (list, tuple)) else []))
        ncells = sum(1 for row in t["cells"]
                     for c in (row if isinstance(row, (list, tuple)) else []))
        total_lines += nlines
        total_cells += ncells
        print(f"  table {i} [{t['source']}]: bbox=[{x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}] "
              f"{t['rows']}x{t['cols']} cells={ncells} lines={nlines} "
              f"spans={t['spans']}")
    print(f"total cells: {total_cells}, total fenced lines: {total_lines}")


def _span_maps(t):
    nrows = max(t["rows"], len(t["cells"]), len(t["cell_lines"]))
    ncols = t["cols"] or max(
        (len(r) for r in t["cells"] if isinstance(r, (list, tuple))), default=0)
    span_at, covered = {}, set()
    for s in t["spans"] or []:
        try:
            sr, sc, sw = int(s[0]), int(s[1]), int(s[2])
        except (TypeError, ValueError, IndexError):
            continue
        if sw < 2:
            continue
        span_at[(sr, sc)] = sw
        for k in range(1, sw):
            covered.add((sr, sc + k))
    rspan_at = {}
    for s in t.get("rowspans", []) or []:
        try:
            sr, sc, sh = int(s[0]), int(s[1]), int(s[2])
        except (TypeError, ValueError, IndexError):
            continue
        if sh < 2:
            continue
        rspan_at[(sr, sc)] = sh
        for k in range(1, sh):
            covered.add((sr + k, sc))
    return nrows, ncols, span_at, covered, rspan_at


def _cell_raw_text(t, ri, ci):
    """Raw text of one cell from fenced lines (falls back to cleaned grid)."""
    try:
        row = t["cell_lines"][ri]
        cl = row[ci] if isinstance(row, (list, tuple)) else []
    except (IndexError, TypeError):
        cl = []
    lines = _lines_of(cl)
    if lines:
        return "\n".join(_line_text(ln) for ln in lines)
    try:
        row = t["cells"][ri]
        c = row[ci] if isinstance(row, (list, tuple)) else ""
        return str(c or "")
    except (IndexError, TypeError):
        return ""


def _struct_table_html(t, idx):
    nrows, ncols, span_at, covered, rspan_at = _span_maps(t)
    out = [f"<table class='grid'><caption>table {idx} [{t['source']}] — "
           f"{t['rows']}x{t['cols']}</caption>"]
    for ri in range(nrows):
        tds = []
        for ci in range(ncols):
            if (ri, ci) in covered:
                continue
            raw = _cell_raw_text(t, ri, ci)
            # Subdivided cells render their inferred sub-columns (the
            # inference store); undivided cells render fenced text.
            _subs = sorted(
                (k for k in (t.get("subcells") or {})
                 if isinstance(k, (tuple, list)) and len(k) == 3
                 and k[0] == ri and k[1] == ci),
                key=lambda k: k[2])
            if _subs:
                _parts = []
                for _sk in _subs:
                    _se = (t.get("subcells") or {}).get(_sk, {}) or {}
                    _slns = _se.get("lines", []) or []
                    _sraw = "<br>".join(
                        html.escape(_line_text(_ln))
                        for _ln in _lines_of(_slns)) or "<i>empty</i>"
                    _parts.append(
                        f"<div class='sub'><span class='addr'>s{_sk[2]}</span>"
                        f"<br>{_sraw}</div>")
                body = "".join(_parts)
            else:
                body = "<br>".join(html.escape(ln)
                                   for ln in raw.split("\n")) if raw else "<i>empty</i>"
            attrs = ""
            if (ri, ci) in span_at:
                attrs += f" colspan='{span_at[(ri, ci)]}'"
            if (ri, ci) in rspan_at:
                attrs += f" rowspan='{rspan_at[(ri, ci)]}'"
            nlines = len(_lines_of(
                (t["cell_lines"][ri][ci]
                 if ri < len(t["cell_lines"]) and
                 isinstance(t["cell_lines"][ri], (list, tuple)) and
                 ci < len(t["cell_lines"][ri]) else [])))
            tds.append(f"<td{attrs} data-r='{ri}' data-c='{ci}'>"
                       f"<span class='addr'>r{ri} c{ci} · {nlines}ln</span>"
                       f"<br>{body}</td>")
        out.append("<tr>" + "".join(tds) + "</tr>")
    out.append("</table>")
    return "\n".join(out)


def _audit_html(t, idx) -> str:
    """Ledger panel: what the builder accounts for (eyes on the books)."""
    rep = (t.get("audit") or {}).get("fold", {})
    if not rep:
        return ""
    out = [f"<h3>table {idx} — ink ledger "
           f"({'clean' if rep.get('clean') else 'RESIDUE'})</h3>"]
    out.append(
        f"<div class='rec'>in={rep.get('n_in')} leaves={rep.get('n_leaves')} "
        f"unowned={len(rep.get('unowned', []))} "
        f"moved={len(rep.get('moved', []))} "
        f"duplicates={len(rep.get('duplicates', []))} "
        f"overflows={len(rep.get('overflows', []))} "
        f"withheld={len(rep.get('withheld', []))} "
        f"images={len(rep.get('images', []))} "
        f"residue-strokes={len(rep.get('residue', []))} "
        f"multi-lane-cells={len(rep.get('multi_lane', []))} "
        f"order-drift={len(rep.get('order_drift', []))} "
        f"vertical-runs={len(rep.get('vertical_runs', []))}</div>")
    for key in ("unowned", "moved", "overflows", "withheld"):
        for e in rep.get(key, [])[:12]:
            out.append(f"<div class='ln'>{html.escape(key)} "
                       f"{html.escape(str(e.get('at', '')))} "
                       f"{html.escape(str(e.get('text', ''))[:40])} "
                       f"{html.escape(str(e.get('bbox', '')))}"
                       f"{html.escape(' cover=' + str(e.get('cover', '')) if 'cover' in e else '')}</div>")
    for e in rep.get("multi_lane", [])[:12]:
        out.append(f"<div class='ln'>multi-lane "
                   f"{html.escape(str(e.get('at', '')))} "
                   f"lanes={html.escape(str(e.get('lanes', '')))} "
                   f"xs={html.escape(str(e.get('xs', '')))}</div>")
    for e in rep.get("order_drift", [])[:12]:
        out.append(f"<div class='ln'>order-drift "
                   f"{html.escape(str(e.get('at', '')))} "
                   f"n={html.escape(str(e.get('n', '')))}</div>")
    for e in rep.get("vertical_runs", [])[:12]:
        out.append(f"<div class='ln'>vertical-run "
                   f"x={html.escape(str(e.get('x', '')))} "
                   f"char={html.escape(str(e.get('char', '')))} "
                   f"n={html.escape(str(e.get('n', '')))} "
                   f"span={html.escape(str(e.get('span', '')))}</div>")
    for e in rep.get("images", [])[:12]:
        out.append(f"<div class='ln'>image "
                   f"at={html.escape(str(e.get('at', '')))} "
                   f"{html.escape(str(e.get('bbox', '')))} "
                   f"{html.escape(' | '.join(e.get('adjacent', []) or []))}</div>")
    for e in rep.get("residue", [])[:12]:
        out.append(f"<div class='ln'>residue "
                   f"{html.escape(str(e.get('bbox', '')))} "
                   f"of={html.escape(str(e.get('of', '')))} "
                   f"{html.escape(' | '.join(e.get('line', []) or []))}</div>")
    for e in rep.get("divided_lanes", [])[:12]:
        out.append(f"<div class='ln'>divided-lanes "
                   f"{html.escape(str(e.get('at', '')))} "
                   f"divided={html.escape(str(e.get('divided', '')))} "
                   f"dividers={html.escape(str(e.get('dividers', '')))}</div>")
    return "\n".join(out)


def _row_view_html(t, idx):
    out = [f"<h3>table {idx} — row view (raw)</h3>"]
    nrows, ncols, span_at, covered, _ = _span_maps(t)
    for ri in range(nrows):
        parts = []
        for ci in range(ncols):
            if (ri, ci) in covered:
                continue
            raw = _cell_raw_text(t, ri, ci).replace("\n", " / ")
            parts.append(raw if raw else "∅")
        out.append(f"<div class='rec'><b>r{ri}</b> "
                   + html.escape(" | ".join(parts)) + "</div>")
    return "\n".join(out)


def _col_view_html(t, idx):
    out = [f"<h3>table {idx} — column view (raw stacks)</h3><div class='cols'>"]
    nrows, ncols, _, _, _ = _span_maps(t)
    for ci in range(ncols):
        stack = []
        for ri in range(nrows):
            raw = _cell_raw_text(t, ri, ci)
            if raw:
                stack.append(f"[r{ri}] " + raw.replace("\n", " / "))
        body = "<br>".join(html.escape(s) for s in stack) or "<i>empty</i>"
        out.append(f"<div class='col'><b>c{ci}</b><br>{body}</div>")
    out.append("</div>")
    return "\n".join(out)


def _detail_html(t, idx):
    out = [f"<h3>table {idx} — cell detail (bbox + raw lines)</h3>"]
    nrows, ncols, _, _, _ = _span_maps(t)
    for ri in range(nrows):
        for ci in range(ncols):
            try:
                row = t["cell_lines"][ri]
                cl = row[ci] if isinstance(row, (list, tuple)) else []
            except (IndexError, TypeError):
                cl = []
            lines = _lines_of(cl)
            if not lines:
                continue
            out.append(f"<div class='cell'><b>r{ri} c{ci}</b> ({len(lines)} lines)")
            for ln in lines:
                bb = _line_bbox(ln)
                tag = (f"[{bb[0]:.1f},{bb[1]:.1f},{bb[2]:.1f},{bb[3]:.1f}]"
                       if bb else "[no bbox]")
                out.append(f"<div class='ln'>{html.escape(tag)} "
                           f"{html.escape(_line_text(ln))}</div>")
            out.append("</div>")
    return "\n".join(out)


def _overlay_html(tables, page_rect, idx_offset=0, figures=None):
    pw, ph = float(page_rect[2]), float(page_rect[3])
    divs = []
    for i, t in enumerate(tables):
        x0, y0, x1, y1 = t["bbox"]
        divs.append(
            f"<div class='ov tbox' style='left:{100*x0/pw:.2f}%;"
            f"top:{100*y0/ph:.2f}%;width:{100*(x1-x0)/pw:.2f}%;"
            f"height:{100*(y1-y0)/ph:.2f}%;' title='table {i}'></div>")
        for row in t["cell_lines"]:
            for cl in (row if isinstance(row, (list, tuple)) else []):
                for ln in _lines_of(cl):
                    bb = _line_bbox(ln)
                    if not bb:
                        continue
                    lx0, ly0, lx1, ly1 = bb
                    divs.append(
                        f"<div class='ov lbox' style='left:{100*lx0/pw:.2f}%;"
                        f"top:{100*ly0/ph:.2f}%;"
                        f"width:{100*max(lx1-lx0,0.5)/pw:.2f}%;"
                        f"height:{100*max(ly1-ly0,0.5)/ph:.2f}%;'></div>")
    for j, f in enumerate(figures or []):
        try:
            _b = f.get("bbox", {})
            x0, y0 = float(_b.get("x", 0)), float(_b.get("y", 0))
            x1, y1 = x0 + float(_b.get("width", 0)), y0 + float(_b.get("height", 0))
            divs.append(
                f"<div class='ov fbox' style='left:{100*x0/pw:.2f}%;"
                f"top:{100*y0/ph:.2f}%;width:{100*(x1-x0)/pw:.2f}%;"
                f"height:{100*(y1-y0)/ph:.2f}%;' title='figure {j}'></div>")
        except (TypeError, ValueError, AttributeError):
            continue
    return "\n".join(divs)


CSS = """*{box-sizing:border-box}body{font-family:Georgia,serif;margin:0;color:#111}
.wrap{display:flex;height:100vh}.pane{flex:1;overflow:auto;padding:16px 20px}
.pane.pdf{background:#333}.imgwrap{position:relative}.imgwrap img{width:100%;background:#fff;display:block}
.ov{position:absolute;pointer-events:none}.tbox{border:2px solid #e33}
.fbox{border:2px solid #0a0}
.lbox{border:1px solid rgba(30,144,255,.75)}
table.grid{border-collapse:collapse;margin:12px 0}td{border:1px solid #999;
padding:3px 8px;font-size:13px;text-align:left;vertical-align:top}
.addr{color:#888;font-size:11px}.rec{margin:3px 0;font-size:13px}
.sub{display:inline-block;vertical-align:top;border-left:2px solid #282;margin:0 4px;padding:0 4px}
.cols{display:flex;gap:12px}.col{border:1px solid #999;padding:6px 8px;font-size:12px;flex:1}
.cell{border-top:1px solid #ccc;margin-top:8px;font-size:13px}.ln{font-family:monospace;
font-size:12px;margin-left:12px}h2{margin:14px 0 6px}h3{margin:12px 0 4px}
"""

# KaTeX for rendered math (CDN, major.minor pin; raw text stays when
# offline — rendering is progressive enhancement, never required).
KATEX_HEAD = """
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16/dist/katex.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16/dist/contrib/auto-render.min.js" onload="renderMathInElement(document.body,{delimiters:[{left:'\\\\(',right:'\\\\)',display:false},{left:'\\\\[',right:'\\\\]',display:true}]});"></script>
"""


def run_page(page_pdf: str, pageno: int = 0) -> dict:
    """Pipeline + viewer data for one page (importable; no file writes)."""
    clear_furniture_cache()
    doc = fitz.open(page_pdf)
    try:
        import base64
        import io
        page = doc[pageno]
        pix = page.get_pixmap(dpi=110)
        buf = io.BytesIO(pix.tobytes("png"))
        img = base64.b64encode(buf.getvalue()).decode()
        prect = tuple(float(v) for v in page.rect)
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        tables = collect_tables(lay)
        return {"tables": tables, "img": img, "prect": prect,
                "layout": lay}
    finally:
        doc.close()


def _figure_html(fignodes: list) -> str:
    """Figure section: bbox + caption + labels (art shown on page image)."""
    if not fignodes:
        return ""
    out = [f"<h2>{len(fignodes)} figure(s)</h2>"]
    for j, n in enumerate(fignodes):
        try:
            c = n.get("content", {}) or {}
            b = n.get("bbox", {}) or {}
            cap = str(c.get("caption_text", "") or c.get("caption", ""))
            labs = [str(x) for x in (c.get("figure_labels", [])
                                     or c.get("labels", []) or [])]
            out.append(
                f"<h3>figure {j} [{float(b.get('x', 0)):.1f},"
                f"{float(b.get('y', 0)):.1f}]</h3>"
                f"<div class='rec'>caption: {html.escape(cap[:200]) or '<i>empty</i>'}</div>"
                f"<div class='rec'>labels: {html.escape(', '.join(labs[:20])) or '<i>none</i>'}</div>")
        except (TypeError, ValueError, AttributeError):
            continue
    return "\n".join(out)


def render_html(page_pdf: str, pageno: int, tables: list, img: str,
                prect: tuple, figures: list | None = None) -> str:
    """Standalone viewer HTML for one page (page image + table/figure data)."""
    parts = [f"<h2>{html.escape(page_pdf)} p{pageno} — "
             f"{len(tables)} table(s)</h2>"]
    for i, t in enumerate(tables):
        parts.append(_struct_table_html(t, i))
        parts.append(_audit_html(t, i))
    parts.append(_figure_html(figures or []))
    right = "\n".join(parts)
    page_html = (f"<div class='imgwrap'><img src='data:image/png;base64,{img}'>"
                 f"{_overlay_html(tables, prect, figures=figures)}</div>")
    return (f"<html><head><style>{CSS}</style>{KATEX_HEAD}</head><body>"
            f"<div class='wrap'><div class='pane pdf'>{page_html}</div>"
            f"<div class='pane'>{right}</div></div></body></html>")


def main() -> None:
    page_pdf, out_html = sys.argv[1], sys.argv[2]
    pageno = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    run = run_page(page_pdf, pageno)
    report(run["tables"])
    with open(out_html, "w") as f:
        f.write(render_html(page_pdf, pageno, run["tables"], run["img"],
                            run["prect"]))
    print(f"wrote {out_html}")


if __name__ == "__main__":
    main()
