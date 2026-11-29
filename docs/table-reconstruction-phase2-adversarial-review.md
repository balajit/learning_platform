# Phase 2 Architecture Remediation v1.2 — Second Adversarial Review

## Status

This document records the bounded final contract review against commit `5bf4681e045b361561f6ca9f68f5f6579dca141a` with previous documentation baseline `135b3d5ed661a9f96bd68f462921737f5af845c2`. It is documentation only. No implementation source, tests, fixtures, dependencies, or render pins were modified or rerun for this remediation. The revised design remains **not approved for implementation** pending owner approval.

## Baseline evidence

The historical Phase 1 focused checkpoint was 56 passed, 4 failed, and 7 warnings. The current qualification record in `docs/reviews/table-equation-reconstruction-qualification.md` records 90 passed and 6 warnings for its focused selection, 27 failed and 1,619 passed in the full configured suite, and readiness `NOT READY`. These selections have different membership and must not be conflated. The four named tests remain hypotheses until WP0 reproduces and classifies them; `test_ledger.md` currently records them as observed/unclassified.

## Review evidence and source contracts inspected

The review baseline is commit `5bf4681e045b361561f6ca9f68f5f6579dca141a`, compared with `135b3d5ed661a9f96bd68f462921737f5af845c2`. The seven changed documentation files and the recommendations ledger were reviewed together. Existing source contracts inspected include `document/table_topology.py`, `document/models.py`, `document/extraction/models.py`, `document/tables.py`, `document/table_builder.py`, `document/inferred_grid.py`, `document/segment.py`, `document/resolve.py`, `document/emit.py`, and `document/completeness.py`. The review confirmed that current topology defaults remain `valid`/`compatibility_projection`, current candidate observations are mutable Pydantic summaries, current physical/logical cells are frozen dataclasses without the proposed additive ownership fields, current emission still consumes compatibility grids, and current completeness accounts legacy topology dispositions.

## Authoritative relationship ledger

| Relationship | Authoritative record | Cardinality/integrity | Missing or unresolved behavior | Serialization |
| --- | --- | --- | --- | --- |
| Source artifact → extraction instance | Existing extraction manifest/identity | One source digest may produce multiple extraction instances; equivalent configuration is repeatable. | Missing source identity prevents source verification. | Canonical extraction identity and source digest. |
| Extraction instance → page | `page_id` | One page identity per document/page/extraction instance. | Missing page identity invalidates evidence. | Stable namespace-qualified string. |
| Page → source atom | Source atom ID/reference | Each captured atom belongs to one ownership scope universe; atoms may have multiple provisional claims. | Failed/unavailable capture receives explicit failure disposition. | Stable source ID plus extraction ID. |
| Source atom → candidate claims | `SourceOwnershipAssignment` with provisional lifecycle | Zero or more provisional claims; candidate must belong to scope. | Preserve unresolved/rejected claims with reasons. | Immutable tuple sorted by assignment ID. |
| Reconciliation group → final ownership | `ownership_scope_id` and final assignments | Exactly one final disposition per source atom; at most one final cell owner. | Global conflict yields rejected or unresolved/non-success. | Scope ID and immutable assignments. |
| Source atom → document representation | Document-level `FlowAssignment` ledger | Exactly one final representation per `(document_id, source_atom_id)` across all candidate scopes. | Table owner, ordinary flow, unresolved, or extraction failure follows the disposition matrix; duplicates reject. | Immutable final ledger keyed by document/source atom. |
| Physical observation → logical owner | `PhysicalLogicalMapping` and singular `logical_owner` | At most one owner; continuation role is forbidden here. | Empty/unresolved/unsupported/failed has no owner. | Immutable mapping index plus checked denormalized reference. |
| Logical cell → coordinates | `LogicalCoordinateCoverage` | Exactly one coverage record per `(table_id, ownership_scope_id, row, column)`; origin/continuation/explicit-empty require cell; absence/unresolved require null cell. | Unresolved coverage is explicit and non-accepted. | Immutable coverage records sorted by scope and coordinate. |
| Structural evidence → support | `ObservedStructuralEvidence` ↔ `StructuralSupport` | Bidirectional exact references; one evidence identity, many supports allowed. | Orphan/missing/unknown references invalidate validation. | Immutable records with stable IDs. |
| Missing geometry obligation | `MissingStructuralObligation` | Axis-specific finite geometry and source-scope references required. | Invalid geometry is a validation failure, not fabricated evidence. | Immutable obligation record. |
| Validated topology → canonical projection | Canonical outcome decision function | Exactly one of four outcomes; legacy projection cannot bypass rejection/degradation. | Unsafe projection rejected; incomplete validation degraded. | Deterministic outcome/findings and topology snapshot. |

## Findings and remediation

### F1 — Logical reconstruction algorithm insufficiently specified

**Severity:** Critical.

**Repository evidence:** Existing row and column behavior is distributed across `tables.assign_cells()`, `tables._rect_row_levels()`, `table_builder._rebuild_inferred_grid()`, `inferred_grid.infer_slots()`, `inferred_grid.consensus_boundaries()`, `segment._rowonly_groups()`, `tables.spanning_rows()`, and `tables.tall_cell_spans()`. Existing tests include `test_inferred_grid.py`, `test_table_regions.py`, `test_tall_cell_span.py`, `test_cell_split_fixtures.py`, and `test_table_typing.py`.

**Remediation:** `table-reconstruction-phase2-architecture.md` now specifies Stage B inputs/outputs, row-boundary derivation, continuation handling, column precedence, boundary clustering/classification, occupancy, span proposals, termination, pseudocode, and representative examples. It explicitly requires adapters to reuse existing helpers rather than duplicate their algorithms.

**Remaining risk:** Exact implementation tolerances and the boundary-cluster data structure require implementation-time review against existing helper contracts and WP0 corpus measurements.

**Acceptance rationale:** The design is now independently implementable at algorithm level, but successful feature qualification still requires T01–T24 tests.

### F2 — Source ownership and conservation insufficiently rigorous

**Severity:** Critical.

**Repository evidence:** `table_builder.snapshot_ink()` and `audit_ink()` account for line/span identity, fragments, duplicates, foreign leaves, movement, containment, and unowned content. `table_topology.validate_table_topology()` accounts for logical coordinates, physical cells, spans, and physical ownership. `completeness._layout_topology_accounting()` records topology dispositions.

**Remediation:** `table-reconstruction-phase2-data-model.md` now separates `ContentAtoms`, `PhysicalObservations`, `StructuralEvidence`, and `LogicalCoordinates`. It defines exclusive content, physical, and logical partitions and explicitly allows structural evidence to be shared by adjacent cells/candidates. It explains what existing audits cover and what topology accounting must add.

**Remaining risk:** The exact smallest reliable content atom for partial spans must follow the existing word-slice contract; arbitrary character slicing remains prohibited.

**Acceptance rationale:** Conservation is now mathematically testable independently of detector choice and distinguishes content ownership from structural support.

### F3 — Identity and provenance contracts incomplete

**Severity:** Critical.

**Repository evidence:** `extraction.models.SourceReference` provides stable native references; `Span.provenance` carries source references and transformations; `RawTableCell` carries source references; existing topology dataclasses normalize enums, tuples, bboxes, and provenance in `__post_init__`.

**Remediation:** The data model now defines deterministic candidate IDs, namespaces for document/page/span/line/drawing/boundary/candidate/cell identities, extraction-run stability, page coordinate identity, explicit missing-reference behavior, duplicate detection, and boundary IDs. It replaces mutable frozen-dataclass confidence dictionaries with tuple-based immutable confidence values and explicitly preserves existing `__post_init__` normalization behavior.

**Remaining risk:** The exact synthetic line-ID derivation for transformed fragments requires implementation review against actual capture/segmentation provenance.

**Acceptance rationale:** Identity generation and deep immutability are now specified without introducing dependencies or replacing current models.

### F4 — Reconciliation precedence insufficiently executable

**Severity:** Critical.

**Repository evidence:** Existing precedence is distributed across lattice protection in `table_builder._matrixed_groups()`, frame ownership in `find_frame_boxes()` and segment grouping, inferred-grid quorum, row-only qualification, and deterministic native matching in `segment.attach_table_topologies()`.

**Remediation:** The architecture now contains an explicit competing-evidence matrix covering native/lattice, lattice/alignment, matrixed/lattice, inferred/alignment, row-only/multicolumn, equal-confidence, dimension conflicts, missing references, and rejected/proposal-only candidates. It defines candidate sorting, tie behavior, reason records, and preservation of original detector status.

**Remaining risk:** The exact stable sort keys must be implemented once candidate IDs and source namespaces are approved.

**Acceptance rationale:** Reconciliation is now deterministic by contract and does not silently promote rejected or proposal-only evidence.

### F5 — Conservation enforcement at canonical emission incomplete

**Severity:** Critical.

**Repository evidence:** `emit._table_node()` and `_lined_field_group_node()` currently consume legacy/compatibility grid fields while topology is serialized as metadata. `verify_layout()` records harness findings, and `completeness.py` accounts dispositions, but the reviewed architecture did not previously define the canonical success gate precisely.

**Remediation:** The architecture now defines `accepted`, `accepted_unresolved`, `degraded`, and `rejected` outcomes, with explicit behavior for topology failure, legacy/topology disagreement, missing physical evidence, disappeared spans, duplicate claims, and unresolved cells. It explicitly prohibits fallback to successful legacy emission after topology failure.

**Remaining risk:** The implementation must connect the outcome gate to `emit.py`, `verify.py`, and completeness without creating a second canonical hierarchy.

**Acceptance rationale:** The operational contract is now explicit; implementation and failure-injection tests remain required.

### F6 — Stage boundaries unclear

**Severity:** Important architectural correction.

**Repository evidence:** The current flow is `segment_page()` → `detect_page()` → `resolve_page()` → `emit_nodes()`. Table inspection/grouping occurs during segmentation, detection mostly confirms blocks, and resolution folds text and attaches topology.

**Remediation:** The architecture now defines conceptual Stage A evidence normalization, Stage B logical reconstruction, Stage C reconciliation, Stage D conservation/topology validation, and Stage E canonical projection/verification. It explicitly states these are responsibilities, not a request for five new pipeline stages or symmetry-only refactoring.

**Remaining risk:** The eventual implementation boundary may remain distributed across existing modules.

**Acceptance rationale:** Conceptual stages and actual functions are now mapped without presupposing a pipeline refactor.

### F7 — Pipeline ownership lifecycle needed explicit treatment

**Severity:** Important architectural correction.

**Repository evidence:** `segment.py` performs matrixed-first and row-only grouping; `resolve._fold_table_text()` assigns lattice lines and removes assigned flow lines; `resolve_page()` attaches topology; both runner paths invoke the shared page pipeline through different orchestration paths.

**Remediation:** The architecture now includes a lifecycle diagram showing discovery, normalization, existing detector acceptance, provisional reconstruction, reconciliation, ownership transfer, validation, and emission. It explicitly preserves matrixed-first, lattice-protected, row-only-last behavior and requires both runner paths to use equivalent evidence/conservation contracts before moving boundaries.

**Remaining risk:** Runner-level equivalence remains unverified until WP0/WP6 tests execute.

**Acceptance rationale:** Ownership changes and stage responsibilities are now explicit without claiming migration safety.

### F8 — Resource limits internally inconsistent

**Severity:** Important architectural correction.

**Repository evidence:** The initial design proposed 2,000 rows, 256 columns, and 100,000 occupancy cells without defining precedence. Existing `inferred_grid` and frame logic include iterative/nested comparisons but no common resource contract was identified.

**Remediation:** The architecture and implementation plan now state that the occupancy cap is the hard product cap: if `R*C` exceeds the cap, no full matrix is allocated and no content is truncated. They add explicit initial bounds for candidates, rows, columns, occupancy coordinates, boundary clusters, spatial comparisons, reconstruction iterations, and subdivision iterations. Spatial comparisons use a sorted active-interval budget of 1,000,000 per candidate as an initial guardrail subject to WP0 measurement.

**Remaining risk:** Final values require corpus/workload measurement and owner approval.

**Acceptance rationale:** Limit precedence and deterministic degraded behavior are now explicit without claiming the values are final production tuning.

### F9 — Work-package dependency graph incomplete

**Severity:** Important planning correction.

**Repository evidence:** The original plan listed WP0–WP9 but did not fully distinguish the Docling adapter from later convergence or state every dependency.

**Remediation:** The implementation plan now requires WP0 → WP1 → WP2 → WP3 → WP4 → WP5 → WP6 → WP9 for the main path, with WP8 guard definitions/interfaces before WP3 and WP8 enforcement before WP4–WP6. WP7a is a bounded Docling adapter after WP1/WP8, while WP7b convergence depends on WP3–WP5/WP8.

**Remaining risk:** The dependency graph remains a design plan until implementation review approves package boundaries.

**Acceptance rationale:** Reconstruction consumes qualified adapters, reconciliation consumes reconstruction, conservation validates reconciled structure, and integration depends on both.

## Qualification correction

The T01–T24 strategy now distinguishes successful reconstruction from safe degradation/unsupported outcomes. Mandatory successful first-release cases are T01–T17 and T23–T24 when their fixtures provide required evidence. Rotated, nested, cross-page, shaded, and scanned cases may qualify through explicit degraded/unsupported outcomes until dedicated successful paths and fixtures exist. A safe-degradation test never counts as successful feature support.

## Traceability matrix

| Finding | Revised artifact | Resolution location | Remaining approval or risk |
| --- | --- | --- | --- |
| F1 | Architecture, data model, test strategy | Stage B algorithm, pseudocode, boundary/occupancy contracts, Stage B tests | Implementation tolerances and helper integration. |
| F2 | Architecture, data model, test strategy | Content/structural/physical/logical partitions and failure injection | Exact partial-span atom behavior. |
| F3 | Data model, open decisions | Identity namespaces, candidate/boundary IDs, deep immutability, existing normalization preservation | Synthetic line-ID derivation. |
| F4 | Architecture, open decisions, test strategy | Precedence matrix, tie behavior, disagreement tests | Stable sort implementation. |
| F5 | Architecture, implementation plan, test strategy | Four canonical outcomes and emission gate | Implementation connection to emitter/completeness. |
| F6 | Architecture, implementation plan | Conceptual Stage A–E map and actual functions | Avoid unnecessary pipeline refactor. |
| F7 | Architecture, implementation plan, test strategy | Lifecycle diagram and dual-runner ownership tests | Runner equivalence remains unverified. |
| F8 | Architecture, implementation plan, open decisions | Product-cap precedence and explicit comparison budgets | WP0 measurement/approval of final values. |
| F9 | Implementation plan, open decisions | Explicit WP dependency graph and Docling split | Package boundaries require review. |

## Remaining unresolved risks

- No tests were rerun during this design-remediation pass.
- The latest qualification record is evidence of the prior run, not a new baseline.
- The four named failure causes remain hypotheses pending WP0.
- Successful support for rotated, nested, cross-page, shaded, and scanned tables remains deferred or explicitly degraded.
- The final placement of evidence/reconstruction/reconciliation code must preserve independent contracts and must not turn `table_topology.py` into a coupled table-building subsystem.
- The final candidate snapshot versus candidate-reference representation remains an implementation boundary decision.
- Final ownership scope must be bound to the existing reconciliation-group lifecycle.
- Final serialized page/document output budgets remain subject to measurable WP0 limits.

## Review disposition

The F1–F9, F-13–F-22, and F-23–F-27 design corrections are documented, but implementation remains unauthorized. The user must approve the remaining owner decisions, OD2–OD32, before any source changes begin.

## Second-review findings F-13 through F-22

### F-13 — Explicit source ownership assignment

**Severity:** Critical / P0.

**Repository evidence:** `PhysicalTableCell` and `LogicalTableCell` currently carry aggregate source-reference tuples, while `table_builder.snapshot_ink()`/`audit_ink()` account for line/span identity and `TableTopology` accounts for coordinates and physical dispositions. Neither existing record is a lifecycle claim record. `TableCandidateObservation` in `document/models.py` is an operational mutable Pydantic summary.

**Identified defect:** References do not say which candidate claimed an atom, whether the claim is provisional or final, whether it was transformed/partitioned, whether it remains flow, or whether another candidate competes for it.

**Required correction:** Add immutable `SourceOwnershipAssignment` records with source atom, candidate, logical cell, lifecycle, disposition, transformation/parent atom, competing claims, and reason. Permit multiple provisional claims, but require one final disposition per source atom and one final cell owner for represented content. Preserve existing word/span slicing boundaries; arbitrary character splitting is invalid.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` §“Explicit source ownership and disposition”; architecture Stage A, Stage B, and ownership/conservation sections; test strategy F-13 and competing-detector fixtures.

**Remaining limitations:** Exact atom derivation for transformed fragments must follow the existing capture/word-slice contract during implementation.

**Acceptance rationale:** The ownership partition is now independently representable and validateable rather than inferred from aggregate references.

### F-14 — Candidate and extraction identity consistency

**Severity:** Major / P1.

**Repository evidence:** `SourceReference.stable_id` includes `extraction_id`; capture derives deterministic extraction identity; archive models carry source and extraction schema fields. The prior candidate sketch omitted extraction-aware page identity.

**Identified defect:** Equivalent and changed extraction instances were not distinguished consistently by candidate identity.

**Required correction:** Separate `document_id`, source artifact SHA-256, extraction run ID, schema version, page ID, candidate ID, boundary ID, and cell ID. Define canonical JSON/UTF-8 hashing, sorted set-like fields, semantic ordered fields, and the existing coordinate serialization policy. Equivalent runs retain IDs; changed source/configuration/schema creates new evidence IDs.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` §“Identity, namespace, and coordinate contracts” and §“Boundary identity”; test strategy F-14 vectors.

**Remaining limitations:** The implementation must bind the design to the existing extraction payload and coordinate serialization helper without inventing a second rounding policy.

**Acceptance rationale:** Identity generation is deterministic and independently reproducible with explicit stability boundaries.

### F-15 — Deep immutability consistency

**Severity:** Major / P1.

**Repository evidence:** Existing topology records are frozen dataclasses but current `TableCandidateObservation`, `Span`, and layout models are mutable Pydantic models with list fields.

**Identified defect:** Treating the mutable compatibility observation as immutable evidence would make frozen/shallow guarantees false.

**Required correction:** Keep existing mutable models as operational compatibility summaries. Make normalized evidence, ownership, mappings, and topology recursively immutable with tuples/frozen nested records; adapters defensively copy at the boundary; JSON mutability exists only at serialization boundaries.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` §“Deep immutability” and §“Candidate observation extension and immutability boundary”; test strategy F-15 mutation isolation tests.

**Remaining limitations:** Pydantic model configuration and serialization implementation remain to be selected after owner approval.

**Acceptance rationale:** The contract no longer claims deep immutability for the existing mutable compatibility model.

### F-16 — Existing `TableTopology` defaults and legacy promotion

**Severity:** Major / P1.

**Repository evidence:** Current `table_topology.py` defines `status="valid"`, `observation_status="compatibility_projection"`, tuple normalization, and deterministic JSON serialization.

**Identified defect:** The prior sketch changed those defaults to unresolved and could silently reinterpret old persisted topologies.

**Required correction:** Preserve actual constructor defaults and serialized fields. Add explicit schema, source-verification, and canonical-outcome fields. Old valid/no-evidence payloads remain unverified compatibility projections; deserialization never promotes them. Promotion requires shadow comparison, ownership, mapping, and conservation validation.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` §“TableTopology additive contract” and §“Legacy topology compatibility and promotion”; test strategy F-16.

**Remaining limitations:** Actual migration code and persisted-payload corpus tests remain unauthorized.

**Acceptance rationale:** Compatibility semantics and source verification are now disjoint and additive.

### F-17 — Bidirectional physical/logical mapping

**Severity:** Major / P1.

**Repository evidence:** Current `LogicalTableCell.physical_cells` points forward, but current `PhysicalTableCell` has no logical owner field or authoritative reverse index.

**Identified defect:** Forward references alone cannot prove every physical observation has one final disposition and compatible owner.

**Required correction:** Add immutable `PhysicalLogicalMapping` records as the authoritative reverse index and `PhysicalTableCell.logical_owner` as a checked denormalized reference. Validate normal, empty, merged origin/continuation, unresolved, missing, and incompatible mappings.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` §“Physical-to-logical mapping”; test strategy F-17 and merged-header fixtures.

**Remaining limitations:** The existing topology representation may store origins only, so continuation serialization must follow the current projection contract.

**Acceptance rationale:** Both directions, span origins, and missing-evidence behavior are independently enforceable.

### F-18 — Executable reconciliation precedence

**Severity:** Major / P1.

**Repository evidence:** Existing lattice protection, frame ownership, inferred-grid quorum, row-only qualification, and native matching are distributed across `table_builder.py`, `segment.py`, `tables.py`, and topology attachment.

**Identified defect:** A sort order ending in candidate ID can arbitrarily select an incorrect candidate when evidence is equal or structurally conflicting.

**Required correction:** Define candidate grouping by page/source overlap; compare source agreement, region agreement, detector precedence, independent evidence dimensions, missing evidence, dimension conflicts, and conservation. Candidate ID orders equivalent records only; equal structural evidence is unresolved.

**Exact resolution:** `table-reconstruction-phase2-architecture.md` Stage C; open decisions OD19; test strategy F-18 pairwise matrix.

**Remaining limitations:** Existing geometry ownership semantics and exact detector precedence keys require implementation-time binding.

**Acceptance rationale:** Destructive selection is no longer justified by deterministic sorting alone.

### F-19 — Disjoint canonical outcome state machine

**Severity:** Major / P1.

**Repository evidence:** Existing verification/completeness paths distinguish findings and page verdicts, while the proposed four outcomes previously overlapped in downstream meaning.

**Identified defect:** `accepted_unresolved`, `degraded`, and `rejected` could represent contradictory table/page/document states.

**Required correction:** Define mutually exclusive predicates and the state machine `provisional → reconciled → validated → outcome`. `completed` is algorithmic termination only. `accepted` requires complete clean validation plus explicit source verification; `accepted_unresolved` permits only explicit non-required unresolved positions; `degraded` preserves attributable but incomplete evidence; `rejected` covers unsafe or dirty output.

**Exact resolution:** `table-reconstruction-phase2-architecture.md` §“Canonical outcome state machine”; test strategy F-19.

**Remaining limitations:** Integration with actual emitter and completeness status remains unimplemented and unauthorized.

**Acceptance rationale:** Table, page, document, and completeness consequences are specified without allowing status combinations to imply success accidentally.

### F-20 — End-to-end resource-limit dependencies

**Severity:** Major / P1.

**Repository evidence:** Existing proposed limits covered matrix/reconstruction work but not candidate collection, adapters, reconciliation, validation, serialization, or emission.

**Identified defect:** WP6 could integrate a path that bypassed mandatory guards, and excess-candidate preservation was underspecified.

**Required correction:** Make WP8 guard definitions/interfaces precede WP3 and WP8 enforcement precede WP4–WP6. Define stage budgets, bounded retention as IDs/references, deterministic limit findings, and fail-closed behavior when complete validation is prevented.

**Exact resolution:** `table-reconstruction-phase2-architecture.md` resource contract; implementation plan WP3–WP8 and dependency graph; open decision OD21; test strategy F-20.

**Remaining limitations:** Final budgets remain subject to WP0 measurement and owner approval.

**Acceptance rationale:** Resource controls now cover the full pipeline and cannot be bypassed through legacy projection.

### F-21 — Structural evidence partition semantics

**Severity:** Major / P1.

**Repository evidence:** Existing design allowed structural references to be shared but placed missing/conflicted/unsupported states in one equation with observed evidence.

**Identified defect:** A missing obligation could be mistaken for an observed element, and support sharing could look like duplicate ownership.

**Required correction:** Separate `ObservedStructuralEvidence` dispositions from `MissingStructuralObligations`. Give each observed identity one disposition and allow multiple support relationships. Structural sharing is never content ownership.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` structural accounting section; architecture Stage A/Stage C; open decision OD22; test strategy F-21.

**Remaining limitations:** The final support-role record shape must align with the chosen evidence module boundary.

**Acceptance rationale:** Structural identity, support multiplicity, missing obligations, and conflict records are independently testable.

### F-22 — Stage B geometry and termination edge cases

**Severity:** Major / P2.

**Repository evidence:** Existing capture preserves page geometry and rotation, while lattice/inferred-grid helpers own rule stitching and slot semantics; the prior algorithm did not define partial/degenerate/drawing-only behavior.

**Identified defect:** A provisional algorithm could invent boundaries or treat completion as acceptance for incomplete or transformed geometry.

**Required correction:** Define non-inventive outcomes for missing/partial boundaries, coincident/fragmented rules, crossing/partial source atoms, transformed coordinates, zero-area geometry, text-free physical rows, and drawing-only candidates. Reuse existing helper semantics and separate `terminated_by` from canonical outcome.

**Exact resolution:** `table-reconstruction-phase2-architecture.md` Stage B geometry edge cases; open decision OD23; test strategy F-22.

**Remaining limitations:** Exact existing helper tolerances and transformed-coordinate fixtures require WP0/implementation review.

**Acceptance rationale:** Every listed edge case has an explicit behavior and cannot become successful solely through algorithm termination.

## Mandatory adversarial examples

### Scenario A — Competing detectors

One native span `span:S` is observed by native, lattice, and alignment candidates `candidate:N`, `candidate:L`, and `candidate:A`. The normalized evidence contains three candidate observations and three provisional `SourceOwnershipAssignment` records for `span:S`. Reconciliation either creates one final `FINAL_CELL_OWNER` under a strict structural winner and marks the other claims rejected, or preserves all claims with an unresolved conflict. No final assignment may name two cells, and no content atom may be represented twice.

### Scenario B — Shared structural boundary

One vertical rule `boundary:B` supports the right edge of cell `cell:1` and the left edge of `cell:2`, and appears in candidate observations `candidate:L` and `candidate:M`. The record set contains one structural identity plus multiple support relationships. Both cells may reference `boundary:B`; content ownership remains exclusive and the structural partition remains clean.

### Scenario C — Merged header

Physical observation `physical:H` maps once to the origin of a header spanning logical coordinates `(0,0)`, `(0,1)`, and `(0,2)`. The coverage index contains one `origin` record and two `continuation` records pointing to `cell:H`; those continuation records do not own `physical:H`. The topology contains one canonical header origin and projection emits no duplicate covered cells.

### Scenario D — Empty versus missing

An observed ruled empty cell is `explicit_empty`; a coordinate outside the accepted logical structure is `explicit_logical_absence`; a position whose geometry cannot be established is `unresolved` with a missing obligation. These are three different records and cannot be normalized to one empty string or one `EMPTY` state.

### Scenario E — Reconciliation conflict

Candidates `candidate:X` and `candidate:Y` have equal structural evidence but dimensions `2×3` and `3×2`. Both observations, source claims, and a stable `dimension_conflict` identity are preserved. The outcome is unresolved/degraded according to projection safety; candidate ID ordering does not select a winner.

### Scenario F — Dirty conservation

After reconstruction, source span `span:D` disappears before projection. The ownership validator reports a conservation failure, retains the source reference and finding, and produces `rejected` (or non-success degraded only when the source remains safely attributable). Normal successful table emission is prohibited.

### Scenario G — Resource exhaustion

A candidate requests more than 100,000 occupancy coordinates. No full matrix is allocated and no content is truncated. The bounded result retains candidate/source IDs and a `resource_limit` finding, returns deterministic degraded/unresolved output, and cannot use legacy fields to claim successful emission.

### Scenario H — Legacy topology

An old payload has `status="valid"` and no new evidence fields. It round-trips with historical fields unchanged, is interpreted as `compatibility_projection` with `source_verification="not_verified"`, and cannot claim source verification or `accepted` until shadow validation and conservation pass.

## Follow-up findings F-23 through F-27

### F-23 — Mutable compatibility observations embedded in immutable topology

**Severity:** Major / P1.

**Repository evidence:** `TableCandidateObservation` in `document/models.py` is a mutable Pydantic model with nested lists. A tuple of those objects does not provide deep immutability.

**Identified defect:** The previous topology sketch stored `tuple[TableCandidateObservation, ...]`, contradicting the immutable topology contract.

**Required correction:** Store immutable `CandidateObservationSnapshot` records or immutable candidate IDs/references in `TableTopology`. Keep mutable compatibility observations outside the immutable contract and defensively snapshot them at normalization.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` §“Candidate observation extension and immutability boundary” and §“TableTopology additive contract”; test strategy F-15 and immutable-snapshot fixtures; open decision OD24.

**Remaining limitation:** The implementation must choose whether snapshots or IDs are the serialized compatibility boundary.

**Acceptance rationale:** Mutating an operational observation after topology construction cannot alter topology or its serialized representation.

### F-24 — Reconciliation-wide final ownership scope

**Severity:** Major / P1.

**Repository evidence:** Candidate observations intentionally permit competing claims for the same source atom, while the prior ownership rule referred only to a candidate scope.

**Identified defect:** Candidate-local validation could allow two independently valid candidates to finalize different owners for one source atom.

**Required correction:** Add `ownership_scope_id` and validate final dispositions across the complete reconciled candidate group/table source-atom universe. Provisional claims remain candidate-specific; final ownership is global to the reconciliation scope.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` ownership lifecycle; architecture ownership contract; test strategy global-ownership scenario; open decision OD25.

**Remaining limitation:** The implementation must bind reconciliation-group identity to the existing page/table matching lifecycle.

**Acceptance rationale:** Two candidates cannot both finalize the same source atom for different cells.

### F-25 — Physical observation versus logical-coordinate coverage

**Severity:** Major / P1.

**Repository evidence:** The prior `PhysicalLogicalMapping` example allowed origin and continuation roles while also requiring one final mapping per physical observation. The merged-header example did not distinguish physical mapping from coordinate coverage.

**Identified defect:** Reusing one physical observation for multiple continuation mappings would violate one-final-mapping semantics.

**Required correction:** Restrict physical mappings to at most one logical origin/empty/unresolved/unsupported disposition per physical observation. Add `LogicalCoordinateCoverage` for origin and continuation coordinates. A merged header has one physical mapping and one origin plus two continuation coverage records.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` §“Physical-to-logical mapping”; architecture ownership contract; test strategy F-17 merged-mapping fixture; open decision OD26.

**Remaining limitation:** The implementation must preserve the existing origin-only versus explicit-continuation projection convention.

**Acceptance rationale:** Physical ownership, logical coverage, and canonical emission are independently validated without duplicate physical claims.

### F-26 — Canonical outcome precedence

**Severity:** Major / P1.

**Repository evidence:** Clean explicit unresolved evidence and incomplete provider/geometry/resource qualification could previously satisfy both `accepted_unresolved` and `degraded` descriptions.

**Identified defect:** Outcome predicates were not mechanically disjoint at their boundary.

**Required correction:** Apply ordered selection: unsafe/dirty state → `rejected`; incomplete validation or qualification → `degraded`; completed validation with only non-required unresolved positions → `accepted_unresolved`; complete verified evidence → `accepted`.

**Exact resolution:** `table-reconstruction-phase2-architecture.md` canonical outcome state machine; test strategy F-19 boundary tests; open decision OD27.

**Remaining limitation:** Actual emitter/completeness integration remains unimplemented.

**Acceptance rationale:** The same input cannot satisfy two outcome predicates when the normative decision order is applied.

### F-27 — Structural evidence and missing-obligation record contracts

**Severity:** Major / P1.

**Repository evidence:** The design named `ObservedStructuralEvidence`, `MissingStructuralObligations`, and `StructuralSupport`, but only `StructuralSupport` had a concrete record sketch.

**Identified defect:** Observed structural identities and missing obligations were not independently representable or type-validated.

**Required correction:** Define immutable `ObservedStructuralEvidence`, `MissingStructuralObligation`, and `StructuralSupport` records with identities, dispositions, geometry, source scope, support relations, and validation rules preventing missing records from entering the observed universe.

**Exact resolution:** `table-reconstruction-phase2-data-model.md` structural evidence contracts and additive topology fields; architecture conservation contract; test strategy F-21; open decision OD28.

**Remaining limitation:** Final module placement remains subject to OD1 and implementation import-boundary review.

**Acceptance rationale:** Structural identity, missing obligations, conflicts, unsupported states, and shared support are independently serializable and testable.

## Final adversarial findings F-28 through F-35

### F-28 — Physical owner role still permitted continuation semantics

**Severity:** Major / P1. **Disposition:** `RESOLVED WITH IMPLEMENTATION GATE` after remediation.

The source contract exposed `LogicalCellReference.role="continuation"` even though continuations were moved to logical-coordinate coverage. The data model now restricts physical-owner references and `PhysicalLogicalMapping` to origin/empty/unresolved/unsupported/failed roles; continuation ownership exists only in `LogicalCoordinateCoverage`. Acceptance requires a merged-cell fixture proving one physical mapping and separate continuation coverage records.

**Affected artifacts:** data model physical/logical mapping; architecture ownership contract; test strategy merged mapping fixture; OD26.

### F-29 — Logical-coordinate coverage nullability and dispositions

**Severity:** Major / P1. **Disposition:** `REFINED BY F-37; resolved in documentation with implementation gate.`

`LogicalCoordinateCoverage.logical_cell_id` is now nullable. `origin` and `continuation` require a logical cell and valid origin relationship; `explicit_empty` requires a logical empty cell tied to an observed empty mapping; `explicit_absence` requires no logical cell and no physical observations; `unresolved` requires no fabricated logical cell, an unresolved finding, and a non-accepted outcome. Coordinates are unique within a table and cannot receive contradictory coverage dispositions.

**Affected artifacts:** data model coverage contract; architecture ownership contract; test strategy absent/unresolved fixtures; OD26.

### F-30 — Ownership disposition versus content conservation

**Severity:** Major / P1. **Disposition:** `REFINED BY F-40; resolved in documentation with implementation gate.`

`EXPLICITLY_REJECTED` now maps to a distinct table-claim `explicitly_rejected` category. The document-wide flow partition is separate: rejected or unclaimed atoms have one linked ordinary-flow assignment and one emission, while the diagnostic rejected claim remains auditable. No atom is counted twice within either partition, and rejected atoms cannot support accepted table output.

**Affected artifacts:** data model conservation equation and lifecycle matrix; architecture acceptance predicate; test strategy rejected-source fixture.

### F-31 — Candidate versus reconciliation-wide acceptance scope

**Severity:** Major / P1. **Disposition:** `RESOLVED WITH IMPLEMENTATION GATE` after remediation.

The data model now defines candidate scope, reconciliation group, ownership scope, table scope, and source-atom universe. The accepted predicate uses ownership-scope content atoms and final dispositions rather than candidate-local claims. Final ownership, conservation, canonical acceptance, and emission all use the reconciliation-wide scope.

**Affected artifacts:** data model scope definitions; architecture accepted predicate; implementation plan WP4/WP5; test strategy global ownership fixture.

### F-32 — Ownership lifecycle/disposition combinations

**Severity:** Major / P1. **Disposition:** `RESOLVED WITH IMPLEMENTATION GATE` after remediation.

The data model now defines a lifecycle/disposition matrix. Provisional records permit only provisional claims; reconciled records preserve claims and rejection/unresolved decisions without becoming final ownership; final records permit one owner or one explicit non-owner disposition per atom. Final owners require accepted in-scope candidates and logical cells; all non-owner final dispositions require `logical_cell_id=None` and a reason. Scope, candidate, duplicate, and owner cardinality validators are explicit.

**Affected artifacts:** data model ownership lifecycle; architecture global ownership; test strategy invalid-lifecycle fixtures; OD25.

### F-33 — Missing structural obligation geometry

**Severity:** Major / P1. **Disposition:** `RESOLVED WITH IMPLEMENTATION GATE` after remediation.

`MissingStructuralObligation` now includes `coordinate_system` and `expected_bbox`. x/y obligations require finite point and interval geometry with ordered endpoints and no bbox; both-axis obligations require a finite positive-area bbox and no scalar geometry. Source scope and related evidence references must resolve, and mixed/reversed/missing geometry is invalid.

**Affected artifacts:** data model structural contracts; test strategy invalid-obligation fixtures; OD28.

### F-34 — Structural evidence/support referential integrity

**Severity:** Major / P1. **Disposition:** `RESOLVED WITH IMPLEMENTATION GATE` after remediation.

The support relationship is now bidirectionally authoritative: evidence support IDs resolve to support records, and support records resolve to evidence. Support IDs are unique, target references must resolve, shared support is legal, and orphan/unknown/duplicate/conflicted-without-finding records are invalid.

**Affected artifacts:** data model structural contracts; architecture structural conservation; test strategy orphan/shared-support fixtures; OD28.

### F-35 — Canonical outcome decision totality

**Severity:** Major / P1. **Disposition:** `REFINED BY F-36; not complete until the revised truth table and validator contract are implemented.`

The architecture now defines a stricter total `choose_outcome` contract with contradictory-flag validation, explicit conservation-validation completeness, shadow-comparison completeness/agreement, and a truth table. The prior function was not sufficient because dirty conservation was checked after the non-required-unresolved branch; F-36 closes that defect at design level.

**Affected artifacts:** architecture outcome function and table; implementation plan WP5; test strategy total-outcome tests; OD27.

## F-28–F-35 traceability matrix

| Finding | Severity | Disposition | Exact resolution | Remaining implementation gate |
| --- | --- | --- | --- | --- |
| F-28 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Origin-only physical mapping plus logical-coordinate coverage | Bind mapping to current projection. |
| F-29 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Nullable logical cell and role-specific coverage invariants | Implement coordinate uniqueness validator. |
| F-30 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Explicit rejected conservation category | Integrate rejection into completeness/emission. |
| F-31 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Authoritative ownership/table scope definitions and accepted predicate | Bind scope to reconciliation lifecycle. |
| F-32 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Lifecycle/disposition matrix and scope/cardinality validators | Implement transition validator. |
| F-33 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Axis-specific finite geometry and source-scope rules | Implement geometric validation. |
| F-34 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Bidirectional evidence/support referential integrity | Implement support-index validation. |
| F-35 | Major/P1 | RESOLVED WITH IMPLEMENTATION GATE | Total ordered outcome function and boundary fixtures | Integrate with emitter/completeness. |

## New adversarial findings F-36 through F-41

### F-36 — Outcome acceptance bypassed conservation cleanliness

**Severity:** Critical / P0. **Disposition:** `CONFIRMED; resolved in documentation, implementation-gated.`

The prior pseudocode returned `accepted_unresolved` before checking `conservation_clean`, while its table required clean conservation. The revised architecture checks contradictory flags, unsafe/dirty state, and conservation validation completeness before any success branch; it requires completed agreeing shadow comparison for `accepted_unresolved` and `accepted`, and adds a truth table. The test strategy adds dirty-conservation, contradictory-flag, incomplete-conservation, shadow-incomplete, and shadow-disagreement fixtures.

### F-37 — Physical empty coverage was not representable

**Severity:** Major / P1. **Disposition:** `CONFIRMED; resolved in documentation, implementation-gated.`

The prior roles could represent physical `empty` mapping and logical absence, but had no coverage role for an observed empty coordinate. The contract now distinguishes `explicit_empty` coverage tied to a logical empty cell, `explicit_absence` with no physical IDs, and `unresolved` with only unresolved physical IDs. The expected canonical and completeness behavior is explicit, including a conflicting physical-empty/logical-populated negative fixture.

### F-38 — Mapping identity was not demonstrably table-qualified

**Severity:** Major / P1. **Disposition:** `CONFIRMED; resolved in documentation, implementation-gated.`

The prior mapping sketch carried a logical-cell ID but no authoritative table/scope fields and the physical cell had no observation identity. The contract now requires qualified `table_id`, `ownership_scope_id`, `physical_observation_id`, `cell_id`, and `observation_id` namespaces and bidirectional scope checks. Cross-table and cross-scope negative fixtures are required.

### F-39 — Structural support target rules were underspecified

**Severity:** Major / P1. **Disposition:** `CONFIRMED; resolved in documentation, implementation-gated.`

The prior “at least one valid target” rule did not define role-specific required/forbidden fields or zero-support semantics. The revised contract defines exact targets for `boundary`, `cell_edge`, `candidate`, and `diagnostic`, rejects multiple targets and cross-scope references, permits rejected-candidate support only diagnostically, and restricts zero-support evidence to `UNSUPPORTED`/`CONFLICTED` with findings.

### F-40 — Rejected table claims and document flow could double-count

**Severity:** Critical / P0. **Disposition:** `CONFIRMED; resolved in documentation, implementation-gated.`

The prior content equation included `explicitly_rejected` while prose also retained rejected content in ordinary flow without defining two accounting universes. The revised model separates table-claim ownership from document-wide flow, adds an explicit `FlowAssignment`, and requires one linked ordinary-flow emission for rejected/unclaimed atoms without counting the atom twice in either partition.

### F-41 — Degraded outcomes overclaimed exhaustive conservation

**Severity:** Major / P1. **Disposition:** `CONFIRMED; resolved in documentation, implementation-gated.`

The prior property block asserted exhaustive conservation for every accepted or degraded topology, although degraded can mean validation stopped before the partition was established. The test strategy now requires exhaustive partition assertions only when conservation validation is complete and limits degraded assertions to captured-source completeness, explicit failures, bounded evidence, attribution, and non-success status.

## F-36–F-41 traceability matrix

| Finding | Severity | Exact resolution artifacts/locations | Remaining gate |
| --- | --- | --- | --- |
| F-36 | Critical/P0 | Architecture canonical outcome function and truth table; test strategy outcome matrix and adversarial fixtures; OD20/OD27 | Implement contradictory-state and conservation-completeness validation. |
| F-37 | Major/P1 | Data model physical/logical mapping examples; test strategy mapping and empty-state fixtures; OD2/OD18/OD26 | Implement explicit-empty coverage and completeness projection. |
| F-38 | Major/P1 | Data model identity namespaces and mapping referential rules; test strategy cross-table fixtures | Implement qualified IDs and bidirectional indexes. |
| F-39 | Major/P1 | Data model structural support rules; test strategy role matrix fixtures; OD22/OD28 | Implement role-specific support validation. |
| F-40 | Critical/P0 | Data model FlowAssignment and separate partitions; test strategy rejected-flow fixture; OD14/OD20 | Implement flow handoff and exactly-once emission/accounting. |
| F-41 | Major/P1 | Test strategy property invariants and partial-validation fixtures; architecture degraded outcome | Implement validation-state-aware assertions and diagnostic projection gate. |

## New residual findings F-42 through F-45

### F-42 — FlowAssignment linkage and cardinality

**Severity:** Critical / P0. **Disposition:** `CONFIRMED; remediated in documentation, implementation-gated.`

The earlier `FlowAssignment` sketch did not define a disposition/cardinality matrix, document-wide uniqueness key, or complete linkage rules. The data model now defines one final representation per `(document_id, source_atom_id)`, exact canonical-table/ordinary-flow/unresolved/extraction-failed rows, source/scope equality, permitted null links only for genuinely unclaimed/failure cases, and deterministic duplicate/mismatch findings. The test strategy adds authored vectors for rejected, unclaimed, table-owned, failed, duplicate, cross-scope, and source-mismatch cases.

### F-43 — Reconciled ownership transition lineage

**Severity:** Major / P1. **Disposition:** `CONFIRMED; remediated in documentation, implementation-gated.`

The prior lifecycle matrix did not require a reconciled record to retain candidate identity or link to its provisional claim. `prior_assignment_id` is now required for reconciled/transitioned records, candidate identity is retained on reconciled claims, and final non-owner assignments cannot erase that claim. Lifecycle vectors cover accepted/rejected/unresolved transitions and invalid references.

### F-44 — Required-evidence and source-verification outcome gates

**Severity:** Critical / P0. **Disposition:** `CONFIRMED; remediated in documentation, implementation-gated.`

The prior function could return `accepted_unresolved` before checking source verification and had no explicit required-evidence predicate. The revised contract defines `required_evidence_complete`, explicit inconsistency flags, and requires complete required evidence plus verified source identity for both successful outcomes. Unverified unresolved output is now explicitly `degraded`; the truth table and authored vectors cover the boundary.

### F-45 — Logical coverage ownership-scope qualification

**Severity:** Major / P1. **Disposition:** `CONFIRMED; remediated in documentation, implementation-gated.`

`LogicalCoordinateCoverage` previously carried `table_id` but not `ownership_scope_id`, despite requiring scope equality in prose. The revised record carries ownership scope explicitly, and coverage, logical-cell, physical-observation, and mapping references must agree. Cross-table and cross-scope vectors are specified.

## F-42–F-45 traceability matrix

| Finding | Severity | Exact resolution artifacts/locations | Remaining gate |
| --- | --- | --- | --- |
| F-42 | Critical/P0 | Data model FlowAssignment cardinality matrix and document ledger; architecture representation ledger; test strategy authored flow vectors; OD29 | Implement document-level uniqueness and exactly-once emission validator. |
| F-43 | Major/P1 | Data model lifecycle matrix and `prior_assignment_id`; test strategy lifecycle vectors; OD30 | Implement transition-lineage validation. |
| F-44 | Critical/P0 | Architecture outcome function/truth table; test strategy outcome vectors; OD20/OD27/OD31 | Implement required-evidence/source-verification gates and contradiction detection. |
| F-45 | Major/P1 | Data model coverage scope field/rules; test strategy cross-scope vectors; OD26/OD32 | Implement scope-qualified coverage validation. |

## F-13–F-22 traceability matrix

| Finding | Severity | Resolution artifacts/locations | Remaining limitation | Disposition |
| --- | --- | --- | --- | --- |
| F-13 | Critical/P0 | Data model ownership records; architecture lifecycle/conservation; test strategy ownership fixtures | Exact transformed atom derivation | Resolved in design; implementation-gated. |
| F-14 | Major/P1 | Data model identity tables/formulas; test vectors | Binding to existing extraction payload | Resolved in design; implementation-gated. |
| F-15 | Major/P1 | Data model immutability boundary; mutation tests | Pydantic implementation choice | Resolved in design; implementation-gated. |
| F-16 | Major/P1 | Data model actual defaults/promotion; legacy tests | Migration code not implemented | Resolved in design; implementation-gated. |
| F-17 | Major/P1 | Data model reverse mapping; mapping fixtures | Continuation representation binding | Resolved in design; implementation-gated. |
| F-18 | Major/P1 | Architecture executable comparison; OD19; pairwise tests | Existing tolerance/key binding | Resolved in design; implementation-gated. |
| F-19 | Major/P1 | Architecture state machine; outcome tests | Emitter/completeness integration | Resolved in design; implementation-gated. |
| F-20 | Major/P1 | Architecture stage budgets; implementation dependencies; OD21; limit tests | Final measured budgets | Resolved in design; WP0/owner-gated. |
| F-21 | Major/P1 | Data model separate structural universes; OD22; sharing tests | Support-role module placement | Resolved in design; implementation-gated. |
| F-22 | Major/P2 | Architecture edge-case table; OD23; geometry tests | Helper tolerance/fixture binding | Resolved in design; implementation-gated. |

## F-23–F-27 traceability matrix

| Finding | Severity | Resolution artifacts/locations | Remaining limitation | Disposition |
| --- | --- | --- | --- | --- |
| F-23 | Major/P1 | Immutable candidate snapshots; topology contract; OD24; mutation-isolation tests | Snapshot versus ID boundary | Resolved in design; implementation-gated. |
| F-24 | Major/P1 | Reconciliation-wide ownership scope; global conflict tests; OD25 | Group identity binding | Resolved in design; implementation-gated. |
| F-25 | Major/P1 | Physical mapping plus logical coverage model; merged-header tests; OD26 | Existing projection convention | Resolved in design; implementation-gated. |
| F-26 | Major/P1 | Normative outcome precedence; boundary tests; OD27 | Emitter/completeness integration | Resolved in design; implementation-gated. |
| F-27 | Major/P1 | Concrete structural evidence/obligation records; support tests; OD28 | Final module placement | Resolved in design; implementation-gated. |

## Cross-document consistency result

The reviewed documents now use one definition for identity, source atoms, ownership scope, physical mapping, logical coverage, structural evidence, missing obligations, outcome precedence, legacy compatibility, flow handoff, lifecycle lineage, required evidence, and WP8 ordering. The test strategy contains relationship-level fixtures and authored record vectors for F-28–F-45. OD2–OD32 remain recommendations requiring owner approval; OD12/OD13 additionally require WP0 evidence.

The design is compatible with the inspected repository as an additive target contract: it preserves current topology defaults and mutable operational observations outside the immutable target, does not claim that current source implements the new records, and retains current compatibility emission and completeness behavior until migration gates pass.

## Final review disposition

The final review did not run tests and did not authorize implementation. Material F-36–F-45 defects were confirmed and remediated in the design documentation. The contracts are sufficiently explicit for owner decision, while implementation and qualification remain gated. The current qualification record remains `NOT READY`, and WP0 remains a mandatory read-only baseline before implementation.

**APPROVE FOR OWNER DECISION**
