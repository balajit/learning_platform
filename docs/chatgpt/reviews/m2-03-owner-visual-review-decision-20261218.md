# M2-03 — Owner visual-review decision and closure record

**Decision date:** 2026-12-18  
**Branch:** `feat/dev_canonical_model_impl_p4`  
**Scope:** Owner's visual observations supplied in the conversation for the 44-item notation review PDF, including the additional generated algebra example.  
**Decision:** OWNER VISUAL REVIEW RECORDED — DO NOT REOPEN THE SAME VISUAL REVIEW.

## 1. Decision

The owner's observations below are the recorded visual-review outcome for the reviewed examples. This review activity is closed. The project must not ask the owner to inspect these same visuals again or repeat the same visual questions.

The next work is engineering qualification against the actual LaTeX/source fixtures and generated PDF artifacts: source specification, artifact identity and hashes, page accounting, extraction, geometry, source provenance, canonical representation and serialization. If engineering finds a discrepancy, investigate the source, generator, PDF, extraction and evidence ledger. Do not send the owner back through the same visual-review exercise.

This decision does **not** conflate visual appearance with semantic attachment, source binding, parser recognition, canonical owner composition or domain correctness. Those remain distinct engineering claims and must be established from source and machine-verifiable evidence wherever possible. Ask the owner only for a genuinely unresolved domain decision that cannot be determined from those artifacts or from this record.

## 2. Owner observations — recorded without reinterpretation

### Mixed layout: `mixed_math_table_layout` (two pages)

The owner observed:
- “A force is F = ma.”
- `x**2`.
- `a+b` with a whole bar over `c-d`.
- A rectangular greyed box with overlapping word content.
- “TABLE A” with a 2×3 heading, “cell 1”, “cell 2”, followed by two empty rows.
- A picture containing a circle connected to a horizontal line and an inclined line.
- A skewed word.
- On page 2, `v = d/t` rotated 90 degrees.

**Disposition:** retain this case as mixed-layout capture/layout smoke. The observations are the owner's visual account; they do not by themselves prove extraction completeness, primitive correspondence, grouping, reading order, or canonical ownership. The previously recorded P1/P2 gaps remain engineering issues to investigate. Do not reopen visual review to ask what the page looks like.

### Controlled notation observations

| Case | Owner observation | Recorded visual disposition / boundary |
|---|---|---|
| `fraction_positive` | 3 over a bar, 4 below | One fraction bar and vertical numerator/denominator arrangement observed. |
| `fraction_competing_bars` | 35 larger, one bar, 4 as denominator | The reviewed item is described as showing one bar. Do not silently equate this observation with the separate v2 candidate's intended two-bar construction; verify which PDF/hash the engineering artifact represents. No second visual review. |
| `underline_negative_control` | “important” is underlined | Underline appearance observed; this is a prose-emphasis negative control, not notation recognition. |
| `script_positive` | `x**2` | Raised 2 appearance observed. Attachment to x remains a structural/source-evidence claim, not established solely by this note. |
| `footnote_ambiguous` | Raised 1 is visually present | Raised placement is confirmed. Its semantic role/attachment remains unresolved; do not reinterpret it as an exponent or footnote without evidence. |
| `inline_paragraph_equation` | Text, equation, then text | Mixed paragraph/equation appearance observed. |
| `list_item_worked_step` | List item with a formula | List-item/formula appearance observed. |
| `table_cell_equation` | Equation is inside a table cell | Table-cell placement observed. |
| `operator_precedence` | `2 + 3 × 4 = 14` | Expression appearance observed; precedence interpretation remains a parser/semantic qualification. |
| `radical_positive` | `sqrt(x+1)` uses an actual radical symbol | Radical glyph and radicand-like layout observed; radical-bar scope must be established from source geometry. |
| `quantity_unit` | `v = 12 m/s` | Quantity/unit appearance observed; unit interpretation remains a domain/parser claim. |
| `chemistry_formula` | Subscripts appear properly in `2H2 + O2 -> 2H2O` | Owner confirms the intended subscript appearance in the reviewed PDF. Treat this as a visual observation; keep chemistry-specific semantics and source/P1/P2 correspondence separate. |
| `matrix_ambiguous` | Square brackets look ugly but cover both rows | Bracket enclosure of both rows is visually confirmed, despite poor aesthetics. This does not by itself qualify matrix recognition, source binding or canonical matrix structure. |
| `centered_text_control` | “Important note” is centered | Centered prose appearance observed; negative control remains non-notation. |
| `display_equation` | `F = ma` | Display-equation appearance observed; physical meaning is not inferred. |
| `minus_sign_negative_control` | `a - b` | Minus-sign appearance observed. |
| `nested_delimiters` | `(a + (b/c)) = d` | Nested-delimiter appearance observed. |
| `limit_expression` | `lim`, condition `x -> 0`, then `sin(x)/x = 1` | Limit-condition layout observed; operator scope remains a structural/parser claim. |
| `vector_arrow_ambiguous` | Arrow is above `v` | Above-letter arrow appearance observed. Attachment and distinction from a nearby diagram annotation remain source/geometry claims. |
| `checkmark_negative_control` | Check mark beside “correct” | Checkmark/control appearance observed; not notation. |
| `chemistry_charge_script` | 4 is subscript; 3+ and 2− are superscripts | All three relative placements are owner-confirmed. Chemistry semantics, glyph binding and canonical attachment remain separate. |

### Generated equation observation

| Case | Owner observation | Recorded visual disposition / boundary |
|---|---|---|
| `algebra_powers_and_precedence` | Squares are visible, but `u` does not have a square; the raised mark sits above the `+` | Record the observed placement exactly. This indicates the reviewed rendering does not visually support attaching that raised mark to `u`. Do not silently normalize it to `u²`; inspect the LaTeX source and generated PDF to determine whether this is a fixture/generator defect. No repeat visual review. |

## 3. Closed review versus open engineering work

**Closed:** owner visual inspection of the examples described above. The observations are not to be requested again.

**Still required as engineering work:**
1. Identify the exact PDF, page and source fixture/hash corresponding to every reviewed case; reconcile the one-bar description for `fraction_competing_bars` with the separately documented v2 two-bar candidate.
2. Compare the LaTeX/generator inputs with rendered PDF output, especially the algebra raised mark described as sitting above `+`.
3. Verify page counts, case ordering, page-to-case mapping, and that all 44 intended items are present.
4. Run extraction and inspect text, spans, glyphs, drawings, images, rotation, clipping and geometry against the source.
5. Verify P1/P2 evidence identity and source correspondence; preserve unsupported or ambiguous evidence rather than inventing bindings.
6. Verify canonical structures and owner paths independently of visual appearance.
7. Run the applicable integration and serialization/reload qualification and record exact commands, commit, artifacts and results.

No result in this visual-review record grants semantic gold, recognizer accuracy, P1/P2 acceptance, canonical owner-path qualification, or M2-03 closure.

## 4. No-reopen rule

Do not reopen this visual review because a later test, parser, mapper or canonical model has a failure. First localize the failure to source specification, fixture generation, PDF rendering, extraction, geometry, provenance, recognition, owner composition or serialization. Reuse the observations in this record as the owner visual baseline.

A new owner question is justified only if the source/artifacts leave a genuinely domain-semantic choice undecidable. It must be a new, narrowly stated decision, not a request to repeat visual inspection.

