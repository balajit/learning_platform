# G12 — adversarial review and acceptance

**Review target:** G12 joint hypothesis feedback and fixed-point reconstruction.  
**Repository baseline:** feat/dev_canonical_model_impl_p4 at 972ad0f29f676950dcc9196bb3c08fb648449d67.  
**Scope:** design-only; no application source files were changed and no tests were run.

## 1. Adversarial findings and corrections

| Attack / defect | Why current behavior fails | Binding correction |
|---|---|---|
| Geometry parse roots are only attached to graph | They cannot create/revise resolver hypotheses | Typed parse evidence feeds existing pure resolver |
| Resolver sees only initial candidates | Later syntax evidence cannot alter competing attachments | Re-run resolver with accumulated immutable evidence |
| Only accepted structures seed specs | Ambiguous/unresolved but feasible hypotheses are invisible | Seed from all eligible typed hypotheses |
| Resolver/reconstruction recursively call each other | Unbounded cycles and hidden ownership of work | One explicit agenda loop in reconstruction; resolver remains pure |
| Eager _geometry_seed_specs tuple | Request cap does not bound spec allocation | Lazy family streams and resumable cursors |
| Request ID omits parent/role/policy | Different semantic requests can collide | Identity commits to both roles, parent, admission, policy and producer versions |
| Parser says parsed despite partial frontier | Incomplete alternatives can look complete | Explicit completeness and limit events per evidence record |
| Semantic context chooses familiar formula | It can erase feasible source readings or invent structure | Semantic context ranks feasible source-backed alternatives only |
| Unknown constraint treated as false | Candidate is incorrectly discarded | Three-valued hard-constraint result |
| Unknown constraint treated as satisfied | Unsupported candidate is accepted | Acceptance requires every applicable hard constraint satisfied |
| Recursive containment conflated with direct ownership | Nested scripts double-own leaves | Separate direct-role and recursive-containment edges |
| Shared token across competing alternatives rejected globally | Legitimate ambiguity is lost | Disjointness is per interpretation, not across alternatives |
| One candidate remains after cap | False uniqueness from incomplete frontier | No unique acceptance unless all relevant frontiers complete |
| Same plain text but different semantic trees | Over-abstention or wrong semantic projection | Emit only projections common to every complete feasible interpretation |
| Policy digest omitted | Results cannot be replayed or compared | Include effective policy digest in request/hypothesis/decision identities |
| Graph edge cap truncates sorted IDs | Deterministic but can bias by hash order | Preserve family priority/cursors and explicit frontier; never call truncated graph complete |
| Request budget checked after spec construction | Hidden unbounded work | Check before request identity, parse and tuple allocation |
| Resolver pass cap invented | Arbitrary early termination or unbounded loop | Unique request bound proves maximum 129 resolver passes |
| Old resolution mutated in place | Earlier identities become invalid | Immutable result; each pass returns a new deterministic identity |

## 2. Numerical and logical checks

### 2.1 Pass bound

A productive pass must add at least one previously unseen request ID. There are at most 128 unique requests. Therefore at most 128 productive additions and one final no-change pass: **129 resolver calls maximum**. No extra iteration cap is necessary.

### 2.2 Request boundary

- 128 requests, all source families exhausted: potentially complete if parser, materializer, graph and tuple budgets also complete.
- 128 requests with one pending source candidate: incomplete, with pending family cursor in frontier digest.
- 129th request: never constructed or parsed; record source identity and remaining cursor without charging a parser request.

### 2.3 Token boundary

- 64 ordered tokens: admissible subject to all other limits.
- 65 ordered tokens: record skipped_oversize, token count and exact source IDs; do not build parser input or request identity.

### 2.4 Three-valued hard constraint

| Constraint | Disposition | Hypothesis result |
|---|---|---|
| Owner identity | satisfied | remains feasible |
| Direct ownership | unknown | unresolved, not accepted |
| Source coverage | violated | rejected |
| Candidate completeness | unknown because frontier remains | no unique acceptance |

### 2.5 Shared-leaf alternatives

For H-A (x owns i; i owns j) and H-B (x owns grouped(i,j)), j appears in both competing hypothesis trees. This is legal. In H-A, direct ownership edges are x→i and i→j; in H-B, x→group(i,j). A single selected interpretation may not contain two direct owners for j.

### 2.6 Common projection

Let feasible complete interpretations be I1 and I2. If project(I1, plain_text) == project(I2, plain_text), plain text may be emitted with both supporting IDs. If their semantic tree projections differ, do not emit one selected semantic tree. If either interpretation/frontier is incomplete, do not claim global uniqueness.

## 3. Representative test contracts

These tests specify expected behavior; they have not been executed by this documentation-only change.

~~~python
def test_geometry_parse_evidence_is_fed_back_into_existing_resolver():
    result = reconstruct_fixture("geometry_parse_adds_nested_hypothesis")
    assert result.resolution_id != result.initial_resolution_id
    assert result.final_resolution.geometry_parse_evidence_ids

def test_initial_ambiguous_hypotheses_seed_geometry_agenda():
    result = reconstruct_fixture("ambiguous_initial_script_base")
    assert result.processed_parent_hypothesis_ids
    assert result.geometry_seeded_parse_requests

def test_resolver_is_pure_and_preserves_prior_hypotheses():
    first = resolve_fixture(evidence=())
    second = resolve_fixture(evidence=(parse_evidence_fixture(),))
    assert first.hypotheses
    assert set(h.hypothesis_id for h in first.hypotheses).issubset(
        {h.hypothesis_id for h in second.hypotheses}
    )
    assert first.model_dump() == resolve_fixture(evidence=()).model_dump()

def test_distinct_parent_roles_produce_distinct_request_ids():
    a = request_fixture(parent_hypothesis="a"*64, parse_role="numerator")
    b = request_fixture(parent_hypothesis="b"*64, parse_role="denominator")
    assert a.request_id != b.request_id

def test_policy_digest_changes_request_and_hypothesis_identity():
    a = request_fixture(policy_digest="a"*64)
    b = request_fixture(policy_digest="b"*64)
    assert a.request_id != b.request_id

def test_lazy_enumerator_does_not_materialize_unvisited_families():
    stream = instrumented_geometry_spec_stream()
    result = run_with_request_budget(stream, limit=1)
    assert stream.unvisited_family_count > 0
    assert result.frontier_digest
    assert not result.complete

def test_128_request_boundary_with_pending_cursor_is_incomplete():
    result = reconstruct_fixture("129_geometry_specs", request_limit=128)
    assert len(result.geometry_seeded_parse_requests) == 128
    assert not result.fixed_point_reached
    assert not result.complete
    assert result.frontier_digest

def test_exact_128_requests_can_converge_when_all_budgets_complete():
    result = reconstruct_fixture("exactly_128_exhausted_specs", request_limit=128)
    assert result.fixed_point_reached
    assert result.complete

def test_64_token_request_is_allowed_and_65_is_skipped_before_parse():
    exact = reconstruct_fixture("request_64_tokens")
    oversized = reconstruct_fixture("request_65_tokens")
    assert exact.parser_invocations == 1
    assert oversized.parser_invocations == 0
    assert oversized.skipped_oversize[0].token_count == 65

def test_fixed_point_bound_is_129_resolver_passes():
    result = reconstruct_fixture("one_new_request_per_pass", request_limit=128)
    assert result.resolver_pass_count <= 129

def test_parser_partial_frontier_never_satisfies_complete_grammar():
    result = reconstruct_fixture("parse_alternative_plus_materializer_limit")
    evidence = result.parse_evidence[0]
    assert evidence.outcome == "resource_limit_exceeded"
    assert not evidence.complete
    assert not result.unique_acceptance

def test_unknown_hard_constraint_is_unresolved_not_rejected_or_accepted():
    hypothesis = evaluate_fixture("missing_direct_owner_evidence")
    assert hypothesis.status == "unresolved"
    assert hypothesis.hard_constraints["structure_ownership"] == "unknown"

def test_violated_hard_constraint_cannot_be_overridden_by_semantics():
    result = reconstruct_fixture("familiar_formula_wrong_owner")
    assert result.semantic_support_present
    assert result.final_resolution.disposition == "rejected"

def test_semantic_context_only_ranks_existing_source_backed_alternatives():
    result = reconstruct_fixture("function_vs_multiplication")
    assert result.hypothesis_source_tokens <= result.captured_source_tokens
    assert result.synthetic_source_token_count == 0

def test_recursive_containment_is_distinct_from_direct_ownership():
    result = reconstruct_fixture("nested_script_x_i_j")
    assert result.has_edge("direct_component_role", "x", "i")
    assert result.has_edge("direct_component_role", "i", "j")
    assert result.has_edge("recursive_containment", "x", "j")
    assert result.direct_ownership_is_acyclic

def test_competing_hypotheses_may_share_leaves():
    result = reconstruct_fixture("nested_script_competing_groupings")
    assert result.shared_leaf_ids
    assert result.each_interpretation_has_unique_direct_owners

def test_common_projection_is_emitted_with_residual_ambiguity():
    result = reconstruct_fixture("same_plain_text_different_tree")
    assert result.projection_status == "common"
    assert result.residual_ambiguity
    assert len(result.supporting_hypothesis_ids) >= 2

def test_different_semantic_projection_abstains():
    result = reconstruct_fixture("different_semantic_trees")
    assert result.semantic_projection is None
    assert result.alternatives

def test_incomplete_frontier_prevents_unique_acceptance():
    result = reconstruct_fixture("single_seen_candidate_budget_exhausted")
    assert len(result.feasible_hypotheses) == 1
    assert not result.complete
    assert not result.unique_acceptance

def test_input_order_and_repeated_runs_have_identical_ids():
    first = reconstruct_fixture("shuffled_source_family_order", seed_order=1)
    second = reconstruct_fixture("shuffled_source_family_order", seed_order=2)
    assert first.reconstruction_id == second.reconstruction_id
    assert first.frontier_digest == second.frontier_digest

def test_graph_node_and_edge_budget_preserve_frontier_and_incompleteness():
    result = reconstruct_fixture("joint_graph_edge_limit")
    assert result.resource_limit_exceeded
    assert result.frontier_digest
    assert not result.complete

def test_no_new_hypotheses_or_requests_is_the_only_fixed_point():
    result = reconstruct_fixture("new_hypothesis_then_new_request")
    assert result.resolver_pass_count >= 3
    assert result.fixed_point_reached
~~~

## 4. Acceptance matrix

| ID | Criterion | Required evidence | Status |
|---|---|---|---|
| G12-A01 | Existing geometry parse evidence feeds resolver | Resolver input/evidence identity test | Design specified; runtime unverified |
| G12-A02 | All eligible candidate/ambiguous hypotheses seed agenda | Initial ambiguity fixture | Design specified; runtime unverified |
| G12-A03 | Resolver remains pure and immutable | Repeat/pass immutability test | Design specified; runtime unverified |
| G12-A04 | Request identity includes parent, both roles, policy and versions | Identity collision tests | Design specified; runtime unverified |
| G12-A05 | Family enumeration is lazy and deterministic | Instrumented cursor test | Design specified; runtime unverified |
| G12-A06 | 128/129 request boundary is fail-closed | Exact/pending boundary tests | Design specified; runtime unverified |
| G12-A07 | 64/65 token boundary enforced before parse | Parser invocation spy | Design specified; runtime unverified |
| G12-A08 | Resolver pass bound is at most 129 | One-request-per-pass fixture | Design specified; runtime unverified |
| G12-A09 | Parse/materializer partial results remain incomplete | Limit-frontier fixture | Design specified; runtime unverified |
| G12-A10 | Hard constraints use satisfied/violated/unknown | Three-valued tests | Design specified; runtime unverified |
| G12-A11 | Semantic context cannot override hard constraints or invent source | Familiar-formula attack | Design specified; runtime unverified |
| G12-A12 | Direct ownership and recursive containment are distinct | Nested-script graph test | Design specified; runtime unverified |
| G12-A13 | Competing alternatives retain shared leaves legally | Nested grouping test | Design specified; runtime unverified |
| G12-A14 | Common projections preserve residual ambiguity | Same-projection fixture | Design specified; runtime unverified |
| G12-A15 | Different semantic projections abstain | Competing-tree fixture | Design specified; runtime unverified |
| G12-A16 | Any incomplete frontier prohibits uniqueness | One-seen-candidate budget test | Design specified; runtime unverified |
| G12-A17 | IDs/frontiers deterministic across order | Repeated/shuffled input test | Design specified; runtime unverified |
| G12-A18 | Graph/tuple budgets preserve frontier and incompleteness | Graph and tuple cap tests | Design specified; runtime unverified |
| G12-A19 | Final graph/interpretations built from final resolution | Final resolution identity linkage | Design specified; runtime unverified |
| G12-A20 | Existing artifact/payload remains sole public boundary | Schema/API regression test | Design specified; runtime unverified |

## 5. Final adversarial disposition

The design removes the one-pass feedback defect without introducing a new pipeline. The resolver stays pure; reconstruction owns one deterministic bounded agenda. Candidate hypotheses, parse evidence and geometry relationships remain source-addressed and immutable. Unknown evidence cannot be converted into a hard pass/fail, and budget exhaustion cannot produce uniqueness.

**No design-blocking ambiguity remains within G12's bounded joint-solver scope.** Runtime does not yet satisfy this contract: current reconstruction invokes the resolver only once, current parse roots are graph evidence only, and spec enumeration is eager. Implementation and full regression testing are separate work.

Remaining qualification dependencies are G03/G05/G06/G08/G09/G10/G11, shared family policy, G15 and G16. No source changes or tests were performed by this documentation-only change.
