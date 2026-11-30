# Gate B — PDF Extraction Integrity Validation

**Date:** 2026-11-30
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Gate:** B — OCR provenance
**Authorized findings:** PIR-05 and PIR-06

## 1. Scope and closure decision

Gate B was explicitly authorized after Gate A approval. This gate replaced first-page-xref OCR identity selection with captured occurrence matching, persisted OCR region/resource/transformation lineage, and consumed provenance mutations in completeness certification. Gates C–E were excluded and were not started.

**Closure decision: VERIFIED and owner-approved for the authorized Gate B exit condition.** Every exercised OCR canonical span resolves to an indexed OCR region, captured image occurrence, resource, digest, and transformation, or is explicit unresolved/non-success. Provider identity, provider version when available, confidence policy, threshold, and render scale remain archived metadata; effective provider/configuration reproducibility remains Gate D scope.

## 2. Completion inventory

| ID | Requirement | Provenance | Status | Evidence |
|---|---|---|---|---|
| B-01 | Resolve OCR figures to exact captured image occurrences/resources instead of first page xref | ORIGINAL_REQUIREMENT / PIR-05 | VERIFIED for exercised occurrence scope | Two-image production test, occurrence/resource/digest assertions, capture reference rebinding |
| B-02 | Preserve repeated-resource and distinct-occurrence identity | ORIGINAL_REQUIREMENT / PIR-05 | VERIFIED for exercised scope | Two-image production test, repeated-resource matcher test, and captured occurrence identity model |
| B-03 | Persist stable OCR region and transformation identities through archive reload | ORIGINAL_REQUIREMENT / PIR-06 | VERIFIED | OCR archive round-trip test and `reference_index()` assertions |
| B-04 | Link canonical OCR spans to OCR-region provenance | ORIGINAL_REQUIREMENT / PIR-06 | VERIFIED | OCR span provenance assertions and canonical emission path |
| B-05 | Block certification for wrong occurrence, wrong resource/digest, missing transformation, and missing required provenance metadata | ORIGINAL_REQUIREMENT / PIR-06 | VERIFIED | `test_ocr_provenance_mutations_block_certification` |
| B-06 | Preserve provider/confidence/render metadata without labeling OCR native | DERIVED_REQUIREMENT | VERIFIED for persisted metadata | OCR outcome model, archive round-trip, confidence-policy tests |
| B-07 | Complete Gate B qualification population | DERIVED_REQUIREMENT | VERIFIED | `gate_b_full_current.txt`; 1,810 passed, 9 skipped, 14 warnings, 0 failed |

## 3. Implemented behavior

### PIR-05 — OCR image occurrence identity

- `detect_page()` now receives the capture context used by the production runner.
- OCR figures are matched against captured `RawImageOccurrence` bboxes using deterministic IoU selection.
- Ties and absent matches remain unresolved instead of guessing an xref.
- Repeated-resource occurrences retain one resource identity while receiving distinct occurrence identities; equal-score overlapping candidates remain unresolved.
- The selected occurrence reference, resource reference, and archived image digest are persisted in `OcrRegionOutcome`.
- Capture rebinding now updates occurrence resource references to the final extraction identity, eliminating stale `pending` resource IDs.

### PIR-06 — OCR lineage

- OCR spans receive `ocr/<region_id>` source provenance and `ocr_derived` mapping status.
- OCR span transformation IDs are attached to span provenance and serialized transformation records.
- OCR outcomes and nested transformations are indexed by `reference_index()` after archive reload.
- Completeness rejects completed OCR when provider identity, render scale, region identity, occurrence/resource identity, digest, or transformation identity is missing or inconsistent.
- Provider/version/confidence threshold/policy/render scale remain explicit fields; OCR is not treated as native text.
- Archive mutation coverage confirms provider identity and render-scale loss blocks certification, while provider version, confidence, and policy values survive archive reload without being promoted to native semantics.

## 4. Qualification evidence

### Focused Gate B population

```text
pytest -o addopts='' -q tests/unit/test_pipeline_document.py tests/unit/test_completeness.py tests/unit/test_document_extraction.py tests/unit/test_extraction_resource_limits.py
```

Result: **222 passed, 1 skipped, 6 warnings**.

### Complete population

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:<local-test-password>@localhost:5433/learning_platform_testing pytest -o addopts='' -q
```

Result: **1,810 passed, 9 skipped, 14 warnings, 0 failed** in **311.71 seconds**.
Summary output: `verification/fixtures/phase4/pir0_20261129/gate_b_full_current.txt`
SHA-256: `d74f62daedf78daafad5e65c803db39b3c92b682048b8d296d01166fa7556d0f`

## 5. Boundaries and next gate

- Provider/model effective-configuration drift and reproducibility identity remain Gate D responsibilities; Gate B records available provider/version metadata but does not promote unqualified configuration claims.
- Resource admission and archive lifecycle remain Gate C responsibilities.
- Owner approved Gate B and authorized Gate C on 2026-11-30. Gate C work may proceed within its plan; Gates D–E remain unauthorized.
- No Gate B requirement is implemented-but-unverified or remains actionable. The final focused and complete populations are green, manifests validate, and the final evidence hash matches the persisted summary.
- `compileall` passed for changed Python modules. Ruff still reports pre-existing diagnostics in touched modules and legacy tests; unrelated lint cleanup was not authorized or included in Gate B.
- No commit or push was performed.
