"""Verdict between baseline and with-change artifacts for one page.

Usage: compare_runs.py <change-desc> <page-no> <baseline.json> <with.json>
  [--ledger PATH] [--log PATH] [--since EPOCH]
Prints VERDICT: SAME | IMPROVED | REGRESSED + the diff lines.
Appends the page to the ledger and the entry to the log (verdict reached
means the page is spent, pass or fail).
--since: refuse to verdict unless BOTH artifacts are newer than EPOCH
  (guards against crashed runs leaving stale files -> vacuous SAME).
"""
import json
import os
import sys
import time

sys.path.insert(0, 'pdfs/scripts')
from textutil import strip_latex

LEDGER = '/tmp/ap_used_pages.txt'
LOG = '/tmp/ap_change_log.txt'


def _prose_contaminated(latex):
    """True when added-equation latex carries fused prose words."""
    import re
    t = strip_latex(latex)
    t = re.sub(r'[^A-Za-z]', ' ', t)
    return any(len(w) >= 12 for w in t.split())


def main():
    desc, pageno, blo, wlo = sys.argv[1:5]
    ledger, log, since = LEDGER, LOG, 0.0
    for i, a in enumerate(sys.argv):
        if a == '--ledger':
            ledger = sys.argv[i + 1]
        if a == '--log':
            log = sys.argv[i + 1]
        if a == '--since':
            since = float(sys.argv[i + 1])
    if since > 0:
        stale = [p for p in (blo, wlo)
                 if not os.path.exists(p) or os.path.getmtime(p) < since]
        if stale:
            print(f'VERDICT: REFUSED (stale/missing artifact: {stale})')
            sys.exit(2)
    b = json.load(open(blo))
    w = json.load(open(wlo))
    import os as _os
    if _os.path.basename(b.get('page', '')) != _os.path.basename(w.get('page', '')):
        print(f"VERDICT: REFUSED (page mismatch: {b.get('page')} vs {w.get('page')})")
        sys.exit(2)
    for _req in ('native', 'node_kinds', 'homing', 'texts'):
        _missing = [_k for _k, _a in (('base', b), ('with', w))
                    if _req not in _a]
        if _missing:
            print(f'VERDICT: REFUSED (tool-version mismatch: {_req} '
                  f'missing in {_missing}; regenerate both artifacts)')
            sys.exit(2)
    diffs = []
    if b['kinds'] != w['kinds']:
        diffs.append(f"kinds {b['kinds']} -> {w['kinds']}")
    if b['nodes'] != w['nodes']:
        diffs.append(f"nodes {b['nodes']} -> {w['nodes']}")
    for k in sorted(set(b['statuses']) | set(w['statuses'])):
        bs = b['statuses'].get(k, {}).get('status')
        ws = w['statuses'].get(k, {}).get('status')
        if bs != ws:
            diffs.append(f"{k} {bs} -> {ws} {w['statuses'].get(k, {})}")
    if b['orphans'] != w['orphans']:
        diffs.append(f"orphans {b['orphans']} -> {w['orphans']}")
    if b['flags'] != w['flags']:
        diffs.append(f"flags {b['flags']} -> {w['flags']}")
    if b['equations_legacy'] != w['equations_legacy']:
        diffs.append(f"eq_lo {b['equations_legacy']} -> {w['equations_legacy']}")
    if b['equations_tree'] != w['equations_tree']:
        diffs.append(f"eq_lt {b['equations_tree']} -> {w['equations_tree']}")
    la, lb = b.get('latex_lo', []), w.get('latex_lo', [])
    for x in lb:
        if x not in la:
            diffs.append(f'+LATEX-LO {x[:70]!r}')
    for x in la:
        if x not in lb:
            diffs.append(f'-LATEX-LO {x[:70]!r}')
    ta, tb = b.get('latex_lt', []), w.get('latex_lt', [])
    for x in tb:
        if x not in ta:
            diffs.append(f'+LATEX-LT {x[:70]!r}')
    for x in ta:
        if x not in tb:
            diffs.append(f'-LATEX-LT {x[:70]!r}')
    # Prose-contamination: an ADDED equation whose latex carries fused
    # prose words (p1393: 'where λ isthewavelength...' became KaTeX).
    # Commands stripped, letters kept: runs >= 12 ASCII letters only
    # occur when spaced prose got fused (math atoms are short).
    contaminated = [x for x in (tb if isinstance(tb, list) else [])
                    if x not in (ta if isinstance(ta, list) else [])
                    and _prose_contaminated(x)]
    for x in contaminated[:5]:
        diffs.append(f'PROSE-INTO-EQUATION {x[:70]!r}')
    bad = [d for d in diffs
           if d.startswith(('orphans',)) and '->' in d
           and d.split('->')[0].split()[-1].isdigit()
           and d.split('->')[1].strip().split()[0].isdigit()
           and int(d.split('->')[1].strip().split()[0]) > int(d.split('->')[0].split()[-1])]
    # Equation-count drops are NOT regressions by themselves (decontamination
    # removes prose-from-equations). What matters is ink survival: the removed
    # equation's alphanumeric content (normalized past spacing/fusing and
    # latex markup) must still exist somewhere in the with-side nodes.
    def _norm(t):
        import re as _re
        t = strip_latex(str(t or ''))
        return _re.sub(r'[^a-z0-9]', '', t.lower())
    _with_blob = ''.join(_norm(t)
                         for _v in (w.get('texts', {}) or {}).values() for t in _v)
    for x in la:
        if x not in lb:
            _nx = _norm(x)
            # Sliding 12-char windows: fused-vs-spaced normalizes identically,
            # so a missing window means ink truly gone from all nodes.
            _missing = next((_nx[i:i + 12] for i in range(0, max(len(_nx) - 11, 1))
                             if _nx[i:i + 12] not in _with_blob), None)
            if _missing and len(_nx) >= 12:
                diffs.append(f'LOST-INK {x[:60]!r} gap={_missing!r}')
                bad.append('lost-ink')
    # Ink-movement report: per native PyMuPDF line, home-kind in baseline
    # vs with-change. No eyeballing: splits, merges, and kind changes read
    # off the stream-vs-canonical mapping.
    bn, wn = b.get('native', []), w.get('native', [])
    bk, wk = b.get('node_kinds', []), w.get('node_kinds', [])
    if bn and wn:
        if len(bn) != len(wn):
            diffs.append(f'native-lines {len(bn)} -> {len(wn)} (UNSTABLE ORDER)')
        else:
            moves = {}
            for i, (bl, wl) in enumerate(zip(bn, wn)):
                bh = bl.get('home')
                wh = wl.get('home')
                bkind = bk[bh] if bh is not None and bh < len(bk) else None
                wkind = wk[wh] if wh is not None and wh < len(wk) else None
                if bkind != wkind or bh != wh:
                    key = (str(bkind), str(wkind))
                    moves.setdefault(key, []).append((i, bl.get('text', '')[:50]))
            for (bkind, wkind), items in sorted(moves.items()):
                diffs.append(f'ink {bkind} -> {wkind}: {len(items)} lines')
                for _i, _t in items[:5]:
                    diffs.append(f'    L{_i}: {_t!r}')
            # Splits: one baseline node whose ink now lives in 2+ nodes.
            for _nb, _members in b.get('homing', {}).items():
                _dest = {wn[_m].get('home') for _m in _members
                         if _m < len(wn) and wn[_m].get('home') is not None}
                if len(_dest) > 1:
                    diffs.append(f'split: base node {_nb} '
                                 f'({bk[int(_nb)] if int(_nb) < len(bk) else "?"})'
                                 f' -> with nodes {sorted(_dest)}')
    regressed = (bool(bad) or bool(contaminated)
                 or any('fail' in d.lower() for d in diffs
                        if d.startswith(('fusion', 'shatter'))))
    improved = (not regressed) and bool(diffs)
    verdict = 'REGRESSED' if regressed else ('IMPROVED' if improved else 'SAME')
    print(f'VERDICT: {verdict}')
    for d in diffs:
        print('  ' + d)
    with open(ledger, 'a') as f:
        f.write(str(int(pageno)) + '\n')
    with open(log, 'a') as f:
        f.write(f'{desc} | page={pageno} | {verdict} | '
                + '; '.join(diffs[:6]) + '\n')


main()
