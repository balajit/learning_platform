"""Shared line-marker patterns (bullets, numbers, font-mapped glyphs).

Single source of truth for every classifier that asks "does this line start
with a list marker?" — segment, emit, ground truth, and harness strips.

Marker classes (ASCII only — private-use codepoints are NEVER markers):
- Print bullets: • ○ ● ▪ ► – -
- The letter ``o`` + space: PyMuPDF maps the ○ glyph to ``o`` (NOT English
  words — those never match because a space must follow the lone ``o``).
- Numbered: short markers only — digits or a single letter + ``.``/``)``.
  Long ``word. `` sentence starts are NOT markers (p4 mega-list bug).

Rationale: a font-private codepoint cannot carry list meaning. The same
PUA (e.g. Calibri U+F072) renders as a bullet substitute, a vector arrow,
and a wrapped-tail glyph in one document — position and font, not the
codepoint, decide, and the pipeline reads those at segment time (indent
subordination) instead of trusting the glyph. PUA is stripped by
clean_span_text before any classifier runs, so the PUA alternative below
exists only for comparison-time stripping of native text, never for
pipeline classification.
"""

from __future__ import annotations

import re
import unicodedata

from learning_platform.pipeline.document.math_helper import symbols_by_category
from learning_platform.pipeline.document.profile import (
    DISPLAY_SHARE_MIN_FRAC,
    DISPLAY_WORD_RUN_MIN_LEN,
    MARKER_DOT_MAX_PX,
    MARKER_TAIL_MAX_LEN,
    MATH_TRACK_ATOM_MAX_LEN,
    MATH_TRACK_CHARS,
    marker_end_tol,
    marker_xoverlap,
    marker_yoverlap,
    script_shift_tol,
)

PUA_RE = re.compile(r"[\ue000-\uf8ff\U000F0000-\U0010FFFF]")

# Fonts whose glyphs are symbols, never list markers or prose. A PUA
# codepoint here is formula typography (Greek/math), not a bullet.
SYMBOL_FONTS = ("symbol", "zapfdingbats", "wingdings", "webdings")

# Adobe Symbol encoding: byte -> Unicode for A-Z/a-z (Greek alphabet).
# Digits and ASCII punctuation map to themselves; bytes >= 0x80 are
# unmappable diagram fragments (dropped, math flag kept).
_SYMBOL_GREEK = {
    0x41: "Α",
    0x42: "Β",
    0x43: "Χ",
    0x44: "Δ",
    0x45: "Ε",
    0x46: "Φ",
    0x47: "Γ",
    0x48: "Η",
    0x49: "Ι",
    0x4A: "ϑ",
    0x4B: "Κ",
    0x4C: "Λ",
    0x4D: "Μ",
    0x4E: "Ν",
    0x4F: "Ο",
    0x50: "Π",
    0x51: "Θ",
    0x52: "Ρ",
    0x53: "Σ",
    0x54: "Τ",
    0x55: "Υ",
    0x56: "ς",
    0x57: "Ω",
    0x58: "Ξ",
    0x59: "Ψ",
    0x5A: "Ζ",
    0x61: "α",
    0x62: "β",
    0x63: "χ",
    0x64: "δ",
    0x65: "ε",
    0x66: "φ",
    0x67: "γ",
    0x68: "η",
    0x69: "ι",
    0x6A: "ϕ",
    0x6B: "κ",
    0x6C: "λ",
    0x6D: "μ",
    0x6E: "ν",
    0x6F: "ο",
    0x70: "π",
    0x71: "θ",
    0x72: "ρ",
    0x73: "σ",
    0x74: "τ",
    0x75: "υ",
    0x76: "ϖ",
    0x77: "ω",
    0x78: "ξ",
    0x79: "ψ",
    0x7A: "ζ",
}

# Symbol-font PUA slots verified on A2 p02 by print position (never by
# byte-value guess): F0B4 sits in the × slot (G/e/c precise cells),
# F0D7 sits small in the N·m middle-dot slot, F0BA sits full-size in
# the ≡ slot of both g-common half-rows. Unverified slots stay dropped
# (F0B1 precedes the e-row values with no print glyph convicted).
_SYMBOL_PUNCT = {0xB4: "×", 0xD7: "·", 0xBA: "≡"}


# MathematicalPi pi-font C0 slots, verified by raster on Chemistry
# chap08 p29: code 1 sits superscripted as the + charge (Ba2+ clip),
# code 2 as the − charge (S2O3 2- clip), code 6 full-size as the ×
# in "1.413 × 10−18 J" (mercury clip); six independent charge
# positions agree (Ba/Cu/Al +, S2O3/Br/NO2 −). Subset Differences
# names (/H11001 …) are per-document hashes, so only these three
# raster-convicted codes map — every other C0 slot in a pi face
# drops (flag kept), never served raw.
_PI_CHARGE_SLOTS = {0x01: "+", 0x02: "−", 0x06: "×"}


def decode_pi_slots(text: str, font: str | None) -> tuple[str, bool]:
    """Remap pi-font private C0 slots; returns (text, had_pi).

    MathematicalPi faces ship charges and symbols at C0 control codes
    with a degenerate ToUnicode (space only), so extraction yields raw
    control chars. Only raster-convicted slots map; anything else
    private drops with the flag set (same precedent as unmappable PUA
    above). Non-pi fonts pass through untouched.
    """
    if not text or "mathematicalpi" not in str(font or "").lower():
        return text, False
    out: list[str] = []
    touched = False
    for ch in text:
        o = ord(ch)
        if o < 0x20:
            touched = True
            if o in _PI_CHARGE_SLOTS:
                out.append(_PI_CHARGE_SLOTS[o])
            # else: unmappable private slot — dropped, flag kept
        else:
            out.append(ch)
    return "".join(out), touched


def is_stacked_suffix(a_box: tuple, b_box: tuple, b_len: int) -> bool:
    """True when tiny line b is stacked onto a's end region (fraction
    denominator 's' under sentence-ending '...10m', stacked 'm'/'s').

    Pure overlap geometry, no fonts or content: b short (≤4 chars),
    starting at/before a's end (touch tolerance scales with b's own
    height), x-overlapping, y-overlapping. The end gate matters: a denominator 150pt right of
    a's end belongs to another fraction ('s#2' must not append to a
    sentence ending 150pt left of it). Shared by segment (block
    membership) and detect (pair merging) so both stages agree.
    """
    if b_len > MARKER_TAIL_MAX_LEN:
        return False
    h = b_box[3] - b_box[1]
    if h <= 0:
        return False
    if b_box[0] > a_box[2] + marker_end_tol(h):
        return False
    narrow = b_box[2] - b_box[0]
    if narrow <= 0:
        return False
    x_ov = min(a_box[2], b_box[2]) - max(a_box[0], b_box[0])
    if x_ov < marker_xoverlap(narrow):
        return False
    y_ov = min(a_box[3], b_box[3]) - max(a_box[1], b_box[1])
    return y_ov > marker_yoverlap(h)


def is_symbol_font(font: str | None) -> bool:
    lowered = (font or "").lower()
    return any(key in lowered for key in SYMBOL_FONTS)


def has_math_evidence(line) -> bool:
    """Return whether a line carries structural math evidence.

    This is deliberately evidence-only: callers still decide whether the
    line belongs to an equation, table, or prose block using geometry and
    ownership rules.
    """
    if bool(getattr(line, "is_display_math", False)):
        return True
    if bool(getattr(line, "has_math", False)):
        return True
    if bool(getattr(line, "math_track", False)):
        return True
    if bool(getattr(line, "bars", None)):
        return True
    return any(
        getattr(span, "script_role", "none") in ("sub", "super", "arrow")
        or bool(getattr(span, "cancelled", False))
        or bool(getattr(span, "is_strikethrough", False))
        for span in (getattr(line, "spans", None) or [])
    )


def clean_span_text(text: str, font: str | None) -> tuple[str, bool]:
    """Strip font-private codepoints; remap where the font role allows.

    Returns (cleaned text, symbol_ink): symbol_ink is True when a dropped
    or remapped glyph carried formula meaning (symbol-font PUA, text-font
    arrow glyph). Structural rule — private-use codepoints have no Unicode
    meaning: remap by font role or drop, never serve raw.
    """
    if not PUA_RE.search(text or ""):
        return text, False
    if is_symbol_font(font):
        out: list[str] = []
        for ch in text:
            o = ord(ch)
            if 0xE000 <= o <= 0xF8FF:
                byte = o - 0xF000
                if byte in _SYMBOL_GREEK:
                    out.append(_SYMBOL_GREEK[byte])
                elif byte in _SYMBOL_PUNCT:
                    out.append(_SYMBOL_PUNCT[byte])
                elif 0x20 <= byte <= 0x7E:
                    out.append(chr(byte))
                # else: unmappable fragment — dropped, flag kept below
            else:
                out.append(ch)
        return "".join(out), True
    # Text font: PUA is a mis-mapped glyph (arrow, bullet substitute).
    # Content position decides marker vs math at the line level; the char
    # itself is never servable.
    return PUA_RE.sub("", text), True


# Circled digits ①-⑳ (U+2460-U+2473): enumerated worksheet steps
# ('⑥ Remember the unit!'). Never a value — always a step marker.
# Without this, circled steps read as stubs and glue into synthetic groups.
_BULLET = r"[•○●▪►–-]|[\u2460-\u2473]|o(?=\s)|[\ue000-\uf8ff][.)]{0,2}|\(?(?:\d+|[a-zA-Z])[.)]"
# Dotted section codes ('2.1.A.5:', '1.1.A.3,', '2.2.A '): curriculum and
# textbook numbered heads. Digit-led with 2+ dot groups; figure refs
# ('Fig. 1.2') never match (letter-led). Long 'word. ' sentence starts
# are NOT markers (p4 mega-list bug) — the digit lead plus multi-dot
# shape separates codes from prose.
_DOTTED_CODE = r"\d[\w]*(?:\.\w+){2,}[.,:;]?\s"
BULLET_RE = re.compile(rf"^\s*(?:(?:{_BULLET})\s+|{_DOTTED_CODE})")
SUB_BULLET_RE = re.compile(r"^\s*[○▪►o]\s+")
STRIP_RE = re.compile(rf"^\s*(?:(?:{_BULLET})\s+|{_DOTTED_CODE})")


def strip_marker(text: str) -> str:
    return STRIP_RE.sub("", text, count=1)


def _is_o_marker_debris(text: str) -> bool:
    """True when a bare 'o' marker line is math debris, not a list item.

    The 'o + space' marker exists because PyMuPDF maps ○ to 'o'. A real
    ○ sub-bullet carries a phrase ('o Direction is correct: ...'); a
    shattered subscript ('o x' from v_ox, 'o y' from v_oy) carries a
    single glyph plus optional punctuation. Length of the remainder
    decides — structural, no content words.
    """
    m = re.match(r"^\s*o\s+(.*)$", text)
    if not m:
        return False
    rest = re.sub(r"[\s,.;:]+$", "", m.group(1).strip())
    rest = re.sub(r"^[\s,.;:]+", "", rest)
    if rest and not re.search(r"[A-Za-z]", re.sub(r"\s+", "", rest)):
        # Pure operator/digit shard ('o = 2', 'o 5N'): formula debris,
        # never an item — a real sub-bullet carries words.
        return True
    if re.match(r"^[=+\-−×÷*/^_<>≤≥≠≈]", rest):
        # Leading-operator rest ('o = 2ad'): the 'o' is a subscript or
        # operand of the formula that follows, not a list marker. Real
        # items open with words, never with a relation.
        return True
    return len(rest) <= 2


def is_bullet_line(text: str) -> bool:
    stripped = text.lstrip()
    if stripped[:1] and "\ue000" <= stripped[0] <= "\uf8ff":
        return False  # font-private glyphs are never markers
    if _is_o_marker_debris(text):
        return False  # shattered subscript ('o x' from v_ox) is debris, not a list
    return BULLET_RE.match(text) is not None


# Relation operators that make a line display math when they sit
# top-level with operands on both sides. Character class (like
# SYMBOL_FONTS above), not a measurement — lives here, not in profile.
DISPLAY_REL_OPS = symbols_by_category("relation")


def _relation_sides(text: str):
    """Yield operand text around each registered relation sequence."""
    for relation in sorted(DISPLAY_REL_OPS, key=len, reverse=True):
        start = 0
        while (index := text.find(relation, start)) >= 0:
            yield text[:index], text[index + len(relation) :]
            start = index + len(relation)


def has_equation_mark(spans, bars=()) -> bool:
    """True when math remainder carries an equation identifier: a
    vinculum (attached bar = division evidence) or top-level relation
    ink with operands on both sides. Without either, math is running
    ink (quantities, variables, operator fragments — p0044's 10^-27
    kg, t_kinematics' lone vectors), never display math — the line
    stays one text node. Span-local + text-shape only; the prose-word
    test is the caller's (a relation wrapped in sentence prose is
    still prose: is_display_math_line gates that path already)."""
    if bars:
        return True
    text = "".join(str(getattr(s, "text", "") or "") for s in (spans or []))
    for left, right in _relation_sides(text):
        left, right = left.strip(), right.strip()
        if left and right and any(c.isalnum() for c in left) and any(c.isalnum() for c in right):
            return True
    return False


# Lowercase runs of this length are prose words, never math atoms
# ('ave' passes at 3; 'where' fails). Threshold in profile.
def _span_math_claim(s) -> bool:
    """The v1 math-ink test: role, symbol font, real shift, or a strong
    math char inside a short atom. Same rule as the segregation probe."""
    t = str(getattr(s, "text", "") or "")
    if not t.strip():
        return False
    if getattr(s, "script_role", "none") in ("sub", "super", "arrow"):
        return True
    if is_symbol_font(getattr(s, "font", "")):
        return True
    try:
        size = max(float(getattr(s, "size", 0) or 0.0), 1.0)
        if abs(float(getattr(s, "baseline_shift", 0.0) or 0.0)) > script_shift_tol(size):
            return True
    except Exception:  # noqa: BLE001 — sizes best-effort
        pass
    return _math_text_signal(t)


def _math_text_signal(text: str) -> bool:
    """Recognize math text without making atom length an admission veto."""
    stripped = text.strip()
    if not stripped:
        return False
    if len(stripped) <= MATH_TRACK_ATOM_MAX_LEN and any(
        char in MATH_TRACK_CHARS for char in stripped
    ):
        return True
    if any(unicodedata.category(char) == "Sm" for char in stripped):
        return True
    for left, right in _relation_sides(stripped):
        if any(char.isalnum() for char in left) and any(char.isalnum() for char in right):
            return True
    return False


def is_display_math_line(spans, bars=()) -> bool:
    """True when a tracked line reads as display math, not prose with
    inline math. Bar-bound lines (fraction vincula) qualify — unless
    they read as sentence prose: a prose-word run anywhere fails the
    word test on every path (p0036: Example-box top edge binding a
    quantity-bearing sentence must not route it to equation).
    Otherwise: a top-level relation with ink on both sides qualifies;
    without one, the line needs a majority of math-claimed ink and no
    prose word runs ('where λn is...' fails the word test and stays
    prose-track). Span-local + text-shape only; no row context."""
    spans = [s for s in (spans or []) if str(getattr(s, "text", "") or "").strip()]
    if not spans:
        return False
    text = "".join(str(getattr(s, "text", "") or "") for s in spans)
    if bars:
        return not re.search(f"[a-z]{{{DISPLAY_WORD_RUN_MIN_LEN},}}", text)
    for left, right in _relation_sides(text):
        left, right = left.strip(), right.strip()
        if left and right and any(c.isalnum() for c in left) and any(c.isalnum() for c in right):
            # A relation wrapped in prose is a sentence about math,
            # not display math ('steps involved in converting
            # 1.0 m/s = ...' fused prose into KaTeX — p43). The word
            # test gates the relation path exactly as it gates the
            # majority path below.
            return not re.search(f"[a-z]{{{DISPLAY_WORD_RUN_MIN_LEN},}}", text)
    claimed = sum(
        len((getattr(s, "text", "") or "").strip()) for s in spans if _span_math_claim(s)
    )
    total = sum(len((getattr(s, "text", "") or "").strip()) for s in spans)
    if total <= 0 or claimed / total < DISPLAY_SHARE_MIN_FRAC:
        return False
    return not re.search(
        "[a-z]{%d,}" % DISPLAY_WORD_RUN_MIN_LEN,  # noqa: UP031 — dynamic count
        text,
    )


def is_glyph_image(info) -> bool:
    """True when an image XObject is a glyph substitute, not a figure.

    Some PDFs render symbols (vector arrows, special glyphs) as tiny
    rasters placed inline (e.g. 2×2 px scaled up). A sub-10px raster cannot
    be a figure; treating it as one spawns junk figure blocks around
    equation text. Structural (pixel dims), font-independent.
    """
    try:
        w, h = int(info[2]), int(info[3])
    except Exception:  # noqa: BLE001 — malformed entry: keep it, don't drop
        return False
    return w < MARKER_DOT_MAX_PX and h < MARKER_DOT_MAX_PX
