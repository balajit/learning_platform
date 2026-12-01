"""Positioned lines ride from emit dicts through to presentation nodes.

The pipeline emits per-line placement (bbox + grid cell + runs) inside
node content; typed validation must preserve it, and the content mapper
must carry it to the UI models. Runs stay the source of truth throughout.
"""

from learning_platform.models.document import DocumentNode
from learning_platform.presentation.mappers.content_mapper import (
    canonical_node_to_content_node,
)


def _node_dict(content):
    return {
        "id": "00000000-0000-0000-0000-000000000001",
        "parent_id": None,
        "children": [],
        "content": content,
        "page": 1,
        "seq": 0,
        "column_no": 0,
        "source": {},
        "bbox": {},
        "style": None,
        "level": 0,
        "metadata": {},
    }


def _line(x=72.0, col=0, row=1, text="left"):
    return {
        "bbox": {"x": x, "y": 101.0, "width": 128.0, "height": 11.0},
        "grid_col": col,
        "grid_row": row,
        "runs": [{"text": text}],
    }


def test_emit_lines_survive_model_validation() -> None:
    node = DocumentNode.model_validate(
        _node_dict(
            {
                "type": "paragraph",
                "text": {"runs": [{"text": "left"}]},
                "lines": [_line(), _line(x=306.0, col=1, text="right")],
            }
        )
    )
    assert [ln.grid_col for ln in node.content.lines] == [0, 1]
    assert node.content.lines[0].bbox.x == 72.0
    assert node.content.text.plain_text == "left"


def test_mapper_carries_paragraph_lines() -> None:
    node = DocumentNode.model_validate(
        _node_dict(
            {
                "type": "paragraph",
                "text": {"runs": [{"text": "left"}]},
                "lines": [_line(), _line(x=306.0, col=1, text="right")],
            }
        )
    )
    out = canonical_node_to_content_node(node)
    assert out is not None and out.type == "paragraph"
    assert [ln.grid_col for ln in out.lines] == [0, 1]
    assert out.lines[1].bbox == {"x": 306.0, "y": 101.0, "width": 128.0, "height": 11.0}
    assert out.lines[0].runs == [{"text": "left"}]
    assert [r.text for r in out.runs] == ["left"]


def test_mapper_carries_heading_and_list_lines() -> None:
    head = DocumentNode.model_validate(
        _node_dict(
            {
                "type": "heading",
                "level": 2,
                "text": {"runs": [{"text": "Title"}]},
                "lines": [_line(text="Title")],
            }
        )
    )
    hout = canonical_node_to_content_node(head)
    assert hout is not None and hout.text == "Title"
    assert len(hout.lines) == 1 and hout.lines[0].grid_row == 1

    lst = DocumentNode.model_validate(
        _node_dict(
            {
                "type": "list",
                "style": "bullet",
                "items": [
                    {
                        "text": {"runs": [{"text": "a"}]},
                        "checked": None,
                        "lines": [_line(text="a")],
                    }
                ],
            }
        )
    )
    lout = canonical_node_to_content_node(lst)
    assert lout is not None and len(lout.items) == 1
    assert len(lout.items[0].lines) == 1


def test_missing_or_malformed_lines_degrade_to_empty() -> None:
    from learning_platform.presentation.mappers.content_mapper import _placed_lines

    bare = DocumentNode.model_validate(
        _node_dict(
            {
                "type": "paragraph",
                "text": {"runs": [{"text": "x"}]},
            }
        )
    )
    bout = canonical_node_to_content_node(bare)
    assert bout is not None and bout.lines == []

    # Junk placement never breaks mapping; runs stay the source of truth.
    assert _placed_lines(["nope", {"bbox": "bad", "runs": "nope"}, None]) == []
    good = _placed_lines(
        [
            {
                "bbox": {"x": 1.0, "y": 2.0, "width": 3.0, "height": 4.0},
                "grid_col": 0,
                "grid_row": 1,
                "runs": [{"text": "x"}],
            }
        ]
    )
    assert len(good) == 1 and good[0].runs == [{"text": "x"}]
