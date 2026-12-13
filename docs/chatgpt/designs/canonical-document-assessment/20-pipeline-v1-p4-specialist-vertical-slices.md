# 20 — Pipeline V1 P4: Specialist Vertical Slices and Page-to-Document Projection

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct PyMuPDF mapping produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P4 has two distinct activities. First, build and independently test all required specialists, including a specialist-probe/selection component that identifies which specialists are applicable to a page/document from captured evidence. These tests establish that each specialist works in isolation; they do not substitute for end-to-end pipeline qualification. Second, build the first integrated vertical slice using text flow and paragraphs, then use tables as the first complex specialist. Specialists are newly implemented under `pipeline/v1/specialists/`; do not copy existing implementations wholesale or modify `pipeline/document/`. Inspect existing logic and selectively recreate sound algorithms. OCR is excluded. The probe must be evidence-driven, explain its selection, and permit multiple specialists to apply to the same page/region where appropriate; it must not force one exclusive page type. 

**Status:** Detailed implementation design — gated on P0–P3  
**Depends on:** Parts 15–19 and existing Phases 2–5 designs (Parts 10–13)  
**Scope:** Deliver each content family as a complete source-to-canonical vertical slice, not as an isolated recognizer.

## 1. Objective

Apply the shared source identity, inventory, claim and transformation contracts to one content family at a time. A vertical slice is complete when its specialist produces qualified intermediate results from immutable source evidence and baseline A, contributes them to B through the shared builder, and the resulting B passes direct baseline reconciliation, serialization/reload and source accounting.

Do not implement every shared framework feature before proving a useful content family. Do not declare a specialist complete merely because it emits a plausible structure.

## 2. Vertical-slice template

For each family:
1. declare supported source observations and terminal accounting units;
2. define typed specialist input/output;
3. identify page-local versus document-wide operations;
4. define claims and alternatives;
5. define transformation and source binding rules, including deterministic origin/derived IDs, split-child discriminators and multi-parent merge lineage;
6. implement specialist reconstruction;
7. run domain-specific page gates;
8. apply the specialist result to the single pipeline CanonicalDocument B through the shared builder;
9. contribute the specialist result to B and reconcile final B directly against baseline A;
10. validate the intermediate result and, at the pipeline boundary, serialize/reload B;
11. qualify against independently adjudicated fixtures.

## 3. Proposed target package layout

```text
pipeline/v1/specialists/text/
  text_flow_analyzer.py
  paragraph_composer.py
  list_reconstructor.py
  footnote_candidate_detector.py
pipeline/v1/specialists/tables/
  table_region_detector.py
  table_boundary_analyzer.py
  table_topology_reconstructor.py
  table_cell_content_assigner.py
  table_composer.py
  table_quality_gate.py
pipeline/v1/specialists/figures/
  image_resource_inventory.py
  image_occurrence_mapper.py
  vector_graphic_analyzer.py
  figure_composer.py
  caption_reference_resolver.py
pipeline/v1/specialists/notation/
  notation_tokenizer.py
  script_position_analyzer.py
  script_attachment_resolver.py
  expression_geometry_builder.py
  expression_structure_builder.py
  inline_math_composer.py
  display_math_composer.py
pipeline/v1/page/
  page_region_inventory.py
  page_order_assessor.py
  page_quality_gate.py
pipeline/v1/structure/
  page_result_merger.py
  document_section_assembler.py
  canonical_id_allocator.py
  canonical_document_assembler.py
```

These are proposed names. Reuse existing table contracts/topology, math helpers and figure extraction only after their current behavior and data contract are mapped. No parallel legacy/V1 specialist should own the same output family.

## 4. Recommended first pilot

Phase 2 tables are a candidate because they expose difficult invariants: physical versus logical topology, empty and merged slots, mixed cell content, exact text ownership and source accounting. The pilot must be chosen from the actual fixture corpus. If table fixtures do not cover those cases, select a better represented family rather than creating a framework around an untested abstraction.

## 5. Family-specific boundaries

### Text and flow
Page-local: text atom ordering, line/span interpretation, paragraph/list candidates, local columns and region membership. Document-wide: continuation across page breaks, section membership, footnote/endnote resolution and final reading order. Preserve raw text and atom sequence; dehyphenation/whitespace changes are explicit transformations.

### Tables (SD-10–12)
Page-local: candidate region, boundaries, native topology, positional slots and cell content ownership. Document-wide: multi-page continuation, repeated headers, caption/number references and section membership. Do not regularize malformed topology to a neat grid without evidence. A cell may contain paragraphs, lists, equations, images or nested structures; the existing legacy cell payload limitation must be resolved in the V1 content contract before claiming mixed-content support. OCR reconstruction remains out of scope unless separately qualified.

### Figures, images and graphics (SD-13–17)
Separate embedded resource from each page occurrence; preserve bytes, decoded pixels, masks, vector geometry and rendered preview as distinct representations. Page-local: component grouping, panels, labels and caption candidates. Document-wide: figure continuation and cross-reference resolution. Do not merge vector paint with image resources or convert graphs into tables.

### Mathematical/scientific notation (SD-05–09)
Page-local: token identity, glyph/character evidence, script position/attachment, expression geometry, inline/display grouping. Document-wide: multi-line derivations, cross-page systems, labels and references. Keep script flag, geometric position, attachment and semantic role separate. No algebraic simplification or correctness claims.

### Page layout and relationships (SD-18–19)
SD-18 page frames/region inventory may be introduced earlier as shared context. It must not override family-specific structure or claim semantic reading order from geometry alone. SD-19 global navigation/continuity runs after stable page and region endpoints exist.

## 6. Page result and document assembly contract

Each page result is an immutable intermediate artifact and contains:
- page identity and geometry;
- region inventory and component membership;
- family outputs;
- page-local order sequences with origin/status;
- source bindings and transformations;
- material claims and alternatives;
- family accounting references;
- findings and profile status.

Specialists contribute scoped intermediate artifacts to the one pipeline-produced CanonicalDocument B through the shared builder. Document-context work adds only the global hierarchy, order and essential relationships required by the selected profile. B has its own artifact identity distinct from the logical document_id and is reconciled directly against baseline A using source addresses and explicit transformations.

## 7. Quality gates per vertical slice

- exact source binding for every output node/component;
- no dropped or duplicated source atoms;
- family-specific cardinality and empty/unsupported cases;
- valid geometry and coordinate system;
- typed structure and schema validation;
- material claims carry evidence and uncertainty;
- transformations retain exact input/output lineage in both typed records and composite element IDs; split outputs are distinct and source-accounted, and merge outputs retain every parent;
- local order is not misrepresented as global order;
- the shared CanonicalDocument B graph invariants pass;
- final B reconciles to baseline A across the declared specialist coverage;
- document-context stages enrich B and reconcile cross-page boundaries against baseline A;
- reconciliation and archive reload pass;
- Canonical serialization/reload preserves the supported content distinctions and source bindings.

## 8. Test strategy

Before integrated assembly, build and independently test every specialist and the specialist probe. The probe consumes source/page/region evidence and returns a typed, explainable set of applicable specialists with reasons and uncertainty. It must allow multiple specialists to apply to the same page or region, avoid exclusive page classification, and be tested against positive, negative, ambiguous and overlapping cases. Probe decisions are hypotheses used to schedule specialists, not semantic proof.

For every family use:
- small hand-adjudicated unit fixtures;
- adversarial fixtures with ambiguous layouts and competing interpretations;
- page-boundary fixtures;
- malformed or unsupported source constructs;
- multi-worker determinism tests;
- golden source-to-canonical lineage assertions, including multi-stage split, merge and re-split paths;
- Canonical serialization/reload tests.

A golden test must assert source-baseline-to-specialist identity/ownership/relationships, not only rendered text similarity. Use metamorphic tests: page worker completion order should not change canonical output; adding a repeated header page should not convert body content to furniture; changing page labels should not change physical page identity.

## 9. Exit criteria

Each family exits P4 only after one end-to-end qualified slice is certified under a named profile. Add the next family independently. No global claim of "PDF supported" follows from one family passing.


## 10. Dependencies and implementation sequence

P4 is the first phase allowed to turn capture observations into family-specific terminal accounting. It must not begin by implementing a generic accounting engine. Each vertical slice defines only the terminal units and transformations that its actual source evidence and canonical output require.

### 10.1 Required prerequisites for every family slice

| Dependency | Required state before the slice can qualify |
|---|---|
| P1 capture (Part 17) | The family is present in the sealed archive under the selected profile, with exact capture outcome semantics. Item-level identity must come from an existing stable SourceAddress; collection-only evidence remains collection-scoped unless a separately approved producer contract supplies member identity. |
| P2 inventory (Part 18) | SourceObservationIndex can be rebuilt from the verified archive; each indexed ref reverse-resolves; profile-relative coverage and the distinction between source inventory, mapping fidelity and page construction progress are preserved. |
| P3 claims (Part 19) | The shared material-claim/evidence/alternative/abstention contract is available for decisions that affect meaning, ownership, hierarchy, order or student interpretation. |
| Canonical baseline (Parts 15–18) | Immutable baseline A, the V1 CanonicalDocument contract and the mapper-owned BaselineMappingReport are available as the source baseline and mapping-fidelity boundary. |
| Family design and fixtures | The relevant SD-10–19 design is reconciled with the actual producer; representative and adversarial fixtures have independently established expected source ownership and output behavior. |

A family that lacks item-level source identity or adequate capture evidence is **blocked on a capture-contract dependency**; P4 must not fabricate identity from incidental array order, rendered pixels without a declared locator, or semantic guesses. Resolve that dependency through an explicitly authorized P1 capture-contract change, then rebuild/requalify the P2 index before proceeding.

### 10.2 Recommended slice order

1. **Text flow and paragraphs — first integrated slice.** Establish the source text accounting unit from the actual archived text observations and mapper baseline. Define atom ownership, normalization, paragraph composition, split/join behavior, and the exact mapping from source units to B outputs. This slice is the first consumer of the P2 index and the first implementation of the transferred disposition/lineage/reconciliation requirements.
2. **List reconstruction.** Reconcile provider list metadata to original spans, establish list/list-item ownership and qualify nested/irregular lists without reclassifying ambiguous prose.
3. **Footnote candidate detection and local association.** Establish same-page note associations while preserving unresolved markers and leaving cross-page resolution to P5.
4. **Stage 4_M — mathematical/scientific notation.** Qualify source-backed notation recognition, script/geometry evidence, expression structure, inline interleaving and display layout in standalone expressions, paragraphs and list items; then qualify the same notation representation inside independently established table-cell owners. This is a prerequisite for textbook table certification.
5. **Stage 4_T — table specialization and textbook certification.** Complete table topology, boundaries, cell ownership and mixed-content reconciliation. Table topology work may proceed earlier, but textbook mixed-content certification is blocked until Stage 4_M passes its standalone, paragraph, list and table-cell gates.
6. **Figures/images/graphics.** Preserve the distinction among archive asset, page resource observation and image occurrence. Define family terminal units only where the figure/image specialist has a concrete output/ownership contract; drawing observations do not automatically become semantic graphic components.
7. **Page regions and local order.** Establish region and page-order contracts without promoting geometry-only guesses into semantic reading order. Pull forward only the shared page-context work required by an integrated family slice.

This is an ordered qualification dependency, not a prohibition on parallel groundwork. Table detector/topology mechanics, source adjudication and cell-boundary contracts may continue in parallel, but table textbook certification must wait for Stage 4_M across all four owner contexts. P5 document-wide assembly remains a separate dependency for cross-page continuation, global hierarchy and navigation.

## 11. Transferred P2 requirements — P4 acceptance ledger

The following items retain their original P2 provenance. They are mandatory P4 work, not optional follow-up recommendations. Acceptance is applied per family vertical slice; a family is not qualified by tests for a different family.

| P4 ID | Original P2 source | Required specialist behavior and acceptance evidence | Dependency / activation |
|---|---|---|---|
| P4-ACC-01 | P2-R04 | Prove the actual zero/one/many relationship between source terminal units, specialist intermediate outputs and B elements. Exercise repeated/overlapping projections and real split/merge outputs; preserve the distinction from capture inventory and mapper-to-A fidelity. | First specialist that transforms A into B; start with text flow. |
| P4-ACC-02 | P2-R05 | Declare family terminal-unit kind, identity, scope, source lineage, target cardinality and explicit unsupported/unresolved/absent outcomes. Do not create semantic units before the specialist establishes their topology. | Each family independently; table cells after topology, notation tokens after token identity, graphics after component grouping. |
| P4-ACC-03 | P2-R07 | Give every declared terminal unit exactly one disposition; reject missing, duplicate and contradictory dispositions; enforce that family's explicit zero/one/many target policy. | After P4-ACC-02 for the same family. |
| P4-ACC-04 | P2-R08 | Preserve deterministic split-child identity and full ancestry; prove split ownership partitions the source unit without gaps/overlap unless duplication is explicit; preserve every merge parent and each parent's independent disposition. | After a concrete family transformation contract exists. |
| P4-ACC-05 | P2-R09 | Reconcile source units to B targets by exact identity and lineage; fail closed on dangling, duplicate, contradictory or unaccounted evidence; scope failure to affected capabilities; assert findings and certification inputs, not counts alone. | After typed family outputs and P4-ACC-02–04 exist. |
| P4-ACC-06 | P2-R10 | Wire the P2 SourceObservationIndex and typed InventoryReconciliationResult into the first actual integrated specialist/orchestration consumer. Keep one report owner and do not invent a parallel P2 runner or completeness system. | First integrated P4 slice; identify the consumer from the real call graph. |
| P4-ACC-07 | P2-R11 | Add and execute family-specific mechanics, contract, workflow and end-to-end tests: real/adjudicated inputs through specialist output and B, source ownership, cardinality, dispositions, lineage, findings and serialization/reload. | Each family; exact commands and executor results recorded before marking VERIFIED. |

### 11.1 Family qualification rule

The acceptance ledger is instantiated for each family that is actually enabled by the selected capture profile. A family may be UNSUPPORTED, UNAVAILABLE, NOT_APPLICABLE or BLOCKED under a profile; it must not be marked successfully reconciled merely because it emitted no terminal units. The specialist must show the capture coverage and explicit reason.

Do not force all families into one terminal-unit abstraction. Share a small validation primitive only after at least two concrete family contracts demonstrate the same invariant and semantics. Until then, keep family-specific unit types and policies explicit. This avoids a generic engine whose cardinality rules are guessed before any specialist output exists.

A P4 family slice is complete only when the specialist has:
- declared the source family and terminal unit from actual captured evidence;
- defined allowed target cardinality and exactly-one disposition semantics;
- retained full split/merge lineage in typed transformations and deterministic element IDs;
- contributed its qualified result to B without mutating A;
- reconciled B directly against A for the declared family/profile;
- passed representative, adversarial, negative and failure-path behavioral tests;
- serialized/reloaded the intermediate result and CanonicalDocument output where required by the pipeline boundary;
- recorded unsupported and unresolved cases explicitly.
