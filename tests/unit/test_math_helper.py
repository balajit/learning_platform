"""Unit tests for the math helper: role/state objects + PEMDAS tree.

Every test builds plain MathTokens directly — no Span/Line models, no
layout state. The helper never touches the pipeline; the equivalence
harness (/tmp script) compares it against the legacy renderer on real
PDFs, which is where behavioral drift gets caught.
"""

from learning_platform.pipeline.document.math_helper import (
    MathNode,
    MathToken,
    _is_mulop,
    _twin_dedupe,
    attach_scripts,
    lock_parens,
    parse_equation,
    symbol_spec,
    tokenize,
)
from learning_platform.pipeline.document.math_reconstruction import (
    MathReconstructionResult,
    MathReconstructionStatus,
    reconstruct_equation,
)
from learning_platform.pipeline.document.models import (
    Span,
    SpanProvenance,
    TransformationRecord,
)


def tk(text, x0, y0=100.0, x1=None, y1=112.0, size=10.0, role="none", cancelled=False):
    return MathToken(
        text=text,
        bbox=(x0, y0, x1 if x1 is not None else x0 + 8.0, y1),
        size=size,
        role=role,
        cancelled=cancelled,
    ).classify()


def test_tokenize_splits_relations_and_parens():
    toks = tokenize([{"text": "K=(mv)", "bbox": (0, 100, 80, 112), "size": 10.0}])
    assert [t.text for t in toks] == ["K", "=", "(", "mv", ")"]
    assert toks[0].role_kind == "unit"
    assert toks[1].role_kind == "relation"
    assert toks[2].role_kind == "paren"


def test_tokenize_reads_span_provenance_and_marks_geometry_authority():
    span = Span(
        text="x",
        bbox=(0.0, 0.0, 5.0, 8.0),
        word_boxes=[["x", 0.0, 0.0, 5.0, 8.0]],
        provenance=SpanProvenance(
            source_reference="doc/page/1/span/0@capture",
            transformation_ids=["tx/normalized"],
        ),
        transformations=[
            TransformationRecord(
                transformation_id="tx/display",
                source_reference="doc/page/1/span/0@capture",
                transformation_type="glyph_mapping",
                original_value="x",
                resulting_value="x",
                reason="test",
                algorithm="test",
                algorithm_version="1",
            )
        ],
    )

    tokens = tokenize([span])

    assert len(tokens) == 1
    assert tokens[0].source_references == ("doc/page/1/span/0@capture",)
    assert tokens[0].transformation_ids == ("tx/normalized", "tx/display")
    assert tokens[0].geometry_authority == "native_word"
    assert tokens[0].to_dict()["geometry_authority"] == "native_word"


def test_symbol_registry_shares_set_and_logic_semantics():
    assert symbol_spec("∈").category == "relation"
    assert symbol_spec("∈").latex == r"\in"
    assert symbol_spec("∪").category == "operator"
    assert symbol_spec("⇒").latex == r"\Rightarrow"
    assert tokenize([{"text": "A∈B", "bbox": (0, 0, 30, 10)}])[1].role_kind == "relation"


def test_hyphen_joiner_keeps_unit_whole():
    toks = tokenize(
        [
            {"text": "N", "bbox": (0, 100, 6, 112), "size": 10.0},
            {"text": "-", "bbox": (6.5, 100, 9.5, 112), "size": 10.0},
            {"text": "m", "bbox": (10, 100, 16, 112), "size": 10.0},
        ]
    )
    assert [t.text for t in toks] == ["N-m"]


def test_lock_parens_atomic_groups():
    toks = [
        tk("(", 0.0),
        tk("a", 8.0),
        tk("+", 16.0),
        tk("b", 24.0),
        tk(")", 32.0),
        tk("/", 40.0),
        tk("c", 48.0),
    ]
    close = lock_parens(toks)
    assert close == {0: 4}
    assert all(t.group == 0 for t in toks[:5])
    assert toks[5].group is None


def test_additive_chain_with_unary_head():
    toks = [tk("-", 0.0), tk("2", 8.0), tk("+", 16.0), tk("x", 24.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "- 2 + x"


def test_stacked_pair_forms_frac():
    toks = [
        tk("m", 10.0, 100.0, 15.0, 106.0, size=6.0, role="super"),
        tk("s", 10.0, 107.0, 15.0, 113.0, size=6.0, role="sub"),
    ]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "\\frac{m}{s}"


def test_bar_frac_with_subscript_base():
    toks = [
        tk("v", 0.0, 100.0, 8.0, 112.0),
        tk("o", 9.0, 106.0, 13.0, 113.0, size=6.0),
        tk("+", 15.0, 100.0, 21.0, 112.0),
        tk("v", 23.0, 100.0, 29.0, 112.0),
        tk("2", 10.0, 118.0, 16.0, 130.0),
    ]
    bars = [(0.0, 113.5, 30.0, 0.5)]
    node = parse_equation(toks, bars=bars)
    assert node is not None
    assert node.to_latex() == "\\frac{v_{o}+v}{2}"


def test_slash_frac_stacked():
    toks = [tk("1", 0.0, 94.0, 8.0, 106.0), tk("/", 14.0), tk("2", 20.0, 107.0, 28.0, 119.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "\\frac{1}{2}"


def test_twin_dedupe_keeps_distinct_ink():
    a = tk("t", 10.0, 100.0, 14.0, 110.0)
    b = tk("t", 10.0, 100.0, 14.0, 110.0)
    c = tk("t", 20.0, 100.0, 24.0, 110.0)
    out = _twin_dedupe([a, b, c])
    assert len(out) == 2
    assert [t.bbox[0] for t in out] == [10.0, 20.0]


def test_cancel_wraps_struck_token():
    toks = [tk("t", 0.0, cancelled=True), tk("+", 8.0), tk("t", 16.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "\\cancel{t} + t"


def test_group_renders_tight():
    toks = [tk("(", 0.0), tk("t", 6.0), tk(")", 12.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "(t)"


def test_attach_scripts_binds_to_base():
    toks = [tk("v", 0.0, 100.0, 8.0, 112.0), tk("0", 9.0, 106.0, 13.0, 113.0, size=6.0)]
    bound = attach_scripts(toks)
    assert bound.get(0) == [1]


def test_script_cluster_renders_flat():
    toks = [
        tk("1", 0.0, 100.0, 8.0, 112.0),
        tk("-", 9.0, 94.0, 15.0, 100.0, size=6.4),
        tk("7", 11.0, 94.0, 17.0, 100.0, size=6.4),
        tk("x", 24.0, 100.0, 32.0, 112.0),
    ]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "1^{-7} x"


def test_closer_owns_trailing_script():
    toks = [
        tk("(", 0.0),
        tk("t", 6.0),
        tk(")", 12.0, 100.0, 18.0, 112.0),
        tk("2", 19.0, 94.0, 23.0, 100.0, size=6.0),
    ]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "(t)^{2}"


def test_orphan_operator_renders_literally():
    toks = [tk("t", 0.0), tk("/", 8.0), tk("-", 16.0), tk("=", 24.0), tk("2", 32.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "t / - = 2"


def test_markers_never_form_halves():
    toks = [
        tk("2", 0.0, 100.0, 8.0, 106.0, size=6.0, role="super"),
        tk("o", 0.0, 107.0, 8.0, 113.0, size=6.0, role="sub"),
    ]
    toks[1].marker = True
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "2 o"


def test_explicit_times_renders_not_dropped():
    toks = [
        tk("5.79", 0.0),
        tk("×", 40.0),
        tk("10", 48.0),
        tk("10", 60.0, 94.0, 66.0, 100.0, size=6.0, role="super"),
    ]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "5.79 \\times 10^{10}"


def test_role_proven_fragments_bind_by_order():
    # Split style runs ('a'+'ve'+'.') with no geometric base in reach:
    # role proof binds to the nearest left plain token, fragments tile
    # by token order into one subscript.
    toks = [
        tk("v", 0.0),
        tk("a", 9.0, 106.0, 13.0, 113.0, size=6.0, role="sub"),
        tk("ve", 30.0, 106.0, 38.0, 113.0, size=6.0, role="sub"),
        tk(".", 39.0, 106.0, 41.0, 113.0, size=6.0, role="sub"),
    ]
    bound = attach_scripts(toks)
    assert bound.get(0) == [1, 2, 3]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "v_{ave.}"


def test_size_guessed_ink_keeps_strict_gates():
    # No role proof and no base in reach: still unbound (no fallback).
    toks = [tk("v", 0.0), tk("x", 100.0, 106.0, 108.0, 113.0, size=6.0)]
    assert attach_scripts(toks) == {}


def test_fallback_never_crosses_operator_boundary():
    toks = [
        tk("t", 0.0),
        tk("=", 20.0),
        tk("1", 200.0, 106.0, 208.0, 113.0, size=6.0, role="super"),
    ]
    assert attach_scripts(toks) == {}
    toks = [tk("t", 0.0), tk("/", 20.0), tk("2", 200.0, 106.0, 208.0, 113.0, size=6.0, role="sub")]
    assert attach_scripts(toks) == {}


def test_ladder_same_size_scripts_stack_into_tower():
    # Tower (super-on-super, same size): the upper script binds the
    # lower one and path compression re-roots both onto the base —
    # flat same-side cluster, legacy parity, nothing dropped.
    toks = [
        tk("e", 0.0, 100.0, 9.0, 112.0, size=12.0),
        tk("x", 10.0, 92.0, 17.0, 100.0, size=8.0, role="super"),
        tk("2", 14.0, 86.0, 19.0, 93.0, size=8.0, role="super"),
    ]
    bound = attach_scripts(toks)
    assert bound.get(0) == [1, 2]
    for t in toks:
        assert t.bound_to is None or toks[t.bound_to].bound_to is None
    node = parse_equation(toks, bars=[])
    assert node is not None
    latex = node.to_latex()
    assert latex == "e^{x2}", latex
    for t in toks:
        assert (t.text or "").strip() in latex


def test_ladder_same_baseline_same_size_never_stacks():
    # Same top, same size, no other indicator: not a script — flat
    # literal ink on both sides of the check, never bound.
    toks = [
        tk("a", 0.0, 100.0, 8.0, 112.0, size=10.0),
        tk("b", 9.0, 100.0, 17.0, 112.0, size=10.0, role="super"),
    ]
    assert attach_scripts(toks) == {}
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "a b"


def test_tokenize_splits_fused_middle_dots():
    # Native ink fuses both separators of 'm²·s·K⁴' into one '··'
    # span whose box spans both slots (Table B rows[15] den). A fused
    # token matches neither the side-absorb gate (tx == '·') nor the
    # mulop set, so the run stops early and a separator vanishes.
    # The split mirrors relation/paren slicing: proportional boxes,
    # no new numerics.
    toks = tokenize(
        [
            {"text": "m", "bbox": (0, 100, 8, 112), "size": 10.0},
            {"text": "··", "bbox": (8, 100, 16, 112), "size": 10.0},
            {"text": "s", "bbox": (16, 100, 24, 112), "size": 10.0},
        ]
    )
    assert [t.text for t in toks] == ["m", "·", "·", "s"]
    assert toks[1].bbox[0] == 8.0
    assert toks[2].bbox[2] == 16.0
    assert toks[1].bbox[2] == toks[2].bbox[0]  # adjacent, no gap
    assert _is_mulop(toks[1]) and _is_mulop(toks[2])
    node = parse_equation(toks, bars=[])
    assert node is not None
    latex = node.to_latex()
    assert latex.count(r"\cdot") == 2, latex
    for t in toks:  # ink conservation: every token survives
        assert (t.text or "").strip() in latex or r"\cdot" in latex


def test_stacked_fraction_does_not_attach_to_whole_number():
    """Mixed number 3 1/2: a complete stacked pair with daylight before
    it is a sibling, never the whole number's script. RED: attach must
    leave the pair unbound so no downstream promotion can render
    3^{1/2}; the pair still assembles as a fraction on its own."""
    toks = [
        tk("3", 0.0, 100.0, 10.0, 112.0),
        tk("1", 22.0, 88.0, 28.0, 98.0, size=6.0, role="super"),
        tk("2", 22.0, 104.0, 28.0, 114.0, size=6.0, role="sub"),
    ]
    bound = attach_scripts([t for t in toks])
    assert bound.get(0, []) == []
    assert all(i not in (1, 2) for v in bound.values() for i in v)
    fresh = [
        tk("3", 0.0, 100.0, 10.0, 112.0),
        tk("1", 22.0, 88.0, 28.0, 98.0, size=6.0, role="super"),
        tk("2", 22.0, 104.0, 28.0, 114.0, size=6.0, role="sub"),
    ]
    node = parse_equation(fresh, bars=[])
    assert node is not None
    assert node.to_latex() == "3 \\frac{1}{2}"


def test_inline_slash_mixed_number_keeps_slash_and_siblings():
    """Inline '3 1/2' and '1/2x': guard pin, green from the start.

    The slash token must survive (never eaten, never fused into a
    superscript), the fraction stays a sibling, and a following full
    size factor stays its own factor. No stacked ink here — this pins
    the slash path while the stacked case above pins the vertical
    path."""
    toks = [
        tk("3", 0.0, 100.0, 10.0, 112.0),
        tk("1", 22.0, 100.0, 28.0, 112.0),
        tk("/", 30.0, 100.0, 34.0, 112.0),
        tk("2", 36.0, 100.0, 42.0, 112.0),
    ]
    bound = attach_scripts([t for t in toks])
    assert bound == {}
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "3 1 / 2"

    half_x = [
        tk("1", 0.0, 100.0, 6.0, 112.0),
        tk("/", 8.0, 100.0, 12.0, 112.0),
        tk("2", 14.0, 100.0, 20.0, 112.0),
        tk("x", 26.0, 100.0, 34.0, 112.0),
    ]
    bound2 = attach_scripts([t for t in half_x])
    assert bound2 == {}
    node2 = parse_equation(half_x, bars=[])
    assert node2 is not None
    assert node2.to_latex() == "1 / 2 x"


def test_math_node_serializes_nested_children_in_order():
    node = MathNode(
        kind="frac",
        kids=[
            MathNode(
                kind="sup", kids=[MathNode(kind="atom", text="x"), MathNode(kind="atom", text="2")]
            ),
            MathNode(kind="group", kids=[MathNode(kind="atom", text="y")]),
        ],
        token_indexes=(0, 1, 2),
        source_references=("doc/page/1/span/0@capture",),
    )

    serialized = node.to_dict()

    assert serialized["kind"] == "frac"
    assert [child["kind"] for child in serialized["children"]] == ["sup", "group"]
    assert serialized["children"][0]["children"][1]["text"] == "2"
    assert serialized["token_indexes"] == [0, 1, 2]
    assert serialized["source_references"] == ["doc/page/1/span/0@capture"]


def test_reconstruction_result_preserves_source_references_and_ownership():
    tokens = [
        MathToken(text="x", bbox=(0, 0, 5, 5), source_references=("span/x",)),
        MathToken(
            text="2",
            bbox=(5, -3, 8, 0),
            role="super",
            source_references=("span/two",),
            transformation_ids=("tx/zero",),
        ),
    ]
    result = reconstruct_equation(tokens, fallback_text="x2")

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.source_references == ("span/x", "span/two")
    assert result.transformation_ids == ("tx/zero",)
    assert [token["token_index"] for token in result.tokens] == [0, 1]
    assert result.token_ownership[1]["token_index"] == 1
    assert result.to_dict()["node"]["kind"] == "sup"


def test_reconstruction_result_accounts_for_every_token_and_node_provenance():
    tokens = [
        MathToken(text="x", bbox=(0, 0, 5, 5), source_references=("span/x",)),
        MathToken(text="2", bbox=(5, -3, 8, 0), role="super", source_references=("span/two",)),
    ]

    result = reconstruct_equation(tokens)

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.accounting == {
        "input": [0, 1],
        "represented": [0, 1],
        "excluded": [],
        "unresolved": [],
        "partition_valid": True,
    }
    node = result.to_dict()["node"]
    assert node["token_indexes"] == [0, 1]
    assert node["source_references"] == ["span/x", "span/two"]
    assert [row["disposition"] for row in result.token_dispositions] == [
        "represented",
        "represented",
    ]


def test_reconstruction_result_exposes_duplicate_and_unresolved_tokens():
    tokens = [
        MathToken(text="x", bbox=(0, 0, 5, 5)),
        MathToken(text="x", bbox=(0, 0, 5, 5)),
        MathToken(text="?", bbox=(20, 0, 25, 5)),
    ]

    result = reconstruct_equation(
        tokens,
        status=MathReconstructionStatus.UNSUPPORTED,
        unsupported_constructs=("unsupported-token",),
    )

    assert result.status == MathReconstructionStatus.UNSUPPORTED.value
    assert result.accounting["excluded"] == [1]
    assert result.accounting["unresolved"] == [0, 2]
    assert result.accounting["partition_valid"] is True
    assert result.token_dispositions[1]["reason"] == "duplicate_or_whitespace"
    assert result.token_dispositions[0]["reason"] == "no_parser_node_owner"
    assert result.token_dispositions[2]["reason"] == "no_parser_node_owner"


def test_reconstruction_result_does_not_fabricate_parser_success():
    tokens = [MathToken(text="", bbox=(0, 0, 0, 0))]

    result = reconstruct_equation(tokens, fallback_text="unreadable")
    unsupported = reconstruct_equation(
        tokens,
        fallback_text="integral",
        status=MathReconstructionStatus.UNSUPPORTED,
        unsupported_constructs=("integral",),
    )

    assert result.status == MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    assert result.node is None
    assert result.fallback_text == "unreadable"
    assert unsupported.status == MathReconstructionStatus.UNSUPPORTED.value
    assert unsupported.node is None


def test_simple_integral_is_structurally_reconstructed():
    result = reconstruct_equation(
        [
            MathToken(text="∫", bbox=(0, 0, 5, 10)),
            MathToken(text="x", bbox=(6, 0, 11, 10)),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "integral"
    assert result.latex == r"\int x"
    assert result.unsupported_constructs == ()
    assert result.accounting["unresolved"] == []


def test_bounded_sum_is_structurally_reconstructed():
    result = reconstruct_equation(
        [
            MathToken(text="∑", bbox=(0, 0, 5, 10)),
            MathToken(text="i=0", bbox=(0, 10, 12, 18), role="sub"),
            MathToken(text="1", bbox=(0, -8, 5, 0), role="super"),
            MathToken(text="f", bbox=(8, 0, 13, 10)),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "sum"
    assert result.latex == r"\sum_{i=0}^{1}f"
    assert result.accounting["unresolved"] == []


def test_bounded_product_is_structurally_reconstructed():
    result = reconstruct_equation(
        [
            MathToken(text="∏", bbox=(0, 0, 5, 10)),
            MathToken(text="j=1", bbox=(0, 10, 12, 18), role="sub"),
            MathToken(text="n", bbox=(0, -8, 5, 0), role="super"),
            MathToken(text="a", bbox=(8, 0, 13, 10)),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "prod"
    assert result.latex == r"\prod_{j=1}^{n}a"
    assert result.accounting["unresolved"] == []


def test_bounded_limit_literal_is_structurally_reconstructed():
    result = reconstruct_equation(
        [
            MathToken(text="lim", bbox=(0, 0, 12, 10)),
            MathToken(text="x", bbox=(0, 10, 5, 18), role="sub"),
            MathToken(text="→", bbox=(6, 10, 11, 18), role="sub"),
            MathToken(text="0", bbox=(12, 10, 17, 18), role="sub"),
            MathToken(text="f", bbox=(16, 0, 21, 10)),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "limit"
    assert result.latex == r"\lim_{x \to 0}f"
    assert result.accounting["unresolved"] == []


def test_bounded_integral_preserves_nested_matrix_body():
    result = reconstruct_equation(
        [
            MathToken(text="∫", bbox=(0, 0, 5, 10)),
            MathToken(text="[", bbox=(8, 0, 13, 10)),
            MathToken(text="a", bbox=(14, 0, 19, 10)),
            MathToken(text=",", bbox=(20, 0, 25, 10)),
            MathToken(text="b", bbox=(26, 0, 31, 10)),
            MathToken(text=";", bbox=(32, 0, 37, 10)),
            MathToken(text="c", bbox=(38, 0, 43, 10)),
            MathToken(text=",", bbox=(44, 0, 49, 10)),
            MathToken(text="d", bbox=(50, 0, 55, 10)),
            MathToken(text="]", bbox=(56, 0, 61, 10)),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "integral"
    assert result.node.body is not None and result.node.body.kind == "matrix"
    assert result.node.body.token_indexes == (1, 2, 3, 4, 5, 6, 7, 8, 9)
    assert result.accounting["unresolved"] == []


def test_explicit_cases_literal_preserves_condition_expression_pairs():
    result = reconstruct_equation(
        [
            MathToken(text="{", bbox=(0, 0, 5, 10)),
            MathToken(text="x", bbox=(6, 0, 11, 10)),
            MathToken(text=">", bbox=(12, 0, 17, 10)),
            MathToken(text="0", bbox=(18, 0, 23, 10)),
            MathToken(text=":", bbox=(24, 0, 29, 10)),
            MathToken(text="x", bbox=(30, 0, 35, 10)),
            MathToken(text=";", bbox=(36, 0, 41, 10)),
            MathToken(text="otherwise", bbox=(42, 0, 78, 10)),
            MathToken(text=":", bbox=(79, 0, 84, 10)),
            MathToken(text="0", bbox=(85, 0, 90, 10)),
            MathToken(text="}", bbox=(91, 0, 96, 10)),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "cases"
    assert len(result.node.pairs) == 2
    assert result.node.token_indexes == tuple(range(11))
    assert result.accounting["unresolved"] == []


def test_nested_math_preserves_source_references_and_geometry():
    result = reconstruct_equation(
        [
            MathToken(
                text="∫",
                bbox=(10.0, 20.0, 16.0, 32.0),
                source_references=("doc/page/1/span/0",),
            ),
            MathToken(
                text="x",
                bbox=(18.0, 21.0, 24.0, 31.0),
                source_references=("doc/page/1/span/1",),
            ),
        ]
    )

    assert result.node is not None
    assert result.node.source_references == (
        "doc/page/1/span/0",
        "doc/page/1/span/1",
    )
    assert result.node.bbox == (10.0, 20.0, 24.0, 32.0)
    assert result.node.body is not None
    assert result.node.body.bbox == (18.0, 21.0, 24.0, 31.0)


def test_grid_rows_reconstruct_as_multiline_alignment_pairs():
    result = reconstruct_equation(
        [
            MathToken(text="x", bbox=(0, 0, 5, 10), grid_row=0),
            MathToken(text="=", bbox=(6, 0, 11, 10), grid_row=0),
            MathToken(text="1", bbox=(12, 0, 17, 10), grid_row=0),
            MathToken(text="y", bbox=(0, 20, 5, 30), grid_row=1),
            MathToken(text="=", bbox=(6, 20, 11, 30), grid_row=1),
            MathToken(text="2", bbox=(12, 20, 17, 30), grid_row=1),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "multiline"
    assert len(result.node.pairs) == 2
    assert result.node.to_latex() == r"\begin{aligned}x & = 1 \\y & = 2\end{aligned}"
    assert result.accounting["unresolved"] == []


def test_explicit_system_literal_preserves_equation_rows():
    result = reconstruct_equation(
        [
            MathToken(text="{", bbox=(0, 0, 5, 10)),
            MathToken(text="x", bbox=(6, 0, 11, 10)),
            MathToken(text="=", bbox=(12, 0, 17, 10)),
            MathToken(text="1", bbox=(18, 0, 23, 10)),
            MathToken(text=";", bbox=(24, 0, 29, 10)),
            MathToken(text="y", bbox=(30, 0, 35, 10)),
            MathToken(text="=", bbox=(36, 0, 41, 10)),
            MathToken(text="2", bbox=(42, 0, 47, 10)),
            MathToken(text="}", bbox=(48, 0, 53, 10)),
        ]
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "system"
    assert result.node.to_latex() == r"\begin{aligned}x & = 1 \\y & = 2\end{aligned}"
    assert result.node.token_indexes == tuple(range(9))
    assert result.accounting["unresolved"] == []


def test_bounded_operator_uses_same_result_for_inline_emission():
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line

    line = Line(
        spans=[
            Span(text=text, bbox=(index * 8.0, 0.0, index * 8.0 + 6.0, 10.0))
            for index, text in enumerate(("∫", "x"))
        ],
        bbox=(0.0, 0.0, 20.0, 10.0),
        is_display_math=False,
    )

    assert _equation_latex(line) == r"\int x"
    assert line.math_reconstruction is not None
    assert line.math_reconstruction["node"]["kind"] == "integral"


def test_bounded_operator_flows_through_table_cell_emission():
    from learning_platform.pipeline.document.emit import _table_node
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
    )
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    header = Line(
        spans=[Span(text="Expression", bbox=(0.0, 0.0, 50.0, 10.0))],
        bbox=(0.0, 0.0, 50.0, 10.0),
    )
    equation = Line(
        spans=[
            Span(text=text, bbox=(index * 8.0, 20.0, index * 8.0 + 6.0, 30.0))
            for index, text in enumerate(("∫", "x", "=", "y"))
        ],
        bbox=(0.0, 20.0, 35.0, 30.0),
        is_display_math=True,
    )
    block = Block(
        kind=BlockKind.TABLE,
        table_rows=2,
        table_cols=1,
        table_cells=[["Expression"], ["∫x=y"]],
        table_cell_lines=[[[header]], [[equation]]],
        bbox=(0.0, 0.0, 50.0, 30.0),
    )
    block.table_topology = topology_from_legacy_grid(
        block.table_cells,
        row_count=2,
        column_count=1,
    ).to_dict()
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[Column(x0=0.0, x1=100.0, blocks=[block])],
    )

    node = _table_node(layout, block, "table", True, 0)
    cell = node["content"]["rows"][0]["cells"][0]

    assert cell["metadata"]["latex"] == r"\int x = y"
    assert cell["content"][0]["metadata"]["math"] is True


def test_reconstruction_result_statuses_are_validated():
    assert MathReconstructionResult(status="extraction_failure").status == "extraction_failure"

    try:
        MathReconstructionResult(status="success")
    except ValueError as exc:
        assert "unsupported math reconstruction status" in str(exc)
    else:
        raise AssertionError("invalid status must be rejected")


def test_reconstruction_serialization_is_deterministic():
    tokens = [MathToken(text="a", bbox=(0, 0, 5, 5), source_references=("span/a",))]
    first = reconstruct_equation(tokens).to_json()
    second = reconstruct_equation(tokens).to_json()

    assert first == second


def test_emitter_reuses_one_cached_reconstruction_for_latex_and_metadata():
    from learning_platform.pipeline.document.emit import (
        _equation_latex,
        _math_reconstruction_metadata,
    )
    from learning_platform.pipeline.document.models import Line, Span

    line = Line(
        spans=[
            Span(text="x", bbox=(0, 0, 5, 5), size=12.0),
            Span(text="2", bbox=(5, -3, 8, 0), size=7.0, script_role="super"),
        ],
        bbox=(0, -3, 8, 5),
        is_display_math=True,
    )

    latex = _equation_latex(line)
    metadata = _math_reconstruction_metadata(line)

    assert latex == metadata["latex"]
    assert metadata["status"] == MathReconstructionStatus.RECONSTRUCTED.value
    assert metadata["accounting"]["partition_valid"] is True
    assert metadata["node"]["token_indexes"] == [0, 1]


def test_matrix_and_determinant_nodes_preserve_rectangular_structure():
    matrix = MathNode(
        kind="matrix",
        matrix_rows=(
            (MathNode(kind="atom", text="a"), MathNode(kind="atom", text="b")),
            (
                MathNode(kind="atom", text="c"),
                MathNode(
                    kind="frac",
                    kids=[
                        MathNode(kind="atom", text="d"),
                        MathNode(kind="atom", text="e"),
                    ],
                ),
            ),
        ),
    )
    determinant = MathNode(kind="det", matrix_rows=matrix.matrix_rows)

    assert matrix.validate_structure() == ()
    assert determinant.validate_structure() == ()
    assert matrix.to_latex() == r"\begin{matrix}a & b \\c & \frac{d}{e}\end{matrix}"
    assert determinant.to_latex() == r"\begin{vmatrix}a & b \\c & \frac{d}{e}\end{vmatrix}"
    assert matrix.to_dict()["rows"][1][1]["kind"] == "frac"


def test_matrix_nodes_reject_non_rectangular_rows():
    matrix = MathNode(
        kind="matrix",
        matrix_rows=(
            (MathNode(kind="atom", text="a"),),
            (MathNode(kind="atom", text="b"), MathNode(kind="atom", text="c")),
        ),
    )

    assert matrix.validate_structure() == ("matrix_is_not_rectangular",)
    assert matrix.to_latex() == ""


def test_bounded_operator_nodes_preserve_body_and_limits():
    body = MathNode(
        kind="frac",
        kids=[
            MathNode(kind="atom", text="x"),
            MathNode(kind="atom", text="y"),
        ],
    )
    lower = MathNode(kind="atom", text="0")
    upper = MathNode(kind="atom", text="1")

    integral = MathNode(kind="integral", body=body, lower=lower, upper=upper)
    summation = MathNode(
        kind="sum",
        body=MathNode(kind="atom", text="f"),
        lower=MathNode(kind="atom", text="i=0"),
        upper=upper,
    )
    product = MathNode(kind="prod", body=MathNode(kind="atom", text="a"), lower=lower, upper=upper)
    limit = MathNode(kind="limit", body=MathNode(kind="atom", text="f"), lower=lower)

    assert integral.validate_structure() == ()
    assert summation.validate_structure() == ()
    assert product.validate_structure() == ()
    assert limit.validate_structure() == ()
    assert integral.to_latex() == r"\int_{0}^{1}\frac{x}{y}"
    assert summation.to_latex() == r"\sum_{i=0}^{1}f"
    assert product.to_latex() == r"\prod_{0}^{1}a"
    assert limit.to_latex() == r"\lim_{0}f"


def test_bounded_operator_nodes_reject_missing_required_structure():
    assert MathNode(kind="integral").validate_structure() == ("integral_has_no_body",)
    assert MathNode(kind="limit", body=MathNode(kind="atom", text="f")).validate_structure() == (
        "limit_has_no_bound",
    )


def test_cases_and_system_nodes_preserve_pair_relationships():
    cases = MathNode(
        kind="cases",
        pairs=(
            (MathNode(kind="atom", text="x"), MathNode(kind="atom", text="x>0")),
            (MathNode(kind="atom", text="-x"), MathNode(kind="atom", text="x<=0")),
        ),
    )
    system = MathNode(
        kind="system",
        pairs=(
            (MathNode(kind="atom", text="x+y"), MathNode(kind="atom", text="1")),
            (MathNode(kind="atom", text="x-y"), MathNode(kind="atom", text="0")),
        ),
    )

    assert cases.validate_structure() == ()
    assert system.validate_structure() == ()
    assert cases.to_latex() == r"\begin{cases}x & x>0 \\-x & x<=0\end{cases}"
    assert system.to_latex() == r"\begin{aligned}x+y & 1 \\x-y & 0\end{aligned}"
    assert len(cases.to_dict()["pairs"]) == 2


def test_cases_and_system_nodes_reject_missing_pairs():
    assert MathNode(kind="cases").validate_structure() == ("cases_has_no_pairs",)
    assert MathNode(kind="system").validate_structure() == ("system_has_no_pairs",)


def test_multiline_node_preserves_alignment_and_equation_number():
    multiline = MathNode(
        kind="multiline",
        number="12",
        pairs=(
            (MathNode(kind="atom", text="x+y"), MathNode(kind="atom", text="1")),
            (MathNode(kind="atom", text="x-y"), MathNode(kind="atom", text="0")),
        ),
    )

    assert multiline.validate_structure() == ()
    assert multiline.to_latex() == r"\begin{aligned}x+y & 1 \\x-y & 0\end{aligned}\tag{12}"
    assert multiline.to_dict()["number"] == "12"


def test_math_nodes_validate_required_child_relationships():
    invalid = {
        "frac": MathNode(kind="frac", kids=[MathNode(kind="atom", text="n")]),
        "sup": MathNode(kind="sup", kids=[MathNode(kind="atom", text="x")]),
        "sqrt": MathNode(kind="sqrt"),
        "rel": MathNode(kind="rel", text="="),
    }

    for kind, node in invalid.items():
        assert node.validate_structure() == (f"{kind}_has_insufficient_children",)


def test_structural_children_retain_token_ownership_and_provenance():
    from learning_platform.pipeline.document.math_reconstruction import _annotate_tree

    tokens = tuple(
        MathToken(
            text=text,
            bbox=(index * 10.0, 0.0, index * 10.0 + 5.0, 10.0),
            source_references=(f"span/{index}",),
            source_index=index,
        )
        for index, text in enumerate(("a", "b", "c", "d"))
    )
    matrix = MathNode(
        kind="matrix",
        matrix_rows=(
            (
                MathNode(kind="atom", text="a", token_indexes=(0,)),
                MathNode(kind="atom", text="b", token_indexes=(1,)),
            ),
            (
                MathNode(kind="atom", text="c", token_indexes=(2,)),
                MathNode(kind="atom", text="d", token_indexes=(3,)),
            ),
        ),
    )

    owned = _annotate_tree(matrix, tokens)

    assert owned == (0, 1, 2, 3)
    assert matrix.token_indexes == (0, 1, 2, 3)
    assert matrix.source_references == ("span/0", "span/1", "span/2", "span/3")
    assert matrix.bbox == (0.0, 0.0, 35.0, 10.0)


def test_explicit_matrix_literal_parser_preserves_separator_ownership():
    tokens = [
        MathToken(text=text, bbox=(index * 5.0, 0.0, index * 5.0 + 4.0, 8.0))
        for index, text in enumerate(("[", "a", ",", "b", ";", "c", ",", "d", "]"))
    ]

    result = reconstruct_equation(tokens)

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None and result.node.kind == "matrix"
    assert result.accounting["unresolved"] == []
    assert result.node.owned_token_indexes == (0, 2, 4, 6, 8)
    assert result.node.node_path == "root"
    assert result.latex == r"\begin{matrix}a & b \\c & d\end{matrix}"


def test_explicit_matrix_literal_flows_through_emitter_reconstruction():
    from learning_platform.pipeline.document.emit import (
        _equation_latex,
        _math_reconstruction_metadata,
    )
    from learning_platform.pipeline.document.models import Line, Span

    line = Line(
        spans=[
            Span(text=text, bbox=(index * 5.0, 0.0, index * 5.0 + 4.0, 8.0))
            for index, text in enumerate(("[", "a", ",", "b", ";", "c", ",", "d", "]"))
        ],
        bbox=(0.0, 0.0, 50.0, 8.0),
        is_display_math=True,
    )

    latex = _equation_latex(line)
    metadata = _math_reconstruction_metadata(line)

    assert latex == r"\begin{matrix}a & b \\c & d\end{matrix}"
    assert metadata["status"] == MathReconstructionStatus.RECONSTRUCTED.value
    assert metadata["node"]["kind"] == "matrix"
    assert metadata["accounting"]["unresolved"] == []


def test_invalid_structural_node_becomes_preserved_unresolved():
    from unittest.mock import patch

    invalid = MathNode(kind="matrix")
    token = MathToken(text="x", bbox=(0.0, 0.0, 5.0, 8.0))

    with patch(
        "learning_platform.pipeline.document.math_reconstruction.parse_equation",
        return_value=invalid,
    ):
        result = reconstruct_equation([token])

    assert result.status == MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    assert result.node is None
    assert "matrix_has_no_rows" in result.diagnostics


def test_math_depth_limit_preserves_explicit_unresolved_outcome():
    from unittest.mock import patch

    nested = MathNode(
        kind="frac",
        kids=[
            MathNode(kind="atom", text="n"),
            MathNode(
                kind="frac",
                kids=[
                    MathNode(kind="atom", text="a"),
                    MathNode(kind="atom", text="b"),
                ],
            ),
        ],
    )
    token = MathToken(text="x", bbox=(0.0, 0.0, 5.0, 8.0))

    with patch(
        "learning_platform.pipeline.document.math_reconstruction.parse_equation",
        return_value=nested,
    ):
        result = reconstruct_equation([token], max_depth=1)

    assert result.status == MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    assert result.node is None
    assert "math_depth_limit_exceeded" in result.diagnostics

def test_parser_native_ownership_does_not_guess_duplicate_text_by_order():
    tokens = [
        MathToken(text="x", bbox=(0, 0, 5, 8), source_references=("span/first",)),
        MathToken(text="+", bbox=(6, 0, 10, 8), source_references=("span/plus",)),
        MathToken(text="x", bbox=(11, 0, 16, 8), source_references=("span/second",)),
    ]

    result = reconstruct_equation(tokens)

    assert result.node is not None
    assert result.node.token_indexes == (0, 1, 2)
    term_nodes = result.node.kids
    assert [term.token_indexes for term in term_nodes] == [(0,), (1, 2)]
    assert result.token_dispositions == (
        {"token_index": 0, "disposition": "represented", "reason": "parser_node_ownership"},
        {"token_index": 1, "disposition": "represented", "reason": "parser_node_ownership"},
        {"token_index": 2, "disposition": "represented", "reason": "parser_node_ownership"},
    )
    assert result.node.source_references == ("span/first", "span/plus", "span/second")
    assert result.node.node_path == "root"
    assert result.token_ownership[0]["owner_node_paths"] == ["root/children/0/children/0"]
    assert result.token_ownership[1]["owner_node_paths"] == ["root/children/1"]
    assert result.token_ownership[2]["owner_node_paths"] == ["root/children/1/children/0"]


def test_parser_native_ownership_marks_unconsumed_tokens_unresolved():
    from learning_platform.pipeline.document.math_reconstruction import _annotate_tree

    tokens = (
        MathToken(text="x", bbox=(0, 0, 5, 8), source_references=("span/x",)),
        MathToken(text="?", bbox=(6, 0, 10, 8), source_references=("span/question",)),
    )
    tokens[0].source_index = 0
    tokens[1].source_index = 1
    node = MathNode(kind="atom", text="x", token_indexes=(0,))

    _annotate_tree(node, tokens)

    assert node.token_indexes == (0,)
    assert node.source_references == ("span/x",)

def test_parser_native_ownership_covers_fraction_and_script_operators():
    fraction = reconstruct_equation(
        [
            MathToken(text="a", bbox=(0, 0, 5, 8), source_references=("span/a",)),
            MathToken(text="/", bbox=(6, 0, 10, 8), source_references=("span/slash",)),
            MathToken(text="b", bbox=(11, 0, 16, 8), source_references=("span/b",)),
        ]
    )
    assert fraction.node is not None and fraction.node.kind == "frac"
    assert fraction.node.token_indexes == (0, 1, 2)
    assert fraction.node.kids[0].token_indexes == (0,)
    assert fraction.node.kids[1].token_indexes == (2,)
    assert fraction.accounting["unresolved"] == []

    scripted = reconstruct_equation(
        [
            MathToken(text="v", bbox=(0, 0, 6, 8), source_references=("span/v",)),
            MathToken(
                text="0",
                bbox=(6, 5, 10, 11),
                role="sub",
                source_references=("span/zero",),
            ),
        ]
    )
    assert scripted.node is not None
    assert scripted.node.token_indexes == (0, 1)
    assert scripted.accounting["unresolved"] == []


def test_unowned_parser_output_is_not_repaired_by_post_parse_text_matching():
    from unittest.mock import patch

    token = MathToken(
        text="x",
        bbox=(0, 0, 5, 8),
        source_references=("span/x",),
    )
    unowned = MathNode(kind="atom", text="x")

    with patch(
        "learning_platform.pipeline.document.math_reconstruction.parse_equation",
        return_value=unowned,
    ):
        result = reconstruct_equation([token])

    assert result.node is not None
    assert result.node.token_indexes == ()
    assert result.node.source_references == ()
    assert result.accounting["represented"] == []
    assert result.accounting["unresolved"] == [0]
    assert result.status == MathReconstructionStatus.PARTIALLY_RECONSTRUCTED.value


def test_tokenize_preserves_native_character_provenance_per_token():
    from learning_platform.pipeline.document.models import Span, SpanProvenance

    span = Span(
        text="x+1",
        bbox=(0.0, 0.0, 30.0, 10.0),
        size=10.0,
        provenance=SpanProvenance(source_reference="doc/page/1/span/0@capture"),
        character_boxes=[
            {"text": "x", "bbox": (0.0, 0.0, 10.0, 10.0), "source_reference": "doc/page/1/char/0@capture"},
            {"text": "+", "bbox": (10.0, 0.0, 20.0, 10.0), "source_reference": "doc/page/1/char/1@capture"},
            {"text": "1", "bbox": (20.0, 0.0, 30.0, 10.0), "source_reference": "doc/page/1/char/2@capture"},
        ],
    )
    tokens = tokenize([span])
    assert [token.text for token in tokens] == ["x", "+", "1"]
    assert [token.character_source_references for token in tokens] == [
        ("doc/page/1/char/0@capture",),
        ("doc/page/1/char/1@capture",),
        ("doc/page/1/char/2@capture",),
    ]
    assert all(token.geometry_authority == "native_character" for token in tokens)
    assert all(token.source_references[0] == "doc/page/1/span/0@capture" for token in tokens)


def test_runner_capture_populates_character_provenance_for_math_tokens(tmp_path):
    import pymupdf

    from learning_platform.pipeline.document.runner import extract_page_layout

    document = pymupdf.open()
    page = document.new_page(width=200, height=100)
    page.insert_text((30, 50), "x + 1", fontsize=18)
    pdf_path = tmp_path / "character-capture.pdf"
    document.save(pdf_path)
    document.close()
    with pymupdf.open(pdf_path) as captured_document:
        layout, _history = extract_page_layout(captured_document[0], str(pdf_path))
    spans = [
        span for block in layout.blocks_in_order()
        for line in block.lines for span in line.spans if span.text.strip()
    ]
    captured = [span for span in spans if span.character_boxes]
    assert captured, "runner capture must preserve RawCharacter references and geometry"
    tokens = tokenize(captured)
    assert tokens
    assert any(token.character_source_references for token in tokens)
    assert all(
        "/page/1/" in reference and "@" in reference
        for token in tokens for reference in token.character_source_references
    )


def test_compound_single_glyph_nodes_have_one_direct_token_owner():
    for glyph, expected_kind in (("v⃗", "vec"), ("x̄", "bar")):
        result = reconstruct_equation([
            MathToken(
                text=glyph,
                bbox=(0, 0, 10, 10),
                source_references=(f"span/{expected_kind}",),
            )
        ])
        assert result.node is not None
        assert result.node.kind == expected_kind
        assert result.node.token_indexes == (0,)
        assert result.token_ownership[0]["owner_node_paths"] == ["root"]
        assert result.accounting["unresolved"] == []
