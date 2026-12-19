<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G03 entry point

[Master index](../README.md)

Existing §8.3 design status: **Partial**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G03; existing §8.3 status: **Partial**.
- **Primary source section:** [§G03 — G03 — Rotation-aware pair geometry, local scale and uncertainty (P0, X/Q)](G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010) (source lines 118–139).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§G06 — G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013) (source lines 160–171).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- [§5.5.3 — 5.5.3 Scale and cohort algorithm](../shared/01-family-policy-and-thresholds.md#src-b0037) (source lines 526–539).
- [§5.5.8 — 5.5.8 Measurement uncertainty versus cohort variability](../shared/02-calibration-and-threshold-selection.md#src-b0042) (source lines 600–612).
- [§6.7.4 — 6.7.4 Local frame calculation and strict capability claim](G03-part-01-affine-and-native-shape-evidence.md#src-b0117) (source lines 2896–2908).
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **uses evidence from** with G06 — [§G06 — G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013). G06 explicitly says to use G03-derived quad/local-scale features.
- **roadmap grouping; not a directional dependency** with G16, G01, G02, G04, G05, G06, G07, G11, G08, G09, G10, G12, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G03 — G03 — Rotation-aware pair geometry, local scale and uncertainty (P0, X/Q)](G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010) (source lines 118–139).
- [§G06 — G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013) (source lines 160–171).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Existing adversarial/review sections:**
- [§5.3 — 5.3 Adversarial code findings and mandatory migration](../shared/01-family-policy-and-thresholds.md#src-b0032) (source lines 446–466).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- **Existing status and qualification gates:**
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) (source lines 3035–3038).
- **Source code references extracted from the listed source blocks:**
  - None found.
  - Tests: `tests/qualification`

## Dedicated parts and shared references

- [gaps/G03-part-01-affine-and-native-shape-evidence.md](G03-part-01-affine-and-native-shape-evidence.md)

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/02-calibration-and-threshold-selection.md](../shared/02-calibration-and-threshold-selection.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0010"></a>
<!-- SOURCE_BLOCK_START id="B0010" sha256="329304a7307d2c691a887e25f64623e64c4cc539b9ade1c2b4429507287f1d49" -->
### G03 — Rotation-aware pair geometry, local scale and uncertainty (P0, X/Q)

**Verified current evidence:** `PageSpatialMap` exposes `text_trace_character.origin`, axis-aligned `bounds` and trace attributes `dir`, `wmode`, `size`, `font`, `flags` and `bidi_lvl`. `PageFrameEvidence` records page boxes and rotation but sets `transform_chain_status="not_captured"`. `build_notation_relationship_graph` already has `_project_point`, `_project_bounds`, `_nearest_projection_pairs`, `_nearest_diagonal_pairs`, `_geometry_pair_measurements` and `_row_hypotheses_for_group`. `PageGeometryCandidate` retains page-axis measurements. `RowHypothesis` is currently a page-y interval-overlap clique. `_span_font_sizes_by_source` and its largest-font cohort median are provisional scale/baseline evidence, not a reliable expression nucleus.

**Important correction:** the earlier glyph-local affine formula `q=A_b^{-1}(p_a-p_b)` assumed a valid provider character quad and a captured affine transform. Neither exists in the current P1/P2 contract. No provider-supplied text quad or full CTM is captured. [§6.7](G03-part-01-affine-and-native-shape-evidence.md#src-b0113) defines the bounded P4-derived `GlyphGeometryEvidence` quad from archived v6 RAWDICT via the pinned `pymupdf.recover_char_quad` call; it is derived evidence, not a provider affine matrix. It supports a local glyph basis only to the extent the recovered corners preserve the relevant geometry. Do not claim that it recovers the original PDF text matrix, full CTM, arbitrary shear or reflection.

**M2 supported frame:** extend existing `ScriptPositionEvidence`, `NotationRelationshipCandidate`, `PageGeometryCandidate` and `RowHypothesis`; keep helper functions inside `notation_relationships.py`. Reuse the P4-derived `GlyphGeometryEvidence` from [§6.7](G03-part-01-affine-and-native-shape-evidence.md#src-b0113); do not add parallel `LocalGeometryFrame`, `EffectiveScaleEvidence`, `MeasurementInterval` or `PairGeometryEvidence` model families.

For a script/base pair, use the exact base glyph quad (or exact grammar-selected anchor glyph for a composite base). With ordered corners `ul,ur,ll,lr`, define `u=ur-ul`, `v=ll-ul`, and `A=[u v]`; map a page-space point `p` to local coordinates by solving `A z=p-ul`. Use the quad's fourth-corner residual, determinant, condition number and propagated numeric-error interval from [§6.7.4](G03-part-01-affine-and-native-shape-evidence.md#src-b0117). Do not replace the inverse with dot products when the basis is nonorthogonal. If no valid quad exists, fall back to the rotation-aware `dir/wmode` frame and projected bbox described below; label it `direction_only` and do not claim affine qualification.

For a compatible line/region row frame, do not choose one arbitrary reference glyph. Derive a deterministic common basis from all valid ordinary-text quads in the same page/owner/region/coordinate scope: sign-align each along-edge vector to the RAWDICT line direction and each normal-edge vector to the expected writing normal; compute componentwise robust medians for the two basis vectors; record all contributing observation IDs, per-glyph residuals, median/MAD and the basis digest. A high or multimodal residual distribution makes the frame unavailable/ambiguous; it is not resolved by choosing the first glyph or largest-font cohort. Invert the common basis only when finite, nondegenerate and its propagated numeric-error interval is useful under [§6.7.4](G03-part-01-affine-and-native-shape-evidence.md#src-b0117). Preserve page-axis measurements as raw diagnostics in `PageGeometryCandidate`; `RowHypothesis` uses writing-frame normal intervals as its authoritative grouping fields and does not retain page-y compatibility grouping fields.

The rotation-only fallback uses finite nonzero trace `dir=(dx,dy)`, normalized `d=dir/||dir||` and `n=(-d_y,d_x)` in the captured MuPDF top-left/y-down coordinate space; for point `p`, retain `u=p·d`, `v=p·n`. Project all four axis-aligned bbox corners and label the result conservative. Require `wmode`, `dir`, coordinate space and exact trace observation IDs. Missing/zero direction, incompatible spaces or unsupported vertical writing yields unavailable geometry, not a guessed frame.

Normalize vertical displacement by the median projected normal glyph extent in a compatible owner/line/font-size cohort; use the [§5.2](../shared/01-family-policy-and-thresholds.md#src-b0030) fallback order only when the cohort is insufficient. Preserve separate horizontal/vertical scales, raw distances, normalized intervals, uncertainty and fallback reason. Nested scripts use the immediate base hypothesis scale, not the page's largest-font median. Font size alone never selects the base. Extend `PageGeometryCandidate` with optional local-frame ID and local measurements; extend `RowHypothesis` with writing-frame ID, mode, normalized directions, normal intervals, block progression and ambiguity status as specified in [§6.5.3.3](G11-part-03-recursive-and-domain-coverage.md#src-b0098).

**Uncertainty:** for displacement interval D=[dL,dU] and strictly positive scale interval S=[sL,sU], normalized interval is the min/max of the four endpoint quotients. If sL<=0 or scale is unavailable, normalized displacement is unavailable. Separate numeric precision, provider bbox uncertainty, correspondence uncertainty, baseline uncertainty and empirical coverage. A statistical interval must state profile and coverage; it is not a guaranteed bound. Bounded measurement is necessary but not sufficient for classification qualification.

**Capability boundary:** the P4-derived quad basis supports local orientation/scale normalization when the recovered corners preserve the relevant glyph geometry. It is not the original PDF text matrix or full CTM. Translation, rotation and uniform scale are required metamorphic cases; nonorthogonal/sheared or anisotropic cases are supported only when the recovered quads preserve the same common transform and tests prove stable membership. Reflection and any transform class not proven by those tests remains unresolved/unsupported. If full PDF text-matrix/CTM invariance is mandatory, [G03](G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010) remains incomplete until an exact transform source is independently verified; never infer it from bboxes or font names.

**Acceptance:** translation/rotation/uniform-scale metamorphic tests; common-affine metamorphic tests only when recovered quads preserve the transform; mixed owners/frames; nested scripts with pair-local bases; baseline contaminated by large operators; zero/unknown scale; degenerate/inconsistent quads; vertical writing unsupported disposition; shear/reflection explicitly abstain unless independently proven; no universal epsilon. Report candidate recall separately from final precision and abstention.

<!-- SOURCE_BLOCK_END id="B0010" -->
