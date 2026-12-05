# Learning Objective Object Model — Adversarial Design Review v1.0

**Date:** 2026-12-05  
**Target:** `intg/main_with_content_model`  
**Status:** Owner-approved design direction; implementation remains unauthorized pending the required integration investigation and separate implementation approval.  
**Companion design:** `objective-model-design-v1.md`

## 1. Review disposition

**Disposition: CONDITIONALLY SOUND; OWNER APPROVED THE DESIGN DIRECTION ON 2026-12-05; NOT AUTHORIZED FOR IMPLEMENTATION.**

The two-table additive model is materially simpler than the earlier proposal with separate identity, version, lineage, evidence, and run-selection entities. It reuses the target's existing processing-run and annotation architecture. The following conditions must be carried into the implementation plan and acceptance tests.

## 2. Findings

| ID | Severity | Finding | Required disposition |
|---|---|---|---|
| OBJ-RV-01 | P1 | Repository-generated identity assignment would silently turn collisions into new logical objectives or accidentally merge semantic duplicates. The existing LearningUnit repository has collision-handling behavior that must not be copied as the Objective identity policy. | Require explicit upstream identity decisions. Repository validates only. Preserve ambiguous candidates as unresolved/distinct; never infer continuity from title, position, or UUID collision. |
| OBJ-RV-02 | P1 | A predecessor selected by timestamp or run sequence can be wrong when processing runs are concurrent. | Require predecessor version's run to equal the new run's `expected_current_run_id`. Use the existing compare-and-swap publication pointer as the authoritative concurrency boundary. |
| OBJ-RV-03 | P1 | A run can contain more than one canonical source snapshot row; merely proving that a snapshot belongs to the run does not prove it is the snapshot used by the selected artifact. | Require Objective provenance to resolve to the run's selected artifact snapshot and validate the source annotation node against that exact snapshot. Confirm pipeline staging order before implementation. |
| OBJ-RV-04 | P1 | A run-scoped Objective can be incorrectly linked to a LearningUnit from another run unless the association carries and constrains the shared run ID. | Use composite FKs from association `(unit_version_id, processing_run_id)` and `(objective_version_id, processing_run_id)` to their endpoint rows. Reject missing/cross-run endpoints. |
| OBJ-RV-05 | P1 | A published processing run is not equivalent to editorial approval of every extracted Objective. Treating publication as approval would create a false quality/authority signal. | Keep editorial review/approval out of v1. State clearly that current-run visibility is processing publication only; defer learner-facing approval policy. |
| OBJ-RV-06 | P2 | A single source annotation per Objective version cannot represent one objective consolidated from multiple source statements. | Accept as an explicit v1 limitation; preserve one annotation anchor and defer a normalized multi-evidence association until a concrete use case requires it. Do not silently place multiple node IDs in JSON. |
| OBJ-RV-07 | P2 | The legacy `LearningUnit.learning_objectives` JSON projection can diverge from normalized Objective associations if both are independently authored. | Derive the JSON projection from ordered associations in the same transaction for new objective-aware runs; retain JSON fallback for historical runs and test exact equivalence. |
| OBJ-RV-08 | P2 | Reprocessing can replay the same Objective version payload or produce a conflicting payload for the same logical objective/run. Destructive upsert would erase history or conceal nondeterminism. | Make identical replay idempotent; reject conflicting replay. Never delete-and-replace Objective rows. |
| OBJ-RV-09 | P2 | A predecessor self-FK alone does not prove it is from the immediately expected published run or prevent semantic forks. | Combine composite self-FK for same document/objective with repository validation against `expected_current_run_id`; rely on publication CAS to prevent stale candidate publication. |
| OBJ-RV-10 | P2 | `change_type` can become a vague label unless predecessor and evidence requirements are explicit. | Constrain `created` / `unresolved` to no predecessor and `unchanged` / `revised` to a predecessor. Require evidence for `unchanged`/`revised`; no split/merge semantics in v1. |
| OBJ-RV-11 | P2 | Existing ObjectiveAnnotations are persisted by `AnnotationRepository` as run-scoped append-only rows, but their semantic ID is not the row's storage primary key. | Resolve the annotation semantic ID to the exact same-run `AnnotationRow.id`; persist a same-run FK to that row. Validate `type='objective'`. Do not assume annotation semantic ID is the storage FK. |
| OBJ-RV-12 | P2 | A source node is stored within snapshot JSON, not as a relational node row. A conventional FK cannot prove node existence. | Repository validates annotation.node_id against exact snapshot nodes_json. Document this as an application-level invariant and test unknown-node rejection. |

## 3. Simpler alternatives considered

### 3.1 Keep objectives only as LearningUnit strings

Rejected. This retains no independent objective identity, structured attributes, provenance/version continuity, or direct relationship model. It cannot support objective-level querying or future review without another migration.

### 3.2 Add objective attributes directly to LearningUnit

Rejected. An objective can apply to multiple LearningUnits, and a LearningUnit can have multiple objectives. Objective identity and lifecycle are not intrinsic LearningUnit attributes. Embedding all objective data in the unit duplicates the same outcome and prevents independent versioning.

### 3.3 Add an Objective identity table plus version table

Deferred. It is conceptually clean but introduces another table and repository for an identity that can be represented by a stable `objective_id` UUID repeated on immutable version rows, with same-identity predecessor constraints. Revisit only if identity-level metadata, ownership, or lifecycle needs independent persistence.

### 3.4 Add a general lineage table

Rejected for v1. The initial contract is linear version continuity through `predecessor_version_id`. Split/merge and arbitrary graph lineage are not required to establish first-class objectives.

### 3.5 Store source node IDs as JSON

Rejected. Source provenance is not arbitrary metadata. V1 reuses the existing persisted ObjectiveAnnotation as the single evidence anchor and validates its node against the exact snapshot.

## 4. Important implementation hazards

1. **Artifact staging order:** `ProcessingRunRepository.select_artifact()` supports staged selection, but the actual pipeline call order has not yet been traced. Objective persistence must not proceed until the selected snapshot is known. This is the principal pre-implementation investigation item.
2. **Run state freeze:** Objective and association writes must be rejected after run completion. Do not assume DB FKs enforce lifecycle state.
3. **Transaction ownership:** Objective rows, associations, and the LearningUnit compatibility projection must be written in the same caller-owned transaction. Repository methods flush; they must not commit.
4. **Publication visibility:** Query through `DocumentCurrentRunRow`; do not create a second current pointer. Ensure failed/superseded candidate rows cannot leak through document-level reads.
5. **Identity ambiguity:** Exact normalized text is useful for proposing unchanged matches, not proof of revised semantic continuity. Do not add fuzzy NLP matching in this increment without a separately defined and tested policy.
6. **One annotation limitation:** If a product requirement needs one objective to cite multiple source nodes, the two-table model is insufficient. That should be an explicit scope decision, not an undocumented JSON workaround.
7. **SQLite/PostgreSQL parity:** Partial unique indexes, composite self-FKs, and batch migration behavior must be tested on both supported dialects. Do not assume SQLite metadata tests prove PostgreSQL migration correctness.

## 5. Required pre-implementation verification

- Trace the production pipeline from canonical snapshot creation through annotation persistence, LearningUnit persistence, artifact selection, run completion, and publication.
- Confirm whether `select_artifact()` can be staged immediately after snapshot creation without changing downstream behavior.
- Confirm the actual LP migration head remains `lp033`.
- Inspect current ObjectiveAnnotation producer behavior and whether it emits one annotation per objective statement or multiple annotations for one conceptual objective.
- Inspect all LearningUnit objective-string readers/writers to identify compatibility behavior and avoid changing learner-facing output unintentionally.
- Verify transaction boundaries around the actual pipeline orchestration.

## 6. Acceptance gate

Do not authorize implementation until:

- The owner has accepted the no-identity-table / no-lineage-table model.
- The owner has accepted the one-source-annotation-per-objective v1 limitation.
- The actual pipeline call order is verified and any necessary orchestration change is bounded.
- The implementation plan names exact files, invariants, negative tests, and regression suites.

No code, migration, test, or repository documentation was changed as part of this review.