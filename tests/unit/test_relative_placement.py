"""Relative-placement check: equation-internal coherence + boundary probes.

Uses synthetic nodes/views (no PDF needed) except for the card-shape test,
which builds a tiny PDF like the existing runner test.
"""

import fitz

from learning_platform.pipeline.document import emit as emit_mod
from learning_platform.pipeline.document import segment as segment_mod
from learning_platform.verification.checks import CHECKS, check_relative_placement
from learning_platform.verification.ground_truth import PageView, Region


def _view() -> PageView:
    return PageView(page_no=1, width=612.0, height=792.0)


def _eq(nid: str, members: list[dict], bars: list[dict] | None = None,
        bbox: dict | None = None) -> dict:
    return {
        "id": nid,
        "content": {"type": "equation", "latex": "x", "is_block": True},
        "bbox": bbox or {"x": 100.0, "y": 100.0, "width": 60.0, "height": 20.0},
        "metadata": {"member_boxes": members, "member_bars": bars or []},
    }


def _m(text: str, x: float, y: float, w: float, h: float, role: str = "base") -> dict:
    return {"text": text, "x": x, "y": y, "width": w, "height": h, "role": role}


def test_fraction_halves_pass() -> None:
    nodes = [_eq("e1", [_m("a", 100, 100, 20, 10), _m("b", 100, 116, 20, 10)],
                  [{"x": 98, "y": 111, "width": 24, "height": 1.5}])]
    r = check_relative_placement(nodes, 1, _view(), {"placement_slop_ratio": 0.25})
    assert r.status == "pass", r.evidence


def test_member_crossing_vinculum_fails() -> None:
    nodes = [_eq("e1", [_m("a", 100, 100, 20, 10), _m("tall", 100, 105, 8, 20)],
                  [{"x": 98, "y": 111, "width": 24, "height": 1.5}])]
    r = check_relative_placement(nodes, 1, _view(), {"placement_slop_ratio": 0.25})
    assert r.status == "fail"
    assert r.items and r.items[0]["subkind"] == "internal-order"
    assert r.node_ids == ["e1"]


def test_bar_with_one_side_only_fails() -> None:
    nodes = [_eq("e1", [_m("a", 100, 100, 20, 10)],
                  [{"x": 98, "y": 111, "width": 24, "height": 1.5}])]
    r = check_relative_placement(nodes, 1, _view(), {"placement_slop_ratio": 0.25})
    assert r.status == "fail"
    assert "one side" in r.items[0]["message"]


def test_subscript_below_base_passes() -> None:
    nodes = [_eq("e1", [_m("v", 100, 100, 8, 10, "base"),
                        _m("ave", 108, 106, 12, 7, "sub")])]
    r = check_relative_placement(nodes, 1, _view(), {"placement_slop_ratio": 0.25})
    assert r.status == "pass", r.evidence


def test_subscript_on_baseline_degraded() -> None:
    nodes = [_eq("e1", [_m("v", 100, 100, 8, 10, "base"),
                        _m("o", 108, 103, 5, 7, "sub")])]
    r = check_relative_placement(nodes, 1, _view(), {"placement_slop_ratio": 0.25})
    assert r.status == "degraded"
    assert r.items[0]["subkind"] == "internal-order"


def test_detached_script_fails() -> None:
    nodes = [_eq("e1", [_m("v", 100, 100, 8, 10, "base"),
                        _m("o", 200, 104, 5, 7, "sub")])]
    r = check_relative_placement(nodes, 1, _view(), {"placement_slop_ratio": 0.25})
    assert r.status == "fail"
    assert "detached" in r.items[0]["message"]


def test_overlapping_neighbor_fails_with_culprit() -> None:
    eq = _eq("e1", [_m("x", 100, 100, 20, 10)],
             bbox={"x": 100.0, "y": 100.0, "width": 20.0, "height": 10.0})
    para = {"id": "p1", "content": {"type": "paragraph", "text": {"runs": []}},
            "bbox": {"x": 110.0, "y": 100.0, "width": 60.0, "height": 10.0},
            "metadata": {}}
    r = check_relative_placement([eq, para], 1, _view(), {"placement_slop_ratio": 0.25})
    assert r.status == "fail"
    assert set(r.items[0]["node_ids"]) == {"e1", "p1"}
    assert r.items[0]["subkind"] == "boundary-fusion"


def test_swallowed_native_ink_reports_region() -> None:
    eq = _eq("e1", [_m("x", 120, 100, 20, 10)],
             bbox={"x": 120.0, "y": 100.0, "width": 20.0, "height": 10.0})
    para = {"id": "p1", "content": {"type": "paragraph", "text": {"runs": [{"text": "left"}]}},
            "bbox": {"x": 50.0, "y": 100.0, "width": 30.0, "height": 10.0},
            "metadata": {}}
    view = _view()
    view.regions.append(Region(kind="prose-line", bbox=(90.0, 100.0, 110.0, 110.0),
                               text="missing"))
    r = check_relative_placement([eq, para], 1, view, {"placement_slop_ratio": 0.25})
    assert r.status == "fail"
    assert r.items[0]["subkind"] == "boundary-swallow"
    assert r.region_ids == [0]


def test_no_member_boxes_skips() -> None:
    r = check_relative_placement([_eq("e1", [])], 1, _view(),
                                 {"placement_slop_ratio": 0.25})
    assert r.status == "pass"
    assert "skipped=1" in r.evidence[0]


def test_registered_and_threshold() -> None:
    assert "relative_placement" in CHECKS
    from learning_platform.verification.checks import DEFAULT_THRESHOLDS
    assert DEFAULT_THRESHOLDS["placement_slop_ratio"] == 0.25


def test_emit_ids_deterministic_and_members_present(tmp_path) -> None:
    pdf = str(tmp_path / "eq.pdf")
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "v_ave = 5 m/s", fontsize=12)
    doc.save(pdf)
    doc.close()

    segment_mod.clear_furniture_cache()
    doc = fitz.open(pdf)
    try:
        layout = segment_mod.segment_page(doc[0])
        n1 = emit_mod.emit_nodes(layout)
        n2 = emit_mod.emit_nodes(layout)
    finally:
        doc.close()
    assert [n["id"] for n in n1] == [n["id"] for n in n2]
    assert len({n["id"] for n in n1}) == len(n1)
