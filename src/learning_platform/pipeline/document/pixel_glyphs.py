"""Generic pixel-to-glyph measurement for extraction-missed marks.

A printed mark can be absent from every extractable layer - no text
glyph, no vector drawing, no image, no annotation - while sitting
plainly in the raster. :class:`PixelGlyphRecovery` closes that gap
without knowing what any particular mark means:

    box = PixelGlyphRecovery(page).measure_glyph(window, hint, ...)

``window`` is a PDF-points rect of pixels, ``hint`` names the mark
(``"arrow"`` today) whose placement gates apply. The measurer
thresholds (Otsu - parameter-free), labels components (union-find -
exact), and admits exactly one interior blob passing the hint's
gates; anything else (zero blobs, several, edge-clipped ink,
gate failure, unknown hint) measures nothing. It never invents:
unknown hints and missing anchors return None.

Which windows to probe - sibling precedent, candidate letters,
search zones - is the caller's policy, not this component's. The
arrow policy lives at the extraction call site (segment hook);
this module only turns pixels plus a hint into a measured box.
"""

from __future__ import annotations

from learning_platform.pipeline.document.profile import (
    arrow_top_above,
    arrow_top_below,
)


def _arrow_admits(box: tuple, anchor: tuple) -> bool:
    """One detached blob over its letter, inside the letter-top band
    (same gate the ghost fold uses). Profile ratios only."""
    bx0, _by0, bx1, by1 = (float(v) for v in box)
    cx0, cy0, cx1, cy1 = (float(v) for v in anchor)
    if not (cx0 <= (bx0 + bx1) / 2.0 <= cx1):
        return False
    try:
        ch = max(cy1 - cy0, 0.1)
        lo = cy0 - arrow_top_above(ch)
        hi = cy0 + arrow_top_below(ch)
        return bool(lo <= by1 <= hi)
    except Exception:  # noqa: BLE001 - ungated is never admitted
        return False


HINTS = {
    # hint -> (box, anchor) -> bool. A hint without an entry, or an
    # arrow probe without an anchor, measures nothing.
    "arrow": _arrow_admits,
}


class PixelGlyphRecovery:
    """Measure one glyph's box from raster ink. Generic; hints vary."""

    def __init__(self, page, *, dpi: int = 300) -> None:
        self._page = page
        self._dpi = int(dpi) if int(dpi) > 0 else 300

    def measure_glyph(self, window, hint: str = "arrow", *,
                      anchor=None, above=None):
        """Window (x0,y0,x1,y1) in PDF points + hint -> box or None.

        ``anchor`` is the reference box positional gates measure
        against (the candidate letter for arrows). ``above`` is a y
        in points: pixels at/below it are known ink (the letter's
        own cap abutting the window bottom) and are ignored - an
        exact row-center split, no tolerance. Comps touching the
        left/top/right window edges are clipped neighbor ink and go;
        bottom contact is allowed (it abuts the caller's known ink).
        Never raises; never returns a box for unknown hints.
        """
        try:
            admit = HINTS.get(str(hint or ""))
        except Exception:  # noqa: BLE001
            return None
        if admit is None or anchor is None:
            return None
        try:
            import fitz
        except ImportError:
            return None
        try:
            pg = self._page
            pw = float(pg.rect.width)
            ph = float(pg.rect.height)
        except (TypeError, ValueError, AttributeError):
            return None
        fx0 = max(0.0, float(window[0]))
        fy0 = max(0.0, float(window[1]))
        fx1 = min(pw, float(window[2]))
        fy1 = min(ph, float(window[3]))
        if not (fx1 > fx0 and fy1 > fy0):
            return None
        try:
            pix = pg.get_pixmap(
                clip=fitz.Rect(fx0, fy0, fx1, fy1),
                dpi=self._dpi,
                colorspace=fitz.csGRAY,
                alpha=False,
            )
        except Exception:  # noqa: BLE001 - raster failure measures nothing
            return None
        try:
            wpx, hpx = int(pix.width), int(pix.height)
            raw = bytes(pix.samples)
        except (TypeError, ValueError, AttributeError):
            return None
        if wpx <= 0 or hpx <= 0 or not raw:
            return None
        thr = _otsu_threshold(raw)
        sc = 72.0 / float(self._dpi)
        try:
            cut = float(above) if above is not None else None
        except (TypeError, ValueError):
            cut = None
        fg = [i for i, v in enumerate(raw)
              if v < thr
              and (cut is None
                   or (fy0 + ((i // wpx) + 0.5) * sc) < cut)]
        if not fg:
            return None
        comps = _connected_components(set(fg), wpx, hpx)
        interior = [
            c for c in comps
            if not any((x == 0 or y == 0 or x == wpx - 1)
                       for (x, y) in c)
        ]
        if len(interior) != 1:
            return None
        xs = [x for (x, y) in interior[0]]
        ys = [y for (x, y) in interior[0]]
        box = (fx0 + min(xs) * sc, fy0 + min(ys) * sc,
               fx0 + (max(xs) + 1) * sc, fy0 + (max(ys) + 1) * sc)
        try:
            return box if admit(box, anchor) else None
        except Exception:  # noqa: BLE001 - gate failure measures nothing
            return None


def _otsu_threshold(data: bytes) -> int:
    """Otsu's threshold: the split maximizing between-class variance.
    Parameter-free; paper-white vs ink-dark is strongly bimodal."""
    hist = [0] * 256
    for v in data:
        hist[v] += 1
    total = len(data) or 1
    sum_all = sum(i * hist[i] for i in range(256))
    sum_b = 0
    w_b = 0
    best, thr = -1.0, 127
    for t in range(256):
        w_b += hist[t]
        if not w_b:
            continue
        w_f = total - w_b
        if not w_f:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > best:
            best, thr = var, t
    return thr


def _connected_components(fg: set, wpx: int, hpx: int) -> list:
    """8-connectivity labeling by union-find. Exact, no tuning."""
    parent: dict = {}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i in fg:
        parent[i] = i
        x, y = i % wpx, i // wpx
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if not dx and not dy:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < wpx and 0 <= ny < hpx:
                    n = ny * wpx + nx
                    if n in parent:
                        ra, rb = find(i), find(n)
                        if ra != rb:
                            parent[ra] = rb
    groups: dict = {}
    for i in fg:
        groups.setdefault(find(i), []).append((i % wpx, i // wpx))
    return list(groups.values())
