# F-01 Semantic Notation Adjudication Review Packet

**Purpose:** obtain human approval of the semantic expectations for the notation corpus. This is a domain review, not an OCR/PyMuPDF or source-address review.

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Baseline commit:** `6c216e69fb46f713eeb7aa515033972685d2848b`  
**Cases:** 44 (22 controlled/adversarial, 16 generated-equation, 6 imported-LaTeX)

## Review boundary

For each case, decide whether the intended notation, structure, grouping, attachment, and ambiguity disposition are correct. Do not approve merely because a draft appears plausible. Correct it where needed.

The 22 controlled-case draft outcomes below are copied from `tests/fixtures/notation_pdf_generator/expected_results.json`; they are **unapproved draft expectations**, not ground truth. The generated-equation and imported-LaTeX cases do not have a human-approved semantic expected parse in this packet.

This packet does not include generated PDF page images. The controlled and generated fixture definitions are in the source files listed below. The six LaTeX cases are in source/page order in `tests/fixtures/notation_recognition_oracle/equation_corpus.tex`. Review the actual compiled PDF rendering as well as the source. A textual description or TeX source alone is not sufficient to approve visual attachment/extent.

## Status values

- `approved`: interpretation and disposition are correct.
- `approved_with_limitations`: core interpretation is correct, but specified limitations must remain.
- `needs_clarification`: evidence is insufficient; additional visual/source/domain evidence is needed.
- `rejected`: draft expectation is materially wrong or case is unsuitable for its stated purpose.

## Required record for each case

Fill in all fields; write `none` where no valid alternative exists.

- **Review status**
- **Correct interpretation / structure** — include grouping, scope, script attachment, operator relationships, etc.
- **Valid alternative readings** — only alternatives genuinely supported by the evidence.
- **Ambiguity rationale / evidence**
- **Limitations / claims that must not be made**
- **Reviewer and review date**

Do not treat absence of a reviewer response as approval.

---

## Part A — Controlled and adversarial cases (22)

These cases include positive examples, negative controls, and intentionally ambiguous examples.

### A01 — `mixed_math_table_layout`
**Family / draft:** mixed layout; `capture_smoke_only` (no semantic expression proposed).  
**Scenario:** prose, positioned glyphs, a fraction-like bar, table-like grid and cell text, overlapping box/text, diagram primitives, image, rotated text, overflow text, and partially off-page content.  
**Review question:** identify which elements are notation and which are prose, table, diagram, or image. Which relationships are actually justified by the layout? What must remain unclassified?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A02 — `fraction_positive`
**Family / draft:** fraction; `recognized`; expression `3/4`.  
**Scenario:** a single horizontal bar with independently positioned numerator `3` and denominator `4`.  
**Review question:** does the bar clearly define numerator 3 over denominator 4? Is `3/4` the correct normalized expression?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A03 — `fraction_competing_bars`
**Family / draft:** fraction; `ambiguous`; no expression.  
**Scenario:** two competing horizontal bars divide the same numerator and denominator.  
**Review question:** do the two bars make the numerator/denominator relationship genuinely ambiguous? Is another reading defensible?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A04 — `underline_negative_control`
**Family / draft:** fraction; `non_notation`.  
**Scenario:** an underline beneath the ordinary prose word “important”.  
**Review question:** confirm this is ordinary underlining rather than a fraction or other mathematical notation.

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A05 — `script_positive`
**Family / draft:** script attachment; `recognized`; expression `x^2`.  
**Scenario:** raised glyph `2` adjacent to base `x`.  
**Review question:** is the raised 2 attached to x as a superscript? Is any alternative plausible?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A06 — `footnote_ambiguous`
**Family / draft:** script attachment; `ambiguous`; no expression.  
**Scenario:** raised numeral `1` after prose (“The value of x is 2”).  
**Review question:** is the raised 1 a footnote marker, exponent, or unresolved from the supplied visual evidence?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A07 — `inline_paragraph_equation`
**Family / draft:** arithmetic relation; `recognized`; `F=ma`; owner `paragraph`.  
**Scenario:** “The force is ” + inline `F = ma` + “, where m is mass.”  
**Review question:** is F=ma the correct inline equation, and does the sentence establish paragraph context?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A08 — `list_item_worked_step`
**Family / draft:** arithmetic relation; `recognized`; `v=d/t`; owner `list_item`.  
**Scenario:** list marker `1.`, prompt “Calculate the speed:”, then `v = d / t`.  
**Review question:** is v=d/t the intended formula, and is the list-item grouping justified?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A09 — `table_cell_equation`
**Family / draft:** quantity relation; `recognized`; `v=d/t`; owner `table_cell`.  
**Scenario:** visible table grid, heading “Quantity”, and equation `v = d / t`.  
**Review question:** is v=d/t the intended cell content? Does the grid support table-cell ownership?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A10 — `operator_precedence`
**Family / draft:** arithmetic precedence; `recognized`; `2+(3×4)=14`.  
**Scenario:** `2 + 3 × 4 = 14`.  
**Review question:** is the implied grouping 2 + (3 × 4) correct, and does the equality follow?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A11 — `radical_positive`
**Family / draft:** radical; `recognized`; `sqrt(x+1)`.  
**Scenario:** radical glyph precedes radicand text `x + 1`.  
**Review question:** does the radical sign/vinculum cover the full x+1 radicand, or only part of it?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A12 — `quantity_unit`
**Family / draft:** quantity-unit; `recognized`; `v=12 m/s`.  
**Scenario:** `v = 12 m/s`.  
**Review question:** is the quantity and compound unit represented correctly? Are spacing or unit conventions material?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A13 — `chemistry_formula`
**Family / draft:** chemical reaction; `recognized_with_profile`; `2H2+O2->2H2O`.  
**Scenario:** `2H2 + O2 -> 2H2O`.  
**Review question:** confirm formula subscripts, coefficients, species, and reaction arrow. Is state/condition information absent or implied?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A14 — `matrix_ambiguous`
**Family / draft:** matrix-array; `ambiguous`; no expression.  
**Scenario:** bracketed two-row arrangement containing `1 0` and `0 1`.  
**Review question:** does this support a matrix interpretation, or could it be an ordinary table/array? What visual evidence decides?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A15 — `centered_text_control`
**Family / draft:** display layout; `non_notation`.  
**Scenario:** centered textbox “Important note”.  
**Review question:** confirm centering alone does not make ordinary prose a display equation.

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A16 — `display_equation`
**Family / draft:** display layout; `recognized`; `F=ma`.  
**Scenario:** centered textbox `F = ma`.  
**Review question:** is this a display equation in the supplied layout, and is the expression complete?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A17 — `minus_sign_negative_control`
**Family / draft:** arithmetic operator; `recognized`; `a-b`.  
**Scenario:** textual expression `a - b`.  
**Review question:** confirm the minus is subtraction, not a geometric fraction bar or unrelated separator.

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A18 — `nested_delimiters`
**Family / draft:** nested delimiters; `recognized`; `(a+(b/c))=d`.  
**Scenario:** `(a + (b / c)) = d`.  
**Review question:** are parentheses and quotient scope correctly represented? Is grouping unambiguous?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A19 — `limit_expression`
**Family / draft:** limit; `recognized`; `lim(x->0) sin(x)/x = 1`.  
**Scenario:** `lim`, lowered condition `x->0`, and body `sin(x) / x = 1`.  
**Review question:** is x→0 correctly attached as the limit condition? Is the body/equality grouping correct?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A20 — `vector_arrow_ambiguous`
**Family / draft:** vector accent; `ambiguous`; no expression.  
**Scenario:** arrow above/near variable `v`, with separate label “direction”.  
**Review question:** does the arrow denote a vector accent on v, a diagram direction marker, or remain ambiguous?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A21 — `checkmark_negative_control`
**Family / draft:** radical; `non_notation`.  
**Scenario:** checkmark beside caption “Correct”.  
**Review question:** confirm the mark is a checkmark, not a radical or mathematical operator.

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

### A22 — `chemistry_charge_script`
**Family / draft:** chemical charge; `recognized_with_profile`; `Fe3+ + SO4^2-`.  
**Scenario:** `Fe` with raised `3+`, plus `SO4` with raised `2-`.  
**Review question:** confirm element symbols, charge attachment, magnitude and sign. Are charges associated with the correct species?

**Your adjudication:**  
- Status:  
- Correct interpretation / structure:  
- Alternatives:  
- Ambiguity rationale:  
- Limitations:  
- Reviewer / date:

---

## Part B — Generated-equation cases (16)

For these cases, the source content below is a guide to what is present in the generated fixture. Review the rendered expression and its actual spatial relationships. No semantic parse is pre-approved here.

### B01 — `algebra_powers_and_precedence`
**Fixture description:** powers, implicit multiplication, additive composition and equality.  
**Source content:** `v = u + 2as`, with separately positioned raised 2s near v and u.  
**Review question:** which base does each raised 2 belong to? Is the intended reading v² = u² + 2as? Check implicit multiplication and precedence.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B02 — `function_application_and_trigonometry`
**Fixture description:** named functions, function powers, argument grouping and application/product convention.  
**Source content:** `F = mg sin(theta)`; `sin(x^2)`, `sin^2(x)`, `(sin x)^2`; `f(x)`, `a(x+1)`, `3 sin x`.  
**Review question:** distinguish sin(x²), (sin x)² and sin²(x); decide where function application/product conventions permit alternatives.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B03 — `stacked_and_nested_fractions`
**Fixture description:** stacked fraction bar, nested numerator and denominator scope.  
**Source content:** numerator `a + 1` over denominator `b / (c + d)`; linear examples `a/b`, `a/(b+c)`, `a/bc`, `a/b/c`.  
**Review question:** confirm bar scope and nesting. Identify linear quotient examples that are ambiguous without grouping conventions.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B04 — `radicals_and_nested_scope`
**Fixture description:** radical sign, vinculum and nested radicand scope.  
**Source content:** drawn radical hook/bar near `a + sqrt(b)`; linear examples `sqrt(x)`, `sqrt(a+b)`, `root_n(x)`.  
**Review question:** determine the drawn radical vinculum extent; distinguish nested radical notation from textual commands.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B05 — `scripts_accents_and_primes`
**Fixture description:** subscripts, superscripts, multi-character bases, primes and compound scripts.  
**Source content:** positioned x with subscript i and superscript 2; `f'(x)`, `f''(x)`, `x_i^2`, `NH4+`; prose footnote control.  
**Review question:** check script attachment/order and distinguish a chemical charge from a prose footnote marker.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B06 — `derivative_operators`
**Fixture description:** ordinary, higher-order and partial derivative syntax.  
**Source content:** `dy/dx = 2x`; `d^2 x / dt^2`; partial f / partial x; `d/dt (m v)`.  
**Review question:** confirm derivative order, numerator/denominator scope, partial derivative meaning and operator application scope.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B07 — `integrals_limits_and_differentials`
**Fixture description:** integral operator, bounds, integrand, function application and differential.  
**Source content:** `INT_0^t a(tau) d tau`; `INT_0^1 sin(x^2) dx`; detached-bound control.  
**Review question:** check bounds attach to the correct integral, integrand extent and differential; do not attach a detached 0 to an unrelated operator.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B08 — `limits_sums_products_and_sequences`
**Fixture description:** limit approach, summation/product bounds, body and sequence notation.  
**Source content:** `lim x->0 sin(x)/x = 1`; `SUM_{i=1}^{n} i^2`; `PROD_{k=1}^{n} (1 + 1/k)`.  
**Review question:** confirm limit condition, summation/product lower and upper bounds, and body scope.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B09 — `vectors_and_vector_calculus`
**Fixture description:** vector products and nested differential operators; arrow accent separately drawn.  
**Source content:** vector v with arrow; grad dot F; curl cross (curl cross A); q(E + v cross B).  
**Review question:** determine arrow attachment; distinguish dot/cross operations and nested grouping. Do not infer physical meaning.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B10 — `matrices_arrays_and_determinants`
**Fixture description:** two-dimensional array enclosure, row/cell structure and determinant expression.  
**Source content:** bracket-like drawn sides around rows `1 0` and `0 1`; `det(A - lambda I) = 0`; `A x = b`.  
**Review question:** confirm matrix enclosure, row/column grouping and determinant expression; distinguish a matrix from loose aligned text.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B11 — `quantities_units_and_uncertainty`
**Fixture description:** compound units, powers, uncertainty and temperature unit.  
**Source content:** `v = 9.8 m/s^2`; `p = 5 kg m/s`; `L = 1.2 +/- 0.1 m`; `T = 20 deg C`.  
**Review question:** check unit grouping/exponents, multiplication between units, uncertainty notation and temperature-unit interpretation.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B12 — `physics_compositional_expressions`
**Fixture description:** compositional physics-style patterns; syntax only, no physical interpretation.  
**Source content:** `v^2 = u^2 + 2as`; `F = m g sin(theta)`; `s = u t + (1/2) a t^2`; `E = m c^2`.  
**Review question:** check notation syntax and grouping only. Do not adjudicate physical-law correctness or dimensional assumptions.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B13 — `chemical_formulae_and_charges`
**Fixture description:** case-sensitive element symbols, grouped formulae, atom counts and ionic charges.  
**Source content:** `H2O`, `NaCl`, `Ca(OH)2`, `NH4+`, `SO4^2-`, `In`, `As`, `CO`, `He`, and prose containing “in” and “as”.  
**Review question:** check element-symbol case, subscripts, group multipliers and charges; distinguish element symbols from ordinary words.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B14 — `chemical_reactions_and_conditions`
**Fixture description:** species, coefficients, reaction arrow, phase labels and condition placement.  
**Source content:** `2H2 + O2 -> 2H2O`; `NaCl(s) -> Na+(aq) + Cl-(aq)`; “heat / catalyst”.  
**Review question:** check species, coefficients, phase labels and reaction arrow; decide whether condition placement is attached or merely adjacent.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B15 — `sets_logic_and_geometry`
**Fixture description:** set membership, quantifiers, logical relations and configured geometry notation.  
**Source content:** `x in A`; `A subset B`; `forall x exists y: P(x,y)`; `P implies Q`; `P iff Q`; angle ABC; AB parallel CD.  
**Review question:** confirm membership/subset, quantifier scope, implication/equivalence and geometry relations.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### B16 — `malformed_incomplete_and_unknown`
**Fixture description:** malformed/incomplete constructs and unsupported notation must remain represented.  
**Source content:** `a +`; `(a + b`; `(a + 1) /`; `x @ y`; incomplete `INT_0^t a(tau`.  
**Review question:** for each, decide whether it is incomplete, malformed, unsupported or still interpretable. State what must remain unresolved rather than guessed.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

---

## Part C — Imported LaTeX cases (6)

Source: `tests/fixtures/notation_recognition_oracle/equation_corpus.tex`. These are the six marked equations in source/page order. Review the compiled PDF visual output as well as the TeX source. The TeX source expresses author intent but does not by itself validate the PDF capture/rendering.

### C01 — `continued_fraction_nested_depth`
**Fixture description:** nested continued fraction with repeated cfrac nodes and terminal ellipsis.  
**Source expression:**
```latex
\cfrac{1}{1 + \cfrac{z^2}{2 + \cfrac{z^2}{3 + \ddots}}}
```
**Review question:** check the three nested denominator levels, repeated z² numerators, and ellipsis indicating continuation.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### C02 — `nested_fraction_composite_derivatives`
**Fixture description:** nested numerator/denominator fractions with partial derivative, Greek symbols and trigonometric function.  
**Source expression:** `Phi(x,y) = [d u/dx + alpha/(beta + gamma sin(kx))] / [1 - 1/(2 - y^2/(1+r^2))]`.  
**Review question:** check outer fraction scope, nested denominator fractions, derivative fraction, and grouping of beta + gamma sin(kx).

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### C03 — `tensor_indices_and_nested_scripts`
**Fixture description:** Greek tensor indices, multi-level subscripts/superscripts, accents, vector and frequency symbols.  
**Source expression:** `T^{mu nu}_{rho sigma}(bold k_i, omega_{n_m}) = sum_{a,b=1}^{N} g-tilde_{ab}^{(2)} ((psi-hat_{i,j}^{k_l}/xi-bar_{m_n}))^{p+q}`.  
**Review question:** check upper/lower tensor indices, nested scripts, accents, vector bolding, sum bounds, and outer exponent.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### C04 — `functional_integral_nested_operators`
**Fixture description:** integral, product, sum, factorial, exponential and derivative notation with nested delimiters.  
**Source expression:** functional integral over phi, product over x, sum over n, factorial denominator, nested power, exponential containing an integral and indexed derivatives.  
**Review question:** check integral bounds, product and sum scope, factorial, nested power, exponential argument, and derivative indices.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### C05 — `block_matrix_and_piecewise_function`
**Fixture description:** block matrix with fractional entries, diagonal/vertical dots, and a piecewise function with displayed sum.  
**Source expression:** `M_ij` equals a three-row block matrix with fraction entries and ellipses; `f(x)` is defined by two cases, a Gaussian-like fraction for x≥0 and an infinite sum for x<0.  
**Review question:** check matrix rows/cells, ellipses, fraction-cell scope, piecewise case alignment and conditions.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

### C06 — `aligned_multiline_field_theory_derivation`
**Fixture description:** aligned multi-line derivation with differential operators, indexed fields, sums and tensor notation.  
**Source expression:** effective Lagrangian with metric tensor, indexed derivatives, potential, sum over k, Dirac-like operator term, field-strength tensor and dual tensor term.  
**Review question:** check alignment/continuation across lines, indexed fields, summation scope, differential indices, and tensor contractions.

**Your adjudication:** status / correct structure / alternatives / ambiguity rationale / limitations / reviewer-date.

---

## Completion checklist

- [ ] All 44 cases have a review status.
- [ ] Each approved/limited case has a confirmed or corrected interpretation.
- [ ] Alternatives are listed, or explicitly marked “none”.
- [ ] Ambiguous/incomplete cases explain why a unique interpretation is not supported.
- [ ] Cases requiring additional visual/source evidence are marked `needs_clarification`.
- [ ] Reviewer identity and review date are present.

## Source files

- `tests/fixtures/notation_pdf_generator/controlled_suite.json`
- `tests/fixtures/notation_pdf_generator/expected_results.json`
- `tests/fixtures/notation_recognition_oracle/generated_equation_suite.json`
- `tests/fixtures/notation_recognition_oracle/equation_corpus.tex`

**Important:** the completed records are the human adjudication input. Implementation may encode and validate your decisions, but must not infer approval from silence or substitute AI-generated expectations for your approval.
