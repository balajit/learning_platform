"""Tests for chemistry-aware text polish (synthetic span geometry, no PDF)."""

from __future__ import annotations

from learning_platform.pipeline.pagewise.scripts import (
    demote_figure_labels,
    drop_table_duplicates,
    recover_line_text,
)


def _span(text, size=12.0, y1=100.0, x0=0.0, width=None):
    w = width if width is not None else len(text) * size * 0.55
    return {"text": text, "size": size, "font": "Times", "bbox": [x0, y1 - size, x0 + w, y1]}


def test_recover_superscript() -> None:
    line = {"spans": [_span("1s", 12.0, 100.0, 0.0), _span("2", 8.0, 96.0, 15.0)]}
    assert recover_line_text(line) == "1s²"


def test_recover_subscript_and_charge() -> None:
    line = {"spans": [
        _span("Na", 12.0, 100.0, 0.0),
        _span("+", 8.0, 96.0, 15.0),
        _span(" + ", 12.0, 100.0, 23.0),
        _span("H", 12.0, 100.0, 39.0),
        _span("2", 8.0, 103.0, 46.0),
        _span("O", 12.0, 100.0, 51.0),
    ]}
    assert recover_line_text(line) == "Na⁺ + H₂O"


def test_normal_line_untouched() -> None:
    line = {"spans": [_span("Sodium atom", 12.0, 100.0, 0.0), _span("loses", 12.0, 100.0, 80.0)]}
    assert recover_line_text(line) == "Sodium atom loses"


def test_recover_cluster_scripts_across_nodes() -> None:
    from learning_platform.pipeline.pagewise.scripts import recover_cluster_scripts

    def text_node(text, box):
        return {
            "content": {
                "type": "text_item",
                "text": {"runs": [{"text": text}]},
            },
            "bbox": {
                "x": box[0],
                "y": box[1],
                "width": box[2] - box[0],
                "height": box[3] - box[1],
            },
        }

    n1 = text_node("1s", (183.0, 352.0, 194.0, 362.0))
    n2 = text_node("2", (194.5, 349.0, 199.0, 356.0))

    class FakePage:
        def get_text(self, _kind):
            return {"blocks": [{"lines": [{
                "bbox": [180, 348, 200, 363],
                "spans": [
                    {"text": "1s", "size": 11.0, "font": "F", "bbox": [183, 352, 194, 362]},
                    {"text": "2", "size": 7.0, "font": "F", "bbox": [194.5, 349, 199, 356]},
                ],
            }]}]}

    recover_cluster_scripts(FakePage(), [n1, n2])
    t1 = n1["content"]["text"]["runs"][0]["text"]
    t2 = n2["content"]["text"]["runs"][0]["text"]
    assert t1 + t2 == "1s²"


def test_recover_table_cells_preserves_spacing() -> None:
    from learning_platform.pipeline.pagewise.scripts import _apply_kinds

    # kinds align to non-space chars; original spacing is kept.
    assert _apply_kinds("1s 2 2s 2", [None, None, "super", None, None, "super"]) == "1s ² 2s ²"
    assert _apply_kinds("Na +", [None, None, "super"]) == "Na ⁺"


def test_drop_table_duplicates() -> None:
    def text_node(text):
        return {"content": {"type": "text_item", "text": {"runs": [{"text": text}]}}}

    nodes = [
        text_node("Neon 1s2 2s2 2p6"),
        text_node("Real prose about ions."),
        {"content": {"type": "heading", "text": {"runs": [{"text": "Neon table"}]}}},
    ]
    kept = drop_table_duplicates(nodes, ["Neon 1s2 2s2 2p6 Sodium 1s2 2s2 2p6 3s1"])
    assert len(kept) == 2
    assert kept[1]["content"]["type"] == "heading"


def test_demote_figure_labels() -> None:
    def text_node(text, box):
        return {
            "content": {
                "type": "text_item",
                "text": {"runs": [{"text": text}]},
            },
            "bbox": {
                "x": box[0],
                "y": box[1],
                "width": box[2] - box[0],
                "height": box[3] - box[1],
            },
        }

    fig = {
        "content": {"type": "figure"},
        "bbox": {"x": 0, "y": 0, "width": 200, "height": 200},
        "metadata": {},
    }
    junk = text_node("k J + e mol", (10, 10, 60, 30))
    prose = text_node("Sodium loses an electron to form a cation", (10, 300, 190, 320))
    out = demote_figure_labels([fig, junk, prose])
    assert len(out) == 2  # junk moved onto the figure
    assert fig["metadata"]["figure_labels"] == ["k J + e mol"]


def test_chemistry_boundary_glued_glyphs() -> None:
    from learning_platform.pipeline.pagewise.scripts import recover_line_text

    def sp(t, size, x0, base):
        return {
            "text": t,
            "size": size,
            "font": "F",
            "bbox": [x0, base - size, x0 + len(t) * size * 0.55, base],
        }

    # Glued glyphs (zero gaps, as the PDF typesets them).
    line = {"spans": [
        sp("1s", 11, 0, 100),
        sp("2", 7.7, 12.1, 96),
        sp("2s", 11, 16.5, 100),
        sp("2", 7.7, 28.6, 96),
    ]}
    assert recover_line_text(line) == "1s² 2s²"


def test_safety_check_tolerates_curly_quotes() -> None:
    from learning_platform.pipeline.pagewise.scripts import recover_node_text

    class FakePage:
        def get_text(self, _kind):
            return {"blocks": [{"lines": [{
                "bbox": [0, 90, 200, 103],
                "spans": [
                    {"text": "Let\u2019s examine ", "size": 11.0, "font": "F",
                     "bbox": [0, 90, 80, 103]},
                    {"text": "1s", "size": 11.0, "font": "F", "bbox": [82, 90, 95, 103]},
                    {"text": "2", "size": 7.7, "font": "F", "bbox": [95, 87, 100, 100]},
                ],
            }]}]}

    out = recover_node_text(FakePage(), (0, 85, 200, 105), "Let's examine 1s 2")
    assert out == "Let\u2019s examine 1s²"


def test_order_columns_two_column_page() -> None:
    from learning_platform.pipeline.pagewise.scripts import order_columns

    def text_node(text, box):
        return {
            "content": {"type": "text_item", "text": {"runs": [{"text": text}]}},
            "bbox": {
                "x": box[0],
                "y": box[1],
                "width": box[2] - box[0],
                "height": box[3] - box[1],
            },
        }

    # Zigzag input: right-column top, left-column top, right second, left second.
    nodes = [
        text_node("R1", (300, 100, 500, 120)),
        text_node("L1", (50, 100, 250, 120)),
        text_node("R2", (300, 140, 500, 160)),
        text_node("L2", (50, 140, 250, 160)),
        text_node("Title", (50, 50, 500, 80)),
    ]
    out = order_columns(nodes)
    texts = [
        n["content"]["text"]["runs"][0]["text"] for n in out
    ]
    assert texts == ["Title", "L1", "L2", "R1", "R2"]


def test_demote_picture_children() -> None:
    from learning_platform.pipeline.pagewise.scripts import demote_picture_children

    fig = {
        "content": {"type": "figure"},
        "bbox": {"x": 0, "y": 0, "width": 200, "height": 200},
        "metadata": {},
    }
    nav = {
        "content": {"type": "text_item", "text": {"runs": [{"text": "CONTENTS"}]}},
        "bbox": {"x": 10, "y": 10, "width": 60, "height": 12},
        "metadata": {"docling_parent_ref": "#/pictures/1"},
    }
    prose = {
        "content": {"type": "text_item", "text": {"runs": [{"text": "Real prose."}]}},
        "bbox": {"x": 10, "y": 300, "width": 60, "height": 12},
        "metadata": {"docling_parent_ref": "#/body"},
    }
    out = demote_picture_children([nav, prose, fig])
    assert len(out) == 2
    assert fig["metadata"]["figure_labels"] == ["CONTENTS"]


def test_drop_exact_duplicates() -> None:
    from learning_platform.pipeline.pagewise.scripts import drop_exact_duplicates

    def text_node(text):
        return {"content": {"type": "text_item", "text": {"runs": [{"text": text}]}}}

    nodes = [
        text_node("The overall charge on one formula unit of this compound is zero."),
        text_node("Something else entirely here."),
        text_node("The overall charge on one formula unit of this compound is zero."),
    ]
    assert len(drop_exact_duplicates(nodes)) == 2


def _list_node(items, box=None):
    node = {
        "content": {
            "type": "list",
            "style": "bullet",
            "items": [{"text": {"runs": [{"text": t}]}} for t in items],
        },
        "metadata": {},
    }
    if box is not None:
        x0, y0, x1, y1 = box
        node["bbox"] = {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}
    return node


def test_drop_exact_duplicates_covers_lists_equations_figures() -> None:
    from learning_platform.pipeline.pagewise.scripts import drop_exact_duplicates

    box = (72.0, 38.2, 534.7, 109.8)
    nodes = [
        _list_node(["Flow Rate (m 3 /s) = Area x Velocity.", "o Second item."], box),
        _list_node(["Flow Rate (m 3 /s) = Area x Velocity.", "o Second item."], box),
        {
            "content": {"type": "equation", "latex": "P _ { 1 } + \\rho v _ { 1 }"},
            "bbox": {"x": 1, "y": 2, "width": 3, "height": 4},
            "metadata": {},
        },
        {
            "content": {"type": "equation", "latex": "P _ { 1 } + \\rho v _ { 1 }"},
            "bbox": {"x": 1, "y": 2, "width": 3, "height": 4},
            "metadata": {},
        },
        {
            "content": {"type": "equation", "latex": "E = mc^2"},
            "bbox": {"x": 9, "y": 9, "width": 3, "height": 4},
            "metadata": {},
        },
        {
            "content": {"type": "figure"},
            "bbox": {"x": 70, "y": 260, "width": 470, "height": 285},
            "metadata": {"docling_self_ref": "#/pictures/0"},
        },
        {
            "content": {"type": "figure"},
            "bbox": {"x": 70, "y": 260, "width": 470, "height": 285},
            "metadata": {"docling_self_ref": "#/pictures/0"},
        },
    ]
    out = drop_exact_duplicates(nodes)
    # 2 lists -> 1, 2 identical equations -> 1, distinct equation kept,
    # 2 identical figures -> 1.
    assert len(out) == 4


def test_sanitize_equations_drops_crumbs_and_collapses_fillers() -> None:
    from learning_platform.pipeline.pagewise.scripts import sanitize_equations

    def eq_node(latex):
        return {"content": {"type": "equation", "latex": latex}, "metadata": {}}

    nodes = [
        eq_node("1 1 2 2"),
        eq_node(r"U _ { g } = -G " + r"\cdot \quad " * 6 + r" end"),
        eq_node(r"P _ { 1 } + \rho v _ { 1 } ^ { 2 }"),
        {"content": {"type": "text_item", "text": {"runs": [{"text": "keep"}]}}},
    ]
    out = sanitize_equations(nodes)
    assert len(out) == 3
    assert r"\cdots" in out[0]["content"]["latex"]
    assert r"\cdot \quad" not in out[0]["content"]["latex"]
    assert out[1]["content"]["latex"].startswith("P _ { 1 }")


def test_baseline_aligned_small_digits_become_subscript() -> None:
    # Textbook subscripts are often set small on the baseline ("P1"),
    # not dropped below it.  Digits qualify; small-caps letters do not.
    assert recover_line_text({"spans": [
        _span("Flow Rate (m", 12.0, 100.0, 0.0),
        _span("3", 7.9, 96.0, 79.5),
        _span("/s)", 12.0, 100.0, 84.0),
    ]}) == "Flow Rate (m³/s)"
    assert recover_line_text({"spans": [
        _span("P", 12.0, 100.0, 0.0),
        _span("1", 7.9, 100.0, 8.0),
        _span(" = P", 12.0, 100.0, 14.0),
    ]}) == "P₁ = P"
    # Small-caps word continuation keeps its letters ("M ass", not "Mₐₛₛ").
    assert recover_line_text({"spans": [
        _span("same M", 12.0, 100.0, 0.0),
        _span("ass", 7.9, 100.0, 39.8),
    ]}) == "same Mass"


def test_nospace_match_tolerates_bullets_and_phantom_spaces() -> None:
    from learning_platform.pipeline.pagewise.scripts import _nospace_match

    assert _nospace_match("• Flow Rate (m3/s) = Area", "Flow Rate (m 3 /s) = Area") is True
    assert _nospace_match("• Flow Rate (m3/s) = Area", "Flow Rate (m3/s) = Volume") is False
    assert _nospace_match("", "x") is False
