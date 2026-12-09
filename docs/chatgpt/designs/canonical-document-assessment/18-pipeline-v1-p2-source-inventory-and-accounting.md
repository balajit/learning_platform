# 18 — Pipeline V1 P2: Source Observation Inventory and Terminal Accounting

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P2 is implemented only in the new V1 pipeline. Existing inventory/completeness code is reference material, not code to copy or modify. Recreate only sound accounting ideas against V1 contracts. The objective is evidence-based certification that the canonical output represents captured source content without loss or malformed representation/data; uncertainty and unavailable capabilities must remain explicit rather than being counted as success. 

**Status:** Detailed implementation design — gated on P0/P1  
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


## 9. Mapper origins and transformation lineage in terminal accounting

The source observation inventory is created from the sealed capture archive, independently of the mapper. Every canonical element created by the baseline mapper receives a deterministic origin identity and is linked by the mapping-fidelity report to its supporting observation(s). Subsequent stages may split one element into multiple outputs, merge multiple parents into one output, or further transform prior outputs. Each output carries complete ancestry; merge lineage is multi-parent and operation order is retained.

Terminal accounting remains defined by the family-specific terminal unit, not by the number of canonical elements. A split may produce multiple canonical outputs while the source terminal unit still receives one terminal disposition referencing all outputs and the transformation that partitions it. A merge may produce one output supported by multiple source terminal units; each source unit retains its own single terminal disposition pointing to that shared derived output. This prevents both false loss and double counting.

The structured lineage records are authoritative for reconciliation. Encoded composite IDs provide deterministic identity and ancestry compactness; they do not replace source inventory, terminal dispositions, or transformation records.
