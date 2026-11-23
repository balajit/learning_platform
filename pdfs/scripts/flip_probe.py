"""Flip-rate probe: old vs candidate-relative form of a gate, read-only.

Usage: flip_probe.py <gate> <page.pdf> [page.pdf ...]
Prints evaluated/disagreement counts plus first examples.
Gates are registered in GATES below; add entries instead of new scripts.
Each entry: (description, arg-builder, old-fn, new-fn).
"""
import sys

sys.path.insert(0, 'src')
import fitz
from learning_platform.pipeline.document import markers as M
from learning_platform.pipeline.document.segment import segment_page


def stacked_suffix_args(page_pdf):
    doc = fitz.open(page_pdf)
    lay = segment_page(doc[0])
    lines = [ln for b in lay.blocks_in_order() for ln in b.lines]
    out = []
    for a in lines:
        for b in lines:
            if a is b:
                continue
            out.append((a.bbox, b.bbox, len(b.text.strip()), b.text.strip()[:20]))
    return out


def stacked_suffix_new(a_box, b_box, b_len, _t):
    """Candidate: end tolerance 4/12 x b-height, rest identical."""
    h = b_box[3] - b_box[1]
    if b_len > M.MARKER_TAIL_MAX_LEN:
        return False
    if b_box[0] > a_box[2] + (4.0 / 12.0) * max(h, 0.1):
        return False
    narrow = b_box[2] - b_box[0]
    if narrow <= 0 or h <= 0:
        return False
    x_ov = min(a_box[2], b_box[2]) - max(a_box[0], b_box[0])
    y_ov = min(a_box[3], b_box[3]) - max(a_box[1], b_box[1])
    return bool(x_ov >= M.MARKER_XOVERLAP_FRAC * narrow
                and y_ov > M.MARKER_YOVERLAP_FRAC * h)


GATES = {
    'stacked_suffix': (
        'b start vs a end + 4pt, relative = 4/12 * b-height',
        stacked_suffix_args,
        lambda a_box, b_box, b_len, _t: M.is_stacked_suffix(a_box, b_box, b_len),
        stacked_suffix_new,
    ),
}


def main():
    gate, pages = sys.argv[1], sys.argv[2:]
    desc, builder, old_fn, new_fn = GATES[gate]
    print(f'gate: {desc}')
    n = dis = 0
    for p in pages:
        for args in builder(p):
            a_box, b_box, b_len, txt = args
            try:
                old = old_fn(a_box, b_box, b_len, txt)
                new = new_fn(a_box, b_box, b_len, txt)
            except Exception:  # noqa: BLE001
                continue
            n += 1
            if bool(old) != bool(new):
                dis += 1
                if dis <= 10:
                    h = b_box[3] - b_box[1]
                    print(f'  flip {p.split("/")[-1]} h={h:.1f} '
                          f'gap={b_box[0]-a_box[2]:.2f} old={old} new={new} {txt!r}')
    print(f'evaluated={n} disagreements={dis}')


main()
