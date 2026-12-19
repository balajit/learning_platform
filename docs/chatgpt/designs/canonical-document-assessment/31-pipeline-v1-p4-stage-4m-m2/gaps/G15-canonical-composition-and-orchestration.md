<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G15 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G15; existing §8.3 status: **Specified**.
- **Primary source section:** [§G15 — G15 — Canonical composition and orchestration (P0, X/Q)](G15-canonical-composition-and-orchestration.md#src-b0022) (source lines 252–265).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§6.1 — 6.1 Normative data contracts and integration boundaries](../shared/06-integration-contracts.md#src-b0071) (source lines 1222–1236).
- [§6.2 — 6.2 Verified execution substrate and composition safety contract](../shared/06-integration-contracts.md#src-b0072) (source lines 1237–1249).
- [§6.2.2 — 6.2.2 Application execution boundary and migration gate](G15-part-02-canonical-composition-and-integration.md#src-b0079) (source lines 1372–1379).
- [§7 — 7. Implementation sequence aligned to the approved five-step roadmap](../status/01-implementation-sequence-and-readiness.md#src-b0121) (source lines 2953–2964).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- [§6.2.3 — 6.2.3 Normative notation-to-CanonicalDocument B composition contract](G15-part-02-canonical-composition-and-integration.md#src-b0080) (source lines 1380–1383).
- [§6.2.4 — 6.2.4 P3 claim-stage invocation — existing runner, exact hand-off](G15-part-02-canonical-composition-and-integration.md#src-b0088) (source lines 1546–1591).
- [§6.6 — 6.6 Existing test-suite migration map and regression ownership](G16-part-02-test-migration-and-regression-ownership.md#src-b0112) (source lines 2824–2855).
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **roadmap grouping; not a directional dependency** with G16, G01, G02, G03, G04, G05, G06, G07, G11, G08, G09, G10, G12 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G15 — G15 — Canonical composition and orchestration (P0, X/Q)](G15-canonical-composition-and-orchestration.md#src-b0022) (source lines 252–265).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- [§6.2 — 6.2 Verified execution substrate and composition safety contract](../shared/06-integration-contracts.md#src-b0072) (source lines 1237–1249).
- [§6.2.2 — 6.2.2 Application execution boundary and migration gate](G15-part-02-canonical-composition-and-integration.md#src-b0079) (source lines 1372–1379).
- [§6.6 — 6.6 Existing test-suite migration map and regression ownership](G16-part-02-test-migration-and-regression-ownership.md#src-b0112) (source lines 2824–2855).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Existing adversarial/review sections:**
- [§5.3 — 5.3 Adversarial code findings and mandatory migration](../shared/01-family-policy-and-thresholds.md#src-b0032) (source lines 446–466).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- **Existing status and qualification gates:**
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) (source lines 3035–3038).
- **Source code references extracted from the listed source blocks:**
  - Source: `scripts/build_notation_source_oracle.py`, `scripts/generate_notation_test_pdfs.py`, `scripts/prove_pipeline_fresh_run.py`, `src/learning_platform/pipeline/document/runner.py`
  - Tests: `tests/fixtures/notation_pdf_generator`, `tests/fixtures/notation_recognition_oracle`, `tests/integration/test_notation_pdf_generator_e2e.py`, `tests/qualification`, `tests/unit/pipeline/v1/capture/test_page_capture_geometry.py`, `tests/unit/pipeline/v1/specialists/test_notation_candidate_contract.py`, `tests/unit/pipeline/v1/specialists/test_notation_claims.py`, `tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py`, `tests/unit/pipeline/v1/specialists/test_notation_earley.py`, `tests/unit/pipeline/v1/specialists/test_notation_grammar.py`, `tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py`, `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`, `tests/unit/pipeline/v1/test_pymupdf_capture.py`, `tests/unit/test_notation_source_oracle.py`

## Dedicated parts and shared references

- [gaps/G15-part-01-external-artifact-boundary.md](G15-part-01-external-artifact-boundary.md)
- [gaps/G15-part-02-canonical-composition-and-integration.md](G15-part-02-canonical-composition-and-integration.md)

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0022"></a>
<!-- SOURCE_BLOCK_START id="B0022" sha256="019d1028ebb0e37e9c4d0c08f09df22f7cda9cbf2e877a44bba3e60c906a3c72" -->
### G15 — Canonical composition and orchestration (P0, X/Q)

**Verified existing path:** `CanonicalDocumentMould.create_sealed_baseline` produces sealed A; `ArchiveToMapperAdapter` binds the exact capture; P2 `SourceObservationIndex` and the existing TextFlow → optional List → Footnote handoffs produce one evolving B; TableVerticalSlice is an existing owner-preserving specialist path. `NotationClaimStage` is registered through `SpecialistRegistry`/ `SpecialistRunner`, but the inspected production source does not invoke it from notation reconstruction. `reconstruct_notation_jointly` and `equation_payload_from_notation_artifact` exist; `CanonicalDocumentBuilder` currently has mutation/validation methods but no transaction factory or child-sequence replacement operation. The application `pipeline/document/runner.py` path does not establish a V1 notation invocation or artifact persistence contract.

**Normative implementation:** use the single thin `run_notation_vertical_slice` adapter in the existing `specialists/notation_reconstruction.py` module specified in [§6.2.3](G15-part-02-canonical-composition-and-integration.md#src-b0080). Do not add `NotationReconstructionSpecialist`, `register_notation_reconstruction_specialist`, a second document pipeline, a second runner/registry, or a generic composition framework. The adapter consumes the verified archive/A/P2 and the existing table/text-flow/list/footnote results; it validates their document/page/owner ancestry and uses the final Footnote B as the sole working document. It builds PageSpatialMap → PageLayoutMap → policy-independent NotationRelationshipGraph → NotationCandidateSet → one P3 claim result through the injected existing SpecialistRunner → resolver → bounded joint reconstruction. The exact inputs, versions, limits, call order, result fields and failure semantics are normative in [§6.2.3.2–.4](../traceability/section-mapping.md#xref-662c153630693fd3).

The adapter builds a complete immutable composition plan before mutation. A notation artifact is composable only when its paired internal reconstruction detail and external v2.0 artifact agree, source ranges resolve exactly through P2, direct owner and source interval constraints hold, P3 candidate/claim/terminal accounting is bijective, no required enumeration is incomplete, and no marker/footnote/list reservation or competing artifact overlaps. It applies the plan to a private B copy using the existing `CanonicalDocumentBuilder` with the narrowly specified `for_transaction` and `replace_children_with_sequence` operations in [§6.2.3.4](G15-part-02-canonical-composition-and-integration.md#src-b0084); it then validates the entire graph and rechecks sealed A and mapping-report digests. A failure publishes no mutated B. Ambiguous-but-source-complete notation may become one Equation carrying exact source text only; notation-versus-prose ambiguity, partial, unsupported, unavailable and incomplete results do not replace source text.

Typed RAWDICT source ranges are mandatory before composition: TextFlow/TableComposer full-span ranges and ListReconstruction marker-excluded content ranges are migrated to typed model fields; Python codepoint offsets are converted only at exact RAWDICT character boundaries. FootnoteAssociation offsets remain Python Unicode-codepoint offsets into the current TextSegment text and must be preserved/remapped explicitly. The exact source-range partition and inline/display rules are specified in [§6.2.3.3–.4](../traceability/section-mapping.md#xref-5c3d1a874fe3680b). Do not mark the source inventory consumed a second time: TextFlow/Table/List already own those source spans; notation refines their canonical text projection.

**Application adoption remains a separate gate, not part of this adapter.** Do not modify `pipeline/document/runner.py`, `PipelineOrchestrator`, `all_layouts`, `Resource` attachment or persistence payloads until a real application caller, durable artifact contract, reload path and process/document/run identity have been traced and approved. [§6.2.2](G15-part-02-canonical-composition-and-integration.md#src-b0079) is the migration gate. This distinction prevents the internal V1 vertical slice from being misrepresented as an already wired application feature.

**Acceptance:** exact tests in [§6.6](G16-part-02-test-migration-and-regression-ownership.md#src-b0112) and [§6.2.3](G15-part-02-canonical-composition-and-integration.md#src-b0080): real native-PDF archive → sealed A/P2 → existing owner stages → notation adapter → EquationPayload/CanonicalDocument B → canonical validation/serialization/reload; A and mapping report remain byte-identical; original text is partitioned exactly once; owner paths, reading order, table cells and footnote associations remain valid; repeated execution is deterministic/idempotent or rejects duplicate composition explicitly; failed/partial paths never publish a partially mutated B. Separately, application adoption requires a test of the actual application caller and persisted/reloaded result; a V1 adapter test is not a substitute.

<!-- SOURCE_BLOCK_END id="B0022" -->
