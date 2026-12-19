<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G12 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G12; existing §8.3 status: **Specified**.
- **Primary source section:** [§G12 — G12 — Joint ambiguity resolution in the existing graph and interpretation models (P0, X)](G12-joint-ambiguity-resolution-and-existing-graph.md#src-b0019) (source lines 230–245).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§6.4 — 6.4 Grammar materialization correctness (G11/G12)](G11-part-01-grammar-audit-and-current-admission.md#src-b0090) (source lines 1762–1773).
- [§6.5 — 6.5 Production admission, semantic preservation and coverage (G11/G12)](G11-part-01-grammar-audit-and-current-admission.md#src-b0092) (source lines 1802–1835).
- [§7 — 7. Implementation sequence aligned to the approved five-step roadmap](../status/01-implementation-sequence-and-readiness.md#src-b0121) (source lines 2953–2964).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- [§5.6.2 — 5.6.2 Deterministic bounded enumeration primitive](../shared/03-bounded-candidate-enumeration.md#src-b0046) (source lines 658–665).
- [§5.6.6 — 5.6.6 Geometry-seeded parse request enumeration](../shared/03-bounded-candidate-enumeration.md#src-b0051) (source lines 747–756).
- [§5.6.7 — 5.6.7 Nested structure enumeration and recursion](../shared/03-bounded-candidate-enumeration.md#src-b0052) (source lines 757–762).
- [§5.6.8 — 5.6.8 Completion and downstream safety contract](../shared/03-bounded-candidate-enumeration.md#src-b0053) (source lines 763–768).
- [§5.11 — 5.11 Close the joint-solver feedback gap inside the existing reconstruction function](G12-part-01-joint-solver-feedback.md#src-b0065) (source lines 1134–1139).
- [§6.6 — 6.6 Existing test-suite migration map and regression ownership](G16-part-02-test-migration-and-regression-ownership.md#src-b0112) (source lines 2824–2855).
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G13, G14, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **roadmap grouping; not a directional dependency** with G16, G01, G02, G03, G04, G05, G06, G07, G11, G08, G09, G10, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G12 — G12 — Joint ambiguity resolution in the existing graph and interpretation models (P0, X)](G12-joint-ambiguity-resolution-and-existing-graph.md#src-b0019) (source lines 230–245).
- [§5.6.8 — 5.6.8 Completion and downstream safety contract](../shared/03-bounded-candidate-enumeration.md#src-b0053) (source lines 763–768).
- [§6.4 — 6.4 Grammar materialization correctness (G11/G12)](G11-part-01-grammar-audit-and-current-admission.md#src-b0090) (source lines 1762–1773).
- [§6.6 — 6.6 Existing test-suite migration map and regression ownership](G16-part-02-test-migration-and-regression-ownership.md#src-b0112) (source lines 2824–2855).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Existing adversarial/review sections:**
- [§5.3 — 5.3 Adversarial code findings and mandatory migration](../shared/01-family-policy-and-thresholds.md#src-b0032) (source lines 446–466).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- **Existing status and qualification gates:**
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) (source lines 3035–3038).
- **Source code references extracted from the listed source blocks:**
  - Source: `scripts/build_notation_source_oracle.py`, `scripts/generate_notation_test_pdfs.py`
  - Tests: `tests/fixtures/notation_pdf_generator`, `tests/fixtures/notation_recognition_oracle`, `tests/integration/test_notation_pdf_generator_e2e.py`, `tests/qualification`, `tests/unit/pipeline/v1/capture/test_page_capture_geometry.py`, `tests/unit/pipeline/v1/specialists/test_notation_candidate_contract.py`, `tests/unit/pipeline/v1/specialists/test_notation_claims.py`, `tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py`, `tests/unit/pipeline/v1/specialists/test_notation_earley.py`, `tests/unit/pipeline/v1/specialists/test_notation_grammar.py`, `tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py`, `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`, `tests/unit/pipeline/v1/test_pymupdf_capture.py`, `tests/unit/test_notation_source_oracle.py`

## Dedicated parts and shared references

- [gaps/G12-part-01-joint-solver-feedback.md](G12-part-01-joint-solver-feedback.md)

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/03-bounded-candidate-enumeration.md](../shared/03-bounded-candidate-enumeration.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0019"></a>
<!-- SOURCE_BLOCK_START id="B0019" sha256="3aea17e8cf039a7dc70fee8bbd5ff74cb76156d7b100908ba1ba37b2ab97f1ae" -->
### G12 — Joint ambiguity resolution in the existing graph and interpretation models (P0, X)

**Cause:** the existing Earley parser consumes a token lattice; it is not automatically a general 2D parser. `reconstruct_notation_jointly` already combines geometry-seeded parse requests and a joint graph. Gemini's resolved SLT before semantic lifting loses hypotheses; independent parse and geometry commitments can disagree.

**Change:** use the existing `NotationJointGraphNode`, `NotationJointGraphEdge`, `NotationJointGraph`, `NotationInterpretation`, `NotationExpressionNode`, `NotationConstraint` and the new internal `NotationStructureHypothesis`. Do not add `InterpretationSupport`, a second joint graph, a new authoritative AST/SLT, or an independent semantic-resolution pipeline. The fixed-point algorithm in [§5.11](G12-part-01-joint-solver-feedback.md#src-b0065) runs inside the existing `reconstruct_notation_jointly`.

Extend existing models only where the current fields are insufficient:
- `NotationJointGraphNode`: add optional `structure_hypothesis_id`, `parent_hypothesis_id`, typed `structure_component_role`, typed `parse_component_role` and `policy_digest`; keep the existing `kind`, `owner_path`, source IDs, parse request IDs and grammar-root IDs.
- `NotationJointEdgeKind`: use `direct_component_role`, `recursive_containment`, `marker_attachment`, `policy_adjudication`, `semantic_support`, `operator_scope` and `enumeration_frontier`; every edge retains disposition and exact evidence IDs. Do not add aliases `structure_containment` or `role_assignment`.
- `NotationConstraint.kind`: add `structure_ownership`, `operator_convention`, `semantic_domain`, `candidate_completeness` and `family_policy`; `unknown` remains distinct from `violated`.
- `NotationInterpretation`: add `supporting_hypothesis_ids`, `supporting_joint_node_ids`, `policy_digest`, `complete` and `unresolved_reason_codes`; preserve existing domain, root/node, source-reference, grammar-production, constraint and diagnostic fields.

Hard constraints are source identity, owner/page scope, acyclic direct containment, direct ownership, grammar-role compatibility and exact source coverage. Soft evidence is metric prior, style, font and domain context. Unknown is not false. Semantic context may select among feasible spatial alternatives but cannot manufacture a missing glyph, source observation or qualified measurement. If all feasible interpretations agree on a projection, emit that projection with residual ambiguity; otherwise abstain. Keep syntax and meaning statuses separate. `NotationExpressionNode` is a derived expression view of a selected interpretation, not a competing authority.

**Acceptance:** same geometry with different meanings, semantic context resolves competing spatial attachment only when source evidence supports it, ambiguous f(x), equivalent derivations, cap exhaustion, deterministic IDs, no accepted interpretation relying on a violated/unknown hard constraint. Truncation is incomplete search, never uniqueness.

<!-- SOURCE_BLOCK_END id="B0019" -->
