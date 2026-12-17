# M0 22-case human adjudication — owner findings

**Scope:** Original M0 generated-PDF suite only (22 cases).  
**Authority:** These are the project owner's review findings, recorded verbatim in substance. They supersede any conflicting AI-generated recommendation in the earlier adjudication packet.  
**Disposition:** 7 cases have reported issues; the other 15 cases are reported working. No changes to the source fixtures or expected outcomes are implied by this record.

## Reported issues

| Case ID | Owner finding | Issue classification |
|---|---|---|
| `mixed_math_table_layout` | "crapped out" | Failed case; exact failure details not yet specified. |
| `fraction_competing_bars` | The input itself is wrong, not the math. | Input/fixture construction defect. |
| `footnote_ambiguous` | Input is clear but result is ambiguous. | Recognition/result defect; expected ambiguity is challenged. |
| `chemistry_formula` | The input is wrong. Owner cited: `2H2 + O2 -> 2H2O`. | Input/fixture construction defect. Preserve the cited expression exactly; do not silently reinterpret the finding. |
| `matrix_ambiguous` | The matrix bars are wrong in the input; visual evidence matches the input. | Input/fixture construction defect; observed output is consistent with the defective input. |
| `vector_arrow_ambiguous` | Input does not look like a vector. The arrow should be small and positioned just above the letter `v`, not rendered as a large arrow. | Input/fixture construction defect (vector-accent geometry). |
| `chemistry_charge_script` | The input is wrong: in `SO4`, the `4` shall be a subscript. | Input/fixture construction defect (chemical subscript placement). |

## Cases reported working

The owner reports that the remaining 15 cases are working:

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

## Follow-up handling

1. Treat the seven rows above as the authoritative issue list for this review.
2. Do not count an input/fixture defect as a recognition-engine defect unless a corrected input still reproduces the failure.
3. Keep the original PDFs and original expected outcomes unchanged until a separate fixture-correction change is reviewed.
4. For `mixed_math_table_layout`, capture the actual failure mode before assigning a more specific root cause.
5. The owner has not yet requested implementation changes; this file records adjudication findings only.
