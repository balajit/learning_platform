"""Ledger-aware random page draw from pdfs/ap_physics/.

Usage: draw_page.py [--need-math] [--ledger PATH] [--dir PATH]
Prints the drawn page file path. Does NOT touch the ledger;
the caller (compare_runs.py) appends after a verdict is reached,
so crashed runs leave the page reusable.
"""
import os
import random
import sys

sys.path.insert(0, 'src')

PAGES_DIR = '/Users/rajani/workspace/apps/learning_platform/pdfs/ap_physics'
LEDGER = '/tmp/ap_used_pages.txt'
MATH_CHARS = set('=≠≤≥→∫∑√∂∞±×÷θλμπσΔ')


def used_pages(ledger):
    if not os.path.exists(ledger):
        return set()
    out = set()
    for line in open(ledger):
        line = line.strip()
        if line.isdigit():
            out.add(int(line))
    return out


def page_has_mixed_math(path):
    """True when a paragraph-kind block holds a math-track line."""
    import fitz
    from learning_platform.pipeline.document.segment import segment_page
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.resolve import resolve_page
    doc = fitz.open(path)
    lay = segment_page(doc[0])
    detect_page(lay, doc[0])
    lay = resolve_page(lay, doc[0])
    for b in lay.blocks_in_order():
        if str(getattr(b.kind, 'value', b.kind)) == 'prose':
            if any(getattr(ln, 'math_track', False) for ln in b.lines):
                return True
    return False


def page_has_math(path):
    import fitz
    from learning_platform.pipeline.document.segment import segment_page
    doc = fitz.open(path)
    lay = segment_page(doc[0])
    for b in lay.blocks_in_order():
        for ln in b.lines:
            for s in ln.spans:
                t = str(getattr(s, 'text', '') or '')
                if getattr(s, 'script_role', 'none') != 'none':
                    return True
                if getattr(s, 'baseline_shift', 0.0):
                    return True
                if any(c in MATH_CHARS for c in t):
                    return True
    return False


def main():
    need_math = '--need-math' in sys.argv
    need_mixed = '--need-mixed' in sys.argv
    ledger = LEDGER
    pages_dir = PAGES_DIR
    for i, a in enumerate(sys.argv):
        if a == '--ledger':
            ledger = sys.argv[i + 1]
        if a == '--dir':
            pages_dir = sys.argv[i + 1]
    used = used_pages(ledger)
    total = 1694
    remaining = [p for p in range(1, total + 1) if p not in used]
    if not remaining:
        print('POOL-EXHAUSTED')
        sys.exit(1)
    tries = 0
    while remaining and tries < 60:
        pick = random.choice(remaining)
        remaining.remove(pick)
        tries += 1
        path = os.path.join(pages_dir, f'p{pick:04d}.pdf')
        if need_mixed and not page_has_mixed_math(path):
            continue
        if need_math and not page_has_math(path):
            continue
        print(path)
        return
    print('NO-MATH-PAGE-FOUND' if need_math else 'POOL-EXHAUSTED')
    sys.exit(1)


main()
