"""Tests for page-layout extraction (synthetic geometry, no PDF)."""

from __future__ import annotations

from learning_platform.pipeline.pagewise.layout import _detect_columns, layout_page
from learning_platform.pipeline.pagewise.scripts import order_columns


def _text_node(text, box, parent=None, ctype="text_item"):
    return {
        "content": {
            "type": ctype,
            "text": {"runs": [{"text": text}]},
        },
        "page": 1,
        "bbox": {"x": box[0], "y": box[1], "width": box[2] - box[0], "height": box[3] - box[1]},
        "metadata": {"docling_parent_ref": parent} if parent else {},
    }


def _fake_page(drawings=()):
    class FakePage:
        rect = type("R", (), {"width": 612.0, "height": 792.0})()

        def get_drawings(self):
            return list(drawings)

        def get_text(self, _kind):
            return {"blocks": []}

    return FakePage()


def test_detect_columns_two_bands() -> None:
    nodes = [
        _text_node("L1 " * 30, (50, 100, 250, 140)),
        _text_node("L2 " * 30, (50, 150, 250, 190)),
        _text_node("L3 " * 30, (50, 200, 250, 240)),
        _text_node("R1 " * 30, (350, 100, 550, 140)),
        _text_node("R2 " * 30, (350, 150, 550, 190)),
        _text_node("R3 " * 30, (350, 200, 550, 240)),
    ]
    cols = _detect_columns(nodes, 612.0)
    assert len(cols) == 2
    assert cols[0][0] < cols[1][0]


def test_single_column_no_table() -> None:
    nodes = [
        _text_node("Body " * 30, (72, 100, 540, 140)),
        _text_node("More " * 30, (72, 150, 540, 190)),
    ]
    out = layout_page(_fake_page(), nodes)
    assert all(n["content"]["type"] != "table" for n in out)


def test_detect_columns_uses_lists_and_headings() -> None:
    from learning_platform.pipeline.pagewise.layout import _detect_columns

    def list_node(items, box):
        return {
            "content": {
                "type": "list",
                "items": [{"text": {"runs": [{"text": t}]}} for t in items],
            },
            "bbox": {
                "x": box[0],
                "y": box[1],
                "width": box[2] - box[0],
                "height": box[3] - box[1],
            },
        }

    def para(text, box):
        return {
            "content": {"type": "text_item", "text": {"runs": [{"text": text}]}},
            "bbox": {
                "x": box[0],
                "y": box[1],
                "width": box[2] - box[0],
                "height": box[3] - box[1],
            },
        }

    nodes = [
        para("Left body copy. " * 12, (50, 100, 250, 200)),
        para("More left copy here. " * 12, (50, 210, 250, 300)),
        list_node(
            ["Describe the formation of ionic bonds.", "Account for properties."],
            (350, 100, 550, 200),
        ),
        list_node(
            ["Discuss the energy involved here today.", "Name the compounds well."],
            (350, 210, 550, 300),
        ),
    ]
    cols = _detect_columns(nodes, 612.0)
    assert len(cols) == 2


def test_two_column_page_becomes_table() -> None:
    nodes = [
        _text_node("Title here", (50, 50, 550, 80), ctype="heading"),
        _text_node("Left line one. " * 8, (50, 100, 250, 130)),
        _text_node("Left line two. " * 8, (50, 140, 250, 170)),
        _text_node("Left line three. " * 8, (50, 180, 250, 210)),
        _text_node("Left line four. " * 8, (50, 220, 250, 250)),
        _text_node("Right one here. " * 8, (350, 100, 550, 130)),
        _text_node("Right two here. " * 8, (350, 140, 550, 170)),
        _text_node("Right three. " * 8, (350, 180, 550, 210)),
        _text_node("Right four here. " * 8, (350, 220, 550, 250)),
    ]
    out = layout_page(_fake_page(), nodes)
    tables = [n for n in out if n["content"]["type"] == "table"]
    assert len(tables) == 1
    table = tables[0]
    assert table["content"]["column_count"] == 2
    assert table["content"]["metadata"]["role"] == "layout-columns"
    # Heading preserved as a sibling (unit splitting intact).
    assert any(n["content"]["type"] == "heading" for n in out)
    first_row = table["content"]["rows"][0]["cells"]
    left = "".join(r.get("text", "") for r in first_row[0]["content"])
    right = "".join(r.get("text", "") for r in first_row[1]["content"])
    assert "Left line one" in left
    assert "Right one here" in right


def test_ruled_note_box_detected() -> None:
    rule = {
        "rect": type(
            "R",
            (),
            {"x0": 400.0, "y0": 500.0, "x1": 401.0, "y1": 640.0, "width": 1.0, "height": 140.0},
        )(),
        "items": [],
        "fill": None,
        "color": None,
        "width": 1.0,
    }
    nodes = [
        _text_node("Body prose. " * 20, (72, 100, 350, 200)),
        _text_node("Figure 8-4", (410, 505, 550, 520)),
        _text_node("These reactions release energy. " * 4, (410, 525, 550, 600)),
    ]
    out = layout_page(_fake_page(drawings=[rule]), nodes)
    notes = [n for n in out if n["content"]["type"] == "note"]
    assert len(notes) == 1
    assert "release energy" in notes[0]["content"]["text"]["runs"][0]["text"]
    # Boxed text removed from flow, body kept.
    assert any(
        "Body prose" in n["content"]["text"]["runs"][0]["text"]
        for n in out
        if n["content"]["type"] == "text_item"
    )


def test_order_columns_keeps_reading_order() -> None:
    nodes = [
        _text_node("R1", (300, 100, 500, 120)),
        _text_node("L1", (50, 100, 250, 120)),
        _text_node("R2", (300, 140, 500, 160)),
        _text_node("L2", (50, 140, 250, 160)),
    ]
    out = order_columns(nodes)
    assert [n["content"]["text"]["runs"][0]["text"] for n in out] == ["L1", "L2", "R1", "R2"]


def test_note_rebuilt_from_figure_labels() -> None:
    from learning_platform.pipeline.pagewise.layout import layout_page

    def fig(labels, box):
        return {
            "content": {"type": "figure", "caption_text": ""},
            "page": 1,
            "bbox": {
                "x": box[0],
                "y": box[1],
                "width": box[2] - box[0],
                "height": box[3] - box[1],
            },
            "metadata": {"figure_labels": labels},
        }

    rule = {
        "rect": type(
            "R",
            (),
            {"x0": 400.0, "y0": 500.0, "x1": 401.0, "y1": 640.0, "width": 1.0, "height": 140.0},
        )(),
        "items": [("l", [400.0, 500.0, 401.0, 640.0])],
        "fill": None,
        "color": (0.0, 0.4, 0.7),
        "width": 0.75,
    }

    class FakePage:
        rect = type("R", (), {"width": 612.0, "height": 792.0})()

        def get_drawings(self):
            return [rule]

    nodes = [
        fig(
            ["These chemical reactions that produce ionic compounds also release energy." * 2],
            (350, 500, 550, 640),
        )
    ]
    out = layout_page(FakePage(), nodes)
    notes = [n for n in out if n["content"]["type"] == "note"]
    assert len(notes) == 1
    assert "release energy" in notes[0]["content"]["text"]["runs"][0]["text"]


def test_labels_note_filters_diagram_junk() -> None:
    from learning_platform.pipeline.pagewise.layout import layout_page

    def fig(labels, box):
        return {
            "content": {"type": "figure", "caption_text": ""},
            "page": 1,
            "bbox": {
                "x": box[0],
                "y": box[1],
                "width": box[2] - box[0],
                "height": box[3] - box[1],
            },
            "metadata": {"figure_labels": labels},
        }

    rule = {
        "rect": type(
            "R",
            (),
            {"x0": 400.0, "y0": 500.0, "x1": 401.0, "y1": 640.0, "width": 1.0, "height": 140.0},
        )(),
        "items": [("l", [400.0, 500.0, 401.0, 640.0])],
        "fill": None,
        "color": (0.0, 0.4, 0.7),
        "width": 0.75,
    }

    class FakePage:
        rect = type("R", (), {"width": 612.0, "height": 792.0})()

        def get_drawings(self):
            return [rule]

    junk = ["Math", "Handbook", "(", ")", "+", "-", "2", "3", "phosp"]
    prose = "The ionic compound formed from the calcium ion is common in fertilizers here."
    out = layout_page(FakePage(), [fig(junk + [prose], (350, 500, 550, 640))])
    notes = [n for n in out if n["content"]["type"] == "note"]
    assert len(notes) == 1
    body = notes[0]["content"]["text"]["runs"][0]["text"]
    assert "fertilizers" in body
    assert "phosp" not in body


def test_strip_expands_source_nodes_losslessly() -> None:
    from learning_platform.pipeline.pagewise.layout import _expand_artifact

    body = {
        "id": "n1",
        "parent_id": None,
        "children": [],
        "content": {"type": "text_item", "text": {"runs": [{"text": "hello world"}]}},
        "page": 3,
        "seq": 0,
        "column_no": 0,
        "source": {},
        "bbox": {"x": 50.0, "y": 100.0, "width": 200.0, "height": 12.0},
        "style": None,
        "level": 0,
        "metadata": {},
    }
    table = {
        "id": "t1",
        "content": {"type": "table", "rows": [], "metadata": {"role": "layout-columns"}},
        "page": 3,
        "bbox": {"x": 50.0, "y": 100.0, "width": 400.0, "height": 12.0},
        "metadata": {"role": "layout-columns", "source_nodes": [body]},
    }
    out = _expand_artifact(table)
    assert len(out) == 1
    assert out[0]["content"]["text"]["runs"][0]["text"] == "hello world"
    assert "role" not in out[0].get("metadata", {})


def test_expand_legacy_table_synthesizes_text() -> None:
    from learning_platform.pipeline.pagewise.layout import _expand_artifact

    table = {
        "id": "t9",
        "parent_id": None,
        "children": [],
        "content": {
            "type": "table",
            "rows": [
                {"cells": [{"content": [{"text": "cell one"}]}]},
                {"cells": [{"content": [{"text": "cell two"}]}]},
            ],
            "metadata": {"role": "layout-columns"},
        },
        "page": 4,
        "seq": 0,
        "column_no": 0,
        "source": {},
        "bbox": {"x": 10.0, "y": 20.0, "width": 100.0, "height": 30.0},
        "style": None,
        "level": 0,
        "metadata": {"role": "layout-columns"},
    }
    out = _expand_artifact(table)
    assert len(out) == 2
    assert out[0]["content"]["text"]["runs"][0]["text"] == "cell one"
    assert out[0]["page"] == 4


def test_diagram_label_fragments_excluded_from_notes() -> None:
    from learning_platform.pipeline.pagewise.layout import _is_diagram_label_fragment

    label = _text_node("y or h", (500, 300, 560, 315), parent="#/pictures/0")
    assert _is_diagram_label_fragment(label) is True
    prose = _text_node(
        "A tube shown in Fig 12.6a has an opening at the top and a hole.",
        (72, 280, 400, 320),
        parent="#/pictures/0",
    )
    assert _is_diagram_label_fragment(prose) is False
    body = _text_node("y or h", (500, 300, 560, 315), parent="#/body")
    assert _is_diagram_label_fragment(body) is False


def test_math_dominated_columns_rejected() -> None:
    from learning_platform.pipeline.pagewise.layout import _build_column_table

    def txt(t, x, y):
        return {
            "content": {"type": "text_item", "text": {"runs": [{"text": t}]}},
            "bbox": {"x": x, "y": y, "width": 40, "height": 10},
            "page": 1,
        }

    nodes = [
        txt("slope =", 10, 100),
        txt("Meterstick", 200, 100),
        txt("Axle", 10, 120),
        txt("slope =", 200, 120),
    ]
    out = _build_column_table(nodes, [(0, 100), (150, 300)], 612.0)
    assert out is None


def test_prose_columns_kept() -> None:
    from learning_platform.pipeline.pagewise.layout import _build_column_table

    def txt(t, x, y):
        return {
            "content": {"type": "text_item", "text": {"runs": [{"text": t}]}},
            "bbox": {"x": x, "y": y, "width": 60, "height": 10},
            "page": 1,
        }

    nodes = [
        txt("The students measure tension", 10, 100),
        txt("with a spring scale device", 200, 100),
        txt("and record values in tables", 10, 120),
        txt("then plot the data points", 200, 120),
    ]
    out = _build_column_table(nodes, [(0, 150), (150, 300)], 612.0)
    assert out is not None
    assert out["content"]["type"] == "table"
