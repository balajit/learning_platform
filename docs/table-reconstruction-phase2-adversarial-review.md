# Phase 2 Architecture Remediation v1.2 — Second Adversarial Review

## Status

This document records the bounded design-remediation pass requested after adversarial review of commit `3ff22a7`. It is documentation only. No implementation source, tests, fixtures, dependencies, or render pins were modified or rerun for this remediation. The revised design remains **not approved for implementation** pending another review.

## Baseline evidence

The historical Phase 1 focused checkpoint was 56 passed, 4 failed, and 7 warnings. The current qualification record in `docs/reviews/table-equation-reconstruction-qualification.md` records 90 passed and 6 warnings for its focused selection, 27 failed and 1,619 passed in the full configured suite, and readiness `NOT READY`. These selections have different membership and must not be conflated. The four named tests remain hypotheses until WP0 reproduces and classifies them; `test_ledger.md` currently records them as observed/unclassified.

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

The F1–F9, F-13–F-22, and F-23–F-27 design corrections are documented, but implementation remains unauthorized. The user must approve the remaining owner decisions, OD2–OD28, before any source changes begin.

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

Physical observation `physical:H` is the origin of a header spanning logical coordinates `(0,0)`, `(0,1)`, and `(0,2)`. The mapping index contains one `origin` mapping and two `continuation` mappings pointing to `cell:H`. The topology contains one canonical header origin, continuation dispositions are explicit, and projection emits no duplicate covered cells.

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
