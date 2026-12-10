# PyMuPDF Memory and Performance Optimization

**Status:** Investigation notes and prioritized optimization backlog  
**Date:** 2026-12-10  
**Applies to:** Pipeline V1 P1 capture under `src/learning_platform/pipeline/v1/capture/`  
**Runtime baseline inspected:** PyMuPDF 2.2 (from `uv.lock` on `feat/dev_canonical_model_impl_p1`)  
**Authority:** This document records findings and candidate work. It does not authorize implementation, change the P1 evidence contract, or qualify performance.

## 1. Purpose

Capture the memory/performance guidance supplied for PyMuPDF, compare it with the pinned API documentation and the current P1 implementation, and leave a concrete backlog for a later optimization pass.

The central engineering distinction is between:

1. **Pre-allocation controls** — avoid asking a provider to construct data that is not required, or stream results as they are produced.
2. **Post-allocation guards** — inspect a returned object and reject it if it exceeds a configured limit. These protect accepted output but do not prevent the initial allocation.
3. **Reclamation and isolation** — release references, shrink MuPDF's cache where useful, and terminate disposable workers so the operating system can reclaim their address spaces.
4. **Hard enforcement** — apply OS/container memory limits when transient overshoot is unacceptable.

A Python-level byte/count check after a PyMuPDF call is not a hard bound on the memory needed by that call. Likewise, sampled RSS is supervision, not an OS-enforced memory reservation.

## 2. Current P1 implementation baseline

The following are source-inspected facts on branch `feat/dev_canonical_model_impl_p1` at the time this document was written.

| Area | Current implementation | Memory implication |
|---|---|---|
| Runtime | `uv.lock` resolves `pymupdf==2.2`; `pyproject.toml` allows `>=2.2,<2.3`. | API and behavior should be qualified against the exact locked runtime, not an arbitrary latest release. |
| Capture ownership | Document-level facts run in `capture_document_isolated()`; each page is processed in a disposable spawned worker. | Native provider work can be terminated independently; each worker has its own document handle. |
| Scheduling | Coordinator processes one page worker at a time. | No parallel page-worker RSS multiplication today; parallelism remains deferred pending qualification. |
| Text | `page.get_text("rawdict", flags=..., sort=False)`. | Character-level dictionaries are built. The current code also builds typed span/block models and a JSON-safe raw observation. |
| Text flags | `profile.py` currently declares only `TEXT_PRESERVE_WHITESPACE` and `TEXT_PRESERVE_LIGATURES`; these are ORed into an explicit `flags` argument. | Because explicit flags replace the API's default combination, other default behaviors (including CID fallback and mediabox clipping) are not enabled unless added explicitly. Image preservation is also not enabled by these two flags. |
| Images | `page.get_images(full=True)`, then `document.extract_image(xref)`; image payloads are stored in the result as base64 JSON fields. The rawdict extraction is configured separately. | Resource-list and extracted-image allocations occur before application-level limits. Base64 adds another large representation. |
| Image limits | Width, height, pixel area and aggregate image bytes are checked in `store_image_asset()`, after `extract_image()` has returned the bytes. | Limits prevent oversized assets being accepted, but do not prevent provider return allocation. |
| Drawings | `list(page.get_drawings() or [])`, then only the first configured number are retained. | Drawing count limit is post-materialization; the complete list exists before the limit is applied. |
| Other facets | Links, annotations, widgets, texttrace and bboxlog are converted to Python lists / JSON-safe structures. | Their list/object materialization also deserves profiling on pathological pages. |
| Result transfer | Pydantic/mapping/string values are streamed incrementally to a bounded result file. | Avoids a complete nested model-dump dictionary and a full escaped JSON string copy; it does not remove the already-built capture models or provider observations. |
| Archive | Page result and archive paths still aggregate image payload/evidence data in memory before final archive sealing. | File-backed image assets could reduce peak duplication and coordinator memory. |
| Lifecycle | Document sessions close their PyMuPDF document in `close()` / context-manager cleanup. Page workers close documents in `finally`. | Deterministic close is already present. |
| RSS | Worker and process-tree RSS are sampled by the supervisor; page worker polling is frequent. | A transient allocation can exceed a configured value between samples. This is not a kernel-enforced ceiling. |
| Raster rendering | Current P1 capture does not call `Page.get_pixmap()`. | Alpha and clip rendering optimizations are not current P1 work unless a raster facet is explicitly introduced. |

### Relevant source files

- `src/learning_platform/pipeline/v1/capture/pymupdf/profile.py`
- `src/learning_platform/pipeline/v1/capture/pymupdf/page_capture.py`
- `src/learning_platform/pipeline/v1/capture/pymupdf/document_session.py`
- `src/learning_platform/pipeline/v1/capture/pymupdf/page_process.py`
- `src/learning_platform/pipeline/v1/admission/processing_limits.py`
- `src/learning_platform/pipeline/v1/capture/archive.py`
- `scripts/benchmark_pymupdf_v1_capture.py`
- `docs/chatgpt/designs/canonical-document-assessment/17-pipeline-v1-p1-source-capture-and-page-parallelism.md`

## 3. MuPDF native storables cache

PyMuPDF exposes:

- `pymupdf.TOOLS.store_maxsize`: maximum storables-cache size.
- `pymupdf.TOOLS.store_size`: current storables-cache size.
- `pymupdf.TOOLS.store_shrink(percent)`: request that the cache be reduced by a percentage of its current size.

The documented default maximum is 268,435,456 bytes (256 MiB). This is the MuPDF storables cache limit, **not** the total memory limit for a worker. The cache is used for previously read/interpreted objects such as images and fonts. Its occupancy is only one component of process memory.

The documentation's example uses `store_shrink(50)` to reduce the cache. The argument is a percentage reduction, not a target percentage remaining. A call to `store_shrink(100)` requests a full reduction of the current cache, but should not be interpreted as a guarantee that every native allocation or RSS page is returned to the operating system. Referenced objects may remain in use, and the system allocator can retain freed memory.

### Candidate optimization

1. Record `store_size` and `store_maxsize` at worker start.
2. Record cache size after each expensive facet and before worker exit.
3. Release page-local Python references before testing cache shrink.
4. Benchmark no shrink, selective shrink, and `store_shrink(100)` at a page/facet boundary.
5. Compare runtime, cache size, peak RSS and total document throughput. Shrinking too frequently may discard useful shared resources and increase repeated work.
6. Keep worker exit as the ultimate per-page native-memory reclamation boundary.

Do not add unconditional cache shrinking until representative corpus measurements show a net benefit. A per-facet shrink is a hypothesis, not a default policy.

## 4. Text extraction format and flags

### 4.1 Format trade-off

The documented extraction formats expose different levels of detail:

- `text`, `words`, and `blocks` provide less detailed representations.
- `dict` contains blocks, lines and spans.
- `rawdict` contains the detailed character-level information within spans.
- `dict` and `rawdict` can also include image binary data when image preservation is enabled by flags.

The current P1 mapper/capture contract uses raw character observations and preserves ligatures. Switching to `dict` is therefore **not a mechanical optimization**: it can remove character-level source detail and change what can be proven downstream. Gemini's quoted 70–85% memory reduction was not established by the official documentation reviewed here; measure the actual corpus rather than using that percentage as an assumption.

### 4.2 Important explicit-flags behavior

When `flags` is supplied to `Page.get_text()`, the caller must provide all desired options. The documented default `TEXTFLAGS_RAWDICT` includes, among other things:

- preserve ligatures;
- preserve whitespace;
- clip to mediabox;
- use CID for unknown Unicode;
- preserve images.

The current P1 profile passes only the whitespace and ligature bits. This excludes image preservation, which avoids embedding image binaries in the text result, but it also does not enable the other default bits.

### Candidate optimization

Evaluate an explicit flags expression based on the installed `TEXTFLAGS_RAWDICT`, with `TEXT_PRESERVE_IMAGES` removed, rather than maintaining an incomplete hand-built flag set. This is only a candidate: compare current behavior with the proposed behavior on representative PDFs, including unusual Unicode/CID fonts, ligatures, whitespace, content outside media boxes and rotated/cropped pages.

The decision must preserve the P1 source-evidence contract. Do not switch to `dict` unless the owner explicitly accepts the loss of character-level observations and the mapper/capture requirements are updated accordingly.

### 4.3 Avoid redundant text representations

The current page worker holds `raw_text` / `blocks`, builds `CapturedTextBlock` and `CapturedTextSpan` objects, and then constructs a JSON-safe `text_rawdict` observation. These representations overlap and may coexist until result serialization completes.

Candidate work:

1. Profile the peak memory attributable to provider rawdict, typed mapped text and raw observation separately.
2. Identify which representation is authoritative for each downstream consumer and which are required for immutable source evidence.
3. Avoid constructing a JSON-safe deep copy if the archive can preserve the typed provider observation directly or serialize it without an intermediate tree.
4. If both raw and typed forms are required, release temporary references as soon as the required evidence has been safely transferred.
5. Preserve independent evidence and mapping-fidelity assertions; do not reduce memory by silently dropping source observations.

A useful first experiment is to compare peak RSS and result bytes with and without the duplicate JSON-safe rawdict projection while keeping all required text fields and evidence assertions unchanged.

## 5. Image inventory and binary asset handling

### 5.1 Separate image concepts

These are different facts and must not be conflated:

1. PDF image resources referenced by a page.
2. Images actually displayed on a page, including inline images.
3. Image occurrence geometry and transformation.
4. Image metadata (dimensions, colorspace, bits per component, size, xref).
5. Extracted image binary payload.

`Page.get_images(full=True)` returns referenced PDF image resources. It is not necessarily an inventory of every displayed occurrence. `Page.get_image_info()` returns metadata for images displayed on the page, including inline images, and does not load image binary content. Its `xrefs=True` option can be slower because it attempts xref identification and implies hashing.

### 5.2 Selective extraction

Candidate flow:

1. Obtain display-occurrence metadata using `get_image_info()` where its inventory semantics match the required observation.
2. Obtain referenced-resource inventory separately where the source contract requires it.
3. Validate width, height, pixel area, colorspace/bit depth where available, and reported encoded size before deciding which payloads to extract.
4. Extract only payloads within policy.
5. Record skipped/oversized/unsupported payloads as explicit partial or unavailable outcomes; retain the metadata evidence and reason.
6. Deduplicate by a cryptographic digest of the actual bytes before archive publication.

Caution: metadata-first inspection avoids loading image binary content for the metadata call, but does not prove that a later `extract_image()` call has a bounded peak allocation. The metadata API returns a list of metadata dictionaries, so its own result size still needs a policy. `extract_image()` generally returns the embedded image representation, not necessarily a fully decoded pixel buffer; do not describe it as always materializing an uncompressed bitmap.

### 5.3 Remove base64 from the worker result

Current `_asset_record()` base64-encodes image bytes and includes them in the page JSON result. This duplicates the binary payload and expands it by roughly one third before Python object overhead.

**Highest-priority candidate:** replace image payload-in-JSON with file-backed, content-addressed asset handoff:

- Worker writes image bytes to a private, bounded staging location.
- Worker records digest, media type, byte size and a safe relative asset reference in the page result.
- Parent validates the completed worker result and every asset's size/digest.
- Archive assembly streams/copies assets from staging into its own private temporary archive.
- Archive publication remains atomic; failed or cancelled workers cannot publish partial assets.
- Cleanup removes staging assets after archive commit or rollback.
- Deduplication remains content-addressed and deterministic.

This is a cross-boundary change involving page worker, result contract, coordinator, merge and archive. Do not implement it as a local change to `_asset_record()` alone.

## 6. Vector drawing extraction

The current implementation calls `list(page.get_drawings() or [])` and applies `max_drawings_per_page` after the full list has been returned. This is a clear post-materialization limit.

PyMuPDF exposes `Page.get_cdrawings(extended=False, callback=None, method=None)`. With a callback, it invokes the callback for each path instead of collecting the complete list. It returns `None` in callback mode. The returned path structures use simpler tuple-like geometry and the method is documented as faster than `get_drawings()`.

### Candidate optimization

Use callback mode to:

- increment a total observed-path count;
- retain only the first configured number of paths (or follow a deliberately specified sampling/selection policy);
- normalize each accepted path immediately;
- stop retaining data once the configured budget is exhausted;
- mark the drawings facet partial and record the observed/retained counts and limit.

Important: callback mode prevents Python from accumulating a full list of drawing dictionaries, but the provider still performs native extraction work. It is not proof of a strict native-memory bound. Also verify whether callback processing can be safely stopped early in the pinned runtime; if not, continue counting while discarding excess paths. Do not claim early provider termination without a runtime test.

The P1 drawing evidence contract must remain explicit about whether it requires a complete inventory or a bounded retained sample. A count cap cannot be presented as a complete drawing inventory.

## 7. Python object lifecycle and worker serialization

General rules:

- Do not keep Page objects across page iterations.
- Avoid holding raw and transformed copies concurrently when one can be released.
- Release large local references before cache maintenance.
- Avoid serializing binary assets into base64 JSON.
- Keep worker results plain serializable data; never send live PyMuPDF objects across process boundaries.
- Keep bounded file handoff and atomic completion markers.

Current P1 already uses one disposable process per page and streams result JSON in bounded chunks. The custom serializer avoids a complete nested `model_dump()` tree and incrementally escapes large strings. It does **not** bound memory already used by PyMuPDF's return values, page models, text blocks, drawing objects or image bytes before serialization begins.

Potential follow-up: inspect the peak-lifetime graph inside `capture_page()`. Large locals such as `raw_text`, `blocks`, `image_resources`, `drawings`, extracted image bytes and `asset_payloads` should not overlap longer than the evidence contract requires.

## 8. Document lifecycle, process isolation and OS enforcement

### 8.1 Deterministic close

P1 already closes documents deterministically:

- `PyMuPDFDocumentSession` is a context manager and closes the document on exit.
- The page child closes its document in a `finally` block.
- The document-level capture worker uses the session context manager.

Keep this behavior. Do not add redundant open/close wrappers without a demonstrated cleanup gap.

### 8.2 Process isolation

PyMuPDF documentation recommends multiprocessing rather than sharing live document objects across processes. Each process must open its own document handle. The current P1 design already uses independent spawned workers and sequential per-page execution.

Short-lived workers are valuable because native allocators can retain high-water-mark memory after objects are freed. Process exit provides a stronger reclamation boundary than hoping RSS falls after `store_shrink()`.

Do not change to persistent workers or page batching without measuring peak memory, preserving page-level deadline/cancellation guarantees, and updating the P1 scheduling decision.

### 8.3 Sampled RSS versus a hard limit

Current RSS monitoring is sampled. A short-lived spike may occur between samples, and killing the worker after detection still permits some overshoot.

For deployments that require a strict ceiling, apply an OS-level memory control (for example, a container memory limit or cgroup memory.max) around the capture worker/process tree. The repository currently does not configure a cgroup memory controller. Deployment enforcement, graceful failure classification and operational documentation remain separate work.

A hard OS limit should be tested for:
- worker OOM termination;
- coordinator survival;
- explicit failed page/document outcome;
- child process reaping;
- temporary-file and archive rollback;
- no partial archive publication.

## 9. Other Gemini recommendations: applicability

| Recommendation | P1 applicability | Decision |
|---|---|---|
| `get_pixmap(alpha=False)` | No current P1 raster-rendering call. | Deferred until raster capture is an approved facet. If added, default to no alpha unless transparency is required and measure RGB/RGBA buffer sizes. |
| `clip` for regional extraction | Current P1 captures source-page evidence, not a selected region. | Do not use to optimize full-page capture; clipping can omit evidence. Use only for an explicitly regional operation. |
| `get_bboxlog()` before drawings | Could provide object/order diagnostics, but does not replace complete drawing extraction or guarantee lower peak memory. | Benchmark only if bboxlog already serves a concrete evidence/diagnostic purpose. |
| `use_layout(False)` | PyMuPDF 2.2 includes the Layout module and its documented default is enabled. Disabling it may reduce accuracy. | Do not disable by default. Benchmark in isolated workers and compare evidence fidelity before any profile change. |
| `ez_save()`, garbage collection and object streams | These optimize saving modified PDFs. P1 captures source PDFs and must preserve the original bytes. | Out of scope for read-only source capture. Never rewrite the admitted source as a memory optimization. |
| `del page` / `pix = None` | Page objects are already local to one worker call; no current pixmap is created. | Keep references short-lived. Apply explicit deletion only where profiling demonstrates that it changes peak lifetime. |

## 10. Recommended priority order

The following is a proposed backlog, not an implementation commitment.

| Priority | Candidate | Why | Main risk / qualification |
|---|---|---|---|
| P0 | Replace base64 image payloads with bounded file-backed assets | Removes a predictable duplicate representation and reduces result-file size. | Must preserve content addressing, archive atomicity, cleanup and digest verification across worker/coordinator/archive boundaries. |
| P0 | Stream drawing extraction with `get_cdrawings(callback=...)` | Removes the full Python list before applying the drawing cap. | Must preserve explicit partial accounting and verify callback semantics on PyMuPDF 2.2. |
| P0 | Reduce duplicate text/raw-observation representations | Current worker builds multiple overlapping page representations. | Must preserve raw evidence and mapper fidelity. |
| P1 | Qualify explicit text flags | Avoid unnecessary image extraction and make all extraction semantics explicit. | Must preserve ligatures, whitespace, unknown Unicode handling, clipping policy and exact expected observations. |
| P1 | Add MuPDF cache telemetry and benchmark selective `store_shrink()` | Distinguishes native cache growth from other memory use. | Shrinking may hurt throughput; cache size is not RSS. |
| P1 | Use image metadata before payload extraction | Allows policy decisions before retrieving image bytes and better occurrence/resource accounting. | Metadata inventory is not the same as PDF resource inventory; extraction can still allocate. |
| P1 | Profile links, annotations, widgets, texttrace and bboxlog materialization | Finds other pathological high-cardinality facets. | Do not drop evidence merely to reduce memory. |
| Deployment | Add cgroup/container memory enforcement | Supplies a true OS-enforced ceiling. | Requires deployment/runtime ownership, not only a Python code change. |

## 11. Measurement and benchmark plan

### 11.1 Required measurements

Capture the following per page and per document:

- wall-clock time per facet and total;
- worker peak RSS and process-tree peak RSS;
- MuPDF `TOOLS.store_size` and `store_maxsize` before/after facets;
- Python heap peak (for example, tracemalloc where meaningful; note that native allocations are not fully represented);
- text character count and UTF-8 byte count;
- rawdict result bytes and typed text model bytes;
- drawing count observed and retained;
- image resources, displayed occurrences, extracted assets, and asset bytes;
- result JSON bytes and archive bytes;
- worker exit reason, timeout/OOM/resource-limit outcome;
- evidence completeness, source observation coverage and mapping-fidelity results.

Do not use Python heap measurements as a substitute for RSS. Do not use MuPDF cache size as a substitute for either.

### 11.2 Experiment design

Run one-variable-at-a-time experiments first:

1. Current baseline.
2. Current baseline plus cache telemetry only (no behavior change).
3. Drawing callback mode.
4. Image metadata-first inventory.
5. File-backed image assets.
6. Reduced duplicate text representations.
7. Explicit full rawdict flags with image preservation disabled.
8. Optional layout-module toggle in a separate process.
9. Combined best-performing candidates.

Use identical source bytes, runtime versions, processing limits, and worker lifecycle for each comparison. Repeat enough times to report median and tail behavior; do not qualify from one run per configuration.

### 11.3 Corpus

At minimum include:

- current 18-page AP Physics review fixture;
- text-heavy documents with varied fonts and ligatures;
- image-heavy and scanned/image-only PDFs;
- vector-heavy pages (including pages with many thousands of paths);
- large embedded images and inline images;
- multi-column, rotated, cropped and mixed-size pages;
- malformed/encrypted PDFs and provider failure cases;
- documents with repeated shared fonts/images across pages.

The expected evidence and fidelity results must be independently established. A faster run that silently omits source observations is a regression.

### 11.4 Historical benchmark note

A previous P1 benchmark on the 18-page AP Physics fixture recorded one run per configuration. The input was 2,076,292 bytes. Sequential capture was approximately 4.23 seconds; sampled peak process-tree RSS was approximately 173 MB. Process/thread configurations were also measured, but the sample size and single-document corpus were insufficient to qualify parallelism or general memory behavior.

Treat those values as historical observations only. They were not measured on the current optimization variants and are not a production capacity guarantee.

## 12. Behavioral acceptance criteria for future changes

Any later implementation should include tests at the levels appropriate to the change:

### Unit/mechanics
- JSON/file streaming enforces the byte limit before writing beyond it.
- Drawing callback accounting retains no more than the configured number of drawing payloads.
- Text flag composition includes exactly the required bits.
- Image size/dimension policy rejects invalid or over-limit metadata deterministically.

### Component/contract
- Worker asset references resolve to the exact bytes and digest.
- Page result serialization/reload preserves all required fields and field names.
- Partial/oversized assets and drawing-limit outcomes are explicit.
- Cache telemetry is recorded without changing capture semantics.

### Workflow/integration
- A real PDF with embedded and inline images passes through capture, asset staging, archive sealing, reload and digest verification.
- A vector-heavy real/generated PDF demonstrates bounded retained drawing objects and explicit partial status when capped.
- Text evidence remains equivalent under any proposed flags or representation changes, including ligatures and unusual Unicode.
- Worker timeout, cancellation, crash and OOM/resource termination leave no partial archive and reap children.

### End-to-end behavioral
- Representative PDFs are processed through admission, capture, archive reload and mapper consumption.
- Assert independently established text, image, drawing, geometry and source-address expectations.
- Assert mapping fidelity and explicit unsupported/partial outcomes.
- Compare memory and time without weakening evidence completeness.

Mocks may isolate genuine external boundaries, but must not replace real PyMuPDF behavior for extraction or memory qualification.

## 13. Scope and decision boundaries

### Required to preserve
- Capture remains the sole owner of PyMuPDF extraction.
- Mapper consumes the sealed archive and does not reopen the PDF or repeat provider extraction.
- Source bytes and source identity remain immutable.
- Every page/facet outcome remains explicit.
- Resource-limit failures cannot be silently reported as successful complete capture.
- Archive publication remains atomic and reload/digest verification remains valid.
- No live PyMuPDF object crosses worker boundaries.
- P1 remains sequential until a separately qualified scheduling decision changes it.

### Deferred pending evidence/authorization
- Switching `rawdict` to `dict`.
- Disabling the Layout module.
- Changing the page-worker lifetime or introducing persistent/batched workers.
- Enabling parallel page capture.
- Introducing new resource limits or configuration fields without a concrete operational requirement.
- Adding rasterization or OCR; OCR remains out of P1 scope.
- Deployment-specific cgroup/container policy.

## 14. References

### Repository references
- [P1 source capture and page parallelism design](../designs/canonical-document-assessment/17-pipeline-v1-p1-source-capture-and-page-parallelism.md)
- [PyMuPDF capture profile](../../../src/learning_platform/pipeline/v1/capture/pymupdf/profile.py)
- [PyMuPDF page capture](../../../src/learning_platform/pipeline/v1/capture/pymupdf/page_capture.py)
- [Isolated page processing and result serialization](../../../src/learning_platform/pipeline/v1/capture/pymupdf/page_process.py)
- [Document session and isolated document capture](../../../src/learning_platform/pipeline/v1/capture/pymupdf/document_session.py)
- [Processing limits](../../../src/learning_platform/pipeline/v1/admission/processing_limits.py)
- [Capture benchmark](../../../scripts/benchmark_pymupdf_v1_capture.py)

### Official PyMuPDF documentation
- [Tools and MuPDF storables cache](https://pymupdf.readthedocs.io/en/latest/classes/tools.html)
- [Page text extraction, drawings and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)
- [Text extraction flags and defaults](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Constants and text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)
- [PyMuPDF multiprocessing guidance](https://pymupdf.readthedocs.io/en/latest/faq/index.html)
- [PyMuPDF functions, including use_layout()](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Image extraction recipes](https://pymupdf.readthedocs.io/en/latest/recipes-images.html)

**Version note:** The official documentation URLs above are rolling documentation. Before implementation, verify each API and behavior against the exact PyMuPDF/MuPDF version recorded in the capture identity and locked by the repository. The current lock resolves PyMuPDF 2.2.
