# B6-05 — lp033 Forward-Only Migration Operational Disposition

- Status: **CLOSED — ACCEPTED OPERATIONAL POLICY**
- Phase: B6 — Adversarial Acceptance
- Design/source: `alembic.lp/versions/lp033_graph_node_unit_identity_fk.py`
- Baseline branch / SHA: `feat/learning_resource_design` / `cc5cd26ed70ff31c24036f0b66110ea27b93a4ec`
- Owner decision: 2026-12-05T04:49:26Z — record the disposition and update the repository source.
- Scope: documentation and decision record only. No migration or application code changes.
- Production migration: **not authorized**.

## Decision

Retain lp033 as a forward-only migration. Do not implement a downgrade that restores the former graph-node foreign key from `lp_graph_nodes.unit_id` to `lp_learning_units.id`.

The intended post-lp033 model is:

- `lp_graph_nodes.unit_id` references `lp_learning_unit_identity.id`, the stable logical LearningUnit identity.
- The existing composite run-scoped constraint continues to bind `(processing_run_id, unit_id)` to `lp_document_processing_run_unit(processing_run_id, identity_id)`.
- Version identity remains distinct from logical identity. A logical identity UUID is not required to equal a particular LearningUnit version primary key.

Restoring the old FK can reject legitimate graph nodes whose logical identity ID differs from their version ID. A downgrade would therefore reintroduce a schema contract that is incompatible with valid post-migration data.

## Migration safeguards reviewed

The lp033 upgrade:

1. Requires exactly one constraint named `fk_lp_graph_nodes_unit_identity`.
2. Verifies that the existing constraint is the expected old single-column FK to `lp_learning_units.id`; it fails closed on an unexpected schema.
3. Preflights graph-node unit references against `lp_learning_unit_identity` and refuses to proceed when orphan references exist.
4. Replaces only that FK with the identity-table FK using `ON DELETE RESTRICT`.
5. Leaves the composite run-unit identity constraint in place.
6. Does not rewrite graph-node data.

The preceding lp013 migration seeded legacy LearningUnit identity IDs from their historical version IDs, preserving legacy graph-node references during the identity-model introduction. Newer data is not required to preserve that equality.

## Operational rollback and recovery policy

- A successful lp033 migration is **not** rolled back with `alembic downgrade lp032`.
- If application deployment fails before any incompatible new-model writes are accepted, recovery must use a verified pre-lp033 database backup together with the compatible application version, or correct forward and redeploy.
- If writes using distinct logical identity/version IDs have been accepted, recovery is forward-only unless a separately designed and proven data migration establishes a safe alternative.
- A database restore can discard writes made after the backup. The recovery plan must explicitly account for replay, reconciliation, and possible data loss.
- A failed or interrupted migration requires inspection of the actual schema and Alembic revision state before retry or recovery; do not assume transactional rollback occurred on every supported database.

## Production migration prerequisites

Before any production lp033 migration is authorized:

1. Quiesce application writers for the migration window.
2. Capture a consistent pre-migration database backup.
3. Verify backup completion and demonstrate that the backup is restorable.
4. Apply lp033 and verify the Alembic revision.
5. Verify that `fk_lp_graph_nodes_unit_identity` references `lp_learning_unit_identity(id)`, the old FK is absent, and the composite run-unit FK remains.
6. Run application-level smoke checks before reopening writers.
7. Retain the pre-migration backup under the operational recovery policy.

Backup/restore rehearsal remains a production-readiness prerequisite; it was not demonstrated by the B5 migration evidence. The existing reported fresh PostgreSQL upgrade/schema verification and SQLite publication tests establish migration/schema behavior, not production backup recoverability or interrupted-migration recovery.

## Evidence and limitations

- Source inspected: `alembic.lp/versions/lp033_graph_node_unit_identity_fk.py` and the lp013 legacy identity backfill.
- Luna-reported at exact HEAD `7beeabf17796abed7a40025de47ffcabe700324e`: fresh Docker PostgreSQL upgrade through lp033 succeeded; the resulting identity FK and retained composite FK were verified; the old FK was absent; SQLite publication suite reported 19 passed; PostgreSQL concurrency reported 4 passed.
- The later B5 final validation was reported at `cf19e7fdc8067989803ff1460b468acd99cec243`. The B5 full-suite failures and repository Ruff findings were separately adjudicated as outside B5 focused gates.
- ChatGPT inspected source and records; it did not execute migrations, tests, or backup restoration.
- Not established: production backup restoration, point-in-time recovery, interrupted lp033 migration recovery, or compatibility of every historical application binary with post-lp033 data.

## Acceptance

**B6-05 is CLOSED** with the forward-only policy and production prerequisites above. No downgrade code is to be added. This closure accepts the migration design and its operational recovery model; it does not authorize a production migration or certify backup/restore readiness.

## Time log

Exact task start/end and active-effort timestamps were not captured; no retrospective precision is asserted. Work in this turn consisted of source/record inspection and repository documentation updates.
