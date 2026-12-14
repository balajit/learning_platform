# 18 — Pipeline V1 P2: Source Observation Inventory and Terminal Accounting

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P2 is implemented only in the new V1 pipeline. Existing inventory/completeness code is reference material, not code to copy or modify. Recreate only sound accounting ideas against V1 contracts. The objective is evidence-based certification that the canonical output represents captured source content without loss or malformed representation/data; uncertainty and unavailable capabilities must remain explicit rather than being counted as success. 

**Status:** P2 source-observation substrate and partial-failure archive path are qualified by post-change focused and full CI-equivalent host tests. Hosted CI remains deferred to the performance-optimization phase by owner decision.

**Depends on:** Parts 14–17  
**P2 ownership decision:** the sealed `CaptureArchive` owns source evidence; a single P2-owned V1 inventory/reconciliation contract owns the derived observation index and its integrity findings. The legacy completeness module is reference-only, not a V1 owner.

## 1. Objective

Build a deterministic, archive-derived observation index that answers what the selected capture profile actually observed, where each observation resolves, and which facets were observed, absent, partial, failed, unsupported or unavailable. P2 prevents the pipeline from confusing "we did not recognize it" with "it was not present" and prevents later specialists from silently losing source evidence.

P2 is an integrity substrate, not a second extractor, semantic classifier or family reconstruction engine. It records source observations and capture-level identity distinctions. A specialist defines its terminal accounting units only when it has enough evidence and topology to make that definition testable; that work belongs to P4.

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
4. Record capture-family evidence, identity scope and whether the archive contains item-addressable records, collection-level evidence, or deduplicated assets. Do not declare semantic terminal units here.
5. Record coverage status for each capability and scope.
6. Make the authoritative capture inventory available through the P2 inventory contract. The mapper's separate mapping-fidelity report links only in-contract observations to A; specialists may consume the index but may not redefine it.
7. P4 specialists declare their own terminal units, cardinality, dispositions and lineage, then contribute qualified results to B for direct reconciliation against A.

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

The matrix is a starting point for capture-family discovery, not an instruction to implement terminal accounting in P2. P0/P2 verify exact existing source families and add no family that capture cannot observe. The specialist that first consumes a family owns the terminal-unit definition and its cardinality policy in P4.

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

The following disposition semantics are the cross-family design invariant for P4; they are not an executable P2 terminal-accounting contract. Once a P4 specialist declares a terminal unit, that item receives exactly one terminal disposition for its declared reconciliation contract. A disposition may point to zero, one or many canonical targets depending on family policy. The target cardinality is explicit; do not impose a universal one-to-one rule. A split must create distinct child IDs with the source atom's complete lineage and stable output discriminators; child ownership must partition the source atom without gaps or overlap unless an explicitly declared duplication operation applies. A merge must retain all contributing parent IDs. One source atom still receives exactly one terminal disposition even when that disposition references multiple outputs.

## 7. Proposed contracts and files

- `SourceObservationIndex`: archive/capture identity, deterministic index digest, source-observation entries and profile-relative facet coverage.
- `SourceObservationEntry`: one addressable source observation, one archive-scoped binary asset, or one non-empty raw-facet collection observation; each has explicit scope and one or more exact archive evidence locations.
- `FacetCoverage`: existing P1 profile policy plus the exact P1 `FacetStatus` and detail at document or physical-page scope.
- Family terminal-unit declarations and terminal-accounting items are P4-owned specialist artifacts. Add them only when the corresponding specialist has an approved, testable family reconciliation contract; they are not part of the P2 source-observation index.
- `InventoryReconciliationResult`: the single typed P2 report, identifying the archive and index digest and carrying profile-relative coverage and source-index identity-resolution findings. P4 specialist artifacts own family terminal-unit dispositions and their A-to-B reconciliation; do not turn the P2 index/report into a generic family-accounting engine. Do not reuse the legacy `CompletenessReport` type or introduce a generic report base.

Do not create generic `metadata: dict` fields as a shortcut for family-specific ownership.

## 8. Quality gates

- Observation index is reproducible from the same archive and profile.
- Every indexed observation has a resolvable source ref.
- No duplicate stable source identities within their declared scope.
- Capture failures/unavailable capabilities are represented explicitly.
- Resource and occurrence counts are not conflated.
- Capture observations have unique, archive-scoped identities and exact reverse-resolvable evidence locations.
- Capture failures and unavailable/unsupported facets remain explicit and profile-relative.
- Resource observations, page occurrences and deduplicated binary assets remain distinct.

Exactly-one terminal disposition, family target cardinality, split/merge lineage and identity-level A-to-B reconciliation are P4 specialist gates; they are not P2 inventory-index gates.

## 9. Tests

Build generated/property-style tests for stable inventory generation, permutation invariance, duplicate refs, missing refs, archive reload, profile coverage and fail-closed reverse resolution. Keep capture-level fixtures for resource/occurrence/asset identity distinctions, repeated text projections and failed page extraction. Specialist-dependent tests for terminal-unit cardinality, empty/merged table slots, split/join ownership, exactly-one dispositions and multi-parent lineage belong to the relevant P4 family slice.

## 10. Exit criteria

P2 exits when the authoritative observation inventory can be rebuilt and reverse-resolved from the immutable archive; profile-relative coverage is correct; capture observations remain distinct from mapper fidelity and construction progress; and the single P2-owned V1 `InventoryReconciliationResult` reports exact index/identity integrity outcomes. P2 does not wait for semantic terminal units or specialist output reconciliation. Those requirements are explicitly transferred to P4 and remain mandatory there. The result is a typed in-memory contract in P2; persistence is deferred. Do not claim integration with a pre-existing V1 completeness consumer, because none exists in `pipeline/v1` today.


## 11. Mapper origins and transformation lineage in terminal accounting

> **Phase ownership:** the rules below constrain P4 specialist transformation contracts. P2 preserves the source observations and baseline mapping-fidelity boundary; it does not implement specialist split/merge outputs, terminal dispositions or A-to-B lineage reconciliation. Part 20 owns their implementation and qualification.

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
| Image resources | `mapper_input.pages[j].native_objects[kind=image_resource]` for mapping-eligible pages; `page_observations[i].native_objects` for failed pages with independently retained native records. Per-page asset references are in `page_observations[i].asset_references`. | One page-scoped `NativeObjectRecord` per `get_images(full=True)` resource; the stable ID encodes its resource-list index. Payload includes xref, provider resource tuple and optional asset digest. | Resource observation is distinct from its binary asset and from any rendered occurrence. A missing payload/digest does not erase the resource observation; image facet status may be partial. |
| Image occurrences | `mapper_input.pages[j].native_objects[kind=image_occurrence]` for mapping-eligible pages; `page_observations[i].native_objects` for failed pages with independently retained native records. | One page-scoped record per image block. Its identity encodes an occurrence index; payload retains rawdict `block_index`, dimensions, transform and optional asset digest, with bounds. | Occurrence is distinct from resource. Multiple occurrences/resources may reference one deduplicated asset; do not collapse their identities or count the asset as an occurrence. |
| Binary image assets | `CaptureEvidence.asset_references`, manifest `asset_references`, per-page asset references, and bytes in `CaptureArchive.assets` at `assets/{sha256}`. | Content identity is SHA-256 plus the verified reference metadata/path. It is archive-wide and deliberately deduplicated; it is not a `SourceAddress`. | Inventory assets separately from resource observations and page occurrences. Shared content must not collapse the observations that refer to it. |
| Drawings | `mapper_input.pages[j].native_objects[kind=drawing]` for mapping-eligible pages; `page_observations[i].native_objects` for failed pages with independently retained native records. Raw drawing payload and bounds are retained. | One page-scoped `NativeObjectRecord` per captured drawing; stable ID encodes the `get_drawings()` list index. The configured per-page limit can make the facet partial. | A provider drawing record is a captured observation, not a semantic graphic component or diagram topology. Do not create component-level terminal units. |
| Links, annotations and widgets | `mapper_input.pages[j].native_objects` for mapping-eligible pages; `page_observations[i].native_objects` for failed pages with independently retained native records. Serialized provider fields and bounds are retained. | One page-scoped record per returned provider item; stable ID encodes that family's returned-list index. | Keep the three families distinct. Empty successful results are checked-absent; missing methods are unsupported; exceptions are capture-failed. Do not infer semantic link/form relationships. |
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
| Facet collection | `(archive_id, "facet", scope, facet_name)` | A non-empty archived collection whose members do not have individual P1 `SourceAddress` identities (currently document page labels/layout lists and page texttrace, bboxlog and table-attempt collections). This identifies the collection at document or physical-page scope, never an individual member. |

The family is a typed classification derived from the known P1 record kind/facet; it is not an identity component that can override a source reference. A collection-level facet entry is emitted only when archived collection evidence is present and non-empty. An empty successful collection is represented by `checked_absent` coverage, not a fabricated observation row. The raw `text_rawdict` is backing evidence for the typed block/span observations; it is not indexed again as a second overlapping text collection. Line geometry and character details remain nested evidence, not independently identified observations.

#### Scope

- Document scope is explicit and has no page number.
- Page scope uses the one-based physical `SourceAddress.page_number`; where referring to manifest/page-work data, convert its zero-based `page_index` by `page_number = page_index + 1`. Printed page labels never participate in identity.
- Asset scope is archive-wide. A shared asset has one asset entry even if several page resources/occurrences refer to it.
- A resource observation and an occurrence observation each retain their own `SourceAddress` and page scope, even when both refer to the same asset digest.
- Page outcomes are not observation entries. They remain the manifest's one-per-physical-page capture outcome and are joined to page-scoped facet coverage.

#### Evidence resolution

Every entry must contain one or more exact evidence locations relative to the sealed archive. The implementation may represent these as typed archive section plus JSON Pointer/path segments, but the resolution behavior is fixed:

1. For a source-address entry from a mapping-eligible page or document, locate the exact enclosing typed archived record carrying that `SourceAddress` in `evidence.mapper_input`; the identity location points to the record itself (for example, `/pages/0/text_blocks/0`), not merely its nested `source_address` field. Verify the full address equality, including provider, document ID, physical page, element type, native position and stable ID. For mapping-eligible page records, an item in `source_elements` is a reference alias, not a substitute for the typed record; every typed non-page page observation must have exactly one alias, and every alias must resolve to exactly one typed record. For native records retained from failed pages, the identity location instead points to the typed record in `evidence.page_observations[*].native_objects`; these records intentionally have no mapper `source_elements` alias. Verify that the owning page outcome is failed and that its physical page matches the address. For raw text blocks/spans, also resolve the corresponding provider-native block/line/span position into `evidence.page_observations[*].text_rawdict` when that raw payload is retained. A raw-payload location is supporting evidence; the typed record's address remains the identity anchor.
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

> **Authoritative phase-boundary correction — 2026-12-10:** P2 owns the archive-derived source-observation substrate: deterministic archive-scoped identity, reverse resolution, profile-relative capture coverage, and the distinction between capture observations, baseline mapping fidelity, and CanonicalDocument construction progress. P2 does **not** define semantic terminal units or implement specialist output accounting. Family-specific terminal units, cardinality, dispositions, split/merge lineage, and A-to-B reconciliation require a concrete specialist to establish what is being accounted for and are therefore owned by P4, one vertical slice at a time. This decision supersedes earlier P2 wording that placed those specialist-dependent deliverables in the P2 exit gate. The original P2 requirement IDs remain traceable in §13 and are transferred to P4 rather than dropped or counted as complete.

## 13. P2 requirements inventory and completion ledger

This is the authoritative P2 implementation inventory after the 2026-12-10 phase-boundary correction. Original requirement IDs are retained. Where an original requirement mixed P2 substrate work with specialist-dependent behavior, the criteria are split and the transferred portion is tracked in Part 20. A transfer is not completion.

| ID | P2-owned requirement and atomic acceptance criteria | Required evidence | Status |
|---|---|---|---|
| P2-R01 | Build the capture observation inventory from immutable P1 evidence: verify the sealed archive as sole source; enumerate in-scope archived observations; preserve exact source refs and scope; include document/page observations and archived asset/resource/occurrence observations, including native records retained from failed pages; never reopen the PDF or rerun provider extraction. | Sealed-archive integration tests, PDF-reopen guard, and failed-page partial-capture workflow test; post-change execution evidence is in §13.4. | VERIFIED |
| P2-R02 | Establish stable, resolvable observation identity: preserve the frozen archive-scoped key forms; resolve each entry to exact archived evidence, including native records in failed-page envelopes; reject duplicate, dangling, missing, ambiguous or mismatched refs; allow the same source stable ID in different archives; retain physical-page/document scope. | Duplicate/missing/ambiguous-ref tests, reverse-resolution tests, archive-scope collision tests, and failed-page archive-native resolution regression; post-change execution evidence is in §13.4. | VERIFIED |
| P2-R03 | Make index generation reproducible: same verified archive yields the same canonical index, digest and serialized result; incidental mapping-key order does not alter identity; provider-native positions remain identity-bearing. | Repeat-build and 64 generated nested mapping-key permutations with evidence digest, index digest and serialized-result assertions; included in Luna full-suite execution at ed4fb5c. | VERIFIED |
| P2-R04 | Preserve capture observation vs projection vs construction-progress distinctions: do not count overlapping block/line/span/character/word views as separate terminal units by default; keep the source index separate from BaselineMappingReport; keep page_element_inventory as construction progress; do not assume one observation maps to one baseline canonical element. P4 owns qualification of one-to-many/many-to-one specialist outputs from A into B (see P4-ACC-01). | Archive-to-mapper behavioral test with repeated/overlapping source projections; assertions that index, mapping-fidelity report and page progress remain distinct. Specialist output-cardinality tests are in Part 20. | VERIFIED |
| P2-R05 | Audit capture-family evidence and identity only: verify exact profile/archive families; record item-addressable vs collection-level evidence and document/page/resource/occurrence/asset scope; preserve image resource, image occurrence and binary asset as distinct identities, including independently captured native records from failed pages; exclude semantic terminal units not yet established by a specialist. P4 owns family terminal-unit definitions and their cardinality (P4-ACC-02). | Capture-family audit, archive-level identity/cardinality fixture, and failed-page partial-capture identity test; post-change execution evidence is in §13.4. | VERIFIED |
| P2-R06 | Preserve profile-relative coverage: reuse P1 FacetStatus; distinguish all contract statuses and actual producer outcomes; do not infer absence from an empty collection unless the matching scoped capture succeeded; preserve document/page scope and profile applicability. | Tests for all eight contract statuses, empty-vs-absent, failed-vs-empty and unsupported-vs-absent distinctions; Luna full-suite execution evidence recorded in §13.4. | VERIFIED |
| P2-R07 | **TRANSFERRED TO P4.** Exactly-one terminal disposition per declared family terminal unit, including missing/duplicate/contradictory disposition rejection and family-policy target cardinality. See P4-ACC-03. | Per-family disposition and cardinality contract tests plus specialist workflow tests. | DEFERRED |
| P2-R08 | **TRANSFERRED TO P4.** Complete split/merge lineage: stable distinct split children, complete ancestry, non-overlapping ownership partition unless duplication is explicitly declared, and all parents retained by merge outputs. See P4-ACC-04. | Golden split/merge/re-split lineage tests with independently established ownership expectations. | DEFERRED |
| P2-R09 | **TRANSFERRED TO P4.** Identity/lineage-based reconciliation of specialist outputs against baseline A; fail closed on unaccounted, contradictory, duplicate or dangling refs; block only affected capability; never use counts as proof. See P4-ACC-05. | Known-good and corrupted family fixtures; observable findings, capability outcomes and final B-to-A reconciliation assertions. | DEFERRED |
| P2-R10 | Keep one P2 report contract and a valid downstream seam: confirm no existing V1 family-integrity consumer; own the typed InventoryReconciliationResult in the cohesive inventory boundary; keep legacy completeness, mapper fidelity and page-level extraction summary separate. The first actual specialist/orchestration consumer is wired in P4 (P4-ACC-06), not to a nonexistent P2 runner. | Contract/schema tests and ownership review; first integrated specialist consumer remains P4-ACC-06 and is not a P2 exit criterion. | VERIFIED |
| P2-R11 | Qualify P2 inventory behavior: generated stability/permutation tests; duplicate/missing refs; failed-page and partial/unsupported facet coverage; archive reload before indexing; observable index and reverse-resolution outcomes. Family terminal-unit, disposition, split/merge and A-to-B tests are transferred to P4 (P4-ACC-07). | Post-change focused capture/index and full CI-equivalent suite execution are recorded in §13.4. P4 tests separately qualify specialist behavior. | VERIFIED |
| P2-R12 | Maintain bounded scope: do not modify legacy pipeline; do not change P1 capture semantics without a demonstrated blocker and authorization; do not implement specialist semantic classification/reconstruction in P2; do not fabricate terminal units; record deferrals with triggers. | Changed-file review and this phase-transfer ledger; the narrow P1 archive addition addresses demonstrated loss of accepted native evidence on failed pages without changing mapper eligibility or facet outcomes. | VERIFIED |

### 13.1 Dependency graph and execution order

The dependency order is now explicit:

1. **P1 capture prerequisite:** a family must exist in the sealed archive with a declared profile outcome and a stable source identity (or a justified collection-level identity) before P2 can index it. P2 must not manufacture missing source identities.
2. **P2 source substrate:** P2-R01/R02/R03 establish the archive-derived index and reverse resolver; P2-R06 establishes profile-relative coverage. P2-R04/R05 preserve capture-vs-projection distinctions and the capture-family identity audit.
3. **P3 shared claim contract:** material specialist claims, evidence references, alternatives and abstention semantics are defined by Part 19. P4 specialists must use this contract when a reconstruction decision changes meaning, ownership, hierarchy, order or student interpretation.
4. **P4 family contract and implementation:** each specialist depends on the P1 evidence it consumes, the qualified P2 index/coverage contracts, the P3 claim contract, the V1 CanonicalDocument contract and baseline A/mapping-fidelity report, and independently adjudicated fixtures for its family.
5. **P4 integrated reconciliation:** only after a specialist emits a typed family result and transformation lineage can its terminal units, cardinality, dispositions and A-to-B reconciliation be implemented and tested. The first integrated slice is text flow/paragraphs; tables are the first complex specialist, as already decided in Part 20.
6. **P5 document context:** global section hierarchy, recurring furniture, cross-page continuation, navigation and document-wide order depend on stable page/region endpoints and qualified page/family results. They are not prerequisites for the first page-local P4 slice.
7. **P6/P7:** persistence and offline corpus qualification consume the qualified P4/P5 outputs; they do not justify building speculative P2 accounting abstractions early.

P2-R01/R02/R03/R06 are prerequisites for specialist source accounting. P2-R04/R05 provide capture-level evidence boundaries, not specialist semantic output contracts. P2-R07/R08/R09 and the family-specific part of P2-R11 are transferred to P4 and are not P2 exit blockers after this owner-authorized phase correction.

### 13.2 Explicit P4 transfers and reconsideration triggers

| Original P2 requirement | Work moved to P4 | Dependency / activation trigger | Destination |
|---|---|---|---|
| P2-R04 | Qualify zero/one/many specialist output relationships from baseline observations/elements into B; prove repeated source atoms can be represented by the correct split/merge outputs without confusing the three P2 views. | A concrete specialist emits B outputs from baseline A and has a typed transformation contract. | Part 20 §10–11, P4-ACC-01 |
| P2-R05 | Declare each family's terminal-unit kind, scope, lineage, target cardinality and supported/unsupported outcomes. Table slots, notation tokens and graphic components are declared only after their specialist establishes topology/identity. | The relevant specialist can identify the source unit and independently test its family semantics. | Part 20 §10–11, P4-ACC-02 |
| P2-R07 | Enforce exactly one disposition per family terminal unit and validate allowed zero/one/many target cardinality. | The family terminal unit and disposition vocabulary are defined by its P4 specialist. | Part 20 §10–11, P4-ACC-03 |
| P2-R08 | Enforce complete split/merge lineage, stable child discriminators, ownership partition and multi-parent ancestry. | The specialist has a concrete split/merge transformation with source-addressable input and typed output. | Part 20 §10–11, P4-ACC-04 |
| P2-R09 | Reconcile each family by source identity and lineage against A/B, fail closed on defects and report capability-scoped outcomes. | The first specialist can produce a complete source-to-B result and its lineage artifact. | Part 20 §10–11, P4-ACC-05 |
| P2-R10 | Wire the P2 index/result into the first real integrated specialist/orchestration consumer; do not invent a P2 runner or consumer solely to satisfy the former wording. | First integrated P4 vertical slice establishes the actual consumer boundary. | Part 20 §10–11, P4-ACC-06 |
| P2-R11 | Execute family-specific cardinality, disposition, split/merge, serialization/reload and end-to-end source-to-B behavioral tests. | Each family reaches its integrated vertical-slice implementation and has adjudicated fixtures. | Part 20 §10–11, P4-ACC-07 |

### 13.2.1 Adversarial validation review — 2026-12-10

A focused review identified and addressed three archive-boundary validation defects:

- **Physical page index typing:** page-observation envelope indices are now required to be exact integers before physical-page arithmetic or manifest comparison. Floats, booleans and strings are rejected rather than coerced.
- **Document observation cardinality:** the current P1 archive contract emits exactly one document-observation record. Inventory construction now rejects missing or additional records instead of silently indexing only the first record.
- **Page facet record shape:** every page facet outcome is checked to be a mapping before its facet name is read; malformed entries produce a contextual inventory validation error.

Regression tests cover each defect, including all three invalid page-index types and both document-observation cardinality boundaries. These changes do not alter P1 capture semantics or introduce member-level identities.

**Verification status (superseded by §13.4):** Luna executed the full CI-equivalent suite on the host checkout at commit ed4fb5c2e9cfe80ee9d128159bc17b8ae509940f with 2,392 passed, 8 skipped, 112 deselected, 11 warnings, exit code 0, in 50m27s. This preceded the partial-failure retention correction and is baseline regression evidence, not qualification of the new path. Hosted CI is deferred to performance optimization by owner decision.

### 13.3 P2 exit gate after the phase-boundary correction

P2 may close when every **P2-owned** criterion in R01–R06, R10 (ownership/schema portion) and R11 (inventory-only qualification portion) is VERIFIED, and R12 scope compliance is VERIFIED, with exact repository and runtime evidence. R07–R09 and the transferred portions of R04/R05/R10/R11 remain DEFERRED in P2 and are mandatory P4 acceptance criteria; they are not counted as complete and do not block P2 closure once their dependency-based transfer is accepted.

The phase report must distinguish:
- source-observation inventory and reverse-resolution behavior from family terminal accounting;
- inventory tests from specialist cardinality/disposition/lineage tests;
- tests authored from tests executed by Luna;
- archive capture support from specialist semantic support;
- capability-level inventory integrity from A-to-B family reconciliation and whole-document certification.

**Current inventory status at 2026-12-10:** P2-R01/R02/R03/R04/R05/R06/R10/R11/R12 are VERIFIED at their P2-owned scope after the post-change execution recorded in §13.4. R03 includes 64 generated nested mapping-key permutations. R04 specialist many-to-many B qualification remains P4-ACC-01; R05 family terminal-unit definitions/cardinality remain P4-ACC-02. R07/R08/R09 and transferred portions of R04/R05/R10/R11 remain explicit P4 obligations; transfer is not completion. Hosted CI is deferred to performance optimization by owner decision.


### 13.4 Partial-failure native-observation retention and execution evidence — 2026-12-10

**Finding:** the PyMuPDF page worker can successfully collect native image-resource, image-occurrence, drawing, link, annotation or widget records and then return a failed page when a required facet (for example text) is partial/failed. Before this correction, those records existed only in the local mapper-page projection. Because failed page results correctly have no mapper_page, the coordinator omitted that projection from mapper_input.pages; the archive retained page outcome/facets/assets but lost the item-addressable native records. P2 therefore could not inventory those observations even though the provider calls had succeeded.

**Minimal contract correction:** on the required-facet failure path, P1 now serializes successfully captured native_objects into the raw page_observations envelope. It does not place them in mapper_input.pages, fabricate a source_elements alias, change the page outcome or facet status, or make the page eligible for baseline mapping. Text blocks/spans rejected by the text byte budget remain intentionally unretained; this correction preserves only native records P1 already accepted and constructed.

**Image-occurrence capture qualification:** direct inspection of the generated PDF fixture showed that `get_text("rawdict")` with the prior profile flags returned a text block (`type == 0`) but no image block (`type == 1`), while `get_images(full=True)` returned one image resource. With `TEXT_PRESERVE_IMAGES` included in the pinned profile flags, the same fixture returns one type-1 rawdict block and one image resource. The profile now requests this flag so the producer can form the occurrence record from actual rawdict evidence. When `get_text` itself is forced to fail, no rawdict block exists; the exception-path regression therefore requires the independently captured resource, asset and drawing but explicitly does not synthesize an occurrence from the resource.

P2 indexes these archive-native records only for failed pages, with original SourceAddress values and exact page_observations evidence paths. The resolver verifies the exact typed record, physical-page ownership and failed/unavailable page outcome. Mapping-eligible pages continue to use the mapper_input typed-record plus source_elements alias contract. No identity is derived from array order; the evidence path position only locates the already assigned source address.

**Behavioral regression executed:** `test_failed_page_retains_and_indexes_independently_captured_native_observations` generates a PDF containing text, an image and a drawing; first asserts the exact profile-driven rawdict contains one type-1 image block and `get_images(full=True)` returns one resource; forces a text-byte-budget failure; captures and reloads the archive; asserts the page remains failed and mapper-ineligible; checks drawing/image-resource/image-occurrence records and the binary asset survive; verifies the occurrence points to the observed rawdict block; builds the source index deterministically; and reverse-resolves every retained native record to its exact archive path and original SourceAddress.

**Luna baseline execution evidence at commit ed4fb5c2e9cfe80ee9d128159bc17b8ae509940f (before this correction):**

```text
uv run --locked pytest --ignore=tests/integration -m "not integration and not slow and not server"
2392 passed, 8 skipped, 112 deselected, 11 warnings
exit code: 0; duration: 50m27s
```

This demonstrates broad baseline regression coverage, including the previously failing equation/rendering/table tests and P1 capture tests. It does not qualify the new partial-failure archive path.

**Post-change Luna execution on source-tree content now represented by commit `b2b1df5118a5db895f47a7db3fa0e07fc2c40582`:**

```text
uv run --locked pytest tests/unit/pipeline/v1/test_pymupdf_capture.py::test_text_facet_failure_does_not_suppress_image_capture tests/unit/pipeline/v1/test_pymupdf_capture.py::test_failed_page_retains_and_indexes_independently_captured_native_observations -q
2 passed, 6 warnings; exit code: 0; duration: 5.38s

uv run --locked pytest tests/unit/pipeline/v1/test_pymupdf_capture.py tests/unit/pipeline/v1/test_source_observation_index.py -q
61 passed, 6 warnings; exit code: 0; duration: 118.54s

uv run --locked pytest --ignore=tests/integration -m "not integration and not slow and not server"
2393 passed, 8 skipped, 112 deselected, 11 warnings; exit code: 0; duration: 1:19:58
```

These post-change results qualify the P2-owned R01, R02, R05, and R11 criteria. R03/R04/R06/R10/R12 remain VERIFIED at their P2-owned scope. Hosted CI is separately deferred to performance optimization by owner decision.

**P4 transfers remain mandatory and deferred:** P4-ACC-01 through P4-ACC-07 retain specialist output cardinality, family terminal units, exactly-one dispositions, split/merge lineage, identity/lineage reconciliation, first real consumer wiring, and specialist behavioral tests. No P4 transfer is marked complete by this P2 update.



### 13.5 Layout-list evidence added to the P1/P2 observation contract — 2026-12-12

P1 profile version 2 declares `layout_lists` as an optional document-scoped facet. The isolated document capture archives the selected `Chunk.metadata` fields from `Document.to_chunks()` under `document_observations[0].layout_lists`. P2 treats that value as one collection-level observation, includes its explicit status in document facet coverage, and reverse-resolves it through the exact JSON pointer `/0/layout_lists`.

This is intentionally a collection-level identity. P2 does not invent one `SourceAddress` per provider list item and does not treat provider chunk IDs or chunk order as stable identity. The list group/item data is evidence for P4; P4 must map it to the original P1 RAWDICT span observations and use those immutable source IDs as the basis for derived canonical list/list-item identities.

Expected coverage semantics:
- `observed`: the collection is non-empty and P2 indexes it;
- `checked_absent`: the API completed with an empty collection and P2 records successful absence in coverage without inventing an entry;
- `partial`: any available metadata remains indexed, while the incomplete status remains visible;
- `unsupported` / `capture_failed`: no successful absence is inferred and no collection entry is fabricated.

The P2 resolver verifies the archived collection after archive reload and without reopening the PDF. This extends P2's existing generic facet-collection contract; it does not add semantic list classification, per-item terminal units, or canonical elements to P2.
