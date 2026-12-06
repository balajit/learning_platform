"""Frame fence: ruled frames bound every merge.

Exact vendored pages through the shared path. Border frames assemble
by touch-union (deterministic, no sizes); no merged row, equation,
or table node may span two frames. Fused native lines split at frame
walls before assembly.
"""

from pathlib import Path

import pymupdf as fitz
import pytest

FIX = Path(__file__).parent / "fixtures" / "pdfs"
ROOT = Path(__file__).parent.parent.parent
import sys

pytestmark = pytest.mark.slow

sys.path.insert(0, str(ROOT / "src"))


def _run(name):
    from learning_platform.pipeline.document import segment as segment_mod
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page

    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / (name + ".pdf")))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        return lay, emit_nodes(lay)
    finally:
        doc.close()


def _frames(name):
    from learning_platform.pipeline.document.tables import find_frame_boxes

    doc = fitz.open(str(FIX / (name + ".pdf")))
    try:
        return [f["bbox"] for f in find_frame_boxes(doc[0])]
    finally:
        doc.close()


def _nbox(n):
    try:
        bb = n.get("bbox") or {}
        return (
            float(bb.get("x", 0.0)),
            float(bb.get("y", 0.0)),
            float(bb.get("x", 0.0)) + float(bb.get("width", 0.0)),
            float(bb.get("y", 0.0)) + float(bb.get("height", 0.0)),
        )
    except (TypeError, ValueError, AttributeError):
        return None


def _spans_two(nb, frames):
    inside = []
    for fb in frames:
        cx, cy = (nb[0] + nb[2]) / 2.0, (nb[1] + nb[3]) / 2.0
        if fb[0] <= cx <= fb[2] and fb[1] <= cy <= fb[3]:
            inside.append(fb)
    if len(inside) < 2:
        return False
    # A node spanning two frames: its box strictly contains a frame
    # wall (vertical edge of one frame inside its x-range with
    # y-overlap) — touching at the shared edge doesn't count.
    for fb in frames:
        for wx in (fb[0], fb[2]):
            if nb[0] < wx < nb[2] and max(nb[1], fb[1]) < min(nb[3], fb[3]):
                return True
    return False


def test_fused_header_splits_at_frame_wall():
    """RED: a2_p19's fused header line ('Name Notation Symbol Nuclide
    Half-Life Decay Mode', x79-518) splits at the JJ/KK frame wall —
    no line may carry ink from two frames."""
    lay, _ = _run("a2_p19")
    frames = _frames("a2_p19")
    assert len(frames) >= 3, f"expected JJ/KK/LL frames, got {len(frames)}"
    bad = []
    for b in lay.blocks_in_order():
        for ln in b.lines or []:
            t = ln.text or ""
            if "Nuclide" in t and "Notation" in t:
                bad.append(t[:60])
    assert not bad, f"fused header survives: {bad}"


def test_no_node_spans_two_frames():
    """RED property: on multi-frame pages no merged row, equation, or
    table node spans two frames (a2_p16 DD/EE/FF/GG, a2_p19 JJ/KK/LL,
    e_equations callout/graph)."""
    for name in ("a2_p16", "a2_p19", "e_equations"):
        lay, nodes = _run(name)
        frames = _frames(name)
        assert len(frames) >= 2, f"{name}: fewer than 2 frames"
        for n in nodes:
            t = n.get("content", {}).get("type", "")
            if t not in ("table", "equation", "paragraph"):
                continue
            nb = _nbox(n)
            if nb is None:
                continue
            assert not _spans_two(nb, frames), (
                f"{name}: {t} spans two frames: "
                f"{str(n.get('content', {}).get('latex', '') or '')[:60]}"
            )


def _table_cells(n):
    rows = (n.get("content", {}) or {}).get("rows", []) or []
    out = []
    for r in rows:
        cells = r.get("cells", r) if isinstance(r, dict) else []
        row = []
        for c in cells:
            if isinstance(c, dict):
                parts = [
                    str(x.get("text", ""))
                    for x in (c.get("content", []) or [])
                    if isinstance(x, dict)
                ]
                row.append(" ".join(parts).strip() or str(c.get("text", "")))
            else:
                row.append(str(c))
        out.append(row)
    return out


def test_two_column_ruled_table_identifies():
    """RED: Table FF (5 data rows x 2 cols, fully ruled) identifies
    as ONE matrixed grid — shape is determined (rows x cols from
    grid + spanning rules), never gated by column count. Row pairs
    share grid_row across grid_cols (electron <-> 0.00055 amu)."""
    import sys

    sys.path.insert(0, str(ROOT / "pdfs" / "scripts"))
    lay, nodes = _run("a2_p16")
    ff = [
        n
        for n in nodes
        if n.get("content", {}).get("type") == "table"
        and (n.get("bbox") or {}).get("y", 0) > 215
        and (n.get("bbox") or {}).get("y", 0) < 310
        and (n.get("bbox") or {}).get("x", 0) < 340
    ]
    assert len(ff) == 1, f"FF shattered into {len(ff)} tables"
    cells = _table_cells(ff[0])
    flat = " ".join(" ".join(r) for r in cells)
    assert "mass of a proton" in flat and "1.00728 amu" in flat
    pairs = [r for r in cells if any("proton" in c for c in r)]
    assert pairs and any("1.00728 amu" in c for c in pairs[0]), (
        "proton row not paired with its value cell"
    )
