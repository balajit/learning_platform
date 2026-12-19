# G03 — bounded rotation-aware geometry contract

**Disposition:** design-complete for the bounded M2 evidence/candidate contract defined here. This amendment supersedes only the G03 source block `B0010` where explicitly stated below. It does not qualify script attachment, alter M1-B, capture a PDF transform chain, or claim arbitrary-affine invariance.

**Reviewed source baseline:** `879bc6dca5546033852727afce9aa798dc057b5a`. The decomposition baseline is commit `b4c288ac`; its source block `B0010` remains immutable. This amendment is active design content, not a generated source block.

## 1. Engineering finding from the implementation

The existing implementation is genuinely page-axis and line-direction aware, but it is not a general local-geometry system:

- `SpatialObservation` stores finite origin, axis-aligned bounds, coordinate-space label and source locator. RAWDICT characters are exact nested observations; trace characters are separate facet observations. No character quad or full text transform is present.
- `PageFrameEvidence.transform_chain_status` is fixed to `not_captured`. Therefore a page rotation value or glyph quad must not be represented as a recovered PDF text matrix/CTM.
- `notation_relationships.py` has `_project_point` and `_project_bounds`, but those apply one normalized trace direction and its perpendicular. `_project_bounds` projects all four AABB corners, conservatively; it cannot recover the glyph's true oriented rectangle.
- `ScriptPositionEvidence` records point offsets and a largest-span-font-size reference. The producer currently sets measurement uncertainty to unavailable and position classification to unqualified. Its all-character fallback is explicitly unqualified.
- `_nearest_projection_pairs` and `_nearest_diagonal_pairs` stop at nearest eligible neighbors. They are adjacency heuristics, not exhaustive feasible-pair enumeration.
- `RowIntervalGroup(top,bottom)`, `RowPairMeasurement(vertical_*)` and `RowHypothesis` implement page-y interval cliques. They cannot define rows for arbitrary writing directions.
- `PageGeometryCandidate` retains page-axis measurements and page-wide owner attribution. It must not become a hidden owner-specific frame or semantic classifier.

The correct implementation is an extension of these existing records and helpers, not a parallel geometry subsystem.

## 2. Binding scope and precedence decisions

1. **P1 stays v6.** Derive quads only from already archived v6 RAWDICT. No profile v7, capture facet, PDF reopen, second `Page.get_text`, transform-chain capture, archive mutation, SourceAddress or ProcessingLimits change.
2. **One-way pipeline remains:** P1/P2 observations → `PageSpatialMap` → `NotationRelationshipGraph` → candidate set/P3 claims → resolver hypotheses → joint reconstruction. The graph builder has no tokens or grammar roles. It emits neutral observation pairs only; semantic family hypotheses remain in the existing resolver.
3. **M1-B remains deferred.** `ScriptMathFamilyPolicy.geometry_attachment_qualification="deferred_m1b"`. Geometry is measured and retained but cannot accept/reject a script/base attachment, select a base, or turn an ordinary raised glyph into a script. Exact marker/Unicode syntax and owner-scoped grammar may establish a vertical role only under the existing G06 contract.
4. **No arbitrary-affine promise.** Translation, rotation and uniform scale are required metamorphic cases. A common nonorthogonal/sheared or anisotropic transform is supported only when recovered quads preserve that same transform and the tests prove invariant membership. Reflection and unproven transform classes abstain. The system never infers a missing CTM from AABBs, font names or page rotation.
5. **Resolve the scale fallback conflict:** §5.2's earlier page-cohort fallback is superseded by the later §5.7 reconciliation and §5.5.3. The runtime scale cohort is exact owner + provider line + writing frame + coordinate space + writing mode/direction + exact raw font-face key + exact font profile + feature/scale kind. No cross-line, cross-owner, page-wide or mixed-font pooling. Unknown fonts use the default profile but distinct raw names remain distinct cohort keys.
6. **Separate frames by purpose.** A script/base local frame uses the exact base glyph quad (or grammar-selected unique anchor for a composite base). A row frame uses a deterministic common basis from eligible ordinary-text glyph quads in one exact page/owner/region/coordinate-space/writing-mode scope. A row frame is not a substitute for a pair-local base frame.
7. **No empirical threshold is introduced.** Numerical error bounds are numerical analysis, not family cutoffs. Geometry dispersion, provider error, baseline uncertainty and empirical coverage remain separate. Until a provider-error model and M1-B are independently qualified, `ScriptPositionEvidence.measurement_uncertainty_status` remains `unavailable`; normalized intervals that depend on that missing uncertainty are unavailable.

## 3. P4-derived character quad evidence

### 3.1 Existing model extension

Add the already specified frozen `GlyphGeometryEvidence` to `specialists/notation_evidence.py` and attach it as optional `SpatialObservation.glyph_geometry`. Use the exact schema in immutable shared contract §5.9.1 / source block `B0058`:

- `evidence_id`: SHA-256 of canonical JSON of all other fields.
- `status`: `available | unavailable | invalid | not_attempted_budget`.
- `coordinate_space_id`; optional ordered `ul,ur,ll,lr` corners.
- `evidence_source`: `pymupdf_recovered_char_quad` for this derivation; `basis_kind="provider_quad_basis"`, never `provider_affine_matrix`.
- Exact P2 source address, observation ID and nested path; PyMuPDF and MuPDF runtime versions.
- Determinant, 2-norm condition number and numeric-error interval when a usable basis exists; bounded reason code otherwise.

Existing `origin`, `bounds`, `text`, style, P2 identity and P1 archive remain unchanged. Unavailable/invalid/budget-skipped values carry no usable basis.

Extend the existing `PageSpatialMap` with a typed derivation-coverage record (fields on the existing model, not a parallel model): `glyph_geometry_status: Literal["observed","checked_absent","partial","unavailable"]`; `glyph_geometry_attempted_count: int`; `max_glyph_quad_derivations: int`; `glyph_geometry_frontier_source_address_id: str | None`; `glyph_geometry_frontier_nested_path: tuple[str | int,...] | None`; `glyph_geometry_frontier_digest: str | None`; `glyph_geometry_reason: Literal["runtime_mismatch","runtime_unverifiable"] | None`; and the four explicit archive/current PyMuPDF/MuPDF version strings used in the runtime comparison. The limit must be positive and attempted count cannot exceed it. A frontier requires `status="partial"`, attempted count equal to limit, complete locator and digest. `checked_absent` requires zero RAWDICT characters and zero attempts; `observed` requires every character quad available and no frontier;  `unavailable` requires `runtime_mismatch` or `runtime_unverifiable` and zero attempts; `partial` covers per-character failures and/or a budget frontier. A partial derived facet does not make P1/P2 page observations incomplete.

### 3.2 Deterministic derivation algorithm

Add `import pymupdf` to the existing `notation_evidence.py` module. Extend the existing RAWDICT text-span branch of `build_page_spatial_map`; do not create a second extraction pass.

1. For each `text_span`, take `(block_index,line_index,span_index)` from its exact `SourceAddress.native_position`. Resolve exactly one supporting `text_rawdict` span through that span's existing P2 `EvidenceLocation`. The RAWDICT character at index `i` is exactly `raw_span["chars"][i]`. Do not correlate trace and RAWDICT by array index.
2. If no RAWDICT `text_character` observations exist on the page, set `glyph_geometry_status="checked_absent"` with zero attempts and no frontier; no provider call or runtime match is needed.
3. For every span with characters, resolve the parent text-block observation's `attributes["line_geometry"]`; require exactly one line record for `line_index` and a finite nonzero two-component `direction`. Missing/ambiguous direction makes those characters unavailable; do not borrow a neighboring line's direction.
4. Read the current binding exactly as the capture worker does: `str(getattr(pymupdf, "VersionBind", getattr(pymupdf, "__version__", "unknown")))` and `str(getattr(pymupdf, "VersionFitz", "unknown"))`. Compare these with `archive.manifest.runtime.pymupdf_version` and `archive.manifest.runtime.mupdf_version`. If either differs, do not call the provider; set the derived facet unavailable with `runtime_mismatch`. If either current or archived version is missing/unknown, do not treat two `unknown` values as a match; set `runtime_unverifiable` and do not call the provider. There is no `pymupdf_runtime()` helper in the reviewed source baseline.
5. For each attempted character call `pymupdf.recover_char_quad(tuple(line_direction), raw_span, raw_char)`. Store returned `ul,ur,ll,lr` in that order, finite and in the same `mupdf-top-left-y-down-unrotated` coordinate space as the archived RAWDICT geometry.
6. Attach the evidence to the existing `text_character` observation whose locator is the exact source address plus nested path `("chars", i)`. Do not add an observation, address or evidence location.
7. A provider exception/nonfinite corner is unavailable; finite but zero-area/degenerate/inconsistent quad is invalid for quad-basis use. Continue other characters. A skipped character is `not_attempted_budget`; it is not checked absent.

Use one shared `MAX_PAGE_CANDIDATE_TOKENS = 50_000` constant in `notation_evidence.py`; import it into `notation_candidates.py` so the existing `max_tokens` default and quad-derivation cap cannot drift. Extend `build_page_spatial_map(archive, source_index, page_number, *, max_glyph_quad_derivations: int)` with a required keyword-only cap. The orchestration caller passes that same constant to `build_page_spatial_map(..., max_glyph_quad_derivations=MAX_PAGE_CANDIDATE_TOKENS)` and `build_notation_candidate_set(..., max_tokens=MAX_PAGE_CANDIDATE_TOKENS)`. The reviewed baseline has `build_notation_candidate_set(max_tokens=50_000)` but `build_page_spatial_map` currently has no cap parameter; no existing vertical-slice adapter was located in the inspected source modules, so implementation must update the real call sites rather than assume an adapter exists. Count an attempt immediately before the provider call in deterministic P2 source order. At the limit, record the exact first unattempted source locator, attempted count, limit and frontier digest; leave all later RAWDICT character observations present and marked `not_attempted_budget`. No new independent budget is introduced. Runtime mismatch makes the quad facet unavailable; it does not invalidate P1/P2 observations.

The reviewed `PageSpatialMap` currently has no stored ID or digest method. Add a pure deterministic `page_spatial_map_id(spatial_map)` helper in `notation_evidence.py` that hashes canonical JSON containing the complete `model_dump(mode="json")`, a `GLYPH_GEOMETRY_DERIVATION_VERSION` constant, runtime versions, every character status/quad and the budget frontier. Use that digest wherever the downstream policy contract requires `spatial_map_id`; do not add a second map model or mutate P2 identity. CaptureArchive, P1 profile v6 and P2 SourceObservationIndex digests remain unchanged.

## 4. Local coordinate frames

### 4.1 Glyph-local frame for a pair

For the exact base glyph quad, let

`u = ur - ul`, `v = ll - ul`, and `A = [[u_x,v_x],[u_y,v_y]]`.

For page point `p`, solve `A z = p-ul`. Do not use dot products as a substitute for the inverse unless orthogonality has been established. The fourth-corner residual is `lr - (ur + ll - ul)`.

Require finite corners, finite nonzero determinant and finite singular values. Let `kappa_2 = sigma_max/sigma_min`; use `gamma_64 = (64 eps)/(1-64 eps)` and relative inverse-error bound `kappa_2 * gamma_64`. If nonfinite or >=1, local coordinates are unavailable. Otherwise retain the propagated interval; do not reject a finite but wide interval with a fixed condition-number cutoff. Check fourth-corner residual against the numerical bound `gamma_64 * max(1, max_abs_corner, ||u||, ||v||)`. Failure invalidates affine-frame use but retains raw corners.

A composite base requires the unique grammar/component-role anchor glyph. If no unique anchor exists, do not choose the nearest glyph; preserve the alternative and mark pair-local geometry unavailable.

### 4.2 Common writing frame for row membership

Construct one frame per exact `(archive,page,owner_path,region_id,coordinate_space,wmode,line-direction)` scope. A region may be absent only when all members have the same explicit no-region state; multiple/competing region assignments remain separate alternatives and are never unioned.

At this graph-building stage lexical/semantic roles do not yet exist, so the implementation cannot reliably label a character “ordinary text.” Use all valid text-character quads in this exact scope; sign-aligned direction vectors determine orientation, and the componentwise-median edge lengths are only a coordinate gauge. Row membership is invariant to a positive common normal-scale choice. Do not use largest font size to select frame orientation or a semantic role. For each valid text-character quad:
- derive `u_i=ur_i-ul_i` and `v_i=ll_i-ul_i`;
- sign-align `u_i` to normalized RAWDICT line direction `d`, and `v_i` to the expected normal `n=(-d_y,d_x)` (with the writing-mode orientation rule);
- compute componentwise medians `u_bar`, `v_bar` and a deterministic origin from componentwise medians of `ul_i`;
- record sorted contributing observation IDs, each aligned vector, residuals, median/MAD and a canonical basis digest.

The basis matrix is `A_frame=[u_bar v_bar]`. In `quad_basis` mode, `line_direction=unit(u_bar)` and `normal_direction=unit(v_bar)`; in `direction_only` mode they are `d` and `n`. Set frame origin to the componentwise median of contributing `ul_i` points. Compute `writing_frame_id` from canonical JSON containing archive ID, source-index digest, page, exact owner path, exact region state/ID, coordinate space, writing mode, normalized direction, frame capability, sorted contributing observation IDs, origin, basis vectors, residual summary and algorithm/rule version. Require finite/nondegenerate basis and useful numeric-error interval under §6.7.4. Do not invent an empirical residual cutoff. If residuals cannot be explained by the propagated numerical interval, or form competing modes, mark the frame ambiguous/unavailable and retain direction-only candidates where allowed. Do not select the first glyph, largest font or most convenient cluster.

Transform every glyph-quad corner through the inverse common basis relative to the common origin. The second coordinate gives its normal interval; the first gives its along interval. A common basis is affine-qualified only for transform classes actually preserved by all contributing recovered quads and passing metamorphic tests.

### 4.3 Direction-only fallback

When no usable common quad basis exists, use finite nonzero trace `dir=(dx,dy)`, normalized `d`, and `n=(-d_y,d_x)`. Project all four AABB corners and label the frame `direction_only`; intervals are conservative and are not affine-qualified. Require exact trace observation IDs, `wmode`, coordinate space and line identity. Missing/zero direction or incompatible coordinate spaces means unavailable geometry. For `wmode=1`, require a valid quad basis and dedicated vertical-writing fixtures; do not silently apply the horizontal direction-only fallback. Direction-only evidence may seed a candidate but cannot qualify a vertical row/matrix relation.

## 5. Row model and algorithm

Replace page-y-only fields in the existing models; do not create a second row detector:

- `ScriptPositionEvidence` retains its existing page-point `along_*`/`normal_*` values and baseline fields, and adds optional `writing_frame_id: str`, `writing_frame_mode: Literal["quad_basis","direction_only"]`, `writing_frame_origin: tuple[float,float]`, `writing_frame_bounds: tuple[Interval,Interval]` (along then normal), `writing_frame_numeric_error_bound: float`, and `glyph_geometry_evidence_id: str`. The frame ID, mode, local origin and local bounds are all-or-none. `writing_frame_numeric_error_bound` is required for `quad_basis` and absent for `direction_only`; `glyph_geometry_evidence_id` is required for `quad_basis` and absent for `direction_only`. `writing_frame_origin` is the glyph origin expressed in the common writing frame. For `quad_basis`, local origin/bounds are dimensionless coordinates under the median glyph basis; for `direction_only`, they remain page points under unit `d/n`. A hypothesis never mixes modes. Existing page-point fields remain raw diagnostics.
- `NotationRelationshipCandidate` adds optional `writing_frame_id`; it is required for `owner_scoped_geometry_pair` and included in the candidate digest. That kind requires non-null coordinate space, exact owner path, `candidate_basis="non_line_of_sight_geometry"` and `visibility="not_evaluated"`.
- `PageGeometryCandidate` keeps its required page-axis `measurements`/labels and adds optional `local_frame_id`, `local_measurements` and `local_measurement_labels`. These are populated only when both endpoints have the same attributed owner and exact writing frame; otherwise all three remain absent/empty. The page-wide candidate never assigns owner or semantic role.

The remaining row fields are exact: `writing_mode: Literal[0,1]`; normalized page-space `line_direction` and `normal_direction`; `normal_interval: tuple[float,float]` in writing-frame coordinates; and `block_progression_direction: Literal["known","unknown"]` plus `block_progression_region_ids: tuple[str,...]`. `known` requires explicit PageLayoutMap traversal evidence and its region IDs; `unknown` requires an empty evidence tuple and downstream matrix enumeration retains both row orders. Do not invent a page-axis vector or assume top-to-bottom.

- `RowIntervalGroup`: `group_id`, `writing_frame_id`, `normal_min`, `normal_max`, sorted member IDs.
- `RowPairMeasurement`: ordered group IDs, `normal_overlap`, `normal_gap`; within one clique require overlap > 0 and gap = 0.
- `RowHypothesis`: add `writing_frame_id`, `writing_mode`, normalized `line_direction`, `normal_direction`, union `normal_interval`, `block_progression_direction` (known/unknown); retain owner scope, members, interval groups, pairwise measurements and ambiguity status. Remove `top/bottom/vertical_overlap/vertical_gap` compatibility fields. Bump `RELATIONSHIP_RULE_VERSION`.

Generalize `_row_hypotheses_for_group` to operate on local normal intervals:

1. Sort by `(normal_min, normal_max, observation_id)`; use an end-heap sweep.
2. Emit every maximal set with positive pairwise interval overlap. Preserve overlapping competing cliques; a glyph can occur in multiple hypotheses. Touching at exactly zero overlap is not a same-row relation.
3. Group identical intervals, record every pairwise overlap and stable IDs from archive/index/page/frame/interval/member IDs/rule version.
4. Row interval is the union of member intervals. Sort members along `d`, then exact provider source order, then observation ID.
5. Derive block progression only from an explicit `PageLayoutMap` region/traversal relation. Without it, mark progression unknown and retain both row orders in downstream matrix partition enumeration; never assume top-to-bottom or left-to-right.
6. Generated writing-frame row hypotheses are exact-owner scoped and therefore set the retained `owner_scope="single_owner"`; cross-owner or unattributed observations do not enter this frame. A page-root path remains its own isolated scope and never pools with canonical owners. Matrix candidates may combine rows only when page, exact owner, coordinate space and writing-frame ID match. Mixed owners/frames are not merged.

The existing horizontal page-y fixture membership must remain unchanged for ordinary horizontal writing. Vertical and rotated writing use the measured normal, not page-y.

## 6. Pair measurements and bounded enumeration

### 6.1 Neutral graph boundary

Add `relationship_kind="owner_scoped_geometry_pair"` to the existing `NotationRelationshipCandidate`. It is a directed, source-addressed neutral observation pair with exact owner path, page, coordinate space, frame ID, evidence IDs, measurements and labels. It carries no family, parse role, candidate token, P3 claim, semantic disposition, score or acceptance. Reverse direction has a distinct deterministic ID because source/target order changes signed measurements and source/target scale.

Keep existing `provider_sequence`, `writing_direction_adjacency`, `cross_line_projection_overlap` and `bounds_overlap_candidate` meanings. Keep `PageGeometryCandidate` page-wide and page-axis; add optional local-frame ID/measurements only when both endpoints have the same attributed owner and exact frame. Otherwise those fields are absent. It never becomes an owner attribution or role assertion.

### 6.2 Stable numeric measurements

Emit only finite, measurable values with a nonempty unit/meaning label for every key. Missing/degenerate features are omitted, never zero-filled:

- `along_offset_pt`, `normal_offset_pt`: signed target-center minus source-center in source frame.
- `along_gap_pt`, `normal_gap_pt`: nonnegative projected interval gaps (zero on overlap).
- `source_width_pt`, `source_height_pt`, `target_width_pt`, `target_height_pt`.
- `width_ratio_target_over_source`, `height_ratio_target_over_source`.
- `center_distance_pt`, `angle_delta_rad` (minimal axis-angle difference modulo pi, in [0,pi/2]).
- `bounds_overlap_x_ratio`, `bounds_overlap_y_ratio`; `quad_overlap_ratio` only when both valid quads exist.
- `source_order_delta`, `provider_line_delta`.
- `source_font_size_pt`, `target_font_size_pt`.
- `source_local_scale_pt`, `target_local_scale_pt`, `normal_offset_over_source_scale`, `normal_offset_over_target_scale`, `along_gap_over_source_scale`, `along_gap_over_target_scale`.
- `stroke_width_pt`, `path_length_pt`, `endpoint_gap_pt` only for vector-shape pairs.

Project all four bounds corners into the source writing frame before computing extents/overlaps. Interval overlap ratio is intersection length divided by the smaller positive interval length. Quad overlap ratio is convex-polygon intersection area divided by the smaller positive quad area (not IoU); order the polygon vertices as `ul,ur,lr,ll` and use deterministic convex polygon clipping. If either quad is invalid or the area/error interval is not numerically usable, omit the key. Center distance is measured in shared page coordinates. Zero/degenerate denominator makes a feature unavailable. Visibility remains separate and starts `not_evaluated`; an AABB intersection is not proof of occlusion.

### 6.3 Candidate generation without false completeness claims

The current nearest-neighbor helpers are retained as adjacency accelerators only. They must not suppress a farther feasible semantic base/operand because an unrelated glyph is nearer.

Do not build a page-wide all-pairs graph. Production neutral-pair enumeration is owner/region/frame scoped and uses a deterministic along-interval sweep: sort intervals by lower along bound, expire active intervals whose upper bound is strictly before the next lower bound, and compare the current observation against every active observation from a different provider line plus same-line pairs not already represented by exact provider-sequence adjacency. Retain pairs whose local intervals overlap/contact or whose bounded geometry relation is explicitly enumerated by the existing directional/diagonal candidate family. Generate both ordered directions. Charge each attempted comparison before it occurs and each emitted directed edge before allocation against existing `max_geometry_comparisons` and `max_candidate_edges`; on exhaustion fail closed (no apparently complete partial graph). This sweep is an accelerator for a declared candidate universe, not proof that every arbitrary distant pair is relevant.

The resolver's family generators remain the completeness boundary: enumerate all compatible same-owner parse roots/lexical suffixes for scripts and other families under their existing family budgets; join neutral pair IDs when present, but do not require a nearest-pair edge to retain a semantic alternative. A no-edge result is not proof of no feasible semantic pair. Graph builder remains before candidate/token/grammar construction; never add a reverse dependency or mutate the graph after tokenization.

## 7. Scale and uncertainty contract

### 7.1 Runtime descriptive scale

For script-position normalization, follow §5.5.3 and later §5.7 precedence:

1. Resolve exact raw font-face name through the exact `FontProfileRegistry`; unknown names map to default profile but remain distinct raw-face keys.
2. Build ordinary-text cohort for exact owner line, writing frame, coordinate space, writing mode/direction, font profile and raw font-face key. Select the maximum finite positive span size within that cohort to identify the reference population; font size does not identify semantic roles or a base glyph.
3. Use the median positive projected normal glyph extent of that reference population. Prefer valid quad local normal extents; otherwise use all four AABB corners and label `bounds_fallback`.
4. If no usable font-size cohort or positive extent exists, scale is unavailable. No page/other-line fallback and no all-character qualified baseline. Do not try to identify/exclude large operators by font size or geometry at graph-build time. If the maximum-size cohort is a singleton or one correlated glyph run, retain its descriptive median but set dispersion/effective independent sample support unavailable; normalized values remain evidence-only. A potentially contaminated scale cannot qualify a threshold or alter script attachment.
5. For nested scripts, use the immediate base hypothesis's own extent as pair-local scale; retain owner-line scale separately for baseline-relative position. Mixed-font pairs retain separate base/child scale IDs. Never average profiles.
6. Record count, median, MAD, quartiles, min/max, source IDs and run IDs. Deduplicate by source observation ID; correlated characters from one run do not inflate effective sample count. Singleton scale is usable descriptively but dispersion is unavailable; MAD=0 is not zero uncertainty.

### 7.2 Interval propagation

Keep numeric precision, provider bbox error, correspondence uncertainty, baseline uncertainty and empirical coverage as separate fields. The existing producer's uncertainty status remains unavailable until a source-backed provider-error model is qualified. Do not synthesize a 0.5-point error or promote point estimates to exact intervals.

For displacement interval (D=[d_L,d_U]) and strictly positive scale interval (S=[s_L,s_U]), compute all endpoint quotients and retain their min/max. If (s_L le 0), either interval is missing, or the measurement error is unavailable, normalized displacement is unavailable. Statistical intervals state their profile and coverage and are not guaranteed bounds. Numeric basis error alone does not bound provider bbox or correspondence error.

## 8. Worked numerical example

Take a valid base quad:

- (ul=(10,20)), (ur=(18,24)), (ll=(8,26)), (lr=(16,30)).
- (u=(8,4)), (v=(-2,6)), so (A=[[8,-2],[4,6]]), determinant (56), and (kappa_2approx1.4561).
- Let script point (p=(13,18)). Then (p-ul=(3,-2)) and solving (Az=(3,-2)) gives (z=(0.25,-0.5)).

This is not orthogonal: (ucdot v=8). The tempting independent dot projections give approximately ((0.20,-0.45)), not ((0.25,-0.50)). This is why the implementation solves the 2×2 system.

For double precision, (gamma_{64}approx1.4211	imes10^{-14}), so the relative inverse-error bound is approximately (2.07	imes10^{-14}). This numerical bound says nothing about provider bbox accuracy.

If an independently bounded normal displacement is (D=[-3.2,-2.8]) pt and scale is (S=[5.5,6.5]) pt, the four quotients are approximately (-0.5818,-0.4923,-0.5091,-0.4308). The normalized interval is therefore ([-0.5818,-0.4308]), not the quotient of the two midpoints. If provider/baseline uncertainty is unavailable, this interval must not be emitted even though the arithmetic is defined.

**AABB counterexample:** a (10\times4) glyph rotated 45° has an AABB about (9.90\times9.90). Projecting all four AABB corners onto the true normal yields a conservative span about 14 pt, while the glyph's true normal extent is 4 pt. The fallback is safe as an over-approximation but unsuitable as a precise local glyph metric.

**Row counterexample:** intervals [0,10], [8,18], [16,26] yield maximal positive-overlap cliques {1,2} and {2,3}; they do not yield {1,2,3}. Preserve both hypotheses. Touching intervals [0,10] and [10,20] have zero overlap and do not form a row clique.

## 9. Acceptance tests and measurable exit criteria

Extend, do not replace:

- `tests/unit/pipeline/v1/specialists/test_notation_evidence.py`
- `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`
- Existing P1 capture tests remain unchanged.

Required tests:

1. Exact span SourceAddress → parent line_geometry → unique RAWDICT span → character index binding; multiple lines/spans and rotated text.
2. Provider called with exact tuple direction/span/char; no PDF reopen, second text extraction, new SourceAddress/EvidenceLocation or archive mutation.
3. Matching PyMuPDF/MuPDF runtime yields deterministic quad; either version mismatch makes the facet unavailable and provider is not called.
4. Corner order, finite values, fourth-corner residual, zero-area/degenerate basis, missing direction and per-character exception.
5. Exact 50,000 attempt boundary, first unattempted locator/frontier digest, later observations retained as `not_attempted_budget`; page-map status is partial. Also assert no characters → checked_absent; all valid attempts/no frontier → observed; one provider failure → partial; runtime mismatch/unverifiable → unavailable with zero calls and explicit versions; page-map ID changes for quad/status/frontier/version changes.
6. Local inverse agrees with known coordinates for orthogonal and nonorthogonal fixtures; dot-product counterexample above fails the incorrect implementation; singular/unbounded-error frame unavailable; finite wide error interval retained.
7. Common row basis is deterministic under shuffled observations; owner/region/frame isolation; ambiguous/multimodal basis abstains; horizontal legacy membership unchanged.
8. 90° rotation and vertical-writing quad fixtures; direction-only vertical mode unavailable; unknown/reversed block progression remains unknown.
9. Row sweep matches a brute-force maximal-clique oracle on small randomized interval fixtures; preserves competing cliques and exact zero-overlap behavior.
10. Generic pair sweep matches a small-fixture brute-force oracle for its declared pair universe; nearest unrelated glyph does not suppress a farther resolver-level semantic alternative; exact owner/region/coordinate boundaries hold.
11. Candidate/comparison budgets fail closed at limit and limit+1; no silently truncated graph or complete status.
12. Translation, rotation and uniform-scale metamorphic membership; shear/anisotropic cases pass only if recovered quads preserve the common transform; reflection/unproven transforms abstain.
13. Owner-line/font-profile scale isolation; unknown raw font names do not pool; missing/nonpositive scale unavailable; no page fallback; nested scripts use immediate-base scale.
14. All four interval quotient endpoints; nonpositive/missing scale and unavailable provider error produce no normalized interval.
15. Exact marker/Unicode script role may proceed under G06 prerequisites; geometry-only raised/lowered glyph remains unresolved under deferred M1-B.

Exit is satisfied when these contracts are fully specified, the design-only tests above are mapped to the existing test modules, and the adversarial review accepts the scope/capability boundary. Runtime/API fixture qualification and semantic M1-B acceptance remain implementation/qualification gates, not reasons to invent broader behavior in this design. No application source changes are authorized by this task.
