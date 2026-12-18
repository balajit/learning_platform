# EQB-04 / EQB-09 — Owner Decision Proposal

**Date:** 2026-12-18  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/dev_canonical_model_impl_p4`  
**Baseline HEAD:** `2e3ff6da380b5af1af84a06f1eae3f90fd084a8d`  
**Status:** DECISION PROPOSAL ONLY — NOT OWNER-APPROVED; NO FIXTURE OR RECOGNIZER CHANGES

## 1. Purpose

Resolve the outstanding acceptance questions without changing historical fixtures, silently choosing between conflicting expected outcomes, or treating AI review as human approval.

This proposal separates:
- a policy decision about optional physics-style syntax-pattern alternatives; and
- source/fixture adjudication for the seven owner-reported M0 cases.

The original M0 PDFs, generated suites, `expected_results.json` v1.2, source-oracle artifacts, and F-01 CSV remain immutable until a separately reviewed versioned correction is approved.

## 2. EQB-04 — F=ma and v²=u²+2as

### 2.1 Verified current state

- PHY-01 in Part 28 lists `F=ma` and `v²=u²+2as` as candidate physics-style templates, with the same strings in prose, calculus-only relations, unrelated plus-minus notation and absent vector evidence as controls.
- The PHY-01 contract requires generic algebra to remain available and treats a physics-style result as an additional syntax-pattern label, not physical interpretation.
- Part 24 §28.4 and SD-05 §18.5 leave the two template expectations pending owner adjudication.
- `test_physics_style_pattern_is_only_a_configured_syntax_alternative` currently expects `F=ma` to have no physics-style production. Its test tokens are `F`, `=`, and the single identifier `ma`; it does not prove that `ma` is multiplication or that the parser should split it.
- The focused test has no corresponding `v²=u²+2as` case.
- The current broad Relation wrapper/family gate is not an acceptable substitute for an explicit pattern catalog; it can promote calculus-only relations.

### 2.2 Recommended owner decision

**Approve both exact templates as optional, source-bounded syntax-pattern alternatives, while always retaining the generic algebra relation.**

This is the narrowest reading that gives effect to PHY-01's listed templates without inferring physical meaning:

1. **F=ma:** match only the complete, source-covered relation whose token surface is exactly the configured `F = ma` template. Do not split the `ma` identifier, assert implicit multiplication, assign meanings to F/m/a, or claim Newton's second law.
2. **v²=u²+2as:** match only the complete, source-covered template with both raised 2s attached to their bases by qualified SD-06/M3 evidence. Preserve `as` as its observed identifier/surface token unless a separate source-supported multiplication token exists. Do not infer variable roles or kinematic meaning.
3. Emit a separate, explicitly identified PHY-01 pattern candidate. Keep the generic relation/algebra alternative in every successful match.
4. Require the candidate region to be source-bounded as notation by its owner/run or display-notation evidence. The same characters occurring only as ordinary prose must not acquire a physics-style label.
5. Missing, contradictory or unqualified script/owner evidence prevents the relevant pattern candidate; it does not suppress generic algebra or erase source atoms.

The pattern IDs should identify configured surface templates, not semantic laws. A pattern match must not set physical variable roles, dimensions, units, correctness, or domain truth.

### 2.3 Required matched controls

| Input/control | Required result |
|---|---|
| Display or explicitly bounded notation run `F=ma` | Generic algebra + optional PHY-01 F=ma template candidate |
| Same expression mentioned as ordinary prose, not a notation run | No physics-style candidate |
| `x=yz` or another unrelated identifier relation | Generic algebra only |
| Display or explicitly bounded notation run `v²=u²+2as`, with both script attachments qualified | Generic algebra + optional PHY-01 v² template candidate |
| Same v² surface with missing/ambiguous script attachment | Generic/partial alternatives; no PHY-01 template candidate |
| Calculus-only relation | Generic/calculus alternatives; no physics-style candidate merely because calculus is present |
| Unrelated plus-minus glyph or prose occurrence | No uncertainty-based physics pattern |
| Any template with incomplete source coverage or owner-boundary crossing | No physics-style candidate |

### 2.4 Consequence if not approved

If the owner does not approve these exact templates, retain the current conservative disposition: generic algebra only for both; do not add a physics-style expectation. Either decision must be reflected consistently in PHY-01, Part 24, SD-05 and the focused tests.

## 3. EQB-09 — Seven owner-reported M0 cases

### 3.1 Proposed dispositions

| Case | Verified mismatch or owner finding | Proposed disposition now | Evidence/action required before semantic acceptance |
|---|---|---|---|
| `mixed_math_table_layout` | Owner reports failure, but no failed stage, assertion, output or reproducible command is recorded. The suite classifies it as capture/observation-only. | Keep it capture-smoke-only; record the failure as unresolved, not as a notation parse failure. | Reproduce on the frozen v1 PDF and record command, commit, stage, assertion, expected/actual output and relevant source addresses. |
| `fraction_competing_bars` | The checked-in v1 case contains a single bar and is represented as `35/4`; it is not the competing-bars adversary described by the review packet. | Mark v1 as invalid for the declared competing-bars test purpose. Do not count it as a positive or ambiguous competing-bars oracle. Preserve v1 unchanged. | Owner must specify the intended two-or-more-bar geometry and which operands each bar could plausibly bind. Then create a separately versioned v2 PDF/suite. |
| `footnote_ambiguous` | `expected_results.json` says `non_notation`; the review packet describes the case as ambiguous; owner says the input is clear but the result is ambiguous. | Keep the expected disposition unresolved. Do not silently select either value. | Owner must state the intended reading of the raised `1` (footnote marker, mathematical script, or genuinely ambiguous) and confirm the corresponding rendered page/crop. |
| `chemistry_formula` | Owner says the input is wrong but cites the same textual reaction currently in the fixture: `2H2 + O2 -> 2H2O`. | Treat v1 as a reported fixture defect, not a recognizer failure or accepted positive oracle. Do not alter the cited expression. | Owner must identify the exact visual/source defect (coefficient, atom-count script, glyph, spacing, arrow, or other geometry) and supply the intended rendered correction. |
| `matrix_ambiguous` | Owner says the matrix enclosure is wrong and that the observed result matches the defective input. | Treat v1 as a fixture defect; do not use its ambiguous result to qualify matrix recognition. Preserve the original. | Confirm the intended enclosure type and exact geometry (matrix brackets versus determinant bars), row/column grouping and rendered page. Create v2 only after that confirmation. |
| `vector_arrow_ambiguous` | Owner specifies a small arrow immediately above `v`; current arrow is too large/misplaced and resembles a diagram arrow. | Treat v1 as a fixture defect. Prepare a v2 vector-accent positive and retain a separate diagram-annotation negative control. | Render and inspect the corrected glyph-relative arrow; owner confirms it reads as an accent rather than a diagram arrow. |
| `chemistry_charge_script` | Owner explicitly requires the `4` in `SO4` to be subscripted. The current expected surface is `Fe3+ + SO4^2-`. | Treat v1 as a fixture defect. Prepare a v2 source with `SO₄` and preserve the charge scripts: `Fe³⁺ + SO₄²⁻`. | Verify the rendered baseline/attachment: 4 is lowered relative to SO; Fe's 3+ and sulfate's 2− remain raised and attached to their respective species. Owner confirms the page image. |

### 3.2 Rules for the corrected suite

- Keep all v1 PDFs, source files, expected results and hashes unchanged.
- Add corrected examples only under a new suite/PDF revision with new hashes and an explicit correction manifest linking each v2 case to its v1 predecessor and owner-approved change.
- A corrected fixture is not evidence of a recognizer defect. Only a corrected, owner-approved, independently adjudicated fixture that still fails can establish a recognizer failure.
- Keep the original case ID stable only if the semantic intent is unchanged; otherwise create a new case ID and mark the v1 case superseded for that test purpose.
- Record the rendered page/crop, exact source text, source coordinates, generator inputs, reviewer, date, alternatives, rationale, limitations and disposition.
- Preserve the diagram-arrow negative control for vector accents, prose/footnote controls for scripts, and non-notation/underline/table-rule controls for geometric strokes.
- Do not populate human-review fields with AI recommendations.

### 3.3 F-01 ledger and corpus acceptance

The seven owner findings are not the full 44-case adjudication. The current F-01 CSV has blank adjudication fields. The 15 cases reported working by the owner remain owner-reported working, not independently approved semantic parses. The additional 16 generated cases and six imported-LaTeX cases also remain pending.

M2-03 remains open until:
1. the seven cases have explicit dispositions and corrected v2 fixtures where required;
2. qualified human reviewers adjudicate all 44 rendered cases from page/crop plus source evidence, with a second reviewer for ambiguous/disputed cases;
3. current-HEAD P1/P2 correspondence and exact canonical owner paths are recorded;
4. matched positive, negative, ambiguous and malformed/incomplete controls cover the admitted productions and applicable owner contexts;
5. held-out cases are separated by source document/template; and
6. end-to-end qualification runs through capture, lexical/grammar hypotheses, geometry-seeded parse requests, joint solver, canonical notation artifact, owner composition and serialization/reload.

Do not set precision/recall or production-acceptance thresholds until the adjudicated corpus is representative.

## 4. Change-control and next sequence

1. Obtain owner approval or rejection of the two PHY-01 template alternatives.
2. Capture the exact `mixed_math_table_layout` failure and resolve the `footnote_ambiguous` expected disposition.
3. Obtain the missing visual specifications for `fraction_competing_bars`, `chemistry_formula` and `matrix_ambiguous`.
4. Prepare v2 drafts for `vector_arrow_ambiguous` and `chemistry_charge_script`, render them, and obtain owner confirmation.
5. Commit fixture corrections separately from recognizer implementation and update the F-01 ledger only with actual reviewer evidence.
6. Re-run source-oracle/P1/P2 and integration qualification against the corrected suite; do not claim M2-03 closure from unit tests alone.

**No implementation or acceptance status is changed by this proposal.** It is an owner-decision aid. The current v1 fixtures, expected results, source hashes and blank F-01 ledger remain untouched.
