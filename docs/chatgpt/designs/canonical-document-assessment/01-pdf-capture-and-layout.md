# Part 01 — PDF Admission, Capture, and Verified Page Layout

## 1. Stage responsibility

The existing PDF path is a specialized extraction pipeline, not a generic call to PyMuPDF text extraction. Its responsibility is to preserve native evidence, infer page layout under explicit constraints, and produce a verified page representation suitable for canonical projection.

The architectural boundary is deliberate: DocumentExtraction/PageExtraction are immutable records of source observations; PageLayout is a mutable, derived interpretation used by the specialist stages. The canonical model is emitted only after those interpretation stages and verification. The target design must preserve this distinction rather than merging raw evidence into a mutable semantic tree.

Primary sources:
- src/learning_platform/pipeline/document/runner.py
- src/learning_platform/pipeline/pagewise/worker.py
- src/learning_platform/pipeline/document/extraction/capture.py
- src/learning_platform/pipeline/document/extraction/models.py
- src/learning_platform/pipeline/document/models.py
- segment, detect, resolve, verify, tables, profile and related specialist modules

## 2. Actual execution

### 2.1 Source and process admission

run_pipeline(process_id, abs_path, session_factory) loads DocumentProcessRow and checks that the stored path matches the requested path. It requires a CanonicalDocument identity. It resolves the associated ProcessingRun and distinguishes Resource-owned processing from the legacy Book path.

For receipt-backed Resource processing, the runner validates the upload receipt against Resource, organization, document, and expected SHA-256. It creates a private execution copy while hashing the exact bytes copied. The private copy is used for subsequent PDF reads and cleaned up in a finally block. This is an important source-integrity boundary; a future generic adapter contract must not weaken it.

### 2.2 Prescan and division

prescan_and_plan() calls the division planner through a worker thread. The planner returns UnitPlan entries, page signals, and page count. The worker persists:
- DocumentUnitRow: unit sequence, kind, title, page range, processing status.
- DocumentPageRow: page number, unit association, initial depth and prescan signals.
- UnitStageStatusRow: prescan completion.

Existing units are reused for resume safety. An optional max-pages limit partitions plans into bounded page ranges.

scan_unit_pages() is explicitly a legacy lightweight scan/backfill path. Its own documentation says the queued v3 runner is authoritative for native extraction and uses capture_page() before the specialist stages. Do not accidentally treat the lightweight helper as the authoritative PDF implementation.

### 2.3 Per-page capture and interpretation

For each page in a unit, _process_unit_pages() opens the source in a worker thread and performs:

1. capture_page() — immutable native capture and extraction context.
2. segment_page() — PageLayout construction.
3. detect_page() — content detection, table provider use, optional OCR parameter seam.
4. resolve_page() — repairs and structural resolution, including TOC titles when available.
5. verify_layout() — verification against the source PDF.

The page evidence is enriched with OCR region outcomes and explicit resource failures from the resolved layout. The persisted page envelope is:
- layout: serialized PageLayout.
- extraction: serialized PageExtraction.

The envelope is written to DocumentPageRow.nodes_json. This is the durable boundary between page processing and later attachment.

The runner commits each unit's page work independently. Completed units can reload their stored layouts. A failed unit is marked failed while siblings continue. For Resource-owned processing, attachment is withheld if any unit failed or the complete count does not match the plan.

### 2.4 Alternate bounded-repair helper

extract_page_layout() is also defined in runner.py. It performs table-region inspection, capture, segment/detect/resolve/verify, then a bounded repair loop with snapshot/restore protection and page-ink comparison.

However, the inspected _process_unit_pages() implementation does not call this helper; it directly performs capture, segment, detect, resolve, and verify. This assessment does not claim the helper is unused elsewhere. Before implementation, determine whether this is intentional separation, a historical path, or an integration gap. Do not silently assume the repair loop is active in the queued path.

## 3. Existing types and ownership

### 3.1 Immutable source evidence

The production extraction models already provide substantial immutable evidence and provenance capability:

| Existing type | Responsibility |
|---|---|
| CoordinateSystem | Explicit coordinate origin, axis direction, and unit |
| BoundingBox | Geometry paired with its coordinate system |
| PageGeometry | Media/crop/page rectangles, rotation and transformation matrices |
| SourceReference | Stable identity from document, page, element type, native position, and extraction ID |
| TextTransformation | Original/result text, transformation type, reason, algorithm/version, confidence |
| TextRepresentation | Raw, normalized, and display text with mapping status and transformations |
| TextRunAtom / RawSpan | Terminal native text atom, source reference, text variants and character evidence |
| RawCharacter | Character-level text and geometry evidence |
| RawLine / RawTextBlock | Aggregate line and block evidence |
| RawWord | Word evidence with source and span references |
| RawImage / RawImageResource / RawImageOccurrence | Distinguishes image resources from page placements |
| RawDrawing | Native drawing evidence |
| RawTable / RawTableCell | Provider table topology, cell status, merge evidence, and source references |
| RawNativeObject | Link, annotation, and widget evidence |
| OcrRegionOutcome | Native/OCR reconciliation and provider/policy details |
| ExtractionCoverage / ExtractionFailure | Explicit facet coverage and failures |
| ElementInventory | Counts of captured and unsupported/failed elements |
| PageSpatialPartition | Bounded work partition metadata |
| PageExtraction | Immutable typed evidence for one page |
| PageExtractionContext | Frozen evidence plus serialized compatibility views for existing segmenter callers |
| DocumentExtraction | Document-level declarations and immutable page-native inventories |

EvidenceModel is frozen and forbids extra fields. Collections in the page/document evidence models are tuples. SourceReference.stable_id incorporates extraction_id, so evidence identity is extraction-specific rather than a stable canonical node identity across runs.

### 3.2 Mutable layout and specialist types

The layout model is a separate interpretation representation:
- PageLayout
- Column
- Block
- Line
- Span
- BlockKind
- Detector
- SpanProvenance
- TransformationRecord
- layout findings and table observations/topology

Its hierarchy is Page → Column → Block → Line → Span. It carries the richer geometry and semantic/layout evidence needed by the specialist pipeline. It is not the canonical document model and should not be persisted as the only downstream representation.

The extraction evidence is immutable; PageLayout is a mutable derived working model. This separation is sound and should remain explicit.

## 4. What is already present versus missing

### Already present

- Native provider/version and engine-version fields.
- Extraction-specific stable source references.
- Explicit coordinate systems and page transforms.
- Raw text plus normalized/display representations.
- Text transformation provenance.
- Native image resource versus occurrence distinction.
- Table extraction status and source references.
- OCR region outcomes without making OCR a mandatory native path.
- Coverage/failure declarations.
- Extraction limits and table reconstruction limits.
- Per-page persistence and resume behavior.
- Independent verification and later native census/completeness reconciliation.

### Gaps to address in the target architecture

1. **Generic adapter contract is not in production.** Production does not yet expose a format-neutral adapter protocol. If additional source formats are introduced, define that boundary at the format-specific adapter layer without replacing the PDF specialist types.
2. **Capture and interpretation lifecycle needs a format-neutral orchestration contract.** The current PDF path has strong stages, but the lifecycle is embedded in runner functions. Define a generic lifecycle around source admission, capture, interpretation, validation, archive, and terminal result; PDF-specific specialists remain an adapter implementation detail.
3. **Transformation provenance is represented in more than one type.** TextTransformation and TransformationRecord have overlapping fields and related purposes. Consolidate semantics and ownership before adding a third generic Transformation class.
4. **Evidence completeness is fragmented by scope.** Page/document coverage, extraction failures, OCR outcomes, resource failures, table observations, and terminal completeness findings exist. The architecture should define one authoritative aggregation contract without flattening their distinct evidence.
5. **Stable source identity and canonical identity are different.** SourceReference includes extraction_id; canonical DocumentNode IDs are generated during emission. The bridge between them must remain explicit and verifiable across a processing run.
6. **The provider materialization boundary must remain honest.** Some PyMuPDF objects are materialized before application limits can intervene. Do not claim hard pre-allocation protection where the provider API does not supply it.

## 5. Recommended treatment of existing types

- Retain PageExtraction, DocumentExtraction, SourceReference, TextRunAtom, PageGeometry, and the typed Raw* evidence models.
- Retain PageLayout and the existing PDF specialist types as the PDF adapter's interpretation model.
- Refactor runner orchestration only after documenting the current durable unit/page lifecycle and resume semantics.
- Consolidate TextTransformation and TransformationRecord semantics; do not introduce a second transformation record until the mapping is explicit.
- Add adapter contracts at the boundary, not a second set of PDF evidence classes.
- Keep native PDF extraction OCR-free by default; OCR remains a separately qualified capability.

## 6. Validation evidence required before implementation

- Pinned PDF corpus covering multi-column text, rotated/cropped pages, tables, figures, equations, mixed fonts, repeated headers/footers, and malformed/unsupported facets.
- Evidence archive round-trip preserving SourceReference identities, geometry coordinate systems, transformations, and coverage.
- Failure injection for provider capture, segment/detect/resolve/verify, archive write, page persistence, and resume.
- Resource-limit tests at the actual enforcement boundary.
- A test proving source-byte verification uses the exact bytes consumed by the pipeline.
- Explicit assertion of whether extract_page_layout() is part of the queued execution path or a separate path.

No tests were executed as part of this assessment.
