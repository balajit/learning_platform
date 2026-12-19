# G10 — adversarial review and acceptance

**Review target:** G10 contract amendment \`01-radical-scope-contract.md\`.  
**Repository baseline:** \`feat/dev_canonical_model_impl_p4\` at \`3c29b61aa4b94362e6edae9f2ec807d9ee72934e\`.  
**Scope:** design-only. No application source files were modified and no repository tests were run.

## 1. Adversarial findings and corrections

| Attack / defect | Naive implementation failure | Required correction |
|---|---|---|
| Treat \`status="attributed"\` as sufficient | Page-root scope can masquerade as a canonical equation/paragraph owner | Require \`basis="canonical_source_address"\` and exact full owner-path equality |
| Treat nearest \`PageGeometryCandidate\` as complete | A valid radicand/marker pair outside the nearest-neighbor subset disappears | Enumerate from the complete G03 owner-scoped pair contract; page geometry candidates are supporting evidence only |
| Reuse fraction-bar logic | Radical hooks, vincula, minus signs, accents, underlines and table rules are conflated | Keep marker roles as alternatives under the shared marker-reference model; do not promote geometry to semantics |
| Require a visible vinculum | \`√x\` without a drawn rule is rejected despite exact grammar | Vinculum is optional; grammar-root lexical radical remains valid |
| Require radicand bbox containment | Long radicands and normal font metric boxes are rejected | Preserve signed overhang and common-frame extent; no containment gate |
| Weld at 0.15 em | One arbitrary ratio controls a family decision and mixes incompatible units | Retain gap/local-scale and gap/stroke-width separately; neither is a gate |
| Choose nearest/shortest radicand | Composite nuclei and overlapping grammar roots are lost | Enumerate every compatible single, grouped, composite, complete and partial root |
| Infer index from raised geometry | A preceding exponent can be stolen and relabeled as a radical degree | Require exact indexed-radical RHS plus SD06 upper ScriptOperand prerequisite |
| Mutate path to join hook and rule | Original provider evidence and source identity are destroyed | Store separate references to immutable source observations; association is logical only |
| Trust parent by sequence/bounds | Duplicate or reordered drawing payloads can bind a component to the wrong paint context | Resolve exact P2 identity, evidence location, source address and nested index; require exactly one parent |
| Treat missing measurements as zero | Missing stroke width becomes an artificial perfect/zero gap | Nullable finite values with unit, basis, uncertainty and unavailable reason |
| Truncate product after allocation | Large pages allocate unbounded intermediate tuples before cap | Lazy deterministic iteration; charge compare before tuple creation and emit before hypothesis allocation |
| Accept sole geometry candidate | Absence of alternatives is mistaken for semantic certainty | Drawing-only hypotheses remain evidence_only until G16 family qualification and joint constraints pass |
| Let one incomplete upstream stage be hidden | A truncated candidate universe can yield a false unique radical | Completeness is monotonic; any upstream incomplete frontier prohibits accepted/unique output |

All findings above are incorporated into the contract; none remains an unresolved design choice.

## 2. Worked adversarial examples

### 2.1 Overhang is not a rejection

In a common writing frame, let the vinculum interval be \([45,100]\) pt and radicand interval \([40,110]\) pt. The radicand overhangs by 5 pt on the left and 10 pt on the right. With local scale 12 pt, normalized overhang is 0.4167 and 0.8333. Rejecting this candidate because the radicand AABB is not contained by the rule is incorrect.

### 2.2 The same endpoint gap has two different denominators

Let endpoint gap = 1.8 pt, local scale = 12 pt, and captured stroke width = 0.6 pt. Then gap/local-scale = 0.15 and gap/stroke-width = 3.0. The first is not an em measure; the second is not a local-scale measure. Neither can be substituted for the other or used as a weld threshold without independent qualification.

### 2.3 A table rule that happens to overlap text

A horizontal \`l\` component crosses the projection of a text expression. The relationship graph can retain a neutral pair, but the component may be a table border, underline, minus sign, accent, or fraction bar. It is not a radical vinculum until an exact radical hook/radicand structure and independently qualified family evidence support that role. If the owner is page-root or unattributed, it is excluded before role enumeration.

### 2.4 2^3√x

The source grammar can preserve a preceding-power interpretation and an indexed-radical interpretation only if each has its own exact RHS/leaf ownership. If SD06 does not prove the script operand is upper, the indexed form remains unresolved. Geometry proximity cannot repair the missing prerequisite.

### 2.5 Missing stroke width

A disconnected hook and rule have a measured endpoint gap of 2 pt, but the parent drawing has no valid stroke width. Emit \`endpoint_gap_pt=2\`, \`endpoint_gap_over_local_scale\` only if local scale exists, and \`endpoint_gap_over_stroke_width=None\` with unavailable reason. Do not use font size, line bbox height, or zero.

## 3. Representative executable test contracts

These are test contracts to implement alongside the application change; they are not claimed to have been run by this documentation-only amendment.

\`\`\`python
def test_unindexed_radical_without_vinculum_is_grammar_valid():
    h = build_from_grammar_fixture("sqrt_x_no_rule")
    assert h.origin_kind == "grammar_root"
    assert h.structure_kind == "radical"
    assert roles(h) == {"radical_sign": 1, "radicand": 1}
    assert role_count(h, "radical_vinculum") == 0

def test_indexed_radical_requires_exact_upper_script_role():
    h = build_from_grammar_fixture("indexed_root_with_upper_script")
    assert direct_role(h, "radical_index").vertical_role == "upper"
    assert direct_role(h, "radicand").grammar_child_id == exact_rhs_child(h, 2)

def test_ambiguous_degree_and_preceding_power_are_both_retained():
    hs = build_from_grammar_fixture("two_power_three_sqrt_x")
    assert interpretations(hs) == {"preceding_power", "radical_index"}
    assert all(source_leaf_ownership_is_disjoint(h) for h in hs)

def test_drawing_role_requires_canonical_owner_not_page_root():
    result = enumerate_drawing_radicals(fixture="page_root_owned_hook")
    assert result.hypotheses == ()
    assert result.blocker.reason == "noncanonical_owner"

def test_all_radical_extent_alternatives_survive():
    hs = enumerate_radical_hypotheses(fixture="overhanging_composite_radicand")
    assert {"root_x", "root_ab", "root_abc"} <= {h.radicand_root_id for h in hs}
    assert all(h.features.radicand_left_overhang_pt is not None for h in hs)

def test_no_geometry_only_radical_is_accepted():
    hs = enumerate_radical_hypotheses(fixture="checkmark_v_table_rule")
    assert all(h.disposition != "accepted" for h in hs)
    assert all(h.origin_kind == "source_synthesis" for h in hs)

def test_same_path_can_support_two_roles_without_mutation():
    hs = enumerate_radical_hypotheses(fixture="single_path_hook_and_vinculum")
    refs = all_marker_refs(hs)
    assert role_alternatives(refs) == {"radical_sign", "radical_vinculum"}
    assert all(r.source_observation_id == SAME_SOURCE_ID for r in refs)
    assert source_observation_digest_unchanged()

def test_missing_stroke_width_is_not_zero():
    h = enumerate_radical_hypotheses(fixture="missing_parent_stroke_width")[0]
    assert h.features.endpoint_gap_over_stroke_width is None
    assert h.features.endpoint_gap_over_stroke_width_status == "unavailable"

def test_tuple_budget_is_charged_before_materialization():
    result = enumerate_radical_hypotheses(
        fixture="budget_boundary", max_candidate_tuples=3
    )
    assert result.report.compared_tuples == 3
    assert result.report.completeness == "incomplete"
    assert result.unique_accepted is None

def test_rotated_frame_uses_one_common_coordinate_basis():
    h = enumerate_radical_hypotheses(fixture="rotated_sheared_radicand")[0]
    assert h.features.frame_id
    assert h.features.radicand_u_interval == union_of_transformed_glyph_quads(h)
    assert h.features.no_mixed_page_axis_values

def test_parent_drawing_lookup_rejects_ambiguous_parent():
    result = resolve_drawing_parent(fixture="duplicate_parent_identity")
    assert result is None
    assert result.reason == "parent_not_unique"
\`\`\`

## 4. Acceptance matrix

| ID | Acceptance criterion | Evidence required | Status |
|---|---|---|---|
| G10-A01 | Exact SD05 radical/indexed-radical RHS and G11 role map are normative | Grammar fixture + role-map parity test | Design specified; runtime not verified |
| G10-A02 | Radical-sign token and radicand are exact direct roles | Hypothesis validator tests | Design specified; runtime not verified |
| G10-A03 | Indexed radical requires SD06 upper-role prerequisite | upper/lower/unknown/mixed fixtures | Design specified; runtime not verified |
| G10-A04 | Vinculum is optional; no-rule radical remains valid | \`√x\` with/without rule | Design specified; runtime not verified |
| G10-A05 | Drawing parent is resolved by exact P2/nested identity | missing/duplicate/wrong-parent tests | Design specified; runtime not verified |
| G10-A06 | Drawing marker requires canonical owner and same frame | canonical/page-root/unowned/cross-owner tests | Design specified; runtime not verified |
| G10-A07 | Every compatible radicand/index/vinculum/power alternative is retained | single/group/composite/nested fixtures | Design specified; runtime not verified |
| G10-A08 | Overhang and rotated/sheared geometry are represented without containment gates | signed-extent/common-frame numerical tests | Design specified; runtime not verified |
| G10-A09 | Gap/local-scale and gap/stroke-width remain separate nullable features | unit and missing-width tests | Design specified; runtime not verified |
| G10-A10 | Geometry-only radical candidates remain evidence_only | checkmark/V/table-border fixtures | Design specified; runtime not verified |
| G10-A11 | Source paths and token/claim identities are immutable | digest/source-accounting tests | Design specified; runtime not verified |
| G10-A12 | Enumeration is deterministic, lazy, bounded and fail-closed | shuffled-input, exact-cap and cap+1 tests | Design specified; runtime not verified |
| G10-A13 | No 0.15-em gate, no strict bbox containment, no new stage/model | static contract/code review | Design specified; runtime not verified |
| G10-A14 | G03/G05/G07/G11/G16 gates are not falsely claimed complete | dependency/readiness review | Design specified; runtime not verified |

## 5. Final adversarial disposition

**No unresolved design-blocking ambiguity remains inside G10's bounded scope.** The main risks are implementation dependencies, not open design choices: the current runtime lacks the shared structure-hypothesis models and radical resolver path; the current relationship graph lacks G03's owner-scoped pair kind; drawing owner association remains a G05 gate; and G16 qualification has not been performed. These are explicitly recorded as prerequisites rather than papered over with local heuristics.

G10 design is accepted as complete for the bounded native-PDF hypothesis contract. This is not an application implementation or production-qualification claim.
