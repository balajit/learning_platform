# PDF Extraction Integrity — Code and Residual-Gap Plan Review

**Review date:** 2026-11-29  
**Repository:** `balajit/learning_platform`  
**Branch reviewed:** `feat/pdf-extraction-integrity-reconstruction`  
**Implementation commit reviewed:** `89b1c2b01d63cf699c58d44b83093c6bb881bf7a`  
**Branch head during review:** `49000192da8ceb20a6cb859795c0f3974adec2c4`  
**Plan reviewed:** `docs/plans/pdf-extraction-integrity-residual-gaps-implementation-plan-20261129.md`  
**Design reviewed:** `docs/chatgpt/designs/pdf-extraction-integrity-residual-gaps-29112026.md`

## 1. Executive decision

**Implementation commit: ACCEPT AS A BOUNDED REMEDIATION CHECKPOINT; DO NOT TREAT AS INDEPENDENT CLOSURE.**

**Residual-gap implementation plan: APPROVE DIRECTION, WITH THE AMENDMENTS IN THIS REVIEW.**

The implementation makes substantive progress. In particular:

- The strict OCR outcome model now declares the confidence metadata emitted by the detector.
- OCR region budget evaluation has moved into the detector before provider construction and page rendering.
- OCR outcomes and resource failures are persisted through the runner's nested page evidence.
- The completeness report now treats an unavailable native census as a failed finding rather than a successful empty census.
- Document-level capture is attempted during archive binding.
- Table candidate observations are shared through the main segment/detect/resolve path.
- Pytest-xdist is added, and the reported three-run result is stable within the reported test selection.
Recommends three explicitly named test tiers:
Test tier	Execution policy
Fast non-server	Default execution; excludes slow and server tests
All non-server	Explicit, on-demand qualification; includes slow tests
Server	Explicit execution when service dependencies are available

However, important production-path qualification remains outstanding. The plan correctly recognizes most of it. The largest additional concern is that the repository's default pytest configuration excludes both `slow` and `server` tests, while the qualification artifacts refer to `.venv/bin/pytest -q` as the full suite. The recorded 16-failure xdist result is also not accompanied by its exact node-ID set. The current evidence therefore does not yet establish a complete, reproducible suite comparison.

This review is based on GitHub source, commit-diff, design, plan, and evidence-artifact inspection. **I did not execute the test suite in this review environment.** Reported test results below remain repository-reported, not independently reproduced. GitHub combined status returned no status records for either reviewed commit; that does not establish whether CI ran elsewhere.

## 2. Findings requiring action

### CR-01 — Evidence/documentation requirement: test-tier naming and reproducibility
The owner has explicitly authorized slow tests to remain excluded from default execution and to be run on demand. This is an accepted execution policy, not a defect and not a request to broaden routine test selection.

The required tiers are: (1) fast non-server, selected by the default marker expression; (2) all non-server, explicitly selected on demand and including slow tests; and (3) server, explicitly selected when service dependencies are available. Reports must name the selected tier and state intentional exclusions. Focused commands must prove their target node IDs executed. Serial and xdist comparisons must use the same collection set and marker expression. The approved 38-failure baseline must be compared only against a matching population. Record separate evidence when the on-demand slow-inclusive tier or server tier is actually run.
**Files:** `pyproject.toml`; `docs/reviews/pdf-extraction-integrity-remediation-20261129.md`; `docs/reviews/pytest-xdist-validation-20261129.md`; `verification/fixtures/phase4/full_suite_p2_20261129_classification.md`

The pytest configuration retains:

```toml
addopts = ["-m", "not slow and not server", "--strict-markers"]
```

Consequently, the documented commands:

- `.venv/bin/pytest -q`
- `.venv/bin/pytest -n auto --dist loadscope -q`

do not select tests marked `slow` or `server`. The P2 classification artifact itself reports 12 deselected tests. Calling this command a “full-suite” run is therefore misleading unless “full suite” is explicitly defined as the default fast/non-server selection.

The xdist artifact reports 16 failures, 1,656 passes, and 12 skips, while the P2 classification artifact reports 21 failures, 1,684 passes, 15 skips, and 12 deselected. The difference may be explained by selection/configuration or a changed collection set, but the artifacts do not establish that. The 16 xdist failure node IDs are not recorded in the xdist report.

**Required correction:**

1. Name the current default selection accurately (for example, fast non-server tier).
2. Define separate commands for:
   - fast non-server tier;
   - all non-server tests, including slow tests;
   - server-marked tests with their required service dependencies.
3. Make the all-non-server command override the default marker expression explicitly. Preserve strict marker validation.
4. Capture `pytest --collect-only` counts and exact node IDs for each tier.
5. Compare the exact observed failure-node set with the immutable 38-node approved baseline. Persist the current set, baseline set/hash, intersection, and out-of-set difference as machine-readable evidence.
6. Do not call the xdist run a full-suite qualification until the selection is shown to include the same intended test population as the serial qualification.

**Closure:** serial and xdist executions select the same explicitly defined test population, and exact node-ID comparison is reproducible.

### CR-02 — High: module-level slow marking hides new OCR qualification tests from the default tier

**File:** `tests/unit/test_pipeline_document.py`

The implementation adds module-level:

```python
pytestmark = [pytest.mark.integration, pytest.mark.slow]
```

The new OCR admission and low-confidence outcome tests are in this module. They are therefore excluded by the default `not slow and not server` marker expression. The focused command documented in the remediation report names a test from this module but does not show a marker override. Under the checked-in configuration, that command can select zero tests from the named slow module while still reporting passes from the other requested modules.

The tests are useful, but their presence in the source file is not evidence that they ran in the reported focused qualification.

**Required correction:**

- Either move the fast, deterministic OCR contract/admission tests into a non-slow test module, or run them with an explicit marker override and record the selected node IDs.
- Every focused qualification command must record passed, failed, skipped, and deselected counts. A command that exits successfully after deselecting the target test must fail the qualification gate.
- Keep genuinely end-to-end or expensive OCR tests slow; do not remove the marker merely to inflate the fast-tier count.

**Closure:** the report proves the exact OCR test node IDs executed.

### CR-03 — High: current OCR tests do not yet prove the complete production seam

**Files:** `tests/unit/test_pipeline_document.py`; `src/learning_platform/pipeline/document/detect.py::_ocr_textless_pages`; `src/learning_platform/pipeline/document/runner.py::_process_unit_pages`

The implementation itself is improved:

- `OcrRegionOutcome` now declares `confidence_threshold`, `confidence_policy`, and `low_confidence_count`.
- The detector checks the eligible void-region count before constructing its default provider or calling `page.get_pixmap()`.
- The runner validates each outcome and stores it in `PageExtraction.evidence.ocr_regions`.

But the new tests stop short of proving the full contract:

1. `test_ocr_outcome_records_confidence_policy_for_low_score` uses a test double (`_ConfidenceOcr`) and validates the direct detector dictionary. It does not exercise runner validation and archive serialization.
2. `test_ocr_region_admission_refuses_before_provider_and_render` checks that the injected provider's `calls` count is zero, but it does not spy on `page.get_pixmap()`. It also supplies an already-constructed provider, so it does not prove that the default provider factory/constructor is not invoked.
3. The runner test's fake detector injects a resource failure itself when the limit is zero. That verifies runner persistence of the supplied failure, not the actual detector-to-runner admission decision.

**Required correction (already substantially anticipated by R1):**

- Exercise the real detector implementation through the runner's `one()` processing seam using a deterministic provider adapter/fixture.
- Assert strict model validation, nested page evidence persistence, archive serialization, and exact confidence metadata after round trip.
- Spy on both `page.get_pixmap()` and the default provider constructor/factory. For a refused region, assert zero calls to both and zero OCR calls.
- Cover zero budget, exact budget, and over-budget cases. Define the over-budget policy explicitly: current code refuses *all* eligible void regions when their count exceeds the configured maximum, rather than admitting up to the maximum. This may be a valid fail-closed policy, but it must be intentional, documented, and tested.
- Verify each refused region has an explicit unresolved outcome and that the page-level failure is persisted exactly once.

**Closure:** a single deterministic production-seam test proves the detector → typed outcome → runner → nested evidence → archive path, plus zero-work refusal.

### CR-04 — High: lockfile diff contains unrelated platform-marker changes

**File:** `uv.lock`

The lockfile change adds `pytest-xdist` and `execnet`, which is expected. It also changes dependency markers for a number of unrelated packages, including CUDA/NVIDIA packages, PyObjC, httpcore2, and secretstorage. Several platform-specific dependency markers are removed or broadened.

Those changes are not explained by the xdist feature and can alter dependency resolution/install behavior on platforms unrelated to the development environment. The lockfile should not be treated as a mechanical side effect without validating the impact.

**Required correction:**

- Explain why each unrelated marker change is required by the selected uv version/resolution.
- Confirm the lock was generated without an unintended upgrade or platform-normalization operation.
- Validate lock consistency and dependency selection on the supported platform matrix, especially macOS, Windows, and Linux.
- If unrelated marker churn is not required, regenerate/reconcile the lock so the xdist dependency change is isolated as much as possible.

**Closure:** a reviewer can distinguish the intended xdist dependency addition from required resolver changes, with lock validation evidence for supported platforms.

### CR-05 — High: extraction and certification statuses still have distinct but potentially contradictory meanings

**Files:** `src/learning_platform/pipeline/document/structure.py::_archive_binding`; `src/learning_platform/pipeline/document/structure.py::attach_book`; `src/learning_platform/pipeline/document/completeness.py::verify_completeness`; `src/learning_platform/models/document.py`

The current flow is better than the historical design described:

- `verify_completeness()` records a failed `native_census_availability` finding when the census is unavailable.
- `attach_book()` copies the report's `extraction_status` to the binding's top-level `extraction_status`.

But the model/report currently exposes extraction and projection statuses, not a distinct certification status. Also, `_archive_binding()` initially creates nested `ExtractionCompleteness.status` from page capture and layout verification, while `attach_book()` later replaces the binding's top-level `extraction_status` with the completeness report's extraction status. Those fields can legitimately differ only if their semantics are explicit; otherwise a persisted object can appear to say “complete” in one place and “partial” in another.

The current report maps failed/unavailable census into `PARTIAL`, which is safer than complete, but it does not encode the stronger statement “capture completed; completeness certification unavailable/not achieved.”

**Required correction (R2):**

- Define and document separate authoritative dimensions: capture status, projection status, and certification status.
- Add a distinct certification enum/status (or an equally explicit typed representation); do not overload `extraction_status`.
- Define the meaning of the existing nested `ExtractionCompleteness.status` and top-level `ExtractionBinding.extraction_status`. If one is a derived compatibility view, enforce that derivation in one place.
- Persist the census availability/status and the certification decision, not merely a finding count.
- Add tests for successful capture + unavailable census, partial capture + successful census, projection failure, and fully complete/certified capture.
- Add mutation tests across native census → archive → normalized layout → canonical nodes. Assert stable identities and explicit dispositions for one-to-many and many-to-one mappings; counts alone are insufficient.

**Closure:** no persisted binding/report combination can imply certified completeness when mandatory census evidence is unavailable, and status dimensions are unambiguous.

### CR-06 — High: document-capture fallback does not account for each omitted document facet

**File:** `src/learning_platform/pipeline/document/structure.py::_archive_binding`

The successful path calls `capture_document()` and merges the persisted page evidence. If document capture raises, the fallback creates a `DocumentExtraction` containing page evidence and a single `pages` coverage record. It does not enumerate the omitted document-level facets (metadata, table of contents, embedded files, named destinations, optional content, security, and every other facet declared by the capture model).

The log entry is useful operationally, but a log is not durable extraction evidence. A page-only archive can therefore lack explicit facet-level dispositions explaining why document-level information is absent.

**Required correction (R2):**

- Define one authoritative inventory of expected document facets, preferably alongside the document-capture contract rather than duplicating a list in the fallback.
- On capture failure, emit a typed document-capture failure and one coverage disposition per expected facet (failed or unavailable, as semantically appropriate).
- Preserve any facets captured before the exception if the API can expose partial results; otherwise mark the entire affected facet unavailable.
- Add a forced-failure test that serializes and reloads the archive and verifies every expected facet disposition.

**Closure:** the fallback is self-describing after persistence and archive reload; it does not rely on logs or inference from missing fields.

### CR-07 — Medium/High: table-discovery ownership and invocation budget remain under-specified at public seams

**Files:** `src/learning_platform/pipeline/document/runner.py::extract_page_layout`; `src/learning_platform/pipeline/document/extraction/capture.py`; `src/learning_platform/pipeline/document/tables.py::inspect_table_regions`; `src/learning_platform/pipeline/document/segment.py`; `src/learning_platform/pipeline/document/detect.py`

The standard runner and repair/dry-run entry points do not currently share exactly the same discovery lifecycle. In `extract_page_layout()`, `inspect_table_regions(page)` runs before `capture_page()`; capture's table-record path can perform its own table discovery. Segmentation then receives the precomputed regions/observations. The normal page worker has a different path: capture, segmentation, then detection with a cached provider. This supports the plan's F-07 concern.

The plan's “one immutable page-scoped observation owner” is directionally right, but should not become a broad mutable page cache or accidentally merge evidence from different strategies.

**Required correction (R3):**

- Specify the observation owner's identity: document/source identity, page number, page geometry, extraction/configuration fingerprint, and strategy identity.
- Keep strict-line, text-strategy, and alignment observations distinct. The cache key must include strategy/configuration; page number alone is insufficient.
- Pass the immutable observation explicitly to capture, segmentation, detection, resolution, repair, and emission. Do not make mutable PyMuPDF page attributes the only transport.
- Measure `Page.find_tables()` calls by strategy as well as `inspect_table_regions()` calls. The latter intentionally invokes multiple strategies, so “one call per page” is not a meaningful budget without strategy granularity.
- Test the standard worker, `extract_page_layout()`, repair path, and public helper entry points independently.
- Keep table acceptance/reconciliation semantics unchanged in this work package; the objective is evidence ownership and reuse, not detector behavior changes.

**Closure:** each supported public path has a documented per-strategy invocation budget, and cache identity prevents cross-page/configuration/strategy contamination.

### CR-08 — High: exact candidate lineage through canonical emission is still unproven

**Files:** `src/learning_platform/pipeline/document/tables.py`; `src/learning_platform/pipeline/document/segment.py`; `src/learning_platform/pipeline/document/table_topology.py`; `src/learning_platform/pipeline/document/emit.py`

The shared normalization/reconciliation path is a meaningful improvement. The remaining gap is evidentiary: unit tests for normalized observations and topology attachment do not prove that the correct production candidate is associated with the correct native/compatibility block and survives canonical emission unchanged.

**Required correction (R3):**

- Add a deterministic real-PDF fixture with a non-empty candidate boundary-evidence set and stable source references.
- Exercise capture → segment → detect → resolve → topology attach → emit → canonical validation.
- Assert exact candidate ID, bbox, evidence kinds, source methods, source references, and disposition at the final canonical output.
- Add a competing-candidate fixture; ambiguity must remain unresolved, with no legacy success fallback.
- Include a mutation test that changes/removes a source reference or candidate identity between stages and proves the final reconciliation fails closed.

**Closure:** end-to-end candidate lineage and ambiguity refusal are asserted from a production entry point.

### CR-09 — High: the 95% geometric threshold is not a semantic completeness guarantee

**File:** `src/learning_platform/pipeline/document/detect.py::_ocr_textless_pages`

The code currently classifies a figure as native-only when native line rectangles cover at least 95% of the figure area. The residual-gap plan correctly identifies that 95%–less-than-100% coverage can still be labeled native-only. A rectangle-union ratio is geometric evidence, not proof that every raster text region has a native text equivalent.

**Required correction (R4):**

- Remove the 0.95 promotion rule as a completeness decision.
- Use native-only only when the implementation has a qualified way to establish complete relevant-content coverage. Otherwise preserve an unresolved outcome.
- Keep the union-area ratio as diagnostic evidence, not as the semantic decision.
- Test 0%, just below full, exactly full, overlap/duplicate rectangles, and native text inside/outside the figure. Include degenerate/invalid geometry and ensure it cannot produce native-only.
- Verify unresolved outcomes survive archive binding and affect completeness/certification status.

**Closure:** no non-zero uncovered region is promoted to native-only based solely on area ratio.

### CR-10 — Medium: xdist qualification report needs reproducible run identity and exact result sets

**Files:** `docs/reviews/pytest-xdist-validation-20261129.md`; `verification/fixtures/phase4/`

The report gives three durations and aggregate counts, and states that the failure node-ID sets were identical. It does not include the exact 16 node IDs, a machine-readable result manifest, worker count/version, or per-run artifact identifiers. This makes the central claim difficult to independently verify. The 16-failure set also cannot be compared directly from the report to the 21-failure P2 classification.

**Required correction:**

- Persist a JSON manifest per run containing revision, Python/pytest/pytest-xdist versions, exact command, marker expression, worker count, distribution mode, collected node IDs, failed node IDs, skipped/deselected counts, duration, and exit code.
- Compare each run's exact failure set with the approved immutable baseline and with the other two xdist runs.
- Record whether the worker count was stable or auto-selected differently across runs.
- Preserve raw output or a content-addressed artifact reference.

**Closure:** three consecutive xdist runs are byte-for-byte comparable at the node-ID/result-manifest level, not only aggregate counts.

## 3. Review of the residual-gap plan

The R0–R5 decomposition is a sound implementation structure. The plan correctly avoids a pipeline rewrite, preserves strict validation and fail-closed outcomes, and keeps Docling, nested/cross-page tables, and assertion weakening out of scope.

The following amendments should be made before implementation authorization:

| Plan area | Review feedback |
|---|---|
| R0 — Baseline | Define fast, all-non-server, and server test populations explicitly. Run collection inventory and exact node-ID comparison at the current branch head. Do not treat the historical 21-failure report or the 16-failure xdist report as interchangeable. |
| R1 — OCR/resource boundaries | Add the runner/archive round-trip test and renderer/provider-constructor spies. Explicitly specify the all-or-nothing behavior when eligible OCR regions exceed the page-scoped limit. Include the test-marker selection in the evidence. |
| R2 — Certification/facets | Resolve the status semantics across `ExtractionBinding.extraction_status`, nested `ExtractionCompleteness.status`, and `CompletenessReport`. Make certification an explicit persisted dimension. Use a single facet inventory for success and failure paths. |
| R3 — Table ownership | Define observation identity and per-strategy cache keys. Add public-entry-point invocation budgets and final canonical lineage assertions. Keep acceptance policy unchanged. |
| R4 — Partial coverage | Retain geometric ratio only as diagnostic evidence. Include invalid/degenerate geometry and archive/completeness propagation tests. |
| R5 — Qualification | Add serial/xdist collection equivalence, exact node-ID manifests, lockfile/platform validation, and a precise statement of which test tiers ran. Record GitHub status results as “no status records returned” for the reviewed commits, not as CI pass/fail. |

Additional plan corrections:

1. Add an explicit dependency edge from R0 to R4 in the dependency diagram so every implementation package visibly depends on the baseline gate.
2. Make R5 require both serial and xdist execution of the same selected population; otherwise parallel stability is not a comparable qualification.
3. Include the pytest configuration and lockfile as reviewed artifacts in R0/R5, not merely as environment metadata.
4. Ensure the recommendation ledger is updated only after the corresponding package's closure gate has evidence. A package being implemented is not the same as being independently qualified.

## 4. Positive findings

- Strict `OcrRegionOutcome` validation is retained; the producer fields are now represented in the typed schema.
- OCR admission is in the detector before default provider construction and page rendering. The remaining concern is test proof and explicit over-budget semantics, not the current ordering.
- Nested OCR persistence is correctly represented in the runner's `PageExtraction.evidence`.
- Native census unavailability is no longer treated as an empty successful census.
- The archive-binding integration attempts document-level capture and preserves page evidence in the same aggregate.
- Table observation normalization and shared reconciliation provide a stronger foundation than the historical independent paths.
- The xdist report explicitly preserves the approved residual-failure policy and does not claim the suite is green.
- The plan preserves unsupported nested/cross-page table behavior and does not authorize assertion weakening or fixture masking.

## 5. Recommended execution order

1. Amend the plan with CR-01 through CR-10 and the R0/R5 additions.
2. Run R0 from the branch head at execution time (the reviewed owner input is `9348a63`), recording the exact SHA, collection inventories, and matching-population baseline comparisons.
3. Preserve the owner-approved test policy: fast non-server remains the default; the slow-inclusive all-non-server and server tiers are invoked explicitly on demand. Resolve collection/lockfile evidence issues before treating subsequent test counts as comparable.
4. Execute R1–R4 as separate, reviewable work packages with focused tests and evidence.
5. Execute R5 only after all work-package gates pass; produce the serial/xdist reproducibility manifests and final dispositions.
6. Keep the implementation checkpoint and residual-gap closure as distinct ledger states until independent evidence exists.

## 6. Final disposition

The code changes are directionally sound and improve the extraction integrity boundary. They are not a basis for declaring the residual design closed. The new plan is appropriately conservative and is the right vehicle for the remaining work, provided the test-selection, status-contract, production-path, and evidence amendments above are incorporated.

**Final recommendation:** approve the residual-gap plan after amendments; authorize R0 only. Do not authorize R1–R4 implementation until R0's exact test population and immutable failure comparison are reproducible.
