# PDF Extraction Integrity — P2 Completion Plan

## Purpose

This plan closes the remaining P2 qualification gates without changing the approved immutable 38-failure baseline, weakening thresholds, rewriting expected outputs, or changing the accepted P1 limitations. It is an execution plan only; overall readiness remains `NOT READY` until the evidence gates and owner approval are complete.

## Current boundary

- P0 is owner-certified.
- P1 is complete within its approved scope; nested and multi-page topology remain explicit unsupported outcomes, and Docling normalization remains deferred.
- P2 resource enforcement is implemented for page, text, image, drawing, table-cell, OCR-region, and math-depth limits, but several boundaries still require production-path qualification.
- The working tree contains uncommitted implementation and evidence changes. No reset, checkout, commit, or push is permitted as part of this plan.
- The approved 38-node failure set remains immutable and is the only accepted drift classification.

## Completion gates

P2 can be marked complete only when every gate below has a dated, reproducible artifact.

| Gate | Required result | Evidence artifact |
|---|---|---|
| G1 Resource boundary qualification | OCR and math-depth below/exact/over-limit behavior is typed, fail-closed, and proven through the production runner | `docs/reviews/pdf-extraction-p2-resource-boundaries-20261129.md` plus focused test output |
| G2 Failure injection | Injected capture, topology, math, OCR, and resource failures reach canonical output and completeness without silent success or legacy fallback | `verification/fixtures/phase4/p2_failure_injection_20261129.md` |
| G3 Determinism | Repeated PDF-to-canonical runs produce equivalent canonical JSON, archive identity, evidence digest, failure ordering, and completeness accounting | `verification/fixtures/phase4/p2_determinism_20261129.md` |
| G4 Source identity | The Phase 4 source-PDF statement is reconciled with the named Phase 6 fixture, byte identity, page count, and SHA-256 | `verification/fixtures/phase4/p2_source_reconciliation_20261129.md` |
| G5 Independent visual comparison | Canonical rendering is compared with independently rendered source evidence using a documented method and explicit residual discrepancies | `verification/fixtures/phase4/p2_render_comparison_20261129.md` and retained render outputs |
| G6 Performance | Per-stage time and peak memory are measured on named representative fixtures with commands, environment, sample policy, and results | `verification/fixtures/phase4/p2_performance_20261129.md` |
| G7 Regression classification | The final full suite is classified by node ID against the immutable 38-failure set; every out-of-set failure is resolved or explicitly blocks certification | `verification/fixtures/phase4/full_suite_p2_20261129_classification.md` |
| G8 Owner decision | Final report links all artifacts, records residual limitations, and contains explicit owner approval or rejection | `docs/reviews/pdf-extraction-p2-final-20261129.md` |

## Execution order

### WP0 — Freeze qualification inputs

1. Re-read the immutable baseline artifact and record its SHA-256 without modifying it.
2. Record the current revision, Python/environment versions, fixture paths, and working-tree state in the final evidence package.
3. Select and freeze representative fixtures before measurements: one native equation fixture, one table-rich fixture, one OCR/raster fixture, and the named Phase 6 source fixture.
4. Confirm that all new evidence files use dated names and do not overwrite P0/P1 or historical Phase 4/6 artifacts.

**Exit condition:** Inputs, baseline, commands, and fixture identities are recorded and unchanged.

### WP1 — Complete resource-boundary qualification

Add focused tests through the actual production path rather than only testing model constructors.

1. OCR regions: exercise below-limit, exact-limit, and over-limit cases through `run_pipeline(..., limits=...)` or its smallest production-equivalent seam. Assert that the over-limit case emits `RESOURCE_LIMIT_EXCEEDED`, retains configured and observed values, is non-recoverable, reaches page/document completeness, and cannot produce a successful canonical projection.
2. Math depth: exercise below-limit, exact-limit, and over-limit trees through capture → segmentation → emission. Assert that the over-limit case is `preserved_unresolved`, includes `math_depth_limit_exceeded`, preserves source ownership/fallback text, and does not emit a structural success node.
3. Re-run existing page, text, image-byte, drawing, and table-cell boundary tests so the new coverage does not alter prior contracts.
4. Record test node IDs, warning state, and static-check output in the G1 artifact.

**Exit condition:** Every declared P2 boundary has below/exact/over evidence where meaningful, typed values, and fail-closed production behavior.

### WP2 — Failure injection across PDF-to-canonical output

Use controlled test doubles or fixture-local injection points; do not alter expected production behavior to make an injection pass.

1. Inject native capture failure, OCR-limit failure, math-depth refusal, invalid topology, and canonical emission failure independently.
2. Run each case through the full production chain: PDF input, capture, segmentation, detection, resolution, verification, canonical emission, archive binding, and completeness.
3. Assert that each injected failure has a stable typed code, source/page association, non-success outcome, completeness accounting row or finding, and no legacy-success fallback.
4. Assert that unrelated pages/units retain their normal outcomes where the pipeline contract permits isolation.
5. Save the injection matrix, expected outcome, observed outcome, and test node IDs in G2.

**Exit condition:** Every injected failure is visible at the canonical/completeness boundary and no injected failure is silently dropped or converted to success.

### WP3 — Repeated-run determinism

1. Run each representative fixture at least twice from clean in-memory pipeline state using identical limits and configuration.
2. Compare canonical JSON, normalized page/layout output, archive manifest and identity, source/evidence digests, transformation IDs, failure ordering, completeness findings, and status values.
3. Exclude only documented operational metadata such as timestamps, and record the exact normalization rule.
4. Repeat the failure-injection matrix for at least one successful and one degraded/refused path.
5. If any mismatch occurs, classify it as implementation drift and fix or block the gate; never normalize away substantive differences.

**Exit condition:** Equivalent inputs produce byte-equivalent or explicitly normalized-equivalent durable outputs, including failure paths.

### WP4 — Reconcile source-PDF identity and digest

1. Locate the exact Phase 4 source-PDF statement and the named Phase 6 fixture reference.
2. Compute SHA-256, byte length, page count, and source identity for the repository fixture and the available source artifact.
3. Compare the values against every historical statement and classify each as confirmed, superseded, or unsupported.
4. Preserve historical reports; add a reconciliation artifact that names the authoritative fixture for P2 and explains any replacement-source limitation.
5. Verify the digest recorded in the extraction archive and canonical completeness metadata matches the authoritative fixture.

**Exit condition:** There is one explicit authoritative source identity for P2, with no unresolved contradiction between historical statements and current evidence.

### WP5 — Independent canonical render comparison

1. Render the authoritative source PDF independently from extraction/canonical rendering using a separate command or renderer path.
2. Render the canonical output through the project’s canonical renderer without reusing the extraction layout as the comparison oracle.
3. Compare page count, page dimensions, text/geometry overlays, table boundaries, equation regions, image regions, and visually material omissions or additions.
4. Retain source and canonical render outputs or content-addressed references, record tool/version/flags, and distinguish visual evidence from semantic extraction evidence.
5. Classify discrepancies as accepted limitation, source-fixture mismatch, renderer difference, extraction defect, or unresolved blocker.

**Exit condition:** Visual status is independently evidenced and every material discrepancy has a disposition; an unavailable independent renderer remains a blocking limitation, not a pass.

### WP6 — Stage timing and memory qualification

1. Measure capture, segmentation, detection, resolution, verification, emission, archive binding, and completeness separately where the existing runner exposes stage boundaries; otherwise add minimal non-semantic timing instrumentation.
2. Measure representative fixtures under a fixed environment with one warm-up and at least three recorded runs per fixture.
3. Capture wall-clock time, peak resident memory, page count, output size, and configured resource limits. On macOS, use the repository-approved `/usr/bin/time -l` or an equivalent non-invasive measurement command.
4. Report median and range, fixture identity, command, environment, and whether OCR/model loading is included.
5. Treat crashes, limit bypasses, unbounded growth, or unexplained outliers as blockers requiring investigation.

**Exit condition:** Per-stage performance and memory are reproducibly measured and no P2 resource regression is unexplained.

### WP7 — Final regression run and immutable classification

1. Run the full configured suite once for the final P2 checkpoint, preserving raw output and the exact command.
2. Extract node IDs and classify each result against the immutable approved 38-node set.
3. Report passed, skipped, deselected, warning, approved-baseline failure, and new out-of-set failure counts separately.
4. Compare with the last P1 classification without rewriting prior reports.
5. Any new failure outside the approved set blocks G7 until fixed and rerun; an approved failure that changes behavior still requires investigation and documentation.

**Exit condition:** The final suite has no unexplained out-of-set failures and the classification artifact is independently checkable.

### WP8 — Final evidence and owner approval

1. Update the active P2 evidence report with implementation references, all gate artifacts, exact commands, test results, residual limitations, and the final baseline classification.
2. Mark each P2 todo item complete only when its artifact exists and its exit condition is satisfied.
3. Keep readiness `NOT READY` while any gate is blocked, unverified, or awaiting owner decision.
4. Request explicit owner approval for P2 certification and readiness transition. Owner approval must identify any bounded residual limitation; it must not silently approve missing evidence.
5. Only after approval may a separate request address commit or push; this plan authorizes neither.

## Required final report structure

`docs/reviews/pdf-extraction-p2-final-20261129.md` should contain:

1. Status and owner decision.
2. Scope, revision, environment, fixtures, and immutable baseline digest.
3. A gate table linking G1–G8 to evidence and status.
4. Resource-boundary results with configured/observed values.
5. Failure-injection and determinism results.
6. Source identity and digest reconciliation.
7. Independent visual comparison and discrepancy dispositions.
8. Timing and memory results.
9. Final full-suite classification against the 38-node baseline.
10. Residual limitations, deferred Docling normalization, and accepted nested/multi-page unsupported topology outcomes.
11. Explicit readiness decision and owner approval record.

## Stop conditions

Stop and preserve evidence for owner review if any of the following occurs:

- A failure appears outside the immutable 38-node set.
- A resource-limit overage produces canonical success or loses configured/observed values.
- Repeated runs differ in substantive canonical, archive, digest, failure, or completeness output.
- Source identity cannot be reconciled or the authoritative fixture is unavailable.
- Independent rendering cannot be performed or reveals an unresolved material discrepancy.
- Performance or memory measurements show unexplained regression or limit bypass.
- Any proposed fix would weaken thresholds, rewrite expected outputs, conceal a failure, or alter an accepted limitation.
