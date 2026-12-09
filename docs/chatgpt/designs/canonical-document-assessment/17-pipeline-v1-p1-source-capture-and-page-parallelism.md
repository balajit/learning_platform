# 17 — Pipeline V1 P1: Source Identity, Immutable Capture and Page Parallelism

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-09:** P1 belongs entirely to the new V1 implementation. Do not copy the existing capture/archive implementation wholesale or modify its legacy modules. Inspect them for proven ideas and recreate required behavior using V1-owned contracts. One immutable capture archive remains authoritative for raw captured source evidence and binary assets. The capture operation is the sole owner of PyMuPDF extraction calls. The direct mapper consumes the exact typed observations sealed in that archive; it must not independently reopen the PDF or repeat PyMuPDF extraction APIs. This makes A a measurable projection of one authoritative capture, rather than a second extraction run. The archive remains authoritative for observed facts; A is the direct-mapped baseline whose fidelity to the mapper-contract observations is independently reconciled. OCR is out of scope; scanned/image-only pages retain captured image/resource evidence and receive an explicit unavailable/unsupported text-extraction outcome. Parallelism is hybrid and stage-specific: keep stages sequential where coordination or PyMuPDF ownership makes that safer, and parallelize only measured independent work. Do not prescribe process-per-page as a universal rule. 

**Status:** Detailed implementation design — gated on P0 approval  
**Depends on:** Parts 14–16  
**Primary existing code:** `pipeline/document/extraction/capture.py`, `extraction/models.py`, `extraction/archive.py`, `pipeline/document/runner.py`

## 1. Objective and scope

Establish one verified source-processing identity and one immutable capture archive. Create a deterministic page-work boundary so independent pages can be processed concurrently without sharing live PyMuPDF objects or mutable state.

P1 owns capture/archive correctness and the source identity/evidence hand-off to the direct baseline mapper. Capture is the only stage that opens the PDF for PyMuPDF extraction. The mapper reads the sealed archive's typed observations and projects them into A; it does not open the PDF or rerun extraction APIs. A is not a substitute for the archive: it is the fidelity-measurable canonical projection of the archive's observations under the declared mapper contract. P1 does not own semantic layout, section detection, TOC interpretation or specialist reconstruction.

## 2. Existing code to inspect/reuse

- `extraction/capture.py`: page-level capture of geometry, text blocks/characters/words, images/resources/occurrences, drawings, tables, links, annotations, widgets, transformations, coverage and failures.
- `extraction/models.py`: `DocumentExtraction`, `PageExtraction`, source references, coordinate systems, inventories, coverage and outcomes.
- `extraction/archive.py`: manifest, page outcomes, content-addressed image assets, digest validation, atomic write and reload.
- `runner.py`: verified private source copy behavior and existing process/run lifecycle.
- V1 direct mapper: capture-observation-to-canonical baseline mapping. It consumes typed observations from the sealed archive and emits mapping dispositions/target references for fidelity reconciliation. It is distinct from, and must not independently repeat, the immutable raw-evidence capture.

P1 should extend these contracts only when P0 identifies missing source facts. It must not create `ExtractionArchiveV2` solely to rename fields.

## 3. Proposed target files

```text
pipeline/v1/admission/
  source_admission.py
  source_identity.py
  processing_limits.py
pipeline/v1/capture/pymupdf/ and pipeline/v1/capture/
  pymupdf_document_session.py
  page_capture_worker.py
  page_capture_coordinator.py
  capture_archive_builder.py
  capture_result_merger.py
pipeline/v1/contracts/ and pipeline/v1/application/
  page_work_item.py
  capture_run_contract.py
```

Existing capture/archive files remain authoritative candidates. The target V1 ownership is `pipeline/v1/capture/`; use the approved V1-owned recreation/adapter boundary without compatibility re-exports or legacy-module edits. Do not duplicate capture logic or leave two active archive writers.

## 4. Data flow

1. **Admission:** accept a trusted source stream/path under existing authorization and resource limits. Copy to a private immutable processing location when the caller's source may change during processing. Hash the exact bytes read; compare expected digest when provided.
2. **Open and inspect:** open the verified source, capture page count, metadata, page labels, outline entries and document-level native navigation facts that the pinned PyMuPDF API exposes. Record unavailable/unsupported facts, not empty success.
3. **Page manifest:** create one work item per physical page, keyed by document/source identity + page index + extraction/profile identity. Page index is not printed page label.
4. **Capture:** each worker captures its assigned page and returns typed serializable evidence plus explicit failures/coverage.
5. **Merge:** coordinator sorts by physical page index and stable source reference; verifies unique pages and expected page outcomes.
6. **Archive:** seal a single immutable archive with manifest, evidence digest and externalized content-addressed assets. Archive reload must reproduce the same evidence digest.
7. **Baseline mapping:** the direct mapper reads the exact typed observations from the sealed archive (or its verified archive-backed typed view) and creates A. It does not reopen the PDF or invoke PyMuPDF extraction APIs. Every element entering A receives a deterministic origin element ID derived from its document/source identity, exact source-reference set, canonical role/type and stable discriminator. The mapping-fidelity record links each observation covered by its declared mapper contract to zero, one or multiple origin element IDs and an explicit disposition.
8. **Inventory and specialist hand-off:** derive the authoritative source observation index from the sealed archive. Publish the archive reference, page work manifest, A and mapping-fidelity record to downstream stages. Specialists consume the same immutable archive-backed observations; they do not create a competing capture inventory. Stages may not mutate the archive after seal.

## 5. Parallel execution design

### 5.1 Worker isolation

Use process isolation as the default candidate for PyMuPDF page extraction. Each worker opens its own document handle against the same verified source copy/bytes and handles a bounded set of page indexes. Never pass live `fitz.Document`, `Page`, pixmap or provider objects across process boundaries. Confirm the pinned PyMuPDF/MuPDF version's supported concurrency model in P0; do not assume thread safety.

A worker result must be plain serializable evidence, not a live provider object. The coordinator is the only writer of the final archive manifest. Workers do not allocate canonical node IDs.

### 5.2 Scheduling and resource bounds

- Bounded worker count based on CPU and estimated per-page memory.
- Chunk pages rather than spawn one process per page.
- Separate limits for page count, extracted text bytes, drawing count, image bytes, rendered pixel area, recursion/decompression and wall-clock time.
- Backpressure when large image assets accumulate.
- Per-page timeout, retry policy and cancellation.
- A worker crash marks its assigned page(s) failed; sibling pages continue.
- Stable ordering at merge; completion order is never document order.
- Avoid loading all decoded image payloads into coordinator memory; stage assets by digest or stream them into archive staging.

### 5.3 Retry/replay

A retry uses the same source digest, capture schema, provider/runtime versions and configuration digest. If any processing identity component changes, it is a new capture identity, not a silent retry. Capture must be idempotent for the same identity or explicitly record nondeterministic provider output.

## 6. Contracts

**PageWorkItem** (logical contract): source digest, archive/run ID, page index, page extraction ID, capture profile, provider version, resource limits and attempt ID.

**PageCaptureResult**: page identity, page geometry, typed observations, source refs, coverage, warnings/failures, extracted asset refs and evidence digest.

**CaptureManifest**: source identity, archive schema, provider/runtime/config versions, expected page count, per-page captured/failed/unavailable outcome, timestamps, digest and warnings.

**BaselineMappingResult** (logical contract): archive/source identity, mapper contract version, A, and a mapping-fidelity report. Every element in A has a deterministic origin element ID. For every observation covered by the mapper contract, the report records its source ref, disposition and canonical target origin IDs (zero, one or many). Reverse lookup from each A element to its supporting observation refs is also available. Mapping cardinality is not assumed to be one-to-one. Subsequent specialist transformations derive new IDs from these origin IDs and preserve complete ancestry.

A captured observation's mapping disposition is mapped, intentionally excluded (with reason), unsupported by the declared canonical mapping contract, or mapping failed. Capture-level failed/unavailable/unsupported coverage remains recorded by the archive and must not be recast as a mapper omission or successful mapping.

The exact schema must reuse existing `PageExtraction`, `DocumentExtraction` and `ExtractionManifest` where semantically equivalent.

## 7. Quality gates

- Source digest matches the verified bytes; source size and page count are within profile limits.
- The direct mapper consumes the sealed archive's exact typed observations; no second PDF open or independent PyMuPDF extraction pass is performed for A.
- Every observation in the declared mapper contract has a mapping disposition and, when mapped, one or more canonical target origin IDs; excluded, unsupported and failed outcomes are explicit.
- Origin IDs are deterministic for the same extraction and mapper contract; they do not depend on page-worker completion order.
- Every page in the manifest has exactly one outcome.
- Captured page extraction identity matches the source document and page index.
- Coordinate system, page boxes, rotation and transforms are explicit; invalid geometry is a finding, not a fabricated zero-sized success.
- All image assets verify against their content digests and safe archive paths.
- No page is silently omitted after worker crash, timeout or provider failure.
- Archive write is atomic; destination is not overwritten; reload verifies evidence and asset digests.
- Deterministic merge order and archive serialization are tested across different worker completion orders.
- A partial capture is marked partial and cannot satisfy a profile requiring all pages.

## 8. Tests and fixtures

Unit tests: source identity/digest, page work item validation, worker serialization, merge sorting, duplicate/missing page rejection, timeout/failure mapping, asset deduplication, archive path traversal, digest mismatch, deterministic JSON.

Integration tests: 1-page, many-page, mixed-size/rotated/cropped, image-heavy, malformed/encrypted, page extraction failure, concurrent runs over same source, worker count 1 vs N, cancellation and archive reload.

Use representative PDFs with stable expected source inventories; do not assert only that extraction returned non-empty text.

## 9. Exit criteria and non-goals

P1 exits when one immutable archive can be created, reloaded and audited; the direct mapper creates deterministic A from that archive's exact typed observations without a second extraction pass; the capture-to-A mapping-fidelity report accounts for every observation in the declared mapper contract and supports lookup in both directions; archive observations and baseline source addresses reconcile; every page outcome is explicit; page work is bounded and deterministic; source identity and provider/config versions are stable; no live PyMuPDF objects escape worker boundaries.

P1 does not classify headers/footers, detect chapters, build tables/figures/equations, resolve TOC links, or create CanonicalDocument nodes.
