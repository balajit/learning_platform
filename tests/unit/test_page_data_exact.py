"""Exact page data, no table navigation (RED).

Page flow first: segment -> detect -> resolve -> emit on the whole
page, then assert the printed data runs appear in reading order with
their script roles. Never navigates table nodes/rows/cells — the data
must survive the full pipeline wherever it lands.

Role floor: super iff baseline_shift > 1.0pt, sub iff < -1.0pt.
Print-baseline jitter on these bytes stays < 0.5pt; script
displacement sits >= 2pt. Floor lives in this test only, never in
pipeline logic.
"""

from tests.unit.a2_helpers import _layout


def _role(run: dict) -> str:
    try:
        shift = float((run.get("style") or {}).get("baseline_shift") or 0.0)
    except (TypeError, ValueError, AttributeError):
        return "none"
    if shift > 1.0:
        return "super"
    if shift < -1.0:
        return "sub"
    return "none"


def _page_runs(nodes: list) -> list:
    """(text, role) runs in document order across headings,
    paragraphs, and table cells. Empty strings dropped; other
    whitespace kept inside tokens via strip (spacing is layout,
    tokens + roles are data)."""
    out = []
    for n in nodes or []:
        c = n.get("content", {}) or {}
        t = c.get("type", "")
        if t in ("heading", "paragraph"):
            runs = (
                (c.get("text", {}) or {}).get("runs", [])
                if isinstance(c.get("text", ""), dict)
                else []
            )
            for r in runs:
                if not isinstance(r, dict):
                    continue
                tx = str(r.get("text", "") or "").strip()
                if tx:
                    out.append((tx, _role(r)))
        elif t == "table":
            for row in c.get("rows", []) or []:
                cells = row.get("cells", row) if isinstance(row, dict) else []
                for cell in cells:
                    runs = cell.get("content", []) if isinstance(cell, dict) else []
                    for r in runs:
                        if not isinstance(r, dict):
                            continue
                        tx = str(r.get("text", "") or "").strip()
                        if tx:
                            out.append((tx, _role(r)))
    return out


def _has_run(stream: list, want: list) -> tuple[bool, int]:
    for i in range(len(stream) - len(want) + 1):
        if stream[i : i + len(want)] == want:
            return True, i
    return False, -1


def test_page_carries_exact_table_data():
    """RED: DD alpha notation reads 4,2,He,' or ',4,2,symbol-glyph
    with native script roles, in print order; EE nuclide cells read
    exactly 3/H and 36/Cl — no cross-row fusion, no detached scripts."""
    _, nodes = _layout("a2_p16")
    stream = _page_runs(nodes)

    dd_want = [
        ("4", "super"),
        ("2", "sub"),
        ("He", "none"),
        ("or", "none"),
        ("4", "super"),
        ("2", "sub"),
        ("α", "none"),
    ]
    found, _at = _has_run(stream, dd_want)
    assert found, f"DD alpha notation not exact on the page; (full stream {len(stream)} runs)"

    ee_h3 = [("3", "super"), ("H", "none")]
    found_h3, _ = _has_run(stream, ee_h3)
    assert found_h3, "EE 3H nuclide not exact on the page"

    ee_cl36 = [("36", "super"), ("Cl", "none")]
    found_cl, _ = _has_run(stream, ee_cl36)
    assert found_cl, "EE 36Cl nuclide not exact on the page"
