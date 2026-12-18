# M2-03 owner-correction v2 candidate suite

**Status: draft visual/source-addressing candidates only. Not accepted fixtures and not semantic gold.**

This separate suite preserves every v1 fixture and changes only three cases where the owner decision record gives an actionable correction:

- `fraction_competing_bars`: adds a second distinct bar so the input actually presents competing fraction boundaries.
- `vector_arrow_ambiguous`: replaces the repeated-segment polyline with three distinct line primitives and shortens the arrow accent above `v`.
- `chemistry_charge_script`: keeps the intended `Fe³⁺ + SO₄²⁻` appearance but splits `3+` and `2-` into individual glyph characters so each source position can be addressed independently; `4` remains a subscript.

The candidate suite does not define approved semantic expected results. It does not modify the v1 suite, expected results, source-evidence baseline, parser, or production behavior.

Two owner-invalidated v1 fixtures remain blocked on more precise visual specifications: `chemistry_formula` and `matrix_ambiguous`. The two owner-open cases remain `mixed_math_table_layout` (capture/layout smoke; current P1/P2 gaps are documented) and `footnote_ambiguous` (intended interpretation of raised `1` is not recorded).

Review the generated PDFs before any candidate is promoted to `tests/fixtures`, assigned an expected outcome, or admitted to strict P1/P2 qualification.