# Table Reconstruction — P3 Evidence

## Status

**P3 CONTRACT CLOSURE IMPLEMENTED — Phase 4 fixture and performance qualification remains separate.**

P3 extends the existing lattice, matrixed, inferred-grid, row-only, `Block`, `MatrixedGroup`, and canonical emission contracts. It does not create a competing canonical table hierarchy or alter the approved P0/P1/P2 readiness decision.

## Implemented contracts

- `BoundaryEvidence` and `TableCandidateEvidence` provide frozen, deterministic detector evidence envelopes.
- `candidate_from_observation()` normalizes mutable detector observations into immutable candidate records.
- `TableTopology` now carries candidate identity, evidence, source methods, source assignments, ownership dispositions, and reconciliation obligations.
- Native and compatibility topology adapters populate deterministic candidate/source contracts without fabricating missing source evidence.
- `reconcile_table_candidates()` provides one reconciliation seam for accepted, unresolved, and unverified candidates.
- Alignment candidates require independent row and column evidence; proposed or ambiguous alignment observations cannot become accepted topology.
- `TableOutcome` defines the shared accepted, unresolved, unsupported, degraded, unverified, and resource-unsafe vocabulary.
- Emission consumes explicit topology outcomes and cannot fall back to legacy table content for non-success outcomes.
- Completeness accounts explicit non-success topology outcomes in addition to coordinate and physical dispositions.
- Ambiguous native matches now persist `outcome=unresolved` alongside their existing finding.
- Native, compatibility, matrixed, lined-field, and row-only topology attachment now routes accepted records through the shared reconciliation boundary; candidate observations retain reconciliation outcomes on the page layout.
- Scope-qualified ownership, physical/logical mapping, flow cardinality, and lineage contracts are validated at the topology attachment seam; details are recorded in `docs/reviews/table-phase2-contract-closure-20261129.md`.

## Focused validation

```text
.venv/bin/pytest -q tests/unit/test_table_topology.py tests/unit/test_completeness.py tests/unit/test_table_regions.py tests/unit/test_pipeline_document.py::test_runner_segments_and_marks_stubs_degraded
69 passed, 6 warnings
```

Additional contract coverage verifies:

- deterministic candidate/boundary serialization;
- detector-observation normalization;
- source assignment and ownership disposition validation;
- duplicate source ownership refusal;
- insufficient borderless alignment evidence refusal;
- accepted hybrid evidence with independent row and column support;
- explicit topology outcome propagation into emission and completeness.

## Full-suite regression

```text
.venv/bin/pytest -q
21 failed, 1690 passed, 15 skipped, 12 deselected, 14 warnings
```

All 21 failures remain within the approved immutable 38-failure baseline. No new out-of-set failure was introduced by P3. The higher pass count reflects the added P3 contract tests; the historical P2 classification remains unchanged.

## Scope boundary

P3 closes the evidence and reconciliation contract. P4 remains responsible for the complete adversarial PDF fixture matrix, property-based randomized coverage, table-specific resource limits, inferred-grid complexity measurement/optimization, and full regression classification for those additions. Nested and multi-page topology remain owner-approved explicit unsupported outcomes.

## Gate decision

The P3 evidence/reconciliation contract gate passes. Phase 4 qualification is planned and does not invalidate current P0/P1/P2 approval.
