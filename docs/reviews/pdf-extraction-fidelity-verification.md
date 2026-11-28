# PDF Extraction Fidelity Verification

## Phase 6 Result

**Final verdict: `NOT READY`.** Focused integrity and qualification contracts pass, but the full regression suite remains red, the supplied 18-page source comparison has semantic discrepancies, visual comparison has no independent rendered canonical artifact, and static analysis retains repository debt plus actionable typing findings in changed math code.

## Source Evidence

- User-supplied source: `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`
- Source page count: 18
- Source SHA-256: `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102`
- Existing historical scorecards were preserved and not overwritten.
- The source was not copied into per-page `ap_p####.pdf` fixtures because no page-to-fixture equivalence claim was established.

## Qualification Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| Focused Phase 6 qualification | Pass | `94 passed` before the added determinism regression; resource limits, completeness, math, topology, verification, and relative-placement tests. |
| Determinism regression | Pass after fix | Unscoped furniture cache state in `dual_emit` caused repeated-run drift; the runner now clears/scopes cache by document path. |
| Resource and failure-injection probes | Pass | `11 passed` targeted resource, completeness, OCR failure, and math fallback tests. |
| Full configured suite | Fail | `40 failed, 1607 passed, 15 skipped, 12 deselected, 14 warnings`, approximately 185 seconds. |
| 18-page semantic source comparison | Fail | All 18 pages produced canonical output; `17` typed discrepancies remain. |
| 18-page visual comparison | Blocked | No independent rendered canonical artifact was supplied. |
| Compilation | Pass | Changed pipeline, verification, and test files compile. |
| `git diff --check` | Pass | No whitespace errors. |
| Ruff | Blocked/fail | Existing large-module debt remains; touched files also have line-length/import findings. |
| Mypy | Fail/needs follow-up | Existing untyped math architecture plus actionable findings in changed math/verification code. |

## Full Regression Classification

The 40 failures remain concentrated in the established table, figure, page-layout, merged-math, render-pin, synthetic-table, and verification clusters. The aggregate suite does not establish new causality; focused investigations remain authoritative.

## 18-Page Comparison

The production page runner completed all 18 source pages. The document comparison reported:

- Page coverage: pass
- Table dimension: pass under the current native-region comparison
- Content dimension: fail on 16 pages
- Math dimension: fail on one native-math classification gap
- Semantic dimension: fail
- Visual dimension: blocked

The findings are retained as `extraction_or_reconstruction` or `comparison` findings. Several pages contain sparse text layers, vector artwork, or image-heavy content, so these results do not by themselves distinguish text extraction loss from unsupported visual reconstruction.

## Performance Observation

- Representative production run over five selected source pages: approximately `8.977s`, 77 canonical nodes.
- Full suite duration: approximately `185.30s`.
- These are observational measurements, not controlled benchmarks; memory and parser invocation counts remain unmeasured.

## Remaining Blockers

- Full suite remains red with 40 classified failures.
- The 18-page semantic comparison remains red with 17 discrepancies.
- Visual fidelity remains blocked without independent rendered canonical output.
- Mypy findings in changed math/verification code require cleanup before a clean static gate.
- Ruff has substantial pre-existing large-module debt and new findings in touched files.
- Broad performance/memory qualification remains incomplete.
