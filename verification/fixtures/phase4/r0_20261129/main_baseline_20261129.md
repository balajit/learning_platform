# Owner-Authorized Main Baseline — 2026-11-29

## Authorization

The owner authorized replacing the incomplete historical 38-node baseline for current R0 comparison with the original-state result from detached `origin/main`. The historical artifact remains preserved and unchanged.

## Run

- Revision: `4b5c3f5637688f7f99638fbd450487518d195ff3`
- Ref: `origin/main`
- Worktree: detached read-only baseline worktree
- Command: `PYTHONPATH=src /Users/rthumm200/workspace/apps/master-it-base/learning_platform/.venv/bin/pytest -q --tb=short -r fE`
- Selection: main branch default fast non-server tier (`not slow and not server`)
- Collected: 1,628 selected, 12 deselected
- Result: `39 failed, 1574 passed, 15 skipped, 12 deselected, 14 warnings`
- Duration: `157.86s`
- Exit code: `1`
- Exact failure nodes: `main_failure_nodes.txt`
- Exact collected nodes: `main_fast_nodes.txt`

## Comparison with current branch

The current branch fast-tier result contains 16 failures. All 16 are present in the owner-authorized 39-node main baseline; there are no current-only nodes and 23 main-only nodes. This comparison is selection-qualified for the default fast non-server tier, while the current branch's broader all-non-server execution remains incomplete.

## Decision

The 39-node main result is the owner-authorized current-state baseline for R0. It is a dated reproducibility artifact, not a claim that the suite is green and not authorization for R1–R4 implementation.
