"""Figure/graph verification against print. Report-only.

Same judge idiom as table_verify: print side from rawdict glyphs +
page images + vector drawings, never from pipeline blocks; figure
nodes carry bbox + caption_text + figure_labels. No per-figure sizes
or thresholds — art presence is existence (image rect or vector ink
overlapping the node bbox), caption matching is folded containment,
windows are fractions of the figure's own height.

Check set per figure node:
- art: >=1 embedded image rect (glyph-substitute rasters excluded via
  the shared is_glyph_image) overlapping the bbox, else >=1 vector
  drawing overlapping -> pass naming the source; else fail.
- caption: the print caption line (Figure/Fig./Table/Example + number)
  nearest the bbox, inside a half-own-height window above/below. Node
  caption matches (folded containment either way) -> pass. Print
  caption carried by another node on the page -> fail naming the node
  type (routing flag, human judges). Print caption in no node ->
  fail (ink loss). No caption in print and node caption empty ->
  skip. Node caption with no print caption nearby -> fail.
- labels: every node-claimed figure label must occur in the print
  glyph sequence inside the bbox (folded containment). No labels
  claimed -> skip (tick marks are art, owned by the art check).
"""

from __future__ import annotations

import re

import fitz

from learning_platform.pipeline.document.markers import is_glyph_image
from learning_platform.verification.checks import _fold

CAPTION_RE = re.compile(
    r"^\s*(Figure|Fig\.|Table|Example)\s+\S+", re.IGNORECASE)


def _node_figures(nodes: list[dict]) -> list[dict]:
    out = []
    for n in nodes or []:
        try:
            c = n.get("content", {}) or {}
        except AttributeError:
            continue
        if not isinstance(c, dict) or c.get("type") != "figure":
            continue
        try:
            bb = n.get("bbox", {})
            if isinstance(bb, dict):
                bbox = (float(bb.get("x", 0)), float(bb.get("y", 0)),
                        float(bb.get("x", 0)) + float(bb.get("width", 0)),
                        float(bb.get("y", 0)) + float(bb.get("height", 0)))
            else:
                bbox = tuple(float(v) for v in bb)
        except (TypeError, ValueError):
            bbox = None
        out.append({"id": n.get("id", ""), "bbox": bbox,
                    "caption": str(c.get("caption_text", "")
                                   or c.get("caption", "") or ""),
                    "labels": [str(x) for x in (c.get("figure_labels", [])
                                                or c.get("labels", []) or [])
                               if str(x or "").strip()]})
    return out


def _print_caption_lines(page) -> list:
    """(text, bbox) print lines matching the caption pattern, raw order."""
    out = []
    try:
        d = page.get_text("dict")
    except Exception:
        return out
    for b in d.get("blocks", []) or []:
        for l in b.get("lines", []) or []:
            try:
                t = "".join(s.get("text", "")
                            for s in l.get("spans", []) or [])
                bb = tuple(float(v) for v in l.get("bbox", ()))
            except (TypeError, ValueError, IndexError):
                continue
            if len(bb) != 4:
                continue
            if CAPTION_RE.match(t):
                out.append({"text": t, "bbox": bb})
    return out


def verify_figures_page(abs_path: str, page_no: int,
                       nodes: list[dict]) -> dict:
    """Verify every figure node on the page against print. Report dict."""
    figs = _node_figures(nodes)
    try:
        from learning_platform.verification.table_verify import _glyphs_in
    except ImportError:
        _glyphs_in = None
    doc = fitz.open(abs_path)
    results = []
    try:
        page = doc[page_no]
        try:
            img_rects = []
            for info in page.get_images(full=True):
                if is_glyph_image(info):
                    continue
                try:
                    for r in page.get_image_rects(int(info[0])):
                        img_rects.append(
                            (float(r.x0), float(r.y0),
                             float(r.x1), float(r.y1)))
                except Exception:
                    continue
        except Exception:
            img_rects = []
        try:
            drawings = [(float(d["rect"].x0), float(d["rect"].y0),
                         float(d["rect"].x1), float(d["rect"].y1))
                        for d in page.get_drawings() or []
                        if d.get("rect") is not None]
        except Exception:
            drawings = []
        captions = _print_caption_lines(page)

        def _overlap(a, b) -> bool:
            try:
                return not (a[2] < b[0] or a[0] > b[2]
                            or a[3] < b[1] or a[1] > b[3])
            except (TypeError, IndexError):
                return False

        for fi, f in enumerate(figs):
            checks: dict = {}
            if f["bbox"] is None:
                checks["bbox"] = ("skip", "node has no bbox")
                results.append({"figure": fi, "verdict": "skip",
                                "checks": checks})
                continue
            bbox = f["bbox"]
            # 1. art presence.
            hit_img = [r for r in img_rects if _overlap(r, bbox)]
            hit_vec = [r for r in drawings if _overlap(r, bbox)]
            if hit_img:
                checks["art"] = (
                    "pass",
                    f"{len(hit_img)} image rect(s) overlap bbox")
            elif hit_vec:
                checks["art"] = (
                    "pass",
                    f"no image; {len(hit_vec)} vector drawing(s) overlap "
                    f"bbox (graph/plot ink)")
            else:
                checks["art"] = ("fail", "no image rect or vector drawing "
                                        "overlaps the node bbox")
            # 2. caption.
            h = max(bbox[3] - bbox[1], 0.0)
            near = []
            for cap in captions:
                cb = cap["bbox"]
                cy = (cb[1] + cb[3]) / 2.0
                cx = (cb[0] + cb[2]) / 2.0
                if (bbox[0] <= cx <= bbox[2]
                        and bbox[1] - h / 2.0 <= cy <= bbox[3] + h / 2.0):
                    near.append(cap)
            node_cap = (_fold(f["caption"]) or "").strip()
            if not near and not node_cap:
                checks["caption"] = ("skip", "no caption in print or node")
            elif not near:
                checks["caption"] = (
                    "fail",
                    f"node claims caption {f['caption'][:80]!r} "
                    f"but no caption line in print near bbox")
            else:
                ptxt = _fold(near[0]["text"]).strip()
                if node_cap and (node_cap in ptxt or ptxt in node_cap):
                    checks["caption"] = (
                        "pass", f"node caption matches {ptxt[:80]!r}")
                else:
                    # carried by another node? (routing flag, not ink
                    # judgment — the text exists, ownership is the
                    # question).
                    import json as _json
                    owner = None
                    for n in nodes or []:
                        try:
                            c = n.get("content", {}) or {}
                            t = _fold(_json.dumps(c, default=str))
                        except Exception:
                            continue
                        if (_fold(near[0]["text"]).strip()
                                and _fold(near[0]["text"]).strip()[:24] in t):
                            try:
                                owner = c.get("type", "node")
                            except AttributeError:
                                owner = "node"
                            break
                    if owner and owner != "figure":
                        checks["caption"] = (
                            "fail",
                            f"print caption {near[0]['text'][:80]!r} "
                            f"carried by {owner} node, not figure")
                    elif node_cap:
                        checks["caption"] = (
                            "fail",
                            f"node caption {f['caption'][:60]!r} != print "
                            f"{near[0]['text'][:60]!r}")
                    else:
                        checks["caption"] = (
                            "fail",
                            f"print caption {near[0]['text'][:80]!r} "
                            f"missing from figure node")
            # 3. labels claimed by the node exist in print inside bbox.
            if not f["labels"]:
                checks["labels"] = ("skip", "node claims no labels")
            elif _glyphs_in is None:
                checks["labels"] = ("skip", "glyph reader unavailable")
            else:
                gseq = _fold("".join(g["text"]
                                     for g in _glyphs_in(page, bbox)))
                missing = [lb for lb in f["labels"]
                           if _fold(lb).strip()
                           and _fold(lb).strip() not in gseq]
                checks["labels"] = (
                    "pass" if not missing else "fail",
                    (f"{len(f['labels'])} labels in print"
                     if not missing
                     else f"missing from print: {missing[:5]}"))
            verdict = ("pass" if all(v[0] in ("pass", "skip")
                                     for v in checks.values())
                       else "fail")
            results.append({"figure": fi,
                            "bbox": [round(float(v), 1) for v in bbox],
                            "verdict": verdict, "checks": checks,
                            "caption_print": (near[0]["text"][:120]
                                              if near else ""),
                            "caption_node": f["caption"][:120]})
    finally:
        doc.close()
    overall = ("pass" if results and all(r["verdict"] == "pass"
                                         for r in results)
               else ("skip" if not results else "fail"))
    return {"page": page_no, "figures": results, "verdict": overall}
