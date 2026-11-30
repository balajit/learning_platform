# PDF Extraction Integrity — P2 Qualification Evidence

## Status

**P2 CERTIFIED — owner approval recorded 2026-11-29; overall readiness `READY` within the documented scope.**

## Implemented resource evidence

Native capture now observes decoded image-byte totals and compares them with `ExtractionLimits.max_image_bytes`, producing typed, non-recoverable `RESOURCE_LIMIT_EXCEEDED` failures. Existing limits remain active for pages, text characters, images, drawings, table cells, and OCR regions.

Mathematical reconstruction now accepts an explicit `max_depth` admission bound; over-depth trees become `preserved_unresolved` with `math_depth_limit_exceeded` diagnostics. Captured page contexts and segmented lines now carry `ExtractionLimits.max_math_depth` into emission.

The document runner now accepts optional `ExtractionLimits` and records typed `max_ocr_regions` failures after resolved OCR outcomes are attached to page extraction evidence.

Focused resource tests cover negative-limit rejection, over-limit page refusal, exact page-limit admission, typed text-limit failures containing configured and observed values, and exact/over-limit decoded image-byte boundaries. The image-byte observation uses decoded payload bytes rather than base64 string length.

Production-path OCR qualification now covers below, exact, and over-limit admission through `run_pipeline(..., limits=...)`. Production-path math qualification covers an over-depth equation fixture and records `preserved_unresolved` with `math_depth_limit_exceeded`.

## Validation

```text
.venv/bin/pytest -q tests/unit/test_extraction_resource_limits.py tests/unit/test_completeness.py tests/unit/test_pipeline_document.py::test_runner_ocr_region_limit_below_exact_and_over tests/unit/test_fixture_equations.py::test_math_depth_limit_reaches_production_emission
33 passed, 7 warnings
```

```text
Focused Ruff: implementation/test files pass except pre-existing findings in the large emitter module; see final report.
git diff --check: passed
```

## Qualification artifacts

- `verification/fixtures/phase4/p2_failure_injection_20261129.md`
- `verification/fixtures/phase4/p2_determinism_20261129.md`
- `verification/fixtures/phase4/p2_source_reconciliation_20261129.md`
- `verification/fixtures/phase4/p2_render_comparison_20261129.md`
- `verification/fixtures/phase4/p2_performance_20261129.md`
- `verification/fixtures/phase4/full_suite_p2_20261129_classification.md`
- `docs/reviews/pdf-extraction-p2-final-20261129.md`

## Owner decision

The owner approved P2 and accepted the residual approved baseline failures, independent render limitation, and documented static-analysis debt as bounded qualification limitations. No thresholds, expected outputs, or baseline classifications were weakened.

Overall readiness is `READY` within the documented scope.
