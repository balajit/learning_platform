# Gate E — PDF Extraction Integrity Validation

**Date:** 2026-11-30
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**HEAD:** `8c0db9e2a5138266eca3f774e46455bc4fdeba85`
**Gate:** E — current-head qualification
**Authorized finding:** PIR-13

## 1. Scope and closure decision

Gate E was explicitly authorized after Gate D approval. The current working tree contains uncommitted Gate A–D changes; HEAD remains the pre-gate commit and is recorded separately from working-tree qualification. This gate executed the required focused, marker, serial, and xdist populations.

**Closure decision: PARTIAL/BLOCKED — local qualification, serial/xdist population equivalence, and GitHub API status evidence are verified, but final Gate E closure is blocked by the absence of an approved comparable baseline.** The zero-status result is recorded as no status, not pass.

## 2. Completion inventory

| ID | Requirement | Provenance | Status | Evidence |
|---|---|---|---|---|
| E-01 | Capture current collection populations and exact node manifests | ORIGINAL_REQUIREMENT / PIR-13 | VERIFIED | Gate E node manifests and hashes in `gate_e_result_manifest.json` |
| E-02 | Execute focused current-head qualification | ORIGINAL_REQUIREMENT / PIR-13 | VERIFIED | 255 passed, 1 skipped, 6 warnings |
| E-03 | Execute fast/slow non-server and server populations | ORIGINAL_REQUIREMENT / PIR-13 | VERIFIED | Separate raw outputs and hashes for all marker populations |
| E-04 | Execute full serial qualification | ORIGINAL_REQUIREMENT / PIR-13 | VERIFIED | 1,815 passed, 9 skipped, 14 warnings, 0 failed |
| E-05 | Execute full xdist qualification and compare populations | ORIGINAL_REQUIREMENT / PIR-13 | VERIFIED for local equivalence | 1,815 passed, 9 skipped, 0 failed; warning count differs only |
| E-06 | Compare failure IDs against approved comparable baseline | ORIGINAL_REQUIREMENT / PIR-13 | BLOCKED | No approved baseline exists for the final working-tree population; historical Gate 0 evidence is non-comparable |
| E-07 | Record available external status records | ORIGINAL_REQUIREMENT / PIR-13 | VERIFIED | GitHub REST API returned `pending`, zero statuses, and zero check runs; recorded as no status, not pass |

## 3. Qualification results

| Population | Result |
|---|---|
| Focused | 255 passed, 1 skipped, 6 warnings |
| Fast non-server | 1,739 passed, 6 skipped, 79 deselected, 14 warnings |
| Slow non-server | 64 passed, 3 skipped, 1,757 deselected, 7 warnings |
| Server | 12 passed, 1,812 deselected, 6 warnings |
| Full serial | 1,815 passed, 9 skipped, 14 warnings, 0 failed |
| Full xdist (`-n 2`) | 1,815 passed, 9 skipped, 21 warnings, 0 failed |

Serial and xdist agree on pass/skip/failure populations. Warning counts differ and are preserved as observed evidence.

## 4. Baseline and status limitations

- The historical Gate 0 run recorded 1,800 passed and 9 skipped at an earlier implementation state and different population. It is retained as historical evidence, not relabeled as an approved final baseline.
- No approved comparable baseline artifact was found for final Gate E comparison, so failure-ID comparison was not performed.
- GitHub REST API commit status and check-runs endpoints returned `pending`, zero status entries, and zero check runs. This is recorded as `no status records`, not pass. The local `gh` executable separately failed with `exec format error`.

## 5. Evidence

- Machine-readable manifest: `verification/fixtures/phase4/pir0_20261129/gate_e_result_manifest.json`
- Baseline comparison: `verification/fixtures/phase4/pir0_20261129/gate_e_20261130/gate_e_baseline_comparison.json`
- Environment: `verification/fixtures/phase4/pir0_20261129/gate_e_20261130/gate_e_environment.txt`
- GitHub status evidence: `verification/fixtures/phase4/pir0_20261129/gate_e_20261130/github_status.json`
- Exact node manifests and all raw population outputs: `verification/fixtures/phase4/pir0_20261129/gate_e_20261130/`

No commit or push was performed. Gate E remains open until the approved-baseline and external-status blockers are resolved or explicitly dispositioned by the owner.
