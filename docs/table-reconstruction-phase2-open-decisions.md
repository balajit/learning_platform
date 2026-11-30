# Phase 2 Table Reconstruction Open Decisions

## Status

These decisions require adversarial review before implementation. Recommendations below are proposals, not accepted implementation changes.

## Stage A design decision

Stage A is defined as evidence normalization, not logical reconstruction. Its output is a deterministic, source-linked observation envelope for every existing detector/provider path. Stage A must not move lines, accept new table candidates, infer logical spans, or change current detector gates.

The recommended Stage A boundary is:

```text
specialized detector/provider result
    → normalized candidate evidence
    → Stage B detector-independent logical reconstruction
```

Stage A approval therefore authorizes only the evidence contract and adapter design. It does not authorize borderless-table promotion, topology-authoritative emission, or stage-boundary refactoring.

**Approval needed:** Confirm this narrow Stage A boundary before any implementation begins.

## Decision resolution register

The following records make OD1–OD13 explicit. A recommendation is not approval; every item marked owner approval remains blocked until the user accepts it.

### OD1 — Evidence model placement

- **Problem:** Evidence normalization, reconstruction, reconciliation, and topology validation must remain independently testable without duplicating models.
- **Alternatives:** Put all records in existing modules; add one focused `table_evidence.py`; create separate evidence/reconstruction/reconciliation packages.
- **Recommended decision:** Keep candidate summaries in `models.py`, topology in `table_topology.py`, and add one focused evidence module only if import boundaries require it. Keep reconstruction and reconciliation APIs separate even if implemented near existing modules.
- **Data-model consequence:** `NormalizedTableEvidence` and boundary records remain distinct from `TableTopology`.
- **Pipeline consequence:** Adapters produce evidence; topology does not discover candidates or run detector heuristics.
- **Required tests:** Model serialization, adapter identity, no-ownership-mutation, and import-cycle tests.
- **Owner approval:** Required if a new module is introduced; otherwise implementation-time confirmation is sufficient.

### OD2 — Occupancy vocabulary compatibility

- **Problem:** Logical occupancy must distinguish populated, empty, spanned, and unresolved without losing existing physical/extraction states.
- **Alternatives:** Replace `CellState`; coexist with `CellState`; encode occupancy only as strings in metadata.
- **Recommended decision:** Coexist. Add logical occupancy and preserve `CellState` plus existing `__post_init__` normalization.
- **Data-model consequence:** Add immutable occupancy fields and deterministic compatibility mapping.
- **Pipeline consequence:** Physical extraction status remains distinct from logical reconstruction status.
- **Required tests:** Existing topology tests, round-trip serialization, empty-versus-spanned cases, and unresolved mapping tests.
- **Owner approval:** Required.

### OD3 — Topology authority migration

- **Problem:** Legacy grids can currently remain emission authorities after topology is attached.
- **Alternatives:** Immediate replacement; shadow comparison; staged projection.
- **Recommended decision:** Shadow comparison followed by topology-authoritative projection. A mismatch cannot fall back to successful legacy emission.
- **Data-model consequence:** Topology carries compatibility comparison findings and projection status.
- **Pipeline consequence:** Emission must receive a validated outcome before selecting legacy compatibility views.
- **Required tests:** Topology/legacy mismatch failure injection, all existing emission tests, both runner paths.
- **Owner approval:** Required.

### OD4 — Detection versus resolution boundary

- **Problem:** Existing ownership work occurs in `segment_page()`, while `resolve_page()` already performs table folding and topology attachment.
- **Alternatives:** Move all grouping to resolve; keep current boundaries; add shadow evidence first and move only if required.
- **Recommended decision:** Keep current boundaries initially. Add evidence without moving ownership; consider migration only after before/after ownership traces prove equivalence.
- **Data-model consequence:** Evidence records must survive between stages without relying on mutable line ownership.
- **Pipeline consequence:** Matrixed-first, lattice-protected, row-only-last behavior remains unchanged.
- **Required tests:** Lifecycle traces for both runner paths and frame/lattice ownership regressions.
- **Owner approval:** Required for any stage-boundary movement.

### OD5 — Conservation outcome semantics

- **Problem:** Report-only audits can coexist with successful canonical output.
- **Alternatives:** Continue report-only; reject all unresolved cells; allow explicit degraded/unresolved output with hard dirty-conservation rejection.
- **Recommended decision:** Four outcomes: `accepted`, `accepted_unresolved`, `degraded`, `rejected`. Dirty conservation and invalid mapping cannot produce successful tables.
- **Data-model consequence:** Topology and projection carry outcome and findings.
- **Pipeline consequence:** `emit.py` cannot bypass the validation gate through legacy fields.
- **Required tests:** Drop, duplicate, foreign, moved, missing-reference, compatibility-mismatch, and unresolved-cell injection.
- **Owner approval:** Required.

### OD6 — Borderless promotion

- **Problem:** Alignment proposals exist but must not convert aligned prose into tables.
- **Alternatives:** Never promote; promote on alignment alone; require independent row and column evidence plus conservation.
- **Recommended decision:** Require independent repeated row structure and column/gutter/alignment evidence, false-positive guards, and clean ownership. Keep matrixed rule requirements unchanged.
- **Data-model consequence:** Proposal status and evidence remain distinct from accepted candidate status.
- **Pipeline consequence:** Stage A records proposals; Stage C decides only under explicit gates.
- **Required tests:** Borderless positive, aligned prose, bullet lists, dimension disagreement, and missing-source cases.
- **Owner approval:** Required.

### OD7 — Docling convergence

- **Problem:** Docling already has an ingestion-specific borderless grid fallback.
- **Alternatives:** Leave independent; add evidence adapter; immediately migrate to shared reconstruction.
- **Recommended decision:** Adapter first; later convergence only after source identity and geometry are sufficient.
- **Data-model consequence:** Detector identity is `docling-borderless`; source limitations are explicit.
- **Pipeline consequence:** No Docling output is labeled PyMuPDF lattice evidence.
- **Required tests:** Existing parser2 tests, adapter serialization, cross-path identity, and rejected-grid preservation.
- **Owner approval:** Required for shared convergence; adapter design may proceed only after Stage A approval.

### OD8 — Native merge authority

- **Problem:** Native capture may lack merge facts while compatibility logic proposes spans.
- **Alternatives:** Trust geometry proposals; treat all provider cells as unmerged; accept only explicit provider merge origins.
- **Recommended decision:** Accept only explicit native merge facts as native. Inferred spans retain inferred provenance; contradictions remain unresolved.
- **Data-model consequence:** Native and inferred merge provenance remain distinct.
- **Pipeline consequence:** Compatibility spans cannot silently upgrade native topology.
- **Required tests:** Native cells without merge origins, explicit origins, contradictory proposals, and source mapping.
- **Owner approval:** Required.

### OD9 — Cross-page continuation

- **Problem:** No qualified continuation model or ownership contract exists.
- **Alternatives:** Implement now; infer from repeated headers; preserve evidence and degrade until qualified.
- **Recommended decision:** Defer successful continuation; provide explicit unsupported/degraded results and evidence hooks.
- **Data-model consequence:** Page/table identity must not imply continuation without a continuation record.
- **Pipeline consequence:** No cross-page merge from repeated headers alone.
- **Required tests:** Multi-page negative/degraded fixture and later positive fixture when source evidence exists.
- **Owner approval:** Required.

### OD10 — Nested tables

- **Problem:** Existing nested cell-split tests do not establish nested semantic table hierarchy.
- **Alternatives:** Add a hierarchy now; flatten; preserve ambiguity and degrade.
- **Recommended decision:** Preserve ambiguity and evidence; defer successful nested hierarchy.
- **Data-model consequence:** No second canonical hierarchy; unresolved nested candidate records remain possible.
- **Pipeline consequence:** No destructive flattening or fabricated parent/child relation.
- **Required tests:** Nested ambiguity fixture and no-false-success assertion.
- **Owner approval:** Required.

### OD11 — Rotated and scanned tables

- **Problem:** Capture preserves geometry/rotation and OCR exists, but successful table reconstruction is not qualified.
- **Alternatives:** Require success now; defer entirely; require explicit safe degradation and qualify success separately.
- **Recommended decision:** Require coordinate preservation and explicit unsupported/degraded outcomes; defer successful support until fixtures/providers are qualified.
- **Data-model consequence:** Geometry status and OCR detector identity remain explicit.
- **Pipeline consequence:** No empty successful table substitutes for unavailable evidence.
- **Required tests:** Rotated and image-only negative/degraded tests, then provider-backed positive tests.
- **Owner approval:** Required.

### OD12 — Resource limits

- **Problem:** Axis maxima permit more coordinates than the occupancy cap, and spatial comparison bounds were previously underspecified.
- **Alternatives:** Let axis maxima dominate; let occupancy cap dominate; dynamically truncate.
- **Recommended decision:** Occupancy cap dominates allocation: if `R*C > 100,000`, do not allocate/truncate. Initial bounds are 64 candidates, 2,000 rows, 256 columns, 100,000 coordinates, 100,000 boundary clusters, 1,000,000 active interval comparisons, 32 reconstruction iterations, and 32 subdivisions per cell, subject to WP0 measurement.
- **Data-model consequence:** Resource-limit findings and preserved raw evidence are serialized.
- **Pipeline consequence:** Exceeding a limit yields degraded/unresolved, never silent truncation or success.
- **Required tests:** Each limit, deterministic repeated result, and source preservation.
- **Owner approval:** Required before implementation finalizes values.

### OD13 — Current failure checkpoint

- **Problem:** The 56/4/7 checkpoint is historical; the latest recorded qualification is 90 focused passes/6 warnings and 27 full-suite failures with 1,619 passes.
- **Alternatives:** Start from historical result; use latest record without rerun; make WP0 a hard gate.
- **Recommended decision:** WP0 is a hard gate. Record exact current focused/full commands and revisions, then classify the four named failures as hypotheses until reproduced.
- **Data-model consequence:** None; failure records remain documentation evidence.
- **Pipeline consequence:** No implementation readiness claim before baseline confirmation.
- **Required tests:** The four named tests, focused selection, full configured suite, and failure-ledger update.
- **Owner approval:** Required.

### OD14 — Explicit source ownership

- **Problem:** Cell source-reference lists do not establish provisional claims, final ownership, transformations, flow retention, or competing claims.
- **Recommended decision:** Add immutable `SourceOwnershipAssignment` records plus a document-wide `FlowAssignment`. Permit multiple provisional claims, but require exactly one final disposition per source atom and exactly one final logical-cell owner when represented. Atoms with no candidate claim use a final non-owner assignment with `candidate_id=None`, then one linked ordinary-flow assignment; no synthetic candidate is created. Preserve rejected, unresolved, failed, and flow dispositions with reasons.
- **Required tests:** Lifecycle transitions, duplicate final-owner injection, exhaustive partition, transformed word/span slice, and competing detector claims.
- **Owner approval:** Required.

### OD15 — Extraction-aware identity

- **Problem:** Candidate identity must distinguish stable document identity from source artifact and extraction-instance identity.
- **Recommended decision:** Use source artifact SHA-256, existing deterministic extraction ID, schema version, canonical page identity, and canonical JSON hash inputs. Equivalent repeated runs retain IDs; changed source/configuration/schema creates new evidence IDs.
- **Required tests:** Identity vectors for equivalent runs, changed source, schema, configuration, geometry, and source references.
- **Owner approval:** Required.

### OD16 — Immutable evidence versus mutable compatibility models

- **Problem:** Existing `TableCandidateObservation` is mutable, while evidence/topology conservation requires deep immutability.
- **Recommended decision:** Keep the existing Pydantic model as an operational compatibility summary; use recursively immutable normalized evidence, ownership, mapping, and topology records. Adapters defensively copy at the boundary and serialize tuples only at JSON boundaries.
- **Required tests:** Nested collection mutation attempts and operational-model mutation isolation.
- **Owner approval:** Required.

### OD17 — Legacy topology promotion

- **Problem:** Existing `status="valid"` and `observation_status="compatibility_projection"` cannot be reinterpreted as source verification.
- **Recommended decision:** Preserve constructor/default and serialized behavior. Add explicit schema, source-verification, and canonical-outcome fields; old payloads deserialize as unverified compatibility projections and require shadow validation before promotion.
- **Required tests:** Actual current-model constructor, legacy round-trip, old-valid/no-evidence, and promotion failure tests.
- **Owner approval:** Required.

### OD18 — Authoritative physical-to-logical mapping

- **Problem:** Logical cells currently point to physical coordinates without an independently authoritative reverse mapping.
- **Recommended decision:** Store a table/scope-qualified `PhysicalLogicalMapping` index and a denormalized `PhysicalTableCell.logical_owner`; validate both directions, one final physical disposition, span-origin continuity, qualified observation/cell IDs, and no fabricated physical evidence. Add an explicit empty coverage role distinct from logical absence and unresolved coverage.
- **Required tests:** Normal, empty, merged, unresolved, missing, and incompatible mapping fixtures.
- **Owner approval:** Required.

### OD19 — Executable reconciliation comparison

- **Problem:** Sorting by candidate ID does not establish a correct authority under equal or conflicting evidence.
- **Recommended decision:** Match candidate groups by page/source overlap; compare source agreement, detector precedence, independent evidence dimensions, missing evidence, dimensions, and conservation. Candidate ID orders only equivalent records; structural ties remain unresolved.
- **Required tests:** Ten mandatory pairwise examples in the architecture and stable conflict records.
- **Owner approval:** Required.

### OD20 — Disjoint canonical outcomes

- **Problem:** `accepted_unresolved`, `degraded`, and `rejected` can otherwise overlap in downstream status semantics.
- **Recommended decision:** Adopt the mutually exclusive predicates and truth table in the architecture: contradictory flags, dirty conservation, and unsafe output are `rejected`; incomplete conservation/validation is `degraded`; explicit safe unresolved projection is `accepted_unresolved` only after complete clean validation and agreeing shadow comparison; only clean, fully validated, source-verified topology is `accepted`.
- **Required tests:** State-transition matrix at table, page, document, and completeness levels.
- **Owner approval:** Required.

### OD21 — End-to-end resource guard dependency

- **Problem:** Resource guards must protect capture/adapters, reconciliation, validation, serialization, and emission, not only matrix allocation.
- **Recommended decision:** Define WP8 guard interfaces before WP3 and require WP8 enforcement before WP4–WP6. Preserve excess inputs as bounded IDs/references and fail closed when complete validation is prevented.
- **Required tests:** Every stage budget, bounded retention, deterministic exhaustion, and no legacy bypass.
- **Owner approval:** Required.

### OD22 — Structural evidence partition

- **Problem:** Missing obligations are not observed evidence, and shared support must not look like duplicate ownership.
- **Recommended decision:** Partition observed structural evidence separately from missing obligations; give each observed identity one disposition and permit multiple support relationships. Constrain support targets by role (`boundary`, `cell_edge`, `candidate`, `diagnostic`), require scope-qualified references, and allow zero supports only for explicitly unsupported/conflicted evidence with findings.
- **Required tests:** Shared rule identity, support references, missing obligation, conflict, and unsupported cases.
- **Owner approval:** Required.

### OD23 — Stage B geometry edge behavior

- **Problem:** Partial, degenerate, transformed, drawing-only, and text-free geometries need deterministic non-inventive outcomes.
- **Recommended decision:** Reuse existing helper semantics; preserve incomplete evidence and use explicit termination reasons. Algorithm completion never implies canonical acceptance.
- **Required tests:** All edge cases listed in the architecture, including zero-area and partial-region source atoms.
- **Owner approval:** Required.

### OD24 — Immutable topology candidate snapshots

- **Problem:** A tuple of mutable `TableCandidateObservation` objects is not a deeply immutable topology field.
- **Recommended decision:** Store only immutable `CandidateObservationSnapshot` records or candidate IDs/references in `TableTopology`; retain mutable compatibility observations outside the immutable contract.
- **Required tests:** Mutate an operational observation after topology construction and prove topology and serialization are unchanged.
- **Owner approval:** Required.

### OD25 — Reconciliation-wide final ownership

- **Problem:** Candidate-local ownership validation could allow two independently valid candidates to finalize the same source atom.
- **Recommended decision:** Define one `ownership_scope_id` per reconciliation group/table and validate final source dispositions globally across that universe. Provisional claims remain candidate-specific.
- **Required tests:** Two valid competing candidates claiming one atom for different cells must reject one claim or remain unresolved; both cannot finalize.
- **Owner approval:** Required.

### OD26 — Physical ownership versus logical coverage

- **Problem:** A merged physical observation cannot have one mapping per continuation coordinate without violating one-final-mapping semantics.
- **Recommended decision:** Map one physical observation to one logical origin at most; represent span continuations with `LogicalCoordinateCoverage` records that do not claim physical ownership.
- **Required tests:** Three-coordinate merged header with one physical mapping and one origin/two continuation coverage records.
- **Owner approval:** Required.

### OD27 — Canonical outcome precedence

- **Problem:** Clean unresolved evidence and incomplete provider/geometry/resource validation could otherwise satisfy both `accepted_unresolved` and `degraded`.
- **Recommended decision:** Apply outcome order: rejection for unsafe/dirty state, degradation for incomplete validation/qualification, accepted-unresolved for completed validation with only non-required unresolved positions, and accepted only for complete verified evidence.
- **Required tests:** Boundary conditions proving each input selects exactly one outcome.
- **Owner approval:** Required.

### OD28 — Structural evidence and missing-obligation records

- **Problem:** Structural evidence and missing obligations were described but not fully represented as immutable records.
- **Recommended decision:** Add `ObservedStructuralEvidence`, `MissingStructuralObligation`, and `StructuralSupport` records with independent identities, dispositions, expected geometry, source scope, and role-constrained support relationships. Add explicit physical-empty coverage, qualified physical/logical IDs, flow handoff, and validation-state-aware conservation assertions to the implementation contract.
- **Required tests:** Missing obligations cannot appear in observed evidence; shared support cannot create duplicate structural or content ownership.
- **Owner approval:** Required.

### OD29 — Document-wide flow representation ledger

- **Problem:** A nullable flow ownership link did not by itself enforce exactly one document representation for rejected, unclaimed, unresolved, failed, or table-owned atoms.
- **Recommended decision:** Add a document-level `FlowAssignment` ledger keyed by `(document_id, source_atom_id)`. Require exactly one `canonical_table`, `ordinary_flow`, `unresolved`, or `extraction_failed` representation according to the final ownership disposition; require source/scope-consistent links and reject table-plus-flow double emission.
- **Required tests:** Every disposition matrix row, missing/duplicate/cross-scope link, source-atom mismatch, unclaimed atom, extraction failure, and table-plus-flow duplicate fixture.
- **Owner approval:** Required.

### OD30 — Ownership transition lineage

- **Problem:** Reconciled rejected/unresolved claims must retain candidate identity without being mistaken for final source-atom dispositions.
- **Recommended decision:** Require `prior_assignment_id` for reconciled and transitioned final records, preserve the original candidate-specific claim, forbid candidate identity on final non-owner assignments, and validate transition source/candidate/scope equality.
- **Required tests:** Provisional → reconciled accepted/rejected/unresolved → final owner/non-owner transitions, missing/wrong/duplicate transition references, and preserved candidate identity.
- **Owner approval:** Required.

### OD31 — Required-evidence and unresolved outcome gate

- **Problem:** `accepted_unresolved` could be selected before source verification and no explicit required-evidence predicate existed.
- **Recommended decision:** Make `required_evidence_complete` explicit and require it plus verified source identity, clean complete conservation, and agreeing shadow comparison for both successful outcomes. Unverified unresolved output is `degraded`; contradictory required-evidence/source-verification flags are rejected.
- **Required tests:** Verified/unverified with and without unresolved positions, missing-required-evidence contradiction, qualification contradiction, incomplete shadow comparison, and contradictory source verification.
- **Owner approval:** Required.

### OD32 — Coverage ownership-scope qualification

- **Problem:** Logical-coordinate coverage carried `table_id` but not explicit `ownership_scope_id`, making the claimed cross-scope equality implicit.
- **Recommended decision:** Add `ownership_scope_id` to every coverage record and require equality with table, logical-cell, and physical-observation scope. Reject cross-table, cross-scope, missing, and duplicate coordinate references.
- **Required tests:** Identical local coordinates across two tables/scopes and all missing/cross-scope coverage-reference cases.
- **Owner approval:** Required.

## OD1 — Exact evidence model placement

**Question:** Should structured boundary and candidate evidence live directly in `models.py`/`TableCandidateObservation`, in `table_topology.py`, or in a small focused evidence module?

**Alternatives:**

- Add all records to existing models and topology modules.
- Add `table_evidence.py` for immutable evidence records while keeping topology in `table_topology.py`.
- Create separate evidence and reconciliation packages.

**Recommendation:** Use a small `table_evidence.py` only if existing model boundaries become cyclic or unwieldy. Keep public candidate summaries in `models.py`, physical/logical topology in `table_topology.py`, and avoid three new modules by default.

**Approval needed:** Confirm whether a focused internal evidence module is acceptable if it avoids duplication.

## OD2 — Occupancy vocabulary compatibility

**Question:** Should the proposed `POPULATED`, `EMPTY`, `SPANNED`, and `UNRESOLVED` states replace `CellState`, or coexist?

**Trade-off:** Replacement is conceptually simpler but risks persisted-schema and native-state compatibility. Coexistence preserves distinctions such as `MISSING_GEOMETRY`, `EXTRACTION_FAILED`, and `PHYSICAL_EMPTY` but requires explicit mapping.

**Recommendation:** Coexist. Add logical occupancy while retaining `CellState` for physical/extraction outcomes. Make the mapping deterministic and serialized.

**Approval needed:** Confirm coexistence as the migration contract.

## OD3 — Topology authority migration

**Question:** When should `Block.table_cells` and `MatrixedGroup.cells` stop being logical authorities?

**Alternatives:** Immediate replacement, shadow comparison, or staged projection.

**Recommendation:** Shadow comparison first, then topology-authoritative emission after compatibility and topology agree on the existing corpus. Dirty disagreement must degrade or reject rather than silently choose the legacy grid.

**Approval needed:** Approve staged migration and fail-closed disagreement behavior.

## OD4 — Detection versus resolution boundary

**Question:** Should accepted matrixed and row-only groups move out of `segment_page()`?

**Recommendation:** Do not move them solely for architectural symmetry. First add common evidence at current boundaries. Move ownership decisions only if the shadow topology proves equivalent behavior and the existing matrixed-first/lattice-protected precedence can be carried intact.

**Approval needed:** Confirm that stage-boundary movement requires evidence of necessity, not design preference.

## OD5 — Conservation outcome semantics

**Question:** Can a table with unresolved cells still emit a canonical table?

**Recommendation:** Yes, only as explicitly degraded/unresolved output with source evidence and findings. Dirty ownership, duplicate claims, dropped content, invalid mappings, and compatibility disagreement must prohibit normal successful emission.

**Approval needed:** Confirm the distinction between degraded visibility and successful canonical status.

## OD6 — Borderless table promotion

**Question:** When may alignment proposals become accepted tables in the main pipeline?

**Recommendation:** Only when both row and column structure have independent evidence, the candidate passes false-positive guards, every claimed source element has one owner, and reconciliation has no unresolved dimension conflict. Text alignment alone must not weaken matrixed rule requirements.

**Approval needed:** Confirm these promotion gates and the required aligned-prose/bullet negative tests.

## OD7 — Docling convergence

**Question:** Should the Docling borderless recovery converge immediately with the main topology path?

**Alternatives:** Leave independent, emit common evidence through an adapter, or fully migrate it to shared reconstruction.

**Recommendation:** Adapter first. Preserve Docling’s existing behavior and tests, label its detector identity and limitations, and consume common reconstruction only when stable source references and geometry are available.

**Approval needed:** Confirm adapter-first convergence.

## OD8 — Native merge authority

**Question:** How should native provider merge facts be handled when absent or contradictory?

**Recommendation:** Accept only explicit native merge origins as native authority. Geometry-derived spans remain inferred with merge provenance. Contradictions remain unresolved and are not converted into native claims.

**Approval needed:** Confirm no compatibility span may be promoted to native authority.

## OD9 — Cross-page continuation

**Question:** Should Phase 2 implement table continuation across pages?

**Recommendation:** Design evidence hooks and explicit unsupported/degraded output, but defer successful continuation until a source fixture and ownership contract exist. Do not infer continuation from repeated headers alone.

**Approval needed:** Confirm deferral versus full Phase 2 scope.

## OD10 — Nested tables

**Question:** Should topology support nested table hierarchy now?

**Recommendation:** Preserve ambiguity and source evidence first. Do not add a second hierarchy or nested canonical contract until a real fixture demonstrates the required semantics.

**Approval needed:** Confirm explicit degraded handling for nested cases in this phase.

## OD11 — Rotated and scanned tables

**Question:** Are normalized rotation and OCR-assisted table structure mandatory Phase 2 capabilities?

**Recommendation:** Require capture-level coordinate preservation and explicit unsupported/degraded outcomes now; qualify successful rotated/OCR table reconstruction only with dedicated fixtures and providers.

**Approval needed:** Confirm this bounded scope.

## OD12 — Resource-limit values

**Question:** What initial budgets should implementation enforce?

**Proposed starting values:** 64 candidates per page, 100,000 boundary clusters per candidate, 2,000 logical rows, 256 logical columns, 100,000 occupancy cells, 1,000,000 spatial comparisons per candidate, 32 reconstruction iterations, 32 subdivision iterations per cell, plus stage guards for serialization and validation as defined in the architecture.

**Trade-off:** Tight limits protect production but may degrade unusually dense tables; loose limits risk quadratic behavior.

**Approval needed:** Approve, adjust, or defer these proposed budgets before implementation.

## OD13 — Current failure checkpoint

**Question:** Should implementation begin before rerunning the stale four-failure focused checkpoint?

**Recommendation:** No. WP0 must rerun the focused cluster and full suite first. The recorded causes are architecture inputs, not current test evidence.

**Approval needed:** Confirm WP0 as a hard implementation gate.

## Recommended approval set

Before implementation, approve OD2–OD32, including the source ownership, identity, immutability, legacy compatibility, mapping, reconciliation, outcome, resource, structural partition, geometry, snapshot, global-ownership, coverage, flow-ledger, transition-lineage, and required-evidence contracts. OD1 can remain an implementation-time boundary decision if no new module is needed; if a new module is proposed, return for approval before adding it.

## Owner-decision status classification

| Classification | Decisions | Meaning |
| --- | --- | --- |
| Can now be submitted for owner approval | OD2–OD11, OD14–OD32 | The contract is explicit enough for an owner decision, but no recommendation is treated as approved here. |
| Requires WP0 evidence before final values/status | OD12, OD13 | Resource budgets require workload measurement; baseline and four-failure classifications require a fresh read-only run. |
| Implementation-time decision | OD1 | Use existing module boundaries unless import cycles or coupling require a focused evidence module; return for approval before introducing one. |
| Must return for approval if implementation finds conflict | OD2–OD32 | Any mismatch with actual source contracts, persisted serialization, detector acceptance, ownership lifecycle, flow ledger, coverage scope, or runner behavior reopens the applicable decision rather than silently weakening it. |

## Explicit unresolved assumptions

- The current full suite may have changed since the recorded 27-failure result; no current rerun was performed during design.
- The exact shape of source-line IDs must align with immutable extraction references and existing span provenance.
- The separate Docling path may not expose enough stable evidence for complete convergence.
- Successful qualification of rotated, nested, cross-page, shaded, and scanned tables requires source fixtures not yet identified in the Phase 1 corpus.
