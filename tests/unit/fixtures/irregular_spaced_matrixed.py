"""Fixture: irregular-spaced data for MatrixedGroup alignment tests.

Modeled on the A1 equation-list page (two independent columns whose
print rows never line up across columns, plus stacked script
fragments) with generic tokens — no transcription coupling, no
vendored PDF (the render-pins inventory forbids new fixture PDFs).

The geometry is the contract under test for the bbox-alignment step:
align within x-bands first, merge tracks across columns only where
they coincide. Ground truth rides on each line as ``row_id`` (the
true print row); per-column truth is the distinct ``row_id`` set.
No merged-grid expectation is pinned here — merge policy belongs to
the implementation. The one pinned cross-column invariant is
``STAGGER_MIN``: no left/right baseline pair shares a band.

Import via ``sys.path.insert(0, "tests/unit/fixtures")``.

Line fields: bbox (x0, y0, x1, y1), text, col (0/1), row_id, role
(base | sup | sub | lone). Fragment roles mirror script_role marks
(super/sub/…) for future join-venue tests; the alignment step itself
works on bboxes only.
"""

from __future__ import annotations

PAGE = (600.0, 800.0)

X_BANDS = [(80.0, 290.0), (310.0, 520.0)]

# No left/right baseline pair closer than this (points): bands never
# coincide across columns by construction.
STAGGER_MIN = 10.0

# (text, x0, baseline_y, col, row_id, role, fontsize)
_LINES = [
    ("E = mc", 90.0, 130.0, 0, "L1", "base", 12),
    ("J = pt", 90.0, 165.0, 0, "L2", "base", 12),
    ("mx", 90.0, 210.0, 0, "L3", "base", 12),
    ("2", 118.0, 201.0, 0, "L3", "sup", 8),
    ("i", 118.0, 219.0, 0, "L3", "sub", 8),
    ("k = s", 90.0, 250.0, 0, "L4", "base", 12),
    ("x", 90.0, 300.0, 0, "L5", "base", 12),
    ("a", 108.0, 290.0, 0, "L5", "sup", 8),
    ("b", 108.0, 308.0, 0, "L5", "sub", 8),
    ("f = 1", 320.0, 142.0, 1, "R1", "base", 12),
    ("v = r", 320.0, 182.0, 1, "R2", "base", 12),
    ("=", 320.0, 202.0, 1, "R2", "lone", 12),
    ("p = mv", 320.0, 228.0, 1, "R3", "base", 12),
    ("W = Fd", 320.0, 272.0, 1, "R4", "base", 12),
]

_ROLE_SCRIPT = {"sup": "super", "sub": "sub", "base": "none", "lone": "none"}


def _box(x0: float, baseline: float, size: int, width: float):
    # Synthetic glyph box: ascent ~0.85em above baseline, descent below.
    return (x0, baseline - 0.85 * size, x0 + width, baseline + 0.25 * size)


def lines() -> list[dict]:
    """Fixture lines: bbox + text + col + row_id + role + script_role."""
    out = []
    for text, x0, base, col, row_id, role, size in _LINES:
        width = 12.0 * len(text.rstrip()) + 8.0
        out.append(
            {
                "bbox": _box(x0, base, size, width),
                "text": text,
                "baseline": base,
                "col": col,
                "row_id": row_id,
                "role": role,
                "script_role": _ROLE_SCRIPT[role],
            }
        )
    return out


def row_ids(col: int) -> list[str]:
    """True print rows top-down for one column (alignment target)."""
    seen: list[str] = []
    for ln in sorted(lines(), key=lambda d: d["baseline"]):
        if ln["col"] == col and ln["row_id"] not in seen:
            seen.append(ln["row_id"])
    return seen


def make_pdf(path) -> str:
    """Materialize the fixture as an unruled two-column PDF (no dividers —
    the matrixed venue: alignment must come from the ink, not ruling)."""
    import pymupdf as fitz

    doc = fitz.open()
    page = doc.new_page(width=PAGE[0], height=PAGE[1])
    for text, x0, base, _col, _row, _role, size in _LINES:
        page.insert_text((x0, base), text, fontsize=size)
    doc.save(str(path))
    doc.close()
    return str(path)


def validate() -> dict:
    """Self-check the fixture contract (guards editing accidents)."""
    lns = lines()
    assert lns, "fixture has no lines"
    by_base = {}
    for ln in lns:
        x0, _, x1, _ = ln["bbox"]
        bx0, bx1 = X_BANDS[ln["col"]]
        assert bx0 <= x0 and x1 <= bx1, f"{ln} escapes its x-band"
        if ln["role"] == "base":
            by_base.setdefault(ln["row_id"], []).append(ln)

    # fragments x-touch a base of the same print row (join venue
    # intact); stacked pairs without a base touch each other.
    def _touch(a, b) -> bool:
        return not (a[2] < b[0] or a[0] > b[2])

    for ln in lns:
        if ln["role"] in ("sup", "sub", "lone"):
            sibs = [b["bbox"] for b in by_base.get(ln["row_id"], [])] + [
                o["bbox"]
                for o in lns
                if o["row_id"] == ln["row_id"] and o is not ln and o["role"] in ("sup", "sub")
            ]
            assert sibs, f"{ln} has no row company"
            assert any(_touch(ln["bbox"], s) for s in sibs), (
                f"{ln} touches no base or sibling frag"
            )

    # stagger invariant: print rows (base baselines) never share a
    # band across columns. Fragments live off-band by nature.
    def _row_base(col: str) -> list[float]:
        out = []
        rows: dict[str, list[dict]] = {}
        for ln in lns:
            if ln["col"] == (0 if col == "L" else 1):
                rows.setdefault(ln["row_id"], []).append(ln)
        for _rid, members in rows.items():
            bases = [m["baseline"] for m in members if m["role"] == "base"]
            out.append(min(bases) if bases else min(m["baseline"] for m in members))
        return sorted(out)

    left, right = _row_base("L"), _row_base("R")
    gap = min(abs(a - b) for a in left for b in right)
    assert gap >= STAGGER_MIN, f"columns share a band (gap {gap})"
    # per-column truth the alignment must recover
    assert row_ids(0) == ["L1", "L2", "L3", "L4", "L5"]
    assert row_ids(1) == ["R1", "R2", "R3", "R4"]
    return {"lines": len(lns), "left_rows": 5, "right_rows": 4, "min_cross_gap": gap}


if __name__ == "__main__":
    import json

    print(json.dumps(validate(), indent=1))
