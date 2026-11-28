# PDF Extraction Foundation — Phase 0 Baseline

**Date:** 2026-11-27
**Repository commit:** `782692301f90eb60069627bfa08fffb7a6595419`
**Scope:** Read-only architecture discovery and test baseline. No extraction implementation was changed.

## 1. Executive summary

The repository already has a detailed, source-adjacent extraction representation in the active v3 document pipeline: `PageLayout → Column → Block → Line → Span`, including PyMuPDF span coordinates, source block/line/span indices, detector/confidence, page census, and typed findings. The active API/poller pipeline persists that full layout envelope per page before projecting it into the learning-platform `DocumentNode` model.

The main confirmed architectural gap is not absence of all source evidence; it is **evidence loss at the projection boundary**. The layout is persisted, but emitted `DocumentNode.source` values are empty, individual span provenance is not retained on canonical text runs, OCR confidence is replaced with a fixed confidence, table audit/fenced cell-line evidence does not reach canonical table nodes, and page verification findings are not linked to the persisted canonical document or book.

There are multiple PDF extraction implementations. The main queued API path uses `pipeline/document/runner.py`; Parser2/Docling and pagewise deep capture remain separate callable paths. The current docs inaccurately describe one service/orchestrator path as the single route, so the baseline should guide follow-up work toward one clearly designated foundation and explicit adapters rather than another parallel extractor.

## 2. Baseline environment and tests

| Item | Observed value |
|---|---|
| Commit | `782692301f90eb60069627bfa08fffb7a6595419` |
| Python | 3.13.15 |
| pytest | 9.1.1 |
| pytest-asyncio | 1.4.0 |
| PyMuPDF binding | 1.28.2 |
| MuPDF | 1.28.2 |
| Full configured test run | 1,551 passed, 41 failed, 15 skipped, 12 deselected; 110.78 seconds |
| Test configuration | `pyproject.toml`: `tests`, asyncio auto, excludes `slow` and `server` by default |

The 41 failures cluster in table transcription/contract/typing/equation ownership, figure/OCR, equation assembly, page layout, page-sweep, and render-pin tests. The full log is retained outside the repository by the test command; the failure names and summary are captured above. RapidOCR attempted to download model files and failed TLS certificate verification against its model host, so raster/OCR-dependent failures are **environment-inconclusive**, not proof of deterministic OCR regressions. Other failures, including table emitter/header and equation assembly fixtures, are independent of OCR and remain actionable baseline failures.

Existing vendored fixture inventory includes 58 PDFs, 20 expected-transcription JSON files, and table/math/figure/layout samples in `tests/unit/fixtures/pdfs/`. The AP Physics bank has 18 page reports in `verification/fixtures/ap_physics_1_review/`.

## 3. Active processing call graph

```mermaid
flowchart TD
    A[Document upload / process request] --> B[DocumentProcess row]
    B --> C[FilePoller._try_process]
    C --> D[document.runner.run_pipeline]
    D --> E[pagewise.worker.prescan_and_plan]
    E --> F[division.prescan: outline, page count, text/image/drawing signals]
    F --> G[Per-unit _process_unit_pages]
    G --> H[segment_page]
    H --> I[detect_page]
    I --> J[resolve_page]
    J --> K[verify_layout -> verification.harness.run_page]
    K --> L[Persist PageLayout envelope]
    L --> M[structure.attach_book]
    M --> N[emit_nodes -> DocumentNode -> DB / book]
```

Evidence: request enqueue in `api/routes/documents_write.py:209-262`; poller call in `poller.py:256-290`; run orchestration in `pipeline/document/runner.py:282-376`; per-page stage path in `runner.py:468-519`; persistence in `runner.py:512-518`; attach/projection in `pipeline/document/structure.py:101-145`.

### Separate callable paths

| Path | Implementation | Activity found |
|---|---|---|
| Parser2 / Docling merger | `stages/parser2/docling_pymupdf_adapter.py`, `docling_pymupdf_merger.py` | Default deep parser for `PipelineOrchestrator`/`LearningPlatformService.process`, but not the normal queued API processing route found here. It performs Docling conversion plus a PyMuPDF geometry/image/link/outline bridge. |
| Pagewise scan | `pipeline/pagewise/worker.py:82-161` | Direct text/span scanner exists, but no production caller found in the repository. |
| Pagewise deep capture | `pipeline/pagewise/deep_capture.py:56-174` | Callable and package-exported; no production caller found in the repository. It uses Parser2 over temporary page batches and merges projected nodes. |
| Native census | `verification/census.py` | Native/extracted census and reconcile helpers exist, but no callers were found. |
| Figure/table verification | `verification/figure_verify.py`, `table_verify.py` | Separate verification utilities; no caller in the active document runner was found. |
| `extract_page_layout` repair path | `pipeline/document/runner.py:206-279` | Defines segment/detect/resolve/verify plus up to three repair attempts, but has no callers in the repository. The active `_process_unit_pages` uses a direct non-repair path. |

## 4. PyMuPDF extraction inventory

### Active production document runner

| Evidence class | APIs / locations | Current representation or use |
|---|---|---|
| Text | `get_text("text")`, `get_text("dict")`, `get_text("words")` in `stages/division/__init__.py:75-179`, `pipeline/document/segment.py:1767-1778`, `runner.py:435-455` | Prescan metrics and heuristics; segment creates spans with geometry, style, text, provenance indices, word boxes and word IDs. |
| Outline | `doc.get_toc()` in `division/__init__.py:58-66`, `runner.py:484-493` | Unit planning and heading promotion hints. |
| Page geometry | `page.rect`, width/height and span/line/block bboxes in `segment.py:1761-1768` | Drives bands, columns, layout zones, table/figure ownership and emitted bboxes. |
| Images | `get_images(full=True)`, `get_image_rects()` in `segment.py:3526-3529`, `resolve.py:3307-3319` | Detects image placements and candidate figure regions. Image bytes later come from bbox rendering, not the original image object. |
| Vector drawings | `get_drawings()` in `division/__init__.py:78`, `segment.py:1004,1091,1211,3438`, `detect.py:141-157`, `tables.py`, `table_builder.py`, `resolve.py` | Geometry/rule/art detection, table lattice, bars, figures, frames and decoration. Raw drawing records are not retained as a complete source inventory. |
| Tables | `page.find_tables(horizontal_strategy="lines_strict", vertical_strategy="lines_strict")` in `tables.py:92-138` | Detected regions and cleaned cell strings; `assign_cells` fences native lines into cells; table builder attaches audit evidence to layout blocks. |
| Links | No `get_links()` call in active document runner | Only the separate census and Parser2 merger path read link annotations. |
| Annotations/forms/layers/embedded files | No active-runner calls to `annots()`, `widgets()`, `get_ocgs()`, `embfile_names()` | Not inventoried by the active path. `annots()`/links appear in census only; widgets, OCGs, embedded files were not found in repository search. |
| Document metadata/security | No active `doc.metadata`/permissions/encryption policy read found | Parser2 extracts title/page count via Docling/PyMuPDF merger; active runner’s canonical document title is based on the input filename. PyMuPDF exposes `authenticate`, but active code does not test encrypted status or authenticate. |

## 5. Existing models and persistence boundaries

### 5.1 Native/layout evidence model

`pipeline/document/models.py` already provides a useful source-adjacent model:

- `SpanProvenance`: source block, line, and span index; detector; confidence (`:40-45`).
- `Span`: original extracted text, bbox, size, style, color, baseline/origin, script roles, word boxes/IDs, grid coordinates, provenance (`:48-80`).
- `Line`: span list, bbox, reading/stream indices, grid coordinates, role flags, and bars (`:82-102`).
- `Block`: structural classification and geometry plus table cell lines, spans, subcells, grid and art facts (`:224-271`).
- `PageCensus`, `RegionFinding`, and `PageLayout`: page counts, findings and full layout (`:279-364`).

The production runner serializes this complete `PageLayout` under `DocumentPageRow.nodes_json = {"layout": ...}` (`runner.py:512-518`) and reloads/validates it (`runner.py:379-406`). This is strong existing source evidence and should be reused rather than replaced.

### 5.2 Canonical semantic model

`models/document.py` has `SourceLocation` with file/page/offset/length/element-ref/metadata (`:201-215`), `DocumentNode` with page/sequence/column/source/bbox/style/metadata (`:759-794`), and document-level metadata (`:805+`). These fields are sufficient extension points for a versioned extraction reference and evidence linkage, but the active v3 emitter writes empty source dictionaries for emitted nodes (`pipeline/document/emit.py`, examples: paragraphs around `:1782-1802`, tables `:922-943`, equations `:2480-2494`).

### 5.3 Persistence

- `lp_document_pages.nodes_json` stores the complete page-layout envelope for active runner output (`pipeline/document/runner.py:512-518`).
- `lp_documents` stores `source`, `source_type`, `title`, `metadata`, and `nodes` JSON (`infrastructure/persistence/models/document.py:16-40`).
- `DocumentRepository` JSON-serializes emitted canonical nodes; image bytes are stripped from figure JSON, stored separately in `lp_document_images`, and rehydrated for later use (`repositories/document.py:169-205`).
- Page layout findings survive in page JSON, but `structure.attach_book` emits node dictionaries and builds a new canonical document without copying page findings into that document (`pipeline/document/structure.py:101-145`).

## 6. Confirmed gaps and already-existing capability

| Area | Confirmed current state | Gap / implementation implication |
|---|---|---|
| Source preservation | Full page layout and span provenance persist in page rows. | Do not create a duplicate extraction tree. Add an explicit durable binding from semantic nodes to the persisted page/span evidence. |
| Canonical provenance | `SourceLocation` exists, but active emitter uses empty `source`. | Map layout source identity to stable page/block/line/span references during emit; offsets need a clearly documented coordinate basis and must not be fabricated if unavailable. |
| OCR provenance | OCR spans are marked `Detector.OCR`, but provider returns only `(text,bbox)`; confidence threshold is used then score is discarded, while detection assigns fixed `DET_CONF_HIGH`. | Preserve observed OCR score and model/provider identity as evidence. Availability/failure must be explicit, not inferred from absence of OCR nodes. |
| Content classification | Layout carries typed classes and findings. | Keep classification as a derived view over evidence; don't overwrite the native extraction records during cleanup/merging. Preserve transformation lineage for changed/merged/split spans. |
| Tables | Fenced cell line/span evidence and table audit exist in layout blocks. | Reuse layout audit; link emitted table cells to source span IDs and persist audit reference. Do not copy all geometry repeatedly into semantic output if a stable evidence reference suffices. |
| Figures/images | Image bytes intentionally live in a separate image table and are re-rendered from figure bbox. | Preserve source image xref/placement and distinguish embedded-image bytes from rendered crop bytes. Keep image payload separate; bind records by digest/source identity. |
| Native inventory/census | `verification/census.py` already implements native and extracted counts plus reconciliation, but it is unwired. | Validate independence and improve it before building another inventory. Its current `native_census` imports the pipeline’s `is_glyph_image`, so it is not fully independent as its docstring claims. |
| Native PDF features | Census reads annotations and links, but not active runner; links also appear in Parser2. No widgets, OCGs, embedded files, full font inventory, or doc metadata reads were found on active runner. | Make the source inventory’s supported/unsupported/failed coverage explicit; avoid implying these features are empty when not inspected. |
| Verification | `verify_layout` records typed page findings; runner persists page layouts. | Findings are not bound to canonical document/book projection, and process/unit completeness is looser than the all-checks-pass comparison gate. Persist a verification artifact/reference and explicit verdict. |
| Resource/security | Page processing uses per-page thread tasks; OCR renders figure clips; ordinary errors often degrade. | Add limits and explicit degraded evidence in a later implementation phase. Phase 0 does not change policy. Inspect encryption, page count/size, object/resource limits, URI schemes, and embedded data before designing admission behavior. |

### Existing census overlap

`docs/plans/pipeline3-verify.md §9` already defines the native census → extracted census → reconciliation ledger, including intentional voids and a warning that census classifiers must not reuse pipeline classifiers. `verification/census.py` implements a partial version (`native_census`, `extracted_census`, `reconcile`) but repository search found no production/test call sites. It currently calls `pipeline.document.markers.is_glyph_image`, violating the stated independence requirement. It counts lines, words, fonts, bullets, math hints, images, vector rects/lines/curves, PyMuPDF table count, margin chrome, annotations and links; it does not cover the full plan taxonomy (widgets, OCGs, embedded files, forms, complete image/object identity). The right next step is to audit and wire/version this utility, not duplicate it.

## 7. Extraction-path architecture

```mermaid
flowchart LR
  subgraph Active[Queued API / poller path]
    A[Uploaded PDF] --> B[Prescan: division]
    B --> C[segment: text and layout evidence]
    C --> D[detect: math/art/OCR]
    D --> E[resolve: joins, roles, table ownership]
    E --> F[verify: emitted-node checks]
    F --> G[Persist PageLayout envelope]
    G --> H[emit + attach canonical document/book]
  end
  subgraph Separate[Separate callable paths]
    I[Parser2Adapter] --> J[Docling + PyMuPDF bridge]
    K[pagewise deep_capture] --> I
    L[verification census] -. not wired .-> F
  end
  G --> M[(lp_document_pages.nodes_json)]
  H --> N[(lp_documents.nodes_json)]
  H --> O[(lp_document_images)]
```

The queued production endpoint uses the active path through `FilePoller._try_process → document.runner.run_pipeline`. Parser2 is independently callable through the orchestrator/service flow and from deep capture, but is not called by that queued runner. The same source can therefore be extracted differently depending on the entrypoint. This is a key architectural decision for Phase 1: the source-preserving foundation should be a shared evidence contract/adaptor, not an abrupt rewrite or a new competing parser.

## 8. Proposed implementation sequence (not implemented in Phase 0)

1. **Contract and identity:** define a versioned immutable `ExtractionEvidence` manifest keyed to source digest, PyMuPDF/MuPDF versions, page index, coordinate system, and extraction run. Keep source identity separate from normalized output identity.
2. **Capture/source inventory:** snapshot supported native facts once per page (text spans/words/geometry, images and placements, drawings, tables, links, annotations, page/metadata/security declarations). Record per-facet coverage as observed, absent, unsupported, failed, or skipped; bound reads and pixel/image work.
3. **Preserving transformation ledger:** every normalize/merge/split/drop/classification records its input evidence refs, output refs, operation/reason, and confidence. Raw evidence remains immutable; transformed layout is a derived artifact.
4. **Canonical binding:** emit semantic `DocumentNode`s with stable references to page and source records; keep rendered crops and OCR payloads in content-addressed side artifacts, not duplicated base64 in node JSON.
5. **Verification integration:** adapt the existing census/ledger to compare the immutable native inventory with derived layout and emitted nodes; persist verdict and findings with the run and attach a reference to canonical output.
6. **Second extraction path:** add a Parser2 adapter to the same evidence contract or explicitly mark its unsupported evidence facets. Do not merge the two algorithm stacks until both can emit comparable evidence.
7. **Security/resource budgets:** define enforced file/page/pixel/vector/object limits, encrypted-PDF handling, safe URI policy, and bounded parallelism before accepting untrusted documents at scale.

Acceptance criteria for implementation should include: unchanged existing algorithm outputs on passing fixtures; provenance references resolve to the persisted page evidence; every omission has a typed reason; repeat runs are deterministic for the same source/version/profile; corruption/limit refusals are explicit; and corpus tests separately report OCR-available versus OCR-unavailable coverage.

## 9. Baseline test results and caveats

The full configured suite command was `uv run pytest -q --tb=no` (the project excludes `slow` and `server` markers by default):

- **1,551 passed**
- **41 failed**
- **15 skipped**
- **12 deselected**
- **110.78 seconds**

Failures are pre-existing at the start of Phase 0 (baseline commit above), clustered in table A/B/C transcriptions, figure/OCR, equation merge/assembly, table contracts/typing/Table-X, page layout, page sweeps, and render pins. RapidOCR tried to fetch model files and failed TLS verification, so raster-dependent outcomes are not clean evidence of extraction behavior. The output log reported a FastMCP import fallback, PyMuPDF SWIG deprecation warnings, and short-key warnings in auth tests.

The 18-page bank comparison already run against a caller-supplied AP Physics PDF is a different check: it reported 5 promoted pages, 0 regressions, and 12 pages still failing; OCR downloads also failed there. The report output files are already modified in the workspace by that previous run and were not regenerated during this Phase 0 baseline.

## 10. Phase 1 implementation boundary

Phase 1 will introduce a separate `pipeline/document/extraction` package for immutable native page evidence. The active page worker will construct one context per page and pass it to `segment_page` through an optional keyword argument. Existing segmentation will continue to consume `dict` and `words`; the context prevents repeated calls for those facets and adds `rawdict` character evidence without changing geometry-first algorithms. The raw evidence will remain outside mutable `PageLayout` repair copies. PyMuPDF does not provide stable persistent IDs for all native objects, so references will use document identity, one-based page number, native positional indices, element type, and an extraction identity digest; unsupported or unavailable native properties will remain explicit rather than inferred.

## 11. Phase 1 implementation result

- Added `pipeline/document/extraction` with frozen tuple-backed page evidence for rawdict characters, dict spans, words, images, drawings, links, annotations, and widgets.
- Added deterministic canonical JSON and SHA-256 evidence identity, including document identity, page number, coordinate system, schema, PyMuPDF version, MuPDF version, and captured native payload.
- Added an optional extraction context to `segment_page`; the active runner captures one context per page, reuses cached dict/words inputs, binds normalized native spans to stable source references, and persists the evidence beside the existing layout envelope.
- Added focused tests for character fidelity, unavailable character fields, recursive immutability, deterministic serialization, cached legacy inputs, normalized-span references, and persisted page evidence.
- Updated `docs/learning_platform_Arch_Eng_Recommendations.md` with the implemented boundary decision.
- Preserved unrelated existing workspace changes, including generated fixture reports and prior docs.

The focused extraction tests and runner persistence test pass. The existing document pipeline suite still has one unrelated baseline failure in `test_table_lattice_emits_table_node`; it reproduces without the new extraction tests and was not changed by Phase 1. The pre-existing full-suite baseline remains the authoritative broader status until those failures are addressed separately.

## 12. Phase 2 implementation boundary

Phase 2 keeps the native text returned by PyMuPDF immutable and treats the existing cleaned span text as a derived display representation. Each derived span records `raw_text`, Unicode-normalized text, selected `display_text`, glyph mapping status, and deterministic transformation records. Existing `clean_span_text` and `decode_pi_slots` mappings remain unchanged; the new adapter reports whether each result was direct Unicode, a known font mapping, heuristic recovery, OCR-derived, or unresolved. Unknown private-use/control glyphs remain absent from display text and are recorded as unresolved removals rather than guessed characters.

The rawdict and dict text-block collections are paired by their original native block index. Filtered text-block sequence positions are never used as native provenance indexes. Derived layout spans retain the original block/line/span reference, and the transformation ledger is serialized with the mutable layout so it survives persistence and deserialization alongside the immutable extraction envelope.

## 13. Phase 3 implementation result

Phase 3 extends the immutable evidence archive into a complete page-native inventory without replacing the mutable layout tree. Text records retain rawdict characters, spans, lines, blocks, words, writing direction, and available rendering/style fields. Image resources are distinct from image occurrences: a resource is keyed by the observed xref when available, while every page placement retains its own bounding box, transform, page reference, and extraction outcome. Extracted image bytes are stored as a durable base64 payload with a SHA-256 digest in the evidence record; rendered page pixmaps remain intentionally outside the inventory unless a later bounded rendering facet is requested.

Vector drawing records retain the provider payload plus bounding box, path items, colors, fills, stroke width, opacity, and close-path fields rather than collapsing drawings into figure rectangles. Table records reuse `find_table_regions()` and its strict-line custom lattice policy, preserve raw cell extraction before normalization, retain geometry and span references, and distinguish empty cells, unreadable cells, extraction failures, and geometry-inferred cells. Links, annotations, and widgets remain separate native object classes and are never folded into ordinary text.

`capture_document()` captures document-level metadata, page count, outline, embedded-file names, named destinations, optional-content groups, encryption state, and permissions using the installed PyMuPDF API. It enumerates pages by default, records partial page failures, and deduplicates document-level xref-backed image resources while retaining page occurrences. Every facet emits `observed`, `absent`, `partial`, `unsupported`, or `failed` coverage. `ElementInventory` counts resources and occurrences separately and includes both facet and element failure totals. Unsupported API behavior and per-element extraction failures remain auditable warnings rather than successful empty collections.

The implementation was verified against the installed PyMuPDF `1.28.2` API. Focused extraction tests, Ruff, and mypy pass. The configured repository suite retains pre-existing fixture failures, including the known table-lattice emitter assertion; those failures are not treated as evidence that native inventory capture is incomplete.

## 14. Phase 4 geometry and profile audit

Phase 4 preserves page geometry at the immutable extraction boundary. `PageGeometry` now records the PDF MediaBox and CropBox, the displayed MuPDF page rectangle, displayed width and height, page rotation, transformation/rotation/derotation matrices, coordinate origin and unit, and both the original PDF and normalized MuPDF coordinate systems. Native bounding-box records retain their legacy tuple values for existing geometry code and add a typed coordinate-system descriptor so a source box cannot be mistaken for a normalized or displayed box.

PyMuPDF reports text, drawing, image, table, link, annotation, and widget coordinates in unrotated MuPDF top-left point space, while `Page.rect` reflects the rotated displayed rectangle. The extraction contract therefore distinguishes `mupdf-top-left-y-down-unrotated` from `mupdf-top-left-y-down-displayed`; segmentation continues to use the provider's unrotated native coordinates and page dimensions exactly as before. This avoids applying a rotation twice while making the source/display distinction auditable.

The profile registry was reviewed before changing thresholds. Most values are already ratios over live page dimensions, measured line/span/box geometry, overlap fractions, physical point tolerances, pixel units, or explicit sparse-data safety bounds. The remaining Letter/A4-derived `DEGENERATE_PAGE_*` values are phantom fallbacks for missing geometry only, not valid-page dimensions. The following items remain separate follow-up work because changing them would alter existing behavior beyond the geometry contract: fixed book-assembler top/bottom chrome bands, parser2's implicit `> 1.0` normalized-unit heuristic, pagewise content-derived width, and cross-page furniture comparison that assumes similar page sizes. No profile threshold was retuned as part of Phase 4.

Phase 4 validation covers portrait, landscape, rotated, cropped, non-standard, and mixed-size pages through deterministic native PyMuPDF fixtures. Existing geometry-based segmentation remains unchanged and continues to consume the provider's native coordinate space.

## 15. Phase 5 extraction archive and manifest

Phase 5 makes the immutable extraction record explicit as an archive boundary rather than treating the learning-content projection as the source of truth. `ExtractionManifest` records source identity, page outcomes, provider/runtime versions, extraction configuration, normalization/OCR/pipeline versions, warnings, and optional start/completion timestamps. Timestamps are operational metadata; deterministic identities continue to derive from source/configuration/content rather than random UUIDs.

The archive serialization contract is versioned and directory-based: `manifest.json` contains canonical manifest metadata, `evidence.json` contains canonical `DocumentExtraction` evidence, and binary payloads are stored under `assets/<sha256>` with typed `AssetReference` records. Image bytes are not duplicated into the archive's JSON document. Existing `DocumentExtraction` models retain their compatibility fields for callers that still need in-memory image bytes, while archive building strips those payloads and verifies their digests before writing sidecars.

Archive identity is content-addressed at the document, page, source-reference, transformation, and image-asset levels. Repeated archive construction from the same evidence, source digest, and extraction configuration produces the same canonical evidence and asset paths; unavailable source metadata remains explicit `null` rather than being replaced with an absolute path or a guessed value. The archive is deliberately separate from `lp_documents` and `lp_document_images`; no new database or storage backend is introduced.

## 16. Phase 6 pipeline integration

The queued v3 runner remains authoritative for production PDF reconstruction. Its existing `capture_page() -> segment -> detect -> resolve -> verify -> structure -> attach` sequence is preserved; native extraction is not replaced by a second segmentation or semantic model. During attach, the runner captures or aggregates document evidence from the page envelopes, builds the Phase 5 archive, and stores the deterministic manifest/archive/source digest binding in `DocumentMetadata.extraction`. The full native evidence stays in the archive and page rows rather than being copied into `DocumentNode`s.

The canonical bridge now transfers stable layout span references into emitted semantic nodes. `SourceLocation.element_ref` points to the first contributing extraction reference, while node metadata retains all contributing source references and transformation IDs. This applies to ordinary text, headings, lists, tables, figures, and equations where the resolved layout retains source spans; synthetic workspace nodes remain source-unavailable rather than receiving fabricated references. Canonical bounding boxes remain backward-compatible and continue to represent derived displayed page geometry; the extraction binding retains typed page geometry and coordinate-system metadata.

`ExtractionBinding` provides compact document-level accounting: manifest and archive identities, source hash/size, extraction status, page geometry bindings, captured/failed/verified page counts, and verification failures. It is optional, so Parser2, HTML, and legacy pagewise canonical documents continue to validate unchanged. `pagewise.worker.scan_unit_pages()` is explicitly retained as a lightweight scan/backfill compatibility path; it is not the authoritative native extraction path and does not claim the full archive contract. The active queued runner continues to use the authoritative capture context before segmentation.

## 17. Phase 7 OCR and native reconciliation

OCR remains provider-pluggable and the existing Torch RapidOCR provider remains unchanged in selection. Detection now records one immutable `OcrRegionOutcome` per eligible image region. Outcomes distinguish native text availability, OCR-required regions, completed OCR, provider failure, empty OCR, intentional area exclusion, and unresolved renderer/provider conditions. Native overlap is an explicit `native_only` reconciliation decision; OCR-only image regions are represented separately with `Detector.OCR` spans and are never relabeled as PyMuPDF text.

Each OCR outcome records the unrotated MuPDF region box and coordinate system, deterministic region identity, provider/version when available, source image xref and digest when available, OCR text, mean recognizer confidence, and a deterministic OCR-reconciliation transformation record. The legacy two-value `OcrProvider.ocr_region()` contract remains supported; providers that expose `ocr_region_with_confidence()` additionally preserve confidence. Post-detection outcomes are merged into the immutable page extraction envelope before page persistence, so archive manifests can identify OCR provider/version without losing native evidence.

## 18. Phase 8 completeness verification and certification

Completeness verification is an independent reconciliation layer in `pipeline/document/completeness.py`. It consumes, but does not recreate, native census observations, immutable `DocumentExtraction` pages, normalized `PageLayout`s, semantic `DocumentNode`s, OCR outcomes, and content-addressed archive assets. The existing `verification.census.native_census()` remains the independent native inventory source, while the existing verification harness continues to provide page-level native-vs-emitted semantic checks.

The verifier enforces page coverage, source-preservation dispositions, canonical source-reference coverage, transformation/asset accounting, OCR outcome accounting, and serialization-bound evidence. Missing pages, missing layouts, out-of-range semantic nodes, failed/unsupported page facets, unresolved OCR regions, missing source references, and asset digest mismatches fail closed to `partial` or `failed` extraction status rather than becoming a successful pipeline result. Synthetic or intentionally excluded learning-content elements remain distinct from extraction completeness.

Reports distinguish `extraction_status` from `projection_status`, and use `complete`, `complete_with_warnings`, `partial`, and `failed` outcomes. They include native, archived, normalized, and semantic inventories; excluded/failed/unresolved elements; OCR and provenance coverage; asset integrity; per-page reports; and invariant findings. A stable report ID and compact report summary are attached to `DocumentMetadata.extraction`; raw page reports remain in the verification/archive evidence boundary rather than being duplicated into semantic nodes.
