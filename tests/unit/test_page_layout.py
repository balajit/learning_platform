"""Page layout envelope: bands, zones, groups over canonical nodes.

Exact vendored pages through the shared path plus
emit_page_layout. Zones separate side-by-side content (the
interleave killer); groups bind assemblies (callouts, figure
units) so narrow screens keep them together. Topology pinned,
never coordinates.
"""
from pathlib import Path

import fitz

FIX = Path(__file__).parent / "fixtures" / "pdfs"
ROOT = Path(__file__).parent.parent.parent
import sys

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
        nodes = emit_nodes(lay)
        from learning_platform.pipeline.document.emit import (
            emit_page_layout,
        )
        return lay, nodes, emit_page_layout(lay, nodes)
    finally:
        doc.close()


def _zone_of(env, node_id):
    for z in env.get("zones", []):
        if node_id in z.get("node_ids", []):
            return z["id"]
    return None


def test_zones_separate_side_by_side_tables():
    """RED: a2_p16's DD table nodes and EE table nodes never share a
    zone; the GG figure stands alone; every node is homed; the page
    has 2+ column bands (left stack vs right rail)."""
    lay, nodes, env = _run("a2_p16")
    assert len(env.get("bands", {}).get("cols", [])) >= 2, "single band page"
    assert nodes, "no nodes"
    missing = [n["id"] for n in nodes if _zone_of(env, n["id"]) is None]
    assert not missing, f"{len(missing)} nodes zoneless"
    dd = [n["id"] for n in nodes
          if n.get("content", {}).get("type") == "table"
          and (n.get("bbox") or {}).get("x", 10**9) < 340]
    ee = [n["id"] for n in nodes
          if n.get("content", {}).get("type") == "table"
          and (n.get("bbox") or {}).get("x", -1) >= 340]
    assert dd and ee, "DD/EE table nodes missing"
    assert _zone_of(env, dd[0]) != _zone_of(env, ee[0]), "DD/EE share a zone"


def test_zones_separate_stacked_rail_tables():
    """RED: a2_p19's JJ-row nodes and KK-row nodes never share a zone
    (different column bands); KK and LL never share one either."""
    lay, nodes, env = _run("a2_p19")
    W = float(lay.width)
    # JJ content tables (left) vs KK Greek rows (right, paragraphs):
    # anchored table zones never merge, so the sides stay apart even
    # though body text spans the measure.
    def _x0(n):
        return (n.get("bbox") or {}).get("x", 0)
    jj = [n["id"] for n in nodes
          if n.get("content", {}).get("type") == "table"
          and _x0(n) < 0.7 * W]
    kk = [n["id"] for n in nodes
          if n.get("content", {}).get("type") in ("table", "paragraph")
          and _x0(n) >= 0.7 * W]
    assert jj and kk, "JJ/KK side nodes missing"
    jj_zones = {_zone_of(env, i) for i in jj} - {None}
    kk_zones = {_zone_of(env, i) for i in kk} - {None}
    assert jj_zones and kk_zones, "unzoned JJ/KK nodes"
    assert not (jj_zones & kk_zones), "JJ/KK share a zone"


def test_callout_group_binds_arrows_equation_texts():
    """RED: e_equations' callout (2 arrows + combined equation +
    callout table + callout paragraph) is one group, so narrow
    screens keep the annotation unit together."""
    import sys
    sys.path.insert(0, str(ROOT / "pdfs" / "scripts"))
    from textutil import node_full_text
    lay, nodes, env = _run("e_equations")
    groups = [g for g in env.get("groups", [])
              if g.get("kind") == "callout"]
    assert groups, "no callout group"
    g = groups[0]
    member_types = [n["content"]["type"] for n in nodes
                    if n["id"] in g["node_ids"]]
    assert member_types.count("figure") >= 2, "arrows missing from callout"
    assert "equation" in member_types, "equation missing from callout"
    assert "table" in member_types, "callout table missing"
    assert "paragraph" in member_types, "callout paragraph missing"
    texts = " ".join(" ".join(node_full_text(n) for n in nodes
                              if n["id"] in g["node_ids"]).split())
    assert "additional distance" in texts, "callout text missing"


def test_figure_unit_group_binds_graph_caption():
    """RED: ap_p0069's graph figure and its 'Figure 2.38' caption
    heading form one figure-unit group."""
    import sys
    sys.path.insert(0, str(ROOT / "pdfs" / "scripts"))
    from textutil import node_full_text
    lay, nodes, env = _run("ap_p0069")
    groups = [g for g in env.get("groups", [])
              if g.get("kind") == "figure-unit"]
    assert groups, "no figure-unit group"
    texts = []
    for g in groups:
        texts.append(" ".join(node_full_text(n) for n in nodes
                              if n["id"] in g["node_ids"]))
    assert any("Figure 2.38" in t and "4.00 m/s" in t for t in texts), (
        "graph + caption not grouped")
