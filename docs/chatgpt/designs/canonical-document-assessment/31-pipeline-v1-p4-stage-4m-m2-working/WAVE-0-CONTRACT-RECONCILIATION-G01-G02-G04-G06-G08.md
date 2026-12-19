# Wave 0 — G01/G02/G04/G06/G08 contract reconciliation

**Status:** Contract freeze complete; application implementation remains Wave 1+ work.  
**Repository:** \`balajit/learning_platform\`  
**Branch:** \`feat/dev_canonical_model_impl_p4\`  
**Reviewed head:** \`f58ecdc765ac69ffbad1c1b835f2af3c6c1c3969\`  
**Scope:** G01, G02, G04, G06 and G08 only.  
**Parent plan:** [Final G01–G12 dependency-ordered implementation plan](FINAL-REVIEW-G01-G12-IMPLEMENTATION-PLAN.md)

## 1. Decision and authority

Wave 0 is documentation-only. It closes the cross-gap contracts needed to implement the evidence pipeline without duplicate models or competing authorities. It does not implement runtime behavior, change historical baselines, reopen G03/G05/G07/G11, qualify M1-B, or claim empirical recognition readiness.

The decomposed baseline under \`31-pipeline-v1-p4-stage-4m-m2/\` is immutable. This amendment is authoritative for the reconciliation decisions below and supersedes only conflicting or ambiguous interpretations in the listed source blocks. Unchanged baseline clauses remain binding. Existing working amendments remain authoritative within their own scope:

- G03 owns derived glyph geometry, coordinate frames, scale and uncertainty.
- G05 owns region membership, canonical owner scope and region-coverage semantics.
- G07 owns neutral drawing evidence and exact parent paint context.
- G11 owns grammar production admission and exact RHS role maps.
- This Wave 0 amendment fixes the interfaces G01/G02/G04/G06/G08 expose to those consumers.

Relevant baseline contracts: G01 B0007; G02 B0008–B0009; G04 B0011; G06 B0013 and B0099; G08 B0015 and B0103; shared contracts B0055–B0056 and B0060–B0062; integration contracts B0070–B0071. The exact source blocks remain accessible from the [immutable design index](../31-pipeline-v1-p4-stage-4m-m2/README.md).

The implementation plan's reviewed head is its historical review input, not the current branch head. Wave 0 inspected the branch at \`f58ecdc765ac69ffbad1c1b835f2af3c6c1c3969\`; do not silently treat the plan's earlier reviewed-head field as the Wave 0 review commit.

## 2. G01 — preserve exact native quadrilateral evidence

### Authority and output

Extend the existing \`build_page_spatial_map\` path in \`specialists/notation_evidence.py\`. Do not change P1 capture, P2 source identities, archive bytes, capture profile v6, or add a capture worker/facet.

Introduce one private normalizer, \`_provider_quad_points\`, used by both \`_drawing_component_points\` and \`_drawing_component_bounds\`. For a provider primitive of kind \`qu\`, it accepts exactly one of:

1. A PyMuPDF Quad-like object exposing \`ul\`, \`ur\`, \`ll\`, \`lr\`; or
2. A four-point sequence already in that exact order.

Each corner must normalize through the existing finite-number/origin validation to a finite \`(x, y)\` pair. The canonical order is always \`(ul, ur, ll, lr)\`; never sort corners by x/y, infer a missing corner, or reorder by winding. Reject malformed, non-finite, incomplete or ambiguous representations as unavailable geometry while retaining the source-addressed drawing observation.

The same normalized four points are authoritative for both outputs:

- \`attributes["provider_component_points"]\` stores all four ordered points.
- \`SpatialObservation.bounds\` is the AABB computed from those same four points.

This single-normalization rule prevents points and bounds from describing different geometry. Do not derive quadrilateral points from its AABB. Keep line endpoints and cubic control points unchanged; cubic bounds remain the conservative control-point envelope, not a tight curve bound. Rectangle handling remains bounds-based.

### Failure and identity

Malformed qu geometry is not a missing observation and is not a graph-construction failure. It is a present source observation with unavailable derived geometry. Preserve parent drawing identity, paint/style metadata, source locator and primitive kind. The normalizer's behavior participates in the existing derived evidence/graph identity through its serialized points and bounds; it does not alter P2 identity.

### Acceptance

Test both accepted provider representations; exact corner order; rotated/skewed quads where AABB ordering would differ; point/bounds agreement; malformed corner count; NaN/infinity; missing Quad attributes; unsupported primitive kinds; and cubic control-point-envelope behavior. Assert the source observation survives every malformed-geometry case.

## 3. G02 — correspondence is reversible supporting evidence, never lexical authority

### Sole lexical authority

RAWDICT \`text_character.text\` remains the only lexical input to the existing notation tokenizer. \`text_trace_character\` is supporting glyph/geometry evidence only. Correspondence never merges P2 identities, rewrites RAWDICT text, changes RAWDICT source ranges, or turns a font-local glyph ID into Unicode.

The broad G02 summary's references to font resources, paint order and normalized candidates are constrained by the detailed G02.1 rules below:

- Compare the exact raw font-name string on the parent RAWDICT text span with the exact trace font-name string. This is not embedded font-resource identity; the current capture does not establish that identity.
- Paint sequence is retained provenance when available, not a cross-stream join key. RAWDICT characters have no corresponding captured paint-sequence field.
- Glyph ID is never a cross-stream join key.
- A trace codepoint difference, confusable, glyph ID, or nearest-position match never creates a lexical alternative or substitutes for RAWDICT text.
- Any existing RAWDICT-derived lexical transformation remains a separately identified alternative with its own explicit rule/version; it cannot replace or normalize away the exact source text. Wave 0 adds no new Unicode normalization or substitution behavior.

### Records and ownership

Define frozen \`ObservationCorrespondenceAlternative\` and \`ObservationCorrespondence\` in \`specialists/notation_evidence.py\`. Attach the sorted correspondence tuple plus sorted graph-level unmatched RAWDICT and trace observation IDs to the existing \`NotationRelationshipGraph\`. The graph is the sole owner of correspondence grouping and unmatched accounting; do not add a second correspondence registry to the candidate set.

An alternative contains nonempty sorted RAWDICT and trace observation-ID tuples, ordered unique \`match_basis\` values drawn only from \`exact_font_name\`, \`exact_origin\`, \`exact_text_sequence\`, \`exact_bounds_union\`, \`same_coordinate_space\`, and a correspondence rule version.

A correspondence is one connected component of competing alternatives and carries archive ID, source-index digest, page number, sorted endpoint unions, sorted exact alternatives, cardinality, disposition, reason codes and rule version. Cardinality is derived from the number of RAWDICT and trace endpoints represented by its alternatives. Disposition is \`unique_exact_candidate\` iff the component contains exactly one alternative; two or more alternatives means \`ambiguous\`. Unmatched observations are not correspondence records.

### Exact candidate predicates

- One-to-one: same page, same coordinate space, exact raw font-name equality, exact finite origin equality and exact text equality. Bounds are retained as evidence and may be recorded in \`match_basis\` when exactly equal; bounds do not replace any required predicate.
- RAWDICT one-to-many: one RAWDICT character containing multiple codepoints may match a contiguous trace-character run in one trace span only when concatenated text equals the RAWDICT text exactly, first trace origin equals RAWDICT origin exactly, font and coordinate space match exactly, and the AABB union of trace bounds equals the RAWDICT bounds exactly.
- RAWDICT many-to-one: contiguous RAWDICT characters in one exact source span may match one trace character only when concatenated text and bounds union equal the trace text and bounds exactly, with the same exact font, origin and coordinate-space predicates.
- Runs never cross page, trace span, RAWDICT span, owner or coordinate-space boundaries. Empty trace text is ineligible. Stop extending a run when its codepoint length exceeds the target.
- No approximate origin, bbox tolerance, NFKC, confusable substitution, glyph ID, paint order, array index or nearest-neighbor predicate is permitted.

Do not choose a maximum matching. Build every eligible exact alternative, connect alternatives that share at least one endpoint, and preserve each exact alternative in its connected component. An endpoint participating in competing alternatives makes that component ambiguous; it is not a license to select one alternative. A unique component is still supporting evidence, not a source merge or semantic decision.

### Determinism, unmatched sets and bounded publication

Trace \`source_order=(trace_index, char_index)\` is used only to enumerate contiguous runs inside one trace span; it is never compared to RAWDICT source order. Determinism means invariant output for permutations of in-memory observation iteration while the P2 locators/source identities remain fixed. Re-capturing a reordered provider collection changes its archived source identity and is not required to preserve old IDs.

Derive alternative and component IDs from archive/index/page identity, exact endpoint IDs, sorted alternative IDs, match basis and rule version. Sort all serialized collections before digesting. Graph-level unmatched ID tuples are the exact complements of correspondence endpoint unions on each stream.

Charge correspondence comparisons, emitted alternatives and components to the existing shared relationship-graph budgets: \`max_geometry_comparisons=1_000_000\` and \`max_candidate_edges=100_000\`. Do not create a second correspondence budget. Charge before evaluation/allocation. If either limit is exhausted, raise the single typed \`NotationEnumerationLimitError\` (defined in \`specialists/notation_evidence.py\` and carrying the shared report model) with the complete report and publish no partial relationship graph, correspondence tuple or unmatched accounting. Only the established vertical-slice resource-limit adapter may translate that expected limit into its partial outcome, with no published partial graph and no mutation of the existing document/source state; integrity/programming errors propagate.

### Consumer contract

The candidate-set builder may attach sorted correspondence IDs to tokens as supporting provenance. Those IDs participate in candidate-set identity but are excluded from \`token_id\`; token identity remains based on exact RAWDICT text and source observations. Tokenization and source ranges remain RAWDICT-derived.

Resolver font/size/glyph measurements may read trace attributes only through exact trace IDs in a correspondence component with disposition \`unique_exact_candidate\`. Ambiguous and unmatched components provide no trace-derived lexical or font prior. With no correspondence, the RAWDICT-only path remains valid. No correspondence is a required prerequisite for syntax tokenization.

### Acceptance

Cover exact one-to-one; ligature one-to-many; inverse many-to-one; duplicate/overprinted paints producing ambiguity; missing trace; shuffled in-memory trace iteration; unmatched 0/O confusables; private-use glyphs; missing font names; exact versus one-ULP-different bounds unions; cross-span run rejection; no maximum matching; deterministic IDs; graph budget boundaries; and atomic no-partial-graph failure.

## 4. G04 — unavailable metrics are a policy input, not a subsystem

Do not add \`FontMetricProfile\`, \`MetricProvenance\`, TFM/OpenType MATH loaders, font downloads, embedded-font extraction, or a new processing stage. Captured trace font name, size and flags are weak profile evidence only; they do not prove binary font identity or metric compatibility.

If an exact embedded font resource and digest are not already available through an existing source contract, metric evidence is explicitly unavailable. A missing or unverified font identity resolves through the mandatory, immutable, explicitly constructed default \`EffectiveMathPolicy\` profile. This is a policy default, not a fabricated font metric profile or numeric metric value. Do not silently construct a policy inside a later stage or use a mutable global fallback.

**Policy integration clarification:** the inspected branch currently has no `NotationPolicyContext` or `EffectiveMathPolicy` implementation in the notation modules. This is a Wave 1 policy-contract implementation gap, not a reason to build a font subsystem. Implement the approved pure policy helper at the existing notation boundary: construct one immutable `NotationPolicyContext` from the existing `PageSpatialMap`, policy-independent `NotationRelationshipGraph` and digest-verified policy manifest. The relationship graph remains policy-independent and is not mutated with policy state. Resolve candidate-specific `EffectiveMathPolicy` values from that context, then pass the same context/digest to resolver and joint reconstruction. The default family profile is explicit manifest data, not a silent fallback. Bind the policy digest into dependent policy adjudication/result identities; do not add it to the policy-independent graph identity.

Metric absence does not block a syntax or geometry hypothesis otherwise supported by source evidence. It also cannot be replaced by zero, nominal point size, font-name inference or invented MATH constants. If a separately qualified future source supplies metric intervals, those may constrain feasible layout only; metrics never choose mathematical meaning or replace geometry evidence.

### Acceptance

Missing metrics, Type3 fonts, unsupported MATH tables, same-named subset fonts with different binaries and missing/unverified font identity all produce explicit unavailable metric evidence and the explicit default policy. Syntax candidates survive. Assert no network/font lookup, no metric fabrication and stable policy digest propagation.

## 5. G06 — complete neutral script alternatives; no geometric acceptance

### Candidate universe and semantics

Extend the existing \`_neutral_script_attachment_candidates\`, \`_script_decisions\` and existing neutral candidate records. Do not add a ScriptGroupingPolicy, a second geometry model or a separate qualification subsystem.

The candidate universe is source-addressed tokens on one physical page, archive/index identity, exact canonical owner path and compatible coordinate space, connected only through existing bounded source-order/relationship evidence. Enumerate every bounded plausible base/group alternative in that universe: left and right bases; upper and lower roles; pre-, post- and paired script slots; composite and parent-script bases; same-size scripts; and multi-token contiguous groups. Preserve overlapping alternatives. Geometry may add measurements, uncertainty, ordering and diagnostic ranking; it cannot remove a candidate merely because it misses an unqualified coordinate threshold.

G03 owns derived quads, common writing frames and uncertainty. G06 consumes those features without inventing a second frame or scale rule. Missing/unsupported geometry preserves the source-backed alternative with unresolved measurement status. Exact owner path, page and coordinate-space boundaries remain hard.

### M1-B is a hard non-promotion boundary

The legacy \`0.5\` coordinate-unit tolerance is diagnostic/baseline-only. It must not gate candidate inclusion, same-level grouping, nested-base eligibility or semantic attachment. It may be retained only in a frozen baseline comparison fixture and explicitly labelled unqualified.

Geometry-only raised/lowered position cannot accept or reject a base attachment, determine exponent/index/charge/isotope semantics, or establish a unique base while M1-B remains deferred. Exact explicit \`^\`/\`_\` syntax or an exact homogeneous Unicode superscript/subscript lexical role may establish the vertical role. Even then, attachment is accepted only if source-order grammar plus exact owner-scoped structural prerequisites identify one unambiguous base without relying on M1-B geometry. Otherwise preserve all alternatives and return ambiguous/unresolved. Native superscript flags are corroboration only.

G06 produces neutral attachment/base alternatives; it does not choose a semantic role or decide whether a script is pre/post/both. G11's exact production and RHS role map determine the requested ScriptOperand/list role. The G11 ScriptOperand is role-only and is not a standalone structure root.

### Per-script cap and incomplete frontier

The existing cap is **256 emitted base alternatives per script-token group** (one candidate attachment group), not a page-global cap. Enumerate in a stable order derived from exact owner key, source-order interval, candidate edge IDs and token IDs. Use lazy enumeration. Charge the shared comparison/emission budget before constructing each tuple, measurement payload or Pydantic candidate.

Retain the first 256 deterministically emitted alternatives. On discovery of a 257th eligible alternative, do not allocate it; record an exact frontier containing the script-group identity, last examined candidate key and next unprocessed candidate key/reason. Mark that attachment enumeration incomplete and prohibit uniqueness/acceptance. Do not erase the 256 emitted alternatives or return them as complete. Add sorted `enumeration_report_ids` to the affected `NeutralScriptAttachmentCandidate`; the owning `NotationResolutionResult` retains the referenced reports. A truncated attachment has disposition `unresolved`, even when its retained prefix contains one or more alternatives. A cap is not evidence that no further base exists.

This resolves the baseline implementation defect: the current resolver checks \`len(base_groups) > 256\` after candidate construction and clears the emitted candidates on overflow. The amended contract requires pre-allocation charging and retained partial output plus an explicit frontier.

### Acceptance

Cover same-size scripts; nested/parent scripts; left/right and pre/post/both slots; multi-token bases and operands; composite groups; competing bases; exact markers; homogeneous versus mixed Unicode script roles; rotated/sheared/unsupported G03 frames; values around the old 0.5 threshold with unchanged candidate inclusion; and 255/256/257 alternatives. At 257, assert exactly 256 retained alternatives, an exact frontier, incomplete status and no unique/accepted result.

## 6. G08 — direct ownership is authoritative; recursive coverage is derived

### Canonical records and registry

Implement the existing design's records in their assigned locations:

- \`CandidateClaimCoverage\` in \`models/v1/notation.py\`, shared by evidence and resolver layers.
- \`NotationStructureHypothesis\`, \`NotationDirectComponentReference\`, \`NotationComponentRoleAssignment\`, \`NotationMarkerRoleReference\` and the immutable \`STRUCTURE_KIND_SCHEMAS\` registry in \`specialists/notation_resolver.py\`.
- Registry version: \`notation-structure-kinds-v1\`.
- One private \`_validate_structure_ownership\` validator in \`notation_resolver.py\`; it is pure with respect to source graph inputs and returns a frozen \`StructureOwnershipValidationResult\` from that module. The result fields are \`hypothesis_id\`, \`disposition\` (\`valid\`, \`invalid\`, \`incomplete\`), derived \`recursive_source_token_ids\`, sorted \`violations\` and sorted \`reason_codes\`. Each \`StructureOwnershipViolation\` carries \`code\`, \`hypothesis_id\`, optional \`component_role\`, optional \`reference_id\` and optional \`related_hypothesis_id\`. Use finite codes: \`schema_mismatch\`, \`role_cardinality_violation\`, \`disallowed_child_kind\`, \`duplicate_direct_reference\`, \`duplicate_direct_token_owner\`, \`multiple_child_parents\`, \`leaf_overlap\`, \`owner_mismatch\`, \`coordinate_mismatch\`, \`claim_coverage_incomplete\`, \`active_cycle\`, \`missing_child\` and \`enumeration_incomplete\`. Schema/identity/ownership contradictions are \`invalid\`; cycle, missing child or incomplete enumeration is \`incomplete\`; valid requires complete traversal and no violations. If both invalid and incomplete findings exist, invalid takes precedence while retaining every violation/reason.

Do not add parallel StructureComponentReference, StructureContainmentConstraint, ownership graph or second resolver. The direct-component reference tuple is the authoritative ownership ledger for consuming token/child components. Role assignments retain candidate/adjudication alternatives. For an accepted token/child assignment, the tuple `(component_id, component_kind, role, ordinal)` must resolve to exactly one direct-component reference `(reference_id, reference_kind, role, ordinal)`; token maps to `reference_kind="token"`, child hypothesis maps to `reference_kind="child_hypothesis"`. A marker-bundle assignment resolves instead to the exact ordered marker-role references in its bundle and never creates a direct consuming edge. An ambiguous/unresolved role assignment is not a consuming ownership edge and cannot produce an accepted projection.

The finite registry selects exactly one schema from structure kind, optional component-list kind, origin, and exact grammar production or registered synthesis rule. It defines allowed direct roles, cardinalities, token/child reference kinds, allowed child structure kinds, marker roles, prerequisites and composition eligibility. Unknown structure kinds, roles, production mappings or synthesis rules are configuration/integrity failures, not permissive fallback cases. G11's exact RHS role map is authoritative for grammar-child/token/marker positions; the structure registry validates the resulting structural role/cardinality and allowed child kind. Neither registry substitutes for the other.

### Direct versus recursive ownership

A direct token reference consumes exactly that token and carries its complete source-observation IDs and exact P3 claim-coverage intersections. A direct child-hypothesis reference consumes the child hypothesis as one component; its direct token IDs, source-observation IDs and claim coverage are empty. The parent's recursive token coverage is derived as the union of its direct token references, its children’s recursive token coverage and consuming text-marker tokens. Never copy descendant leaves into the parent's direct token list.

A child structure has exactly one consuming direct parent within a selected interpretation. A source token leaf has exactly one consuming ownership edge within that interpretation: either a direct token-component reference or a consuming text-marker reference. Containment is acyclic. A child may be nested under an ancestor without creating a direct ownership conflict between the ancestor and descendant leaves.

Example: outer fraction numerator directly references inner fraction; inner fraction directly owns numerator token \`a\` and denominator token \`b\`; outer fraction directly owns denominator token \`c\`. The outer recursive leaf set is \`{a,b,c}\`, but its direct token set is only \`{c}\`. This is valid. The inner fraction does not directly conflict with the outer fraction over \`a\` or \`b\`.

Two incomparable structures that directly claim the same token, two direct roles in one structure that claim the same token, a child with two consuming parents, partial leaf overlap, or a cycle is invalid/ambiguous under the typed validator. Competing hypotheses may share leaves because they belong to alternative interpretations; they cannot both be selected into one interpretation when their direct ownership conflicts. Do not choose a winner by shortest span or input order.

Geometry-only marker references live in the separate marker-reference tuple, are non-consuming, carry no token/P3 claim coverage and may be shared by competing hypotheses. Text marker tokens are consuming and participate in recursive token coverage. Embedded combining marks are non-consuming codepoint ranges within their base token and do not create a second consuming edge.

### Coverage, scope and failure semantics

For every direct token component, claim coverage is the exact intersection between that component's token set and each referenced P3 candidate claim. The union of those intersections must equal the component token set. Missing or inconsistent coverage leaves the hypothesis unresolved; it is not silently repaired.

Every child must match archive ID, source-index digest, page and coordinate-space identity and compatible exact canonical owner path. Region membership is context, not ownership. Cross-owner composition is prohibited unless an explicitly existing scope qualification authorizes it.

Missing child references, active cycles, incomplete child enumeration or exhausted budgets propagate typed incomplete status. They are never interpreted as an absent child or proof of uniqueness. Schema/identity contradictions are invalid evidence; missing/unqualified prerequisites are unknown/unresolved, not violated. Alternative interpretations may share source leaves; direct ownership is evaluated within each interpretation.

The existing \`ResolvedNotationStructure.component_token_ids\`, where still consumed by existing projections, is a derived recursive-coverage projection only. It is not a direct ownership authority and must not be used to reintroduce global token-set exclusivity. Replace the current \`_resolve_fraction_component_exclusivity\` token-overlap rule with \`_validate_structure_ownership\`; retain legal ancestor/descendant containment and reject incomparable direct conflicts. No parallel legacy validator or dual authority.

### Acceptance

Cover nested fractions in both directions; outer/inner fraction worked example; continued fractions; sibling competing bars; shared geometry-only marker evidence; same token in two direct roles; incomparable hypotheses sharing a leaf; child with two parents; partial overlap; cycles; missing child references; owner/page/coordinate mismatch; incomplete enumeration; claim-coverage mismatch; serialization/reload; and deterministic results under input permutation. Assert legal nesting survives while competing sibling interpretations remain ambiguous.

## 7. Frozen data flow and dependency edges

The contract direction is:

1. Existing P1/P2 archive and source index → G01 \`PageSpatialMap\` with exact native observation preservation, including ordered qu points.
2. G01 \`PageSpatialMap\` → G02 correspondence records in the existing \`NotationRelationshipGraph\`; unmatched streams remain explicit.
3. G02 graph → existing candidate-set tokenizer. RAWDICT text creates tokens; unique correspondence IDs are supporting provenance only.
4. G02 correspondence + G03 derived geometry → resolver measurements. Trace attributes are consumed only through unique exact correspondence.
5. G04 explicit immutable default policy/unavailable metrics → policy evaluation; it is non-blocking and cannot fabricate geometry or semantic evidence.
6. G06 neutral script candidates → G11 exact ScriptOperand production/RHS role admission. G06 never chooses semantic script role.
7. G08 direct ownership/schema validation → G11 grammar hypothesis admission and G09/G10 family hypotheses; G12 consumes the same validated ownership semantics.
8. Only G12's final immutable result flows to G15 composition; G16 independently qualifies held-out recall, precision, abstention and fidelity.

Directional edges: G01→G02; G01→G03/G07; G02→G03/G06/G11; G03→G06; G04→G03 policy as a non-blocking input; G06→G11/G12; G08→G11/G09/G10/G12. G04 is not on the critical path. G08 validation is required before any nested structure can be accepted.

### Shared bounded-enumeration report contract

Use one frozen `NotationEnumerationReport` model in `models/v1/notation.py` for producer frontiers; do not create a different report shape for correspondence, script candidates or later graph stages. Its required fields are: `report_id`, `producer_id`, `scope_identity`, `rule_version`, `limit_name`, `limit_value`, `attempted_count`, `emitted_count`, ordered `emitted_candidate_ids`, `last_examined_candidate_key`, `next_unprocessed_candidate_key`, `complete`, and `reason_code`. `scope_identity` is a nonempty tuple of stable identity strings (archive, source-index, page and the producer-specific owner/script-group identity); candidate keys are ordered tuples of stable strings. Counts are non-negative; emitted count equals the emitted-ID count; a complete report has no next-unprocessed key and a null reason; an incomplete report has a stable next key and non-null reason. `last_examined_candidate_key` is null only when no candidate was examined. The report ID hashes every field except itself. Candidate IDs preserve deterministic emission order; report collections are sorted by report ID.

The existing `NotationRelationshipGraph` owns its G02 reports as `enumeration_reports`; the existing `NotationResolutionResult` owns G06 reports and affected neutral script candidates reference them by ID. The typed `NotationEnumerationLimitError` carries the complete report. G02 raises it and publishes no partial graph; G06 returns its retained candidate prefix with an incomplete report and unresolved disposition. The established vertical-slice adapter may translate only the expected G02 resource-limit exception into its partial outcome without mutating the existing document/source state. This shared report is diagnostic evidence, not a new pipeline stage or budget.

### G08 joint-graph projection

The validated hypothesis/ownership records remain authoritative. The existing joint graph is a projection, not a second ownership store: add `NotationJointNodeKind.structure_hypothesis` for each hypothesis and use the registered `NotationJointEdgeKind` values `direct_component_role`, `recursive_containment`, `marker_attachment`, `policy_adjudication`, `semantic_support`, `operator_scope` and `enumeration_frontier`. The `direct_component_role` edge is projected from the canonical direct-component reference; `recursive_containment` is derived by traversal and must not be used to infer direct ownership. Marker edges project marker-role references. Keep the existing `resolved_structure` node only for accepted projections; represent a budget-limited hypothesis with the existing `status="resource_limit_exceeded"` on its structure-hypothesis node. Update the existing Literal types, validators and identity payloads together; never use free-form edge-kind strings.

## 8. Identity, version, budget and test ownership

- Source archive, P2 source index and source observation IDs are immutable. Derived correspondence, geometry, hypotheses and ownership records have their own deterministic identities.
- Correspondence tuples, unmatched IDs, and all G02 alternatives participate in relationship-graph identity. Token correspondence references participate in candidate-set identity but not token identity.
- G06 script candidate/frontier semantics participate in candidate identity and the existing resolver rule version. G08 schema version, direct components, role assignments, marker references, recursive coverage and validator outcomes participate in hypothesis/joint-graph identity.
- Bump only the producer/version whose serialized semantics or digest inputs change. Bind the exact policy digest to dependent policy adjudications; do not substitute it for archive/index/page/owner identity.
- G02 uses the existing shared relationship-graph comparison/edge budgets. G06 uses the 256 per-script-group cap and existing resolver enumeration accounting. G08 validation is bounded by existing hypothesis/graph budgets and direct-edge traversal; do not add an unbounded Cartesian product or invent a second budget.
- G01 tests belong to existing evidence/capture tests; G02 to evidence and relationship-graph tests; G04 to policy/evidence tests; G06 and G08 to resolver/structure tests; G11 verifies exact RHS role mapping and admission; G12 verifies joint graph propagation. Keep each invariant tested at its producer boundary and add cross-gap integration cases only where the data crosses a boundary.

## 9. Wave 0 exit criteria and remaining gates

Wave 0 is complete when this amendment is committed and indexed, the immutable baseline remains untouched, all five contracts above are the single authoritative interface for the listed gaps, and the dependency/data-flow statements are reflected in the parent implementation plan.

This is design closure, not runtime completion. The following remain Wave 1+ implementation/verification gates:

- Implement G01 qu normalization and its evidence tests.
- Implement G02 correspondence records, deterministic exact matching, shared budgets and atomic graph publication.
- Implement G04 explicit policy default/unavailable metric behavior without a font subsystem.
- Implement G06 complete candidate enumeration, pre-allocation cap and retained frontier.
- Implement G08 direct ownership records, immutable schema registry and acyclic validator.
- Run focused tests, full V1 notation specialist tests, deterministic identity checks and relevant qualification gates in the execution environment.

No application source or tests were changed in Wave 0. The active GitHub connection can read and commit repository files but this execution environment cannot clone the repository or run its Python test suite; local GitHub DNS resolution failed. Therefore no test pass is claimed. The committed document and branch-head verification are the available Wave 0 verification evidence.
