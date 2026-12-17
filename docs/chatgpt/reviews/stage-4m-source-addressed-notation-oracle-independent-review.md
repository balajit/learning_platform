# Stage 4_M Source-Addressed Notation Oracle — Independent Review

- **Review date:** 2026-12-16
- **Reviewed branch:** `feat/dev_canonical_model_impl_p4`
- **Reviewed commit:** `7915c016828e269addef7342c3e0a5594e15d1b3`
- **Reviewer:** GPT-6 Luna (AI review; no human or domain-expert approval obtained)
- **Machine-readable case record:** [`tests/fixtures/notation_recognition_oracle/independent_review.json`](../../../tests/fixtures/notation_recognition_oracle/independent_review.json)

## Verdict

**NOT FIT AS M2-03 SEMANTIC GROUND TRUTH.** The artifact is useful as a deterministic, source-derived pre-adjudication scaffold: it retains generation inputs, token/source ranges, lexical labels, delimiter groupings, source-explicit construct candidates, and, for the adversarial corpus, P1/P2 locator evidence. It does not contain independently adjudicated semantic parse trees or signed case decisions. Render/source correspondence is incomplete and does not establish notation-recognition correctness.

This is an AI review of source, generated PDFs, and available P1/P2 artifacts. It does not replace the human independent adjudication required by Part 28 §14.12, nor does it certify any notation family, owner context, evidence profile, or M2-03 gate.

## Scope and evidence boundary

The review used current HEAD `7915c016828e269addef7342c3e0a5594e15d1b3`, the 22-case adversarial suite and expected-results file, the 22-case equation suite and TeX source, the oracle builder and tests, the Stage 4_M design/plan, and SD-05 through SD-09. It covers all 44 source-oracle case records. CI artifacts were not used.

The only repository changes are this report, `tests/fixtures/notation_recognition_oracle/independent_review.json`, and one OPEN entry appended to the existing `docs/learning_platform_Arch_Eng_Recommendations.md` ledger. No implementation, existing tests, existing fixtures, schemas, plans, or workflows were edited. Generated review PDFs, contact sheets, and P1/P2 outputs were kept in temporary storage and are not committed evidence.

Evidence was separated as follows:

- **22 adversarial PDFs:** generated, visually inspected, and captured through P1/P2 in an isolated replay. The replay produced the PDFs, selected-observation evidence ledger, and 22 source-addressed case records before failing a pinned runtime assertion: expected Python `3.13.18`, actual `3.13.15`. The capture profile was `pymupdf-native` v6; runtime was Python `3.13.15`, PyMuPDF `2.2`, MuPDF `1.28.6`. The failure is not a recognition failure or pass; it leaves the exact test command non-passing.
- **16 non-imported equation cases:** generated from a temporary subset of the equation-suite source and visually inspected. This review did not run P1/P2 capture for these PDFs, so their source-element and token correspondence remains unreviewed.
- **Six imported-LaTeX cases:** source TeX was inspected, but no corresponding PDF was available. `tests/fixtures/notation_recognition_oracle/equation_corpus.pdf` is absent, `pdflatex` is unavailable, and the existing equation-corpus integration test fails before PDF generation/capture. No rendered truth is inferred from TeX intent.
- **CI:** run `49945103627` concluded `failure`; the source-oracle unit-test step failed before equation generation/capture. No CI artifacts were consulted.

## Findings

### OR-01 — Semantic adjudication is pending for every case (**blocking**)

All 44 case-level adjudications and all 172 semantic-element adjudications are `pending_independent_review`. The 125 source construct candidates are produced by source-text patterns or explicit TeX command syntax; the trees contain ordered source atoms and delimiter groupings, not adjudicated grammar productions, complete parse alternatives, or semantic truth. Existing expected-outcome labels are useful candidate expectations, but the reviewed records do not include reviewer identity, review date, reviewed case version, rationale, or held-out status. Do not promote these labels to M2-03 semantic truth.

### OR-02 — The source-atom representation is incomplete (**high**)

The tokenizer does not emit whitespace tokens, so the resulting token/semantic representation is not a complete account of all source atoms despite its source-tree terminology. Ten generated glyph tokens have no corresponding semantic-tree child. This is also the cause of the executed unit-test failure `test_semantic_expectations_are_source_derived_and_review_gated`: the test requires a semantic child for each token, but a glyph element has tokens and an empty semantic tree. Whitespace omission is a separate accounting gap not covered by that assertion.

### OR-03 — P1/P2 bindings establish limited element correspondence, not token identity (**high**)

The text matcher accepts a P2 text span containing the source string; a successful span match does not prove exact character-range correspondence. Glyph bindings search for matching character values without a verified positional discriminator. Drawing bindings compare generated bounds with drawing-component bounds using a `0.5` coordinate-unit tolerance. Image elements have no binding rule. Each token on an element inherits its element locator rather than an exact token-to-character locator. The six imported pages have only page-scope binding logic in the builder and no available capture evidence here.

In the adversarial replay, 65 of 80 declared source-element bindings were `observed`, 8 `absent`, 6 `ambiguous`, and 1 `unsupported`; 14 case ledgers were marked `supported` by the element matcher and 8 `partial`. The 15 element discrepancies are not semantic errors, but they prevent complete source/render correspondence claims for affected components. “Supported” here means only that every declared element received the builder’s `observed` status.

### OR-04 — Owner-context labels are not demonstrated owner paths (**high**)

All 44 `canonical_owner_path` values are null and marked as not supplied by the generation fixture. Labels such as `paragraph`, `list_item`, `table_cell`, and `standalone` are expected-context metadata or generation layout. They do not prove an existing canonical paragraph/list-item/table-cell owner or validate owner isolation. Thus the four-owner qualification matrix required by Part 28 is not established by this ledger.

### OR-05 — Render evidence is incomplete (**blocking**)

The 22 adversarial PDFs have rendered inspection and P1/P2 capture, subject to the discrepancies above. The 16 synthetic equation PDFs have rendered inspection from this review but no P1/P2 capture. The six imported-LaTeX PDFs have neither render inspection nor P1/P2 correspondence evidence. The equation-corpus test result is `FileNotFoundError: equation_corpus.pdf`; it is not a completed or partial P1/P2 qualification.

### OR-06 — Corpus coverage does not satisfy the M2-03 matrix (**high**)

The 44 cases do not demonstrate matched positive, negative, ambiguous, malformed/incomplete, and held-out examples for every admitted production × owner-context × evidence-profile cell. In particular, equation cases are standalone-labelled, owner paths are absent throughout, and source/render limitations leave several geometry- and glyph-dependent controls unresolved. Case count and the breadth of source labels must not be presented as family/context coverage.

### OR-07 — Render correspondence is explicitly not recognition accuracy (**medium**)

The integration ledger sets `recognition_accuracy_claimed: false`. Its `supported`/`partial` status is derived from source-element-to-P1/P2-observation bindings. It validates capture and a correspondence rule; it does not execute a notation recognizer or validate the expected semantic outcome.

## Case-level review disposition

The full machine-readable artifact records all 44 cases, source hashes, candidate constructs, per-case rendered status, P1/P2 capture identity and page frames, exact element/token binding references where available, binding discrepancies, missing semantic-tree token IDs, owner-path status, and review limitations. The following summarizes the adversarial source/render review; expected outcomes remain candidates, not approved ground truth.

| Case | Render/P1-P2 review | Disposition and material limitation |
|---|---|---|
| `mixed_math_table_layout` | Partial; 19/26 elements observed | Capture-smoke only. Missing/ambiguous/unsupported bindings include glyph, drawing, image, overflow, and off-page elements; not a notation-accuracy case. |
| `fraction_positive` | Supported; 3/3 elements observed | Simple rendered fraction is source-correspondent at element granularity; no independent semantic adjudication. |
| `fraction_competing_bars` | Supported; 5/5 observed | Render shows competing bars and is a useful ambiguity candidate; not an adjudicated parse. |
| `underline_negative_control` | Supported; 3/3 observed | Render shows underlined prose; negative-control intent is visually plausible, but no reviewer sign-off. |
| `script_positive` | Partial; 1 observed, 1 ambiguous | Raised `2` is visible; glyph binding has no positional discriminator, so no exact glyph correspondence. |
| `footnote_ambiguous` | Partial; 1 observed, 1 ambiguous | Render resembles a prose footnote marker; glyph binding is ambiguous and semantic role remains unadjudicated. |
| `inline_paragraph_equation` | Supported; 3/3 observed | Render preserves before/equation/after spans; no canonical paragraph owner path. |
| `list_item_worked_step` | Supported; 3/3 observed | Render shows a prompt and formula; the generated layout does not establish a canonical list-item owner. |
| `table_cell_equation` | Supported; 8/8 observed | Render includes table rules and cell text; cell-owner membership is not established by P1/P2 element matches. |
| `operator_precedence` | Supported; 1/1 observed | Render corresponds to the supplied string; the expected precedence result is not independently adjudicated by this review. |
| `radical_positive` | Partial; radical path absent, radicand observed | Radical-shaped path is visible in the PDF but lacks the declared P1/P2 component binding; do not claim exact path correspondence. |
| `quantity_unit` | Supported; 1/1 observed | Source string is bound at span level; unit-versus-identifier role remains candidate-only. |
| `chemistry_formula` | Supported; 1/1 observed | Reaction-like ASCII text is bound at span level; no chemical parse or semantic profile approval. |
| `matrix_ambiguous` | Supported; 4/4 observed | Rendered bracketed arrangement is visible; row/cell structure and ambiguity remain unadjudicated. |
| `centered_text_control` | Supported; 1/1 observed | Centered prose is visible and useful as a layout control; no broader display classifier validation. |
| `display_equation` | Supported; 1/1 observed | Centered `F = ma` is visible; one positive/control pair does not qualify display detection. |
| `minus_sign_negative_control` | Supported; 1/1 observed | The text contains a subtraction operator; this is a control against geometric fraction-bar interpretation, not a non-notation expectation. |
| `nested_delimiters` | Supported; 1/1 observed | Nested parentheses and slash text are visible; delimiter tree is source-derived, not an independently reviewed parse. |
| `limit_expression` | Partial; 2 observed, 1 ambiguous | The lowered condition is visible but glyph binding is ambiguous; limit attachment is not established. |
| `vector_arrow_ambiguous` | Partial; arrow path absent, 2 text elements observed | Render shows an arrow, variable, and separate label; the arrow lacks a P1/P2 match, so the structural ambiguity is not fully source-bound. |
| `checkmark_negative_control` | Partial; checkmark path absent, caption observed | Render shows a checkmark beside “Correct”; the path binding is absent, so the negative-control component is not fully source-bound. |
| `chemistry_charge_script` | Partial; 2 text observed, 2 glyph elements ambiguous | Render shows raised charge-like marks; exact glyph correspondence and charge-vs-other-script adjudication remain open. |

The 16 generated equation cases whose PDFs were rendered for this review are `algebra_powers_and_precedence`, `function_application_and_trigonometry`, `stacked_and_nested_fractions`, `radicals_and_nested_scope`, `scripts_accents_and_primes`, `derivative_operators`, `integrals_limits_and_differentials`, `limits_sums_products_and_sequences`, `vectors_and_vector_calculus`, `matrices_arrays_and_determinants`, `quantities_units_and_uncertainty`, `physics_compositional_expressions`, `chemical_formulae_and_charges`, `chemical_reactions_and_conditions`, `sets_logic_and_geometry`, and `malformed_incomplete_and_unknown`. Their source/render review is partial because P1/P2 binding was not run and semantic adjudication is pending.

The six source-only imported-LaTeX cases are `continued_fraction_nested_depth`, `nested_fraction_composite_derivatives`, `tensor_indices_and_nested_scripts`, `functional_integral_nested_operators`, `block_matrix_and_piecewise_function`, and `aligned_multiline_field_theory_derivation`. Their TeX command and environment candidates are not rendered-PDF truth.

## Verification commands and actual results

| Command | Result |
|---|---|
| `snip uv run pytest -q tests/unit/test_notation_pdf_generator.py` | 13 passed, 6 warnings. Establishes generator unit behavior only. |
| `snip uv run pytest -q tests/unit/test_notation_source_oracle.py` | 5 passed, 1 failed, 1 warning. Failure: `test_semantic_expectations_are_source_derived_and_review_gated`, because glyph tokens exist while semantic-tree children are empty. |
| `LP_NOTATION_EVIDENCE_LEDGER_PATH=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/adversarial-replay/evidence-ledger.json LP_NOTATION_ADVERSARIAL_SOURCE_ORACLE_PATH=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/adversarial-replay/source-addressed-oracle.json snip uv run pytest -q tests/integration/test_notation_pdf_generator_e2e.py::test_generated_adversarial_suite_qualifies_through_normal_v1_capture_and_mapping --basetemp=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/adversarial-replay` | 1 failed, 5 warnings, 112.09 s. All 22 PDFs/capture records were emitted before the failure; pinned runtime expected Python `3.13.18`, actual `3.13.15`. |
| `snip uv run pytest -q tests/integration/test_notation_pdf_generator_e2e.py::test_latex_equation_corpus_exports_p1_p2_source_locator_inventory --basetemp=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/equation-replay` | 1 failed, 5 warnings. `FileNotFoundError` for `equation_corpus.pdf` before generation/capture. |
| `jq '.cases |= map(select(all(.pages[].elements[]; .kind != "pdf_page")))' tests/fixtures/notation_recognition_oracle/generated_equation_suite.json > /private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/synthetic-equation-suite.json` | Created a temporary 16-case subset excluding the six imported-PDF pages; source fixture was not changed. |
| `snip uv run python scripts/generate_notation_test_pdfs.py --input /private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/synthetic-equation-suite.json --output-dir /private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/synthetic-equation-pdfs` | Generated 16 synthetic equation PDFs. These were visually inspected; no P1/P2 capture was performed. |
| GitHub Actions run `49945103627` (status only) | Failure. CI artifacts were not used. |

The independent-review JSON records fixture hashes, per-case hashes for the 22 adversarial PDFs and 16 review-generated synthetic PDFs, source/capture states, and limitations. The six imported-LaTeX cases intentionally have no PDF hash because no local PDF was available.

## Required follow-up before accepting M2-03 ground truth

1. Complete source-atom accounting, including whitespace and glyph-backed tokens, and satisfy the tree/token invariant.
2. Qualify or replace approximate element matchers with exact P1/P2 locator and token/character correspondence where available; preserve unsupported and ambiguous matches explicitly.
3. Supply and verify canonical owner paths, then cover standalone, paragraph, list-item, and table-cell cases without treating layout labels as owner evidence.
4. Provide local rendered PDFs and P1/P2 capture evidence for all six imported-LaTeX cases; inspect source/render correspondence directly.
5. Obtain independent human/domain adjudication for semantic constructs, alternatives, malformed/ambiguous outcomes, and per-case rationale. Record reviewer, date, schema/version, and reviewed case revision.
6. Complete matched positive/negative/ambiguous/incomplete and held-out coverage for each admitted production/context/profile cell, and continue to distinguish correspondence qualification from recognition accuracy.

## Closure decision

**PARTIAL.** The requested two review artifacts are present, all 44 cases have a machine-readable disposition, and the available rendered/P1/P2 evidence was reviewed within its stated limits. The oracle is not acceptable as M2-03 semantic ground truth: all semantic adjudications remain pending, the unit test has a demonstrated glyph-tree failure, owner paths are absent, source-binding granularity is limited, and six imported-PDF renderings remain unavailable. Human/domain-expert adjudication and the listed evidence gaps are outstanding; no M2-03 gate pass is claimed.
