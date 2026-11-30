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

## Follow-up qualification — original-design TDR-01–TDR-10 — 2026-11-29

The owner-authorized follow-up extends, but does not rewrite, the historical P4 result. It adds deterministic production-path evidence for same-region detector agreement/hybrid/conflict outcomes, a real PyMuPDF borderless table, logical wrapped-row continuation, document-wide source-atom flow validation, typed confidence dimensions, candidate-admission diagnostics, exact fixture traceability, explicit unsupported outcomes, and a scaling/peak-allocation matrix.

Focused execution is recorded by `tests/unit/test_table_reconstruction_tdr.py`; the selection passed 10 tests with 6 warnings at the latest checkpoint. The machine-readable TDR result and scaling manifests are `f8ab61f359612ad9f880824c4180f820dabd77941f541503a1ee4f22d501da22` and `3a926a711303433e4e7ad081f91bdbf3c0c923dfd9f15a02251c5c5e1a94ecd7`. The large scaling case refuses deterministically at the configured pairwise bound; it is not reported as a successful timing result. PyMuPDF provider-internal candidate list materialization remains explicitly classified rather than overstated as pre-provider protection.

TDR-08 retains the deterministic generated-case strategy without adding Hypothesis. TDR-09 remains explicit non-success scope for nested, cross-page, shaded/no-stroke, and scanned-image-only inputs. R5 and the historical full-suite failure classification remain unchanged.
