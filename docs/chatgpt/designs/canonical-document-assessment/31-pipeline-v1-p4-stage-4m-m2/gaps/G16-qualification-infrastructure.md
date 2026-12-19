<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G16 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G16; existing §8.3 status: **Specified**.
- **Primary source section:** [§G16 — G16 — Qualification infrastructure (P0, Q)](G16-qualification-infrastructure.md#src-b0023) (source lines 266–272).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§7 — 7. Implementation sequence aligned to the approved five-step roadmap](../status/01-implementation-sequence-and-readiness.md#src-b0121) (source lines 2953–2964).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- [§G16.1 — G16.1 — Executable qualification contract (design, not qualification)](G16-part-01-executable-qualification-contract.md#src-b0024) (source lines 273–284).
- [§5.5.4 — 5.5.4 Calibration and threshold qualification](../shared/01-family-policy-and-thresholds.md#src-b0038) (source lines 540–549).
- [§5.5.7 — 5.5.7 Deterministic offline threshold-selection algorithm](../shared/02-calibration-and-threshold-selection.md#src-b0041) (source lines 565–599).
- [§6.6 — 6.6 Existing test-suite migration map and regression ownership](G16-part-02-test-migration-and-regression-ownership.md#src-b0112) (source lines 2824–2855).
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G15 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **qualification gate** with  — [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127). §8.3 explicitly says held-out labels and CI execution remain blockers to qualification.
- **roadmap grouping; not a directional dependency** with G01, G02, G03, G04, G05, G06, G07, G11, G08, G09, G10, G12, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G16 — G16 — Qualification infrastructure (P0, Q)](G16-qualification-infrastructure.md#src-b0023) (source lines 266–272).
- [§5.5.4 — 5.5.4 Calibration and threshold qualification](../shared/01-family-policy-and-thresholds.md#src-b0038) (source lines 540–549).
- [§5.5.7 — 5.5.7 Deterministic offline threshold-selection algorithm](../shared/02-calibration-and-threshold-selection.md#src-b0041) (source lines 565–599).
- [§6.6 — 6.6 Existing test-suite migration map and regression ownership](G16-part-02-test-migration-and-regression-ownership.md#src-b0112) (source lines 2824–2855).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Existing adversarial/review sections:**
- [§5.3 — 5.3 Adversarial code findings and mandatory migration](../shared/01-family-policy-and-thresholds.md#src-b0032) (source lines 446–466).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- **Existing status and qualification gates:**
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) (source lines 3035–3038).
- **Source code references extracted from the listed source blocks:**
  - Source: `scripts/build_notation_source_oracle.py`, `scripts/evaluate_notation_geometry.py`, `scripts/generate_notation_test_pdfs.py`, `scripts/qualify_notation_policy.py`
  - Tests: `tests/fixtures/notation_pdf_generator`, `tests/fixtures/notation_recognition_oracle`, `tests/integration/test_notation_pdf_generator_e2e.py`, `tests/qualification`, `tests/unit/pipeline/v1/capture/test_page_capture_geometry.py`, `tests/unit/pipeline/v1/specialists/test_notation_candidate_contract.py`, `tests/unit/pipeline/v1/specialists/test_notation_claims.py`, `tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py`, `tests/unit/pipeline/v1/specialists/test_notation_earley.py`, `tests/unit/pipeline/v1/specialists/test_notation_grammar.py`, `tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py`, `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`, `tests/unit/pipeline/v1/test_pymupdf_capture.py`, `tests/unit/test_notation_source_oracle.py`

## Dedicated parts and shared references

- [gaps/G16-part-01-executable-qualification-contract.md](G16-part-01-executable-qualification-contract.md)
- [gaps/G16-part-02-test-migration-and-regression-ownership.md](G16-part-02-test-migration-and-regression-ownership.md)

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/02-calibration-and-threshold-selection.md](../shared/02-calibration-and-threshold-selection.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0023"></a>
<!-- SOURCE_BLOCK_START id="B0023" sha256="bd92bc0aaf49144ccab04b6cfb46f669cda01717f261e6ca1b0fa0731b91db22" -->
### G16 — Qualification infrastructure (P0, Q)
**Cause:** earlier CI run 50386911787 passed capture (35+3), parser/composition (123), source oracle (21); focused workflow did not run relationship tests. Prior experiment used PyMuPDF 1.26.7 vs repository-reported lock 2.2. No candidate-level precision/recall, transform robustness or calibrated uncertainty established.

**Change:** extend `scripts/build_notation_source_oracle.py`, `scripts/generate_notation_test_pdfs.py`, `tests/fixtures/notation_recognition_oracle`, `tests/fixtures/notation_pdf_generator`, `.github/workflows/ci.yml`; proposed `GeometryQualificationProfile`, `ThresholdQualificationRecord`, `evaluate_notation_geometry`, `test_notation_geometry_metamorphic.py`. Include existing `test_notation_relationships.py`, `test_notation_reconstruction.py`, `test_notation_composition_contract.py`, `test_notation_source_oracle.py` in appropriate CI. Record locked dependency and actual runtime version, engine/font hashes, source labels and fixture digest. Oracle must be independent of implementation predictions; annotate multiple valid interpretations and unobservable semantics. Avoid training/test leakage by grouping source expression families and document/font profiles. Include AP Physics fixture as real-world regression, not sole ground truth.

**Acceptance:** candidate recall, false candidate rate, direct attachment accuracy, structural exact match/tree relation F1, semantic accuracy on identifiable cases, abstention coverage/risk, source coverage, runtime/memory and truncation. Report per profile/component with denominators and uncertainty, not only aggregate. CDM is complementary visual/character matching, not proof of semantic or provenance correctness. Establish baseline and approve target operating points before threshold promotion; no invented accuracy targets.

<!-- SOURCE_BLOCK_END id="B0023" -->
