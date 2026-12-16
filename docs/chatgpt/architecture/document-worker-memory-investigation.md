# Document-worker memory investigation and optimization analysis

**Date:** 2026-12-16  
**Status:** Diagnostic findings established on GitHub-hosted Linux; macOS ARM64 validation was still pending at the time of this report.  
**Target code branch:** `feat/dev_canonical_model_impl_p4`  
**Baseline commit:** `194cdfe3af40118a8a60012986ad87f126516d30`  
**Diagnostic branch:** `investigate/document-worker-memory-poc` (intentionally separate; not modified by this report)  
**Scope:** Document-worker memory allocation during PyMuPDF V1 capture. This report records findings and a recommended design; it does not implement a production change.

## 1. Executive summary

The dominant measured memory increase is associated with document-level list-layout extraction through PyMuPDF's `Document.to_chunks(use_ocr=False)` path. The current capture profile declares `layout_lists` as an optional facet, but the document session still attempts every declared optional facet. In other words, *optional* currently means that a failure does not invalidate the overall capture; it does not mean that the work is skipped unless requested.

The layout operation activates the PyMuPDF layout / ONNX Runtime stack, adds native memory and worker threads, even when the resulting document contains no lists. A separate diagnostic scenario with a real list-containing PDF showed that skipping this facet avoids the expensive path while preserving an explicit `not_checked` outcome.

The evidence supports an explicit, versioned facet-execution policy as the smallest safe production optimization. It does **not** support simply raising the worker RSS limit, relying on garbage collection, or globally disabling PyMuPDF layout.

**No production code, production memory limits, or existing CI workflow were changed as part of this investigation.**

## 2. Current-state assessment

### 2.1 Relevant implementation

The following facts were verified against the target branch at baseline commit `194cdfe3af40118a8a60012986ad87f126516d30`.

- `src/learning_platform/pipeline/v1/capture/pymupdf/profile.py` creates capture profile `pymupdf-native`, profile version `6`.
- That profile lists `Document.to_chunks(use_ocr=False) -> Chunk.metadata.lists/types` in its declared API calls.
- `layout_lists` is in `optional_facets`, alongside metadata, navigation and other provider observations.
- `src/learning_platform/pipeline/v1/capture/pymupdf/document_session.py` calls `_capture_layout_lists(self.document)` whenever `layout_lists` appears in either `required_facets` or `optional_facets`.
- `_capture_layout_lists` calls `document.to_chunks(use_ocr=False)`, then `to_dicts(include_tagged=False)`, and maps the provider metadata to list records and a `CapturedFacetOutcome`.
- The capture contract already supports the `not_checked` facet status.

Relevant source links:
- [Capture profile](https://github.com/balajit/learning_platform/blob/feat/dev_canonical_model_impl_p4/src/learning_platform/pipeline/v1/capture/pymupdf/profile.py)
- [Document session and layout extraction](https://github.com/balajit/learning_platform/blob/feat/dev_canonical_model_impl_p4/src/learning_platform/pipeline/v1/capture/pymupdf/document_session.py)
- [Capture contracts and facet statuses](https://github.com/balajit/learning_platform/blob/feat/dev_canonical_model_impl_p4/src/learning_platform/pipeline/v1/capture/contracts.py)

### 2.2 Architectural strengths

- Document-level provider facts are captured once, not redundantly for every page.
- Provider-derived chunk IDs are explicitly treated as positional trace context, not stable source identity.
- Facet outcomes distinguish observed, checked-absent, partial, failed, unsupported and not-checked states.
- The native provider is isolated in a disposable document worker, which gives the system a process boundary for containing native allocations.
- The profile is serializable and its configuration participates in capture identity.

### 2.3 Weakness

The facet contract combines two separate concerns:

1. **Outcome criticality:** whether failure to capture a facet should fail the document capture.
2. **Execution policy:** whether the system should spend resources attempting that facet for this capture.

The current `required_facets` / `optional_facets` distinction expresses the first concern, but the session uses membership in either collection as an instruction to execute. This means an optional but expensive facet is still eagerly attempted.

Consequences:
- A small PDF can incur a large worker memory increase unrelated to its page count or content size.
- A document with no lists can pay the full layout-analysis initialization cost before being marked `checked_absent`.
- Worker RSS headroom is consumed by optional evidence, increasing the chance that later work encounters the configured memory guard.
- Operators cannot currently select a lower-memory capture mode while retaining an accurate record that layout evidence was not collected.

## 3. Measurements and experimental method

### 3.1 Method

The diagnostic-only test is:

`tests/unit/pipeline/v1/test_document_worker_memory_poc.py::test_document_worker_memory_and_thread_profile`

It runs each scenario in a fresh spawned worker to avoid cross-scenario contamination from native allocations and loaded module caches. It records RSS, USS (where supported), process thread count, relevant loaded modules, and selected stage checkpoints. A later iteration also enabled Python `tracemalloc` to compare traced Python heap growth with process memory growth.

The synthetic PDF is two pages and includes numbered and bulleted content. The enabled scenario was verified to identify one layout list. The test uses a larger diagnostic document-worker RSS budget (2 GB) so that it can observe the allocation rather than terminate at the production 512 MB guard. This is an experiment setting only; it is not a proposed production limit.

The three scenarios are:
1. **Layout enabled:** current production behavior.
2. **Layout disabled:** calls the documented global `pymupdf.use_layout(False)` switch before capture.
3. **Facet skipped:** intercepts only the diagnostic worker's layout-facet call and returns `not_checked` without invoking the model path.

The third scenario is the relevant design experiment. The second is a diagnostic comparison only; it is not a viable production substitute because disabling layout globally caused the facet to return `capture_failed`, not a clean, policy-driven skip.

### 3.2 Initial stage attribution (Linux)

The first successful Linux run used a small two-page PDF and recorded these checkpoints:

| Checkpoint | RSS | USS | Threads |
|---|---:|---:|---:|
| Worker entry (F) | 70.0 MB | 38.3 MB | 1 |
| After capture-stack imports | 166.5 MB | 118.9 MB | 1 |
| After opening the PDF | 170.0 MB | 119.0 MB | 1 |
| After document facts (G) | 332.8 MB | 279.4 MB | 7 |

F-to-G delta:
- RSS: **+262.8 MB** (262,758,400 bytes)
- USS: **+241.1 MB** (241,074,176 bytes)
- Threads: **+6** (from 1 to 7)

The capture-stack imports contributed about 96.5 MB RSS. Opening the PDF contributed about 3.5 MB RSS. The document-facts phase contributed about 162.8 MB RSS. The layout/ONNX-related modules were absent before document-facts extraction and present afterward.

This first run established that PDF open itself was not the dominant cost. It narrowed the expensive work to document-facts extraction, but by itself did not isolate the layout call.

### 3.3 Layout scenario comparison (Linux)

A subsequent instrumented run compared the three fresh-worker scenarios using the list-containing PDF. The measured end-of-capture RSS values were:

| Scenario | End RSS | End USS | Thread behavior | Semantic result |
|---|---:|---:|---|---|
| Layout enabled | 311.2 MB | 260.7 MB | 7 threads | One list observed |
| Layout disabled | 174.4 MB | 126.1 MB | Lower than enabled | Layout capture failed |
| Layout facet skipped | 158.9 MB | 110.1 MB | 1 thread | `not_checked`; no model call |

Comparing enabled with skipped:
- End RSS decreased by approximately **152 MB**.
- End USS decreased by approximately **151 MB**.
- The worker remained at one thread rather than growing to seven.
- The skipped scenario made zero layout-model invocations.
- The enabled scenario made one layout-model invocation and observed one list.

The diagnostic result demonstrates that the reduction is not an artifact of using a document without lists. It is a deliberate omission of the optional list-analysis facet, recorded as not checked.

### 3.4 Python heap versus native allocation

A later Linux run used `tracemalloc` at a low stack depth and measured the layout-call boundary. The layout call's private-memory increase was approximately **194 MB USS**, while the additional currently traced Python heap was approximately **10 MB**. The process thread count increased by 12 in that traced run.

Interpretation:
- Most of the measured private-memory growth was not represented by Python's traced allocations.
- This is consistent with native runtime/model allocations, including ONNX Runtime and the layout inference stack.
- Tracemalloc changes runtime overhead and is not the preferred baseline for absolute RSS. Its purpose here was allocation-category attribution.
- Thread-count changes are observed facts; they do not, by themselves, prove which native library owns each thread.

### 3.5 Platform validation status

The Linux PoC runs completed successfully and uploaded their JSON artifacts. A macOS ARM64 matrix run was added because the original worker-limit failure was observed on macOS arm64. At the time this report was written, the macOS runner had not completed a verifiable measurement. Therefore, the Linux reduction must not be presented as an already-confirmed macOS result.

The diagnostic branch and its CI workflow remain separate from the target implementation branch.

## 4. Root cause and consequences

### Root cause

The current profile declares `layout_lists` optional, but `capture_document_facts` interprets both required and optional facet declarations as execute-now. The call reaches `Document.to_chunks(use_ocr=False)`, which initializes and uses the layout analysis path. The observed module set includes PyMuPDF layout components, `pymupdf4llm`, NumPy and ONNX Runtime after the operation; process memory and thread count increase at the same boundary.

### What is established versus inferred

**Established by source and measurements**
- The current profile declares `layout_lists` optional.
- The document session attempts it when declared required or optional.
- The expensive `to_chunks` call occurs in the layout capture function.
- The worker's memory and thread count rise substantially during this work.
- Skipping the facet avoids the model invocation and materially reduces measured Linux worker memory.
- The skip can be represented as `not_checked` using the existing facet status vocabulary.

**Strongly indicated, but not directly proven at allocator level**
- The bulk non-Python memory is attributable to native layout/ONNX model/runtime allocation.
- ONNX Runtime is a major contributor to the thread growth.
- Exact ownership and breakdown among model weights, execution arenas, allocators and native thread pools have not been isolated independently.

This distinction matters: module presence and temporal correlation support the inference, but do not identify every native allocation's owner.

### Consequences

- Eager optional layout analysis is a high fixed-cost operation for every captured document, including documents with no lists.
- The cost is disproportionate to a two-page PDF and therefore creates a worker baseline/headroom problem rather than a simple input-size problem.
- Raising the production worker limit would hide the pressure rather than remove the unnecessary allocation.
- Garbage collection is unlikely to reclaim native model/runtime memory while the relevant native runtime remains initialized in the worker.

## 5. Proposed target design

Introduce an explicit **facet execution policy** distinct from facet failure criticality.

For example, conceptually:

- `required_facets`: facets whose failure makes the capture unacceptable.
- `optional_facets`: facets whose failure is tolerated if attempted.
- `skipped_facets` or an equivalent explicit execution-policy field: facets intentionally not attempted for this capture.

The exact field name should follow repository naming conventions after checking all profile consumers and serialized contracts. Avoid silently redefining the meaning of the existing required/optional fields.

For a memory-constrained profile that skips list layout:
- Keep the `layout_lists` facet in the declared evidence contract.
- Do not call `_capture_layout_lists`.
- Emit `CapturedFacetOutcome(facet="layout_lists", status="not_checked", detail="skipped_by_memory_policy")`.
- Do not emit an empty list and do not use `checked_absent`, because neither means “not evaluated”.
- Keep current behavior as the default for existing profiles until callers explicitly opt into the lower-memory policy.

The policy must be included in the serialized capture profile and capture-identity configuration. Two captures with different facet-execution policies must not accidentally share an identity or cache entry as if they collected equivalent evidence.

## 6. Minimal implementation approach

1. Inspect every producer and consumer of `CaptureProfile.required_facets` and `optional_facets`, including profile serialization, capture identity, archives, validators, and downstream mapping.
2. Add an explicit opt-in execution policy for optional facets. Preserve the current execute-all-declared-optional behavior as the compatibility default.
3. In `capture_document_facts`, decide whether to execute or skip `layout_lists` from that policy. Keep required-facet semantics unchanged.
4. When skipped, append one explicit `not_checked` outcome and record a stable detail/reason code.
5. Ensure the selected policy is represented in capture identity and archived evidence.
6. Expose the lower-memory profile only to the intended caller or deployment mode initially. Do not silently change the default profile for all ingestion.
7. Keep the worker RSS guard unchanged while validating the optimization under the same production limit.

Do not add a second capture engine or introduce a separate microservice for this optimization.

## 7. Alternatives and trade-offs

| Option | Benefit | Drawback | Recommendation |
|---|---|---|---|
| Explicit policy to skip optional list layout | Removes the measured expensive operation; preserves honest evidence semantics | List-layout evidence is absent for that capture | **Preferred first optimization** |
| Keep current behavior and raise worker RSS limit | Lowest code change | Preserves avoidable allocation; weakens resource protection and may mask other leaks | Reject as the optimization |
| Call `pymupdf.use_layout(False)` globally | Reduces layout work in the diagnostic | Global switch changes provider behavior and produced `capture_failed`, not a policy skip | Do not use as production policy |
| Garbage collection / object-lifetime tuning | May help Python object retention in other paths | Traced Python heap is a small share of the layout-boundary USS increase | Not a primary fix |
| Replace PyMuPDF layout inference with a custom list detector | Could reduce fixed native model footprint | New algorithm, quality validation, maintenance and evidence-equivalence burden | Consider only if list evidence remains mandatory under a strict memory budget |
| Isolate layout inference in a separate process | Better containment and independent lifecycle | IPC, latency, complexity; peak memory still exists during inference | Consider if selective capture and process recycling are insufficient |

## 8. Migration and backward compatibility

- Existing profiles must retain their current execution behavior unless explicitly configured otherwise.
- If the execution policy changes captured evidence, it must participate in profile identity and therefore capture identity.
- Do not reinterpret existing archived `checked_absent` outcomes as skipped or vice versa.
- New skipped outcomes should round-trip through the archive and validator paths as `not_checked`.
- Consumers must treat `not_checked` as unknown/unobserved, not as evidence that the document lacks lists.
- If downstream canonical mapping requires layout-list evidence, that requirement must be explicit and should reject or route a skip-policy capture rather than silently constructing an incomplete canonical representation.
- Any profile-version change should follow the repository's existing versioning and compatibility rules. Do not bump the profile version solely as a cosmetic change; first verify the identity and archive migration implications.

## 9. Testing and validation strategy

### Contract and unit tests
- Profile validation rejects conflicting or unknown facet execution policies.
- Existing default profile still attempts `layout_lists`.
- Explicit skip policy does not invoke `_capture_layout_lists`.
- Skip produces exactly one `layout_lists/not_checked` outcome with a stable reason.
- A successful layout-enabled capture still detects the real list-containing fixture.
- A layout-enabled capture with no lists remains `checked_absent`, not `not_checked`.
- Required facets cannot be silently skipped.
- Profile serialization and capture identity differ when the execution policy differs.

### Archive and pipeline tests
- Archive round-trip preserves `not_checked` and its detail.
- Validators accept the new outcome and reject malformed combinations.
- Source-observation references remain valid and no fabricated list/source nodes are created.
- Downstream mappers explicitly handle missing list-layout evidence.
- Existing capture behavior remains unchanged for legacy profiles.

### Resource and integration tests
- Run the three-scenario PoC on Linux and macOS ARM64.
- Measure RSS, USS and threads in fresh spawned workers under the production worker limit.
- Repeat measurements enough times to detect unstable startup/runtime variance.
- Verify the skipped profile completes a representative corpus and does not regress capture correctness for required evidence.
- Keep resource thresholds out of unit tests unless the runner environment is sufficiently stable; use a dedicated diagnostic workflow/artifact for comparative measurements.

## 10. Operational and security considerations

- Keep per-document worker isolation and existing RSS/time limits. The policy is not a replacement for resource guards.
- Record the effective facet policy and facet outcome in diagnostics so operators can distinguish “no lists found” from “list analysis skipped”.
- Avoid logging source document contents or sensitive extracted text in memory diagnostics.
- Monitor worker RSS/USS, worker termination reason, document size/page count and selected capture profile. This allows future memory regressions to be correlated with workload and policy.
- A skip policy should be explicit and reviewable; it must not be silently enabled by a broad exception handler or memory-pressure fallback that leaves no audit trail.

## 11. Risks and open questions

1. **Product requirement:** Is list-layout evidence mandatory for every document, or can it be omitted for selected capture tiers?
2. **Downstream behavior:** Which canonicalization, learning-unit, or source-observation consumers assume list metadata was attempted?
3. **Policy ownership:** Should the caller choose a capture tier, or should the worker choose based on a deterministic memory policy? Prefer caller/profile selection so capture identity remains reproducible.
4. **Identity compatibility:** Confirm every capture identity and archive version consumer includes the new policy field.
5. **Platform variance:** macOS ARM64 measurements are still required before extrapolating the Linux memory reduction to the original failing environment.
6. **Native attribution:** Exact ONNX Runtime allocator and thread-pool attribution remains an optional deeper investigation if it changes the implementation choice.
7. **Evidence quality:** If list structure materially affects canonical learning content, skipping it may be acceptable only for a low-memory or fallback tier, not the default quality tier.

## 12. Prioritized recommendations

1. **P0 — Preserve evidence semantics.** Never map a skipped facet to `checked_absent`; use `not_checked` with an explicit reason.
2. **P0 — Add an explicit, versioned optional-facet execution policy.** Preserve existing behavior as the default and include the policy in capture identity.
3. **P1 — Validate downstream consumers and archive compatibility.** Confirm that lower-memory captures cannot be mistaken for complete list evidence.
4. **P1 — Complete macOS ARM64 measurements.** Compare the same three scenarios on the platform where the original RSS guard failure occurred.
5. **P1 — Keep resource guards.** Do not increase the 512 MB worker limit merely to accommodate optional eager model initialization.
6. **P2 — Consider deeper native attribution only if needed.** It is not required to justify the first optimization because the skip experiment already demonstrates a substantial reduction at the expensive call boundary.

## 13. Diagnostic artifacts and provenance

- Diagnostic branch: [`investigate/document-worker-memory-poc`](https://github.com/balajit/learning_platform/tree/investigate/document-worker-memory-poc)
- Initial successful Linux measurement: [GitHub Actions run 49806998007](https://github.com/balajit/learning_platform/actions/runs/49806998007)
- Instrumented layout-boundary run: [GitHub Actions run 49807974227](https://github.com/balajit/learning_platform/actions/runs/49807974227)
- Three-scenario Linux run: [GitHub Actions run 49809252678](https://github.com/balajit/learning_platform/actions/runs/49809252678)
- Tracemalloc attribution run: [GitHub Actions run 49810129045](https://github.com/balajit/learning_platform/actions/runs/49810129045)
- Diagnostic test: [`test_document_worker_memory_poc.py`](https://github.com/balajit/learning_platform/blob/investigate/document-worker-memory-poc/tests/unit/pipeline/v1/test_document_worker_memory_poc.py)
- Diagnostic workflow: [`document-worker-memory-poc.yml`](https://github.com/balajit/learning_platform/blob/investigate/document-worker-memory-poc/.github/workflows/document-worker-memory-poc.yml)

This report is an analysis artifact, not a production implementation or approval to change the default capture profile.
