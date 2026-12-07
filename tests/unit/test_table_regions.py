"""Phase-1 lattice detector: single-row kept, prose frames vetoed.

- 1×N lattices are data (quantity rows), never furniture.
- Frame-scale regions full of prose (Cornell ruling, worksheet frames)
  are layout, not tables — excluded by stub fraction, not point sizes.
- Frame-scale regions full of stubs are real full-page tables (A2 p8/p18).
- Page-border boxes hug all four edges and are never data.
"""

import pymupdf as fitz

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


def test_shallow_frame_with_stubs_remains_candidate(tmp_path) -> None:
    # A shallow, full-page candidate remains available for downstream
    # classification instead of being rejected by row count or page span.
    doc = _page_with_grid(tmp_path, "shallow.pdf", _cornell_rulings(), _stub_texts())
    try:
        regs = tables_mod.find_table_regions(doc[0])
    finally:
        doc.close()
    assert len(regs) == 1
    assert regs[0]["confidence"] is not None


def test_hugs_all_edges() -> None:
    assert tables_mod.hugs_all_edges((2.0, 2.0, 610.0, 790.0), 612.0, 792.0)
    assert not tables_mod.hugs_all_edges((52.0, 70.0, 525.0, 703.0), 595.0, 842.0)
    assert not tables_mod.hugs_all_edges((100.0, 100.0, 300.0, 200.0), 612.0, 792.0)


def _fake_region():
    from types import SimpleNamespace

    def row(y0, y1):
        return SimpleNamespace(
            bbox=(0.0, y0, 200.0, y1),
            cells=[(0.0, y0, 100.0, y1), (100.0, y0, 200.0, y1)],
        )

    table = SimpleNamespace(rows=[row(0.0, 20.0), row(20.0, 40.0)])
    return {"bbox": (0.0, 0.0, 200.0, 40.0), "rows": 2, "cols": 2, "table": table}


def _aline(text, x0, y0, x1, y1):
    from learning_platform.pipeline.document.models import Line, Span

    return Line(spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=12.0)], bbox=(x0, y0, x1, y1))


def test_assign_cells_never_merges_across_walls() -> None:
    # A wall-straddling line lands in the cell holding its center
    # (center side always holds >= half the area, so best-overlap
    # cannot elect the far side). 1:1 with visual cells, zero merges.
    lines = [
        _aline("left", 10.0, 2.0, 50.0, 10.0),
        _aline("mid", 85.0, 2.0, 120.0, 10.0),
        _aline("right", 150.0, 22.0, 190.0, 30.0),
        _aline("far", 10.0, 22.0, 50.0, 30.0),
    ]
    grid, _line_grid, done = tables_mod.assign_cells(_fake_region(), lines)
    assert len(done) == 4
    assert grid[0] == ["left", "mid"]
    assert grid[1] == ["far", "right"]


def test_assign_cells_keeps_stacked_baselines_separate() -> None:
    # Two baselines, one tall ruled cell: newline separation, never
    # mashed — ink and order preserved 1:1, no structure invented.
    lines = [
        _aline("upper", 10.0, 2.0, 50.0, 8.0),
        _aline("lower", 10.0, 12.0, 50.0, 18.0),
    ]
    grid, _line_grid, done = tables_mod.assign_cells(_fake_region(), lines)
    assert grid[0][0] == "upper\nlower"
    assert grid[0][1] == ""


def test_provider_prefers_lattice_falls_back_to_drawing(tmp_path) -> None:
    from learning_platform.pipeline.document.detect import (
        DrawingGridProvider,
        FindTablesProvider,
    )

    rulings = [("rect", (100, 100, 400, 150))]
    rulings += [("line", ((200, 100), (200, 150))), ("line", ((300, 100), (300, 150)))]
    doc = _page_with_grid(
        tmp_path,
        "prov.pdf",
        rulings,
        [(110.0, 130.0, "h0"), (210.0, 130.0, "h1"), (310.0, 130.0, "h2")],
    )
    try:
        grids = FindTablesProvider().grids(doc[0])
    finally:
        doc.close()
    assert len(grids) == 1 and grids[0]["rows"] == 1  # lattice, not drawing

    pdf = str(tmp_path / "blank.pdf")
    bdoc = fitz.open()
    bpage = bdoc.new_page(width=612, height=792)
    bshape = bpage.new_shape()
    bshape.draw_rect(fitz.Rect(100, 100, 300, 250))
    bshape.finish(color=(0, 0, 0), width=1, closePath=True)
    bshape.commit()
    bshape = bpage.new_shape()
    bdoc.save(pdf)
    bdoc.close()
    bdoc = fitz.open(pdf)
    try:
        grids = FindTablesProvider().grids(bdoc[0])
    finally:
        bdoc.close()
    assert grids and all(g["rows"] == 0 for g in grids)  # drawing fallback
    assert isinstance(DrawingGridProvider(), object)


def test_table_candidate_observations_preserve_acceptance_evidence(tmp_path) -> None:
    rulings = [("rect", (100, 100, 400, 150))]
    rulings += [("line", ((200, 100), (200, 150))), ("line", ((300, 100), (300, 150)))]
    doc = _page_with_grid(
        tmp_path,
        "observed.pdf",
        rulings,
        [(110.0, 130.0, "h0"), (210.0, 130.0, "h1"), (310.0, 130.0, "h2")],
    )
    try:
        regions, observations = tables_mod.inspect_table_regions(doc[0])
    finally:
        doc.close()
    assert regions and regions[0]["strategy"] == "native-lines-strict"
    accepted = [item for item in observations if item["status"] == "accepted"]
    assert accepted
    assert accepted[0]["strategy"] == "native-lines-strict"
    assert "native-horizontal-lines" in accepted[0]["evidence"]


def test_segment_layout_retains_table_candidate_observations(tmp_path) -> None:
    from learning_platform.pipeline.document.segment import segment_page

    rulings = [("rect", (100, 100, 400, 150))]
    rulings += [("line", ((200, 100), (200, 150))), ("line", ((300, 100), (300, 150)))]
    doc = _page_with_grid(
        tmp_path,
        "layout-observed.pdf",
        rulings,
        [(110.0, 130.0, "h0"), (210.0, 130.0, "h1"), (310.0, 130.0, "h2")],
    )
    try:
        layout = segment_page(doc[0])
    finally:
        doc.close()
    accepted = [item for item in layout.table_candidate_observations if item.status == "accepted"]
    assert accepted
    assert accepted[0].strategy == "native-lines-strict"
    assert accepted[0].geometry_status == "provider"


def test_table_candidate_observations_preserve_ambiguous_frame_reason(tmp_path) -> None:
    doc = _page_with_grid(tmp_path, "rejected-frame.pdf", _cornell_rulings(), _prose_texts())
    try:
        regions, observations = tables_mod.inspect_table_regions(doc[0])
    finally:
        doc.close()
    assert regions == []
    ambiguous = [item for item in observations if item["status"] == "proposed"]
    assert ambiguous
    assert ambiguous[0]["reason"] == "ambiguous-frame-or-table"
    assert "descriptive-cell-content" in ambiguous[0]["evidence"]
    assert ambiguous[0]["geometry_status"] == "provider"


def test_ambiguous_frame_candidate_is_retained_as_diagnostic(tmp_path) -> None:
    doc = _page_with_grid(tmp_path, "ambiguous-frame.pdf", _cornell_rulings(), _prose_texts())
    page = doc[0]
    _, observations = tables_mod.inspect_table_regions(page)
    native_lines = tables_mod._native_lines(page)
    doc.close()
    # The classifier exposes the same evidence without making it a topology
    # region; this is the downstream-resolution contract.
    diagnostic = tables_mod._candidate_diagnostic(
        (52.0, 70.0, 525.0, 703.0),
        3,
        2,
        612.0,
        792.0,
        [text for text, *_ in native_lines],
        ["page-span", "row-count"],
    )
    assert diagnostic["reason"] == "ambiguous-frame-or-table"
    assert diagnostic["confidence"] is not None


def test_alignment_proposal_retains_rows_cells_and_confidence() -> None:
    from types import SimpleNamespace

    page = SimpleNamespace(
        rect=SimpleNamespace(width=400.0, height=400.0),
        find_tables=lambda **_: SimpleNamespace(tables=[]),
        get_text=lambda *_: {"blocks": []},
    )
    lines = [
        ("a", (40.0, 40.0, 100.0, 52.0)),
        ("b", (200.0, 40.0, 260.0, 52.0)),
        ("c", (40.0, 80.0, 100.0, 92.0)),
        ("d", (200.0, 80.0, 260.0, 92.0)),
    ]
    _, observations = tables_mod.inspect_table_regions(
        page,
        native_line_boxes=lines,
    )
    proposal = next(item for item in observations if item["strategy"] == "text-alignment")
    assert proposal["rows"] == 2
    assert proposal["cols"] == 2
    assert proposal["cells"] == [["a"], ["b"], ["c"], ["d"]]
    assert proposal["confidence"] > 0


def test_borderless_alignment_with_independent_evidence_is_accepted() -> None:
    from types import SimpleNamespace

    page = SimpleNamespace(
        rect=SimpleNamespace(width=400.0, height=400.0),
        find_tables=lambda **_: SimpleNamespace(tables=[]),
        get_text=lambda *_: {
            "blocks": [
                {
                    "type": 0,
                    "lines": [
                        {"bbox": (40.0, 40.0, 100.0, 52.0), "spans": [{"text": "a"}]},
                        {"bbox": (200.0, 40.0, 260.0, 52.0), "spans": [{"text": "b"}]},
                        {"bbox": (40.0, 80.0, 100.0, 92.0), "spans": [{"text": "c"}]},
                        {"bbox": (200.0, 80.0, 260.0, 92.0), "spans": [{"text": "d"}]},
                    ],
                }
            ],
        },
    )
    regions, observations = tables_mod.inspect_table_regions(page)
    assert len(regions) == 1
    accepted = [item for item in observations if item["status"] == "accepted"]
    assert accepted
    assert accepted[0]["strategy"] == "text-alignment"
    assert accepted[0]["independent_row_evidence"]
    assert accepted[0]["independent_column_evidence"]
    assert "repeated-text-column-centers" in accepted[0]["evidence"]


def test_provider_text_strategy_is_proposal_only() -> None:
    from types import SimpleNamespace

    class FinderPage:
        rect = SimpleNamespace(width=400.0, height=400.0)

        def find_tables(self, **kwargs):
            if kwargs.get("vertical_strategy") == "text":
                table = SimpleNamespace(row_count=2, col_count=2, bbox=(20, 20, 220, 100))
                return SimpleNamespace(tables=[table])
            return SimpleNamespace(tables=[])

        def get_text(self, *_):
            return {"blocks": []}

    regions, observations = tables_mod.inspect_table_regions(FinderPage())
    assert regions == []
    assert any(
        item["strategy"] == "text" and item["status"] == "proposed" for item in observations
    )


def test_table_discovery_budget_is_measured_per_strategy() -> None:
    from types import SimpleNamespace

    calls: list[dict] = []

    class FinderPage:
        number = 0
        rect = SimpleNamespace(width=400.0, height=400.0)

        def find_tables(self, **kwargs):
            calls.append(dict(kwargs))
            return SimpleNamespace(tables=[])

        def get_text(self, *_):
            return {"blocks": []}

    regions, observations = tables_mod.inspect_table_regions(
        FinderPage(),
        owner_identity="budget-document",
    )

    assert regions == []
    assert calls == [
        {
            "horizontal_strategy": "lines_strict",
            "vertical_strategy": "lines_strict",
            "use_layout": False,
        },
        {
            "vertical_strategy": "text",
            "horizontal_strategy": "text",
            "min_words_vertical": 3,
            "min_words_horizontal": 1,
            "use_layout": False,
        },
    ]
    assert observations == []


def test_public_table_helper_delegates_once_to_the_inspection_owner(monkeypatch) -> None:
    from types import SimpleNamespace

    page = SimpleNamespace(
        number=0,
        rect=SimpleNamespace(width=400.0, height=400.0),
        find_tables=lambda **_: SimpleNamespace(tables=[]),
        get_text=lambda *_: {"blocks": []},
    )
    calls = []
    original = tables_mod.inspect_table_regions

    def counted(*args, **kwargs):
        calls.append(kwargs.copy())
        return original(*args, **kwargs)

    monkeypatch.setattr(tables_mod, "inspect_table_regions", counted)
    assert tables_mod.find_table_regions(page) == []
    assert len(calls) == 1


def test_observation_owner_and_strategy_candidate_identity_are_distinct() -> None:
    from types import SimpleNamespace

    from learning_platform.pipeline.document.table_topology import candidate_from_observation

    def page(number: int):
        return SimpleNamespace(
            number=number,
            rect=SimpleNamespace(width=400.0, height=400.0),
            find_tables=lambda **_: (_ for _ in ()).throw(RuntimeError("provider unavailable")),
            get_text=lambda *_: {"blocks": []},
        )

    _, first = tables_mod.inspect_table_regions(page(0), owner_identity="source-a")
    _, second = tables_mod.inspect_table_regions(page(1), owner_identity="source-a")
    assert first and second
    assert {item["observation_owner_id"] for item in first} != {
        item["observation_owner_id"] for item in second
    }

    strict = candidate_from_observation(
        {
            "strategy": "native-lines-strict",
            "status": "accepted",
            "bbox": (10.0, 10.0, 100.0, 100.0),
        }
    )
    text = candidate_from_observation(
        {
            "strategy": "text",
            "status": "proposed",
            "bbox": (10.0, 10.0, 100.0, 100.0),
        }
    )
    assert strict.candidate_id != text.candidate_id


def test_observation_owner_includes_configuration_and_provider_failures_are_counted() -> None:
    from types import SimpleNamespace

    class FinderPage:
        number = 0
        rect = SimpleNamespace(width=400.0, height=400.0)

        def find_tables(self, **_kwargs):
            raise RuntimeError("provider unavailable")

        def get_text(self, *_args):
            return {
                "blocks": [
                    {
                        "type": 0,
                        "lines": [
                            {
                                "bbox": (12.0, 22.0, 20.0, 30.0),
                                "spans": [{"text": "a"}],
                            },
                            {
                                "bbox": (52.0, 22.0, 60.0, 30.0),
                                "spans": [{"text": "b"}],
                            },
                            {
                                "bbox": (12.0, 52.0, 20.0, 60.0),
                                "spans": [{"text": "c"}],
                            },
                            {
                                "bbox": (52.0, 52.0, 60.0, 60.0),
                                "spans": [{"text": "d"}],
                            },
                        ],
                    }
                ]
            }

    _, default_observations = tables_mod.inspect_table_regions(
        FinderPage(),
        owner_identity="source-a",
        configuration_fingerprint="cfg-a",
    )
    _, changed_observations = tables_mod.inspect_table_regions(
        FinderPage(),
        owner_identity="source-a",
        configuration_fingerprint="cfg-b",
    )

    assert default_observations and changed_observations
    assert {item["observation_owner_id"] for item in default_observations} != {
        item["observation_owner_id"] for item in changed_observations
    }
    assert any(
        item["status"] == "error" and item["reason"].startswith("provider-error:")
        for item in default_observations
    )
    assert not any(item["status"] == "accepted" for item in default_observations)


def test_native_candidate_preserves_boundary_evidence_and_source_method() -> None:
    from types import SimpleNamespace

    class CellTable:
        row_count = 2
        col_count = 2
        bbox = (10.0, 20.0, 90.0, 80.0)
        cells = [
            (10.0, 20.0, 50.0, 50.0),
            (50.0, 20.0, 90.0, 50.0),
            (10.0, 50.0, 50.0, 80.0),
            (50.0, 50.0, 90.0, 80.0),
        ]

    class FinderPage:
        number = 0
        rect = SimpleNamespace(width=400.0, height=400.0)

        def find_tables(self, **kwargs):
            if kwargs.get("horizontal_strategy") == "lines_strict":
                return SimpleNamespace(tables=[CellTable()])
            return SimpleNamespace(tables=[])

        def get_text(self, *_args):
            return {
                "blocks": [
                    {
                        "type": 0,
                        "lines": [
                            {"bbox": (12.0, 22.0, 20.0, 30.0), "spans": [{"text": "a"}]},
                            {"bbox": (52.0, 22.0, 60.0, 30.0), "spans": [{"text": "b"}]},
                            {"bbox": (12.0, 52.0, 20.0, 60.0), "spans": [{"text": "c"}]},
                            {"bbox": (52.0, 52.0, 60.0, 60.0), "spans": [{"text": "d"}]},
                        ],
                    }
                ]
            }

    regions, observations = tables_mod.inspect_table_regions(
        FinderPage(),
        owner_identity="source-a",
    )
    candidate = next(item for item in observations if item["status"] == "accepted")
    assert regions[0]["boundary_evidence"]
    assert candidate["boundary_evidence"]
    assert candidate["source_methods"] == ["native-lines-strict"]


def test_cached_table_provider_counts_page_scoped_reuse() -> None:
    from learning_platform.pipeline.document.detect import CachedTableProvider

    provider = CachedTableProvider([{"bbox": (0.0, 0.0, 10.0, 10.0)}])

    assert provider.grids(object()) == [{"bbox": (0.0, 0.0, 10.0, 10.0)}]
    assert provider.grids(object()) == [{"bbox": (0.0, 0.0, 10.0, 10.0)}]
    assert provider.calls == 2
