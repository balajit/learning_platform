# R0 Baseline and Contract Inventory — 2026-11-29

## Authorization and scope

R0 was authorized by the owner after review of the residual-gap plan. This artifact records baseline, test-population, contract, and evidence inventory only. No R1–R4 implementation or test changes were made.

## Test tiers

| Tier | Command/selection | Collected | Status |
|---|---|---:|---|
| Fast non-server | `.venv/bin/pytest -q` using configured `not slow and not server` | 1684 selected, 79 deselected | executed |
| All non-server | `.venv/bin/pytest -q -m 'not server'` | 1751 selected, 12 deselected | terminated at 120s; no valid result |
| Server | `.venv/bin/pytest --collect-only -q -m server` | 12 selected, 1751 deselected | collection only; service prerequisites not qualified |

The default command is intentionally the fast non-server tier, not the full suite. Slow tests are explicitly on-demand. Serial and xdist comparisons must use the same tier and marker expression.

## Fast-tier result

```text
16 failed, 1656 passed, 12 skipped, 79 deselected, 14 warnings
Duration: 66.72s
Exit code: 1
```

All 16 fast-tier failure nodes are contained in both the reported 21-node P2 classification and the reported 24-node closure classification. Exact node lists are stored beside this report.

## Owner-authorized current baseline

The owner authorized replacing the incomplete 38-node historical baseline with the current original-state baseline captured from detached `origin/main` at `4b5c3f5`. That run selected the main branch's default fast non-server population: 1,628 collected, 12 deselected, with 39 failures, 1,574 passes, 15 skips, 14 warnings, and 157.86s duration. The exact 39-node set is in `main_failure_nodes.txt`; the complete selected population is in `main_fast_nodes.txt`.

The current branch's 16 fast-tier failures are an exact subset of the owner-authorized 39-node main baseline: 16 intersection, 0 current-only nodes, and 23 main-only nodes. The historical 38-node artifact and its hash remain preserved as prior evidence and are not overwritten.

## Immutable baseline limitation

The preserved artifact `verification/fixtures/phase4/full_suite_after.txt` has SHA-256 `38e472336bc7c05122cc4551cca0c52de23cee9ce898c634cabf457106b3a497`, but it contains no complete stable node-ID list. The owner-authorized main baseline now supplies an exact reproducible current-state comparison without modifying that historical artifact.

## Environment and lockfile

- Revision: `10fe38cbd4f3cbfa8ba7c3c03623332b467b2a5f`
- Pytest: `9.1.1`
- pytest-asyncio: `1.4.0`
- pytest-xdist: `3.8.0`
- `uv lock --check`: passed
- `pyproject.toml` SHA-256: `85fba736356c540b8ef44bb9d7642a082c2daf3ffe215d21664f2423c19e71f8`
- `uv.lock` SHA-256: `580ea2925fd9e3a2e66edbdf3603194843619b3c56a932aeb001749b1b53ba15`

The lockfile contains the intended `pytest-xdist`/`execnet` additions and unrelated resolver-marker normalization. Platform validation remains a follow-up evidence requirement; R0 does not rewrite the lockfile.

## Focused target selection

The following three OCR-related targets were explicitly collected under `-m 'not server'`: `test_ocr_outcome_records_confidence_policy_for_low_score`, `test_ocr_region_admission_refuses_before_provider_and_render`, and `test_runner_ocr_region_limit_below_exact_and_over`. Selected count: 3. No claim is made here that the targets executed as part of R0.

## Contract inventory

Callers and limit classifications are recorded in `callers.txt` and `limit_classification.txt`. Key findings:

- OCR region refusal is page-scoped and occurs before default provider construction/rendering; OCR qualification remains deferred.
- Text, image, image-byte, drawing, and table-cell limits are observed after native capture/materialization.
- Table candidate limits occur after table discovery and before topology acceptance.
- Inferred-grid row, column, occupancy, iteration, and pairwise budgets have preflight/boundary checks after candidate observations exist.
- Page-limit scope spans document capture and runner unit clamping and requires an explicit single-budget contract in later core-PDF work.

## Gate decision

**R0: PASS for the owner-authorized fast non-server baseline; PARTIAL for the broader all-non-server tier.** The exact current-state baseline comparison is reproducible against detached `origin/main`, while the broader all-non-server run was terminated at 120s before producing a valid result. R1–R4 implementation remains unauthorized.
