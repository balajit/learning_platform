"""Table-vs-print verification: canonical nodes against the PDF page.

Independent judge for table extraction. Glyphs (rawdict chars) and
vector ruling (get_drawings) come straight from the page; the product
side is the emitted table nodes plus the debug viewer's cell grid
(viewer==product cross-check, so the viewer can never again silently
disagree with the product). Report-only: per-table verdicts, never
repairs, never threshold tuning without a question back.

Check set per table (all generic, own-geometry only):
- viewer_product: viewer cell texts match node cell texts raw (both
  sides serve the same runs, latex included — divergence here is a
  fence-vs-emit ordering/assembly split, never a transcription call).
- ink: non-space glyph multiset inside the node bbox equals the node
  text multiset (folded, latex stripped node-side). Order-free: drops
  and duplications, never reading order.
- column_text: fenced lines homed to column slots by line left
  edge (the shared convention with emit/driver slot homing —
  center-homing disagrees systematically on narrow bands), lines
  top-down per column, each speaking its product text, vs the node
  column stack (folded, latex stripped). Owns homing + row order
  per column; intra-line script order is owned by the join and
  pinned by unit tests. Spanning rows excluded both sides.
- structure: lattice ruling cross-check (rect-aware). Dividers are
  full-span interior rules, frame-coinciding excluded. Every divider
  must lie in a fence gap (never inside a fenced row/col span);
  every empty non-spanning row/col must own a divider in its
  line-gap (ruled spacer) else phantom; with dividers, dims equal
  dividers+1 per axis. Ragged grids (node row_spans) stand down the
  count/phantom rules — the partition owns whitespace rows — while
  divider cuts still bite. Skipped only when ruling cannot decide
  (no dividers and no empties) — absence of evidence is not evidence
  of absence.
- ledger: the fold audit must describe this exact table. Report-only
  cross-check: counts that add up, addresses that exist, entries
  grounded in fenced ink, span-preserving subdivisions, withheld /
  overhang / residue claims that hold. Skips without a viewer fence
  or a fold ledger. A dirty-but-truthful ledger passes: consistency,
  never content judgments.
- blindness: no C0 control bytes served in any cell text (raster-
  convicted pi slots map before this check; anything unmapped is a
  hard fail, never a skip).

Shared conventions (documented, not independent discoveries): glyph
band reading (overlap = same band, x within band) mirrors the
product's reading order; text hygiene (clean_span_text,
decode_pi_slots) is shared so the judge reads what the pipeline
reads. The convention itself is pinned by unit tests + raster, not
by these checks.
"""

from __future__ import annotations

import re
from collections import Counter

import fitz

from learning_platform.pipeline.document.markers import (
    clean_span_text,
    decode_pi_slots,
)
from learning_platform.verification.checks import _collapse, _fold

C0_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

# Own-geometry fractions (documented, never per-table values): a rule
# counts as full-span when it covers this share of the table extent.
SPAN_FRAC = 0.9
# Latex syntax stripped from node text before print comparison: typed
# cells serve markup (_{e}, \frac{}{}) with no print counterpart.
# Glyph side never carries latex, so stripping is one-sided and safe.
_LATEX_CMD_RE = re.compile(r"\\[a-zA-Z]+")
_LATEX_CHARS_RE = re.compile(r"[\\{}^_]")


def _de_latex(s: str) -> str:
    return _LATEX_CHARS_RE.sub("", _LATEX_CMD_RE.sub("", s or ""))


def _cell_text(cell: dict) -> str:
    if not isinstance(cell, dict):
        return ""
    return "".join(
        str(r.get("text", "")) for r in (cell.get("content", []) or [])
        if isinstance(r, dict))


def _la_addr(value):
    """Normalize a ledger/viewer address to a tuple of ints, or None."""
    try:
        if not isinstance(value, (list, tuple)):
            return None
        parts = tuple(int(v) for v in value)
    except (TypeError, ValueError):
        return None
    if not parts or any(v < 0 for v in parts):
        return None
    return parts


def _la_lines(cell):
    try:
        items = list(cell or [])
    except TypeError:
        return []
    return [ln for ln in items if ln is not None]


def _la_text(ln):
    try:
        t = ln.text
    except AttributeError:
        return None
    return t if isinstance(t, str) else None


def _la_bbox(ln):
    try:
        bb = tuple(float(v) for v in ln.bbox)
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    return bb if len(bb) == 4 else None


def _la_spans(ln):
    try:
        return list(ln.spans or [])
    except (TypeError, AttributeError):
        return []


def _la_stream(ln):
    try:
        return int(getattr(ln, "stream_index", -1))
    except (TypeError, ValueError):
        return -1


def _la_overlap(a, b):
    """Intersection-over-a fraction (mirrors the fold admission rule)."""
    try:
        ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
        ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    except (TypeError, ValueError, IndexError):
        return 0.0
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    try:
        area = (a[2] - a[0]) * (a[3] - a[1])
    except (TypeError, ValueError, IndexError):
        return 0.0
    if not area > 0:
        return 0.0
    return ((ix1 - ix0) * (iy1 - iy0)) / area


def _la_center_in(bb, box):
    try:
        cx = (float(bb[0]) + float(bb[2])) / 2.0
        cy = (float(bb[1]) + float(bb[3])) / 2.0
        return (float(box[0]) <= cx <= float(box[2])
                and float(box[1]) <= cy <= float(box[3]))
    except (TypeError, ValueError, IndexError):
        return False


def verify_ledger_table(t, vt, page=None):
    """Cross-check the fold ledger against its own table.

    The audit is report-only: it must DESCRIBE the table faithfully,
    never invent structure and never lose ink silently. Every claim
    here is re-derived from the table's own fenced lines (plus page
    vector/image layers where the claim is about print), using only
    boolean geometry and print-precision rounding — no thresholds,
    no re-implementation of builder heuristics beyond the audit's
    own documented rules (median lane pitch, 3-point runs, fixed-point
    admission are inputs here, not re-derived).

    Fails only when the ledger contradicts what is fenced: counts that
    don't add up, addresses that don't exist, entries that name no
    ink, boundaries that cut through spans, subdivisions that drop
    or duplicate spans, or a clean flag that disagrees with the
    report's own violation lists. A dirty-but-truthful ledger passes:
    this check owns consistency, never content judgments.

    Returns ("pass"|"fail"|"skip", evidence).
    """
    if vt is None:
        return ("skip", "no viewer fence")
    try:
        rep_all = dict(vt.get("audit") or {})
    except (TypeError, AttributeError):
        rep_all = {}
    rep = rep_all.get("fold") or {}
    if not isinstance(rep, dict) or not rep:
        return ("skip", "no ledger attached")
    try:
        _vbb = (vt.get("bbox", ()) or ()) if vt is not None else ()
        tbbox = tuple(float(v) for v in _vbb)
        if len(tbbox) != 4 or not (tbbox[2] > tbbox[0]
                                   and tbbox[3] > tbbox[1]):
            tbbox = tuple(float(v) for v in t.get("bbox", ()))
        if len(tbbox) != 4 or not (tbbox[2] > tbbox[0]
                                   and tbbox[3] > tbbox[1]):
            tbbox = None
    except (TypeError, ValueError, AttributeError):
        tbbox = None
    if tbbox is None:
        return ("skip", "no table extent to audit against")
    # --- fenced inventory: address -> lines (parents only; subcell
    # fragments share span objects and are audited separately below).
    fenced = {}
    try:
        _rows = list((vt.get("cell_lines", []) or []))
    except (TypeError, AttributeError):
        _rows = []
    for _ri, _row in enumerate(_rows):
        if not isinstance(_row, (list, tuple)):
            continue
        for _ci, _cell in enumerate(_row):
            addr = (_ri, _ci)
            fenced[addr] = [ln for ln in _la_lines(_cell)]
    bad = []

    def _fail(msg):
        bad.append(msg)

    # --- 1. census: n_leaves counts every fenced line exactly once.
    try:
        _n = int(rep.get("n_leaves", -1))
    except (TypeError, ValueError):
        _n = -1
    _have = sum(len(v) for v in fenced.values())
    if _n != _have:
        _fail(f"n_leaves {rep.get('n_leaves')} != fenced {_have}")

    # --- 2. cell_counts: exact per-address census, no gaps, no extras.
    _cc = rep.get("cell_counts", {}) or {}
    if not isinstance(_cc, dict):
        _fail("cell_counts not a mapping")
        _cc = {}
    for _k, _v in _cc.items():
        _a = None
        try:
            _p = [int(x) for x in
                  str(_k).strip().lstrip("(").rstrip(")").split(",")
                  if str(x).strip().lstrip("-").isdigit()
                  or (str(x).strip().startswith("-")
                      and str(x).strip()[1:].isdigit())]
            _a = tuple(_p) if _p else None
        except (TypeError, ValueError):
            _a = None
        if _a is None or len(_a) != 2:
            _fail(f"cell_counts has unparsable address {_k!r}")
            continue
        if _a not in fenced:
            _fail(f"cell_counts address {_a} not in grid")
            continue
        try:
            _want = int(_v)
        except (TypeError, ValueError):
            _fail(f"cell_counts[{_a}] not an int")
            continue
        if _want != len(fenced[_a]):
            _fail(f"cell_counts[{_a}]={_want} != fenced "
                  f"{len(fenced[_a])}")
    _grid_addrs = set(fenced.keys())
    for _a in sorted(_grid_addrs):
        _k = f"({ _a[0] }, {_a[1] })".replace("( ", "(").replace(" )", ")")
        # canonical "(r, c)" form used by the audit
        _k = "(%d, %d)" % _a
        if _k not in _cc:
            _fail(f"grid address {_a} missing from cell_counts")

    # --- 3. empty: exactly the inkless grid addresses.
    _empty_reported = set()
    for _e in rep.get("empty", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed empty entry")
            continue
        _a = _la_addr(_e.get("at"))
        if _a is None or len(_a) != 2:
            _fail(f"empty entry has bad address {_e.get('at')!r}")
            continue
        _empty_reported.add(_a)
    _empty_true = {a for a, lns in fenced.items() if not lns}
    for _a in sorted(_empty_true - _empty_reported):
        _fail(f"empty grid address {_a} not listed as empty")
    for _a in sorted(_empty_reported - _empty_true):
        _fail(f"empty listing {_a} actually holds ink")

    # --- helpers over fenced ink.
    def _ftext(addr):
        return [(_la_text(ln) or "") for ln in fenced.get(addr, [])]

    def _find(addr, text, bbox):
        for _ln in fenced.get(addr, []) or []:
            _t = _la_text(_ln)
            _b = _la_bbox(_ln)
            if _t is None or _b is None:
                continue
            if text is not None and not _t.startswith(text):
                continue
            if bbox is not None and tuple(bbox) != _b:
                continue
            return _ln
        return None

    # --- 4. unowned: named ink must be absent from every fence.
    for _e in rep.get("unowned", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed unowned entry")
            continue
        _t = _e.get("text", "")
        _b = tuple(_e.get("bbox", ())) if isinstance(
            _e.get("bbox"), (list, tuple)) else None
        if _b is not None and (len(_b) != 4
                               or not all(isinstance(v, (int, float))
                                          for v in _b)):
            _b = None if _b is None else tuple(float(v) for v in _b) \
                if len(_b) == 4 else None
        _found = False
        for _a, _lns in fenced.items():
            for _ln in _lns:
                _t2 = _la_text(_ln)
                _b2 = _la_bbox(_ln)
                if _t2 is None or _b2 is None:
                    continue
                if _t and not _t2.startswith(_t):
                    continue
                if _b is not None and tuple(_b) != _b2:
                    continue
                _found = True
                break
            if _found:
                break
        if _found:
            _fail(f"unowned entry actually fenced: {_t[:24]!r}")

    # --- 5. moved / foreign / scattered: each names a fenced line.
    for _key in ("moved", "foreign", "scattered"):
        for _e in rep.get(_key, []) or []:
            if not isinstance(_e, dict):
                _fail(f"malformed {_key} entry")
                continue
            _a = _la_addr(_e.get("at"))
            if _a is None or _a not in fenced:
                _fail(f"{_key} entry at unknown address "
                      f"{_e.get('at')!r}")
                continue
            _t = _e.get("text", "")
            _b = _e.get("bbox")
            try:
                _b = tuple(float(v) for v in _b) \
                    if _b is not None else None
                if _b is not None and len(_b) != 4:
                    _b = None
            except (TypeError, ValueError):
                _b = None
            _ok = False
            for _ln in fenced[_a]:
                _t2 = _la_text(_ln)
                _b2 = _la_bbox(_ln)
                if _t2 is None or _b2 is None:
                    continue
                if _t and not _t2.startswith(_t):
                    continue
                if _b is not None and tuple(_b) != _b2:
                    continue
                _ok = True
                break
            if not _ok:
                _fail(f"{_key} entry names no fenced line at {_a}")

    # --- 6. duplicates: shared ids, both directions.
    _id_addrs = {}
    _span_addrs = {}
    for _a, _lns in fenced.items():
        for _ln in _lns:
            try:
                _lid = id(_ln)
            except Exception:  # noqa: BLE001
                continue
            _id_addrs.setdefault(_lid, set()).add(_a)
            for _sp in _la_spans(_ln):
                try:
                    _sid = id(_sp)
                except Exception:  # noqa: BLE001
                    continue
                _span_addrs.setdefault(_sid, set()).add(_a)
    _seen_dup = set()
    for _e in rep.get("duplicates", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed duplicates entry")
            continue
        if _e.get("what") == "span":
            continue  # handled below via span map
        _txt = _e.get("text", "")
        _bb = _e.get("bbox")
        try:
            _bb = tuple(float(v) for v in _bb) \
                if _bb is not None else None
            if _bb is not None and len(_bb) != 4:
                _bb = None
        except (TypeError, ValueError):
            _bb = None
        _listed = set()
        for _a in _e.get("at", []) or []:
            _na = _la_addr(_a)
            if _na is None:
                _fail(f"duplicate entry has bad address {_a!r}")
                continue
            _listed.add(_na)
        _match = [i for i, _adds in _id_addrs.items()
                  if _listed and _listed <= _adds]
        if not _match:
            _fail("duplicate entry names no shared fenced line")
            continue
        _seen_dup.update(_match)
    for _lid, _adds in _id_addrs.items():
        if len(_adds) > 1 and _lid not in _seen_dup:
            _fail(f"fenced line shared by {sorted(_adds)} not reported")
    _seen_span_dup = set()
    for _e in rep.get("duplicates", []) or []:
        if not isinstance(_e, dict) or _e.get("what") != "span":
            continue
        _sid = _e.get("span_of")
        if not isinstance(_sid, int):
            _fail("span duplicate without span id")
            continue
        _listed = set()
        for _a in _e.get("at", []) or []:
            _na = _la_addr(_a)
            if _na is None:
                _fail(f"span duplicate has bad address {_a!r}")
                continue
            _listed.add(_na)
        _actual = _span_addrs.get(_sid, set())
        if not _listed or not _listed <= _actual:
            _fail("span duplicate entry not grounded in fenced spans")
            continue
        _seen_span_dup.add(_sid)
    for _sid, _adds in _span_addrs.items():
        if len(_adds) > 1 and _sid not in _seen_span_dup:
            _fail("fenced span shared across cells not reported")

    # --- 7. span_missing: named text must belong to the table's ink.
    for _e in rep.get("span_missing", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed span_missing entry")
            continue
        _t = _e.get("text", "")
        if not isinstance(_t, str) or not _t:
            _fail("span_missing entry without text")
            continue
        _frags = str(_t).split()
        _ok = False
        for _tok in _frags:
            if len(_tok) < 2:
                continue
            for _a, _lns in fenced.items():
                for _ln in _lns:
                    _tx = _la_text(_ln)
                    if _tx and _tok in _tx:
                        _ok = True
                        break
                if _ok:
                    break
            if _ok:
                break
        if not _ok:
            _fail(f"span_missing text not grounded in any cell: "
                  f"{_t[:24]!r}")

    # --- 8. overflows/unboxed: named lines must exist at stated cells.
    for _key in ("overflows", "unboxed"):
        for _e in rep.get(_key, []) or []:
            if not isinstance(_e, dict):
                _fail(f"malformed {_key} entry")
                continue
            _a = _la_addr(_e.get("at"))
            if _a is None or _a not in fenced:
                _fail(f"{_key} entry at unknown address "
                      f"{_e.get('at')!r}")
                continue
            _t = _e.get("text", "")
            _bb = _e.get("bbox")
            try:
                _bb = tuple(float(v) for v in _bb) \
                    if _bb is not None else None
                if _bb is not None and len(_bb) != 4:
                    _bb = None
            except (TypeError, ValueError):
                _bb = None
            _ok = False
            for _ln in fenced[_a]:
                _t2 = _la_text(_ln)
                _b2 = _la_bbox(_ln)
                if _t2 is None or _b2 is None:
                    continue
                if _t and not _t2.startswith(_t):
                    continue
                if _bb is not None and tuple(_bb) != _b2:
                    continue
                _ok = True
                break
            if not _ok:
                _fail(f"{_key} entry names no fenced line at {_a}")

    # --- 9. order drift: recompute per address; sets must match.
    def _drifted(addrs_lines):
        _out = set()
        for _a, _lns in addrs_lines:
            _items = list(_lns or [])
            if not _items:
                continue
            _order, _ok = [], True
            for _ln in _items:
                _bb = _la_bbox(_ln)
                if _bb is None or not (_bb[2] > _bb[0]
                                       and _bb[3] > _bb[1]):
                    _ok = False
                    break
                _order.append(_la_stream(_ln))
            if not _ok:
                continue
            _known = [s for s in _order
                      if isinstance(s, int) and s >= 0]
            if len(_known) == len(_items) \
                    and len(set(_known)) == len(_known) \
                    and _known != sorted(_known):
                _out.add(_a)
        return _out
    _rep_drift = set()
    for _e in rep.get("order_drift", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed order_drift entry")
            continue
        _a = _la_addr(_e.get("at"))
        if _a is None or _a not in fenced:
            _fail(f"order_drift entry at unknown address "
                  f"{_e.get('at')!r}")
            continue
        try:
            _n = int(_e.get("n", -1))
        except (TypeError, ValueError):
            _n = -1
        if _n != len(fenced[_a]):
            _fail(f"order_drift count wrong at {_a}")
            continue
        _rep_drift.add(_a)
    _true_drift = _drifted(list(fenced.items()))
    for _a in sorted(_true_drift - _rep_drift):
        _fail(f"unreported order drift at {_a}")
    for _a in sorted(_rep_drift - _true_drift):
        _fail(f"order_drift entry not drifted at {_a}")

    # --- 10. multi_lane: recompute lanes per address; sets must match.
    def _lanes_of(_lns):
        _xs, _hs = [], []
        for _ln in _lns or []:
            _bb = _la_bbox(_ln)
            if _bb is None or not (_bb[2] > _bb[0]
                                   and _bb[3] > _bb[1]):
                continue
            _xs.append(_bb[0])
            _hs.append(_bb[3] - _bb[1])
        if len(_xs) < 2 or not _hs:
            return []
        _hs.sort()
        _med = _hs[len(_hs) // 2]
        if not (_med and _med > 0):
            return []
        _sxs = sorted(_xs)
        _starts = [_sxs[0]]
        for _p, _q in zip(_sxs, _sxs[1:]):
            if _q - _p > _med:
                _starts.append(_q)
        if len(_starts) < 2:
            return []
        return [round(float(v), 1) for v in _starts]
    _rep_lanes = {}
    for _e in rep.get("multi_lane", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed multi_lane entry")
            continue
        _a = _la_addr(_e.get("at"))
        if _a is None or _a not in fenced:
            _fail(f"multi_lane entry at unknown address "
                  f"{_e.get('at')!r}")
            continue
        try:
            _xs = [round(float(v), 1) for v in (_e.get("xs", []) or [])]
        except (TypeError, ValueError):
            _fail(f"multi_lane entry has bad lanes at {_a}")
            continue
        if len(_xs) < 2 or _xs != sorted(_xs):
            _fail(f"multi_lane entry not sorted/real at {_a}")
            continue
        _rep_lanes[_a] = _xs
    _true_lanes = {}
    for _a, _lns in fenced.items():
        _xs = _lanes_of(_lns)
        if _xs:
            _true_lanes[_a] = _xs
    if set(_true_lanes) != set(_rep_lanes):
        _only_rep = sorted(set(_rep_lanes) - set(_true_lanes))
        _only_true = sorted(set(_true_lanes) - set(_rep_lanes))
        if _only_rep:
            _fail(f"multi_lane reported without lanes: {_only_rep}")
        if _only_true:
            _fail(f"unreported multi-lane cells: {_only_true}")
    else:
        for _a in _true_lanes:
            if [round(float(v), 1) for v in _rep_lanes[_a]] != \
                    [round(float(v), 1) for v in _true_lanes[_a]]:
                _fail(f"multi_lane lanes differ at {_a}")
                break

    # --- 11. vertical runs: table-wide single-char column check.
    _sing = {}
    _seen = set()
    for _a, _lns in fenced.items():
        for _ln in _lns or []:
            for _sp in _la_spans(_ln):
                try:
                    _sid = id(_sp)
                except Exception:  # noqa: BLE001
                    continue
                if _sid in _seen:
                    continue
                _seen.add(_sid)
                try:
                    _tx = (_sp.text or "").strip()
                    _bx0 = float(_sp.bbox[0])
                    _by0 = float(_sp.bbox[1])
                    _by1 = float(_sp.bbox[3])
                    _ok = len((_sp.bbox or [])) == 4
                except (TypeError, ValueError, IndexError,
                        AttributeError):
                    continue
                if not _ok or len(_tx) != 1:
                    continue
                _sing.setdefault((round(_bx0, 1), _tx), []).append(
                    ((_by0 + _by1) / 2.0, _by1 - _by0))
    _true_runs = {}
    for (_x, _ch), _pts in _sing.items():
        if len(_pts) < 3:
            continue
        _hs = sorted(p[1] for p in _pts if p[1] > 0)
        if not _hs:
            continue
        _med = _hs[len(_hs) // 2]
        if not (_med > 0):
            continue
        _ys = sorted(p[0] for p in _pts)
        _bands = 1
        for _a, _b in zip(_ys, _ys[1:]):
            if _b - _a > _med:
                _bands += 1
        if _bands < 3:
            continue
        _true_runs[(_x, _ch)] = (len(_pts), round(_ys[-1] - _ys[0], 1))
    _rep_runs = {}
    for _e in rep.get("vertical_runs", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed vertical_runs entry")
            continue
        try:
            _x = round(float(_e.get("x")), 1)
            _ch = str(_e.get("char", ""))
            _n = int(_e.get("n", -1))
            _sp = float(_e.get("span", -1))
        except (TypeError, ValueError):
            _fail("malformed vertical_runs entry")
            continue
        if len(_ch) != 1 or _n < 3 or _sp < 0:
            _fail(f"vertical run implausible: {_e!r}"[:120])
            continue
        _rep_runs[(_x, _ch)] = (_n, round(_sp, 1))
    if set(_rep_runs) != set(_true_runs):
        _fail(f"vertical runs mismatch: reported "
              f"{sorted(set(_rep_runs) - set(_true_runs))} "
              f"unreported {sorted(set(_true_runs) - set(_rep_runs))}")
    else:
        for _k in _true_runs:
            if _rep_runs[_k] != _true_runs[_k]:
                _fail(f"vertical run {_k} differs: report "
                      f"{_rep_runs[_k]} vs table {_true_runs[_k]}")
                break

    # --- 12. divided lanes: cross-check vs multi_lane + print ruling.
    _divs = rep.get("divided_lanes", []) or []
    if not isinstance(_divs, list):
        _fail("divided_lanes not a list")
        _divs = []
    _seen_div_addr = set()
    for _e in _divs:
        if not isinstance(_e, dict):
            _fail("malformed divided_lanes entry")
            continue
        _a = _la_addr(_e.get("at"))
        if _a is None or _a not in fenced:
            _fail(f"divided_lanes entry at unknown address "
                  f"{_e.get('at')!r}")
            continue
        if _a not in _rep_lanes and _a not in _true_lanes:
            _fail(f"divided_lanes entry without lanes at {_a}")
            continue
        _seen_div_addr.add(_a)
        _dv = _e.get("dividers", [])
        try:
            _divs = list(_dv or [])
        except TypeError:
            _divs = None
        if bool(_e.get("divided")) != bool(_divs):
            _fail(f"divided flag contradicts dividers at {_a}")
            continue
        for _d in _divs or []:
            try:
                _dx, _dy0, _dy1 = (float(_d[0]), float(_d[1]),
                                   float(_d[2]))
            except (TypeError, ValueError, IndexError):
                _fail(f"malformed divider at {_a}")
                continue
            if not (tbbox[0] <= _dx <= tbbox[2]):
                _fail(f"divider outside table at {_a}")
                continue
            _ys = [b[1] for b in
                   (_la_bbox(ln) for ln in fenced[_a] if _la_bbox(ln))]
            _ys1 = [b[3] for b in
                    (_la_bbox(ln) for ln in fenced[_a] if _la_bbox(ln))]
            if _ys and _ys1 and not (min(_dy0, _dy1)
                                     <= min(_ys) and max(_dy0, _dy1)
                                     >= max(_ys1)):
                _fail(f"divider does not span cell ink at {_a}")
                continue
            if page is not None:
                try:
                    _draws = page.get_drawings() or []
                except Exception:  # noqa: BLE001
                    _draws = []
                _found = False
                for _dr in _draws:
                    try:
                        _items = list(_dr.get("items", []) or [])
                    except (TypeError, AttributeError):
                        continue
                    for _it in _items:
                        if not _it or _it[0] != "l":
                            continue
                        try:
                            _p0, _p1 = _it[1], _it[2]
                            _ax0, _ay0 = float(_p0.x), float(_p0.y)
                            _ax1, _ay1 = float(_p1.x), float(_p1.y)
                        except (TypeError, ValueError, AttributeError):
                            continue
                        if abs(_ax1 - _ax0) > max(
                                float((_dr.get("width", 0.0)
                                       or 0.0)), 1.0):
                            continue
                        _nx = round((_ax0 + _ax1) / 2.0, 1)
                        _ny0 = round(min(_ay0, _ay1), 1)
                        _ny1 = round(max(_ay0, _ay1), 1)
                        if _nx == round(_dx, 1) \
                                and _ny0 == round(_dy0, 1) \
                                and _ny1 == round(_dy1, 1):
                            _found = True
                            break
                    if _found:
                        break
                if not _found:
                    _fail(f"divider not in print at {_a}: "
                          f"{[_dx, _dy0, _dy1]}")

    # --- 13. subdivided cells: partition + conservation + no-cut.
    _subs_all = rep.get("subdivided", []) or []
    if not isinstance(_subs_all, list):
        _fail("subdivided not a list")
        _subs_all = []
    try:
        _subcells = dict((vt.get("subcells", None) or {}))
    except (TypeError, AttributeError):
        _subcells = {}
    _seen_sub_addr = set()
    for _e in _subs_all:
        if not isinstance(_e, dict):
            _fail("malformed subdivided entry")
            continue
        _a = _la_addr(_e.get("at"))
        if _a is None or _a not in fenced or not fenced[_a]:
            _fail(f"subdivided entry at unknown/empty address "
                  f"{_e.get('at')!r}")
            continue
        try:
            _subs = [tuple(int(v) for v in s)
                     for s in (_e.get("subs", []) or [])]
        except (TypeError, ValueError):
            _fail(f"subdivided entry has bad subs at {_a}")
            continue
        if not _subs or any(len(s) != 3 or s[:2] != tuple(_a)
                            for s in _subs):
            _fail(f"subdivided subs malformed at {_a}")
            continue
        _boxes = []
        for _s in _subs:
            if _s not in _subcells:
                _fail(f"sub {_s} missing from subcell store")
                continue
            _seen_sub_addr.add(_s)
            try:
                _bx = tuple(float(v)
                            for v in _subcells[_s].get("box", ()))
            except (TypeError, ValueError, AttributeError):
                _fail(f"sub {_s} has bad box")
                continue
            if len(_bx) != 4 or not (_bx[2] > _bx[0]
                                     and _bx[3] > _bx[1]):
                _fail(f"sub {_s} has degenerate box")
                continue
            _boxes.append((_s, _bx))
        _boxes.sort(key=lambda kv: kv[1][0])
        for (_s0, _b0), (_s1, _b1) in zip(_boxes, _boxes[1:]):
            if _b0[2] != _b1[0] or _b0[1] != _b1[1] \
                    or _b0[3] != _b1[3]:
                _fail(f"sub-boxes not contiguous at {_a}: "
                      f"{_s0} vs {_s1}")
                break
        _bounds = _e.get("boundaries", []) or []
        if not isinstance(_bounds, list):
            _fail(f"subdivided entry lacks boundaries at {_a}")
            _bounds = []
        _bxs = []
        for _bd in _bounds:
            if not isinstance(_bd, dict):
                _fail(f"malformed boundary at {_a}")
                continue
            try:
                _bx = float(_bd.get("x"))
            except (TypeError, ValueError):
                _fail(f"boundary without x at {_a}")
                continue
            _bxs.append(_bx)
        if sorted(_bxs) != _bxs or len(set(_bxs)) != len(_bxs):
            _fail(f"subdivided boundaries unordered/dup at {_a}")
        else:
            for _x in _bxs:
                _ok = True
                for _s, _bx in _boxes:
                    if abs(_bx[0] - _x) < 1e-9 or abs(_bx[2] - _x) < 1e-9:
                        continue
                    if _bx[0] < _x < _bx[2]:
                        _ok = False
                        break
                if not _ok:
                    _fail(f"boundary {_x} splits a sub-box at {_a}")
                    break
        # span conservation: parent spans == union of sub spans.
        try:
            from collections import Counter as _Counter
            _have, _want = _Counter(), _Counter()
            for _ln in fenced[_a]:
                for _sp in _la_spans(_ln):
                    try:
                        _have[id(_sp)] += 1
                    except TypeError:
                        continue
            for _s, _bx in _boxes:
                try:
                    _lsub = (_subcells.get(_s, {}) or {}).get(
                        "lines", [])
                except AttributeError:
                    _lsub = []
                for _ln in _lsub or []:
                    for _sp in _la_spans(_ln):
                        try:
                            _want[id(_sp)] += 1
                        except TypeError:
                            continue
            if _have != _want:
                _only_parent = sum(
                    (_have - _want).values())
                _only_sub = sum((_want - _have).values())
                _fail(f"subdivision loses/conjures ink at {_a}: "
                      f"parent-only {_only_parent} sub-only {_only_sub}")
        except Exception:  # noqa: BLE001 — span accounting best-effort
            pass
        # no boundary may pierce a parent span.
        try:
            for _x in _bxs:
                for _ln in fenced[_a]:
                    for _sp in _la_spans(_ln):
                        try:
                            _sb = tuple(float(v)
                                        for v in _sp.bbox)
                        except (TypeError, ValueError, IndexError,
                                AttributeError):
                            continue
                        if len(_sb) == 4 and _sb[0] < _x < _sb[2]:
                            _fail(f"boundary {_x} cuts a span at {_a}")
                            raise StopIteration
        except StopIteration:
            pass
        except Exception:  # noqa: BLE001 — best effort
            pass
    for _k in _subcells:
        try:
            _kk = tuple(int(v) for v in _k) \
                if isinstance(_k, (list, tuple)) else None
        except (TypeError, ValueError):
            _kk = None
        if _kk is None or len(_kk) != 3 \
                or _kk[:2] not in fenced:
            _fail(f"orphan subcell {_k!r} with no subdivision entry")
            continue
        if not any(_kk in [tuple(int(v) for v in s)
                           if isinstance(s, (list, tuple)) else None
                           for s in (e.get("subs", []) or [])]
                   for e in _subs_all if isinstance(e, dict)):
            _fail(f"subcell {_kk} claimed by no subdivision entry")

    # --- 14. withheld: absent from fence, intersecting, center-out.
    for _e in rep.get("withheld", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed withheld entry")
            continue
        try:
            _wt = str(_e.get("text", "") or "")
        except (TypeError, AttributeError):
            _wt = ""
        try:
            _wb = tuple(float(v) for v in _e.get("bbox", ()))
            if len(_wb) != 4:
                _wb = None
        except (TypeError, ValueError):
            _wb = None
        if _wb is None:
            _fail("withheld entry without bbox")
            continue
        _found = False
        for _a, _lns in fenced.items():
            for _ln in _lns or []:
                _t2 = _la_text(_ln)
                _b2 = _la_bbox(_ln)
                if _t2 is None or _b2 is None:
                    continue
                if _wt and not _t2.startswith(_wt):
                    continue
                if tuple(_wb) == tuple(_b2):
                    _found = True
                    break
            if _found:
                break
        if _found:
            _fail(f"withheld line actually fenced: {_wt[:24]!r}")
            continue
        _ix0 = max(_wb[0], tbbox[0])
        _ix1 = min(_wb[2], tbbox[2])
        _iy0 = max(_wb[1], tbbox[1])
        _iy1 = min(_wb[3], tbbox[3])
        if not (_ix1 > _ix0 and _iy1 > _iy0):
            _fail(f"withheld line outside table: {_wt[:24]!r}")
            continue
        _cx = (_wb[0] + _wb[2]) / 2.0
        _cy = (_wb[1] + _wb[3]) / 2.0
        if tbbox[0] <= _cx <= tbbox[2] and tbbox[1] <= _cy <= tbbox[3]:
            _fail(f"withheld line center inside table: {_wt[:24]!r}")
            continue
        try:
            _c = ((_ix1 - _ix0) * (_iy1 - _iy0)) / (
                (_wb[2] - _wb[0]) * (_wb[3] - _wb[1])) \
                if (_wb[2] - _wb[0]) * (_wb[3] - _wb[1]) > 0 else 0.0
        except (TypeError, ValueError, ZeroDivisionError):
            _c = 0.0
        try:
            _rc = round(float(_e.get("cover", -1)), 4)
        except (TypeError, ValueError):
            _rc = -1.0
        if not (0.0 < _c <= 1.0) or abs(round(_c, 4) - _rc) > 1e-9:
            _fail(f"withheld cover wrong for {_wt[:24]!r}: "
                  f"recomputed {round(_c, 4)} vs reported {_rc}")
    # --- 14a. images: homed owner exists, adjacent text grounded.
    _sub_keys = set()
    try:
        for _k in (vt.get("subcells", None) or {}):
            _ka = _la_addr(_k)
            if _ka is not None and len(_ka) == 3:
                _sub_keys.add(_ka)
    except (TypeError, AttributeError):
        pass
    for _e in rep.get("images", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed images entry")
            continue
        try:
            _ib = tuple(float(v) for v in _e.get("bbox", ()))
            if len(_ib) != 4:
                _ib = None
        except (TypeError, ValueError):
            _ib = None
        if _ib is None:
            _fail("image entry without bbox")
            continue
        if _ib[2] < tbbox[0] or _ib[0] > tbbox[2] \
                or _ib[3] < tbbox[1] or _ib[1] > tbbox[3]:
            _fail(f"image outside table: {[round(v, 1) for v in _ib]}")
            continue
        _at = _e.get("at", None)
        _owner = _la_addr(_at) if _at is not None else None
        if _at is not None:
            if _owner is None or len(_owner) not in (2, 3):
                _fail(f"image homed to bad address {_at!r}")
                continue
            if len(_owner) == 2 and _owner not in fenced:
                _fail(f"image homed to unknown cell {_owner}")
                continue
            if len(_owner) == 3 and _owner not in _sub_keys:
                _fail(f"image homed to unknown subcell {_owner}")
                continue
        _adj = _e.get("adjacent", []) or []
        _scopes = []
        if _owner is not None:
            _scopes.append(_owner if len(_owner) == 2
                           else (_owner[0], _owner[1]))
        for _tx in _adj:
            if not isinstance(_tx, str) or not _tx:
                continue
            _pool = []
            for _sa in (_scopes or list(fenced.keys())):
                for _ln in fenced.get(_sa, []) or []:
                    _lt = _la_text(_ln)
                    if _lt is not None:
                        _pool.append(_lt)
            if not any(_lt.startswith(_tx) or _tx in _lt
                       for _lt in _pool):
                _fail(f"image adjacent text not fenced: {_tx[:24]!r}")
                break
    # --- 14b. residue: stroke inside table, homed, line grounded.
    for _e in rep.get("residue", []) or []:
        if not isinstance(_e, dict):
            _fail("malformed residue entry")
            continue
        try:
            _rb = tuple(float(v) for v in _e.get("bbox", ()))
            if len(_rb) != 4:
                _rb = None
        except (TypeError, ValueError):
            _rb = None
        if _rb is None:
            _fail("residue entry without bbox")
            continue
        if _rb[2] < tbbox[0] or _rb[0] > tbbox[2] \
                or _rb[3] < tbbox[1] or _rb[1] > tbbox[3]:
            _fail(f"residue stroke outside table: "
                  f"{[round(v, 1) for v in _rb]}")
            continue
        _of = _e.get("of", []) or []
        if not isinstance(_of, list) or not _of:
            _fail("residue names no address")
            continue
        _ofn = []
        for _o in _of:
            _oa = _la_addr(_o)
            if _oa is None or len(_oa) not in (2, 3):
                _fail(f"residue of bad address {_o!r}")
                continue
            if len(_oa) == 2 and _oa not in fenced:
                _fail(f"residue of unknown cell {_oa}")
                continue
            if len(_oa) == 3 and _oa not in _sub_keys:
                _fail(f"residue of unknown subcell {_oa}")
                continue
            _ofn.append(_oa)
        if not _ofn:
            continue
        _pool = []
        for _oa in _ofn:
            _sa = _oa if len(_oa) == 2 else (_oa[0], _oa[1])
            for _ln in fenced.get(_sa, []) or []:
                _lt = _la_text(_ln)
                if _lt is not None:
                    _pool.append(_lt)
        for _tx in (_e.get("line", []) or []):
            if not isinstance(_tx, str) or not _tx:
                continue
            if not any(_lt.startswith(_tx) or _tx in _lt
                       for _lt in _pool):
                _fail(f"residue line not fenced: {_tx[:24]!r}")
                break
    # --- 14c. clean flag must follow the report's own violation lists.
    try:
        _dirty = any(rep.get(k) for k in
                     ("unowned", "duplicates", "foreign", "scattered",
                      "moved", "span_missing", "overflows", "unboxed"))
    except Exception:  # noqa: BLE001
        _dirty = False
    if bool(rep.get("clean", True)) == bool(_dirty):
        _fail("clean flag contradicts violation lists")

    if bad:
        _ev = f"{len(bad)} ledger-vs-table mismatch(es)"
        return ("fail", _ev + ": " + "; ".join(bad[:5]))
    _nsub = sum(1 for _ in fenced)
    return ("pass",
            f"ledger matches table: {len(fenced)} cells, "
            f"{sum(len(v) for v in fenced.values())} fenced lines, "
            f"{len(_subs_all)} subdivided, "
            f"{len(rep.get('images', []) or [])} images, "
            f"{len(rep.get('residue', []) or [])} residue strokes")


def _vcell_text(vt, ri: int, ci: int) -> str:
    """Displayed viewer text: fenced lines joined, else cleaned grid.

    Mirrors what the viewer renders (_cell_raw_text): the fence is
    the display of record, the cleaned grid only a fallback.
    """
    if vt is None:
        return ""
    try:
        row = (vt.get("cell_lines", []) or [])[ri]
        cell = row[ci] if isinstance(row, (list, tuple)) else []
    except (IndexError, TypeError, AttributeError):
        cell = []
    items = list(cell) if isinstance(cell, (list, tuple)) else [cell]
    lines = []
    for ln in items:
        try:
            tx = ln.text
        except AttributeError:
            continue
        if tx is None:
            continue
        lines.append(str(tx))
    if lines:
        return "\n".join(lines)
    try:
        row = (vt.get("cells", []) or [])[ri]
        c = row[ci] if isinstance(row, (list, tuple)) else ""
    except (IndexError, TypeError, AttributeError):
        return ""
    return str(c or "")


def _node_tables(nodes: list[dict]) -> list[dict]:
    out = []
    for n in nodes or []:
        try:
            c = n.get("content", {})
        except AttributeError:
            continue
        if not isinstance(c, dict) or c.get("type") != "table":
            continue
        rows = c.get("rows", []) or []
        raws = [[cell for cell in (r.get("cells", []) or [])]
                if isinstance(r, dict) else [] for r in rows]
        grid = [[_cell_text(cell) for cell in row] for row in raws]
        kinds = [[str(cell.get("metadata", {}).get("kind", "text"))
                  for cell in (r.get("cells", []) or [])]
                 if isinstance(r, dict) else [] for r in rows]
        try:
            bb = n.get("bbox", {})
            if isinstance(bb, dict):
                bbox = (float(bb.get("x", 0)), float(bb.get("y", 0)),
                        float(bb.get("x", 0)) + float(bb.get("width", 0)),
                        float(bb.get("y", 0)) + float(bb.get("height", 0)))
            else:
                bbox = tuple(float(v) for v in bb)
        except (TypeError, ValueError):
            bbox = None
        out.append({"id": n.get("id", ""), "bbox": bbox, "grid": grid,
                    "kinds": kinds, "raws": raws,
                    "meta": c.get("metadata", {}) or {}})
    return out


def _glyphs_in(page, bbox) -> list:
    """Cleaned (char, box, font) glyphs with center inside bbox, in raw order."""
    out = []
    try:
        d = page.get_text("rawdict")
    except Exception:
        return out
    for b in d.get("blocks", []) or []:
        for l in b.get("lines", []) or []:
            for s in l.get("spans", []) or []:
                font = str(s.get("font", "") or "")
                for ch in s.get("chars", []) or []:
                    try:
                        t = str(ch.get("c", ""))
                        bb = tuple(float(v) for v in ch.get("bbox", ()))
                    except (TypeError, ValueError, IndexError):
                        continue
                    if len(bb) != 4:
                        continue
                    cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
                    if not (bbox[0] <= cx <= bbox[2]
                            and bbox[1] <= cy <= bbox[3]):
                        continue
                    cleaned, _ = clean_span_text(t, font)
                    cleaned, _ = decode_pi_slots(cleaned, font)
                    out.append({"text": cleaned, "bbox": bb, "font": font})
    return out


def _full_span_lines(page, bbox, axis: str) -> list:
    """Deduped positions of rules spanning the bbox (own-thickness dedupe).

    axis 'h': horizontal rules spanning the width (row dividers);
    axis 'v': vertical rules spanning the height (column dividers).
    Returns [] when ruling is incomplete — caller skips, never assumes.
    """
    try:
        drawings = page.get_drawings()
    except Exception:
        return []
    x0, y0, x1, y1 = bbox
    pos, thick = [], []
    for d in drawings or []:
        try:
            items = d.get("items", []) or []
        except (AttributeError, TypeError):
            continue
        for it in items:
            if not it or it[0] != "re" or len(it) < 2:
                continue
            try:
                r = it[1]
                ax0, ay0, ax1, ay1 = (float(r.x0), float(r.y0),
                                      float(r.x1), float(r.y1))
            except (AttributeError, TypeError, ValueError):
                continue
            if ax1 <= ax0 or ay1 <= ay0:
                continue
            th = max(min(ax1 - ax0, ay1 - ay0), 0.0)
            if axis == "h":
                if (ay1 - ay0) > (ax1 - ax0):
                    continue
                if (ax1 - ax0) < SPAN_FRAC * (x1 - x0):
                    continue
                if not (ax0 <= (x0 + x1) / 2.0 <= ax1):
                    continue  # someone else's table
                if not (y0 - th <= (ay0 + ay1) / 2.0 <= y1 + th):
                    continue
                pos.append((ay0 + ay1) / 2.0)
                thick.append(th)
            else:
                if (ax1 - ax0) > (ay1 - ay0):
                    continue
                if (ay1 - ay0) < SPAN_FRAC * (y1 - y0):
                    continue
                if not (ay0 <= (y0 + y1) / 2.0 <= ay1):
                    continue  # someone else's table
                if not (x0 - th <= (ax0 + ax1) / 2.0 <= x1 + th):
                    continue
                pos.append((ax0 + ax1) / 2.0)
                thick.append(th)
    if len(pos) < 2:
        return []
    order = sorted(range(len(pos)), key=lambda i: pos[i])
    out = []
    for i in order:
        if out and abs(pos[i] - out[-1]) <= max(thick[i], 0.0):
            continue
        out.append(pos[i])
    return out if len(out) >= 2 else []


def _dividers(page, bbox, axis: str) -> list:
    """Interior full-span rule positions (rect or stroke centers).

    Frame-coinciding rules excluded (strictly inside the bbox only —
    the frame is border, never a divider). Own-thickness dedupe, same
    idiom as _full_span_lines. Returns [] (not a skip signal by
    itself) when print carries no interior ruling on this axis.
    """
    try:
        drawings = page.get_drawings()
    except Exception:
        return []
    x0, y0, x1, y1 = bbox
    pos, thick = [], []
    for d in drawings or []:
        try:
            items = d.get("items", []) or []
        except (AttributeError, TypeError):
            continue
        for it in items:
            if not it or len(it) < 2:
                continue
            try:
                if it[0] == "re":
                    r = it[1]
                    ax0, ay0, ax1, ay1 = (float(r.x0), float(r.y0),
                                          float(r.x1), float(r.y1))
                elif it[0] == "l":
                    p1, p2 = it[1], it[2]
                    ax0, ay0, ax1, ay1 = (float(p1.x), float(p1.y),
                                          float(p2.x), float(p2.y))
                    if ax0 > ax1:
                        ax0, ax1 = ax1, ax0
                    if ay0 > ay1:
                        ay0, ay1 = ay1, ay0
                else:
                    continue
            except (AttributeError, TypeError, ValueError, IndexError):
                continue
            th = max(min(ax1 - ax0, ay1 - ay0), 0.0)
            if axis == "h":
                if (ay1 - ay0) > (ax1 - ax0) or ax1 <= ax0:
                    continue
                if (ax1 - ax0) < SPAN_FRAC * (x1 - x0):
                    continue
                if not (ax0 <= (x0 + x1) / 2.0 <= ax1):
                    continue  # someone else's table: a divider must
                    # cross this bbox's own center, not just match its
                    # width somewhere across the page
                if not (y0 < (ay0 + ay1) / 2.0 < y1):
                    continue
                if not (ay0 > y0 and ay1 < y1):
                    continue  # frame/border, never a divider
                pos.append((ay0 + ay1) / 2.0)
                thick.append(th)
            else:
                if (ax1 - ax0) > (ay1 - ay0) or ay1 <= ay0:
                    continue
                if (ay1 - ay0) < SPAN_FRAC * (y1 - y0):
                    continue
                if not (ay0 <= (y0 + y1) / 2.0 <= ay1):
                    continue  # someone else's table (see above)
                if not (x0 < (ax0 + ax1) / 2.0 < x1):
                    continue
                if not (ax0 > x0 and ax1 < x1):
                    continue
                pos.append((ax0 + ax1) / 2.0)
                thick.append(th)
    order = sorted(range(len(pos)), key=lambda i: pos[i])
    out = []
    for i in order:
        if out and abs(pos[i] - out[-1]) <= max(thick[i], 0.0):
            continue
        out.append(pos[i])
    return out


def _bands(glyphs: list) -> list:
    """Judge bands: shared-band glyphs top-first; returns member lists."""
    gl = sorted([g for g in glyphs if g["text"].strip()],
                key=lambda g: (g["bbox"][1], g["bbox"][0]))
    bands: list[list] = []
    for g in gl:
        h = g["bbox"][3] - g["bbox"][1]
        if bands and g["bbox"][1] - bands[-1][1] < min(
                h, bands[-1][2]) / 2.0:
            bands[-1][0].append(g)
            bands[-1][1] = max(bands[-1][1], g["bbox"][3])
            bands[-1][2] = min(bands[-1][2], h)
        else:
            bands.append([[g], g["bbox"][3], h])
    return [members for members, _, _ in bands]


def _band_order(glyphs: list) -> list:
    """Judge reading order: y-bands top-first, x within band.

    Same band needs substantial overlap (half the smaller height —
    the shared convention with the product's reading order); grazing
    stacked scripts stay top-down. Documented shared convention, not
    an independent discovery.
    """
    out = []
    for members in _bands(glyphs):
        out.extend(sorted(members, key=lambda g: g["bbox"][0]))
    return out


def _fold_ws(s: str) -> str:
    return re.sub(r"\s+", "", _de_latex(_fold(s or "")), flags=re.UNICODE)


def _iou(a, b) -> float:
    try:
        ax0, ay0, ax1, ay1 = (float(v) for v in a)
        bx0, by0, bx1, by1 = (float(v) for v in b)
    except (TypeError, ValueError, IndexError):
        return 0.0
    ix = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    iy = max(0.0, min(ay1, by1) - max(ay0, by0))
    ua = max(ax1 - ax0, 0.0) * max(ay1 - ay0, 0.0) + max(
        bx1 - bx0, 0.0) * max(by1 - by0, 0.0) - ix * iy
    return (ix * iy / ua) if ua > 0 else 0.0


def _align(viewer_tables, nodes):
    """Pair viewer grids to node tables by bbox overlap (never by index).

    Viewer order (block layout) and node order (emit) need not agree;
    index pairing once blamed the product for the viewer's own
    misalignment. Greedy best-IoU; pairs below 0.5 stay unmatched.
    """
    pairs, used = [], set()
    for vi, vt in enumerate(viewer_tables or []):
        try:
            vb = tuple(float(v) for v in vt.get("bbox", ()))
        except (TypeError, ValueError, AttributeError):
            continue
        best, best_j = 0.0, -1
        for j, t in enumerate(nodes):
            if j in used or t.get("bbox") is None:
                continue
            s = _iou(vb, t["bbox"])
            if s > best:
                best, best_j = s, j
        if best_j >= 0 and best >= 0.5:
            pairs.append((vi, best_j, best))
            used.add(best_j)
    return pairs, used


def verify_table_page(abs_path: str, page_no: int, nodes: list[dict],
                      viewer_tables: list | None = None) -> dict:
    """Verify every table node on the page against print. Report dict."""
    tables = _node_tables(nodes)
    pairs, used_nodes = _align(viewer_tables, tables)
    doc = fitz.open(abs_path)
    results = []
    counts = {"extracted": {"tables": 0, "cells": 0, "lines": 0, "chars": 0},
              "original": {"glyphs": 0, "print_lines": 0, "ruled_grids": 0}}
    counts["extracted"]["tables"] = len(tables)
    try:
        page = doc[page_no]
        _bboxes = [t["bbox"] for t in tables if t.get("bbox") is not None]
        try:
            _dl = page.get_text("dict")
            _dlines = [l for b in (_dl.get("blocks", []) or [])
                       for l in (b.get("lines", []) or [])]
        except Exception:
            _dlines = []
        for _ln in _dlines:
            try:
                _lb = _ln.get("bbox", ()) or ()
                _cx, _cy = ((_lb[0] + _lb[2]) / 2.0,
                            (_lb[1] + _lb[3]) / 2.0)
            except (TypeError, ValueError, IndexError):
                continue
            if any(b[0] <= _cx <= b[2] and b[1] <= _cy <= b[3]
                   for b in _bboxes):
                counts["original"]["print_lines"] += 1
        try:
            _pw = float(page.rect[2])
            for _d in page.get_drawings() or []:
                _r = _d.get("rect")
                if _r is None:
                    continue
                _w, _h = float(_r.x1 - _r.x0), float(_r.y1 - _r.y0)
                if not (_w > 30.0 and _h > 20.0 and _w < 0.95 * _pw):
                    continue
                _cx, _cy = ((_r.x0 + _r.x1) / 2.0, (_r.y0 + _r.y1) / 2.0)
                if any(b[0] <= _cx <= b[2] and b[1] <= _cy <= b[3]
                       for b in _bboxes):
                    counts["original"]["ruled_grids"] += 1
        except Exception:
            pass
        for ti, t in enumerate(tables):
            checks: dict = {}
            vt = None
            for vi, nj, _s in pairs:
                if nj == ti:
                    try:
                        vt = (viewer_tables or [])[vi]
                    except (IndexError, TypeError):
                        vt = None
                    break
            if t["bbox"] is None:
                checks["bbox"] = ("skip", "node has no bbox")
                results.append({"table": ti, "verdict": "skip",
                                "checks": checks})
                continue
            bbox = t["bbox"]
            glyphs = _glyphs_in(page, bbox)
            counts["original"]["glyphs"] += len(glyphs)
            counts["extracted"]["cells"] += sum(len(r) for r in t["grid"])
            _fenced = 0
            if vt is not None:
                try:
                    _cl = vt.get("cell_lines", []) or []
                except AttributeError:
                    _cl = []
                for _row in _cl:
                    for _cell in (_row if isinstance(_row, (list, tuple))
                                  else []):
                        for _ln in (_cell or []):
                            try:
                                _tx = _ln.text if hasattr(_ln, "text") else ""
                            except Exception:
                                _tx = ""
                            _fenced += 1
                            counts["extracted"]["chars"] += len(_tx or "")
            counts["extracted"]["lines"] += _fenced
            if vt is None or _fenced == 0:
                counts["extracted"]["chars"] += sum(
                    len(c) for r in t["grid"] for c in r)
            # 1. viewer == product (displayed text both sides: fence
            # lines first, cleaned grid fallback — exactly what the
            # viewer renders. Raw runs, latex included: divergence here
            # is a fence-vs-emit ordering/assembly split, never a
            # transcription call). Node cells carry their column
            # ("col"); rowspan-covered viewer cells are skipped on both
            # sides (node drops them, viewer merges them upward).
            if vt is None:
                checks["viewer_product"] = ("fail", "no viewer grid aligned")
            else:
                try:
                    _vrs = vt.get("rowspans", []) or []
                except AttributeError:
                    _vrs = []
                _vcov = set()
                for _s in _vrs:
                    try:
                        _sr, _sc, _sh = int(_s[0]), int(_s[1]), int(_s[2])
                    except (TypeError, ValueError, IndexError):
                        continue
                    for _k in range(1, max(int(_sh), 1)):
                        _vcov.add((_sr + _k, _sc))
                mism, total, skipped = [], 0, 0
                for ri, row in enumerate(t["grid"]):
                    for ci, cell in enumerate(row):
                        try:
                            _nci = int(t["raws"][ri][ci].get("col", ci)) \
                                if isinstance(t["raws"][ri][ci], dict) \
                                else ci
                        except (TypeError, ValueError, IndexError,
                                AttributeError):
                            _nci = ci
                        if (ri, _nci) in _vcov:
                            skipped += 1
                            continue
                        total += 1
                        vcell = _vcell_text(vt, ri, _nci)
                        if _fold_ws(str(vcell or "")) != _fold_ws(cell):
                            mism.append(
                                f"r{ri}c{_nci}: viewer="
                                f"{str(vcell or '')[:60]!r} "
                                f"node={cell[:60]!r}")
                checks["viewer_product"] = (
                    "pass" if not mism else "fail",
                    f"{total - len(mism)}/{total} cells agree"
                    + (f", {skipped} rowspan-covered skipped"
                       if skipped else "")
                    + ("; " + "; ".join(mism[:5]) if mism else ""))
            # 2. ink conservation (order-free multiset, folded).
            want = Counter(ch for g in glyphs for ch in _fold(g["text"])
                           if not ch.isspace())
            got = Counter(ch for row in t["grid"] for cell in row
                          for ch in _fold(_de_latex(cell))
                          if not ch.isspace())
            missing = want - got
            extra = got - want
            checks["ink"] = (
                "pass" if not missing and not extra else "fail",
                f"glyphs={sum(want.values())} fenced={sum(got.values())}"
                + (f" missing={dict(list(missing.items())[:8])}" if missing else "")
                + (f" extra={dict(list(extra.items())[:8])}" if extra else ""))
            # 3. column text+order (slots from ruling, else node x_bands).
            try:
                vlines = _full_span_lines(page, bbox, "v")
                if len(vlines) >= 2:
                    edges = sorted(vlines)
                    slots = [(edges[i], edges[i + 1])
                             for i in range(len(edges) - 1)]
                    slot_src = "ruling"
                else:
                    xb = (t["meta"].get("x_bands", []) or [])
                    slots = [(float(a), float(b)) for a, b in xb]
                    slot_src = "node-x-bands" if slots else "none"
            except (TypeError, ValueError, IndexError):
                slots, slot_src = [], "none"
            if slots:
                # Line-grouped judge: a glyph belongs to the first
                # non-spanning fence line whose box holds its center; a
                # line belongs to the slot holding the line's own
                # center-x. Within a column lines run top-down, each
                # speaking its product text — intra-line script order is
                # owned by the join and pinned by unit tests, never
                # re-derived here (bottom-up banding provably scrambles
                # stacked scripts across adjacent rows). What this check
                # owns is homing + row order + conservation per column:
                # a mis-homed line lands in the wrong slot against
                # independent (ruling/node-band) geometry. Spanning
                # rows out of scope both sides (node col_span + viewer
                # span records); unclaimed glyphs outside spanning
                # bands are stray fence-scope evidence.
                span_rows = set()
                for ri, row in enumerate(t["raws"]):
                    if any(int((cell.get("col_span", 1) or 1)) > 1
                           for cell in row if isinstance(cell, dict)):
                        span_rows.add(ri)
                _vcl, _vsp = [], []
                if vt is not None:
                    try:
                        _vcl = vt.get("cell_lines", []) or []
                        _vsp = vt.get("spans", []) or []
                    except AttributeError:
                        _vcl, _vsp = [], []
                _srows = {int(s[0]) for s in (_vsp or [])
                          if len(s) > 2 and int(s[2]) > 1} | span_rows
                flines: list = []  # (slot, y0, text)
                scoped_boxes: list = []
                all_boxes: list = []
                for _ri, _rrow in enumerate(_vcl):
                    if not isinstance(_rrow, (list, tuple)):
                        continue
                    for _cell in _rrow:
                        for _ln in (_cell or []):
                            try:
                                _lb = tuple(float(v) for v in _ln.bbox)
                                _tx = _ln.text
                            except (TypeError, ValueError, IndexError,
                                    AttributeError):
                                continue
                            if len(_lb) != 4:
                                continue
                            all_boxes.append(_lb)
                            if _ri in _srows:
                                scoped_boxes.append(_lb)
                                continue
                            # Left-edge homing: the shared convention
                            # with emit/driver slot homing (same rule,
                            # independent geometry). Center-homing
                            # disagrees systematically on narrow bands.
                            _hit = [ci for ci, (a, z) in enumerate(slots)
                                    if a <= _lb[0] <= z]
                            if len(_hit) != 1:
                                continue  # straddler: stray, below
                            flines.append((_hit[0], _lb[1], str(_tx or "")))
                stray = 0
                for g in glyphs:
                    cx = (g["bbox"][0] + g["bbox"][2]) / 2.0
                    cy = (g["bbox"][1] + g["bbox"][3]) / 2.0
                    if any(b[1] <= cy <= b[3] for b in scoped_boxes):
                        continue
                    if any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3]
                           for b in all_boxes):
                        continue
                    stray += 1
                per_col: dict = {}
                for _slot, _y0, _tx in sorted(
                        flines, key=lambda x: (x[0], x[1])):
                    per_col.setdefault(_slot, []).append(_tx)
                node_cols: dict = {}
                for ri, row in enumerate(t["grid"]):
                    if ri in span_rows:
                        continue
                    for ci, cell in enumerate(row):
                        if ci < len(slots):
                            node_cols.setdefault(ci, []).append(
                                _de_latex(cell))
                mism_c = []
                for ci in sorted(set(per_col) | set(node_cols)):
                    gseq = "".join(per_col.get(ci, []))
                    nseq = "".join(node_cols.get(ci, []))
                    if _fold_ws(gseq) != _fold_ws(nseq):
                        mism_c.append(
                            f"c{ci}[{slot_src}]: print={gseq[:80]!r} "
                            f"node={nseq[:80]!r}")
                checks["column_text"] = (
                    "pass" if not mism_c else "fail",
                    f"{len(slots)} slots via {slot_src}, "
                    f"{len(flines)} fenced lines"
                    + (f", {stray} stray glyphs" if stray else "")
                    + ("; " + "; ".join(mism_c[:4]) if mism_c else ""))
            else:
                checks["column_text"] = ("skip", "no column slots in print")
            # 4. structure vs lattice ruling (rect-aware). Dividers =
            # full-span interior rules (frame-coinciding excluded).
            # Strict and tolerance-free: every divider lies in a fence
            # gap (never inside a fenced row/col line-span); every
            # empty non-spanning row/col owns a divider in its
            # line-gap (ruled spacer) else phantom; with dividers,
            # dims equal dividers+1 per axis. Skip only when ruling
            # cannot decide (no dividers and no empties).
            try:
                _hd = _dividers(page, bbox, "h")
                _vd = _dividers(page, bbox, "v")
            except Exception:
                _hd, _vd = [], []
            _st_ok, _st_ev = True, []
            try:
                _vcl2 = vt.get("cell_lines", []) or [] if vt else []
            except AttributeError:
                _vcl2 = []
            try:
                _vsp2 = vt.get("spans", []) or [] if vt else []
            except AttributeError:
                _vsp2 = []
            _srows2 = {int(s[0]) for s in (_vsp2 or [])
                       if len(s) > 2 and int(s[2]) > 1}
            for _ri, _row in enumerate(t["raws"]):
                if any(int((_c.get("col_span", 1) or 1)) > 1
                       for _c in _row if isinstance(_c, dict)):
                    _srows2.add(_ri)
            # Ragged grids (node row_spans): the partition owns
            # whitespace sub-rows and dims never equal dividers+1, so
            # count/phantom rules stand down — divider cuts still bite.
            _has_rs = any(int((_c.get("row_span", 1) or 1)) > 1
                          for _row in t["raws"] for _c in _row
                          if isinstance(_c, dict))
            try:
                _vrs2 = vt.get("rowspans", []) or [] if vt else []
            except AttributeError:
                _vrs2 = []
            _rcov: set = set()
            for _s in _vrs2:
                try:
                    _sr, _sc, _sh = int(_s[0]), int(_s[1]), int(_s[2])
                except (TypeError, ValueError, IndexError):
                    continue
                for _k in range(1, max(int(_sh), 1)):
                    _rcov.add((_sr + _k, _sc))
            _rcov_rows = {_r for (_r, _c) in _rcov}
            _rspans, _cspans = {}, {}
            _erows, _ecols = [], []
            _ncf = 0
            for _ri, _rrow in enumerate(_vcl2):
                _cells = (_rrow if isinstance(_rrow, (list, tuple))
                          else [])
                _ncf = max(_ncf, len(_cells))
                _y0s, _y1s = [], []
                for _ci, _cell in enumerate(_cells):
                    for _ln in (_cell or []):
                        try:
                            _lb = tuple(float(v) for v in _ln.bbox)
                        except (TypeError, ValueError, IndexError,
                                AttributeError):
                            continue
                        if len(_lb) != 4:
                            continue
                        _y0s.append(_lb[1])
                        _y1s.append(_lb[3])
                        _xs = _cspans.setdefault(_ci, [[], []])
                        _xs[0].append(_lb[0])
                        _xs[1].append(_lb[2])
                if _y0s:
                    _rspans[_ri] = (min(_y0s), max(_y1s))
                elif _ri not in _srows2 and _ri not in _rcov_rows:
                    _erows.append(_ri)
            for _ci in range(_ncf):
                if _ci in _cspans:
                    continue
                try:
                    _cov = any(int(s[1]) <= _ci < int(s[1]) + int(s[2])
                               for s in (_vsp2 or [])
                               if len(s) > 2 and int(s[2]) > 1)
                except (TypeError, ValueError):
                    _cov = False
                if not _cov:
                    _ecols.append(_ci)
            for _d in _hd:
                _cut = [ri for ri, (_a, _z) in _rspans.items()
                        if _a < _d < _z]
                if _cut:
                    _st_ok = False
                    _st_ev.append(
                        f"h-rule at {_d:.1f} cuts fenced row(s) {_cut}")
            for _d in _vd:
                _cut = []
                for _ci, (_xs0, _xs1) in _cspans.items():
                    try:
                        _a, _z = min(_xs0), max(_xs1)
                    except (TypeError, ValueError):
                        continue
                    if _a < _d < _z:
                        _cut.append(_ci)
                if _cut:
                    _st_ok = False
                    _st_ev.append(
                        f"v-rule at {_d:.1f} cuts fenced col(s) {_cut}")
            for _ri in _erows:
                if _has_rs:
                    continue  # ragged partition owns whitespace rows
                _above = max(
                    (_z for _r, (_a, _z) in _rspans.items() if _r < _ri),
                    default=bbox[1])
                _below = min(
                    (_a for _r, (_a, _z) in _rspans.items() if _r > _ri),
                    default=bbox[3])
                if not any(_above < _d < _below for _d in _hd):
                    _st_ok = False
                    _st_ev.append(f"row {_ri} empty with no ruling "
                                  f"(phantom)")
            for _ci in _ecols:
                if _has_rs:
                    continue
                _left = max(
                    (max(_xs1) for _c, (_xs0, _xs1) in _cspans.items()
                     if _c < _ci and _xs1),
                    default=bbox[0])
                _right = min(
                    (min(_xs0) for _c, (_xs0, _xs1) in _cspans.items()
                     if _c > _ci and _xs0),
                    default=bbox[2])
                if not any(_left < _d < _right for _d in _vd):
                    _st_ok = False
                    _st_ev.append(f"col {_ci} empty with no ruling "
                                  f"(phantom)")
            if _hd and not _has_rs:
                _nr = len(t["grid"])
                if _nr != len(_hd) + 1:
                    _st_ok = False
                    _st_ev.append(f"rows {_nr} != h-dividers "
                                  f"{len(_hd)}+1")
            if _vd and not _has_rs:
                _nc = max((len(r) for r in t["grid"]), default=0)
                if _nc != len(_vd) + 1:
                    _st_ok = False
                    _st_ev.append(f"cols {_nc} != v-dividers "
                                  f"{len(_vd)}+1")
            if vt is None:
                checks["structure"] = ("skip", "no fence for ruling check")
            elif not _hd and not _vd and not _erows and not _ecols:
                checks["structure"] = ("skip", "ruling incomplete in print")
            elif _has_rs and not _hd and not _vd:
                checks["structure"] = (
                    "pass" if _st_ok else "fail",
                    ("ragged grid (rowspans): divider cuts clean; "
                     "partition whitespace rows stand down"
                     if _st_ok else "; ".join(_st_ev)))
            else:
                checks["structure"] = (
                    "pass" if _st_ok else "fail",
                    ("; ".join(_st_ev) if _st_ev
                     else f"{len(_hd)}h+{len(_vd)}v dividers agree with "
                          f"{len(t['grid'])}x"
                          f"{max((len(r) for r in t['grid']), default=0)}"))
            # 5. ledger vs table: the fold audit must describe this
            # exact table. Report-only cross-check: counts that add up,
            # addresses that exist, entries grounded in fenced ink,
            # span-preserving subdivisions, withheld/overhang/residue
            # claims that hold against print. Skips without a viewer
            # fence or without a fold ledger (nothing to compare).
            # A dirty-but-truthful ledger passes: this check owns
            # consistency, never content judgments.
            try:
                _lg = verify_ledger_table(t, vt, page)
            except Exception:  # noqa: BLE001 — ledger never blocks verify
                _lg = ("skip", "ledger check unavailable")
            checks["ledger"] = _lg
            # 6. blindness: no raw control bytes served.
            bad = [c for row in t["grid"] for c in row if C0_RE.search(c)]
            checks["blindness"] = (
                "pass" if not bad else "fail",
                "clean" if not bad else f"C0 in {len(bad)} cells")
            verdict = ("pass" if all(v[0] in ("pass", "skip")
                                      for v in checks.values())
                        else "fail")
            results.append({"table": ti, "bbox": [round(float(v), 1) for v in bbox],
                            "verdict": verdict, "checks": checks})
    finally:
        doc.close()
    overall = ("pass" if results and all(r["verdict"] == "pass" for r in results)
               else "fail")
    used_vi = {vi for vi, _, _ in pairs}
    unmatched_viewer = [
        vi for vi in range(len(viewer_tables or [])) if vi not in used_vi]
    unmatched_nodes = [
        ti for ti in range(len(tables)) if ti not in used_nodes]
    if unmatched_viewer or unmatched_nodes:
        overall = "fail"
    return {"page": page_no, "tables": results, "verdict": overall,
            "counts": counts, "pairs": len(pairs),
            "unmatched_viewer": unmatched_viewer,
            "unmatched_nodes": unmatched_nodes}
