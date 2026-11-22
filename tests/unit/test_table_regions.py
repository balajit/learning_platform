"""Phase-1 lattice detector: single-row kept, prose frames vetoed.

- 1×N lattices are data (quantity rows), never furniture.
- Frame-scale regions full of prose (Cornell ruling, worksheet frames)
  are layout, not tables — excluded by stub fraction, not point sizes.
- Frame-scale regions full of stubs are real full-page tables (A2 p8/p18).
- Page-border boxes hug all four edges and are never data.
"""

import fitz

from learning_platform.pipeline.document import tables as tables_mod


def _page_with_grid(tmp_path, name, rulings, texts, width=612.0, height=792.0):
    pdf = str(tmp_path / name)
    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    shape = page.new_shape()
    for kind, coords in rulings:
        if kind == "rect":
            shape.draw_rect(fitz.Rect(*coords))
            shape.finish(color=(0, 0, 0), width=1, closePath=True)
        else:
            shape.draw_line(fitz.Point(*coords[0]), fitz.Point(*coords[1]))
            shape.finish(color=(0, 0, 0), width=1)
    for x, y, text in texts:
        page.insert_text((x, y), text, fontsize=11)
    shape.commit()
    doc.save(pdf)
    doc.close()
    doc = fitz.open(pdf)
    return doc


def _cornell_rulings():
    return [
        ("rect", (52, 70, 525, 703)),
        ("line", ((200, 70), (200, 703))),
        ("line", ((52, 300), (525, 300))),
        ("line", ((52, 500), (525, 500))),
    ]


def _prose_texts():
    sents = [
        "This is a full sentence about physics concepts studied today.",
        "Recall, chemistry is the study of the composition of matter.",
        "Physics can be challenging to learn and to teach well.",
    ]
    texts = []
    y = 120.0
    for i in range(12):
        texts.append((80.0 if i % 2 == 0 else 230.0, y, sents[i % 3]))
        y += 45.0
    return texts


def _stub_texts():
    words = ["alpha", "beta", "gamma", "delta", "eps", "zeta"]
    texts = []
    y = 120.0
    for i in range(12):
        texts.append((80.0 if i % 2 == 0 else 230.0, y, words[i % len(words)]))
        y += 45.0
    return texts


def test_single_row_lattice_kept(tmp_path) -> None:
    rulings = [("rect", (100, 100, 400, 150))]
    rulings += [("line", ((200, 100), (200, 150))), ("line", ((300, 100), (300, 150)))]
    texts = [(110.0, 130.0, "h0"), (210.0, 130.0, "h1"), (310.0, 130.0, "h2")]
    doc = _page_with_grid(tmp_path, "row1.pdf", rulings, texts)
    try:
        regs = tables_mod.find_table_regions(doc[0])
    finally:
        doc.close()
    assert len(regs) == 1
    assert regs[0]["rows"] == 1 and regs[0]["cols"] == 3


def test_cornell_prose_frame_vetoed(tmp_path) -> None:
    doc = _page_with_grid(tmp_path, "cornell.pdf", _cornell_rulings(), _prose_texts())
    try:
        regs = tables_mod.find_table_regions(doc[0])
    finally:
        doc.close()
    assert regs == []


def test_frame_scale_stubs_kept(tmp_path) -> None:
    # Deep frame-scale lattice full of stubs: a real full-page data
    # table (A2 p8/p18 shape) must survive.
    rulings = _deep_rulings()
    words = ["alpha", "beta", "gamma", "delta"]
    texts = []
    y = 100.0
    for i in range(16):
        texts.append((80.0 if i % 2 == 0 else 320.0, y, words[i % len(words)]))
        y += 38.0
    doc = _page_with_grid(tmp_path, "frame.pdf", rulings, texts)
    try:
        regs = tables_mod.find_table_regions(doc[0])
    finally:
        doc.close()
    assert len(regs) == 1
    assert regs[0]["rows"] > 3


def _deep_rulings():
    rulings = [("rect", (52, 70, 525, 703))]
    rulings.append(("line", ((290, 70), (290, 703))))
    for i in range(1, 8):
        y = 70 + i * (633 / 8)
        rulings.append(("line", ((52, y), (525, y))))
    return rulings


def test_shallow_frame_with_stubs_vetoed(tmp_path) -> None:
    # 04d case: the Cornell ruling full of equation stubs is still a
    # layout frame (shallow lattice), not a data table.
    doc = _page_with_grid(tmp_path, "shallow.pdf", _cornell_rulings(), _stub_texts())
    try:
        regs = tables_mod.find_table_regions(doc[0])
    finally:
        doc.close()
    assert regs == []


def test_hugs_all_edges() -> None:
    assert tables_mod.hugs_all_edges((2.0, 2.0, 610.0, 790.0), 612.0, 792.0)
    assert not tables_mod.hugs_all_edges((52.0, 70.0, 525.0, 703.0), 595.0, 842.0)
    assert not tables_mod.hugs_all_edges((100.0, 100.0, 300.0, 200.0), 612.0, 792.0)
