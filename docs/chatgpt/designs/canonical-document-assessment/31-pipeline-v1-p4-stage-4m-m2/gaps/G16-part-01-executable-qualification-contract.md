<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G16 continuation — executable qualification contract

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §G16.1 — G16.1 — Executable qualification contract (design, not qualification)

## Original source blocks

<a id="src-b0024"></a>
<!-- SOURCE_BLOCK_START id="B0024" sha256="3aca7c3acaf5baa1f7f8cdbb273d9e3985f906eb7d88c43bfe3f48a6058b0959" -->
### G16.1 — Executable qualification contract (design, not qualification)

Reuse build_oracle and bind_source_elements_to_p2 in scripts/build_notation_source_oracle.py and generate_suite/GenerationManifest in scripts/generate_notation_test_pdfs.py. The existing _plain_constructs inventory is deliberately non-exhaustive and _bounds_match uses a 0.5 tolerance; neither establishes semantic truth or a qualified geometry threshold. Binding is evidence linkage only. Never use nearest bounds as a gold attachment label. Keep generated source expectations separate from independently reviewed PDF-observable interpretations.

Add a versioned JSON qualification manifest alongside tests/fixtures/notation_recognition_oracle. Required fields: schema_version, corpus_id, source PDF SHA256, generation manifest digest (nullable for imported PDFs), archive digest, P2 digest, document_group_id, split (development or held_out), runtime dependency versions, case records. Each case contains case_id, page, canonical owner path (nullable only for explicitly unbound cases), source observation IDs, construct family, expected alternatives (role-labelled trees with leaf source IDs), observability (identifiable, ambiguous, unobservable), adjudication status (human_verified, provisional, unreviewed, invalidated), reviewer record IDs, and reason. Reject duplicate case IDs, dangling source IDs, digest mismatches, cross-split document groups and human_verified identifiable cases without exactly one expected alternative. Ambiguous cases require at least two alternatives; unobservable cases require a reason, not an invented tree. Existing provisional records remain regression inputs, never qualification gold.

Add scripts/evaluate_notation_geometry.py as an offline consumer of the existing V1 reconstruction output and this manifest, not a new runtime stage. Inputs: manifest, per-case reconstruction artifacts and candidate/hypothesis diagnostics, predeclared policy qualification profile. Join by case_id and verify archive/P2/policy/feature version identities. Missing output counts as failure/incomplete, not a dropped denominator. Canonicalize tree comparison by construct kind, ordered role-labelled children and exact leaf source IDs; ignore generated node IDs only. Compare against every independently permitted alternative. Report per family and document group: eligible cases, excluded cases by reason, candidate recall (gold alternatives present / gold alternatives), identifiable exact-match accuracy (correct accepted trees / identifiable cases), accepted precision (correct accepted / accepted identifiable cases), coverage (accepted identifiable / identifiable cases), ambiguous false commitment (unique accepted / ambiguous cases), unobservable false commitment (unique accepted / unobservable cases), incomplete count, source accounting violations, elapsed time and peak memory with measurement method. Zero denominators produce null, never 100%. Count source accounting violations separately and fail on any. Report both micro counts and per-document results; confidence interval method and operating points must be predeclared in the qualification profile; absent profile or insufficient eligible groups produces NOT_QUALIFIED. Do not promote policies using regression-only or held-out feedback.

Example: 10 identifiable cases, 8 with gold candidate retained, 6 correct accepted, 1 incorrect accepted, 3 abstained: candidate recall 8/10, accuracy 6/10, precision 6/7, coverage 7/10. Two additional ambiguous cases with one unique commitment yield ambiguous false commitment 1/2; do not merge them into identifiable accuracy.

CI: extend the existing explicit notation pytest invocation in .github/workflows/ci.yml with test_notation_relationships.py and the new native geometry/metamorphic and qualification contract tests. Retain existing generator and three named integration tests, including test_m2_03_v2_candidate_suite_binds_to_p1_p2_without_semantic_claims. Remove the proposed multimodal provenance test from M2 scope. Unit tests must cover duplicate IDs, digest mismatch, split leakage, provisional exclusion, missing outputs, zero denominators, multiple permitted alternatives, false commitment, and exact role/leaf comparison. Metamorphic tests compare source-labelled structures across supported rotations/scales, never claim arbitrary affine support. CI contract tests can pass with synthetic labels; empirical promotion requires independently reviewed real corpus and approved operating points. The evaluator implementation is specified; qualification data and operating points remain open.

<!-- SOURCE_BLOCK_END id="B0024" -->
