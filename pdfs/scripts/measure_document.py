"""Document-level unit measurement: per-page rulers + document aggregates.

Usage: measure_document.py <pages-dir> <out-prefix> [stride]
Samples every stride-th page, runs compute_page_units per page, and
reports per-page medians plus document aggregates (median-of-medians)
and spread. Read-only; no ledger impact (measurement, not a verdict).
"""
import glob
import json
import os
import statistics
import sys

sys.path.insert(0, 'src')
import fitz
from learning_platform.pipeline.document.profile import compute_page_units


def page_ink(path):
    doc = fitz.open(path)
    page = doc[0]
    heights, sizes, gaps = [], [], []
    try:
        d = page.get_text("dict")
    except Exception:
        return heights, sizes, gaps
    prev_y1 = None
    for b in d.get("blocks", []):
        if b.get("type", 0) != 0:
            continue
        for ln in b.get("lines", []):
            lb = ln.get("bbox", [0, 0, 0, 0])
            h = lb[3] - lb[1]
            if h > 0:
                heights.append(h)
            for s in ln.get("spans", []):
                sz = float(s.get("size", 0) or 0)
                if sz > 0:
                    sizes.append(sz)
            if prev_y1 is not None:
                g = lb[1] - prev_y1
                if g >= 0:
                    gaps.append(g)
            prev_y1 = lb[3]
    return heights, sizes, gaps


def main():
    pages_dir, prefix = sys.argv[1], sys.argv[2]
    stride = int(sys.argv[3]) if len(sys.argv) > 3 else 25
    files = sorted(glob.glob(os.path.join(pages_dir, 'p*.pdf')))
    sample = files[::stride]
    rows = []
    for path in sample:
        try:
            h, s, g = page_ink(path)
            u = compute_page_units(h, s, g)
            rows.append({'page': os.path.basename(path),
                         'unit_line': round(u.unit_line, 2),
                         'unit_glyph': round(u.unit_glyph, 2),
                         'unit_pitch': round(u.unit_pitch, 2),
                         'degenerate': bool(u.degenerate)})
        except Exception as e:  # noqa: BLE001 — one bad page never stops the census
            rows.append({'page': os.path.basename(path), 'error': str(e)[:80]})
    good = [r for r in rows if not r.get('degenerate') and 'error' not in r]
    art = {'pages_sampled': len(rows), 'pages_measured': len(good), 'rows': rows}
    for k in ('unit_line', 'unit_glyph', 'unit_pitch'):
        vs = sorted(r[k] for r in good if r[k] > 0)
        if vs:
            art[k] = {'median': round(statistics.median(vs), 2),
                      'p10': round(vs[max(0, int(0.1 * len(vs)))], 2),
                      'p90': round(vs[min(len(vs) - 1, int(0.9 * len(vs)))], 2),
                      'min': round(vs[0], 2), 'max': round(vs[-1], 2)}
    with open(prefix + '.json', 'w') as f:
        json.dump(art, f)
    print(f"sampled={len(rows)} measured={len(good)}")
    for k in ('unit_line', 'unit_glyph', 'unit_pitch'):
        if k in art:
            print(f'  {k}: {art[k]}')


main()
