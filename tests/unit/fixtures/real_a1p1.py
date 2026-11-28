"""a1_p1 fixtures: geometry dumped from A1 page 1 (see
pdfs/scripts/dump_region.py). Four regions evidencing the four
reported viewer failures: prefix header overhang, rule-less unit
stacks, vector-drawn trig radical, picture-cell geometry table.
Measurement only — no verdicts. Separate from real_drawn/ so the
existing self-checks stay untouched.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")

from learning_platform.pipeline.document.models import Line, Span

_HERE = Path(__file__).parent / "real_a1p1"


def _load(name):
    with open(_HERE / (name + ".json")) as f:
        return json.load(f)


def _span(d):
    wb = []
    for w in d.get("words", []) or []:
        try:
            wb.append([str(w[0]), float(w[1]), float(w[2]),
                       float(w[3]), float(w[4])])
        except (TypeError, ValueError, IndexError):
            continue
    try:
        bb = tuple(float(v) for v in d["bbox"])
    except (TypeError, ValueError, KeyError):
        return None
    try:
        return Span(text=str(d.get("text", "")), bbox=bb,
                    font=str(d.get("font", "") or ""),
                    size=float(d.get("size", 0.0) or 0.0),
                    word_boxes=wb)
    except Exception:
        return None


def _line(entry):
    spans = []
    for s in entry.get("spans", []) or []:
        sp = _span(s)
        if sp is not None and (sp.text or "").strip():
            spans.append(sp)
    if not spans:
        return None
    try:
        xs0 = min(s.bbox[0] for s in spans)
        ys0 = min(s.bbox[1] for s in spans)
        xs1 = max(s.bbox[2] for s in spans)
        ys1 = max(s.bbox[3] for s in spans)
    except (TypeError, ValueError, IndexError):
        return None
    return Line(spans=spans, bbox=(xs0, ys0, xs1, ys1))


def lines_of(name):
    d = _load(name)
    out = []
    for ln in d.get("lines", []):
        obj = _line(ln)
        if obj is not None:
            out.append(obj)
    return out


def spans_of(name):
    return [s for ln in lines_of(name) for s in ln.spans]


def h_runs_of(name):
    return [tuple(float(v) for v in r)
            for r in _load(name).get("h_runs", [])]


def strokes_of(name):
    return [tuple(float(v) for v in r)
            for r in _load(name).get("strokes", [])]


def rects_of(name):
    return [tuple(float(v) for v in r)
            for r in _load(name).get("rects", [])]


def images_of(name):
    return [tuple(float(v) for v in r)
            for r in _load(name).get("images", [])]


def source_of(name):
    return _load(name).get("source", {})
