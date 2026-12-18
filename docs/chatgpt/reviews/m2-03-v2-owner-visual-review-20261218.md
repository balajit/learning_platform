# M2-03 owner-correction v2 — visual review record

**Review date:** 2026-12-18  
**Branch:** `feat/dev_canonical_model_impl_p4`  
**Candidate suite:** `controlled_suite_v2_candidate.json`  
**Scope:** visual correction review only; this is not semantic parser gold and does not qualify P1/P2 or canonical ownership.

## Why this packet is organized by page

Each page in the companion PDF contains exactly one candidate case. The page states:
1. the visual defect being corrected from v1;
2. the specific visual feature to inspect;
3. the owner's recorded disposition, if supplied;
4. what that disposition establishes; and
5. what remains outside the decision.

Do not interpret the packet as asking for a general review of the whole page or for approval of parser output.

## Page 1 — `fraction_competing_bars`

**Visual target:** the numerator `35` and denominator `4` are separated by two distinct horizontal bars, one above the other.

**V1 defect being corrected:** the original fixture did not actually depict two competing fraction bars.

**Owner visual disposition (recorded 2026-12-18):** **ACCEPTED AS VISUAL CORRECTION — two bars are now present.**

**What this establishes:** the v2 drawing addresses the specific fixture-construction defect: the rendered candidate visibly contains two separate bars.

**What it does not establish:** which bar the recognizer should select; whether the intended parse is `35/4`, a nested/stacked fraction, or another structure; recognition accuracy; P1/P2 correspondence; or canonical owner qualification. Those require separate evidence and adjudication.

**Remaining work:** verify source bindings for both line primitives and independently qualify the recognizer's treatment of the competing boundaries.

## Page 2 — `vector_arrow_ambiguous`

**Visual target:** a short arrow accent is positioned immediately above the letter `v`; the arrow is represented by a shaft and two head strokes. The word `direction` is a separate nearby label.

**V1 defect being corrected:** the earlier mark did not visually read as a vector accent; its arrow was too large / poorly positioned.

**Owner visual disposition (recorded 2026-12-18):** **ACCEPTED AS VISUAL CORRECTION — it looks like a vector.**

**What this establishes:** the v2 rendering addresses the owner's stated visual objection and is suitable to proceed as a vector-accent candidate.

**What it does not establish:** that the parser has recognized a vector, that the arrow is attached to `v` in the canonical model, or that the nearby word `direction` belongs to the vector expression. Those are separate structural/semantic and owner-context claims.

**Remaining work:** verify bindings for the arrow shaft/head primitives and the `v` glyph; then test that the notation attachment is proposed from qualified geometry and preserved as source-addressed structure.

## Page 3 — `chemistry_charge_script`

**Visual target:** `Fe` with raised `3+`, followed by `+`, then `SO` with lowered `4` and raised `2-`. In conventional compact notation this is visually represented as `Fe³⁺ + SO₄²⁻`.

**V1 defect being corrected:** the sulfate `4` must be a subscript; the v2 candidate also splits the charge characters into individually source-addressable glyphs.

**Observed visual disposition (recorded 2026-12-18):** the sulfate `4` is already rendered as a subscript relative to `SO`. **SUBSCRIPT PLACEMENT CONFIRMED.** This is a visual observation, not a chemistry-semantic or parser qualification.

**Still awaiting visual disposition:** whether `3+` is correctly raised relative to `Fe`, and whether `2-` is correctly raised relative to `SO₄`. The review question is limited to those two superscript placements; do not ask the owner to re-confirm the subscript `4`.

**Do not adjudicate here:** chemical validity, oxidation state, charge balance, reaction semantics, or parser correctness. This is a visual script-placement and source-addressability review.

**Current status:** partially visually reviewed — subscript `4` confirmed; the two charge superscript placements remain open.

**Remaining work:** verify each glyph's P1/P2 binding and qualify superscript/subscript attachment independently.

## Consolidated disposition

| Case | Owner visual disposition | What is approved | What remains open |
|---|---|---|---|
| `fraction_competing_bars` | Accepted as visual correction | Two distinct bars are visibly present | Primitive binding; boundary selection; recognition; owner context |
| `vector_arrow_ambiguous` | Accepted as visual correction | Arrow accent now looks like a vector | Primitive/glyph binding; attachment to `v`; recognition; owner context |
| `chemistry_charge_script` | Partially visually reviewed | Sulfate `4` is a subscript; confirmed | Confirm `3+` and `2-` superscript placements; glyph binding; attachment; semantic qualification |

## Qualification boundary

All three remain **v2 candidates**, not promoted fixtures. Owner visual approval is deliberately narrower than:
- exact P1/P2 source correspondence;
- a canonical owner path;
- independent semantic expected results;
- recognizer acceptance or accuracy; and
- held-out qualification.

The source definitions and v1 fixtures remain unchanged. Do not silently turn a visual disposition into an expected parser result.
