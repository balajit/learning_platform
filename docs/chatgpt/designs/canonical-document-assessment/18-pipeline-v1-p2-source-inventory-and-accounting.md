# 18 — Pipeline V1 P2: Source Observation Inventory and Terminal Accounting

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P2 is implemented only in the new V1 pipeline. Existing inventory/completeness code is reference material, not code to copy or modify. Recreate only sound accounting ideas against V1 contracts. The objective is evidence-based certification that the canonical output represents captured source content without loss or malformed representation/data; uncertainty and unavailable capabilities must remain explicit rather than being counted as success. 

**Status:** P2 requirements inventory prepared; implementation not started  
**Depends on:** Parts 14–17  
**Existing owner:** `pipeline/document/completeness.py` and extraction evidence models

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
  source_observation_index.py
  family_inventory.py
  terminal_accounting_units.py
  inventory_cardinality.py
  inventory_validator.py
pipeline/v1/integrity/
  source_disposition_mapper.py
  inventory_reconciliation.py
```

Reuse/extend `pipeline/document/completeness.py`, `table_contracts.py` and existing extraction inventory/coverage types where possible. No parallel report hierarchy.

## 4. Data flow

1. Read sealed archive only.
2. Enumerate capture observations by family and source reference.
3. Normalize identity representation without changing source refs.
4. Declare family-specific reconciliation units and cardinality rules.
5. Record coverage status for each capability and scope.
6. Hand the authoritative capture inventory to the direct mapper and specialists. The mapper's separate mapping-fidelity report links in-contract observations to A; specialists may add derived candidate inventories but may not redefine the authoritative capture inventory.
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

- `SourceObservationIndex`: archive ID, source ref, page, family, capture status and typed observation reference.
- `FamilyInventoryDeclaration`: family, scope, source identities, terminal unit kind, cardinality policy and profile version.
- `TerminalAccountingItem`: stable identity, family, scope, lineage to capture observations and terminal status.
- `SourceDisposition`: reuse the existing disposition vocabulary; include canonical target refs, reason and transformation refs where required.
- `InventoryReconciliationResult`: exact per-item outcomes and findings; reuse existing `CompletenessReport` shape where possible.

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

P2 exits when the authoritative observation inventory can be rebuilt from the immutable archive, family-specific terminal units and cardinality are documented, and the existing completeness path can report exact identity-level outcomes without creating a second archive or second report system.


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

The current P1 archive has enough separation to support an archive-derived index, but the exact observation families and stable source-reference rules must be audited against the actual capture payloads and pinned profile before family inventories are finalized. Do not infer a family solely from a proposed matrix row or a provider API name.

### 12.1 Decisions required before implementation

1. **Observation identity:** define the stable identity and scope for each actually captured observation family. Reuse existing source references/stable IDs where they exist. Where a capture observation lacks a source reference, identify the smallest deterministic identity derived from its archived coordinates and owning observation; do not silently synthesize identity from list position or worker completion order.
2. **Observation granularity:** index authoritative captured observations, not every overlapping projection (for example block, line, span, character and word views) as independent terminal units. Retain parent/child or projection relationships only where the archived evidence and an approved family contract support them.
3. **Binary assets:** distinguish content-addressed asset identity from page-level resource observations and page occurrences. One asset may be referenced by multiple resource observations and occurrences; these counts and identities must not be collapsed.
4. **Page and document scope:** represent document-scoped observations without fabricating a page number. Page-scoped observations must resolve to a physical page index; printed labels are not page identity.
5. **Coverage:** use the existing facet status vocabulary and preserve the declared profile scope. A family with no observations is only checked-absent when the relevant capability was actually checked; unsupported, unavailable, failed and not-checked are not absence.
6. **Terminal-unit declarations:** define a terminal unit only when a reconciliation contract promises to account for it. Do not prematurely instantiate table-cell, notation-token, graphic-component or semantic text-atom inventories before the corresponding specialist has established the necessary source evidence and topology.
7. **Disposition and lineage:** enforce exactly one terminal disposition per terminal unit. Its target set may be empty, singular or plural only as explicitly permitted by that family's policy. Splits and merges must retain complete parent lineage and stable operation/output identity; counts alone cannot prove reconciliation.
8. **Certification boundary:** incomplete capture, unsupported capability or unaccounted terminal units must remain visible and must not be upgraded to successful representation. Certification is profile- and capability-relative; P2 does not claim that an unsupported family was captured.
9. **Report ownership:** extend the V1 integrity/completeness path only after inspecting its actual V1 consumers. Do not create a parallel generic report hierarchy or arbitrary metadata dictionaries.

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

### 12.3 Proposed file layout is non-binding

The paths in §3 are initial design candidates, not approved mandatory module boundaries. Implementation must first identify the smallest coherent location within the existing `pipeline/v1/` packages and inspect the V1 integrity/report contracts and consumers. Add a new package only if a distinct responsibility and dependency boundary justify it. Avoid splitting a small cohesive implementation across multiple modules to match the proposed file list.

## 13. P2 requirements inventory and completion ledger

This is the authoritative P2 implementation inventory. Requirement provenance is explicit; review recommendations are not silently promoted to original requirements. All implementation criteria begin as `NOT_STARTED`. Status must change only with repository changes and the evidence required by `AGENTS.md`.

| ID | Requirement and provenance | Atomic acceptance criteria | Required evidence | Status |
|---|---|---|---|---|
| P2-R01 | Build the capture observation inventory from immutable P1 evidence. **ORIGINAL_REQUIREMENT** (§1, §4) and **EXISTING_DECISION** (single sealed archive; no second extractor). | R01.1 Read and verify the sealed archive as the sole source. R01.2 Enumerate every in-scope archived observation in the families actually emitted by the selected profile. R01.3 Preserve the exact source reference and owning scope. R01.4 Include document-level observations, page-level observations and asset/resource/occurrence observations where archived. R01.5 Do not reopen the PDF or call provider extraction APIs. | Archive-to-index integration tests using real sealed archives; assertions against independently inspected fixture evidence; a guard proving no extraction/reopen path is used. | NOT_STARTED |
| P2-R02 | Establish stable, resolvable observation identity. **DERIVED_REQUIREMENT** from identity-level reconciliation and §8. | R02.1 Define identity and uniqueness scope per captured family. R02.2 Resolve each index entry to its archived source evidence. R02.3 Reject duplicate identities within the declared scope. R02.4 Reject dangling/missing source references. R02.5 Keep document and page scope explicit; do not use printed labels or iteration order as identity. | Deterministic fixture tests for duplicate, missing and ambiguous refs; reverse resolution tests; multi-page identity collision tests. | NOT_STARTED |
| P2-R03 | Make index generation reproducible. **ORIGINAL_REQUIREMENT** (§8). | R03.1 Same archive/profile yields the same canonical index representation and stable index identity. R03.2 Input enumeration/permutation does not change the result where source identity defines order. R03.3 Worker completion order and incidental dictionary/list order do not affect identities. | Repeat-build and permutation/property tests against fixed archives; stable serialized output assertions. | NOT_STARTED |
| P2-R04 | Preserve observation versus projection versus terminal-unit distinctions. **ORIGINAL_REQUIREMENT** (§2) and **EXISTING_DECISION** (A mapping-fidelity and page-element inventory are separate views). | R04.1 Do not treat overlapping block/line/span/character/word projections as independent terminal units by default. R04.2 Keep capture inventory independent of mapping-fidelity report. R04.3 Keep `page_element_inventory` as construction progress only. R04.4 Do not infer a one-to-one observation-to-node relationship. | Tests with repeated/overlapping text projections and multiple observations mapping to one/many canonical elements; contract tests proving the three views remain distinct. | NOT_STARTED |
| P2-R05 | Declare family-specific terminal accounting units and cardinality only where a reconciliation contract exists. **ORIGINAL_REQUIREMENT** (§2, §5–7). | R05.1 Audit exact captured families against profile and archive evidence. R05.2 For each implemented family, define scope, terminal-unit kind, source lineage and cardinality policy. R05.3 Keep unsupported/not-yet-specialized families out of the executable terminal inventory. R05.4 Explicitly distinguish image resource, resource observation and page occurrence. R05.5 Distinguish table slots/cells and semantic notation/graphic units only when their specialist contract establishes them. | Capture-family audit; family-specific contract tests; fixtures for shared image resources/multiple occurrences and any family actually enabled. | NOT_STARTED |
| P2-R06 | Preserve profile-relative coverage semantics. **ORIGINAL_REQUIREMENT** (§6) and **EXISTING_DECISION** (P1 `FacetStatus`). | R06.1 Reuse P1's existing facet status vocabulary. R06.2 Distinguish observed, checked-absent, partial, capture-failed, unsupported, unavailable, not-applicable and not-checked. R06.3 Never infer absence from an empty collection when the capability was not checked or failed. R06.4 Preserve document/page scope and profile applicability. | Tests for every status and for empty-versus-absent, failed-versus-empty, unsupported-versus-absent distinctions. | NOT_STARTED |
| P2-R07 | Assign exactly one terminal disposition per declared terminal unit. **ORIGINAL_REQUIREMENT** (§6–8). | R07.1 Reject missing dispositions. R07.2 Reject duplicate or contradictory dispositions. R07.3 Validate target cardinality against family policy, including explicit zero-target outcomes. R07.4 Keep exclusion, unsupported, failed, unresolved and not-applicable outcomes explicit. | Property-based uniqueness/cardinality tests; negative tests for missing, duplicate and contradictory dispositions. | NOT_STARTED |
| P2-R08 | Preserve complete split/merge lineage through terminal accounting. **ORIGINAL_REQUIREMENT** (§6, §11). | R08.1 Split outputs have stable distinct identities and complete source ancestry. R08.2 Split ownership partitions the source unit without gaps/overlap unless a declared duplication operation permits it. R08.3 Merge outputs retain every contributing parent. R08.4 A source terminal unit still receives one disposition even when it references multiple targets. R08.5 Multiple source units may point to one merged target without collapsing their independent dispositions. | Split/join fixtures with independently known expected ownership; stable-ID tests; multi-parent merge lineage tests; invalid overlap/gap tests. | NOT_STARTED |
| P2-R09 | Reconcile by identity and lineage and fail closed on integrity defects. **ORIGINAL_REQUIREMENT** (§8) and **DERIVED_REQUIREMENT** (certification must not conceal dropped evidence). | R09.1 Reconcile each terminal unit to its disposition and target set. R09.2 Detect unaccounted, contradictory, duplicate and dangling references. R09.3 Block the affected capability on integrity violations. R09.4 Do not use aggregate counts or semantic inventory totals as proof of identity-level reconciliation. R09.5 Keep partial/unsupported capability results visible rather than reporting whole-document success. | End-to-end reconciliation tests with known-good and intentionally corrupted inventories; findings and capability status assertions. | NOT_STARTED |
| P2-R10 | Integrate with the existing V1 integrity/report path without a parallel report system. **ORIGINAL_REQUIREMENT** (§3, §7, §10) and **DERIVED_REQUIREMENT** (single source of truth). | R10.1 Inspect and reuse existing V1 report/validation contracts and actual consumers. R10.2 Extend only where required by P2 behavior. R10.3 Keep legacy `pipeline/document/` untouched and do not import legacy completeness types. R10.4 Avoid arbitrary `metadata: dict` ownership shortcuts. | Consumer trace; contract/schema tests; integration test through the actual V1 report consumer. | NOT_STARTED |
| P2-R11 | Qualify behavior with meaningful tests. **ORIGINAL_REQUIREMENT** (§9) and **EXISTING_DECISION** (`AGENTS.md` §4.3). | R11.1 Property-test stable generation, permutation invariance, duplicate/missing refs, cardinality and disposition uniqueness. R11.2 Test the family cardinalities supported by actual captured fixtures. R11.3 Test failed page capture and partial/unsupported facets. R11.4 Test archive reload before indexing. R11.5 Assert observable inventory and reconciliation outcomes, not only model construction or helper calls. | Unit, contract, archive integration and end-to-end behavioral test results; exact commands and actual exit statuses recorded by the designated executor. | NOT_STARTED |
| P2-R12 | Define bounded scope and explicit deferrals. **EXISTING_DECISION** (two-document architecture, P2 V1-only scope, design-evolution discipline) and **DERIVED_REQUIREMENT** (prevent speculative inventory expansion). | R12.1 Do not modify legacy pipeline. R12.2 Do not change P1 capture semantics absent a demonstrated P2 blocker and owner authorization. R12.3 Do not implement specialist semantic classification/reconstruction in P2. R12.4 Do not create terminal units for families not yet captured or contractually reconciled. R12.5 Record material deferrals with observable reconsideration triggers. | Changed-file review and scope ledger; explicit deferred-items list in this design. | NOT_STARTED |

### 13.1 Dependency and execution order

1. **Repository audit first:** complete the capture-family audit for P1 archive evidence, source refs, scopes and P1 facet semantics (P2-R01, R02, R05, R06).
2. **Identity and inventory contract:** define the minimal stable observation-index representation and deterministic builder/validator (P2-R02, R03, R04).
3. **Terminal contract:** declare only the family-specific terminal units justified by currently approved reconciliation behavior; specify cardinality and lineage (P2-R05, R07, R08).
4. **Reconciliation/report integration:** connect identity-level outcomes to the existing V1 integrity/report consumer (P2-R09, R10).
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

### 13.3 P2 phase exit gate

P2 may be marked complete only when P2-R01 through P2-R11 are VERIFIED with repository and runtime evidence, and P2-R12 scope compliance is VERIFIED. A requirement may be DEFERRED or OUT_OF_SCOPE only through an explicit owner-approved decision; it must not be silently counted as complete.

The phase report must distinguish:
- inventory and terminal-unit contracts authored versus implemented;
- unit/property/contract tests versus archive integration and end-to-end behavioral tests;
- test execution by Luna versus tests merely authored or collected;
- supported families versus families explicitly not captured, unsupported or deferred;
- capability-level reconciliation success versus any broader document certification claim.

**Current inventory status (requirements-preparation commit):** all P2-R01 through P2-R12 are `NOT_STARTED`. This commit establishes the requirements and evidence plan; it does not implement P2 behavior or qualify the phase.
