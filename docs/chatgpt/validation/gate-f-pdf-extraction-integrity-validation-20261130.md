# Gate F — PDF Extraction Integrity Validation

**Starting commit:** `d409985e0dcfdfc8ee8ee38d43fc1bd2175d5190`
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Implementation commit:** `341b225392410a6d86a5c723d72c01c9f8978f47`
**Qualification commit:** `341b225392410a6d86a5c723d72c01c9f8978f47`
**Working tree at implementation qualification:** dirty before commit; implementation commit is now recorded
**Execution strategy:** most individual Gate F checks were run serially; xdist was introduced only for final aggregate verification at the owner's request

## 1. Disposition

**VERIFIED WITH OWNER-APPROVED F4 EXCEPTION — F1–F7 are verified for the exercised scope. F4’s PyMuPDF provider-materialization limitation is explicitly accepted as a platform limitation. Most individual F-gate checks were executed serially; xdist was used only in the final aggregate verification at the owner's request. The historical dirty-worktree/commit relationship remains as recorded in the raw evidence and is not changed by this documentation update.**

## 2. Completion inventory

| Criterion | Status | Evidence |
|---|---|---|
| F1 census completeness | VERIFIED | Census mutation tests and focused/full qualification |
| F2 table failure state integrity | VERIFIED | Provider failure, empty table, geometry inference, and completeness tests |
| F3 heuristic recovery semantics | VERIFIED | Heuristic mapping status blocks native certification |
| F4 resource admission | VERIFIED WITH OWNER-APPROVED EXCEPTION | Drawing overages produce deterministic spatial partitions without dropping drawings; derived-table content-size limits no longer reject/truncate; provider-owned materialization is accepted platform scope |
| F5 source-flow referential integrity | VERIFIED | Target, assignment-ID, scope, duplicate, foreign, and archive tests |
| F6 OCR deferral/identity | VERIFIED | Native runner passes `ocr=None`; duplicate bbox OCR identity test; no native OCR integration |
| F7 effective configuration | VERIFIED/BOUNDED | Existing Gate D manifest identity/configuration tests; OCR model digest remains deferred downstream scope |
| Focused Gate F qualification | VERIFIED | `gate_f_20261130/focused_current.txt`: 283 passed, 1 skipped, 7 warnings |
| Individual Gate F checks | PRIMARILY SERIAL | Most individual F-gate checks were executed serially; see the verified gate/test reports for their exact populations. |
| Final aggregate serial qualification | VERIFIED for recorded working tree | 1,823 passed, 9 skipped, 14 warnings, 0 failed in 318.95 seconds |
| Final aggregate xdist verification | SUPPLEMENTARY; owner-requested final run | 1,823 passed, 9 skipped, 21 warnings, 0 failed in 176.85 seconds |
| Serial/xdist comparison | AGGREGATE COUNTS ONLY | Pass/skip/failure totals match; this does not establish per-test outcome equivalence. Warning totals differ. |

## 3. Execution strategy and interpretation

Most individual Gate F checks were run serially during the gate work. xdist was not the routine execution mode for the individual gates; it was introduced only for the final aggregate verification at the owner's request. The final xdist run is supplementary execution-mode evidence, not a substitute for the serial gate evidence and not a reason to downgrade serial gate qualification.

The serial and xdist summaries have matching aggregate passed/skipped/failed counts. Aggregate equality alone does not prove per-test equivalence, ordering equivalence, or identical warning behavior. No per-test serial/xdist equivalence claim is made unless supported by test-ID-level reports.

## 4. Lifecycle confirmation

Native PDF processing reaches capture, segmentation, detection with no OCR provider, resolution, verification, archive binding, completeness, and attach persistence without waiting for OCR. Gate F does not move OCR earlier or make OCR mandatory.

## 5. Evidence

- Focused raw output: `verification/fixtures/phase4/gate_f_20261130/focused_current.txt`
- Focused SHA-256: `07f9aee387a913a9e86f3f0ed43a88e92a96e5c9c11329211eaf67cdd37eb8e7`
- Full serial summary: `verification/fixtures/phase4/gate_f_20261130/full_serial_current.txt`, SHA-256 `fae417bedfe29cb794a088a7da23ea7761ec895cf4adc432df9aba33fa84e2cf`
- Full xdist summary: `verification/fixtures/phase4/gate_f_20261130/full_xdist_current.txt`, SHA-256 `ae3e423b94343ff739cb19af98c3f16ce115e2faa3ee13b90ec8e6ef50b0c8a2`
- Final xdist summary: `verification/fixtures/phase4/gate_f_20261130/full_xdist_final.txt`, SHA-256 `51cd8f99daa212793ef5f991690b4565b46aa93cf5f92f68be9728ae1d99f736`
- Pre-change focused baseline: `verification/fixtures/phase4/gate_f_20261130/prechange_focused.txt`, SHA-256 `385ba2ded3e58ed6d6957daea4ed3a480412a9ec514394a5151b7eaeafe30201`
- Review: `docs/chatgpt/reviews/pdf-extraction-integrity-gate-f-adversarial-review-20261130.md`
- Remediation: `docs/chatgpt/reviews/pdf-extraction-integrity-gate-f-remediation-20261130.md`

## 6. Outstanding work

1. The owner-approved F4 PyMuPDF provider-materialization exception remains documented and bounded; no untracked F4 defect remains.
2. Preserve the distinction between the implementation commit `341b225392410a6d86a5c723d72c01c9f8978f47` and later documentation-only commits. Do not infer that every individual gate ran on the final documentation commit.
3. Deferred OCR model artifact identity remains downstream OCR scope, not a native PDF completion prerequisite.
