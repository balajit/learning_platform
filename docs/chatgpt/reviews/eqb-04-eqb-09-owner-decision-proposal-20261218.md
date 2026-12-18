# EQB-04 / EQB-09 — Owner Decision Record

**Date:** 2026-12-18  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/dev_canonical_model_impl_p4`  
**Decision-record baseline:** `23ca6463bbf7063f9394728b0605f7e181662c35`  
**Status:** OWNER DECISIONS RECORDED; TWO M0 CASES REMAIN OPEN; NO FIXTURE OR RECOGNIZER CHANGES

## 1. Purpose and change boundary

This document preserves the original decision proposal and records the owner's subsequent decisions. The addendum below is authoritative where it differs from the proposal's provisional language.

This is a documentation-only decision change. It does not modify production code, tests, PDFs, generated suites, expected outcomes, source-oracle artifacts, hashes, or the F-01 adjudication CSV.

The original M0 v1 artifacts remain immutable. A fixture defect is not silently repaired in place, and an unresolved case is not promoted to accepted.

## 2. EQB-04 — Physics notation patterns

### 2.1 Owner decision: APPROVED, narrowly

Approve both exact templates, `F=ma` and `v²=u²+2as`, as optional, source-bounded physics-associated syntax-pattern alternatives, while retaining the generic mathematical relation.

The approval is for recognition of the exact observed notation templates. It is not approval to infer physical meaning or scientific correctness from the surface string.

Rules:

1. Preserve the generic mathematical/algebraic interpretation whenever it is supported.
2. A separate PHY-01 candidate may be emitted only for a complete, source-covered notation region matching the configured template.
3. For `F=ma`, do not split the observed identifier `ma`, infer implicit multiplication, assign meanings to `F`, `m`, or `a`, or assert Newton's second law.
4. For `v²=u²+2as`, require qualified source evidence that both raised 2s attach to their respective bases. Do not split `as` or infer variable roles or kinematic meaning.
5. Missing, contradictory, or unqualified owner/script evidence suppresses the physics-pattern candidate; it does not erase source evidence or suppress a separately valid generic interpretation.
6. Pattern identifiers describe configured surface templates, not semantic laws.

The pattern match alone must not assert physical variable roles, dimensions, units, physical conditions, correctness, or domain truth.

### 2.2 Chemistry is a separate domain representation

Owner clarification: chemistry is not mathematical subject matter. Chemical formulae and reaction notation belong to chemistry and must not be classified as mathematical equations or physics-pattern matches merely because they contain symbols, coefficients, subscripts, superscripts, equality-like relations, or arrows.

Implementation boundary:

- Keep chemical formulae, ionic notation, and reaction representations under a chemistry-specific domain contract.
- Do not route chemistry notation into the mathematical-equation recognizer as if it were an algebraic equation.
- Shared low-level capabilities (source capture, geometry, glyph/script evidence, tokenization primitives, serialization) may be reused where appropriate, but domain identity and semantics must remain chemistry-specific.
- Quantitative balancing of a chemical reaction does not turn the reaction representation into an ordinary mathematical equation.
- Do not infer chemical meaning from typography alone where source evidence is ambiguous.

This decision does not prohibit mathematics from being used by chemistry. It distinguishes the subject/domain representation from the mathematical tools used to reason about it.

## 3. EQB-09 — Seven M0 oracle cases

The owner-reported issue list is retained. The following dispositions distinguish fixture validity from recognizer correctness.

| Case | Owner decision / recorded disposition | Acceptance state |
|---|---|---|
| `mixed_math_table_layout` | Keep as capture/layout smoke coverage. The reported failure has no recorded failing stage, assertion, output, or reproducible command. Do not label it a notation-recognition failure without that evidence. | OPEN — failure not localized or reproduced |
| `fraction_competing_bars` | Owner says the input is wrong. The checked-in v1 case has a single fraction bar and does not instantiate its declared competing-bars adversary. Preserve v1; do not count it as a competing-bars pass or failure. | V1 INVALID FOR DECLARED TEST PURPOSE |
| `footnote_ambiguous` | Owner says the input is clear but the result is ambiguous. The intended interpretation of the raised `1` is not yet recorded precisely enough to replace the expected outcome. Do not silently choose footnote marker or mathematical script. | OPEN — owner interpretation required |
| `chemistry_formula` | Owner says the input is wrong and cites `2H2 + O2 -> 2H2O`. The cited text alone does not identify the visual/source defect. Treat this as a chemistry-fixture issue, not a mathematical-equation recognizer failure; preserve v1. | V1 NOT ACCEPTED; visual correction specification required |
| `matrix_ambiguous` | Owner says the matrix enclosure is wrong and that the observed result matches the defective input. Preserve v1 and do not use it to qualify matrix recognition. | V1 INVALID FOR DECLARED TEST PURPOSE |
| `vector_arrow_ambiguous` | Owner specifies that the vector arrow should be small and positioned just above the letter `v`, rather than rendered as a large arrow. Preserve v1; corrected coverage must distinguish a vector accent from a diagram arrow. | V1 INVALID FOR DECLARED TEST PURPOSE |
| `chemistry_charge_script` | Owner says the input is wrong: the `4` in `SO4` must be a subscript. The intended chemical notation is `Fe³⁺ + SO₄²⁻`. Preserve v1; a corrected chemistry-specific v2 must be rendered and checked. | V1 INVALID FOR DECLARED TEST PURPOSE |

### 3.1 Corrected-fixture policy

1. Preserve all v1 PDFs, source files, expected results, and hashes unchanged.
2. Create corrected examples only under a separately versioned v2 suite/PDF revision with new hashes and a correction manifest linking each v2 case to its v1 predecessor.
3. Record the exact rendered page/crop, source text, source coordinates, generator inputs, correction rationale, reviewer, and owner confirmation.
4. Keep chemistry cases in chemistry-specific coverage. Do not count them as mathematical-equation recognition oracles.
5. A corrected fixture is not proof of a recognizer defect. Only a corrected, owner-approved, independently adjudicated fixture that still fails can establish such a defect.
6. Do not populate human-review or adjudication fields with AI recommendations.

### 3.2 M0 disposition summary

- Five cases are rejected as valid v1 oracles for their declared test purposes: `fraction_competing_bars`, `chemistry_formula`, `matrix_ambiguous`, `vector_arrow_ambiguous`, and `chemistry_charge_script`.
- Two cases remain open: `mixed_math_table_layout` and `footnote_ambiguous`.
- Rejection of a defective v1 oracle is not a successful recognizer result.
- The 15 other cases remain owner-reported working; that report is not equivalent to independent semantic adjudication.

## 4. Corpus and milestone status

These decisions do not close the 44-case adjudication or M2-03.

M2-03 remains OPEN until the corrected cases are versioned and reviewed, all 44 rendered cases receive qualified human adjudication with independent review for ambiguous/disputed cases, source correspondence and canonical owner paths are recorded, held-out coverage is established, and end-to-end qualification is demonstrated through capture, lexical/grammar hypotheses, geometry-seeded parse requests, joint solver, canonical notation artifact, owner composition, and serialization/reload.

Do not claim corpus acceptance, production readiness, precision/recall, or M2-03 closure from these owner decisions alone.

## 5. Change-control sequence

1. Keep this decision record as the owner-approved policy baseline.
2. Reproduce and localize `mixed_math_table_layout`.
3. Record the intended interpretation and expected disposition for `footnote_ambiguous`.
4. Obtain the missing visual/source correction specification for `chemistry_formula`; prepare corrected v2s for the other four fixture defects with rendered evidence.
5. Commit fixture corrections separately from recognizer implementation.
6. Update F-01 adjudication fields only from actual human review evidence.
7. Run the applicable source-oracle, P1/P2, integration, and exact-HEAD qualification before changing milestone status.

---

## 6. Original decision proposal (preserved)

The text below is retained as historical proposal context. Where it conflicts with the owner decisions in Sections 2–5 above, Sections 2–5 take precedence.

**Original proposal date:** 2026-12-18  
**Original baseline HEAD:** `2e3ff6da380b5af1af84a06f1eae3f90fd084a8d`

### Original purpose

Resolve outstanding acceptance questions without changing historical fixtures, silently choosing between conflicting expected outcomes, or treating AI review as human approval.

The proposal separated:
- a policy decision about optional physics-style syntax-pattern alternatives; and
- source/fixture adjudication for the seven owner-reported M0 cases.

The original M0 PDFs, generated suites, `expected_results.json` v1.2, source-oracle artifacts, and F-01 CSV were to remain immutable until a separately reviewed versioned correction was approved.

### Original verified context for EQB-04

- PHY-01 in Part 28 lists `F=ma` and `v²=u²+2as` as candidate physics-style templates, with the same strings in prose, calculus-only relations, unrelated plus-minus notation and absent vector evidence as controls.
- The PHY-01 contract requires generic algebra to remain available and treats a physics-style result as an additional syntax-pattern label, not physical interpretation.
- Part 24 §28.4 and SD-05 §18.5 left the two template expectations pending owner adjudication.
- `test_physics_style_pattern_is_only_a_configured_syntax_alternative` expected `F=ma` to have no physics-style production. Its test tokens are `F`, `=`, and the single identifier `ma`; it does not prove that `ma` is multiplication or that the parser should split it.
- The focused test had no corresponding `v²=u²+2as` case.
- The broad Relation wrapper/family gate was not an acceptable substitute for an explicit pattern catalog because it could promote calculus-only relations.

### Original proposed controls for EQB-04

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

### Original fixture correction principles

- Keep all v1 PDFs, source files, expected results and hashes unchanged.
- Add corrected examples only under a new suite/PDF revision with new hashes and an explicit correction manifest linking each v2 case to its v1 predecessor and owner-approved change.
- A corrected fixture is not evidence of a recognizer defect. Only a corrected, owner-approved, independently adjudicated fixture that still fails can establish a recognizer failure.
- Preserve negative controls for diagram arrows, prose/footnote scripts, and non-notation strokes.
- Record rendered page/crop, exact source text, source coordinates, generator inputs, reviewer, date, alternatives, rationale, limitations and disposition.
