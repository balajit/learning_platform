"""Math helper: role/state objects plus a PEMDAS tree for equations.

A pipeline stage works glyphs into canonical output, but every decision
needs shared vocabulary: what role a token plays (operand, operator,
relation, script, group edge, bar) and what state it is in (free,
bound to a base, claimed by a fraction). :class:`MathToken` carries
both; :class:`MathNode` assembles tokens into a precedence-climbing
tree (relations split first, then +/- terms, then x/*//juxtaposition,
with fractions, scripts, and paren groups binding tightest); rendering
walks the tree to KaTeX.

The tree is deliberately boring: no thresholds, no column math, no
points. Geometry enters only through relative predicates (same band,
x-touch, vertically offset) relative to the ink itself, so a human-eye
reading — "this sits under that bar", "this rides that base" — is what
the parser sees too.

This module consumes plain token dicts (text/bbox/size/role/cancelled)
and never touches layout state, so every unit is testable in isolation
with hand-built tokens. It is the single equation renderer.
"""

from __future__ import annotations

from learning_platform.pipeline.scientific_symbol_registry import REACTION_ARROW_SYMBOLS

import json
import re
import unicodedata
from dataclasses import dataclass, field

from learning_platform.pipeline.document.profile import (
    DEGENERATE_MED_SIZE_PT,
    FLOAT_EQ_EPS_PT,
    MATH_SCORE_GAP_WEIGHT,
    QUORUM_MIN_COUNT,
    TWIN_ROUND_NDIGITS,
    WORD_MIN_LEN,
    bar_center_gap,
    bar_side_gap,
    center_align,
    frac_den_band,
    frac_num_band,
    fused_size_drift,
    math_ghost_left,
    math_ghost_vovl,
    radical_overbar_gap,
    radical_overbar_tol,
    radical_run_gap,
    script_cluster_gap,
    script_displace_tol,
    script_gap_ceiling,
    script_xoverlap_tol,
    small_size,
    stack_half_gap,
    stack_pair_gap_max,
    stack_pair_gap_min,
    stack_vovl,
    stack_xoverlap,
    subscript_pair_xoverlap,
    token_align_tol,
    walk_center_strict,
)

# Relation glyphs split an equation into left/right operands. Mirrors
# the legacy REL_STOP set so both renderers judge the same text.
REL_OPS = frozenset({"=", "→", "<", ">", "≤", "≥", "≠", "≈", "∝", "≡"})
ADD_OPS = frozenset({"+", "-", "−"})
MUL_OPS = frozenset({"×", "⋅", "·", "*"})
_DIVISION_MARKS = frozenset({"/", "÷", "⁄"})  # slash, obelus, fraction slash:
# explicit division ink as a semantic class, never one literal.
_PUNCT = frozenset({"/", ",", ";", ":", "(", ")", "[", "]", "{", "}"})
# Minus variants map to one ASCII sign (the legacy renderer folds
# U+2212/en/em dashes to '-'; the recorded term sign must be ASCII too
# or '-'-judges misfire and render '+' instead).
_MINUS = frozenset({"−", "–", "—", "‐"})
# Walk stop sets mirror the legacy slash-walk guards exactly: the small
# relation set plus slash-adjacent punctuation (never the wide operator
# sets — a '≠' inside a walk is legacy-literal, not a boundary).
_WALK_REL = frozenset({"=", "→", "<", ">", "≤", "≥"})
_WALK_STOP = _WALK_REL | frozenset({"/", ",", ";", ":"})


def _stable_id(value) -> str | None:
    """Return a stable source/transformation identifier without inventing one."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        value = value.get("stable_id", value.get("id"))
        return value if isinstance(value, str) else None
    value = getattr(value, "stable_id", None)
    return value if isinstance(value, str) else None


def _stable_ids(value) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, (str, dict)) or _stable_id(value) is not None:
        value = (value,)
    try:
        values = value
        out: list[str] = []
        for item in values:
            identifier = _stable_id(item)
            if identifier is not None and identifier not in out:
                out.append(identifier)
        return tuple(out)
    except TypeError:
        return ()


def _json_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _json_value(value[k]) for k in sorted(value, key=str)}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return _stable_id(value)


def _is_word_char(ch: str) -> bool:
    return ch.isalnum()


def _source_token_index(token: MathToken, fallback: int) -> int:
    """Return the original expression index, not a recursive subset index."""
    index = getattr(token, "source_index", -1)
    return int(index) if isinstance(index, int) and index >= 0 else fallback


@dataclass
class MathToken:
    """One math token with an explicit role and assembly state.

    ``role`` is glyph-class truth, never content: operand (alnum ink),
    operator (+-×÷ etc.), relation (=<>...), script (raised/lowered
    small ink or segment-marked sub/super), paren (group edge),
    slash (fraction anchor candidate), punct. ``group`` is the innermost
    paren-group id once locked; ``bound_to``/``claimed_by`` record
    script/base and fraction ownership during assembly.
    """

    text: str
    bbox: tuple
    size: float = 0.0
    role: str = "none"
    cancelled: bool = False
    font: str = ""
    marker: bool = False  # leading list-marker glyph: never math ink —
    # excluded from fraction halves and script binds, renders literally
    role_kind: str = ""  # operand|operator|relation|script|paren|slash|punct
    group: int | None = None
    bound_to: int | None = None  # script -> base token index
    claimed_by: object = None  # fraction/radical key that consumed this
    order_bound: bool = False  # role-proven script bound by token order,
    # not geometry (split fragments); clusters tile by order, not gaps
    grid_row: int = -1  # pure-bbox grid row of the source span (-1 unknown)
    grid_col: int = -1  # pure-bbox grid column of the source span
    source_references: tuple[str, ...] = ()
    character_source_references: tuple[str, ...] = ()
    transformation_ids: tuple[str, ...] = ()
    geometry_authority: str = "inferred_span"
    source_index: int = -1  # stable index in the original reconstruction input

    def classify(self) -> MathToken:
        """Fill role_kind from glyph class (idempotent, no geometry)."""
        tx = (self.text or "").strip()
        spec = symbol_spec(tx)
        if not tx:
            self.role_kind = "blank"
        elif spec is not None:
            self.role_kind = spec.category
        elif self.role in ("sub", "super"):
            self.role_kind = "script"
        elif tx in _PUNCT or len(tx) != len(tx.strip(".,;:!?\"'’‘")):
            self.role_kind = "punct"
        elif any(_is_word_char(c) for c in tx):
            self.role_kind = "operand"
        else:
            self.role_kind = "punct"
        return self

    def to_dict(self, token_index: int | None = None) -> dict[str, object]:
        """Serialize observed token state without inventing source identity."""
        result: dict[str, object] = {
            "bbox": list(self.bbox),
            "bound_to": self.bound_to,
            "cancelled": self.cancelled,
            "claimed_by": _json_value(self.claimed_by),
            "font": self.font,
            "geometry_authority": self.geometry_authority,
            "grid_col": self.grid_col,
            "grid_row": self.grid_row,
            "group": self.group,
            "marker": self.marker,
            "order_bound": self.order_bound,
            "role": self.role,
            "role_kind": self.role_kind,
            "size": self.size,
            "source_references": list(self.source_references),
            "character_source_references": list(self.character_source_references),
            "text": self.text,
            "transformation_ids": list(self.transformation_ids),
        }
        if token_index is not None:
            result["token_index"] = token_index
        return result


@dataclass
class MathNode:
    """One node of the precedence tree.

    Kinds: atom (literal ink), frac (num, den), sup/sub (base, script),
    group (tight parens over one child), sqrt (radicand), rel (lhs, op,
    rhs), add (terms with signs), mul (juxtaposed/× factors), vec
    (arrow base), bar (overbar base), cancel (struck child), matrix, and
    det (structured row/column containers).
    Rendering is a pure walk.
    """

    kind: str
    text: str = ""
    kids: list = field(default_factory=list)
    token_indexes: tuple[int, ...] = ()
    owned_token_indexes: tuple[int, ...] = ()
    node_path: str = ""
    source_references: tuple[str, ...] = ()
    bbox: tuple | None = None
    inference: str = "observed"
    matrix_rows: tuple[tuple[MathNode, ...], ...] = ()
    body: MathNode | None = None
    lower: MathNode | None = None
    upper: MathNode | None = None
    pairs: tuple[tuple[MathNode, MathNode], ...] = ()
    number: str | None = None
    alignment_operators: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Propagate parser-assigned token ownership through the AST."""
        direct_indexes = self.owned_token_indexes or self.token_indexes
        self.owned_token_indexes = tuple(
            sorted(set(int(index) for index in direct_indexes if int(index) >= 0))
        )
        indexes = list(self.owned_token_indexes)
        children = [child for child in self.kids if child is not None]
        children.extend(child for row in self.matrix_rows for child in row if child is not None)
        children.extend(child for pair in self.pairs for child in pair if child is not None)
        children.extend(
            child for child in (self.body, self.lower, self.upper) if child is not None
        )
        for child in children:
            indexes.extend(child.token_indexes)
        self.token_indexes = tuple(sorted(set(int(index) for index in indexes if index >= 0)))

    def to_latex(self) -> str:
        return _render(self)

    def to_dict(self) -> dict[str, object]:
        """Serialize the tree with ordered children and explicit ownership."""
        result = {
            "bbox": list(self.bbox) if self.bbox is not None else None,
            "children": [child.to_dict() for child in self.kids],
            "inference": self.inference,
            "kind": self.kind,
            "node_path": self.node_path,
            "owned_token_indexes": list(self.owned_token_indexes),
            "source_references": list(self.source_references),
            "text": self.text,
            "token_indexes": list(self.token_indexes),
        }
        if self.kind in {"matrix", "det"}:
            result["rows"] = [[child.to_dict() for child in row] for row in self.matrix_rows]
        if self.kind in {"cases", "system", "multiline"}:
            result["pairs"] = [[left.to_dict(), right.to_dict()] for left, right in self.pairs]
        if self.number is not None:
            result["number"] = self.number
        if self.alignment_operators:
            result["alignment_operators"] = list(self.alignment_operators)
        return result

    def validate_structure(self) -> tuple[str, ...]:
        """Return deterministic structural findings for container nodes."""
        findings: list[str] = []
        required_children = {
            "frac": 2,
            "sup": 2,
            "sub": 2,
            "rel": 2,
            "sqrt": 1,
            "vec": 1,
            "bar": 1,
            "cancel": 1,
        }.get(self.kind)
        if required_children is not None and len(self.kids) < required_children:
            findings.append(f"{self.kind}_has_insufficient_children")
        for child in self.kids:
            findings.extend(child.validate_structure())
        if self.kind in {"matrix", "det"}:
            if not self.matrix_rows:
                findings.append(f"{self.kind}_has_no_rows")
            elif any(not row for row in self.matrix_rows):
                findings.append(f"{self.kind}_has_empty_row")
            else:
                width = len(self.matrix_rows[0])
                if width == 0 or any(len(row) != width for row in self.matrix_rows):
                    findings.append(f"{self.kind}_is_not_rectangular")
            for row in self.matrix_rows:
                for child in row:
                    findings.extend(child.validate_structure())
        if self.kind in {"integral", "sum", "prod", "limit"}:
            if self.body is None:
                findings.append(f"{self.kind}_has_no_body")
            else:
                findings.extend(self.body.validate_structure())
            if self.kind == "limit" and self.lower is None:
                findings.append("limit_has_no_bound")
            for bound in (self.lower, self.upper):
                if bound is not None:
                    findings.extend(bound.validate_structure())
        if self.kind in {"cases", "system", "multiline"}:
            if not self.pairs:
                findings.append(f"{self.kind}_has_no_pairs")
            if (
                self.kind == "multiline"
                and self.alignment_operators
                and len(self.alignment_operators) != len(self.pairs)
            ):
                findings.append("multiline_operator_count_mismatch")
            for left, right in self.pairs:
                findings.extend(left.validate_structure())
                findings.extend(right.validate_structure())
        return tuple(findings)

    def to_json(self) -> str:
        """Return canonical JSON for stable archive and test comparisons."""
        return json.dumps(
            self.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )


# ---------------------------------------------------------------------------
# LaTeX surface (mirrors the legacy token mapping so outputs compare).
# ---------------------------------------------------------------------------

_TRIG = {"sin", "cos", "tan", "sec", "csc", "cot", "log", "ln"}
_CMD = {
    "→": r"\to",
    "×": r"\times",
    "÷": r"\div",
    "·": r"\cdot",
    "∞": r"\infty",
    "≠": r"\neq",
    "≤": r"\le",
    "≥": r"\ge",
    "±": r"\pm",
    "≈": r"\approx",
    "∝": r"\propto",
    "∈": r"\in",
    "≡": r"\equiv",
    "∀": r"\forall",
    "∃": r"\exists",
    "∘": r"\circ",
    "′": r"\prime",
    "∉": r"\notin",
    "⊂": r"\subset",
    "⊆": r"\subseteq",
    "⊃": r"\supset",
    "⊇": r"\supseteq",
    "∪": r"\cup",
    "∩": r"\cap",
    "∧": r"\land",
    "∨": r"\lor",
    "⇒": r"\Rightarrow",
    "⇔": r"\Leftrightarrow",
    "⇌": r"\rightleftharpoons",
    "⇄": r"\rightleftarrows",
    "⇋": r"\leftrightharpoons",
    "↔": r"\leftrightarrow",
    "⟷": r"\longleftrightarrow",
    "⟶": r"\longrightarrow",
}
_ESC = str.maketrans(
    {
        "&": r"\&",
        "%": r"\%",
        "#": r"\#",
        "$": r"\$",
        "~": r"\~",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
    }
)


@dataclass(frozen=True, slots=True)
class MathSymbolSpec:
    """Shared lexical and rendering contract for one math symbol."""

    category: str
    latex: str | None = None
    parser_role: str = "infix"
    precedence: int = 0
    associativity: str = "left"
    token_boundary: bool = False
    reaction_arrow: bool = False


_SYMBOL_REGISTRY: dict[str, MathSymbolSpec] = {
    **{
        symbol: MathSymbolSpec(
            "relation",
            _CMD.get(symbol),
            token_boundary=True,
            reaction_arrow=symbol in REACTION_ARROW_SYMBOLS,
        )
        for symbol in (
            "=",
            "→",
            "<",
            ">",
            "≤",
            "≥",
            "≠",
            "≈",
            "∝",
            "≡",
            "∈",
            "∉",
            "⊂",
            "⊆",
            "⊃",
            "⊇",
            "⇌",
            "⇄",
            "⇋",
            "↔",
            "⟷",
            "⟶",
        )
    },
    **{
        symbol: MathSymbolSpec(
            "operator",
            _CMD.get(symbol),
            precedence=20,
            token_boundary=symbol in {"⋅", "·"},
        )
        for symbol in (
            "+",
            "-",
            "−",
            "×",
            "⋅",
            "·",
            "*",
            "÷",
            "∪",
            "∩",
            "∧",
            "∨",
            "⇒",
            "⇔",
            "±",
            "∞",
            "′",
            "∂",
            "∇",
        )
    },
    "∫": MathSymbolSpec("operator", r"\int", parser_role="prefix"),
    "∑": MathSymbolSpec("operator", r"\sum", parser_role="prefix"),
    "∏": MathSymbolSpec("operator", r"\prod", parser_role="prefix"),
    "√": MathSymbolSpec("operator", r"\sqrt", parser_role="prefix"),
    "⊥": MathSymbolSpec("symbol", parser_role="atom"),
    "/": MathSymbolSpec("slash", precedence=30),
    "⁄": MathSymbolSpec("slash", precedence=30),
    **{
        symbol: MathSymbolSpec("paren", parser_role="delimiter", token_boundary=True)
        for symbol in "()[]{}"
    },
    **{symbol: MathSymbolSpec("delimiter", parser_role="delimiter") for symbol in "⎝⎛⎞⎠"},
    "°": MathSymbolSpec("symbol", parser_role="atom"),
    **{
        symbol: MathSymbolSpec("greek", parser_role="atom")
        for symbol in "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩαβγδεζηθικλμνξοπρστυφχψω"
    },
    **{
        symbol: MathSymbolSpec("unit", parser_role="atom")
        for symbol in (
            "A",
            "Hz",
            "J",
            "K",
            "N",
            "Pa",
            "V",
            "W",
            "cd",
            "g",
            "h",
            "kg",
            "m",
            "min",
            "mol",
            "rad",
            "s",
            "sr",
            "T",
            "Ω",
            "μm",
        )
    },
    **{symbol: MathSymbolSpec("punct") for symbol in (",", ";", ":")},
    "\u0304": MathSymbolSpec("decoration", parser_role="combining"),
    "\u20d7": MathSymbolSpec("decoration", parser_role="combining"),
    "->": MathSymbolSpec(
        "relation",
        r"\to",
        parser_role="reaction_arrow",
        precedence=5,
        reaction_arrow=True,
    ),
}


def symbol_spec(text: str) -> MathSymbolSpec | None:
    """Return the one shared parser/rendering specification for a glyph."""
    return _SYMBOL_REGISTRY.get((text or "").strip())


def symbol_registry() -> dict[str, MathSymbolSpec]:
    """Return a defensive copy of the authoritative symbol registry."""
    return dict(_SYMBOL_REGISTRY)


def symbols_by_category(category: str) -> frozenset[str]:
    """Return registered symbols for shared admission/classification rules."""
    return frozenset(
        symbol for symbol, spec in _SYMBOL_REGISTRY.items() if spec.category == category
    )


def reaction_arrows() -> tuple[str, ...]:
    """Return supported reaction arrows from the authoritative registry."""
    return tuple(
        sorted(
            (symbol for symbol, spec in _SYMBOL_REGISTRY.items() if spec.reaction_arrow),
            key=len,
            reverse=True,
        )
    )


def match_symbol_sequence(text: str, offset: int = 0) -> tuple[str, MathSymbolSpec] | None:
    """Match the longest registered Unicode sequence at ``offset``."""
    value = str(text or "")
    candidates = sorted(_SYMBOL_REGISTRY, key=len, reverse=True)
    for symbol in candidates:
        if value.startswith(symbol, offset):
            return symbol, _SYMBOL_REGISTRY[symbol]
    return None


def token_boundary_pattern() -> str:
    """Return the tokenizer boundary pattern derived from the registry."""
    registered_sequences = (
        symbol
        for symbol, spec in _SYMBOL_REGISTRY.items()
        if (spec.token_boundary or len(symbol) > 1)
        and not any(unicodedata.combining(ch) for ch in symbol)
    )
    symbols = sorted(
        set(registered_sequences),
        key=len,
        reverse=True,
    )
    return "|".join(re.escape(symbol) for symbol in symbols)


# Keep compatibility names as projections of the central registry.
REL_OPS = frozenset(
    symbol for symbol, spec in _SYMBOL_REGISTRY.items() if spec.category == "relation"
)
ADD_OPS = frozenset({"+", "-", "−"})
MUL_OPS = frozenset(
    symbol
    for symbol, spec in _SYMBOL_REGISTRY.items()
    if spec.category == "operator" and symbol not in ADD_OPS
)
_DIVISION_MARKS = frozenset(
    symbol
    for symbol, spec in _SYMBOL_REGISTRY.items()
    if spec.category == "slash" or symbol == "÷"
)


def _latex(text: str) -> str:
    if text in _TRIG:
        return "\\" + text
    if text in _CMD:
        return _CMD[text]
    if text == "°":
        return r"\circ"
    if text == "\u20d7" or text.endswith("\u20d7"):
        base = text[:-1] if text.endswith("\u20d7") else ""
        inner = _latex(base) if base else ""
        return "\\vec{" + inner + "}" if inner else ""
    if text.endswith("\u0304") and len(text) > 1:
        inner = _latex(text[:-1])
        return "\\bar{" + inner + "}" if inner else text
    if text == "\u2212" or text in ("\u2013", "\u2014", "\u2012"):
        return "-"
    return text.translate(_ESC)


def _render(node: MathNode, tight: bool = False) -> str:
    """Render a tree to KaTeX, mirroring the legacy join policy.

    Tight contexts (frac sides, radicals, script bodies) join with no
    spaces; relation level, additive terms, and group interiors join
    spaced. Top-level calls use tight=False.
    """
    k = node.kind
    if k == "atom":
        return _latex(node.text)
    if k == "cancel":
        return "\\cancel{" + _render(node.kids[0], tight) + "}"
    if k == "vec":
        return "\\vec{" + _render(node.kids[0], tight) + "}"
    if k == "bar":
        return "\\bar{" + _render(node.kids[0], tight) + "}"
    if k == "sub":
        return (
            _render(node.kids[0], tight)
            + "_{"
            + "".join(_render(c, True) for c in node.kids[1:])
            + "}"
        )
    if k == "sup":
        return (
            _render(node.kids[0], tight)
            + "^{"
            + "".join(_render(c, True) for c in node.kids[1:])
            + "}"
        )
    if k == "group":
        # Group interiors join spaced (one bit per member, like the
        # legacy group renderer); the parens hug tight.
        return "(" + " ".join(_render(c, False) for c in node.kids) + ")"
    if k == "frac":
        return "\\frac{" + _render(node.kids[0], True) + "}{" + _render(node.kids[1], True) + "}"
    if k == "sqrt":
        return "\\sqrt{" + "".join(_render(c, True) for c in node.kids) + "}"
    if k in {"matrix", "det"}:
        if node.validate_structure():
            return ""
        environment = "vmatrix" if k == "det" else "matrix"
        rows = [" & ".join(_render(child, True) for child in row) for row in node.matrix_rows]
        return "\\begin{" + environment + "}" + r" \\".join(rows) + "\\end{" + environment + "}"
    if k in {"integral", "sum", "prod"}:
        if node.validate_structure():
            return ""
        operator = {"integral": r"\int", "sum": r"\sum", "prod": r"\prod"}[k]
        rendered = operator
        if node.lower is not None:
            rendered += "_{" + _render(node.lower, True) + "}"
        if node.upper is not None:
            rendered += "^{" + _render(node.upper, True) + "}"
        separator = " " if k == "integral" and node.lower is None and node.upper is None else ""
        return rendered + separator + _render(node.body, tight)
    if k == "limit":
        if node.validate_structure():
            return ""
        return r"\lim_{" + _render(node.lower, True) + "}" + _render(node.body, tight)
    if k in {"cases", "system", "multiline"}:
        if node.validate_structure():
            return ""
        environment = "cases" if k == "cases" else "aligned"
        rows = []
        for index, (left, right) in enumerate(node.pairs):
            operator = (
                " & " + _latex(node.alignment_operators[index]) + " "
                if k in {"system", "multiline"} and index < len(node.alignment_operators)
                else ""
            )
            separator = "" if operator else " & "
            rows.append(f"{_render(left, True)}{separator}{operator}{_render(right, True)}")
        rendered = (
            "\\begin{" + environment + "}" + r" \\".join(rows) + "\\end{" + environment + "}"
        )
        if node.number is not None:
            rendered += "\\tag{" + _latex(node.number) + "}"
        return rendered
    if k == "rel":
        left = _render(node.kids[0], tight)
        right = _render(node.kids[1], tight) if len(node.kids) > 1 else ""
        return (left + " " + _latex(node.text) + " " + right).strip()
    if k == "add":
        out: list[str] = []
        for i, term_node in enumerate(node.kids):
            sign, term = term_node.text, term_node.kids[0]
            t = _render(term, tight)
            if i == 0:
                # A leading sign hugs in tight contexts but reads as its
                # own spaced bit at top level, like the legacy renderer.
                out.append(
                    (("-" if sign == "-" else "") + t)
                    if tight
                    else (("- " if sign == "-" else "") + t)
                )
            elif tight:
                out.append(("-" if sign == "-" else "+") + t)
            elif sign in ("-", "+"):
                out.append((" - " if sign == "-" else " + ") + t)
            else:
                # Orphan literal bit (stranded operator): own bit,
                # spaced like everything else.
                out.append((" " if out else "") + t)
        return "".join(out)
    if k == "mul":
        return ("".join if tight else " ".join)(_render(c, tight) for c in node.kids)
    return "".join(_render(c, tight) for c in node.kids)


# ---------------------------------------------------------------------------
# Tokenizer front-end (pure: plain dicts in, classified MathTokens out).
# Mirrors the legacy extraction contract so trees compare 1:1.
# ---------------------------------------------------------------------------


def _pack_words(text: str, words) -> list[tuple[str, tuple]] | None:
    """Split span text into (chunk, box) runs aligned to native words.

    A word box is unbreakable: chunks never cross one. Returns None unless
    the words cover the text exactly (whitespace gaps allowed between) —
    then subdivision packs inside word boxes; otherwise the caller falls
    back to span-box slicing. Pure equality gate, no tuning.
    """
    try:
        items = [(str(w[0]), (float(w[1]), float(w[2]), float(w[3]), float(w[4]))) for w in words]
    except Exception:  # noqa: BLE001 — malformed word rows mean fallback
        return None
    if not items or "".join(t for t, _ in items) != re.sub(r"\s+", "", text):
        return None
    out, wi = [], 0
    for chunk in text.split():
        acc, boxes = "", []
        while wi < len(items) and len(acc) < len(chunk):
            acc += items[wi][0]
            boxes.append(items[wi][1])
            wi += 1
        if acc != chunk:
            return None
        out.append(
            (
                chunk,
                (
                    min(b[0] for b in boxes),
                    min(b[1] for b in boxes),
                    max(b[2] for b in boxes),
                    max(b[3] for b in boxes),
                ),
            )
        )
    return out if wi == len(items) else None


def _split_run(
    text: str,
    bbox,
    size: float,
    role: str,
    cancelled: bool,
    font: str,
    source_references=(),
    transformation_ids=(),
) -> list[dict]:
    """Today's relation/paren split over one (text, box) run.

    Middle dots split into own tokens too: native ink fuses both
    separators of 'm²·s·K⁴' into one '··' span whose box spans both
    slots, and a fused token matches neither the absorb gate
    (tx == '·') nor the mulop set — the run stops early and the
    second separator vanishes. Proportional slicing (existing
    mechanism, no new numerics)."""
    boundary_pattern = token_boundary_pattern()
    split_pattern = rf"(?:{boundary_pattern})|(?:(?!(?:{boundary_pattern}))\S)+"
    parts = [m.group(0) for m in re.finditer(split_pattern, text)]
    if len(parts) <= 1 or (
        any(p in ("(", ")") for p in parts)
        and any(p.isalpha() and len(p) >= WORD_MIN_LEN for p in parts)
    ):
        # Prose-glued parens stay whole (splitting would fuse words).
        return [
            {
                "text": " ".join(text.split()),
                "bbox": tuple(bbox),
                "size": size,
                "role": role,
                "cancelled": cancelled,
                "font": font,
                "source_references": tuple(source_references),
                "transformation_ids": tuple(transformation_ids),
            }
        ]
    total = sum(len(p) for p in parts) or 1
    bx0, by0, bx1, by1 = (float(v) for v in bbox)
    # Whitespace between matches is a word boundary the ligature fuse
    # must not cross ('101 325 Pa' slices to 101|325|Pa — fusing to
    # '101325Pa' would eat a print word space). Relation-adjacent
    # pieces (no whitespace between) keep the legacy fuse behavior.
    bounds = [m.span() for m in re.finditer(split_pattern, text)]
    out, x, _prev_end = [], bx0, None
    for p, (_s, _e) in zip(parts, bounds, strict=True):
        w = (bx1 - bx0) * len(p) / total
        _gap = bool(_prev_end is not None and re.search(r"\s", text[_prev_end:_s] or ""))
        out.append(
            {
                "text": p,
                "bbox": (x, by0, x + w, by1),
                "size": size,
                "role": role,
                "cancelled": cancelled,
                "font": font,
                "gap_before": _gap,
                "source_references": tuple(source_references),
                "transformation_ids": tuple(transformation_ids),
            }
        )
        x, _prev_end = x + w, _e
    return out


def _slice_token(
    text: str,
    bbox,
    size: float,
    role: str,
    cancelled: bool,
    font: str,
    words=(),
    grid=(-1, -1),
    source_references=(),
    transformation_ids=(),
) -> list[dict]:
    """Split relations/parens into own tokens, packed in native word boxes.

    When words cover the text exactly, each chunk subdivides inside its own
    word box (proportional only within the word) — pieces stay packed and
    never cross a word boundary. Otherwise the legacy span-box slicing
    applies unchanged. Pieces inherit the source span's grid cell.
    """
    packs = _pack_words(text, words) if words else None
    runs = packs if packs is not None else [(text, tuple(bbox))]
    out = []
    # Chunks after the first are separate native words — their head
    # piece carries the boundary even when the word layer matched
    # exactly (packing alone never fuses, but the ligature pass
    # below does).
    for _ri, (run_text, run_box) in enumerate(runs):
        _mark = len(out)
        out.extend(
            _split_run(
                run_text,
                run_box,
                size,
                role,
                cancelled,
                font,
                source_references,
                transformation_ids,
            )
        )
        if _ri and _mark < len(out):
            out[_mark]["gap_before"] = True
    for _p in out:
        _p["grid"] = (int(grid[0]), int(grid[1]))
    return out


def reorder_fused_separators(items: list) -> list:
    """One shared fused-separator interleave (row-15 ··), used by both
    renderers so tree/legacy tokenize identically.

    A fused '··' span splits into adjacent · tokens whose invented boxes
    overlap the neighbor word's box, so stream order strands both dots
    before the word ('··sK' instead of '·s·K'). In the cell the numerator
    (J, above the bar) rides between the dots and the word in stream
    order, so the run must span across other-band ink, never break on it.
    Open runs, one per y-band: each token joins the latest run it
    chain-touches (y-overlap + x-touch, exact-zero, no thresholds);
    otherwise it opens its own band run. Same-band groups with 2+ '·'
    go back by x-center (ordinal only); other-band tokens keep their
    slots. Stacked lines differ in y and never join a group.
    """

    def _cx(_t) -> float:
        try:
            _b = tuple(_t.get("bbox", (0, 0, 0, 0)))
            return (float(_b[0]) + float(_b[2])) / 2.0
        except (TypeError, ValueError, IndexError, AttributeError):
            return 0.0

    _runs: list = []
    for _i, _t in enumerate(items):
        _placed = False
        for _r in reversed(_runs):
            try:
                _ab = tuple(items[_r[-1]].get("bbox", (0, 0, 0, 0)))
                _bbx = tuple(_t.get("bbox", (0, 0, 0, 0)))
                _x = min(float(_ab[2]), float(_bbx[2])) - max(float(_ab[0]), float(_bbx[0]))
                _y = min(float(_ab[3]), float(_bbx[3])) - max(float(_ab[1]), float(_bbx[1]))
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
            if _y > 0 and _x >= 0:
                _r.append(_i)
                _placed = True
                break
        if not _placed:
            _runs.append([_i])
    _fixed = list(items)
    for _g in _runs:
        if sum(1 for _i in _g if (items[_i].get("text") or "").strip() == "·") < 2:
            continue
        try:
            _order = sorted(_g, key=lambda _i: _cx(items[_i]))
        except (TypeError, ValueError, IndexError):
            continue
        _vals = [_fixed[_i] for _i in _order]
        for _slot, _v in zip(_g, _vals, strict=True):
            _fixed[_slot] = _v
    return _fixed


def _character_evidence_for_pieces(
    characters: list[dict],
    pieces: list[dict],
    span_text: str,
) -> list[tuple[tuple[str, ...], tuple[float, float, float, float] | None]]:
    """Align token pieces to native characters by source text order.

    Geometry-only overlap is intentionally not used: a word-sized token box
    can overlap several glyphs and would falsely assign all of their source
    references to every token. If decoded character text does not align with
    the normalized span, retain span-level provenance and abstain.
    """
    units = []
    for character in characters:
        text = "".join(str(character.get("text") or "").split())
        if text:
            units.append((text, character))
    if "".join(text for text, _ in units) != "".join(str(span_text).split()):
        return [((), None) for _ in pieces]

    output = []
    cursor = 0
    for piece in pieces:
        target = "".join(str(piece.get("text") or "").split())
        selected = []
        accumulated = ""
        while cursor < len(units) and len(accumulated) < len(target):
            text, character = units[cursor]
            selected.append(character)
            accumulated += text
            cursor += 1
        if accumulated != target:
            return [((), None) for _ in pieces]

        references = tuple(dict.fromkeys(
            str(character.get("source_reference"))
            for character in selected
            if character.get("source_reference")
        ))
        boxes = []
        for character in selected:
            try:
                box = tuple(float(value) for value in character.get("bbox", ()))
            except (TypeError, ValueError):
                continue
            if len(box) == 4 and box[2] >= box[0] and box[3] >= box[1]:
                boxes.append(box)
        bbox = (
            (
                min(box[0] for box in boxes),
                min(box[1] for box in boxes),
                max(box[2] for box in boxes),
                max(box[3] for box in boxes),
            )
            if boxes else None
        )
        output.append((references, bbox))
    return output

def tokenize(spans: list) -> list[MathToken]:
    """Raw spans -> classified role/state tokens (order preserved).

    Accepts Span objects or plain dicts with text/bbox/size keys, plus
    optional script_role/cancelled/font/is_marker. Applies the relation/
    paren split, ligature rejoin, compound-unit hyphen fuse, and the
    lone-o-to-zero disambiguation — the same contract the legacy path
    honors, as pure functions over plain data.
    """
    raw: list[dict] = []
    # Native whitespace preservation (0.2): a pure-space span (real
    # extractor ink, nonzero width) is a word boundary the tokenizer
    # must not glue across ('6.67 10' fused to '6.6710'). Spaces ride
    # as a flag on the next token — never as tokens themselves —
    # so assembly geometry is untouched; only fusion may veto.
    _gap_before = False
    for s in spans:
        if isinstance(s, dict):
            g = s.get
            t, bb = str(g("text", "") or ""), g("bbox", (0, 0, 0, 0))
            size = float(g("size", 0.0) or 0.0)
            role = str(g("script_role", g("role", "none")) or "none")
            cancelled = bool(g("cancelled", False))
            font = str(g("font", "") or "")
            marker = bool(g("is_marker", False))
            words = list(g("word_boxes", []) or [])
            characters = list(g("character_boxes", []) or [])
            grid = (int(g("grid_row", -1) or -1), int(g("grid_col", -1) or -1))
            source_references = _stable_ids(g("source_references", g("source_reference")))
            transformation_ids = _stable_ids(g("transformation_ids", g("transformation_id")))
        else:
            t, bb = str(s.text or ""), tuple(s.bbox)
            size = float(s.size or 0.0)
            role = str(getattr(s, "script_role", "none") or "none")
            cancelled = bool(getattr(s, "cancelled", False))
            font = str(getattr(s, "font", "") or "")
            marker = bool(getattr(s, "is_marker", False))
            words = list(getattr(s, "word_boxes", []) or [])
            characters = list(getattr(s, "character_boxes", []) or [])
            grid = (int(getattr(s, "grid_row", -1) or -1), int(getattr(s, "grid_col", -1) or -1))
            provenance = getattr(s, "provenance", None)
            source_references = _stable_ids(
                getattr(provenance, "source_reference", None)
                or getattr(s, "source_references", getattr(s, "source_reference", None))
            )
            provenance_transforms = getattr(provenance, "transformation_ids", ())
            span_transforms = tuple(
                getattr(record, "transformation_id", "")
                for record in (getattr(s, "transformations", ()) or ())
                if getattr(record, "transformation_id", "")
            )
            transformation_ids = _stable_ids(
                (
                    *provenance_transforms,
                    *span_transforms,
                    *getattr(s, "transformation_ids", ()),
                    *getattr(s, "transformation_id", ()),
                )
            )
        if not t.strip():
            try:
                _w = float(bb[2]) - float(bb[0])
            except (TypeError, IndexError):
                _w = 0.0
            if t and _w > 0:
                _gap_before = True
            continue
        _leading = bool(t[:1].isspace())
        t = t.strip()
        if not t:
            continue
        raw.append(
            {
                "text": t,
                "bbox": tuple(bb),
                "size": size,
                "role": role,
                "cancelled": cancelled,
                "font": font,
                "marker": marker,
                "words": words,
                "characters": characters,
                "grid": grid,
                "gap_before": bool(_gap_before or _leading),
                "source_references": source_references,
                "transformation_ids": transformation_ids,
                "geometry_authority": ("native_word" if words else "inferred_span"),
            }
        )
        _gap_before = False
    # Lone-o-to-zero disambiguation (math font/role neighborhood, never
    # content): a text-font 'o'/'O' beside relation/digit/paren ink in a
    # math-bearing line is a mis-mapped zero. Runs on whole spans BEFORE
    # the relation/paren split so neighbor context is exactly the legacy
    # sibling-span pass (splitting first would hide the '+' in '↓ +1.8').
    try:
        if any(
            "symbol" in str(t.get("font", "")).lower()
            or "math" in str(t.get("font", "")).lower()
            or "cambria" in str(t.get("font", "")).lower()
            or t.get("role", "none") in ("sub", "super")
            for t in raw
        ):
            for _i, _tk in enumerate(raw):
                if _tk.get("text", "").strip() not in ("o", "O"):
                    continue
                if (
                    "symbol" in str(_tk.get("font", "") or "").lower()
                    or "math" in str(_tk.get("font", "") or "").lower()
                    or "cambria" in str(_tk.get("font", "") or "").lower()
                ):
                    continue
                # Subscript o on a single symbol base (ε₀, μ₀) is a
                # mis-mapped zero even with no trigger ink beside it:
                # the base names the constant, the script can only be
                # its index. Standalone symbol lines only (the whole
                # line is base + script): inside formulas it stays o —
                # subscripts o/0 are below human resolvability and the
                # machine's pick stands. ASCII bases stay literal ('2'
                # of H₂O, 'H' of a word) — only a lone non-ASCII alpha
                # qualifies.
                if _tk.get("role", "none") in ("sub", "super") and _i > 0:
                    _prev = raw[_i - 1]
                    _btx = (_prev.get("text", "") or "").strip()
                    _seen = {(t.get("text", "") or "").strip() for t in raw}
                    if (
                        _prev.get("role", "none") == "none"
                        and len(_btx) == 1
                        and _btx.isalpha()
                        and not _btx.isascii()
                        and _seen <= {_btx, "o", "O"}
                    ):
                        _tk["text"] = "0"
                        continue
                # Trigger ink must share the candidate's baseline: a
                # raised digit (exponent) or a dropped one lives on
                # another line and never evidences a mis-mapped zero —
                # only body-size, unmarked neighbors count.
                _ntx = ""
                if _i > 0 and raw[_i - 1].get("role", "none") == "none":
                    _ntx += raw[_i - 1].get("text", "")
                if _i + 1 < len(raw) and raw[_i + 1].get("role", "none") == "none":
                    _ntx += raw[_i + 1].get("text", "")
                if re.search(r"[=0-9()\[\]<>≤≥≠≈∝≡+\-×÷*/]", _ntx):
                    _tk["text"] = "0"
    except Exception:  # noqa: BLE001 — decoration never blocks tokenizing
        pass
    # Relation/paren split (char-proportional x-slices, relative to the
    # span itself). Runs after zero-mapping; pieces inherit the marker.
    sliced: list[dict] = []
    for r in raw:
        _mark = len(sliced)
        pieces = _slice_token(
            r["text"],
            r["bbox"],
            r["size"],
            r["role"],
            r["cancelled"],
            r["font"],
            r.get("words", []),
            r.get("grid", (-1, -1)),
            r.get("source_references", ()),
            r.get("transformation_ids", ()),
        )
        character_evidence = _character_evidence_for_pieces(
            r.get("characters", []), pieces, r["text"]
        )
        for piece, (character_references, character_bbox) in zip(
            pieces, character_evidence, strict=True
        ):
            piece["marker"] = piece.get("marker", r["marker"])
            piece["character_source_references"] = character_references
            piece["source_references"] = tuple(dict.fromkeys(
                (*piece.get("source_references", ()), *character_references)
            ))
            if character_bbox is not None:
                piece["bbox"] = character_bbox
            piece["geometry_authority"] = (
                "native_character" if character_bbox is not None
                else r.get("geometry_authority", "inferred_span")
            )
            sliced.append(piece)
        # The raw span's own boundary rides the head piece; interior
        # word boundaries come from _split_run itself and stand.
        if _mark < len(sliced) and r.get("gap_before", False):
            sliced[_mark]["gap_before"] = True
    # Ligature repair: rejoin same-size, same-baseline ASCII runs.
    # Grid rides along when the joined pieces share one cell.
    merged: list[dict] = []
    for tk in sliced:
        _tol = token_align_tol(tk["size"])
        if (
            merged
            and not tk.get("gap_before")
            and re.fullmatch(r"[A-Za-z0-9.]+", tk["text"])
            and re.fullmatch(r"[A-Za-z0-9.]+", merged[-1]["text"])
            and abs(tk["size"] - merged[-1]["size"]) <= fused_size_drift(tk["size"])
            and abs(tk["bbox"][1] - merged[-1]["bbox"][1]) <= _tol
            and abs(tk["bbox"][3] - merged[-1]["bbox"][3]) <= _tol
            and -_tol <= tk["bbox"][0] - merged[-1]["bbox"][2] <= _tol
        ):
            merged[-1]["text"] += tk["text"]
            merged[-1]["bbox"] = (
                min(merged[-1]["bbox"][0], tk["bbox"][0]),
                min(merged[-1]["bbox"][1], tk["bbox"][1]),
                max(merged[-1]["bbox"][2], tk["bbox"][2]),
                max(merged[-1]["bbox"][3], tk["bbox"][3]),
            )
            if tk.get("grid", (-1, -1)) != merged[-1].get("grid", (-1, -1)):
                merged[-1]["grid"] = (-1, -1)
            merged[-1]["source_references"] = tuple(
                dict.fromkeys(
                    (*merged[-1].get("source_references", ()), *tk.get("source_references", ()))
                )
            )
            merged[-1]["character_source_references"] = tuple(dict.fromkeys(
                (*merged[-1].get("character_source_references", ()),
                 *tk.get("character_source_references", ()))
            ))
            if merged[-1]["character_source_references"]:
                merged[-1]["geometry_authority"] = "native_character"
            merged[-1]["transformation_ids"] = tuple(
                dict.fromkeys(
                    (*merged[-1].get("transformation_ids", ()), *tk.get("transformation_ids", ()))
                )
            )
        else:
            merged.append(dict(tk))
    # Compound-unit hyphen fuse: letter-hyphen-letter with tight gaps.
    fused: list[dict] = []
    for tk in merged:
        fused.append(tk)
        _tol2 = token_align_tol(fused[-3]["size"]) if len(fused) >= 3 else 0.0
        while (
            len(fused) >= QUORUM_MIN_COUNT
            and not fused[-2].get("gap_before")
            and not fused[-1].get("gap_before")
            and fused[-2]["text"].strip() in ("-", "−")
            and len(fused[-3]["text"].strip()) == 1
            and fused[-3]["text"].strip().isalpha()
            and len(fused[-1]["text"].strip()) == 1
            and fused[-1]["text"].strip().isalpha()
            and not fused[-3].get("marker")
            and not fused[-2].get("marker")
            and not fused[-1].get("marker")
            and fused[-3].get("role", "none") == "none"
            and fused[-2].get("role", "none") == "none"
            and fused[-1].get("role", "none") == "none"
            and abs(fused[-2]["size"] - fused[-3]["size"]) <= fused_size_drift(fused[-3]["size"])
            and abs(fused[-1]["size"] - fused[-3]["size"]) <= fused_size_drift(fused[-3]["size"])
            and abs(fused[-2]["bbox"][1] - fused[-3]["bbox"][1]) <= _tol2
            and abs(fused[-2]["bbox"][3] - fused[-3]["bbox"][3]) <= _tol2
            and abs(fused[-1]["bbox"][1] - fused[-3]["bbox"][1]) <= _tol2
            and abs(fused[-1]["bbox"][3] - fused[-3]["bbox"][3]) <= _tol2
            and -_tol2 <= fused[-2]["bbox"][0] - fused[-3]["bbox"][2] <= _tol2
            and -_tol2 <= fused[-1]["bbox"][0] - fused[-2]["bbox"][2] <= _tol2
        ):
            c, h, a = fused.pop(), fused.pop(), fused.pop()
            _grids = {a.get("grid", (-1, -1)), h.get("grid", (-1, -1)), c.get("grid", (-1, -1))}
            fused.append(
                {
                    "text": a["text"].strip() + h["text"].strip() + c["text"].strip(),
                    "bbox": (
                        min(a["bbox"][0], c["bbox"][0]),
                        min(a["bbox"][1], c["bbox"][1]),
                        max(a["bbox"][2], c["bbox"][2]),
                        max(a["bbox"][3], c["bbox"][3]),
                    ),
                    "size": a["size"],
                    "role": "none",
                    "cancelled": bool(
                        a.get("cancelled") or h.get("cancelled") or c.get("cancelled")
                    ),
                    "font": a.get("font", ""),
                    "marker": False,
                    "geometry_authority": (
                        "native_word"
                        if {
                            a.get("geometry_authority"),
                            h.get("geometry_authority"),
                            c.get("geometry_authority"),
                        }
                        == {"native_word"}
                        else "inferred_span"
                    ),
                    "grid": _grids.pop() if len(_grids) == 1 else (-1, -1),
                    "gap_before": bool(a.get("gap_before")),
                    "source_references": tuple(
                        dict.fromkeys(
                            (
                                *a.get("source_references", ()),
                                *h.get("source_references", ()),
                                *c.get("source_references", ()),
                            )
                        )
                    ),
                    "character_source_references": tuple(dict.fromkeys(
                        (
                            *a.get("character_source_references", ()),
                            *h.get("character_source_references", ()),
                            *c.get("character_source_references", ()),
                        )
                    )),
                    "transformation_ids": tuple(
                        dict.fromkeys(
                            (
                                *a.get("transformation_ids", ()),
                                *h.get("transformation_ids", ()),
                                *c.get("transformation_ids", ()),
                            )
                        )
                    ),
                }
            )
    # Lone-o mapping already ran on whole spans above (legacy parity);
    # fused pieces carry the mapped text forward.
    fused = reorder_fused_separators(fused)
    return [
        MathToken(
            text=t["text"],
            bbox=tuple(t["bbox"]),
            size=float(t["size"] or 0.0),
            role=str(t.get("role", "none") or "none"),
            cancelled=bool(t.get("cancelled", False)),
            font=str(t.get("font", "") or ""),
            marker=bool(t.get("marker", False)),
            source_references=tuple(t.get("source_references", ())),
            character_source_references=tuple(t.get("character_source_references", ())),
            transformation_ids=tuple(t.get("transformation_ids", ())),
            geometry_authority=str(t.get("geometry_authority", "inferred_span")),
            grid_row=int(t.get("grid", (-1, -1))[0]),
            grid_col=int(t.get("grid", (-1, -1))[1]),
        ).classify()
        for t in fused
        if (t.get("text") or "").strip()
    ]


# ---------------------------------------------------------------------------
# Geometry helpers (all relative — fractions of the ink itself).
# ---------------------------------------------------------------------------


def _box(t) -> tuple:
    b = t.bbox if isinstance(t, MathToken) else t["bbox"]
    return (float(b[0]), float(b[1]), float(b[2]), float(b[3]))


def _cy(t) -> float:
    b = _box(t)
    return (b[1] + b[3]) / 2.0


def _x_overlap(a, b) -> float:
    ab, bb = _box(a), _box(b)
    return min(ab[2], bb[2]) - max(ab[0], bb[0])


def lock_parens(toks: list[MathToken]) -> dict:
    """Match '(' with ')' innermost-first; return opener -> closer.

    Only non-empty, relation-free inners lock (PEMDAS: parentheses bind
    tightest, so a locked group is one atomic unit). Unmatched or
    relation-spanning parens stay literal. Records group ids on tokens.
    """
    close: dict = {}
    stack: list = []
    gid = 0
    for i, t in enumerate(toks):
        tx = (t.text or "").strip()
        if tx == "(":
            stack.append(i)
        elif tx == ")":
            if not stack:
                continue
            op = stack.pop()
            inner = toks[op + 1 : i]
            if not inner or any((s.text or "").strip() in REL_OPS for s in inner):
                continue
            if not "".join(s.text or "" for s in inner).strip():
                continue
            close[op] = i
            for k in range(op, i + 1):
                if toks[k].group is None:
                    toks[k].group = gid
            gid += 1
    return close


# ---------------------------------------------------------------------------
# Matrix placement + script attach (relative geometry only).
# ---------------------------------------------------------------------------


def _median_size(toks: list[MathToken]) -> float:
    sizes = sorted(t.size for t in toks if t.size > 0)
    return sizes[len(sizes) // 2] if sizes else 0.0


def _in_standalone_fraction(
    toks: list, k: int, ref_h: float, bar_claimed: dict | None = None
) -> bool:
    """True when script k is half of a complete stacked fraction with
    no base owner (daylight before it): a mixed number's or factor's
    fraction half, never anyone's script. Reuses the proven pair
    geometry plus the owner veto — a tight raised stack keeps its
    owner and still binds (exponent path untouched). Bar-claimed ink
    is fraction ink already: never skipped here. No new thresholds.
    """
    try:
        tk = toks[k]
    except (IndexError, TypeError, AttributeError):
        return False
    if getattr(tk, "role", "none") not in ("sub", "super"):
        return False
    if getattr(tk, "marker", False):
        return False
    if bar_claimed is not None and k in bar_claimed:
        return False
    for j, t in enumerate(toks):
        if j == k:
            continue
        if getattr(t, "role", "none") not in ("sub", "super"):
            continue
        if getattr(t, "marker", False):
            continue
        if bar_claimed is not None and j in bar_claimed:
            continue
        if getattr(t, "group", None) != getattr(tk, "group", None):
            continue
        try:
            if _stacked_pair(toks, k, j, ref_h):
                return True
            if _stacked_pair(toks, j, k, ref_h):
                return True
        except Exception:  # noqa: BLE001 — geometry best-effort
            continue
    return False


def attach_scripts(
    toks: list[MathToken], groups: dict | None = None, bar_claimed: dict | None = None
) -> dict:
    """Bind script ink to its base; returns base idx -> [script idxs].

    A script-marked or small token with an alphanumeric band-mate binds
    to the best such base (most x-overlap, else nearest base ending
    just before the script starts — a base to the right never owns a
    script to its left), same group only. A group closer also owns a
    script sitting right after it ('(at)2' rides the whole unit).
    Side (sub vs super) is decided at build time from centers, mirroring
    the proven rule. Operators, relations, and parens never own scripts.
    Bar-claimed spans stay put: a script claimed by a verified bar
    binds only to a base claimed on the same bar side (its denominator
    's' keeps its '2'); otherwise the fraction owns it, never a neighbor.
    """
    ref = _median_size(toks)
    bound: dict[int, list[int]] = {}
    closers = set((groups or {}).values())

    def _small(t: MathToken) -> bool:
        return 0 < t.size <= small_size(ref) or t.role in ("sub", "super")

    def _base_of(k: int):
        if toks[k].marker:
            return None  # list chrome never rides as a script
        tk, kb = toks[k], _box(toks[k])
        best, best_score = None, None
        for m, t in enumerate(toks):
            if m == k:
                continue
            if t.marker:
                continue  # markers never own scripts
            # Size ladder: script-marked or size-small ink owns everything
            # not strictly smaller beyond float eps (the s in m/s² owns
            # its ², and same-size scripts stack into towers); strictly
            # smaller candidates are float dust, never relative.
            if _small(t) and t.size + FLOAT_EQ_EPS_PT < toks[k].size:
                continue  # strictly smaller: never a base
            tx = (t.text or "").strip()
            if not tx:
                continue
            mb = _box(t)
            is_closer = tx in ("(", ")")
            if is_closer:
                # Only a group closer can own, and only a script right
                # after it binding to the whole unit ('(OH)2').
                if m not in closers:
                    continue
                if not (
                    kb[0] >= mb[2] - token_align_tol(ref)
                    and kb[0] - mb[2] <= script_gap_ceiling(t.size)
                ):
                    continue
            else:
                if not any(c.isalnum() for c in tx):
                    continue  # operators never own scripts
                if tx in REL_OPS or tx in ("/", ",", ";", ":"):
                    continue
                if toks[m].group != toks[k].group:
                    continue
            if _x_overlap(tk, t) > 0:
                score = _x_overlap(tk, t)
            else:
                # One-sided: the base must end where the script starts.
                gap = kb[0] - mb[2]
                if gap < 0 or gap > script_gap_ceiling(t.size):
                    continue
                score = -MATH_SCORE_GAP_WEIGHT * gap
            if abs(_cy(tk) - _cy(t)) > center_align(max(mb[3] - mb[1], 0.1)):
                continue
            if abs(_cy(tk) - _cy(t)) <= walk_center_strict(max(mb[3] - mb[1], 0.1)):
                continue  # same baseline: body ink, never a script
                # base (mirrors the bind-time veto below: selection must
                # never prefer a doomed same-baseline neighbor).
            # Superscript validation: a super-claim must rise above
            # the base's top (sub-claim: drop below its bottom);
            # without that, strictly smaller size corroborates, else
            # same-baseline body ink would bind as a script. Side
            # mirrors the build-time rule (center decides).
            try:
                _ksz = float(toks[k].size or 0.0)
                _msz = float(t.size or 0.0)
            except (TypeError, ValueError):
                _ksz = _msz = 0.0
            _csmaller = _ksz > 0 and _msz > 0 and _ksz + FLOAT_EQ_EPS_PT < _msz
            if _cy(tk) > _cy(t):
                if not (kb[3] > mb[3] + FLOAT_EQ_EPS_PT or _csmaller):
                    continue
            elif not (kb[1] < mb[1] - FLOAT_EQ_EPS_PT or _csmaller):
                continue
            if not is_closer and toks[m].group != toks[k].group:
                continue
            if (
                bar_claimed is not None
                and k in bar_claimed
                and bar_claimed.get(m) != bar_claimed[k]
            ):
                continue  # bar-claimed script stays for its fraction
                # side: only a co-claimed (same bar, same side) base binds
            # No script cycles: a candidate whose ownership chain
            # reaches back to this script is skipped (towers tile onto
            # the base, never loop and drop ink).
            _r = m
            _cyc = False
            while _r is not None:
                if _r == k:
                    _cyc = True
                    break
                try:
                    _r = toks[_r].bound_to
                except (IndexError, AttributeError, TypeError):
                    break
            if _cyc:
                continue
            if best_score is None or score > best_score:
                best, best_score = m, score
        return best

    def _fallback_base(k: int):
        # Nearest left same-group plain-alnum token, stopping at any
        # relation/operator/paren/marker boundary (mirrors the veto scan:
        # a script never reaches across one). Same line by construction.
        if bar_claimed is not None and k in bar_claimed:
            return None  # the fraction owns it; no fallback base
        for j in range(k - 1, -1, -1):
            t = toks[j]
            if t.marker:
                return None
            if t.group != toks[k].group:
                return None
            tx = (t.text or "").strip()
            if not tx:
                continue
            if t.role != "none":
                continue  # fellow fragments never own, keep scanning
            if not any(c.isalnum() for c in tx):
                return None  # boundary: operators/relations/parens
            # Proven mark alone never suffices here either: the claim
            # must rise above the base's top (sub: drop below its
            # bottom) or be strictly smaller — else flat literal ink.
            _kb, _jb = _box(toks[k]), _box(t)
            try:
                _ksz = float(toks[k].size or 0.0)
                _jsz = float(t.size or 0.0)
            except (TypeError, ValueError):
                _ksz = _jsz = 0.0
            _csmaller = _ksz > 0 and _jsz > 0 and _ksz + FLOAT_EQ_EPS_PT < _jsz
            if _cy(toks[k]) > _cy(t):
                if not (_kb[3] > _jb[3] + FLOAT_EQ_EPS_PT or _csmaller):
                    return None
            elif not (_kb[1] < _jb[1] - FLOAT_EQ_EPS_PT or _csmaller):
                return None
            return j
        return None

    for i, s in enumerate(toks):
        tx = (s.text or "").strip()
        if not tx or tx in ("(", ")"):
            continue
        if all(c in "*†‡" for c in tx):
            continue  # footnote mark (1.4): legend pointer, never
            # script ink — size-small but unbindable
        if s.marker:
            continue  # list chrome never rides as a script
        if not (s.role in ("sub", "super") or (s.size > 0 and _small(s))):
            continue
        if _in_standalone_fraction(toks, i, ref, bar_claimed):
            continue  # complete fraction with daylight: sibling ink,
            # never a script (mixed number / factor, not an exponent)
        m = _base_of(i)
        if m is None and s.role in ("sub", "super"):
            # Proven script, no geometric base: trust the Pass-0 proof.
            # A role-marked span measured its baseline shift off the row
            # dominant — geometry failing to re-derive a base means split
            # fragments ('a'+'ve'+'.'), not absent ink. Fall back to the
            # nearest left same-group plain-alnum token (same line by
            # construction); size-guessed ink keeps the strict gates.
            m = _fallback_base(i)
            if m is not None:
                s.order_bound = True
        if m is None:
            continue
        mh = max(_box(toks[m])[3] - _box(toks[m])[1], 0.1)
        if abs(_cy(s) - _cy(toks[m])) <= walk_center_strict(mh):
            continue  # same baseline: body ink, not a script
        s.bound_to = m
        bound.setdefault(m, []).append(i)
    # Path compression: a script bound to an already-bound script
    # re-roots to the ultimate base — but only onto the same side
    # (towers tile flat, legacy parity). A cross-side chain stays:
    # the intermediate may render the script itself (frac members
    # attach their own scripts), and re-rooting would orphan it to
    # the wrong owner. Cycles cannot occur (rejected at bind time),
    # so every walk terminates.
    for i, s in enumerate(toks):
        if s.bound_to is None:
            continue
        _r = s.bound_to
        while toks[_r].bound_to is not None:
            _r = toks[_r].bound_to
        if _r != s.bound_to:
            _mid = toks[s.bound_to]
            if (_cy(s) > _cy(toks[_r])) != (_cy(_mid) > _cy(toks[_r])):
                continue  # cross-side: keep the chain
            try:
                bound[s.bound_to].remove(i)
                if not bound[s.bound_to]:
                    del bound[s.bound_to]
            except (ValueError, KeyError):
                pass
            s.bound_to = _r
            bound.setdefault(_r, []).append(i)
    for v in bound.values():
        v.sort()
    return bound


def script_base_span(spans: list, k: int) -> int | None:
    """Index of the base span owning script span k, else None.

    Single home for the ink-first attachment rule, shared by every
    consumer (equation latex, run builder, text views): a script
    trails its base in x (a base starting at/after the script's
    right edge never owns it), same line by construction, adjacency
    binds outright (gap within script_gap_ceiling of the base size).
    Operators/relations/parens/markers between end the search, fellow
    script fragments are skipped (clusters tile onto one base), and
    float dust never decides (FLOAT_EQ_EPS_PT). Paren-group ownership
    ('(OH)2') stays with the equation paths, which hold group maps.
    """
    try:
        s = spans[k]
    except (IndexError, TypeError):
        return None
    if getattr(s, "script_role", "none") not in ("sub", "super"):
        return None
    try:
        sb = (float(s.bbox[0]), float(s.bbox[1]), float(s.bbox[2]), float(s.bbox[3]))
    except (TypeError, IndexError, AttributeError):
        return None
    for j in range(k - 1, -1, -1):
        t = spans[j]
        tx = str(getattr(t, "text", "") or "")
        if not tx.strip():
            continue
        if bool(getattr(t, "marker", False)):
            return None
        if getattr(t, "script_role", "none") == "arrow":
            continue
        try:
            tb = (float(t.bbox[0]), float(t.bbox[1]), float(t.bbox[2]), float(t.bbox[3]))
        except (TypeError, IndexError, AttributeError):
            return None
        if tb[0] + FLOAT_EQ_EPS_PT >= sb[2]:
            continue
        if getattr(t, "script_role", "none") in ("sub", "super"):
            # Fellow script run: chain adjacently instead of skipping.
            # Run mates tile onto one base (s,-,1 -> s^{-1}); the gap
            # gate is the same ceiling, measured mate to mate. Emit
            # chains the fused run onto the shared base. Skipping
            # stranded run tails as literals (the -1 of s^{-1} never
            # fusing) while the head fuses.
            try:
                _fsize = max(float(getattr(t, "size", 0) or 0.0), 1.0)
                _fgap = sb[0] - tb[2]
            except (TypeError, ValueError):
                continue
            if _fgap < -FLOAT_EQ_EPS_PT or _fgap > script_gap_ceiling(_fsize):
                continue
            return j
        if not any(c.isalnum() for c in tx):
            return None
        if tx.strip() in REL_OPS or tx.strip() in ("/", ",", ";", ":", "(", ")"):
            return None
        # Padded phrases never own scripts (generic, not content: a base
        # is a token, never words with surrounding space). Stop here —
        # never look past text for a base. Single-token bases ('10',
        # 'He', 'sin') still bind; fellow-script chaining above is
        # untouched.
        if len(tx.split()) > 1 or (tx != tx.strip() and any(c.isalnum() for c in tx)):
            return None
        try:
            gap = sb[0] - tb[2]
            size = max(float(getattr(t, "size", 0) or 0.0), 1.0)
        except (TypeError, ValueError):
            return None
        if gap < -FLOAT_EQ_EPS_PT or gap > script_gap_ceiling(size):
            return None
        return j
    return None


def _expand_openers(idxs: list[int], groups: dict) -> list[int]:
    """Expand group openers to their full member ranges (for done-marking).

    Plain tokens pass through; an opener stands for its whole group so
    members never render twice or leak out unclaimed.
    """
    out: list[int] = []
    for k in idxs:
        if k in groups:
            out.extend(range(k, groups[k] + 1))
        else:
            out.append(k)
    return out


def _absorb_side_run(
    toks: list[MathToken], ids: list[int], i: int, j: int, ref_h: float, groups: dict
) -> list[int]:
    """Contiguous same-side run around a stacked-frac numerator.

    A stacked unit's numerator is a run ('T', '·', 'm' of T·m/A), not
    one glyph: absorb the tight same-band neighbors of the pair token
    into the side so the fraction assembles whole. Joins same-side
    alphanumeric or '·' unit ink at the pair's own scale (oversize
    ink juxtaposes, never absorbs), same grid row band, same paren group, x-touching the run
    (fused-span splits leave hairline gaps, so the run is the
    touch-connected cluster: passes repeat to fixpoint), stopping at
    blanks, relations, operators, parens, slashes, the denominator
    mate, and full-size ink (juxtaposed values stay out). A '·' with
    the extract-time marker flag still joins: list chrome never sits
    x-touching mid-run, so adjacency overrules bullet suspicion. Bound
    tokens ride along (the caller scrubs them from their base, same
    as frac members). Returns the run token-ordered.
    """
    ref = max(ref_h, 0.1)
    ib = _box(toks[i])
    ir = int(getattr(toks[i], "grid_row", -1) or -1)
    run = [i]
    for _ in range(len(ids)):
        grew = False
        for direction in (-1, 1):
            xs = [_box(toks[k]) for k in run]
            edge = min(b[0] for b in xs) if direction < 0 else max(b[2] for b in xs)
            pool = sorted(
                (
                    k
                    for k in ids
                    if k != i and k != j and k not in run and (k < i if direction < 0 else k > i)
                ),
                reverse=(direction < 0),
            )
            for k in pool:
                t = toks[k]
                tx = (t.text or "").strip()
                if not tx:
                    break  # blanks end the run: tight units only
                if t.marker and tx != "·":
                    break  # list chrome never joins a side
                if tx in REL_OPS or tx in ("/", ",", ";", ":", "(", ")"):
                    break
                if not (any(c.isalnum() for c in tx) or tx == "·"):
                    break
                if t.role == "sub":
                    break  # below-side ink belongs to the other half
                try:
                    _ksz = float(t.size or 0.0)
                except (TypeError, ValueError):
                    _ksz = 0.0
                # Pair-scale ceiling, not page-median scale: a unit-only
                # line calibrates small, and the pair's own ink must
                # still qualify; oversize ink juxtaposes, never absorbs.
                _cap = (
                    max(ib[3] - ib[1], _box(toks[j])[3] - _box(toks[j])[1], 0.1) + FLOAT_EQ_EPS_PT
                )
                if not (0 < _ksz <= _cap):
                    break
                if t.group != toks[i].group:
                    break  # never cross a locked paren group
                kr = int(getattr(t, "grid_row", -1) or -1)
                if ir >= 0 and kr >= 0 and abs(kr - ir) > 1:
                    break  # different row band: not this side
                kb = _box(t)
                if min(ib[3], kb[3]) - max(ib[1], kb[1]) <= 0:
                    break  # no vertical touch: stacked strangers stay out
                gap = edge - kb[2] if direction < 0 else kb[0] - edge
                if gap > token_align_tol(ref):
                    break  # daylight ends the run
                run.append(k)
                grew = True
                edge = kb[0] if direction < 0 else kb[2]
        if not grew:
            break
    return sorted(run)


def _walk_side(
    toks: list[MathToken],
    idxs: list[int],
    slash: int,
    ref_h: float,
    left: bool,
    groups: dict | None = None,
) -> list[int]:
    """Collect one slash side: positional run, legacy-faithful.

    Stops at relations, slash-adjacent punctuation, markers, bound
    scripts (they ride their base); blanks end the leftward run.
    Membership is grid-positional, never size: a side belongs when it
    shares the slash's grid row band (|row diff| <= 1, stacked halves
    allowed), so tiny ink (degree signs, stacked unit halves) binds by
    row and column instead of point size. Unknown cells (-1, synthetic
    lines and hand-built tokens) stay permissive. Locked groups absorb
    whole walking into them (a group right after '/' is that side's
    operand); stray parens end the run. A +/- joins only in unary
    position (line start, or after a relation, opener, or another
    operator) — a binary operator ends the run without joining.
    Daylight wider than the slash itself ends the run.
    """
    groups = groups or {}
    close_of = {o: c for o, c in groups.items()}
    open_of = {c: o for o, c in groups.items()}
    edge = _box(toks[slash])[0] if left else _box(toks[slash])[2]
    _sb = _box(toks[slash])
    _ssize = max(_sb[2] - _sb[0], _sb[3] - _sb[1], 0.1)
    order = sorted(idxs, reverse=left)
    run: list[int] = []
    skip: set[int] = set()  # absorbed group interiors never list twice
    for k in order:
        if k in skip:
            continue
        if left and k >= slash:
            continue
        if not left and k <= slash:
            continue
        t = toks[k]
        if t.marker:
            break
        if t.bound_to is not None:
            continue  # rides its base, never a slash half
        _srow = int(getattr(toks[slash], "grid_row", -1) or -1)
        _trow = int(getattr(t, "grid_row", -1) or -1)
        if _srow >= 0 and _trow >= 0 and abs(_srow - _trow) > 1:
            break  # different row band: not this slash's side
        tx = (t.text or "").strip()
        if not tx:
            if left:
                break  # blanks end the leftward run
            continue  # rightward blanks ride along (parsed out later)
        if tx in _WALK_STOP:
            break
        if tx == ")" and k in open_of:
            if left:
                # Walking left into a locked group: absorb it whole.
                op = open_of[k]
                run.append(op)
                skip.update(range(op, k + 1))
                edge = _box(toks[op])[0]
                continue
            break  # stray closer to the right ends the run
        if tx == "(" and k in close_of:
            if not left:
                # A parenthesized factor right after '/' is that side's
                # operand; the walk continues past the group.
                cl = close_of[k]
                run.append(k)
                skip.update(range(k + 1, cl + 1))
                edge = _box(toks[cl])[2]
                continue
            break  # stray opener to the left ends the run
        if tx in ("(", ")"):
            break
        _tb = _box(t)
        _gap = edge - _tb[2] if left else _tb[0] - edge
        if _gap > _ssize:
            break  # daylight wider than the slash itself ends the run
        if tx in ("+", "-", "−"):
            if not left:
                break  # denominators never take a sign; the run ends
            # Unary only: preceded by line start, a relation, an
            # opener, or another operator. A binary operator ends the
            # run without joining it.
            _p = k - 1
            while _p >= 0 and not (toks[_p].text or "").strip():
                _p -= 1
            _ptx = (toks[_p].text or "").strip() if _p >= 0 else ""
            if _p < 0 or _ptx in _WALK_REL | {"(", "+", "-", "−"}:
                run.append(k)
            break
        run.append(k)
        edge = _tb[0] if left else _tb[2]
    if left:
        run.reverse()
    return run


# ---------------------------------------------------------------------------
# Precedence-climb parser: relations -> additive -> multiplicative/fracs.
# Every split respects locked paren groups; every level recurses, so
# nesting (frac in sup, slash in parens in frac) falls out naturally.
# ---------------------------------------------------------------------------


def _defers_to_bar(toks, ids, i, j, bars, ref_h, groups, done, units) -> bool:
    """True when a stacked super/sub pair sits on a drawn vinculum
    whose bar branch would assemble stranded same-side ink.

    The pair branch absorbs only the numerator side and renders the
    denominator as one atom, so a compound denominator (mol·K under
    J) strands its continuation (·K ejected). The bar branch parses
    both halves fully, so the pair declines and lets it assemble.
    Bar-less stacks keep the pair path; atomic denominators are
    unaffected. Single-vinculum lines only: with several stacks the
    bar branch cross-attributes (electrostatic row scatters), so the
    pair path keeps those. Reuses the bar-side and touch gates — no
    new thresholds.
    """
    try:
        if len(list(bars or ())) != 1:
            return False
    except TypeError:
        return False
    try:
        _icy, _jcy = _cy(toks[i]), _cy(toks[j])
        _ib, _jb = _box(toks[i]), _box(toks[j])
    except (TypeError, ValueError, IndexError):
        return False
    try:
        _live = [k for k in ids if k not in done and k not in units]
    except TypeError:
        return False
    for _bx0, _by, _bx1, _bth in sorted(bars or (), key=lambda r: (r[1], r[0])):
        try:
            _bw = float(_bx1) - float(_bx0)
            _byf = float(_by)
        except (TypeError, ValueError):
            continue
        if not (_bw > 0):
            continue
        if not (min(_icy, _jcy) < _byf < max(_icy, _jcy)):
            continue
        if min(_ib[2], _bx1) - max(_ib[0], _bx0) <= 0:
            continue
        if min(_jb[2], _bx1) - max(_jb[0], _bx0) <= 0:
            continue
        _above = [k for k in _live if _bar_above(toks, k, _bx0, _byf, _bx1, _bw, groups, True)]
        _below = [k for k in _live if _bar_below(toks, k, _bx0, _byf, _bx1, _bw, groups, True)]
        if not (_above and _below):
            continue
        if not ((i in _above and j in _below) or (i in _below and j in _above)):
            continue
        _jbelow = _jcy > _byf
        try:
            _tol = token_align_tol(max(ref_h, 0.1))
        except Exception:  # noqa: BLE001 — unknown scale: no decline
            return False
        for k in _live:
            if k in (i, j):
                continue
            t = toks[k]
            tx = (t.text or "").strip()
            if not tx:
                continue
            if t.marker and tx != "·":
                continue
            if tx in REL_OPS or tx in ("/", ",", ";", ":", "(", ")"):
                continue
            if not (any(c.isalnum() for c in tx) or tx == "·"):
                continue
            if t.group != toks[j].group:
                continue
            try:
                _kb = _box(t)
                _kcy = _cy(t)
            except (TypeError, ValueError, IndexError):
                continue
            if (_kcy > _byf) != _jbelow:
                continue
            if min(_jb[3], _kb[3]) - max(_jb[1], _kb[1]) <= 0:
                continue
            _gap = _kb[0] - _jb[2] if _kb[0] >= _jb[0] else _jb[0] - _kb[2]
            if _gap > _tol:
                continue
            return True
    return False


def _is_relation(t: MathToken) -> bool:
    return (t.text or "").strip() in REL_OPS


def _is_addop(t: MathToken) -> bool:
    tx = (t.text or "").strip()
    return tx in ADD_OPS or tx in _MINUS


def _is_mulop(t: MathToken) -> bool:
    return (t.text or "").strip() in MUL_OPS


def _is_blank(t: MathToken) -> bool:
    return not (t.text or "").strip()


def _twin_dedupe(toks: list[MathToken]) -> list[MathToken]:
    """Drop exact-duplicate ink: same text, same box, twice extracted.

    Only bit-identical twins merge ('/' + '2' sharing one box, a struck
    glyph doubled by overlapping blocks). Same text at different boxes
    ('5/5', twin 'v's side by side, cancel pairs) is real ink and stays.
    """
    seen: dict = {}
    out: list[MathToken] = []
    for t in toks:
        key = ((t.text or "").strip(), tuple(round(v, TWIN_ROUND_NDIGITS) for v in _box(t)))
        if key in seen and key[0] != "":
            continue
        seen[key] = True
        out.append(t)
    return out


def _is_half(t: MathToken) -> bool:
    """A fraction half is body ink, never an operator or punctuation.

    Sizes coincide across roles (a unit 'm/s' sets m, / and s all
    small), so size can never decide this — the glyph class does:
    relations, operators and punctuation may anchor a fraction but never
    serve as its numerator or denominator. Mirrors the legacy guard.
    """
    tx = (t.text or "").strip()
    return (
        bool(tx) and tx not in REL_OPS and tx not in ("/", ",", ";", ":") and tx not in ("(", ")")
    )


def _pair_base_owner(toks: list[MathToken], i: int, j: int, ref_h: float) -> bool:
    """True when a full-size alnum token owns the pair as its scripts.

    Scanning left from the pair over blanks: markers end the search
    (never owners), marked scripts are skipped (never owners), a
    non-alnum is a boundary (no owner), and group outsiders never own.
    An owner ends at the pair's start (hairline daylight at most),
    vertically overlaps the pair band, and stands full-size next to the
    pair's glyphs — the v in v_f^2, never the 5 in '5 m/s' beside it.
    Full-size is judged off the row median, never the pair: a stacked
    super+sub pair stands taller than its own base letter, and the
    base must not fail for that. All daylight in units of the pair's
    own height, never points.
    """
    lo = min(i, j)
    a, b = toks[i], toks[j]
    ab, bb = _box(a), _box(b)
    px0 = min(ab[0], bb[0])
    py0 = min(ab[1], bb[1])
    py1 = max(ab[3], bb[3])
    gh = max(ab[3] - ab[1], bb[3] - bb[1], 0.1)
    for k in range(lo - 1, -1, -1):
        t = toks[k]
        tx = (t.text or "").strip()
        if not tx:
            continue
        if t.marker:
            return False
        if t.role != "none":
            continue  # scripts never own scripts
        if not any(c.isalnum() for c in (t.text or "")):
            return False  # operator/relation/paren boundary
        if t.group != toks[lo].group:
            return False  # owner lives in the pair's own group
        tb = _box(t)
        if tb[2] < px0 - math_ghost_left(gh):
            return False  # daylight: not attached
        if tb[0] > px0:
            continue
        if min(py1, tb[3]) - max(py0, tb[1]) <= math_ghost_vovl(gh):
            continue  # no vertical relation
        try:
            _msz = float(t.size or 0.0)
        except (TypeError, ValueError):
            _msz = 0.0
        if not (_msz > small_size(max(ref_h, 0.1))):
            continue  # need a full-size base: small ink never owns
        return True
    return False


def _bound_root_letter(toks: list[MathToken], i: int, j: int) -> bool:
    """True when a bound half's ownership chain holds a letter.

    Scripts bound through letters ride a symbol (v_0^2, prescript
    nuclides); scripts bound to a bare number ride a value whose
    stacked unit still assembles (3.5 m/s). Any alpha in either
    half's chain counts — chains are forests (cycles rejected at
    bind time), so every walk terminates.
    """
    for k in (i, j):
        seen: set[int] = set()
        r = toks[k].bound_to
        while r is not None and r not in seen:
            seen.add(r)
            try:
                t = toks[r]
            except (IndexError, TypeError, AttributeError):
                break
            if any(ch.isalpha() for ch in (t.text or "")):
                return True
            try:
                r = t.bound_to
            except AttributeError:
                break
    return False


def _ledger_slashes(toks: list[MathToken], members: list[int]) -> list[int]:
    """Fold same-box '/' mates of claimed frac members (box ledger).

    A vinculum arrives twice: once as the fraction's own anchor (bar or
    slash walk), once as '/' ink sharing a member's exact box. Those
    same-box slashes are that same ink — consume them so they never
    emit as stray operators. Exact boxes only (inline slashes sit
    between operands on their own box); grouped ink stays governed by
    group logic.
    """
    seen = set(members)
    out = list(members)
    boxes: dict[int, tuple] = {}
    for k, t in enumerate(toks):
        try:
            boxes[k] = tuple(float(v) for v in _box(t))
        except (TypeError, ValueError):
            continue
    for m in members:
        bm = boxes.get(m)
        if bm is None:
            continue
        for k, t in enumerate(toks):
            if k in seen:
                continue
            if (t.text or "").strip() != "/":
                continue
            if t.group is not None:
                continue
            if boxes.get(k) == bm:
                seen.add(k)
                out.append(k)
    return out


def _stacked_blocked(toks: list[MathToken], i: int, j: int, ref: float) -> bool:
    """True when full-size ink sits between the pair: script geometry.

    A full-size span whose center falls vertically between the pair's
    centers at the pair's x owns both (the v in v²-over-v_o) — a
    fraction never forms through its base letter.
    """
    a, b = toks[i], toks[j]
    mid_lo, mid_hi = sorted([_cy(a), _cy(b)])
    for m, t in enumerate(toks):
        if m in (i, j) or not (t.text or "").strip():
            continue
        if t.size > 0 and t.size <= small_size(max(ref, 0.1)):
            continue  # only full-size ink blocks
        if not (_cy(t) > mid_lo and _cy(t) < mid_hi):
            continue
        if _x_overlap(t, a) <= subscript_pair_xoverlap(ref) or _x_overlap(
            t, b
        ) <= subscript_pair_xoverlap(ref):
            continue
        return True
    return False


def _stacked_pair(toks: list[MathToken], i: int, j: int, ref_h: float) -> bool:
    """Two marked super/sub tokens stacked as one fraction (proven role
    geometry, re-checked for same-x and vertical touch here). A pair
    owned by a base letter (v_f^2) is a script cluster, not a fraction.
    List markers never form halves."""
    a, b = toks[i], toks[j]
    if a.marker or b.marker:
        return False
    if _box(b)[1] < _box(a)[1]:
        return False
    narrow = min(_box(a)[2] - _box(a)[0], _box(b)[2] - _box(b)[0])
    if narrow <= 0:
        return False
    if min(_box(a)[2], _box(b)[2]) - max(_box(a)[0], _box(b)[0]) < stack_xoverlap(narrow):
        return False
    tall = max(_box(a)[3] - _box(a)[1], _box(b)[3] - _box(b)[1], 0.1)
    gap = _box(b)[1] - _box(a)[3]
    if not (stack_pair_gap_min(tall) <= gap <= stack_pair_gap_max(tall)):
        return False
    # The base owner veto only (no between-span block): mirrors the
    # legacy marked pass, where role proof plus touch decides and an
    # adjacent base letter claims the pair as its script cluster.
    return not _pair_base_owner(toks, i, j, ref_h)


def _stacked_unmarked(toks: list[MathToken], i: int, j: int, ref: float) -> bool:
    """Two small halves stacked as one fraction (size-read geometry).

    Pure shape: glyph-class halves (operators never serve), tight
    vertical touch, center-x alignment, no vertical overlap. Callers add
    the legacy ownership guards: the role-none pass applies the
    base-owner veto, the any-role pass applies the between-span block.
    List markers never form halves.
    """
    a, b = toks[i], toks[j]
    if a.marker or b.marker:
        return False
    if not _is_half(a) or not _is_half(b):
        return False
    if _box(b)[1] < _box(a)[1] - walk_center_strict(max(_box(a)[3] - _box(a)[1], 0.1)):
        return False  # denominator hangs below its numerator
    narrow = min(_box(a)[2] - _box(a)[0], _box(b)[2] - _box(b)[0])
    if narrow <= 0:
        return False
    if min(_box(a)[2], _box(b)[2]) - max(_box(a)[0], _box(b)[0]) < stack_xoverlap(narrow):
        return False
    tall = max(_box(a)[3] - _box(a)[1], _box(b)[3] - _box(b)[1], 0.1)
    gap = _box(b)[1] - _box(a)[3]
    if gap > stack_half_gap(tall):
        return False
    _short = min(max(_box(a)[3] - _box(a)[1], 0.1), max(_box(b)[3] - _box(b)[1], 0.1))
    if min(_box(a)[3], _box(b)[3]) - max(_box(a)[1], _box(b)[1]) > stack_vovl(_short):
        return False  # stacked ink overlaps: script geometry, not a frac
    _ca = (_box(a)[0] + _box(a)[2]) / 2.0
    _cb = (_box(b)[0] + _box(b)[2]) / 2.0
    return abs(_ca - _cb) <= stack_xoverlap(narrow)


def _cluster_joins(toks, a, b, base_t, th, ref_h) -> bool:
    """True when bound script b continues a's script cluster on base_t.

    Same side of the base, tight daylight (a base height at most), same
    group, and nothing but script-small ink or blanks between — a
    full-size glyph or marker ends the run. Mirrors the legacy cluster
    extension; all relative to ink heights.
    """
    ta, tb = toks[a], toks[b]
    tbc, tcc = _cy(tb), _cy(base_t)
    if _cy(ta) > tcc:
        if not tbc > tcc + walk_center_strict(th):
            return False
    else:
        if not tbc < tcc - walk_center_strict(th):
            return False
    if _box(tb)[0] - _box(ta)[2] > script_cluster_gap(th):
        return False
    for m in range(a + 1, b):
        u = toks[m]
        if not (u.text or "").strip():
            continue  # blanks ride along
        if u.marker:
            return False
        if not (
            u.role in ("sub", "super") or (u.size > 0 and u.size <= small_size(max(ref_h, 0.1)))
        ):
            return False  # full-size ink ends the run
        if u.group != base_t.group:
            return False
    return True


def _group_span(toks, opener, close_of):
    """(bbox, member idxs) for a locked group, or (None, []) if open."""
    cl = close_of.get(opener)
    if cl is None:
        return None, []
    xs = [_box(toks[m]) for m in range(opener, cl + 1)]
    return (
        (
            min(b[0] for b in xs),
            min(b[1] for b in xs),
            max(b[2] for b in xs),
            max(b[3] for b in xs),
        ),
        list(range(opener, cl + 1)),
    )


def _bar_above(toks, k, bx0, by_, bx1, bw, groups=None, allow_script=False) -> bool:
    """Above-bar membership, group-aware with padded-box tolerance."""
    return _bar_side_grp(toks, k, bx0, by_, bx1, bw, True, groups or {}, allow_script)


def _bar_below(toks, k, bx0, by_, bx1, bw, groups=None, allow_script=False) -> bool:
    """Below-bar membership, group-aware with padded-box tolerance."""
    return _bar_side_grp(toks, k, bx0, by_, bx1, bw, False, groups or {}, allow_script)


def _bar_script_base(toks, k, bx0, bx1, bw, ref_h) -> int:
    """Full-size band-mate a bar-side script binds to, or -1.

    The token must sit visibly dropped (sub: top edge half its own
    height below the base top) or raised (bottom edge above the base
    bottom) beside the base — the human-eye reading of a script, robust
    to padded boxes whose centers coincide. A superscript must also
    rise above its base's top (subscript: drop below its bottom);
    without that, strictly smaller size corroborates, else
    same-baseline body ink would read as a script. The mate must reach
    this same bar, tying both to one fraction side. Mirrors the legacy
    bar-side bond; all relative to ink heights, never points.
    """
    tk = toks[k]
    if tk.marker:
        return -1
    try:
        kx0, ky0, kx1, ky1 = (float(v) for v in _box(tk))
    except (TypeError, ValueError):
        return -1
    kh = max(ky1 - ky0, 0.1)
    for m, tm in enumerate(toks):
        if m == k or not (tm.text or "").strip():
            continue
        if tm.marker:
            continue
        if tm.size > 0 and tm.size <= small_size(max(ref_h, 0.1)):
            continue  # need a full-size base
        mtx = (tm.text or "").strip()
        if not any(c.isalnum() for c in mtx):
            continue  # operators never own scripts
        try:
            mx0, my0, mx1, my1 = (float(v) for v in _box(tm))
        except (TypeError, ValueError):
            continue
        if min(ky1, my1) - max(ky0, my0) <= 0:
            continue  # band-mates share the band
        if min(kx1, mx1) - max(kx0, mx0) <= -script_xoverlap_tol(min(kh, max(my1 - my0, 0.1))):
            continue  # x-touch or overlap (gap under half ink height)
        sub = ky0 >= my0 + script_displace_tol(kh)
        sup = ky1 <= my1 - script_displace_tol(kh)
        if sub or sup:
            _raised = ky0 < my0 - FLOAT_EQ_EPS_PT
            _lowered = ky1 > my1 + FLOAT_EQ_EPS_PT
            try:
                _ks = float(tk.size or 0.0)
                _ms = float(tm.size or 0.0)
            except (TypeError, ValueError):
                _ks, _ms = 0.0, 0.0
            _smaller = _ks > 0 and _ms > 0 and _ks + FLOAT_EQ_EPS_PT < _ms
            if sub and not (_lowered or _smaller):
                sub = False
            if sup and not (_raised or _smaller):
                sup = False
        if not (sub or sup):
            continue  # same baseline, uncorroborated: body ink
        if min(mx1, bx1) - max(mx0, bx0) < script_xoverlap_tol(
            min(max(mx1 - mx0, 0.1), max(bw, 0.1))
        ):
            continue  # mate must reach this same bar
        return m
    return -1


def _bar_side_grp(
    toks, k, bx0, by_, bx1, bw, above: bool, groups: dict, allow_script: bool = False
) -> bool:
    """One token's bar membership honoring locked groups and padding.

    A group member never joins piecemeal — only its opener can, judged
    on the whole group's box. Span boxes may carry line padding, so
    the y-test accepts tight bands plus padded boxes whose top/center
    (above) or bottom/center (below) sit on the bar's side. Marked
    scripts join only with allow_script: a verified bar's own evidence
    (tight ink both sides, x-scoped) substitutes for body-ink evidence,
    so a numerator script ('m' over a vinculum) is a half, never lost.
    Bar-claimed spans stay put for attach (see parse_equation).
    """
    t = toks[k]
    if t.marker:
        return False
    if t.bound_to is not None:
        return False  # rides its base inside the side, never a half itself
    tx = (t.text or "").strip()
    if not tx or tx in REL_OPS or tx in ("/", ",", ";", ":"):
        return False
    if t.role in ("sub", "super") and not allow_script:
        return False
    if tx.startswith("√"):
        return False
    close_of = dict(groups)
    if t.group is not None:
        # Only the opener represents the group; members ride along.
        ops = [o for o, c in close_of.items() if o <= k <= c and t.group == toks[o].group]
        if not ops or k != min(ops):
            return False
        gb, _ = _group_span(toks, k, close_of)
        if gb is None:
            return False
        _w, th, tc = gb[2] - gb[0], max(gb[3] - gb[1], 0.1), (gb[1] + gb[3]) / 2.0
        tb = gb
    else:
        if tx in ("(", ")"):
            return False  # unmatched parens stay literal, never join
        tb = _box(t)
        _w, th, tc = max(tb[2] - tb[0], 0.1), max(tb[3] - tb[1], 0.1), (tb[1] + tb[3]) / 2.0
    if min(tb[2], bx1) - max(tb[0], bx0) < script_xoverlap_tol(min(max(tb[2] - tb[0], 0.1), bw)):
        return False
    if above:
        return bool(
            (tb[3] <= by_ + token_align_tol(th) and 0 <= by_ - tb[3] <= bar_side_gap(th))
            or (tb[1] < by_ and tc < by_ and by_ - tc <= bar_center_gap(th))
        )
    return bool(
        (tb[1] >= by_ - token_align_tol(th) and 0 <= tb[1] - by_ <= bar_side_gap(th))
        or (tb[3] > by_ and tc > by_ and tc - by_ <= bar_center_gap(th))
    )


def _split_binary(
    toks: list[MathToken], idxs: list[int], is_op, groups: dict | None = None
) -> tuple[list[list[int]], list[tuple[str, int]]]:
    """Split a run on top-level operators that are binary (operand left).

    A leading operator belongs to the first term as its sign. Only
    depth-0 operators split, where depth counts locked paren groups —
    so '(a+b)' never splits inside. Unmatched parens are literal ink
    and do not affect depth. Delims return with their token index so an
    operator stranded with an empty side (e.g. '-' before a relation)
    can still render as literal ink instead of being dropped.
    """
    parts: list[list[int]] = [[]]
    ops: list[tuple[str, int]] = []
    depth = 0
    _open: set[int] = set((groups or {}).keys())
    _close: set[int] = set((groups or {}).values())
    seen_operand = False
    for k in idxs:
        if toks[k].bound_to is not None:
            # Scripts render with their base: ride the current part for
            # fraction extraction, but never split it or mark operand.
            parts[-1].append(k)
            continue
        tx = (toks[k].text or "").strip()
        if k in _open:
            depth += 1
        if k in _close:
            depth = max(0, depth - 1)
        if is_op(toks[k]) and depth == 0 and seen_operand:
            parts.append([])
            # Normalize minus variants to one ASCII sign: the recorded
            # op decides the rendered term sign ('−' must not read '+').
            ops.append(("-" if tx in _MINUS else tx, k))
            seen_operand = False
            continue
        if tx and (tx not in ("(", ")") or depth > 0):
            seen_operand = True
        parts[-1].append(k)
    return parts, ops


def _between_division(toks: list[MathToken], lo: int, hi: int) -> str:
    """Classify ink strictly between two stacked halves.

    "slash" when explicit division ink sits between them (slash role
    or a division mark — never one hard-coded literal), "other" for
    any other substantive ink, "bare" for blanks/markers only. Lets
    the shape-frac path tell operator-governed stacks (m/s) apart
    from bare positional stacks (p52's stacked 0s).
    """
    seen_other = False
    for _q in range(lo + 1, hi):
        _tq = toks[_q]
        _tx = (_tq.text or "").strip()
        if not _tx or _tq.marker:
            continue
        if getattr(_tq, "role_kind", "") == "slash" or _tx in _DIVISION_MARKS:
            return "slash"
        seen_other = True
    return "other" if seen_other else "bare"


def _parse_bounded_operator_literal(toks: list[MathToken]) -> MathNode | None:
    """Parse one operator glyph with an explicit body and script bounds."""
    live = [token for token in toks if (token.text or "").strip() and not token.marker]
    if not live:
        return None
    operators = {"∫": "integral", "∑": "sum", "∏": "prod", "lim": "limit"}
    operator_index = next(
        (index for index, token in enumerate(live) if token.text.strip() in operators),
        None,
    )
    if operator_index is None:
        return None
    operator = live[operator_index].text.strip()
    lower_tokens = [
        token for token in live[operator_index + 1 :] if token.role in {"sub", "lower"}
    ]
    upper_tokens = [
        token for token in live[operator_index + 1 :] if token.role in {"super", "upper"}
    ]
    bound_tokens = set(id(token) for token in (*lower_tokens, *upper_tokens))
    body_tokens = [token for token in live[operator_index + 1 :] if id(token) not in bound_tokens]
    body = parse_equation(body_tokens) if body_tokens else None
    if body is None:
        return None
    lower = parse_equation(lower_tokens) if lower_tokens else None
    upper = parse_equation(upper_tokens) if upper_tokens else None
    if operators[operator] == "limit" and upper is not None:
        return None
    if lower_tokens and lower is None or upper_tokens and upper is None:
        return None
    return MathNode(
        kind=operators[operator],
        body=body,
        lower=lower,
        upper=upper,
        owned_token_indexes=(_source_token_index(live[operator_index], operator_index),),
    )


def _parse_multiline_rows(toks: list[MathToken]) -> MathNode | None:
    """Assemble observed grid rows into aligned relation pairs."""
    live = [token for token in toks if (token.text or "").strip() and not token.marker]
    row_ids = sorted({token.grid_row for token in live if token.grid_row >= 0})
    if len(row_ids) < 2:
        return None
    pairs: list[tuple[MathNode, MathNode]] = []
    operators: list[str] = []
    for row_id in row_ids:
        row_tokens = [token for token in live if token.grid_row == row_id]
        equation = parse_equation(row_tokens)
        if equation is None or equation.kind != "rel" or len(equation.kids) != 2:
            return None
        pairs.append((equation.kids[0], equation.kids[1]))
        operators.append(equation.text)
    relation_indexes = tuple(
        _source_token_index(token, index)
        for index, token in enumerate(live)
        if (token.text or "").strip() in REL_OPS
    )
    return MathNode(
        kind="multiline",
        pairs=tuple(pairs),
        alignment_operators=tuple(operators),
        owned_token_indexes=relation_indexes,
    )


def _parse_matrix_literal(toks: list[MathToken]) -> MathNode | None:
    """Parse explicit bracket/comma/semicolon matrix syntax."""
    live = [token for token in toks if (token.text or "").strip() and not token.marker]
    if len(live) < 5 or live[0].text.strip() != "[" or live[-1].text.strip() != "]":
        return None
    rows: list[list[list[MathToken]]] = [[]]
    depth = 0
    for token in live[1:-1]:
        text = (token.text or "").strip()
        if text in "([{":
            depth += 1
        elif text in ")]}" and depth:
            depth -= 1
        if depth == 0 and text == ";":
            rows.append([])
            continue
        if depth == 0 and text == ",":
            rows[-1].append([])
            continue
        if not rows[-1]:
            rows[-1].append([])
        rows[-1][-1].append(token)
    if any(not row or any(not cell for cell in row) for row in rows):
        return None
    width = len(rows[0])
    if width == 0 or any(len(row) != width for row in rows):
        return None
    parsed_rows: list[tuple[MathNode, ...]] = []
    for row in rows:
        parsed: list[MathNode] = []
        for cell_tokens in row:
            cell = parse_equation(cell_tokens)
            if cell is None:
                return None
            parsed.append(cell)
        parsed_rows.append(tuple(parsed))
    structural_indexes = tuple(
        _source_token_index(token, index)
        for index, token in enumerate(live)
        if (token.text or "").strip() in {"[", "]", ",", ";"}
    )
    return MathNode(
        kind="matrix",
        matrix_rows=tuple(parsed_rows),
        owned_token_indexes=structural_indexes,
    )


def _parse_cases_literal(toks: list[MathToken]) -> MathNode | None:
    """Parse explicit ``{condition:expression;...}`` cases syntax."""
    live = [token for token in toks if (token.text or "").strip() and not token.marker]
    if len(live) < 5 or live[0].text.strip() != "{" or live[-1].text.strip() != "}":
        return None
    rows: list[list[MathToken]] = [[]]
    depth = 0
    for token in live[1:-1]:
        text = token.text.strip()
        if text in "([{":
            depth += 1
        elif text in ")]}" and depth:
            depth -= 1
        if depth == 0 and text == ";":
            rows.append([])
            continue
        rows[-1].append(token)
    pairs: list[tuple[MathNode, MathNode]] = []
    for row in rows:
        separators = [index for index, token in enumerate(row) if token.text.strip() == ":"]
        if len(separators) != 1:
            return None
        split = separators[0]
        left = parse_equation(row[:split])
        right = parse_equation(row[split + 1 :])
        if left is None or right is None:
            return None
        pairs.append((left, right))
    structural_indexes = tuple(
        _source_token_index(token, index)
        for index, token in enumerate(live)
        if (token.text or "").strip() in {"{", "}", ":", ";"}
    )
    return (
        MathNode(kind="cases", pairs=tuple(pairs), token_indexes=structural_indexes)
        if pairs else None
    )


def _parse_system_literal(toks: list[MathToken]) -> MathNode | None:
    """Parse brace-delimited rows of explicit equations as a system."""
    live = [token for token in toks if (token.text or "").strip() and not token.marker]
    if len(live) < 5:
        return None
    opening = live[0].text.strip()
    closing = live[-1].text.strip()
    if (opening, closing) not in (("{", "}"), ("⎧", "⎩")):
        return None
    rows: list[list[MathToken]] = [[]]
    for token in live[1:-1]:
        if token.text.strip() == ";":
            rows.append([])
        else:
            rows[-1].append(token)
    pairs: list[tuple[MathNode, MathNode]] = []
    operators: list[str] = []
    for row in rows:
        equation = parse_equation(row)
        if equation is None or equation.kind != "rel" or len(equation.kids) != 2:
            return None
        pairs.append((equation.kids[0], equation.kids[1]))
        operators.append(equation.text)
    return (
        MathNode(
            kind="system",
            pairs=tuple(pairs),
            alignment_operators=tuple(operators),
            owned_token_indexes=tuple(
                _source_token_index(token, index)
                for index, token in enumerate(live)
                if (token.text or "").strip() in {"{", "}", "⎧", "⎩", ";", *REL_OPS}
            ),
        )
        if pairs
        else None
    )


def parse_equation(toks: list[MathToken], bars=()) -> MathNode | None:
    """Assemble tokens into a precedence tree (PEMDAS).

    Relations split first, then bar/slash-anchored fractions, then +/-
    terms, then x/* and juxtaposition, with paren groups recursed and
    scripts bound to their base. Every token lands in exactly one leaf:
    twin duplicates were removed up front, scripts ride their base, and
    runs partition disjointly — so nothing renders twice and nothing
    silently drops.
    """
    toks = _twin_dedupe(toks)
    bounded_operator = _parse_bounded_operator_literal(toks)
    if bounded_operator is not None:
        return bounded_operator
    multiline = _parse_multiline_rows(toks)
    if multiline is not None:
        return multiline
    system = _parse_system_literal(toks)
    if system is not None:
        return system
    cases = _parse_cases_literal(toks)
    if cases is not None:
        return cases
    matrix = _parse_matrix_literal(toks)
    if matrix is not None:
        return matrix
    for t in toks:
        t.group = None
        t.bound_to = None
    groups = lock_parens(toks)
    close_of = dict(groups)
    ref_h = _median_size(toks) or DEGENERATE_MED_SIZE_PT
    # Bar-claim pre-pass: role-blind halves of each verified bar, so
    # attach cannot steal bar-side ink (a numerator script stays for
    # its fraction instead of binding a neighbor). The bar's own
    # evidence (tight ink both sides, x-scoped) substitutes for
    # body-ink evidence; unclaimed ink keeps every existing gate.
    _bar_claim: dict[int, tuple] = {}
    for _bk, (_cbx0, _cby, _cbx1, _cbth) in enumerate(
        sorted(bars or (), key=lambda r: (r[1], r[0]))
    ):
        _cbw = _cbx1 - _cbx0
        if _cbw <= 0:
            continue
        for _ck in range(len(toks)):
            if _ck in _bar_claim:
                continue
            if _bar_side_grp(toks, _ck, _cbx0, _cby, _cbx1, _cbw, True, groups, True):
                _bar_claim[_ck] = (_bk, True)
            elif _bar_side_grp(toks, _ck, _cbx0, _cby, _cbx1, _cbw, False, groups, True):
                _bar_claim[_ck] = (_bk, False)
    bound = attach_scripts(toks, groups, _bar_claim)
    done: set[int] = set()
    units: dict[int, MathNode] = {}

    def _expand_group(op):
        """A locked group as one tight unit; members mark done.

        Trailing scripts bound to the closer ride the whole unit
        ('(at)2' reads '(at)_{2}'): the closer owns them, judged off the
        group's edge, mirroring the legacy closer rule.
        """
        cl = close_of.get(op)
        if cl is None:
            t = toks[op]
            n = MathNode(
                kind="atom",
                text=(t.text or "").strip(),
                owned_token_indexes=(_source_token_index(t, op),),
            )
            return _wrap_cancelled(t, n)
        inner = [m for m in range(op + 1, cl) if m not in done]
        node = MathNode(
            kind="group",
            kids=[_parse_rel(inner)] if inner else [],
            owned_token_indexes=(
                _source_token_index(toks[op], op),
                _source_token_index(toks[cl], cl),
            ),
        )
        for m in range(op, cl + 1):
            done.add(m)
        node = _attach_scripts(node, cl)
        if toks[op].cancelled:
            node = MathNode(kind="cancel", kids=[node])
        return node

    def _wrap_cancelled(t, node):
        if t.cancelled and node is not None and node.kind != "cancel":
            return MathNode(kind="cancel", kids=[node])
        return node

    def _parse_juxtaposition(ids):
        factors: list[MathNode] = []
        j = 0
        ids = [k for k in ids if k not in done]
        while j < len(ids):
            k = ids[j]
            if k in units:
                # A claimed frac anchor emits its whole unit; members
                # are done and skip, so nothing renders twice.
                factors.append(units[k])
                j += 1
                continue
            if toks[k].bound_to is not None:
                j += 1
                continue
            tx = (toks[k].text or "").strip()
            if tx == "(" and k in close_of:
                factors.append(_expand_group(k))
                j += 1
                while j < len(ids) and ids[j] <= close_of[k]:
                    j += 1
                continue
            if tx.startswith("√"):
                # Drawn-overbar gate (legacy parity): inline '√2gh' with
                # no vinculum over it stays literal ink — only a bar
                # reaching the √ run proves a radical. Same evidence
                # rule as the legacy overbar check; profile ratios only.
                _sb = _box(toks[k])
                _sh = max(_sb[3] - _sb[1], 0.1)
                _over = False
                for _ox0, _oy, _ox1, _oth in bars or ():
                    try:
                        if not (
                            _oy <= _sb[1] + radical_overbar_tol(_sh)
                            and 0 <= _sb[1] - _oy <= radical_overbar_gap(_sh)
                        ):
                            continue
                        if min(_ox1, _sb[2] + radical_overbar_tol(_sh)) - max(_ox0, _sb[0]) <= 0:
                            continue
                    except (TypeError, ValueError):
                        continue
                    _over = True
                    break
                if not _over:
                    node = _parse_atom_simple(k)
                    if node is not None:
                        factors.append(node)
                    j += 1
                    continue
                head = tx[1:].strip()
                kids: list[MathNode] = []
                if head:
                    kids.append(
                        MathNode(kind="atom", text=head)
                    )
                prev_x1 = _box(toks[k])[2]
                run: list[int] = []
                m = j + 1
                while m < len(ids):
                    u = ids[m]
                    if u in done or toks[u].bound_to is not None:
                        if toks[u].bound_to is not None:
                            m += 1
                            continue
                        break
                    t = toks[u]
                    if t.marker:
                        break
                    ux = (t.text or "").strip()
                    if not ux or ux in REL_OPS or ux in ("/", ",", ";", ":"):
                        break
                    _kb = _box(toks[k])
                    if _box(t)[0] - prev_x1 > radical_run_gap(_kb[3] - _kb[1]):
                        break
                    if abs(_cy(t) - _cy(toks[k])) > center_align(max(_kb[3] - _kb[1], 0.1)):
                        break
                    run.append(u)
                    prev_x1 = max(prev_x1, _box(t)[2])
                    m += 1
                inner = _parse_juxtaposition(run) if run else None
                if inner is not None:
                    kids.append(inner)
                for u in run:
                    done.add(u)
                done.add(k)
                node = MathNode(
                    kind="sqrt",
                    kids=kids,
                    owned_token_indexes=(_source_token_index(toks[k], k),),
                )
                factors.append(_wrap_cancelled(toks[k], node))
                j = m
                continue
            if k in units:
                factors.append(units[k])
                j += 1
                continue
            node = _parse_atom_simple(k)
            if node is not None:
                factors.append(node)
            j += 1
        if not factors:
            return None
        if len(factors) == 1:
            return factors[0]
        return MathNode(kind="mul", kids=factors)

    def _attach_scripts(node, bi):
        """Bind base bi's scripts as flat same-side clusters.

        A subscript run ('1','2' of qq_12, '-','7' of 10^-7) reads as one
        script unit: extend over contiguous same-side small spans, the
        same contract as the legacy cluster run. Stops at full-size ink,
        group edges, or daylight over a base height — all relative.
        Consumes the scripts so nothing renders twice.
        """
        t = toks[bi]
        th = max(_box(t)[3] - _box(t)[1], 0.1)
        tc = _cy(t)
        clusters: list = []  # [(side, [idx])]
        for sk in sorted(bound.get(bi, [])):
            if sk in done:
                continue
            s = toks[sk]
            if getattr(s, "order_bound", False):
                # Proven role decides the side: cy is known-bad here.
                side = "sub" if s.role == "sub" else "sup"
            else:
                side = "sub" if _cy(s) > tc else "sup"
            joins = False
            if clusters and clusters[-1][0] == side:
                prev = clusters[-1][1][-1]
                if getattr(toks[sk], "order_bound", False) and prev == sk - 1:
                    # Proven fragments tile by token order: geometry is
                    # already known-bad here (that's why order bound).
                    joins = True
                elif _cluster_joins(toks, prev, sk, t, th, ref_h):
                    joins = True
            if joins:
                clusters[-1][1].append(sk)
            else:
                clusters.append([side, [sk]])
            done.add(sk)
        for side, run in clusters:
            node = MathNode(
                kind=side,
                kids=[node]
                + [
                    MathNode(
                        kind="atom",
                        text=(toks[q].text or "").strip(),
                        owned_token_indexes=(_source_token_index(toks[q], q),),
                    )
                    for q in run
                ],
            )
        return node

    def _parse_atom_simple(k):
        t = toks[k]
        if t.marker:
            # List chrome renders literally, never as math ink:
            # no script attach, no fraction halves (legacy parity).
            base = MathNode(
                kind="atom",
                text=(t.text or "").strip(),
                owned_token_indexes=(_source_token_index(t, k),),
            )
            return _wrap_cancelled(t, base)
        if not (t.text or "").strip():
            return None
        base = MathNode(
            kind="atom",
            text=(t.text or "").strip(),
            owned_token_indexes=(_source_token_index(t, k),),
        )
        if base.text.endswith("\u20d7") and len(base.text) > 1:
            base = MathNode(
                kind="vec",
                kids=[
                    MathNode(kind="atom", text=base.text[:-1])
                ],
                owned_token_indexes=(_source_token_index(t, k),),
            )
        if base.text.endswith("\u0304") and len(base.text) > 1:
            base = MathNode(
                kind="bar",
                kids=[
                    MathNode(kind="atom", text=base.text[:-1])
                ],
                owned_token_indexes=(_source_token_index(t, k),),
            )
        base = _attach_scripts(base, k)
        if t.cancelled and base.kind != "cancel":
            return MathNode(kind="cancel", kids=[base])
        return base

    def _parse_additive(ids):
        ids = [k for k in ids if k not in done]
        # Fractions bind tightest: extract them first so a bar or slash
        # spanning a '+' never gets split apart (e.g. '(v0+v)/2').
        while True:
            found = _try_frac(ids)
            if found is None:
                break
            anchor, node, members = found
            units[anchor] = node
            for k in _expand_openers(members, groups):
                if k != anchor:
                    done.add(k)
            # The anchor no longer rides as anyone's script, and no
            # member rides anything else: scrub bindings so bases never
            # re-attach claimed ink (else '5' would also render 'm/s').
            toks[anchor].bound_to = None
            for _lst in bound.values():
                _lst[:] = [x for x in _lst if x not in members and x != anchor]
            ids = [k for k in ids if k not in done]
        parts, ops = _split_binary(toks, ids, _is_addop, groups)
        if not any(parts):
            return None
        if not ops:
            return _parse_mul(parts[0])
        terms = []
        if parts[0]:
            first = _parse_mul(parts[0])
            if first is not None:
                terms.append(("+", first, -1))
        for (op, oi), p in zip(ops, parts[1:], strict=False):
            if p:
                n = _parse_mul(p)
                if n is not None:
                    terms.append((op, n, _source_token_index(toks[oi], oi)))
                    continue
            # Orphan operator (empty side, e.g. '-' stranded before a
            # relation): literal ink, never dropped. Empty sign marks a
            # literal bit; the atom carries the glyph.
            terms.append(("", _orphan(oi, (toks[oi].text or "").strip()), -1))
        terms = [(s, t, operator_index) for s, t, operator_index in terms if t is not None]
        if not terms:
            return None
        if len(terms) == 1 and terms[0][0] == "+":
            return terms[0][1]
        return MathNode(
            kind="add",
            kids=[
                MathNode(
                    kind="term",
                    text=sign,
                    kids=[term],
                    owned_token_indexes=(operator_index,) if operator_index >= 0 else (),
                )
                for sign, term, operator_index in terms
            ],
        )

    def _orphan(oi, text=None):
        """A stranded delim as literal ink (the atom carries the glyph;
        additive terms use an empty sign so it renders as its own bit)."""
        return _wrap_cancelled(
            toks[oi],
            MathNode(
                kind="atom",
                text=text or "",
                owned_token_indexes=(_source_token_index(toks[oi], oi),),
            ),
        )

    def _parse_mul(ids):
        ids = [k for k in ids if k not in done]
        # Fractions bind tighter and were already extracted by
        # _parse_additive; here only explicit ×/· split, else plain
        # juxtaposition (units emit through the anchor check there).
        # Assembled frac anchors are operands, never delimiters: a
        # middot anchor (seated 'T·m' over 'A' pairs on the '·') would
        # otherwise split as a binary mulop with an empty side and
        # strand (drop) the whole fraction. Identity against the live
        # token list; no geometry, no thresholds.
        _anchored = set(k for k in ids if k in units)

        def _mulop(t):
            if not _is_mulop(t):
                return False
            return not any(t is toks[a] for a in _anchored)

        parts, ops = _split_binary(toks, ids, _mulop, groups)
        if not any(parts):
            return None
        if not ops:
            return _parse_juxtaposition(parts[0])
        out = []
        if parts[0]:
            n = _parse_juxtaposition(parts[0])
            if n is not None:
                out.append(n)
        # Explicit ×/· delimiters render as their own atoms (legacy keeps
        # authored ink: '5.79 \\times 10^{10}'); only pure juxtaposition
        # joins bare. Stranded delims (empty side) still drop.
        for (op, _oi), p in zip(ops, parts[1:], strict=False):
            if p:
                n = _parse_juxtaposition(p)
                if n is not None:
                    out.append(
                        MathNode(
                            kind="atom",
                            text=op,
                            owned_token_indexes=(_source_token_index(toks[_oi], _oi),),
                        )
                    )
                    out.append(n)
                continue
            if op and all(c in "*†‡" for c in op):
                # Trailing footnote mark (1.4): legend pointer, never
                # a stranded delimiter — literal ink like orphan
                # relations/addops above, never dropped.
                out.append(_orphan(_oi, op))
                continue
        if not out:
            return None
        if len(out) == 1:
            return out[0]
        return MathNode(kind="mul", kids=out)

    def _parse_rel(ids):
        ids = [k for k in ids if k not in done]
        if not ids:
            return None
        parts, ops = _split_binary(toks, ids, _is_relation, groups)
        if not any(parts):
            return None
        if not ops:
            return _parse_additive(parts[0])
        node = _parse_additive(parts[0]) if parts[0] else None
        head: list[MathNode] = []
        if not parts[0]:
            # Leading relation with no left operand: literal ink.
            _oi = ops[0][1]
            head.append(_orphan(_oi, (toks[_oi].text or "").strip()))
        tail: list[MathNode] = []
        for (op, oi), p in zip(ops, parts[1:], strict=False):
            if not p:
                # Trailing/stranded relation: literal ink, never dropped.
                tail.append(_orphan(oi, (toks[oi].text or "").strip()))
                continue
            right = _parse_additive(p)
            if node is None:
                node = right
            elif right is not None:
                node = MathNode(
                    kind="rel",
                    text=op,
                    kids=[node, right],
                    owned_token_indexes=(_source_token_index(toks[oi], oi),),
                )
        seq = head + ([node] if node is not None else []) + tail
        if not seq:
            return None
        if len(seq) == 1:
            return seq[0]
        return MathNode(kind="mul", kids=seq)

    def _try_frac(ids):
        """First frac unit in a run: marked pair, unmarked stack, bar, slash.

        Marked super/sub geometry is proof outright (base-owned pairs
        vetoed). Small stacked halves pair by shape (operators never
        serve; base letters block). Drawn vincula scope by the bar's own
        x-range. Slashes walk contiguous full-size ink and need stacked
        geometry. Every branch folds same-box '/' mates via the box
        ledger. Returns (anchor, node, members); the caller marks
        members done (anchor stays live so juxtaposition emits the unit
        exactly once) and scrubs them from script bindings.
        """
        ids = [k for k in ids if k not in done and k not in units]
        # Marked stacked super/sub pairs first (proven geometry). Halves
        # are ink, never operators: a slash or punctuation mark never
        # serves (v_f^2 guard's glyph-class rule). Owned scripts never
        # pair through a letter: a half bound through alphabetic ink
        # rides its symbol (v_0^2 stays a cluster, prescript nuclides
        # keep their scripts); a stack bound only to a bare number
        # still assembles (3.5 m/s reads value + unit fraction).
        for i in sorted(ids):
            if toks[i].role != "super" or not (toks[i].text or "").strip():
                continue
            if not _is_half(toks[i]):
                continue  # operators/punct/slash never serve as halves
            for j in sorted(ids):
                if j == i or toks[j].role != "sub":
                    continue
                if not (toks[j].text or "").strip():
                    continue
                if not _is_half(toks[j]):
                    continue  # operators/punct/slash never serve as halves
                if _bound_root_letter(toks, i, j):
                    continue  # letter-bound scripts ride their symbol
                if _stacked_pair(toks, i, j, ref_h):
                    if _defers_to_bar(toks, ids, i, j, bars, ref_h, groups, done, units):
                        continue  # bar-covered compound side: the bar
                        # branch parses both halves fully instead of
                        # stranding the atom's continuation
                    _num = _absorb_side_run(toks, ids, i, j, ref_h, groups)
                    # Print order, not token order: a run member extracted
                    # on another line (fused-span splits) can trail in
                    # stream order while sitting mid-run on the page; a
                    # trailing delimiter would drop instead of joining.
                    _num = sorted(_num, key=lambda k: (_box(toks[k])[0], k))
                    # Absorbed ink bound outside the unit re-roots now:
                    # side assembly skips bound tokens, so unbind first
                    # (member scrub below covers the rest). Roots inside
                    # the unit stay bound and render through their base.
                    _unit = set(_num) | {i, j}
                    for _m in _num:
                        if toks[_m].bound_to is None:
                            continue
                        _r = toks[_m].bound_to
                        _seen: set[int] = set()
                        while isinstance(_r, int) and _r not in _seen and 0 <= _r < len(toks):
                            _seen.add(_r)
                            _r = toks[_r].bound_to
                        if _r not in _unit:
                            _lst = bound.get(toks[_m].bound_to)
                            if _lst is not None and _m in _lst:
                                _lst.remove(_m)
                            toks[_m].bound_to = None
                    node = MathNode(
                        kind="frac",
                        kids=[_parse_additive(_num), _parse_atom_simple(j)],
                        owned_token_indexes=tuple(
                            _source_token_index(toks[q], q)
                            for q in range(min(i, j) + 1, max(i, j))
                            if (toks[q].text or "").strip() in {"/", "⁄", "÷"}
                        ),
                    )
                    if node.kids[0] is None or node.kids[1] is None:
                        continue
                    members = list(_num) + [j]
                    for q in range(min(i, j) + 1, max(i, j)):
                        if (toks[q].text or "").strip() == "/":
                            members.append(q)
                    return i, node, _ledger_slashes(toks, members)
        # Role-none small stacks with the base-owner veto (mirrors the
        # legacy role-none pass): same shape, but a base letter standing
        # right before the pair claims it as a script cluster. No
        # between-span block here — that belongs to the any-role pass.
        for i in sorted(ids):
            _si = toks[i]
            if not (toks[i].text or "").strip() or _si.marker:
                continue
            if _si.role != "none":
                continue
            if not (0 < _si.size <= small_size(ref_h)):
                continue
            for j in sorted(ids):
                if j == i:
                    continue
                _sj = toks[j]
                if not (_sj.text or "").strip() or _sj.marker:
                    continue
                if _sj.role != "none":
                    continue
                if not (0 < _sj.size <= small_size(ref_h)):
                    continue
                if _stacked_unmarked(toks, i, j, ref_h) and not _pair_base_owner(
                    toks, i, j, ref_h
                ):
                    node = MathNode(
                        kind="frac",
                        kids=[_parse_atom_simple(i), _parse_atom_simple(j)],
                        owned_token_indexes=tuple(
                            _source_token_index(toks[q], q)
                            for q in range(min(i, j) + 1, max(i, j))
                            if (toks[q].text or "").strip() in {"/", "⁄", "÷"}
                        ),
                    )
                    if node.kids[0] is None or node.kids[1] is None:
                        continue
                    members = [i, j]
                    for q in range(min(i, j) + 1, max(i, j)):
                        if (toks[q].text or "").strip() == "/":
                            members.append(q)
                    return i, node, _ledger_slashes(toks, members)
        # Small stacks by shape, any role (mirrors the legacy small-stack
        # pass): marked halves rejected above pair here when no full-size
        # span sits between them — the 'm'/'s' of a unit fraction beside
        # its coefficient. Glyph class + touch + align plus the
        # between-span block; bound ink never serves (attach_scripts
        # already owns it: p52 stacked 0s read as frac{0}{0}).
        for i in sorted(ids):
            _si = toks[i]
            if not (toks[i].text or "").strip() or _si.marker:
                continue
            if not (0 < _si.size <= small_size(ref_h)):
                continue
            for j in sorted(ids):
                if j == i:
                    continue
                _sj = toks[j]
                if not (_sj.text or "").strip() or _sj.marker:
                    continue
                if not (0 < _sj.size <= small_size(ref_h)):
                    continue
                if _stacked_unmarked(toks, i, j, ref_h) and not _stacked_blocked(
                    toks, i, j, ref_h
                ):
                    if toks[i].bound_to is not None or toks[j].bound_to is not None:
                        # Owned ink never serves a bare positional stack
                        # — unless explicit division ink governs the pair
                        # (slash/obelus/fraction-slash class, never one
                        # literal: stacked m/s vs p52's stacked 0s).
                        _lo, _hi = min(i, j), max(i, j)
                        if _between_division(toks, _lo, _hi) != "slash":
                            continue
                    node = MathNode(
                        kind="frac",
                        kids=[_parse_atom_simple(i), _parse_atom_simple(j)],
                        owned_token_indexes=tuple(
                            _source_token_index(toks[q], q)
                            for q in range(min(i, j) + 1, max(i, j))
                            if (toks[q].text or "").strip() in {"/", "⁄", "÷"}
                        ),
                    )
                    if node.kids[0] is None or node.kids[1] is None:
                        continue
                    members = [i, j]
                    for q in range(min(i, j) + 1, max(i, j)):
                        if (toks[q].text or "").strip() == "/":
                            members.append(q)
                    return i, node, _ledger_slashes(toks, members)
        # Drawn vincula: the bar's x-range scopes the join.
        for bx0, by, bx1, _bth in sorted(bars or [], key=lambda r: (r[1], r[0])):
            bw = bx1 - bx0
            if bw <= 0:
                continue
            # Bar-side script bond first (mirrors the legacy pass): small
            # unmarked ink with a full-size band-mate reaching this bar
            # rides its base inside the side — the 'o' of v_0 over a bar
            # — instead of flattening into the side or being dropped by
            # the baseline-center veto. Unclaimed marked scripts stay
            # for Pass 2; bar-claimed ones join their side below.
            for k in sorted(ids):
                if k in done or k in units:
                    continue
                t = toks[k]
                if t.bound_to is not None or t.marker:
                    continue
                if t.role in ("sub", "super") and k not in _bar_claim:
                    continue
                if not (t.size > 0 and t.size <= small_size(max(ref_h, 0.1))):
                    continue
                if not (t.text or "").strip():
                    continue
                mb = _bar_script_base(toks, k, bx0, bx1, bw, ref_h)
                if mb >= 0 and mb in ids and mb not in done and mb not in units:
                    toks[k].bound_to = mb
                    bound.setdefault(mb, []).append(k)
                    bound[mb].sort()
            above = [
                k
                for k in ids
                if k not in done
                and k not in units
                and _bar_above(toks, k, bx0, by, bx1, bw, groups, True)
            ]
            below = [
                k
                for k in ids
                if k not in done
                and k not in units
                and _bar_below(toks, k, bx0, by, bx1, bw, groups, True)
            ]
            if above and below:
                anchor = min(above + below)
                node = MathNode(kind="frac", kids=[_parse_additive(above), _parse_additive(below)])
                members = _ledger_slashes(toks, _expand_openers(above + below, groups))
                if node.kids[0] is None or node.kids[1] is None:
                    continue
                return anchor, node, members
        # Slash-anchored fractions via walks.
        for k in sorted(ids):
            if (toks[k].text or "").strip() != "/" or k in done:
                continue
            ref = max(_box(toks[k])[3] - _box(toks[k])[1], 0.1)
            cands = [x for x in ids if x not in done and x not in units]
            num = _walk_side(toks, cands, k, ref, True, groups)
            den = _walk_side(toks, cands, k, ref, False, groups)
            sc = _cy(toks[k])
            if (
                num
                and den
                and all(_cy(toks[j]) < sc - frac_num_band(ref) for j in num)
                and all(_cy(toks[j]) > sc - frac_den_band(ref) for j in den)
            ):
                anchor = min(num + den + [k])
                node = MathNode(
                    kind="frac",
                    kids=[_parse_additive(num), _parse_additive(den)],
                    owned_token_indexes=(_source_token_index(toks[k], k),),
                )
                if node.kids[0] is None or node.kids[1] is None:
                    continue
                members = _ledger_slashes(toks, _expand_openers(num + den + [k], groups))
                return anchor, node, members
        return None

    idxs = [k for k, t in enumerate(toks) if (t.text or "").strip()]
    return _parse_rel(idxs)
