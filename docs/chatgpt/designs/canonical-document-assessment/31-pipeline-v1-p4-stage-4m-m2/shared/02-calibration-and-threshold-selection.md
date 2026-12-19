<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# Calibration, uncertainty, and policy activation

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

<a id="src-b0041"></a>
<!-- SOURCE_BLOCK_START id="B0041" sha256="e76ca7ec3a3e16a6eb37166c7b4540e6afe21f8c18dd1168f93237dc0a88d7fc" -->
#### 5.5.7 Deterministic offline threshold-selection algorithm

Implement the calibration tool as a deterministic, interpretable threshold search; do not train a black-box classifier and do not fit thresholds at runtime.

**Input row:** one independently adjudicated structure hypothesis with `document_id`, page, owner path/type, `structure_family_id`, `font_profile_ids` (base and child separately), exact font-face keys, production/construct ID, font-size cohort ID, writing mode/direction, policy-feature version, normalized feature values and uncertainty intervals, ground-truth label (`positive`, `negative`, `ambiguous`), reviewer/adjudication ID and source-reference digest. Exclude `unreviewed`, AI-provisional and source-unbound rows from the labeled set. Group split by document ID before threshold search. Only same-font pairs whose base and child resolve to the same exact profile are eligible for a single-font threshold set; mixed-font pairs remain on the default/unqualified path unless a separate ordered font-profile-pair threshold set is defined and independently qualified.

**Candidate thresholds:** for each rule feature, sort unique finite development-set values. Candidate cut points are the midpoints between adjacent unique values plus the two open-ended boundary regions. For a two-sided acceptance interval, enumerate all ordered pairs `lower <= upper` from that cut-point set. For a rule with multiple independent features, enumerate the Cartesian product only when the rule declares at most three calibrated dimensions; otherwise the rule remains manually specified/evidence-only until a smaller interpretable rule is defined. No candidate grid is derived from held-out data.

**Search bounds are mandatory; the three-feature limit alone is not a computational bound.** Add a frozen PolicyQualificationBudget to the policy template with required positive fields max_unique_values_per_feature, max_threshold_combinations, max_sample_evaluations and max_wall_seconds. No defaults are supplied; the policy owner/CI profile must approve them. Before evaluating any threshold, compute the exact planned work using integer arithmetic: for a feature with m candidate cut regions, a two-sided interval has m*(m+1)/2 possible (lower,upper) pairs; a one-sided threshold has m possibilities; the rule's planned threshold combinations are the product across features; planned sample evaluations are combinations × development-row count. If any per-feature unique-value count, combination count, sample-evaluation count or wall-time budget is exceeded, stop and emit search_budget_exceeded with planned/allowed counts; do not downsample, coarsen, silently prune, or emit a qualified policy. The report may include partial diagnostic counts but the policy output is absent. This is an engineering-compute budget, not a semantic threshold.

**Exact three-way interval semantics:** for a closed acceptance interval [L,U] and a measured uncertainty interval [lo,hi], accept that feature only when lo >= L and hi <= U; reject that feature only when hi < L or lo > U; otherwise the feature is ambiguous. For a one-sided interval use the corresponding single boundary. A multi-feature rule accepts only when every required feature accepts; it rejects only when at least one required feature rejects and no alternative structure remains compatible; otherwise it is ambiguous. Store rejection regions as the open complement of the acceptance region; equality at L/U is accepted only when the full uncertainty interval is contained in the closed acceptance interval. Missing or unqualified features are ambiguous, never silently dropped.

**Three-way prediction:** after structural hard constraints:
- `accept` only when every measured uncertainty interval is fully inside the qualified family acceptance region;
- `reject` only when at least one required feature interval is fully outside a qualified reject region and no alternative hypothesis remains compatible;
- otherwise `ambiguous` (including intervals that cross a threshold, missing features, competing alternatives or unqualified policy).

Do not use the threshold to remove candidates from enumeration. The threshold acts only after the full bounded candidate set exists.

**Selection:** the policy manifest must declare false-positive cost, false-negative cost, ambiguity cost, minimum positive/negative sample counts, maximum false-positive rate, minimum recall/precision target and confidence level before the development search. Select the deterministic candidate minimizing `C_FP*FP + C_FN*FN + C_A*AMBIGUOUS` subject to the predeclared rate/recall/precision constraints. Tie-break by lower false-positive count, then higher recall, then narrower acceptance interval, then lexicographic threshold values. If no candidate meets every constraint, emit no qualified threshold. Do not invent cost/target/sample-count values in code; the policy owner must approve them in the manifest.
Implement the offline runner as `scripts/qualify_notation_policy.py` using the same pure feature/evaluator functions from `specialists/notation_policy.py`. CLI contract:
```text
uv run python scripts/qualify_notation_policy.py \
  --dataset-manifest PATH \
  --labels PATH \
  --policy-template PATH \
  --output-report PATH \
  --output-policy PATH
```
The dataset manifest freezes source document IDs, page/P1/P2/source-reference digests, construct family, ordered font profiles, provider/capture versions, feature schema, and document-level train/development/holdout assignment. The labels file contains source-bound reviewer decisions and adjudication IDs. The policy template contains approved costs, constraints, minimum counts and confidence level. The runner always writes a report; it writes a qualified policy only when every held-out constraint passes. If it fails, `--output-policy` is not created and the report records why. The current M2-03 provisional packet is rejected by input validation because it lacks accepted semantic labels/owner paths; it cannot be passed through with an override flag.

**Held-out check:** evaluate the selected rule once on source documents excluded from training/development. Compute precision/recall/F1, false-positive/false-negative/ambiguity rates and document-cluster bootstrap confidence intervals. If any predeclared target fails or the confidence interval crosses the unacceptable bound, mark the family rule `not_qualified`; do not retune on the held-out set. A new policy version and new holdout are required after any change.

**Runtime use:** runtime calibration computes only source-addressed page/owner scales, cohort counts, median/MAD, feature values and uncertainty statuses. It loads an immutable qualified policy by exact family/version/digest and evaluates it. It never updates cut points, costs, labels or policy artifacts. Default/unknown family and every unqualified rule remain evidence-only.

<!-- SOURCE_BLOCK_END id="B0041" -->

<a id="src-b0042"></a>
<!-- SOURCE_BLOCK_START id="B0042" sha256="b47d60d2d35abd297342d42c1924ec68bb91de52d825ede0f51c08a3ad5484a0" -->
#### 5.5.8 Measurement uncertainty versus cohort variability

Do not call MAD or the spread of ordinary glyphs a provider measurement-error bound. They describe cohort variability. The current PyMuPDF capture contract supplies coordinates but no declared per-character physical error bound.

Use three distinct fields:
- `cohort_dispersion`: median/MAD/count/min/max of source-addressed ordinary glyph extents or baseline anchors. Descriptive only.
- `numeric_interval`: floating-point computation/serialization bound around a derived feature. Compute `epsilon = 64 * machine_epsilon * max(1, max_abs_input_coordinate)`; propagate through projections and the inverse glyph-quad basis using its condition number. If the basis is ill-conditioned or any input is non-finite, the interval is unavailable.
- `provider_error_model`: one of `unqualified`, `bounded_provider_error`, `provider_point_estimate_qualified`. The present capture provider defaults to `unqualified`; it supplies no physical error bound.

A family rule may use `bounded_provider_error` only when the capture provider explicitly supplies a documented bound. It may use `provider_point_estimate_qualified` only after the offline held-out qualification in 5.5.4/5.5.7 is passed for the exact PyMuPDF/MuPDF version, capture profile, feature implementation and family. That policy must bind those exact versions. If any version/profile/feature digest changes, the rule becomes unqualified. A point estimate plus numeric interval is never enough by itself.

The evaluator accepts only when the feature's numeric interval is wholly inside the qualified rule region **and** the policy's provider-error model is qualified. If provider error is unqualified, the hypothesis remains unresolved regardless of how far the point estimate lies from the threshold. MAD remains a scale/variability descriptor and is never substituted for provider error. This keeps current implementation evidence-only while providing a deterministic path to later qualification.

<!-- SOURCE_BLOCK_END id="B0042" -->

<a id="src-b0043"></a>
<!-- SOURCE_BLOCK_START id="B0043" sha256="d912348fc6e6af5dc71bcc5aae4c3052143dbaeb288641ba053ff52bc1b8f83f" -->
#### 5.5.9 Family-policy activation matrix

The policy layer adjudicates measured geometry only. It does not replace grammar, source ownership, symbol registries or SD-06/SD-07 structural validators. The registry must have a deterministic entry for every structure_family_id observed in the current grammar; unknown IDs use DefaultMathFamilyPolicy and return unknown for numeric decisions. The following activation state is binding for this increment:

| Structure family / construct | Policy selection | Initial decision authority | What may be accepted now | What remains prohibited/unqualified |
|---|---|---|---|---|
| scripts / script_cluster | ScriptMathFamilyPolicy | Explicit marker/Unicode lexical role plus source-order grammar; geometry qualification deferred by M1-B | Explicit ^/_ and homogeneous Unicode super/subscript role only when grammar and owner-scoped prerequisites identify one base without geometry | No geometric script/base attachment, no 0.5 threshold, no inferred exponent/index/charge/isotope from raised/lowered ASCII |
| fractions | FractionMathFamilyPolicy | Source-addressed bar + numerator/denominator component hypotheses + independent family labels | Generic division remains grammar; fraction candidates/alternatives retained | No aspect-ratio, centerline, overlap, gap or symmetry cutoff may accept/reject until independently qualified |
| radicals | RadicalMathFamilyPolicy | Radical sign/vinculum/radicand/index source evidence + SD-06/SD-07 validators | Radical glyph and all radicand/index alternatives retained | No fixed weld distance or nearest-radicand acceptance until independent labels |
| accents | AccentMathFamilyPolicy | Native path/Unicode combining-mark evidence + exact base candidate | Accent candidates retained with all possible bases | No nearest-overlap accent assignment or generic vector-shape-to-accent promotion |
| large operators / integral application | LargeOperatorMathFamilyPolicy | Explicit operator marker, operator-relative role map, complete body/bounds/differential children | Explicit integral/large-operator grammar components retained | No inferred limit/body role from nearest text; no numeric attachment threshold until independent labels |
| arrays / matrices | DefaultMathFamilyPolicy plus sd07.array_membership | Exact delimiters, parsed entry roots, RowHypothesis/row-column membership | Tuple/array/matrix hypotheses when the structural validator is satisfied | No matrix label from a two-item comma pair; no ragged-array padding; no geometry-only row/column acceptance |
| systems | DefaultMathFamilyPolicy plus sd07.system_membership | Exact relation children, separators, brace/scope evidence | Braced systems with complete relation children and satisfied membership | Unbraced comma relations remain ambiguous without explicit system scope |
| sequences / n-ary expressions | DefaultMathFamilyPolicy plus sd07.sequence_structure | Ordered term roots and exact ellipsis/separator evidence | Explicit sequence grammar candidates | No sequence classification from prose commas or ellipsis alone |
| quantities / units | DefaultMathFamilyPolicy plus the existing versioned unit registry | Exact lexical unit candidate and quantity grammar | Source-backed Quantity/UnitExpression structures, including °C | No unit conversion, dimensional inference or unsupported unit expansion |
| chemical formula / reaction | DefaultMathFamilyPolicy plus chemical SD-06 validators and sd07.reaction_condition_attachment | Exact shared element/arrow registry, source-order formula grammar, atom-count/charge/isotope/group validators | Element symbols, simple/nested formula groups, coefficients, phases, charge/isotope candidates when the relevant validators pass; reaction sides/arrow | Hydrate-dot syntax and baseline ASCII charge interpretation remain deferred per Part 24 §27.6. Reaction-condition/catalyst attachment remains candidate-only unless the arrow-relative owner/geometry validator and CHEM-01 source-bound labels qualify it |
| physics_style_pattern | DefaultMathFamilyPolicy plus m2.phy01.pattern_adjudication | Exact PhysicsPatternRule and owner adjudication | Generic equation/relation remains accepted; physics pattern is retained as conditional candidate | No F=ma or v²=u²+2as physics semantic label until PHY-01 mismatch is resolved and held-out qualification passes |
| calculus / differential / vector_calculus | DefaultMathFamilyPolicy plus existing operator-limit/differential validators | Explicit integral, derivative, differential and vector operator tokens with source-bound child roles | Grammar structures when all declared prerequisites pass | No geometry-only calculus/physics promotion or inference of display mode |
| functions / sets_logic / relation / equation / geometry / algebra | DefaultMathFamilyPolicy plus exact grammar admission | Explicit grammar production and source-complete child roots | Generic mathematical syntax and relations | No family label inferred merely from descendant labels; no empirical numeric threshold without independent family labels |

Only the five geometry families (script, fraction, radical, accent, large operator) receive dedicated construct-policy implementations in this increment. Script geometry remains disabled for semantic adjudication by M1-B. Fraction/radical/accent/large-operator policies initially expose measured features and candidate/rejection intervals as unqualified; no threshold is active. All other families use DefaultMathFamilyPolicy plus their exact grammar/structural validators. The chemistry reaction-condition role and physics-style pattern gate are separate explicit prerequisites above, not additional numeric calibration families.

MathPolicyCalibrator accepts only a family/rule whose activation state is eligible and whose calibration corpus has independent source-bound labels. It must refuse M1-B script geometry and M2-02 PHY-01 physics-style rules while their gates are deferred; it must not produce even a proposed threshold set for them. It must also refuse rules for which the corpus contains no labeled positive and negative examples or whose search budget is incomplete. The current 44-case M2-03 packet is not qualified semantic gold and cannot activate any geometry threshold.

<!-- SOURCE_BLOCK_END id="B0043" -->
