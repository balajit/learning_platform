# P2 Failure-Injection Evidence — 2026-11-29

## Scope

This artifact records controlled failure behavior across the extraction, topology, math, OCR, resource, emission, and completeness seams. No expected output or threshold was weakened.

## Matrix

| Injection | Evidence | Observed outcome | Gate |
|---|---|---|---|
| Native page/resource refusal | `tests/unit/test_extraction_resource_limits.py` | Typed `RESOURCE_LIMIT_EXCEEDED`; configured and observed values retained; failure is non-recoverable | Pass |
| OCR-region overage | `tests/unit/test_pipeline_document.py::test_runner_ocr_region_limit_below_exact_and_over` | Below and exact limits admit; overage persists a typed failure through the production runner page extraction record | Pass |
| Math-depth refusal | `tests/unit/test_math_helper.py::test_math_depth_limit_preserves_explicit_unresolved_outcome`, `tests/unit/test_fixture_equations.py::test_math_depth_limit_reaches_production_emission` | Structural result is `preserved_unresolved` with `math_depth_limit_exceeded`; source-backed equation output does not claim structural success | Pass |
| Invalid topology | `tests/unit/test_table_topology.py::test_invalid_topology_cannot_fall_back_to_legacy_grid`, `::test_ambiguous_native_match_is_unresolved_at_emission_boundary` | Topology remains unresolved and cannot silently fall back to legacy-grid success | Pass |
| Malformed math structure | `tests/unit/test_math_helper.py::test_invalid_structural_node_becomes_preserved_unresolved` | Explicit unresolved diagnostic is emitted and malformed structure is not serialized as success | Pass |
| Canonical completeness failure | `tests/unit/test_completeness.py::test_completeness_propagates_canonical_validation_failure` | Completeness records a `canonical_consistency` finding and remains fail-closed | Pass |

## Reproducible command

```text
.venv/bin/pytest -q tests/unit/test_extraction_resource_limits.py tests/unit/test_math_helper.py tests/unit/test_fixture_equations.py tests/unit/test_table_topology.py tests/unit/test_completeness.py tests/unit/test_pipeline_document.py::test_runner_ocr_region_limit_below_exact_and_over
```

The focused command passed after the OCR runner import and evidence-update fixes. The full suite separately records the approved 21-node residual set in `full_suite_p2_20261129_classification.md`.

## Gate decision

The failure-injection gate passes for the qualified seams. The remaining residual limitations are the owner-approved nested/multi-page topology outcomes and the approved immutable regression set; neither was converted into a success by the injections.
