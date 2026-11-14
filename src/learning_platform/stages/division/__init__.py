"""Shared document division — prescan + unit planning.

Used by pipeline2 (prescan → units → per-unit processing) and available to
pipeline1 via :func:`plan_from_document` output fed to the unit builder as an
optional ``unit_plan`` (opt-in; pipeline1 defaults unchanged).

Only dependency is PyMuPDF structures — never pipeline2 tables — so both
pipelines can share this module.
"""

from __future__ import annotations

import re as _re
from dataclasses import dataclass, field


@dataclass
class PageSignal:
    """Lightweight per-page catalog from the PyMuPDF prescan."""

    page_no: int
    text_chars: int = 0
    image_count: int = 0
    has_vector_drawings: bool = False
    likely_table: bool = False
    likely_formula: bool = False
    needs_ocr: bool = False
    # (text, size, is_bold, page_no) heading candidates on this page.
    headings: list[tuple[str, float, bool, int]] = field(default_factory=list)


@dataclass
class OutlineEntry:
    level: int
    title: str
    page_no: int


@dataclass
class UnitPlan:
    kind: str  # unit | chapter | lesson | single
    title: str
    page_start: int
    page_end: int

    def to_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "title": self.title,
            "page_start": self.page_start,
            "page_end": self.page_end,
        }


def prescan(path: str) -> tuple[list[PageSignal], list[OutlineEntry], int]:
    """Fast PyMuPDF pass: per-page needs catalog + outline + page count.

    No Docling, no OCR, no model weights — pure text-layer/structure reads.
    """
    import pymupdf

    doc = pymupdf.open(path)
    try:
        page_count = len(doc)
        outline = [
            OutlineEntry(level=lvl, title=str(title), page_no=int(pno))
            for lvl, title, pno in doc.get_toc()
            if int(pno) >= 1
        ]
        signals = [_scan_page(doc[i], i + 1) for i in range(page_count)]
    finally:
        doc.close()
    return signals, outline, page_count


_MATH_FONTS = ("cmsy", "cmmi", "msam", "msbm", "symbol", "stix", "latin modern math")


def _scan_page(page: object, page_no: int) -> PageSignal:
    text = str(page.get_text("text") or "")
    images = page.get_images(full=True)
    drawings = page.get_drawings()

    signal = PageSignal(
        page_no=page_no,
        text_chars=len(text),
        image_count=len(images),
        has_vector_drawings=len(drawings) > 0,
        needs_ocr=len(text) == 0,
    )
    _detect_table_and_formula(page, signal, drawings)
    _collect_headings(page, signal)
    return signal


def _detect_table_and_formula(page: object, signal: PageSignal, drawings: list) -> None:
    # Grid heuristic: many axis-aligned rectangles/lines suggest a table.
    rect_like = 0
    for d in drawings:
        for item in d.get("items", []):
            if item[0] in ("re", "l"):
                rect_like += 1
                if rect_like >= 8:
                    break
        if rect_like >= 8:
            break
    if rect_like >= 8:
        signal.likely_table = True

    # Formula heuristic: symbol/math fonts or math unicode ranges in spans.
    try:
        blocks = page.get_text("dict").get("blocks", [])  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 — degraded signal, not fatal
        blocks = []
    for block in blocks:
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                font = str(span.get("font", "")).lower()
                text = str(span.get("text", ""))
                if any(m in font for m in _MATH_FONTS):
                    signal.likely_formula = True
                    return
                math_char = any(
                    0x2200 <= ord(ch) <= 0x22FF or 0x0391 <= ord(ch) <= 0x03C9 for ch in text
                )
                # Cautious: single Greek/math char amid prose is common;
                # require a digit or operator nearby to call it formula.
                if math_char and any(c.isdigit() or c in "=+−-^_" for c in text):
                        signal.likely_formula = True
                        return
    # Column-alignment fallback for borderless tables: ≥4 text columns
    # starting at (nearly) the same x across ≥3 lines.
    if not signal.likely_table:
        signal.likely_table = _aligned_columns(blocks)


def _aligned_columns(blocks: list, *, min_lines: int = 3, min_cols: int = 4) -> bool:
    starts: dict[int, int] = {}
    lines = 0
    for block in blocks:
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            if len(spans) >= min_cols:
                lines += 1
                for span in spans:
                    bbox = span.get("bbox", [0, 0, 0, 0])
                    starts[int(bbox[0] // 20)] = starts.get(int(bbox[0] // 20), 0) + 1
    if lines < min_lines:
        return False
    return sum(1 for count in starts.values() if count >= min_lines) >= min_cols


def _collect_headings(page: object, signal: PageSignal) -> None:
    """Collect large/bold span candidates for division (not final headings)."""
    try:
        blocks = page.get_text("dict").get("blocks", [])  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 — degraded signal, not fatal
        return
    sizes = [
        float(span.get("size", 0))
        for block in blocks
        for line in block.get("lines", [])
        for span in line.get("spans", [])
        if str(span.get("text", "")).strip()
    ]
    if not sizes:
        return
    sizes.sort()
    # Lower quartile ≈ body size (median breaks on pages with few spans,
    # where a single large heading can sit at the median index).
    body = sizes[max(0, len(sizes) // 4)]
    for block in blocks:
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = str(span.get("text", "")).strip()
                if not text or len(text) > 200:
                    continue
                size = float(span.get("size", 0))
                flags = int(span.get("flags", 0))
                is_bold = bool(flags & 16) or "bold" in str(span.get("font", "")).lower()
                if size >= body * 1.25 or (is_bold and size > body and len(text) < 120):
                    signal.headings.append((text, size, is_bold, signal.page_no))


def plan_from_signals(
    signals: list[PageSignal],
    outline: list[OutlineEntry],
    page_count: int,
) -> list[UnitPlan]:
    """Divide the document into units from prescan output.

    Priority: PDF outline → numbered Unit/Chapter/Lesson headings →
    empirical size-break headings → single unit (<10 pages always single).
    """
    if page_count < 10:
        return [UnitPlan(kind="single", title="Document", page_start=1, page_end=page_count)]
    if outline:
        return _tile(_plan_from_outline(outline, page_count), page_count)
    numbered = _numbered_heading_plan(signals, page_count)
    if numbered:
        return _tile(numbered, page_count)
    return _tile(_empirical_plan(signals, page_count), page_count)


def plan_from_document(path: str) -> tuple[list[UnitPlan], list[PageSignal], int]:
    """Prescan *path* and return (unit plan, page signals, page count)."""
    signals, outline, page_count = prescan(path)
    return plan_from_signals(signals, outline, page_count), signals, page_count


def _plan_from_outline(outline: list[OutlineEntry], page_count: int) -> list[UnitPlan]:
    tops = [e for e in outline if e.level == 1] or outline[:1]
    plans: list[UnitPlan] = []
    for i, entry in enumerate(tops):
        start = max(1, entry.page_no)
        end = (max(1, tops[i + 1].page_no) - 1) if i + 1 < len(tops) else page_count
        if end < start:
            end = start
        plans.append(
            UnitPlan(kind="chapter", title=entry.title or f"Chapter {i + 1}",
                     page_start=start, page_end=end)
        )
    return plans or [
        UnitPlan(kind="single", title="Document", page_start=1, page_end=page_count)
    ]


def _tile(plans: list[UnitPlan], page_count: int) -> list[UnitPlan]:
    """Force plans to tile [1, page_count] with no gaps or overlaps."""
    ordered = sorted(plans, key=lambda p: (p.page_start, p.page_end))
    tiled: list[UnitPlan] = []
    cursor = 1
    for plan in ordered:
        start = max(1, min(plan.page_start, page_count))
        end = max(start, min(plan.page_end, page_count))
        if start > cursor:
            tiled.append(
                UnitPlan(kind="unit", title="Untitled", page_start=cursor, page_end=start - 1)
            )
        elif start < cursor:
            start = cursor
        if end < start:
            continue
        tiled.append(
            UnitPlan(kind=plan.kind, title=plan.title, page_start=start, page_end=end)
        )
        cursor = end + 1
    if cursor <= page_count:
        tiled.append(
            UnitPlan(kind="unit", title="Untitled", page_start=cursor, page_end=page_count)
        )
    return tiled or [
        UnitPlan(kind="single", title="Document", page_start=1, page_end=page_count)
    ]


_NUMBERED = _re.compile(r"^\s*(unit|chapter|lesson|section)\s+(\d+)", _re.IGNORECASE)


def _numbered_heading_plan(
    signals: list[PageSignal], page_count: int
) -> list[UnitPlan]:
    hits: list[tuple[str, str, int]] = []  # (kind, title, page_no)
    for signal in signals:
        for text, _size, _bold, page_no in signal.headings:
            match = _NUMBERED.match(text)
            if match:
                hits.append((match.group(1).lower(), text.strip(), page_no))
    if not hits:
        return []
    # One unit per hit; consecutive hits on the same page keep the first.
    deduped: list[tuple[str, str, int]] = []
    for kind, title, page_no in hits:
        if deduped and deduped[-1][2] == page_no:
            continue
        deduped.append((kind, title, page_no))
    plans = []
    for i, (kind, title, page_no) in enumerate(deduped):
        end = (deduped[i + 1][2] - 1) if i + 1 < len(deduped) else page_count
        plans.append(UnitPlan(kind=kind, title=title, page_start=page_no,
                              page_end=max(page_no, end)))
    return plans


def _empirical_plan(signals: list[PageSignal], page_count: int) -> list[UnitPlan]:
    """Split on pages carrying the largest heading candidates (~8-15 pages/unit)."""
    scored: list[tuple[float, int, str]] = []  # (size, page_no, text)
    for signal in signals:
        for text, size, _bold, page_no in signal.headings:
            scored.append((size, page_no, text))
    if not scored:
        return [UnitPlan(kind="single", title="Document", page_start=1, page_end=page_count)]
    scored.sort(reverse=True)
    target_units = max(1, min(page_count // 10, len(scored)))
    picks = sorted({page_no for _, page_no, _ in scored[:target_units]} - {1})
    bounds = [1, *picks, page_count + 1]
    plans = []
    for i in range(len(bounds) - 1):
        if bounds[i + 1] - bounds[i] < 2 and i + 1 < len(bounds) - 1:
            continue
        title = next(
            (t for _, p, t in scored if p == bounds[i]), f"Part {i + 1}"
        )
        plans.append(
            UnitPlan(kind="unit", title=title[:120], page_start=bounds[i],
                     page_end=bounds[i + 1] - 1)
        )
    return plans or [
        UnitPlan(kind="single", title="Document", page_start=1, page_end=page_count)
    ]
