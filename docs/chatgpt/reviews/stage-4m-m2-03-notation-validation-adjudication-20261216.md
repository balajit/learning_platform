# Stage 4_M M2-03 — Notation Validation Adjudication Record

**Decision date:** 2026-12-16  
**Reviewed branch:** `feat/dev_canonical_model_impl_p4`  
**Reviewed HEAD:** `4d56be5354794c76cf7801206e6c2a361519063a`  
**Governing plan:** [Part 28 — Stage 4_M.2 bounded notation recognition](../designs/canonical-document-assessment/28-pipeline-v1-p4-stage-4m-2-bounded-notation-recognition-plan.md)  
**Related review packet:** [F-01 semantic notation adjudication packet](../reviews/f01-semantic-notation-adjudication-review-packet.md)  
**Owner findings:** [M0 22-case human adjudication](../reviews/f01-m0-human-adjudication.md)  
**Companion ledger:** [F-01 semantic notation adjudication records](../reviews/f01-semantic-notation-adjudication-records.csv)

## 1. Decision

**M2-03 remains open. The current artifacts are not accepted as an independently adjudicated semantic notation oracle.**

Accept the current work for the narrower purposes it actually supports:

- a source-derived inventory of the 44 generated notation cases;
- source-generation provenance and lexical/construct candidates;
- tested source-atom accounting and token identity;
- improved, explicitly qualified correspondence between generated source elements and P1/P2 observations; and
- a record of project-owner findings for the original 22-case M0 suite.

Do not claim that the 44 cases have approved semantic parses, that the recognizer has achieved a measured accuracy, or that the four canonical owner contexts have been qualified.

This is an evidence and acceptance decision, not a request to redesign Stage 4_M or to start M2 implementation. Part 28's full notation-family remit and M2/M3/M4/M5/M6 boundaries remain authoritative.

## 2. Reviewed baseline and evidence

The branch is 31 commits ahead of the earlier review baseline `0949d95cd76444d2fcfae047f696434ecf4ff326`. The current HEAD is `4d56be5354794c76cf7801206e6c2a361519063a`.

Current source artifacts inspected:

| Artifact | Current branch SHA |
|---|---|
| `scripts/build_notation_source_oracle.py` | `5dcbb83ecd16d0d9520ecaeb36b2af0adf00422a` |
| `tests/fixtures/notation_pdf_generator/controlled_suite.json` | `539474234c3ea425b6e95a3500901b376feef60a` |
| `tests/fixtures/notation_pdf_generator/expected_results.json` | `f5519be082b7d0db3049b683dfdd82570cb8c8ea` |
| `tests/fixtures/notation_recognition_oracle/generated_equation_suite.json` | `02b491d0b15dbbb900e59694c68675e785e17b2d` |
| `tests/fixtures/notation_recognition_oracle/independent_review.json` | `7a47a0a5d35457a19808b655532438bcb88423da` |
| `docs/chatgpt/reviews/stage-4m-source-addressed-notation-oracle-independent-review.md` | `36c25035f325c525ad7e131a45d15fb487ddab7a` |

The corpus contains 44 cases:

- 22 adversarial/control cases from the M0 generated-PDF suite;
- 16 additional generated equation cases; and
- 6 imported-LaTeX cases.

The current source-oracle implementation deliberately emits no semantic parse. Its semantic root has `parse_status: not_produced` and an empty `children` list. Construct candidates, delimiter candidates and lexical roles are source-derived evidence, not accepted grammar productions or semantic truth. Each case remains marked `pending_independent_review`.

The F-01 companion CSV still has blank adjudication fields. The owner findings document records a separate owner assessment of the original 22 cases; it does not populate the 44-case semantic adjudication ledger.

## 3. Current-state assessment

### 3.1 Source accounting and P1/P2 correspondence

The latest implementation materially improves the earlier source-oracle baseline.

- Text tokenization preserves whitespace, and the unit test checks that concatenated token surfaces reproduce the complete source string.
- Glyphs are represented as source segments; multiple lexical tokens can map to one declared glyph while retaining their own half-open source ranges.
- Text binding requires one exact P2 text-span match. Where ordered P2 character observations are complete, token ranges bind to their exact character observations and nested paths. If that evidence is incomplete, the binding remains at span granularity or partial.
- Glyph binding uses character value and generator origin position. A non-unique match remains ambiguous.
- Line and rectangle binding requires the provider primitive kind, exact geometry within the declared tolerance, and the declared coordinate frame.
- Unsupported source-element kinds remain explicitly unsupported; they are not silently treated as matched.

The corresponding unit tests now include lossless whitespace/glyph accounting, multiple tokens per positioned glyph, rejection of substring/duplicate text-span matches, and exact drawing-component geometry.

**Adjudication:** these changes address important source-accounting and correspondence weaknesses in the earlier review. They qualify the implementation contract and its unit behavior. They do not prove that a generated element has the intended mathematical meaning, nor do they prove that a token has been assigned the correct grammar role.

The previous independent-review report and JSON are stale relative to this HEAD. In particular, the old 65/80 binding count and its 15 discrepancies must not be quoted as current-HEAD measurements. The revised binding logic needs to be rerun against the corpus and its resulting ledger reviewed at the current commit.

### 3.2 Render and capture evidence

The checked-in independent-review JSON records:

- all 22 adversarial PDFs as rendered and inspected, with P1/P2 correspondence assessed at the granularity recorded there;
- all 16 synthetic equation PDFs as rendered and inspected, but without P1/P2 capture in that review; and
- all 6 imported-LaTeX cases as source-only because the expected `equation_corpus.pdf` was unavailable to that review.

Those are historical review records, not a fresh visual adjudication at HEAD `4d56be5`.

The current branch adds `docs/chatgpt/testdata/latex.pdf` and a test that captures its two pages through P1/P2 and checks character-level source locators. This is useful independent capture coverage. It is **not** the six-case `equation_corpus.pdf`, and it does not by itself unblock visual adjudication or P1/P2 correspondence for those six imported-LaTeX cases.

The latest GitHub Actions run for HEAD `4d56be5` completed successfully, but its only job was **Pytest (unit suite)**. The integration tests in `tests/integration/test_notation_pdf_generator_e2e.py` were not run in that workflow run. A passing unit suite must not be represented as a passing end-to-end corpus qualification.

### 3.3 Owner-context evidence

The current oracle and tests explicitly retain `canonical_owner_path: null` and `not_qualified_without_canonical_owner_path` for all 44 cases.

The labels `standalone`, `paragraph`, `list_item`, `table_cell` and `mixed` are expected-context or generation metadata. They are not proof of the actual canonical owner path or of owner-boundary isolation.

Therefore, no family × owner-context qualification can be claimed from the current corpus. This is particularly important for the 16 generated equation cases, which are labelled standalone, and for the paragraph/list/table examples whose owner paths remain absent.

## 4. Project-owner adjudication of the original 22 cases

The project-owner findings in the F-01 record are authoritative for this review. They supersede conflicting AI-generated recommendations in the earlier packet. They are recorded below without silently changing the fixture or expected result.

### 4.1 Cases with reported issues

| Case | Owner finding | Adjudication for this record |
|---|---|---|
| `mixed_math_table_layout` | Reported as having failed ("crapped out"); exact failure details were not supplied. | **Unresolved failure.** Capture the failing output and identify the failed assertion/stage before assigning a root cause. |
| `fraction_competing_bars` | The input itself is wrong, not the math. | **Fixture defect reported.** The current expected-results v1.2 labels this case as recognized `35/4`; do not use that expectation as approved truth until the owner specifies the corrected fixture. |
| `footnote_ambiguous` | The input is clear but the result is ambiguous. | **Recognition/result issue reported.** The current expected-results v1.2 says `non_notation`, while the earlier review packet described the case as ambiguous. The intended correct disposition needs explicit reconciliation; do not choose one silently. |
| `chemistry_formula` | The input is wrong. The owner cited `2H2 + O2 -> 2H2O`. | **Fixture defect reported; correction unspecified.** The cited expression is also the expression represented by the current expected-results entry. Preserve the owner finding and request the precise intended source change; do not infer it. |
| `matrix_ambiguous` | The matrix bars are wrong in the input; visual evidence matches the input. | **Fixture defect reported.** The current ambiguous result cannot qualify matrix recognition. Correct the enclosure in a separately reviewed fixture revision. |
| `vector_arrow_ambiguous` | The input does not look like a vector. The arrow should be small and positioned just above `v`, rather than rendered as a large arrow. | **Fixture defect reported.** Correct the vector-accent geometry and retain the diagram-annotation negative control. |
| `chemistry_charge_script` | The input is wrong: in `SO4`, the `4` shall be a subscript. | **Fixture defect reported.** Correct and visually verify the intended subscript placement before using the case as a chemical-script positive. |

Do not count a fixture-construction defect as a recognizer defect unless a corrected fixture still reproduces the failure. The original PDFs and expected-results file remain unchanged until a separate fixture-correction change is reviewed.

### 4.2 Cases the owner reports working

The owner reports the following 15 cases working:

- `fraction_positive`
- `underline_negative_control`
- `script_positive`
- `inline_paragraph_equation`
- `list_item_worked_step`
- `table_cell_equation`
- `operator_precedence`
- `radical_positive`
- `quantity_unit`
- `centered_text_control`
- `display_equation`
- `minus_sign_negative_control`
- `nested_delimiters`
- `limit_expression`
- `checkmark_negative_control`

This is recorded as **owner-reported working**, not as independent domain adjudication of the expected parse, P1/P2 token correspondence, canonical owner path, or recognizer accuracy. The F-01 CSV still needs case-level evidence, rationale, reviewer/date and disposition entries before these cases can serve as approved semantic oracle rows.

## 5. Adjudication of the 44-case oracle

| Corpus subset | Cases | Current evidence status | Semantic disposition |
|---|---:|---|---|
| Original M0 adversarial suite | 22 | Generated/rendered and previously reviewed; source correspondence has since been revised in code and requires current-HEAD replay. Owner has reported 7 issues and 15 working. | Not approved as a semantic oracle. |
| Additional generated equations | 16 | Previously rendered for review; P1/P2 capture was not run in that review. | Pending independent adjudication. |
| Imported-LaTeX equations | 6 | Source inspected; rendered PDF and P1/P2 correspondence were unavailable in the recorded review. The separate two-page `latex.pdf` test is not a substitute. | Pending rendered evidence and independent adjudication. |

The source oracle's explicit `not_produced` semantic parse is the correct conservative behavior at this stage. It prevents a source-derived candidate inventory from being mistaken for a recognizer-generated answer or a ground-truth tree.

The following are still absent for the 44-case semantic oracle:

1. independently reviewed production trees and parse alternatives;
2. explicit accepted/rejected/ambiguous/incomplete outcomes with reasons and unresolved source atoms;
3. current-HEAD P1/P2 bindings and a case-level correspondence ledger;
4. actual canonical owner paths and owner-boundary evidence;
5. a family × production × owner-context × evidence-profile coverage matrix;
6. matched positive, negative, ambiguous and malformed/incomplete controls for each admitted production; and
7. a held-out partition that is not used for rule tuning.

No precision/recall or accuracy threshold should be invented before the independently adjudicated corpus is representative, as Part 28 §14.13 requires.

## 6. M2-03 gate disposition

| Work item | Disposition | Basis |
|---|---|---|
| Source-derived 44-case inventory | **Accepted with limitations** | Deterministic generation-source inventory and explicit pending semantic state. |
| Source-atom accounting | **Improved; unit-tested** | Whitespace and glyph-segment accounting now have explicit regression tests. |
| P1/P2 source correspondence | **Improved; corpus requalification required** | Exact text/character, positioned glyph and typed geometry matching are implemented; current-HEAD end-to-end results are not established by the latest unit-only CI run. |
| Original 22-case owner findings | **Recorded, not fully reconciled** | Seven issues and fifteen working cases are documented; several fixture corrections and expected-result reconciliations remain unspecified. |
| 16 generated equation cases | **Pending** | Render review exists in the historical record; P1/P2 capture and semantic adjudication remain outstanding. |
| 6 imported-LaTeX cases | **Blocked/pending** | The required six-case rendered source evidence and P1/P2 correspondence have not been demonstrated. |
| Canonical owner qualification | **Not qualified** | All 44 canonical owner paths remain null. |
| Independent semantic notation oracle | **Rejected as complete** | All 44 cases remain pending independent review; no approved parse truth or held-out family/context matrix exists. |

**M2-03 disposition: in progress. Do not close M2-03.**

This decision does not reopen M2-01 or M2-02. Their implementation inventory and complete family/evidence/oracle blueprint remain complete as stated in Part 28. It also does not authorize selecting the production parser or beginning M2 implementation before the M2-03 gate is approved.

## 7. Required next actions

1. **Refresh the review at the current HEAD.** Rebuild the source oracle and P1/P2 correspondence ledgers from `4d56be5354794c76cf7801206e6c2a361519063a`. Update the review JSON and report so no old commit identifiers or binding metrics are presented as current.
2. **Run the actual integration qualification.** Execute the adversarial and equation-corpus integration tests, including the six imported-LaTeX pages. Record the exact commands, runtime, profile, source hashes, outcomes and any skipped jobs. The latest unit-only CI result is insufficient.
3. **Resolve the seven owner findings.** Obtain the missing detail for `mixed_math_table_layout`, `footnote_ambiguous` and `chemistry_formula`. Correct the five reported fixture defects in a separate, versioned fixture change; preserve original PDFs and expected results for comparison.
4. **Regenerate and re-adjudicate corrected cases.** Bind every corrected case to its new PDF hash and source/capture profile. Do not reuse old evidence against changed fixture bytes.
5. **Complete the F-01 semantic ledger.** For each case, record the proposed reading, competing readings, evidence, limitations, confidence, reviewer, date, schema version and explicit review status. Keep AI recommendations distinct from project-owner/domain approval.
6. **Establish owner paths.** Resolve the actual canonical owner path/type for every claimed owner context. A generation label is not an owner-path assertion.
7. **Complete the matched coverage and held-out matrix.** Map each admitted production to positive, negative, ambiguous and malformed/incomplete examples across the applicable owner contexts and evidence profiles. Keep held-out cases out of rule tuning.
8. **Only then set acceptance thresholds.** Report the Part 28 §14.13 measures by family, production, owner context, evidence profile and expected disposition. Unsupported-evidence promotion, source loss, duplicate terminal accounting and cross-owner/page violations must remain zero.

## 8. Reopen and change-control rules

- A fixture correction is a source-data change, not a recognizer behavior fix. Version it separately and preserve the prior source hash and expected result.
- A recognizer defect is established only when a corrected, independently adjudicated fixture still fails against its accepted expectation.
- A new supported family or production requires an explicit grammar/evidence contract, matched oracle cases, owner-context coverage and an acceptance decision.
- Ambiguous or insufficient source evidence remains an explicit unresolved outcome. Do not repair it by guessing.
- Recognition, structural reconstruction, canonical owner composition and rendering remain separate claims. Success in one does not upgrade another.

---

**Final decision:** the branch has materially improved source accounting and P1/P2 correspondence, and the project owner has supplied useful findings on the original 22 cases. The validation oracle is still not semantically adjudicated, the owner paths and held-out matrix are absent, and current-HEAD integration evidence is incomplete. M2-03 remains open.

## 8. Status reconciliation — 2026-12-18

This record's 2026-12-16 reviewed HEAD and its earlier seven-case wording are historical. The authoritative case-by-case owner decisions are now recorded in [EQB-04 / EQB-09 Owner Decision Record](eqb-04-eqb-09-owner-decision-proposal-20261218.md). That record supersedes the provisional descriptions in this document:
- Five v1 cases are invalid/not accepted for their declared purposes: `fraction_competing_bars`, `chemistry_formula`, `matrix_ambiguous`, `vector_arrow_ambiguous`, and `chemistry_charge_script`.
- `mixed_math_table_layout` remains open pending reproducible failure localization.
- `footnote_ambiguous` remains open pending an explicit expected interpretation.
- The owner record authorizes no fixture or recognizer changes; corrected fixtures require separately versioned v2 assets and new hashes.

The F-01 44-row CSV remains blank. The six-page `equation_corpus.pdf` is still absent from the branch tree; the committed `equation_corpus.tex` defines the six cases, while the separate two-page `latex.pdf` is not a substitute. Current-head P1/P2 replay, canonical owner paths, complete human adjudication, matched controls and held-out coverage remain outstanding.

Focused parser CI run [#1811](https://github.com/balajit/learning_platform/actions/runs/50233339871) completed successfully with 121 passed across seven parser/grammar/chemistry/composition modules. It did not run source-oracle or PDF-corpus integration tests and does not change this M2-03 disposition.

**M2-03 remains OPEN.** This addendum changes status reporting only; it does not approve semantic parses, populate human adjudication fields, or grant corpus acceptance.
## 9. Current-head P1/P2 evidence — run #1822 (2026-12-18)

Run [#1822](https://github.com/balajit/learning_platform/actions/runs/50236411196) successfully built the six-page `equation_corpus.pdf` from the committed TeX source, generated 22 M0 and 22 equation-suite PDFs, and uploaded the current-head source artifacts. The imported-LaTeX P1/P2 locator test passed at page scope; the six source pages retain exact TeX ranges and source SHA-256 `4e4f0825d1b931f02afc13a7aa161995ff886ba2e61aed4d418335fd8a4086da`. It does not infer character-level TeX-to-PDF correspondence.

The M0 P1/P2 integration test failed at the evidence-ledger uniqueness assertion: 79 rows, 75 unique observation IDs. The failure occurred before expected-source-evidence and archive/index identity comparison. The source oracle artifact was still written. Its case-level binding summary is 15 supported, 6 partial and 1 unresolved across 22 cases. The next run exports the raw per-selector evidence ledger for duplicate analysis.

The 22-case equation source locator inventory is 12 supported and 10 partial. All 44 semantic adjudication records remain pending independent review, and canonical owner paths are unavailable from the P1 baseline mapper.

Case-level P1/P2 gaps now visible in the current artifact:
- `mixed_math_table_layout`: rect absent; circle, polyline and image unsupported; overflow and off-page text have no complete P2 text-span match.
- `chemistry_formula`: `inline_text` unsupported.
- `vector_arrow_ambiguous`: polyline unsupported.
- `chemistry_charge_script`: iron-charge glyph absent; sulfate-charge glyph ambiguous.
- `fraction_competing_bars`, `footnote_ambiguous` and `matrix_ambiguous` have source bindings, but their owner-declared fixture/semantic dispositions remain unchanged.

This is a current-head source-binding diagnostic only. It does not grant semantic acceptance, owner-path qualification or M2-03 closure.

## 10. Run #1823 ledger diagnosis and held-out partition candidate — 2026-12-18

The raw 79-row M0 evidence ledger from run [#1823](https://github.com/balajit/learning_platform/actions/runs/50237868919) shows 75 unique observation IDs. All four repeated references occur in `chemistry_formula`: distinct text selectors match the same three P2 text spans. The P2 identity keys and evidence locations are the same because the underlying observation is the same; the selector claims are distinct. This is not a duplicate source identity. The 17 cases outside the five owner-invalidated v1 fixtures match the expected source evidence and archive/index identity baselines exactly (52 evidence rows / 52 unique observations).

The strict integration qualification is therefore being scoped to those 17 cases. The five owner-invalidated v1 cases remain present in the source oracle and evidence ledger for diagnostics, but their v1 expected-source identity counts are not accepted as qualification gold. Corrected v2 fixtures must establish new source correspondence before those cases can re-enter the strict gate. The next CI run exports `qualification_summary.json` alongside the raw evidence ledger.

A provisional source-group partition is recorded in [the held-out matrix note](m2-03-held-out-matrix-candidate-20261218.md) and [CSV](m2-03-held-out-matrix-candidate-20261218.csv). It holds all six pages from the imported TeX source document together. This is not yet the final family×production×owner-context matrix; all 44 semantic adjudications and canonical owner paths remain open.

## 11. Run #1824 qualification result and v2 candidates — 2026-12-18

Run [#1824](https://github.com/balajit/learning_platform/actions/runs/50239433929) passed both CI jobs: parser-focused 121 passed; M2-03 source-corpus 12 passed. The six-page TeX PDF was generated and uploaded. The current-head M0 strict source-evidence baseline matches exactly for 17 cases (52 evidence rows / 52 unique observations). The five owner-invalidated v1 cases remain in the diagnostic ledger but are excluded from strict qualification until corrected v2 evidence exists. The machine-readable [qualification summary](https://github.com/balajit/learning_platform/actions/runs/50239433929/artifacts/17201895673) records 79 evidence rows, 75 unique observation IDs and the five exclusions.

A separate visual-only [v2 candidate suite](../testdata/m2-03-v2-candidate/controlled_suite_v2_candidate.json) now proposes corrections for competing fraction bars, vector-arrow line primitives and individually addressable chemistry charge glyphs. It does not change v1, expected semantic outcomes or production behavior. chemistry_formula and matrix_ambiguous remain blocked on exact visual specifications; footnote_ambiguous remains open for intended interpretation; mixed_math_table_layout remains capture/layout smoke with known P1/P2 gaps.

## 12. V2 candidate PDF generation — run #1825 (2026-12-18)

Run [#1825](https://github.com/balajit/learning_platform/actions/runs/50240340562) passed both CI jobs (parser-focused 121 passed; M2-03 source-corpus 12 passed) and generated the three candidate PDFs from controlled_suite_v2_candidate.json. The PDFs are included in [artifact 17202051370](https://github.com/balajit/learning_platform/actions/runs/50240340562/artifacts/17202051370). Visual inspection confirms: fraction_competing_bars now has two distinct bars; vector_arrow_ambiguous uses a shorter three-segment arrow above v; chemistry_charge_script retains the intended Fe3+ + SO4^2- appearance while representing 3+, 2 and - as individual glyphs, with 4 subscript. This is still a visual/source-addressing proposal only; no v2 P1/P2 source binding, expected semantic outcomes or independent adjudication have been performed.


## 13. Owner visual review closure — 2026-12-18

The owner has supplied a consolidated visual review of the 44-item review PDF and the additional generated `algebra_powers_and_precedence` example. The full observations and case-level boundaries are recorded in [M2-03 Owner Visual Review Decision and Closure](m2-03-owner-visual-review-decision-20261218.md).

**Decision: the owner visual-review activity is CLOSED. Do not ask the owner to inspect these same visuals again.** The record includes the two-page `mixed_math_table_layout` observations, the controlled notation observations, and the generated algebra observation that the raised mark sits above `+` rather than attaching to `u`.

The owner confirms, among other visual facts, the raised placement of the footnote-like `1`; the chemistry formula subscripts; matrix brackets covering both rows despite poor appearance; and the sulfate `4` subscript plus raised `3+` and `2−` charges. The owner describes the reviewed `fraction_competing_bars` item as having one bar; the separately documented v2 candidate was designed with two bars. Engineering must reconcile the exact PDF/page/source hash and not silently treat these as the same artifact.

This closure is specifically visual. It does not assert semantic attachment for the raised `1`, parser correctness, glyph/source binding, P1/P2 completeness, canonical owner paths, or semantic gold. Those are engineering qualification tasks. In particular, the `algebra_powers_and_precedence` source and PDF must be inspected to determine why the raised mark appears above the plus sign; do not normalize it to `u²` by assumption.

**Next work is engineering-only unless a genuinely new, irreducible domain decision emerges:** reconcile source specifications and generated PDFs, page/case accounting, extraction, geometry, provenance, canonical output and serialization. Any discrepancy should be localized to its responsible stage using the recorded owner observations; it must not trigger a repeat visual-review request.

M2-03 remains OPEN. This visual-review closure does not grant semantic acceptance or milestone closure.
