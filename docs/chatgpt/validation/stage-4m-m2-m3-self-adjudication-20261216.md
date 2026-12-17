# Stage 4_M M2–M3 Self-Adjudication Packet

**Adjudication date:** 2026-12-16  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/dev_canonical_model_impl_p4`  
**Reviewed HEAD:** `4d56be5354794c76cf7801206e6c2a361519063a`  
**Authority:** Part 28 and Part 29, with SD-05, SD-06 and SD-07 as the implementation contracts.  
**Adjudicator:** ChatGPT GPT-6, acting under the project owner's explicit authorization to self-adjudicate this phase.  
**Machine-readable ledger:** [stage-4m-m2-m3-self-adjudication-20261216.json](stage-4m-m2-m3-self-adjudication-20261216.json)

## 1. Decision summary

The semantic adjudication pass is complete for all 44 cases in the current M2 corpus: 22 original M0 controls, 16 generated equation cases and 6 imported-LaTeX cases. Expected meaning is adjudicated independently of recognizer output wherever the fixture source or TeX source is sufficiently explicit. Conflicting owner findings and missing rendered evidence are retained as explicit dispositions.

**This packet does not certify M2 or M3 implementation completion.** The current implementation remains materially narrower than the Step 2/Step 3 contracts. In particular, M2 does not emit recursive parse trees/packed alternatives or complete token coverage; M3 does not implement the required structure families and cannot accept script roles while the M1-B measurement remains unqualified.

The decision is therefore:

| Gate | Adjudication |
|---|---|
| M2-01 implementation inventory | Complete as a verified inventory in Part 28 |
| M2-02 family/evidence blueprint | Complete as a blueprint in Part 28 |
| M2-03 semantic adjudication | **AI self-adjudication complete for 44 cases**, with disputed cases explicitly held |
| M2 / Part 29 Step 2 recognition | **Not complete / not qualified** |
| M3 / Part 29 Step 3 structural reconstruction | **Not complete / not qualified** |

The 44 case records are in the companion JSON. This document records the material decisions and the defects that prevent a false green result.

## 2. Adjudication method and evidence hierarchy

The owner authorized this adjudicator to make phase decisions rather than return another request for external review. I applied the following evidence order:

1. Exact source fixture declarations and geometry, including generator element IDs and coordinates.
2. Imported `equation_corpus.tex` source for the six imported-LaTeX cases.
3. Project-owner findings supplied for the original 22 M0 cases.
4. Rendered page previews supplied with this conversation, as real-PDF robustness evidence.
5. Existing expected-results labels only as draft assertions to check—not as ground truth.

Recognizer output is not used to create expected truth. A source-intent decision is distinct from a claim that the PDF was rendered correctly, captured at P1/P2, or passed through M2/M3.

Where the owner reports that a fixture is wrong, that finding is preserved. Where source coordinates and owner visual findings conflict, the visual finding blocks acceptance until the render is reconciled.

## 3. Material adjudication corrections in the original 22 cases

### 3.1 `fraction_competing_bars` is not the fixture currently checked in

The review packet describes two competing bars. The current `controlled_suite.json` instead describes one conventional horizontal bar with numerator `35` and denominator `4`. That is a single `35/4` fraction, not a competing-bar ambiguity case.

**Decision:** reject this fixture as evidence for competing-bar ambiguity. Keep the owner's report that the input is wrong. A real competing-bar control needs a separately identified fixture with two candidate bars and an independently specified expected disposition. Do not silently relabel the current one-bar fixture.

### 3.2 `footnote_ambiguous` must not be expected as definitively non-notation

The review packet describes the raised numeral as ambiguous. The current expected-results file says `non_notation`. The owner says the input is clear but the result is ambiguous.

**Decision:** change the adjudicated expected disposition to **ambiguous / unresolved attachment**, not a forced exponent and not a definitive non-notation result. The semantic alternatives are a footnote marker and a mathematical script; neither is accepted without source-supported context.

### 3.3 `minus_sign_negative_control` is still mathematical notation

The expression `a - b` is subtraction. Its negative-control role is specifically to prevent a text minus sign from being reinterpreted as a geometric fraction bar.

**Decision:** M2 should recognize the additive/subtraction pattern. M3 must not create a fraction relationship from the minus glyph. The old label "negative control" must not be interpreted as "not notation".

### 3.4 Owner-reported fixture defects remain defects, not recognizer failures

| Case | Adjudicated result |
|---|---|
| `mixed_math_table_layout` | Owner reports failure; no failing assertion/output was supplied. Keep as an unresolved capture/fixture failure, not a semantic oracle. |
| `chemistry_formula` | The declared reaction string `2H2 + O2 -> 2H2O` is balanced if the intended subscript rendering is correct. Owner reports the input is wrong but did not provide a corrected fixture. Hold it out as a positive oracle. |
| `matrix_ambiguous` | Source describes a bracketed two-row array, but owner reports the matrix bars are wrong. Keep disputed; neutral row hypotheses are not a matrix. |
| `vector_arrow_ambiguous` | Owner explicitly says the arrow does not look like a vector and needs a smaller, correctly placed accent. Do not accept vector semantics. Preserve annotation-versus-accent ambiguity until corrected. |
| `chemistry_charge_script` | Owner says the `4` in `SO4` must be subscript. Generator coordinates place it below the base baseline, but the owner's rendered-input observation takes precedence. Hold the fixture until actual rendered glyph placement is reconciled. |

The other 15 cases reported working by the owner retain their source-intended semantics in the ledger. "Owner-reported working" is not converted into an M2/M3 implementation pass.

## 4. Self-adjudication of the 16 generated equation cases

The generated suite source is sufficient to adjudicate the intended syntax for these cases. It is not sufficient to claim that a rendered PDF or P1/P2 binding passed.

| Case | Adjudicated source intent | M2/M3 disposition |
|---|---|---|
| `algebra_powers_and_precedence` | (v^2=u^2+2as) | M2 needs powers, explicit precedence and implicit-product alternatives. M3 script attachment remains unqualified. |
| `function_application_and_trigonometry` | Distinguish (sin(x^2)), (sin^2(x)), and ((sin x)^2); retain application/product alternatives. | Function application and function-power grammar absent. |
| `stacked_and_nested_fractions` | Outer numerator (a+1); denominator (b/(c+d)). | M3 supports only a narrow one-token-per-side fraction rule; nested scope unsupported. |
| `radicals_and_nested_scope` | Radical vinculum covers (a+sqrt b). | No radical structure resolver. |
| `scripts_accents_and_primes` | (x_i^2), prime/double-prime examples and chemical-script lookalike. | Neutral script candidates exist; semantic attachment is unqualified. |
| `derivative_operators` | Ordinary, higher-order, partial and operator-application derivatives. | No derivative grammar or structure. |
| `integrals_limits_and_differentials` | Bounded integrals, nested integral, integrand and differential; detached bound is a control. | No integral/bound grammar or M3 large-operator resolver. |
| `limits_sums_products_and_sequences` | Limit approach, bounded sum and product. | No limit/sum/product productions or bound/body attachment. |
| `vectors_and_vector_calculus` | Vector accent, dot/cross, grad/curl and Lorentz expression. | No vector grammar or vector-accent structure. |
| `matrices_arrays_and_determinants` | Enclosed two-row array, determinant and linear system. | Row hypotheses are neutral geometry only; no matrix structure. |
| `quantities_units_and_uncertainty` | Speed, momentum, uncertainty and temperature quantities. | Finite unit lexical alternatives exist; quantity grammar does not. |
| `physics_compositional_expressions` | Kinematics, force, work and energy syntax. | No complete compositional parse or physics pattern profile. |
| `chemical_formulae_and_charges` | Formulae, groups, counts, charges and symbol-lookalike controls. | No chemical-symbol registry or chemistry grammar. |
| `chemical_reactions_and_conditions` | Species, coefficients, reaction arrow, phases and detached condition. | No reaction grammar. |
| `sets_logic_and_geometry` | Membership, subset, quantifiers, implication, equivalence, angle and parallel. | No configured domain productions. |
| `malformed_incomplete_and_unknown` | Explicit partial/malformed outcomes for missing operands, unmatched grouping, truncated quotient, unknown operator and incomplete integral. | Current candidate status contract cannot express the full required terminal vocabulary; prefix matches can be over-promoted. |

## 5. Self-adjudication of the six imported-LaTeX cases

The exact TeX source independently defines the intended syntax. The previous review records that the expected `equation_corpus.pdf` was unavailable, so the following decisions are **source-TeX semantic adjudications, not rendered-PDF adjudications**.

| Case | Adjudicated source structure | Current M2/M3 support |
|---|---|---|
| `continued_fraction_nested_depth` | Nested continued fraction with terminal ellipsis. | Recursive fractions and nesting depth unsupported. |
| `nested_fraction_composite_derivatives` | Nested outer fraction containing partial derivatives, Greek identifiers, trigonometric function and nested denominator fractions. | Recursive fraction, derivative and function grammar unsupported. |
| `tensor_indices_and_nested_scripts` | Tensor upper/lower indices, vector/frequency arguments, sum and nested scripts. | Tensor/index grammar absent; script role unqualified. |
| `functional_integral_nested_operators` | Aligned functional integral with product, sum, factorial, exponential and derivatives. | Large operators, bounds, multi-line grouping and recursive grammar unsupported. |
| `block_matrix_and_piecewise_function` | Block matrix with fractional entries and piecewise function containing radical and bounded sum. | Matrix, cases, radical and bounded-sum structures unsupported. |
| `aligned_multiline_field_theory_derivation` | Multi-line aligned Lagrangian with indexed fields, derivatives, sums and tensor terms. | M2 grammar and M3 structure do not produce the required tree; display grouping is M6. |

## 6. M2 implementation adjudication — Step 2

### 6.1 What is genuinely implemented

The current `notation_candidates.py` provides:

- deterministic source-addressed tokens with P2 observation and owner references;
- lexical alternatives for identifiers/prose, symbols, numbers, operators, delimiters, punctuation, whitespace, script characters and a finite unit vocabulary;
- whole alphabetic-run preservation rather than speculative variable or element-symbol splitting;
- narrow line-oriented equality, additive, multiplicative, radical-token, script-token and juxtaposition pattern productions;
- explicit token/candidate count limits and a complete list of observations that were not tokenized.

This is a useful evidence-preserving baseline. It is not a compositional parser.

### 6.2 Blocking defects against Part 28 and Part 29

1. **No recursive expression tree or packed alternatives.** The output is a list of production IDs and supporting token IDs, not the parse roots/forest required by Part 28 §14.9 and Part 29 Step 2.
2. **No convention-profile execution.** There is no executable precedence/associativity contract for (-x^2), (a/b/c), (a/bc), (xy), (f(x)), (sin^2x), or relation chains.
3. **No recursive delimiter/function grammar.** Parentheses, nested groups and function application are not parsed compositionally.
4. **No domain productions.** Calculus, vectors, matrices, chemistry, sets/logic, uncertainty and large operators are not admitted by the implementation.
5. **No quantity production.** The finite unit vocabulary only adds a lexical alternative; it does not recognize a quantity/unit expression.
6. **No half-open source ranges with declared offset unit.** Token identity refers to source observations and provider order boundaries, but the M2 range contract is not fully emitted.
7. **Disposition vocabulary is incomplete.** The candidate model has `recognized`, `pattern_only`, `insufficient_evidence` and `resource_limit_exceeded`; it lacks explicit ambiguous, partial, unsupported, unavailable, excluded-by-scope and failed outcomes.
8. **Partial-token recognition defect.** `_grammar_evidence` accumulates any matching production/evidence and the candidate is labelled `recognized` when that set is non-empty. It does not require every non-whitespace token in the candidate interval to be consumed by a complete parse. A prefix or interior fragment can therefore be promoted to a recognized owner-line candidate while trailing tokens remain outside the grammar evidence. This violates the no-false-complete-parse and complete-accounting requirements.
9. **No independent conformance assertions.** The integration oracle currently asserts that generated cases remain `pending_independent_review`; it does not compare production parses against the 44 adjudicated expectations.

### 6.3 M2 adjudication

**M2 Step 2 is not complete.** The safe current capability is a source-addressed lexical/pattern candidate generator. It must not advertise `recognized` as a complete expression parse until complete token coverage, parse structure, alternatives, convention profiles and explicit dispositions are implemented.

Minimal correction order:

1. Make recognition candidate coverage explicit: every token in a claimed complete interval must be consumed exactly once by the parse; otherwise emit partial/pattern-only with exact unconsumed token IDs.
2. Add a small typed recursive parse representation with alternative preservation, without changing the P1/P2 evidence authority or creating a parallel package.
3. Version and execute the initial convention profile.
4. Add matched positive/negative/ambiguous/malformed conformance tests for each admitted production.
5. Expand families only after the corresponding oracle and evidence prerequisites exist.

## 7. M3 implementation adjudication — Step 3

### 7.1 What is genuinely implemented

The current `notation_relationships.py` and `notation_resolver.py` provide a substantial evidence graph:

- exact owner attribution and page/archive identity checks;
- provider-sequence and geometry relationship candidates;
- local writing-direction projections and character position measurements;
- neutral cross-line projection and overlap candidates for drawings;
- page-relative alignment/above-below candidates and row hypotheses;
- explicit graph/edge identities, measurement provenance, candidate limits and fail-closed behavior;
- typed resolver decisions and source-addressed structures for fractions and script attachments.

The separation between neutral geometry candidates and accepted notation structures is architecturally sound.

### 7.2 Blocking defects against Part 28 and Part 29

1. **Script attachment is not qualified.** Neutral base candidates explicitly carry `measurement_status=unqualified`. The M1-B 0.5 baseline reference is deferred and must not be used to accept exponent, subscript, charge or isotope roles.
2. **Fraction support is narrow.** The resolver accepts only a provider line primitive with page-horizontal geometry, one token above and one token below, same-owner grammar coverage, sufficient horizontal overlap, bounded vertical gaps and balanced spacing. It does not establish multi-token numerator/denominator membership, nested fractions or arbitrary rotated fraction geometry.
3. **M2/M3 hand-off is incomplete.** The fraction resolver requires one M2 grammar candidate to cover both sides of the bar. The line-oriented M2 tokenizer/grammar cannot reliably form such a candidate for a standalone stacked fraction whose numerator and denominator are on separate provider lines. The current contract therefore has a dead-end for a basic stacked fraction.
4. **Table-rule/underline discrimination is not fully qualified.** A same-owner grammar candidate plus a horizontal stroke and local operands is a useful precondition, but the current fraction rule does not establish all the global table-rule/underline/structural-context exclusions required by the corpus.
5. **No radical resolver.** A radical hook/vinculum and complete radicand membership are not reconstructed.
6. **No delimiter/enclosure resolver.** Paired delimiters and nested scope are not emitted as structures.
7. **No matrix/array resolver.** C1/C2 row and alignment hypotheses are neutral evidence; they do not produce matrix rows/cells or accepted array structure.
8. **No vector-accent resolver.** An arrow-like drawing remains a neutral candidate and is not accepted as an accent on a base.
9. **No large-operator bound/body resolver.** Integral, sum, product and limit bounds are not attached.
10. **No general global structural forest.** Current typed structure kinds are fraction and script attachment. Component exclusivity and conflicts are not generalized across the required family set.

### 7.3 M3 adjudication

**M3 Step 3 is not complete.** The graph/candidate architecture is a strong foundation, and the bounded fraction resolver is a real implementation slice. It does not satisfy the required family coverage or script measurement qualification.

Minimal correction order:

1. Resolve the M2-to-M3 stacked-fraction hand-off: M2 must emit a source-addressed fraction candidate region without pretending that the bar's role is already accepted; M3 must resolve its geometry and full multi-token operand membership.
2. Keep script attachment unresolved until a separately qualified baseline/measurement profile exists; do not loosen the threshold to make tests green.
3. Add candidate-bound radical and delimiter structures using the existing neutral graph.
4. Add matrix/array and vector-accent structures only after matched adversarial controls distinguish table rules, diagram arrows and true notation.
5. Add global component exclusivity and alternative preservation across all admitted structures.
6. Run the same oracle through the four owner contexts and through P1 archive reload/P2 resolution.

## 8. Real-PDF robustness evidence

Five rendered page previews were supplied and visually inspected. They provide useful examples, but they do not replace the 44 generated controlled PDFs or independently transcribed source-atom ledgers.

| Fixture/page | Visual adjudication | M2/M3 implication |
|---|---|---|
| `e_equations.pdf`, page preview | Physics equations interleaved with prose; vector accents, subscripts, fractions, summation and a graph/diagram. | Good compositional stress case. M2 can match some linear operator patterns; M3 cannot yet certify vector/script/fraction membership throughout. |
| `chem_p12.pdf`, page preview | Main chemical content is a labelled molecular/particle diagram embedded beside prose and assessment content. | Do not synthesize chemical formula tokens from the image. Preserve the figure/image and its labels; ordinary prose words are not chemical formulae. |
| `t_quantities.pdf`, page preview | Table C contains variable symbols, vector marks, superscripts, compound units and fractional unit forms. | Strong quantity/unit and table-cell case. Current M2 offers some unit lexical alternatives but no quantity production; M3 does not certify cell topology or vector/script roles. |
| `bigler_p314.pdf`, page preview | Newton's law equations, vector notation, summation, fractions, units, worked steps and a free-body diagram. | Tests notation inside worked prose and diagram separation. M2/M3 are not yet sufficient for full expression trees or vector/diagram disambiguation. |
| `a2_p09.pdf`, page preview | Tables M/N/O/P combine equations, definitions, unit text and circuit symbols. | Requires strict cell/graphic ownership. M2 must reuse existing cell owners; M3 geometry must not infer table cells from proximity. |
| `t_periodic.pdf`, `a2_p19.pdf` | Capture/atom diagnostics are present in the supplied diagnostic artifact, but no page preview was supplied here. | Not visually adjudicated in this pass; do not claim chemical symbol or table-cell semantic qualification. |

### 8.1 Supplemental source-atom artifact branch mismatch

The uploaded diagnostic reports seven fixtures, P1/P2 capture passed, profile `pymupdf-native` v6 and 23,328 source atoms. The diagnostic extract still reports owner mapping pending. The uploaded revised CSV summary reports 22,616 assigned, 628 excluded, 84 ambiguous and zero unresolved—but identifies its repository HEAD as `48cd657cd5ecd50aa61e28be2667e3cad7207e0f`.

The reviewed feature branch HEAD is `4d56be5354794c76cf7801206e6c2a361519063a`. The supplied CSV summary is therefore not branch-bound evidence for this review and is not used to certify M2/M3. Preserve it as a supplemental working artifact and reconcile it to the feature branch before using its atom dispositions in a branch qualification report.

## 9. CI and reproducibility boundary

The latest inspected GitHub Actions run for `4d56be5` was Run `48938988124`. Its Pytest unit job passed. The job list did not include the notation PDF integration suite. The integration test `test_latex_equation_corpus_exports_p1_p2_source_locator_inventory` currently verifies source-to-P1/P2 binding and explicitly asserts all 22 equation cases remain pending independent review; it does not validate semantic recognition accuracy.

Therefore:

- Unit regression evidence exists for the current implementation.
- Current-HEAD M2/M3 end-to-end semantic qualification does not.
- The six imported-LaTeX pages remain source-TeX adjudicated only; the reviewed artifact does not establish the six-page PDF render and P1/P2 correspondence.
- No precision/recall or production accuracy number is reported.

## 10. Final adjudication and exit decision

**M2-03 AI semantic adjudication: complete for all 44 cases, with the case-level holds and source/render limitations recorded.**

**M2 Step 2: not complete.** The current implementation is a lexical/pattern candidate baseline, not the recursive, alternative-preserving, convention-profiled recognizer required by Part 29.

**M3 Step 3: not complete.** The current implementation provides neutral geometry and a narrow fraction/script candidate resolver, but not the family coverage, qualified script attachment or global structural reconstruction required by Part 29.

This is not a request to reopen M2-01/M2-02 or to redesign the architecture. It is the adjudicated result of applying the existing acceptance criteria to the current code and evidence. The next engineering work is the minimal M2/M3 implementation sequence above, with the 44-case ledger frozen as the independent expectation baseline. New semantic expectations require a versioned adjudication change; recognizer output cannot rewrite the oracle.
