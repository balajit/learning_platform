# 18 — Pipeline V1 P2: Source Observation Inventory and Terminal Accounting

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P2 is implemented only in the new V1 pipeline. Existing inventory/completeness code is reference material, not code to copy or modify. Recreate only sound accounting ideas against V1 contracts. The objective is evidence-based certification that the canonical output represents captured source content without loss or malformed representation/data; uncertainty and unavailable capabilities must remain explicit rather than being counted as success. 

**Status:** P2 requirements inventory prepared; implementation not started  
**Depends on:** Parts 14–17  
**P2 ownership decision:** the sealed `CaptureArchive` owns source evidence; a single P2-owned V1 inventory/reconciliation contract owns the derived observation index and its integrity findings. The legacy completeness module is reference-only, not a V1 owner.

## 1. Objective

Build a source-derived observation index and declare family-specific accounting units before semantic reconstruction. P2 prevents the pipeline from confusing "we did not recognize it" with "it was not present" and prevents a successful-looking canonical tree from hiding dropped source evidence.

P2 is an integrity substrate, not a second extractor and not a semantic classifier.

## 2. Critical distinction: observations versus terminal accounting units

The archive contains source observations at multiple granularities. A raw text block, line, span, character, word and derived text atom may describe overlapping aspects of the same source content. Image resources and image occurrences have different cardinalities. A table region may produce many logical cells; one source drawing may be grouped into several graphic components; several source atoms may be joined into one canonical paragraph.

Therefore maintain two linked concepts:

1. **Capture observation inventory:** what the capture profile observed (source refs, page, family, capture status). It is derived directly from immutable archive evidence.
2. **Family-specific terminal accounting inventory:** the units that a particular reconciliation contract promises to account for (e.g. source text atoms, image resource and occurrence separately, native link annotations, table-cell ownership units after topology is established).

Do not equate these inventories and do not assume one source observation maps to exactly one canonical node.

`CanonicalDocument.page_element_inventory` is an additional, lightweight construction-progress view. It groups page elements by page and records only `source_id` (the existing `SourceAddress.stable_id`), source `type` and `pending`/`consumed` status. It is owned by `CanonicalDocument` through composition and does not duplicate source evidence. Its source IDs come from the page input's explicit `source_elements` list; this list includes captured page elements that are not otherwise projected by the mapper. The mapper validates that its typed page observations are included and marks only handled elements `consumed`, leaving the rest `pending`. It is not the authoritative capture observation inventory and does not replace family-specific terminal accounting.

The direct mapper's **capture-to-A mapping-fidelity report** is a separate view: it records how observations within the mapper's declared contract are represented in A. It is produced from the same sealed archive observations, not by another PDF extraction. It is not the authoritative capture inventory and is not family-specific terminal accounting. Keep these questions distinct:

- Capture inventory: what did the declared capture profile observe (or fail to observe)?
- Mapping fidelity: how did the direct mapper represent each in-contract observation in A?
- Terminal accounting: how did a specialist/reconciliation family account for its declared terminal units in B?

## 3. Proposed target files

```text
pipeline/v1/inventory/
  # one cohesive P2 boundary initially: observation index, typed references,
  # coverage and the single inventory/reconciliation result contract
```

Do not import or extend legacy `pipeline/document/completeness.py` or its types. Reuse P1 `CaptureArchive`, `SourceAddress`, `CaptureAssetReference`, `FacetStatus`, `ExtractionBinding`'s page-level summary semantics and the existing mapper report where each already owns its concern. There is no existing V1 family-integrity report consumer to extend. P2 therefore owns one narrow typed `InventoryReconciliationResult` contract alongside the `SourceObservationIndex`; this is not a general report framework or a new persistence backend.

## 4. Data flow

1. Read sealed archive only.
2. Enumerate capture observations by family and source reference.
3. Normalize identity representation without changing source refs.
4. Declare family-specific reconciliation units and cardinality rules.
5. Record coverage status for each capability and scope.
6. Make the authoritative capture inventory available at the V1 P2 orchestration boundary. The mapper's separate mapping-fidelity report links only in-contract observations to A; specialists may consume the index but may not redefine it.
7. At each vertical slice, reconcile terminal units to one explicit disposition and canonical target set according to the declared cardinality.

## 5. Proposed family accounting matrix

| Family | Capture observations | Candidate terminal unit | Cardinality rule to qualify |
|---|---|---|---|
| Text | text blocks/lines/spans/chars/words and text atoms | source text atom (contract-defined) | one terminal disposition per atom; many atoms may feed one node; one atom may feed multiple output nodes only through an explicit, non-overlapping split lineage that accounts for the complete atom |
| Image | resource bytes/metadata and page occurrences | resource and occurrence are separate units | one resource may have many occurrences; occurrence must bind resource or explicit missing-resource outcome |
| Drawing/vector | drawing/path observations and paint-order evidence | source drawing or qualified component inventory | grouping/splitting is many-to-many with lineage; no forced 1:1 |
| Table | table candidate, native cell geometry/text, source text atoms | cell-slot and text ownership units after topology is accepted | slots may be empty/merged/unobserved; text atoms assigned once or explicitly unresolved |
| Notation | character/glyph/text atoms, geometry and font evidence | notation token/atom units per approved notation contract | grouping into expression is many-to-many; preserve lexical alternatives |
| Link/outline | annotations, actions, outlines, destinations, page labels | each native item plus each declared endpoint resolution | unresolved/unsupported actions remain accounted for |
| Page/layout | page frames, regions, spatial observations | declared page and region facets | geometry/page role/reading order assessed separately |
| Document metadata | metadata keys, attachments, page labels | supported metadata facets | unavailable and absent are distinct |

The matrix is a starting point. P0/P2 must verify exact existing source families and add no family that capture cannot observe.

## 6. Coverage and disposition semantics

Coverage must distinguish at least:
- observed and checked;
- checked and absent;
- partially observed;
- capture failed;
- capability unsupported;
- capability unavailable;
- not applicable;
- not checked.

A missing table is not a failed table reconstruction if the page was checked and no table candidate was present. A missing image resource is not equivalent to an image-free page if resource extraction failed. A failed page must not be counted as zero observations.

Each terminal accounting item receives exactly one terminal disposition for its declared reconciliation contract. A disposition may point to zero, one or many canonical targets depending on family policy. The target cardinality is explicit; do not impose a universal one-to-one rule. A split must create distinct child IDs with the source atom's complete lineage and stable output discriminators; child ownership must partition the source atom without gaps or overlap unless an explicitly declared duplication operation applies. A merge must retain all contributing parent IDs. One source atom still receives exactly one terminal disposition even when that disposition references multiple outputs.

## 7. Proposed contracts and files

- `SourceObservationIndex`: archive/capture identity, deterministic index digest, source-observation entries and profile-relative facet coverage.
- `SourceObservationEntry`: one addressable source observation, one archive-scoped binary asset, or one non-empty raw-facet collection observation; each has explicit scope and one or more exact archive evidence locations.
- `FacetCoverage`: existing P1 profile policy plus the exact P1 `FacetStatus` and detail at document or physical-page scope.
- `FamilyInventoryDeclaration` and `TerminalAccountingItem`: add only for a family with an approved terminal reconciliation contract; these are not inferred from observation entries.
- `InventoryReconciliationResult`: the single typed P2 report, identifying the archive and index digest and carrying family coverage, identity-resolution findings and (when implemented) terminal-unit dispositions/findings. Do not reuse the legacy `CompletenessReport` type or introduce a generic report base.

Do not create generic `metadata: dict` fields as a shortcut for family-specific ownership.

## 8. Quality gates

- Observation index is reproducible from the same archive and profile.
- Every indexed observation has a resolvable source ref.
- No duplicate stable source identities within their declared scope.
- Capture failures/unavailable capabilities are represented explicitly.
- Resource and occurrence counts are not conflated.
- Text atom accounting does not double-count block/line/word projections; split outputs partition their source atom and retain composite lineage.
- Table empty slots, merged cells and missing geometry are distinct.
- Every terminal unit has exactly one disposition; target cardinality follows family policy.
- Unaccounted, contradictory or duplicate dispositions block the affected capability.
- Reconciliation is based on identity/lineage, not counts or semantic inventory totals.

## 9. Tests

Build property-based tests for stable inventory generation, permutation invariance, duplicate refs, missing refs, cardinality validation and disposition uniqueness. Add fixture assertions for shared image resource/multiple occurrences, repeated text projections, empty/merged table cells, split/join text with stable child IDs and complete multi-parent lineage, and failed page extraction.

## 10. Exit criteria

P2 exits when the authoritative observation inventory can be rebuilt and reverse-resolved from the immutable archive, supported family-specific terminal units and cardinality are documented, and the single P2-owned V1 `InventoryReconciliationResult` reports exact identity-level outcomes. The result is a typed in-memory contract in P2; persistence is deferred. Do not claim integration with a pre-existing V1 completeness consumer, because none exists in `pipeline/v1` today.


## 11. Mapper origins and transformation lineage in terminal accounting

The source observation inventory is created from the sealed capture archive, independently of the mapper. Every canonical element created by the baseline mapper receives a deterministic origin identity and is linked by the mapping-fidelity report to its supporting observation(s). Subsequent stages may split one element into multiple outputs, merge multiple parents into one output, or further transform prior outputs. Each output carries complete ancestry; merge lineage is multi-parent and operation order is retained.

Terminal accounting remains defined by the family-specific terminal unit, not by the number of canonical elements. A split may produce multiple canonical outputs while the source terminal unit still receives one terminal disposition referencing all outputs and the transformation that partitions it. A merge may produce one output supported by multiple source terminal units; each source unit retains its own single terminal disposition pointing to that shared derived output. This prevents both false loss and double counting.

The structured lineage records are authoritative for reconciliation. Encoded composite IDs provide deterministic identity and ancestry compactness; they do not replace source inventory, terminal dispositions, or transformation records.


## 12. Repository-grounded review and design constraints

This review was performed against the P2 branch at the P1 baseline. The following are verified repository facts, not proposed implementation:

- P1's authoritative input is the sealed `CaptureArchive`. Its `CaptureEvidence` currently stores `mapper_input`, document observations, page observations, asset references and document facet outcomes. The archive manifest stores source identity, profile/runtime identity, expected physical page count, one outcome per page and asset references.
- `CaptureProfile` declares required, optional and unsupported facets. `FacetStatus` already distinguishes `observed`, `checked_absent`, `partial`, `capture_failed`, `unsupported`, `unavailable`, `not_applicable` and `not_checked`. P2 must reuse these semantics rather than introduce a competing coverage vocabulary.
- Page-level raw observations are retained separately from the mapper projection input. The mapper adapter verifies the archive and supplies the exact stored mapper input; P2 must not reopen the PDF, invoke PyMuPDF, or reconstruct observations by re-extraction.
- The baseline mapper already emits deterministic observation-to-canonical mapping dispositions and reverse lookup for observations in its declared mapping contract. That mapping-fidelity report is not the P2 observation index and must remain a distinct product.
- `CanonicalDocument.page_element_inventory` is a construction-progress view of page source elements. It is not a capture-wide census, nor a terminal accounting report.
- P1's manifest guarantees one page outcome per physical page, but this is not equivalent to one inventory row per captured observation or one terminal disposition per future family-specific accounting unit.
- The legacy `pipeline/document/completeness.py` contains useful reference semantics, including fail-closed findings, source-atom flow validation, native-census reconciliation, page/facet coverage and asset/provenance checks. Per the 2026-12-08 decision, it is reference material only: do not import, copy wholesale, modify, or preserve its legacy types as V1 dependencies.

The current P1 archive has enough separation to support an archive-derived index, but the capture-family audit below is the evidence boundary. A profile API declaration proves an attempted capture capability, not that a family has item-level source identities or a terminal-unit contract. Do not infer those properties solely from a proposed matrix row or provider API name.

### 12.1 Decisions established before implementation

1. **Observation identity:** reuse P1 `SourceAddress` references wherever they exist and preserve their exact provider-native positions. P1 stable IDs for page, text block/span and native-object records include native collection indices; these are source positions within the exact source/profile/runtime capture, not globally unique IDs. Scope resolution by archive/capture identity plus the exact source reference. Never use worker completion order or incidental index-build order. Raw-only collections without a `SourceAddress` require a separately justified deterministic identity strategy before their members can become individual index entries.
2. **Observation granularity:** index authoritative captured observations, not every overlapping projection (for example block, line, span, character and word views) as independent terminal units. Retain parent/child or projection relationships only where the archived evidence and an approved family contract support them.
3. **Binary assets:** distinguish content-addressed asset identity from page-level resource observations and page occurrences. One asset may be referenced by multiple resource observations and occurrences; these counts and identities must not be collapsed.
4. **Page and document scope:** represent document-scoped observations without fabricating a page number. Page-scoped observations must resolve to a physical page index; printed labels are not page identity.
5. **Coverage:** use the existing facet status vocabulary and preserve the declared profile scope. A family with no observations is only checked-absent when the relevant capability was actually checked; unsupported, unavailable, failed and not-checked are not absence.
6. **Terminal-unit declarations:** define a terminal unit only when a reconciliation contract promises to account for it. Do not prematurely instantiate table-cell, notation-token, graphic-component or semantic text-atom inventories before the corresponding specialist has established the necessary source evidence and topology.
7. **Disposition and lineage:** enforce exactly one terminal disposition per terminal unit. Its target set may be empty, singular or plural only as explicitly permitted by that family's policy. Splits and merges must retain complete parent lineage and stable operation/output identity; counts alone cannot prove reconciliation.
8. **Certification boundary:** incomplete capture, unsupported capability or unaccounted terminal units must remain visible and must not be upgraded to successful representation. Certification is profile- and capability-relative; P2 does not claim that an unsupported family was captured.
9. **Report ownership:** the repository audit found no V1 integrity/completeness package or family-accounting consumer. `BaselineMappingReport` is exclusively mapper-to-A fidelity; `ExtractionCompleteness` is a page-level aggregate; `ExtractionBinding.completeness_report_id`/`completeness_report` are currently unpopulated slots, not an active report contract. The legacy completeness module is excluded. P2 therefore owns one narrow typed `InventoryReconciliationResult` beside the source index in a cohesive `pipeline/v1/inventory` boundary. Do not embed it in `CanonicalDocument`, overload `BaselineMappingReport`, populate the generic `completeness_report` dictionary, or create a second persistence/report backend.

### 12.2 Candidate family matrix — qualification required

The family matrix in §5 is a hypothesis list, not proof that every family is captured by the current profile. Before implementing a family index, produce a capture-family audit mapping:

- exact archive evidence location and shape;
- profile facet/API that produces it;
- source-reference type and uniqueness scope;
- document/page/resource/occurrence scope;
- capture outcome semantics;
- whether it is an observation, a derived projection, or a future terminal unit;
- the first consumer/reconciliation contract that requires it.

Only families with archived evidence enter the authoritative observation index. Families that require specialist interpretation remain candidate terminal-unit declarations until their vertical slice defines a testable accounting contract. In particular, table slots/cells and notation/graphic semantic units are not to be fabricated during P2 merely because the matrix names them.


### 12.4 P1 capture-family audit — verified source facts

**Audit basis:** branch `feat/dev_canonical_model_impl_p2`, P1 baseline commit `1d7ee6ce4c220e7dfb45d462e46bdbfd6b63d296`. Inspected the P1 capture contracts, archive, coordinator, PyMuPDF profile/document/page capture, page-result merge/process supervision, mapper adapter, mapper contracts, CanonicalDocument source models, and the P1 capture tests. This section records what the current producer stores; it does not claim that every optional family has been observed in every PDF.

#### Archive layout and data flow

The sealed `CaptureArchive` has three authoritative parts:

- `manifest.json`: source SHA-256/size, capture identity, pinned profile and runtime, expected physical page count, exactly one `CapturePageOutcome` per zero-based physical page index, unique content-addressed asset references, and the evidence digest.
- `evidence.json`: `CaptureEvidence` containing `mapper_input`, document observations, one page-observation envelope per physical page, archive-level unique asset references, and document facet outcomes.
- `assets/<sha256>`: binary asset payloads, verified against their content digest and manifest reference.

The coordinator stores document facts in `evidence.document_observations` (currently one document-facts dictionary), document facet outcomes in `evidence.document_facets`, and page raw evidence in `evidence.page_observations`. Each page-observation envelope contains the page's raw observations plus its `page_outcome`, facet outcomes and failures. The coordinator creates one such envelope for every ordered page result, including failed or unavailable pages.

The separate `evidence.mapper_input` is a projection for the baseline mapper. Its `pages` list contains only pages for which the page worker returned a `mapper_page`; it also contains a page outcome for every physical page and document-level native records. Consequently, a failed page can have raw evidence in `page_observations` while being absent from `mapper_input.pages`. The mapper adapter verifies the archive and reads only `mapper_input`; it does not expose all raw page observations, document facets or archive asset references. **The P2 index builder must therefore consume the verified `CaptureArchive` evidence, not just `ArchiveToMapperAdapter.to_mapper_input()`.** It must not reopen the PDF or repeat PyMuPDF extraction.

For image payloads, the page worker initially returns asset references and encoded payloads. The coordinator removes the payload bytes from the per-page JSON evidence, decodes and deduplicates them by SHA-256, and stores the bytes in `CaptureArchive.assets`. The page evidence retains per-page asset references; `CaptureEvidence.asset_references` and the manifest contain the unique archive-level references. A content digest identifies bytes, not the resource or occurrence that refers to those bytes.

#### Pinned P1 profile

The current `pymupdf-native-v1` profile declares:

- **Required facets:** `geometry`, `text`.
- **Optional facets:** `metadata`, `navigation`, `page_labels`, `images`, `drawings`, `links`, `annotations`, `widgets`, `texttrace`, `bboxlog`.
- **Unsupported facet policy:** `ocr`.
- **Capture calls:** document metadata, TOC, page labels; page geometry; unsorted rawdict text; image resources and image extraction; drawings; links; annotations; widgets; text trace and bounding-box log.

Raw text is unsorted and unnormalized. The profile's declared API calls are evidence of the pinned capture contract, not proof that each optional method succeeded or that every returned member has an independent source address.

#### Family-by-family evidence and identity audit

| Captured family | Exact archived location and representation | Existing identity and scope | P2 accounting boundary |
|---|---|---|---|
| Document metadata | `document_observations[0].metadata`; also `mapper_input.document_native_objects[kind=document_metadata]`; document facet in `document_facets`. | A document-scoped `SourceAddress`: `page_number=None`, empty `native_position`, stable ID `pymupdf:{document_id}:document:metadata`. A record is emitted even when metadata is empty or the metadata facet failed; the facet status qualifies the payload. | One document-level source observation record. Do not invent field-level terminal units. Do not infer successful metadata capture from the record's presence alone. |
| Document outline / TOC | `document_observations[0].navigation.outline`; on successful `get_toc`, also a `document_outline` record in `mapper_input.document_native_objects`. | One document-scoped `SourceAddress` with stable ID `pymupdf:{document_id}:document:outline`, empty native position. It identifies the outline collection, not each TOC entry. | Treat as one collection-level observation. Individual outline entries have no independent P1 source addresses and are not separate terminal units in this audit. |
| Page labels | `document_observations[0].navigation.page_labels`; status/error is also retained in the navigation facts and document facet outcome. | No `NativeObjectRecord` or `SourceAddress` is created for the label collection or its members. Labels are descriptive labels, not physical page identity. | Preserve as document-scoped raw facet evidence. Do not use a printed label as a page key or create per-label terminal units without a source-address contract. |
| Physical page and geometry | `page_observations[i].geometry`; also `mapper_input.pages[j].geometry` and the resulting canonical `PageRecord`. | Page `SourceAddress` has `element_type=page`, empty native position, and stable ID `pymupdf:{document_id}:{page_number}:page:root`. `SourceAddress.page_number` is one-based physical page number; `PageWorkItem.page_index` and manifest outcomes are zero-based. | The page is the physical scope anchor. Keep page identity/outcome separate from the count of source observations found on that page. Geometry is one page-scoped captured fact, not a semantic region inventory. |
| Native text blocks and spans | Full raw provider output at `page_observations[i].text_rawdict` when retained within the text budget. Mapper projection at `mapper_input.pages[j].text_blocks`; block line geometry is nested in each `CapturedTextBlock`. | Text block IDs encode the rawdict block index. Span IDs encode rawdict block, line and span indices. Both carry page-scoped `SourceAddress` values and appear in `source_elements`. Line geometry has a `line_index` but no independent `SourceAddress`; character details remain nested in rawdict spans and have no independent IDs. | Index existing block/span observations as such. Do not reinterpret blocks as paragraphs or create line/character/word terminal units. A text byte-limit failure can leave a partial facet and failed page outcome without retaining `text_rawdict` or mapper text blocks. |
| Image resources | `mapper_input.pages[j].native_objects[kind=image_resource]`; per-page asset references are in `page_observations[i].asset_references`. | One page-scoped `NativeObjectRecord` per `get_images(full=True)` resource; the stable ID encodes its resource-list index. Payload includes xref, provider resource tuple and optional asset digest. | Resource observation is distinct from its binary asset and from any rendered occurrence. A missing payload/digest does not erase the resource observation; image facet status may be partial. |
| Image occurrences | `mapper_input.pages[j].native_objects[kind=image_occurrence]`, produced from image blocks in rawdict. | One page-scoped record per image block. Its identity encodes an occurrence index; payload retains rawdict `block_index`, dimensions, transform and optional asset digest, with bounds. | Occurrence is distinct from resource. Multiple occurrences/resources may reference one deduplicated asset; do not collapse their identities or count the asset as an occurrence. |
| Binary image assets | `CaptureEvidence.asset_references`, manifest `asset_references`, per-page asset references, and bytes in `CaptureArchive.assets` at `assets/{sha256}`. | Content identity is SHA-256 plus the verified reference metadata/path. It is archive-wide and deliberately deduplicated; it is not a `SourceAddress`. | Inventory assets separately from resource observations and page occurrences. Shared content must not collapse the observations that refer to it. |
| Drawings | `mapper_input.pages[j].native_objects[kind=drawing]`; raw drawing payload and bounds are retained. | One page-scoped `NativeObjectRecord` per captured drawing; stable ID encodes the `get_drawings()` list index. The configured per-page limit can make the facet partial. | A provider drawing record is a captured observation, not a semantic graphic component or diagram topology. Do not create component-level terminal units. |
| Links, annotations and widgets | `mapper_input.pages[j].native_objects` with kinds `link`, `annotation`, `widget`; serialized provider fields and bounds are retained. | One page-scoped record per returned provider item; stable ID encodes that family's returned-list index. | Keep the three families distinct. Empty successful results are checked-absent; missing methods are unsupported; exceptions are capture-failed. Do not infer semantic link/form relationships. |
| Text trace and bounding-box log | `page_observations[i].texttrace` and `page_observations[i].bboxlog` raw JSON-compatible arrays. | No per-entry `SourceAddress` or stable member ID is currently emitted. The facet status applies to the collection. | Preserve and account for the collection-level evidence/status. Do not fabricate item IDs from array position or create per-entry terminal units until a deterministic resolution contract is justified. |
| OCR | No OCR output is captured. The profile declares `ocr` unsupported. | No observation identity exists. The unsupported profile declaration is the capability evidence. | No OCR observation or text-atom terminal inventory in P2. Preserve unsupported capability; OCR remains out of scope. |

#### Existing source identity: what it guarantees and what it does not

- The document ID is `sha256:{source_sha256}`. The capture identity is a separate deterministic digest over source digest/size, archive schema version, profile ID/version, PyMuPDF/MuPDF/Python versions and profile configuration. The archive ID is this capture identity; the manifest ID is the digest of canonical manifest JSON.
- Existing `SourceAddress.stable_id` values are composed from provider, document ID, physical page (when page-scoped), element type and provider-native position. For text and native records, the native position is currently a tuple of indices returned by the corresponding PyMuPDF collection. These are not arbitrary worker-order IDs: the coordinator merges page results in physical page order, and the indices are assigned inside the provider capture operation.
- A source stable ID does **not** include capture identity, profile version or runtime version. The same source and structural position can therefore produce the same `stable_id` in more than one archive. P2 resolution must be archive-scoped (capture identity plus the exact stable source reference), not based on `stable_id` alone across archives.
- `SourceAddress` is frozen but does not itself enforce archive-wide uniqueness or prove that a referenced observation exists in a particular evidence payload. P2 must validate uniqueness in its declared scope and resolve every indexed address back to the exact archived record/path.
- The page work `extraction_id` is `PageWorkItem.work_id` (capture identity, zero-based page index, profile ID/version). It identifies page work, not a text/image/drawing observation.
- Raw-only collections (page labels, texttrace, bboxlog, line geometry and character detail) do not currently have independent `SourceAddress` values. P2 must retain their owning document/page scope and payload location; member-level indexing requires an explicit deterministic identity and duplicate-resolution rule before it can be enabled.

#### Facet coverage: declared policy versus observed outcome

P1 stores document facet outcomes separately in `CaptureEvidence.document_facets` and page facet outcomes inside each `page_observations[i].facets`. The profile policy and the outcome are different facts:

- `observed`: the relevant capture call returned evidence (or geometry was successfully captured).
- `checked_absent`: the relevant call succeeded and returned an empty result. This is the only positive evidence of absence.
- `partial`: capture was incomplete, for example an image extraction/size limit, drawing limit, or text byte budget.
- `capture_failed`: the relevant provider call or page operation raised/failed.
- `unsupported`: the provider method is unavailable or the profile declares the capability unsupported.
- `unavailable`: evidence could not be obtained, including image-only native-text absence (OCR excluded) and worker cancellation/termination outcomes.
- `not_applicable` and `not_checked` are permitted by the `FacetStatus` type, but the audited normal P1 PyMuPDF producer does not currently emit these two statuses. Do not claim that they are already populated runtime outcomes.

A page's `CapturePageOutcome` (`captured`, `failed`, `unavailable`) is not a summary that every optional facet succeeded. Optional-facet partial/failure can coexist with a captured page. Conversely, a required-facet failure can produce a failed page while preserving other raw observations. Image-only pages are a deliberate exception: native text is marked unavailable, but the page can still be captured because OCR is out of scope. Worker-level failure/cancellation produces unavailable/unsupported facet outcomes plus a page-level facet outcome.

The current producer does not emit a normal per-page `ocr` facet result on every successful page; the profile's unsupported declaration is the capability-level statement. P2 coverage must not require an invented OCR observation or infer checked absence from the lack of an OCR result.

#### Family-specific terminal-unit conclusions

This audit establishes observation families and current identity resolution, but it does **not** establish a terminal-unit/disposition contract for every family. In particular:

1. Existing `SourceAddress`-backed records are eligible for the observation index after archive-scoped uniqueness and reverse-resolution validation.
2. The P1 baseline mapping report already records mapping dispositions for the typed mapper-input source references. It is a mapping-fidelity view, not the complete archive observation index and not a new P2 terminal-accounting report.
3. `CanonicalDocument.page_element_inventory` remains construction progress only. `ExtractionCompleteness` currently contains page-level aggregate counts, not family-level identity reconciliation.
4. The inspected `pipeline/v1` package currently contains admission, capture and mapper boundaries; it has no V1 `integrity`/completeness package or family-accounting consumer to extend. The legacy completeness module remains reference-only under the existing decision.
5. Therefore, do not invent semantic terminal units for text lines/characters, image assets, drawing components, outline entries, table slots, notation tokens or graphic components. Preserve the source observations and facet coverage first. A terminal-unit declaration requires a concrete V1 consumer/reconciliation contract, explicit cardinality, and source lineage; if no existing V1 consumer can satisfy the requirement, record that as a design decision for P2-R10 rather than silently creating a parallel report hierarchy.

#### Test/fixture evidence and gaps

The existing 18-page `AP_Physics_1_Review2.pdf` capture test verifies all 18 physical page outcomes and mapped page records, source-reference set equality for the mapper's declared source references, image resource/occurrence presence on pages 3, 10 and 15, text on page 6, and a drawing on page 8. Other P1 tests use generated PDFs to exercise text, image, image-only, drawing and resource-limit behavior. These tests demonstrate those exercised paths; they do not establish that links, annotations, widgets, texttrace, bboxlog, navigation or page labels are present in that representative PDF or have full family-specific identity/reconciliation coverage. Those families need focused fixtures/behavioral assertions if they are brought into P2's indexed or terminal-accounting contract.

**Audit conclusion:** P1 captures a broader set of raw evidence than the mapper projection exposes. The observation index must be archive-derived, archive-scoped, and explicit about the difference between item-addressable records, collection-level raw evidence, page outcomes, facet coverage and deduplicated binary assets. The current audit is sufficient to constrain the index design; it is not yet evidence that P2-R01/R02/R05/R06 implementation or qualification is complete.


### 12.5 Report ownership — decision resolved

**Decision:** source evidence remains owned by the sealed `CaptureArchive`. The P2-derived observation index is owned by one cohesive V1 inventory boundary. That boundary also owns the one typed `InventoryReconciliationResult` contract for reporting index integrity and, when the family contracts are implemented, terminal-accounting outcomes. It is the only P2 report contract; do not introduce a generic reporting framework, report registry, persistence backend or parallel hierarchy.

This corrects the original §3/§7 assumption that an existing V1 completeness path can be extended:

- The current `pipeline/v1` tree has admission, capture and mapper boundaries; it has no V1 `integrity` or completeness package and no existing family-accounting report consumer.
- `BaselineMappingReport` is already a real, typed V1 report, but its contract is deliberately narrower: it records how the baseline mapper handled observations in its declared mapper-input contract and provides reverse lookup to canonical A. It cannot represent raw-only page/document facets, archive-level assets or all failed-page evidence. Do not expand it into the capture census.
- `ExtractionCompleteness` and `ExtractionPageBinding` are embedded in `CanonicalDocument.metadata.extraction` and currently summarize page-level extraction counts/status. They are not source-identity reconciliation.
- `ExtractionBinding.completeness_report_id` and `completeness_report` are model fields, not an implemented V1 report writer/reader or consumer. The latter is an untyped dictionary and must not become a shortcut for the P2 contract.
- The legacy `pipeline/document/completeness.py` remains reference-only under the 2026-12-08 decision. No import, copy, or dependency is introduced.

**Ownership split:**

1. `CaptureArchive`: immutable source facts, P1 capture outcomes/facets, exact mapper projection and binary assets. It is the only source of truth for the P2 builder.
2. `SourceObservationIndex`: deterministic derived read model, rebuilt from a verified archive; it owns no new source facts and is not a report.
3. `InventoryReconciliationResult`: the single typed P2 result, owned by the V1 inventory boundary. It identifies `archive_id` and `index_sha256`, carries profile-relative coverage and identity-resolution findings, and later carries only the terminal-unit outcomes whose family contracts have been approved. It is an in-memory serializable contract in P2; persistence and application-level consumption remain deferred.
4. `BaselineMappingReport`: remains independently owned by the mapper and answers only capture-to-A mapping fidelity.
5. `CanonicalDocument.metadata.extraction`: retains the compact page-level extraction binding/summary. P2 does not embed its index or report there.

No existing V1 consumer is being retrofitted. The P2 orchestration boundary is the first consumer and must explicitly pass the index to whichever P2 mapper/specialist stage requires it. Its concrete entry point will be identified from the implementation call graph; this design does not invent a function name now.

### 12.6 Frozen minimal archive-scoped observation identity and resolution contract

This contract freezes identity and resolution without freezing speculative terminal-unit semantics.

#### Identity scope and key forms

The identity namespace is one verified archive:

- `archive_id` is `CaptureArchive.archive_id`, which is P1's deterministic `capture_identity` over source digest/size, capture schema, profile ID/version/configuration and runtime versions.
- `manifest_id` is retained as archive provenance/integrity metadata, not substituted for `archive_id` in observation identity. It is a digest of the manifest representation.
- The index is reproducible for the same verified archive. Its `index_sha256` is computed from canonical serialization of the archive ID, sorted entries and sorted coverage records, excluding the digest field itself.
- The frozen digest formula excludes `findings`. Consequently, archive-bound `verify_index` must rebuild the expected index and compare the complete typed result, including findings; digest self-consistency alone does not prove inventory completeness or findings integrity.
- Identity is archive-scoped. Two archives may legitimately contain the same source and same `SourceAddress.stable_id`; that is not a duplicate across archives.

Each entry uses exactly one of these reference forms:

| Reference form | Composite identity key | Use |
|---|---|---|
| Existing source address | `(archive_id, "source", SourceAddress.stable_id)` | Page, text block/span, document metadata/outline and typed page-native observations already represented by P1 `SourceAddress`. Store the exact frozen `SourceAddress`; do not rewrite or regenerate its stable ID. |
| Archive binary asset | `(archive_id, "asset", CaptureAssetReference.sha256)` | One deduplicated binary payload in `CaptureArchive.assets`. Store the exact verified `CaptureAssetReference`. Asset identity is content identity, not page/resource/occurrence identity. |
| Raw facet collection | `(archive_id, "facet", scope, facet_name)` | A non-empty raw-only collection whose members have no P1 `SourceAddress` (currently page labels, texttrace and bboxlog). This identifies the collection at document or physical-page scope, never an individual member. |

The family is a typed classification derived from the known P1 record kind/facet; it is not an identity component that can override a source reference. A collection-level facet entry is emitted only when archived collection evidence is present and non-empty. An empty successful collection is represented by `checked_absent` coverage, not a fabricated observation row. The raw `text_rawdict` is backing evidence for the typed block/span observations; it is not indexed again as a second overlapping text collection. Line geometry and character details remain nested evidence, not independently identified observations.

#### Scope

- Document scope is explicit and has no page number.
- Page scope uses the one-based physical `SourceAddress.page_number`; where referring to manifest/page-work data, convert its zero-based `page_index` by `page_number = page_index + 1`. Printed page labels never participate in identity.
- Asset scope is archive-wide. A shared asset has one asset entry even if several page resources/occurrences refer to it.
- A resource observation and an occurrence observation each retain their own `SourceAddress` and page scope, even when both refer to the same asset digest.
- Page outcomes are not observation entries. They remain the manifest's one-per-physical-page capture outcome and are joined to page-scoped facet coverage.

#### Evidence resolution

Every entry must contain one or more exact evidence locations relative to the sealed archive. The implementation may represent these as typed archive section plus JSON Pointer/path segments, but the resolution behavior is fixed:

1. For a source-address entry, locate the exact enclosing typed archived record carrying that `SourceAddress` in `evidence.mapper_input`; the identity location points to the record itself (for example, `/pages/0/text_blocks/0`), not merely its nested `source_address` field. Verify the full address equality, including provider, document ID, physical page, element type, native position and stable ID. An item in `source_elements` is a reference alias, not a substitute for the typed record; every typed non-page page observation must have exactly one alias, and every alias must resolve to exactly one typed record. For raw text blocks/spans, also resolve the corresponding provider-native block/line/span position into `evidence.page_observations[*].text_rawdict` when that raw payload is retained. A raw-payload location is supporting evidence; the typed record's address remains the identity anchor.
2. For an asset entry, resolve the exact `CaptureAssetReference` through the manifest/evidence asset-reference sets to `CaptureArchive.assets`; verify digest, relative path, byte size and media type metadata against the supplied asset and its bytes. Duplicate archive payload entries for the same digest are invalid and must be rejected before any digest-keyed lookup can collapse them. Do not resolve an asset by a page resource index.
3. For a raw-facet collection entry, resolve the document/page scope and facet name to the exact archived collection path in `document_observations` or `page_observations`; verify the collection exists and is non-empty. Do not create member IDs from array positions.
4. Multiple locations may describe the same source observation (for example raw document facts and the mapper's typed native record). They are aliases/supporting evidence for one identity, not separate observations. The index records the locations together under the same entry. When raw document facts are retained, the resolver validates them against the payload of that exact typed-record location; a separate collection scan is not a substitute for declaring and resolving the typed record.
5. Every location must resolve to exactly one expected archived value. Missing or ambiguous resolution, a scope mismatch, a mismatched source address, or a duplicate composite key fails index construction/validation closed.

The archive's own `verify()` currently validates manifest/evidence digests and asset references; it does not validate every embedded `SourceAddress` against all mapper/raw evidence. P2 must add this index-level reverse-resolution validation without changing P1 capture or reopening the PDF.

#### Coverage is separate from observation identity

The index carries facet coverage separately from observation entries. A coverage key is `(archive_id, scope, facet_name)`, with the P1 profile policy (required/optional/unsupported), exact P1 `FacetStatus`, and detail. Document facet outcomes come from `CaptureEvidence.document_facets`; page facet outcomes come from each page-observation envelope. Profile-level unsupported declarations such as OCR remain visible even where P1 does not emit a repeated per-page outcome.

An empty collection is `checked_absent` only when its matching capture call succeeded. A missing facet outcome is not silently converted to `checked_absent`; it is an index/coverage integrity finding unless P1 explicitly records `not_checked`. A retained non-empty raw collection is compatible only with `observed` or `partial` (or a missing outcome that is separately reported as an integrity finding); it conflicts with `checked_absent`, `capture_failed`, `unsupported`, `unavailable`, `not_applicable` and `not_checked`. Page outcome status does not override individual facet outcomes. No new coverage status vocabulary is introduced.

#### Deterministic ordering and uniqueness

- Sort entries by reference form, document/page/archive scope, family and composite identity key; sort each entry's evidence locations by canonical path.
- Sort coverage by scope and facet name.
- Reject duplicate source-address keys within one archive, duplicate facet-collection keys, and conflicting duplicate asset references. Identical asset bytes remain one archive-level asset by P1 design.
- Do not derive identity from dictionary order, index enumeration order, retries/attempt numbers, worker completion order, or printed labels. Provider-native indices already embedded in P1 `SourceAddress.native_position` remain valid parts of that captured source address.
- Do not require cross-archive uniqueness of `SourceAddress.stable_id`; callers must carry `archive_id` with every reference.

#### Explicitly excluded from the frozen identity contract

No per-member identity is created for page-label entries, outline entries, texttrace entries, bboxlog entries, text lines, characters, or rawdict nested character details. No identity is created for future table cells, notation tokens, graphic components, semantic regions or OCR text. A future contract may add member-level references only when P1 or an authorized specialist emits stable evidence coordinates and the family contract defines duplicate handling and lineage. Such additions must preserve the composite archive-scoped identity rule above.

### 12.7 Proposed file layout is non-binding

The paths in §3 are initial design candidates, not approved mandatory module boundaries. Implementation must first identify the smallest coherent location within the existing `pipeline/v1/` packages and inspect the V1 integrity/report contracts and consumers. Add a new package only if a distinct responsibility and dependency boundary justify it. Avoid splitting a small cohesive implementation across multiple modules to match the proposed file list.

## 13. P2 requirements inventory and completion ledger

This is the authoritative P2 implementation inventory. Requirement provenance is explicit; review recommendations are not silently promoted to original requirements. All implementation criteria begin as `NOT_STARTED`. Status must change only with repository changes and the evidence required by `AGENTS.md`.

| ID | Requirement and provenance | Atomic acceptance criteria | Required evidence | Status |
|---|---|---|---|---|
| P2-R01 | Build the capture observation inventory from immutable P1 evidence. **ORIGINAL_REQUIREMENT** (§1, §4) and **EXISTING_DECISION** (single sealed archive; no second extractor). | R01.1 Read and verify the sealed archive as the sole source. R01.2 Enumerate every in-scope archived observation in the families actually emitted by the selected profile. R01.3 Preserve the exact source reference and owning scope. R01.4 Include document-level observations, page-level observations and asset/resource/occurrence observations where archived. R01.5 Do not reopen the PDF or call provider extraction APIs. | Archive-to-index integration tests using real sealed archives; assertions against independently inspected fixture evidence; a guard proving no extraction/reopen path is used. | IMPLEMENTED |
| P2-R02 | Establish stable, resolvable observation identity. **DERIVED_REQUIREMENT** from identity-level reconciliation and §8. | R02.1 Freeze the composite identity and reference forms in §12.6. R02.2 Resolve every entry to the exact archived evidence location(s), verifying the stored `SourceAddress`/asset/facet scope against the record. R02.3 Reject duplicate source-address identities within one archive, duplicate asset identities with conflicting references, and duplicate collection identities. R02.4 Reject dangling, missing or ambiguous evidence locations. R02.5 Allow the same `SourceAddress.stable_id` in different archives; never use it alone as a cross-archive key. Keep document/page scope explicit and do not use printed labels, index-builder order or worker completion order as identity. | Deterministic fixture tests for duplicate, missing and ambiguous refs; reverse resolution tests; multi-page identity collision tests. | IMPLEMENTED |
| P2-R03 | Make index generation reproducible. **ORIGINAL_REQUIREMENT** (§8). | R03.1 Same archive/profile yields the same canonical index representation and stable index identity. R03.2 Input enumeration/permutation does not change the result where source identity defines order. R03.3 Worker completion order and incidental dictionary/list order do not affect identities. | Repeat-build and 64 generated nested mapping-key permutations against a fixed archive; stable evidence digest, index digest and serialized output assertions. | IMPLEMENTED |
| P2-R04 | Preserve observation versus projection versus terminal-unit distinctions. **ORIGINAL_REQUIREMENT** (§2) and **EXISTING_DECISION** (A mapping-fidelity and page-element inventory are separate views). | R04.1 Do not treat overlapping block/line/span/character/word projections as independent terminal units by default. R04.2 Keep capture inventory independent of mapping-fidelity report. R04.3 Keep `page_element_inventory` as construction progress only. R04.4 Do not infer a one-to-one observation-to-node relationship. | Tests with repeated/overlapping text projections and multiple observations mapping to one/many canonical elements; contract tests proving the three views remain distinct. | IN_PROGRESS |
| P2-R05 | Declare family-specific terminal accounting units and cardinality only where a reconciliation contract exists. **ORIGINAL_REQUIREMENT** (§2, §5–7). | R05.1 Audit exact captured families against profile and archive evidence, including whether each family has item-level identity or only collection-level raw evidence. R05.2 For each implemented family, define scope, terminal-unit kind, source lineage and cardinality policy. R05.3 Keep unsupported/not-yet-specialized families out of the executable terminal inventory. R05.4 Explicitly distinguish image resource, resource observation and page occurrence. R05.5 Distinguish table slots/cells and semantic notation/graphic units only when their specialist contract establishes them. | Capture-family audit; family-specific contract tests; fixtures for shared image resources/multiple occurrences and any family actually enabled. | IN_PROGRESS |
| P2-R06 | Preserve profile-relative coverage semantics. **ORIGINAL_REQUIREMENT** (§6) and **EXISTING_DECISION** (P1 `FacetStatus`). | R06.1 Reuse P1's existing facet status vocabulary. R06.2 Distinguish all eight contract statuses and document which statuses the current P1 producer actually emits versus merely permits. R06.3 Never infer absence from an empty collection when the capability was not checked or failed; profile declaration and the matching scoped facet outcome must both be considered. R06.4 Preserve document/page scope and profile applicability. | Tests for every status and for empty-versus-absent, failed-versus-empty, unsupported-versus-absent distinctions. | IN_PROGRESS |
| P2-R07 | Assign exactly one terminal disposition per declared terminal unit. **ORIGINAL_REQUIREMENT** (§6–8). | R07.1 Reject missing dispositions. R07.2 Reject duplicate or contradictory dispositions. R07.3 Validate target cardinality against family policy, including explicit zero-target outcomes. R07.4 Keep exclusion, unsupported, failed, unresolved and not-applicable outcomes explicit. | Property-based uniqueness/cardinality tests; negative tests for missing, duplicate and contradictory dispositions. | NOT_STARTED |
| P2-R08 | Preserve complete split/merge lineage through terminal accounting. **ORIGINAL_REQUIREMENT** (§6, §11). | R08.1 Split outputs have stable distinct identities and complete source ancestry. R08.2 Split ownership partitions the source unit without gaps/overlap unless a declared duplication operation permits it. R08.3 Merge outputs retain every contributing parent. R08.4 A source terminal unit still receives one disposition even when it references multiple targets. R08.5 Multiple source units may point to one merged target without collapsing their independent dispositions. | Split/join fixtures with independently known expected ownership; stable-ID tests; multi-parent merge lineage tests; invalid overlap/gap tests. | NOT_STARTED |
| P2-R09 | Reconcile by identity and lineage and fail closed on integrity defects. **ORIGINAL_REQUIREMENT** (§8) and **DERIVED_REQUIREMENT** (certification must not conceal dropped evidence). | R09.1 Reconcile each terminal unit to its disposition and target set. R09.2 Detect unaccounted, contradictory, duplicate and dangling references. R09.3 Block the affected capability on integrity violations. R09.4 Do not use aggregate counts or semantic inventory totals as proof of identity-level reconciliation. R09.5 Keep partial/unsupported capability results visible rather than reporting whole-document success. | End-to-end reconciliation tests with known-good and intentionally corrupted inventories; findings and capability status assertions. | NOT_STARTED |
| P2-R10 | Integrate with the existing V1 integrity/report path without a parallel report system. **ORIGINAL_REQUIREMENT** (§3, §7, §10) and **DERIVED_REQUIREMENT** (single source of truth). | R10.1 Confirmed no existing V1 family-integrity report consumer exists; do not claim integration with one. R10.2 Define one narrow typed `InventoryReconciliationResult` owned by the cohesive V1 inventory boundary and wire it only to the actual P2 orchestration boundary. R10.3 Keep legacy `pipeline/document/` untouched and do not import legacy completeness types. R10.4 Keep `BaselineMappingReport`, page-level `ExtractionCompleteness`, and P2 inventory findings separate; do not populate `ExtractionBinding.completeness_report` or introduce generic metadata dictionaries. | Consumer trace; contract/schema tests; consumer trace to the actual P2 orchestration boundary; contract/schema tests; integration test through that P2 boundary (not a nonexistent pre-existing report consumer). | IN_PROGRESS |
| P2-R11 | Qualify behavior with meaningful tests. **ORIGINAL_REQUIREMENT** (§9) and **EXISTING_DECISION** (`AGENTS.md` §4.3). | R11.1 Property-test stable generation, permutation invariance, duplicate/missing refs, cardinality and disposition uniqueness. R11.2 Test the family cardinalities supported by actual captured fixtures. R11.3 Test failed page capture and partial/unsupported facets. R11.4 Test archive reload before indexing. R11.5 Assert observable inventory and reconciliation outcomes, not only model construction or helper calls. | Unit, contract, archive integration and end-to-end behavioral test results; exact commands and actual exit statuses recorded by the designated executor. | IN_PROGRESS |
| P2-R12 | Define bounded scope and explicit deferrals. **EXISTING_DECISION** (two-document architecture, P2 V1-only scope, design-evolution discipline) and **DERIVED_REQUIREMENT** (prevent speculative inventory expansion). | R12.1 Do not modify legacy pipeline. R12.2 Do not change P1 capture semantics absent a demonstrated P2 blocker and owner authorization. R12.3 Do not implement specialist semantic classification/reconstruction in P2. R12.4 Do not create terminal units for families not yet captured or contractually reconciled. R12.5 Record material deferrals with observable reconsideration triggers. | Changed-file review and scope ledger; explicit deferred-items list in this design. | IMPLEMENTED |

### 13.1 Dependency and execution order

1. **Repository audit first:** complete the capture-family audit for P1 archive evidence, source refs, scopes and P1 facet semantics (P2-R01, R02, R05, R06).
2. **Identity and inventory contract:** define the minimal stable observation-index representation and deterministic builder/validator (P2-R02, R03, R04).
3. **Terminal contract:** declare only the family-specific terminal units justified by currently approved reconciliation behavior; specify cardinality and lineage (P2-R05, R07, R08).
4. **Reconciliation/report ownership:** implement the P2-owned `InventoryReconciliationResult` as the single V1 report contract; no pre-existing V1 consumer is assumed (P2-R09, R10).
5. **Behavioral qualification:** test real archive reload → inventory → terminal accounting → reconciliation outcomes (P2-R11).
6. **Scope reconciliation:** verify no legacy or speculative specialist work entered P2 (P2-R12).

P2-R01/R02/R05/R06 are prerequisites for freezing the observation-index schema. P2-R07/R08 depend on family declarations. P2-R09/R10 depend on stable identity and terminal contracts. Tests should be added alongside each behavior, with the workflow suite completed before phase exit.

### 13.2 Explicit deferrals and triggers

| Deferred item | Why it is deferred | Reconsider when |
|---|---|---|
| Table cell-slot terminal inventory | P2 must not invent topology or cell ownership before a table specialist establishes it. | The table vertical slice defines accepted topology, merged/empty-slot semantics and text ownership. |
| Notation token/expression inventory | Semantic grouping and alternatives belong to the notation specialist contract. | A notation vertical slice defines token identity, geometry and grouping/alternative semantics. |
| Drawing/graphic component inventory | A drawing observation is not automatically a semantic component. | A graphics specialist demonstrates a concrete grouping/splitting contract. |
| Page regions, reading order and cross-page semantic relationships | These are later specialist/document-context concerns; P1 explicitly leaves reading order not established. | The relevant P4/P5 slice defines observable region and relationship outcomes. |
| OCR and image-only text atoms | OCR is explicitly out of scope. | A separately authorized OCR phase changes the scope. |
| New persistence/report backend | No current P2 requirement demonstrates a need for a second report system. | Existing V1 report consumers cannot satisfy a demonstrated requirement and an owner-approved design establishes the boundary. |
| Family-specific terminal dispositions and split/merge lineage (P2-R07–R09) | The P1 capture-family audit establishes observation identities, but no current family has an approved terminal-unit/cardinality contract against specialized CanonicalDocument B. A generic accounting engine or invented terminal units would violate §12.1.6 and the design-evolution constraint. | The first P4 specialist vertical slice defines a concrete source terminal unit, target cardinality, and stable split/merge lineage contract; implement only that family contract, then extend as demonstrated. These requirements remain unimplemented and do not satisfy the P2 exit gate. |

### 13.3 P2 phase exit gate

P2 may be marked complete only when P2-R01 through P2-R11 are VERIFIED with repository and runtime evidence, and P2-R12 scope compliance is VERIFIED. A requirement may be DEFERRED or OUT_OF_SCOPE only through an explicit owner-approved decision; it must not be silently counted as complete.

The phase report must distinguish:
- inventory and terminal-unit contracts authored versus implemented;
- unit/property/contract tests versus archive integration and end-to-end behavioral tests;
- test execution by Luna versus tests merely authored or collected;
- supported families versus families explicitly not captured, unsupported or deferred;
- capability-level reconciliation success versus any broader document certification claim.

**Current inventory status:** P2-R01 through R03 remain `IMPLEMENTED` as implementation artifacts. R03 now has a generated property-style test covering 64 nested JSON mapping-key permutations and asserts archive evidence digest, index digest and complete serialized index invariance; provider-native list positions and JSON-pointer paths remain intentionally identity-bearing and are not permuted as if they were incidental. The source index resolves each source identity to its enclosing typed mapper record, validates record ownership against physical page scope and family, retains `source_elements` as a reference alias with exact typed-record cardinality, rejects duplicate archive asset identities at both archive verification and the P2 boundary, and verifies a complete archive-derived rebuild including findings. The owner-scope regression tests are authored but await execution. The frozen digest still excludes findings; archive-bound verification compares the full rebuilt result. R04 remains `IN_PROGRESS`: new archive-to-mapper behavioral coverage compares the capture index, baseline mapping-fidelity report and page-element construction inventory using repeated text projections. The current baseline mapper does not produce many-to-many target relationships; that criterion remains open for the specialist B contract rather than being simulated with a seam-only test. R05 remains `IN_PROGRESS`: an archive-reload family fixture now exercises zero, one, two and four page-occurrence observations against one image-resource observation and one shared binary asset. This qualifies the existing identity/cardinality distinction, not a family terminal-disposition contract; the P1 audit still establishes no approved terminal-unit policy. R06 remains `IN_PROGRESS`. R11 remains `IN_PROGRESS`: archive reload now batch-resolves every entry, and the real generated-PDF and representative 18-page workflows assert source identities against mapper outputs and resolve all indexed evidence families. These tests are authored and await Luna's execution. A narrow typed `InventoryReconciliationResult` and reconciliation entry point are present, but no outer V1 pipeline orchestration consumer exists yet, so P2-R10 remains `IN_PROGRESS`. P2-R07, R08 and R09 remain `NOT_STARTED` because the P1 audit found no approved family-specific terminal-unit/cardinality contract; they must be implemented when a specialist establishes that contract and are not counted as complete for the P2 exit gate. P2-R12 is `IMPLEMENTED`: the changes remain within the P2 inventory and its tests, with one narrowly scoped archive-integrity guard rejecting malformed duplicate asset payloads; no valid P1 capture behavior, legacy completeness code, CanonicalDocument model or deferred specialist family was changed.
