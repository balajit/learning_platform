"""Pass 0 — row-relative script marking (scripts first).

For every grid row: the row baseline is the median origin-y of the
row's dominant-size spans; every span is marked by displacement and
size *ratio* only. No absolute points, no text reads, no wordlists:

- SUPER: origin above baseline past the perception floor, relatively smaller
- SUB: origin below baseline past the perception floor, relatively smaller
- ARROW: detached vector-arrow glyph, full size
- none: everything else (words and on-baseline ink stay unmarked)

Stacked-pair repair: two small-class spans at the same x with one
directly below the other demote lower→sub only when the lower hangs
at/below its owning full-size base (denominator ink) — pairs riding
above their base (towers) or with no base keep super/super.

Marks land per-span (Span.script_role/dy/r). Attachment (which base
letter a script belongs to) stays positional at use sites: nearest
on-baseline ink leftward in the same row.
"""
from __future__ import annotations

import dataclasses
import statistics
from collections import Counter, defaultdict

from learning_platform.pipeline.document.profile import (
    DEGENERATE_MED_SIZE_PT,
    SCRIPT_BEST_GAP_FRAC,
    SCRIPT_TAIL_MAX_LEN,
    stacked_gap_below,
    stacked_x_overlap,
    TWIN_ROUND_NDIGITS,
    script_noise_floor,
)


def _origin_y(span) -> float:
    try:
        oy = float(getattr(span, "origin_y", 0) or 0)
        if oy:
            return oy
        origin = getattr(span, "origin", None)
        if origin is not None:
            return float(origin[1])
    except Exception:
        pass
    return float(getattr(span, "bbox", (0, 0, 0, 0))[3])


def _row_size_split(sizes: list[float]) -> tuple[float, float]:
    """Row's own body/small split via largest relative gap.

    Returns (body_size, small_top). Spans <= small_top are the small class;
    spans == body_size are body. No fixed ratio. Uniform rows yield
    small_top == body_size (no small class).
    """
    vals = sorted({round(float(s), 1) for s in sizes if s and s > 0})
    if len(vals) < 2:
        body = vals[0] if vals else DEGENERATE_MED_SIZE_PT
        return body, body
    best_i, best_gap = -1, 0.0
    for i in range(len(vals) - 1):
        lo = vals[i]
        if lo <= 0:
            continue
        gap = (vals[i + 1] - lo) / lo
        if gap > best_gap:
            best_gap, best_i = gap, i
    if best_i < 0 or best_gap < SCRIPT_BEST_GAP_FRAC:
        return vals[-1], vals[-1]
    return vals[-1], vals[best_i]


@dataclasses.dataclass
class ScriptRegime:
    """Explicit marking profile: the scope's size split, baseline, floor.

    Phase 1: derived from exactly the span populations the callers
    already used (row group / single line) — same values, same marks.
    Phase 2: derivable from any population (e.g. a grid slot's pooled
    ink) and passed to the same marking logic. The functions never
    choose a population; callers do.
    """

    dom: float = DEGENERATE_MED_SIZE_PT
    base: float = 0.0
    small_top: float = DEGENERATE_MED_SIZE_PT
    noise: float = 0.0


def derive_regime(spans: list) -> ScriptRegime:
    """Scope's size split + baseline + noise floor from its own spans.

    Pure extraction of the computation every marking caller already
    performed inline: dominant size via largest relative gap (with the
    legacy most-common fallback), baseline as the median origin-y of
    body-size spans (0.0 when the scope holds no body ink), noise as
    the physiological floor for the dominant size (0.05 dominant
    units ≈ 0.5pt at body: single-glyph perception + print noise — no
    quantile, no dominance bar; a raised glyph is a raised glyph).
    """
    sizes = [round(float(getattr(s, "size", 0) or 0), 1) for s in spans]
    body, small_top = _row_size_split(sizes)
    dom = body or Counter(sizes).most_common(1)[0][0] or DEGENERATE_MED_SIZE_PT
    cand = [_origin_y(s) for s in spans
            if round(float(getattr(s, "size", 0) or 0), 1) == dom]
    base = statistics.median(cand) if cand else 0.0
    return ScriptRegime(dom=dom, base=base, small_top=small_top,
                        noise=script_noise_floor(dom))


def apply_regime(spans: list, *, dom: float, small: float,
                 base: float, noise: float) -> bool:
    """Per-span verdicts against an explicit regime. The one decision
    function every caller shares; callers choose the population (line,
    regrouped line, cell) and derive its regime. Same gates, same
    writes (role/dy/r/baseline_shift) — no per-caller variants.
    """
    changed = False
    for s in spans:
        try:
            t = str(getattr(s, "text", ""))
            sz = round(float(getattr(s, "size", 0) or 0), 1)
            oy = _origin_y(s)
            bare = t.strip().replace(" ", "")
            nospace = bare.replace(" ", "")
            if ("\uf072" in t or bare in ("→", "←", "↑", "↓", "^")) and bare:
                role = "arrow"
            elif bare and all(c in "*†‡" for c in bare):
                # Footnote mark (1.4): raised small '*'/'†'/'‡' is print
                # apparatus pointing at a legend line, never a script.
                # Ink stays (text untouched); only the role is withheld
                # so the tree renders it literally and never attaches
                # it (C* not C^{*}). Full-size '*' never reached the
                # gate anyway — this changes raised marks only.
                role = "none"
            elif (bare and sz <= small and small < dom
                    and len(nospace) <= SCRIPT_TAIL_MAX_LEN
                    and abs(base - oy) > noise):
                role = "super" if oy < base else "sub"
            else:
                role = "none"
            if getattr(s, "script_role", "none") != role:
                s.script_role = role
                changed = True
            s.script_dy = round((base - oy) / dom if dom else 0.0,
                                TWIN_ROUND_NDIGITS)
            s.script_r = round((sz / dom) if dom else 1.0,
                               TWIN_ROUND_NDIGITS)
            if role != "none":
                # Declared Span field: setattr cannot fail, no guard.
                s.baseline_shift = float(base - oy)
        except Exception:
            pass
    return changed


def mark_line_scripts(ln) -> bool:
    """Re-mark one regrouped line against its own baseline.

    Fenced table lines are assembled in resolve from spans marked in
    foreign line contexts (Table B ``9.8s m2``: the ``s`` sat on a
    foreign baseline at mark time and froze as none). A line carrying
    its own small class re-marks every span from its own baseline;
    size-uniform lines keep their segment verdict (untouched).

    UNIFORM-LINE SKIP (deliberate gap — do not "fix" without a
    battery): a size-uniform line keeps its row verdicts because
    script ink is small by definition: no small class ⇒ no sub/super
    ink to mark, and bases need no marks. This is checked at use
    time, not assumed: marking keys on each regrouped line's OWN
    spans, so a line that gains a small span through regrouping is no
    longer uniform when remarked and gets judged. The skip therefore
    cannot strand script ink.

    Returns True when any role changed. Same helpers, same floor —
    no new gates.
    """
    lspans = list(getattr(ln, "spans", []) or [])
    if not lspans:
        return False
    _lreg = derive_regime(lspans)
    lsmall, ldom = _lreg.small_top, _lreg.dom
    if not (lsmall < ldom):
        return False
    lcand = [_origin_y(s) for s in lspans
             if round(float(getattr(s, "size", 0) or 0), 1) == ldom]
    if not lcand:
        return False
    base = statistics.median(lcand)
    noise = _lreg.noise
    return apply_regime(lspans, dom=ldom, small=lsmall, base=base,
                        noise=noise)


def inherit_script_runs(spans: list, *, dom: float, base: float,
                        noise: float) -> bool:
    """Run inheritance: an unmarked alnum span adjacent to a same-band
    same-size marked super/sub span shares its role. Scripts print in
    runs (-1, x^2); extraction shards split them across lines, and a
    shard alone can never earn the mark (uniform line keeps none).
    Band = origin within the noise floor; adjacency = x-gap within own
    size; size = equal rounded size. Monotonic (none -> marked only),
    so the fixpoint terminates; only super/sub inherit, never arrows.
    """
    live = [s for s in spans or [] if (getattr(s, "text", "") or "").strip()]
    if len(live) < 2:
        return False
    try:
        _nz = max(float(noise or 0.0), 0.0)
        _dm = float(dom or 0.0)
    except (TypeError, ValueError):
        return False
    if _dm <= 0:
        return False
    changed = False
    for _ in range(len(live)):
        moved = False
        order = sorted(live, key=lambda s: (float(s.bbox[0]),
                                            float(s.bbox[1])))
        for i, s in enumerate(order):
            try:
                _st = str(getattr(s, "text", "") or "").strip()
            except Exception:
                continue
            if not _st.isalnum() or len(_st.replace(" ", "")) > SCRIPT_TAIL_MAX_LEN:
                continue
            if getattr(s, "script_role", "none") != "none":
                continue
            try:
                sz = round(float(getattr(s, "size", 0) or 0), 1)
                oy = _origin_y(s)
                gx0, gx1 = float(s.bbox[0]), float(s.bbox[2])
            except (TypeError, ValueError, IndexError):
                continue
            for j in (i - 1, i + 1):
                if not 0 <= j < len(order):
                    continue
                q = order[j]
                role = getattr(q, "script_role", "none")
                if role not in ("sub", "super"):
                    continue
                try:
                    qsz = round(float(getattr(q, "size", 0) or 0), 1)
                    qoy = _origin_y(q)
                    qx0, qx1 = float(q.bbox[0]), float(q.bbox[2])
                except (TypeError, ValueError, IndexError):
                    continue
                if qsz != sz or abs(qoy - oy) > _nz:
                    continue
                if max(qx0 - gx1, gx0 - qx1) > max(sz, 0.1):
                    continue
                s.script_role = role
                s.baseline_shift = float(base - oy)
                s.script_dy = round((base - oy) / _dm, TWIN_ROUND_NDIGITS)
                s.script_r = round(sz / _dm, TWIN_ROUND_NDIGITS)
                moved = True
                break
        if not moved:
            break
        changed = True
    return changed


def mark_cell_population(spans: list) -> bool:
    """Shard-split scripts judged against their run, not their shard.

    Applies run inheritance only: never re-derives roles, so fragment
    verdicts (including ones earned against bigger populations) stand
    untouched. Regime derivation supplies the inheritance parameters
    (dom/base/noise) from alnum ink; uniform cells keep verdicts by
    construction (inheritance only adds none->marked). Same functions
    as line marking — the population is the new input.
    """
    live = [s for s in spans or [] if (getattr(s, "text", "") or "").strip()]
    if len(live) < 2:
        return False
    pop = [s for s in live
           if str(getattr(s, "text", "") or "").strip().isalnum()]
    if not pop:
        pop = live
    reg = derive_regime(pop)
    return inherit_script_runs(live, dom=reg.dom, base=reg.base,
                               noise=reg.noise)


def mark_row_scripts(lines: list) -> dict[int, dict]:
    """Mark every span row by row. Returns per-row {dom, base} evidence."""
    by_row: dict[int, list] = defaultdict(list)
    for ln in lines:
        by_row[int(getattr(ln, "grid_row", -1))].append(ln)
    evidence: dict[int, dict] = {}
    for row, lns in by_row.items():
        if row < 0:
            continue
        spans = [s for ln in lns for s in getattr(ln, "spans", [])]
        if not spans:
            continue
        _reg = derive_regime(spans)
        dom, base, small_top, noise = (
            _reg.dom, _reg.base, _reg.small_top, _reg.noise)
        evidence[row] = {"dom": dom, "base": base}
        for ln in lns:
            lspans = list(getattr(ln, "spans", []) or [])
            if not lspans:
                continue
            # Own-baseline marking: a grid row can pool many baselines
            # (a whole ruled table shares one id), and the row-median
            # base then sits on another line's baseline — every raised
            # glyph below it reads sub (Table A 10^{30} fused as _{30}).
            # A line with its own small class marks against its own
            # baseline; size-uniform lines keep the row values (their
            # gate fails either way, so behavior there is unchanged).
            _lreg = derive_regime(lspans)
            ldom = _lreg.dom or dom
            lcand = [_origin_y(s) for s in lspans
                     if round(float(getattr(s, "size", 0) or 0), 1)
                     == ldom]
            if _lreg.small_top < ldom and lcand:
                use_dom = ldom
                use_base = statistics.median(lcand)
                use_small = _lreg.small_top
                use_noise = _lreg.noise
            else:
                use_dom, use_base, use_small, use_noise = \
                    dom, base, small_top, noise
            for s in lspans:
                role, dy, r = "none", 0.0, 1.0
                try:
                    t = str(getattr(s, "text", ""))
                    sz = round(float(getattr(s, "size", 0) or 0), 1)
                    oy = _origin_y(s)
                    r = (sz / use_dom) if use_dom else 1.0
                    dy = (use_base - oy) / use_dom if use_dom else 0.0
                    bare = t.strip().replace(" ", "")
                    nospace = bare.replace(" ", "")
                    if ("\uf072" in t or bare in ("→", "←", "↑", "↓", "^")) and bare:
                        role = "arrow"
                    elif bare and all(c in "*†‡" for c in bare):
                        # Footnote mark (1.4) — see mark_line_scripts:
                        # raised '*'/'†'/'‡' never takes a script role.
                        role = "none"
                    elif (bare and sz <= use_small and use_small < use_dom
                            and len(nospace) <= SCRIPT_TAIL_MAX_LEN
 and abs(use_base - oy) > use_noise):
                        # Small-class span displaced past the perception
                        # floor marks by side alone. Ship measured geometry
                        # through the existing channel.
                        role = "super" if oy < use_base else "sub"
                        try:
                            s.baseline_shift = float(use_base - oy)
                        except Exception:
                            pass
                    s.script_role = role
                    s.script_dy = round(dy, TWIN_ROUND_NDIGITS)
                    s.script_r = round(r, TWIN_ROUND_NDIGITS)
                except Exception:
                    pass
        # Stacked-pair repair (same row): two small-class spans at the
        # same x, one directly below the other, demote lower→sub ONLY
        # with proof of denominator ink: (a) an overlapping full-size
        # base whose vertical center sits at/above the lower's
        # (towers ride wholly above their base and keep super/super),
        # or (b) no base but the pair threading the nearest body-size
        # line's writing line (bare stacked 1-over-2). Unproven pairs
        # keep super/super — marks never guess, the tree decides.
        # Geometry proves it, never content: x-overlap, strictly lower
        # origin, touching baselines. dy re-anchors to the upper sibling
        # so the sub-below invariant holds (dy has no other consumers).
        _sups = [s for s in spans if s.script_role == "super"]
        for _a in _sups:
            for _b in _sups:
                if _b is _a or _origin_y(_b) <= _origin_y(_a):
                    continue
                _aw = max(_a.bbox[2] - _a.bbox[0], 0.1)
                _bw = max(_b.bbox[2] - _b.bbox[0], 0.1)
                if (min(_a.bbox[2], _b.bbox[2]) - max(_a.bbox[0], _b.bbox[0])
                        < stacked_x_overlap(min(_aw, _bw))):
                    continue
                _ah = max(_a.bbox[3] - _a.bbox[1], 0.1)
                if _b.bbox[1] - _a.bbox[3] > stacked_gap_below(_ah):
                    continue
                # Ownership (1.2): nearest full-size alnum span whose
                # x-range contains the pair's x-center. Same search
                # shape as the tree's base lookup, local to this pass.
                _pcx = (_a.bbox[0] + _a.bbox[2]
                        + _b.bbox[0] + _b.bbox[2]) / 4.0
                _mid = (_a.bbox[1] + _a.bbox[3]
                        + _b.bbox[1] + _b.bbox[3]) / 4.0
                _own = None
                _own_d = 0.0
                for _s in spans:
                    if _s is _a or _s is _b:
                        continue
                    if getattr(_s, "is_marker", False):
                        continue
                    _st = str(getattr(_s, "text", "") or "").strip()
                    if not any(_c.isalnum() for _c in _st):
                        continue
                    try:
                        _ssz = round(float(getattr(_s, "size", 0) or 0), 1)
                    except Exception:
                        continue
                    if _ssz <= small_top:
                        continue  # small ink never owns (row split,
                        # not dom: a lone outlier can inflate dom)
                    try:
                        _bx0 = float(_s.bbox[0])
                        _bx1 = float(_s.bbox[2])
                        _bcy = (float(_s.bbox[1])
                                + float(_s.bbox[3])) / 2.0
                    except Exception:
                        continue
                    if not (_bx0 <= _pcx <= _bx1):
                        continue
                    _d = abs(_bcy - _mid)
                    if _own is None or _d < _own_d:
                        _own, _own_d = _s, _d
                if _own is None:
                    # Bare pair (1.2): no overlapping base — judge
                    # against the nearest body-size line in the row
                    # (the pair's own equation line). The row median
                    # drags under a second baseline (03h vectors: the
                    # stacked 1-over-2 reads super/super against a
                    # 213.6 median while its equation writes at 204),
                    # so the row median cannot judge. Halves on
                    # opposite sides of the neighbor writing line are
                    # a fraction; a pair wholly above/below it is a
                    # tower and keeps super/super. Same-row lines share
                    # a grid band, so 'nearest' cannot roam.
                    try:
                        _oya = float(_origin_y(_a))
                        _oyb = float(_origin_y(_b))
                    except Exception:
                        continue
                    _lbase, _lclaw = None, 0.0
                    for _ln in lns:
                        try:
                            _lo = [_origin_y(_s)
                                   for _s in (getattr(_ln, 'spans', None)
                                              or [])
                                   if (getattr(_s, 'text', None) or '')
                                   .strip()
                                   and round(float(getattr(_s, 'size', 0)
                                                   or 0), 1) > small_top]
                        except Exception:
                            continue
                        if not _lo:
                            continue
                        _lb = sorted(_lo)[len(_lo) // 2]
                        _ld = abs(_lb - (_oya + _oyb) / 2.0)
                        if _lbase is None or _ld < _lclaw:
                            _lbase, _lclaw = _lb, _ld
                    if (_lbase is not None
                            and _oya < _lbase and _oyb > _lbase):
                        pass  # fraction: fall through to demote
                    elif _oya < base and _oyb > base:
                        pass  # row baseline threads it: demote
                    else:
                        continue
                else:
                    try:
                        _ocy = (float(_own.bbox[1])
                                + float(_own.bbox[3])) / 2.0
                        _lcy = (float(_b.bbox[1])
                                + float(_b.bbox[3])) / 2.0
                    except Exception:
                        continue
                    if _lcy < _ocy:
                        continue  # lower rides above base: tower, keep
                _b.script_role = "sub"
                if dom:
                    _b.script_dy = round((_origin_y(_a) - _origin_y(_b)) / dom,
                                         TWIN_ROUND_NDIGITS)
    return evidence
