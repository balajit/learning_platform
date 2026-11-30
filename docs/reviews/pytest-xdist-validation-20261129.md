# Pytest xdist Validation — 2026-11-29

## Scope

Phase 5 validates parallel pytest execution with worker isolation, without weakening assertions, deleting coverage, or changing the approved immutable PDF-extraction failure baseline.

## Dependency and configuration

- Added `pytest-xdist>=3.6.0` to the `dev` dependency group in `pyproject.toml`.
- Refreshed `uv.lock` and synchronized the project environment.
- Confirmed pytest reports the xdist plugin as available in the synchronized environment.

## Hazard audit

The test tree was audited for fixed ports, shared temporary paths, and persistent filesystem writes. The localhost URLs in MCP client tests are request-construction inputs and do not start a listener. Database-backed fixtures already create isolated temporary SQLite databases per function. Filesystem-producing tests use `tmp_path` or temporary-directory fixtures; no worker-offset port or path change was required.

The graph database fixtures remain function-scoped because they create mutable schemas, sessions, and service state without a safe rollback/reset contract. Widening them for xdist would risk cross-test contamination and was not approved.

## Three-run qualification

Command, executed three consecutive times:

```text
.venv/bin/pytest -n auto --dist loadscope -q
```

| Run | Result | Duration |
|---:|---|---:|
| 1 | 16 failed, 1656 passed, 12 skipped | 57.17s |
| 2 | 16 failed, 1656 passed, 12 skipped | 48.65s |
| 3 | 16 failed, 1656 passed, 12 skipped | 47.63s |

The three failure node-ID sets are identical. No worker-only error, intermittent failure, or result-set divergence was observed.

## Failure classification

All 16 failures are members of the approved immutable 38-failure baseline recorded in `verification/fixtures/phase4/full_suite_p2_20261129_classification.md`. The parallel runs introduced no new out-of-set failure. The suite remains intentionally non-green within the approved residual baseline.

## Decision

**Phase 5 parallel execution qualification: PASS within approved scope.** The xdist command is reproducible and stable across three consecutive runs. The existing slow-tier markers and function-scoped mutable database fixtures remain in force.
