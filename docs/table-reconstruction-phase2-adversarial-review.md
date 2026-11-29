# Phase 2 Adversarial Review Remediation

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

**Remediation:** The implementation plan now requires WP0 → WP1 → WP2 → WP3 → WP4 → WP5 → WP6 → WP9 for the main path, with WP7a Docling adapter parallel after WP1 and WP7b convergence dependent on WP3–WP5. WP8 depends on common contracts and precedes qualification.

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

## Review disposition

The F1–F9 design corrections are documented, but implementation remains unauthorized. The user must approve the remaining owner decisions, especially OD1–OD13 as applicable, before any source changes begin.
