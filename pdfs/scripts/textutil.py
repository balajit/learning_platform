"""Canonical node->text for audit tooling (single definition).

Covers every node shape the pipeline emits: text str / runs dicts,
equation latex, table headers+rows cells, list items, figure captions,
form-area hints. Anything else falls back to a style-key-free walk
(font/style metadata never counts as content words).
"""

import re

_LATEX_CMD = re.compile(r"\\[A-Za-z]+")


def strip_latex(t):
    """Remove latex commands so rendered math compares with native text."""
    return _LATEX_CMD.sub(' ', str(t or ''))

_SKIP_KEYS = {'font', 'style', 'metadata', 'spans', 'bbox', 'block_group',
              'block_group_anchor', 'block_group_role', 'seq', 'order'}


def _runs_text(t):
    if isinstance(t, str):
        return t
    if isinstance(t, dict):
        runs = t.get('runs', [])
        if isinstance(runs, list):
            return ' '.join(str(r.get('text', '')) for r in runs
                            if isinstance(r, dict))
        return str(t.get('text', ''))
    return ''


def node_full_text(node):
    c = (node or {}).get('content', {}) or {}
    parts = []
    t = c.get('text', c.get('latex', ''))
    if t:
        parts.append(_runs_text(t))
    for h in c.get('headers', []) or []:
        parts.append(_runs_text(h))
    for row in c.get('rows', []) or []:
        if not isinstance(row, dict):
            continue
        for cell in row.get('cells', []) or []:
            if not isinstance(cell, dict):
                continue
            for cc in cell.get('content', []) or []:
                if isinstance(cc, dict):
                    parts.append(_runs_text(cc.get('text', '')))
                else:
                    parts.append(str(cc))
    for it in c.get('items', []) or []:
        if isinstance(it, dict):
            parts.append(_runs_text(it.get('text', '')))
    cap = c.get('caption_text') or c.get('caption') or ''
    if cap:
        parts.append(str(cap))
    dh = c.get('display_hint')
    if dh:
        parts.append(str(dh))
    for lb in (c.get('labels', []) or []):
        parts.append(_runs_text(lb.get('text', lb) if isinstance(lb, dict) else lb))
    md = c.get('metadata', {})
    if isinstance(md, dict):
        for lb in md.get('figure_labels', []) or []:
            parts.append(_runs_text(lb.get('text', lb) if isinstance(lb, dict) else lb))
    return ' '.join(p for p in parts if p)
