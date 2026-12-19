<!-- GENERATED NAVIGATION METADATA: master index only; the original design content is in marked source blocks. -->
# Stage 4M-M2 decomposed design set

**Immutable source:** [`docs/chatgpt/designs/canonical-document-assessment/31-pipeline-v1-p4-stage-4m-m2-GapAnalysis.md`](../31-pipeline-v1-p4-stage-4m-m2-GapAnalysis.md)

**Source branch/commit:** `feat/dev_canonical_model_impl_p4` / `bad893a61bf0403f8d4a32fe2f1f9dd232fd98d5`<br>
**Source file SHA-256:** `51a7a631c1b82b79f89586dab7e39ee706e5dee0c54ca6f7da0e61eb12b744e4`<br>
**Source Git blob:** `15c5390546b4da987550ebefad5287bc0eba1ed4`<br>
**Source size:** 129478 cl100k / 129877 o200k tokens; budget count `129877`.

This decomposition is a navigation/readability layer only. Original content blocks are stored once, with reversible cross-reference formatting. The source file above remains unchanged and is the immutable baseline.

## Prioritized gap entry points

- [G03 — Rotation-aware pair geometry, local scale and uncertainty (P0, X/Q)](gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md)
- [G05 — Region admission and scope in the existing page graph (P1, X)](gaps/G05-region-admission-and-scope-in-the-existing-page-graph.md)
- [G07 — Reuse drawing observations and neutral geometry candidates for rule evidence (P1, X)](gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md)
- [G09 — Accent hypotheses use the existing structure and marker models (P1, X/N)](gaps/G09-accent-hypotheses-and-marker-models.md)
- [G10 — Radical scope uses existing structure and marker evidence (P1, X)](gaps/G10-radical-scope-and-marker-evidence.md)

## Complete gap inventory and source status (§8.3)

| Gap | Existing status | Entry point |
|---|---|---|
| G01 | Specified | [G01 — Reuse existing native capture evidence; no new capture flow (P1, X)](gaps/G01-reuse-existing-native-capture-evidence.md) |
| G02 | Specified | [G02 — Evidence correlation and lexical fidelity (P0, X)](gaps/G02-evidence-correlation-and-lexical-fidelity.md) |
| G03 | Partial | [G03 — Rotation-aware pair geometry, local scale and uncertainty (P0, X/Q)](gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md) |
| G04 | Specified | [G04 — Optional font metrics are unavailable evidence, not a new subsystem (P1, N)](gaps/G04-optional-font-metrics-are-unavailable-evidence.md) |
| G05 | Partial | [G05 — Region admission and scope in the existing page graph (P1, X)](gaps/G05-region-admission-and-scope-in-the-existing-page-graph.md) |
| G06 | Specified | [G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md) |
| G07 | Partial | [G07 — Reuse drawing observations and neutral geometry candidates for rule evidence (P1, X)](gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md) |
| G08 | Specified | [G08 — Recursive containment versus direct ownership (P0, X)](gaps/G08-recursive-containment-versus-direct-ownership.md) |
| G09 | Partial | [G09 — Accent hypotheses use the existing structure and marker models (P1, X/N)](gaps/G09-accent-hypotheses-and-marker-models.md) |
| G10 | Partial | [G10 — Radical scope uses existing structure and marker evidence (P1, X)](gaps/G10-radical-scope-and-marker-evidence.md) |
| G11 | Specified | [G11 — Structural and domain coverage through existing grammar and hypotheses (P1/P2, X/Q)](gaps/G11-structural-and-domain-coverage.md) |
| G12 | Specified | [G12 — Joint ambiguity resolution in the existing graph and interpretation models (P0, X)](gaps/G12-joint-ambiguity-resolution-and-existing-graph.md) |
| G13 | Excluded | [G13 — Recognizer admission (excluded)](gaps/G13-recognizer-admission-excluded.md) |
| G14 | Excluded | [G14 — Multimodal fusion (excluded)](gaps/G14-multimodal-fusion-excluded.md) |
| G15 | Specified | [G15 — Canonical composition and orchestration (P0, X/Q)](gaps/G15-canonical-composition-and-orchestration.md) |
| G16 | Specified | [G16 — Qualification infrastructure (P0, Q)](gaps/G16-qualification-infrastructure.md) |

## Existing roadmap reading order

The source §7.1 groups work as: Step 1 — G16; Step 2 — G01–G07 and G11; Step 3 — G08–G12; Step 4 — G15; Step 5 — display/rendering outside this M2 design. This records the source grouping, not additional dependencies.

Shared documents are listed in the complete inventory below. Each gap entry point links its exact source sections, shared material, existing acceptance/test references, and explicitly stated cross-gap relationships.

## Traceability and verification

- [Section mapping](traceability/section-mapping.md)
- [Explicit gap relationships](traceability/gap-dependency-matrix.md)
- [Existing adversarial closure](reviews/01-adversarial-closure.md)
- [Readiness and closure status](status/01-implementation-sequence-and-readiness.md)
- [Machine-readable decomposition manifest](traceability/decomposition-manifest.json) (50676 tokens; metadata, not a design document)
- Verification utility: [`traceability/verify_decomposition.py`](traceability/verify_decomposition.py); run `uv run python traceability/verify_decomposition.py verify`.

## Complete Markdown document inventory

Counts use tiktoken `cl100k_base` and `o200k_base` when available; the budget count is the larger. Keep the master index near or below 4,000 and individual design pieces below 15,000 where practical. The 8,000–12,000 range is preferred, not a hard gate; shorter entry points and sections are intentional. The complete section-to-file mapping is in the linked traceability document.

| Document | Tokens (cl100k / o200k; budget=max) |
|---|---:|
| [`00-shared-context.md`](00-shared-context.md) | 3774 / 3789 (3789) |
| [`README.md`](README.md) | 3423 / 3453 (3453) |
| [`gaps/G01-reuse-existing-native-capture-evidence.md`](gaps/G01-reuse-existing-native-capture-evidence.md) | 2692 / 2690 (2692) |
| [`gaps/G02-evidence-correlation-and-lexical-fidelity.md`](gaps/G02-evidence-correlation-and-lexical-fidelity.md) | 3138 / 3115 (3138) |
| [`gaps/G03-part-01-affine-and-native-shape-evidence.md`](gaps/G03-part-01-affine-and-native-shape-evidence.md) | 3534 / 3537 (3537) |
| [`gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md`](gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md) | 3036 / 3044 (3044) |
| [`gaps/G04-optional-font-metrics-are-unavailable-evidence.md`](gaps/G04-optional-font-metrics-are-unavailable-evidence.md) | 1476 / 1479 (1479) |
| [`gaps/G05-part-01-region-hypotheses.md`](gaps/G05-part-01-region-hypotheses.md) | 791 / 789 (791) |
| [`gaps/G05-region-admission-and-scope-in-the-existing-page-graph.md`](gaps/G05-region-admission-and-scope-in-the-existing-page-graph.md) | 2273 / 2277 (2277) |
| [`gaps/G06-part-01-script-grammar-and-geometry.md`](gaps/G06-part-01-script-grammar-and-geometry.md) | 4682 / 4717 (4717) |
| [`gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md`](gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md) | 2279 / 2282 (2282) |
| [`gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md`](gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md) | 2856 / 2864 (2864) |
| [`gaps/G08-part-01-fraction-hypothesis-enumeration.md`](gaps/G08-part-01-fraction-hypothesis-enumeration.md) | 2777 / 2786 (2786) |
| [`gaps/G08-recursive-containment-versus-direct-ownership.md`](gaps/G08-recursive-containment-versus-direct-ownership.md) | 1839 / 1835 (1839) |
| [`gaps/G09-accent-hypotheses-and-marker-models.md`](gaps/G09-accent-hypotheses-and-marker-models.md) | 2547 / 2557 (2557) |
| [`gaps/G09-part-01-accent-hypotheses.md`](gaps/G09-part-01-accent-hypotheses.md) | 1806 / 1800 (1806) |
| [`gaps/G10-part-01-radical-hypotheses.md`](gaps/G10-part-01-radical-hypotheses.md) | 1814 / 1815 (1815) |
| [`gaps/G10-radical-scope-and-marker-evidence.md`](gaps/G10-radical-scope-and-marker-evidence.md) | 2595 / 2607 (2607) |
| [`gaps/G11-part-01-grammar-audit-and-current-admission.md`](gaps/G11-part-01-grammar-audit-and-current-admission.md) | 11034 / 11135 (11135) |
| [`gaps/G11-part-02-target-grammar-manifest.md`](gaps/G11-part-02-target-grammar-manifest.md) | 11323 / 11557 (11557) |
| [`gaps/G11-part-03-recursive-and-domain-coverage.md`](gaps/G11-part-03-recursive-and-domain-coverage.md) | 6025 / 6054 (6054) |
| [`gaps/G11-part-04-role-maps-and-production-admission.md`](gaps/G11-part-04-role-maps-and-production-admission.md) | 10393 / 10461 (10461) |
| [`gaps/G11-structural-and-domain-coverage.md`](gaps/G11-structural-and-domain-coverage.md) | 3797 / 3803 (3803) |
| [`gaps/G12-joint-ambiguity-resolution-and-existing-graph.md`](gaps/G12-joint-ambiguity-resolution-and-existing-graph.md) | 2642 / 2634 (2642) |
| [`gaps/G12-part-01-joint-solver-feedback.md`](gaps/G12-part-01-joint-solver-feedback.md) | 2098 / 2095 (2098) |
| [`gaps/G13-recognizer-admission-excluded.md`](gaps/G13-recognizer-admission-excluded.md) | 1172 / 1177 (1177) |
| [`gaps/G14-multimodal-fusion-excluded.md`](gaps/G14-multimodal-fusion-excluded.md) | 1192 / 1198 (1198) |
| [`gaps/G15-canonical-composition-and-orchestration.md`](gaps/G15-canonical-composition-and-orchestration.md) | 3110 / 3112 (3112) |
| [`gaps/G15-part-01-external-artifact-boundary.md`](gaps/G15-part-01-external-artifact-boundary.md) | 4253 / 4239 (4253) |
| [`gaps/G15-part-02-canonical-composition-and-integration.md`](gaps/G15-part-02-canonical-composition-and-integration.md) | 9742 / 9745 (9745) |
| [`gaps/G16-part-01-executable-qualification-contract.md`](gaps/G16-part-01-executable-qualification-contract.md) | 1010 / 1013 (1013) |
| [`gaps/G16-part-02-test-migration-and-regression-ownership.md`](gaps/G16-part-02-test-migration-and-regression-ownership.md) | 2086 / 2093 (2093) |
| [`gaps/G16-qualification-infrastructure.md`](gaps/G16-qualification-infrastructure.md) | 2260 / 2262 (2262) |
| [`reviews/01-adversarial-closure.md`](reviews/01-adversarial-closure.md) | 603 / 605 (605) |
| [`shared/01-family-policy-and-thresholds.md`](shared/01-family-policy-and-thresholds.md) | 12133 / 12140 (12140) |
| [`shared/02-calibration-and-threshold-selection.md`](shared/02-calibration-and-threshold-selection.md) | 3126 / 3143 (3143) |
| [`shared/03-bounded-candidate-enumeration.md`](shared/03-bounded-candidate-enumeration.md) | 8849 / 8861 (8861) |
| [`shared/04-cross-section-and-model-contracts.md`](shared/04-cross-section-and-model-contracts.md) | 6715 / 6705 (6715) |
| [`shared/05-structure-and-synthesis-registries.md`](shared/05-structure-and-synthesis-registries.md) | 6928 / 6973 (6973) |
| [`shared/06-integration-contracts.md`](shared/06-integration-contracts.md) | 2490 / 2491 (2491) |
| [`shared/07-drawing-owner-scope-and-marker-evidence.md`](shared/07-drawing-owner-scope-and-marker-evidence.md) | 10071 / 10081 (10081) |
| [`shared/08-repository-evidence-index.md`](shared/08-repository-evidence-index.md) | 1868 / 1866 (1868) |
| [`status/01-implementation-sequence-and-readiness.md`](status/01-implementation-sequence-and-readiness.md) | 5205 / 5202 (5205) |
| [`traceability/gap-dependency-matrix.md`](traceability/gap-dependency-matrix.md) | 724 / 725 (725) |
| [`traceability/section-mapping.md`](traceability/section-mapping.md) | 13609 / 13629 (13629) |
