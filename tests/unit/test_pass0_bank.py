"""Pass-0 tests over the real-document fixture bank (no synthetic lines).

Bank: tests/fixtures/span_bank/*.json — raw native spans from 10
math-bearing pages. Assertions are structural properties, never
golden outputs, so they generalize instead of freezing behavior.
"""

import json
from pathlib import Path

from learning_platform.pipeline.document.grid import build_page_grid
from learning_platform.pipeline.document.models import Line, Span
from learning_platform.pipeline.document.scripts import mark_row_scripts

BANK = Path(__file__).resolve().parents[1] / "fixtures" / "span_bank"


def load_bank():
    pages = []
    for f in sorted(BANK.glob("*.json")):
        pages.append((f.name, json.loads(f.read_text())))
    assert pages, "fixture bank is empty — run scripts/build_span_bank.py"
    return pages


def run_pass0(page):
    lines = []
    for ln in page["lines"]:
        spans = [
            Span(
                text=s["text"],
                bbox=tuple(s["bbox"]),
                size=s["size"],
                font=s["font"],
                origin_y=s["origin"][1],
            )
            for s in ln["spans"]
        ]
        x0, y0, x1, y1 = ln["bbox"]
        lines.append(Line(spans=spans, bbox=(x0, y0, x1, y1)))
    grid = build_page_grid([ln.bbox for ln in lines], 612.0)
    for i, ln in enumerate(lines):
        ln.grid_col = grid.col_id[i]
        ln.grid_row = grid.row_id[i]
    ev = mark_row_scripts(lines)
    return lines, ev


def test_bank_word_lines_stay_unmarked():
    """A pure word line (one >3-char alpha token, no symbols) is never script-marked."""
    checked = 0
    for name, page in load_bank():
        lines, _ = run_pass0(page)
        for ln in lines:
            t = "".join(s.text for s in ln.spans).strip()
            bare = t.replace(" ", "")
            if len(bare) > 3 and bare.replace("-", "").isalpha():
                assert all(s.script_role == "none" for s in ln.spans), (
                    f"{name}: word line marked: {t[:40]!r}"
                )
                checked += 1
    assert checked > 50, "bank has too few word lines to prove anything"


def test_bank_stacked_digit_pairs_marked():
    """A SUPER digit with same-x0 ink below it in-row must have a SUB partner (fraction)."""
    pairs = 0
    for name, page in load_bank():
        lines, _ = run_pass0(page)
        for ln in lines:
            for s in ln.spans:
                if s.text.strip() not in ("1", "2") or s.script_role != "super":
                    continue
                x0 = s.bbox[0]
                below = [
                    o
                    for ol in lines
                    if ol.grid_row == ln.grid_row
                    for o in ol.spans
                    if o is not s and abs(o.bbox[0] - x0) <= 1.5 and o.bbox[1] >= s.bbox[3] - 1.0
                ]
                if not below:
                    continue  # true superscript (t²): nothing stacked under it
                assert any(o.script_role == "sub" for o in below), (
                    f"{name}: stacked SUPER digit has no SUB partner"
                )
                pairs += 1
    # Quorum is the measured bank population (4 verified stacked pairs
    # across 2 documents as of the stacked-pair repair), not a guess:
    # the property above — every stacked super digit has a sub partner —
    # is what generalizes. Raise with new bank pages, never lower.
    assert pairs >= 4, f"bank has too few stacked pairs ({pairs})"


def test_bank_arrows_marked():
    """Detached vector-arrow glyphs are marked arrow, never prose."""
    found = 0
    for name, page in load_bank():
        lines, _ = run_pass0(page)
        for ln in lines:
            for s in ln.spans:
                if "\uf072" in s.text:
                    assert s.script_role == "arrow", f"{name}: arrow unmarked"
                    found += 1
    assert found >= 10, f"bank has too few arrows ({found})"


def test_bank_subscripts_are_small_and_low():
    """Every SUB mark is relatively smaller and below its row baseline (ratios, not points).

    Correlated to the marking rule: displacement past the perception
    floor (0.05 dominant units), never one hard number twice.
    """
    n = 0
    for name, page in load_bank():
        lines, _ = run_pass0(page)
        for ln in lines:
            for s in ln.spans:
                if s.script_role == "sub":
                    assert s.script_r < 1.0, f"{name}: SUB not relatively smaller"
                    assert s.script_dy <= -0.05, f"{name}: SUB not below baseline"
                    n += 1
    assert n >= 10, f"bank has too few subscripts ({n})"


def _as_block(lines):
    from learning_platform.pipeline.document.models import Block, BlockKind

    x0 = min(ln.bbox[0] for ln in lines)
    y0 = min(ln.bbox[1] for ln in lines)
    x1 = max(ln.bbox[2] for ln in lines)
    y1 = max(ln.bbox[3] for ln in lines)
    return Block(kind=BlockKind.PROSE, lines=list(lines), bbox=(x0, y0, x1, y1))


def test_bank_cluster_veto_has_base_letter():
    """Every cluster veto must name a real base: re-derive the base
    letter independently (plain boxes, no marks) for each vetoed line.
    """
    from learning_platform.pipeline.document.detect import _subscript_cluster

    checked = 0
    for name, page in load_bank():
        lines, _ = run_pass0(page)
        order = [_as_block([ln]) for ln in lines]
        for ln in lines:
            if ln.text.strip() and all(
                getattr(s, "script_role", "none") == "sub" for s in ln.spans if s.text.strip()
            ):
                if not _subscript_cluster(order, ln, ln.bbox[0]):
                    continue
                # Independent check: a full-size single alpha letter
                # sits left-adjacent in the same band.
                found = False
                for ob in order:
                    for o in ob.lines:
                        for s in o.spans:
                            t = s.text.strip().replace("\u20d7", "")
                            if len(t) != 1 or not t.isalpha():
                                continue
                            if not (
                                s.bbox[2] <= ln.bbox[0]
                                and ln.bbox[0] - s.bbox[2] <= 0.6 * (s.bbox[3] - s.bbox[1])
                            ):
                                continue
                            if min(s.bbox[3], ln.bbox[3]) - max(s.bbox[1], ln.bbox[1]) <= 0:
                                continue
                            found = True
                assert found, f"{name}: veto without a base letter: {ln.text.strip()!r}"
                checked += 1
    assert checked >= 3, f"bank has too few cluster vetoes ({checked})"
