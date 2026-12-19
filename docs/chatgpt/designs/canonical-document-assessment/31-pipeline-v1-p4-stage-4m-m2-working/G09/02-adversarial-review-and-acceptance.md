# G09 — adversarial review, worked attacks and acceptance

This document is subordinate to [01 — accent marker and base-hypothesis contract](01-accent-hypothesis-contract.md). It records the adversarial review, concrete algorithm sketches, representative behavioral tests and closure conditions for the bounded G09 design.

## 1. Adversarial review

### A. Nearest-glyph attachment is unsound

**Attack:** a wide accent spans multiple glyphs and whitespace. A nearest-glyph rule attaches it to one character even though a composite expression is a plausible base.

**Correction:** enumerate every source-valid Expression root with a matching exact owner-scoped geometry pair. Preserve single-token, grouped-expression and composite-root alternatives. Store per-character overlap/clearance vectors; never select by nearest distance or span ratio.

### B. An accent child cannot be a bare token

**Attack:** the shared accent schema requires exactly one Expression child, but the current candidate builder calls parse_notation_tokens with allow_single_atom_operands left at its False default. A single-letter base is therefore not guaranteed to have a grammar Expression root. Passing the token directly violates the schema; inventing an unregistered Expression wrapper violates the synthesis registry.

**Correction:** prefer all existing grammar Expression roots. Only when none exists, use the registered m2.expression.atomic_source_token.v1 leaf: one source-synthesis Expression with one identifier token reference, exact one-codepoint/source/owner validation, and no standalone family acceptance. The accent structure itself uses the existing m2.accent.attachment_hypothesis.v1 rule. No token or grammar production is synthesized.

### B. A line is not an accent classifier

**Attack:** one horizontal line can be an overline, fraction bar, radical vinculum, minus, underline, table border or decorative rule.

**Correction:** keep G07's relationship evidence neutral. The shared marker-role path may retain competing roles. Primitive kind, width, paint, length and orientation do not select one semantic role.

### C. Drawing owner attribution is a hard boundary

**Attack:** a line falls inside a paragraph/table-cell region or is near a glyph, so the resolver assigns it to that owner.

**Correction:** require exact canonical owner attribution from the G05 contract and exact parent/primitive source linkage from G07. Region-only and page-root fallback evidence is not canonical owner proof. An unowned drawing becomes a G05 local blocker; it is not silently ignored or accepted as an accent.

### D. Unicode normalization corrupts evidence

**Attack:** normalize e + U+0301 into a precomposed character. The codepoint offset changes and the original source sequence disappears.

**Correction:** preserve the two current tokens and their exact source-span ranges. The marker codepoint offset is local to the separate marker token; the base token remains unchanged. No normalization/resegmentation, non-consuming marker role, immutable source observations and source digests.

### E. Separate combining marker token is mistaken for source loss

**Attack:** the current tokenizer emits a base token and a separate unknown-class combining-mark token. The grammar has no accent production, so the marker token remains in `unconsumed_token_ids`. A downstream implementation either discards it, changes the grammar candidate to recognized, or counts it as a second consuming leaf.

**Correction:** retain the grammar-stage disposition unchanged. The source-synthesis accent hypothesis references the separate marker token through one non-consuming marker role; the base token is the only consuming leaf. The final joint/artifact source accounting must include both token/observation references and account the marker exactly once. No synthetic token or tokenizer change is permitted.

### F. Cubic bounds are mistaken for curve geometry

**Attack:** use the control-point envelope as if it were the actual path, infer path length/tangent/curvature, and classify a hat/tilde.

**Correction:** retain bounds basis and exact provider points. A control-point envelope is conservative. No exact curve feature is emitted unless a separately specified exact measurement exists.

### G. Shape is confused with mathematical meaning

**Attack:** infer mean from a wide overline, vector from an arrow, derivative from a dot, or unit vector from a short arrow.

**Correction:** shape alternatives and semantic interpretations remain separate. The count of covered glyphs is not a meaning rule. Context can constrain interpretation alternatives only through existing source-backed evidence.

### H. Missing geometry becomes a zero measurement

**Attack:** a missing bounds/scale is filled with zero or a global default; the resulting score appears strong.

**Correction:** nullable finite values with explicit unavailability reason, frame, unit and provenance. No zero substitution, page-wide fallback, or invented em.

### I. Truncated enumeration becomes false uniqueness

**Attack:** candidate budget emits one base, then exhausts; the resolver reports a unique attachment.

**Correction:** complete/incomplete enumeration report is a prerequisite for acceptance and uniqueness. Retain emitted hypotheses and exact unprocessed pairs; any incomplete search prohibits unique output.

### J. TeX macro tokens are fabricated

**Attack:** combine punctuation token "\\" and following alphabetic token "hat" into a synthetic marker despite current tokenizer/grammar not defining this source boundary.

**Correction:** TeX control words and standalone punctuation markers are excluded from V1. Preserve \`\\hat\` and \`\\bar\` as unconsumed source. Exact allow-listed Unicode combining-mark tokens are the narrow exception: the existing tokenizer emits them separately, and they are admitted only with exact source-span adjacency to a one-codepoint base token.

## 2. Repository-aligned algorithm sketch

The following is an implementation sketch for the existing resolver/hypothesis layer. It does not claim the proposed shared types or G03/G07 runtime extensions already exist.

~~~python
def enumerate_native_accent_hypotheses(
    marker,
    expression_roots,
    owner_scoped_pairs,
    budget,
    feature_builder,
):
    if marker.owner_basis != "canonical_source_address":
        return (), "unresolved_owner_scope"

    paired_text_ids = set()
    for pair in owner_scoped_pairs:
        if pair.source_observation_id == marker.observation_id:
            paired_text_ids.add(pair.target_observation_id)
        elif pair.target_observation_id == marker.observation_id:
            paired_text_ids.add(pair.source_observation_id)

    emitted = []
    for base in sorted(expression_roots, key=lambda item: item.root_id):
        if (
            base.owner_path != marker.owner_path
            or base.page_number != marker.page_number
            or base.coordinate_space != marker.coordinate_space
        ):
            continue

        descendant_chars = set(
            base.descendant_text_character_observation_ids
        )
        if not descendant_chars.intersection(paired_text_ids):
            continue

        budget.compare(marker.observation_id, base.root_id)
        features = feature_builder(marker, base)
        for shape_label in sorted(features.shape_alternatives):
            budget.emit(marker.observation_id, base.root_id)
            emitted.append(
                make_source_synthesis_accent_hypothesis(
                    marker=marker,
                    base_expression=base,
                    shape_label=shape_label,
                    features=features,
                    synthesis_rule_id="m2.accent.attachment_hypothesis.v1",
                )
            )

    return tuple(emitted), budget.report()
~~~

The production implementation must additionally validate exact parent drawing linkage, both directed pair IDs, source-token/claim coverage, partial Expression roots, G05 blockers, coordinate-frame capability, stable identity payloads and report completeness. The sketch deliberately does not implement a shape classifier.

### 2.1 Signed interval calculation

A shared pure helper should calculate interval separation/overlap without an empirical cutoff:

~~~python
import math


def signed_interval_gap(
    marker: tuple[float, float],
    base: tuple[float, float],
) -> float:
    m0, m1 = marker
    b0, b1 = base
    if not all(math.isfinite(value) for value in (m0, m1, b0, b1)):
        raise ValueError("interval endpoints must be finite")
    if m1 < m0 or b1 < b0:
        raise ValueError("interval endpoints must be ordered")
    if m1 < b0:
        return b0 - m1
    if b1 < m0:
        return m0 - b1
    overlap = min(m1, b1) - max(m0, b0)
    return -overlap
~~~

The sign convention is positive for separated intervals, zero for touching intervals, and negative for overlap. Apply it to the declared common local normal frame. It is a measurement only; no threshold or decision effect is implied.

## 3. Worked numerical attacks

### 3.1 Wide overline over AB

Base glyph A: u=[10,16], v=[12,22].  
Base glyph B: u=[18,24], v=[12,22].  
Marker: u=[8,26], v=[8,10].

The marker has normal gap 2, along span 18, composite base span 14, span ratio 1.286, and 2-unit overhang on each side. Per-character along overlap is 6 for A and 6 for B. A local scale of 10 gives normalized gap 0.2.

**Required outcome:** retain A-only and AB composite roots if both are source-valid and have exact owner-scoped pairs. No nearest, width-ratio or overlap winner.

### 3.2 Arrow crossing a neighboring glyph

Marker span u=[8,30]. Composite AB span=[10,24]. Neighbor C span=[28,34]. The marker overlaps AB by 14 units and C by 2 units.

**Required outcome:** preserve AB and ABC hypotheses if both roots are source-valid. A nearest-neighbor rule may attach to C or truncate the nucleus; the geometry does not justify that choice.

### 3.3 Identical line, incompatible semantics

The same horizontal segment and paint can represent an overline, fraction bar, radical vinculum, minus, underline, table border or decoration. Even perfect line geometry cannot distinguish these semantic roles.

**Required outcome:** keep the source-neutral observation and all eligible role alternatives. No semantic selection is made by the primitive measurement.

### 3.4 Unicode normalization attack

Input source sequence is base token \`e\` followed by a separate marker token \`\\u0301\`. The marker-token range is [0,1), and the base projection is the unchanged base token \`e\`.

**Required outcome:** the ordered source observations remain \`e\\u0301\`, not precomposed \`é\`. The marker token is non-consuming; the base token is the only consuming leaf.

## 4. Representative behavioral tests

These are required test contracts. The fixture helper must build a PageSpatialMap and NotationRelationshipGraph and call the existing build_notation_candidate_set; it must not implement a parallel tokenizer. Tests are not authored or executed by this documentation-only amendment.

~~~python
def test_combining_accent_uses_separate_non_consuming_marker_token():
    candidate_set = candidate_set_for_text_fixture("x\u0302")
    base, marker_token = candidate_set.tokens
    assert (base.text, marker_token.text) == ("x", "\u0302")
    assert base.token_id != marker_token.token_id
    assert base.source_range_address_id == marker_token.source_range_address_id
    assert base.source_range_end == marker_token.source_range_start
    marker = marker_from_token(marker_token, codepoint_range=(0, 1))
    assert marker.source_token_id == marker_token.token_id
    assert marker.consuming is False
    assert marker.source_observation_id in marker_token.source_observation_ids
    assert base_expression_from_token(base).source_text == "x"


def test_unicode_normalization_is_never_applied():
    candidate_set = candidate_set_for_text_fixture("e\u0301")
    base, marker_token = candidate_set.tokens
    marker = marker_from_token(marker_token, codepoint_range=(0, 1))
    assert base.text == "e"
    assert marker_token.text == "\u0301"
    assert marker.original_source_text == "\u0301"
    assert (base.text + marker.original_source_text) == "e\u0301"
    assert (base.text + marker.original_source_text) != "é"


def test_combining_marker_token_remains_grammar_unconsumed_but_is_structurally_accounted():
    candidate_set = candidate_set_for_text_fixture("x\u0302")
    base, marker_token = candidate_set.tokens
    line_candidate = next(
        item for item in candidate_set.candidates
        if marker_token.token_id in item.token_ids
    )
    assert marker_token.token_id in line_candidate.unconsumed_token_ids
    hypothesis = build_unicode_accent_hypothesis(base, marker_token)
    assert hypothesis.marker.source_token_id == marker_token.token_id
    assert hypothesis.marker.consuming is False
    assert hypothesis.base_assignment.expression_source_token_ids == (base.token_id,)
    assert hypothesis.source_token_ids == (base.token_id, marker_token.token_id)


def test_stacked_combining_marks_form_one_ordered_accent_chain():
    candidate_set = candidate_set_for_text_fixture("x\u0302\u0307")
    base, marker_token = candidate_set.tokens
    assert marker_token.text == "\u0302\u0307"
    chain = build_stacked_unicode_accent_chain(base, marker_token)
    assert len(chain) == 2
    assert all(len(item.marker_references) == 1 for item in chain)
    markers = [item.marker_references[0] for item in chain]
    assert [item.source_text_codepoint_range for item in markers] == [(0, 1), (1, 2)]
    assert [item.source_observation_id for item in markers] == list(marker_token.source_observation_ids)
    assert markers[0].source_token_id == markers[1].source_token_id == marker_token.token_id
    assert chain[1].accent_base_expression_id == chain[0].expression_root_id
    assert set(chain[-1].source_token_ids) == {base.token_id, marker_token.token_id}


def test_combining_marker_requires_exact_adjacent_source_range():
    candidate_set = candidate_set_for_text_fixture("x \u0302")
    base, whitespace, marker_token = candidate_set.tokens
    result = build_unicode_accent_hypothesis(base, marker_token)
    assert result.disposition == "unresolved"
    assert result.reason == "source_range_not_adjacent"


def test_multi_character_base_token_is_not_guessed_as_one_glyph():
    candidate_set = candidate_set_for_text_fixture("AB\u0302")
    base, marker_token = candidate_set.tokens
    result = build_unicode_accent_hypothesis(base, marker_token)
    assert result.disposition == "unresolved"
    assert result.reason == "base_token_not_single_codepoint"


def test_accent_uses_registered_rules_and_atomic_base_fallback():
    candidate_set = candidate_set_for_text_fixture("x\\u0302")
    base_token, marker_token = candidate_set.tokens
    assert "m2.accent.attachment_hypothesis.v1" in STRUCTURE_SYNTHESIS_RULES
    assert "m2.expression.atomic_source_token.v1" in STRUCTURE_SYNTHESIS_RULES
    base_expression = build_atomic_source_expression(base_token)
    assert base_expression.structure_kind == "expression"
    assert base_expression.origin_kind == "source_synthesis"
    assert base_expression.synthesis_rule_id == "m2.expression.atomic_source_token.v1"
    assert base_expression.root_production_id is None
    assert base_expression.grammar_root_node_id is None
    assert base_expression.direct_components[0].role == "identifier"
    assert base_expression.direct_components[0].token_id == base_token.token_id
    hypothesis = build_unicode_accent_hypothesis(
        base_token, marker_token, base_expression=base_expression
    )
    assert hypothesis.synthesis_rule_id == "m2.accent.attachment_hypothesis.v1"
    assert hypothesis.direct_components[0].child_hypothesis_id == base_expression.hypothesis_id


def test_wide_overline_keeps_single_and_composite_bases():
    hypotheses = enumerate_for_fixture("overline_AB")
    assert {item.base_root_id for item in hypotheses} == {"root_A", "root_AB"}
    assert all(item.disposition == "candidate" for item in hypotheses)


def test_arrow_crossing_neighbor_does_not_choose_nearest():
    hypotheses = enumerate_for_fixture("arrow_AB_crosses_C")
    assert {item.base_root_id for item in hypotheses} == {"root_AB", "root_ABC"}
    assert no_geometry_only_hypothesis_is_accepted(hypotheses)


def test_unowned_drawing_is_blocker_not_accent():
    result = resolve_fixture("unowned_overline")
    assert result.marker_hypotheses == ()
    assert result.local_blocker.references_exact_drawing_observation
    assert result.disposition == "unresolved"


def test_same_token_marker_is_non_consuming():
    hypothesis = resolve_fixture("combining_circumflex")
    assert hypothesis.consumed_token_ids == ("token_x_hat",)
    assert hypothesis.marker.source_token_id == "token_x_hat"
    assert hypothesis.marker.consuming is False
    assert hypothesis.marker.codepoint_range_not_in_base_projection


def test_budget_exhaustion_never_claims_unique_base():
    result = resolve_fixture("many_candidate_bases", max_emissions=1)
    assert result.enumeration_report.completeness == "incomplete"
    assert result.enumeration_report.unprocessed_pairs
    assert result.disposition not in {"accepted", "unique"}


def test_tex_hat_remains_unconsumed_under_current_grammar():
    result = resolve_fixture(r"\hat x")
    assert result.unconsumed_source_is_preserved
    assert not result.has_accent_structure
~~~

### 4.1 Required native-PDF workflow qualification

Generated fixtures must traverse the normal workflow:

\`PDF → P1 capture → P2 source index → PageSpatialMap → PageLayoutMap/owner attribution → NotationRelationshipGraph → candidate/claim stages → shared hypothesis enumeration → joint reconstruction\`.

Assertions must cover exact source text/codepoints, P2 identity/nested locator, parent drawing context, owner path, coordinate space/frame capability, every eligible base alternative, local blockers, final disposition and incomplete-budget behavior. Unit tests of interval arithmetic or mocked edges alone do not establish workflow correctness.

Required fixture families:

- acute, grave, circumflex, diaeresis, tilde, macron, dot, ring, caron and combining right arrow;
- stacked combining marks and unknown combining codepoints;
- narrow i/j; overline A and AB; widehat over a composite nucleus;
- arrow crossing a neighboring glyph; dot/double-dot; italic correction;
- rotated text and direction-only frame fallback;
- exact-owner vector stroke; unowned/region-only drawing blocker;
- bold heading, table border, fraction-like and radical-like horizontal lines;
- malformed/out-of-range codepoint offsets and incomplete Expression roots;
- candidate-budget comparison/emission exhaustion.

Expected source outcomes must be independently established. Do not use the heuristic being qualified to generate its own gold labels.

## 5. Acceptance matrix

| Requirement | Acceptance condition | Status |
|---|---|---|
| Reuse | Existing P1/P2 observations, G03/G05/G07 contracts, shared marker/structure registry and joint resolver; extend the registered accent rule and add only the restricted atomic Expression leaf rule | SPECIFIED |
| Exact source | Immutable token/observation, exact codepoint range, P2 locator and P3 coverage for consuming text | SPECIFIED |
| Marker ownership | Separate marker token is non-consuming; base token is the sole consuming leaf; marker token remains explicitly accounted at the joint-hypothesis layer | SPECIFIED |
| Base completeness | All source-valid single/group/composite Expression roots retained | SPECIFIED |
| Drawing owner boundary | Exact canonical owner only; G05 local blocker propagated | SPECIFIED; G05 implementation/qualification OPEN |
| Geometry | G03 frame and uncertainty labels; G07 exact parent/primitive context; no semantic score | SPECIFIED; shared runtime work OPEN |
| Shape/meaning separation | No shape-to-meaning inference; no geometry-only acceptance | SPECIFIED |
| Boundedness | Stable order, compare/emit budgets, explicit incomplete report | SPECIFIED |
| Behavioral tests | Unit, component, workflow and generated-native-PDF end-to-end contracts | SPECIFIED; NOT EXECUTED |
| Empirical recognition | Independent human labels, held-out family/construct/owner coverage, predeclared error targets and confidence intervals | OPEN under G16 |
| Application changes | No application source changes in this amendment | OUT OF SCOPE |

## 6. Final adversarial disposition and remaining gates

The design survives the tested conceptual attacks because it never relies on nearest-glyph selection, a primitive-kind classifier, Unicode normalization, region-derived ownership, fabricated geometry, or incomplete-search uniqueness.

**G09 is design-complete for bounded native-PDF accent hypotheses.** This does not mean a drawing-derived accent can be accepted in production. The following remain hard gates:

1. G05's exact drawing-owner association must be implemented and independently tested. Region-only/unattributed drawings remain blockers/context.
2. G03/G07 geometry derivation and owner-scoped pair production must be implemented with their declared coordinate-frame and provider limitations.
3. G16 must provide independent source-bound labels, held-out family/construct/owner coverage, predeclared precision/recall or error targets, confidence intervals, and CI execution before any geometry policy receives a decision effect.
4. Unicode combining syntax acceptance is limited to the explicit versioned allow-list and exact source range. It does not imply a selected mathematical meaning.
5. No OCR, multimodal fusion, standalone TeX marker grammar, canonical composition, application orchestration, or unrelated gap is included.

No application source files were changed and no repository tests were run in this design-only amendment.
