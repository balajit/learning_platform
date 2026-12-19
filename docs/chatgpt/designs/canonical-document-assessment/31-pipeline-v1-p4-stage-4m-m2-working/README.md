# M2 active design workspace

[Immutable decomposed baseline](../31-pipeline-v1-p4-stage-4m-m2/README.md) — decomposition commit `b4c288ac`.

The baseline is generated and integrity checked. Do not edit its files or place working files inside its directory: the build utility rejects unexpected files and verifies document hashes. This sibling directory contains active design amendments only.

## G03 — bounded geometry

**Design complete — bounded M2 scope.**\n\nLatest G03 contract commit: `a8004b59b95c51cb1556a0875a67b3458d74ae5d`. Latest adversarial review commit: `9eb2191d73772c7d61ccccf602854c7a0924f161`.

| Artifact | Purpose |
|---|---|
| [01 — Bounded geometry contract](G03/01-bounded-geometry-contract.md) | Repository findings, precedence decisions, P4 quad derivation, local frames, row model, pair metrics, scale/uncertainty and acceptance criteria |
| [02 — Adversarial review and acceptance](G03/02-adversarial-review-and-acceptance.md) | Numerical implementation sketches, worked tests, adversarial findings, corrected pair enumeration boundary and acceptance matrix |

**Baseline status:** G03 is marked Partial in the immutable source matrix. The two amendments supersede the G03 design contract for bounded M2 geometry and make that bounded design implementation-ready. They do not rewrite the historical source status. M1-B, provider-error qualification and unsupported transform classes remain explicit gates; design closure does not mean application implementation or empirical qualification.

## Amendment contract

Each amendment identifies baseline block IDs and exact contracts superseded, source commit inspected, implementation changes, executable acceptance cases, and unresolved qualification gates. Unchanged baseline contracts remain authoritative. An amendment becomes authoritative only when committed and indexed here as accepted design; conflicting amendments must be reconciled before acceptance. Design completion does not imply implementation or empirical qualification.

## Bounded retrieval

Start with the [G03 entry point](../31-pipeline-v1-p4-stage-4m-m2/gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md) and [quad evidence](../31-pipeline-v1-p4-stage-4m-m2/gaps/G03-part-01-affine-and-native-shape-evidence.md). Retrieve shared sections by anchor or source block ID only when needed. Query the JSON manifest programmatically; do not load it into model context. The reviewed implementation baseline is `879bc6dca5546033852727afce9aa798dc057b5a`. Numerical examples were independently recalculated. Repository tests were not run because this deliverable changes design documentation only. No application source files or generated baseline documents were modified.
