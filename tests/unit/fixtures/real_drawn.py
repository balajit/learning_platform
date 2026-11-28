"""Real-data fixtures: geometry dumped from Adhu PDFs (see
pdfs/scripts/dump_region.py). Each entry is raw extracted ink —
spans with native word boxes, vector runs, rects — plus source
provenance. No verdicts live here: tests derive structure with the
same pipeline functions the product uses, so fixtures stay
measurement, never judgment.

Roles are pipeline-neutral ("none"): trigger-relevant assertions use
the synthetic battery where roles are hand-set. Real cells exercise
ink connectivity, gaps, verdict agreement, divider checks, and
ruling geometry.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")

from learning_platform.pipeline.document.models import Line, Span

_HERE = Path(__file__).parent / "real_drawn"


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
    """Usable Line objects for a dumped region, in dump order."""
    d = _load(name)
    out = []
    for ln in d.get("lines", []):
        obj = _line(ln)
        if obj is not None:
            out.append(obj)
    return out


def h_runs_of(name):
    d = _load(name)
    out = []
    for r in d.get("h_runs", []) or []:
        try:
            out.append((float(r[0]), float(r[1]),
                        float(r[2]), float(r[3])))
        except (TypeError, ValueError, IndexError):
            continue
    return out


def rects_of(name):
    d = _load(name)
    out = []
    for r in d.get("rects", []) or []:
        try:
            out.append((float(r[0]), float(r[1]),
                        float(r[2]), float(r[3]), bool(r[4])))
        except (TypeError, ValueError, IndexError):
            continue
    return out


def source_of(name):
    return _load(name).get("source", {})


def self_check():
    import os
    names = sorted(f[:-5] for f in os.listdir(_HERE)
                   if f.endswith(".json"))
    total_lines = sum(len(lines_of(n)) for n in names)
    return {"regions": names, "lines": total_lines}


if __name__ == "__main__":
    import json as _j
    print(_j.dumps(self_check(), indent=1))
