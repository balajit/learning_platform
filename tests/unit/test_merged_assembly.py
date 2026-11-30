"""Merged-line assembly must cover every input alnum character.

Same ink, two arrangements: the angular-velocity symbol stack as ONE
page line (extraction order) and as the cell's merged line. Both go
through the shared assembler (_equation_latex); both must account
every input glyph in the latex. A dropped glyph (the trailing '1' of
s^{-1}) is a coverage failure, not a rendering choice.
"""

import re
from collections import Counter
from types import SimpleNamespace

from learning_platform.pipeline.document.emit import (
    _equation_latex,
    _merged_cell_line,
    _typed_table_rows,
)
from tests.unit.a2_helpers import _layout


def _ink_chars(spans):
    c = Counter()
    for s in spans:
        for ch in str(getattr(s, "text", "") or ""):
            if ch.isalnum():
                c[ch] += 1
    return c


def _latex_chars(latex):
    # A glued command ('T\cdotm' from tight frac sides) must not eat its
    # neighbor: fold \cdot to · first so the 'm' survives the strip.
    # Unicode word chars (π) count like the ink side counts them.
    t = (latex or "").replace("\\cdot", "·")
    t = re.sub(r"\\[a-zA-Z]+", "", t)
    t = re.sub(r"[^\w]", "", t, flags=re.UNICODE)
    return Counter(t)


def _cell_spans():
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        xb = mg.x_bands[3]
        spans = [
            s
            for ln in b.lines or []
            if getattr(ln, "grid_row", -1) == 9 and xb[0] <= float(ln.bbox[0]) < xb[1]
            for s in (ln.spans or [])
            if (s.text or "").strip()
        ]
        if spans:
            return spans
    raise AssertionError("angular cell spans missing")


def _bar():
    return (399.7, 211.5, 406.2, 0.0)


def _canon_cell_latex(latex):
    return re.sub(r"\s+", "", latex or "").replace("\\cdot", "·").replace("\\times", "×")


def _force_numerator_spans():
    """'kg m' + overlapping middot glyph: one printed dot, extracted
    twice (space char + U+F0D7 glyph on the same box)."""
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        xb = mg.x_bands[4]
        spans = [
            s
            for ln in b.lines or []
            if getattr(ln, "grid_row", -1) == 14 and xb[0] <= float(ln.bbox[0]) < xb[1]
            for s in (ln.spans or [])
            if (s.text or "").strip() in ("kg m", "·")
        ]
        if len(spans) >= 2:
            return spans
    raise AssertionError("force numerator spans missing")


def test_page_line_dedupes_overlapped_space_middot():
    """Shared tokenization: one printed middot extracted twice (space
    char + glyph on the same box) emits once, in the middle: 'kg·m',
    never trailing 'kgm·' or dropped."""
    spans = _force_numerator_spans()
    assert any(" " in (s.text or "") for s in spans)
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(0.0, 0.0, 1.0, 1.0),
        text="",
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "kg·m", got


def _unresolved():
    from learning_platform.pipeline.document.models import BlockKind

    lay, _ = _layout("t_quantities")
    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        if not getattr(mg, "inferred", False):
            continue
        from learning_platform.pipeline.document.emit import _typed_table_rows

        cells = getattr(mg, "cells", []) or []
        x_bands = [tuple(bb) for bb in (getattr(mg, "x_bands", []) or [])]
        grid_rows = list(getattr(mg, "grid_rows", []) or [])
        row_bands = [tuple(bb) for bb in (getattr(mg, "row_bands", []) or [])]
        out = _typed_table_rows(lay, b, cells, x_bands, grid_rows, row_bands)
        # Tuple (rows, unresolved) in current code; bare rows before.
        if isinstance(out, tuple):
            return out[1]
        return []
    raise AssertionError("no inferred grid found")


def _permeability_spans():
    """Permeability-row SI cell (a2_p02 row 6): '4π×10⁻⁷ = 1.256…×10⁻⁶'
    with stacked 'T m' over 'A' on a drawn vinculum, as ONE page line
    (grid_row=-1). Same ink the cell pools; the page path must
    assemble what the cell path assembles."""
    lay, _ = _layout("a2_p02")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.TABLE:
            continue
        for row in getattr(b, "table_cell_lines", []) or []:
            for cell in row:
                for ln in cell:
                    texts = [(s.text or "") for s in (ln.spans or [])]
                    if any("T m" in t for t in texts) and any(
                        (t or "").strip() == "A" for t in texts
                    ):
                        spans = [
                            s for s in (ln.spans or []) if (s.text or "").strip()
                        ]
                        if spans:
                            return spans, list(getattr(ln, "bars", []) or [])
    raise AssertionError("permeability cell spans missing")


def _permeability_bar(spans, bars):
    """The vinculum between the 'T m' stack and 'A' (page-faithful: the
    line's other bound bar belongs to a neighbor cell, not this line)."""
    tops = [float(s.bbox[3]) for s in spans if (s.text or "").strip() == "T m"]
    bots = [float(s.bbox[1]) for s in spans if (s.text or "").strip() == "A"]
    if not tops or not bots:
        raise AssertionError("permeability stack spans missing")
    lo, hi = min(tops) - 1.0, max(bots)
    cands = [
        b
        for b in bars
        if lo < float(b[1]) < hi
        and min(float(b[2]), 393.5) - max(float(b[0]), 385.9) > 0
    ]
    if len(cands) != 1:
        raise AssertionError("permeability vinculum ambiguous")
    return cands[0]


def test_page_line_assembles_stacked_unit_fraction():
    """The same stacked T·m/A ink as one page line must assemble
    the fraction. The middot sits between T and m in token order; the
    tree must absorb the whole numerator run, never drop the stack."""
    spans, bars = _permeability_spans()
    bar = _permeability_bar(spans, bars)
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=[bar],
    )
    got = _equation_latex(line)
    assert _covers(got, spans)
    assert r"\frac" in got


def _fused_unit_spans():
    """Fused word + lone middot: 'kgm' with the dot glyph on the same
    box but NO space char (grid_row 18). Same ink as one page line;
    the dot must land between g and m, never strand or drop."""
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        if not getattr(mg, "inferred", False):
            continue
        xb = mg.x_bands[4]
        for ln in b.lines or []:
            if getattr(ln, "grid_row", -1) != 18:
                continue
            if float(ln.bbox[0]) < xb[0] or float(ln.bbox[0]) >= xb[1]:
                continue
            texts = [(s.text or "") for s in (ln.spans or [])]
            if any("kgm" in t for t in texts) and any(
                (t or "").strip() in ("·", "∙", "⋅", "•", "\uf0d7")
                for t in texts
            ):
                spans = [
                    s for s in (ln.spans or []) if (s.text or "").strip()
                ]
                if spans:
                    return spans
    raise AssertionError("fused kgm spans missing")


def test_page_line_seats_fused_unit_middot():
    """RED: fused 'kgm' + middot glyph (no space) as one page line
    must read 'kg·m²' — the dot seats inside the word at its
    x-position. Stranding it trailing (or dropping it) loses ink."""
    spans = _fused_unit_spans()
    assert not any(" " in (s.text or "") for s in spans)
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=[],
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "kg·m^{2}", got


def _molk_spans():
    """Gas-constant denominator (a2_p02 row 13): '8.314 4621(75)' with
    stacked 'J' over fused 'molK' + middot on one vinculum, as ONE
    page line (grid_row=-1). Same ink the cell pools; the bar branch
    must assemble what the pair branch strands."""
    lay, _ = _layout("a2_p02")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.TABLE:
            continue
        cl = getattr(b, "table_cell_lines", [])
        spans, bars = [], []
        for ln in cl[15][2]:
            spans.extend(
                [s for s in (ln.spans or []) if (s.text or "").strip()]
            )
            bars.extend(list(getattr(ln, "bars", []) or []))
        if any("molK" in (s.text or "") for s in spans):
            return spans, bars
    raise AssertionError("molK cell spans missing")


def test_page_line_defers_bar_covered_pair():
    """RED: J over mol·K on a vinculum must assemble the fraction
    whole. The stacked pair fires first and strands the compound
    denominator (·K ejected); a bar-covered pair with same-side ink
    the atom would strand must decline to the bar branch."""
    spans, bars = _molk_spans()
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=[b for b in bars if 384.0 < float(b[1]) < 385.5],
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "8.3144621(75)\\frac{J}{mol·K}", got


def _symbol_sub_o_spans():
    """Standalone symbol with subscript o ('ε' + sub 'o', grid cell):
    print reads zero (ε₀, vacuum constant). Same ink as one page
    line; the lone-o rule must fire on a symbol base, not only
    beside relation/digit ink."""
    lay, _ = _layout("a2_p02")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.TABLE:
            continue
        cl = getattr(b, "table_cell_lines", [])
        for ln in cl[7][1]:
            texts = [(s.text or "") for s in (ln.spans or [])]
            if any((t or "").strip() == "ε" for t in texts) and any(
                (t or "").strip() == "o" for t in texts
            ):
                spans = [s for s in (ln.spans or [])]
                if spans:
                    return spans
    raise AssertionError("symbol sub-o spans missing")


def test_page_line_maps_symbol_sub_o_to_zero():
    """RED: SymbolMT base + text-font sub 'o' as one page line must
    read 'ε_{0}' — a subscript o on a single symbol base is a
    mis-mapped zero, with or without trigger ink beside it."""
    spans = _symbol_sub_o_spans()
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=[],
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "ε_{0}", got


def _formula_sub_o_spans():
    """Subscript o inside a formula ('8' + 'ε' + sub 'o', Rydberg
    denominator): print reads letter-o here — the machine's pick
    stands, subscripts o/0 are below human resolvability. Same ink
    as one page line; the symbol-base clause must not fire inside
    formulas."""
    lay, _ = _layout("a2_p02")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.TABLE:
            continue
        cl = getattr(b, "table_cell_lines", [])
        for ln in cl[16][2]:
            texts = [(s.text or "") for s in (ln.spans or [])]
            if any((t or "").strip() == "8" for t in texts) and any(
                (t or "").strip() == "ε" for t in texts
            ):
                spans = [s for s in (ln.spans or [])]
                if spans:
                    return spans
    raise AssertionError("formula sub-o spans missing")


def test_page_line_keeps_formula_sub_o():
    """RED: '8ε' + sub 'o' as one page line must read '8ε_{o}' —
    the zero-mapping applies to standalone symbol lines only."""
    spans = _formula_sub_o_spans()
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=[],
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "8ε_{o}", got


def _e_field_pool():
    """E-field SI pool (grid_row 37, col 3): 'N V' over 'C , m' with
    TWO disjoint vinculums (N/C and V/m side by side), as ONE page
    line (grid_row=-1). Same ink the cell pools; disjoint stacks
    must assemble independently, never flatten."""
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.inferred_grid import (
        slot_index as _si,
    )
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        if not getattr(mg, 'inferred', False):
            continue
        xb = [tuple(bb) for bb in mg.x_bands]
        spans = []
        for ln in b.lines or []:
            if getattr(ln, "grid_row", -1) != 37:
                continue
            try:
                ci = _si(float(ln.bbox[0]), xb)
            except Exception:
                continue
            if ci != 3:
                continue
            spans.extend(
                [s for s in (ln.spans or []) if (s.text or "").strip()]
            )
        if spans:
            return spans
    raise AssertionError("e-field pool spans missing")


def _e_field_bars():
    return [(403.17, 697.59, 408.34, 0.0), (414.09, 697.59, 420.61, 0.0)]


def test_page_line_assembles_disjoint_stacks():
    """Disjoint N/C + V/m stacks as one page line assemble to two
    fractions. Pins the assembler; the e2e gap is admission (the
    render path below), not assembly."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document.emit import _merged_cell_line

    spans = _e_field_pool()
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    text_lines = [
        SimpleNamespace(
            spans=list(spans),
            bbox=(min(xs), min(ys), max(xs), max(ys)),
            text="".join((s.text or "") for s in spans),
            grid_row=37,
            grid_col=3,
            is_display_math=True,
            bars=[],
        )
    ]
    merged = _merged_cell_line(text_lines, extra_bars=_e_field_bars())
    got = _canon_cell_latex(_equation_latex(merged))
    assert got == "\\frac{N}{C},\\frac{V}{m}", got


def test_cell_admits_disjoint_stacks():
    """RED: the e2e cell path must type the two-bar pool as equation
    and render both fracs. Admission currently allows a single
    vinculum only, so the cell degrades to flat text."""
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        if not getattr(mg, 'inferred', False):
            continue
        cells = getattr(mg, "cells", []) or []
        x_bands = [tuple(bb) for bb in (getattr(mg, "x_bands", []) or [])]
        grid_rows = list(getattr(mg, "grid_rows", []) or [])
        row_bands = [tuple(bb) for bb in (getattr(mg, "row_bands", []) or [])]
        out = _typed_table_rows(
            lay, b, cells, x_bands, grid_rows, row_bands
        )
        rows, _u = out if isinstance(out, tuple) else (out, [])
        ri = grid_rows.index(37)
        md = rows[ri]["cells"][3].get("metadata", {})
        assert md.get("kind") == "equation", md
        got = _canon_cell_latex(md.get("latex", ""))
        assert got == "\\frac{N}{C},\\frac{V}{m}", got
        return
    raise AssertionError("inferred grid missing")


def _fused_double_dot_spans():
    """Fused middot pair (Stefan-Boltzmann denominator): 'm', sup
    '2', space, ONE '··' span covering both dot slots, 's K', sup
    '4' — extraction fused the adjacent same-font glyphs, so only
    the union box survives. Same ink as one page line."""
    lay, _ = _layout("a2_p02")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.TABLE:
            continue
        cl = getattr(b, "table_cell_lines", [])
        for ln in cl[17][2]:
            texts = [(s.text or "") for s in (ln.spans or [])]
            if any("··" in t for t in texts):
                spans = [s for s in (ln.spans or [])]
                if spans:
                    return spans, list(getattr(ln, "bars", []) or [])
    raise AssertionError("fused double-dot spans missing")


def test_page_line_places_fused_double_dot():
    """RED: the fused '··' denominator as one page line must read
    'm^{2}·s·K^{4}' — one dot between m² and s, one between s and
    K⁴. Proportional slicing invents positions; absorption must
    still seat both dots instead of stranding both numerator-side."""
    spans, bars = _fused_double_dot_spans()
    assert any("··" in (s.text or "") for s in spans)
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=list(bars),
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "m^{2}·s·K^{4}", got


def _dot_product_spans():
    """Dot-product teaching equation (t_dot_product p1): 'A' + space
    + 'B' with the printed middot extracted twice (space char +
    SymbolMT glyph on the same box), '=', 'AB cos' + theta. Vector
    arrows ride A natively ('A⃗' span); B's arrow glyph never
    survives extraction (pixel-verified present, no text span, no
    drawing) — an extraction gap, not assembly. Same extracted ink
    as one page line."""
    lay, _ = _layout("t_dot_product")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.EQUATION_SET:
            continue
        for ln in b.lines or []:
            t = "".join((s.text or "") for s in (ln.spans or []))
            if "AB" in t and "cos" in t:
                spans = [s for s in (ln.spans or [])]
                if spans:
                    return spans, list(getattr(ln, "bars", []) or [])
    raise AssertionError("dot-product spans missing")


def test_page_line_renders_dot_product_equation():
    """A⃗ · B⃗ = AB cos θ as one page line renders the dot product
    whole — seated middot, folded arrows, relation, trig term. B's
    arrow glyph never survives extraction (verified on pixels: no
    text span, no drawing), so PixelGlyphRecovery measures it from
    raster ink pre-Pass-0 and the marked-arrow fold attaches it;
    the assembler side is pinned green by the shared seating
    tests."""
    spans, bars = _dot_product_spans()
    assert any(
        (s.text or "").strip() in ("·", "∙", "⋅", "•", "\uf0d7")
        for s in spans
    )
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=list(bars),
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "\\vec{A}·\\vec{B}=AB\\cosθ", got


def _trailing_space_script_spans():
    """Superscript span with extractor padding: 's' + '−1 ' (trailing
    space inside the script span, grid_row 28). Same ink as one page
    line; the script body must not carry the padding into ^{...}."""
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        if not getattr(mg, 'inferred', False):
            continue
        xb = mg.x_bands[4]
        for ln in b.lines or []:
            if getattr(ln, "grid_row", -1) != 28:
                continue
            if float(ln.bbox[0]) < xb[0] or float(ln.bbox[0]) >= xb[1]:
                continue
            texts = [(s.text or "") for s in (ln.spans or [])]
            if any(t.endswith(" ") and t.strip() for t in texts):
                spans = [s for s in (ln.spans or [])]
                if spans:
                    return spans
    raise AssertionError("trailing-space script spans missing")


def test_page_line_strips_script_padding():
    """RED: 's' + '−1 ' (padded script span) as one page line must
    project 's^{-1}' through the text-run path — the e2e cell is
    text-kind, so _block_runs (not the equation renderer) builds
    the ^{...} notation, and it must not carry padding inside."""
    from learning_platform.pipeline.document.emit import _block_runs

    spans = _trailing_space_script_spans()
    assert any((s.text or "").endswith(" ") for s in spans)
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=[],
    )
    runs = _block_runs(SimpleNamespace(lines=[line]), sep=" ")
    got = "".join(r.get("text", "") for r in runs)
    assert got == "s^{-1}", repr(got)


def _capacitance_denominator_spans():
    """Capacitance-row pool (grid_row 36): '2 · 4' + 'A s' over one bar
    (numerator A²·s⁴) with '2 ·' + 'm kg' below (denominator kg·m²),
    as ONE page line (grid_row=-1). Same ink the cell pools; halves
    must keep their order through the shared assembler."""
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        if not getattr(mg, 'inferred', False):
            continue
        xb = mg.x_bands[4]
        spans = []
        for ln in b.lines or []:
            if getattr(ln, "grid_row", -1) != 36:
                continue
            if float(ln.bbox[0]) < xb[0] or float(ln.bbox[0]) >= xb[1]:
                continue
            spans.extend(
                [s for s in (ln.spans or []) if (s.text or "").strip()]
            )
        if spans:
            return spans
    raise AssertionError("capacitance pool spans missing")


def test_page_line_keeps_pooled_halves_ordered():
    """Pixels first: the farad denominator prints m²·kg (m at x477.8,
    kg at x485.1 — verified at zoom), even though the hand
    transcription reads kg·m². The test pins print order; the truth
    file is the user's to reconcile, code never edits it."""
    spans = _capacitance_denominator_spans()
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=True,
        bars=[(477.5, 674.2, 490.4, 0.4)],
    )
    got = _canon_cell_latex(_equation_latex(line))
    assert got == "\\frac{A^{2}·s^{4}}{m^{2}·kg}", got


def _resistance_spans():
    """Resistance-row SI cell (row 34): stacked kgm^2 over As^3 with a
    drawn vinculum, as ONE page line (grid_row=-1). Same ink the cell
    pools; the page path must assemble what the cell path assembles.
    """
    lay, _ = _layout("t_quantities")
    from learning_platform.pipeline.document.models import BlockKind

    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        xb = mg.x_bands[4]
        spans = [
            s
            for ln in b.lines or []
            if getattr(ln, "grid_row", -1) == 34 and xb[0] <= float(ln.bbox[0]) < xb[1]
            for s in (ln.spans or [])
            if (s.text or "").strip()
        ]
        if spans:
            return spans
    raise AssertionError("resistance cell spans missing")


def _resistance_bar():
    return (477.5, 624.2, 490.4, 0.4)


def _covers(latex, spans):
    have = _latex_chars(latex)
    return all(have[ch] >= n for ch, n in _ink_chars(spans).items())


def test_page_line_covers_all_ink():
    """Control: the same ink as one page line assembles completely."""
    spans = _cell_spans()
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    line = SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=-1,
        grid_col=-1,
        is_display_math=False,
        bars=[_bar()],
    )
    assert _covers(_equation_latex(line), spans)


def test_merged_cell_line_covers_all_ink():
    """The cell path must cover what the page path covers: every input
    alnum glyph accounted in the latex (no dropped trailing '1')."""
    spans = _cell_spans()
    by_y: dict = {}
    for s in spans:
        by_y.setdefault(round(float(s.bbox[1]), 1), []).append(s)
    text_lines = []
    for y0 in sorted(by_y):
        grp = sorted(by_y[y0], key=lambda s: float(s.bbox[0]))
        xs = [float(s.bbox[0]) for s in grp] + [float(s.bbox[2]) for s in grp]
        ys = [float(s.bbox[1]) for s in grp] + [float(s.bbox[3]) for s in grp]
        text_lines.append(
            SimpleNamespace(
                spans=grp,
                bbox=(min(xs), min(ys), max(xs), max(ys)),
                text="".join((s.text or "") for s in grp),
                grid_row=9,
                grid_col=3,
                is_display_math=False,
                bars=[],
            )
        )
    merged = _merged_cell_line(text_lines, extra_bars=[_bar()])
    assert _covers(_equation_latex(merged), spans)


def _flow_line(spans, grid_row=-1):
    xs = [float(s.bbox[0]) for s in spans] + [float(s.bbox[2]) for s in spans]
    ys = [float(s.bbox[1]) for s in spans] + [float(s.bbox[3]) for s in spans]
    return SimpleNamespace(
        spans=list(spans),
        bbox=(min(xs), min(ys), max(xs), max(ys)),
        text="".join((s.text or "") for s in spans),
        grid_row=grid_row,
        grid_col=-1,
        is_display_math=False,
        bars=[],
    )


def test_resistance_stack_assembles_fraction():
    """Row-34 shape as one page line: stacked kgm^2 over As^3 with a
    drawn bar must assemble a fraction covering every input glyph.
    RED: the shared assembler emits a flat cdot product instead."""
    from learning_platform.pipeline.document import segment as _seg

    spans = _resistance_spans()
    bar = _resistance_bar()
    line = _flow_line(spans)
    line.bars = [bar]
    assert _seg._is_fraction_bar(bar, [line]) is True
    latex = _equation_latex(line)
    assert "\\frac" in latex
    assert _covers(latex, spans)


def test_controlled_bar_geometry_accepts_one_visual_fraction():
    from learning_platform.pipeline.document.models import Span
    from learning_platform.pipeline.document.segment import _is_fraction_bar

    numerator = Span(text="A", bbox=(10.0, 10.0, 18.0, 18.0), size=8.0)
    denominator = Span(text="s", bbox=(10.0, 22.0, 18.0, 30.0), size=8.0)
    line = SimpleNamespace(spans=[numerator, denominator], grid_row=-1)
    bar = (9.0, 20.0, 19.0, 0.5)

    assert _is_fraction_bar(bar, [line]) is True


def test_no_admission_flags_without_cell_claimed_bars():
    """Admission flags fire only for bars the cell claims (cell map).
    Stray ln.bars (a neighbor row's bar riding a line) that the verdict
    correctly rejects stay silent — flagging them was noise, not signal.
    RED: (13,4), (26,4), (28,4) currently flagged on stray bars."""
    assert not [e for e in _unresolved() if e["stage"] == "admission"], [
        (e["cell"], e.get("bars")) for e in _unresolved() if e["stage"] == "admission"
    ]


def test_disjoint_multibar_cell_assembles_and_clears_ledger():
    """Disjoint side-by-side stacks assemble (one proven frac per
    vinculum) and leave the ledger: cell (37,3) N/C + V/m no longer
    reports. Nested bars (shared x-range) still decline to text by
    design — no fixture exhibits one, so that half stays code-only
    until such ink appears."""
    got = {(tuple(e["cell"]), e["stage"]) for e in _unresolved()}
    assert ((37, 3), "deferred") not in got
    assert not [e for e in got if e[1] == "deferred"]


def test_unresolved_entries_reference_real_bars():
    """Every ledger entry names its cell and carries the bar geometry
    that stopped mid-chain — no orphan reports."""
    for e in _unresolved():
        assert isinstance(e["cell"], list) and len(e["cell"]) == 2
        assert e["stage"] in ("admission", "assembly", "deferred")
        if e["stage"] != "deferred":
            assert e.get("bars"), e


def _prose_head_spans():
    """Exact p0069 line: 'The equation' (LiberationSans word span) + math
    spans, typed equation-set. Same ink the page path holds."""
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document import segment as _seg

    _seg.clear_furniture_cache()
    doc = fitz.open("tests/unit/fixtures/pdfs/ap_p0069.pdf")
    try:
        page = doc[0]
        lay = _seg.segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        for b in lay.blocks_in_order():
            if str(getattr(b.kind, "value", b.kind)) != "equation-set":
                continue
            for ln in b.lines or []:
                t = "".join((s.text or "") for s in (ln.spans or []))
                if t.startswith("The equation"):
                    spans = list(ln.spans or [])
                    assert any((s.text or "") == "The equation" for s in spans)
                    return spans
    finally:
        doc.close()
    raise AssertionError("prose-head equation line missing")


def test_split_prose_head_off_equation_line():
    """RED: a prose-headed equation line splits its runs — 'The equation'
    head stays prose, math remainder assembles alone. Whole-line typing
    (prose glued into latex) mislabels the head."""
    from learning_platform.pipeline.document.emit import _split_prose_head

    spans = _prose_head_spans()
    head, rest = _split_prose_head(spans)
    assert head and rest
    assert "".join((s.text or "") for s in head).strip() == "The equation"
    assert "".join((s.text or "") for s in rest).startswith(" v")
    # Ink conservation: every input span lands on exactly one side.
    assert len(head) + len(rest) == len(spans)
    assert {id(s) for s in head} | {id(s) for s in rest} == {id(s) for s in spans}


def test_split_prose_head_leaves_pure_math_alone():
    """No prose head, no split: pure math lines pass through untouched."""
    from learning_platform.pipeline.document.emit import _split_prose_head

    spans, _bars = _dot_product_spans()
    head, rest = _split_prose_head(spans)
    assert head is None
    assert list(rest) == list(spans)


def test_assign_span_words_rejects_foreign_word_box():
    """RED: word boxes are assigned by text concat alone — a same-text
    word from another line ('s'@[409.3,239.9] onto span 's'@[483.4,188.8],
    t_quantities grid row 7 col 4) poisons token boxes downstream and
    kills the m/s stack. Assignment must also overlap geometrically or
    abstain to span boxes (the proven path). Exact extraction data."""
    from learning_platform.pipeline.document.segment import (
        _assign_span_words as _assign,
    )

    try:
        got = _assign(
            ["s", " "],
            [["s", 409.3102722167969, 239.92596435546875,
              411.31280517578125, 245.07925415039062]],
            [(482.3, 188.8, 485.3, 193.9),
             (483.8, 439.9, 488.5, 446.7)],
        )
    except TypeError:
        got = _assign(
            ["s", " "],
            [["s", 409.3102722167969, 239.92596435546875,
              411.31280517578125, 245.07925415039062]],
        )
    assert got == [[], []], got


def test_assign_span_words_keeps_overlapping_word_box():
    """Overlapping word boxes still pack (header 'Quantity' control)."""
    from learning_platform.pipeline.document.segment import (
        _assign_span_words as _assign,
    )

    words = [["Quantity", 82.2, 79.2, 115.1, 88.2]]
    boxes = [(82.2, 79.2, 117.3, 88.2)]
    try:
        got = _assign(["Quantity "], words, boxes)
    except TypeError:
        got = _assign(["Quantity "], words)
    assert got == [words], got


def test_tree_miss_is_ledgered_not_silent():
    """RED: a tree miss must land in the per-page ledger, not vanish
    into raw-text fallback. Empty line -> "" plus exactly one miss
    entry; without a collector it still degrades (never raises)."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line

    ln = Line(spans=[], bbox=(0.0, 100.0, 10.0, 112.0))
    misses: list = []
    assert _equation_latex(ln, misses=misses) == ""
    assert len(misses) == 1
    assert _equation_latex(ln) == ""


def _heading_prose_head_layout(kind_name: str):
    """Exact p0069 prose-headed ink in a HEADING/PROSE block.

    Same spans the EQUATION_SET path splits; other branches must
    route the same way (run typing, not whole-line gating)."""
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
    )

    spans = _prose_head_spans()
    ln = Line(spans=list(spans), bbox=(0.0, 100.0, 300.0, 112.0),
              math_track=True)
    kind = BlockKind.HEADING if kind_name == "heading" else BlockKind.PROSE
    b = Block(kind=kind, lines=[ln], bbox=(0.0, 100.0, 300.0, 112.0))
    lay = PageLayout(page_no=0, width=612.0, height=792.0,
                     columns=[Column(x0=0.0, x1=612.0, blocks=[b])])
    return lay, spans


def test_heading_branch_splits_prose_head():
    """HEADING math path merges prose head + identified math.

    Exact p0069 'The equation ...' ink in a HEADING block must emit
    ONE paragraph (never paragraph + equation siblings, never a glued
    heading): the head renders as text, the remainder as one inline
    math run carrying the tree latex in metadata. Ink conservation:
    every input token's text appears in output."""
    from learning_platform.pipeline.document.emit import emit_nodes

    lay, spans = _heading_prose_head_layout("heading")
    nodes = emit_nodes(lay)
    kinds = [n["content"]["type"] for n in nodes]
    assert kinds == ["paragraph"], kinds
    runs = (nodes[0]["content"].get("text", {}) or {}).get("runs", [])
    math = [r for r in runs
            if isinstance(r, dict) and (r.get("metadata") or {}).get("math")]
    assert math, "merged paragraph carries no inline math run"
    assert any((r.get("metadata") or {}).get("latex") for r in math), (
        "math run carries no tree latex")
    out = " ".join(str(n["content"]) for n in nodes)
    for s in spans:
        t = (s.text or "").strip()
        if t:
            assert t in out, t


def test_else_branch_splits_prose_head():
    """Else math-track path merges prose head + identified math.

    Same exact ink in a PROSE block must emit ONE paragraph with an
    inline math run, never paragraph + equation siblings. Ink
    conservation holds."""
    from learning_platform.pipeline.document.emit import emit_nodes

    lay, spans = _heading_prose_head_layout("prose")
    nodes = emit_nodes(lay)
    kinds = [n["content"]["type"] for n in nodes]
    assert kinds == ["paragraph"], kinds
    runs = (nodes[0]["content"].get("text", {}) or {}).get("runs", [])
    math = [r for r in runs
            if isinstance(r, dict) and (r.get("metadata") or {}).get("math")]
    assert math, "merged paragraph carries no inline math run"
    out = " ".join(str(n["content"]) for n in nodes)
    for s in spans:
        t = (s.text or "").strip()
        if t:
            assert t in out, t
