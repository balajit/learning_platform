"""Apples-to-apples checks: native View A vs canonical View B.

Each check returns a CheckResult(status, score, evidence, action).
Thresholds live in DEFAULT_THRESHOLDS so Step-0 calibration can tune them
with justification instead of code edits scattered across checks.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from learning_platform.verification.ground_truth import PageView

SENTENCE_RE = re.compile(r"[a-z]{3,}\s+[a-z]{3,}")
# Tokens that are structure, not content: bullet glyphs, bare dashes.
# (A "–" inside "Force – Time" carries no information once the words match.)
_JUNK_TOKENS = frozenset({"•", "○", "●", "▪", "►", "-", "–", "—", "·"})
_SUB_MAP = str.maketrans(
    "0123456789+-=()aeohklmnpstx",
    "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₕₖₗₘₙₚₛₜₓ",
)
_SUPER_MAP = str.maketrans(
    "0123456789+-=()n",
    "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ",
)
_DEMARK = str.maketrans(
    {**{v: k for k, v in _SUB_MAP.items()}, **{v: k for k, v in _SUPER_MAP.items()}}
)

DEFAULT_THRESHOLDS = {
    "recall": 0.95,
    "recall_token_match": 0.8,
    "drift_max_dist": 120.0,  # points: equation-to-anchor tolerance
    "label_max_count": 15,
    "label_near_pad": 15.0,
    "order_max_inversions": 10,
}


@dataclass
class CheckResult:
    status: str  # pass | fail | degraded
    score: float = 1.0
    evidence: list[str] = field(default_factory=list)
    action: str = "none"  # none | repaired | flagged


# ── canonical-node accessors (independent of pipeline internals) ──


def _box(n: dict) -> tuple | None:
    b = (n.get("bbox") or {}) if isinstance(n, dict) else {}
    if isinstance(b, (list, tuple)) and len(b) == 4:
        try:
            x0, y0, x1, y1 = (float(v) for v in b)
        except (TypeError, ValueError):
            return None
        return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None
    if not isinstance(b, dict):
        return None
    try:
        x, y, w, h = float(b.get("x", 0)), float(b.get("y", 0)), float(b.get("width", 0)), float(b.get("height", 0))
    except (TypeError, ValueError):
        return None
    return (x, y, x + w, y + h) if w > 0 and h > 0 else None


def _text(content: dict) -> str:
    if not isinstance(content, dict):
        return ""
    t = content.get("text", "")
    if isinstance(t, str):
        return t
    if isinstance(t, dict):
        return "".join(r.get("text", "") for r in t.get("runs", []) if isinstance(r, dict))
    return ""


def _node_text(n: dict) -> str:
    c = n.get("content", {}) if isinstance(n, dict) else {}
    t = c.get("type")
    if t == "equation":
        return str(c.get("latex") or "")
    if t in ("code", "code_block"):
        return str(c.get("code") or "")
    if t == "list":
        parts = []
        for it in c.get("items", []) or []:
            if not isinstance(it, dict):
                continue
            tx = it.get("text", "")
            if isinstance(tx, dict):
                tx = "".join(r.get("text", "") for r in tx.get("runs", []) if isinstance(r, dict))
            parts.append(str(tx))
        return "\n".join(parts)
    if t == "table":
        parts = list(c.get("headers", []) or [])
        for row in c.get("rows", []) or []:
            for cell in (row.get("cells", []) if isinstance(row, dict) else []):
                for run in (cell.get("content", []) if isinstance(cell, dict) else []):
                    if isinstance(run, dict) and isinstance(run.get("text"), str):
                        parts.append(run["text"])
        return " ".join(parts)
    if t == "figure":
        return str(c.get("caption_text") or c.get("caption") or "")
    return _text(c)


def _fold(s: str) -> str:
    """Fold representation variants that carry no content difference.

    NFKD maps Mathematical Alphanumeric Symbols to base letters (𝑾→W,
    𝟐→2, 𝜽→θ) so native styled glyphs match canonical plain/LaTeX text;
    combining marks are stripped so composed/decomposed forms agree;
    curly quotes and dash variants fold to ASCII so typography doesn't
    count as missing content. Applied to BOTH sides — it only affects
    matching, never stored text.
    """
    table = str.maketrans({
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00a0": " ",
    })
    out = []
    for ch in unicodedata.normalize("NFKD", (s or "").translate(table)):
        if unicodedata.combining(ch):
            continue
        out.append(ch)
    return "".join(out)


def _collapse(s: str) -> str:
    return re.sub(r"\s+", " ", _fold(s)).strip().lower()


def _tokens(s: str) -> list[str]:
    return [t for t in re.split(r"\s+", _collapse(s)) if t and t not in _JUNK_TOKENS]


def _overlap(a: tuple, b: tuple) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    area = (a[2] - a[0]) * (a[3] - a[1])
    return ((ix1 - ix0) * (iy1 - iy0) / area) if area > 0 else 0.0


# ── checks ──


def check_attribution(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    bad, outside = [], []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        if int(n.get("page", 0) or 0) != page_no:
            bad.append(str(n.get("id"))[:8])
        box = _box(n)
        if box is not None and (
            box[0] < -1 or box[1] < -1 or box[2] > view.width + 1 or box[3] > view.height + 1
        ):
            outside.append(str(n.get("id"))[:8])
    ev = []
    if bad:
        ev.append(f"{len(bad)} nodes stamped for another page: {bad[:5]}")
    if outside:
        ev.append(f"{len(outside)} node boxes outside page rect: {outside[:5]}")
    return CheckResult(
        status="fail" if (bad or outside) else "pass",
        score=1.0 if not (bad or outside) else 0.0,
        evidence=ev,
        action="flagged" if (bad or outside) else "none",
    )


def check_recall(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    canon = _collapse(" ".join(_node_text(n) for n in nodes if isinstance(n, dict)))
    canon_tokens = set(_tokens(canon))
    total, hit, missing = 0, 0, []
    for r in view.regions:
        if r.kind not in ("prose-line", "bullet-line", "math-run"):
            continue
        toks = _tokens(r.text)
        if not toks:
            continue
        total += len(toks)
        # A native token counts when present verbatim or demarked in canonical.
        matched = sum(
            1
            for t in toks
            if t in canon_tokens or t.translate(_DEMARK) in canon_tokens
        )
        hit += matched
        if matched / len(toks) < th["recall_token_match"]:
            missing.append(r.text[:80])
    score = (hit / total) if total else 1.0
    status = "pass" if score >= th["recall"] else ("degraded" if score >= 0.8 else "fail")
    ev = [f"token recall {score:.3f} ({hit}/{total})"]
    if missing:
        ev.append(f"{len(missing)} low-match native lines, e.g. {missing[0]!r}")
    return CheckResult(status=status, score=score, evidence=ev,
                       action="flagged" if status != "pass" else "none")


def _major_bands(boxes: list[tuple], width: float) -> int:
    """Count column bands that carry real content (not indents/captions).

    Raw x0 clustering counts every indented bullet and centered heading as
    a band.  A band only counts when ≥3 boxes share it or it spans ≥120pt
    vertically — the same substance rule the pipeline's own detector uses.
    """
    if not boxes:
        return 0
    x0s = sorted({round(b[0], 1) for b in boxes})
    bands: list[list[float]] = []
    for x in x0s:
        if bands and x - bands[-1][-1] <= max(40.0, 0.05 * width):
            bands[-1].append(x)
        else:
            bands.append([x])
    majors = 0
    for band in bands:
        members = [b for b in boxes if any(abs(b[0] - x) < 1.0 for x in band)]
        if len(members) >= 3:
            majors += 1
            continue
        ys = [b[1] for b in members] + [b[3] for b in members]
        if ys and max(ys) - min(ys) >= 120.0:
            majors += 1
    return majors


def check_columns(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    boxes = [b for b in (_box(n) for n in nodes if isinstance(n, dict)) if b is not None]
    if not boxes:
        return CheckResult(status="degraded", score=0.0, evidence=["no node geometry"], action="flagged")
    gt_boxes = [r.bbox for r in view.regions if r.kind in ("prose-line", "bullet-line", "math-run")]
    gt = _major_bands(gt_boxes, view.width)
    mine = _major_bands(boxes, view.width)
    ev = [f"native major bands={gt} node major bands={mine}"]
    # Reading-order inversions: stored order vs y,x-sorted order.
    with_box = [n for n in nodes if isinstance(n, dict) and _box(n) is not None]
    ideal = sorted(with_box, key=lambda n: ((_box(n) or (0, 0, 0, 0))[1], (_box(n) or (0, 0, 0, 0))[0]))
    pos = {id(n): i for i, n in enumerate(ideal)}
    inv = sum(
        1
        for a, b in zip(with_box, with_box[1:])
        if pos.get(id(a), 0) > pos.get(id(b), 0)
    )
    ev.append(f"order inversions={inv}")
    ok = abs(gt - mine) <= 1 and inv <= th["order_max_inversions"]
    return CheckResult(status="pass" if ok else "degraded", score=1.0 if ok else 0.5,
                       evidence=ev, action="flagged" if not ok else "none")


def check_equations(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    eqs = [
        n for n in nodes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "equation"
    ]
    math_lines = [r for r in view.regions if r.kind in ("math-run", "bullet-line")]
    drifted, uncovered = [], []
    for n in eqs:
        box = _box(n)
        if box is None:
            drifted.append("geometry-less equation")
            continue
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        best = min(
            (abs(cx - (r.bbox[0] + r.bbox[2]) / 2) + abs(cy - (r.bbox[1] + r.bbox[3]) / 2)
             for r in math_lines),
            default=float("inf"),
        ) if math_lines else float("inf")
        if best > th["drift_max_dist"]:
            drifted.append((_node_text(n)[:60], round(best, 1)))
    # Native math lines with no nearby equation node AND whose tokens are
    # missing from canonical text.  Inline math covered by prose ("v = at
    # + v0" inside a paragraph) is legitimately not an equation node —
    # only truly absent math counts as uncovered.
    canon = _tokens(" ".join(_node_text(n) for n in nodes if isinstance(n, dict)))
    canon_set = set(canon)
    eq_boxes = [_box(n) for n in eqs]
    eq_boxes = [b for b in eq_boxes if b is not None]
    for r in [x for x in view.regions if x.kind == "math-run"]:
        toks = _tokens(r.text)
        if not toks:
            continue
        covered = sum(1 for t in toks if t in canon_set or t.translate(_DEMARK) in canon_set)
        if covered / len(toks) >= th["recall_token_match"]:
            continue
        cx, cy = (r.bbox[0] + r.bbox[2]) / 2, (r.bbox[1] + r.bbox[3]) / 2
        best = min(
            (abs(cx - (b[0] + b[2]) / 2) + abs(cy - (b[1] + b[3]) / 2) for b in eq_boxes),
            default=float("inf"),
        ) if eq_boxes else float("inf")
        if best > th["drift_max_dist"]:
            uncovered.append(r.text[:80])
    ev = [f"equations={len(eqs)} drifted={len(drifted)} uncovered_math_lines={len(uncovered)}"]
    for d in drifted[:3]:
        ev.append(f"drifted: {d!r}")
    for u in uncovered[:3]:
        ev.append(f"uncovered: {u!r}")
    status = "pass" if not drifted and not uncovered else ("degraded" if not drifted else "fail")
    return CheckResult(status=status, score=1.0 if status == "pass" else 0.5,
                       evidence=ev, action="flagged" if status != "pass" else "none")


def check_lists(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    native_bullets = [r for r in view.regions if r.kind == "bullet-line"]
    items = 0
    doubles = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        c = n.get("content", {})
        if c.get("type") != "list":
            continue
        for it in c.get("items", []) or []:
            if not isinstance(it, dict):
                continue
            tx = it.get("text", "")
            if isinstance(tx, dict):
                tx = "".join(r.get("text", "") for r in tx.get("runs", []) if isinstance(r, dict))
            items += 1
            if re.match(r"^\s*[•○●]\s*[•○●]\s+", str(tx)):
                doubles.append(str(tx)[:60])
    ev = [f"native bullets={len(native_bullets)} canonical items={items} double_bullets={len(doubles)}"]
    ev.extend(f"double: {d!r}" for d in doubles[:3])
    ok = not doubles and (not native_bullets or items > 0)
    return CheckResult(status="pass" if ok else "degraded", score=1.0 if ok else 0.5,
                       evidence=ev, action="flagged" if not ok else "none")


def check_scripts(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    canon = " ".join(_node_text(n) for n in nodes if isinstance(n, dict))
    marks = view.script_marks
    hit = 0
    for ch, kind in marks:
        want = ch.translate(_SUPER_MAP if kind == "super" else _SUB_MAP)
        if want in canon or ch in canon:
            hit += 1
    score = (hit / len(marks)) if marks else 1.0
    status = "pass" if score >= 0.9 else ("degraded" if score >= 0.6 else "fail")
    return CheckResult(status=status, score=score,
                       evidence=[f"script marks {hit}/{len(marks)} recovered"],
                       action="flagged" if status != "pass" else "none")


def check_figures_tables_labels(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    figs = [
        n for n in nodes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "figure"
    ]
    tables = [
        n for n in nodes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "table"
    ]
    ev = [f"figures={len(figs)} tables={len(tables)} native_art={len(view.image_rects)} native_grids={len([r for r in view.regions if r.kind == 'table-grid'])}"]
    # Art = embedded rasters + large vector drawings (diagrams rarely have
    # embedded images; flagging those as "overlaps nothing" was a false positive).
    art = list(view.image_rects) + [
        b for b in view.drawing_rects if (b[2] - b[0]) * (b[3] - b[1]) > 5000.0
    ]
    violations = []
    for n in figs:
        box = _box(n)
        meta = n.get("metadata", {}) or {}
        labels = meta.get("figure_labels", []) or []
        if len(labels) > th["label_max_count"]:
            violations.append(f"{len(labels)} labels on one figure (cap {th['label_max_count']})")
        for lb in labels:
            s = str(lb)
            if len(s) > 40 or (len(s) > 25 and SENTENCE_RE.search(s)):
                violations.append(f"label looks like prose: {s[:60]!r}")
                break
        if box is not None and art:
            best = max((_overlap(box, r) for r in art), default=0.0)
            if best < 0.2:
                violations.append("figure box overlaps no art (raster or vector)")
                break
    for v in violations[:4]:
        ev.append(v)
    status = "pass" if not violations else "degraded"
    return CheckResult(status=status, score=1.0 if not violations else 0.5,
                       evidence=ev, action="flagged" if violations else "none")


def check_duplicates(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    seen: dict[str, int] = {}
    for n in nodes:
        if not isinstance(n, dict):
            continue
        key = (n.get("content", {}).get("type"), _collapse(_node_text(n))[:200])
        if key[1]:
            seen[key] = seen.get(key, 0) + 1
    dupes = {k: v for k, v in seen.items() if v > 1}
    ev = [f"duplicate groups={len(dupes)}"]
    for (t, txt), v in list(dupes.items())[:3]:
        ev.append(f"x{v} {t}: {txt[:60]!r}")
    return CheckResult(status="pass" if not dupes else "degraded", score=1.0 if not dupes else 0.5,
                       evidence=ev, action="flagged" if dupes else "none")


CHECKS = {
    "attribution": check_attribution,
    "recall": check_recall,
    "columns": check_columns,
    "equations": check_equations,
    "lists": check_lists,
    "scripts": check_scripts,
    "figures_tables_labels": check_figures_tables_labels,
    "duplicates": check_duplicates,
}
