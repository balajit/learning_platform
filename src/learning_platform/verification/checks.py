"""Apples-to-apples checks: native View A vs canonical View B.

Each check returns a CheckResult(status, score, evidence, action).
Thresholds live in DEFAULT_THRESHOLDS so Step-0 calibration can tune them
with justification instead of code edits scattered across checks.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from learning_platform.pipeline.document.profile import (
    CHECK_ART_COVER_MIN,
    CHECK_BAND_X_TOL_FRAC,
    CHECK_CENTER_SLOP_FRAC,
    CHECK_COVER_FRAC,
    CHECK_DEGRADED_SCORE,
    CHECK_GLUE_DEFAULT,
    CHECK_GLUE_FLOOR,
    CHECK_KEEP_FRAC,
    CHECK_LABEL_TOK_MAX,
    CHECK_MATCH_NDIGITS,
    CHECK_MIN_EVIDENCE,
    CHECK_NEEDLE_MAX_LEN,
    CHECK_ORPHAN_SHARE_FRAC,
    CHECK_OVERLAP_FRAC,
    CHECK_PAGE_BOUNDS_TOL_FRAC,
    CHECK_PARA_GAP_MULT,
    CHECK_PASS_SCORE,
    CHECK_PITCH_FALLBACK_FRAC,
    CHECK_RAIL_MAX_LINES,
    CHECK_RAIL_WIDTH_FRAC,
    CHECK_RUN_GAP_FRAC,
    CHECK_RUN_WINDOW,
    CHECK_SENT_MIN_LEN,
    CHECK_SEQ_SLACK_MAX,
    CHECK_SHORT_TEXT_MAX,
    CHECK_SPLIT_GAP_FRAC,
    CHECK_SPLIT_GAP_MULT,
    CHECK_TABLE_MIN_COVER,
    CHECK_TOK_OVERLAP_FRAC,
    CHECK_TOK_SHARE_FRAC,
    CHECK_VOTE_FLOOR,
    CHECK_VOTE_FRAC,
    CHECK_VOTE_MIN,
    CHROME_MAX_LEN,
    FIGURE_OVERLAP_FRAC,
    LABEL_MAX_LEN_CHARS,
    PAIR_MIN_COUNT,
    art_min_area,
    chrome_foot,
    furniture_head_top,
    grid_col_gap,
    margin_band,
    near_pad,
    rejoin_indent_step,
    small_size,
)
from learning_platform.verification.ground_truth import PageView

SENTENCE_RE = re.compile(r"[a-z]{3,}\s+[a-z]{3,}")
# Tokens that are structure, not content: bullet glyphs, bare dashes,
# brackets (citation/paren chrome — "(5)" means "5" for matching).
# (A "–" inside "Force – Time" carries no information once the words match.)
_JUNK_TOKENS = frozenset({"•", "○", "●", "▪", "►", "-", "–", "—", "·", "(", ")", "[", "]"})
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
    "recall": CHECK_KEEP_FRAC,
    "recall_token_match": CHECK_COVER_FRAC,
    # Letter reference (120pt): production derives per-page values in
    # harness.run_page from CHECK_DRIFT_MAX_FRAC (profile).
    "drift_max_dist": 120.0,
    "label_max_count": CHECK_SENT_MIN_LEN,
    "order_max_inversions": CHECK_RAIL_MAX_LINES,
    # Relative-placement slop as a fraction of member height (never points):
    # relations holding within this slop pass; beyond 2x slop is gross.
    "placement_slop_ratio": CHECK_TABLE_MIN_COVER,
    # Relative-placement pile-on bound: at most this many findings per node.
    # One defect per node is enough signal; the rest is spam.
    "placement_max_items_per_node": CHECK_MIN_EVIDENCE,
}


@dataclass
class CheckResult:
    status: str  # pass | fail | degraded
    score: float = 1.0
    evidence: list[str] = field(default_factory=list)
    action: str = "none"  # none | repaired | flagged
    # Structured culprit refs (additive; evidence strings stay human-readable).
    # node_ids: implicated emitted node ids (attempt-local; block_group is
    # the cross-attempt-stable area key). region_ids: native PageView region
    # indices for the dry-run overlay and area scoping.
    node_ids: list[str] = field(default_factory=list)
    region_ids: list[int] = field(default_factory=list)
    items: list[dict] = field(default_factory=list)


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
        x, y, w, h = (
            float(b.get("x", 0)),
            float(b.get("y", 0)),
            float(b.get("width", 0)),
            float(b.get("height", 0)),
        )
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
            for cell in row.get("cells", []) if isinstance(row, dict) else []:
                for run in cell.get("content", []) if isinstance(cell, dict) else []:
                    if isinstance(run, dict) and isinstance(run.get("text"), str):
                        parts.append(run["text"])
        return " ".join(parts)
    if t == "figure":
        md = c.get("metadata", {}) or {}
        parts = [str(c.get("caption_text") or c.get("caption") or "")]
        parts.extend(str(lb) for lb in (md.get("figure_labels", []) or []))
        return " ".join(p for p in parts if p)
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
    table = str.maketrans(
        {
            "\u2018": "'",
            "\u2019": "'",
            "\u201c": '"',
            "\u201d": '"',
            "\u2013": "-",
            "\u2014": "-",
            "\u2212": "-",
            "\u00a0": " ",
        }
    )
    out = []
    for ch in unicodedata.normalize("NFKD", (s or "").translate(table)):
        if unicodedata.combining(ch):
            continue
        out.append(ch)
    return "".join(out)


def _collapse(s: str) -> str:
    # PUA codepoints are font-private: the same glyph extracts differently
    # per engine (Calibri \uf072 vs •), so they can never match across
    # pipelines. Strip them on both sides before any comparison. A slash
    # joins what extraction splits ('m/s' vs native 'm' + 's' lines):
    # spacing it lets token recall see the shared content.
    s = PUA_RE.sub("", s)
    s = s.replace("/", " / ")
    # '=' glues what extraction splits ('𝑲=' + '𝟏' lines vs merged '𝑲=𝟏'
    # node): spacing it lets home matching see the shared content. Same
    # rationale as '/', symmetric on both sides, and '=' is already a
    # dup-stopword so duplicate detection is unaffected.
    s = s.replace("=", " = ")
    # LaTeX structure is not content: strip commands but keep their args
    # ('\frac{8}{6}' → '86', 'v_{o}' → 'vo'), so equation nodes built as
    # LaTeX still match native shard tokens. Native text never carries
    # backslashes, so this only ever adds coverage, never violations.
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    for _ch in ("{", "}", "_", "^"):
        s = s.replace(_ch, "")
    return re.sub(r"\s+", " ", _fold(s)).strip().lower()


def _tokens(s: str) -> list[str]:
    out: list[str] = []
    for t in re.split(r"\s+", _collapse(s)):
        # Strip attached punctuation: '( )sF' must match native 'sF',
        # 'μ.' must match 'μ'. Check-side only, generic.
        t = t.strip("()[]{}.,;:!?\"'`")
        if t and t not in _JUNK_TOKENS:
            out.append(t)
    return out


def _overlap(a: tuple, b: tuple) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    area = (a[2] - a[0]) * (a[3] - a[1])
    return ((ix1 - ix0) * (iy1 - iy0) / area) if area > 0 else 0.0


def _center_slop(region_bbox: tuple) -> float:
    """Center-coincidence tolerance from the region's own line height.

    Native-vs-emitted edge mismatch grows with glyph size, not the
    page: 2pt slop at 12pt body, scaling with the ink being placed.
    """
    try:
        h = float(region_bbox[3]) - float(region_bbox[1])
    except (TypeError, IndexError, ValueError):
        return 0.0
    return CHECK_CENTER_SLOP_FRAC * h if h > 0 else 0.0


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
            box[0] < -CHECK_PAGE_BOUNDS_TOL_FRAC * view.width
            or box[1] < -CHECK_PAGE_BOUNDS_TOL_FRAC * view.height
            or box[2] > view.width + CHECK_PAGE_BOUNDS_TOL_FRAC * view.width
            or box[3] > view.height + CHECK_PAGE_BOUNDS_TOL_FRAC * view.height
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


_MARGIN_PAGENUM_RE = re.compile(r"^\s*(?:\d{1,4}|Page\s*:?\s*\d+)\s*$", re.IGNORECASE)
from learning_platform.pipeline.document.markers import (
    BULLET_RE as _MARKER_RE,
)
from learning_platform.pipeline.document.markers import (
    PUA_RE,
)
from learning_platform.pipeline.document.markers import (
    STRIP_RE as _BULLET_STRIP_RE,
)


def _is_margin_furniture(region, view: PageView) -> bool:
    # Same strip definition as the pipeline (resolve margin segregation):
    # one relative band, never two numbers. view.height scales it per page.
    _band = margin_band(view.height)
    in_margin = region.bbox[1] < _band or (region.bbox[3] > view.height - _band)
    return bool(in_margin and _MARGIN_PAGENUM_RE.match(region.text))


def _is_chrome(region, view: PageView) -> bool:
    """Layout chrome, never content: margin page-numbers, the header/footer
    strips, and the Cornell rail band. The pipeline stashes all three in
    layout.chrome (resolve._segregate_chrome); the judge must not demand
    them. Mirrors the pipeline's segregation guards: only prose lines can
    be chrome (bullets and math are never furniture), header/footer by
    position (y0 < 72 / y0 > height - 70) and brevity. Symmetric by
    construction: body prose starts at y >= 73 and always runs past the
    rail band, so these gates cannot silence real content.
    """
    if region.kind != "prose-line":
        # Bullets and math are never furniture (resolve's content guards
        # skip them during segregation), so the judge never excuses them
        # as chrome. Equation-owned marker lookalikes are handled in
        # check_lists, not here.
        return False
    if _is_margin_furniture(region, view):
        return True
    t = region.text.strip()
    if region.bbox[1] < furniture_head_top(view.height) and len(t) < CHROME_MAX_LEN:
        return True
    if region.bbox[1] > view.height - chrome_foot(view.height) and len(t) < CHROME_MAX_LEN:
        return True
    return region.bbox[2] < CHECK_RAIL_WIDTH_FRAC * view.width and len(t) <= CHECK_SHORT_TEXT_MAX


def _region_tokens(region, view: PageView) -> list[str]:
    text = region.text
    if region.kind == "bullet-line":
        # The marker (•/o/1.) is structure, stripped on emit — don't demand it.
        text = _BULLET_STRIP_RE.sub("", text, count=1)
    return [t for t in _tokens(text) if t not in _JUNK_TOKENS]


def check_recall(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    canon = _collapse(" ".join(_node_text(n) for n in nodes if isinstance(n, dict)))
    canon_tokens = set(_tokens(canon))
    canon_nospace = canon.replace(" ", "")
    total, hit, missing = 0, 0, []
    for r in view.regions:
        if r.kind not in ("prose-line", "bullet-line", "math-run"):
            continue
        if _is_chrome(r, view):
            # Page numbers / running heads in the margin strips are layout
            # chrome, not content. The pipeline correctly stashes them (see
            # resolve._segregate_chrome); the judge must not demand them.
            continue
        toks = _region_tokens(r, view)
        if not toks:
            continue
        if len(toks) < 2:
            # Single glyphs ('Δ', '4', 'm') are below recall's content
            # horizon: equations, labels, and shatter own them. Demanding
            # them here turns every dropped diagram tick into a coverage
            # failure while the content checks stay silent.
            continue
        total += len(toks)
        # Presence is one shared definition (_token_covered): verbatim,
        # demarked, glued (floor 4, as before), or affixed. The affix
        # rules carry their own floors.
        matched = sum(
            1 for t in toks if _token_covered(t, canon_tokens, canon_nospace, CHECK_GLUE_FLOOR)
        )
        hit += matched
        if matched / len(toks) < th["recall_token_match"]:
            missing.append(r.text[:80])
    score = (hit / total) if total else 1.0
    status = (
        "pass" if score >= th["recall"] else ("degraded" if score >= CHECK_COVER_FRAC else "fail")
    )
    ev = [f"token recall {score:.3f} ({hit}/{total})"]
    if missing:
        ev.append(f"{len(missing)} low-match native lines, e.g. {missing[0]!r}")
    return CheckResult(
        status=status, score=score, evidence=ev, action="flagged" if status != "pass" else "none"
    )


def _cluster_votes(votes: list[tuple[float, int]], width: float, total: int) -> int:
    """Count column bands from (x0, chars) votes. A band counts with ≥3
    votes holding ≥5% of page chars (≥30 floor)."""
    if not votes:
        return 0
    total = total or 1
    x0s = sorted({round(x, 1) for x, _ in votes})
    bands: list[list[float]] = []
    for x in x0s:
        # Column-band gap is the pipeline's grid definition (single source;
        # Phase 1 relativizes it once and both sides follow).
        if bands and x - bands[-1][-1] <= max(grid_col_gap(width), CHECK_VOTE_FRAC * width):
            bands[-1].append(x)
        else:
            bands.append([x])
    majors = 0
    for band in bands:
        members = [
            (x, c)
            for x, c in votes
            if any(abs(x - bx) < CHECK_BAND_X_TOL_FRAC * width for bx in band)
        ]
        chars = sum(c for _, c in members)
        # Both bars: relative (5% — a band must matter on its page) and
        # absolute (30 chars ≈ half a text line — below that is debris
        # that happens to align, never a column).
        if len(members) >= CHECK_VOTE_MIN and chars >= max(
            CHECK_VOTE_FRAC * total, CHECK_VOTE_FLOOR
        ):
            majors += 1
    return majors


def _major_bands(boxes: list[tuple], width: float, texts: list[str] | None = None) -> int:
    """Count column bands that carry real content (not indents/captions).

    Node-side voting (the only caller): each node box votes at its x0
    with its full text length. The floor applies to the whole text, not
    the first line — a math-shattered paragraph ('Answer: ov\\n2 − 2gh')
    still opens its column even when its first line is a fragment; the
    box x0 is the paragraph origin regardless. Wrapped continuation
    lines never open columns — nodes don't wrap-split, so every node is
    one paragraph origin by construction. Short fragments (script
    shards, callouts, captions) carry no column information: a band
    counts with ≥3 votes holding ≥5% of page chars (≥30 floor).
    """
    if not boxes:
        return 0
    texts = texts or [""] * len(boxes)
    total = sum(len(t) for t in texts) or 1
    votes: list[tuple[float, int]] = []  # (x0, chars) per node
    for b, t in zip(boxes, texts):
        if len(str(t)) >= CHECK_SENT_MIN_LEN:
            votes.append((b[0], len(str(t))))
    return _cluster_votes(votes, width, total)


def check_columns(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    typed = [
        (n, _box(n))
        for n in nodes
        if isinstance(n, dict)
        and n.get("content", {}).get("type") not in ("figure", "image", "table", "equation")
    ]
    boxes = [b for _, b in typed if b is not None]
    texts = [_node_text(n) for n, b in typed if b is not None]
    # Figure interiors are not column flow either: prose served inside an
    # emitted figure box (diagram legends the attach pass left in flow —
    # too long for labels, wordless math shards) is caption ink, not a
    # column (08c p6: right-side legend paragraphs voting a phantom
    # second band). Tables exclude their node type outright; for figures
    # the prose stays served, but it must not vote. Majority-overlap so
    # body text merely touching art still counts.
    fig_boxes = [
        _box(n)
        for n in nodes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "figure"
    ]
    fig_boxes = [b for b in fig_boxes if b is not None]
    if fig_boxes:
        kept = [
            (n, b)
            for n, b in typed
            if b is None or not any(_overlap(b, fb) > CHECK_OVERLAP_FRAC for fb in fig_boxes)
        ]
        boxes = [b for _, b in kept if b is not None]
        texts = [_node_text(n) for n, b in kept if b is not None]
    gt_regs = [
        r
        for r in view.regions
        if r.kind in ("prose-line", "bullet-line") and not _is_chrome(r, view)
    ]
    # Equations are centered/floating, not column flow: a reassembled
    # display equation ('7.5 = ω = ...' merged from shards) votes at its
    # centered x0 while its native shards never vote (short fragments) —
    # counting equations as bands punishes successful reassembly (05c p3:
    # centered worked-solution equations read as 2 extra "columns").
    # Column structure is carried by prose flow on both sides. The mirror
    # holds too: native fragments the pipeline absorbed into an equation
    # node (07b p2's equation shards voting 2 phantom bands) must not
    # vote — their ink lives in the equation box now, not in a column.
    # Table-internal text is grid content, not column flow — and the node
    # side excludes table nodes from voting. So when the pipeline emitted
    # a table, native lines inside it must not vote as column bands
    # either (06c p8: Definition/Direction columns read as 2 extra
    # "columns"; 06j p3: borderless drag table cells vote 2 phantom
    # bands). Prefer native lattice grids as the zone; without ruling
    # the emitted table box itself bounds the cells. Gated on an emitted
    # table box so prose inside stray ruled rects (note boxes) still
    # votes normally.
    node_tables = [
        _box(n)
        for n in nodes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "table"
    ]
    node_tables = [b for b in node_tables if b is not None]
    eq_boxes = [
        _box(n)
        for n in nodes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "equation"
    ]
    eq_boxes = [b for b in eq_boxes if b is not None]
    # Native fragments absorbed into an emitted equation no longer vote:
    # shatter covers the reassembly, columns must not double-count it.
    if eq_boxes:
        gt_regs = [
            r
            for r in gt_regs
            if not any(
                b[0] - _center_slop(r.bbox)
                <= (r.bbox[0] + r.bbox[2]) / 2
                <= b[2] + _center_slop(r.bbox)
                and b[1] - _center_slop(r.bbox)
                <= (r.bbox[1] + r.bbox[3]) / 2
                <= b[3] + _center_slop(r.bbox)
                for b in eq_boxes
            )
        ]
    if node_tables:
        grids = [
            r.bbox
            for r in view.regions
            if r.kind == "table-grid"
            and any(_overlap(r.bbox, t) > CHECK_OVERLAP_FRAC for t in node_tables)
        ]
        # Union: ruled cells via their grids, unruled zones (header rows
        # above the lattice, borderless tables) via the emitted table box
        # itself. A lattice table box is confirmed structure, so body
        # prose elsewhere still votes normally.
        zones = grids + node_tables
        gt_regs = [
            r for r in gt_regs if not any(_overlap(r.bbox, z) > CHECK_OVERLAP_FRAC for z in zones)
        ]
    # Native side votes per native block (paragraph origins): the block's
    # first line votes at its x0 with the block's chars. Bullets always
    # count as structure (explicit markers are never wraps); long clean
    # openers vote as blocks. Short-opener blocks vote only as aligned
    # runs: cluster the block's lines by x0 (12pt); each run of 3+ lines
    # votes once. A borderless table's cell columns (06d p6: ~20 lines
    # at x150, ~20 at x200) vote; scattered equation shards and figure
    # labels (1–2 lines per x0) never reach a vote. Ruled-table cells
    # live inside grid/table zones (excluded above), so no
    # table-structure gate is needed — alignment itself is the table
    # test. Art-overlapping lines never vote: figure labels ride on art,
    # not in columns. Never per-line a paragraph block: wrap indents
    # would chain.
    art = list(view.image_rects) + [
        b
        for b in view.drawing_rects
        if (b[2] - b[0]) * (b[3] - b[1]) >= art_min_area(view.width, view.height)
    ]
    by_block: dict[int, list] = {}
    for r in gt_regs:
        by_block.setdefault(r.extra.get("block", -1), []).append(r)
    gt_votes: list[tuple[float, int]] = []
    for regs in by_block.values():
        first = regs[0].text
        m = re.search(r"[A-Za-z]", first)
        # Three-way vote: bullets always count as structure (explicit
        # markers are never wraps); long clean openers vote as blocks
        # (paragraph origins); long fragment openers — unbalanced parens
        # (an aside split around art/equation) or lowercase start (a wrap
        # continuation) — never vote, as their x0 is splinter geometry;
        # short heads vote only as aligned x0 runs of 3+ lines
        # (borderless-table cells need it: 06d; scattered shards and
        # labels never align).
        is_bullet = regs[0].kind == "bullet-line"
        long_clean = (
            len(first) >= CHECK_SENT_MIN_LEN
            and first.count("(") == first.count(")")
            and not (bool(m) and m.group(0).islower())
        )
        if is_bullet or long_clean:
            gt_votes.append((regs[0].bbox[0], sum(len(r.text) for r in regs)))
        elif len(first) < CHECK_SENT_MIN_LEN:
            runs: list[list] = []
            for r in sorted(regs, key=lambda r: r.bbox[0]):
                if not r.text.strip() or any(
                    _overlap(r.bbox, a) > FIGURE_OVERLAP_FRAC for a in art
                ):
                    continue
                if runs and r.bbox[0] - runs[-1][-1].bbox[0] <= CHECK_RUN_GAP_FRAC * view.width:
                    runs[-1].append(r)
                else:
                    runs.append([r])
            for run in runs:
                if len(run) >= CHECK_VOTE_MIN:
                    gt_votes.append((run[0].bbox[0], sum(len(r.text.strip()) for r in run)))
    gt_total = sum(len(r.text) for r in gt_regs) or 1
    gt = _cluster_votes(gt_votes, view.width, gt_total)
    mine = _major_bands(boxes, view.width, texts)
    any_geo = boxes or any(_box(n) is not None for n in nodes if isinstance(n, dict))
    if not any_geo and not gt_regs:
        # Blank page (no native content, nothing emitted): correct output
        # is empty. Failing it would punish the right answer.
        return CheckResult(
            status="pass",
            score=1.0,
            evidence=["blank page, no content either side"],
            action="none",
        )
    if not any_geo:
        return CheckResult(
            status="degraded", score=0.0, evidence=["no node geometry"], action="flagged"
        )
    gt = _cluster_votes(gt_votes, view.width, gt_total)
    mine = _major_bands(boxes, view.width, texts)
    ev = [f"native major bands={gt} node major bands={mine}"]
    # Reading-order inversions: stored order vs y,x-sorted order.
    with_box = [n for n in nodes if isinstance(n, dict) and _box(n) is not None]
    ideal = sorted(
        with_box, key=lambda n: ((_box(n) or (0, 0, 0, 0))[1], (_box(n) or (0, 0, 0, 0))[0])
    )
    pos = {id(n): i for i, n in enumerate(ideal)}
    inv = sum(1 for a, b in zip(with_box, with_box[1:]) if pos.get(id(a), 0) > pos.get(id(b), 0))
    ev.append(f"order inversions={inv}")
    ok = abs(gt - mine) <= 1 and inv <= th["order_max_inversions"]
    return CheckResult(
        status="pass" if ok else "degraded",
        score=1.0 if ok else 0.5,
        evidence=ev,
        action="flagged" if not ok else "none",
    )


_OPERATOR_CHARS = "=+-−×÷*/\\<>()[]{}.,;:!?\"'`^_~|"


def _bare(tok: str) -> str:
    """Token with operator/punctuation affixes stripped ('=πr2' → 'πr2')."""
    return tok.strip(_OPERATOR_CHARS)


def _token_covered(
    t: str, canon_set: set[str], canon_nospace: str, glue_floor: int = CHECK_GLUE_DEFAULT
) -> bool:
    """One definition of 'present' for recall and equations-uncovered.

    Verbatim, demarked, or glued inside canonical text ('gravitatio'
    inside 'gravitational' — extraction shards a word the pipeline
    reassembles; the floor keeps short glue honest). Short shards read
    as affixes: a 2-char subscript ('ot' of 'vot') or a single glyph
    ('π' glued in '=πr2') counts when it opens/closes a real canon
    token after operator strip — never as a bare infix ('x' is not in
    'example').
    """
    if t in canon_set or t.translate(_DEMARK) in canon_set:
        return True
    if len(t) >= glue_floor and t in canon_nospace:
        return True
    if len(t) == 2 and any(
        len(c) >= CHECK_GLUE_DEFAULT and (t == c[:2] or t == c[-2:]) for c in canon_set
    ):
        return True
    if len(t) == 1 and any(
        _bare(c.translate(_DEMARK)).startswith(t) or _bare(c.translate(_DEMARK)).endswith(t)
        for c in canon_set
        if len(c) >= 2
    ):
        return True
    if (
        len(t) == 1
        and not (t.isascii() and t.isalnum())
        and any(t in c for c in canon_set if len(c) >= 2)
    ):
        # A single symbol glyph ('π' glued in '2πr', 'θ' in 'θis', '='
        # in 'a=b') reads as infix: symbols never hide inside English
        # words, so a substring hit is the same ink, not a coincidence.
        # ASCII letters/digits stay affix-only above ('x' is not in
        # 'example', '2' is not in '2024').
        return True
    return False


def check_equations(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    eqs = [
        n for n in nodes if isinstance(n, dict) and n.get("content", {}).get("type") == "equation"
    ]
    math_lines = [r for r in view.regions if r.kind in ("math-run", "bullet-line")]
    drifted, uncovered = [], []
    for n in eqs:
        box = _box(n)
        if box is None:
            drifted.append("geometry-less equation")
            continue
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        best = (
            min(
                (
                    0.0
                    if (
                        box[0] - _center_slop(r.bbox)
                        <= (r.bbox[0] + r.bbox[2]) / 2
                        <= box[2] + _center_slop(r.bbox)
                        and box[1] - _center_slop(r.bbox)
                        <= (r.bbox[1] + r.bbox[3]) / 2
                        <= box[3] + _center_slop(r.bbox)
                    )
                    else (
                        abs(cx - (r.bbox[0] + r.bbox[2]) / 2)
                        + abs(cy - (r.bbox[1] + r.bbox[3]) / 2)
                    )
                    for r in math_lines
                ),
                default=float("inf"),
            )
            if math_lines
            else float("inf")
        )
        # Containment anchors: a math-run centered inside the equation's
        # own box is served at the right place even when the node's wide
        # sentence prefix ('subscript: text ... "o" in x ...') pulls its
        # center away. Center distance alone would flag correct placement.
        if best > th["drift_max_dist"]:
            drifted.append((_node_text(n)[:60], round(best, CHECK_MATCH_NDIGITS)))
    # Native math lines with no nearby equation node AND whose tokens are
    # missing from canonical text.  Inline math covered by prose ("v = at
    # + v0" inside a paragraph) is legitimately not an equation node —
    # only truly absent math counts as uncovered. Label-owned lines live
    # on their figure (a 'Δx' axis label is not a missing equation).
    canon_text = _collapse(" ".join(_node_text(n) for n in nodes if isinstance(n, dict)))
    canon = _tokens(canon_text)
    canon_set = set(canon)
    canon_nospace = canon_text.replace(" ", "")
    label_toks: set[str] = set()
    for n in nodes:
        if not isinstance(n, dict):
            continue
        md = n.get("content", {}).get("metadata", {}) or {}
        for lb in md.get("figure_labels", []) or []:
            label_toks.update(_tokens(str(lb)))
    eq_boxes = [_box(n) for n in eqs]
    eq_boxes = [b for b in eq_boxes if b is not None]
    for r in [x for x in view.regions if x.kind == "math-run"]:
        toks = _region_tokens(r, view)
        if not toks:
            continue
        if all(t in label_toks for t in toks):
            continue
        covered = sum(
            1 for t in toks if _token_covered(t, canon_set, canon_nospace, CHECK_GLUE_DEFAULT)
        )
        # Same presence definition as recall (see _token_covered): short
        # shards read as affixes, never bare infixes.
        if covered / len(toks) >= th["recall_token_match"]:
            continue
        cx, cy = (r.bbox[0] + r.bbox[2]) / 2, (r.bbox[1] + r.bbox[3]) / 2
        best = (
            min(
                (abs(cx - (b[0] + b[2]) / 2) + abs(cy - (b[1] + b[3]) / 2) for b in eq_boxes),
                default=float("inf"),
            )
            if eq_boxes
            else float("inf")
        )
        if best > th["drift_max_dist"]:
            uncovered.append(r.text[:80])
    ev = [f"equations={len(eqs)} drifted={len(drifted)} uncovered_math_lines={len(uncovered)}"]
    for d in drifted[:3]:
        ev.append(f"drifted: {d!r}")
    for u in uncovered[:3]:
        ev.append(f"uncovered: {u!r}")
    status = "pass" if not drifted and not uncovered else ("degraded" if not drifted else "fail")
    return CheckResult(
        status=status,
        score=1.0 if status == "pass" else 0.5,
        evidence=ev,
        action="flagged" if status != "pass" else "none",
    )


def check_lists(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    boxes = [(n, _box(n)) for n in nodes if isinstance(n, dict)]
    eq_boxes = [
        b
        for n, b in boxes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "equation" and b is not None
    ]
    native_bullets = []
    body_sizes = sorted(
        r.extra.get("size", 0)
        for r in view.regions
        if r.kind == "prose-line" and r.extra.get("size", 0) > 0
    )
    body_med = body_sizes[len(body_sizes) // 2] if body_sizes else 0.0
    for r in view.regions:
        if r.kind != "bullet-line":
            continue
        if _is_chrome(r, view):
            continue
        size = r.extra.get("size", 0)
        if body_med > 0 and 0 < size < small_size(body_med):
            # Subscript-size marker lookalike ('o x' at 6.3pt on an 11pt
            # page): shattered inline-math debris, not a list marker. A
            # real marker is set at body size; fragments below the script
            # floor (0.85×) cannot open list items. Recall still holds
            # these lines to their stripped-token account — this only
            # stops demanding list structure from formula shards.
            continue
        cx = (r.bbox[0] + r.bbox[2]) / 2
        cy = (r.bbox[1] + r.bbox[3]) / 2
        if any(
            b[0] - _center_slop(r.bbox) <= cx <= b[2] + _center_slop(r.bbox)
            and b[1] - _center_slop(r.bbox) <= cy <= b[3] + _center_slop(r.bbox)
            for b in eq_boxes
        ):
            # Formula ink mimicking markers: tiny subscript shards ('o x')
            # centered inside an equation's box are display-math debris the
            # pipeline correctly absorbs — not list items.
            continue
        native_bullets.append(r)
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
    ev = [
        f"native bullets={len(native_bullets)} canonical items={items} double_bullets={len(doubles)}"
    ]
    ev.extend(f"double: {d!r}" for d in doubles[:3])
    ok = not doubles and (not native_bullets or items > 0)
    return CheckResult(
        status="pass" if ok else "degraded",
        score=1.0 if ok else 0.5,
        evidence=ev,
        action="flagged" if not ok else "none",
    )


def check_scripts(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    canon = " ".join(_node_text(n) for n in nodes if isinstance(n, dict))
    marks = view.script_marks
    hit = 0
    for ch, kind in marks:
        want = ch.translate(_SUPER_MAP if kind == "super" else _SUB_MAP)
        if want in canon or ch in canon:
            hit += 1
    score = (hit / len(marks)) if marks else 1.0
    if score >= CHECK_PASS_SCORE:
        status = "pass"
    elif score >= CHECK_DEGRADED_SCORE:
        status = "degraded"
    else:
        status = "fail"
    return CheckResult(
        status=status,
        score=score,
        evidence=[f"script marks {hit}/{len(marks)} recovered"],
        action="flagged" if status != "pass" else "none",
    )


def check_figures_tables_labels(
    nodes: list[dict], page_no: int, view: PageView, th: dict
) -> CheckResult:
    figs = [
        n for n in nodes if isinstance(n, dict) and n.get("content", {}).get("type") == "figure"
    ]
    tables = [
        n for n in nodes if isinstance(n, dict) and n.get("content", {}).get("type") == "table"
    ]
    ev = [
        f"figures={len(figs)} tables={len(tables)} native_art={len(view.image_rects)} native_grids={len([r for r in view.regions if r.kind == 'table-grid'])}"
    ]
    # Art = embedded rasters + ruled vector rects at/above the pipeline's
    # own art floor (30×20pt). Thresholds must agree: a stricter check
    # floor flags legitimate small frames the pipeline correctly emits.
    art = list(view.image_rects) + [
        b
        for b in view.drawing_rects
        if (b[2] - b[0]) * (b[3] - b[1]) >= art_min_area(view.width, view.height)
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
            if len(s) > LABEL_MAX_LEN_CHARS or (
                len(s) > CHECK_SHORT_TEXT_MAX and SENTENCE_RE.search(s)
            ):
                violations.append(f"label looks like prose: {s[:60]!r}")
                break
        if box is not None and art:
            best = max((_overlap(box, r) for r in art), default=0.0)
            if best < CHECK_ART_COVER_MIN:
                violations.append("figure box overlaps no art (raster or vector)")
                break
    for v in violations[:4]:
        ev.append(v)
    status = "pass" if not violations else "degraded"
    return CheckResult(
        status=status,
        score=1.0 if not violations else 0.5,
        evidence=ev,
        action="flagged" if violations else "none",
    )


def check_duplicates(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    # Key includes geometry: the same token at two positions (two ``∆t``
    # denominators in two fractions) is legitimate repetition. Only
    # byte-identical repeats at the SAME spot count — matching the
    # pipeline's own exact-dedup semantics. Geometry-less nodes fall back
    # to a text-only key.
    seen: dict[tuple, int] = {}
    for n in nodes:
        if not isinstance(n, dict):
            continue
        box = _box(n)
        geo = tuple(round(v, 1) for v in box) if box else None
        key = (n.get("content", {}).get("type"), _collapse(_node_text(n))[:200], geo)
        if key[1]:
            seen[key] = seen.get(key, 0) + 1
    dupes = {k: v for k, v in seen.items() if v > 1}
    ev = [f"duplicate groups={len(dupes)}"]
    for (t, txt, _geo), v in list(dupes.items())[:3]:
        ev.append(f"x{v} {t}: {txt[:60]!r}")
    return CheckResult(
        status="pass" if not dupes else "degraded",
        score=1.0 if not dupes else 0.5,
        evidence=ev,
        action="flagged" if dupes else "none",
    )


_DUP_STOPWORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "of",
        "to",
        "in",
        "on",
        "and",
        "or",
        "is",
        "are",
        "was",
        "were",
        "it",
        "its",
        "as",
        "at",
        "by",
        "for",
        "with",
        "that",
        "this",
        # Bare operators are grammar shared by every equation, not lexical
        # content: two legend entries sharing '=' + one word ('slope')
        # state different facts. (Dashes/parens never reach here — the
        # tokenizer junks them; these are the survivors.)
        "=",
        "+",
        "*",
        "/",
        "<",
        ">",
        "±",
        "×",
        "÷",
        "≠",
        "≤",
        "≥",
        "≈",
        "^",
    }
)


# Operator tokens surviving tokenization: a flow line carrying one is
# equation ink ('τ =', '= 0 3. = 0.55s'), never a label restatement.
_MATH_OP_TOKS = frozenset(
    {
        "=",
        "+",
        "-",
        "*",
        "/",
        "<",
        ">",
        "±",
        "×",
        "÷",
        "≠",
        "≤",
        "≥",
        "≈",
        "^",
    }
)


def _content_toks(toks: set[str]) -> set[str]:
    return {t for t in toks if t not in _DUP_STOPWORDS}


def _node_covers_region(node_box: tuple | None, region) -> bool:
    """True when a node's box covers a native region's center (flow home)."""
    if node_box is None:
        return False
    cx = (region.bbox[0] + region.bbox[2]) / 2
    cy = (region.bbox[1] + region.bbox[3]) / 2
    _sl = _center_slop(region.bbox)
    return (
        node_box[0] - _sl <= cx <= node_box[2] + _sl
        and node_box[1] - _sl <= cy <= node_box[3] + _sl
    )


def _region_home(region, boxes: list, nodes: list[dict]) -> int | None:
    """The node that actually owns a native line: geometry proposes, text
    disposes. A line whose center falls inside a node's box but whose
    tokens appear nowhere in that node (inline-art debris geometrically
    covered by a paragraph box) belongs to another home — or none.
    Returns the covering node index with max token overlap, else None.
    """
    rtoks = set(_tokens(region.text))
    if not rtoks:
        return None
    rtoks_x = set(_tokens(region.text.translate(_DEMARK)))
    best, best_hit = None, 0
    for i, (_n, box) in enumerate(boxes):
        if not _node_covers_region(box, region):
            continue
        ntoks = set(_tokens(_node_text(_n)))
        ntoks_x = set(_tokens(_node_text(_n).translate(_DEMARK)))
        hit = len((rtoks | rtoks_x) & (ntoks | ntoks_x))
        if hit > best_hit:
            best, best_hit = i, hit
    return best


def _opens_paragraph(text: str) -> bool:
    """True when a line opens like a paragraph: first alphabetic char
    uppercase (after PUA/marker strip). A lowercase opening ('because
    ...' — an extraction-scattered wrap whose arrow fragment landed at
    an offset x) is a continuation, never a paragraph break: real breaks
    open with capitals. No alpha (digits/punct) keeps current behavior.
    """
    s = PUA_RE.sub("", text or "")
    s = _BULLET_STRIP_RE.sub("", s, count=1).lstrip()
    for ch in s:
        if ch.isalpha():
            return ch.isupper()
    return True


def check_fusion(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    """One canonical text node must not fuse distinct paragraphs.

    Native PyMuPDF blocks are paragraph-ISH: a paragraph interrupted by a
    figure (or shattered by inline-fraction extraction) arrives as several
    blocks, and reassembling it is CORRECT — block counting alone cannot
    tell reassembly from fusion. A fused boundary needs paragraph-break
    evidence between two consecutive native lines inside one node: a wide
    leading gap (>1.5x the page median pitch) or a first-line indent
    (right jump >15pt). Tight, flush-wrapped lines are one paragraph even
    across native blocks. Generic: geometry only, no content rules.
    """
    pitches = []
    for r in view.regions:
        pitches.append(r.bbox[3] - r.bbox[1])
    med_pitch = (
        sorted(pitches)[len(pitches) // 2] if pitches else CHECK_PITCH_FALLBACK_FRAC * view.height
    )
    by_block: dict[int, list] = {}
    for r in view.regions:
        if r.kind not in ("prose-line", "bullet-line", "math-run"):
            continue
        if _is_chrome(r, view):
            continue
        by_block.setdefault(r.extra.get("block", -1), []).append(r)
    violations = []
    boxes = [(n, _box(n)) for n in nodes if isinstance(n, dict)]
    for idx, n in enumerate(nodes):
        if not isinstance(n, dict):
            continue
        if n.get("content", {}).get("type") not in ("paragraph", "text", "text_item", "heading"):
            continue
        if _box(n) is None:
            continue
        covered = [
            r
            for r in view.regions
            if r.kind in ("prose-line", "bullet-line", "math-run")
            and not _is_chrome(r, view)
            and _region_home(r, boxes, nodes) == idx
        ]
        covered.sort(key=lambda r: (r.bbox[1], r.bbox[0]))
        for a, b in zip(covered, covered[1:]):
            if a.extra.get("block") == b.extra.get("block"):
                continue
            gap = b.bbox[1] - a.bbox[3]
            indent = b.bbox[0] - a.bbox[0]
            # A hanging-indent wrap (indented continuation of an
            # unterminated line) is one paragraph, not a fusion — the
            # rejoin rule owns these; flag only real paragraph breaks
            # (an indent that opens daylight, not a tight wrap).
            if gap >= 0 and not (
                gap > CHECK_PARA_GAP_MULT * med_pitch or indent > rejoin_indent_step(med_pitch)
            ):
                continue
            if (
                gap >= 0
                and indent > rejoin_indent_step(med_pitch)
                and gap <= CHECK_PARA_GAP_MULT * med_pitch
                and not b.text[:1].isupper()
                and not _MARKER_RE.match(b.text)
                and (a.text.rstrip()[-1:] or "") not in ".!?:;"
            ):
                continue
            # A heading-intro join ('Notes:' + the note it labels) reads as
            # one head, not a fusion — the ':' introduces what follows.
            # (Two unrelated heads fusing is still caught: the merge gate
            # splits those upstream, so no fused node reaches this test.)
            if (
                n.get("content", {}).get("type") == "heading"
                and gap >= 0
                and gap <= CHECK_PARA_GAP_MULT * med_pitch
                and (a.text.rstrip()[-1:] or "") == ":"
            ):
                continue
            # Fragment-indent exemption: a short line (<15 chars: inline
            # math shard 'NF', caption 'TF .') cannot open a paragraph —
            # its indent is fragment geometry, not a first-line indent.
            # Gap evidence stands on its own.
            if (
                len(a.text.strip()) < CHECK_SENT_MIN_LEN
                or len(b.text.strip()) < CHECK_SENT_MIN_LEN
            ):
                if not (gap >= 0 and gap > CHECK_PARA_GAP_MULT * med_pitch):
                    continue
            if gap >= 0 and (
                gap > CHECK_PARA_GAP_MULT * med_pitch
                or (
                    indent > rejoin_indent_step(med_pitch)
                    and gap > CHECK_SPLIT_GAP_MULT * med_pitch
                    and _opens_paragraph(b.text)
                )
            ):
                violations.append(
                    f"{_node_text(n)[:60]!r} fuses paragraphs "
                    f"(gap {gap:.0f}pt, indent {indent:.0f}pt)"
                )
                break
    ev = [f"fused_nodes={len(violations)}"]
    ev.extend(violations[:3])
    return CheckResult(
        status="pass" if not violations else "fail",
        score=1.0 if not violations else 0.0,
        evidence=ev,
        action="flagged" if violations else "none",
    )


def check_shatter(nodes: list[dict], page_no: int, view: PageView, th: dict) -> CheckResult:
    """One native paragraph block must not scatter across many nodes.

    The inverse of fusion: a native block of ≥3 lines whose lines land in
    >2 canonical nodes is shattered (formula debris, split paragraphs).
    A block split across exactly 2 nodes still fails when one side is an
    orphan tail (≤30% of the block's chars far from its paragraph).
    Lines with no covering node count as lost homes (dropped ink).
    Figure-label lines owned by a figure are that figure's home, not
    shatter — they are excluded via the label token set.
    """
    label_toks: set[str] = set()
    for n in nodes:
        if not isinstance(n, dict):
            continue
        md = n.get("content", {}).get("metadata", {}) or {}
        for lb in md.get("figure_labels", []) or []:
            label_toks.update(_tokens(str(lb)))
    # Native art regions: short ink overlapping art is figure-owned
    # (diagram labels, axis tags, panel numbers) — not paragraph shatter.
    art = list(view.image_rects) + [
        b
        for b in view.drawing_rects
        if (b[2] - b[0]) * (b[3] - b[1]) >= art_min_area(view.width, view.height)
    ]
    boxes = [(n, _box(n)) for n in nodes if isinstance(n, dict)]
    by_block: dict[int, list] = {}
    for r in view.regions:
        if r.kind not in ("prose-line", "bullet-line", "math-run"):
            continue
        if _is_chrome(r, view):
            continue
        if not r.text.strip():
            continue
        # Label-owned lines live on the figure; don't count them as shatter.
        rtoks = _tokens(r.text)
        if rtoks and all(t in label_toks for t in rtoks):
            continue
        if len(r.text.strip()) < CHECK_SENT_MIN_LEN and any(
            _overlap(r.bbox, a) > FIGURE_OVERLAP_FRAC for a in art
        ):
            continue
        by_block.setdefault(r.extra.get("block", -1), []).append(r)
    violations = []
    for bi, regs in by_block.items():
        if len(regs) < CHECK_VOTE_MIN:
            continue
        # Chrome bands (headers/rails/footers grouped by proximity) are not
        # paragraphs: without at least one real prose-length line, scattering
        # their short lines across title/footer/rail homes is correct routing.
        if not any(len(r.text.strip()) >= LABEL_MAX_LEN_CHARS for r in regs):
            continue
        # Side-by-side native block: lines rooted in two column bands
        # (text list left, equation column right fused by proximity) are
        # two flows, not one paragraph — the pipeline correctly routes
        # each to its column (emit pairs them as row mates). Shatter owns
        # paragraphs; column routing is the columns check's. A paragraph
        # indent is tens of points; a column gutter is hundreds.
        x0s = sorted(r.bbox[0] for r in regs)
        splits = [(x0s[i + 1] - x0s[i], i) for i in range(len(x0s) - 1)]
        gap, at = max(splits) if splits else (0.0, -1)
        if gap > CHECK_SPLIT_GAP_FRAC * view.width and at >= 1 and len(x0s) - at - 1 >= 2:
            continue
        total = sum(len(r.text.strip()) for r in regs)
        if total < CHECK_VOTE_FLOOR:
            continue
        homes: dict[int, int] = {}
        region_home: dict[int, int | None] = {}
        lost = 0
        for k, r in enumerate(regs):
            found = _region_home(r, boxes, nodes)
            region_home[k] = found
            if found is None:
                lost += 1
            else:
                homes[found] = homes.get(found, 0) + len(r.text.strip())
        # Single-glyph fallback (check-side leniency, never a violation):
        # a ≤4-char region that token matching misses ('o' vs 'cos',
        # 's' fused spacelessly) still proves its ink when its collapsed
        # text sits inside a geometrically covering node that already
        # homes a sibling line. Gated to existing homes (can only shrink
        # the lost count, never grow the home set) and to interior
        # lines (first/last homes drive the orphan-inversion test, so
        # they stay strict-token).
        if lost and len(homes) >= 1:
            existing = set(homes)
            first_home, last_home = region_home[0], region_home[len(regs) - 1]
            for k, r in enumerate(regs):
                if region_home[k] is not None:
                    continue
                needle = _collapse(r.text.strip())
                if not needle or len(needle) > CHECK_NEEDLE_MAX_LEN:
                    continue
                needle_sq = re.sub(r"\s+", "", needle)
                for i in sorted(existing):
                    try:
                        _n, _b = boxes[i]
                    except (IndexError, TypeError):
                        continue
                    if not _node_covers_region(_b, r):
                        continue
                    # Boundary lines drive the orphan-inversion test, so a
                    # fallback there must not invert the order: a first
                    # line may only join at/after the last home, a last
                    # line at/before the first home. Interior lines cannot
                    # move either endpoint.
                    if k == 0 and last_home is not None and i > last_home:
                        continue
                    if k == len(regs) - 1 and first_home is not None and i < first_home:
                        continue
                    hay = _collapse(_node_text(_n))
                    if needle in hay or needle_sq in re.sub(r"\s+", "", hay):
                        region_home[k] = i
                        homes[i] = homes.get(i, 0) + len(r.text.strip())
                        lost -= 1
                        break
        nhomes = len(homes) + (1 if lost else 0)
        # Heterogeneous homes (list + heading + list) are classification
        # routing, not shattering: each line found its right role-home
        # (bullets to lists, titles to headings). Shatter means a uniform
        # block torn across same-type homes — a paragraph in pieces.
        home_types = set()
        for i in homes:
            try:
                home_types.add(boxes[i][0].get("content", {}).get("type"))
            except (IndexError, AttributeError):
                pass
        if len(home_types) > 1:
            continue
        # An orphan tail is harmful when it is REORDERED (tail served
        # before its head) or INTERLEAVED (foreign nodes between head and
        # tail). A clean adjacent split in native order preserves every
        # word in reading order — degraded fidelity, not corruption.
        order = sorted(homes)
        first_home, last_home = region_home[0], region_home[len(regs) - 1]
        inverted = first_home is not None and last_home is not None and last_home < first_home
        interleaved = len(order) >= 2 and (max(order) - min(order) + 1 > len(order))
        orphan = (
            len(homes) == 2
            and not lost
            and min(homes.values()) <= CHECK_ORPHAN_SHARE_FRAC * total
            and (inverted or interleaved)
        )
        if nhomes > 2 or orphan:
            violations.append(
                f"native block {bi} ({len(regs)} lines) over {nhomes} homes"
                + (f", {lost} lines lost" if lost else "")
                + (" (orphan tail)" if orphan and nhomes <= 2 else "")
            )
    ev = [f"shattered_blocks={len(violations)}"]
    ev.extend(violations[:3])
    return CheckResult(
        status="pass" if not violations else "fail",
        score=1.0 if not violations else 0.0,
        evidence=ev,
        action="flagged" if violations else "none",
    )


def _near_pad(box: tuple, fb: tuple, pad: float) -> bool:
    if (
        box[0] >= fb[0] - pad
        and box[1] >= fb[1] - pad
        and box[2] <= fb[2] + pad
        and box[3] <= fb[3] + pad
    ):
        return True
    ix0, iy0 = max(box[0], fb[0]), max(box[1], fb[1])
    ix1, iy1 = min(box[2], fb[2]), min(box[3], fb[3])
    return ix1 > ix0 and iy1 > iy0


def check_cross_type_duplicates(
    nodes: list[dict], page_no: int, view: PageView, th: dict
) -> CheckResult:
    """Caption text must live in exactly one home: labels or flow, not both.

    Labels live on figures: a flow node far from all art cannot duplicate
    a label — a body term merely shares words with it ('center of mass'
    defines the term; the 'center' label annotates a diagram). So only
    flow nodes in a figure neighborhood (overlap or 15pt near-pad, the
    pipeline's own attach horizon) are candidates. Cross-type by
    construction — the node-to-node duplicates check can never see it.
    """
    labels: list[str] = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        md = n.get("content", {}).get("metadata", {}) or {}
        for lb in md.get("figure_labels", []) or []:
            if str(lb).strip():
                labels.append(str(lb))
    if not labels:
        return CheckResult(status="pass", score=1.0, evidence=["no figure labels"], action="none")
    figs = [
        _box(n)
        for n in nodes
        if isinstance(n, dict) and n.get("content", {}).get("type") == "figure"
    ]
    figs = [b for b in figs if b is not None]
    # Near-art horizon mirrors the pipeline's attach horizon
    # (near_pad x median line height): same definition, page-derived.
    _heights = sorted(
        r.bbox[3] - r.bbox[1]
        for r in view.regions
        if r.kind in ("prose-line", "bullet-line", "math-run") and r.bbox[3] > r.bbox[1]
    )
    _med_h = _heights[len(_heights) // 2] if _heights else 0.0
    _pad = near_pad(_med_h)
    violations = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        if n.get("content", {}).get("type") not in ("paragraph", "text", "text_item", "list"):
            continue
        box = _box(n)
        if box is None or not any(_near_pad(box, fb, _pad) for fb in figs):
            continue
        ftoks = set(_tokens(_node_text(n)))
        if not ftoks:
            continue
        for lb in labels:
            ltoks = _content_toks(set(_tokens(lb)))
            if not ltoks:
                continue
            if len(ltoks) == 1:
                # Single-token labels ('10', 'Drag'): only a debris-short
                # flow line restating that token is a duplicate — and only
                # when it adds almost nothing (≤10 chars). A caption/title
                # mentioning it ('Measured Drag Coefficients', prose with
                # '− 10') is not. Two shapes are never restatements:
                # equation ink (a flow carrying a math operator — 'τ =',
                # '= 0 3. = 0.55s' — states a value, it does not reprint
                # the diagram token) and a flow adding content words
                # ('best-fit line' vs token 'line' names something else).
                if ftoks & _MATH_OP_TOKS:
                    continue
                if _content_toks(ftoks) - ltoks:
                    continue
                flow_sq = re.sub(r"\s+", "", _collapse(_node_text(n)))
                lab_sq = re.sub(r"\s+", "", _collapse(lb))
                if (
                    len(_content_toks(ftoks)) <= CHECK_VOTE_MIN
                    and next(iter(ltoks)) in ftoks
                    and len(flow_sq) - len(lab_sq) <= CHECK_SEQ_SLACK_MAX
                ):
                    violations.append(f"{_node_text(n)[:60]!r} duplicates label {lb[:40]!r}")
                    break
                continue
            # Overlap counts on content tokens both sides: bare operators
            # are grammar, not duplicable content (see _DUP_STOPWORDS).
            cftoks = _content_toks(ftoks)
            # Symmetric statements sharing boilerplate ('the center of
            # mass of the LEFT part' vs '... RIGHT part') are distinct
            # facts, not double renders: when BOTH sides contribute
            # exclusive content tokens, neither subsumes the other. A
            # true dupe has one side subsumed (the ≤10-char gate below
            # bounds the extra ink).
            if (ltoks - cftoks) and (cftoks - ltoks):
                continue
            if (
                len(ltoks & cftoks)
                >= max(PAIR_MIN_COUNT, int(CHECK_TOK_OVERLAP_FRAC * len(ltoks)))
            ) or (
                len(ftoks) <= CHECK_LABEL_TOK_MAX
                and len(ltoks & cftoks)
                >= max(
                    PAIR_MIN_COUNT,
                    int(CHECK_TOK_OVERLAP_FRAC * len(cftoks or ftoks)),
                )
            ):
                # Same-length gate as the single-token rule and resolve's
                # dedupe: a long sentence mentioning a value ('The scale
                # ... measures 100 N, because ...') is not the same ink as
                # the '100 N' diagram label — only a label-length flow line
                # (adds ≤10 chars) double-renders. Without this, every
                # value mention in prose flags after punctuation-strip.
                flow_sq = re.sub(r"\s+", "", _collapse(_node_text(n)))
                lab_sq = re.sub(r"\s+", "", _collapse(lb))
                # Same leading-match rule as the pipeline's dedupe: a label
                # the flow merely mentions mid-phrase ('Long' + 'Radio
                # Waves') is not the same ink twice — only a label-length
                # flow line opening with the label double-renders.
                if (
                    flow_sq.startswith(lab_sq)
                    and len(flow_sq) - len(lab_sq) <= CHECK_SEQ_SLACK_MAX
                ):
                    violations.append(f"{_node_text(n)[:60]!r} duplicates label {lb[:40]!r}")
                    break
    # De-dupe identical evidence; one bad line may match several nodes.
    violations = list(dict.fromkeys(violations))
    ev = [f"label_flow_dupes={len(violations)}"]
    ev.extend(violations[:3])
    return CheckResult(
        status="pass" if not violations else "fail",
        score=1.0 if not violations else 0.0,
        evidence=ev,
        action="flagged" if violations else "none",
    )


_O_LEAD_RE = re.compile(r"^\s*o\s+", re.IGNORECASE)


def _run_covered(item_text: str, view: PageView) -> bool:
    """True when a stripped item's tokens are covered by a contiguous
    document-order run starting with a bullet or o-leading line.

    Extraction shatters one visual line across native blocks ('o v=' /
    '2πr' / 'T Everyone ...'), so the run crosses block boundaries (cap
    5 regions: one visual line, not a paragraph collection). The
    bullet/o-leading start is the D3 guard: prose-led runs never qualify,
    so a promoted paragraph stays flagged. The pipeline only fuses
    same-baseline touching ink, so a covered run is the same ink."""
    itoks = set(_tokens(_BULLET_STRIP_RE.sub("", item_text, count=1)))
    if len(itoks) < 2:
        return False
    regions = view.regions
    for i, r in enumerate(regions):
        if not (r.kind == "bullet-line" or _O_LEAD_RE.match(r.text)):
            continue
        run_toks: set[str] = set()
        for o in regions[i : i + CHECK_RUN_WINDOW]:
            run_toks |= set(_tokens(_BULLET_STRIP_RE.sub("", o.text, count=1)))
        if run_toks and len(itoks & run_toks) >= max(
            PAIR_MIN_COUNT, int(CHECK_TOK_SHARE_FRAC * min(len(itoks), len(run_toks)))
        ):
            return True
    return False


def check_list_legitimacy(
    nodes: list[dict], page_no: int, view: PageView, th: dict
) -> CheckResult:
    """Every list item must come from a bulleted native line.

    A list containing items that match no native bullet-line (stripped
    token overlap) holds mistyped prose: the pipeline promoted a paragraph
    or a wrapped tail, not a list. Per-item (not per-list): wrapped
    continuations merge into their bullet's item at emit, so a healthy
    item always overlaps its bullet line; a mixed list still flags its
    prose impostors while keeping its legitimate bullets.
    """
    bullets = [r for r in view.regions if r.kind == "bullet-line"]
    bullet_sets = [set(_tokens(_BULLET_STRIP_RE.sub("", r.text, count=1))) for r in bullets]
    # Wrap extension: emit appends a bullet's wrapped continuations (and
    # shattered fraction tails like the '1' of '1/2') into its item, so a
    # healthy item is bullet tokens PLUS tokens from the non-bullet native
    # lines trailing its bullet. Extend each bullet's set with those
    # followers (up to the next bullet) — extras must come from the
    # neighborhood, never from nowhere. Preceding shatter ('15' before
    # 'o = −') is owned by _run_covered below, which keys on the
    # marker-led start. The core anchor (below) still pins every item to
    # a real bullet line.
    regions = view.regions
    ext_sets: list[set] = []
    for i, r in enumerate(regions):
        if r.kind != "bullet-line":
            continue
        ext = set(_tokens(_BULLET_STRIP_RE.sub("", r.text, count=1)))
        for nxt in regions[i + 1 :]:
            if nxt.kind == "bullet-line":
                break
            ext |= set(_tokens(nxt.text))
        ext_sets.append(ext)
    violations = []
    for n in nodes:
        if not isinstance(n, dict) or n.get("content", {}).get("type") != "list":
            continue
        items = n.get("content", {}).get("items", []) or []
        for it in items:
            tx = it.get("text", "") if isinstance(it, dict) else ""
            if isinstance(tx, dict):
                tx = "".join(r.get("text", "") for r in tx.get("runs", []) if isinstance(r, dict))
            itoks = set(_tokens(str(tx)))
            if not itoks:
                continue
            if any(itoks == bs and bs for bs in bullet_sets):
                continue  # exact single-token match ('2.1.B.3')
            # A single-token item ('v' — a symbol stub fused from a
            # shattered definition line) is below the structure horizon:
            # it cannot be a prose impostor (those are phrases), and its
            # token is held to account by recall/equations. It passes when
            # the token lives in some bullet's own block (same ink).
            if len(itoks) == 1 and any(next(iter(itoks)) in ext for ext in ext_sets):
                continue
            # Marker-led shatter: the pipeline fuses one visual line the
            # extractor shattered ('o v=' + '2πr' + 'T Everyone ...' from
            # AP p14). The 'o'-fragment alone reads as debris, but fused it
            # opens the item — so a contiguous same-block run starting
            # with a bullet or o-leading line covers the whole item.
            # Prose-led runs never qualify (a promoted paragraph stays
            # flagged); runs cap at 4 regions (one visual line).
            if _run_covered(str(tx), view):
                continue
            if not any(
                bs
                and len(itoks & bs)
                >= max(
                    PAIR_MIN_COUNT,
                    int(CHECK_TOK_SHARE_FRAC * min(len(itoks), len(bs))),
                )
                for bs in bullet_sets
            ):
                # Wrap-glued item ('∆x= vit+ 1' from bullet 'o ∆x= vit+'
                # plus its shattered '1' tail): the core must still anchor
                # on a real bullet line, with every extra token covered by
                # the bullet's trailing neighborhood.
                if not any(
                    bs
                    and (itoks & bs)
                    and (itoks - bs) <= ext
                    and len(itoks & ext)
                    >= max(
                        PAIR_MIN_COUNT,
                        int(CHECK_TOK_SHARE_FRAC * min(len(itoks), len(ext))),
                    )
                    for bs, ext in zip(bullet_sets, ext_sets)
                ):
                    s = str(tx)
                    violations.append(f"non-bulleted list item: {s[:60]!r}")
    if not bullets and any(
        isinstance(n, dict) and n.get("content", {}).get("type") == "list" for n in nodes
    ):
        violations.append("lists emitted but native has zero bullet lines")
    ev = [f"illegitimate_lists={len(violations)}"]
    ev.extend(violations[:3])
    return CheckResult(
        status="pass" if not violations else "fail",
        score=1.0 if not violations else 0.0,
        evidence=ev,
        action="flagged" if violations else "none",
    )


def _slash_fold(t: str) -> str:
    """Slash-insensitive token fold for native-vs-latex comparison."""
    return t.replace("/", "")


# Native region kinds carrying readable text (identity duty for the
# relative-placement boundary probes; art/table regions belong to
# their own checks).
_NATIVE_TEXT_KINDS = frozenset({"prose-line", "bullet-line", "math-run", "caption"})


def check_relative_placement(
    nodes: list[dict], page_no: int, view: PageView, th: dict
) -> CheckResult:
    """Equation members keep the relative relations our labels promise.

    Relative-only: never measures against native coordinates (the pipeline
    intentionally moves characters). Our labels are the spec — script_role,
    fraction bars, EQUATION_SET grouping — and the member boxes stamped at
    emit are the evidence. The native PageView serves identity only: is
    there ink in the gaps, and who are the true neighbors. Boundary probes
    anchor each equation's first/last glyph to its left, right, top, and
    bottom context. Nodes without member boxes (pre-stamp books) are
    skipped, never flagged.
    """
    slop_ratio = float(
        th.get("placement_slop_ratio", CHECK_TABLE_MIN_COVER) or CHECK_TABLE_MIN_COVER
    )
    max_per_node = int(
        th.get("placement_max_items_per_node", CHECK_MIN_EVIDENCE) or CHECK_MIN_EVIDENCE
    )
    items: list[dict] = []
    failed: set[str] = set()  # condemned nodes: already failed, no pile-on
    per_node: dict[str, int] = {}

    def _item(sev: str, sub: str, msg: str, nids: list, rids: list | None = None) -> None:
        if not nids:
            return
        first = str(nids[0])
        if first in failed:
            return  # condemned-node short-circuit
        if per_node.get(first, 0) >= max_per_node:
            return  # per-node cap: one defect per node is enough signal
        per_node[first] = per_node.get(first, 0) + 1
        if sev == "fail":
            failed.add(first)
        items.append(
            {
                "severity": sev,
                "subkind": sub,
                "message": msg,
                "node_ids": [str(i) for i in nids],
                "region_ids": [int(r) for r in (rids or [])],
            }
        )

    eqns = [
        n
        for n in nodes
        if isinstance(n, dict) and (n.get("content") or {}).get("type") == "equation"
    ]
    boxes_all: list[tuple] = []
    canon_parts: list[str] = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        b = _box(n)
        if b is not None:
            boxes_all.append(
                (
                    str(n.get("id", "")),
                    b,
                    (n.get("content") or {}).get("type") == "form_area"
                    and bool((n.get("metadata") or {}).get("workspace")),
                )
            )
        try:
            canon_parts.append(_node_text(n))
        except Exception:  # noqa: BLE001 — text never blocks geometry
            continue
    canon_toks = set(_slash_fold(t) for t in _tokens(" ".join(canon_parts)))
    judged = 0
    skipped = 0
    for n in eqns:
        nid = str(n.get("id", ""))
        meta = n.get("metadata") or {}
        members = []
        for m in meta.get("member_boxes") or []:
            if not isinstance(m, dict):
                continue
            try:
                x, y = float(m.get("x", 0)), float(m.get("y", 0))
                w, h = float(m.get("width", 0)), float(m.get("height", 0))
            except (TypeError, ValueError):
                continue
            if w <= 0 or h <= 0:
                continue
            members.append(
                (x, y, x + w, y + h, str(m.get("role", "base")), str(m.get("text", "")))
            )
        if not members:
            skipped += 1
            continue
        judged += 1
        slop = slop_ratio * max(b[3] - b[1] for b in members)
        # — fraction bars: members sit decisively on one side —
        for bar in meta.get("member_bars") or []:
            if not isinstance(bar, dict):
                continue
            try:
                bx0, by0 = float(bar.get("x", 0)), float(bar.get("y", 0))
                bw, bh = float(bar.get("width", 0)), float(bar.get("height", 0))
            except (TypeError, ValueError):
                continue
            if bw <= 0 or bh <= 0:
                continue
            bx1, by1, cy = bx0 + bw, by0 + bh, by0 + bh / 2.0
            above = [b for b in members if (b[1] + b[3]) / 2.0 < cy]
            below = [b for b in members if (b[1] + b[3]) / 2.0 >= cy]
            if not above or not below:
                _item(
                    "fail",
                    "internal-order",
                    f"vinculum with members on one side only "
                    f"(above={len(above)} below={len(below)})",
                    [nid],
                )
            for b in members:
                crosses = b[1] < by0 - slop and b[3] > by1 + slop
                x_overlap = min(b[2], bx1) - max(b[0], bx0)
                if crosses and x_overlap > slop:
                    _item(
                        "fail",
                        "internal-order",
                        f"member {b[5][:12]!r} crosses the vinculum",
                        [nid],
                    )

        # — scripts: promised direction vs their anchor's row band —
        # A script answers to the base it sits beside, never to the group
        # baseline: a numerator's subscript sits above a fraction's
        # denominator bottom and must not be judged against it. Three
        # filters keep the baseline honest, all relative, no points:
        # blank boxes (inter-word spaces) carry no ink and never anchor;
        # a base sharing the script's own box (double-stamped ink, e.g. a
        # slash over its denominator cell) is the script itself, not a
        # reference; and the anchor must sit on the script's promised
        # side — strictly above a subscript's bottom, strictly below a
        # superscript's. A same-level peer (stray ink from another row,
        # a level-set denominator) can never be the baseline the script
        # drops from or rises above. The baseline is the max bottom of
        # what remains: the nearest row that actually carries the script.
        def _iou(a: tuple, b: tuple) -> float:
            ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
            ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
            if ix1 <= ix0 or iy1 <= iy0:
                return 0.0
            inter = (ix1 - ix0) * (iy1 - iy0)
            ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
            return inter / ua if ua > 0 else 0.0

        bases = [b for b in members if b[4] not in ("sub", "super")]
        for b in members:
            if b[4] not in ("sub", "super"):
                continue
            bb = (b[0], b[1], b[2], b[3])
            cands: list[tuple] = []
            peer_only = False
            for o in bases:
                if min(b[2], o[2]) - max(b[0], o[0]) <= -slop:
                    continue
                if not o[5].strip():
                    continue
                if _iou(bb, (o[0], o[1], o[2], o[3])) > CHECK_OVERLAP_FRAC:
                    peer_only = True
                    continue
                if b[4] == "sub" and not o[3] < b[3]:
                    continue
                if b[4] == "super" and not o[3] > b[3]:
                    continue
                cands.append(o)
            if not cands:
                if peer_only:
                    continue  # nothing independent to judge against
                near = [o for o in bases if min(b[2], o[2]) - max(b[0], o[0]) > -slop]
                if not near:
                    if not bases:
                        _item(
                            "fail",
                            "internal-order",
                            f"script {b[5][:12]!r} with no base in group",
                            [nid],
                        )
                        continue
                    gap = min(max(0.0, o[0] - b[2], b[0] - o[2]) for o in bases)
                    _item(
                        "fail" if gap > 2 * slop else "degraded",
                        "internal-order",
                        f"script {b[5][:12]!r} detached from its base",
                        [nid],
                    )
                    continue
                baseline = max(o[3] for o in near)
            else:
                baseline = max(o[3] for o in cands)
            # Tolerance scales with the script itself: a subscript drop is a
            # fraction of its own height, never of the tallest group member.
            sslop = slop_ratio * (b[3] - b[1])
            if b[4] == "super":
                placed = b[3] < baseline - sslop
                want = "raised above"
            else:
                placed = b[3] > baseline + sslop
                want = "lowered below"
            if not placed:
                _item(
                    "degraded",
                    "internal-order",
                    f"{b[4]} {b[5][:12]!r} not {want} its base baseline",
                    [nid],
                )
        # — boundary: equation edges vs emitted neighbors —
        eb = _box(n)
        if eb is None:
            continue
        ex0, ey0, ex1, ey1 = eb
        others = [(i, b) for i, b, ws in boxes_all if i != nid and not ws]

        def _strip_ink(
            x0: float,
            y0: float,
            x1: float,
            y1: float,
            side: str,
            _nid: str = nid,
            _slop: float = slop,
        ) -> None:
            if x1 - x0 <= _slop or y1 - y0 <= _slop:
                return
            for ri, r in enumerate(view.regions):
                if r.kind not in _NATIVE_TEXT_KINDS or not r.text.strip():
                    continue
                cx, cy = (r.bbox[0] + r.bbox[2]) / 2, (r.bbox[1] + r.bbox[3]) / 2
                if not (x0 <= cx <= x1 and y0 <= cy <= y1):
                    continue
                toks = [_slash_fold(t) for t in _tokens(_fold(r.text).lower())]
                if not toks:
                    continue
                missing = [t for t in toks if t not in canon_toks]
                if missing and len(missing) / len(toks) >= CHECK_OVERLAP_FRAC:
                    _item(
                        "fail",
                        "boundary-swallow",
                        f"native ink uncovered {side} of equation: {r.text[:40]!r}",
                        [_nid],
                        [ri],
                    )

        left_c = [(i, b) for i, b in others if b[2] <= ex0 + slop and b[1] < ey1 and b[3] > ey0]
        if left_c:
            li, lb = max(left_c, key=lambda t: t[1][2])
            depth = lb[2] - ex0
            if depth > slop:
                _item(
                    "fail" if depth > 2 * slop else "degraded",
                    "boundary-fusion",
                    "equation overlaps its left neighbor",
                    [nid, li],
                )
            _strip_ink(lb[2], ey0, ex0, ey1, "left of")
        right_c = [(i, b) for i, b in others if b[0] >= ex1 - slop and b[1] < ey1 and b[3] > ey0]
        if right_c:
            li, lb = min(right_c, key=lambda t: t[1][0])
            depth = ex1 - lb[0]
            if depth > slop:
                _item(
                    "fail" if depth > 2 * slop else "degraded",
                    "boundary-fusion",
                    "equation overlaps its right neighbor",
                    [nid, li],
                )
            _strip_ink(ex1, ey0, lb[0], ey1, "right of")
        top_c = [(i, b) for i, b in others if b[3] <= ey0 + slop and b[0] < ex1 and b[2] > ex0]
        if top_c:
            li, lb = max(top_c, key=lambda t: t[1][3])
            depth = lb[3] - ey0
            if depth > slop:
                _item(
                    "fail" if depth > 2 * slop else "degraded",
                    "boundary-fusion",
                    "equation overlaps the line above",
                    [nid, li],
                )
            _strip_ink(ex0, lb[3], ex1, ey0, "above")
        bot_c = [(i, b) for i, b in others if b[1] >= ey1 - slop and b[0] < ex1 and b[2] > ex0]
        if bot_c:
            li, lb = min(bot_c, key=lambda t: t[1][1])
            depth = ey1 - lb[1]
            if depth > slop:
                _item(
                    "fail" if depth > 2 * slop else "degraded",
                    "boundary-fusion",
                    "equation overlaps the line below",
                    [nid, li],
                )
            _strip_ink(ex0, ey1, ex1, lb[1], "below")
        # — straddlers: neighbors substantially inside the equation box —
        # Edge probes only see edge-adjacent boxes; a node fused across the
        # equation's interior (neither left nor right of it) lands here.
        for i, b in others:
            ix = min(ex1, b[2]) - max(ex0, b[0])
            iy = min(ey1, b[3]) - max(ey0, b[1])
            if ix > slop and iy > slop:
                _item(
                    "fail" if (ix > 2 * slop and iy > 2 * slop) else "degraded",
                    "boundary-fusion",
                    "equation straddles its neighbor",
                    [nid, i],
                )
    # Pair dedup: the same unordered node pair flagged from both directions
    # (A straddles B + B straddles A) is one defect, not two. Keep the fail
    # verdict when the pair disagrees, else the first record.
    deduped: list[dict] = []
    pair_at: dict[tuple, int] = {}
    for it in items:
        if it["subkind"] == "boundary-fusion" and len(it["node_ids"]) == 2:
            key = (it["subkind"], frozenset(it["node_ids"]))
            if key in pair_at:
                j = pair_at[key]
                if it["severity"] == "fail" and deduped[j]["severity"] != "fail":
                    deduped[j] = it
                continue
            pair_at[key] = len(deduped)
        deduped.append(it)
    items = deduped
    gross = sum(1 for it in items if it["severity"] == "fail")
    ev = [f"placement_violations={len(items)} judged={judged} skipped={skipped}"]
    ev.extend(it["message"] for it in items[:3])
    node_ids = sorted({i for it in items for i in it["node_ids"]})
    region_ids = sorted({r for it in items for r in it["region_ids"]})
    status = "fail" if gross else ("degraded" if items else "pass")
    return CheckResult(
        status=status,
        score=1.0 if status == "pass" else (0.5 if status == "degraded" else 0.0),
        evidence=ev,
        action="flagged" if items else "none",
        node_ids=node_ids,
        region_ids=region_ids,
        items=items,
    )


CHECKS = {
    "attribution": check_attribution,
    "recall": check_recall,
    "columns": check_columns,
    "equations": check_equations,
    "lists": check_lists,
    "scripts": check_scripts,
    "figures_tables_labels": check_figures_tables_labels,
    "duplicates": check_duplicates,
    "fusion": check_fusion,
    "shatter": check_shatter,
    "cross_type_duplicates": check_cross_type_duplicates,
    "list_legitimacy": check_list_legitimacy,
    "relative_placement": check_relative_placement,
}
