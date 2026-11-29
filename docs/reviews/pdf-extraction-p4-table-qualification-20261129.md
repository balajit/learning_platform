# Table Reconstruction — P4 Evidence

## Status

**P4 TABLE QUALIFICATION IMPLEMENTED — supported table paths are bounded, deterministic, and regression-classified.**

Nested and multi-page topology remain explicit owner-approved unsupported outcomes. No detector thresholds or expected outputs were weakened.

## Implemented safeguards

- Added `TableReconstructionLimits` with bounds for candidates, rows, columns, occupancy cells, subdivision iterations, and pairwise comparisons.
- Added corresponding optional `ExtractionLimits` overrides and propagation through captured page contexts and page layouts.
- Added preflight rejection for excessive rows, occupancy, columns, pairwise gap comparisons, subdivision iterations, and non-finite geometry.
- Added candidate-budget refusal at table-topology attachment.
- Resource refusal returns structured `RESOURCE_LIMIT_EXCEEDED` or `TABLE_GEOMETRY_INVALID` evidence and maps to `resource_unsafe`; no partial accepted grid is emitted.
- Optimized `gap_mids_filtered()` with sorted center indexes and binary-search candidate selection while preserving the existing consensus semantics.
- Added deterministic adversarial coverage for borderless tables, horizontal-rule tables, empty cells, wrapped descriptions, aligned prose rejection, budget exhaustion, non-finite geometry, and the complete topology outcome vocabulary.
- Added bounded deterministic parameterized invariant coverage in place of Hypothesis; the repository does not currently depend on Hypothesis.

## Validation

```text
.venv/bin/pytest -q tests/unit/test_inferred_grid.py tests/unit/test_table_phase4_adversarial.py tests/unit/test_extraction_resource_limits.py tests/unit/test_table_topology.py
55 passed, 6 warnings
```

```text
.venv/bin/pytest -q tests/unit/test_inferred_grid.py tests/unit/test_table_phase4_adversarial.py tests/unit/test_table_contract.py tests/unit/test_table_regions.py tests/unit/test_table_topology.py tests/unit/test_table_typing.py tests/unit/test_synth_table_e2e.py tests/unit/test_table_ledger.py
104 passed, 7 warnings
```

## Complexity measurement

On a deterministic synthetic input of 250 rows and 2,000 boxes, the optimized inferred-grid path completed the three recorded post-warm-up runs in approximately `0.000489s`–`0.024396s`, with a median of `0.000518s`. The configured default bounds remain active during the measurement.

Dedicated before/after equivalence and benchmark evidence is recorded in `verification/fixtures/phase4/p4_inferred_grid_equivalence_20261129.md`: reference median `0.110547s`, optimized median `0.031863s`, output equivalence `True`.

The explicit fixture-class traceability matrix is recorded in `verification/fixtures/phase4/p4_table_fixture_matrix_20261129.md`.

## Scope and limitations

- The supported ruled, inferred, hybrid, merged, empty-cell, wrapped-text, false-positive, and ownership paths remain covered by the existing table fixture suite plus the new adversarial cases.
- Nested and cross-page cases remain explicit `unsupported` outcomes by owner approval.
- Hypothesis was not added because it is not an existing project dependency; deterministic generated pytest cases provide the current property-style invariant coverage.
- Full-suite regression classification remains against the immutable approved 38-failure baseline.

## Final full-suite regression

```text
.venv/bin/pytest -q
21 failed, 1707 passed, 15 skipped, 12 deselected, 14 warnings
```

All 21 failures remain within the approved immutable 38-failure baseline. No new out-of-set regression was introduced by Phase 4.

## Gate decision

The Phase 4 table resource, deterministic termination, adversarial coverage, inferred-grid optimization, and final regression gates pass for the qualified scope.
