<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G12 continuation — joint solver feedback

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §5.11 — 5.11 Close the joint-solver feedback gap inside the existing reconstruction function
- §5.11.1 — 5.11.1 New internal parse-evidence input to the existing resolver
- §5.11.2 — 5.11.2 Deterministic agenda algorithm
- §5.11.3 — 5.11.3 Monotonicity and solver invariants
- §5.11.4 — 5.11.4 Exact model/call-site changes

## Original source blocks

<a id="src-b0065"></a>
<!-- SOURCE_BLOCK_START id="B0065" sha256="c0e21a09cea80ad644b9d87f8386096c8ae95ec47c7ade12753ea8be758d8ba4" -->
### 5.11 Close the joint-solver feedback gap inside the existing reconstruction function

**Verified current behavior:** `reconstruct_notation_jointly` receives an already computed `NotationResolutionResult`, calls `_geometry_seed_specs` once, parses each geometry-seeded token interval once, then builds artifacts and `NotationJointGraph`. The graph builder receives the original `resolution_result.structures`. Geometry-seeded parse roots are attached to the graph/artifact, but are not passed back through `resolve_notation_candidates` and cannot create new structural hypotheses or revise a competing assignment. The current implementation is therefore a useful joint-evidence vertical slice, but not yet the bounded fixed-point solver specified in Part 24 §4.4.

**Required minimal correction:** promote the existing `reconstruct_notation_jointly` implementation to own a deterministic bounded agenda. Do not add another pipeline, specialist runner or cyclic specialist call chain.

<!-- SOURCE_BLOCK_END id="B0065" -->

<a id="src-b0066"></a>
<!-- SOURCE_BLOCK_START id="B0066" sha256="ed690b26534fed5dd42944abef01c8cffc2172f7079598d047fd2911c8c760ac" -->
#### 5.11.1 New internal parse-evidence input to the existing resolver

Define frozen `NotationGeometryParseEvidence` in `specialists/notation_resolver.py`:
- `evidence_id`, geometry candidate ID/kind, exact `structure_component_role`, mapped `parse_component_role`, admission context, parent hypothesis ID and parent production ID;
- owner path, archive/index/page identity, source observation IDs and ordered token IDs;
- complete grammar root IDs, production IDs, family labels, convention/profile IDs and parser/grammar versions;
- parse outcome (`parsed`, `no_match`, `resource_limit_exceeded`, `unavailable`);
- source interval and token coverage status, policy digest and request ID.

The evidence record is a bounded summary of a geometry-seeded parse, not an AST or a new source identity. It is created from each existing `GeometrySeededParseRequest` and its `GrammarResult`; it references the full parse alternatives held in the internal reconstruction detail. Extend `resolve_notation_candidates` with a required policy context and an optional tuple of these internal geometry-parse evidence records. The resolver combines them with the original `NotationCandidateSet` alternatives and the existing `NotationRelationshipGraph`; it returns a new immutable `NotationResolutionResult` preserving all prior and new hypotheses/decisions. It must not mutate the input result.

<!-- SOURCE_BLOCK_END id="B0066" -->

<a id="src-b0067"></a>
<!-- SOURCE_BLOCK_START id="B0067" sha256="6919767d90563dee2a915316d50f7749ff04716818d29a9a930db7b4475b1b5e" -->
#### 5.11.2 Deterministic agenda algorithm

Within `reconstruct_notation_jointly`:
1. Validate archive/index/page/owner, relationship-graph, candidate-set, initial-resolution and policy digests exactly as today.
2. Seed an ordered queue from the initial resolution's **all hypotheses**, not only accepted `structures`, plus existing page-geometry, row and source-relationship candidates. Candidate and ambiguous hypotheses may seed additional parses; unsupported or scope-violating hypotheses may not.
3. Pull the next stable geometry spec using the priority/order contract in 5.6.6. Deduplicate by request ID, which includes geometry candidate ID, both role enums, parent hypothesis/production IDs, exact owner/source/token IDs, grammar/parser/admission versions and policy digest.
4. Enforce the 128-request and 64-token/request limits before constructing the parse. Parse only the ordered text-token interval; drawing/path observations remain geometry references.
5. Convert the parse outcome into `NotationGeometryParseEvidence`. A complete root is new syntax evidence; a partial/no-match/limit/unavailable result is retained with its explicit outcome and cannot satisfy a prerequisite requiring a complete root.
6. Re-run `resolve_notation_candidates` with the accumulated geometry-parse evidence. It must preserve the initial alternatives and produce new `NotationStructureHypothesis` records, not only accepted structures.
7. Derive further geometry specs from newly added hypotheses and append only unseen request IDs. If no new hypothesis IDs and no new request IDs are produced, the agenda is at a fixed point.
8. Continue until fixed point or any existing request/parser/materialization/graph budget is reached. Because each pass must add at least one previously unseen request and total requests are capped at 128, the maximum number of productive resolver passes is 128; one final no-change pass may confirm convergence. Do not add an independent arbitrary iteration limit.
9. Build the final joint graph and internal reconstruction detail from the final resolution result, every parse request/evidence record, all competing hypotheses, and every limit/frontier report. External `NotationArtifact` is projected only after the final result is frozen.

Stable queue key: `(owner_key, geometry_kind, structure_component_role, parse_component_role, parent_hypothesis_id, parent_production_id, source_observation_ids, token_ids, geometry_candidate_id)`. If two specs have the same key, merge provenance only when their semantic roles and exact source intervals are identical; otherwise retain separate alternatives. No Python object identity or set order enters the key.

<!-- SOURCE_BLOCK_END id="B0067" -->

<a id="src-b0068"></a>
<!-- SOURCE_BLOCK_START id="B0068" sha256="dbbafbd52723a04e7bda3e33ecf62359d6446e9358658b6a3967884321e38581" -->
#### 5.11.3 Monotonicity and solver invariants

- Evidence and hypotheses are append-only. A new parse root may add a hypothesis or change its adjudication status, but it may not delete a prior candidate or source observation.
- A prior `accepted` structure is not immutable truth: if new evidence introduces a competing compatible hypothesis, downgrade the selected projection to ambiguous/unresolved and retain both.
- A candidate may be rejected only by a named hard invariant or a qualified family rule with recorded evidence. A missing parse, unknown geometry, blocked LOS or resource cap does not reject it.
- Resolver outputs are deterministic functions of the complete accumulated evidence set and policy digest. Re-running with the same set produces the same hypothesis IDs/statuses.
- Aggregate completeness is monotonic: if any parse request or upstream stage is incomplete, the final joint result is incomplete even if the remaining evidence yields one candidate.
- The fixed point is reached only when the agenda is empty and every required candidate source family has been enumerated completely. An empty queue caused by a limit is not a fixed point.

<!-- SOURCE_BLOCK_END id="B0068" -->

<a id="src-b0069"></a>
<!-- SOURCE_BLOCK_START id="B0069" sha256="5d6eac861643272e4684089cacf7818e913675d4e02c2faa97dbc06589b031dc" -->
#### 5.11.4 Exact model/call-site changes

- `NotationResolutionResult`: add `geometry_parse_evidence_ids`, `hypotheses`, `enumeration_reports`, `policy_digest` and `complete`; keep `structures` as accepted projections.
- `resolve_notation_candidates`: add required keyword-only `policy_context` and `claim_stage_result`, plus optional `geometry_parse_evidence`; validate the P3 candidate/claim bijection before resolution. Update all tests/callers atomically. No implicit default policy.
- `reconstruct_notation_jointly`: accept the same `policy_context` and immutable `claim_stage_result`; retain initial/final resolution IDs and claim-result ID; build geometry requests iteratively and use the final resolution for graph/artifact construction.
- `JointNotationReconstructionResult`: include initial/final resolution IDs, claim-result ID, all parse requests/evidence IDs, fixed-point status, enumeration reports and internal reconstruction details.
- `_build_joint_graph`: include every hypothesis and geometry-parse evidence edge, not only `resolution_result.structures`; preserve rejected/ambiguous/unresolved nodes and limit frontiers.
- `_geometry_seed_specs`: accept all hypotheses and return a deterministic iterator; include geometry-role seeds even when there is no complete expression parse.

**Acceptance fixtures:** geometry-seeded fraction numerator/denominator parses add a competing fraction hypothesis; a script base parse reveals a nested script and triggers a second request; a new parse creates a competing parent and downgrades prior acceptance to ambiguity; a blocked-LOS candidate still participates; no new hypothesis yields a fixed point; request cap reached before fixed point yields `resource_limit_exceeded` and no unique result. Assert pass count, request IDs, final resolution ID, all retained alternatives and completeness report.

<!-- SOURCE_BLOCK_END id="B0069" -->
