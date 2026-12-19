# G11 — adversarial review and acceptance

**Review target:** G11 grammar manifest, role mapping and production-admission contract.  
**Repository baseline:** \`feat/dev_canonical_model_impl_p4\` at \`a359a87202478f9d22c6b9202718beffc1176734\`.  
**Scope:** design-only. No application source files were modified and no repository tests were run.

## 1. Adversarial review

The primary attack surface is not parsing syntax; it is the boundary between a packed derivation and a publicly admitted structural role. Prefix-based admission and ambiguous materialization diagnostics can make a valid component look like a complete expression or make an incomplete parse look absent.

| Finding | Failure mode | Correction incorporated |
|---|---|---|
| Admission by any descendant prefix | Component-only descendant promotes a root | Classify exact root production from registry |
| Separate wrapper ID set | Manifest and runtime wrapper behavior drift | Wrapper disposition in the same exact registry |
| Boolean single-atom escape hatch | Lexical operand leaks into document root | Required document/geometry/operand context |
| ID-only grammar audit | RHS reorder changes meaning undetected | Full declaration tuple + ordered RHS digest |
| Guess child roles from node kind/family | RHS children silently swap semantic roles | Exact positional RHS role maps |
| Omit unrecognized RHS terminal | Source token disappears from accounting | Total child/token/marker partition |
| Marker also consumed as child token | Double consumption or marker swallowed by operand | Non-consuming marker role, exact source accounting |
| ScriptOperand emits its own structure | Same token consumed by wrapper and parent | Role-only assignment; ownership at nearest actual token/child |
| Missing prerequisite treated as false | Candidate disappears when evidence is absent | Tri-state satisfied/violated/unknown |
| Alias treated as equivalent by name | Different RHS semantics collapse | Alias equivalence only with identical RHS and role map |
| Memo key only node ID | Depth-dependent expansion leaks across call sites | \`(node_id, remaining_depth)\` complete-only cache |
| Work-limit checked before memo | Completed shared child disappears after unrelated exhaustion | Depth check, complete cache lookup, then charge uncached attempt |
| Cycle/missing child returns empty | Invalid/incomplete forest looks like no grammar | Explicit incomplete reason and stable node diagnostics |
| Budget checked after product allocation | Unbounded intermediate memory | Lazy packed-combination evaluation and pre-charge |
| One limit field | Simultaneous truncation causes lost | Ordered \`limit_events\` and independent counters |
| Physics family label treated as semantic proof | Deferred pattern falsely accepted | Exact PhysicsPatternRule validator; current rules unknown |
| Two-entry base grammar used as maximum | Larger arrays/systems disappear | Nonempty recursive tails with separator consumption |
| Page-y row grouping | Rotated/sheared matrices are mispartitioned | G03 writing-frame normal intervals |
| Indexed radical uses arbitrary script child | Preceding exponent stolen as degree | Exact ScriptOperand RHS + SD06 upper prerequisite |

## 2. Numerical and structural examples

### 2.1 Depth-dependent memo

With max depth 3, a shared node reached at depth 1 has remaining depth 2; reached at depth 2 it has remaining depth 1. If its descendant chain consumes two more levels, the first path may complete and the second must report \`DEPTH_LIMIT\`. A node-only memo incorrectly transfers the shallow result to the deep call. The key \`(node_id, remaining_depth)\` separates them.

### 2.2 Resource accounting

At 20,000 evaluated combinations, a pending iterator is probed once to establish whether work remains. If it yields an item, that is a frontier probe, not a 20,001st evaluated combination. The parse is incomplete and records the exact pending key. If the probe is exhausted, the parse is complete with respect to that iterator. A completed cached child is reusable after this cap because no new expansion or combination evaluation occurs.

### 2.3 Exact radical child mapping

For target RHS \`("ScriptOperand", "@radical", "Expression")\`, nonterminal child positions are 0 and 2. The exact role sequence is \`radical_index[0]\`, \`radicand[0]\`; terminal index 1 is \`radical_sign\`. A map that assigns child 1 to radicand is invalid because RHS index 1 is a terminal marker. This exact map is consumed by G10.

### 2.4 Matrix shape

A 2×3 matrix must yield two ordered row hypotheses, each with three ordered cells. Six cells flattened into one list is not equivalent: it loses row boundaries and can make a 3×2 matrix indistinguishable. Row grouping uses a common writing-frame normal coordinate; page-y alone fails under rotation.

## 3. Representative test contracts

These are acceptance contracts for the implementation; they have not been run by this documentation-only change.

\`\`\`python
def test_target_manifest_matches_every_grammar_declaration():
    assert len(SD05_GRAMMAR_PRODUCTIONS) == 171
    assert validate_manifest(SD05_GRAMMAR_PRODUCTIONS, TARGET_MANIFEST).complete

def test_manifest_detects_rhs_reordering_even_when_ids_match():
    mutated = replace_production_rhs("sd05.expression.indexed_radical.v1",
        ("@radical", "ScriptOperand", "Expression"))
    with pytest.raises(GrammarAdmissionConfigurationError):
        validate_manifest(mutated, TARGET_MANIFEST)

def test_every_rhs_position_has_exactly_one_role():
    for production in SD05_GRAMMAR_PRODUCTIONS:
        roles = RHS_ROLE_MAP[production.production_id]
        assert sorted(all_rhs_indices(roles)) == list(range(len(production.rhs)))
        assert len(all_rhs_indices(roles)) == len(set(all_rhs_indices(roles)))

def test_indexed_radical_rhs_roles_are_exact():
    roles = RHS_ROLE_MAP["sd05.expression.indexed_radical.v1"]
    assert roles.children == ((0, "radical_index", 0), (2, "radicand", 0))
    assert roles.markers == ((1, "radical_sign"),)

def test_component_production_cannot_be_document_root():
    result = parse_component_fixture("script_operand_unicode",
        admission_context="document_root")
    assert not result.complete_root_token_ids
    assert result.admission_diagnostics[0].reason_code == "component_root_forbidden"

def test_operand_admission_requires_exact_parent_role():
    assert admit_operand("script_operand_unicode", parent="indexed_radical",
        role="radical_index").disposition == "candidate"
    assert admit_operand("script_operand_unicode", parent="ordinary_expression",
        role="radical_index").disposition == "rejected"

def test_unknown_prerequisite_is_retained_not_dropped():
    result = parse_fixture("chemistry_atom_count_missing_direction")
    assert result.conditional_alternatives
    assert result.conditional_alternatives[0].prerequisite_status == "unknown"

def test_transparent_wrapper_requires_one_child_and_preserves_provenance():
    with pytest.raises(GrammarAdmissionConfigurationError):
        flatten_wrapper(children=())
    flat = flatten_wrapper_fixture("content_expression")
    assert flat.production_provenance_ids >= {"sd05.content.expression.v1"}

def test_depth_cache_is_keyed_by_remaining_depth():
    result = expand_shared_node_fixture(max_depth=3, visitation=("shallow", "deep"))
    assert result.shallow.complete
    assert not result.deep.complete
    assert "DEPTH_LIMIT" in result.deep.reason_codes

def test_completed_cache_hit_survives_global_work_exhaustion():
    result = expand_after_budget_exhaustion_fixture()
    assert result.completed_child_cache_hit
    assert result.child_alternatives

def test_cycle_and_missing_reference_are_incomplete_not_absent():
    cycle = materialize_fixture("cycle_with_terminal_alternative")
    missing = materialize_fixture("missing_child_id")
    assert cycle.alternatives and not cycle.complete
    assert "ACTIVE_CYCLE" in cycle.reason_codes
    assert "INVALID_FOREST_REFERENCE" in missing.reason_codes

def test_frontier_probe_is_not_charged_as_evaluated_combination():
    result = materialize_fixture("exact_combination_cap_plus_one")
    assert result.derivation_combinations_examined == 20_000
    assert result.frontier_probes == 1
    assert not result.complete

def test_recursive_lists_preserve_order_and_separators():
    array = parse_fixture("(a,b,c,d)")
    system = parse_fixture("{x=1,y=2,z=3}")
    assert array.entry_ordinals == (0, 1, 2, 3)
    assert system.relation_ordinals == (0, 1, 2)
    assert array.separator_count == 3
    assert system.separator_count == 2

def test_matrix_rows_use_common_writing_frame():
    result = assemble_matrix_fixture("rotated_2_by_3")
    assert tuple(len(row.cells) for row in result.rows) == (3, 3)

def test_physics_rule_unknown_does_not_admit_root():
    result = parse_fixture("F_equals_ma_deferred_phy01")
    assert result.disposition == "unresolved"
    assert result.prerequisite_status == "unknown"

def test_indexed_radical_requires_sd06_upper_role():
    result = parse_fixture("indexed_radical_unknown_script_direction")
    assert result.indexed_radical.disposition == "unresolved"
    assert result.preceding_power_alternative is not None
\`\`\`

## 4. Acceptance matrix

| ID | Criterion | Evidence | Status |
|---|---|---|---|
| G11-A01 | All 171 target declarations match exact source tuples | Manifest parity test | Design specified; runtime not verified |
| G11-A02 | Registry has exactly one entry per production | Registry totality/uniqueness test | Design specified; runtime not verified |
| G11-A03 | Every RHS index is mapped exactly once | Role partition test | Design specified; runtime not verified |
| G11-A04 | Root/component/lexical/wrapper dispositions are exact | Admission-context matrix | Design specified; runtime not verified |
| G11-A05 | Parent-requested component/operand roles are enforced | Positive/negative context tests | Design specified; runtime not verified |
| G11-A06 | Conditional prerequisites are tri-state | Missing/false/true fixtures | Design specified; runtime not verified |
| G11-A07 | ScriptOperand is role-only and source-accounted once | token/marker/claim tests | Design specified; runtime not verified |
| G11-A08 | Transparent wrapper preserves child and provenance | wrapper cardinality/provenance tests | Design specified; runtime not verified |
| G11-A09 | Depth-aware memo and cache order are correct | shallow/deep visitation tests | Design specified; runtime not verified |
| G11-A10 | Cycles/missing references remain explicit incompleteness | invalid SPPF tests | Design specified; runtime not verified |
| G11-A11 | All resource limits have exact diagnostics | cap/frontier/cache tests | Design specified; runtime not verified |
| G11-A12 | Recursive arrays/systems and matrix rows preserve structure | 3+ entries and rotated matrix fixtures | Design specified; runtime not verified |
| G11-A13 | Chemistry/calculus/physics alternatives obey prerequisites | domain fixtures | Design specified; runtime not verified |
| G11-A14 | Indexed radical maps exact ScriptOperand/radical/radicand roles | G10/G11 shared fixture | Design specified; runtime not verified |
| G11-A15 | Version/provenance identity is complete and deterministic | serialization/ID tests | Design specified; runtime not verified |
| G11-A16 | No prefix admission, compatibility boolean, or legacy fallback remains | static source audit | Design specified; runtime not verified |

## 5. Final adversarial disposition

**No design-blocking ambiguity remains within G11's bounded grammar/admission scope.** The design is implementation-ready because it fixes exact version identities, complete target inventory, role-map construction, admission contexts, tri-state prerequisite semantics, materialization ordering, diagnostics, and domain-specific boundaries.

The runtime is not ready to claim G11 completion. The current source is grammar 1.18 with prefix-based admission and node-only materialization memoization. G11 implementation must be a separate authorized code change followed by the full test and regression suite. G03/G06/G10/G12/G15/G16 remain explicit integration/qualification dependencies.

This is a design completion, not a grammar implementation or production-readiness claim.
