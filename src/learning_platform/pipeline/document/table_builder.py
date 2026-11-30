"""Table building policy (Stage 1 helper).

Staged identification, in order:

1. Provided tables first — untouchable. Lines centered inside a
   verified lattice region never enter candidacy, and rule segments
   mid-pointed inside one never verify (their separators are that
   table's own structure). Straddling candidates are still vetoed on
   overlap as a backstop.
2. Frames next — lines partition by innermost containing border frame
   (center strictly inside, smallest wins); stubs in one frame never
   head a table in another.
3. Ruled grids — text proposes (systematic stub rows), vector rules
   dispose via strict-inside crossing or interior full-span rows.
4. Lineless last — no formation here: text alone never verifies.
   Single-column stacks belong to the rowonly path downstream.

``segment.py`` re-exports every name so existing ``seg.*`` references
keep working.
"""

from __future__ import annotations

import re

from learning_platform.pipeline.document.models import BlockKind, Line
from learning_platform.pipeline.document.profile import (
    MATRIXED_FURNITURE_TOP_ROWS,
    matrixed_overlap,
    REJOIN_STUB_MAX_LEN,
    RULE_CROSS_COVER_FRAC,
    rule_cross_edge,
)


def _rect_rule_edges(page) -> tuple[list, list]:
    """Rule tuples from rect-drawn ruling (borders, dividers, hairlines).

    Tables arrive as rect fragments, and the line-only rule census is
    blind to them. A rect's top/bottom edges run horizontal, its sides
    vertical — same tuple shape as stroke rules, so both feed stitching
    and verification unchanged. Closed rects can never self-verify
    (shared endpoints fail strict-inside crossing); only genuine grid
    junctions admit. No thickness gate: spanning is fractional,
    crossing topological.
    """
    h: list = []
    v: list = []
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 — no vector layer
        return h, v
    try:
        for _d in drawings or []:
            try:
                _items = _d.get("items", []) or []
            except (AttributeError, TypeError):
                continue
            for _it in _items:
                if not _it or _it[0] != "re" or len(_it) < 2:
                    continue
                try:
                    _rr = _it[1]
                    _rx0, _ry0 = float(_rr.x0), float(_rr.y0)
                    _rx1, _ry1 = float(_rr.x1), float(_rr.y1)
                except (AttributeError, TypeError, ValueError):
                    continue
                if _rx1 <= _rx0 or _ry1 <= _ry0:
                    continue
                _th = min(_rx1 - _rx0, _ry1 - _ry0)
                h.extend([(_rx0, _ry0, _rx1, _th),
                          (_rx0, _ry1, _rx1, _th)])
                v.extend([(_rx0, _ry0, _ry1, _th),
                          (_rx1, _ry0, _ry1, _th)])
    except Exception:  # noqa: BLE001 — strokes alone still verify
        pass
    return h, v


def _rule_cross_verified(
    cand_bbox: tuple[float, float, float, float],
    h_rules: list[tuple[float, float, float, float]],
    v_rules: list[tuple[float, float, float, float]],
) -> bool:
    """True when rules prove a compartment grid over the candidate union.

    Either arm fires (OR): the classic arm needs >=1 horizontal and >=1
    vertical rule spanning the text union with a strict-inside intersection
    (one H x one V crossing is four boxes — the minimal matrix); the row
    arm needs >=2 full-span (both margins) horizontals with no vertical
    required (row-ruled tables and lined writing areas).

    Thickness/length-blind: spanning is a fraction of the candidate bbox,
    continuity was already established by stitching, intersection is
    topological. Larger k x m grids satisfy the same test.
    """
    cx0, cy0, cx1, cy1 = cand_bbox
    cw, ch = cx1 - cx0, cy1 - cy0
    if cw <= 0 or ch <= 0:
        return False
    # Bounding rules sit just outside the ink (border weight below the
    # last baseline, frame weight left of the first glyph): admit rules
    # within the same edge fraction the spanning test uses, on all
    # sides. Spanning and crossing below still measure against the
    # unexpanded union, so only near-edge rules enter consideration.
    _ex, _ey = rule_cross_edge(cw), rule_cross_edge(ch)
    spanning_h: list[tuple[float, float, float, float]] = []
    full_h: list[tuple[float, float, float, float]] = []
    for x0, y, x1, _th in h_rules:
        if not (cy0 - _ey <= y <= cy1 + _ey):
            continue
        # H must cover both margins of the candidate (fraction, not points).
        lo_ok = x0 <= cx0 + rule_cross_edge(cw)
        hi_ok = x1 >= cx1 - rule_cross_edge(cw)
        cover = (min(x1, cx1) - max(x0, cx0)) / cw
        if (lo_ok and hi_ok) or cover >= RULE_CROSS_COVER_FRAC:
            spanning_h.append((x0, y, x1, _th))
            if lo_ok and hi_ok:
                full_h.append((x0, y, x1, _th))
    spanning_v: list[tuple[float, float, float, float]] = []
    for x, y0, y1, _th in v_rules:
        if not (cx0 - _ex <= x <= cx1 + _ex):
            continue
        lo_ok = y0 <= cy0 + rule_cross_edge(ch)
        hi_ok = y1 >= cy1 - rule_cross_edge(ch)
        cover = (min(y1, cy1) - max(y0, cy0)) / ch
        if (lo_ok and hi_ok) or cover >= RULE_CROSS_COVER_FRAC:
            spanning_v.append((x, y0, y1, _th))
    if not spanning_h or not spanning_v:
        # OR arm: two full-span horizontals are row structure by themselves.
        # One horizontal plus one vertical crossing makes four boxes (the
        # minimal matrix); two margin-to-margin horizontals prove row bands
        # with no vertical needed (row-ruled tables, lined writing areas).
        # At least one must be interior ink (strictly inside the union):
        # bare border pairs around stub text are bounds, never rows.
        # Stitching already merged collinear fragments, so entries are
        # distinct visual lines — no second tolerance invented here.
        return len(full_h) >= 2 and any(
            cy0 < _hy < cy1 for _, _hy, _, _ in full_h)
    for hx0, hy, hx1, hth in spanning_h:
        for vx, vy0, vy1, vth in spanning_v:
            if hx0 < vx < hx1 and vy0 < hy < vy1:
                return True
            # Joint-square tolerance in the rules' own scale: an
            # intersection within one thickness still counts as a cross.
            tol = max(hth, vth)
            if (hx0 - tol <= vx <= hx1 + tol
                    and vy0 - tol <= hy <= vy1 + tol
                    and cx0 < vx < cx1 and cy0 < hy < cy1):
                return True
    return False


def _is_sentence_lite(text: str) -> bool:
    """Two akin words before a terminal period: prose, not a stub."""
    t = (text or "").strip()
    if not t.endswith("."):
        return False
    return len(re.findall(r"[A-Za-z]{2,}", t[:-1])) >= 2


def _stub_ok(ln) -> bool:
    """A stub cell: short, non-sentence, non-bullet text.

    Shared by matrixed and row-only grouping: stubs are labels, values,
    and fragments — never sentences, never list items.
    """
    if getattr(ln, "bullet", "none") != "none":
        return False
    t = (ln.text or "").strip()
    if not t or len(t) > REJOIN_STUB_MAX_LEN:
        return False
    return not _is_sentence_lite(t)


def snapshot_ink(lines) -> dict:
    """Ink snapshot: {id(line): (bbox tuple|None, text, span-id frozenset)}.

    The ledger's "before" picture. Identity by object id; geometry and
    text copied by value so later mutation is detectable. A line with
    no readable bbox snapshots bbox None (still counted — degenerate
    ink is interrogated, never silently skipped).
    """
    snap: dict = {}
    for ln in lines or []:
        try:
            _id = id(ln)
        except Exception:  # noqa: BLE001 — unhashable input, skip
            continue
        try:
            _bb = tuple(float(v) for v in ln.bbox)
            _bb = _bb if len(_bb) == 4 else None
        except (TypeError, ValueError, IndexError, AttributeError):
            _bb = None
        try:
            _tx = str(ln.text or "")
        except (TypeError, AttributeError):
            _tx = ""
        try:
            _sp = frozenset(id(s) for s in (ln.spans or []))
        except TypeError:
            _sp = frozenset()
        snap[_id] = (_bb, _tx, _sp)
    return snap


def _ink_tag(ln, _snap_entry=None) -> dict:
    """Small evidence record: truncated text + bbox (never full dumps)."""
    try:
        _tx = str(ln.text or "")[:40]
    except (TypeError, AttributeError):
        _tx = ""
    try:
        _bb = [float(v) for v in ln.bbox]
        _bb = _bb if len(_bb) == 4 else None
    except (TypeError, ValueError, IndexError, AttributeError):
        _bb = None
    return {"text": _tx, "bbox": _bb}


def audit_ink(before, groups, boxes=None, universe=None) -> dict:
    """Ink + position ledger: every input character accounted for.

    ``before`` is a :func:`snapshot_ink` dict; ``groups`` maps an
    address (any hashable: (row, col), (row, band, sub), group index)
    to the lines that address owns. ``boxes`` optionally maps address
    to its geometry box for containment checks; ``universe`` optionally
    lists every address (for emptiness census).

    Checks (all boolean geometry, no thresholds):
    - INK: every before-id is owned (directly, or via fragments whose
      spans trace to exactly one source). Else UNOWNED. Span-level:
      every before span appears in some leaf (else SPAN-MISSING), no
      leaf span comes from nowhere (else FOREIGN), no span owned twice
      (else DUPLICATE).
    - POSITION: unsplit leaves keep their exact bbox and text (else
      MOVED — NORTH stays NORTH); fragments must sit inside their
      source bbox (containment, no tolerance). Homed leaves must sit
      inside their address box when boxes are given (else OVERFLOW;
      edge-touching is containment, not overflow).
    - ADDRESSES: leaves at an address with no box are UNBOXED;
      universe addresses with no leaves are EMPTY (informational).

    Pure report — never mutates, never decides. ``clean`` is True only
    when ink and position both balance (empties do not affect it:
    emptiness needs ruling evidence, a later compare-stage judgment).
    """
    report = {
        "n_in": 0, "n_leaves": 0, "clean": True,
        "unowned": [], "duplicates": [], "foreign": [],
        "scattered": [], "moved": [], "span_missing": [],
        "overflows": [], "unboxed": [], "empty": [],
        "multi_lane": [], "order_drift": [], "vertical_runs": [],
        "cell_counts": {},
    }
    try:
        _addrs = list(groups.items()) if hasattr(groups, "items") \
            else list(enumerate(groups or []))
    except (TypeError, AttributeError):
        return report
    try:
        _boxes = dict(boxes or {})
    except (TypeError, ValueError, AttributeError):
        _boxes = {}
    try:
        _uni = list(universe) if universe is not None \
            else [a for a, _ in _addrs]
    except TypeError:
        _uni = [a for a, _ in _addrs]
    try:
        _n_in = len(before or {})
    except TypeError:
        _n_in = 0
    report["n_in"] = _n_in
    _span_owner: dict = {}
    for _lid, (_bb, _tx, _sp) in (before or {}).items():
        for _sid in _sp:
            _span_owner[_sid] = _lid
    _leaf_at: dict = {}
    _span_at: dict = {}
    _leaf_src: dict = {}
    # Provenance for word-slice reconciliation below: entry object
    # paired with the fenced line (or before-line) it names, so an
    # exact partition can withdraw exactly its own entries.
    _foreign_prov: list = []
    _unowned_prov: list = []
    for _addr, _lns in _addrs:
        try:
            _iter = list(_lns or [])
        except TypeError:
            continue
        for _ln in _iter:
            try:
                _lid = id(_ln)
            except Exception:  # noqa: BLE001 — unhashable leaf
                continue
            report["n_leaves"] += 1
            _leaf_at.setdefault(_lid, []).append(_addr)
            try:
                _sids = [id(s) for s in (_ln.spans or [])]
            except TypeError:
                _sids = []
            for _sid in _sids:
                _span_at.setdefault(_sid, []).append(_addr)
            if _lid in (before or {}):
                _leaf_src[_lid] = _lid
            else:
                try:
                    _srcs = {_span_owner[s] for s in _sids
                             if s in _span_owner}
                except TypeError:
                    _srcs = set()
                if len(_srcs) == 1:
                    _leaf_src[_lid] = next(iter(_srcs))
                elif not _sids or not _srcs:
                    _fe = {"at": _addr, **_ink_tag(_ln)}
                    report["foreign"].append(_fe)
                    _foreign_prov.append((_fe, _lid))
                else:
                    report["scattered"].append(
                        {"at": _addr, **_ink_tag(_ln)})
    for _lid, (_bb, _tx, _sp) in (before or {}).items():
        _addrs_of = _leaf_at.get(_lid, [])
        if not _addrs_of:
            try:
                _covered = bool(_sp) and all(
                    s in _span_at for s in _sp)
            except TypeError:
                _covered = False
            if not _covered:
                _ue = {"text": _tx[:40], "bbox": list(_bb)
                       if _bb else None}
                report["unowned"].append(_ue)
                _unowned_prov.append((_ue, _lid))
    for _lid, _addrs_of in _leaf_at.items():
        if len(_addrs_of) > 1:
            try:
                _ln = next(
                    _l for _a, _ls in _addrs for _l in (_ls or [])
                    if id(_l) == _lid)
            except StopIteration:
                _ln = None
            report["duplicates"].append(
                {"at": list(_addrs_of)[:4], **_ink_tag(_ln)})
    for _sid, _addrs_of in _span_at.items():
        if _sid in _span_owner:
            if len(_addrs_of) > 1:
                report["duplicates"].append(
                    {"at": list(_addrs_of)[:4],
                     "span_of": _span_owner[_sid], "what": "span"})
        else:
            _carrier = None
            for _a, _ls in _addrs:
                try:
                    _iter = list(_ls or [])
                except TypeError:
                    continue
                for _l in _iter:
                    try:
                        _sids = [id(s) for s in (_l.spans or [])]
                    except TypeError:
                        continue
                    if _sid in _sids:
                        _carrier = _l
                        break
                if _carrier is not None:
                    break
            _fe2 = {"at": list(_addrs_of)[:4], "what": "span",
                    **_ink_tag(_carrier)}
            report["foreign"].append(_fe2)
            try:
                _clid = id(_carrier) if _carrier is not None else None
            except Exception:  # noqa: BLE001
                _clid = None
            _foreign_prov.append((_fe2, _clid))
    # Word-slice reconciliation (grid builder may partition one span
    # at native word boxes; see _split_at_word_gaps). Those fragments
    # carry new span objects, so id-tracing above calls them foreign
    # and their source unowned — both wrong when the pieces exactly
    # reconstitute the source. A partition is exact or it is nothing:
    # >=2 foreign fragments, each bbox-contained in the source,
    # interior-disjoint, strictly x-ordered, texts concatenating to
    # the source text exactly. Matched fragments trace to the source
    # (fragment-escape checks below then apply); their entries and
    # the source unowned entry are withdrawn. Anything else stays
    # dirty: doubt pools, never laundered. Partial partitions (some
    # spans traced, some sliced) are not reconcilable by line — the
    # builder only slices whole single-span lines, so a partial
    # cover is genuine loss until proven otherwise.
    if report["foreign"] and report["unowned"]:
        try:
            _frag_of: dict = {}
            for _a2, _ls2 in _addrs:
                try:
                    _it2 = list(_ls2 or [])
                except TypeError:
                    continue
                for _l2 in _it2:
                    try:
                        _i2 = id(_l2)
                    except Exception:  # noqa: BLE001
                        continue
                    if _i2 not in _leaf_src:
                        _frag_of[_i2] = (_a2, _l2)
            _drop_foreign: set = set()
            _drop_unowned: set = set()
            for _ue, _slid in _unowned_prov:
                _snap0 = (before or {}).get(_slid)
                if _snap0 is None:
                    continue
                if _leaf_at.get(_slid):
                    continue
                _sbb0, _stx0, _ssp0 = _snap0
                if not isinstance(_stx0, str) or not _stx0:
                    continue
                try:
                    _sids0 = list(_ssp0 or [])
                except TypeError:
                    continue
                if any(s in _span_at for s in _sids0):
                    continue
                try:
                    _SB = tuple(float(v) for v in _sbb0)
                except (TypeError, ValueError):
                    continue
                if len(_SB) != 4 or not (_SB[2] > _SB[0]
                                         and _SB[3] > _SB[1]):
                    continue
                _cands = []
                for _fi, (_fa, _fl) in _frag_of.items():
                    try:
                        _fb = tuple(float(v) for v in _fl.bbox)
                        _ft = str(_fl.text or "")
                    except (TypeError, ValueError, IndexError,
                            AttributeError):
                        continue
                    if len(_fb) != 4 or not _ft:
                        continue
                    if not (_SB[0] <= _fb[0] and _SB[1] <= _fb[1]
                            and _fb[2] <= _SB[2]
                            and _fb[3] <= _SB[3]):
                        continue
                    _cands.append((_fb[0], _fb, _ft, _fi))
                if len(_cands) < 2:
                    continue
                _cands.sort(key=lambda t: t[0])
                _ok = True
                for (_px0, _pb, _, _), (_qx0, _qb, _, _) in zip(
                        _cands, _cands[1:]):
                    if not (_px0 < _qx0 and _pb[2] <= _qb[0]):
                        _ok = False
                        break
                if not _ok:
                    continue
                if "".join(_ft for _, _, _ft, _ in _cands) != _stx0:
                    continue
                _drop_unowned.add(id(_ue))
                _want = {_fi for _, _, _, _fi in _cands}
                for _fl2 in _want:
                    _leaf_src[_fl2] = _slid
                for (_fe, _flid) in _foreign_prov:
                    if _flid in _want:
                        _drop_foreign.add(id(_fe))
            if _drop_foreign:
                report["foreign"][:] = [
                    e for e in report["foreign"]
                    if id(e) not in _drop_foreign]
            if _drop_unowned:
                report["unowned"][:] = [
                    e for e in report["unowned"]
                    if id(e) not in _drop_unowned]
        except Exception:  # noqa: BLE001 — reconciliation best-effort
            pass
    for _lid, _src in _leaf_src.items():
        try:
            _ln = next(
                _l for _a, _ls in _addrs for _l in (_ls or [])
                if id(_l) == _lid)
        except StopIteration:
            continue
        _snap = (before or {}).get(_src)
        if _snap is None:
            continue
        _sbb, _stx, _ssp = _snap
        try:
            _bb = tuple(float(v) for v in _ln.bbox)
            _bb = _bb if len(_bb) == 4 else None
        except (TypeError, ValueError, IndexError, AttributeError):
            _bb = None
        try:
            _tx = str(_ln.text or "")
        except (TypeError, AttributeError):
            _tx = ""
        if _lid == _src:
            if _bb != _sbb or _tx != _stx:
                _addr = _leaf_at.get(_lid, [None])[0]
                report["moved"].append({"at": _addr,
                                        **_ink_tag(_ln)})
        else:
            if _sbb is not None and _bb is not None and not (
                    _sbb[0] <= _bb[0] and _sbb[1] <= _bb[1]
                    and _bb[2] <= _sbb[2] and _bb[3] <= _sbb[3]):
                _addr = _leaf_at.get(_lid, [None])[0]
                report["moved"].append({"at": _addr,
                                        **_ink_tag(_ln),
                                        "what": "fragment-escape"})
    for _sid in _span_owner:
        if _sid in _span_at:
            continue
        # Absent span: noise only when its source is otherwise
        # unaccounted (then UNOWNED above already names the line).
        # A present sibling means partial loss inside one source —
        # name the missing span precisely.
        _owner = _span_owner[_sid]
        _snap = (before or {}).get(_owner)
        if _snap is None:
            continue
        try:
            _sibs = [s for s in _snap[2] if s != _sid]
        except TypeError:
            _sibs = []
        if _snap is not None and any(s in _span_at for s in _sibs):
            report["span_missing"].append(
                {"of": _owner, "text": _snap[1][:40]})
    for _lid, _addrs_of in _leaf_at.items():
        for _addr in _addrs_of:
            if _addr not in _boxes:
                try:
                    _ln = next(
                        _l for _a, _ls in _addrs for _l in (_ls or [])
                        if id(_l) == _lid)
                except StopIteration:
                    _ln = None
                report["unboxed"].append(
                    {"at": _addr, **_ink_tag(_ln)})
                continue
            try:
                _ln = next(
                    _l for _a, _ls in _addrs for _l in (_ls or [])
                    if id(_l) == _lid)
                _bb = tuple(float(v) for v in _ln.bbox)
            except (StopIteration, TypeError, ValueError,
                    IndexError, AttributeError):
                continue
            if len(_bb) != 4:
                continue
            try:
                _box = tuple(float(v) for v in _boxes[_addr])
            except (TypeError, ValueError, IndexError):
                continue
            if len(_box) != 4:
                continue
            if not (_box[0] <= _bb[0] and _box[1] <= _bb[1]
                    and _bb[2] <= _box[2] and _bb[3] <= _box[3]):
                report["overflows"].append(
                    {"at": _addr, **_ink_tag(_ln)})
    try:
        _filled: set = set()
        for _lid, _addrs_of in _leaf_at.items():
            for _a in _addrs_of:
                try:
                    _filled.add(_a)
                except TypeError:
                    continue
        for _a in _uni:
            try:
                _known = _a in _filled
            except TypeError:
                continue
            if not _known:
                report["empty"].append({"at": _a})
    except TypeError:
        pass
    for _key in ("unowned", "duplicates", "foreign", "scattered",
                 "moved", "span_missing", "overflows", "unboxed"):
        if report[_key]:
            report["clean"] = False
            break
    # Multi-lane census (informational only — never affects clean):
    # leaves in one address starting in distinct x-lanes are
    # unseparated columns, not a stack. Lane pitch is judged against
    # the address's own line-height median (own scale, never points),
    # mirroring the rowonly debris idiom.
    #
    # Order drift (informational): fenced order vs native stream
    # order. The ledger preserves sequence truth without imposing it:
    # a cell whose fenced order contradicts stream order was
    # re-sequenced upstream (band sorting interleaves lanes) — the
    # compare stage decides whether that re-sequencing is faithful.
    # Ties (shared stream index, e.g. fragments) are undecidable and
    # skipped, never flagged.
    #
    # Vertical single-token runs (informational): one-character SPANS
    # sharing a print-precision x (same column, never a tolerance) and
    # spread over 3+ y-bands — separator columns, tick runs, bullet
    # runs. Span granularity, not lines: a separator glyph riding
    # inside a mashed multi-span line is still column evidence (each
    # span counted once by identity). The ledger records the
    # alignment, never the meaning; three points minimum, since two
    # points always align. Band pitch is the run's own span-height
    # median (own scale, never points).
    try:
        for _addr, _lns in _addrs:
            try:
                _items = list(_lns or [])
            except TypeError:
                continue
            _xs, _hs, _order = [], [], []
            for _ln in _items:
                try:
                    _bb = tuple(float(v) for v in _ln.bbox)
                except (TypeError, ValueError, IndexError,
                        AttributeError):
                    continue
                if len(_bb) != 4 or _bb[2] <= _bb[0] or _bb[3] <= _bb[1]:
                    continue
                _xs.append(_bb[0])
                _hs.append(_bb[3] - _bb[1])
                try:
                    _order.append(int(getattr(_ln, "stream_index", -1)))
                except (TypeError, ValueError):
                    _order.append(-1)
            if len(_xs) >= 2 and _hs:
                _hs.sort()
                _med = _hs[len(_hs) // 2]
                if _med > 0:
                    _sxs = sorted(_xs)
                    _starts = [_sxs[0]]
                    for _p, _q in zip(_sxs, _sxs[1:]):
                        if _q - _p > _med:
                            _starts.append(_q)
                    if len(_starts) > 1:
                        report["multi_lane"].append(
                            {"at": _addr, "lanes": len(_starts),
                             "xs": [round(float(v), 1)
                                    for v in _starts]})
            try:
                _known = [s for s in _order if s is not None and s >= 0]
            except TypeError:
                _known = []
            if (len(_known) == len(_items) and len(set(_known))
                    == len(_known) and _known != sorted(_known)):
                report["order_drift"].append({"at": _addr,
                                              "n": len(_items)})
            report["cell_counts"][str(_addr)] = len(_items)
    except Exception:  # noqa: BLE001 — census never breaks the ledger
        pass
    try:
        _singles: dict = {}
        _seen_spans: set = set()
        for _addr, _lns in _addrs:
            try:
                _items = list(_lns or [])
            except TypeError:
                continue
            for _ln in _items:
                try:
                    _sps = list(_ln.spans or [])
                except TypeError:
                    continue
                for _sp in _sps:
                    try:
                        _sid = id(_sp)
                    except Exception:  # noqa: BLE001 — unhashable
                        continue
                    if _sid in _seen_spans:
                        continue
                    _seen_spans.add(_sid)
                    try:
                        _sbb = tuple(float(v) for v in _sp.bbox)
                        _ch = (_sp.text or "").strip()
                    except (TypeError, ValueError, IndexError,
                            AttributeError):
                        continue
                    if len(_sbb) != 4 or len(_ch) != 1:
                        continue
                    _singles.setdefault(
                        (round(_sbb[0], 1), _ch), []).append(
                        (((_sbb[1] + _sbb[3]) / 2.0),
                         (_sbb[3] - _sbb[1])))
        for (_x, _ch), _pts in _singles.items():
            if len(_pts) < 3:
                continue
            _hs = sorted(p[1] for p in _pts if p[1] > 0)
            if not _hs:
                continue
            _med = _hs[len(_hs) // 2]
            _ys = sorted(p[0] for p in _pts)
            _bands = 1
            for _a, _b in zip(_ys, _ys[1:]):
                if _b - _a > _med:
                    _bands += 1
            if _bands < 3:
                continue
            report["vertical_runs"].append(
                {"x": _x, "char": _ch, "n": len(_pts),
                 "span": round(_ys[-1] - _ys[0], 1)})
    except Exception:  # noqa: BLE001 — census never breaks the ledger
        pass
    return report


def subdivide_lattice_cell(cell_lines, cell_box, page=None,
                           image_boxes=None):
    """Split one lattice cell into sub-columns at evidenced boundaries.

    A ruled lattice proves columns only where ruling runs; inside a
    wide rule-less cell, sub-columns must be *evidenced*, never
    invented. Boundary priority (first evidence wins per gap):
    drawn interior verticals spanning the full ink height (verbatim),
    image-box edges strictly inside the cell (verbatim), lane-gutter
    midpoints (span-free validated). Separator runs never create
    boundaries — a run flanked by ink on both sides is within-column
    alignment (the A1 legend ``=`` proves the ambiguous case), so runs
    are recorded as context, not cuts. Every boundary must be
    span-free (no span strictly contains it) and strictly inside the
    cell box; violations are skipped, never forced. Lines split at
    walls by span centers (the shared wall-splitter idiom — spans are
    never cut); fragments home to the containing sub-box, else nearest
    (always lands). Span coverage is verified before return: any
    dropped span vetoes the split (restraint over invention).

    Returns None when no boundary carries evidence. Otherwise
    ``{"boxes", "items", "boundaries", "evidence"}`` with boundaries
    as [{"x", "kind"}] and evidence naming lanes, separators, images.
    Pure report + new objects: inputs untouched, nothing decided
    downstream.
    """
    try:
        _box = tuple(float(v) for v in cell_box)
    except (TypeError, ValueError, IndexError):
        return None
    if len(_box) != 4 or not (_box[2] > _box[0]):
        return None
    try:
        _leaves = [ln for ln in (cell_lines or [])]
        _leaves = [ln for ln in _leaves if ln is not None]
    except TypeError:
        return None
    if len(_leaves) < 1:
        return None
    try:
        _ink_y0 = min(float(ln.bbox[1]) for ln in _leaves)
        _ink_y1 = max(float(ln.bbox[3]) for ln in _leaves)
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    if not (_ink_y1 > _ink_y0):
        return None
    # Evidence pass: lanes + separator runs from the shared ledger.
    try:
        _ev = audit_ink(snapshot_ink(_leaves), {0: list(_leaves)})
    except Exception:  # noqa: BLE001 — no evidence, no split
        return None
    _lanes = []
    try:
        for _m in _ev.get("multi_lane", []) or []:
            _xs = [float(v) for v in (_m.get("xs", []) or [])]
            if len(_xs) >= 2:
                _lanes = sorted(_xs)
                break
    except (TypeError, ValueError):
        _lanes = []
    if len(_lanes) < 2:
        return None
    # Own line-height median: the scale for edge proximity below.
    try:
        _hs = sorted(float(_ln.bbox[3]) - float(_ln.bbox[1])
                     for _ln in _leaves)
        _hs = [float(_h) for _h in _hs if _h > 0]
    except (TypeError, ValueError, IndexError, AttributeError):
        _hs = []
    _med = _hs[len(_hs) // 2] if _hs else 0.0
    if not (_med > 0):
        return None
    _seps = []
    try:
        for _vr in _ev.get("vertical_runs", []) or []:
            _seps.append({"x": float(_vr.get("x")),
                          "char": str(_vr.get("char", "")),
                          "n": int(_vr.get("n", 0))})
    except (TypeError, ValueError):
        pass
    # Hard boundaries: drawn interior verticals spanning the ink.
    _hard: list = []
    if page is not None:
        try:
            _draws = page.get_drawings() or []
        except Exception:  # noqa: BLE001 — no vector layer
            _draws = []
        for _dr in _draws:
            try:
                _items = list(_dr.get("items", []) or [])
            except (TypeError, AttributeError):
                continue
            for _it in _items:
                if not _it:
                    continue
                _vx0 = _vx1 = _vy0 = _vy1 = None
                try:
                    if _it[0] == "l":
                        _p0, _p1 = _it[1], _it[2]
                        _vx0, _vy0 = float(_p0.x), float(_p0.y)
                        _vx1, _vy1 = float(_p1.x), float(_p1.y)
                        if not (abs(_vx1 - _vx0)
                                < abs(_vy1 - _vy0)):
                            continue  # not vertical: taller than wide
                    elif _it[0] == "re":
                        _rr = _it[1]
                        _rx0, _ry0 = float(_rr.x0), float(_rr.y0)
                        _rx1, _ry1 = float(_rr.x1), float(_rr.y1)
                        if not ((_rx1 - _rx0) < (_ry1 - _ry0)):
                            continue
                        _vx0, _vx1 = _rx0, _rx1
                        _vy0, _vy1 = _ry0, _ry1
                    else:
                        continue
                except (TypeError, ValueError, AttributeError):
                    continue
                _vx = (_vx0 + _vx1) / 2.0
                if not (_box[0] < _vx < _box[2]):
                    continue
                if min(_vy0, _vy1) <= _ink_y0 \
                        and max(_vy0, _vy1) >= _ink_y1:
                    if not any(abs(_vx - _h) <= 0.0 for _h in _hard):
                        _hard.append(_vx)
        try:
            _rh, _rv = _rect_rule_edges(page)
            for _r in _rv or []:
                try:
                    _rx, _ry0, _ry1 = (float(_r[0]), float(_r[1]),
                                       float(_r[2]))
                except (TypeError, ValueError, IndexError):
                    continue
                if _box[0] < _rx < _box[2] and _ry0 <= _ink_y0 \
                        and _ry1 >= _ink_y1:
                    if not any(abs(_rx - _h) <= 0.0 for _h in _hard):
                        _hard.append(_rx)
        except Exception:  # noqa: BLE001 — strokes alone still rule
            pass
    # Image-box edges strictly inside the cell.
    try:
        _imgs = [tuple(float(v) for v in _im)
                 for _im in (image_boxes or [])]
    except (TypeError, ValueError):
        _imgs = []
    for _ix0, _iy0, _ix1, _iy1 in _imgs:
        try:
            if not (_ix1 > _ix0 and _iy1 > _iy0):
                continue
        except TypeError:
            continue
        if not (_ix1 < _box[0] or _ix0 > _box[2]
                or _iy1 < _box[1] or _iy0 > _box[3]):
            for _ex in (_ix0, _ix1):
                if _box[0] < _ex < _box[2] and not any(
                        abs(_ex - _h) <= 0.0 for _h in _hard):
                    _hard.append(_ex)
    # Edge gate: a hard boundary within the cell's own line height
    # of a box edge IS that edge (same ruling, detector jitter) — not
    # an interior divider. Snapping it off prevents sliver sub-boxes.
    # Gutter midpoints get the same gate at collection time below.
    _hard = [float(_h) for _h in _hard
             if min(float(_h) - _box[0], _box[2] - float(_h)) > _med]
    # Lane gutters: midpoint between previous ink-end and lane start,
    # used only where no hard boundary already separates the lanes.
    _bounds: list = []
    _kinds: list = []
    try:
        _spans_all = []
        for _ln in _leaves:
            try:
                for _s in (_ln.spans or []):
                    try:
                        _bb = tuple(float(v) for v in _s.bbox)
                    except (TypeError, ValueError, IndexError,
                            AttributeError):
                        continue
                    if len(_bb) == 4 and _bb[2] > _bb[0]:
                        _spans_all.append(_bb)
            except TypeError:
                continue
    except Exception:  # noqa: BLE001 — unreadable spans, no split
        return None
    for _li in range(1, len(_lanes)):
        _prev_end = None
        for (_sx0, _sx1) in ((_b[0], _b[2]) for _b in _spans_all):
            if _sx1 <= _lanes[_li] and (_prev_end is None
                                        or _sx1 > _prev_end):
                _prev_end = _sx1
        if _prev_end is None or not (_prev_end < _lanes[_li]):
            continue
        if any(_prev_end < _h < _lanes[_li] for _h in _hard):
            continue  # a hard boundary already separates these lanes
        _mid = round((_prev_end + _lanes[_li]) / 2.0, 1)
        if not (_box[0] < _mid < _box[2]):
            continue
        if min(_mid - _box[0], _box[2] - _mid) <= _med:
            continue  # edge-adjacent gutter: the box edge itself
        _cut = False
        for (_sx0, _sx1) in ((_b[0], _b[2]) for _b in _spans_all):
            if _sx0 < _mid < _sx1:
                _cut = True
                break
        if _cut:
            continue  # never cut through a span: skip, do not force
        _bounds.append(_mid)
        _kinds.append("gutter")
    for _h in sorted(_hard):
        if _box[0] < _h < _box[2]:
            if min(_h - _box[0], _box[2] - _h) <= _med:
                continue  # edge-adjacent: the box edge itself
            _cut = any(_sx0 < _h < _sx1
                       for (_sx0, _sx1) in
                       ((_b[0], _b[2]) for _b in _spans_all))
            if _cut:
                continue
            _bounds.append(round(_h, 1))
            _kinds.append("drawn" if _h not in [
                round(float(v), 1) for _im in _imgs
                for v in (_im[0], _im[2])] else "image")
    _pairs: dict = {}
    # Hard evidence wins ties: gutter entries were appended first, so
    # drawn/image kinds overwrite them on x-collision.
    for _b, _k in zip(_bounds, _kinds):
        if _k == "gutter":
            _pairs.setdefault(_b, _k)
        else:
            _pairs[_b] = _k
    _bounds = sorted(_pairs)
    if not _bounds:
        return None
    _edges = [_box[0]] + _bounds + [_box[2]]
    _sub_boxes = [(round(_edges[_i], 1), _box[1],
                   round(_edges[_i + 1], 1), _box[3])
                  for _i in range(len(_edges) - 1)]
    try:
        from learning_platform.pipeline.document.tables import (
            _split_at_walls as _wall_split,
        )
    except Exception:  # noqa: BLE001 — no splitter, no split
        return None
    _items: dict = { _si: [] for _si in range(len(_sub_boxes)) }
    try:
        _src_ids = {id(_s) for _ln in _leaves for _s in
                    (_ln.spans or [])}
    except TypeError:
        return None
    _got: set = set()
    for _ln in _leaves:
        try:
            _frags = _wall_split(_ln, list(_sub_boxes),
                                 len(_sub_boxes))
        except Exception:  # noqa: BLE001 — keep the whole line
            _frags = [_ln]
        for _fr in _frags or [_ln]:
            try:
                _fb = tuple(float(v) for v in _fr.bbox)
                _cx = (_fb[0] + _fb[2]) / 2.0
            except (TypeError, ValueError, IndexError,
                    AttributeError):
                continue
            _best, _bd = 0, None
            for _si, (_sa, _sy0, _sz, _sy1) in \
                    enumerate(_sub_boxes):
                _gap = 0.0 if _sa <= _cx <= _sz else min(
                    abs(_cx - _sa), abs(_cx - _sz))
                if _bd is None or _gap < _bd:
                    _best, _bd = _si, _gap
            _items[_best].append(_fr)
            try:
                for _s in (_fr.spans or []):
                    _got.add(id(_s))
            except TypeError:
                continue
    try:
        _missing = bool(_src_ids - _got)
    except TypeError:
        _missing = True
    if _missing:
        return None  # span dropped in the split: veto the split
    return {"boxes": _sub_boxes, "items": _items,
            "boundaries": [{"x": _b, "kind": _pairs[_b]}
                           for _b in _bounds],
            "evidence": {"lanes": [round(float(v), 1)
                                   for v in _lanes],
                         "separators": _seps,
                         "images": len(_imgs)}}


def _matrixed_group(
    lines: list,
    table_regions,
    col_snap: float,
    page=None,
    h_rules: list | None = None,
    v_rules: list | None = None,
) -> tuple[MatrixedGroup | None, list]:
    """First verified MatrixedGroup, or (None, []).

    Compatibility wrapper: real pages can hold several grids (page8 has
    two). Prefer :func:`_matrixed_groups`; this returns its first hit so
    existing callers keep working.
    """
    groups = _matrixed_groups(lines, table_regions, col_snap, page,
                              h_rules, v_rules)
    if not groups:
        return None, []
    return groups[0]


def _matrixed_groups(
    lines: list,
    table_regions,
    col_snap: float,
    page=None,
    h_rules: list | None = None,
    v_rules: list | None = None,
) -> list[tuple[MatrixedGroup, list]]:
    """Staged compartment-grid identification (open line-drawn tables).

    1. Provided lattice regions are untouchable: their lines and rules
       are removed before candidacy begins (straddlers still vetoed).
    2. Remaining lines scope to border frames, frames first.
    3. Stub rows propose; strict-inside rule crossings (or interior
       full-span rows) dispose. Aligned text with no dividing rules
       never verifies — it stays flow.
    4. Lineless grids do not form here.

    Thickness/length-blind: spanning is a bbox fraction, stitching tolerance
    is the runs' own thickness, intersection is topological.
    Returns a list of (group, involved_lines); callers must move (not copy)
    the lines into the group block so each Line has a single owner.
    """
    try:
        from learning_platform.pipeline.document.models import MatrixedGroup
    except Exception:
        return []
    if not lines:
        return []
    # Ink ledger, phase entry: snapshot every input line by value.
    # Formation must not mutate, duplicate, or lose ink; the exit audit
    # below verifies ownership uniqueness and immutability per group.
    _audit_before = snapshot_ink(lines)
    table_regions = table_regions or []
    # Stage 1 — provided tables are untouchable: parse their bboxes once.
    # Lines centered strictly inside never enter candidacy; rule segments
    # mid-pointed strictly inside never verify (that ink is the provided
    # table's own structure). Strictly inside only — shared borders stay.
    _reg_boxes: list[tuple] = []
    for _reg in table_regions:
        try:
            _rb = _reg.get("bbox") if isinstance(_reg, dict) else _reg
            _rb = tuple(float(v) for v in _rb)
        except (TypeError, ValueError, AttributeError):
            continue
        if len(_rb) == 4 and _rb[2] > _rb[0] and _rb[3] > _rb[1]:
            _reg_boxes.append(_rb)

    def _inside_reg(px: float, py: float) -> bool:
        for (_x0, _y0, _x1, _y1) in _reg_boxes:
            if _x0 < px < _x1 and _y0 < py < _y1:
                return True
        return False
    # Segment vector helpers (lazy: segment imports this module at top).
    from learning_platform.pipeline.document.segment import (
        _horizontal_rules,
        _line_med_h,
        _stitch_h,
        _stitch_v,
        _vertical_rules,
    )
    # No profile snap: derive from the page's own line heights (column
    # x-proximity at the scale of a line step, never absolute points).
    snap = float(col_snap) if col_snap and col_snap > 0 else _line_med_h(*lines) or 0.0
    if h_rules is None or v_rules is None:
        if page is None:
            return []
        try:
            h_rules = _horizontal_rules(page)
            v_rules = _vertical_rules(page)
        except Exception:
            return []
    # Rect-drawn ruling counts: tables arrive as rect fragments
    # (a2_p16's frames are 430 're' rects, zero line strokes), and the
    # line-only rule census is blind to them. A rect's edges are rules
    # exactly like strokes (top/bottom run horizontal, sides run
    # vertical); closed rects can never self-verify below (shared
    # endpoints fail the strict-inside crossing), so only genuine grid
    # junctions — T and + crossings interior to both segments — admit.
    # No thickness gate: spanning is fractional, crossing topological.
    if page is not None:
        try:
            _rh, _rv = _rect_rule_edges(page)
            h_rules = list(h_rules or []) + _rh
            v_rules = list(v_rules or []) + _rv
        except Exception:  # noqa: BLE001 — strokes alone still verify
            pass
    # Stitch fragments into continuous runs: same-y H segments (Q1/Q2
    # dividers interleave in x-sort) and same-x V segments split by the
    # H joint must rejoin before spanning is measured.
    try:
        h_rules = _stitch_h(list(h_rules or []))
        v_rules = _stitch_v(list(v_rules or []))
    except Exception:
        pass
    # Stage 1 (rules): drop segments mid-pointed inside a provided region.
    # Their separators belong to that table; only outside ink may verify
    # a new grid. Border-riding segments survive (midpoint strictly inside
    # is the only test — no distance, no thickness).
    if _reg_boxes:
        try:
            h_rules = [r for r in (h_rules or [])
                       if not _inside_reg((float(r[0]) + float(r[2])) / 2.0,
                                          float(r[1]))]
            v_rules = [r for r in (v_rules or [])
                       if not _inside_reg(float(r[0]),
                                          (float(r[1]) + float(r[2])) / 2.0)]
        except Exception:  # noqa: BLE001 — keep unfiltered rules
            pass
    # Stage 1 (lines): lines owned by provided tables never propose.
    _tabled: set[int] = set()
    if _reg_boxes:
        for _ln in lines:
            try:
                _lcx = (float(_ln.bbox[0]) + float(_ln.bbox[2])) / 2.0
                _lcy = (float(_ln.bbox[1]) + float(_ln.bbox[3])) / 2.0
            except (TypeError, ValueError, IndexError):
                continue
            if _inside_reg(_lcx, _lcy):
                _tabled.add(id(_ln))

    # Stage 2 — frames next: grid rows run page-wide, but tables do
    # not — DD stubs and EE stubs sharing grid_row 11 must never meet in
    # one header. Lines partition by innermost containing border frame
    # (center strictly inside; ties go to the smallest frame); the rest
    # form the last pool with today's page-wide behavior. Pools share
    # the claimed set (single owner); frames run first in frame order.
    try:
        from learning_platform.pipeline.document.tables import (
            find_frame_boxes as _find_frames,
        )
        _all_frames = _find_frames(page) if page is not None else []
    except Exception:  # noqa: BLE001 — unframed behavior everywhere
        _all_frames = []
    _fr_boxes: list[tuple] = []
    for _f in (_all_frames or []):
        try:
            _fr_boxes.append(tuple(float(v) for v in _f.get("bbox", ())))
        except (TypeError, ValueError, AttributeError):
            continue
    _fr_boxes = [_b for _b in _fr_boxes if len(_b) == 4]
    _owner: dict[int, int] = {}
    for _ln in lines:
        if id(_ln) in _tabled:
            continue  # provided-table ink: already owned, never proposes
        try:
            _cx = (float(_ln.bbox[0]) + float(_ln.bbox[2])) / 2.0
            _cy = (float(_ln.bbox[1]) + float(_ln.bbox[3])) / 2.0
        except (TypeError, ValueError, IndexError):
            continue
        _best, _best_a = -1, None
        for _fi, (_x0, _y0, _x1, _y1) in enumerate(_fr_boxes):
            if _x0 < _cx < _x1 and _y0 < _cy < _y1:
                _a = (_x1 - _x0) * (_y1 - _y0)
                if _best_a is None or _a < _best_a:
                    _best, _best_a = _fi, _a
        if _best >= 0:
            _owner[id(_ln)] = _best
    _order: list[int] = sorted(
        set(_owner.values()), key=lambda _fi: (
            _fr_boxes[_fi][1], _fr_boxes[_fi][0]))
    _pools: list[list] = []
    for _fi in _order:
        _pool = [l for l in lines if _owner.get(id(l)) == _fi]
        if _pool:
            _pools.append(_pool)
    _pools.append([l for l in lines
                   if id(l) not in _owner and id(l) not in _tabled])
    out: list[tuple[MatrixedGroup, list]] = []
    claimed: set[int] = set()
    for _pool_lines in _pools:
        by_row: dict[int, list] = {}
        for ln in _pool_lines:
            r = int(getattr(ln, "grid_row", -1))
            if r >= 0:
                by_row.setdefault(r, []).append(ln)
        if not by_row:
            continue

        def _cols_of(lns: list) -> list[int]:
            return sorted({int(getattr(ln, "grid_col", -1)) for ln in lns
                           if int(getattr(ln, "grid_col", -1)) >= 0})

        def _x_center_for(col_id: int, lns: list) -> float | None:
            xs = [ln.bbox[0] for ln in lns
                  if int(getattr(ln, "grid_col", -1)) == col_id]
            return (sum(xs) / len(xs)) if xs else None

        # Stage 3 — ruled grids: every structurally aligned row is a
        # candidate. Header depth is inferred from contiguous row evidence,
        # rather than discarding a fixed number of leading rows.
        headers: list[tuple[int, list[int], list, list]] = []
        for r in sorted(by_row.keys()):
            lns = by_row[r]
            if not all(_stub_ok(ln) for ln in lns):
                continue
            cols = _cols_of(lns)
            # Header may split across two adjacent grid rows (page8:
            # 'Desired Constant' above 'Quantity Equation (Known) Measured').
            # Absorb the row above when it holds >=2 stubs sharing bands.
            pre: list = []
            pr = r - 1
            if pr in by_row:
                plns = by_row[pr]
                if (all(_stub_ok(ln) for ln in plns)
                        and not any(id(ln) in claimed for ln in plns)):
                    pcols = _cols_of(plns)
                    shared_pre = sum(
                        1 for c in pcols
                        if c in cols or any(
                            abs((_x_center_for(c, plns) or 0.0)
                                - (_x_center_for(c0, lns) or 0.0)) <= snap
                            for c0 in cols
                            if _x_center_for(c, plns) is not None
                            and _x_center_for(c0, lns) is not None))
                    if shared_pre >= 1:
                        pre = list(plns)
                        cols = sorted(set(cols) | set(pcols))
            headers.append((r, cols, pre + list(lns), pre))
        for header_row, cols0, row0, pre in headers:
            if any(id(ln) in claimed for ln in row0):
                continue
            # Contiguous data rows only (dr == 1): a sentence, bullet, or long
            # line closes the group — the body must not leak in (page8 Q stems).
            data_rows: list[int] = []
            r = header_row + 1
            while r in by_row:
                lns = by_row[r]
                if (not lns or len(lns) < 1
                        or not all(_stub_ok(ln) for ln in lns)):
                    break
                shared = 0
                for c in _cols_of(lns):
                    xc = _x_center_for(c, lns)
                    if xc is None:
                        continue
                    if c in cols0:
                        shared += 1
                        continue
                    for c0 in cols0:
                        xc0 = _x_center_for(c0, row0)
                        if xc0 is not None and abs(xc - xc0) <= snap:
                            shared += 1
                            break
                if shared < 1:
                    break
                if any(id(ln) in claimed for ln in lns):
                    break
                data_rows.append(r)
                r += 1
            cand_lines = list(row0)
            for dr in data_rows:
                cand_lines.extend(by_row[dr])
            try:
                cx0 = min(float(ln.bbox[0]) for ln in cand_lines)
                cy0 = min(float(ln.bbox[1]) for ln in cand_lines)
                cx1 = max(float(ln.bbox[2]) for ln in cand_lines)
                cy1 = max(float(ln.bbox[3]) for ln in cand_lines)
            except Exception:
                continue
            cand_bbox = (cx0, cy0, cx1, cy1)
            # Frame coverage is evidence only. A shallow inset grid can be a
            # form or a real table; preserve it for rule/content resolution.
            _frame_evidence = {}
            _owner_frame = None
            for _fb in _fr_boxes:
                if (_fb[0] < cx0 < _fb[2] and _fb[0] < cx1 < _fb[2]
                        and _fb[1] < cy0 < _fb[3] and _fb[1] < cy1 < _fb[3]):
                    _fa = (_fb[2] - _fb[0]) * (_fb[3] - _fb[1])
                    if _owner_frame is None or _fa < _owner_frame[0]:
                        _owner_frame = (_fa, _fb)
            if _owner_frame is not None:
                _, _fb = _owner_frame
                _fw = _fb[2] - _fb[0]
                _fh = _fb[3] - _fb[1]
                if _fw > 0 and _fh > 0:
                    _frame_evidence = {
                        "frame_coverage": round((cx1 - cx0) / _fw, 3),
                        "frame_height_coverage": round((cy1 - cy0) / _fh, 3),
                    }
                else:
                    _frame_evidence = {}
            # Backstop: a candidate straddling a provided region's edge
            # (lines outside, overlap within) is still that table's —
            # overlap with a verified lattice region vetoes.
            vetoed = False
            for reg in table_regions:
                try:
                    rb = reg.get("bbox") if isinstance(reg, dict) else reg
                    if rb is None:
                        continue
                    if not (float(rb[3]) < cy0 or float(rb[1]) > cy1):
                        # Same band: check x overlap too (fraction of candidate).
                        ov = (min(float(rb[2]), cx1) - max(float(rb[0]), cx0))
                        if ov > matrixed_overlap(cx1 - cx0):
                            vetoed = True
                            break
                except Exception:
                    continue
            if vetoed:
                # Preserve the diagnostic rather than letting a neighboring
                # native region erase candidate evidence.
                _frame_evidence = {**_frame_evidence, "overlap_conflict": True}
            _rules_verified = _rule_cross_verified(cand_bbox, h_rules or [], v_rules or [])
            if not _rules_verified:
                continue  # compatibility API still admits ruled groups only
            for ln in cand_lines:
                claimed.add(id(ln))
            # Build columns as distinct grid_col ids involved (sorted by x).
            all_cols = sorted(set(cols0) | {
                int(getattr(ln, "grid_col", -1)) for dr in data_rows
                for ln in by_row[dr] if int(getattr(ln, "grid_col", -1)) >= 0})
            x_bands: list[tuple[float, float]] = []
            col_to_idx: dict[int, int] = {}
            for c in all_cols:
                lns = [ln for ln in cand_lines if int(getattr(ln, "grid_col", -1)) == c]
                if not lns:
                    continue
                bx0 = min(float(ln.bbox[0]) for ln in lns)
                bx1 = max(float(ln.bbox[2]) for ln in lns)
                x_bands.append((bx0, bx1))
                col_to_idx[c] = len(x_bands) - 1
            grid_rows = (([header_row - 1] if pre else []) + [header_row]
                         + data_rows)
            row_bands = [(min(float(ln.bbox[1]) for ln in by_row[r]),
                          max(float(ln.bbox[3]) for ln in by_row[r]))
                         for r in grid_rows]
            cells: list[list[str]] = [["" for _ in x_bands] for _ in grid_rows]
            row_idx = {r: i for i, r in enumerate(grid_rows)}
            for ln in cand_lines:
                rr = int(getattr(ln, "grid_row", -1))
                cc = int(getattr(ln, "grid_col", -1))
                if rr not in row_idx:
                    continue
                ci = col_to_idx.get(cc)
                if ci is None:
                    xc = float(ln.bbox[0])
                    ci = min(range(len(x_bands)),
                             key=lambda i: abs(x_bands[i][0] - xc))
                    if abs(x_bands[ci][0] - xc) > snap:
                        continue
                ri = row_idx[rr]
                txt = ln.text.strip()
                cells[ri][ci] = (cells[ri][ci] + " " + txt).strip() if cells[ri][ci] else txt
            # Two-tier header: a split header row (page8 'Desired Constant'
            # above 'Quantity Equation (Known) Measured') merges per column
            # into the header row so the canonical table has no blank heads.
            if pre and len(cells) >= 2:
                merged_head = [
                    (cells[0][i] + " " + cells[1][i]).strip()
                    for i in range(len(x_bands))
                ]
                cells = [merged_head] + cells[2:]
                grid_rows = grid_rows[1:]
                row_bands = row_bands[1:]
            try:
                bx0 = min(b[0] for b in x_bands)
                bx1 = max(b[1] for b in x_bands)
                by0 = min(b[0] for b in row_bands)
                by1 = max(b[1] for b in row_bands)
            except Exception:
                bx0, bx1, by0, by1 = cx0, cx1, cy0, cy1
            group = MatrixedGroup(bbox=(bx0, by0, bx1, by1), x_bands=x_bands,
                                  grid_rows=grid_rows, row_bands=row_bands,
                                  cells=cells)
            group.audit.setdefault("classification", {})
            group.audit["classification"].update({
                "header_depth": len(grid_rows) - len(data_rows),
                "header_inferred": bool(pre),
                "diagnostics": ([] if pre else ["header-depth-fallback"]),
                **_frame_evidence,
            })
            out.append((group, cand_lines))
    # Ink ledger, formation phase: every candidate line has exactly
    # one owner (no double-claim across groups) and no line was
    # mutated while grouping (bbox/text identity = NORTH stays
    # NORTH). Cells text always covers every candidate here:
    # placement keys (grid_row in grid_rows, grid_col in all_cols)
    # hold for all candidates by construction, so the defensive
    # `continue`s above cannot drop ink — the audit confirms it
    # empirically per group.
    try:
        _seen: dict = {}
        for _g, _cl in out:
            for _ln in _cl or []:
                try:
                    _seen.setdefault(id(_ln), []).append(_g)
                except Exception:  # noqa: BLE001 — unhashable leaf
                    continue
        for _g, _cl in out:
            _rep = audit_ink(snapshot_ink(_cl),
                             {"claimed": list(_cl or [])})
            for _ln in _cl or []:
                try:
                    if len(_seen.get(id(_ln), [])) > 1:
                        _rep["duplicates"].append(
                            {"at": "formation", **_ink_tag(_ln)})
                except Exception:  # noqa: BLE001 — keep the report
                    continue
            for _lid, (_bb, _tx, _sp) in _audit_before.items():
                _found = next(
                    (_l for _g2, _cl2 in out for _l in (_cl2 or [])
                     if id(_l) == _lid), None)
                if _found is not None and any(
                        _found is _l for _l in (_cl or [])):
                    try:
                        _bb2 = tuple(float(v) for v in _found.bbox)
                        _bb2 = _bb2 if len(_bb2) == 4 else None
                    except (TypeError, ValueError, IndexError,
                            AttributeError):
                        _bb2 = None
                    try:
                        _tx2 = str(_found.text or "")
                    except (TypeError, AttributeError):
                        _tx2 = ""
                    if _bb2 != _bb or _tx2 != _tx:
                        _rep["moved"].append(
                            {"at": "formation", **_ink_tag(_found)})
            _rep["clean"] = not any(_rep[k] for k in
                                    ("unowned", "duplicates", "foreign",
                                     "scattered", "moved",
                                     "span_missing"))
            try:
                _g.audit["formation"] = _rep
            except (TypeError, AttributeError):
                pass
    except Exception:  # noqa: BLE001 — ledger never blocks formation
        pass
    # Stage 4 — lineless last: no formation here. Candidates without
    # dividing rules were already dropped at verification above; text
    # alone never verifies. Single-column stacks belong to the rowonly
    # path downstream — this function returns ruled grids only.
    return out


def _mg_interior_verticals(bbox, v_rules) -> bool:
    """True when a vertical rule crosses the group's middle strictly inside.

    Frame edges ride the bbox boundary (strict inequality excludes them);
    only a divider crossing the vertical middle counts. A short tick that
    never spans the middle is debris, not a column separator.
    """
    try:
        gx0, gy0, gx1, gy1 = (float(v) for v in bbox)
    except (TypeError, ValueError):
        return True  # unknown geometry: keep the verified grid
    if gx1 <= gx0 or gy1 <= gy0:
        return True
    midy = (gy0 + gy1) / 2.0
    for rule in v_rules or []:
        try:
            x, y0, y1 = float(rule[0]), float(rule[1]), float(rule[2])
        except (TypeError, ValueError, IndexError):
            continue
        if gx0 < x < gx1 and y0 < midy < y1:
            return True
    return False


def _rule_levels(h_rules, bx0: float, bx1: float) -> list[float]:
    """Rule y-levels with a midpoint inside the group x-range.

    Levels cluster by the rules' own thickness (data's print weight, no
    constant): coincident sub-rules from tiled underlines share a level.
    """
    ys: list[tuple[float, float]] = []
    for rule in h_rules or []:
        try:
            x0, y, x1, th = (float(rule[0]), float(rule[1]),
                             float(rule[2]), float(rule[3]))
        except (TypeError, ValueError, IndexError):
            continue
        if bx0 <= (x0 + x1) / 2.0 <= bx1:
            ys.append((y, max(th, 0.0)))
    ys.sort()
    levels: list[float] = []
    for y, th in ys:
        if levels and abs(y - levels[-1]) <= max(th, 0.0):
            continue
        levels.append(y)
    return levels


def _comma_join_boxes(boxes: list) -> list:
    """Merge daylight runs bridged by a bare comma (intra-cell pair joiner).

    's , s-'-style unit pairs print daylight around the comma, but the
    comma proves one cell — punctuation never starts a column, so a
    lone comma run unconditionally joins its neighbors (no distance
    gate: the gutter consensus, not a threshold, decides columns).
    Unions keep every span (ink conservation).
    """
    runs = sorted(boxes, key=lambda t: (t[0], t[1]))
    out: list = []
    i = 0
    while i < len(runs):
        x0, x1, members = runs[i]
        if len(members) == 1 and (getattr(members[0], "text", "") or "").strip() == ",":
            if out and i + 1 < len(runs):
                px0, px1, pm = out[-1]
                nx0, nx1, nm = runs[i + 1]
                out[-1] = (px0, nx1, pm + members + nm)
                i += 2
                continue
            if out:
                px0, px1, pm = out[-1]
                out[-1] = (px0, x1, pm + members)
                i += 1
                continue
            if i + 1 < len(runs):
                nx0, nx1, nm = runs[i + 1]
                out.append((x0, nx1, members + nm))
                i += 2
                continue
        out.append((x0, x1, members))
        i += 1
    return out


def _trim_empty_edge_levels(levels, lo_li, hi_li, pool, center_y):
    """Shrink a level window past outer intervals holding no usable ink.

    Pure helper for the edge-chrome rule: a leading/trailing rule with
    no ink before the next rule is frame chrome, not a table row.
    Returns (lo, hi) level indices; NaN centers never count as ink.
    Callers keep bands aligned by level index, never by position.
    """
    import math

    _centers = []
    for ln in pool:
        try:
            cy = float(center_y(ln))
        except (TypeError, ValueError):
            continue
        if not math.isnan(cy):
            _centers.append(cy)
    if not _centers:
        return lo_li, hi_li  # no usable positions: unknown, not empty

    def _has_ink(a, b):
        return any(a < cy <= b for cy in _centers)

    lo, hi = lo_li, hi_li
    while lo + 1 < hi and not _has_ink(levels[lo], levels[lo + 1]):
        lo += 1
    while hi - 1 > lo and not _has_ink(levels[hi - 1], levels[hi]):
        hi -= 1
    return lo, hi


def _refit_levels(page, h_rules):
    """Rect-aware stitched horizontals for end-to-end row detection.

    Builder-internal: the caller passes the page, never mechanics.
    Stroked rules plus rect-drawn edges (gridded frames rule in rects),
    stitched into continuous runs. Falls back to the passed rules when
    the vector layer is unavailable.
    """
    try:
        if page is None:
            return list(h_rules or [])
        from learning_platform.pipeline.document.segment import (
            _horizontal_rules,
            _stitch_h,
        )
        _raw = _horizontal_rules(page)
        _rh, _ = _rect_rule_edges(page)
        return _stitch_h(list(_raw or []) + list(_rh or []))
    except Exception:  # noqa: BLE001 — passed rules still refit
        return list(h_rules or [])


def _split_cell(cell_lines, cell_bbox, v_runs=None, h_runs=None,
                width=None, axis="x"):
    """Split one cell into ordered sub-cells (vertical or horizontal).

    The document equivalent of selecting a cell and splitting it: the
    common logic for columns and cells, axis-parameterized. Takes the
    cell's lines plus the container bbox; aligns every column/row
    candidate covering that bbox — physical (rule runs) and inferred
    (text bands) — via the shared `build_page_grid` verdict with the
    same 3-space gap. Returns ordered item lists (left-to-right for
    axis="x", top-to-bottom for "y", lines top-down within an item),
    or None to pool. Pure function of bboxes; never mutates; every
    usable input line lands in exactly one item (conservation is
    structural). Doubt pools: any failed gate returns None.
    """
    if axis not in ("x", "y"):
        return None
    try:
        _ls = [ln for ln in (cell_lines or [])
               if (getattr(ln, "text", "") or "").strip()]
    except TypeError:
        return None
    if len(_ls) < 2:
        return None
    _boxes = []
    for ln in _ls:
        try:
            _b = tuple(float(v) for v in ln.bbox)
        except (TypeError, ValueError, IndexError, AttributeError):
            return None
        if len(_b) != 4 or _b[2] <= _b[0] or _b[3] <= _b[1]:
            return None
        _boxes.append(_b)
    try:
        _cx0, _cy0, _cx1, _cy1 = (float(v) for v in cell_bbox)
    except (TypeError, ValueError):
        return None
    if _cx1 <= _cx0 or _cy1 <= _cy0:
        return None
    try:
        from learning_platform.pipeline.document.tables import (
            _line_roles as _roles,
        )
        from learning_platform.pipeline.document.tables import (
            _shared_band as _frag_band,
        )
        from learning_platform.pipeline.document.tables import (
            _x_touch as _frag_touch,
        )
    except Exception:  # noqa: BLE001 — no trigger geometry: pool
        return None
    # Space unit: median inter-word gap measured from the cell's own
    # spans (same-baseline word boxes, then inter-span gaps). No
    # measurable gap anywhere -> the bar cannot be computed -> pool.
    # Never estimated, never inherited.
    _sgaps: list = []
    for ln in _ls:
        try:
            _sps = list(getattr(ln, "spans", None) or [])
        except (TypeError, AttributeError):
            continue
        for _sp in _sps:
            _wx: list = []
            for _w in (getattr(_sp, "word_boxes", None) or []):
                try:
                    # word_boxes entries are [text, x0, y0, x1, y1].
                    _wx.append((float(_w[1]), float(_w[2]),
                                float(_w[3]), float(_w[4])))
                except (TypeError, ValueError, IndexError, AttributeError):
                    continue
            for _a, _b in zip(_wx, _wx[1:]):
                _g = _b[0] - _a[2]
                if _g > 0:
                    _sgaps.append(_g)
        _sboxes = []
        for _sp in _sps:
            try:
                _sb = tuple(float(v) for v in _sp.bbox)
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
            if len(_sb) == 4 and _sb[2] > _sb[0] and _sb[3] > _sb[1]:
                _sboxes.append(_sb)
        _sboxes.sort(key=lambda b: (b[0], b[1]))
        for _a, _b in zip(_sboxes, _sboxes[1:]):
            _g = _b[0] - _a[2]
            if _g > 0:
                _sgaps.append(_g)
    _sgaps.sort()
    _space = _sgaps[len(_sgaps) // 2] if _sgaps else None
    # Heights per line (own scale); unmeasurable line -> pool whole.
    _hs: list = [_b[3] - _b[1] for _b in _boxes]
    try:
        _roles_of = [_roles(ln) for ln in _ls]
    except (TypeError, AttributeError):
        return None
    _has_bar = [bool(getattr(ln, "bars", None)) for ln in _ls]

    # Atomic components: connected closure over trigger edges (join
    # trigger: shared band + x-touch + role asymmetry, bar vetoes)
    # and ink edges (axis-aware overlap/touch: a cut cannot pass
    # through shared ink). Bar-bound lines never trigger-merge.
    _parent = list(range(len(_ls)))

    def _find(a: int) -> int:
        while _parent[a] != a:
            _parent[a] = _parent[_parent[a]]
            a = _parent[a]
        return a

    def _union(a: int, b: int) -> None:
        _ra, _rb = _find(a), _find(b)
        if _ra != _rb:
            _parent[_rb] = _ra

    for _i in range(len(_ls)):
        for _j in range(_i + 1, len(_ls)):
            _bi, _bj = _boxes[_i], _boxes[_j]
            if axis == "x":
                _ink = min(_bi[2], _bj[2]) - max(_bi[0], _bj[0]) > 0 or (
                    _bj[0] - _bi[2] <= 0 and _bi[0] - _bj[2] <= 0)
            else:
                _ink = min(_bi[3], _bj[3]) - max(_bi[1], _bj[1]) > 0 or (
                    _bj[1] - _bi[3] <= 0 and _bi[1] - _bj[3] <= 0)
            if _ink:
                _union(_i, _j)
                continue
            if axis == "x" and not _has_bar[_i] and not _has_bar[_j]:
                try:
                    _ok = ((_frag_band(_ls[_i], _ls[_j])
                            and _frag_touch(_ls[_i], _ls[_j])
                            and ((_roles_of[_i][0] and _roles_of[_j][1])
                                 or (_roles_of[_j][0]
                                     and _roles_of[_i][1]))))
                except (TypeError, AttributeError):
                    _ok = False
                if _ok:
                    _union(_i, _j)
    # Bar binding (axis=y only): a sub-width horizontal run strictly
    # between two lines' y-spans, x-overlapping both, binds them into
    # one atom (fraction assembly owns the ink). Full-width runs are
    # author dividers, handled at the divider stage, never binders.
    _bound_runs: set = set()
    if axis == "y":
        for _ri, _rv in enumerate(h_runs or []):
            try:
                _hx0, _hy0, _hx1, _hy1 = (float(v) for v in _rv)
            except (TypeError, ValueError, IndexError):
                continue
            _rax, _rbx = min(_hx0, _hx1), max(_hx0, _hx1)
            _ray, _rby = min(_hy0, _hy1), max(_hy0, _hy1)
            if _rax <= _cx0 and _rbx >= _cx1:
                continue  # full-width divider: divider stage, not binder
            # The bar binds the pair whose inter-line gap contains it —
            # exactly one gap, else it is not a binder (a bar spanning
            # several gaps crosses ink: the divider stage judges that).
            _ysorted = sorted(range(len(_ls)),
                              key=lambda i: (_boxes[i][1], _boxes[i][0]))
            _fits = []
            for _k in range(len(_ysorted) - 1):
                _pa = _boxes[_ysorted[_k]]
                _qa = _boxes[_ysorted[_k + 1]]
                if _pa[3] < _ray and _rby < _qa[1]:
                    _fits.append((_ysorted[_k], _ysorted[_k + 1]))
            if len(_fits) != 1:
                continue
            _pi, _qi = _fits[0]
            _pa, _qa = _boxes[_pi], _boxes[_qi]
            if (_pa[0] < _rbx and _rax < _pa[2]
                    and _qa[0] < _rbx and _rax < _qa[2]):
                _union(_pi, _qi)
                _bound_runs.add(_ri)
    _comps: dict = {}
    for _i, ln in enumerate(_ls):
        _comps.setdefault(_find(_i), []).append(_i)
    _groups = list(_comps.values())
    if len(_groups) < 2:
        return None  # one atom: no boundary can exist inside it
    # Component ink spans + per-component median heights.
    _cspan = []
    _cmed = []
    for _g in _groups:
        _xs0 = min(_boxes[_i][0] for _i in _g)
        _xs1 = max(_boxes[_i][2] for _i in _g)
        _ys0 = min(_boxes[_i][1] for _i in _g)
        _ys1 = max(_boxes[_i][3] for _i in _g)
        _cspan.append((_xs0, _ys0, _xs1, _ys1))
        _sh = sorted(_hs[_i] for _i in _g)
        _cmed.append(_sh[len(_sh) // 2])
    # Gap identification first: maximal ink-free intervals between
    # consecutive component spans along the split axis. Touching or
    # overlapping spans share no gap.
    _order = sorted(range(len(_groups)),
                    key=lambda i: (_cspan[i][0 if axis == "x" else 1],
                                   _cspan[i][2 if axis == "x" else 3]))
    _gaps: list = []  # (lo, hi, left_group_pos, right_group_pos)
    for _k in range(len(_order) - 1):
        _a = _cspan[_order[_k]]
        _b = _cspan[_order[_k + 1]]
        if axis == "x":
            _lo, _hi = _a[2], _b[0]
        else:
            _lo, _hi = _a[3], _b[1]
        if _hi > _lo:
            _gaps.append((_lo, _hi, _k, _k + 1))
    # No-gap is unreachable with 2+ components (touching spans merge),
    # so any gap list here is non-empty by construction.
    # The bar, per gap, in the neighbors' own units. Axis x: 3 measured
    # spaces (cell-wide unit — spaces don't vary by component). Axis y:
    # 3 x min of the two neighbors' line-height medians (local scale:
    # non-uniform rows never borrow each other's units).
    _valid: list = []
    if axis == "x":
        if _space is None or _space <= 0:
            return None
        _bar = 3.0 * _space
        _valid = [(lo, hi, a, b) for (lo, hi, a, b) in _gaps
                  if hi - lo >= _bar]
    else:
        for (lo, hi, a, b) in _gaps:
            _unit = min(_cmed[_order[a]], _cmed[_order[b]])
            if _unit > 0 and hi - lo >= 3.0 * _unit:
                _valid.append((lo, hi, a, b))
    if not _valid:
        return None
    # Lineup: the two sides of a boundary must share vertical (axis=x)
    # or horizontal (axis=y) territory — bounding-span overlap, so an
    # embracing stack counts while diagonal strays pool.
    def _side_span(idxs, ax: int):
        if ax == 0:  # y-extent of components left/right of an x-gap
            return (min(_cspan[i][1] for i in idxs),
                    max(_cspan[i][3] for i in idxs))
        return (min(_cspan[i][0] for i in idxs),
                max(_cspan[i][2] for i in idxs))

    _kept: list = []
    for (lo, hi, a, b) in _valid:
        _left = [_order[k] for k in range(a + 1)]
        _right = [_order[k] for k in range(b, len(_order))]
        if axis == "x":
            _l0, _l1 = _side_span(_left, 0)
            _r0, _r1 = _side_span(_right, 0)
        else:
            _l0, _l1 = _side_span(_left, 1)
            _r0, _r1 = _side_span(_right, 1)
        if max(_l0, _r0) < min(_l1, _r1):
            _kept.append((lo, hi, a, b))
    if not _kept:
        return None
    # Shared-verdict cross-check, same 3-space gap: the verdict's
    # boundaries must include every validated gap boundary (it refines,
    # never contradicts — ink gaps always exceed their left-edge gaps,
    # so under-splitting a validated boundary is impossible; extra
    # verdict splits inside a group are refinement, discarded).
    try:
        from learning_platform.pipeline.document.grid import (
            build_page_grid as _shared_grid,
        )
        from learning_platform.pipeline.document.grid import (
            row_bands as _shared_rows,
        )
    except Exception:  # noqa: BLE001 — no shared logic: pool
        return None
    try:
        _w = float(width) if width and float(width) > 0 else _cx1 - _cx0
        # Verdict runs on the shared logic's native input — line boxes,
        # never unions (a union box inflates the verdict's own height
        # tolerance and smears the bands it is meant to check).
        if axis == "x":
            _bw = 3.0 * _space if _space and _space > 0 else None
            _g = _shared_grid(_boxes, _w, gap=_bw)
            if len(_g.col_id) != len(_ls):
                return None
            _vpart = list(_g.col_id)
        else:
            _vrows = _shared_rows(_boxes)
            _vpart = [-1] * len(_ls)
            for _ri, _rr in enumerate(_vrows):
                for _ii in _rr:
                    try:
                        _vpart[int(_ii)] = _ri
                    except (TypeError, ValueError, IndexError):
                        return None
            if any(v < 0 for v in _vpart):
                return None
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    # Containment: every component's ink must sit fully inside the
    # container on both axes. A line whose ink mostly lives outside
    # the cell's address cannot be subdivided into it — the address is
    # wrong for that line, and splitting would misaddress it. (Homing
    # puts a line here by left edge; containment verifies the rest of
    # it belongs too. Touching the edge counts as inside.)
    for (_xs0, _ys0, _xs1, _ys1) in _cspan:
        if _xs0 < _cx0 or _xs1 > _cx1 or _ys0 < _cy0 or _ys1 > _cy1:
            return None
    # Boundary validation: group components by validated gaps; every
    # verdict boundary inside a gap-group is refinement (kept out);
    # any verdict band straddling a validated gap is contradiction.
    _cuts = sorted({a + 1 for (_, _, a, _) in _kept})
    _bounds = [0] + _cuts + [len(_order)]
    _final: list = []
    for _s, _e in zip(_bounds, _bounds[1:]):
        _final.append([_order[k] for k in range(_s, _e)])
    for (_lo, _hi, _a, _b) in _kept:
        # Per-line verdict ids (the shared logic sees lines, not unions):
        # no validated gap may be straddled by one verdict band.
        # Extra verdict splits inside a gap-group are refinement,
        # discarded — the gaps rule.
        _vl = {_vpart[_i] for k in range(_a + 1) for _i in _groups[_order[k]]}
        _vr = {_vpart[_i] for k in range(_b, len(_order))
               for _i in _groups[_order[k]]}
        if _vl & _vr:
            return None  # verdict straddles a validated gap
    # Divider check. Axis x: a vertical run strictly inside component
    # ink (with vertical overlap) contradicts the verdict -> pool; runs
    # coinciding with validated gaps (or outside ink) support/are
    # ignored. Touching an edge is not inside. Axis y: full-width runs
    # (spanning the container) support splits from validated gaps and
    # veto when strictly inside component ink; sub-width runs bound
    # stacks at component time (consumed above) — a leftover sub-width
    # run strictly inside component ink vetoes as conflicting ink.
    # Own-height scale: _hs holds validated positive heights, so min()
    # cannot fail (no fallback — an empty/missing unit would itself be
    # a bug, not a pool case).
    _minh = min(_hs)
    if axis == "x":
        for _rv in (v_runs or []):
            try:
                _rx0, _ry0, _rx1, _ry1 = (float(v) for v in _rv)
            except (TypeError, ValueError, IndexError):
                continue
            _rax, _rbx = min(_rx0, _rx1), max(_rx0, _rx1)
            _ray, _rby = min(_ry0, _ry1), max(_ry0, _ry1)
            if _minh > 0 and _rbx - _rax > _minh / 2.0:
                continue  # not divider-scale at this ink size
            if _ray >= _cy1 or _rby <= _cy0:
                continue
            _rx = (_rax + _rbx) / 2.0
            if _rx <= _cx0 or _rx >= _cx1:
                continue
            for (_xs0, _ys0, _xs1, _ys1) in _cspan:
                if _rby <= _ys0 or _ray >= _ys1:
                    continue
                if _xs0 < _rx < _xs1:
                    return None  # crosses component ink: conflict
    else:
        for _ri, _rv in enumerate(h_runs or []):
            if _ri in _bound_runs:
                continue  # consumed as binder at component time
            try:
                _hx0, _hy0, _hx1, _hy1 = (float(v) for v in _rv)
            except (TypeError, ValueError, IndexError):
                continue
            _rax, _rbx = min(_hx0, _hx1), max(_hx0, _hx1)
            _ray, _rby = min(_hy0, _hy1), max(_hy0, _hy1)
            if _rax <= _cx0 and _rbx >= _cx1:
                continue  # full-width divider: support, never force
            for (_xs0, _ys0, _xs1, _ys1) in _cspan:
                if _rbx <= _xs0 or _rax >= _xs1:
                    continue
                if _ys0 < (_ray + _rby) / 2.0 < _ys1:
                    return None  # crosses component ink: conflict
    # Emit, ordered; conservation is structural (groups partition lines).
    _order_final = sorted(range(len(_final)),
                          key=lambda i: min(_cspan[g][0 if axis == "x"
                                                    else 1]
                                            for g in _final[i]))
    out = []
    for _fi in _order_final:
        _ils = sorted((_i for _gi in _final[_fi] for _i in _groups[_gi]),
                      key=lambda i: (_boxes[i][1], _boxes[i][0]))
        out.append([_ls[_i] for _i in _ils])
    return out


def _split_cell_columns(block, v_rules=None, width=None) -> bool:
    """Vertical cell split for matrixed groups (write-back).

    Per existing cell address (current `grid_row` × band): the cell's
    lines go through `_split_cell` (axis="x"); validated splits are
    stored as explicit box numbers (grid_row, band, sub_index) on
    `mg.cell_items`. Pooled cells get no entry (absence = pooled).
    No row-based processing here — no track union, no `grid_row`
    restamping, no `row_spans`; grid dims, stamps, and bands stay
    byte-identical. Per-cell atomicity: a cell validates whole before
    anything is written, and any exception pools that cell — never a
    partial item, never a cross-cell move. Returns True when at least
    one cell split, else False.
    """
    mg = getattr(block, "matrixed_group", None)
    if mg is None:
        return False
    try:
        _slots = []
        for _x in (mg.x_bands or []):
            _s = tuple(float(v) for v in _x)
            if len(_s) != 2:
                return False
            _slots.append(_s)
        slots = _slots
    except (TypeError, ValueError):
        return False
    if not slots:
        return False
    try:
        bx0, by0, bx1, by1 = (float(v) for v in mg.bbox)
    except (TypeError, ValueError):
        return False
    if bx1 <= bx0 or by1 <= by0:
        return False
    try:
        _rows = list(mg.grid_rows or [])
        _rbands = list(mg.row_bands or [])
        _aligned = (len(_rows) == len(_rbands) and len(_rows) > 0)
    except (TypeError, ValueError, AttributeError):
        _aligned = False
    # Home usable lines by (grid_row stamp, left-edge band) — the shared
    # convention with emit/driver slot homing; straddlers take the
    # nearest band so every usable line lands exactly once.
    _cells: dict = {}
    for ln in (getattr(block, "lines", None) or []):
        try:
            _tx = ln.text
        except AttributeError:
            continue
        if not (_tx or "").strip():
            continue
        try:
            _lb = tuple(float(v) for v in ln.bbox)
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        if len(_lb) != 4 or _lb[2] <= _lb[0] or _lb[3] <= _lb[1]:
            continue
        try:
            _ri = int(getattr(ln, "grid_row", -99))
        except (TypeError, ValueError):
            continue
        _lx = _lb[0]
        _best, _bd = -1, None
        for _ci, (_a, _z) in enumerate(slots):
            _gap = 0.0 if _a <= _lx <= _z else min(abs(_lx - _a),
                                                   abs(_lx - _z))
            if _bd is None or _gap < _bd:
                _best, _bd = _ci, _gap
        _cells.setdefault((_ri, _best), []).append(ln)
    if not _cells:
        return False
    # Ink ledger, split-phase entry: every homed line by value. Lines
    # of cells that split must land whole in cell_items (span-traced
    # when _split_cell fragments); lines of pooled cells must remain
    # untouched in the block. No relocation, no mutation, no loss.
    _split_before = snapshot_ink(
        [ln for _ls in _cells.values() for ln in _ls])
    _fired = False
    _split_src: dict = {}
    _call_entries: dict = {}
    _split_boxes: dict = {}
    for (_ri, _ci), _ls in sorted(_cells.items()):
        _a, _z = slots[_ci]
        if _aligned:
            try:
                _k = _rows.index(_ri)
                _y0, _y1 = (float(v) for v in _rbands[_k])
            except (ValueError, TypeError, IndexError):
                _y0, _y1 = by0, by1
        else:
            _y0, _y1 = by0, by1
        try:
            _items = _split_cell(_ls, (_a, _y0, _z, _y1),
                                 v_runs=v_rules, width=width, axis="x")
        except Exception:  # noqa: BLE001 — that cell pools, rest continue
            continue
        if not _items:
            continue
        # Build the cell's entries completely before touching the
        # store: a cell lands whole or not at all, never partial.
        _entries = {(int(_ri), int(_ci), int(_si)): list(_it)
                    for _si, _it in enumerate(_items)}
        _store = getattr(mg, "cell_items", None)
        if not isinstance(_store, dict):
            _store = {}
            mg.cell_items = _store
        _store.update(_entries)
        _split_src[(int(_ri), int(_ci))] = list(_ls)
        _call_entries.update(_entries)
        for _sk in _entries:
            _split_boxes[_sk] = (_a, _y0, _z, _y1)
        _fired = True
    # Ink ledger, split phase: audit this call's write-back, then the
    # pooled remainder. Report-only — return value and store untouched.
    try:
        _split_ids: set = set()
        for _ls in _split_src.values():
            for _ln in _ls:
                try:
                    _split_ids.add(id(_ln))
                except Exception:  # noqa: BLE001 — unhashable leaf
                    continue
        _rep = audit_ink(
            {k: v for k, v in _split_before.items() if k in _split_ids},
            dict(_call_entries), boxes=dict(_split_boxes),
            universe=list(_call_entries))
        try:
            _block_ids = {id(_ln) for _ln in
                          (getattr(block, "lines", None) or [])}
        except Exception:  # noqa: BLE001 — unreadable block lines
            _block_ids = set()
        for _lid, (_bb, _tx, _sp) in _split_before.items():
            if _lid in _split_ids:
                continue
            if _lid not in _block_ids:
                _rep["unowned"].append(
                    {"at": "pooled", "text": _tx[:40],
                     "bbox": list(_bb) if _bb else None})
        for _sk, _lns in _call_entries.items():
            for _ln in _lns or []:
                try:
                    _gr = int(getattr(_ln, "grid_row", -99))
                except (TypeError, ValueError):
                    _gr = -99
                try:
                    _lb = tuple(float(v) for v in _ln.bbox)
                except (TypeError, ValueError, IndexError,
                        AttributeError):
                    _lb = ()
                _box = _split_boxes.get(_sk, ())
                _overlaps = bool(_lb and _box and len(_lb) == 4
                                 and len(_box) == 4 and not (
                    _lb[2] <= _box[0] or _box[2] <= _lb[0]
                    or _lb[3] <= _box[1] or _box[3] <= _lb[1]))
                if _gr != int(_sk[0]) or not _overlaps:
                    _rep.setdefault("relocated", []).append(
                        {"at": _sk, **_ink_tag(_ln)})
        if _rep.get("relocated"):
            _rep["clean"] = False
        try:
            _audit_store = getattr(mg, "audit", None)
            if not isinstance(_audit_store, dict):
                _audit_store = {}
                mg.audit = _audit_store
            _audit_store["split"] = _rep
        except (TypeError, AttributeError):
            pass
    except Exception:  # noqa: BLE001 — ledger never blocks write-back
        pass
    return _fired


def _rebuild_inferred_grid(block, h_rules, h_raw, v_rules, layout, snap,
                          edge_tol, frames=None, page=None, table_limits=None) -> bool:
    """Rebuild a column-less matrixed group on data-consensus slots.

    Gate: ruled rows with zero interior verticals (columns have no ink).
    Framed tick-ruled tables gain per-row boundaries from left/right
    tick pairs at the frame borders (human-eye rows with no full-width
    ink). Line-cut grids happen only in this inferred stage, never in
    formation. The builder owns all mechanics: the caller passes the
    page, never rule plumbing.
    Row bands come from h-rule levels; slots from a global vertical-edge
    consensus over content boxes (never spaces); boxes land by
    containment, boundary-crossers become colspans, recurrent interior
    edges split sub-columns. Existing group ownership is authoritative;
    external lines require stable source identity, a non-conflicting owner,
    observed row-band membership, and distinct same-band evidence. No
    title/header role is inferred by position or cell-count heuristics. Two
    tolerances, both existing:
    snap (line-step scale) for frame/row checks, edge_tol (column-
    assign x snap) for boundary clustering. Returns True when rebuilt.
    """
    from learning_platform.pipeline.document import inferred_grid as _ig

    mg = getattr(block, "matrixed_group", None)
    if mg is None:
        return False
    try:
        bx0, by0, bx1, by1 = (float(v) for v in mg.bbox)
    except (TypeError, ValueError):
        return False
    if _mg_interior_verticals(mg.bbox, v_rules):
        return False  # real grid: the verified bands stand
    try:
        tol = float(snap) if snap and float(snap) > 0 else 0.0
        edge_tol = float(edge_tol) if edge_tol and float(edge_tol) > 0 else 0.0
    except (TypeError, ValueError):
        tol, edge_tol = 0.0, 0.0
    if tol <= 0 or edge_tol <= 0:
        return False
    # Home frame first: border frames scope every ink decision below
    # (rect levels, tick pairs, pull-in bounds). Needs only the group
    # center — no line state.
    _home = None
    try:
        _gcx = (float(bx0) + float(bx1)) / 2.0
        _gcy = (float(by0) + float(by1)) / 2.0
        _best_a = None
        for _f in (frames or []):
            try:
                _fb = _f.get("bbox", ())
                _x0, _y0, _x1, _y1 = (float(v) for v in _fb)
            except (TypeError, ValueError, AttributeError):
                continue
            if _x0 < _gcx < _x1 and _y0 < _gcy < _y1:
                _a = (_x1 - _x0) * (_y1 - _y0)
                if _best_a is None or _a < _best_a:
                    _best_a, _home = _a, (_x0, _y0, _x1, _y1)
    except (TypeError, ValueError):
        _home = None
    levels = _rule_levels(h_rules, bx0, bx1)
    # Rect-drawn full rules (framed only): the stroke census is blind to
    # rect ink, but a rect edge spanning the group end to end is a row
    # boundary by the same idiom. Midpoint must sit in the group x-range
    # (same filter as _rule_levels); cover is measured against the group
    # width itself. Unframed tables keep stroke-only levels.
    if _home is not None:
        try:
            _hfull = _refit_levels(page, h_rules)
            _rex = rule_cross_edge(bx1 - bx0)
            for r in (_hfull or []):
                try:
                    _ex0, _ey, _ex1, _ert = (float(r[0]), float(r[1]),
                                              float(r[2]), float(r[3]))
                except (TypeError, ValueError, IndexError):
                    continue
                if not (bx0 <= (_ex0 + _ex1) / 2.0 <= bx1):
                    continue
                if _ex0 <= bx0 + _rex and _ex1 >= bx1 - _rex:
                    if all(abs(_ey - _e) > max(_ert, 0.0)
                           for _e in levels):
                        levels.append(_ey)
            levels.sort()
        except Exception:
            pass
    if len(levels) < 2:
        return False
    # Bottom edge: content past the last rule (luminous intensity) has no
    # closing rule. The verified group's own extent bounds the table —
    # that bbox survived rule verification and furniture vetoes already.
    if by1 > levels[-1]:
        levels = list(levels) + [by1]

    def _center_y(ln) -> float:
        try:
            return (float(ln.bbox[1]) + float(ln.bbox[3])) / 2.0
        except (TypeError, IndexError):
            return float("nan")

    def _center_x(ln) -> float:
        try:
            return (float(ln.bbox[0]) + float(ln.bbox[2])) / 2.0
        except (TypeError, IndexError):
            return float("nan")

    def _usable(ln) -> bool:
        try:
            if not (ln.text or "").strip():
                return False
        except AttributeError:
            return False
        if getattr(ln, "furniture_role", "none") != "none":
            return False
        cx = _center_x(ln)
        return bx0 <= cx <= bx1

    owned = [ln for ln in (block.lines or []) if _usable(ln)]
    def _line_source_ids(line) -> set[str]:
        identifiers: set[str] = set()
        reference = getattr(line, "source_reference", None)
        if isinstance(reference, str) and reference:
            identifiers.add(reference)
        for span in getattr(line, "spans", ()) or ():
            reference = getattr(
                getattr(span, "provenance", None), "source_reference", None
            )
            if isinstance(reference, str) and reference:
                identifiers.add(reference)
        return identifiers

    claimed_source_ids: set[str] = set()
    for column in layout.columns:
        for candidate_block in column.blocks:
            if candidate_block is block:
                continue
            if candidate_block.kind not in (BlockKind.MATRIXED_GROUP, BlockKind.TABLE):
                continue
            for candidate_line in candidate_block.lines or []:
                claimed_source_ids.update(_line_source_ids(candidate_line))

    # Admission is source-aware and row-band aware. A single external line is
    # ambiguous (caption, annotation, or sparse data) and remains in flow;
    # recovery requires multiple distinct source lines supporting the same
    # observed band, with no competing table owner. This is admission evidence,
    # not a title/header or data-row classification.
    candidate_rows: dict[int, list[tuple[object, object, set[str]]]] = {}
    _pull_kinds = (BlockKind.PROSE, BlockKind.HEADING, BlockKind.BULLET_LIST)
    for column in layout.columns:
        for candidate_block in column.blocks:
            if candidate_block is block or candidate_block.kind not in _pull_kinds:
                continue
            for line in candidate_block.lines or []:
                if not _usable(line):
                    continue
                source_ids = _line_source_ids(line)
                if not source_ids or source_ids & claimed_source_ids:
                    continue
                cy = _center_y(line)
                row_index = next(
                    (index for index in range(len(levels) - 1)
                     if levels[index] < cy <= levels[index + 1]),
                    None,
                )
                if row_index is not None:
                    candidate_rows.setdefault(row_index, []).append(
                        (candidate_block, line, source_ids)
                    )
    extra: list = []
    admitted_source_ids: set[str] = set()
    for candidates in candidate_rows.values():
        unique_ids = set().union(*(item[2] for item in candidates))
        if len(candidates) < 2 or len(unique_ids) != len(candidates):
            continue
        for candidate_block, line, source_ids in candidates:
            if source_ids & admitted_source_ids:
                continue
            if _home is not None:
                try:
                    cx = (float(line.bbox[0]) + float(line.bbox[2])) / 2.0
                except (TypeError, ValueError, IndexError):
                    continue
                if not (_home[0] < cx < _home[2]):
                    continue
            extra.append((candidate_block, line))
            admitted_source_ids.update(source_ids)
    mg.audit.setdefault("ownership", {}).update({
        "status": "source-identity-and-row-band",
        "external_recovery": "admitted-only-with-distinct-row-evidence",
        "admitted_lines": len(extra),
    })
    # Tick-pair rows (framed only): a short run touching the left frame
    # border plus a short run touching the right border at the same
    # height (within their own thickness) marks a row boundary the
    # level census cannot see. End-to-end runs are already leveled; the
    # pair height must sit inside the frame. Unframed tables, and
    # tables with no stroked levels at all, keep today's behavior.
    _tick_added: list[float] = []
    _tick_runs: list[tuple] = []
    if _home is not None and levels:
        try:
            _hfull = _refit_levels(page, h_rules)
            _ocx0 = min(float(ln.bbox[0]) for ln in owned)
            _ocx1 = max(float(ln.bbox[2]) for ln in owned)
            _oex = rule_cross_edge(_ocx1 - _ocx0)
            _tleft: list = []
            _tright: list = []
            for r in (_hfull or []):
                try:
                    _rx0, _ry, _rx1, _rth = (float(r[0]), float(r[1]),
                                             float(r[2]), float(r[3]))
                except (TypeError, ValueError, IndexError):
                    continue
                if not (_home[0] <= (_rx0 + _rx1) / 2.0 <= _home[2]):
                    continue
                if _rx0 <= _ocx0 + _oex and _rx1 >= _ocx1 - _oex:
                    continue  # end-to-end: already leveled
                _rt = max(_rth, 0.0)
                if _rx0 <= _home[0] + _rt:
                    _tleft.append((_rx0, _ry, _rx1, _rt))
                if _rx1 >= _home[2] - _rt:
                    _tright.append((_rx0, _ry, _rx1, _rt))
            for _lx0, _ly, _lx1, _lt in _tleft:
                for _rx0, _ry, _rx1, _rt in _tright:
                    _py = (_ly + _ry) / 2.0
                    if (abs(_ly - _ry) <= max(_lt, _rt, 0.0)
                            and _home[1] < _py < _home[3]
                            and all(abs(_py - _e) > max(_lt, _rt, 0.0)
                                    for _e in levels)):
                        levels.append(_py)
                        _tick_added.append(_py)
                        _tick_runs.append((_lx0, _ly, _lx1, _lt))
                        _tick_runs.append((_rx0, _ry, _rx1, _rt))
                        break
            levels.sort()
        except Exception:
            pass
    # Frame-clip: row levels outside the home frame belong to neighbors
    # (a neighboring frame's rule can share our x-range). Rows never
    # extend past the frame — relative positions stay true. Never
    # strands: fewer than two in-frame levels keeps today's levels.
    if _home is not None and len(levels) > 1:
        _clipped = [y for y in levels if _home[1] <= y <= _home[3]]
        if len(_clipped) >= 2:
            levels = _clipped
    pool = list(owned) + [ln for _, ln in extra]
    # Ink ledger, rebuild-phase entry: the working set by value.
    # Rebuild re-stamps grid_row (addresses, not position), fragments
    # multi-slot lines (span-traced), and transfers ownership — but
    # every pool character must land in new_lines exactly once, with
    # bbox/text identity preserved.
    _rebuild_before = snapshot_ink(pool)

    # ---- Clean-slate grid (user rule): end-to-end rules are the rows.
    # 1. TRUE ROWS: a level whose raw segments jointly cover the content
    #    width (chain test, edge_tol) is a row boundary, full stop. Rows
    #    split directly at those levels — no band/group/sub-row tiers.
    # 2. COLUMNS: global edge consensus over row contents (existing).
    # 3. PARTIALS: a non-boundary run spanning >=1 full slot width splits
    #    only the slots it covers (sub-rows); uncovered slots span with
    #    pooled ink. Runs contained in one slot (vincula, minus, ticks)
    #    are cell-internal — never a boundary.
    # 4. FRAME: outer levels bounding empty intervals are chrome.
    # Horizontal structure from lines (+slot geometry) only — ink never
    # creates or destroys a row.
    all_bands: list[list] = []
    all_bids: list[int] = []
    for i in range(1, len(levels)):
        members = [ln for ln in pool
                   if levels[i - 1] < _center_y(ln) <= levels[i]]
        if members:
            all_bands.append(members)
            all_bids.append(i - 1)
    if not all_bands:
        return False
    _span_xs: list[float] = []
    for members in all_bands:
        for ln in members:
            for s in ln.spans or []:
                if (s.text or "").strip():
                    try:
                        _span_xs.append(float(s.bbox[0]))
                        _span_xs.append(float(s.bbox[2]))
                    except (TypeError, IndexError):
                        continue
    if not _span_xs:
        return False
    _cx0, _cx1 = min(_span_xs), max(_span_xs)
    # Runs/segments per level (lines only): stitched runs plus the raw
    # tile segments behind them. Single source of truth for tile votes,
    # boundary tests and scoped splits below.
    _runs_at: dict[int, list] = {}
    _segs_at: dict[int, list] = {}
    for li in range(len(levels)):
        _ly = float(levels[li])
        _runs_at[li] = [r for r in (h_rules or [])
                        if abs(float(r[1]) - _ly) <= max(float(r[3]), 0.0)
                        and bx0 <= (float(r[0]) + float(r[2])) / 2.0 <= bx1]
        _ss: list[tuple[float, float]] = []
        for rule in h_raw or []:
            try:
                rx0, ry, rx1, rth = (float(rule[0]), float(rule[1]),
                                    float(rule[2]), float(rule[3]))
            except (TypeError, ValueError, IndexError):
                continue
            if rx1 - rx0 <= 0:
                continue
            if abs(ry - _ly) > max(rth, 0.0):
                continue
            if not (bx0 <= (rx0 + rx1) / 2.0 <= bx1):
                continue
            _ss.append((rx0, rx1))
        _ss.sort()
        _segs_at[li] = _ss
    # Joint cover (chain test): segments bridging the content width with
    # only edge_tol daylight are one end-to-end rule, tiled or solid.
    def _joint_cover(li) -> bool:
        _cur, _ok = _cx0, False
        for sx0, sx1 in _segs_at.get(li, []):
            if sx0 > _cur + edge_tol:
                break
            _cur = max(_cur, sx1)
        else:
            _ok = _cur >= _cx1 - edge_tol
        return _ok
    _level_edges: dict[int, list[float]] = {}
    for li in range(len(levels)):
        _level_edges[li] = sorted(
            {max(sx0, _cx0) for sx0, _ in _segs_at.get(li, [])} |
            {min(sx1, _cx1) for _, sx1 in _segs_at.get(li, [])}) \
            if _joint_cover(li) else []
    # Frame trim (user rule): outer levels bounding empty intervals are
    # chrome. Then the table extent: rows intersecting the verified
    # group plus its neighbors. Framed tables take every band holding
    # ink inside the frame — single lines included, no line-count
    # restraints (the frame is the boundary, not the line count).
    # Unframed tables keep the old >=2-line/singleton guards, since
    # their pull-in is unbounded.
    _tlo, _thi = _trim_empty_edge_levels(levels, 0, len(levels) - 1,
                                         pool, _center_y)
    # Tick levels are hard boundaries by pair convention (not by cover):
    # a matched left/right pair at the frame borders is a row edge even
    # though no single segment spans the content.
    _hard = ({li for li in range(_tlo, _thi + 1) if _level_edges.get(li)}
             | {i for i, _y in enumerate(levels)
                if _tlo <= i <= _thi
                and any(_y == _t for _t in _tick_added)})
    _bounds = sorted(set([_tlo] + sorted(_hard) + [_thi]))
    rows: list = []  # (top_li, bot_li, members)
    for k in range(len(_bounds) - 1):
        t, b = _bounds[k], _bounds[k + 1]
        members = [ln for ln in pool
                   if levels[t] < _center_y(ln) <= levels[b]]
        if members:
            rows.append((t, b, members))
    if not rows:
        return False
    core = [ri for ri, (_, _, members) in enumerate(rows)
            if any(by0 <= _center_y(ln) <= by1 for ln in members)]
    if not core:
        return False
    lo, hi = min(core), max(core)
    if _home is not None:
        while lo - 1 >= 0:
            lo -= 1
        while hi + 1 < len(rows):
            hi += 1
    else:
        while lo - 1 >= 0 and len(rows[lo - 1][2]) >= 2:
            lo -= 1
        while hi + 1 < len(rows) and len(rows[hi + 1][2]) >= 2:
            hi += 1
    rows = rows[lo:hi + 1]
    if _home is None:
        while len(rows) > 1 and len(rows[0][2]) < 2:
            rows.pop(0)
        while len(rows) > 1 and len(rows[-1][2]) < 2:
            rows.pop()
    if not rows:
        return False
    # Dropped edge chrome, for the record (trimmed levels excluded from
    # emitted rule segments below).
    _dropped_edge_levels = (
        [float(levels[li]) for li in range(0, _tlo)]
        + [float(levels[li]) for li in range(_thi + 1, len(levels))])

    row_boxes: list[list] = []
    for _t, _b, members in rows:
        items: list = []
        for ln in members:
            for s in ln.spans or []:
                if (s.text or "").strip():
                    try:
                        items.append((float(s.bbox[0]), float(s.bbox[2]), s))
                    except (TypeError, IndexError):
                        continue
        items = _comma_join_boxes([(x0, x1, [p]) for x0, x1, p in items])
        row_boxes.append(items)
    if not any(row_boxes):
        return False
    xs = [x for row in row_boxes for x, _, _ in row]
    xs += [x for row in row_boxes for _, x, _ in row]
    # Tile-edge votes per row (own top/bottom levels only).
    row_rule_xs: list[list[float]] = []
    for _t, _b, _ in rows:
        row_rule_xs.append(_level_edges.get(_t, [])
                           + _level_edges.get(_b, []))
    res = _ig.infer_slots(
        row_boxes,
        min(xs),
        max(xs),
        edge_tol,
        row_rule_xs=row_rule_xs,
        limits=table_limits,
    )
    if res.get("resource_failure"):
        mg.audit["resource_unsafe"] = dict(res["resource_failure"])
        mg.audit["rebuild"] = {
            **dict(mg.audit.get("rebuild") or {}),
            "outcome": "resource_unsafe",
        }
        return False
    slots = res["slots"]
    if len(slots) < 2:
        return False  # no columns evidenced: keep the verified grid

    assign, spans = res["assign"], res["spans"]
    # union_slot maps each union (by id) to its leftmost slot.
    union_slot: dict[int, int] = {}
    for row in assign:
        for si, payloads in enumerate(row):
            for u in payloads:
                union_slot[id(u)] = si
    # ---- Scoped splits (user rule step 3): a partial run filling
    # one-or-more full column widths splits only those columns.
    def _run_slots(rx0, rx1) -> set:
        out: set = set()
        for si, (sa, sb) in enumerate(slots):
            try:
                _ov = min(float(rx1), float(sb)) - max(float(rx0), float(sa))
            except (TypeError, ValueError):
                continue
            if _ov > edge_tol:
                out.add(si)
        return out

    _soft_runs: dict = {}
    # Nearest-level attribution for splits: each stitched run votes a
    # soft cut only at its own level. Inclusive buckets (_runs_at)
    # bleed fat neighbors into thin levels (name divider 0.48pt into
    # the 0.44pt-distant vinculum level), promoting vincula to cuts.
    # Votes, tile edges, and drawn segments keep the inclusive buckets;
    # only the split decision uses attribution.
    _own_runs: dict[int, list] = {}
    if levels:
        for r in (h_rules or []):
            try:
                rx0, ry, rx1, rth = (float(r[0]), float(r[1]),
                                     float(r[2]), float(r[3]))
            except (TypeError, ValueError, IndexError):
                continue
            if rx1 - rx0 <= 0:
                continue
            if not (bx0 <= (rx0 + rx1) / 2.0 <= bx1):
                continue
            try:
                _bi = min(range(len(levels)),
                          key=lambda li: abs(float(levels[li]) - ry))
            except (TypeError, ValueError):
                continue
            _own_runs.setdefault(_bi, []).append(r)
    for li in range(_tlo, _thi + 1):
        if li in _hard:
            continue
        _sr = []
        for r in _own_runs.get(li, []):
            try:
                rx0, rx1 = float(r[0]), float(r[2])
            except (TypeError, ValueError, IndexError):
                continue
            if len(_run_slots(rx0, rx1)) >= 2:
                _sr.append((rx0, rx1))
        if _sr:
            _soft_runs[li] = _sr
    # else: internal-only level (or no runs): never a boundary.

    # Sub-rows: soft levels strictly inside a row split it; a cut applies
    # per column by slot overlap (lines-only scope). Uncovered columns
    # always span the cut (rowspan, pooled ink) — no ink votes. Rows
    # never merge across hard boundaries: cuts live strictly inside one
    # row, so cross-row spanning is structurally impossible.
    #
    # Bar-side assignment (cell scope): a line carrying bound vincula
    # (ln.bars, observed pre-rebuild) joins the sub-row holding its
    # bar, not the one holding its center — a stacked stack never
    # straddles a soft cut. Same-row only; bars from adjacent rows
    # never pull. Lines without bars keep the center rule verbatim.
    def _assign_subrow(ln, cy, _edges):
        _ci = next((c for c in range(len(_edges) - 1)
                    if levels[_edges[c]] < cy <= levels[_edges[c + 1]]),
                   None)
        _best, _bd = None, None
        try:
            _cy = float(cy)
        except (TypeError, ValueError):
            return _ci
        for _br in getattr(ln, "bars", None) or []:
            try:
                _ry = float(_br[1])
            except (TypeError, ValueError, IndexError):
                continue
            _bi = next((c for c in range(len(_edges) - 1)
                        if levels[_edges[c]] < _ry <= levels[_edges[c + 1]]),
                       None)
            if _bi is None or _bi == _ci:
                continue
            _d = abs(_ry - _cy)
            if _bd is None or _d < _bd:
                _best, _bd = _bi, _d
        return _best if _best is not None else _ci
    _subrows: list = []  # (top_li, bot_li, member lines)
    _sub_row: list = []  # row idx per sub-row
    for ri, (_t, _b, members) in enumerate(rows):
        _cuts = sorted({li for li in _soft_runs if _t < li < _b})
        _edges = [_t] + _cuts + [_b]
        _buckets: dict = {}
        for ln in members:
            _cy = _center_y(ln)
            _ai = _assign_subrow(ln, _cy, _edges)
            if _ai is not None:
                _buckets.setdefault(_ai, []).append(ln)
        for c in range(len(_edges) - 1):
            _mem = _buckets.get(c, [])
            if _mem:
                _subrows.append((_edges[c], _edges[c + 1], _mem))
                _sub_row.append(ri)
    nsub = len(_subrows)
    if not nsub:
        return False

    def _cut_applies(sri, si) -> bool:
        # Soft cut between sub-row sri-1 and sri: the cut level is the
        # top edge of sub-row sri. Applies iff a soft run there overlaps
        # the slot.
        _li = _subrows[sri][0]
        for rx0, rx1 in _soft_runs.get(_li, []):
            try:
                _ov = min(float(rx1), slots[si][1]) - max(float(rx0), slots[si][0])
            except (TypeError, ValueError):
                continue
            if _ov > edge_tol:
                return True
        return False

    # Rowspan: walk sub-rows per slot; merge across cuts that do not
    # apply in that slot. Hard boundaries never appear inside a row, so
    # cross-row spanning is impossible; row identity still forces the
    # split (structural, not voted).
    _row_spans: list = []
    _span_top: dict = {}
    def _slot_has_ink(start, end, slot) -> bool:
        sx0, sx1 = slots[slot]
        for _sri in range(start, end):
            for _ln in (_subrows[_sri][2] or []):
                try:
                    lx0, lx1 = float(_ln.bbox[0]), float(_ln.bbox[2])
                except (TypeError, ValueError, IndexError, AttributeError):
                    continue
                _lc = (lx0 + lx1) / 2.0
                if sx0 <= _lc <= sx1:
                    return True
        return False

    def _first_ink(start, end, slot) -> int | None:
        for index in range(start, end):
            if _slot_has_ink(index, index + 1, slot):
                return index
        return None
    for si in range(len(slots)):
        top = 0
        for sri in range(nsub):
            if sri > 0 and (_sub_row[sri] != _sub_row[sri - 1]
                             or _cut_applies(sri, si)):
                first = _first_ink(top, sri, si)
                if first is not None and sri - first > 1:
                    _row_spans.append((first, si, sri - first))
                top = sri
            _span_top[(sri, si)] = top
        first = _first_ink(top, nsub, si)
        if first is not None and nsub - first > 1:
            _row_spans.append((first, si, nsub - first))
    _cell_h = {(r, c): h for r, c, h in _row_spans}
    # Per-row unions (infer order parallels rows 1:1).
    def _row_unions(ri):
        return list(row_boxes[ri])
    # Colspan records already reference rows; the survivor is the row's
    # topmost sub-row topping a cell in that slot.
    _sub_of_row: dict = {}
    for sri, ri in enumerate(_sub_row):
        _sub_of_row.setdefault(ri, []).append(sri)
    _sub_spans = []
    for r, s, w in spans:
        try:
            _ri, _si, _w = int(r), int(s), int(w)
        except (TypeError, ValueError):
            continue
        if not (0 <= _ri < len(row_boxes) and 0 <= _si < len(slots)):
            continue
        _tops = [sri for sri in _sub_of_row.get(_ri, [])
                 if _span_top.get((sri, _si), sri) == sri]
        if not _tops:
            continue  # row fully covered here: no survivor to widen
        _sub_spans.append((min(_tops), _si, _w))
    new_cells: list[list[str]] = [["" for _ in slots] for _ in range(nsub)]
    for sri in range(nsub):
        for si in range(len(slots)):
            if _span_top.get((sri, si), sri) != sri:
                continue  # filler under a rowspan survivor
            h = _cell_h.get((sri, si), 1)
            spans_pool = []
            for k in range(h):
                if sri + k >= nsub:
                    break
                _ra, _rz, _rmem = _subrows[sri + k]
                _ri = _sub_row[sri + k]
                for ln in _rmem:
                    for s in ln.spans or []:
                        # Slot via the row's unions (identity scan); the
                        # sub-row owns only its member lines, so soft cuts
                        # are respected even when a union spans the cut.
                        for _, _, u in _row_unions(_ri):
                            if any(sp is s for sp in u):
                                if union_slot.get(id(u)) == si:
                                    spans_pool.append(s)
                                break
            spans_pool.sort(key=lambda s: (float(s.bbox[0]), float(s.bbox[1])))
            new_cells[sri][si] = "".join((s.text or "") for s in spans_pool)
            if not new_cells[sri][si].strip() and h > 1:
                # A covered cell can have its text attached to a neighboring
                # union after a soft cut. Recover only from lines whose
                # centers belong to this slot; never invent content.
                fallback = []
                sx0, sx1 = slots[si]
                for k in range(h):
                    if sri + k >= nsub:
                        break
                    for ln in (_subrows[sri + k][2] or []):
                        cx = (float(ln.bbox[0]) + float(ln.bbox[2])) / 2.0
                        if sx0 <= cx <= sx1:
                            fallback.append(ln.text or "")
                new_cells[sri][si] = " ".join(value.strip() for value in fallback if value.strip())
    new_lines: list = []
    pulled_ids: set[int] = set()
    for sri, (_a, _z, members) in enumerate(_subrows):
        _ri = _sub_row[sri]
        # Emit lines: whole lines stay whole; multi-slot lines split.
        # grid_row stamps the sub-row (visual row after soft splits).
        for ln in members:
            touched: dict[int, list] = {}
            for s in ln.spans or []:
                # find this span's union slot
                for _, _, u in _row_unions(_ri):
                    if any(sp is s for sp in u):
                        si = union_slot.get(id(u))
                        if si is not None:
                            touched.setdefault(si, []).append(s)
                        break
            if len(touched) <= 1:
                ln.grid_row = sri
                new_lines.append(ln)
                pulled_ids.add(id(ln))
            else:
                for si in sorted(touched):
                    part = sorted(touched[si],
                                  key=lambda s: (float(s.bbox[0]),
                                                 float(s.bbox[1])))
                    xs0 = [float(s.bbox[0]) for s in part]
                    xs1 = [float(s.bbox[2]) for s in part]
                    ys0 = [float(s.bbox[1]) for s in part]
                    ys1 = [float(s.bbox[3]) for s in part]
                    new_lines.append(Line(
                        spans=list(part),
                        bbox=(min(xs0), min(ys0), max(xs1), max(ys1)),
                        source_reference=getattr(ln, "source_reference", None),
                        grid_row=sri,
                        grid_col=int(getattr(ln, "grid_col", -1)),
                        is_display_math=bool(getattr(ln, "is_display_math", False)),
                        has_math=bool(getattr(ln, "has_math", False)),
                        symbol_ink=bool(getattr(ln, "symbol_ink", False)),
                        reading_index=int(getattr(ln, "reading_index", -1)),
                        stream_index=int(getattr(ln, "stream_index", -1)),
                        bars=[b for b in (getattr(ln, "bars", []) or [])
                              if min(xs0) <= (b[0] + b[2]) / 2.0 <= max(xs1)]))
                pulled_ids.add(id(ln))
    # Move pulled lines out of their source blocks (single owner).
    for _col in layout.columns:
        for _b in _col.blocks:
            if _b is block or _b.kind == BlockKind.TABLE:
                continue
            _b.lines[:] = [ln for ln in _b.lines if id(ln) not in pulled_ids]
        _col.blocks[:] = [b for b in _col.blocks
                          if b.lines or b.kind in (BlockKind.FIGURE,
                                                   BlockKind.TABLE)]
    new_lines.sort(key=lambda ln: (float(ln.bbox[1]), float(ln.bbox[0])))
    try:
        xs0 = [float(ln.bbox[0]) for ln in new_lines]
        xs1 = [float(ln.bbox[2]) for ln in new_lines]
        ys0 = [float(ln.bbox[1]) for ln in new_lines]
        ys1 = [float(ln.bbox[3]) for ln in new_lines]
    except (TypeError, IndexError):
        return False
    if len(new_cells) != nsub or len(_subrows) != nsub:
        return False
    if any(len(row) != len(slots) for row in new_cells):
        return False
    mg.x_bands = [(float(a), float(b)) for a, b in slots]
    mg.cells = new_cells
    for line in new_lines:
        text = str(getattr(line, "text", "") or "").strip()
        row = int(getattr(line, "grid_row", -1))
        try:
            center_x = (float(line.bbox[0]) + float(line.bbox[2])) / 2.0
        except (TypeError, ValueError, IndexError, AttributeError):
            center_x = None
        col = next((index for index, (left, right) in enumerate(slots)
                    if center_x is not None and left <= center_x <= right),
                   int(getattr(line, "grid_col", -1)))
        row = _span_top.get((row, col), row)
        if not text or not (0 <= row < len(mg.cells) and 0 <= col < len(slots)):
            continue
        existing_cell = str(mg.cells[row][col] or "")
        if (not existing_cell.strip() or
                not any(character.isalnum() for character in existing_cell)):
            mg.cells[row][col] = (str(mg.cells[row][col] or "") + " " + text).strip()
    # A row-span survivor can have its text stamped on an interior sub-row
    # after line splitting. Recover that observed text at the span origin;
    # this is ownership repair, not invented content.
    for span_row, span_col, span_height in _row_spans:
        if not (0 <= span_row < len(mg.cells) and 0 <= span_col < len(slots)):
            continue
        if str(mg.cells[span_row][span_col] or "").strip():
            continue
        left, right = slots[span_col]
        recovered = []
        for line in new_lines:
            line_row = int(getattr(line, "grid_row", -1))
            if not (span_row <= line_row < span_row + span_height):
                continue
            try:
                center_x = (float(line.bbox[0]) + float(line.bbox[2])) / 2.0
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
            if left <= center_x <= right and str(line.text or "").strip():
                recovered.append(str(line.text).strip())
        if recovered:
            mg.cells[span_row][span_col] = " ".join(dict.fromkeys(recovered))
    mg.grid_rows = list(range(nsub))
    mg.row_bands = [(float(levels[_subrows[sri][0]]),
                     float(levels[_subrows[sri][1]]))
                    for sri in range(nsub)]
    mg.cell_spans = [(int(r), int(s), int(w)) for r, s, w in _sub_spans
                     if 0 <= r < len(new_cells) and 0 <= s < len(slots)]
    # Rowspan records (top sub-row, slot, height): uncovered columns
    # always span soft cuts (lines-only scope, pooled ink).
    _normalized_spans = []
    for r, s, h in _row_spans:
        r, s, h = int(r), int(s), int(h)
        if r > 0 and not str(new_cells[r][s] or '').strip() and str(new_cells[r - 1][s] or '').strip():
            r -= 1
            h += 1
        _normalized_spans.append((r, s, h))
    mg.row_spans = []
    for r, s, h in _normalized_spans:
        if not (0 <= r < len(new_cells) and 0 <= s < len(new_cells[r])):
            continue
        if not str(new_cells[r][s] or '').strip() and r > 0:
            previous = str(new_cells[r - 1][s] or '').strip()
            if previous:
                r -= 1
                h += 1
        if str(new_cells[r][s] or '').strip():
            mg.row_spans.append((r, s, h))
    # Cell bar map (the ledger's evidence end): stitched runs strictly
    # inside a sub-row band belong to the cells they overlap. Cut
    # levels are sub-row edges by construction, so dividers belong to
    # no cell; internal levels hold vincula. Nearest-level attribution
    # (above) keeps fat neighbors out. Bar-less pre-rebuild binding
    # leaves halves split; the map reunites them at admission.
    _cell_bars: dict = {}
    for sri, (_sa, _sb, _smem) in enumerate(_subrows):
        for li in range(_sa + 1, _sb):
            for r in _own_runs.get(li, []):
                try:
                    rx0, ry, rx1 = float(r[0]), float(r[1]), float(r[2])
                    _rth = float(r[3])
                except (TypeError, ValueError, IndexError):
                    continue
                for si in _run_slots(rx0, rx1):
                    _cell_bars.setdefault((int(sri), int(si)), []).append(
                        (rx0, ry, rx1, _rth))
    mg.cell_bars = _cell_bars
    mg.inferred = True
    # Observed rule segments in the used row range (trimmed edges
    # excluded): the UI draws exactly these, never inferred interiors.
    # Each carries its print weight (own thickness) so the UI matches
    # the document's line style instead of inventing one.
    _seg_lo = max(rows[0][0], _tlo)
    _seg_hi = min(rows[-1][1], _thi)
    _sy0 = float(levels[_seg_lo])
    _sy1 = float(levels[_seg_hi])
    mg.rule_segments = []
    for li in range(_seg_lo, _seg_hi + 1):
        try:
            _ly = float(levels[li])
        except (TypeError, ValueError, IndexError):
            continue
        for r in _runs_at.get(li, []):
            try:
                mg.rule_segments.append(
                    (float(r[0]), _ly, float(r[2]), max(float(r[3]), 0.0)))
            except (TypeError, ValueError, IndexError):
                continue
    # Paired border ticks are observed ink too (short marks, never full
    # lines): the UI draws the ticks as printed at their positions.
    for (_tx0, _ty, _tx1, _tth) in _tick_runs:
        try:
            _tx0, _ty, _tx1 = float(_tx0), float(_ty), float(_tx1)
            _tth = max(float(_tth), 0.0)
        except (TypeError, ValueError):
            continue
        if not (_sy0 <= _ty <= _sy1 and _tx1 > _tx0):
            continue
        _dup = False
        for _e in mg.rule_segments:
            try:
                _same_y = abs(_ty - float(_e[1])) <= max(_tth, float(_e[3]))
                _xme = (min(float(_e[0]), _tx0) > max(float(_e[2]), _tx1)
                        or max(float(_e[0]), _tx0) < min(float(_e[2]), _tx1))
            except (TypeError, ValueError, IndexError):
                continue
            if _same_y and not _xme:
                _dup = True
                break
        if _dup:
            continue
        mg.rule_segments.append((_tx0, _ty, _tx1, _tth))
    # Outer frame: the grid's own bbox boundary. The extractor drops the
    # hairline frame rects (no vertical rules survive), but the framed
    # look is observed on the page — the UI draws the bbox edge, never
    # any inferred interior.
    mg.outer_frame = True
    # Ink ledger, rebuild phase: pool vs the emitted new_lines (whole
    # lines re-stamped plus span-traced fragments), per sub-row band
    # containment. Edge-trimmed rows (singleton chrome) that vanish
    # from new_lines surface here as UNOWNED — visible doubt, never
    # silent loss. Report-only.
    try:
        _rb_groups: dict = {}
        for _ln in new_lines:
            try:
                _sri = int(getattr(_ln, "grid_row", -1))
            except (TypeError, ValueError):
                _sri = -1
            _rb_groups.setdefault(_sri, []).append(_ln)
        _rb_boxes: dict = {}
        for _sri, (_ra, _rz, _rmem) in enumerate(_subrows):
            try:
                _rb_boxes[_sri] = (
                    float(bx0), float(levels[_ra]),
                    float(bx1), float(levels[_rz]))
            except (TypeError, ValueError, IndexError):
                continue
        _rrep = audit_ink(dict(_rebuild_before), dict(_rb_groups),
                          boxes=dict(_rb_boxes),
                          universe=list(_rb_groups))
        try:
            _raudit = getattr(mg, "audit", None)
            if not isinstance(_raudit, dict):
                _raudit = {}
                mg.audit = _raudit
            _raudit["rebuild"] = _rrep
        except (TypeError, AttributeError):
            pass
    except Exception:  # noqa: BLE001 — ledger never blocks rebuild
        pass
    block.lines = new_lines
    block.bbox = (min(xs0), min(ys0), max(xs1), max(ys1))
    block.grid_row0 = 0
    block.grid_row1 = nsub - 1
    return True
