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


def tk(text, x0, y0=100.0, x1=None, y1=112.0, size=10.0, role="none",
      cancelled=False):
    return MathToken(text=text, bbox=(x0, y0, x1 if x1 is not None else x0 + 8.0, y1),
                     size=size, role=role, cancelled=cancelled).classify()


def test_tokenize_splits_relations_and_parens():
    toks = tokenize([{"text": "K=(mv)", "bbox": (0, 100, 80, 112), "size": 10.0}])
    assert [t.text for t in toks] == ["K", "=", "(", "mv", ")"]
    assert toks[0].role_kind == "operand"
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
        transformations=[TransformationRecord(
            transformation_id="tx/display",
            source_reference="doc/page/1/span/0@capture",
            transformation_type="glyph_mapping",
            original_value="x",
            resulting_value="x",
            reason="test",
            algorithm="test",
            algorithm_version="1",
        )],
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
    toks = tokenize([
        {"text": "N", "bbox": (0, 100, 6, 112), "size": 10.0},
        {"text": "-", "bbox": (6.5, 100, 9.5, 112), "size": 10.0},
        {"text": "m", "bbox": (10, 100, 16, 112), "size": 10.0},
    ])
    assert [t.text for t in toks] == ["N-m"]


def test_lock_parens_atomic_groups():
    toks = [tk("(" , 0.0), tk("a", 8.0), tk("+", 16.0), tk("b", 24.0),
            tk(")", 32.0), tk("/", 40.0), tk("c", 48.0)]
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
    toks = [tk("m", 10.0, 100.0, 15.0, 106.0, size=6.0, role="super"),
            tk("s", 10.0, 107.0, 15.0, 113.0, size=6.0, role="sub")]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "\\frac{m}{s}"


def test_bar_frac_with_subscript_base():
    toks = [tk("v", 0.0, 100.0, 8.0, 112.0),
            tk("o", 9.0, 106.0, 13.0, 113.0, size=6.0),
            tk("+", 15.0, 100.0, 21.0, 112.0),
            tk("v", 23.0, 100.0, 29.0, 112.0),
            tk("2", 10.0, 118.0, 16.0, 130.0)]
    bars = [(0.0, 113.5, 30.0, 0.5)]
    node = parse_equation(toks, bars=bars)
    assert node is not None
    assert node.to_latex() == "\\frac{v_{o}+v}{2}"


def test_slash_frac_stacked():
    toks = [tk("1", 0.0, 94.0, 8.0, 106.0), tk("/", 14.0),
            tk("2", 20.0, 107.0, 28.0, 119.0)]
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
    toks = [tk("v", 0.0, 100.0, 8.0, 112.0),
            tk("0", 9.0, 106.0, 13.0, 113.0, size=6.0)]
    bound = attach_scripts(toks)
    assert bound.get(0) == [1]


def test_script_cluster_renders_flat():
    toks = [tk("1", 0.0, 100.0, 8.0, 112.0),
            tk("-", 9.0, 94.0, 15.0, 100.0, size=6.4),
            tk("7", 11.0, 94.0, 17.0, 100.0, size=6.4),
            tk("x", 24.0, 100.0, 32.0, 112.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "1^{-7} x"


def test_closer_owns_trailing_script():
    toks = [tk("(", 0.0), tk("t", 6.0), tk(")", 12.0, 100.0, 18.0, 112.0),
            tk("2", 19.0, 94.0, 23.0, 100.0, size=6.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "(t)^{2}"


def test_orphan_operator_renders_literally():
    toks = [tk("t", 0.0), tk("/", 8.0), tk("-", 16.0), tk("=", 24.0),
            tk("2", 32.0)]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "t / - = 2"


def test_markers_never_form_halves():
    toks = [tk("2", 0.0, 100.0, 8.0, 106.0, size=6.0, role="super"),
            tk("o", 0.0, 107.0, 8.0, 113.0, size=6.0, role="sub")]
    toks[1].marker = True
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "2 o"



def test_explicit_times_renders_not_dropped():
    toks = [tk("5.79", 0.0), tk("×", 40.0), tk("10", 48.0),
            tk("10", 60.0, 94.0, 66.0, 100.0, size=6.0, role="super")]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "5.79 \\times 10^{10}"


def test_role_proven_fragments_bind_by_order():
    # Split style runs ('a'+'ve'+'.') with no geometric base in reach:
    # role proof binds to the nearest left plain token, fragments tile
    # by token order into one subscript.
    toks = [tk("v", 0.0), tk("a", 9.0, 106.0, 13.0, 113.0, size=6.0, role="sub"),
            tk("ve", 30.0, 106.0, 38.0, 113.0, size=6.0, role="sub"),
            tk(".", 39.0, 106.0, 41.0, 113.0, size=6.0, role="sub")]
    bound = attach_scripts(toks)
    assert bound.get(0) == [1, 2, 3]
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "v_{ave.}"


def test_size_guessed_ink_keeps_strict_gates():
    # No role proof and no base in reach: still unbound (no fallback).
    toks = [tk("v", 0.0),
            tk("x", 100.0, 106.0, 108.0, 113.0, size=6.0)]
    assert attach_scripts(toks) == {}


def test_fallback_never_crosses_operator_boundary():
    toks = [tk("t", 0.0), tk("=", 20.0),
            tk("1", 200.0, 106.0, 208.0, 113.0, size=6.0, role="super")]
    assert attach_scripts(toks) == {}
    toks = [tk("t", 0.0), tk("/", 20.0),
            tk("2", 200.0, 106.0, 208.0, 113.0, size=6.0, role="sub")]
    assert attach_scripts(toks) == {}


def test_ladder_same_size_scripts_stack_into_tower():
    # Tower (super-on-super, same size): the upper script binds the
    # lower one and path compression re-roots both onto the base —
    # flat same-side cluster, legacy parity, nothing dropped.
    toks = [tk("e", 0.0, 100.0, 9.0, 112.0, size=12.0),
            tk("x", 10.0, 92.0, 17.0, 100.0, size=8.0, role="super"),
            tk("2", 14.0, 86.0, 19.0, 93.0, size=8.0, role="super")]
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
    toks = [tk("a", 0.0, 100.0, 8.0, 112.0, size=10.0),
            tk("b", 9.0, 100.0, 17.0, 112.0, size=10.0, role="super")]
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
    toks = tokenize([
        {"text": "m", "bbox": (0, 100, 8, 112), "size": 10.0},
        {"text": "··", "bbox": (8, 100, 16, 112), "size": 10.0},
        {"text": "s", "bbox": (16, 100, 24, 112), "size": 10.0},
    ])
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
    toks = [tk("3", 0.0, 100.0, 10.0, 112.0),
            tk("1", 22.0, 88.0, 28.0, 98.0, size=6.0, role="super"),
            tk("2", 22.0, 104.0, 28.0, 114.0, size=6.0, role="sub")]
    bound = attach_scripts([t for t in toks])
    assert bound.get(0, []) == []
    assert all(i not in (1, 2) for v in bound.values() for i in v)
    fresh = [tk("3", 0.0, 100.0, 10.0, 112.0),
             tk("1", 22.0, 88.0, 28.0, 98.0, size=6.0, role="super"),
             tk("2", 22.0, 104.0, 28.0, 114.0, size=6.0, role="sub")]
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
    toks = [tk("3", 0.0, 100.0, 10.0, 112.0),
            tk("1", 22.0, 100.0, 28.0, 112.0),
            tk("/", 30.0, 100.0, 34.0, 112.0),
            tk("2", 36.0, 100.0, 42.0, 112.0)]
    bound = attach_scripts([t for t in toks])
    assert bound == {}
    node = parse_equation(toks, bars=[])
    assert node is not None
    assert node.to_latex() == "3 1 / 2"

    half_x = [tk("1", 0.0, 100.0, 6.0, 112.0),
              tk("/", 8.0, 100.0, 12.0, 112.0),
              tk("2", 14.0, 100.0, 20.0, 112.0),
              tk("x", 26.0, 100.0, 34.0, 112.0)]
    bound2 = attach_scripts([t for t in half_x])
    assert bound2 == {}
    node2 = parse_equation(half_x, bars=[])
    assert node2 is not None
    assert node2.to_latex() == "1 / 2 x"


def test_math_node_serializes_nested_children_in_order():
    node = MathNode(
        kind="frac",
        kids=[
            MathNode(kind="sup", kids=[MathNode(kind="atom", text="x"),
                                         MathNode(kind="atom", text="2")]),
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
        MathToken(text="2", bbox=(5, -3, 8, 0), role="super",
                  source_references=("span/two",), transformation_ids=("tx/zero",)),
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
        MathToken(text="2", bbox=(5, -3, 8, 0), role="super",
                  source_references=("span/two",)),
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
        "represented", "represented",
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
        tokens, fallback_text="integral", status=MathReconstructionStatus.UNSUPPORTED,
        unsupported_constructs=("integral",),
    )

    assert result.status == MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    assert result.node is None
    assert result.fallback_text == "unreadable"
    assert unsupported.status == MathReconstructionStatus.UNSUPPORTED.value
    assert unsupported.node is None


def test_advanced_integral_is_explicitly_unsupported():
    result = reconstruct_equation([
        MathToken(text="∫", bbox=(0, 0, 5, 10)),
        MathToken(text="x", bbox=(6, 0, 11, 10)),
    ])

    assert result.status == MathReconstructionStatus.UNSUPPORTED.value
    assert result.node is None
    assert result.latex == ""
    assert result.unsupported_constructs == ("∫",)
    assert result.accounting["unresolved"] == [0, 1]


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
