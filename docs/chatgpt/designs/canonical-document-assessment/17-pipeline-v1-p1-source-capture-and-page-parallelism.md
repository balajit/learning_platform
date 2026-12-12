# 17 — Pipeline V1 P1: Source Identity, Immutable Capture and Page Parallelism

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-09:** P1 belongs entirely to the new V1 implementation. Do not copy the existing capture/archive implementation wholesale or modify its legacy modules. Inspect them for proven ideas and recreate required behavior using V1-owned contracts. One immutable capture archive remains authoritative for raw captured source evidence and binary assets. The capture operation is the sole owner of PyMuPDF extraction calls. The direct mapper consumes the exact typed observations sealed in that archive; it must not independently reopen the PDF or repeat PyMuPDF extraction APIs. This makes A a measurable projection of one authoritative capture, rather than a second extraction run. The archive remains authoritative for observed facts; A is the direct-mapped baseline whose fidelity to the mapper-contract observations is independently reconciled. OCR is out of scope; scanned/image-only pages retain captured image/resource evidence and receive an explicit unavailable/unsupported text-extraction outcome. Parallelism is hybrid and stage-specific: keep stages sequential where coordination or PyMuPDF ownership makes that safer, and parallelize only measured independent work. Do not prescribe process-per-page as a universal rule. 

**Status:** P1 implementation in progress; P0 design/baseline phase complete  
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

## 3. V1 implementation paths

The current P1 implementation is organized under these V1-owned paths:

```text
pipeline/v1/admission/
  source_admission.py
  source_identity.py
  processing_limits.py
pipeline/v1/capture/
  contracts.py
  coordinator.py
  merge.py
  archive.py
  pymupdf/
    document_session.py
    page_capture.py
    profile.py
pipeline/v1/mapper/
  archive_adapter.py
  pdfmapperpmp_to_cd_mapper.py
  canonical_document_mould.py
```

The capture coordinator remains sequential: it supervises one isolated page process at a time, so PyMuPDF handles never cross process boundaries and no parallel throughput is assumed. Each page process has a hard wall-clock deadline and sampled per-worker/parent-plus-worker RSS limits; exceeding a limit terminates the child and produces an explicit failed page outcome. Result-pipe bytes are bounded by the remaining temporary-storage budget, and the final archive's serialized manifest, evidence and assets are measured before publication. Native PyMuPDF APIs such as rawdict, get_drawings, get_images and extract_image materialize their return values before Python can inspect their sizes; these are therefore bounded by the isolated worker's RSS/deadline supervisor, while text/image/drawing-specific limits remain post-return guards. RSS sampling is an enforced supervisory ceiling, not an OS/cgroup hard memory reservation; production deployments requiring zero overshoot must additionally apply container/cgroup limits. Parallel execution remains disabled until the P1 benchmark qualifies a safe and useful mode. These V1 modules own their contracts and behavior; do not duplicate capture logic or modify legacy modules.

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

- Bounded worker count based on CPU and estimated per-page memory. P1 currently runs one isolated page process at a time; it does not enable parallel throughput.
- P1 uses one disposable process per page, sequentially, because the approved implementation requires a page-level hard deadline, cancellation and failure isolation. Chunked workers are deferred until a measured execution mode can preserve those guarantees and provide deterministic per-page accounting; parallel throughput remains disabled.
- Separate limits for page count, extracted text bytes, drawing count, image bytes, rendered pixel area, recursion/decompression and wall-clock time. P1 enforces page wall-clock deadlines by terminating the isolated child, samples worker and parent-plus-worker RSS and terminates over-budget work, bounds the result pipe by remaining temporary-storage bytes, and checks exact serialized archive size before publication. Text, image, and drawing count/size checks still occur after the corresponding PyMuPDF API has returned; the child-process RSS/deadline supervisor bounds those materialization risks. Sampled RSS is not an OS-level reservation and can briefly overshoot between samples.
- Backpressure when large image assets accumulate.
- Per-page timeout, retry policy and cancellation.
- A worker crash marks its assigned page(s) failed; sibling pages continue.
- Stable ordering at merge; completion order is never document order.
- Keep aggregate process-tree RSS supervision active through page-result retention, asset/evidence aggregation and archive construction. Prefer digest-based disk staging when the archive representation can become streaming; the current P1 CaptureArchive still retains its final asset payloads in memory and must remain within the supervised aggregate RSS budget.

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
- Every observation in the declared mapper contract has a mapping disposition and, when mapped, one or more canonical target origin IDs; excluded, unsupported and failed outcomes are explicit. PageRecord and DocumentMetadata projection targets have deterministic origin IDs, and reverse lookup resolves them to their source observations.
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


## 10. U-03/U-04/U-05 implementation contracts

### 10.1 Capture profile and PyMuPDF API/flag qualification (U-03)

The capture profile must explicitly declare required, optional, unsupported and unavailable facets. It records exact PyMuPDF/MuPDF/Python versions, API calls, flags, sort settings, TextPage reuse policy, normalization policy and per-facet outcomes. The authoritative capture preserves unsorted native observations. Any geometrically sorted or text-normalized result is a separately labeled derived view.

Candidate text flags for qualification:

- TEXT_PRESERVE_WHITESPACE: qualify and enable if supported by the pinned runtime; retain original whitespace evidence.
- TEXT_PRESERVE_LIGATURES: qualify and enable if supported; retain source ligature representation.
- TEXT_PRESERVE_IMAGES: optional only as part of a text-page projection; it does not replace independent image resource and occurrence capture.
- TEXT_DEHYPHENATE: do not apply to authoritative source text; it changes the observed text stream.
- TEXT_INHIBIT_SPACES: do not apply to authoritative source text unless an explicitly separate diagnostic profile proves a need.
- sort=True: never replace the unsorted observation. If captured, label it as a derived geometric ordering view.

The exact flag availability, combinations and TextPage reuse behavior must be tested against the exact pinned PyMuPDF/MuPDF runtime. to_text, to_json and to_markdown, if captured, are derived API views with their own producer/API metadata, not substitutes for native typed observations. Image resources and occurrences, drawings/paint events, texttrace, bboxlog, fonts, annotations, widgets, links, page boxes and document navigation are separate capture facets with explicit outcomes. Do not assume a flag makes a facet complete.

### 10.2 Resource/performance qualification (U-04)

Benchmark sequential, thread and process execution with identical inputs/profile on text-heavy, image-heavy, vector-heavy, table-heavy and mixed documents. Vary worker count and page chunk size. Record CPU, wall time, throughput, peak RSS per worker and aggregate, temporary/archive disk, source/archive I/O, serialization time/bytes, image decoded bytes and pixel area, queue depth/backpressure, timeout/retry/crash counts and page failure rate. Use the results to set limits for PDF bytes, page count, page wall time, extracted text bytes, image dimensions/bytes/pixels, drawing count, worker RSS, aggregate RSS, workers, queue depth and temporary storage. Limits need documented safety headroom; no numerical budget or concurrency winner is assumed before the benchmark.

### 10.3 CanonicalDocumentMould and A/B sealing (U-05)

The mould calls the same mapper contract twice against the same sealed capture observations: first for A, then independently for B. Both invocations must yield equivalent initial content, origin IDs and mapping-fidelity reports. They must not share mutable nested objects. A is sealed immediately after validation; B is independently created and passed to the specialist pipeline. A's immutable serialized snapshot and digest are retained; B processing must not mutate A. The mould owns input/output validation, mapper version, artifact identity and sealing, but not PDF capture or specialist interpretation.

### 10.4 Independent mapper test boundary

The mapper accepts a versioned serializable capture-observation input, not a live PyMuPDF Document. Unit tests construct that input from deterministic fixtures and invoke the mapper directly, without PyMuPDF, the pipeline runner, persistence or a database. Production uses an archive adapter that supplies the exact same input contract from the sealed archive. Adapter integration tests verify archive fidelity; mapper unit tests verify projection and mapping fidelity independently. The current mapper's live-document API is a replaceable implementation detail and must be refactored, not preserved for compatibility.


## 11. P1 implementation and qualification status — 2026-12-09

The V1 coordinator remains sequential but page capture now runs in one disposable child process at a time. The parent enforces a wall-clock page deadline, samples worker RSS and coordinator process-tree RSS, terminates work that exceeds those limits, bounds the serialized result pipe by remaining temporary-storage capacity, and measures the final serialized archive before publication. The archive retains a terminal page outcome and explicit facet states for timeout, cancellation, worker crash and resource-limit failures.

The PyMuPDF return-value APIs do not expose a pre-allocation byte/count budget for rawdict, drawings, image resource lists or extracted image bytes. Their result-size checks therefore run immediately after those APIs return; the isolated process RSS/deadline supervisor is the bound on pathological native materialization. RSS is sampled and enforced by termination, but it is not an OS-level memory reservation and may briefly overshoot between samples. Deployments requiring a strict kernel-enforced ceiling must apply cgroup/container memory limits.

Mapping fidelity now assigns deterministic origin IDs to the canonical PageRecord and DocumentMetadata projection targets. A mapped disposition is invalid unless it names at least one canonical target ID; reverse lookup covers these envelope targets as well as future canonical elements. No semantic content nodes, reading order or specialist reconstruction are inferred by P1.

The capture profile pins TEXT_PRESERVE_WHITESPACE and TEXT_PRESERVE_LIGATURES, with unsorted native text and no normalization. The ligature regression creates a real PDF with a Unicode-capable embedded font and compares captured/archive-reloaded mapper input with an independent rawdict extraction from the same source. It asserts the U+FB01 glyph is present before and after capture, rather than mocking the provider API.

The benchmark now samples simultaneous parent-plus-child RSS and actual in-flight chunk count rather than summing process-lifetime high-water marks. Its sequential mode uses a disposable child process per page to match production isolation; thread/process modes remain comparative parallel experiments. It reports sampled child RSS, serialization/storage estimates and retry count. The representative corpus benchmark has not been rerun after these changes; sequential remains the only enabled production mode.

**Qualification status:** implementation and regression tests are authored, but they are not verified until the updated test suite and benchmark are executed on the pinned PyMuPDF/MuPDF runtime and representative corpus. P1 must not be marked complete on the basis of source edits alone.


### 11.1 P1 corrective implementation ledger — 2026-12-10

| Criterion | Provenance | Corrective action | Status before external qualification |
|---|---|---|---|
| P1-R1 — Real provider ligature behavior | DERIVED_REQUIREMENT from U-03 and EC-09 | Replace mocked provider response with a generated PDF containing an embedded Unicode-capable font; compare direct rawdict text with the capture → archive reload → mapper input and assert U+FB01 preservation. | IMPLEMENTED |
| P1-R2 — Worker pipe failure classification | DERIVED_REQUIREMENT from page-work failure isolation | Centralize bounded envelope receive/validation and add EOF, malformed-envelope, oversized-payload and late-result tests. | IMPLEMENTED |
| P1-R3 — Worker termination and reaping | DERIVED_REQUIREMENT from hard deadline/resource supervision | Terminate, then kill if needed; join and fail closed if the process remains alive or has no exit status. Add a real process reaping test. | IMPLEMENTED |
| P1-R4 — Metadata projection provenance | EXISTING_DECISION from the mapper contract and mapping-fidelity quality gate | Require exactly one document_metadata observation before assigning DocumentMetadata.origin_id; reject missing or ambiguous origin evidence. | IMPLEMENTED |
| P1-R5 — Archive storage boundary | DERIVED_REQUIREMENT from max_temp_storage_bytes and atomic publication | Assert an over-budget archive is rejected before publication and leaves no destination, lock or temporary archive directory. | IMPLEMENTED |
| P1-R6 — Scheduling contract consistency | EXISTING_DECISION from the 2026-12-08 architecture update and approved P1 implementation | Retain sequential one-process-per-page isolation for page-level deadline/cancellation/failure boundaries; explicitly defer chunked workers and parallel execution. | IMPLEMENTED |
| P1-R7 — Independent real-PDF workflow assertions | ORIGINAL_REQUIREMENT / EXISTING_DECISION from AGENTS.md §4.3, EC-09 and U-03 | The ligature case exercises real provider extraction, immutable archive reload and mapper consumption. Existing 18-page integration assertions remain in place; broader corpus/semantic expectations remain outside this P1 mapper's semantic responsibilities. | IMPLEMENTED; qualification pending |

Tests have been authored but not executed by ChatGPT in this environment. Luna is the designated test executor for this remediation. The branch must not be reported as P1-qualified until Luna supplies exact commands, exit statuses, failures/skips, and runtime/fixture evidence. This ledger records implementation state only; it does not mark any criterion VERIFIED.

### 11.2 P1 runtime-qualification remediation implementation ledger — 2026-12-10

| Criterion | Provenance | Corrective action | Status before runtime requalification |
|---|---|---|---|
| P1-R8 — Successful worker cleanup evidence | DERIVED_REQUIREMENT from worker lifecycle and reaping invariants | Add a real successful page-capture test asserting a captured result and no remaining named page-worker child after return. The production path requires exit code zero before returning a result. | IMPLEMENTED; execution pending |
| P1-R9 — Aggregate process-tree RSS supervision | DERIVED_REQUIREMENT from max_total_rss_bytes and Part 17 §5.2 | Add a run-scoped monitor sampling coordinator plus descendants throughout capture, result retention, asset/evidence aggregation and archive construction. Add synchronous checkpoints before publication; an observed over-budget run fails without publishing an archive. | IMPLEMENTED; execution pending |
| P1-R10 — Independent representative-source identity | EXISTING_DECISION from source admission identity and immutable archive verification | Assert the independently recorded fixture SHA-256 and byte size against admitted source identity and reloaded archive identity in the 18-page workflow. | IMPLEMENTED; execution pending |
| P1-R11 — Page failure isolation | EXISTING_DECISION from per-page terminal outcomes and sibling-page continuation | Add a two-page coordinator workflow with a controlled page-local failure and a real isolated worker for the following page; assert exactly one outcome per page and later-page success. | IMPLEMENTED; execution pending |

The aggregate RSS monitor is sampled supervision, not a kernel-enforced hard ceiling. It continuously samples coordinator and descendant RSS while the run is active and checks the recorded budget at stage boundaries before publication. A single native provider call or serialization operation may temporarily overshoot between samples/checkpoints; cgroup/container enforcement remains necessary where zero-overshoot memory isolation is required. Asset payloads remain represented in the returned in-memory CaptureArchive, so this closes the missing supervision window but does not claim streaming archive assembly or constant-memory operation.

The 18-page integration test continues to assert reading_order.status == not_established and does not introduce semantic reconstruction. The page-failure isolation test injects a failure at the coordinator's page-worker boundary and executes the succeeding page through the real isolated PyMuPDF worker. Tests are authored; Luna must execute them and report exact commands/results before these criteria can be marked VERIFIED.

### 11.3 P1 source/resource-boundary remediation ledger — 2026-12-10

| Finding | Corrective implementation | Remaining boundary |
|---|---|---|
| Parent pipe receive could block after partial send | Page results use a private, bounded, file-backed handoff. The coordinator polls completion state and process liveness, so cancellation, deadlines and RSS checks continue while the child writes. Partial files are never treated as completed results. | Local filesystem operations themselves are not guaranteed nonblocking; the writer is killable and output is capped. |
| Child built a complete serialized byte buffer before transfer | Worker JSON is emitted by recursively traversing Pydantic fields and mappings into a private partial file in bounded UTF-8 chunks; the byte budget is checked before each write. No complete nested model-dump dictionary or encoded result buffer is built. Publication uses atomic rename and a separate completion marker. | The captured result model and provider observations already exist in worker memory before serialization. This bounds additional serialization representation, encoded transfer bytes and disk output, not native/provider allocations. |
| Document open and document-level APIs ran in coordinator | Document open, page-count lookup, metadata and navigation extraction run in a disposable process with its own max_document_seconds and max_document_worker_rss_bytes budgets, plus bounded file-backed output. | Native provider calls can allocate before returning; aggregate process-tree RSS remains supervised by the run-scoped monitor. Document-stage cancellation is deferred until page work can be represented by terminal page outcomes. |
| Document-worker exceptions were lost when the child exited | The child publishes a bounded atomic error envelope. The parent restores ValueError for rejected inputs (including encrypted PDFs) and reports other child failures without a traceback. | Abrupt process termination before an error envelope is published remains a worker-crash RuntimeError. |
| Pre-page cancellation aborted document capture | Document facts and page count are captured first; the already-set cancellation is then applied at each page boundary, producing one unavailable outcome per physical page and allowing an auditable archive to be sealed. | Cancellation cannot interrupt document open/metadata extraction; the independent document deadline and worker RSS budget bound that prerequisite stage. |
| Bytes-like source copied before admission limit | bytearray length and memoryview.nbytes are checked against max_source_bytes before conversion to immutable bytes. | Caller already owns the supplied buffer; admission avoids an additional over-limit copy. |
| Archive lock/temp rollback gaps | Temporary-directory creation is inside the lock transaction. Descriptor, temp directory and lock cleanup are attempted on failure; cleanup errors are surfaced rather than suppressed. | If the filesystem refuses cleanup, the error reports incomplete rollback and operator cleanup may be required. |
| Provider eager materialization | Retained per-page worker isolation, deadline and RSS supervision; over-limit observations are rejected before retention in archive evidence. | PyMuPDF get_text(rawdict), get_images, extract_image, and get_drawings materialize native results before Python can inspect sizes. The API offers no pre-allocation cap at these calls. |
| RSS not OS-enforced | Retained sampled per-worker/process-tree checks and isolated document/page provider calls. | No cgroup/container memory controller is configured by this repository code. A hard memory ceiling remains a deployment requirement. |

These changes remain IMPLEMENTED, not VERIFIED, until Luna executes the updated behavioral suite. P1 must not be marked VERIFIED based on authored tests.
### 11.4 Document-stage isolation, cancellation and error propagation remediation — 2026-12-10

| Criterion | Provenance | Corrective action | Status before runtime requalification |
|---|---|---|---|
| P1-R12 — Stage-specific resource budgets | DERIVED_REQUIREMENT from §5.2 page-level supervision and document-stage isolation | Add explicit document deadline and document-worker RSS limits. Document capture no longer consumes page-worker budgets; tests independently constrain each stage. | IMPLEMENTED; execution pending |
| P1-R13 — Terminal outcomes for pre-page cancellation | EXISTING_DECISION from §11.1 cancellation accounting and the per-page terminal-outcome contract | Complete bounded document facts/page count, then apply cancellation at page boundaries so every physical page is archived as unavailable. | IMPLEMENTED; execution pending |
| P1-R14 — Document-worker failure classification | DERIVED_REQUIREMENT from isolated worker failure transparency | Publish and validate a bounded error envelope; preserve the encrypted-PDF ValueError contract while keeping abrupt worker crashes distinct. | IMPLEMENTED; execution pending |

Tests are authored but not executed by ChatGPT. Luna must run the P1 unit and integration suites, Ruff and mypy, and report exact commands and outcomes. These changes do not qualify P1 by themselves.



### 11.5 P1 layout-derived list metadata capture — 2026-12-12

**Owner-approved prerequisite for P4 Stage 2:** capture PyMuPDF's list metadata before any P4 specialist attempts list classification. The pinned profile is now version 2 and declares the optional document-scoped `layout_lists` facet and the `Document.to_chunks()` API.

The document-scoped PyMuPDF session calls `Document.to_chunks()` once per document, inside the existing isolated document-capture worker and its time/RSS/result-size supervision. It archives only the chunk metadata needed for list reconstruction: provider chunk trace ID, page range, bboxes, content types, source layout element IDs, and `Chunk.metadata.lists` groups/items. It does not archive the retrieval chunk text or tagged content. Diagnostics are retained separately.

**Compatibility:** this is an additive observation inside the existing generic `document_observations` / facet-outcome contracts, so the archive schema version remains unchanged. The capture profile version is bumped from 1 to 2, which changes the capture identity for new runs. Existing profile-v1 archives remain immutable and readable but cannot gain this metadata retroactively; recapture of the original PDF with profile v2 is required. No source-address identity or archived source text is migrated.

The `layout_lists` facet is explicit:
- `observed`: one or more list groups/items were returned;
- `checked_absent`: the API completed and no list metadata was detected;
- `partial`: PyMuPDF indicated list content but its list group metadata was incomplete, or a chunk metadata record was malformed;
- `unsupported`: the installed provider does not expose `Document.to_chunks()`;
- `capture_failed`: the provider call failed.

This facet is optional: a layout-list failure does not invalidate otherwise successful RAWDICT capture. It must not be interpreted as proof that the PDF has no lists.

**Identity rule:** `Chunk.id` is a chunk-position identifier and is archived only as trace context. It is not a source identity, group identity, or canonical identity. P1 does not mint list/list-item `SourceAddress` values from chunk order. Original RAWDICT text-span identities remain authoritative. P4 must map provider list item text/page/bbox evidence back to those original observations and derive new canonical IDs from the matched original source IDs.

PyMuPDF documents `Chunk.metadata.types` values such as `"list"` as layout-derived content types, and `Chunk.metadata.lists` as groups with item text, page and bbox. The documented chunk page ranges and bbox page coordinates are 1-based; layout element IDs use `p{page}.b{box}` with a 1-based page and 0-based box index. This is provider layout interpretation, not proof of native/tagged PDF list semantics. P4 must retain ambiguity and abstain when the metadata cannot be reconciled to original source spans.

The P1–P2 regression `tests/unit/pipeline/v1/test_layout_list_capture.py` verifies metadata-only capture, omission of chunk text, archive sealing/reload, document-facet coverage and P2 reverse resolution. The test injects a deterministic `to_chunks()` result so the archive/index plumbing is testable independently of PyMuPDF's layout classifier. A separately adjudicated real-PDF fixture is still required to qualify detection quality.
