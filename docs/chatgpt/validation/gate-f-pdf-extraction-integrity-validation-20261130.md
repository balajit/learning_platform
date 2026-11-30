# Gate F — PDF Extraction Integrity Validation

**Starting commit:** `d409985e0dcfdfc8ee8ee38d43fc1bd2175d5190`
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Implementation commit:** `341b225392410a6d86a5c723d72c01c9f8978f47`
**Qualification commit:** `341b225392410a6d86a5c723d72c01c9f8978f47`
**Working tree at implementation qualification:** dirty before commit; implementation commit is now recorded

## 1. Disposition

**VERIFIED WITH OWNER-APPROVED F4 EXCEPTION — F1–F7 are verified for the exercised scope. F4’s PyMuPDF provider-materialization limitation is explicitly accepted as a platform limitation. Exact-commit qualification remains pending because Gate F changes are uncommitted.**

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
| Complete serial qualification | VERIFIED for dirty working tree | 1,823 passed, 9 skipped, 14 warnings, 0 failed in 318.95 seconds |
| Complete xdist qualification | VERIFIED for local equivalence | 1,823 passed, 9 skipped, 21 warnings, 0 failed in 176.85 seconds |
| Exact implementation-commit qualification | VERIFIED | Full serial/xdist qualification ran against the implementation tree committed as `341b225392410a6d86a5c723d72c01c9f8978f47` |

## 3. Lifecycle confirmation

Native PDF processing reaches capture, segmentation, detection with no OCR provider, resolution, verification, archive binding, completeness, and attach persistence without waiting for OCR. Gate F does not move OCR earlier or make OCR mandatory.

## 4. Evidence

- Focused raw output: `verification/fixtures/phase4/gate_f_20261130/focused_current.txt`
- Focused SHA-256: `07f9aee387a913a9e86f3f0ed43a88e92a96e5c9c11329211eaf67cdd37eb8e7`
- Full serial summary: `verification/fixtures/phase4/gate_f_20261130/full_serial_current.txt`, SHA-256 `fae417bedfe29cb794a088a7da23ea7761ec895cf4adc432df9aba33fa84e2cf`
- Full xdist summary: `verification/fixtures/phase4/gate_f_20261130/full_xdist_current.txt`, SHA-256 `ae3e423b94343ff739cb19af98c3f16ce115e2faa3ee13b90ec8e6ef50b0c8a2`
- Final xdist summary: `verification/fixtures/phase4/gate_f_20261130/full_xdist_final.txt`, SHA-256 `51cd8f99daa212793ef5f991690b4565b46aa93cf5f92f68be9728ae1d99f736`
- Pre-change focused baseline: `verification/fixtures/phase4/gate_f_20261130/prechange_focused.txt`, SHA-256 `385ba2ded3e58ed6d6957daea4ed3a480412a9ec514394a5151b7eaeafe30201`
- Review: `docs/chatgpt/reviews/pdf-extraction-integrity-gate-f-adversarial-review-20261130.md`
- Remediation: `docs/chatgpt/reviews/pdf-extraction-integrity-gate-f-remediation-20261130.md`

## 5. Outstanding work

1. The owner-approved F4 PyMuPDF provider-materialization exception remains documented and bounded; no untracked F4 defect remains.
2. The implementation qualification is tied to commit `341b225392410a6d86a5c723d72c01c9f8978f47`; documentation-only finalization remains separate.
3. Deferred OCR model artifact identity remains downstream OCR scope, not a native PDF completion prerequisite.
