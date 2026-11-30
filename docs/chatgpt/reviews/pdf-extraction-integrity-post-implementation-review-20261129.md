# PDF Extraction Integrity — Post-Implementation Adversarial Review

**Review date:** 2026-11-29  
**Repository:** balajit/learning_platform  
**Reviewed branch:** feat/pdf-extraction-integrity-reconstruction  
**Reviewed HEAD:** b27e78c4f8a4933601b88e9bf4de6e48d0265acd  
**Latest commit:** fix(document): enforce generalized table source ownership  
**Review type:** Post-implementation source and evidence review  
**Execution:** Source inspection only; no tests were executed by the reviewer.

## 1. Executive decision

**Disposition: REJECT INDEPENDENT INTEGRITY/CERTIFICATION CLOSURE. Preserve the implementation, but do not treat a COMPLETE/CERTIFIED result as reliable until the P1 findings below are remediated.**

The branch has substantial and valuable implementation:

- Immutable PyMuPDF page/document evidence models and deterministic extraction identities.
- Native text, character, word, image, drawing, table, link, annotation, widget, and document-facet capture.
- Explicit geometry coordinate systems and page-part identity preservation.
- Content-addressed image archive assets and archive digest validation.
- Typed OCR outcomes, pre-provider OCR-region count admission, and archive persistence.
- Completeness reporting with capture, projection, and certification dimensions.
- Table observation reuse, topology reconciliation, row/source identity, and document-flow validation.
- Explicit non-success handling for several ambiguous or unsupported table/OCR cases.

These capabilities are not sufficient to establish extraction integrity. The review found paths where failed or missing native content can be represented as accounted/ordinary flow, where item-level extraction failures do not affect certification, and where the independent native census is collected but not reconciled against the captured or canonical inventories.

The most serious problem is not that the system lacks diagnostics. It is that some diagnostics are recorded without participating in the final certification decision.

The findings below are new post-implementation findings against the reviewed HEAD. They do not erase or rewrite historical R1–R4 or TDR package results; they identify additional correctness and certification gaps outside the evidence those packages established.

## 2. Repository and evidence baseline

- The reviewed branch HEAD is b27e78c4f8a4933601b88e9bf4de6e48d0265acd.
- main is two commits ahead of this branch. The comparison shows the later main commits add the pdfs/ap_physics/p0001.pdf through p0300.pdf corpus; the reviewed code tree is the common ancestor.
- GitHub combined status returned no status records for the reviewed HEAD. This is not a CI pass or failure.
- The latest committed table-row validation artifact records a fast non-server run of 1,801 collected, 1,717 executed, 1,704 passed, 13 failed, 12 skipped, and 79 deselected. The 13 failures were reported as a subset of an approved 16-node residual baseline.
- The latest HEAD commit explicitly states that its test results are historical pre-commit evidence, not a rerun of that commit.
- The pytest default marker expression excludes slow and server. A plain pytest -q is therefore the fast non-server tier, not the complete repository test population.

The test counts above are repository-reported evidence. They were not independently reproduced in this review.

## 3. Findings summary

| ID | Severity | Area | Finding | Closure impact |
|---|---|---|---|---|
| PIR-01 | P1 | Completeness/census | Native census inventories are recorded but not compared with archived, normalized, or semantic inventories. | Certification can succeed without proving source-to-output completeness. |
| PIR-02 | P1 | Source ownership | Production document flow automatically assigns every unreferenced source atom to ordinary flow. | Dropped source atoms can receive a success-shaped disposition without evidence. |
| PIR-03 | P1 | Table capture | A table extraction exception produces failed cells but table coverage remains observed; failed accounting rows do not enter the report's failure set. | A failed table extraction can escape certification. |
| PIR-04 | P1 | Image capture | Per-occurrence image/resource/placement failures are not consistently promoted to failed coverage or completeness findings. | Missing image placement/resource evidence can be counted as represented. |
| PIR-05 | P1 | OCR provenance | Every OCR figure on a page is associated with the first image xref, not the image occurrence matching that figure. | OCR evidence can be attributed to the wrong source image. |
| PIR-06 | P1 | OCR provenance | OCR-derived canonical spans have no stable source reference to the OCR region/outcome; OCR outcome transformations are not included in the page reference index. | OCR text cannot be fully traced through canonical emission and archive verification. |
| PIR-07 | P1 | Glyph fidelity | Unresolved private-use/glyph mapping is preserved in evidence but is not a certification blocker. | Canonical text can omit glyphs while source references/transformation IDs still resolve. |
| PIR-08 | P1 | OCR outcome semantics | ocr_empty is counted as an empty outcome, not unresolved/failed, and the producer labels its reconciliation ocr_only despite no OCR text. | Required OCR content can be absent without blocking certification. |
| PIR-09 | P1 | Resource safety | Text/image/drawing/table limits are checked after the expensive provider collections and payload materialization. | Declared limits do not reliably bound memory or CPU work. |
| PIR-10 | P1 | Archive lifecycle | attach_book() returns before archive binding when no valid canonical nodes are built. | Image-only, blank, or wholly unparseable PDFs can lack a durable extraction archive/completeness result. |
| PIR-11 | P2 | Reproducibility | The archive manifest records a static stage label rather than the effective extraction limits and algorithm/provider configuration. | An archive is content-verifiable but not fully reproducible from its manifest. |
| PIR-12 | P2 | Scope/qualification | Mixed native/OCR subregion extraction and several table classes remain explicit non-success scope; broad malformed/encrypted/tagged-PDF coverage is not established by the visible fixture matrix. | Product capability and qualification must remain bounded and explicit. |
| PIR-13 | P2 | Qualification | The latest HEAD has no independently verified test run or returned GitHub status records. | Current branch readiness is not established. |

## 4. Detailed findings

### PIR-01 — P1: Native census is not reconciled against captured and canonical inventories

**Files:** src/learning_platform/pipeline/document/completeness.py; src/learning_platform/pipeline/document/structure.py

**Evidence**

verify_completeness() calculates the native, archived, normalized, and semantic inventories. _native_inventory() reduces the census to counts. The report returns these dictionaries, but the certification path does not compare the counts or element identities across those layers.

The native census is used as an availability gate: when census_status == succeeded, certification may proceed if extraction and projection statuses are complete. A successful census is therefore treated as evidence that a census ran, not evidence that the census agrees with the captured source inventory.

The inventory helpers are report-only in the current path. There is no corresponding discrepancy finding for, for example, native text lines exceeding captured lines, native image occurrences absent from the archive, or native table cells absent from the table evidence.

**Impact**

A capture API can return an empty or incomplete collection without raising an exception, leave its facet status as observed, and still produce a complete-looking archive. The independent census may reveal a count discrepancy, but the discrepancy is not used to prevent certification.

**Required remediation**

1. Define which native census categories are comparable with each archive category. Do not require naïve equality where one-to-many or many-to-one transformations are valid.
2. Add explicit identity/mapping reconciliation for comparable source objects and typed discrepancy outcomes for categories that can only be compared by count.
3. Treat unexplained source-to-archive omissions, unexplained archive-to-normalized omissions, and unexplained normalized-to-semantic omissions as failed or unresolved.
4. Keep expected transformations, unsupported elements, and intentionally excluded elements distinct from missing elements.
5. Add mutation tests that alter native census counts and identities independently of the archive and prove that certification is denied.
6. Make the certification predicate consume the reconciliation result, not merely the census availability flag.

**Acceptance**

A successful census with a deliberately introduced native/archive mismatch cannot produce CERTIFIED. Every difference has a typed disposition and an evidence-backed mapping or non-success reason.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/completeness.py#L139-L526
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/completeness.py#L915-L1005

### PIR-02 — P1: Production source-flow derivation manufactures ordinary-flow dispositions

**Files:** src/learning_platform/pipeline/document/structure.py; src/learning_platform/pipeline/document/table_contracts.py

**Evidence**

_production_document_flow() builds the source atom inventory and collects references found in emitted nodes. For every inventory atom with no emitted owner, it creates an ORDINARY_FLOW assignment targeting a synthetic document-level ordinary-flow target.

validate_document_flow() then verifies that each inventory ID has exactly one assignment and that assignments are not foreign or duplicated. It does not prove that the ordinary-flow target exists, contains the source content, or has a source-backed layout representation.

**Impact**

The production derivation fills missing ownership automatically. A source atom dropped during segmentation, normalization, filtering, or emission can receive an ordinary-flow assignment even though no canonical ordinary-flow node represents it. The exactly-once validator can therefore pass a source partition that was never actually demonstrated.

The source inventory includes nested source identities such as page, block, line, span, character, word, image, and table evidence. A source atom may legitimately be represented through a parent/child mapping, but that mapping must be explicit. It cannot be inferred merely because the atom was not found in emitted node metadata.

**Required remediation**

1. Remove unconditional ordinary-flow fallback for unowned atoms.
2. Derive ordinary-flow ownership only from actual retained layout lines/blocks with stable source identities.
3. Define explicit parent/child and one-to-many/many-to-one mapping rules so characters and words represented through a span are not falsely treated as missing.
4. Assign unrepresented atoms UNRESOLVED or EXTRACTION_FAILURE, with a concrete reason.
5. Validate that every assignment target exists and that its representation matches the target node/layout object.
6. Validate assignment ID uniqueness and scope identity in addition to source-atom cardinality.
7. Add production tests that delete a line/span/node after capture and prove the missing source atom is not silently assigned ordinary flow.

**Acceptance**

Removing one source line or canonical node from an otherwise valid pipeline result causes a missing/unresolved disposition and prevents certification. The positive ordinary-flow path proves the actual line remains in a persisted canonical target.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/structure.py#L269-L349
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/table_contracts.py#L120-L190

### PIR-03 — P1: Table cell extraction failures do not reliably affect certification

**Files:** src/learning_platform/pipeline/document/extraction/capture.py; src/learning_platform/pipeline/document/completeness.py

**Evidence**

When table.extract() raises, _table_records() records a warning and sets cells to extraction_failed when a cell box exists. It nevertheless returns table coverage as OBSERVED whenever a table candidate exists.

_page_accounting() creates accounting rows with status failed for extraction_failed cells. However, these rows are only appended to the accounting list. The final extraction/projection status is derived from the separate failed and unresolved collections; failed accounting rows are not promoted into either collection.

**Impact**

The table and its cells can be present in the archive, the table facet can appear observed, and the completeness status can remain complete even though the table text extraction failed. The existence of a table object is being confused with successful extraction of its cell content.

**Required remediation**

1. Set table coverage to FAILED or PARTIAL when table extraction or required cell extraction fails.
2. Promote every required failed cell into the completeness failure set and page findings.
3. Preserve legitimate empty cells separately from provider failures and geometry-only cells.
4. Treat missing cell geometry, missing cell payload, and extraction exceptions as distinct outcomes.
5. Ensure table warnings and cell outcomes survive archive serialization and reload.
6. Add tests where table.extract() raises, returns a malformed grid, returns fewer rows/cells than declared, and where cell geometry is absent.
7. Assert that a successful native census cannot certify a document containing a required failed table cell.

**Acceptance**

Any required cell extraction failure blocks certification and is visible in both the page report and document-level findings. Legitimate empty cells remain non-failures only when their source status is independently established.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/extraction/capture.py#L745-L900
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/completeness.py#L553-L597

### PIR-04 — P1: Image occurrence failures can be counted as represented

**Files:** src/learning_platform/pipeline/document/extraction/capture.py; src/learning_platform/pipeline/document/completeness.py

**Evidence**

_image_records() stores per-occurrence extraction_failure values, including unavailable resources and unavailable placement. When get_image_rects() returns no rectangle without raising, the occurrence receives image_placement_unavailable, but the page-level placement_failure variable remains unset. The aggregate image_placement coverage is then OBSERVED whenever occurrences exist.

_page_accounting() counts each image occurrence as represented and does not inspect the occurrence's extraction_failure.

**Impact**

The occurrence may have no usable placement or resource association but still appear as a successfully represented archived image occurrence. The completeness decision can ignore the item-level failure.

**Required remediation**

1. Promote each occurrence's extraction_failure into a typed page failure/finding.
2. Set aggregate image-placement coverage to PARTIAL or FAILED when any required occurrence lacks a valid placement.
3. Validate that every occurrence references an existing resource when a resource is required.
4. Distinguish inline images, xref-backed images, reused resources, and placement-only observations.
5. Add tests for empty placement results without exceptions, provider exceptions, xref zero/inline images, missing resource references, repeated xrefs, and multiple placements.
6. Ensure completeness does not infer success from a non-empty occurrence list.

**Acceptance**

Every image occurrence is either linked to a valid resource and placement or has an explicit non-success disposition that prevents certification when the occurrence is required.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/extraction/capture.py#L523-L742
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/completeness.py#L553-L597

### PIR-05 — P1: OCR source-image identity always selects the first image on the page

**File:** src/learning_platform/pipeline/document/detect.py

**Evidence**

_figure_image_identity(page, figure) accepts the figure but does not use its bounding box to select an image occurrence. It reads page.get_images(full=True) and selects rows[0][0].

**Impact**

On a page with multiple image resources, every OCR figure can be attributed to the first xref, regardless of which image occupies the figure's bounding box. The OCR text may therefore be persisted with the wrong source image reference and digest. This corrupts provenance and can make later audit/replay misleading.

**Required remediation**

1. Match the figure bbox to captured RawImageOccurrence geometry.
2. Resolve the occurrence to its resource reference and content digest.
3. Require a unique or explicitly reconciled match; do not silently choose the first image.
4. If the match is ambiguous or absent, preserve an unresolved source-image identity.
5. Add a real PDF with at least two distinct images and OCR both; assert each OCR outcome references the correct xref/digest.
6. Add overlap, repeated-xref, and image-with-multiple-occurrences cases.

**Acceptance**

Every OCR outcome is linked to the exact image occurrence that generated its rendered crop, or remains explicitly unresolved.

Source:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/detect.py#L1091-L1405

### PIR-06 — P1: OCR-derived canonical text has no stable source reference into the extraction archive

**Files:** src/learning_platform/pipeline/document/detect.py; src/learning_platform/pipeline/document/extraction/models.py; src/learning_platform/pipeline/document/completeness.py

**Evidence**

OCR lines are created with SpanProvenance(detector=OCR, confidence=...) but no source_reference or transformation IDs. The OCR outcome is persisted separately on PageExtraction.ocr_regions.

PageExtraction.reference_index() indexes native page elements and page.transformations; it does not index OCR region outcomes or their transformation IDs. _resolve_node_references() requires canonical nodes to resolve source references against that index.

**Impact**

OCR-derived text may appear in the mutable layout and canonical output, but it has no durable stable link from the canonical span/node to the OCR region, source image, provider, confidence, and transformation record. The current completeness path therefore treats OCR-derived nodes without native source references as unresolved. This is safely non-certified, but it means the OCR path is not a fully traceable canonical extraction path.

**Required remediation**

1. Define stable OCR source identities at region and recognized-line/token level.
2. Link each OCR-derived span to its OCR source atom and region identity.
3. Link the OCR source atom to the image occurrence/resource and rendered crop.
4. Index OCR outcomes and OCR transformations in the extraction reference index.
5. Preserve provider identity/version, model identity, confidence, threshold, and transformation policy through canonical emission.
6. Add an end-to-end test from rendered image crop through OCR provider, layout, canonical node, archive write/reload, and completeness.
7. Add mutation tests for wrong region ID, wrong image digest, missing OCR transformation, and provider identity drift.

**Acceptance**

A canonical OCR-derived node resolves to an archived OCR evidence record and its source image. A missing or changed link is unresolved and cannot certify.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/detect.py#L1091-L1405
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/extraction/models.py#L564-L605
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/completeness.py#L760-L837

### PIR-07 — P1: Unresolved glyph mapping is not a completeness/certification blocker

**Files:** src/learning_platform/pipeline/document/extraction/capture.py; src/learning_platform/pipeline/document/segment.py; src/learning_platform/pipeline/document/completeness.py

**Evidence**

The text representation explicitly records mapping_status=unresolved and a limitation when unknown private-use glyphs are removed. Segmentation propagates mapping_status, transformation records, and the limitation to the mutable span.

The completeness resolver validates source references and transformation IDs, but does not inspect the source span's mapping status or determine whether a transformation represents a successful mapping versus a lossy/unresolved glyph removal.

**Impact**

A source reference and transformation can resolve successfully even though one or more glyphs were removed from the canonical text. Traceability is not semantic recovery. The current status can therefore overstate canonical fidelity.

**Required remediation**

1. Make unresolved/lossy mapping outcomes part of the completeness reconciliation.
2. Distinguish reversible normalization, known-font mapping, heuristic recovery, and destructive/unknown glyph removal.
3. Require an explicit accepted policy for heuristic or lossy transformations; otherwise classify the affected source span/node as unresolved.
4. Carry mapping status and limitation into canonical metadata or a directly linked transformation record.
5. Add tests with unknown private-use characters before, between, and after valid text, plus symbol-font and Pi-font cases.
6. Prove that a transformation ID resolving in the archive does not by itself imply successful semantic reconstruction.

**Acceptance**

A canonical node containing a source span with unresolved/lost glyph content cannot be certified unless a separately approved mapping resolves the missing content.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/extraction/capture.py#L263-L351
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/segment.py#L2212-L2295
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/completeness.py#L760-L837

### PIR-08 — P1: Empty OCR output is not treated as an unresolved required region

**Files:** src/learning_platform/pipeline/document/detect.py; src/learning_platform/pipeline/document/completeness.py

**Evidence**

When the OCR provider returns no recognized text, the producer emits status=ocr_empty with reconciliation=ocr_only. The completeness loop increments the empty counter, but only ocr_failed and unresolved statuses enter the unresolved collection.

**Impact**

An OCR-required image region can return no text and still avoid the unresolved/failed path. The reconciliation label is also internally contradictory: ocr_only implies OCR content was accepted when the OCR text is empty.

An empty OCR result may be legitimate for a non-text image, but the current outcome does not prove that the image contains no relevant text.

**Required remediation**

1. Define the semantic distinction between a verified non-text image, an OCR provider returning no text, and an OCR provider failure.
2. Do not classify an unverified empty OCR result as ocr_only.
3. Require independent evidence before an empty OCR result is considered a successful terminal disposition.
4. Otherwise mark the region unresolved and block certification.
5. Add tests for blank decorative images, scanned text that the OCR provider misses, low-contrast text, and OCR provider empty/error responses.

**Acceptance**

A provider returning an empty result for a text-bearing or unclassified OCR-required region cannot produce a certified document.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/detect.py#L1091-L1325
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/completeness.py#L296-L330

### PIR-09 — P1: Most extraction limits are post-materialization checks, not resource admission controls

**Files:** src/learning_platform/pipeline/document/extraction/capture.py; src/learning_platform/pipeline/document/extraction/limits.py; src/learning_platform/pipeline/document/detect.py

**Evidence**

capture_page() materializes rawdict, dict, words, image resources and their base64 payloads, drawings, and table extraction results before evaluating max_text_characters, max_images, max_image_bytes, max_drawings, and max_table_cells.

The limits are recorded as failures after the expensive provider calls and data allocations have occurred. max_ocr_regions has an earlier count admission check, but there is no corresponding maximum rendered pixel/byte budget for a single OCR region.

**Impact**

The current limits can report that a document exceeded a budget without preventing the work that caused the resource consumption. A PDF with very large image payloads, text streams, drawing lists, table grids, or a single enormous OCR crop can still consume substantial memory and CPU before the limit is recorded.

**Required remediation**

1. Define each limit's admission boundary and whether it is a hard resource guard or a post-capture diagnostic.
2. Add streaming/counting or provider-level admission where supported; refuse before materializing unbounded payloads.
3. For images, bound resource count and total extracted bytes before base64 expansion/archive copying where possible.
4. For text and drawings, bound or chunk collection where the provider API permits; otherwise document the unavoidable provider-internal materialization and use process-level memory/time isolation.
5. For tables, preserve the documented boundary that PyMuPDF may materialize provider candidates internally, but prevent unbounded application-level cell extraction and grid construction.
6. Add OCR maximum pixels/bytes and reject invalid or excessive render dimensions before pixmap allocation.
7. Add below/exact/over tests that spy on provider calls and allocations, not only on the final failure record.
8. Ensure limit refusal is persisted as one typed non-success outcome and never as a partial accepted result.

**Acceptance**

For every declared hard limit, the test proves the protected expensive operation did not occur after refusal. Any unavoidable provider-internal allocation is explicitly documented as outside the enforceable boundary.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/extraction/capture.py#L902-L1400
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/extraction/limits.py#L1-L92
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/detect.py#L1091-L1325

### PIR-10 — P1: No canonical nodes means no extraction archive or completeness binding

**File:** src/learning_platform/pipeline/document/structure.py

**Evidence**

attach_book() calls build_pages_and_units() and immediately returns 0 when it returns None. _archive_binding() is called only after this early return.

**Impact**

A blank PDF, image-only PDF for which OCR produces no canonical text, or document whose emitted nodes all fail validation can have page rows but no durable document-level extraction archive, archive manifest, or completeness/certification binding. This is precisely where durable failure evidence is most important.

**Required remediation**

1. Make extraction archive creation and completeness/failure persistence independent of successful learning-unit construction.
2. Persist the native evidence archive and a non-success canonical projection result even when zero nodes are emitted.
3. Distinguish no canonical learning content from extraction failed and empty source document.
4. Preserve node validation failures even when no valid nodes remain.
5. Add integration tests for blank PDFs, image-only PDFs, OCR-empty PDFs, all-invalid emitted nodes, and zero-page PDFs.
6. Ensure the caller receives a typed terminal result rather than only integer 0.

**Acceptance**

Every processed source PDF produces a durable extraction outcome/archive or an explicit archive-creation failure, regardless of whether a canonical book can be assembled.

Source:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/structure.py#L404-L500

### PIR-11 — P2: Archive manifest does not capture the effective extraction configuration

**Files:** src/learning_platform/pipeline/document/structure.py; src/learning_platform/pipeline/document/extraction/archive.py

**Evidence**

The archive binding supplies a fixed extraction configuration identifying the runner, native capture method, and stage names. It does not persist the effective ExtractionLimits, table reconstruction limits, OCR render scale, OCR confidence policy, model artifact digests, or relevant strategy/configuration fingerprints.

**Impact**

The archive is deterministic and content-addressed, but its manifest is not sufficient to reproduce why a particular extraction result was produced. Provider and engine versions alone do not capture all behavior-affecting settings.

**Required remediation**

1. Persist the exact effective configuration, not only a static stage label.
2. Include normalized extraction limits and table limits.
3. Include OCR provider/model identity, model artifact digests where available, render scale, confidence threshold, and policy.
4. Include normalization and reconstruction algorithm versions and relevant strategy fingerprints.
5. Ensure configuration values participate in the archive manifest identity.
6. Add a test proving that a behavior-affecting configuration change produces a different manifest identity even when the source PDF is unchanged.

**Acceptance**

An archive manifest contains enough pinned configuration to reproduce or explain the extraction run within the documented provider/runtime constraints.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/structure.py#L200-L230
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/src/learning_platform/pipeline/document/extraction/archive.py#L30-L125

### PIR-12 — P2: Mixed native/OCR and broader PDF feature coverage remain bounded non-success scope

The current OCR policy intentionally leaves image regions that overlap native text unresolved rather than extracting uncovered subregions. This is conservative and avoids claiming semantic completeness from geometry, but it does not support mixed native/scanned content reconstruction within one image region.

The current table qualification also preserves explicit non-success outcomes for nested, cross-page, shaded/no-stroke, and scanned-image-only table promotion. These are accepted scope boundaries, not defects to be silently fixed by weakening validation.

The visible fixture and test evidence does not establish broad behavior for malformed/truncated PDFs, encrypted PDFs with and without credentials, tagged/structured PDFs, digital signatures, page labels, XFA forms, unusual color spaces/transparency, or adversarially large object graphs.

**Required disposition**

1. Keep these cases explicitly unsupported, unresolved, or unqualified until a separate design and fixture matrix exists.
2. Do not let unsupported/unknown required content count as complete merely because it was intentionally skipped.
3. Add a representative malformed/encrypted/tagged/form/signature fixture matrix before claiming general-purpose PDF fidelity.
4. Decide whether the canonical document contract includes PDF catalog semantics such as page labels, structure trees, signatures, and form-level data.

### PIR-13 — P2: Latest branch HEAD is not qualified by the recorded test evidence

The latest repository validation artifact predates the reviewed HEAD and explicitly states that the recorded results are historical pre-commit evidence. The current GitHub combined-status query returned no status records for HEAD b27e78c4f8a4933601b88e9bf4de6e48d0265acd.

The default pytest marker expression excludes slow and server tests. The recorded fast non-server result contains 13 failures, 12 skips, and 79 deselections; the 13 failures are reported as a subset of the approved 16-node baseline. That is useful bounded evidence, but it is not a green suite and it is not a current-HEAD rerun.

**Required remediation**

1. Run the focused tests added/changed by the latest table-row/source-ownership commit.
2. Run the explicitly named fast non-server tier and preserve exact node IDs.
3. Run the all-non-server tier on demand, including slow tests, and record the exact selected population.
4. Run server tests only when their dependencies are available and report them separately.
5. Compare the current failure IDs to the approved baseline using the same selected population where required.
6. Run serial/xdist equivalence only with identical collection sets and marker expressions.
7. Record revision, command, Python/Pytest/xdist versions, collected/executed/passed/failed/skipped/deselected counts, exact failure IDs, raw output hash, and status result.

**Acceptance**

The latest HEAD has reproducible, tier-specific qualification evidence. No aggregate count is described as a full-suite result when markers excluded tests.

Sources:
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/pyproject.toml#L82-L112
- https://github.com/balajit/learning_platform/blob/feat/pdf-extraction-integrity-reconstruction/docs/chatgpt/validation/table-row-integrity-rv08-rv10-validation.md

## 5. Positive findings and work to preserve

- Frozen page/document evidence models and deterministic evidence digests.
- Explicit page geometry and original page identity across independently captured page parts.
- Separate image resource and occurrence identities.
- Archive content addressing, asset digest verification, and atomic directory writes.
- Document facet inventory and typed document-capture fallback.
- OCR admission before default provider construction and page rendering for the configured region-count limit.
- Conservative native-coverage handling: geometric overlap/area is diagnostic and does not prove semantic completeness.
- Shared table observation/reconciliation boundary and explicit per-strategy evidence.
- Source-line inventory, row preservation, and pre_row qualification boundaries.
- Explicit unsupported table outcomes and the no-legacy development decision.
- Approved pytest baseline exceptions and the distinction between implementation checkpoints and independent qualification.

## 6. Recommended remediation sequence

### Gate A — Certification soundness (PIR-01 through PIR-04, PIR-07, PIR-08)

Do not add new extraction features before certification is trustworthy. Close the native census reconciliation, source-flow proof, table/image item-failure propagation, unresolved glyph policy, and OCR-empty semantics.

### Gate B — OCR provenance (PIR-05 and PIR-06)

Correct image-to-region association and establish OCR source identities through canonical emission and archive reload.

### Gate C — Resource safety and archive lifecycle (PIR-09 and PIR-10)

Move declared limits to enforceable admission boundaries, add OCR render-size controls, and persist extraction outcomes independently from successful book assembly.

### Gate D — Reproducibility and scope (PIR-11 and PIR-12)

Pin effective configuration and define the supported PDF feature matrix.

### Gate E — Current-head qualification (PIR-13)

Run the exact current-head test tiers and produce machine-readable manifests. Preserve the approved failure baseline; do not weaken assertions or relabel the tier.

## 7. Final disposition

The implementation is a substantial extraction-evidence foundation, but the current certification logic can overstate integrity because some item-level failures and missing source representations do not participate in the final decision.

**Recommendation: retain the branch implementation as a remediation checkpoint; do not declare PDF extraction integrity/canonical reconstruction independently closed until PIR-01 through PIR-10 are closed with production-path evidence. PIR-11 through PIR-13 remain required reproducibility, scope, and qualification work.**

No production code or tests were changed by this review.
