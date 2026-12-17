# Stage 4_M Source-Addressed Notation Oracle — Independent Review

- **Review date:** 2026-12-16
- **Reviewed branch:** `feat/dev_canonical_model_impl_p4`
- **Starting commit:** `7915c016828e269addef7342c3e0a5594e15d1b3`
- **Reviewed HEAD:** `0949d95cd76444d2fcfae047f696434ecf4ff326` (matches `origin/feat/dev_canonical_model_impl_p4`)
- **Reviewer:** GPT-6 Luna (AI; not a qualified human/domain-expert reviewer)
- **Disposition scope:** readiness of each case for use in an independently adjudicated M2-03 semantic oracle. `approved_with_limitations` below approves only the narrowly stated source/render/capture candidate record; it is not semantic approval.

## Decision

**REJECT as an independently adjudicated semantic notation oracle or as a completed M2-03 deliverable.** The current artifact is useful, with limitations, as (1) a source-addressed generation-input inventory, (2) a source-derived lexical/construct-candidate inventory, and (3) a partial P1/P2 element-correspondence ledger. It intentionally produces no semantic parse. All 44 case reviews remain pending; every `canonical_owner_path` is null; several P1/P2 bindings are incomplete or ambiguous; family × owner-context × evidence-profile and held-out acceptance are absent. Do not claim M2-03 complete.

This verdict rejects the semantic-ground-truth claim, not the usefulness of the source and capture scaffolding. The source-atom coverage defect reported against commit `7915c016` was addressed in the current branch; it is not a current finding.

## Scope, baseline, and independence

The requested start commit was `7915c016828e269addef7342c3e0a5594e15d1b3`. The branch advanced through source-inventory, accounting, token-identity, non-text handling, semantic-parse-status, and P1/P2-baseline updates to `0949d95cd76444d2fcfae047f696434ecf4ff326`. The branch and its origin ref matched at review time. I reviewed all 44 cases and made no recognizer prediction or output an input to expected truth.

Inspected source and tests: `scripts/build_notation_source_oracle.py` (especially lines 45–80, 83–131, 154–251, 254–366, 372–592, and 595–725); `scripts/generate_notation_test_pdfs.py`; `tests/unit/test_notation_source_oracle.py`; `tests/integration/test_notation_pdf_generator_e2e.py`; `tests/fixtures/notation_pdf_generator/controlled_suite.json`; `tests/fixtures/notation_pdf_generator/expected_results.json`; `tests/fixtures/notation_pdf_generator/expected_source_identity.json`; `tests/fixtures/notation_pdf_generator/expected_source_evidence.json.gz`; `tests/fixtures/notation_recognition_oracle/generated_equation_suite.json`; and `tests/fixtures/notation_recognition_oracle/equation_corpus.tex`.

Governing requirements reviewed: Part 24, especially §§4.1–4.4 and 5.4–5.6; Part 28 §§14.8–14.14, especially §14.12 (oracle record and matched controls) and §14.13 (evidence sufficiency); Part 29 Step 1; and SD-05 through SD-09. These require independent semantic adjudication, evidence-backed alternatives, exact provenance and owner scope, matched controls, and held-out evaluation. A capture match or plausible render does not meet those requirements.

## Artifacts actually inspected

- **Source inputs:** the two suite JSON files, the adversarial expected-results JSON, and the six marked cases in `equation_corpus.tex`. Source hashes were verified: adversarial suite `11a1c6531cb993bd59ce3b147c763b923f9b942c1a464811ae8a6227f3b972d9`; expected outcomes `ed16255460b8a646b366375051c6ed3ddd01b9afb81e21932405ed261a10e3b4`; equation suite `2f7d7389c3b3f978571fb50ba2f8df1bde353c7dab5c109325e39ff4af766b35`; TeX source `4e4f0825d1b931f02afc13a7aa161995ff886ba2e61aed4d418335fd8a4086da`.
- **Source-derived output:** rebuilt all 44 records locally to temporary storage from the current HEAD. It contains 172 elements, 2,010 tokens, 136 text/glyph source segments with complete code-point coverage, 36 non-text elements marked not applicable to text-segment accounting, and 125 construct candidates. All 172 semantic parse statuses are `not_produced`; all 44 adjudications remain `pending_independent_review`.
- **Rendered adversarial PDFs:** inspected the 22 actual locally generated PDFs, including the two-page mixed-layout case, through contact sheets and enlarged ambiguous cases. The current replay’s 22 PDF hashes match the PDFs in the earlier inspected contact sheet (22/22), and the generator and suite inputs are unchanged since that render. The local current-head P1/P2 replay emitted 22 source-addressed records before its runtime-baseline assertion failed.
- **Rendered synthetic equation PDFs:** separately generated and visually inspected the 16 non-imported equation PDFs from a temporary subset of the fixture. They are source/render examples, not semantic truth, and I did not inspect per-case P1/P2 locator outputs for this subset.
- **Imported-LaTeX PDFs:** `equation_corpus.pdf` is absent from the local fixture tree. The six TeX source ranges and suite page indexes were inspected, but their rendered PDFs were not visually inspected. The current CI run reports successful TeX installation/typesetting, PDF generation, and P1/P2 integration; I did **not** inspect CI artifacts, so that run status does not become a visual adjudication here.
- **Prior review JSON:** `tests/fixtures/notation_recognition_oracle/independent_review.json` still records reviewed commit `7915c016...` and the previous 1,514-token state. It is stale for HEAD `0949d95c`; it was not changed because this authorization permits updating only this Markdown report. This report is the current-head review record.

### Review methodology and limits

I compared generation inputs with generated PDF renders, separately from source intent; checked P1/P2 locators as captured evidence, not semantics; reviewed source hashes/ranges and tests; and inspected CI status/step conclusions without downloading CI artifacts. The 22 adversarial render hashes were checked against the locally inspected renders. The 16 equation subset was rendered locally. The six imported equation pages could not be visually reviewed locally. P2 element bindings do not provide enough information to assert token-to-glyph correctness. This is an independent **AI** review only; it is not human, mathematician, physicist, or chemist sign-off.

## Current-state assessment

### Source integrity and completeness

The current change materially improves source accounting. `_TOKEN_RE` now includes whitespace; tokens declare `unicode_codepoint` offsets and a source-segment ID; glyph strings are separate source segments; `_source_atom_inventory()` reports gaps, overlaps, and per-segment code-point coverage. The updated unit test checks whitespace/token round-trip and glyph-segment coverage (`tests/unit/test_notation_source_oracle.py:269–308`). Current local output reports 136/136 declared text/glyph segments complete and 36 non-text elements as `not_applicable_no_text_segments`. This closes the earlier whitespace/glyph-token gap **for the supplied generation segments**.

That inventory is not P1/P2 page-source accounting. It proves coverage of declared generation strings and glyph strings, not that every rendered/captured page observation was mapped exactly once. Token ranges are local to declared generation segments; they are not character-level P2 ranges. The identifier and determinism checks in `tests/unit/test_notation_source_oracle.py:16–75, 105–115` support source-record mechanics, not semantic correctness.

The six TeX cases are associated by case marker to suite elements pointing at `equation_corpus.pdf`, page indexes 0–5, and the SHA-256 of `equation_corpus.tex`; case source ranges are code-point ranges produced from the marker offsets. The source is not itself proof that the PDF page rendered those contents. Builder tests verify the exact source slice for one marked case (`test_source_oracle_preserves_generator_input_without_semantic_guessing`, lines 77–103). I also spot-checked emitted `\cfrac` numerator and denominator ranges by slicing them back into the TeX source, including the three nested continued-fraction levels; the inspected ranges follow their explicit braces. This validates source-command range extraction only, not rendered page association or semantic parsing.

### Semantic expectations and construct candidates

The current implementation is explicit and honest that it does **not** produce a semantic parse: `_semantic_expectations()` returns `parse_status: not_produced`, an empty semantic tree, source atom count, and a separate source-accounting reference (`scripts/build_notation_source_oracle.py:335–366`). The current unit tests now assert this boundary (`tests/unit/test_notation_source_oracle.py:189–234, 269–308`). The earlier unit failure about glyph tokens missing semantic-tree children is resolved by separating source atoms from semantic parse nodes.

The 125 construct records are heuristic/source-explicit candidates, not grammar productions, parse roots, or alternatives. The source tree at lines 83–131 groups delimiters; it does not parse TeX environments, matrix cells, precedence, function application, attachment, or expression scope. The TeX scanner at lines 154–222 recognizes selected commands and source-delimited fraction/radical ranges; environment records note that rendered grouping requires review. It does not pair `\begin`/`\end` environments into a validated parse or adjudicate grammar.

The plain-text candidate rules at lines 225–251 have demonstrated coverage defects and family leakage. In `chemical_formulae_and_charges`, the source contains `H2O`, `NaCl`, `Ca(OH)2`, `NH4+`, and `SO4^2-`, but the current candidate output emits no formula candidate for those elements. The repeated chemical-symbol regex puts a word boundary inside the repeated group, so adjacent symbols such as `H2O` are not matched. Conversely, its `->` alternative labels the limit-approach arrow in `limits_sums_products_and_sequences` as `chemical_formula_or_reaction`. Both are only pattern candidates, but they make the inventory incomplete/misleading if consumed as family expectations. Other examples include slash-only “fraction” candidates and `script_attachment_candidate` matches such as `INT_0` or `root_n`; these are not proof of mathematical role or attachment.

Lexical roles are also intentionally shallow: ASCII alphabetic runs become identifier candidates, TeX commands become `tex_command`, and other Unicode symbols may remain `literal_or_unclassified_glyph`. No unit, element-symbol, Greek-symbol, relation, or function identity is semantically adjudicated. The current tests check candidate presence/source ranges, not correct independent meanings or competing parses.

### P1/P2 evidence binding

The local current-head adversarial replay produced 80 element bindings: 65 `observed`, 8 `absent`, 6 `ambiguous`, and 1 `unsupported`. Fourteen cases have all declared elements `observed`; eight are partial. This is a P1/P2 element-correspondence result only. Every adversarial record contains archive ID and source-index SHA, and the integration test checks selected P2 identity keys, evidence locations, and nested paths. Those are useful provenance safeguards.

The binding rules remain too coarse for token/glyph truth (`scripts/build_notation_source_oracle.py:595–725`):

- Text uses `source_text in observation.text` and treats one containing span as `observed`; it does not require span equality or exact character range. Repeated text becomes `ambiguous` only when multiple containing spans are found; a unique larger span can still overstate correspondence.
- Drawings match bounds within a fixed `0.5` coordinate-unit tolerance. A unique bounds match is not a shape-identity proof; coincident bounds and transform/coordinate assumptions need explicit controls. The real replay also produced absent drawing paths in the mixed, radical, vector, and checkmark cases.
- Glyph matching is page-wide character-value membership (`item.text in glyph_text`). It has no positional discriminator and labels any match `ambiguous`; distinct repeated digits or same-valued glyphs cannot be bound to their generator position by this rule.
- Token bindings inherit the element’s observation references and status (lines 715–725). A token range in the generator string is therefore not a token-to-P2-character binding.
- Images are `unsupported`; imported `pdf_page` inputs receive page-scope-only references, not token/glyph correspondence.

Thus the 65 `observed` statuses do not prove exact token identity, semantic role, or completeness of a source expression. P1/P2 is captured evidence, not semantic truth.

### Rendered PDF correspondence

The locally inspected adversarial renders show the expected visible source elements for the positive/control designs, but there are concrete P1/P2 discrepancies in 8 cases. Examples: the fraction-positive and competing-bars renders show their bars; the underline control visibly underlines prose; `script_positive` shows a raised `2` but its glyph locator is ambiguous; `footnote_ambiguous` visibly resembles a footnote; `radical_positive` shows a radical-shaped path that has no P2 component match; `vector_arrow_ambiguous` shows an arrow and separate “direction” label but the arrow path is absent; the checkmark path is absent; and the chemistry-charge glyphs are ambiguous. These images support visual observations only, not the expected semantic role.

The 16 local equation renders visibly correspond to their supplied text/geometry. Several are literal ASCII notation rather than rendered mathematical symbols: integrals are printed as `INT`, limit/sum/product expressions use `lim`, `SUM_...`, and `PROD_...`, set/logic/geometry examples use words such as `subset` and `forall`, and chemistry/physics examples use baseline digits and ASCII arrows. They are valid controlled source strings, but cannot be treated as evidence of traditional symbol rendering or structurally reconstructed syntax. No local P1/P2 ledger was run for these 16 cases.

In CI run `49961489618`, equation source compilation, corpus PDF generation, and the P1/P2 generated-corpus integration steps all concluded success. Those outputs were published by CI but were not inspected; this review makes no visual assertion about them. Locally, `equation_corpus.pdf` is missing and the corresponding test fails before generation. The six imported cases therefore remain `not_reviewed` for rendered correspondence.

## Findings ordered by severity

### F-01 — No independently adjudicated semantic parses (**critical**)

**Location:** `scripts/build_notation_source_oracle.py:335–365, 485–498, 581–591`; `tests/unit/test_notation_source_oracle.py:189–234`; Part 28 §14.12. **Evidence:** all 172 elements explicitly have `parse_status: not_produced`; all 44 case adjudications are `pending_independent_review`, with reviewer and review date null; the schema requires a human reviewer and case rationale. The 125 items are source/regex candidates. **Consequence:** there are no expected production trees, parse alternatives, or independently established semantic dispositions to score recognition against. **Recommended correction:** obtain qualified independent human/domain adjudication of each frozen source/render case, record case version, reviewer, date, rationale, expected alternatives and disposition; preserve the current `not_produced` status until then.

### F-02 — P1/P2 matching is not token-level correspondence (**high**)

**Location:** `scripts/build_notation_source_oracle.py:643–658, 659–687, 715–725`; case discrepancies in the local current-head source-addressed replay. **Evidence:** text-substring, geometry-tolerance, and glyph-value-only rules; 65/80 observed, 15 non-observed element bindings; token locators inherit element references. **Consequence:** repeated text/glyphs, a unique containing span, and coincident geometry can be misrepresented as unique source-element correspondence; no token/glyph identity is proven. **Recommended correction:** bind exact source ranges/segments to P2 character or drawing identities with position and coordinate-frame evidence; keep unresolved bindings when exact discrimination is unavailable; add repeated-text, repeated-glyph, and coincident-geometry cases.

### F-03 — Owner-context labels do not establish canonical ownership (**high**)

**Location:** `scripts/build_notation_source_oracle.py:470–481`; `tests/unit/test_notation_source_oracle.py:63–65`; Part 28 §14.11. **Evidence:** all 44 `canonical_owner_path` values are null. Context labels count 36 standalone, 5 paragraph, 1 list-item, 1 table-cell, and 1 mixed; equation cases are labelled standalone from generation layout, while adversarial paragraph/list/table labels come from expected-result metadata or test descriptions. **Consequence:** no case proves paragraph, list-item, table-cell, or standalone canonical owner identity or boundary isolation. **Recommended correction:** include exact existing owner path/type and P2 owner evidence, or mark the context as a generation label only and exclude it from four-owner qualification.

### F-04 — The family/context/held-out acceptance matrix is absent (**high**)

**Location:** Part 28 §14.12–§14.13; Part 29 Step 1; `tests/fixtures/notation_recognition_oracle/generated_equation_suite.json`; all 44 case records. **Evidence:** there is no training/validation/held-out partition, no production ID/version per expected parse, and no family × owner-context × evidence-profile matrix. The 22 equation cases are standalone-labelled; current source candidates omit several present families (e.g. chemical formulas, matrices, sets/logic, and function application). **Consequence:** 44 examples cannot qualify every admitted family or context, and no held-out result exists. **Recommended correction:** freeze admitted productions and owner paths; author matched positive, negative, ambiguous, malformed/incomplete, and held-out cases for each claimed matrix cell before claiming M2-03 completion.

### F-05 — Heuristic constructs are incomplete and can be mislabelled (**medium**)

**Location:** `scripts/build_notation_source_oracle.py:225–251`; cases `chemical_formulae_and_charges`, `limits_sums_products_and_sequences`, `matrices_arrays_and_determinants`, and `sets_logic_and_geometry`. **Evidence:** formula strings `H2O`, `NaCl`, and `Ca(OH)2` produce no formula candidate; the same rule labels `x->0` in a limit case as `chemical_formula_or_reaction`; matrix/set/function productions are not emitted by `_plain_constructs`. Slash and underscore/caret matches are only lexical-pattern labels. **Consequence:** consumers may mistake missing candidates for unsupported source or treat lexical symbols as family conclusions. **Recommended correction:** either constrain and name the inventory as a deliberately incomplete seed set, or add explicit positive/negative candidate rules and tests for each family; never upgrade these labels to semantic expectations.

### F-06 — Adversarial expected-outcome provenance is not fully hashed (**medium**)

**Location:** `scripts/build_notation_source_oracle.py:378–383, 457–498, 559–592`. **Evidence:** the builder loads `expected_results.json` and copies outcomes/provenance, but its output records the suite hash and not the expected-results file hash, adjudicator, or reviewed version. The local file hash is `ed16255460b8a646b366375051c6ed3ddd01b9afb81e21932405ed261a10e3b4`; that value is not in the builder-produced oracle. **Consequence:** the exact input basis for inherited expected-outcome labels cannot be reconstructed from that oracle alone. **Recommended correction:** record the outcome-file digest/version and independent adjudication metadata, while keeping the result labels explicitly pending until adjudicated.

### F-07 — Rendered review remains incomplete despite successful CI generation (**medium**)

**Location:** `tests/integration/test_notation_pdf_generator_e2e.py:511–688`; case imports in `generated_equation_suite.json`; local missing `tests/fixtures/notation_recognition_oracle/equation_corpus.pdf`. **Evidence:** local equation-corpus integration fails before generation with `FileNotFoundError`; CI reports the LaTeX typeset, equation-PDF generation, and P1/P2 integration steps successful, but CI artifacts were not inspected. **Consequence:** six imported-page cases have no visual review in this independent pass, and CI step success is not a visual adjudication. **Recommended correction:** provide a locally accessible rendered corpus and inspect the six PDFs against their source ranges/P1/P2 locators, or keep those cases `not_reviewed` until a reviewer can do so.

### Resolved since the earlier review

The earlier report’s source-atom completeness finding is superseded at current HEAD. The current tokenizer includes whitespace (`_TOKEN_RE`, lines 18–20), glyph strings have separate source segments, and `_source_atom_inventory()` checks gaps/overlaps and complete code-point coverage (lines 254–332). The new test verifies text round-trip and glyph segment coverage (unit test lines 269–308). This is generation-input accounting only; it does not close F-02 or prove P1/P2 source-page accounting.

## Per-case dispositions

Disposition counts are **14 `approved_with_limitations`, 24 `needs_clarification`, 6 `not_reviewed`, 0 `approved`, and 0 `rejected`**. For this table, `approved_with_limitations` means approved only as a source/render/element-correspondence candidate record with the limitation stated; it never means semantic truth. `needs_clarification` means the case has a material source/P1/P2/owner or semantic-evidence gap. `not_reviewed` means rendered correspondence was not visually reviewed. No case is approved as a semantic parse.

Evidence keys: **ADV** = `controlled_suite.json` / `expected_results.json`, the local current-head P1/P2 output `current-head-replay/source-addressed-oracle.json`, and the corresponding local PDF hash; **EQ** = `generated_equation_suite.json` and the locally generated 16-case PDF/contact sheet (P1/P2 output not inspected per case); **TEX** = `equation_corpus.tex` source range plus `generated_equation_suite.json` page index. The current CI’s P1/P2 equation integration passed, but its artifacts were not examined.

### Adversarial corpus — 22 cases

| Case | P1/P2 render result | Disposition | Case-level rationale and evidence |
|---|---|---|---|
| `mixed_math_table_layout` | Partial; 19/26 observed; 5 absent, 1 ambiguous, 1 unsupported | `needs_clarification` | Two-page capture-smoke input with rotation, table-like lines, glyphs, image, overflow, and off-page content; discrepancies prevent complete element correspondence. ADV |
| `fraction_positive` | 3/3 observed | `approved_with_limitations` | Render visibly shows numerator, bar, denominator; accepted only as a source/render/P1/P2 element candidate, not a fraction parse. ADV |
| `fraction_competing_bars` | 5/5 observed | `approved_with_limitations` | Two visible bars and operands are preserved as an ambiguity stimulus; no independent parse alternatives are adjudicated. ADV |
| `underline_negative_control` | 3/3 observed | `approved_with_limitations` | Render shows underlined prose and a following sentence; source/capture control only, not a tested recognition false-positive rate. ADV |
| `script_positive` | 1 observed, 1 ambiguous | `needs_clarification` | Raised `2` is visible but the glyph value match has no positional discriminator; no base attachment is proven. ADV |
| `footnote_ambiguous` | 1 observed, 1 ambiguous | `needs_clarification` | Render resembles a prose footnote marker; exact glyph and semantic role remain ambiguous. ADV |
| `inline_paragraph_equation` | 3/3 observed | `approved_with_limitations` | Before/equation/after text is visible and bound at span granularity; no canonical paragraph owner path. ADV |
| `list_item_worked_step` | 3/3 observed | `approved_with_limitations` | Prompt and formula are visible; generation layout does not establish a canonical list-item owner or reading-sequence contract. ADV |
| `table_cell_equation` | 8/8 observed | `approved_with_limitations` | Table and cell text are visible; element matches do not establish the equation’s canonical cell ownership. ADV |
| `operator_precedence` | 1/1 observed | `approved_with_limitations` | Render contains `2 + 3 × 4 = 14`; no independently adjudicated precedence tree or alternative is present. ADV |
| `radical_positive` | 1 observed, radical path absent | `needs_clarification` | Radical-shaped stroke is visible, but its declared path has no P2 drawing-component match. ADV |
| `quantity_unit` | 1/1 observed | `approved_with_limitations` | `v = 12 m/s` is span-bound; quantity/unit versus identifier and quotient roles are only regex candidates. ADV |
| `chemistry_formula` | 1/1 observed | `approved_with_limitations` | The ASCII reaction string is span-bound; the candidate inventory detects `->` but not the formula groups, and no chemistry parse is adjudicated. ADV |
| `matrix_ambiguous` | 4/4 observed | `approved_with_limitations` | Bracketed two-row text is visible; no row/cell parse or independently reviewed ambiguity set is produced. ADV |
| `centered_text_control` | 1/1 observed | `approved_with_limitations` | Centered prose is visibly present; useful as a capture/layout stimulus only. ADV |
| `display_equation` | 1/1 observed | `approved_with_limitations` | Centered `F = ma` is visibly present; a single paired example does not qualify display detection or owner placement. ADV |
| `minus_sign_negative_control` | 1/1 observed | `approved_with_limitations` | Render shows subtraction text. This is a negative control for geometric fraction-bar interpretation, not a non-notation expectation. ADV |
| `nested_delimiters` | 1/1 observed | `approved_with_limitations` | Parentheses and slash text are visible; delimiter grouping is source-derived and is not an adjudicated expression parse. ADV |
| `limit_expression` | 2 observed, 1 ambiguous | `needs_clarification` | Lowered condition is visible, but its glyph binding is ambiguous; operator/bound attachment is not proven. ADV |
| `vector_arrow_ambiguous` | 2 observed, arrow path absent | `needs_clarification` | Render shows arrow, `v`, and a separate direction label; the arrow itself has no P2 match, so the ambiguity is not fully source-bound. ADV |
| `checkmark_negative_control` | 1 observed, checkmark path absent | `needs_clarification` | Checkmark is visible beside “Correct,” but the path binding is absent. ADV |
| `chemistry_charge_script` | 2 observed, 2 glyph elements ambiguous | `needs_clarification` | Raised charge-like text is visible; exact glyph correspondence and charge/atom-count roles remain unresolved. ADV |

### Generated equation corpus — 16 synthetic cases

All 16 were rendered from the non-imported subset and visually inspected; the local review did not inspect per-case P1/P2 locators. The CI P1/P2 integration step passed but its per-case artifact was not used. Each is `needs_clarification` for M2-03 semantic acceptance.

| Case | Disposition | Case-level rationale and evidence |
|---|---|---|
| `algebra_powers_and_precedence` | `needs_clarification` | Raised powers and relation render visibly; source elements are separate generator text, and no precedence parse is produced. EQ |
| `function_application_and_trigonometry` | `needs_clarification` | `sin(theta)`, `sin(x^2)`, `sin^2(x)`, and application/product strings render as text; no function grammar/alternatives are adjudicated. EQ |
| `stacked_and_nested_fractions` | `needs_clarification` | Render shows one stacked bar plus slash examples; no local P1/P2 component membership or parse alternative was reviewed. EQ |
| `radicals_and_nested_scope` | `needs_clarification` | Render includes a radical-shaped path and literal `sqrt(...)` strings; radicand scope is not established. EQ |
| `scripts_accents_and_primes` | `needs_clarification` | Raised/lowered and accent-like content renders, but no token/glyph binding or exponent/index/prime role is adjudicated. EQ |
| `derivative_operators` | `needs_clarification` | Slash- and `d`-based strings render as supplied; no derivative production tree or order alternative is produced. EQ |
| `integrals_limits_and_differentials` | `needs_clarification` | The examples render literal `INT`/underscore notation, not an integral glyph; no bounds/body/differential attachment is adjudicated. EQ |
| `limits_sums_products_and_sequences` | `needs_clarification` | Literal `lim`, `SUM_...`, and `PROD_...` examples render; the `x->0` arrow also triggers a reaction-arrow candidate. EQ |
| `vectors_and_vector_calculus` | `needs_clarification` | A separate arrow path and literal words (`grad`, `dot`, `curl`, `cross`) render; vector/accent/component relations are unadjudicated. EQ |
| `matrices_arrays_and_determinants` | `needs_clarification` | Brackets and rows render, but no matrix candidate/cell structure is emitted by the plain-text rules and no P1/P2 mapping was reviewed. EQ |
| `quantities_units_and_uncertainty` | `needs_clarification` | ASCII units, `/`, `^2`, `+/-`, and `deg C` render; unit and quantity roles remain lexical candidates. EQ |
| `physics_compositional_expressions` | `needs_clarification` | Algebra-like strings render, but no physics-family production or physical interpretation is established. EQ |
| `chemical_formulae_and_charges` | `needs_clarification` | ASCII formula strings and lookalikes render; the current formula regex emits no formula candidate for `H2O`, `NaCl`, or `Ca(OH)2`. EQ |
| `chemical_reactions_and_conditions` | `needs_clarification` | ASCII arrows, species, phases, and condition text render; no reaction grammar or condition-to-arrow attachment is produced. EQ |
| `sets_logic_and_geometry` | `needs_clarification` | Word spellings such as `in`, `subset`, `forall`, `implies`, and `angle` render; no set/logic/geometry production is emitted. EQ |
| `malformed_incomplete_and_unknown` | `needs_clarification` | Incomplete strings, unmatched delimiters, and `@` render as supplied; no case-level unsupported/partial parse disposition is authored. EQ |

### Imported-LaTeX corpus — six cases

The source ranges below all use TeX SHA-256 `4e4f0825d1b931f02afc13a7aa161995ff886ba2e61aed4d418335fd8a4086da`. CI reports successful typesetting and P1/P2 integration, but I did not inspect the CI PDFs or locators. These cases are `not_reviewed` for rendered correspondence and semantic acceptance.

| Case | TeX range (code points) | Disposition | Evidence and limitation |
|---|---:|---|---|
| `continued_fraction_nested_depth` | `[357, 427)` | `not_reviewed` | TeX contains nested `\cfrac`; local `equation_corpus.pdf` is absent. TEX |
| `nested_fraction_composite_derivatives` | `[469, 653)` | `not_reviewed` | TeX contains nested fractions and derivative notation; no PDF visually reviewed. TEX |
| `tensor_indices_and_nested_scripts` | `[691, 872)` | `not_reviewed` | TeX contains tensor scripts, accents, and summation; no PDF visually reviewed. TEX |
| `functional_integral_nested_operators` | `[913, 1224)` | `not_reviewed` | TeX contains aligned functional/integral/operator content; no PDF visually reviewed. TEX |
| `block_matrix_and_piecewise_function` | `[1264, 1734)` | `not_reviewed` | TeX contains a matrix and cases environment; no PDF visually reviewed. TEX |
| `aligned_multiline_field_theory_derivation` | `[1780, 2137)` | `not_reviewed` | TeX contains aligned multiline field-theory content; no PDF visually reviewed. TEX |

## Oracle fitness by claim

| Claim | Assessment | Basis |
|---|---|---|
| Source-addressed generation-input inventory | **Fit with limitations** | 44 exact generation cases, suite/TeX hashes, unique code-point token ranges, source-segment IDs, and current complete accounting for 136 text/glyph segments. It is not complete P1/P2 page-source accounting. |
| Source-derived lexical/construct-candidate inventory | **Partial** | 2,010 source tokens and 125 candidates are reproducible, but candidates are incomplete regex/TeX-command seeds, not a comprehensive or semantically adjudicated family inventory. |
| P1/P2 evidence correspondence ledger | **Partial** | Local adversarial replay: 65/80 element bindings observed, 15 discrepancies; equation P1/P2 integration passed in CI but case-level artifacts were not examined. No token-to-glyph proof. |
| Independently adjudicated semantic notation oracle | **Not fit** | All parse statuses are `not_produced`; all 44 adjudications remain pending; no human reviewer, production trees, alternatives, owner paths, or held-out split. |

## Verification and CI results

### Local current-HEAD commands

| Command | Actual result | What it establishes / does not establish |
|---|---|---|
| `snip uv run pytest -q tests/unit/test_notation_source_oracle.py` | **7 passed, 1 warning** | Source inventory, token identity, source-preserving candidate mechanics, review gating, and deterministic generation. It does not establish semantic truth. The current tests deliberately assert the semantic parse is not produced. |
| `snip uv run pytest -q tests/unit/test_notation_pdf_generator.py` | **13 passed, 6 warnings** | Generator mechanics only; not source-to-semantic correctness. |
| `LP_NOTATION_EVIDENCE_LEDGER_PATH=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/current-head-replay/evidence-ledger.json LP_NOTATION_ADVERSARIAL_SOURCE_ORACLE_PATH=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/current-head-replay/source-addressed-oracle.json snip uv run pytest -q tests/integration/test_notation_pdf_generator_e2e.py::test_generated_adversarial_suite_qualifies_through_normal_v1_capture_and_mapping --basetemp=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/current-head-replay` | **1 failed, 5 warnings, 106.70 s** | Generated and captured all 22 PDFs/80 source elements; fails only at runtime identity: expected Python `3.13.18`, actual `3.13.15`. Local P1/P2 ledger is usable as capture evidence; exact command is not a passing qualification. |
| `snip uv run pytest -q tests/integration/test_notation_pdf_generator_e2e.py::test_latex_equation_corpus_exports_p1_p2_source_locator_inventory --basetemp=/private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/current-equation-replay` | **1 failed, 5 warnings, 0.93 s** | `FileNotFoundError: equation_corpus.pdf` before local PDF generation or P1/P2 capture. |
| `snip uv run python scripts/build_notation_source_oracle.py --adversarial-suite tests/fixtures/notation_pdf_generator/controlled_suite.json --adversarial-outcomes tests/fixtures/notation_pdf_generator/expected_results.json --equation-suite tests/fixtures/notation_recognition_oracle/generated_equation_suite.json --latex-source tests/fixtures/notation_recognition_oracle/equation_corpus.tex --output /private/var/folders/15/xk5g_nkx4dz_g58vwpcfx0rw0000gp/T/opencode/source-oracle-review.hpkUoV/current-source-oracle.json` | **Wrote 44 source-derived cases** | Deterministic source-derived output only; no semantic adjudication. |

### Latest GitHub Actions run

Run **`49961489618`**, event `push`, head `0949d95cd76444d2fcfae047f696434ecf4ff326`, concluded **success**. The Stage 4_M M.0 generator/evidence job reports success for generator/source-oracle unit tests, JSON CLI/schema output, adversarial PDF publication, LaTeX typesetting, equation-PDF generation/publication, P1/P2 generated-corpus integration, publication of equation/adversarial source-addressed oracles, and the observed P1/P2 ledger. Its hash-pinned M1-A preview and slow real-PDF capture smoke steps also succeeded. Other named jobs for M1-A compatibility, PyMuPDF capture/archive regression, and worker lifecycle/resource tests succeeded. The separate `Real-PDF capture corpus regression` job was **skipped**. No CI artifacts were downloaded or used as visual/semantic evidence; the successful P1/P2 step does not establish expected notation truth.

## M2-03 completion recommendation and remaining risks

Do **not** close M2-03. Before acceptance: (1) independently adjudicate every semantic case and record human reviewer/date/version/rationale; (2) provide exact P1/P2 token/glyph links or explicit ambiguity; (3) supply canonical owner paths for all claimed contexts; (4) repair/narrow and version source construct candidate rules, including positive/negative tests for formula tokenization and arrow-family confusion; (5) hash/version the expected-outcome source; (6) provide and visually inspect the six imported-PDF renders and case-level evidence; and (7) build matched positive/negative/ambiguous/malformed and held-out coverage for each claimed family × owner context × evidence profile.

The prior `independent_review.json` is not refreshed in this report-only pass; it remains a review artifact for `7915c016...`, not a current-head disposition record. No CI artifacts were used. This is an AI review, not human/domain-expert sign-off.

## Final decision

**REJECT** the current artifacts as an independently adjudicated M2-03 semantic notation oracle. Accept only the narrowly stated source-generation inventory and capture-evidence uses, with the limitations above. M2-03 is **not complete**: the source and P1/P2 scaffolding has improved and CI now passes its generator/evidence workflow, but no semantic parse or human adjudication is present, owner paths are absent, candidate rules are incomplete, and held-out/matched matrix coverage remains outstanding.
