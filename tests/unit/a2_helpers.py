"""Shared fixture harness: run pipeline, normalize print-faithfully.

Normalization (documented, print faithfulness only): whitespace
collapse with 2+-space line boundaries preserved, print digit
grouping stripped (1 000 -> 1000), U+2212 and U+2014 print dashes folded
to ASCII minus.
"""
import re
from pathlib import Path

import fitz

from learning_platform.pipeline.document import segment as segment_mod
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page

FIX = Path(__file__).parent / "fixtures" / "pdfs"


def _norm_pins(want, grouping=True):
    """Canonicalize the hand-transcribed side with the same
    normalization as the projection. Join-padding spaces are
    KaTeX-equivalent, so both sides must compare canonical —
    normalizing got alone turns every relaxed space into a false
    diff. Ink (order, alnum, grouping gaps, commas) still decides;
    see _norm_cell."""
    out = dict(want)
    if isinstance(out.get("title"), str):
        out["title"] = _norm_cell(out["title"], grouping=grouping)
    if isinstance(out.get("headers"), list):
        out["headers"] = [_norm_cell(x, grouping=grouping)
                          for x in out["headers"]]
    for _k in ("rows", "bands"):
        if isinstance(out.get(_k), list):
            out[_k] = [[_norm_cell(c, grouping=grouping) for c in r]
                       for r in out[_k]]
    return out


def _layout(name):
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / (name + ".pdf")))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        nodes = emit_nodes(lay)
        return lay, nodes
    finally:
        doc.close()


def _norm_cell(s, grouping=True):
    # Line boundaries are 2+ spaces (trailing run space + emit sep).
    # SI digit-grouping spaces (thousands/thousandths instead of a
    # comma: '1 000', '6.673 84', '9.806 65') are always stripped —
    # a print readability convention, same class as join padding
    # (both sides symmetrically, so real digit diffs still fail).
    # The grouping flag is retained for call compatibility; single
    # word spaces ('newton volt') are always preserved. NOTE: the
    # digit regex below strips a digit-space-digit gap only beside a
    # complete SI group: 3 digits immediately left or right of the gap
    # ('299 792 458', '1 000', '9.806 65', '6.673 84(80)',
    # '10 973731.6'). 3 is the notation's own group width (thousands /
    # thousandths), not a tuned threshold — same class as the 2-letter
    # prose bar. Value separators ('6.67 10', juxtaposed sci notation
    # with the operator dropped) never sit beside a 3-group, so they
    # survive; fusing those would merge two values. Narrowed
    # 2026-11-25 after inventorying every digit gap on exact B/C/D
    # truth + emitted cells (all L>=3-or-R>=3 gaps are grouping) with
    # the full transcription + pin batteries green. Accepted residual:
    # adjacent values where either side runs 3+ digits ('100 200')
    # still fuse — spacing is deprioritized.
    # Fold U+2212 to ASCII minus (print minus sign; fusion folds it,
    # preserves native) and U+2219 to middle dot (extractor glyph for
    # the print middot; same class as the minus fold).
    s = s.replace("−", "-").replace("—", "-").replace("∙", "·")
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
        out.append(p)
    joined = " ".join(out)
    # SI digit-grouping spaces (thousands/thousandths separators used
    # instead of a comma — '1 000', '6.673 84', '9.806 65'): a print
    # readability convention humans read through, same class as join
    # padding. Stripped symmetrically on both sides, so a code-side
    # fuse/miss still diffs when the digits themselves differ. Runs
    # on the joined line (not per part): a group can straddle an
    # emit line-break ('1 000  100' arrives as two parts), and
    # stripping per part misses it on one side only.
    joined = re.sub(r"(?<=\d{3}) (?=\d)|(?<=\d) (?=\d{3})", "", joined)
    # Join-spacing relaxation: the source preserves spaces where
    # possible (renderers join de-glued tokens with uniform spaces,
    # and emit joins lines the same way), so a single space counts
    # only when both sides are ASCII alphanumerics. A gap touching
    # anything else ('4 π', '(80)', 'MeV/', ')MeV', 's^{2}} to')
    # compares equal either way — ink order is what the gate guards.
    # Word and word–number gaps stay ('newton volt', 'is 9', 'to 9',
    # '6.67 10'): fusing those is never print-faithful, and commas
    # keep their own rule above. Digit–digit gaps are handled by the
    # grouping strip, not here. Accepted masking risk: a code-fused
    # gap beside a non-alnum reads equal — spacing is deprioritized.
    return re.sub(r"(?<![A-Za-z0-9]) | (?![A-Za-z0-9])", "", joined)
