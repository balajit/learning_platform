# Final Adversarial Review — Phase 2 Table Reconstruction Contracts

## Review identity and scope

| Item | Value |
| --- | --- |
| Repository | `balajit/learning_platform` |
| Branch | `feat/pdf-extraction-integrity-reconstruction` |
| Reviewed commit | `246f09eae0318923abc414fbc7088912d903dcc7` |
| Previous review baseline | `5bf4681e045b361561f6ca9f68f5f6579dca141a` |
| Review type | Documentation and source-contract review only |
| Implementation authorization | Not granted |

Files reviewed in the requested scope:

- `docs/table-reconstruction-phase2-adversarial-review.md`
- `docs/table-reconstruction-phase2-architecture.md`
- `docs/table-reconstruction-phase2-data-model.md`
- `docs/table-reconstruction-phase2-open-decisions.md`
- `docs/table-reconstruction-phase2-test-strategy.md`
- `docs/learning_platform_Arch_Eng_Recommendations.md`
- `docs/table-reconstruction-phase2-implementation-plan.md`

Existing source contracts inspected:

- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/tables.py`
- `src/learning_platform/pipeline/document/table_builder.py`
- `src/learning_platform/pipeline/document/inferred_grid.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/completeness.py`
- `src/learning_platform/pipeline/document/runner.py`

## Executive conclusion

This is the historical review artifact for commit `246f09e`; it is superseded by the closure review at `d9040288b8004afd3e98036d11fed7be954896b1` and must not be read as the current final disposition.

**Final disposition: REVISE — DOCUMENTATION CONTRACTS STILL INCOMPLETE.**

The design is directionally compatible with the repository and the previous findings were not dismissed merely because the documents labeled them resolved. However, the independent review confirmed six material defects, including two P0 accounting/outcome defects. Bounded documentation remediation has been applied, but the revised contracts remain owner-gated and implementation-gated. No implementation was begun, and this review does not authorize implementation.

## Existing source compatibility evidence

The source inspection confirms the documentation correctly describes several migration boundaries:

- `TableTopology` currently defaults to `status="valid"` and `observation_status="compatibility_projection"`; its current frozen dataclasses contain mutable-risk-free tuples for some fields but do not contain the proposed immutable evidence, ownership, mapping, or outcome records.
- `PhysicalTableCell` currently has row/column coordinates, state, content, bbox, source references, and merge origin, but no globally qualified observation identity or logical-owner field. `LogicalTableCell` currently has no proposed `cell_id`, table scope, coverage relation, or logical occupancy field.
- `TableCandidateObservation` in `document/models.py` is a mutable Pydantic model with list fields and only the existing `accepted`/`rejected`/`proposed`/`error` status vocabulary. It cannot be the immutable conservation authority.
- `table_topology.validate_table_topology()` currently validates dimensions, bounds, spans, coordinate dispositions, physical dispositions, and duplicate coordinate ownership. It does not implement the proposed global ownership, mapping, structural-support, flow, or canonical-outcome validators.
- `topology_from_legacy_grid()` creates compatibility physical cells without source identity, and `topology_from_native_table()` creates physical/logical records without the proposed table-qualified mapping index. These are additive migration gaps, not existing implementation.
- `snapshot_ink()` and `audit_ink()` use object identity for the current mutable layout ledger and provide pure reporting; they do not establish the proposed extraction-qualified source-atom universe or document-flow handoff.
- `segment_page()` performs current candidate discovery/grouping, `resolve_page()` performs folding and topology attachment, and `emit.py` still derives canonical table cells from compatibility `table_cells`/line/span structures. `table_topology` is currently metadata/compatibility support rather than the sole emission authority.
- `completeness._layout_topology_accounting()` currently accounts coordinate and physical dispositions from serialized topology dictionaries; it has no rejected-claim/flow relationship or explicit-empty coverage contract.
- `runner.extract_page_layout()` and `runner.run_pipeline()` share the segment/detect/resolve path but have different orchestration and verification/persistence behavior. Their equivalence remains a required implementation qualification, not an established fact.

These observations support an additive design, but they also mean the proposed fields, validators, emission gate, flow handoff, and completeness semantics cannot be described as already present.

## Verification of previous findings F-23–F-35

| Finding | Independent result | Evidence and remaining issue | Classification |
| --- | --- | --- | --- |
| F-23 | Resolved at design level, implementation-gated | `table-reconstruction-phase2-data-model.md` sections “Deep immutability,” “Candidate observation extension,” and `CandidateObservationSnapshot` specify tuples/frozen nested records and defensive copying. The contract is sound for the shown fields, but actual recursive copying/serialization is not implemented and frozen dataclasses alone are not sufficient. | Implementation-time gate |
| F-24 | Resolved at design level, implementation-gated | Data model “Explicit source ownership and disposition,” architecture ownership/conservation, and OD25 define reconciliation-wide `ownership_scope_id` and one final disposition per source atom. The group-to-scope binding still requires implementation proof. | Implementation-time gate |
| F-25 | Refined by F-37/F-38 | OD26 and the data model separate origin mapping from continuation coverage, but physical-empty coverage and qualified mapping identity were incomplete. The remediation adds explicit-empty coverage and table/scope-qualified IDs. | Design defect remediated; implementation-gated |
| F-26 | Refined by F-36 | The outcome table required clean conservation, but the prior pseudocode allowed `accepted_unresolved` before checking it. The revised function and truth table now order contradictory/dirty/incomplete conservation checks before success. | Design defect remediated; implementation-gated |
| F-27 | Refined by F-39 | Concrete structural records exist, but role-specific support targets and zero-support semantics were not complete. The remediation defines exact role constraints and disposition-dependent support cardinality. | Design defect remediated; implementation-gated |
| F-28 | Refined by F-37/F-38 | Origin-only `LogicalCellReference` and mapping roles correctly prohibit continuation ownership. The empty case and observation identity still required explicit contracts, now added. | Design defect remediated; implementation-gated |
| F-29 | Refined by F-37 | Nullable `logical_cell_id` and origin/continuation/absence/unresolved rules were present, but observed empty had no legal coverage role. `explicit_empty` is now distinct and tied to a logical empty cell. | Design defect remediated; implementation-gated |
| F-30 | Refined by F-40 | `EXPLICITLY_REJECTED` had a distinct category, but its relationship to ordinary document flow was not defined. The revised model separates table-claim and document-flow partitions. | Design defect remediated; implementation-gated |
| F-31 | Resolved at design level, implementation-gated | Data model scope definitions and architecture global-ownership language consistently distinguish candidate, reconciliation, ownership, table, and source-atom scopes. Unclaimed atoms now use an explicit group-level assignment with no synthetic candidate. | Implementation-time gate |
| F-32 | Refined by ownership-completeness review | The lifecycle matrix is useful, but the prior contract did not fully state unclaimed assignment, explicit transitions, reciprocal competing references, parent-chain acyclicity, or deterministic equivalent-run IDs. These are now explicit. | Design defect remediated; implementation-gated |
| F-33 | Refined by geometry review | Finite and axis-specific fields existed, but axis interval semantics, half-open endpoints, normalized coordinate basis, rotation handling, cross-page scope, and non-finite bbox rules were incomplete. These are now explicit. | Design defect remediated; implementation-gated |
| F-34 | Refined by F-39 | Bidirectional evidence/support references existed, but target-role cardinality and rejected-candidate diagnostic semantics were underspecified. | Design defect remediated; implementation-gated |
| F-35 | Refined by F-36 | The function was total syntactically but not safe over the documented result domain because conservation cleanliness was checked too late and contradictory flags were only prose. The truth table and revised precedence make the valid domain explicit. | Design defect remediated; implementation-gated |

## Confirmed new findings F-36–F-41

### F-36 — Outcome acceptance bypassed conservation cleanliness

**Severity:** Critical / P0. The prior `choose_outcome` in `table-reconstruction-phase2-architecture.md` returned `accepted_unresolved` before testing `conservation_clean`, despite the outcome table requiring clean conservation. This is a real contradiction, not a preference.

**Remediation:** Conservation dirtiness and conservation-validation completeness now precede every successful branch. Contradictory flags are invalid; `accepted_unresolved` and `accepted` both require completed agreeing shadow comparison; the architecture contains a truth table. The test strategy requires fixtures for dirty conservation, incomplete conservation, contradictory flags, incomplete shadow comparison, and shadow disagreement.

**Status:** Resolved in documentation; implementation-gated.

### F-37 — Physical empty observations lacked coherent logical coverage

**Severity:** Major / P1. The previous model had a physical `empty` mapping and logical `explicit_absence`, but `explicit_absence` prohibited physical IDs and no role represented a physically observed empty coordinate. Treating the empty observation as absence or unresolved would lose semantics.

**Remediation:** `explicit_empty` coverage now represents an observed empty physical position and requires a logical empty cell; `explicit_absence` represents known absence with no physical observation; `unresolved` represents unknown state and may reference only unresolved physical observations. Canonical and completeness behavior and conflict fixtures are specified.

**Status:** Resolved in documentation; implementation-gated.

### F-38 — Physical/logical mapping identity was not demonstrably table-qualified

**Severity:** Major / P1. `PhysicalLogicalMapping` previously carried a physical observation ID and logical-cell ID without table/scope fields, while current physical/logical records lacked those authoritative IDs. Local `(row, column)` identity could collide across tables.

**Remediation:** The model now defines qualified `table_id`, `ownership_scope_id`, `physical_observation_id`, `cell_id`, and `observation_id` namespaces and requires bidirectional table/scope equality across mapping indexes, denormalized owners, physical observations, logical cells, and coverage. Cross-table and cross-scope negative fixtures are required.

**Status:** Resolved in documentation; implementation-gated.

### F-39 — Structural support target constraints were underspecified

**Severity:** Major / P1. “At least one valid support target” did not make `boundary`, `cell_edge`, `candidate`, and `diagnostic` records executable or prevent multiple/conflicting targets.

**Remediation:** The data model now requires exact role-specific target fields, forbids multiple optional targets, requires same-scope references, allows rejected-candidate records only diagnostically, and permits zero supports only for `UNSUPPORTED`/`CONFLICTED` evidence with findings. Positive and negative fixtures cover every role.

**Status:** Resolved in documentation; implementation-gated.

### F-40 — Rejected table claims could double-count ordinary flow

**Severity:** Critical / P0. The prior content equation included `explicitly_rejected`, while the architecture also said rejected content remains ordinary document flow. Without separate universes and an explicit handoff, the same atom could be counted as rejected and represented, or could appear lost from one report.

**Remediation:** Table-claim ownership and document-wide content representation are now separate partitions. `SourceOwnershipAssignment` records the rejected claim; `FlowAssignment` links the same atom to exactly one ordinary-flow representation and exactly-once emission. Diagnostics reference the atom without creating another content atom. Unclaimed atoms use a final non-owner assignment with `candidate_id=None`, not a synthetic candidate.

**Status:** Resolved in documentation; implementation-gated.

### F-41 — Degraded outcomes overclaimed exhaustive conservation

**Severity:** Major / P1. The prior property block required `conservation_partition_is_exhaustive(result)` for every accepted or degraded topology, although degraded explicitly includes validation stopping before all partitions are established.

**Remediation:** Exhaustive topology/physical/logical assertions now require `conservation_validation_complete`. Degraded tests assert only complete capture accounting, explicit extraction failures, preserved bounded evidence/findings, attribution, and non-success status. Safe degraded projection has explicit prerequisites; unsafe attribution rejects.

**Status:** Resolved in documentation; implementation-gated.

## Additional lifecycle and geometry review

The review identified and remediated the following related contract gaps:

- A source atom with no candidate claim now receives a final non-owner assignment with `candidate_id=None`; the flow handoff is explicit and no synthetic candidate is invented.
- Provisional, reconciled, and final assignments are distinct. Final non-owner assignments cannot carry candidates or logical cells. Competing references must resolve reciprocally in scope; transformation parent chains must be acyclic; duplicate final assignments and equivalent-run ID drift are invalid.
- Missing-obligation geometry now defines x-axis and y-axis scalar semantics, half-open intervals, positive-area bboxes, normalized MuPDF coordinates, rotation normalization, same-page/extraction scope, and rejection of non-finite geometry.
- Structural evidence remains distinct from missing obligations. Observed, conflicted, and unsupported dispositions are separate; shared support does not duplicate evidence identity; missing obligations cannot become observed evidence.
- Physical accounting includes represented, transformed, merged, explicit-empty, unsupported, failed, and unresolved observations. Logical accounting includes logical cell, explicit empty, spanned continuation, explicit absence, and unresolved coordinates. No state is dropped for lacking content.

## Cross-document consistency and remaining contradictions

After remediation, the six design documents and implementation plan agree on the new terminology and fixtures for F-36–F-41. The following owner/implementation gates remain intentionally unresolved rather than silently approved:

1. OD2–OD11 and OD14–OD28 are recommendations awaiting owner approval.
2. OD12 resource values and OD13 current qualification status require WP0 evidence.
3. OD1 remains an implementation-time module-boundary decision, with owner re-review required if a new evidence module is introduced.
4. The design is additive, but actual serialization, validator, emitter, completeness, and dual-runner integration do not yet exist.
5. The current qualification record remains `NOT READY`; no current baseline or four-failure reproduction was run during this review.

No document now claims that the proposed records already exist in source. The implementation plan retains WP0 before implementation, WP8 guard definitions/enforcement before production reconstruction/reconciliation, and WP9 qualification last. The plan’s WP5 acceptance criteria now include the revised outcome truth table, rejected-to-flow accounting, explicit-empty semantics, and validation-state-aware degraded assertions.

## Test-strategy audit

The revised strategy now names concrete fixtures for every confirmed F-36–F-41 case, including expected records, findings, outcomes, emission, and completeness behavior at the contract level. It also retains negative coverage for duplicate/missing references, cross-scope identity, role-specific support targets, lifecycle violations, resource exhaustion before allocation and during later validation, deterministic serialization, nested mutation isolation, detector disagreement, and both runner paths.

These are required tests, not executed results. The review did not run the test suite or any qualification command.

## Owner-decision classification

| Decision set | Classification | Review position |
| --- | --- | --- |
| OD2–OD11, OD14–OD28 | Ready for owner approval after this remediation | Recommendations remain unapproved. Any source-contract conflict must reopen the decision. |
| OD12 | Requires WP0 evidence | Proposed budgets are not final production values. |
| OD13 | Requires WP0 evidence | Read-only baseline and four historical failure classifications remain mandatory. |
| OD1 | Implementation-time decision | Existing boundaries preferred; owner review required before introducing a focused module. |
| All OD2–OD28 | Reopen if implementation contradicts source behavior | No silent weakening of identity, ownership, conservation, mapping, outcome, or compatibility contracts. |

## Final recommendation

**REVISE — DOCUMENTATION CONTRACTS STILL INCOMPLETE.**

The confirmed defects have bounded documentation remediations, but the review cannot recommend owner approval as a green implementation-readiness decision while P0 accounting/outcome contracts are newly changed and unimplemented, WP0 evidence is stale, and the proposed validators/emission gate have not been qualified against the actual dual-runner paths. Owner approval may be requested after reviewing this revised contract, but implementation remains unauthorized until explicit approval and the stated WP0/implementation gates are satisfied.
