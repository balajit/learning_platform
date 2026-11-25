"""Shared fixture harness: run pipeline, normalize print-faithfully.

Normalization (documented, print faithfulness only): whitespace
collapse with 2+-space line boundaries preserved, print digit
grouping stripped (1 000 -> 1000), U+2212 folded to ASCII minus.
"""
import re
from pathlib import Path

import fitz

from learning_platform.pipeline.document import segment as segment_mod
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page

FIX = Path(__file__).parent / "fixtures" / "pdfs"


def _layout(name):
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / (name + ".pdf")))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        nodes = emit_nodes(lay, math_tree=False)
        return lay, nodes
    finally:
        doc.close()


def _norm_cell(s, grouping=True):
    # Line boundaries are 2+ spaces (trailing run space + emit sep);
    # Table A print groups digits in threes, so grouping=True strips
    # digit-grouping spaces (1 000 -> 1000) so joins survive. Table B
    # (grouping=False) preserves native single spaces: print word and
    # grouping spaces ('6.022140 76', '9.806 65', '(80) 10') are
    # print-faithful and the transcription carries them. Fold U+2212
    # to ASCII minus (print minus sign; fusion folds it, the tree
    # preserves native) and U+2219 to middle dot (extractor glyph for
    # the print middot; same class as the minus fold).
    s = s.replace("−", "-").replace("∙", "·")
    # KaTeX-equivalent spacing: '\times'/'\cdot'/middle-dot join
    # spaced at top level, so print-tight ('3.00×10⁸', 'J·s') and
    # spaced ('3.00 × 10⁸', 'J · s') compare equal — the ink order is
    # what the gate guards.
    s = re.sub(r"\s*\\times\s*", r" \\times ", s)
    s = s.replace("\\cdot", "·")
    s = re.sub(r"\s*·\s*", "·", s)
    # List-comma spacing ('a , b' from run joins) compares equal to
    # print-tight 'a, b' — same KaTeX-equivalence class: ink order is
    # what the gate guards, not joiner padding.
    s = re.sub(r"\s*,\s*", ", ", s)
    parts = re.split(r"\s{2,}", s.strip())
    out = []
    for p in parts:
        p = re.sub(r"\s+", " ", p).strip()
        # Thousands grouping only: a digit space before exactly three
        # digits ('1 000', '299 792 458'). A space before a 1–2 digit
        # run is a word space the extractor preserved ('6.67 10',
        # '1.60 10') — stripping it fuses separate numbers.
        if grouping:
            p = re.sub(r"(?<=\d) (?=\d{3}\b)", "", p)
        out.append(p)
    return " ".join(out)
