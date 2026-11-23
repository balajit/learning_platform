"""Prose+math fixtures: prose carries the explanation, equations carry steps.

Fixtures in fixtures/pdfs (vendored single pages, see README).
No test in this file may reach outside the repo.
"""
import json
from pathlib import Path

import fitz

from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document import segment as segment_mod

FIX = Path(__file__).parent / "fixtures" / "pdfs"


def _run(name):
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / name))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        return emit_nodes(lay, math_tree=False)
    finally:
        doc.close()


def _by_kind(nodes, kind):
    return [n for n in nodes if n.get("content", {}).get("type") == kind]


def test_worked_problem_prose_explains_each_step() -> None:
    # 01d p2: F=ma worked problem ("net force", "25 kg"). Prose nodes
    # narrate steps; equation nodes carry the math; no tables.
    nodes = _run("n_worksheet.pdf")
    kinds = {}
    for n in nodes:
        k = n.get("content", {}).get("type")
        kinds[k] = kinds.get(k, 0) + 1
    assert kinds.get("table", 0) == 0
    assert len(_by_kind(nodes, "paragraph")) >= 10
    assert len(_by_kind(nodes, "equation")) >= 5
    t = " ".join(json.dumps(n.get("content", {})) for n in nodes)
    assert "net force" in t and "25 kg" in t


def test_derivation_prose_survives_display_math() -> None:
    # 04d p1: kinematics derivation. Display equations must not swallow
    # the surrounding prose ("Big Ideas", "Kinematics").
    nodes = _run("m_derivation.pdf")
    paras = _by_kind(nodes, "paragraph")
    eqs = _by_kind(nodes, "equation")
    assert len(paras) >= 10 and len(eqs) >= 2
    t = " ".join(json.dumps(n.get("content", {})) for n in nodes)
    assert "Big Ideas" in t and "Kinematics" in t


def test_cornell_prose_has_no_equations_or_tables() -> None:
    # 01a Cornell frame: prose + lists only. Guards against the
    # math track claiming rail/body prose as equations.
    nodes = _run("n_cornell.pdf")
    kinds = {}
    for n in nodes:
        k = n.get("content", {}).get("type")
        kinds[k] = kinds.get(k, 0) + 1
    assert kinds.get("table", 0) == 0
    assert kinds.get("equation", 0) == 0
    assert len(_by_kind(nodes, "paragraph")) >= 5
