<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# Family policy and numeric threshold design

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

<a id="src-b0025"></a>
<!-- SOURCE_BLOCK_START id="B0025" sha256="861fd3d25ec4c234c95f88885914aed2ea1a950d7b24f8edb4f3ac28306b9dfa" -->
## 5. Numeric threshold adjudication register

Sections 5.1–5.3 are normative for the entire register. Existing absolute script tolerance is baseline-only; remove its production decision effect in M2-C. Every empirical feature must have a stable rule ID and runtime adjudication reference. OCR rows are excluded, not deferred acceptance criteria for M2.

No proposed empirical cutoff is approved by this review. Qualification requires a declared operand/unit, applicability profile, independently labeled positive and negative cases, boundary tests, held-out validation, operating-point rationale and explicit fallback. A measured font constant is not a classifier threshold.

| Proposal / value | Mathematical issue | Disposition and qualification experiment |
|---|---|---|
| Existing script .5 page units | scale-variant, conflates three grouping tasks | retain provisional only; sweep separately for baseline, same level, nested distinction across affine transforms; [G06](../gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013) |
| Earlier .08 em | normalization does not establish class separation | reject universal gate; compare candidate recall against pair-local intervals |
| Script scale ratio <1 | same-size scripts and style overrides | soft feature; include equal/larger scripts and small baseline text |
| Accent overlap >=50% | denominator unspecified; narrow accents and wide bases | define overlap/base, overlap/accent and IoU separately; sweep by accent type, compare nearest and composite alternatives |
| Accent clearance .05–.35 em | ink vs metric box, negative/zero gaps possible | soft signed clearance; measure across glyph/engine/mark profiles |
| Overline >=2 glyphs | count does not establish semantics | reject semantic rule; test single glyph conjugate/mean and multi-glyph bar |
| Fraction aspect >5:1 | undefined for centerline height zero; short thick rules | use length/effective thickness when positive; no hard gate; include short fractions and long underlines |
| Rule thickness .02–.10 em | font, style, transform, explicit rule settings | optional metric prior; include custom rule widths and filled/stroked rules |
| Axis ≈.25 em | STIX artifact .258, axis differs by font/style | font-specific signed axis interval; test off-axis fractions and table rules |
| Existing fraction overlap .5 | overlap/min widths, not same as script .5 | sweep independently; test offset numerator, nested structures, zero-width tokens |
| Radical join <=.15 em scaled by thickness | dimensional ambiguity if em length multiplied by thickness | reject formula; endpoint distance/em and distance/thickness separate dimensionless features; test joins and unrelated strokes |
| Strict radicand inside rule | ink overhang, clipped rule, metric bbox | soft containment; test nested/overhanging radicands |
| Outlined glyph area <2 em² | unknown em in text-free region; arbitrary cutoff | provisional region feature only if scale supported; compare against diagrams, punctuation, icons |
| OCR DPI | Excluded from M2 | No new OCR experiments or defaults |
| PUA U+E000–U+F8FF | valid BMP range, not exhaustive Unicode PUA | deterministic encoding flag, not failure threshold; include supplementary PUA and legitimate private encodings |
| 10/11/12pt, .25–2× | experimental levels, not classifier cutoffs | retain matrix, expand with nonuniform/rotated/sheared cases |
| 70%, 55%, .360 em etc. | font metrics/observations, not universal decisions | retain only with profile provenance |
| Existing parser/graph budgets | resource limits, not evidence of uniqueness | test exhaustion and deterministic incomplete disposition; tune from workload |

Nearest attachment, shortest-span selection, display/inline limits, bold vector, upright unit, automatic trailing differential and stripping highlights are nonnumeric policies that also require qualification. Reject irreversible use. Highlight removal/deskew must be derived render variants with original evidence retained. Any future threshold introduced in code requires a corresponding qualification record; do not replace one magic constant with several undocumented constants.

<!-- SOURCE_BLOCK_END id="B0025" -->

<a id="src-b0026"></a>
<!-- SOURCE_BLOCK_START id="B0026" sha256="9cce5e8ebd08e281e8e154f19006fda47a53135e01c6b38dc481de52ea0a08b0" -->
### 5.1 Family policy and adaptive calibration design

Owner discussion: https://chatgpt.com/s/t_6b2688fba3ac81919abe8027637f4e37 (the shared URL could not be reopened; this section records the policy proposal from the current conversation).

Centralize empirical and nonnumeric heuristic decisions in immutable family profiles, not duplicated algorithms. Proposed MathFamilyPolicy, DefaultMathFamilyPolicy, MathPolicyRegistry, MathPolicyCalibrator, EffectiveMathPolicy and ThresholdAdjudicationRecord are supporting contracts, not pipeline stages. Default is mandatory; Computer Modern/Latin Modern, STIX and Cambria are candidate profiles, not qualified defaults. Resolve default → identified family → document → page → local equation/font context. Mixed pages use local profiles; unknown identity uses default. Font identity is not equivalent to typesetting engine identity.

Normalize distances by local projected em or observed glyph scale, retaining units, source and uncertainty; use dimensionless overlap, displacement and stroke ratios. Page distributions provide priors, not a single absolute tolerance. Nested scripts use pair-local scales. For radical joins, measure endpoint gap/local scale and gap/stroke thickness separately. An illustrative calibration is median(normalized gap) + k*MAD, multiplied by local scale; k, sample sufficiency and applicability require independent qualification. Never assume a distribution of arbitrary neighboring strokes represents true joins. Use robust statistics from observable, independently justified cohorts; do not train on uncertain reconstruction outputs. Missing or degenerate measurements fall back to broader evidence, never zero or fabricated em. Deterministic calibration, no online self-reinforcing learning.

Five mandatory adjudications:
- Fraction aspect >5:1: replace rejection with length/effective thickness evidence, numerator/denominator alignment and local scale; short fractions survive.
- Radical .15 em: no universal welding cutoff; preserve connected/disconnected hypotheses with endpoint, stroke and uncertainty evidence.
- Nearest overlapping accent: retain single and composite bases; overlap and distance are features, not ownership decisions.
- Fraction exclusivity: direct ownership within an interpretation differs from recursive containment; shared evidence across alternatives is legal. Structural invariant, not family policy.
- Resolved SLT before semantics: preserve packed alternatives until geometry, syntax and semantic constraints jointly participate; no resolved-tree prerequisite.

Static register fields: stable policy ID, consumer module/function, measurement and unit, normalization, default prior and justification, construct-family policy class, font-profile override, document/page/equation override IDs, calibration method, evidence sufficiency, fallback, decision effect (score/rejection/resource), qualification evidence and provider/policy versions. Runtime record: effective values, observation IDs, uncertainty, scope, fallback reason, policy version. No empirical hard rejection without independently qualified evidence; resource exhaustion is incomplete, not invalid. Mathematical invariants remain outside family policy.

Reuse build_page_spatial_map for evidence, build_notation_relationship_graph for local measurements, build_notation_candidate_set for alternatives, BoundedEarleyParser for grammar and separately governed budgets, resolve_notation_candidates for structural hypotheses, reconstruct_notation_jointly for joint decisions. No new flow. M2-B must deliver policy contracts before M2-C structural changes. Acceptance: no unregistered heuristics, unknown family works, nested/mixed and quad-supported local-affine cases preserve candidate recall; unsupported transform classes abstain, effective decisions replayable, no absolute universal geometry cutoff, explicit resource limits. No numeric operating point is qualified by this design.


<!-- SOURCE_BLOCK_END id="B0026" -->

<a id="src-b0027"></a>
<!-- SOURCE_BLOCK_START id="B0027" sha256="95b78cd2aa4834b7da0d2e72642b72213777d87d510555c4e272bc9161bd683c" -->
#### 5.1.1 Integration with existing components

The policy mechanism is a shared dependency, **not a new processing pipeline**.

| Existing component | Policy responsibility |
|---|---|
| `build_page_spatial_map` | Supply observable font and geometric measurements; preserve source identity and missing evidence. |
| `build_notation_relationship_graph` | Evaluate spatial relationships using effective local policies; build the policy once and retain adjudication records. |
| `build_notation_candidate_set` | Generate and retain competing candidates, including unqualified but feasible alternatives; do not confuse qualification with candidate admission. |
| `BoundedEarleyParser` | Apply grammar and separately governed resource limits; no font-specific parser duplication. |
| `resolve_notation_candidates` | Evaluate competing structural interpretations using the same effective policy. |
| `reconstruct_notation_jointly` | Coordinate consistent policy usage and joint reconstruction; validate policy identity and preserve unresolved alternatives. |

Supporting contracts (see 5.2 for fields and plumbing):

- `MathFamilyPolicy`
- `DefaultMathFamilyPolicy` — mandatory default profile instance conforming to MathFamilyPolicy, not a separate algorithm.
- `MathPolicyRegistry`
- `MathPolicyCalibrator`
- `EffectiveMathPolicy`
- `ThresholdAdjudicationRecord`
- `FontFamilyProfile`, `DefaultFontFamilyProfile`, `FontProfileRegistry`

Use one shared deterministic evaluator with family-specific policy classes: each class declares its construct-family feature schema, required roles and rule semantics, while common normalization, interval arithmetic, diagnostics and qualification logic remain shared. Numeric thresholds live in immutable policy data, never class constants. Font-family calibration is a separate dimension from mathematical construct family. Implement these contracts in the proposed pure `specialists/notation_policy.py` helper. Section 6 describes the dependency boundaries; this helper is not an orchestrated stage.

<!-- SOURCE_BLOCK_END id="B0027" -->

<a id="src-b0028"></a>
<!-- SOURCE_BLOCK_START id="B0028" sha256="7d4d5c47bb2fc2be6cb4dc4c6d4ec3e0765c9f7aa10fd9df26c2aa13cdb2ff2c" -->
#### 5.1.2 Numeric threshold adjudication register — mandatory schema

The register is an auditable inventory of every empirical decision used by mathematical reconstruction, including nonnumeric heuristics. Record construct-family ID and font-profile ID as separate dimensions; also record any document/page/equation override ID and the exact provider/capture version.

| Field | Purpose |
|---|---|
| Policy ID | Stable identifier |
| Consumer | Existing module and function |
| Measurement | What is actually being measured, feature schema and units |
| Normalization | Local scale or dimensionless ratio, including scale kind |
| Default prior | Initial expectation and justification; explicitly unavailable when unsupported |
| Construct-family policy | Exact mathematical structure family/class and rule ID |
| Font-profile override | Exact ordered font-profile ID(s), alias evidence and qualification; absent unless justified |
| Calibration method | How the value adapts, estimator and algorithm version |
| Evidence sufficiency | Whether calibration is trustworthy, sample requirements and qualification state |
| Fallback behavior | What happens with insufficient evidence |
| Decision effect | Scoring, rejection or resource limitation; resource limits remain separately governed |
| Qualification evidence | Fixtures and measured results, including held-out evidence |
| Policy/provider version | Construct policy, font profile, PyMuPDF/MuPDF and capture-profile versions for reproducibility |

Two distinct logical artifacts are mandatory:

1. **Static adjudication register:** Immutable, versioned definitions governing every empirical policy. The tables in sections 5 and 5.3 are the initial inventory, not a claim of completeness. Before changing a consumer, register its actual rule and decision effect. Initial unqualified rules are evidence-only; do not invent numeric priors.
2. **Runtime calibration record:** Effective values, source observation IDs, raw and normalized measurements, uncertainty, cohort statistics, scope, selected profile, fallback reasons, qualification disposition and policy digest for a particular document/page/local evaluation. Persist through existing notation artifact contracts as specified in 5.2 and 6.1; no parallel source index or new pipeline.

The static definition and runtime record must be distinguishable and linked by policy ID/version. Runtime records must not mutate the static register. Resource limits are inventoried for audit but are not empirical classification thresholds.

<!-- SOURCE_BLOCK_END id="B0028" -->

<a id="src-b0029"></a>
<!-- SOURCE_BLOCK_START id="B0029" sha256="0cc2caada721843920e873656f1dac074bc09e6f5fa6b0bdf0666180f297626f" -->
#### 5.1.3 Preventing self-reinforcing errors

Dynamic calibration introduces the risk that incorrect equation interpretations produce incorrect calibration, which subsequently reinforces those interpretations.

Mandatory safeguards:

- Calibrate initially from directly observable evidence, with independently justified cohort membership.
- Use robust statistics rather than simple averages; retain count, median, MAD, min/max and source IDs as specified in 5.2.
- Do not learn from uncertain interpretations as if they were ground truth. Neither resolver selections nor joint reconstruction outputs may feed back into calibration for the same reconstruction.
- Fall back to broader compatible default policies when evidence is insufficient; unavailable evidence stays unavailable, not zero.
- Never silently eliminate alternatives because of low-confidence calibration. Resource truncation must be explicit and must prevent unsupported uniqueness claims.
- Keep calibration deterministic and reproducible: immutable inputs, stable ordering, versioned algorithms and policy digest; no online self-reinforcing learning.
- Qualify against unseen font families, nested structures, mixed fonts and affine transformations. Separate candidate recall from final interpretation precision, ambiguity and abstention.

Acceptance: changing only a proposed or selected interpretation must not change the effective calibration for identical observable inputs. Test input permutation, insufficient/degenerate cohorts, unknown families, mixed scales, incorrect candidate labels and held-out families. No empirical decision cutoff is qualified merely by passing deterministic calibration tests; independent labelled evidence is required. These safeguards are mandatory for M2-B and all subsequent consumers.

<!-- SOURCE_BLOCK_END id="B0029" -->

<a id="src-b0030"></a>
<!-- SOURCE_BLOCK_START id="B0030" sha256="56b79e8aa9731ba1bec203ecc50f4bf7f4d54b5b07ee99f4bee6a021c112b9cf" -->
### 5.2 Implementation contract — policy plumbing and calibration

Code evidence: notation_evidence.py:116–190 exposes frozen SpatialObservation and PageSpatialMap; notation_relationships.py:792 resolves span sizes by exact source address, :864–887 projects geometry, :1725–1737 chooses largest-font cohort median; notation_evidence.py:689 retains trace font/size/direction attributes. Do not correlate trace and RAWDICT by array index. Existing graph builder requires CanonicalDocument and PageLayoutMap and validates archive/index/page/frame and observation inventory; preserve these checks.

Add specialists/notation_policy.py as a pure helper module (justification: no shared empirical policy contract in inspected builders/resolver; avoid embedding policy in source models). Use frozen validated records with finite numbers and explicit missing values:
- `MathFamilyPolicy` is the interface; implement frozen `DefaultMathFamilyPolicy`, `ScriptMathFamilyPolicy`, `FractionMathFamilyPolicy`, `RadicalMathFamilyPolicy`, `AccentMathFamilyPolicy` and `LargeOperatorMathFamilyPolicy`. Each declares construct-family features, required role/evidence and rule IDs; common evaluation code is shared. `DefaultMathFamilyPolicy` is mandatory and always evidence-only.
- `MathPolicyRegistry`: immutable mapping from exact grammar-family/geometry-role labels to construct-family policy classes; conflicting or absent labels select `DefaultMathFamilyPolicy`.
- `FontFamilyProfile` is the profile interface; implement only frozen `DefaultFontFamilyProfile` in this increment. The current code captures exact RAWDICT span style (including raw `font` and `size`) but contains no verified font-alias registry or qualified font-family metric profiles. `FontProfileRegistry` therefore starts with an empty alias manifest and maps every unknown/mixed name to `DefaultFontFamilyProfile`. Do not implement empty ComputerModern/LatinModern/STIX/Cambria subclasses. Add a named profile only after exact raw aliases are observed in the source corpus, its metric evidence is independently qualified, and its manifest/version is committed.
- `FontProfileRegistry`: immutable exact-name lookup from RAWDICT/texttrace font names to `FontFamilyProfile`; no fuzzy matching and no generic PDF subset-prefix stripping. Unknown names select `DefaultFontFamilyProfile`. Font identity is not a typesetting-engine identity; engine remains a separate optional evidence field. No network or mutable global registry.
- Runtime policy construction and offline threshold qualification are separate operations. Add frozen `NotationPolicyManifest` as the immutable, versioned configuration input. It contains the manifest version/digest; exact construct-family registry and font-alias registry digests; explicit default family/profile IDs; rule definitions and feature-schema versions; qualified threshold-set references; document/page/equation override records; and policy-evaluation/resource-budget versions. Reject duplicate IDs, unknown family/rule/profile references, non-finite numeric values, and overrides whose archive/document/page/owner/source-reference keys do not match the invocation. The manifest is loaded and digest-verified once; production code never edits it.
- Add pure `build_notation_policy_context(spatial_map, relationship_graph, policy_manifest) -> NotationPolicyContext` in `specialists/notation_policy.py`. It runs **after** the existing policy-independent `build_notation_relationship_graph` and before resolution. It verifies that spatial map and graph archive/index/page/frame identities match, then derives exact owner-line/font cohorts from `relationship_graph.owner_attributions`, `relationship_graph.script_positions`, and `spatial_map.observations`. It does not mutate or rebuild the graph. Cohort keys are exactly `(canonical_owner_path, source_address.native_position[:2], coordinate_space, writing_mode, writing_direction, exact_raw_font_face_key, font_profile_id, feature_schema_version, scale_kind)`; page-root/unattributed owners do not share cohorts with canonical owners. The builder returns an immutable context bound to archive ID, source-index digest, page number, spatial-map ID, relationship-graph ID, manifest digest, producer/runtime/capture versions, sorted cohort source IDs, and a canonical context digest. If an owner, line, font face, coordinate frame or scale cannot be established, that cohort is unavailable; do not pool across lines, owners, pages or font faces.
- Runtime `resolve_effective_math_policy(context, structure_family_id, role_ordered_font_face_keys, owner_path, source_reference_digest)` selects one immutable `EffectiveMathPolicy` for a candidate/hypothesis. It resolves exact font aliases, ordered base/child profiles, and default → font → document → page → equation override precedence. It may load only a threshold set whose family, ordered profiles, provider/runtime, capture profile, feature schema, manifest and qualification digests exactly match. Unknown/mixed family or font uses the explicit default policy and remains evidence-only. No runtime fitting, label access, policy mutation or threshold search occurs.
- `MathPolicyCalibrator` is the offline threshold-selection tool only; its input/output and refusal conditions are defined in [§5.5.7](02-calibration-and-threshold-selection.md#src-b0041). It is not called by the PDF processing path. The runtime context builder is not a calibrator and cannot create or qualify thresholds. The calibrator is prohibited from calibrating or qualifying M1-B's deferred `0.5` script measurement/baseline reference; `ScriptMathFamilyPolicy.geometry_attachment_qualification` remains `deferred_m1b` until a separate owner-approved M1-B scope decision.
- EffectiveMathPolicy: archive/index/page identity, construct-family policy ID, font-profile ID, document/page/equation override IDs, provider/capture versions, calibration cohorts and policy digest; evaluate(rule_id, observation IDs, measured features) -> ThresholdAdjudicationRecord. Record rule, scope, raw values, units, normalized values, scale source IDs, uncertainty availability, profile, disposition and fallback. Unknown rule is a configuration error; unknown measurement is not.
- Each rule has a declared feature schema, calibration algorithm/version, qualification state and decision effect. Initial default rules are unqualified evidence-only; no invented numeric priors or probability scores. Family overrides require fixture evidence and explicit version change.

Scale selection for script-position calibration is owner-line local: use the largest available exact-address span-font-size cohort to identify ordinary text, then the median positive projected normal glyph extent of that cohort. If either cohort or positive extent is unavailable, the normalized feature is unavailable; do not fall back to another line/page. For nested script pairs, retain base and child glyph extents and signed offsets separately; the owner-line ordinary-text scale is used only for baseline-relative position. For fraction pairs spanning two lines, retain the numerator-line and denominator-line scales separately as specified in 5.5.3. Never average scales across distinct lines. Never compare em-normalized and glyph-height-normalized samples as one cohort. Cohort key includes archive/page/owner/line, coordinate frame, writing mode/direction, feature and scale kind; unknown role remains unknown. Nonpositive/nonfinite scales or unavailable affine basis yield unknown normalized feature. Preserve raw evidence. Collect count, median, MAD, quartiles, min/max and sorted source IDs per compatible cohort; no learned decision cutoff until independent labels qualify a rule. Zero MAD is not zero uncertainty. A qualified future rule must specify minimum sample size, estimator, bounds, validation dataset and fallback; otherwise use evidence-only mode. Page observations cannot by themselves identify true attachment labels.

Plumbing: leave `build_notation_relationship_graph` policy-independent and preserve its current signature/identity inputs. Build `NotationPolicyContext` once immediately after that graph using the exact spatial-map/graph/manifest triple. Bind the context to the graph ID, spatial-map ID, archive/index/page, provider/capture versions, manifest digest and sorted cohort source IDs. The resolver and joint reconstruction must reject a context whose graph/page/manifest binding differs; they must also reject a changed context digest between stages. Do not add policy fields to `NotationRelationshipGraph` or `NotationCandidateSet`; policy provenance belongs to `NotationResolutionResult`, `JointNotationReconstructionResult`, internal reconstruction detail and the compact external artifact summary. Include policy and cohort records in deterministic canonical JSON digests, sort all identity-bearing collections, reject NaN/Inf, and never change raw observation IDs. Bump only the resolver/reconstruction/policy producer versions whose serialized semantics change. No silent reuse of stale results.

Separate budgets from empirical policies: graph 100000 edges/1000000 comparisons, candidate 50000 tokens/2000 candidate tokens, Earley constructor limits, reconstruction 128 requests/64 tokens and 4096 nodes/16384 edges, resolver 256 neutral base alternatives. Preserve existing defaults initially; expose truncation and affected scope, never treat exhausted search as unique. No font override of budgets.

Tests: add tests/unit/test_notation_policy.py (proposed path, follow existing test layout); default/unknown/mixed families, invalid scales, deterministic input permutation, archive mismatch, affine unavailable, zero MAD, nested scale, no cross-cohort pooling, policy digest changes, serialization round trip. Add integration assertions to existing relationship/candidate/resolver/reconstruction tests. M2-B exit requires these tests plus baseline comparison; no qualified threshold claims.

<!-- SOURCE_BLOCK_END id="B0030" -->

<a id="src-b0031"></a>
<!-- SOURCE_BLOCK_START id="B0031" sha256="9d4ee1d9dca4a53cf369efa6204e0e2a4fc1d6a4c8115c75b06a35d74eb98c31" -->
#### 5.2.1 Family policy class responsibilities and feature schemas

The family classes are separate because their measurements and structural roles differ; they share one evaluator and one threshold-qualification implementation.

| Concrete class | Required candidate roles | Feature schema (raw + normalized; all retain source IDs) |
|---|---|---|
| `DefaultMathFamilyPolicy` | Unknown/mixed construct family | No semantic thresholds. Retain all measured features and return `evidence_only`. |
| `ScriptMathFamilyPolicy` | exactly one `script_base`, one or more `script_operand` components; candidate assignments `superscript`, `subscript`, `prescript_superscript`, `prescript_subscript` | Base-local signed normal displacement; base/child glyph-height ratio; base/child width ratio; provider-sequence delta; child local-frame displacement for nested scripts; font-profile IDs for base and child. Never infer upper/lower from generic `@script` alone. |
| `FractionMathFamilyPolicy` | `fraction_bar`, `numerator`, `denominator` | Bar length/local text scale; bar thickness/local text scale; numerator and denominator overlap ratios independently; numerator-line normalized gap; denominator-line normalized gap; center delta; gap imbalance; bar endpoint/source-line evidence. Keep numerator and denominator scales separate. |
| `RadicalMathFamilyPolicy` | `radical_sign`, `radical_index`, `radicand`, `radical_vinculum` | Radical-sign local frame; index position/size; radicand bounds/coverage; hook/vinculum endpoint gap; gap/stroke-thickness ratio; connected/disconnected shape alternatives. Do not weld using one universal distance. |
| `AccentMathFamilyPolicy` | `accent_mark`, `accent_base` | Shape kind/path geometry; line direction/curvature; base-local gap and overlap; accent span vs base span; possible multi-glyph base groups; exact blocker/LOS evidence. Retain single and composite bases. |
| `LargeOperatorMathFamilyPolicy` | `operator_glyph`, `upper_limit`, `lower_limit`, `operator_body`, `differential` | Operator glyph size/local ordinary-text scale; upper/lower limit local offsets and width ratios; body scope/overlap; differential role and source order; display/inline evidence only when captured. |

Each class exposes `feature_schema_version`, `required_roles`, `measure(observations, effective_context)` and `evaluate(rule_id, measurements, threshold_set)`. The shared evaluator validates finite measurements, source lineage, uncertainty/provider-error model, threshold qualification and three-way decision. Classes must not duplicate median/MAD, interval arithmetic, registry lookup or decision bookkeeping.
Define frozen `FeatureInterval(feature_name, lower: float | None, upper: float | None, unit)`; each present bound must be finite, at least one bound is required, and if both are present `lower <= upper`. A `None` lower/upper is an explicit negative/positive infinity bound, not an omitted default. A threshold set contains exactly one acceptance interval for each required calibrated feature and zero or more explicit rejection intervals for features with qualified reject evidence; rejection intervals must be disjoint from the acceptance interval for that feature. Acceptance uses `all` required features; rejection uses `any` qualified rejection interval plus no remaining compatible alternative; all other cases are ambiguous. A missing feature, missing interval or unqualified provider-error model is unknown, never zero. No implicit unbounded interval or default cutoff.

`MathPolicyThresholdSet` is immutable data with fields: `threshold_set_id`, `structure_family_id`, ordered `font_profile_ids` (one profile for single-face rules; `(base_profile_id, child_profile_id)` for pair rules), `rule_id`, feature-schema version, PyMuPDF/MuPDF version, capture-profile version, typed `acceptance_intervals` and `rejection_intervals` (`FeatureInterval` tuples), provider-error model, qualification status, dataset-manifest digest, adjudication digest and policy version. The threshold set is usable only when every identity/version matches the effective context. An absent/mismatched threshold set is `evidence_only`, not an error and not a default numeric value.

Each concrete font profile declares only verified aliases and available metric capabilities (font resource/units-per-em if captured, observed font size, flags, writing mode/direction, recovered glyph-quad availability). It does not define mathematical structure roles or semantic thresholds. The default font profile uses observed local glyph geometry only and reports font metrics unavailable. Mixed-font pairs retain both font-profile IDs; no silent coercion to one font.

<!-- SOURCE_BLOCK_END id="B0031" -->

<a id="src-b0032"></a>
<!-- SOURCE_BLOCK_START id="B0032" sha256="495794c132465aa351cc694fd9b73f6d3edd394ab0358e56ca87c4680d2ba89b" -->
### 5.3 Adversarial code findings and mandatory migration

The following are current code findings, not merely Gemini proposals. All paths relative to specialists/.

| Consumer | Current behavior | Required change |
|---|---|---|
| notation_resolver.py:401–520 | .5 absolute band classifies baseline/raised/lowered, same level and nested distinction | Three independent rule IDs script.baseline, script.same_level, script.nested; retain competing level/group hypotheses; pair-local signed offset; missing offsets unknown; do not require largest cohort baseline for nested base |
| notation_resolver.py:890–930 | fraction operand requires grammar candidate, matching coordinate space, graph edge, center inside bar, overlap/min widths >=.5, gap <=2.5 token height | Preserve identity/frame gates; replace empirical gates with recorded fraction.center, fraction.overlap, fraction.gap features; generate geometry hypotheses independently of grammar; project in local frame |
| notation_resolver.py:994 | numerator/denominator gap difference >1.5 max operand height rejected | fraction.gap_symmetry evidence only; asymmetrical operands valid |
| notation_resolver.py:1429–1481 | global shared-token conflict removes all conflicting fraction structures | Remove global pruning; retain alternative structures; enforce direct ownership and acyclicity per complete interpretation |
| notation_relationships.py:1054,1166,2141–2152 | nearest projection/diagonal pair search | retain as acceleration/evidence, not exhaustive attachment inventory; enumerate additional eligible candidates under explicit budget, report unprocessed scope |
| notation_reconstruction.py:1040,1413,1853 | consumes resolution_result.structures | extend existing graph/seed/artifact consumers to include unresolved structural hypotheses; accepted structures alone insufficient |
| notation_resolver.py:33–35 | structure kinds fraction/script only | extend existing structural contracts for radical, accent, matrix, prescript, large operator and recursive composition; no new authoritative tree |
| notation_candidates.py:1023–1065 | attributed RAWDICT tokens grouped by owner/provider line | preserve lexical source tokens, allow geometry seeds across lines within qualified scope; do not use provider line as mathematical boundary |

Implementation sequence: (1) register each rule and preserve current measurements, (2) remove irreversible empirical pruning while retaining identity/owner/frame validity, (3) extend existing NotationResolutionResult with structural hypotheses carrying stable IDs, role-labelled child references (token or hypothesis), evidence IDs and adjudication references; keep accepted structures as final projections only, (4) extend _geometry_seed_specs, _build_joint_graph and _make_artifact to consume hypotheses including unresolved alternatives, (5) jointly evaluate existing packed grammar roots and geometry hypotheses; semantic constraints can rank or exclude only when justified by explicit domain facts, never because a font is unknown. Do not duplicate the Earley parser or introduce an independent authoritative SLT.

Ownership contract: within a selected interpretation each direct component occurrence has one parent per role-bearing tree; recursive source coverage is the union of descendants, not a second direct claim. A fraction containing another fraction references the child structure, not all its leaves as direct operands. Across competing interpretations reuse of tokens/strokes is legal. Validate acyclicity, exact source references, owner compatibility and role cardinality; report ambiguity if multiple legal alternatives survive. Resource exhaustion must not convert surviving alternative into unique acceptance.

Adversarial qualification: short/thick fraction vs underline, offset and asymmetric operands, nested fraction sharing transitive leaf coverage, accent over composite base, radical disconnected vs connected, same-size and deeply nested scripts, unknown/mixed fonts, affine transform, missing geometry, competing semantic interpretations, exhausted budget. For each independently labelled case assert expected hypothesis exists before resolution, then check selected/ambiguous/incomplete disposition separately. For unobservable semantics oracle lists acceptable alternatives rather than fabricated unique truth. Compare per-family and held-out-family recall to baseline; no regression hidden by aggregate. No release on missing candidate-level evidence.

<!-- SOURCE_BLOCK_END id="B0032" -->

<a id="src-b0033"></a>
<!-- SOURCE_BLOCK_START id="B0033" sha256="9cd2e64a126c4866239969d239f7d61172a91a27bfa545c1ae8d93efbc8cffd1" -->
### 5.4 Concrete calibration and bounded enumeration examples

Normative initial implementation: calibration describes observed scales and uncertainty, not learned semantic cutoffs. For each compatible cohort, sort unique source-addressed finite positive measurements; compute median (middle value or arithmetic mean of middle two), MAD (median absolute deviation from median), count, minimum and maximum. Empty cohort is unavailable; a singleton supplies a scale observation but no dispersion estimate; zero MAD does not establish zero measurement error. Do not count RAWDICT and correlated trace observations twice. Store cohort key, sorted source IDs, units and scale method. Use the pair-local base and child scales for pair measurements; for script baseline normalization use only the owner-line ordinary-text cohort specified in 5.5.3. If the required scale is unavailable, keep raw measurements and mark the normalized feature unavailable. No cross-line/page fallback. Never substitute 1 for a missing denominator. No semantic labels enter calibration. For example scales [9,10,10,11,40] give median 10, MAD 1, count 5, range [9,40]; 40 remains in provenance. These are synthetic test values, not qualified priors.

Worked nested script example: upward local coordinates x=(0,0), i=(5,-1.5), j=(8,-2.5), effective scales 10,7,5. Candidate x→i normalized displacement -0.15; i→j -1/7; x→j -0.25. At uniform quarter scale the same ratios result. Retain all three feasible base relationships; neither proximity nor a page baseline can select the recursive interpretation. A tree x[sub=i[sub=j]] owns i directly under x and j directly under i, not twice. Competing x[sub=ij] is distinct. If the actual projection uses y-down normal, convert sign explicitly before applying this example.

Reference bounded enumeration is governed by 5.6. It is not an unconditional all-pairs search: exact overlap/contact pairs use a conservative sweep-line enumerator and brute-force parity tests; nearest projection/diagonal outputs remain explicitly heuristic until a qualified spatial envelope exists. Enumerate role-labelled child tuples in stable lexicographic order, with direct-child ownership disjoint and acyclic containment; memoize by structure kind, role-labelled child IDs and exact source scope. Preserve alternatives as packed references rather than expanding Cartesian products eagerly. Count every attempted pair/tuple, including rejected attempts, before evaluation. Reuse graph comparison/edge and reconstruction node/edge limits; no new empirical geometric cutoff is introduced. On exhaustion, record the frontier and propagate incomplete status. No cross-owner search except where existing scope qualification explicitly permits it.

Adversarial examples: 3 observations yield 3 unordered comparisons and at most 6 directed role evaluations; comparison budget 2 leaves one pair unvisited and scope incomplete. A short fraction with bar width 2 and stroke width 0.5 has aspect ratio 4; retain it as a fraction hypothesis if operands are feasible, not a rejection by aspect ratio. Nested fraction children with overlapping transitive ancestry are valid only along the same ancestor chain, not between sibling subtrees. A mixed-font cohort must not combine incompatible scale methods or writing frames. Tests must verify permutation determinism, scale invariance, missing scale, duplicated correlated evidence, exhaustion and preservation of the original text. No empirical threshold is qualified by these examples.

<!-- SOURCE_BLOCK_END id="B0033" -->

<a id="src-b0034"></a>
<!-- SOURCE_BLOCK_START id="B0034" sha256="6c4051f2349b2448ebb47aaabb942bf01dccc999c3d8cda5c84f1074914cb773" -->
### 5.5 Adaptive calibration — executable contract and integration

This section turns the family-policy proposal into a concrete contract against the inspected producers. No calibration implementation currently exists; the classes and signatures below are proposed additions, not claims about existing code.

<!-- SOURCE_BLOCK_END id="B0034" -->

<a id="src-b0035"></a>
<!-- SOURCE_BLOCK_START id="B0035" sha256="d9d7bf708c69871b132b3f7709439c14479a4c9f08642ba7b70f542f334bc33f" -->
#### 5.5.1 Existing measurements and current decision points

- `notation_relationships.py::_span_font_sizes_by_source` reads positive finite `text_span.attributes["style"]["size"]` keyed by exact source address. `build_notation_relationship_graph` constructs `ScriptPositionEvidence` using the largest captured span-font-size cohort as the line baseline; when unavailable it falls back to all character origins and labels that method `all_character_median_unqualified`. This fallback is not qualified evidence for semantic script classification.
- `notation_resolver.py::_neutral_script_attachment_candidates` and `_script_decisions` use `_PROVISIONAL_POSITION_GROUPING_TOLERANCE = 0.5`. The former uses it to group token positions and nested-base alternatives; it explicitly describes the grouping as unqualified. The latter requires source-supported baseline and bounded uncertainty before accepting script structures; raw nonzero displacement alone is insufficient.
- `_fraction_decisions` contains the current geometric gates: bar width positive; stroke thickness no greater than `max(0.25, 0.1 * bar_width)`; token center within bar x interval; horizontal overlap ratio at least 0.5; operand gap no greater than 2.5 token heights; and numerator/denominator gap imbalance no greater than 1.5 times maximum operand height. These currently determine whether tokens enter above/below sets or whether a fraction is accepted/ambiguous. They must become recorded measurements and policy evaluations, not invisible constants.
- `_nearest_projection_pairs` and `_nearest_diagonal_pairs` are bounded nearest-neighbor searches, not exhaustive feasible-pair enumerators. Their comparison budget raises and returns no partial graph. This is addressed separately in 5.6.

<!-- SOURCE_BLOCK_END id="B0035" -->

<a id="src-b0036"></a>
<!-- SOURCE_BLOCK_START id="B0036" sha256="e2380d4ad51746767cf0719d4a015ae3dd4625a1e3db6fc57d7b9e10527742c8" -->
#### 5.5.2 Data model and call-chain changes

Implement the pure policy contracts in `specialists/notation_policy.py`. They are helper/model code, not a new pipeline stage.

**Construct-family policy classes:**
- `MathFamilyPolicy` is the interface: `feature_schema_version`, `required_roles`, `measure(observations, effective_context)`, `evaluate(rule_id, measurements, threshold_set)`.
- Concrete frozen classes: `DefaultMathFamilyPolicy`, `ScriptMathFamilyPolicy`, `FractionMathFamilyPolicy`, `RadicalMathFamilyPolicy`, `AccentMathFamilyPolicy`, `LargeOperatorMathFamilyPolicy`. Each defines only its own role/evidence/feature schema. Shared evaluator code handles finite-value validation, normalization, interval arithmetic, qualification checks and three-way outcomes.
- `MathPolicyRegistry` maps exact grammar-family/geometry-role labels to a construct-family policy class. Unknown/conflicting structure family returns `DefaultMathFamilyPolicy`, which is always evidence-only.

**Font-family profile classes (independent of construct family):**
- `FontFamilyProfile` is the interface; the only initial concrete implementation is `DefaultFontFamilyProfile`. Named font-family profiles are future additions gated by an exact observed alias manifest and independent qualification.
- Each profile declares exact verified RAWDICT/texttrace font-face aliases, available metric evidence, feature/profile version and qualification status. Candidate known-family profiles remain unqualified until independent data qualifies them.
- `FontProfileRegistry` maps exact raw font names to profiles. Unknown/mixed names select `DefaultFontFamilyProfile`. No fuzzy matching, generic subset-prefix stripping, or inference of a typesetting engine from a font name.

**Frozen records:**
- `MathPolicyRule(rule_id, structure_family_id, feature_names, hard_invariants, threshold_set_id, decision_mode, qualification_id)`. `threshold_set_id=None` for evidence-only. Hard invariants are source/ownership/role/acyclicity constraints, not empirical numeric cutoffs.
- `MathPolicyThresholdSet(threshold_set_id, structure_family_id, ordered_font_profile_ids, rule_id, feature_schema_version, provider_version, capture_profile_version, acceptance_intervals, rejection_intervals, provider_error_model, qualification_status, dataset_manifest_digest, adjudication_digest, policy_version)`. Usable only when every identity/version matches the effective context.
  `ordered_font_profile_ids` has one member for a single-face rule and exactly `(base_profile_id, child_profile_id)` for a pair rule; order is semantic and part of the threshold-set digest. No wildcard profile threshold is allowed.
- `CalibrationSample(sample_id, document_id, source_observation_ids, source_token_ids, owner_path, line_key, coordinate_space, writing_mode, writing_direction, structure_family_id, font_profile_ids, exact_font_face_keys, provider_version, capture_profile_version, feature_schema_version, feature_values, scale_source_ids)`. Require finite values and immutable source IDs.
  `font_profile_ids` and `exact_font_face_keys` are ordered by the structure's role map (for a pair, base first and child second); do not sort away role direction.
- `RobustCohortStatistics(cohort_key, sample_ids, source_ids, count, median, mad, q1, q3, minimum, maximum, scale, scale_source, dispersion_status, numeric_interval, provider_error_model)`. MAD is descriptive cohort variability, never provider measurement error.
- `EffectiveMathPolicy(policy_id, policy_digest, structure_family_id, font_profile_ids, document_override_id, page_override_id, equation_override_id, provider_version, capture_profile_version, feature_schema_version, calibration_cohort_ids, qualification_status)`. It is immutable and bound to archive ID, source-index digest, page, owner path, grammar/parser/materializer/reconstruction versions and exact source-reference digest.
- `ThresholdAdjudicationRecord` records `rule_id`, `structure_family_id`, `font_profile_ids`, candidate ID, source observation/token IDs, raw values/units, normalized values/units, scale and scale-source IDs, cohort count/median/MAD/IQR, numeric interval, provider-error model, policy/override/provider versions, qualification ID, disposition, reason codes and whether the outcome is evidence-only or decision-authorizing.
- `NotationPolicyContext` is constructed exactly once per page, **after** the policy-independent relationship graph exists and **before** initial resolution. It contains the verified `NotationPolicyManifest`, exact provider/capture/feature versions, explicit default profiles, validated document/page overrides, and measured owner-line cohorts derived from the matching `PageSpatialMap` plus `NotationRelationshipGraph.owner_attributions` and `script_positions`. It is immutable and carries the exact graph ID it was derived from. Equation-local overrides are resolved only from exact source-reference digest and canonical owner path. The context is not embedded in or used to alter `NotationRelationshipGraph`; the same context object/digest is passed to the resolver and joint reconstruction.

**Override precedence:** default construct-family policy → exact font profile → explicit document override → explicit page override → explicit equation-local override. `provider_version` is a canonical tuple/digest of PyMuPDF version, underlying MuPDF version and `PyMuPDFPageCaptureWorker` producer version; `capture_profile_version`, glyph-facet version and feature-schema version are separate fields and all are bound by the threshold-set digest. More specific overrides may refine normalization or qualified threshold data only; they cannot bypass hard invariants, change the construct-family identity, or promote an unqualified rule. Base and child font profiles are recorded separately. If no qualified mixed-font rule exists, use the default font profile and leave the relationship unresolved.

**Existing call-chain changes (no new stage):**
1. Call the existing `build_notation_relationship_graph(spatial_map, working_document, layout_map=...)` unchanged as the policy-independent producer of owner attribution, source-neutral geometry and row hypotheses. Do not add a policy-context parameter to this function: its output is the evidence from which page-local cohorts are derived, and accepting a context here would create a construction cycle.
2. Call the pure `build_notation_policy_context(spatial_map, relationship_graph, policy_manifest)` helper once. It derives exact owner-line/font cohorts and returns the immutable page context; it does not make semantic decisions or alter graph identity.
3. Call `build_notation_candidate_set(...)` as the existing lexical/policy-independent producer; grammar/materialization limits remain separate. Its existing `relationship_graph_id` binds the exact evidence graph, while the later resolution identity binds the policy-context digest.
4. Run the existing P3 `NotationClaimStage` once per candidate set through `SpecialistRunner` (6.2.3). Its immutable claim/evidence result is provenance, not a semantic score.
5. Call `resolve_notation_candidates(..., policy_context, claim_stage_result, geometry_parse_evidence)`; it resolves candidate-specific `EffectiveMathPolicy` records from the shared page context and returns all hypotheses/decisions plus internal adjudication records.
6. Call `reconstruct_notation_jointly(..., policy_context, claim_stage_result)`; it verifies exact graph/context/resolution digest equality, runs the bounded geometry/grammar fixed point, and stores all adjudication records in internal `NotationReconstructionDetail`.
7. External `NotationArtifact` carries only opaque policy/profile IDs, policy digest, qualification status and bounded summary. It does not expose threshold-adjudication IDs or per-candidate policy records; those remain internal.

The policy context is not recomputed independently by each stage. A multi-page archive has distinct page calibration records. Do not pool page measurements unless a later qualification explicitly validates a document-level cohort.

<!-- SOURCE_BLOCK_END id="B0036" -->

<a id="src-b0037"></a>
<!-- SOURCE_BLOCK_START id="B0037" sha256="5d808ff7c8d0eb66b6d0467534e45feb4caed7897acc586f715d090efed8ff21" -->
#### 5.5.3 Scale and cohort algorithm

For script-position normalization, use the exact existing owner-line and writing-frame boundaries:
1. Resolve each span's exact raw font-face name through `FontProfileRegistry`; unknown names use `DefaultFontFamilyProfile`. Collect only finite, positive `style.size` values from spans whose source address is present in the same owner line. Preserve exact source-address-to-span and font-profile association.
2. Build a separate ordinary-text reference cohort for each `(font_profile_id, owner line, writing frame)`. Within that cohort, select the maximum available span size, matching the current baseline-selection intent but never mixing distinct font profiles. Keep every source observation ID. If no span size exists, mark font cohort unavailable; do not promote the current all-character median to qualified baseline evidence.
3. Project character origins and geometry onto the existing normalized writing-direction axes. Use captured glyph quads and their local normal extent when available; otherwise use all four bounds corners with `_project_point` and `_project_bounds`, marking the measurement method as `bounds_fallback`. The scale is the median positive projected normal glyph extent of the selected ordinary-text reference cohort. Retain per-glyph extents and the median's sample IDs.
4. If the reference cohort has no positive usable glyph extent, mark scale unavailable. Do not substitute page dimensions, an arbitrary em, or a different owner line. Raw coordinates remain available as measurements, but no normalized threshold decision is authorized.
5. Normalize displacement and gaps by that scale: `normalized_normal_offset = normal_offset / scale`; `normalized_along_gap = along_gap / scale`; `normalized_height = glyph_normal_extent / scale`. Keep raw values and units alongside normalized values.
6. Cohort membership key is (archive, page, canonical owner path, provider line identity, coordinate space, writing mode, writing direction, exact font_profile_id, exact raw font-face key, feature name). Never pool distinct unknown raw font names merely because they resolve to `DefaultFontFamilyProfile`; retain the raw face key even when the profile is default. Never mix different owner paths, writing directions, coordinate spaces, pages or font profiles. Missing font identity is `DefaultFontFamilyProfile`, not a guessed family. Preserve the exact raw font-face key (or an explicit `missing_font_name` sentinel) so unknown faces are not pooled. A mixed-font relation keeps separate base and child cohort IDs; no average across profiles.
7. Compute median, MAD, Q1/Q3, min/max and count from unique source observations. Deduplicate repeated RAWDICT/trace references by source observation ID before statistics. Correlated characters from one glyph run are not independent samples; record run IDs and do not inflate effective sample count. A singleton yields a scale but dispersion `unavailable`; MAD=0 is a real zero observed MAD, not zero uncertainty. Record `numeric_interval` and `provider_error_model` separately per 5.5.8.
8. Keep calibration statistics descriptive. Runtime page statistics may normalize a measurement and report whether it is an outlier relative to the cohort; they must not manufacture a semantic threshold or turn an evidence-only rule into an accepted structure.

For other families, the same contract applies but feature scales are family-specific: fraction numerator and denominator are often on different provider lines, so calculate and retain separate owner-line ordinary-text scales for the numerator line and denominator line; normalize each operand's gap by its own line scale and retain both scales in the pair record (never average them into one cohort). Compare each operand's normalized glyph height separately. Radical index and radicand use their own source-line scales plus radicand extent; accent distance uses the marked glyph's owner-line scale and the native shape bounds. No family borrows another family's threshold. Until an independently qualified family profile exists, its rules return `candidate`, `ambiguous` or `unresolved`, never accepted solely from normalized distance.

<!-- SOURCE_BLOCK_END id="B0037" -->

<a id="src-b0038"></a>
<!-- SOURCE_BLOCK_START id="B0038" sha256="161b36936da1d3f961df743876ac3571b3121d76bc214948eae5fd3f0b8a5fd6" -->
#### 5.5.4 Calibration and threshold qualification

Adaptive runtime calibration and threshold qualification are distinct:
- **Runtime calibration** derives per-page scale and robust descriptive statistics from the current archived source evidence. It is deterministic and has no labels or model fitting.
- **Threshold qualification** creates a new immutable `MathFamilyPolicy` version offline from an independently labeled corpus. Split by source document (never by token/character), stratify by construct family and font profile, and freeze the corpus manifest and label adjudication. Evaluate candidate thresholds on a development partition; select thresholds against explicit false-positive and false-negative costs; report precision, recall, F1, false-positive rate, false-negative rate, ambiguity rate and 95% document-bootstrap confidence intervals on a held-out partition. Require minimum sample counts and a predeclared family-specific acceptance target before setting `decision_mode="qualified"`. Until those target values are agreed and measured, no numeric threshold may be declared qualified.
- The held-out oracle must be independent of the same heuristic being tuned. Synthetic PDFs test controlled geometry and invariants but cannot be the only qualification corpus. Include real native-PDF examples with independently reviewed source structure. Never use current accepted outputs as ground truth for their own threshold calibration.
- **Current corpus is not a threshold-qualification dataset.** Part 28 and the current M2-03 adjudication record state that M2-03 remains open: all 44 semantic case adjudications are not accepted as human/domain-expert gold; the AI adjudication file is explicitly `ai_adjudicated_provisional`, consulted prior expected outcomes, and has `production_acceptance=false`; canonical owner paths are absent for all 44 cases. The owner visual-review activity is closed, but that is visual confirmation, not semantic attachment adjudication. Five v1 cases are owner-invalidated, `footnote_ambiguous` and `mixed_math_table_layout` remain open, and the three v2 correction PDFs are visual-only with no v2 P1/P2 binding or semantic outcomes. The provisional held-out split groups six pages from one TeX document; it is not enough independent documents for broad family qualification. Therefore none of these files may be used as labeled threshold truth until a new human-reviewed, source-bound, family/production/owner-context ledger is approved. Existing visual observations may be used to construct fixtures and negative controls, not as semantic labels.

- A policy release stores corpus manifest digest, code/version, feature definition, threshold selection method, sample counts, split IDs, metrics, confidence intervals, reviewer adjudication and rollback predecessor. Any change to feature definition, scale calculation, corpus or threshold creates a new policy version and invalidates qualification until rerun.

<!-- SOURCE_BLOCK_END id="B0038" -->

<a id="src-b0039"></a>
<!-- SOURCE_BLOCK_START id="B0039" sha256="50225947dc549a5c1adf65ea5a38d81a1ef0ef89d6cf68e537c77bdcc722ffb9" -->
#### 5.5.5 Concrete worked normalization example

Suppose the same owner-line ordinary-text reference cohort has projected normal glyph extents `[9.6, 10.0, 10.2, 10.2, 10.4]` PDF points. The scale is median = 10.2 points. A raised token with raw normal displacement `-1.53` points has normalized displacement `-0.15`; a second token at `-3.06` points has normalized displacement `-0.30`. Store the five source IDs, scale source, raw offsets and normalized offsets. These values do not alone prove superscript; they are candidate evidence. If span style sizes are absent, the result is `scale_unavailable`, not a fabricated normalized value.

For fraction candidate bar B, retain raw measurements and calculate `overlap_ratio`, `center_inside`, `normalized_gap_above`, `normalized_gap_below`, `normalized_operand_height`, `normalized_gap_imbalance`, and `stroke_thickness_ratio`. The current values 0.5, 2.5 and 1.5 become historical rule-version values only; do not carry them into the default profile as if validated. A candidate with overlap 0.42, gap-above 0.8 scale, gap-below 1.1 scale and imbalance 0.3 scale remains a recorded hypothesis. The default policy cannot accept or reject it based on those numbers; it reports evidence and unresolved status until a fractions profile is qualified.

<!-- SOURCE_BLOCK_END id="B0039" -->

<a id="src-b0040"></a>
<!-- SOURCE_BLOCK_START id="B0040" sha256="03434d479208d71d3795440746063d39b3e4d8e534830617586957c18c66f4e8" -->
#### 5.5.6 Required tests and migration

- Unit tests for missing span sizes, duplicate source references, singleton cohorts, zero MAD, mixed writing direction, rotated coordinate frames, multiple font-size cohorts, invalid NaN/zero sizes, and deterministic digest stability.
- Golden parity tests that record existing raw measurements before changing calculations; normalized features are additive and must not silently change the existing evidence inventory.
- Policy tests proving unknown construct family selects `DefaultMathFamilyPolicy`; unknown/mixed font selects `DefaultFontFamilyProfile`; no family/profile fallback; no threshold means no acceptance; unqualified profile cannot accept; qualified threshold set must match exact construct family/font profile/provider/capture/feature version and digest; page/owner mismatch is rejected.
- Fraction/script regression tests for all current hardcoded boundaries, but expected output is adjudication records and candidate preservation, not the current gate's accepted/rejected output.
- Add `policy_digest` and `policy_version` to graph/resolution/reconstruction/artifact identity. Bump `RELATIONSHIP_RULE_VERSION`, `RESOLVER_RULE_VERSION`, `RECONSTRUCTION_RULE_VERSION`, `GRAMMAR_VERSION` only where their actual serialized semantics change; do not bump unrelated versions.
- The initial shipped profiles are evidence-only. No production semantic decision may depend on a threshold until the held-out qualification gate is met.

<!-- SOURCE_BLOCK_END id="B0040" -->
