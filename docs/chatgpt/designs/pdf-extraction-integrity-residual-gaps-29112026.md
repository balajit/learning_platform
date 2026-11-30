# PDF Extraction Integrity — Residual Gap Design

**Date:** 2026-11-29  
**Target branch:** `feat/pdf-extraction-integrity-reconstruction`  
**Reviewed implementation:** `92aae31` — `fix: remediate extraction integrity review findings`  
**Baseline reviewed:** `183afd456ca88704d89b1cd8eff1db522b5620bb`  
**Status:** Follow-up design; implementation gaps remain.

---

## 1. Executive conclusion

The remediation commit makes meaningful progress. In particular, OCR outcomes are now written to nested page evidence, document-level capture is invoked during archive binding, native-census unavailability is represented in the completeness report, and table candidate evidence is routed through the shared topology reconciliation path.

However, the implementation is **not yet ready for independent closure of all review findings**.

This review found one direct correctness defect and several residual qualification gaps:

1. **F-01 remains open:** real OCR outcomes contain fields that strict `OcrRegionOutcome` validation does not declare. The runner validates those outcomes, so a low-confidence OCR result can fail the production page path.
2. **F-04 remains materially open:** `max_ocr_regions` is checked after OCR rendering/provider execution, not before it. Other extraction limits are also still checked after full collection materialization. The remediation report's statement that OCR admission is pre-provider is not supported by the current call path.
3. **F-03 is only partially closed:** unavailable native census now produces a failed finding, but the top-level extraction-binding completeness status is still computed separately from the completeness report. The failure state must be propagated consistently. The wider source-to-archive-to-normalized-to-canonical identity reconciliation still needs adversarial transition tests.
4. **F-05 has a failure-accounting gap:** if the document-level `capture_document()` call fails, archive binding falls back to a page-only `DocumentExtraction` without explicit failed/unavailable coverage for the omitted document facets.
5. **F-07 is partially closed:** cached table regions are reused in the main detect/resolve path, but capture/segment discovery and other geometry discovery calls still need invocation-count evidence before the pipeline can claim one discovery per page/configuration.
6. **F-08 is bounded but not fully resolved:** partial coverage below the configured threshold is marked unresolved, but the threshold permits a region with less than complete native coverage to be classified as native-only. The policy needs an explicit conservative boundary and tests.
7. **Qualification evidence is insufficient to establish no regression:** the remediation report records 21 failures but does not include the 21 exact test node IDs or a machine-checkable comparison against the approved immutable failure set. The repository status API returned no status records for the reviewed commit; this is not evidence that CI did or did not run.

F-02 is materially addressed by the nested immutable update. F-06 has a stronger shared reconciliation path and retained candidate evidence, but it still needs an end-to-end test proving that the exact detector candidate identity, geometry, boundary evidence, and source methods reach the topology attached to emitted canonical content.

## 2. Evidence examined

Reviewed at commit `92aae31`:

- `docs/chatgpt/reviews/pdf-extraction-integrity-remediation-29112026.md`
- `docs/reviews/pdf-extraction-integrity-remediation-20261129.md`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/pipeline/document/completeness.py`
- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/pagewise/worker.py`
- `tests/unit/test_completeness.py`
- `tests/unit/test_pipeline_document.py`
- `tests/unit/test_table_regions.py`
- `tests/unit/test_table_topology.py`

This is source inspection of the pinned GitHub revision. Tests were not executed in this review environment. Test counts in the remediation report are treated as repository-reported results, not independently reproduced results.

## 3. Finding disposition

| Finding | Review disposition | Required next action |
|---|---|---|
| F-01 OCR schema | **Open — correctness defect** | Align strict model with all real provider outcome fields; test real low-confidence outcome through runner serialization |
| F-02 OCR persistence | Addressed in reviewed path | Retain archive round-trip regression test |
| F-03 completeness | **Partial** | Propagate failed census into top-level certification status; prove all layer transitions by identity/lineage mutation tests |
| F-04 resource admission | **Open — material** | Move OCR admission before rendering/provider; distinguish pre-allocation limits from post-materialization detection |
| F-05 document capture | **Partial** | Record explicit failed/unavailable document-facet coverage when capture cannot be completed |
| F-06 table evidence | Improved; qualification gap | Add production-path candidate-to-canonical evidence continuity test |
| F-07 table reuse | **Partial** | Instrument all discovery boundaries and prove the intended invocation budget |
| F-08 partial OCR | Bounded, not complete | Define conservative coverage semantics and test near-complete-but-not-complete native coverage |

---

## 4. Detailed residual findings

### 4.1 F-01 — strict OCR schema still rejects provider-produced fields

**Severity:** Critical  
**Files:**

- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/runner.py`
- `tests/unit/test_pipeline_document.py`

The OCR producer in `_ocr_textless_pages()` adds these keys to a completed outcome:

- `confidence_threshold`
- `confidence_policy`
- `low_confidence_count`

The strict `OcrRegionOutcome` model does not declare these fields. Its base `EvidenceModel` uses `extra="forbid"`. The production runner calls `OcrRegionOutcome.model_validate(item)` for every detector outcome.

The added test `test_ocr_outcome_records_confidence_policy_for_low_score` asserts those keys on the raw detector dictionary only. It does not validate the dictionary against `OcrRegionOutcome`. The production runner test substitutes a fake detector outcome that omits the additional fields. Thus neither test covers the actual failing producer-to-model boundary.

**Required correction:** retain strict validation and add typed fields for the producer's intended audit data, or normalize the producer to a deliberately reduced schema. The confidence threshold and policy are useful evidence and should normally be represented in the typed contract. Add an integration test that produces a low-confidence result using the real detector path and then executes the runner's model validation and archive serialization.

### 4.2 F-04 — OCR limit is post-provider, not admission control

**Severity:** Critical  
**Files:**

- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/pipeline/document/extraction/limits.py`

The current production sequence is:

1. `detect_page()` executes.
2. `_ocr_textless_pages()` identifies void image regions.
3. It creates/uses the OCR provider.
4. It renders each figure with `page.get_pixmap()`.
5. It calls the OCR provider.
6. The runner validates and stores outcomes.
7. Only then does the runner compare the number of outcomes with `max_ocr_regions`.

The limit therefore records an over-budget condition after the expensive work has already occurred. The test for the limit confirms that the OCR outcome remains present for the over-limit case; it does not assert that rendering/provider invocation was prevented.

**Required correction:** pass the configured extraction limits into the detector/OCR stage. Determine the eligible OCR regions before provider construction, rendering, or invocation. If the page-scoped eligible region count exceeds the configured budget, record a resource refusal for the affected regions and make zero renderer/provider calls for refused work. Define whether the budget is per page or document-wide. The current page runner naturally supports a per-page limit; do not imply document-wide enforcement unless an aggregate budget is implemented.

Other limits remain post-materialization in `capture_page()`: text character counts are computed from captured spans/characters, image bytes are counted after payloads have been retained/base64 encoded, drawing counts are computed after drawing models exist, and table-cell counts are computed after table models exist. These checks are useful detection/reporting but are not pre-allocation admission controls. Each must be classified accurately and improved where the provider API permits.

### 4.3 F-03 — native census failure must affect the authoritative status

**Severity:** Critical  
**Files:**

- `src/learning_platform/pipeline/document/completeness.py`
- `src/learning_platform/pipeline/document/structure.py`

The new `native_census_status` input and `native_census_availability` finding correctly prevent an unavailable census from being mistaken for a successful zero census inside `verify_completeness()`.

However, `_archive_binding()` independently constructs `ExtractionCompleteness.status` from captured-page count and layout verification failures. Later, `attach_book()` stores the completeness report but does not clearly propagate its failed/not-certified state back to the top-level extraction-binding status.

**Required correction:** define separate, explicit statuses for (a) extraction/capture completion, (b) projection validity, and (c) completeness certification. Do not overload one status. If the product contract has a top-level certification status, derive it from the report and ensure it cannot remain `complete` when a mandatory census is unavailable. Preserve a distinct status for “all pages captured, completeness not certified.”

Additionally, test deletion/mutation at each transition: native census to archive, archive to normalized layout, normalized layout to canonical nodes. Count equality is not sufficient where mappings are one-to-many or many-to-one; compare stable identities and explicit dispositions.

### 4.4 F-05 — failed document capture is not fully represented

**Severity:** High  
**File:** `src/learning_platform/pipeline/document/structure.py`

The archive binding now calls `capture_document()` and merges persisted page evidence into its result. This is the right integration direction.

But if the call raises, the exception is logged and `document_capture` remains `None`. The fallback constructs a `DocumentExtraction` with page evidence and a page coverage entry only. The archive does not explicitly state that metadata, table of contents, embedded files, named destinations, optional content, and security facets were not captured because document capture failed.

**Required correction:** retain an explicit document-capture failure outcome. Every expected document-level facet must be marked observed, absent, unsupported, failed, or unavailable. Do not let a page-only fallback look like a document-level capture with no missing-facet evidence.

### 4.5 F-06 — prove detector evidence reaches emitted canonical topology

**Severity:** High qualification gap  
**Files:**

- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/document/emit.py`
- `tests/unit/test_table_topology.py`

The implementation now normalizes candidate observations and invokes shared reconciliation. The attached topology receives a candidate ID, candidate bounding box, and evidence when a matching candidate is found.

The remaining qualification question is whether the production path associates the correct candidate with the actual native/compatibility table block and preserves its exact evidence through canonical emission. Unit tests for candidate normalization and topology construction do not alone prove that end-to-end lineage.

**Required correction:** add one real PDF fixture that creates a candidate with non-empty boundary evidence and a stable source reference, then run capture → segment → detect → resolve → topology attach → emit → canonical validation. Assert exact candidate ID, bbox, evidence kinds, source methods, source references, and dispositions in the emitted topology. Include a competing-candidate case and assert ambiguity is unresolved.

### 4.6 F-07 — table-discovery reuse needs invocation-level proof

**Severity:** High  
**Files:**

- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/tables.py`

`CachedTableProvider` prevents the detector/resolve consumer from rediscovering the same cached regions in the relevant path. However, `capture_page()` performs table inspection, and segmentation may perform or consume its own discovery depending on the entry path. The repair path and standard runner must be instrumented independently. Other geometric frame discovery is a distinct operation and must not be counted as a table-finder call unless it actually invokes the table finder.

**Required correction:** define the page-scoped observation owner and pass its immutable result to every consumer. Add a spy around `Page.find_tables()` and the higher-level `inspect_table_regions()` wrapper. Assert exact invocation counts for standard runner, repair path, and any public helper entry points. Preserve both strict-line and text-strategy evidence; caching must not collapse distinct strategies.

### 4.7 F-08 — partial native coverage threshold must not imply complete coverage

**Severity:** Medium  
**File:** `src/learning_platform/pipeline/document/detect.py`

The current logic records partial coverage as unresolved when the union of native line rectangles covers less than 95% of the figure area. At or above 95%, it records native-only coverage. This means a region with 95–less-than-100% measured coverage can be called native-only despite a non-zero uncovered area.

The rectangle-union metric is a geometric proxy, not semantic proof that all raster text has a native text equivalent.

**Required correction:** do not promote a partially covered region to native-only solely because it crosses a 95% area threshold. Use a conservative policy: native-only only when the coverage method can establish complete relevant-content coverage; otherwise unresolved or route uncovered subregions through a separately qualified OCR path. Document the limitations of geometric area coverage.

---

## 5. Qualification report corrections

Update `docs/reviews/pdf-extraction-integrity-remediation-20261129.md` after the code changes.

The report must:

1. Reopen F-01 as unresolved until strict validation succeeds for actual low-confidence provider output.
2. Correct the F-04 statement that OCR admission is pre-provider; current code checks the outcome count after detector/OCR execution.
3. Separate post-materialization limit detection from pre-allocation admission.
4. State the exact scope of `max_pages` and `max_ocr_regions` (per document, per unit, or per page).
5. Record the top-level extraction/certification status when native census is unavailable.
6. Include all 21 failing test node IDs from the full-suite run.
7. Include a machine-readable comparison of those failures against the approved immutable 38-failure baseline, including exact baseline revision and classification.
8. Include actual CI check/run identifiers if available. If none are available, state that no status records were returned; do not infer CI outcome.
9. Distinguish repository-reported test results from independently reproduced results.

The reported result `21 failed, 1714 passed, 15 skipped, 12 deselected` must not be represented as a clean full-suite pass. It is acceptable only under the documented exception policy and with a reproducible proof that all failures are in the approved set.

## 6. Exit criteria for this follow-up

Do not close this design until:

- F-01 actual provider outcome validates and round-trips through the archive.
- F-04 OCR provider/render calls are proven absent for refused regions.
- All resource limits are classified by actual enforcement boundary.
- F-03 authoritative statuses cannot claim completeness when mandatory census is unavailable.
- F-05 document capture failure is represented explicitly.
- F-06 exact detector candidate evidence is proven through canonical emission.
- F-07 invocation counts are measured for every supported runner path.
- F-08 partial native coverage cannot silently become native-only.
- The full test failure set is reconciled exactly with the immutable approved baseline.
- A pinned candidate commit and reproducibility manifest are available.

**Overall disposition:** remediation is materially improved, but independent closure is withheld. The next code changes should be narrow and evidence-driven; no pipeline rewrite is indicated.
