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
| G11-A01 | All 174 active target declarations (171 immutable baseline rows plus three owner-authorized prime entries) match exact source tuples | `test_notation_manifest.py` parity and mutation coverage | VERIFIED |
| G11-A02 | Registry has exactly one entry per production | Manifest/admission totality and uniqueness tests | VERIFIED |
| G11-A03 | Every RHS index is mapped exactly once | `test_rhs_role_registry_partitions_every_active_production_position` | VERIFIED |
| G11-A04 | Root/component/lexical/wrapper dispositions are exact | Explicit admission-context and rejected-root tests | VERIFIED |
| G11-A05 | Parent-requested component/operand roles are enforced | `test_operand_request_cannot_claim_a_different_parent_rhs_role` and positive exact-parent cases | VERIFIED |
| G11-A06 | Conditional prerequisites are tri-state and nested occurrences of the same production are evaluated independently | Missing-evidence unknown case, violated/satisfied fixtures, and `test_nested_conditional_formula_productions_evaluate_each_occurrence` asserting exact per-occurrence source-token scopes | VERIFIED |
| G11-A07 | ScriptOperand is role-only and source-accounted once | Exact RHS mapping tests and source-accounted script/marker workflow regressions | VERIFIED |
| G11-A08 | Transparent wrapper preserves child and provenance | Wrapper cardinality and serialization/provenance tests | VERIFIED |
| G11-A09 | Depth-aware memo and cache order are correct | Shallow/deep cache visitation and complete-cache hit tests | VERIFIED |
| G11-A10 | Cycles/missing references remain explicit incompleteness | Missing-child and active-cycle SPPF tests | VERIFIED |
| G11-A11 | All resource limits have exact diagnostics | Chart, projection, expansion, combination/frontier and cache-limit tests | VERIFIED |
| G11-A12 | Recursive arrays/systems and matrix rows preserve structure | Recursive array/system and matrix-row grammar/materializer fixtures | VERIFIED |
| G11-A13 | Chemistry/calculus/physics alternatives obey prerequisites | Domain prerequisite and source-bounded alternative tests | VERIFIED |
| G11-A14 | Indexed radical maps exact ScriptOperand/radical/radicand roles | Active registry role-map coverage and indexed-radical prerequisite fixture; G10 consumer integration remains deferred | VERIFIED — G11 map; G10 integration DEFERRED |
| G11-A15 | Version/provenance identity is complete and deterministic | Version serialization, normalized identity and deterministic reconstruction tests | VERIFIED |
| G11-A16 | No prefix admission, compatibility boolean, or legacy fallback remains | Static audit of active specialist source | VERIFIED |
| PRIME-01 | Prime postfix, repeated marks, prime-qualified functions and compositions preserve exact source ownership without derivative promotion | Captured-PDF source-to-reconstruction cases; repeated-token/codepoint versus combined-glyph multiplicity; ASCII apostrophe mathematical/prose controls; exact role-map rejection | VERIFIED |
| ARGSEP-01 | Pair and n-ary function argument-list commas are exact `argument_separator` markers; child arguments remain separately typed and ordered; recursive ownership, P3 claim coverage, malformed/unsupported rejection, duplicate-ownership refusal, and reconstruction preserve source commas | Exact grammar RHS-role assertions plus resolver PDF workflows for one, pair, n-ary, and nested arguments; missing/leading/trailing/repeated separator negatives; duplicate-child ownership mutation | VERIFIED |
| F01 | Authorized composite prime bases recurse through registry-classified wrappers, lexical leaves and supported structural productions; unsupported registered subtrees produce source-scoped unresolved decisions | `test_prime_composite_bases_project_exact_g08_ownership` PDF workflows for additive/numeric, implicit and explicit multiplication, right division, unary, caret power, superscript script attachment, and mixed function arguments; `test_unsupported_prime_subtree_emits_source_scoped_incomplete_decision` verifies the unresolved single-letter division alternative | VERIFIED |
| F02 | A rejected prime/composite parent publishes neither itself nor descendants built only for that root; successful roots publish the complete validated dependency closure | `test_rejected_function_root_does_not_publish_projected_descendants` corrupts a complete PDF-derived parent after child projection and asserts no child hypotheses leak; positive composite workflows assert recursive ownership closure | VERIFIED |

## 5. Final adversarial disposition

**No design-blocking ambiguity remains within G11's bounded grammar/admission scope.** Exact version identities, target inventory, role maps, admission contexts, tri-state prerequisites, materialization ordering, diagnostics and domain boundaries are implemented and covered by the scoped acceptance evidence below.

The G11 runtime implementation and scoped acceptance matrix are verified. The notation test population passed when partitioned to honor the unchanged capture RSS budget; the monolithic test command crossed that budget during later tests, and its affected cases passed on isolated rerun. Ruff, compileall and diff checks pass. Strict mypy retains 12 errors in pre-existing candidate/resolver typing regions, and the formatter check reports broad churn in 13 files; neither was silently presented as passing or expanded into unrelated cleanup. M1-B/PHY-01, G09/G10 consumer integration, G12, G15 and G16 remain deferred, so this is not a production-readiness or downstream-workstream qualification claim.

This is a verified G11 implementation and scoped qualification result, not a production-readiness or downstream-workstream qualification claim.

### Corrective implementation and qualification — F01/F02 (2026-12-20)

The owner-authorized corrections preserve the grammar and manifest inventory. The resolver advances to rule 1.21 and structure schema v6 because composite lexical/structural hypotheses now have exact schemas and distinct identities. Production dispatch obtains positions and dispositions from the existing admission/RHS-role registry; unsupported registered structural subtrees are returned as unresolved decisions scoped to their source tokens. The single-letter-product-after-division alternative remains explicitly unresolved because its adjacent-identifier split lacks a demonstrated distinct-token/claim ownership contract. Each root attempt writes to a staging collection and publishes its dependencies only after root construction succeeds. No generic punctuation fallback or token flattening was added.

Verification: all 146 collected `test_notation_relationships.py` cases passed in fresh-process batches. `test_notation_grammar.py` passed 70; manifest, candidate-contract and Earley suites passed 48 combined; reconstruction, claims and composition-contract suites passed 27 combined; evidence tests passed 17. Thus 308 relevant notation tests passed, including the F03 prerequisite paths in the grammar suite. Ruff check, compileall and `git diff --check` passed. The focused Ruff format check reports that both modified Python files would be reformatted because it would also rewrite existing unrelated regions; that broad formatting churn was not applied. Strict mypy remains at 12 pre-existing candidate/resolver errors and is tracked separately.

## 6. Owner-authorized argument-separator amendment — 2026-12-20

The owner authorized `argument_separator` as the exact marker role for the comma terminal in the existing pair and n-ary function argument-list productions. The active grammar and 174-row manifest remain unchanged, including the immutable 171-row baseline; only the RHS role-map identity advances to 1.2. Single-argument lists remain separator-free. Each pair/n-ary production node has exactly one direct comma marker; the n-ary prior-list child recursively preserves the required argument order and total separator count. No punctuation-text fallback or unrelated marker admission was introduced.

Branch reconciliation preserves the independent nested-prerequisite traversal fix from the remote G11 history while retaining the local exact-role composite projector and its stricter child-hypothesis ownership contract. The remote composite projector was not adopted unchanged: child-token fallback and ambiguous-function role drift remain excluded.

Evidence for the reconciled scope: all 137 collected `test_notation_relationships.py` nodes passed in fresh processes (25, 25, five individual nodes, four batches of five, 25, 25, 5, 5, and 2). `test_notation_grammar.py` passed 70 tests, including the nested-prerequisite regression; `test_notation_manifest.py` passed 9; `test_notation_candidate_contract.py` passed 4; `test_notation_reconstruction.py` passed 19; `test_notation_claims.py` passed 2; `test_notation_composition_contract.py` passed 6; and `test_notation_earley.py` passed 35. The focused resolver/grammar regression set passed 16 tests. Ruff, compileall, and `git diff --check` passed on the changed files. Strict mypy retains the 12 previously recorded candidate/resolver typing errors; none point to the exact argument-list projector or nested-prerequisite fix. These results qualify the bounded reconciled scope, not full downstream or production readiness.
