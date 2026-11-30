# PDF Extraction Integrity — P2 Final Qualification Evidence

## Status

**P2 CERTIFIED — owner approval recorded 2026-11-29; overall readiness `READY` within the documented scope.**

## Scope and invariants

- P0 remains owner-certified.
- P1 remains complete within its approved scope.
- Nested and multi-page topology remain explicit unsupported outcomes.
- Docling adapter normalization remains deferred.
- The approved immutable 38-failure baseline was not changed or weakened.
- No commit or push was performed.

## Gate summary

| Gate | Result | Evidence |
|---|---|---|
| G1 Resource boundaries | Pass | Active P2 report; 33 focused tests; production OCR and math-depth coverage |
| G2 Failure injection | Pass for qualified seams | `verification/fixtures/phase4/p2_failure_injection_20261129.md` |
| G3 Determinism | Pass | `verification/fixtures/phase4/p2_determinism_20261129.md` |
| G4 Source identity | Pass | `verification/fixtures/phase4/p2_source_reconciliation_20261129.md` |
| G5 Independent rendering | Evidenced with bounded renderer limitation | `verification/fixtures/phase4/p2_render_comparison_20261129.md` |
| G6 Performance and memory | Pass for representative measurement scope | `verification/fixtures/phase4/p2_performance_20261129.md` |
| G7 Full-suite classification | Pass against approved baseline | `verification/fixtures/phase4/full_suite_p2_20261129_classification.md` |
| G8 Owner decision | Pass | Explicit owner approval recorded below |

## Regression result

The final suite reported `21 failed, 1684 passed, 15 skipped, 12 deselected, 14 warnings` in `221.20s`. Every failure is within the approved immutable 38-node set. No new out-of-set regression was observed.

## Static analysis note

`git diff --check` passes. Focused checks for the resource, runner, math, and fixture changes pass. Repository-wide Ruff still reports pre-existing large-module findings in `src/learning_platform/pipeline/document/emit.py`; those findings were not suppressed or reclassified as P2 success.

## Owner decision

The owner approved P2 and accepted the bounded visual renderer limitation and the approved 21-node residual failure set. This approval does not expand scope, remove the immutable baseline requirement, or change the explicit nested/multi-page unsupported topology and deferred Docling limitations.
