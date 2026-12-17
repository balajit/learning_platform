# F-01: Independent notation review

## What I need you to do

Look at each example and answer one simple question:

**Does the example mean what the current expected result says it means?**

If yes, say so. If not, give the better reading. If the page does not make the meaning clear, say **ambiguous**. Do not guess.

This is a review of the *meaning and grouping of notation*—not a review of OCR quality, PDF coordinates, or the software implementation.

## Important limits

- The 22 controlled cases have draft expected results in `tests/fixtures/notation_pdf_generator/expected_results.json`. They are proposals to check, not ground truth.
- The 16 generated cases and 6 LaTeX cases do not have approved semantic answers.
- The source fixtures describe what was generated. They are not a substitute for seeing the rendered page.
- **The PDFs/page images are not embedded in this packet.** If you cannot access the rendered PDFs, do not make a visual judgment about script attachment, fraction-bar extent, radical extent, matrix enclosure, or similar spatial relationships. Mark those cases as needing visual evidence.
- This is an independent AI review. Your output is a recommendation for the project owner to assess; it is not human/domain approval.

## How to return the review

Use the companion CSV, one row per case. Keep each answer short:

1. **Recommendation:** `supports_draft`, `suggests_correction`, `ambiguous`, or `insufficient_visual_evidence`.
2. **Suggested reading:** write the expression or describe the structure in plain language.
3. **Other plausible readings:** write `none` if there are none.
4. **Reason:** one or two sentences referring to the visible evidence.
5. **Limitation:** what should not be inferred.
6. **Confidence:** high, medium, or low.

Do not mark anything “approved”. Final acceptance belongs to the project owner.

---

## A. Controlled examples (22)

For these, compare the draft result below with the rendered example. The draft is copied from the existing expected-results fixture.

| Case | What to check | Current draft result |
|---|---|---|
| `mixed_math_table_layout` | Mixed prose, equation-like text, raised glyph, fraction-like layout, table, overlap, diagram/image, rotation and clipping. Identify only relationships the page supports. | Capture/observation test only; no semantic answer. |
| `fraction_positive` | Is 3 above 4 with one fraction bar? | Recognized: `3/4`. |
| `fraction_competing_bars` | Two bars compete for the same numerator/denominator. | Ambiguous. |
| `underline_negative_control` | Underlined word “important”. Is it just prose emphasis? | Not notation. |
| `script_positive` | Is the raised 2 attached to x? | Recognized: `x^2`. |
| `footnote_ambiguous` | Raised 1 after “The value of x is 2”. Exponent or footnote? | Ambiguous. |
| `inline_paragraph_equation` | Equation inside “The force is …, where m is mass.” | Recognized: `F=ma`; paragraph context. |
| `list_item_worked_step` | Formula after “1. Calculate the speed:”. | Recognized: `v=d/t`; list-item context. |
| `table_cell_equation` | Formula inside a visible table cell. | Recognized: `v=d/t`; table-cell context. |
| `operator_precedence` | `2 + 3 × 4 = 14`; check grouping and equality. | Recognized: `2+(3×4)=14`. |
| `radical_positive` | Does the radical cover all of `x+1`? | Recognized: `sqrt(x+1)`. |
| `quantity_unit` | Quantity and compound unit in `v = 12 m/s`. | Recognized: `v=12 m/s`. |
| `chemistry_formula` | Coefficients, subscripts and reaction arrow in `2H2 + O2 -> 2H2O`. | Recognized with chemistry profile. |
| `matrix_ambiguous` | Brackets around two rows: `1 0` and `0 1`. | Ambiguous. |
| `centered_text_control` | Centered words “Important note”. | Not notation. |
| `display_equation` | Centered `F = ma`. | Recognized: `F=ma`. |
| `minus_sign_negative_control` | `a - b`; subtraction or geometric bar? | Recognized: `a-b`. |
| `nested_delimiters` | `(a + (b / c)) = d`; check nested grouping. | Recognized: `(a+(b/c))=d`. |
| `limit_expression` | `lim` with lowered `x -> 0`, followed by `sin(x)/x = 1`. | Recognized with limit condition. |
| `vector_arrow_ambiguous` | Arrow near v and separate “direction” label. Vector accent or diagram annotation? | Ambiguous. |
| `checkmark_negative_control` | Checkmark beside “Correct”. | Not notation. |
| `chemistry_charge_script` | Raised charges on Fe and SO4. Check which species each charge belongs to. | Recognized with chemistry profile: `Fe3+ + SO4^2-`. |

## B. Generated equation examples (16)

These cases have no approved expected parse. Check the actual rendered layout, not just the text below.

| Case | What to check |
|---|---|
| `algebra_powers_and_precedence` | Two raised 2s positioned near `v = u + 2as`. Which base does each attach to? |
| `function_application_and_trigonometry` | Distinguish `sin(x^2)`, `sin^2(x)`, `(sin x)^2`; check `f(x)`, `a(x+1)`, and `3 sin x`. |
| `stacked_and_nested_fractions` | Fraction with numerator `a+1` and denominator `b/(c+d)`; compare linear forms `a/b`, `a/(b+c)`, `a/bc`, `a/b/c`. |
| `radicals_and_nested_scope` | Check the drawn radical bar over `a + sqrt(b)`; compare simple and nested radical forms. |
| `scripts_accents_and_primes` | Check subscript i and superscript 2 on x, primes, compound scripts, chemical charge and prose footnote. |
| `derivative_operators` | Check `dy/dx`, `d^2x/dt^2`, partial f/partial x, and the scope of `d/dt (mv)`. |
| `integrals_limits_and_differentials` | Check integral bounds, integrand, differential and a deliberately detached bound. |
| `limits_sums_products_and_sequences` | Check limit approach, sum/product bounds and the expression each operator applies to. |
| `vectors_and_vector_calculus` | Check arrow attachment, dot/cross products and nested curl expression grouping. |
| `matrices_arrays_and_determinants` | Check bracket enclosure, rows/columns, determinant expression and `Ax=b`. |
| `quantities_units_and_uncertainty` | Check compound units, exponents, multiplication, uncertainty and temperature notation. |
| `physics_compositional_expressions` | Check syntax/grouping only for four physics-style expressions. Do not assess physical correctness. |
| `chemical_formulae_and_charges` | Check case-sensitive element symbols, subscripts, group multipliers, charges, and words that resemble symbols. |
| `chemical_reactions_and_conditions` | Check coefficients, species, phase labels, reaction arrows and whether “heat / catalyst” is attached or merely nearby. |
| `sets_logic_and_geometry` | Check membership, subset, quantifier scope, implication, equivalence, angle and parallel notation. |
| `malformed_incomplete_and_unknown` | Classify `a+`, unmatched parentheses, incomplete fraction, `x @ y`, and truncated integral. Do not repair missing content by guessing. |

## C. Imported LaTeX examples (6)

Source: `tests/fixtures/notation_recognition_oracle/equation_corpus.tex`. These are the six equations in source/page order. Check the compiled PDF rendering too.

| Case | What to check |
|---|---|
| `continued_fraction_nested_depth` | Nested continued fraction: levels, numerator/denominator scope, and terminal ellipsis. |
| `nested_fraction_composite_derivatives` | Outer fraction, nested fractions, partial derivative and scope of `beta + gamma sin(kx)`. |
| `tensor_indices_and_nested_scripts` | Upper/lower tensor indices, nested scripts, accents, vector/frequency symbols, sum bounds and outer exponent. |
| `functional_integral_nested_operators` | Integral bounds, product and sum scope, factorial, nested power, exponential argument and indexed derivatives. |
| `block_matrix_and_piecewise_function` | Matrix rows/cells and ellipses; piecewise cases, fraction scope and conditions. |
| `aligned_multiline_field_theory_derivation` | Alignment across lines, indexed fields, sum scope, derivative indices and tensor terms. |

## Source files

- `tests/fixtures/notation_pdf_generator/controlled_suite.json`
- `tests/fixtures/notation_pdf_generator/expected_results.json`
- `tests/fixtures/notation_recognition_oracle/generated_equation_suite.json`
- `tests/fixtures/notation_recognition_oracle/equation_corpus.tex`

**Bottom line:** tell us what each example shows, what else it could reasonably mean, and where the evidence is not enough. Please do not turn a plausible guess into a definitive parse.
