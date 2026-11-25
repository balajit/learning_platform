"""Full extraction + harness measurement for one split page file.

Usage: extract_page.py <page.pdf> <out-prefix>
Writes <out-prefix>.json with: kinds, node count, harness statuses,
orphan count, underline/strike flag counts, equation latex (legacy+tree).
Prints a one-line summary.
"""
import json
import sys
from collections import Counter

sys.path.insert(0, 'src')
sys.path.insert(0, 'pdfs/scripts')
import fitz
from textutil import node_full_text
from learning_platform.pipeline.document.segment import segment_page
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.verification.checks import (
    _box, check_fusion, check_shatter, DEFAULT_THRESHOLDS,
)
from learning_platform.verification.ground_truth import extract_page_view


def main():
    page_pdf, prefix = sys.argv[1], sys.argv[2]
    doc = fitz.open(page_pdf)
    page = doc[0]
    lay = segment_page(page)
    detect_page(lay, page)
    lay = resolve_page(lay, page)
    nodes = emit_nodes(lay)
    kinds = Counter(n.get('content', {}).get('type') for n in nodes)

    nd = [dict(n, page=1) for n in nodes]
    try:
        view = extract_page_view(page_pdf, 1)
    except Exception as e:  # noqa: BLE001 — harness view is best effort
        view = None
    th = dict(DEFAULT_THRESHOLDS)
    statuses = {}
    if view is not None:
        for name, fn in (('fusion', check_fusion), ('shatter', check_shatter)):
            try:
                r = fn(nd, 1, view, th)
                statuses[name] = {'status': str(r.status),
                                  'evidence': list(r.evidence[:3])}
            except Exception as e:  # noqa: BLE001
                statuses[name] = {'status': 'ERROR', 'evidence': [str(e)[:100]]}
    else:
        statuses = {'view': 'UNAVAILABLE'}

    boxes = [(n, _box(n)) for n in nd]
    orphans_native = 0
    # Native-line homing: every PyMuPDF dict line gets the node that owns
    # its center (same rule as the orphan check). Stored per node so the
    # comparer can report ink movement (splits/merges/kind changes) without
    # eyeballing truncated texts.
    native = []
    try:
        for _b in page.get_text("dict").get("blocks", []):
            for _ln in _b.get("lines", []):
                _t = "".join(_s.get("text", "") for _s in _ln.get("spans", []))
                _bb = _ln.get("bbox", [0, 0, 0, 0])
                native.append({'text': ' '.join(_t.split())[:80],
                               'cx': (_bb[0] + _bb[2]) / 2,
                               'cy': (_bb[1] + _bb[3]) / 2})
    except Exception:  # noqa: BLE001 — native layer best effort
        native = []
    homing = {}
    for _ni, _nl in enumerate(native):
        _best, _best_area = None, None
        for _idx, (_n, _nb) in enumerate(boxes):
            if (_nb is not None and _nb[0] - 2 <= _nl['cx'] <= _nb[2] + 2
                    and _nb[1] - 2 <= _nl['cy'] <= _nb[3] + 2):
                _area = max(_nb[2] - _nb[0], 0) * max(_nb[3] - _nb[1], 0)
                if _best_area is None or _area < _best_area:
                    _best, _best_area = _idx, _area
        _home = _best
        _nl['home'] = _home
        if _home is None:
            orphans_native += 1
        else:
            homing.setdefault(str(_home), []).append(_ni)
    orphans_layout = 0
    for b in lay.blocks_in_order():
        for ln in b.lines:
            cx = (ln.bbox[0] + ln.bbox[2]) / 2
            cy = (ln.bbox[1] + ln.bbox[3]) / 2
            if not any(nb is not None and nb[0] - 2 <= cx <= nb[2] + 2
                       and nb[1] - 2 <= cy <= nb[3] + 2
                       for _, nb in boxes):
                orphans_layout += 1
    flags = Counter()
    for n in nodes:
        c = n.get('content', {})
        for f in ('is_underline', 'is_strike'):
            if c.get(f):
                flags[f] += 1
    latex = [str(n.get('content', {}).get('latex', ''))
             for n in nodes
             if n.get('content', {}).get('type') == 'equation']

    node_kinds = [n.get('content', {}).get('type') for n in nodes]
    art = {'page': page_pdf, 'nodes': len(nd), 'kinds': dict(kinds),
           'statuses': statuses,
           'orphans': orphans_native + orphans_layout,
           'orphans_native': orphans_native, 'orphans_layout': orphans_layout,
           'flags': dict(flags), 'texts': {},
           'node_kinds': node_kinds, 'homing': homing,
           'native': [{'text': n['text'], 'home': n['home']} for n in native],
           'equations': len(latex),
           'latex': latex}
    for n in nodes:
        c = n.get('content', {})
        art['texts'].setdefault(c.get('type'), []).append(
            ' '.join(node_full_text(n).split()))
    with open(prefix + '.json', 'w') as f:
        json.dump(art, f)
    print(f"{page_pdf.split('/')[-1]} nodes={len(nd)} kinds={dict(kinds)} "
          f"status={ {k: v.get('status') for k, v in statuses.items()} } "
          f"orphans={orphans_native + orphans_layout} "
          f"eq={len(latex)}")


main()
