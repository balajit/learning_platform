# Full-suite post-P0 classification — 2026-11-29

## Run

- Revision: `37f8d74c9da8c1eccde6601a41d67f09bebf2ddc`
- Change under test: P0 completeness validation plus `_equation_latex()` tree-miss ledger fix.
- Command: `.venv/bin/pytest -q --tb=short -r fE`
- Result: `23 failed, 1636 passed, 15 skipped, 12 deselected, 14 warnings`
- Duration: `211.00s`
- Exit code: `1`
- Run output: captured by the execution harness at `/Users/rthumm200/.local/share/snip/tee/1795917248--venv-bin-pytest.log`

## Classification

All 23 current failing node IDs are represented in the approved Phase 4 38-failure exception snapshot. The previously outside-set node, `tests/unit/test_merged_assembly.py::test_tree_miss_is_ledgered_not_silent`, now passes after the narrow ledger fix.

The 15 approved historical failures not reproduced by this run remain changed/fixed/stale pending exact historical node-set extraction; they are not treated as new regressions.

## Gate result

No current failure is outside the approved drift set. The full-suite baseline comparison gate is **classified**, but P0 completeness certification remains open for production persisted-page integration and final evidence aggregation.
