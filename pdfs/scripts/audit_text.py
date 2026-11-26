"""Text-stream audit: native ink vs pipeline nodes, per page.

Usage: audit_text.py <pdf> <out-prefix> [max_pages]
For each page: native word multiset (ground-truth regions) vs node word
multiset (all node texts). Reports dropped words (native not in nodes),
added words (in nodes not native), and unhomed native regions.
No eyeballing: counts and worst-page lists.
"""
import json
import re
import sys
from collections import Counter

sys.path.insert(0, 'src')
sys.path.insert(0, 'pdfs/scripts')
import fitz
from textutil import node_full_text as node_text, strip_latex
from learning_platform.pipeline.document.segment import (
    clear_furniture_cache, segment_page)
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.verification.checks import _box, _region_home
from learning_platform.verification.ground_truth import extract_page_view


def words(t):
    return re.findall(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?", strip_latex(t).lower())


def toks(t):
    """Stream tokens: latex-stripped, lower, digit/letter split both ways."""
    t = strip_latex(t).lower()
    t = re.sub(r'(\d)([a-z])', r'\1 \2', t)
    t = re.sub(r'([a-z])(\d)', r'\1 \2', t)
    return re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", t)


def chars(t):
    return re.sub(r'[^a-z0-9]', '', strip_latex(t).lower())


def _norm(t):
    return re.sub(r'[^a-z0-9]', '', strip_latex(t).lower())


_FRAC_RE = re.compile(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
_SQRT_RE = re.compile(r"\\sqrt\s*\{([^{}]*)\}")
_VEC_RE = re.compile(r"\\vec\s*\{([^{}])\}")
_CMD_SYM = {
    'times': '×', 'cdot': '·', 'pm': '±', 'div': '÷',
    'leq': '≤', 'geq': '≥', 'neq': '≠', 'approx': '≈',
    'infty': '∞', 'circ': '∘',
}
_CMD_RE = re.compile(r"\\[A-Za-z]+")
_SUP = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾', '0123456789+-=()')
_SUB = str.maketrans('₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎', '0123456789+-=()')
_SYM_KEEP = set('/−–—·.,;:!?()[]°%*+=<>|×±÷≤≥≠≈∞√∘')


def _fold_syms(t):
    t = str(t or '')
    prev = None
    while prev != t:
        prev = t
        t = _FRAC_RE.sub(r'\1/\2', t)
        t = _SQRT_RE.sub(r'√\1', t)
        t = _VEC_RE.sub(r'\1', t)
    for cmd, sym in _CMD_SYM.items():
        t = t.replace('\\' + cmd, sym)
    t = _CMD_RE.sub(' ', t)
    t = t.translate(_SUP).translate(_SUB)
    t = t.replace('-', '−')
    return re.sub(r'[\{\}\^_]', ' ', t)


def syms(t):
    """Separator/operator multiset the tok/char screens drop.

    toks/chars keep [a-z0-9] only, so ``m/s`` → ``m s`` (slash lost,
    space kept) is invisible to every existing screen. This screen
    keeps the print separators instead and drops the words, catching
    exactly that class. Single-level \\\\frac/\\\\sqrt fold + fixed
    operator map, same fold both sides; Greek, vector arrows and PUA
    ink sit outside the keep-set on purpose — ignored on BOTH sides,
    never a false positive. Nested \\\\frac needs a zoom look (fixpoint
    loop only peels single levels per pass — it does iterate).
    """
    return Counter(c for c in _fold_syms(t) if c in _SYM_KEEP)


def main():
    pdf, prefix = sys.argv[1], sys.argv[2]
    max_pages = int(sys.argv[3]) if len(sys.argv) > 3 else 10 ** 9
    doc = fitz.open(pdf)
    n = min(doc.page_count, max_pages)
    pages = []
    tot_nat = tot_drop = tot_add = tot_unhomed = tot_uncovered = 0
    for pno in range(1, n + 1):
        # Fresh-page discipline: cross-page furniture cache pollutes
        # in-process sequential runs (measured p40 divergence), so every
        # page starts clean even inside one audit process.
        clear_furniture_cache()
        page = doc[pno - 1]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        nodes = [dict(x, page=pno) for x in emit_nodes(lay)]
        try:
            view = extract_page_view(pdf, pno)
        except Exception as e:  # noqa: BLE001
            pages.append({'page': pno, 'error': str(e)[:80]})
            continue
        boxes = [(x, _box(x)) for x in nodes]
        unhomed = []
        for r in view.regions:
            if r.kind in ('figure-art',):
                continue
            if _region_home(r, boxes, nodes) is None:
                unhomed.append(r.text.strip()[:50])
        nw = Counter()
        for r in view.regions:
            if r.kind != 'figure-art':
                nw.update(words(r.text))
        kw = Counter()
        blob_parts = []
        for x in nodes:
            t = node_text(x)
            kw.update(words(t))
            blob_parts.append(_norm(t))
        blob = ' '.join(blob_parts)
        drop = sum((nw - kw).values())
        add = sum((kw - nw).values())
        # Stream screens (identical normalization both sides; loss arbiter,
        # substring above stays second opinion). Full token multiset, full
        # char multiset, prose-first tokens (prose/bullet native regions vs
        # all nodes), table-word sourcing, order-only ratio (info only).
        import difflib
        regs = [r for r in view.regions if r.kind != 'figure-art']
        nat_tok = [t for r in sorted(
            regs, key=lambda r: (round(r.bbox[1]), round(r.bbox[0])))
            for t in toks(r.text)]
        node_tok = [t for x in nodes for t in toks(node_text(x))]
        tnw, tkw = Counter(nat_tok), Counter(node_tok)
        miss_tok = sorted((tnw - tkw).items())
        nat_c = ''.join(chars(r.text) for r in regs)
        node_c = ''.join(chars(node_text(x)) for x in nodes)
        nc, kc = Counter(nat_c), Counter(node_c)
        miss_ch = sorted((nc - kc).items())
        # 6.1 separator screen: punctuation/operators the tok/char
        # screens strip (slash loss with space kept is invisible to
        # them). Same fold both sides; miss = dropped print ink.
        nat_sym = Counter()
        for r in regs:
            nat_sym.update(syms(r.text))
        node_sym = Counter()
        for x in nodes:
            node_sym.update(syms(node_text(x)))
        miss_sym = sorted((nat_sym - node_sym).items())
        prose_regs = [r for r in regs
                      if r.kind in ('prose-line', 'bullet-line')]
        pnw = Counter(t for r in prose_regs for t in toks(r.text))
        miss_prose = sorted((pnw - tkw).items())
        sm = difflib.SequenceMatcher(None, nat_tok, node_tok,
                                     autojunk=False)
        tnodes = [x for x in nodes
                  if x.get('content', {}).get('type') == 'table']
        tmiss = 0
        for x in tnodes:
            tmiss += sum(1 for t in toks(node_text(x)) if tnw[t] == 0)
        # Region containment (spacing-insensitive): native regions whose
        # normalized text is nowhere in the node output are truly missing,
        # not just tokenized differently (fused latex vs spaced prose).
        uncovered = []
        # 6.2 home-node containment (order-sensitive): the char multiset
        # above is blind to swaps — two cells exchanging text compare
        # equal. Each region's text must sit inside its OWN home node,
        # not merely somewhere in the page blob. Granularity caveat: a
        # region spanning two nodes reads misplaced (report-only, like
        # every screen here — thresholds would false-positive on
        # legitimate column/table interleavings).
        nblob = [_norm(node_text(x)) for x in nodes]
        misplaced = []
        for r in view.regions:
            if r.kind in ('figure-art',):
                continue
            nr = _norm(r.text)
            if len(nr) < 8:
                continue
            h = _region_home(r, boxes, nodes)
            if h is not None and nr not in nblob[h]:
                misplaced.append(r.text.strip()[:60])
        for r in view.regions:
            if r.kind in ('figure-art',):
                continue
            nr = _norm(r.text)
            if len(nr) >= 8 and nr not in blob:
                uncovered.append(r.text.strip()[:60])
        tot_nat += sum(nw.values())
        tot_drop += drop
        tot_add += add
        tot_unhomed += len(unhomed)
        tot_uncovered += len(uncovered)
        _misses = [list(m) for m in (getattr(lay, "tree_misses", None) or [])]
        pages.append({'page': pno, 'native_words': sum(nw.values()),
                      'dropped': drop, 'added': add, 'unhomed': len(unhomed),
                      'unhomed_texts': unhomed[:5], 'uncovered': len(uncovered),
                      'uncovered_texts': uncovered[:5],
                      'tree_misses': len(_misses),
                      'tree_miss_texts': [str(m[1])[:60] for m in _misses[:5]],
                      'misplaced': len(misplaced),
                      'misplaced_texts': misplaced[:5],
                      'miss_tok_n': sum(v for _, v in miss_tok),
                      'miss_tok': miss_tok[:25],
                      'miss_ch_n': sum(v for _, v in miss_ch),
                      'miss_ch': miss_ch,
                      'miss_sym_n': sum(v for _, v in miss_sym),
                      'miss_sym': miss_sym,
                      'miss_prose_n': sum(v for _, v in miss_prose),
                      'miss_prose': miss_prose[:25],
                      'ratio': round(sm.ratio(), 4),
                      'tables': len(tnodes),
                      'table_words_unmatched': tmiss})
    pages.sort(key=lambda p: p.get('dropped', 0), reverse=True)
    art = {'pages': pages, 'tot_native': tot_nat, 'tot_dropped': tot_drop,
           'tot_added': tot_add, 'tot_unhomed': tot_unhomed,
           'tot_uncovered': tot_uncovered,
           'drop_rate': round(tot_drop / max(tot_nat, 1), 4),
           'add_rate': round(tot_add / max(tot_nat, 1), 4)}
    with open(prefix + '.json', 'w') as f:
        json.dump(art, f)
    print(f"pages={len(pages)} native_words={tot_nat} "
          f"dropped={tot_drop} ({art['drop_rate']}) added={tot_add} "
          f"({art['add_rate']}) unhomed_regions={tot_unhomed} "
          f"uncovered_regions={tot_uncovered}")
    print('worst dropped pages:', [(p['page'], p['dropped']) for p in pages[:8] if p.get('dropped')])
    wu = [p for p in pages if p.get('unhomed')]
    print('pages w/ unhomed:', [(p['page'], p['unhomed']) for p in wu[:8]])
    for p in pages[:3]:
        if p.get('unhomed_texts'):
            print(f"  p{p['page']} unhomed:", p['unhomed_texts'][:3])
    for p in pages[:8]:
        if 'miss_tok_n' in p:
            print(f"  p{p['page']} stream: tok_miss={p['miss_tok_n']} "
                  f"ch_miss={p['miss_ch_n']} sym_miss={p['miss_sym_n']} "
                  f"prose_miss={p['miss_prose_n']} "
                  f"ratio={p['ratio']} tables={p['tables']} "
                  f"tmiss={p['table_words_unmatched']}")
            if p.get('miss_sym'):
                print(f"    sym: {p['miss_sym'][:12]}")
            if p.get('miss_tok'):
                print(f"    tok: {p['miss_tok'][:12]}")
            if p.get('miss_prose'):
                print(f"    prose: {p['miss_prose'][:12]}")
    wu2 = [p for p in pages if p.get('uncovered')]
    print('pages w/ UNCOVERED ink:', [(p['page'], p['uncovered']) for p in wu2[:8]])
    for p in wu2[:3]:
        print(f"  p{p['page']} uncovered:", p['uncovered_texts'][:3])
    wu4 = [p for p in pages if p.get('tree_misses')]
    print('pages w/ TREE MISSES:', [(p['page'], p['tree_misses']) for p in wu4[:8]])
    for p in wu4[:3]:
        print(f"  p{p['page']} tree misses:", p['tree_miss_texts'][:3])
    wu3 = [p for p in pages if p.get('misplaced')]
    print('pages w/ MISPLACED ink:', [(p['page'], p['misplaced']) for p in wu3[:8]])
    for p in wu3[:3]:
        print(f"  p{p['page']} misplaced:", p['misplaced_texts'][:3])


if __name__ == '__main__':
    main()
