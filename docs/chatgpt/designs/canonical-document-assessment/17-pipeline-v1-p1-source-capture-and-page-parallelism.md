# 17 — Pipeline V1 P1: Source Identity, Immutable Capture and Page Parallelism

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct PyMuPDF mapping produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P1 belongs entirely to the new `pipeline/v1/` implementation. Do not copy the existing capture/archive implementation wholesale or modify its legacy modules. Inspect them for proven ideas and recreate required behavior using V1-owned contracts. One immutable capture archive remains authoritative for raw captured source evidence and binary assets. Separately, the direct PyMuPDF mapper creates the immutable source-grounded baseline CanonicalDocument; it is not a disposable adapter and must preserve the observations exposed by its declared PyMuPDF mapping contract. P0/P1 must define shared source identity and evidence references so the baseline and archive corroborate one source without divergent capture facts. OCR is out of scope; scanned/image-only pages retain captured image/resource evidence and receive an explicit unavailable/unsupported text-extraction outcome. Parallelism is hybrid and stage-specific: keep stages sequential where coordination or PyMuPDF ownership makes that safer, and parallelize only measured independent work. Do not prescribe process-per-page as a universal rule. 

**Status:** Detailed implementation design — gated on P0 approval  
**Depends on:** Parts 14–16  
**Primary existing code:** `pipeline/document/extraction/capture.py`, `extraction/models.py`, `extraction/archive.py`, `pipeline/document/runner.py`

## 1. Objective and scope

Establish one verified source-processing identity and one immutable capture archive. Create a deterministic page-work boundary so independent pages can be processed concurrently without sharing live PyMuPDF objects or mutable state.

P1 owns capture/archive correctness and the source identity/evidence hand-off to the direct PyMuPDF baseline mapper. The mapper's baseline output is a canonical projection, not a substitute for the raw-evidence archive. P1 does not own semantic layout, section detection, TOC interpretation or specialist reconstruction.

## 2. Existing code to inspect/reuse

- `extraction/capture.py`: page-level capture of geometry, text blocks/characters/words, images/resources/occurrences, drawings, tables, links, annotations, widgets, transformations, coverage and failures.
- `extraction/models.py`: `DocumentExtraction`, `PageExtraction`, source references, coordinate systems, inventories, coverage and outcomes.
- `extraction/archive.py`: manifest, page outcomes, content-addressed image assets, digest validation, atomic write and reload.
- `runner.py`: verified private source copy behavior and existing process/run lifecycle.
- `pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py`: direct PyMuPDF-to-V1 baseline mapping. It preserves the source observations represented by its mapping contract and is the reference mould for all specialized CanonicalDocument outputs; it is distinct from the immutable raw-evidence archive.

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

Existing capture/archive files remain authoritative candidates. The target V1 ownership is `pipeline/v1/capture/`; P0 must decide whether to move them with compatibility re-exports or initially call them through a thin V1 adapter. Do not duplicate capture logic or leave two active archive writers.

## 4. Data flow

1. **Admission:** accept a trusted source stream/path under existing authorization and resource limits. Copy to a private immutable processing location when the caller's source may change during processing. Hash the exact bytes read; compare expected digest when provided.
2. **Open and inspect:** open the verified source, capture page count, metadata, page labels, outline entries and document-level native navigation facts that the pinned PyMuPDF API exposes. Record unavailable/unsupported facts, not empty success.
3. **Page manifest:** create one work item per physical page, keyed by document/source identity + page index + extraction/profile identity. Page index is not printed page label.
4. **Capture:** each worker captures its assigned page and returns typed serializable evidence plus explicit failures/coverage.
5. **Merge:** coordinator sorts by physical page index and stable source reference; verifies unique pages and expected page outcomes.
6. **Archive:** seal a single immutable archive with manifest, evidence digest and externalized content-addressed assets. Archive reload must reproduce the same evidence digest.
7. **Handoff:** publish archive reference and page work manifest to P2/P3. Workers may not mutate the archive after seal.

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

The exact schema must reuse existing `PageExtraction`, `DocumentExtraction` and `ExtractionManifest` where semantically equivalent.

## 7. Quality gates

- Source digest matches the verified bytes; source size and page count are within profile limits.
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

P1 exits when one immutable archive can be created, reloaded and audited; the direct PyMuPDF baseline CanonicalDocument is deterministic and traceable to the same source identity; archive observations and baseline source addresses reconcile; every page outcome is explicit; page work is bounded and deterministic; source identity and provider/config versions are stable; no live PyMuPDF objects escape worker boundaries.

P1 does not classify headers/footers, detect chapters, build tables/figures/equations, resolve TOC links, or create CanonicalDocument nodes.
