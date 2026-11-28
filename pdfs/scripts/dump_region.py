"""Dump real page regions to geometry fixtures (read-only on sources).

Usage:
  .venv/bin/python3 pdfs/scripts/dump_region.py <pdf> <pageno> <name> \\
      <x0> <y0> <x1> <y1> [--pad N]

Writes tests/unit/fixtures/real_drawn/<name>.json with span boxes,
word boxes (from native chars), vector runs, and rects — all in page
points. No pipeline verdicts inside: downstream tests derive structure
with the same functions the pipeline uses, so fixtures stay
measurement, never judgment. ``source`` records provenance.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")

import fitz

OUT = Path("tests/unit/fixtures/real_drawn")


def _words_from_chars(chars):
    """Group native chars into words; gaps >= 0 split on spaces."""
    words, cur = [], []
    for ch in chars:
        c = ch.get("c", "")
        try:
            bx = (float(ch["bbox"][0]), float(ch["bbox"][1]),
                  float(ch["bbox"][2]), float(ch["bbox"][3]))
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if c == " ":
            if cur:
                words.append(cur)
                cur = []
            continue
        cur.append((c, bx))
    if cur:
        words.append(cur)
    out = []
    for w in words:
        t = "".join(c for c, _ in w)
        x0 = min(b[0] for _, b in w)
        y0 = min(b[1] for _, b in w)
        x1 = max(b[2] for _, b in w)
        y1 = max(b[3] for _, b in w)
        out.append([t, x0, y0, x1, y1])
    return out


def main() -> None:
    pdf, pageno, name = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    x0, y0, x1, y1 = (float(v) for v in sys.argv[4:8])
    pad = float(sys.argv[9]) if len(sys.argv) > 9 else 2.0
    doc = fitz.open(pdf)
    try:
        page = doc[pageno]
        PW, PH = float(page.rect.width), float(page.rect.height)
        try:
            dd = page.get_text("rawdict")
        except Exception:
            dd = page.get_text("dict")
        lines = []
        for blk in dd.get("blocks", []):
            if not isinstance(blk.get("lines", []), list):
                continue
            for ln in blk.get("lines", []):
                spans = []
                for sp in ln.get("spans", []):
                    try:
                        tx = "".join(c.get("c", "")
                                     for c in (sp.get("chars", []) or []))
                    except (TypeError, AttributeError):
                        tx = ""
                    if not tx:
                        tx = sp.get("text", "") or ""
                    if not tx.strip():
                        continue
                    try:
                        bb = [float(v) for v in sp["bbox"]]
                        size = float(sp.get("size", 0.0) or 0.0)
                    except (TypeError, ValueError):
                        continue
                    if not (bb[0] >= x0 - pad and bb[2] <= x1 + pad
                            and bb[1] >= y0 - pad and bb[3] <= y1 + pad):
                        continue
                    words = _words_from_chars(sp.get("chars", []) or [])
                    spans.append({"text": tx, "bbox": bb,
                                  "font": str(sp.get("font", "")),
                                  "size": size, "words": words})
                if spans:
                    lines.append({"spans": spans})
        h_runs, v_runs, rects, strokes, images = [], [], [], [], []
        for dr in page.get_drawings():
            items = []
            try:
                items = list(dr.get("items", []) or [])
            except (TypeError, AttributeError):
                continue
            for it in items:
                if not it:
                    continue
                if it[0] == "l":
                    p0, p1 = it[1], it[2]
                    try:
                        ax0, ay0 = float(p0.x), float(p0.y)
                        ax1, ay1 = float(p1.x), float(p1.y)
                        w = max(float(dr.get("width", 0.0) or 0.0), 0.0)
                    except (TypeError, ValueError, AttributeError):
                        continue
                    if (min(ax0, ax1) >= x0 - pad
                            and max(ax0, ax1) <= x1 + pad
                            and min(ay0, ay1) >= y0 - pad
                            and max(ay0, ay1) <= y1 + pad):
                        h_runs.append([ax0, ay0, ax1, ay1, w])
                        if abs(ay1 - ay0) >= 1.0 and abs(ax1 - ax0) >= 1.0:
                            strokes.append([min(ax0, ax1), min(ay0, ay1),
                                            max(ax0, ax1), max(ay0, ay1),
                                            w])
                elif it[0] in ("c", "qu"):
                    try:
                        pts = [p for p in it[1]
                               if hasattr(p, "x") and hasattr(p, "y")]
                        xs = [float(p.x) for p in pts]
                        ys = [float(p.y) for p in pts]
                    except (TypeError, ValueError, AttributeError):
                        continue
                    if xs and min(xs) >= x0 - pad and max(xs) <= x1 + pad \
                            and min(ys) >= y0 - pad and max(ys) <= y1 + pad:
                        try:
                            w = max(float(dr.get("width", 0.0) or 0.0),
                                    0.0)
                        except (TypeError, ValueError, AttributeError):
                            w = 0.0
                        strokes.append([min(xs), min(ys), max(xs), max(ys),
                                        w])
                elif it[0] == "re":
                    r = it[1]
                    try:
                        rx0, ry0 = float(r.x0), float(r.y0)
                        rx1, ry1 = float(r.x1), float(r.y1)
                    except (TypeError, ValueError, AttributeError):
                        continue
                    if (rx0 >= x0 - pad and rx1 <= x1 + pad
                            and ry0 >= y0 - pad and ry1 <= y1 + pad):
                        try:
                            fill = 1 if dr.get("fill") else 0
                        except (TypeError, AttributeError):
                            fill = 0
                        rects.append([rx0, ry0, rx1, ry1, fill])
        v_runs = []
        try:
            for _im in page.get_images(full=True):
                try:
                    _ib = page.get_image_bbox(_im)
                    _ix0, _iy0, _ix1, _iy1 = (
                        float(_ib.x0), float(_ib.y0),
                        float(_ib.x1), float(_ib.y1))
                except Exception:  # noqa: BLE001 — no bbox, skip
                    continue
                if not (_ix1 < x0 - pad or _ix0 > x1 + pad
                        or _iy1 < y0 - pad or _iy0 > y1 + pad):
                    images.append([_ix0, _iy0, _ix1, _iy1])
        except Exception:  # noqa: BLE001 — image layer best effort
            pass
        data = {"source": {"file": pdf, "page": pageno,
                           "rect": [x0, y0, x1, y1],
                           "page_size": [PW, PH]},
                "lines": lines, "h_runs": h_runs, "v_runs": v_runs,
                "rects": rects, "strokes": strokes, "images": images}
    finally:
        doc.close()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / (name + ".json")).write_text(json.dumps(data, indent=1))
    nsp = sum(len(ln["spans"]) for ln in lines)
    print(f"wrote {name}.json: {len(lines)} lines, {nsp} spans, "
          f"{len(h_runs)} h-runs, {len(rects)} rects, "
          f"{len(strokes)} strokes, {len(images)} images")


if __name__ == "__main__":
    main()
