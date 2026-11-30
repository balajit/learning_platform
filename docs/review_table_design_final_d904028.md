# Final Closure Review — Phase 2 Table Reconstruction Contracts

## Review identity

| Item | Verified value |
| --- | --- |
| Repository | `balajit/learning_platform` |
| Branch | `feat/pdf-extraction-integrity-reconstruction` |
| Starting/current commit | `d9040288b8004afd3e98036d11fed7be954896b1` |
| Remote tip | `d9040288b8004afd3e98036d11fed7be954896b1` |
| Previous design commit | `246f09eae0318923abc414fbc7088912d903dcc7` |
| Earlier contract baseline | `5bf4681e045b361561f6ca9f68f5f6579dca141a` |
| Implementation status | Unauthorized |

The branch and remote tip were independently verified before editing. The history after `246f09e` is `c862559`, `ad0f459`, `ef5d1b1`, and `d904028`. The only pre-existing untracked files are `docs/review_table_design_1128_26.md` and `docs/review_table_desing_112826_v1.md`; both were preserved untouched and unstaged.

Intervening commit file scopes were also verified: `c862559` added the final `246f09e` review artifacts and updated the Phase 2 documents/ledger; `ad0f459`, `ef5d1b1`, and `d904028` changed only `docs/review_table_design_final_246f09e_completion.md` to record successive completion metadata. No source, test, fixture, dependency, or render-pin path changed in those commits.

## Files and source contracts reviewed

Reviewed documentation:

- `docs/review_table_design_final_246f09e.md`
- `docs/review_table_design_final_246f09e_completion.md`
- `docs/table-reconstruction-phase2-adversarial-review.md`
- `docs/table-reconstruction-phase2-architecture.md`
- `docs/table-reconstruction-phase2-data-model.md`
- `docs/table-reconstruction-phase2-open-decisions.md`
- `docs/table-reconstruction-phase2-test-strategy.md`
- `docs/table-reconstruction-phase2-implementation-plan.md`
- `docs/learning_platform_Arch_Eng_Recommendations.md`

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

## Source compatibility result

The existing source remains an additive migration boundary, not an implementation of the proposed contract:

- `TableTopology` still defaults to `status="valid"` and `observation_status="compatibility_projection"`.
- Current `PhysicalTableCell`, `LogicalTableCell`, and `TableTopology` do not contain the proposed qualified IDs, ownership assignments, flow ledger, coverage records, or outcome fields.
- `TableCandidateObservation` remains a mutable Pydantic operational model with list fields and existing status literals.
- `validate_table_topology()` currently validates dimensions, bounds, spans, coordinate dispositions, physical dispositions, and coordinate ownership; it does not validate the proposed global ownership, FlowAssignment, scope, support-role, or canonical-outcome contracts.
- `topology_from_legacy_grid()` and `topology_from_native_table()` continue to build compatibility topology without the proposed immutable source-linked records.
- `emit.py` still derives canonical table nodes from compatibility cell/line/span structures while topology is attached as metadata.
- `completeness.py` still accounts serialized coordinate and physical dispositions and does not implement document-wide FlowAssignment accounting.
- `extract_page_layout()` and `run_pipeline()` share the segment/detect/resolve path but retain different repair, persistence, and verification orchestration; equivalence remains a WP6 qualification gate.

The design correctly labels these as additive and migration-gated. No document claims that the new records already exist in source.

## F-36–F-41 verification

| Finding | Result | Evidence | Fixture sufficiency |
| --- | --- | --- | --- |
| F-36 | Resolved at design level; implementation-gated | Architecture “Canonical outcome state machine” checks invalid/unsafe/dirty states, conservation validation completion, required unresolved evidence, explicit required-evidence completion, source verification, and shadow comparison before success. The truth table includes clean, dirty, incomplete, unverified, unresolved, shadow, and contradictory cases. | Sufficient contract coverage; authored vectors now include contradiction and required-evidence cases. |
| F-37 | Resolved at design level; implementation-gated | Data model “Physical-to-logical mapping” distinguishes observed empty/`explicit_empty`, known absence/`explicit_absence`, and unknown/`unresolved`; content, continuation, failure, and unsupported states remain distinct. | Sufficient after adding observed content, continuation, extraction-failure, and unsupported cases to the F-37 fixture requirements. |
| F-38 | Resolved at design level; implementation-gated | Identity namespace table and mapping rules require table, ownership scope, physical observation, logical cell, and denormalized-owner equality. | Sufficient cross-table, cross-scope, missing-reference, and owner-disagreement cases are specified. |
| F-39 | Resolved at design level; implementation-gated | Structural support rules require exact role targets, same-scope references, diagnostic restrictions, and disposition-dependent zero-support behavior. | Sufficient positive/negative role matrix and orphan/cross-scope cases are specified. |
| F-40 | Resolved at design level; implementation-gated | Data model defines separate table-claim and document representation universes, one final FlowAssignment per document/source atom, disposition-specific emission, and link/source/scope validation. | Sufficient authored vectors cover rejected, unclaimed, table-owned, failed, duplicate, cross-scope, mismatch, and double-emission cases. |
| F-41 | Resolved at design level; implementation-gated | Test strategy applies exhaustive topology/physical/logical assertions only to accepted or explicitly complete validation; degraded assertions are limited to proven capture, failures, attribution, bounded evidence, and non-success. | Sufficient resource and partial-validation cases are specified. |

## F-42 — FlowAssignment linkage and cardinality

**Severity:** Critical / P0. **Result:** Resolved at design level; implementation-gated.

The data model now defines `FlowAssignment` as a final document-level representation record with `document_id`, globally qualified `source_atom_id`, nullable scope only for genuinely unclaimed/capture-failure cases, final lifecycle, disposition, emission flag, direct final-assignment linkage, and related preserved claims. Its cardinality matrix requires exactly one representation for every final ownership disposition: canonical table for final owners, ordinary flow for unclaimed/rejected atoms, non-emitted unresolved for unresolved atoms, and non-emitted extraction failure for failures. The document key `(document_id, source_atom_id)` prevents multiple reconciliation scopes from creating multiple representations.

Missing, duplicate, wrong-scope, wrong-source, missing-link, and table-plus-flow records are specified as deterministic failures. The F-42 vectors provide concrete source atoms and assignment IDs for these cases.

## F-43 — Reconciled ownership lifecycle identity

**Severity:** Major / P1. **Result:** Resolved at design level; implementation-gated.

`prior_assignment_id` now makes the transition lineage explicit. Provisional claims require a candidate and no prior assignment; reconciled records retain the original candidate, require a provisional predecessor, and require reasons for rejection/unresolved dispositions; final non-owner records have no candidate and link to a reconciled claim unless the atom was never claimed. The validator rejects missing, wrong-source, wrong-candidate, duplicate, and lifecycle-mismatched transitions. The test strategy includes authored lifecycle vectors.

## F-44 — Required-evidence and source-verification outcome gates

**Severity:** Critical / P0. **Result:** Resolved at design level; implementation-gated.

The outcome contract now defines `required_evidence_complete` explicitly and separately from `qualification_incomplete`. Inconsistent required-evidence and source-verification claims are invalid and rejected. Both `accepted` and `accepted_unresolved` require clean complete conservation, complete required evidence, verified source identity, and agreeing complete shadow comparison. Unverified output, including unverified non-required unresolved output, is `degraded`. The truth table and `outcome-U1` through `outcome-U5` vectors cover the boundary cases.

## F-45 — Logical-coordinate coverage scope qualification

**Severity:** Major / P1. **Result:** Resolved at design level; implementation-gated.

`LogicalCoordinateCoverage` now carries `ownership_scope_id`; uniqueness is defined over `(table_id, ownership_scope_id, row, column)`. Coverage scope must match the table, logical cell, and referenced physical observations. `LogicalCellReference` also carries ownership scope. Cross-table, cross-scope, missing, and duplicate-coordinate cases are specified.

## F-23–F-35 recheck

F-23, F-24, and F-31 remain resolved at design level with implementation gates. F-25 through F-35 remain resolved at design level after the F-36–F-45 refinements:

- Deep immutability is explicitly recursive at the target-contract boundary, with mutable compatibility observations copied into immutable snapshots.
- Final ownership is reconciliation-wide, while provisional and reconciled claims remain candidate-specific.
- Physical origin ownership is distinct from logical continuation coverage.
- Canonical outcomes are mutually exclusive under the revised truth table.
- Structural evidence and missing obligations have separate immutable records and bidirectional support validation.
- Physical mapping roles exclude continuation ownership; logical coverage owns continuation semantics.
- Coverage nullability and explicit-empty semantics are role-specific.
- All ownership dispositions have table-claim and document-representation accounting.
- Candidate, reconciliation, ownership, table, and document scopes are distinct and linked.
- Lifecycle transitions, geometry, support roles, and deterministic IDs have executable rules.

No earlier finding was reopened by the F-42–F-45 remediation. The implementation gates remain mandatory.

## Cross-document consistency

The current architecture, data model, test strategy, implementation plan, open-decision register, and adversarial-review traceability now agree on:

- `FlowAssignment` as a document-level final representation ledger.
- One representation per `(document_id, source_atom_id)`.
- Ownership disposition to flow disposition/cardinality/emission mapping.
- Candidate-preserving reconciled transitions through `prior_assignment_id`.
- Explicit required-evidence and source-verification gates.
- Scope-qualified logical-coordinate coverage.
- F-42–F-45 authored record vectors and acceptance expectations.

The older `review_table_design_final_246f09e*` artifacts are explicitly historical and superseded by this closure review. The recommendations ledger records this closure review as an open observation; no owner decision is silently marked approved.

## Test-strategy result

The strategy includes positive and negative contract fixtures for F-36–F-45, deterministic serialization, cross-scope identity, lifecycle transitions, duplicate/missing references, mutation isolation, resource exhaustion, degraded projection, ordinary-flow fallback, detector regressions, and dual-runner equivalence. The work plan assigns these gates to WP1, WP3, WP5, WP6, WP8, and WP9 with WP0 preceding implementation.

These are required tests, not executed tests. No test suite or qualification command was run.

## Owner decisions and readiness

| Decision set | Status |
| --- | --- |
| OD2–OD11 and OD14–OD32 | Ready for explicit owner approval; recommendations remain unapproved. |
| OD12 | Requires WP0 workload evidence before final budget values. |
| OD13 | Requires WP0 read-only baseline and four-failure classification. |
| OD1 | Implementation-time module-boundary decision; owner review required before introducing a new module. |
| All OD2–OD32 | Reopen if implementation contradicts source behavior or persisted compatibility. |

Qualification remains `NOT READY` until WP0 and later implementation gates provide evidence.

## Final recommendation

**APPROVE FOR OWNER DECISION.**

The F-36–F-45 contracts are now internally consistent and sufficiently precise to submit for explicit owner approval. This is not implementation authorization. Implementation remains blocked by explicit owner approval, WP0 evidence, and the WP1–WP9 implementation/qualification gates.
