"""Math-ink segregation measurement for one split page.

Usage: seg_measure.py <page.pdf> <out-prefix>
Per-span structural signals (script_role, symbol font, baseline shift,
relation/operator chars, size class vs row) + the segregation claim
(math-track if ANY structural signal fires). Writes JSON, prints summary:
claimed fraction + the claim list for eyeball audit.
"""
import json
import sys

sys.path.insert(0, 'src')
import fitz
from learning_platform.pipeline.document.segment import segment_page
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.markers import is_display_math_line, is_symbol_font
from learning_platform.pipeline.document.math_helper import _median_size  # noqa: F401  (audit aid)
import re

# Strong math chars: relations/operators that (almost) never occur in
# prose. Deliberately EXCLUDES parens/brackets (prose punctuation),
# ASCII hyphen and slash (hyphenation, and/or). Those are claimed only
# via the structural signals (role/font/shift), never by character.
STRONG_MATH_CHARS = set('=≠≤≥→<>+−*/^√∫∑∂∞±×÷')
from learning_platform.pipeline.document.profile import (
    script_shift_tol,
)


def main():
    page_pdf, prefix = sys.argv[1], sys.argv[2]
    doc = fitz.open(page_pdf)
    page = doc[0]
    lay = segment_page(page)
    detect_page(lay, page)
    lay = resolve_page(lay, page)
    spans, claimed = 0, 0
    claims = []
    lines = []
    for b in lay.blocks_in_order():
        for ln in b.lines:
            verdict = is_display_math_line(list(ln.spans or []),
                                           getattr(ln, 'bars', ()))
            ltext = (ln.text or '').strip()[:50]
            if ltext:
                lines.append({'text': ltext,
                              'verdict_math': bool(verdict),
                              'block': str(getattr(b.kind, 'value', b.kind))})
            for s in ln.spans:
                t = str(getattr(s, 'text', '') or '')
                if not t.strip():
                    continue
                spans += 1
                size = float(getattr(s, 'size', 0.0) or 0.0)
                sig = {
                    'role': getattr(s, 'script_role', 'none'),
                    'symfont': bool(is_symbol_font(getattr(s, 'font', ''))),
                    'shift': bool(abs(float(getattr(s, 'baseline_shift', 0.0) or 0.0))
                                  > script_shift_tol(size)),
                    'relop': any(c in STRONG_MATH_CHARS for c in t),
                    'size': round(size, 1),
                }
                is_math = (sig['role'] in ('sub', 'super', 'arrow')
                           or sig['symfont'] or sig['shift']
                           or (sig['relop'] and len(t.strip()) <= 12))
                sig['claim_math'] = bool(is_math)
                if is_math:
                    claimed += 1
                    if len(claims) < 40:
                        claims.append((t.strip()[:25], sig['role'],
                                       sig['symfont'], sig['shift'], sig['relop']))
    art = {'page': page_pdf, 'spans': spans, 'claimed': claimed,
           'frac': round(claimed / max(spans, 1), 3), 'claims': claims,
           'lines': lines}
    with open(prefix + '.json', 'w') as f:
        json.dump(art, f)
    print(f"{page_pdf.split('/')[-1]} spans={spans} claimed={claimed} "
          f"({art['frac']})")
    for c in claims[:25]:
        print('  ', c)
    # Silver agreement: equation-set lines should verdict math,
    # prose/table lines should verdict prose. Disagreements listed.
    agree = dis = 0
    for L in lines:
        silver_math = L['block'] in ('EQUATION_SET', 'equation')
        if L['verdict_math'] == silver_math:
            agree += 1
        else:
            dis += 1
            if dis <= 15:
                print(f"  DISAGREE block={L['block']} verdict={'math' if L['verdict_math'] else 'prose'} :: {L['text']!r}")
    print(f'silver: agree={agree} disagree={dis} over {len(lines)} lines')


main()
