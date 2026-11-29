# P2 Source-PDF Reconciliation — 2026-11-29

## Authoritative artifact

The authoritative Phase 6 fixture is `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`.

| Artifact | Pages | SHA-256 | Result |
|---|---:|---|---|
| Repository fixture | 18 | `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102` | Confirmed |
| Available source `~/Downloads/AP_Physics_1_Review2.pdf` | 18 | `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102` | Byte-identical |

The repository fixture and available source have identical SHA-256 values and page counts. Historical Phase 4 statements that describe the original comparison PDF as unavailable remain preserved historical statements; they are superseded for the current P2 run by the verified repository fixture and matching available source.

The immutable approved baseline remains `verification/fixtures/phase4/full_suite_after.txt` with SHA-256 `38e472336bc7c05122cc4551cca0c52de23cee9ce898c634cabf457106b3a497`.

## Gate decision

Source identity and digest reconciliation pass. The P2 source is reproducible from the repository fixture without relying on an unverified replacement.
