# Stage 4M / M2 — Repository-grounded adversarial gap analysis

## Binding scope decision — native PDF only (2026-12-19)

Owner decision: OCR expansion is out of scope. M2 delivery is limited to native PDF evidence, structural reconstruction, joint semantics, canonical integration and qualification. G13–G14 and all OCR/multimodal expansion portions of other gaps are excluded from implementation, acceptance gates and estimates; retained below solely as historical analysis, not an approved future milestone. No new recognizer, OCR adapter, raster recognition, fusion or provider qualification is required. Preserve existing behavior and report unsupported image-only content without claiming reconstruction. Native provenance and geometry qualification remain mandatory. This decision supersedes conflicting recommendations and scheduling language below.

**Reviewed code baseline:** `balajit/learning_platform`, `feat/dev_canonical_model_impl_p4`, commit `879bc6dca5546033852727afce9aa798dc057b5a`. The current branch head is the latest design-document commit; a GitHub compare from the reviewed code baseline to that head shows 29 commits and only this design document changed (no application or test source changes). **Status:** proposed technical design; qualification gates open. No implementation authorized by this document.

## 1. Evidence and review boundaries

Inputs: project `Google-Report.txt`, `Google Feedback Summary.txt`, `github-url.txt`, `universal_pdf_equation_component_detection_parsing_design.html`, and `latex_geometry_experiment.zip`. The original Google report explicitly lacked repository access; its architectural assertions are hypotheses. The feedback summary records an earlier direct repository audit and independent experiment. This review reopened the Gemini design, inspected the original metric JSON, refreshed branch identity, enumerated the repository tree and retrieved the core notation modules and fraction exclusivity implementation. Findings based on the earlier audit are identified as baseline evidence; absence of a symbol in the inspected modules is not proof of absence throughout the repository. No tests were executed in this review. OCR provider capabilities are not independently verified. Proposed symbol names below are design contracts, not claims that those symbols already exist.

Repository references use the immutable [commit](https://github.com/balajit/learning_platform/tree/879bc6dca5546033852727afce9aa798dc057b5a). In this document S = `src/learning_platform/pipeline/v1/specialists/`, M = `src/learning_platform/models/v1/`. Line ranges refer to this commit. Severity P0 = correctness or integrity blocker; P1 = coverage/qualification blocker; P2 = expansion. Classification: E existing; X extension; Q qualification; N new capability; R reject proposal as stated. N means missing from the inspected V1 notation path, not necessarily the whole application.

## 2. Research errata and mathematical constraints

Direct comparison against `latex_geometry_experiment/opentype_math_metrics.json` in the ZIP (UPM 1000):

| STIX Two Math constant | Previous summary | JSON font units | Correct em | Disposition |
|---|---:|---:|---:|---|
| SuperscriptShiftUp | .354 | 360 | .360 | Gemini confirmed |
| SuperscriptShiftUpCramped | .296 | 252 | .252 | Gemini confirmed |
| SubSuperscriptGapMin | .140 | 150 | .150 | Gemini confirmed |
| FractionRuleThickness | .067 | 68 | .068 | Gemini confirmed |
| AxisHeight | .250 | 258 | .258 | additional correction |
| SubscriptShiftDown | .210 | 210 | .210 | confirmed |
| ScriptScriptPercentScaleDown | 55% | 55% | n/a | confirmed |
| RadicalKernAfterDegree | — | -335 | -.335 | Gemini confirmed |

These are artifact-specific font-table values, not measured PDF offsets or universal thresholds. Rule width .677 pt measured in a PDF need not equal .680 pt nominally: engine rounding and TeX pt versus PDF bp matter. Do not silently substitute one for the other. The ZIP does not by itself establish exact font binary identity for all future documents. Add font digest/version, engine/macro package version and extraction profile to future metric artifacts. Generate summary tables from JSON rather than manual transcription.

Earlier independent experiment: 15 engine/font/size configurations, 10/11/12pt; pdfLaTeX CM/LM, LuaLaTeX LM Math/STIX, XeLaTeX STIX. Nested CM/LM Math/STIX displacements at .25×: .249/.431/.410 PDF points; all inside the existing .5 grouping band. This demonstrates a feature-level counterexample, not measured repository recall. At 10pt standalone subscript normalized displacements .150/.247/.210 differ across fonts; combined scripts differ again. Raised power, prime, degree and annotation can share identical geometry. No inverse geometry algorithm can uniquely recover source semantics for all PDFs. Gemini's chart heading “up to 73%” is not supported by its displayed standalone subscript numbers: (.247-.150)/.150 ≈ 64.7%; any other denominator or corpus must be specified.

Classic TeX TFM parameters depend on math style, optical size, nucleus box height/depth and script pairing. OpenType MATH provides different constants, MathKern, top accent attachment and assemblies; engine and macro package determine application. `SUBDROP=.5pt` is not a classification tolerance. Font names, subset prefixes and PDF producer metadata are weak priors, not engine identity. References: [TeX make_scripts](https://github.com/TeX-Live/texlive-source/blob/trunk/texk/web2c/tex.web#L14884-L14970), [OpenType MATH](https://learn.microsoft.com/en-us/typography/opentype/spec/math), [LuaTeX math implementation](https://github.com/TeX-Live/texlive-source/blob/trunk/texk/web2c/luatexdir/tex/mlist.c), [XeTeX math implementation](https://github.com/TeX-Live/xetex/blob/master/source/texk/web2c/xetexdir/XeTeXOTMath.cpp), [MathML Core](https://www.w3.org/TR/mathml-core/). These are reference sources from the earlier research/design, not freshly audited engine revisions.

## 3. Existing architecture and capability mapping

Retain P1 capture → P2 source index/spatial map → relationship graph → token lattice and bounded Earley/SPPF → neutral resolver + geometry-seeded parse roots → joint graph and interpretations → EquationPayload → canonical composition. Do not introduce a second source index, parser, independent authoritative SLT, or parallel document tree.

| Gemini capability | Existing repository anchor | Status / gap |
|---|---|---|
| RAWDICT, trace, drawing, bboxlog capture | `capture/pymupdf/page_capture.py` 210–320,413–520 | E; G01 |
| independent source identities | S `notation_evidence.py::build_page_spatial_map`, `SpatialObservation`, `PageSpatialMap` | E; G02 |
| page rotation and local line projection | S `notation_relationships.py::_line_metadata`, `_project_point`, `_project_bounds` | E/X; G03 |
| font resources, TFM/MATH, CTM | capture + `_span_font_sizes_by_source` | X/N; G01,G04 |
| ink bbox fallback, Type3/CMap health | capture + spatial observations | X; G01,G02 |
| region triage / columns | `PageLayoutMap`, owner attribution, `NotationScopeQualification`, `PageGeometryCandidate` | E/X; G05 |
| pair-local scripts, nested and competing bases | `ScriptPositionEvidence`, `NeutralScriptBaseCandidate`, `NeutralScriptAttachmentCandidate`, `_neutral_script_attachment_candidates` | E/X/Q; G03,G06 |
| raised roles, prescripts, isotope/tensor slots | `NotationLexicalAlternative`, `GrammarToken`, `NotationInterpretation` | X/Q; G06,G11 |
| rule primitives, stroke/rectangle | `SpatialObservation`, `NotationRelationshipCandidate`, `_fraction_decisions` | E/X; G07 |
| nested fraction ownership | `_resolve_fraction_component_exclusivity`, `ResolvedNotationStructure` | X; G08 |
| accents, arrows, hats, dots, bars | drawing evidence + graph + grammar | X; G09 |
| radical glyph, hook, vinculum, degree | `_RADICAL_OPERATORS`, `_GRAMMAR_RADICAL`, graph | E lexical/X spatial; G10 |
| large operators, calculus, evaluation bars | `_LARGE_OPERATORS`, grammar, joint interpretations | E lexical/X/Q; G11 |
| fences, extensible glyphs, matrices, bra-ket | `_OPEN_TO_CLOSE`, grammar, row hypotheses | E partial/X; G11 |
| units, chemistry, confusables | `_lexical_alternatives`, `UNIT_VOCABULARY_VERSION`, `chemical_symbol_segments` | E/X/Q; G02,G11 |
| bounded SLT/SPPF | `build_sd05_token_lattice`, `parse_notation_tokens`, `PackedParseNode`, `NotationPackedForestNode` | E; G12 |
| semantic lifting and prose context | `NotationExpressionNode`, `NotationInterpretation`, `NotationConstraint`, `_make_interpretation` | E/X; G12 |
| outlined glyphs / shape recognition | drawing observations; no qualified recognizer established | N; G09,G13 |
| raster OCR / deskew / fusion | tree contains `pipeline/document/ocr_provider.py`; V1 notation adapter not established | N integration; G13,G14 |
| provenance / uncertainty | `NotationSourceReference`, `NotationSourceRange`, `ScriptPositionEvidence` | E/X/Q; G02,G03,G14 |
| canonical output | `equation_payload_from_notation_artifact`, `EquationPayload.notation_artifact`, `SpecialistRegistry`, `SpecialistRunner` | E/X/Q; G15 |
| regression / CDM | source oracle scripts, existing notation tests | E/X/Q; G16 |

## 4. Gap register and implementation contracts

**Normative cross-gap contract:** sections 5.1–5.3 govern every empirical decision below. G03/G04 supply measurements and optional metric evidence; G05 supplies scope; G06/G07/G09/G10 produce hypotheses with adjudication references; G08 enforces direct ownership and acyclicity per interpretation; G11/G12 consume alternatives jointly. G15 persists the existing artifact and payload; G16 qualifies candidate recall separately from final decisions. Proposed symbols are not automatically approved new modules. G13/G14 are excluded. No empirical rejection is permitted without independent qualification.

### G01 — Reuse existing native capture evidence; no new capture flow (P1, X)

**Verified current capture contract:** the existing `PyMuPDFPageCaptureWorker` already captures page geometry (displayed page rectangle, PDF MediaBox/CropBox, rotation and the unrotated MuPDF text coordinate-space label), native `rawdict` text blocks/spans/chars and line direction, `texttrace` characters, `bboxlog`, extended drawings, image resources and image occurrences. Image resources retain xref/resource identity; image occurrences retain block index, transform, dimensions and asset digest. This is not merely a resource listing.

The existing `build_page_spatial_map` projects these records into `PageSpatialMap` and `SpatialObservation`: `text_character` has RAWDICT character text/origin/bbox; `text_trace_character` has codepoint, glyph ID, origin/bbox and trace attributes `font`, `size`, `flags`, `wmode`, `dir`, `bidi_lvl`; `drawing_component` retains provider primitive kind, bounds, line/cubic control points and (after the minimal G01 correction) ordered quadrilateral vertices; `bboxlog_event` retains event type, paint sequence and bounds; image resource/occurrence observations retain their existing locators. Parent drawing observations already preserve stroke/fill, width, cap/join, dashes, scissor, opacity and sequence metadata.

**Verified limits:** P1 does not capture a per-character text quad or the complete PDF text CTM/transform chain. `PageFrameEvidence.transform_chain_status` is explicitly `"not_captured"`. RAWDICT/texttrace character bboxes are not glyph outlines. Texttrace font names/sizes are not embedded font-resource identity or OpenType MATH metrics. Drawing cubic bounds are control-point envelopes, not tight curve bounds. The current `_drawing_component_points` preserves points for `l` and `c`, but not the actual four points of a `qu` quadrilateral.

**Change:** do not add a second capture worker, P1 facet, font-resource loader, image-occurrence model or capture-quality model. Reuse `PyMuPDFPageCaptureWorker`, `CaptureArchive`, `CapturedFacetOutcome`, `SourceObservationIndex`, `PageFrameEvidence`, `PageSpatialMap` and `SpatialObservation`. Use the bounded P4-derived `GlyphGeometryEvidence` field defined in §5.9.1/§6.7; it does not alter P1 archive bytes, P2 source identity or capture profile v6. Make one minimal evidence-preservation correction in existing `notation_evidence.py`: add a private `_provider_quad_points` normalizer used by both `_drawing_component_points` and `_drawing_component_bounds`. For provider component kind `"qu"`, it must accept either a PyMuPDF Quad object exposing `ul`, `ur`, `ll`, `lr` or a four-point sequence; normalize to the exact ordered tuple `(ul,ur,ll,lr)` of finite `(x,y)` pairs. `_drawing_component_points` stores those four ordered points in `attributes["provider_component_points"]`; `_drawing_component_bounds` derives the same AABB from those exact points so bounds and points cannot disagree. If neither representation is valid, retain the drawing observation with geometry unavailable; never guess corners or infer points for unsupported primitive kinds. Keep `bounds_basis="control_point_envelope"` for cubic curves.

Font resource extraction, text-matrix/CTM recovery and arbitrary-affine capture are not M2 work. If later required, they need a separately versioned extension to the existing `PyMuPDFPageCaptureWorker` and exact source-addressed transform evidence; never reconstruct an unavailable transform from a bbox and claim it is exact. OCR, raster recognition, deskew and multimodal fusion remain excluded.

**Acceptance:** verify all listed existing facets and their `CapturedFacetOutcome` statuses against a captured fixture; image resource and occurrence identities remain distinct; `qu` point order is stable and source-addressable; malformed/unsupported primitives remain present with unavailable geometry; original archive payloads and source identities are unchanged; no new OCR or capture pipeline is introduced.

### G02 — Evidence correlation and lexical fidelity (P0, X)
**Cause:** independent RAWDICT/trace observations are correct; index-based joins, NFKC, null stripping and Unicode replacement would erase evidence. Glyph ID is font-local, not Unicode.

**Change:** extend `build_page_spatial_map`, `SpatialObservation`, `NotationLexicalAlternative`, `_lexical_alternatives`; proposed `ObservationCorrespondence`, `correlate_glyph_observations`, `derive_lexical_alternatives`. Candidate many-to-many matches based on font resource, origin, bounds, paint order and mapping evidence. Preserve raw codepoint, raw source range, normalized candidate and transformation rule/version. Keep ligatures as one-to-many mappings; null/PUA/control characters become unresolved or explicitly nonsemantic candidates, not deleted source. Confusable substitutions remain alternatives. Never merge two overprinted glyphs solely because positions match.

**Acceptance:** shuffled trace order, ligatures, missing mappings, duplicated paints, Greek/Cyrillic lookalikes, mathematical alphanumeric variants; no invented Unicode, stable IDs and reversible provenance.

#### G02.1 Exact RAWDICT/texttrace correspondence contract

The two P2 streams remain independent source evidence. The RAWDICT `text_character` is the only lexical source for the existing notation tokenizer; `text_trace_character` is supporting glyph/geometry evidence. Correspondence never merges their P2 identities, changes RAWDICT text, or turns a font-local glyph ID into Unicode.

**Record and location:** define frozen `ObservationCorrespondence` in `specialists/notation_evidence.py`, attach the sorted tuple to the existing `NotationRelationshipGraph`, and include it in the graph identity. Define a frozen `ObservationCorrespondenceAlternative` in `notation_evidence.py` with `alternative_id`, nonempty sorted `rawdict_observation_ids`, nonempty sorted `trace_observation_ids`, ordered unique `match_basis` (subset of `exact_font_name`, `exact_origin`, `exact_text_sequence`, `exact_bounds_union`, `same_coordinate_space`) and `rule_version`. Define `ObservationCorrespondence` as one connected component of competing alternatives with fields `correspondence_id`, `archive_id`, `source_index_sha256`, `page_number`, sorted union `rawdict_observation_ids`, sorted union `trace_observation_ids`, sorted `alternatives`, `cardinality` (`one_to_one`, `one_to_many`, `many_to_one`, `many_to_many`), `disposition` (`unique_exact_candidate`, `ambiguous`), `reason_codes` and `rule_version`. Every alternative has at least one RAWDICT ID and one trace ID. A component has disposition `unique_exact_candidate` only when it contains exactly one alternative; more than one alternative is `ambiguous`. Unmatched observations are not correspondence records. Every member ID must resolve to the exact corresponding observation in the same page/map; each correspondence is derived evidence, not a P2 identity.

**Deterministic candidate construction in the existing relationship-graph builder:**

1. Build a lookup from each RAWDICT `text_character` to its parent `text_span` observation by exact `source_address_id`. Read the raw font name only from that exact parent span's `attributes["style"]["font"]` value; read the trace font name from `text_trace_character.attributes["font"]`. A missing/non-string/empty value means `font_match=unavailable`; do not fuzzy-match subset names.
2. Index trace characters by exact `(page_number, coordinate_space, trace_font_name, origin, text)`. Use only finite exact tuple equality for origin and exact string equality for font/text. Trace `source_order=(trace_index,char_index)` is used only to enumerate contiguous runs within one trace span; it is never compared with RAWDICT `source_order`.
3. Emit a one-to-one candidate only when page and coordinate space are identical, font names are exactly equal, origins are exactly equal and RAWDICT `text` exactly equals the trace character's `text`. Bounds are retained and compared as evidence; they do not replace the exact origin/text/font predicates.
4. For a RAWDICT character whose `text` contains multiple Unicode codepoints, enumerate contiguous trace-character runs within one `trace_index`; emit a one-to-many alternative only when the concatenated trace text exactly equals RAWDICT text, the first trace origin exactly equals the RAWDICT origin, font and coordinate space match exactly, and the union of trace bounds exactly equals the RAWDICT bounds. Stop extending a run as soon as concatenated codepoint length exceeds the target text length; empty trace-character text is ineligible. The inverse many-to-one case is allowed only for contiguous RAWDICT characters in the same exact source span whose concatenated text and bounds union exactly equal one trace character's text and bounds; stop at the same length bound. No run may cross a page, trace span, RAWDICT span, owner boundary or coordinate space.
5. Do not use glyph ID as a cross-stream join key: it is font-local and the current capture does not bind it to an embedded font binary/CMap. Do not use paint sequence as a cross-stream join key: RAWDICT characters have no corresponding captured paint-sequence field. Do not use nearest position, index order, approximate origin, bbox tolerance, NFKC or confusable substitution to manufacture a match.
6. Construct the bipartite candidate graph without selecting a maximum matching. If a RAWDICT or trace observation participates in more than one alternative, retain every alternative in the same connected correspondence component and mark that component `ambiguous`. The component stores the exact alternatives, not just endpoint sets; do not imply a complete bipartite relation and never select a maximum matching. A unique one-to-one or one-to-many alternative is still a `unique_exact_candidate`, not a source merge or a semantic decision. If no exact group exists, add the observation IDs to graph-level `unmatched_rawdict_observation_ids` or `unmatched_trace_observation_ids`; keep both original streams. These sorted tuples are exact complements of the correspondence groups on their respective sides.
7. Treat each exact one-to-one/run match as one ObservationCorrespondenceAlternative. Connect two alternatives when they share at least one RAWDICT ID or at least one trace ID; compute deterministic connected components over that incidence graph. Each component becomes one ObservationCorrespondence; its disposition is unique_exact_candidate for exactly one alternative and ambiguous for two or more. Derive alternative_id as SHA-256 over archive/index/page, ordered RAWDICT IDs, ordered trace IDs, exact match_basis fields and rule version. Derive correspondence_id as SHA-256 over archive/index/page, sorted alternative IDs, sorted union observation IDs and rule version. Sort all IDs before digesting; never depend on dictionary iteration order.

**Boundedness and atomic graph publication:** correspondence comparisons and groups consume the existing shared graph budgets: `max_geometry_comparisons=1_000_000` and `max_candidate_edges=100_000` (the same counters used by neutral relationship-pair generation). Do not create separate correspondence budgets or double the page allowance. Count each attempted correspondence/run comparison before evaluation and each emitted ObservationCorrespondenceAlternative before allocation against the shared comparison/edge budgets; also count each connected component before allocation. If either shared limit is exhausted, raise the typed `NotationEnumerationLimitError` carrying the complete `NotationEnumerationReport`; publish no partial `NotationRelationshipGraph`, correspondence tuple or unmatched-ID accounting. The vertical-slice adapter converts only this expected resource-limit error to a partial result with no graph/candidate/resolution/artifact and leaves B unchanged. Programming errors and integrity failures still propagate as failed results; they are not reclassified as resource exhaustion.

**Consumption:** `build_notation_candidate_set` continues to tokenize the exact RAWDICT `text` and preserve its current source ranges. It may attach sorted correspondence IDs as supporting provenance to a token, but must not replace text or add a lexical alternative solely because trace Unicode differs. Resolver measurements may read font/size/glyph attributes only through the exact trace observation IDs in the correspondence record. An ambiguous/unmatched correspondence contributes no trace-derived lexical or font prior. If no correspondence is available, the existing RAWDICT-only path remains valid.

**Examples and adversarial cases:**
- RAWDICT `"x"` and one trace `"x"`, exact font/origin/space: one candidate pair.
- RAWDICT `"fi"` and contiguous trace `"f","i"`, exact concatenated text, first origin and bounds union: one-to-many candidate; RAWDICT remains the lexical token.
- Two trace paints of the same `"x"` at the same origin/font: both pairs survive and the correspondence is ambiguous; do not choose the later/nearest one.
- RAWDICT `"0"` and trace `"O"`: no correspondence and no automatic confusable substitution.
- RAWDICT private-use codepoint with trace glyph ID but no exact Unicode match: unmatched; glyph ID remains trace-only.
- Shuffled trace collection order: identical correspondence IDs and disposition after sorting by exact trace locator, not a false index join.

### G03 — Rotation-aware pair geometry, local scale and uncertainty (P0, X/Q)

**Verified current evidence:** `PageSpatialMap` exposes `text_trace_character.origin`, axis-aligned `bounds` and trace attributes `dir`, `wmode`, `size`, `font`, `flags` and `bidi_lvl`. `PageFrameEvidence` records page boxes and rotation but sets `transform_chain_status="not_captured"`. `build_notation_relationship_graph` already has `_project_point`, `_project_bounds`, `_nearest_projection_pairs`, `_nearest_diagonal_pairs`, `_geometry_pair_measurements` and `_row_hypotheses_for_group`. `PageGeometryCandidate` retains page-axis measurements. `RowHypothesis` is currently a page-y interval-overlap clique. `_span_font_sizes_by_source` and its largest-font cohort median are provisional scale/baseline evidence, not a reliable expression nucleus.

**Important correction:** the earlier glyph-local affine formula `q=A_b^{-1}(p_a-p_b)` assumed a valid provider character quad and a captured affine transform. Neither exists in the current P1/P2 contract. No provider-supplied text quad or full CTM is captured. §6.7 defines the bounded P4-derived `GlyphGeometryEvidence` quad from archived v6 RAWDICT via the pinned `pymupdf.recover_char_quad` call; it is derived evidence, not a provider affine matrix. It supports a local glyph basis only to the extent the recovered corners preserve the relevant geometry. Do not claim that it recovers the original PDF text matrix, full CTM, arbitrary shear or reflection.

**M2 supported frame:** extend existing `ScriptPositionEvidence`, `NotationRelationshipCandidate`, `PageGeometryCandidate` and `RowHypothesis`; keep helper functions inside `notation_relationships.py`. Reuse the P4-derived `GlyphGeometryEvidence` from §6.7; do not add parallel `LocalGeometryFrame`, `EffectiveScaleEvidence`, `MeasurementInterval` or `PairGeometryEvidence` model families.

For a script/base pair, use the exact base glyph quad (or exact grammar-selected anchor glyph for a composite base). With ordered corners `ul,ur,ll,lr`, define `u=ur-ul`, `v=ll-ul`, and `A=[u v]`; map a page-space point `p` to local coordinates by solving `A z=p-ul`. Use the quad's fourth-corner residual, determinant, condition number and propagated numeric-error interval from §6.7.4. Do not replace the inverse with dot products when the basis is nonorthogonal. If no valid quad exists, fall back to the rotation-aware `dir/wmode` frame and projected bbox described below; label it `direction_only` and do not claim affine qualification.

For a compatible line/region row frame, do not choose one arbitrary reference glyph. Derive a deterministic common basis from all valid ordinary-text quads in the same page/owner/region/coordinate scope: sign-align each along-edge vector to the RAWDICT line direction and each normal-edge vector to the expected writing normal; compute componentwise robust medians for the two basis vectors; record all contributing observation IDs, per-glyph residuals, median/MAD and the basis digest. A high or multimodal residual distribution makes the frame unavailable/ambiguous; it is not resolved by choosing the first glyph or largest-font cohort. Invert the common basis only when finite, nondegenerate and its propagated numeric-error interval is useful under §6.7.4. Preserve page-axis measurements as raw diagnostics in `PageGeometryCandidate`; `RowHypothesis` uses writing-frame normal intervals as its authoritative grouping fields and does not retain page-y compatibility grouping fields.

The rotation-only fallback uses finite nonzero trace `dir=(dx,dy)`, normalized `d=dir/||dir||` and `n=(-d_y,d_x)` in the captured MuPDF top-left/y-down coordinate space; for point `p`, retain `u=p·d`, `v=p·n`. Project all four axis-aligned bbox corners and label the result conservative. Require `wmode`, `dir`, coordinate space and exact trace observation IDs. Missing/zero direction, incompatible spaces or unsupported vertical writing yields unavailable geometry, not a guessed frame.

Normalize vertical displacement by the median projected normal glyph extent in a compatible owner/line/font-size cohort; use the §5.2 fallback order only when the cohort is insufficient. Preserve separate horizontal/vertical scales, raw distances, normalized intervals, uncertainty and fallback reason. Nested scripts use the immediate base hypothesis scale, not the page's largest-font median. Font size alone never selects the base. Extend `PageGeometryCandidate` with optional local-frame ID and local measurements; extend `RowHypothesis` with writing-frame ID, mode, normalized directions, normal intervals, block progression and ambiguity status as specified in §6.5.3.3.

**Uncertainty:** for displacement interval D=[dL,dU] and strictly positive scale interval S=[sL,sU], normalized interval is the min/max of the four endpoint quotients. If sL<=0 or scale is unavailable, normalized displacement is unavailable. Separate numeric precision, provider bbox uncertainty, correspondence uncertainty, baseline uncertainty and empirical coverage. A statistical interval must state profile and coverage; it is not a guaranteed bound. Bounded measurement is necessary but not sufficient for classification qualification.

**Capability boundary:** the P4-derived quad basis supports local orientation/scale normalization when the recovered corners preserve the relevant glyph geometry. It is not the original PDF text matrix or full CTM. Translation, rotation and uniform scale are required metamorphic cases; nonorthogonal/sheared or anisotropic cases are supported only when the recovered quads preserve the same common transform and tests prove stable membership. Reflection and any transform class not proven by those tests remains unresolved/unsupported. If full PDF text-matrix/CTM invariance is mandatory, G03 remains incomplete until an exact transform source is independently verified; never infer it from bboxes or font names.

**Acceptance:** translation/rotation/uniform-scale metamorphic tests; common-affine metamorphic tests only when recovered quads preserve the transform; mixed owners/frames; nested scripts with pair-local bases; baseline contaminated by large operators; zero/unknown scale; degenerate/inconsistent quads; vertical writing unsupported disposition; shear/reflection explicitly abstain unless independently proven; no universal epsilon. Report candidate recall separately from final precision and abstention.

### G04 — Optional font metrics are unavailable evidence, not a new subsystem (P1, N)

**Verified current evidence:** `text_trace_character` retains provider font name, size, flags and writing mode. The existing capture worker does not capture embedded font-resource identity, a verified typesetting-engine identity, TFM files or OpenType MATH tables. A font name or subset name is not proof of binary identity or metric compatibility.

**Change:** M2 does not add `FontMetricProfile`, `MetricProvenance`, `load_tfm_metrics`, `load_opentype_math_metrics`, font downloads or a font-resource loader. Keep font identity as weak profile evidence in the existing `EffectiveMathPolicy`; unknown/unverified font identity resolves to the mandatory default policy. Record metric evidence as unavailable unless an exact embedded resource and its digest are already available through an existing source contract. The common policy evaluator may consume optional metric intervals if a later, separately qualified source supplies them; it must not infer MATH constants from font names or nominal point size.

Metric absence never blocks a syntax/geometry hypothesis that is otherwise supported, and never supplies fabricated default metrics. Font metrics may constrain feasible layout only; they do not choose mathematical meaning or replace geometry evidence.

**Acceptance:** missing metrics, subset fonts with identical names but different binaries, Type3 fonts and unsupported MATH tables remain explicit unavailable evidence; syntax candidates survive; no external font lookup or new processing stage.

### G05 — Region admission and scope in the existing page graph (P1, X)

**Cause:** page-level routing can lose mixed native content; owner attribution and existing scope qualification do not prove every equation region has been found. Nearest-neighbor geometry can cross columns, table cells and unrelated rows.

**Change:** extend only existing `NotationScopeQualification`, `NotationPageRegionReference`, `PageGeometryCandidate`, `RowHypothesis`, `build_notation_relationship_graph`, `_geometry_seed_specs` and `_build_joint_graph`. Reuse the existing `PageSpatialMap`, page-region references, owner paths and row hypotheses. Do not add `NotationRegionEvidence`, `RegionAdmissionDecision`, `plan_notation_regions`, a region-planning stage or a second layout detector.

A region hypothesis retains page number, exact owner path, coordinate space, source observation IDs, source-token IDs, region references, boundary measurements, admission status and coverage disposition. Region proposals are not equations: prose, tables, figure labels, captions and nonmath shapes remain competing nonmath interpretations. Regions may overlap; overlapping regions retain separate IDs and must be reconciled through canonical owner and source-leaf constraints, not flattened into one page-wide equation. Native text and native vector observations may support the same region simultaneously. Image-only regions are explicitly unsupported under the OCR exclusion; they do not become empty equations or disappear from coverage accounting.

**Acceptance:** two columns, table cells, figure labels, multiline equations, rotated native text, mixed native text/vector on one page, prose and image-only content. No cross-owner attachment without explicit scope evidence; region budget exhaustion yields incomplete coverage.

### G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)

**Cause:** `_neutral_script_attachment_candidates` currently uses `_PROVISIONAL_POSITION_GROUPING_TOLERANCE=0.5` page units for raised/lowered, same-level and nested distinction. The producer is explicitly unqualified; neutral base and attachment alternatives already exist. An absolute grouping gate can suppress true candidates before joint resolution. `_MAX_NEUTRAL_BASE_ALTERNATIVES=256` is a resource cap, not correctness evidence.

**Change:** extend the existing `_neutral_script_attachment_candidates`, `_script_decisions`, `NeutralScriptBaseCandidate`, `NeutralScriptAttachmentCandidate`, `ScriptPositionEvidence`, `MathFamilyPolicy`/the registered script-family policy and `NotationStructureHypothesis`. Do not add a separate `ScriptGroupingPolicy` or `qualify_script_position` subsystem. Remove the absolute .5 gate from candidate inclusion, same-level grouping and nested-base eligibility; retain it only in a frozen baseline comparison fixture. Use the G03 P4-derived quad/local-scale features and their uncertainty to retain all plausible bases and groupings. Enumerate left/right, upper/lower, composite and parent-script bases, same-size scripts, multi-token groups, paired and ordered slots. A smaller script is a feature, not a requirement. Native superscript flags are corroboration only.

**Binding M1-B constraint:** §6.7.5 is authoritative. Script geometry is evidence-only and cannot accept/reject a base attachment until the separate M1-B qualification decision is reopened. The policy records `geometry_attachment_qualification="deferred_m1b"`; it does not train or promote the deferred .5 rule. Exact explicit `^`/`_` marker syntax and exact homogeneous Unicode superscript/subscript lexical roles may establish vertical role, but base attachment is accepted only when source-order grammar and owner-scoped structural prerequisites identify one unambiguous base without relying on M1-B geometry. If geometry is needed to choose between bases, preserve alternatives and return ambiguous/unresolved. Ordinary raised/lowered glyphs without explicit marker or exact Unicode role do not become exponents, subscripts, charges or isotopes from position alone.

Record pruned hypotheses and truncation. A cap hit is incomplete, never unique. Keep the 256 per-script cap but count before allocation and preserve deterministic emitted alternatives/frontier. The 15-profile matrix may be rerun for candidate-recall characterization; it does not qualify M1-B or final semantic precision.

**Acceptance:** x_{i_j}, x^{i_j}, x_i^2, x' versus x^2, isotope prescripts, tensor slots, same-size scripts, citations, degree, composite nucleus, ambiguous competing bases and cap exhaustion. Assert candidate retention and stable IDs; geometry-only base attachment remains unresolved under deferred M1-B.

### G07 — Reuse drawing observations and neutral geometry candidates for rule evidence (P1, X)

**Verified current evidence:** `SpatialObservation(kind="drawing_component")` retains provider primitive kind, bounds and points for line/cubic components. The parent `drawing` observation retains stroke/fill, width, cap/join, dashes, scissor, opacity, color and sequence. `bboxlog_event` retains event type, paint sequence and bounds. `PageGeometryCandidate` already links exact observation IDs and carries neutral relationship kind, measurements and measurement labels. A line may have zero-height bbox while its two endpoints and parent stroke width remain available. Cubic bounds are currently control-point envelopes; `qu` points are not currently retained and are added under G01.

**Change:** do not add `RuleGeometryEvidence`, `build_rule_geometry_candidates` or `measure_rule_association` as a parallel evidence subsystem. Extend existing `PageGeometryCandidate` measurements and the existing relationship-graph/resolver helpers. For a line primitive, use its two provider endpoints and parent drawing width/cap/join/paint context. For a cubic, retain control points and the conservative-envelope label; do not pretend the control-point envelope is the exact curve. For a rectangle use its exact rectangle bounds; for a quadrilateral use the four preserved provider points. Filled polygons and stroked paths remain distinct representation kinds. Link child drawing components to their parent drawing observation through the existing P2 source address and nested locator; link paint evidence only when sequence/identity is actually established.

A candidate rule may support fraction bar, radical vinculum, accent, underline, minus, table border or nonmath shape. Geometry relation kinds remain neutral; semantic marker roles (`fraction_bar`, `radical_vinculum`, `accent_mark`) are assigned only in a source-backed `NotationStructureHypothesis` with a `NotationMarkerRoleReference`. A zero-height line is not discarded; overlap ratios with zero-width operands are unavailable, not divided by zero. Stroke width is a provider measurement in its captured coordinate space; without a captured transform do not claim affine-correct effective thickness.

**Acceptance:** zero-height strokes, short/thick fractions, filled rectangles, quadrilaterals, cubic control-point uncertainty, slanted/rotated text, fraction adjacent to table, minus/overbar, binomial without bar and nested structures. Preserve both false-positive and false-negative alternatives of the current fraction overlap rule; no unqualified .5 gate.

### G08 — Recursive containment versus direct ownership (P0, X)

**Cause:** directly inspected `_resolve_fraction_component_exclusivity` (1429–1481) indexes `component_token_ids` by fraction structure and marks every structure sharing a token ambiguous, removing conflicting accepted structures. This is conservative for competing bars, but cannot distinguish a legal ancestor/descendant overlap if component lists include descendants. This is a contract gap, not proof every nested fraction currently fails.

**Change:** extend existing `ResolvedNotationStructure`, `NotationRelationDecision`, `_resolve_fraction_component_exclusivity`, `_geometry_seed_specs`, `_build_joint_graph` and the proposed `NotationStructureHypothesis`/`NotationDirectComponentReference`/`NotationComponentRoleAssignment` records. Do not add parallel `StructureComponentReference` or `StructureContainmentConstraint` models. Add one private `_validate_structure_ownership` validator in `notation_resolver.py`, driven by the versioned `STRUCTURE_KIND_SCHEMAS` registry; it returns typed violations/incompleteness and never mutates the source graph.

Each interpretation has direct role edges (numerator/denominator/etc.) to a token or child hypothesis; transitive token coverage is derived separately. A leaf has one direct consuming parent per interpretation (non-consuming evidence may be shared); a child structure has one consuming parent; containment is acyclic. Alternative interpretations may share leaves. Two incomparable consuming structures claiming the same leaf conflict. Nested example outer frac(inner frac(a,b),c): b belongs directly to inner denominator, transitively to outer numerator; valid. Do not select shortest span to break conflicts; preserve alternatives. Scope constraints must not confuse canonical owner paths with mathematical containment.

**Acceptance:** nested fractions both directions, continued fractions, sibling competing bars, shared rule evidence, cycles, partial overlap, same token in both roles, serialization/reload; verify legitimate nesting accepted when evidence qualified and competing interpretations remain ambiguous.

### G09 — Accent hypotheses use the existing structure and marker models (P1, X/N)

**Cause:** native drawing observations exist, but a qualified shape-to-symbol recognizer and accent attachment rule do not. Nearest overlapping glyph fails for wide accents, italic correction, combining marks and composite nuclei. Bold is not proof of vector semantics.

**Change:** do not add `ShapeHypothesis`, `AccentAttachmentCandidate`, `build_shape_hypotheses` or `build_accent_attachment_candidates`. Use `NotationStructureHypothesis(structure_kind="accent")`, `NotationComponentRoleAssignment(role="accent_base")`, `NotationMarkerRoleReference(role="accent_mark")`, existing `SpatialObservation` drawing/text observations and `PageGeometryCandidate`. The marker reference must resolve to an exact source observation or text token; geometry-only markers have no invented P3 claim coverage. Enumerate all feasible base hypotheses: a token, a grouped expression or a composite multi-token expression. Retain overlapping bases and signed clearance/extent measurements; no nearest-only selection.

Geometry can propose decoration identity (bar, arrow, hat, dot, tilde) only when the source shape evidence supports that candidate. Meaning (mean, conjugate, vector, time derivative, unit vector) remains separate `NotationInterpretation` alternatives constrained by source context. Overline of one or many glyphs is not semantically determined by count. Unknown or unsupported outline geometry remains an unresolved candidate, not a recognized glyph.

**Acceptance:** widehat/overline AB, arrow crossing neighbors, narrow i/j accents, double dot, combining Unicode, detached vector strokes, bold headings and empty-numerator false fractions; all plausible base alternatives retained; no unqualified shape recognizer or overlap cutoff.

### G10 — Radical scope uses existing structure and marker evidence (P1, X)

**Cause:** radical lexical grammar exists (`_RADICAL_OPERATORS`, `_GRAMMAR_RADICAL`), but hook/vinculum assembly and degree geometry are not qualified. A fixed welding formula has ambiguous dimensions; strict radicand bbox containment rejects overhang and metric-box artifacts.

**Change:** do not add `RadicalAssemblyCandidate`, `build_radical_assembly_candidates` or `measure_shape_join`. Use `NotationStructureHypothesis(structure_kind="radical")`, direct `radicand` and optional `radical_index` component roles, `NotationMarkerRoleReference(role="radical_sign")` and optional `radical_vinculum`, existing drawing/text `SpatialObservation` and `PageGeometryCandidate`. A hook may be a text glyph, variant or source-addressed drawing component; a vinculum may be connected, disconnected, clipped or unavailable. Retain all radicand-extent and degree-versus-preceding-power alternatives. Welding is logical association, never mutation of source paths.

Endpoint distance/local scale and endpoint distance/stroke width are separate dimensionless features; neither is a hard gate until independently qualified. Permit overhang and nested radicals when source/grammar roles support them. Font kern/assembly evidence is unavailable under current capture and remains an optional future prior, not a prerequisite.

**Acceptance:** sqrt, indexed/nested radicals, disconnected strokes, no visible rule, long/overhanging radicand, 2³√x ambiguity, checkmarks and V shapes, rotated rules; no .15em hard gate and no path mutation.

### G11 — Structural and domain coverage through existing grammar and hypotheses (P1/P2, X/Q)

**Cause:** existing grammar already contains large operators, vector operators, chemistry and unit vocabulary; lexical recognition is not proof of spatial or semantic completeness. Display/inline does not determine limits; explicit limits/nolimits and operator conventions override. Trailing dx may be multiplication or differential; T may be exponent or transpose.

**Change:** extend existing `GrammarToken`, `build_sd05_token_lattice`, `parse_notation_tokens`, `NotationStructureHypothesis`, `NotationComponentRoleAssignment`, `NotationMarkerRoleReference`, `NotationInterpretation`, `NotationConstraint` and `_geometry_seed_specs`. Do not add parallel `OperatorLimitCandidate`, `OrderedScriptSlot`, `FenceAssemblyCandidate` or `DomainContextEvidence` models/builders.

Use the existing structure schema:
- Operator limits: `operator_bounds` hypothesis with source-backed lower/upper expression roles and matching markers; parent `integral_application`/`large_operator_application` retains operator identity and body.
- Ordered tensor/script slots: `script_cluster` plus ordered `NotationComponentRoleAssignment.ordinal`; do not sort operands by text value or font size.
- Fences: `fence` hypothesis with paired open/close marker references and one enclosed expression; retain competing absolute-value, norm, conditional and bra-ket interpretations.
- Matrices/systems/arrays: `matrix`/ `system`/`array` with ordered component lists, exact cardinalities and row/column hypotheses.
- Differential/operator semantics: retain dx-as-product, differential, derivative fraction and operator-limit alternatives until source-bound constraints adjudicate.
- Domain context: use `NotationInterpretation.domain`, its `NotationSourceReference` values and `NotationConstraint` evidence; upright font and lexicon are soft evidence only.

Support explicit limits/nolimits/displaylimits, inline sum with limits, display integral side limits, partial/mixed derivatives, evaluation bars, inverse-function versus reciprocal, prime versus derivative, transpose versus power, units versus variables, isotopes and chemistry. Domain interpretation adds alternatives; it never rewrites or deletes the source-backed syntax. Reuse the existing grammar families and unit registry; production additions must appear in the admission manifest and schema mapping.

**Acceptance:** explicit limits/nolimits/displaylimits, inline sum with limits, display integral side limits, partial/mixed derivatives, dx as product, f(x) ambiguity, sin^-1, matrix A^T, tensor order, isotopes, bra-ket, units versus variables, balanced nested delimiters. Assert structural and semantic outcomes separately.

### G12 — Joint ambiguity resolution in the existing graph and interpretation models (P0, X)

**Cause:** the existing Earley parser consumes a token lattice; it is not automatically a general 2D parser. `reconstruct_notation_jointly` already combines geometry-seeded parse requests and a joint graph. Gemini's resolved SLT before semantic lifting loses hypotheses; independent parse and geometry commitments can disagree.

**Change:** use the existing `NotationJointGraphNode`, `NotationJointGraphEdge`, `NotationJointGraph`, `NotationInterpretation`, `NotationExpressionNode`, `NotationConstraint` and the new internal `NotationStructureHypothesis`. Do not add `InterpretationSupport`, a second joint graph, a new authoritative AST/SLT, or an independent semantic-resolution pipeline. The fixed-point algorithm in §5.11 runs inside the existing `reconstruct_notation_jointly`.

Extend existing models only where the current fields are insufficient:
- `NotationJointGraphNode`: add optional `structure_hypothesis_id`, `parent_hypothesis_id`, typed `structure_component_role`, typed `parse_component_role` and `policy_digest`; keep the existing `kind`, `owner_path`, source IDs, parse request IDs and grammar-root IDs.
- `NotationJointEdgeKind`: use `direct_component_role`, `recursive_containment`, `marker_attachment`, `policy_adjudication`, `semantic_support`, `operator_scope` and `enumeration_frontier`; every edge retains disposition and exact evidence IDs. Do not add aliases `structure_containment` or `role_assignment`.
- `NotationConstraint.kind`: add `structure_ownership`, `operator_convention`, `semantic_domain`, `candidate_completeness` and `family_policy`; `unknown` remains distinct from `violated`.
- `NotationInterpretation`: add `supporting_hypothesis_ids`, `supporting_joint_node_ids`, `policy_digest`, `complete` and `unresolved_reason_codes`; preserve existing domain, root/node, source-reference, grammar-production, constraint and diagnostic fields.

Hard constraints are source identity, owner/page scope, acyclic direct containment, direct ownership, grammar-role compatibility and exact source coverage. Soft evidence is metric prior, style, font and domain context. Unknown is not false. Semantic context may select among feasible spatial alternatives but cannot manufacture a missing glyph, source observation or qualified measurement. If all feasible interpretations agree on a projection, emit that projection with residual ambiguity; otherwise abstain. Keep syntax and meaning statuses separate. `NotationExpressionNode` is a derived expression view of a selected interpretation, not a competing authority.

**Acceptance:** same geometry with different meanings, semantic context resolves competing spatial attachment only when source evidence supports it, ambiguous f(x), equivalent derivations, cap exhaustion, deterministic IDs, no accepted interpretation relying on a violated/unknown hard constraint. Truncation is incomplete search, never uniqueness.

### G13 — Recognizer admission (excluded)
No new OCR provider, recognizer, crop/render pipeline or model integration in M2. Preserve existing behavior; report unsupported image-only mathematical content.

### G14 — Multimodal fusion (excluded)
No new OCR/native fusion, recognizer alignment or multimodal confidence calibration in M2. Native RAWDICT/trace/vector correlation remains in G02/G07.

### G15 — Canonical composition and orchestration (P0, X/Q)

**Verified existing path:** `CanonicalDocumentMould.create_sealed_baseline` produces sealed A; `ArchiveToMapperAdapter` binds the exact capture; P2 `SourceObservationIndex` and the existing TextFlow → optional List → Footnote handoffs produce one evolving B; TableVerticalSlice is an existing owner-preserving specialist path. `NotationClaimStage` is registered through `SpecialistRegistry`/ `SpecialistRunner`, but the inspected production source does not invoke it from notation reconstruction. `reconstruct_notation_jointly` and `equation_payload_from_notation_artifact` exist; `CanonicalDocumentBuilder` currently has mutation/validation methods but no transaction factory or child-sequence replacement operation. The application `pipeline/document/runner.py` path does not establish a V1 notation invocation or artifact persistence contract.

**Normative implementation:** use the single thin `run_notation_vertical_slice` adapter in the existing `specialists/notation_reconstruction.py` module specified in §6.2.3. Do not add `NotationReconstructionSpecialist`, `register_notation_reconstruction_specialist`, a second document pipeline, a second runner/registry, or a generic composition framework. The adapter consumes the verified archive/A/P2 and the existing table/text-flow/list/footnote results; it validates their document/page/owner ancestry and uses the final Footnote B as the sole working document. It builds PageSpatialMap → PageLayoutMap → policy-independent NotationRelationshipGraph → NotationCandidateSet → one P3 claim result through the injected existing SpecialistRunner → resolver → bounded joint reconstruction. The exact inputs, versions, limits, call order, result fields and failure semantics are normative in §6.2.3.2–.4.

The adapter builds a complete immutable composition plan before mutation. A notation artifact is composable only when its paired internal reconstruction detail and external v2.0 artifact agree, source ranges resolve exactly through P2, direct owner and source interval constraints hold, P3 candidate/claim/terminal accounting is bijective, no required enumeration is incomplete, and no marker/footnote/list reservation or competing artifact overlaps. It applies the plan to a private B copy using the existing `CanonicalDocumentBuilder` with the narrowly specified `for_transaction` and `replace_children_with_sequence` operations in §6.2.3.4; it then validates the entire graph and rechecks sealed A and mapping-report digests. A failure publishes no mutated B. Ambiguous-but-source-complete notation may become one Equation carrying exact source text only; notation-versus-prose ambiguity, partial, unsupported, unavailable and incomplete results do not replace source text.

Typed RAWDICT source ranges are mandatory before composition: TextFlow/TableComposer full-span ranges and ListReconstruction marker-excluded content ranges are migrated to typed model fields; Python codepoint offsets are converted only at exact RAWDICT character boundaries. FootnoteAssociation offsets remain Python Unicode-codepoint offsets into the current TextSegment text and must be preserved/remapped explicitly. The exact source-range partition and inline/display rules are specified in §6.2.3.3–.4. Do not mark the source inventory consumed a second time: TextFlow/Table/List already own those source spans; notation refines their canonical text projection.

**Application adoption remains a separate gate, not part of this adapter.** Do not modify `pipeline/document/runner.py`, `PipelineOrchestrator`, `all_layouts`, `Resource` attachment or persistence payloads until a real application caller, durable artifact contract, reload path and process/document/run identity have been traced and approved. §6.2.2 is the migration gate. This distinction prevents the internal V1 vertical slice from being misrepresented as an already wired application feature.

**Acceptance:** exact tests in §6.6 and §6.2.3: real native-PDF archive → sealed A/P2 → existing owner stages → notation adapter → EquationPayload/CanonicalDocument B → canonical validation/serialization/reload; A and mapping report remain byte-identical; original text is partitioned exactly once; owner paths, reading order, table cells and footnote associations remain valid; repeated execution is deterministic/idempotent or rejects duplicate composition explicitly; failed/partial paths never publish a partially mutated B. Separately, application adoption requires a test of the actual application caller and persisted/reloaded result; a V1 adapter test is not a substitute.

### G16 — Qualification infrastructure (P0, Q)
**Cause:** earlier CI run 50386911787 passed capture (35+3), parser/composition (123), source oracle (21); focused workflow did not run relationship tests. Prior experiment used PyMuPDF 1.26.7 vs repository-reported lock 2.2. No candidate-level precision/recall, transform robustness or calibrated uncertainty established.

**Change:** extend `scripts/build_notation_source_oracle.py`, `scripts/generate_notation_test_pdfs.py`, `tests/fixtures/notation_recognition_oracle`, `tests/fixtures/notation_pdf_generator`, `.github/workflows/ci.yml`; proposed `GeometryQualificationProfile`, `ThresholdQualificationRecord`, `evaluate_notation_geometry`, `test_notation_geometry_metamorphic.py`, `test_notation_multimodal_provenance.py`. Include existing `test_notation_relationships.py`, `test_notation_reconstruction.py`, `test_notation_composition_contract.py`, `test_notation_source_oracle.py` in appropriate CI. Record locked dependency and actual runtime version, engine/font hashes, source labels and fixture digest. Oracle must be independent of implementation predictions; annotate multiple valid interpretations and unobservable semantics. Avoid training/test leakage by grouping source expression families and document/font profiles. Include AP Physics fixture as real-world regression, not sole ground truth.

**Acceptance:** candidate recall, false candidate rate, direct attachment accuracy, structural exact match/tree relation F1, semantic accuracy on identifiable cases, abstention coverage/risk, source coverage, runtime/memory and truncation. Report per profile/component with denominators and uncertainty, not only aggregate. CDM is complementary visual/character matching, not proof of semantic or provenance correctness. Establish baseline and approve target operating points before threshold promotion; no invented accuracy targets.

## 5. Numeric threshold adjudication register

Sections 5.1–5.3 are normative for the entire register. Existing absolute script tolerance is baseline-only; remove its production decision effect in M2-C. Every empirical feature must have a stable rule ID and runtime adjudication reference. OCR rows are excluded, not deferred acceptance criteria for M2.

No proposed empirical cutoff is approved by this review. Qualification requires a declared operand/unit, applicability profile, independently labeled positive and negative cases, boundary tests, held-out validation, operating-point rationale and explicit fallback. A measured font constant is not a classifier threshold.

| Proposal / value | Mathematical issue | Disposition and qualification experiment |
|---|---|---|
| Existing script .5 page units | scale-variant, conflates three grouping tasks | retain provisional only; sweep separately for baseline, same level, nested distinction across affine transforms; G06 |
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
- `MathPolicyCalibrator` is the offline threshold-selection tool only; its input/output and refusal conditions are defined in §5.5.7. It is not called by the PDF processing path. The runtime context builder is not a calibrator and cannot create or qualify thresholds. The calibrator is prohibited from calibrating or qualifying M1-B's deferred `0.5` script measurement/baseline reference; `ScriptMathFamilyPolicy.geometry_attachment_qualification` remains `deferred_m1b` until a separate owner-approved M1-B scope decision.
- EffectiveMathPolicy: archive/index/page identity, construct-family policy ID, font-profile ID, document/page/equation override IDs, provider/capture versions, calibration cohorts and policy digest; evaluate(rule_id, observation IDs, measured features) -> ThresholdAdjudicationRecord. Record rule, scope, raw values, units, normalized values, scale source IDs, uncertainty availability, profile, disposition and fallback. Unknown rule is a configuration error; unknown measurement is not.
- Each rule has a declared feature schema, calibration algorithm/version, qualification state and decision effect. Initial default rules are unqualified evidence-only; no invented numeric priors or probability scores. Family overrides require fixture evidence and explicit version change.

Scale selection for script-position calibration is owner-line local: use the largest available exact-address span-font-size cohort to identify ordinary text, then the median positive projected normal glyph extent of that cohort. If either cohort or positive extent is unavailable, the normalized feature is unavailable; do not fall back to another line/page. For nested script pairs, retain base and child glyph extents and signed offsets separately; the owner-line ordinary-text scale is used only for baseline-relative position. For fraction pairs spanning two lines, retain the numerator-line and denominator-line scales separately as specified in 5.5.3. Never average scales across distinct lines. Never compare em-normalized and glyph-height-normalized samples as one cohort. Cohort key includes archive/page/owner/line, coordinate frame, writing mode/direction, feature and scale kind; unknown role remains unknown. Nonpositive/nonfinite scales or unavailable affine basis yield unknown normalized feature. Preserve raw evidence. Collect count, median, MAD, quartiles, min/max and sorted source IDs per compatible cohort; no learned decision cutoff until independent labels qualify a rule. Zero MAD is not zero uncertainty. A qualified future rule must specify minimum sample size, estimator, bounds, validation dataset and fallback; otherwise use evidence-only mode. Page observations cannot by themselves identify true attachment labels.

Plumbing: leave `build_notation_relationship_graph` policy-independent and preserve its current signature/identity inputs. Build `NotationPolicyContext` once immediately after that graph using the exact spatial-map/graph/manifest triple. Bind the context to the graph ID, spatial-map ID, archive/index/page, provider/capture versions, manifest digest and sorted cohort source IDs. The resolver and joint reconstruction must reject a context whose graph/page/manifest binding differs; they must also reject a changed context digest between stages. Do not add policy fields to `NotationRelationshipGraph` or `NotationCandidateSet`; policy provenance belongs to `NotationResolutionResult`, `JointNotationReconstructionResult`, internal reconstruction detail and the compact external artifact summary. Include policy and cohort records in deterministic canonical JSON digests, sort all identity-bearing collections, reject NaN/Inf, and never change raw observation IDs. Bump only the resolver/reconstruction/policy producer versions whose serialized semantics change. No silent reuse of stale results.

Separate budgets from empirical policies: graph 100000 edges/1000000 comparisons, candidate 50000 tokens/2000 candidate tokens, Earley constructor limits, reconstruction 128 requests/64 tokens and 4096 nodes/16384 edges, resolver 256 neutral base alternatives. Preserve existing defaults initially; expose truncation and affected scope, never treat exhausted search as unique. No font override of budgets.

Tests: add tests/unit/test_notation_policy.py (proposed path, follow existing test layout); default/unknown/mixed families, invalid scales, deterministic input permutation, archive mismatch, affine unavailable, zero MAD, nested scale, no cross-cohort pooling, policy digest changes, serialization round trip. Add integration assertions to existing relationship/candidate/resolver/reconstruction tests. M2-B exit requires these tests plus baseline comparison; no qualified threshold claims.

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

### 5.4 Concrete calibration and bounded enumeration examples

Normative initial implementation: calibration describes observed scales and uncertainty, not learned semantic cutoffs. For each compatible cohort, sort unique source-addressed finite positive measurements; compute median (middle value or arithmetic mean of middle two), MAD (median absolute deviation from median), count, minimum and maximum. Empty cohort is unavailable; a singleton supplies a scale observation but no dispersion estimate; zero MAD does not establish zero measurement error. Do not count RAWDICT and correlated trace observations twice. Store cohort key, sorted source IDs, units and scale method. Use the pair-local base and child scales for pair measurements; for script baseline normalization use only the owner-line ordinary-text cohort specified in 5.5.3. If the required scale is unavailable, keep raw measurements and mark the normalized feature unavailable. No cross-line/page fallback. Never substitute 1 for a missing denominator. No semantic labels enter calibration. For example scales [9,10,10,11,40] give median 10, MAD 1, count 5, range [9,40]; 40 remains in provenance. These are synthetic test values, not qualified priors.

Worked nested script example: upward local coordinates x=(0,0), i=(5,-1.5), j=(8,-2.5), effective scales 10,7,5. Candidate x→i normalized displacement -0.15; i→j -1/7; x→j -0.25. At uniform quarter scale the same ratios result. Retain all three feasible base relationships; neither proximity nor a page baseline can select the recursive interpretation. A tree x[sub=i[sub=j]] owns i directly under x and j directly under i, not twice. Competing x[sub=ij] is distinct. If the actual projection uses y-down normal, convert sign explicitly before applying this example.

Reference bounded enumeration is governed by 5.6. It is not an unconditional all-pairs search: exact overlap/contact pairs use a conservative sweep-line enumerator and brute-force parity tests; nearest projection/diagonal outputs remain explicitly heuristic until a qualified spatial envelope exists. Enumerate role-labelled child tuples in stable lexicographic order, with direct-child ownership disjoint and acyclic containment; memoize by structure kind, role-labelled child IDs and exact source scope. Preserve alternatives as packed references rather than expanding Cartesian products eagerly. Count every attempted pair/tuple, including rejected attempts, before evaluation. Reuse graph comparison/edge and reconstruction node/edge limits; no new empirical geometric cutoff is introduced. On exhaustion, record the frontier and propagate incomplete status. No cross-owner search except where existing scope qualification explicitly permits it.

Adversarial examples: 3 observations yield 3 unordered comparisons and at most 6 directed role evaluations; comparison budget 2 leaves one pair unvisited and scope incomplete. A short fraction with bar width 2 and stroke width 0.5 has aspect ratio 4; retain it as a fraction hypothesis if operands are feasible, not a rejection by aspect ratio. Nested fraction children with overlapping transitive ancestry are valid only along the same ancestor chain, not between sibling subtrees. A mixed-font cohort must not combine incompatible scale methods or writing frames. Tests must verify permutation determinism, scale invariance, missing scale, duplicated correlated evidence, exhaustion and preservation of the original text. No empirical threshold is qualified by these examples.

### 5.5 Adaptive calibration — executable contract and integration

This section turns the family-policy proposal into a concrete contract against the inspected producers. No calibration implementation currently exists; the classes and signatures below are proposed additions, not claims about existing code.

#### 5.5.1 Existing measurements and current decision points

- `notation_relationships.py::_span_font_sizes_by_source` reads positive finite `text_span.attributes["style"]["size"]` keyed by exact source address. `build_notation_relationship_graph` constructs `ScriptPositionEvidence` using the largest captured span-font-size cohort as the line baseline; when unavailable it falls back to all character origins and labels that method `all_character_median_unqualified`. This fallback is not qualified evidence for semantic script classification.
- `notation_resolver.py::_neutral_script_attachment_candidates` and `_script_decisions` use `_PROVISIONAL_POSITION_GROUPING_TOLERANCE = 0.5`. The former uses it to group token positions and nested-base alternatives; it explicitly describes the grouping as unqualified. The latter requires source-supported baseline and bounded uncertainty before accepting script structures; raw nonzero displacement alone is insufficient.
- `_fraction_decisions` contains the current geometric gates: bar width positive; stroke thickness no greater than `max(0.25, 0.1 * bar_width)`; token center within bar x interval; horizontal overlap ratio at least 0.5; operand gap no greater than 2.5 token heights; and numerator/denominator gap imbalance no greater than 1.5 times maximum operand height. These currently determine whether tokens enter above/below sets or whether a fraction is accepted/ambiguous. They must become recorded measurements and policy evaluations, not invisible constants.
- `_nearest_projection_pairs` and `_nearest_diagonal_pairs` are bounded nearest-neighbor searches, not exhaustive feasible-pair enumerators. Their comparison budget raises and returns no partial graph. This is addressed separately in 5.6.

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

#### 5.5.4 Calibration and threshold qualification

Adaptive runtime calibration and threshold qualification are distinct:
- **Runtime calibration** derives per-page scale and robust descriptive statistics from the current archived source evidence. It is deterministic and has no labels or model fitting.
- **Threshold qualification** creates a new immutable `MathFamilyPolicy` version offline from an independently labeled corpus. Split by source document (never by token/character), stratify by construct family and font profile, and freeze the corpus manifest and label adjudication. Evaluate candidate thresholds on a development partition; select thresholds against explicit false-positive and false-negative costs; report precision, recall, F1, false-positive rate, false-negative rate, ambiguity rate and 95% document-bootstrap confidence intervals on a held-out partition. Require minimum sample counts and a predeclared family-specific acceptance target before setting `decision_mode="qualified"`. Until those target values are agreed and measured, no numeric threshold may be declared qualified.
- The held-out oracle must be independent of the same heuristic being tuned. Synthetic PDFs test controlled geometry and invariants but cannot be the only qualification corpus. Include real native-PDF examples with independently reviewed source structure. Never use current accepted outputs as ground truth for their own threshold calibration.
- **Current corpus is not a threshold-qualification dataset.** Part 28 and the current M2-03 adjudication record state that M2-03 remains open: all 44 semantic case adjudications are not accepted as human/domain-expert gold; the AI adjudication file is explicitly `ai_adjudicated_provisional`, consulted prior expected outcomes, and has `production_acceptance=false`; canonical owner paths are absent for all 44 cases. The owner visual-review activity is closed, but that is visual confirmation, not semantic attachment adjudication. Five v1 cases are owner-invalidated, `footnote_ambiguous` and `mixed_math_table_layout` remain open, and the three v2 correction PDFs are visual-only with no v2 P1/P2 binding or semantic outcomes. The provisional held-out split groups six pages from one TeX document; it is not enough independent documents for broad family qualification. Therefore none of these files may be used as labeled threshold truth until a new human-reviewed, source-bound, family/production/owner-context ledger is approved. Existing visual observations may be used to construct fixtures and negative controls, not as semantic labels.

- A policy release stores corpus manifest digest, code/version, feature definition, threshold selection method, sample counts, split IDs, metrics, confidence intervals, reviewer adjudication and rollback predecessor. Any change to feature definition, scale calculation, corpus or threshold creates a new policy version and invalidates qualification until rerun.

#### 5.5.5 Concrete worked normalization example

Suppose the same owner-line ordinary-text reference cohort has projected normal glyph extents `[9.6, 10.0, 10.2, 10.2, 10.4]` PDF points. The scale is median = 10.2 points. A raised token with raw normal displacement `-1.53` points has normalized displacement `-0.15`; a second token at `-3.06` points has normalized displacement `-0.30`. Store the five source IDs, scale source, raw offsets and normalized offsets. These values do not alone prove superscript; they are candidate evidence. If span style sizes are absent, the result is `scale_unavailable`, not a fabricated normalized value.

For fraction candidate bar B, retain raw measurements and calculate `overlap_ratio`, `center_inside`, `normalized_gap_above`, `normalized_gap_below`, `normalized_operand_height`, `normalized_gap_imbalance`, and `stroke_thickness_ratio`. The current values 0.5, 2.5 and 1.5 become historical rule-version values only; do not carry them into the default profile as if validated. A candidate with overlap 0.42, gap-above 0.8 scale, gap-below 1.1 scale and imbalance 0.3 scale remains a recorded hypothesis. The default policy cannot accept or reject it based on those numbers; it reports evidence and unresolved status until a fractions profile is qualified.

#### 5.5.6 Required tests and migration

- Unit tests for missing span sizes, duplicate source references, singleton cohorts, zero MAD, mixed writing direction, rotated coordinate frames, multiple font-size cohorts, invalid NaN/zero sizes, and deterministic digest stability.
- Golden parity tests that record existing raw measurements before changing calculations; normalized features are additive and must not silently change the existing evidence inventory.
- Policy tests proving unknown construct family selects `DefaultMathFamilyPolicy`; unknown/mixed font selects `DefaultFontFamilyProfile`; no family/profile fallback; no threshold means no acceptance; unqualified profile cannot accept; qualified threshold set must match exact construct family/font profile/provider/capture/feature version and digest; page/owner mismatch is rejected.
- Fraction/script regression tests for all current hardcoded boundaries, but expected output is adjudication records and candidate preservation, not the current gate's accepted/rejected output.
- Add `policy_digest` and `policy_version` to graph/resolution/reconstruction/artifact identity. Bump `RELATIONSHIP_RULE_VERSION`, `RESOLVER_RULE_VERSION`, `RECONSTRUCTION_RULE_VERSION`, `GRAMMAR_VERSION` only where their actual serialized semantics change; do not bump unrelated versions.
- The initial shipped profiles are evidence-only. No production semantic decision may depend on a threshold until the held-out qualification gate is met.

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

#### 5.5.8 Measurement uncertainty versus cohort variability

Do not call MAD or the spread of ordinary glyphs a provider measurement-error bound. They describe cohort variability. The current PyMuPDF capture contract supplies coordinates but no declared per-character physical error bound.

Use three distinct fields:
- `cohort_dispersion`: median/MAD/count/min/max of source-addressed ordinary glyph extents or baseline anchors. Descriptive only.
- `numeric_interval`: floating-point computation/serialization bound around a derived feature. Compute `epsilon = 64 * machine_epsilon * max(1, max_abs_input_coordinate)`; propagate through projections and the inverse glyph-quad basis using its condition number. If the basis is ill-conditioned or any input is non-finite, the interval is unavailable.
- `provider_error_model`: one of `unqualified`, `bounded_provider_error`, `provider_point_estimate_qualified`. The present capture provider defaults to `unqualified`; it supplies no physical error bound.

A family rule may use `bounded_provider_error` only when the capture provider explicitly supplies a documented bound. It may use `provider_point_estimate_qualified` only after the offline held-out qualification in 5.5.4/5.5.7 is passed for the exact PyMuPDF/MuPDF version, capture profile, feature implementation and family. That policy must bind those exact versions. If any version/profile/feature digest changes, the rule becomes unqualified. A point estimate plus numeric interval is never enough by itself.

The evaluator accepts only when the feature's numeric interval is wholly inside the qualified rule region **and** the policy's provider-error model is qualified. If provider error is unqualified, the hypothesis remains unresolved regardless of how far the point estimate lies from the threshold. MAD remains a scale/variability descriptor and is never substituted for provider error. This keeps current implementation evidence-only while providing a deterministic path to later qualification.

#### 5.5.8 Family-policy activation matrix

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

### 5.6 Bounded candidate enumeration — exact producers, budgets and incomplete-state semantics

The goal is bounded *candidate recall*, not a bounded number of guesses followed by an implicit claim of completeness. Every enumeration has deterministic ordering, a named budget, an attempt counter, a stable continuation/frontier identity and an explicit completeness status. A budget hit must never be represented as “no candidate exists” or “one candidate is unique”.

#### 5.6.1 Existing limits and where they apply

| Existing producer | Current default | Current behavior / required contract |
|---|---:|---|
| `build_notation_relationship_graph` | 100,000 candidate edges; 1,000,000 geometry comparisons | Currently raises and returns no partial graph on either limit. Keep fail-closed graph publication; include exact stage, limit, count and last stable pair key in the error/report. |
| `build_notation_candidate_set` | 50,000 page tokens; 2,000 tokens per owner line | Already creates a `GrammarResult` with `max_total_tokens` or `max_candidate_tokens`; preserve that status through candidate-set accounting. |
| Earley parser | 20,000 production steps; 100,000 chart states; 100,000 forest nodes; 32 alternatives/state; 64/node | Keep separate parser limits; an incomplete SPPF is not a complete parse failure. |
| `materialize_sd05_earley_result` | 20,000 derivation combinations; depth 64; 64 AST alternatives/span. The current source has no separate expansion-attempt cap. | Add the proposed 100,000 uncached expansion-attempt cap in §6.4; report all hit limits, not only the first. Do not describe the proposed cap as current behavior. |
| `_neutral_script_attachment_candidates` | 256 base alternatives per script group | Current code builds the full `base_groups` dictionary before checking 256. This bounds output but not enumeration work or memory. Fix by counting before insertion and stop at the cap. |
| `reconstruct_notation_jointly` | 128 geometry-seeded requests; 64 tokens/request | Current loop records unprocessed candidate IDs when the request cap or token cap is reached. Preserve that behavior and include an explicit incomplete report in the result identity. |
| Script cluster | 64 operands/cluster (new engineering cap) | More than 64 is incomplete, not silently truncated or classified as invalid math. |
| `_build_joint_graph` | 4,096 nodes; 16,384 retained edges; 1,000,000 edge attempts (new engineering cap) | Replace unbounded edge accumulation with deterministic streaming top-K; count attempts before edge evaluation; report omitted edge count/digest and unprocessed frontier; incomplete graph cannot authorize unique acceptance. |
| Joint structural tuple enumeration (new shared budget) | 100,000 tuple attempts/page (engineering resource cap) | Shared across scripts, fractions, radicals, accents, arrays, systems and operators; count before constructing each tuple; on exhaustion retain alternatives and mark the joint result incomplete. |


Do not silently increase these existing limits. Add `MAX_JOINT_STRUCTURE_TUPLE_ATTEMPTS=100_000` as one shared per-page engineering resource cap for composite child-role tuples and matrix row partitions; this is not a geometric threshold. New sub-budgets must be justified by measured workload and remain separately observable; prefer reusing the existing graph comparison/edge budgets for geometry pair enumeration.

#### 5.6.2 Deterministic bounded enumeration primitive

Use one immutable `NotationEnumerationReport` schema everywhere (models/v1/notation.py):
`report_id`, `stage_id`, `scope_id`, `budget_name`, `budget_value`, `attempted_count`, `emitted_count`, `deduplicated_count`, `rejected_count`, `omitted_count`, `complete`, `last_examined_key`, `first_unexamined_key`, `omitted_ids_digest`, `frontier_digest`, `reason_codes`, `algorithm_version`.
All counts are nonnegative integers and always reconcile: `emitted_count + deduplicated_count + rejected_count + omitted_count == attempted_count`. `omitted_count` counts attempted candidates deliberately not retained by an output cap/top-K selector; `first_unexamined_key` and `frontier_digest` describe unattempted remaining work and are not included in `attempted_count`. `complete=True` requires no omitted candidates, no unexamined frontier, no incompleteness reason codes and exact count reconciliation. `report_id` is SHA-256 over canonical JSON of every field except itself. The same field names and semantics are mandatory in every section; do not use aliases such as `truncated_count`, `remaining_frontier_digest` or `unprocessed_edge_frontier_digest`.

At each attempt, check the stage budget **before** evaluating or allocating the next candidate; increment attempted count exactly once; evaluate hard invariants; deduplicate by the complete semantic identity; emit if admissible. A candidate that was attempted but not retained due to top-K/output cap increments `omitted_count` and updates the streaming `omitted_ids_digest`. When an attempt budget is exhausted, stop deterministically, retain already emitted candidates as partial evidence, set `complete=false`, record `first_unexamined_key` and `frontier_digest`, and mark every dependent semantic decision unresolved due to incomplete enumeration. Do not label the first candidate “unique”. For a stage whose existing public contract is all-or-nothing (the relationship graph), retain the current no-publication behavior but raise a typed `NotationEnumerationLimitError(report)`; never return a graph with an unreported partial edge set.

#### 5.6.3 Script base enumeration

In `_neutral_script_attachment_candidates`, retain current hard structural constraints: same canonical owner, same provider line, provider-sequence predecessor evidence, source-order precedence, and a script group with internally consistent positional evidence. These are identity/ownership constraints, not tunable numeric thresholds.

Replace `base_groups` eager construction with ordered generation:
1. Build script-token seeds without a numeric cutoff. Include a token when (a) it has any of `script_character_candidate`, `unicode_superscript_candidate` or `unicode_subscript_candidate`, or (b) at least one source character has a finite `ScriptPositionEvidence.normal_offset_from_line_reference` different from exactly zero, or (c) its exact source span has a valid font size different from the owner-line ordinary reference size. These are deliberately recall-only seeds: a tiny nonzero offset may create an extra candidate, but it never establishes a semantic role or acceptance. Record the exact admitting signal. These are candidate-recall signals only; they do not classify a token as raised/lowered. A token with missing position but a script-character lexical alternative remains an unresolved seed. Record which signal admitted it.
2. Group adjacent Unicode seed tokens only by exact same-owner provider-line identity, provider-sequence adjacency and source order. Do not merge across whitespace or a broken provider-sequence edge. Since the current code has no qualified per-character uncertainty intervals, do not infer same-level grouping from numeric proximity. Preserve each token as a singleton candidate and enumerate contiguous multi-token groups as additional alternatives, shortest first, up to the per-script group budget. Explicit ^/_ marker sequences are supplied by the grammar parser and are not required to be adjacent Unicode seed tokens. Existing RAWDICT token boundaries remain unchanged.
3. Sort provider predecessor edges by candidate ID and source/target observation IDs.
4. For each eligible script group, enumerate base alternatives from both (a) the existing candidate's `parse_forest_nodes` and complete/partial grammar roots whose kind is `Primary`, `Postfix` or `Unary`, whose exact token IDs end immediately before the script group in significant source order, and whose owner/coordinate/region is compatible; and (b) raw lexical fallback suffixes of the contiguous same-owner provider-sequence predecessor run on the same provider line. Preserve every packed alternative and partial root. For composite expressions spanning provider lines, issue one geometry-seeded `script_base` request over the exact same-owner PageLayoutMap region/token interval (maximum 64 tokens); admit it only if the parser returns a source-complete Primary/Postfix/Unary root. Do not generate arbitrary token subsets. Sort roots by source end, shortest token span, source start, production ID and ordered token IDs; sort lexical fallbacks shortest suffix first. Deduplicate by the complete ordered token-ID tuple plus root/production identity. Do not require base tokens to share a numeric position class with the script.
5. Emit each base group or parse root as a neutral alternative with its signed pair-local geometry features. For a grammar root, preserve the exact root node ID, all packed alternatives, complete token IDs and component role; do not collapse it to the last glyph. The grouping step does not label the base as baseline/raised/lowered and does not use `same_script_level` or `nested_base_supported` as pruning gates. Those functions are replaced by policy feature calculations; same-level relationships are retained as separate hypotheses. If measurement intervals are unavailable, preserve the candidate and mark position unresolved.
6. Before creating a group, check both the per-script cap (currently 256) and a new global per-page base-candidate cap (initial engineering limit 100,000, resource-only). Increment examined count; validate exact token/source-observation bijection and owner/line identity; then emit its `NeutralScriptBaseCandidate`.
7. If either cap is reached, retain deterministic emitted candidates, mark affected parent candidates `unresolved` with `base_alternative_budget_exceeded` or `page_base_candidate_budget_exceeded`, and set enumeration incomplete. Do not erase partial alternatives or allow them to be selected as unique.
8. Preserve parent-attachment links only when the parent candidate was actually emitted and precedes the child in source order. The validator must reject a parent link to a truncated/unemitted candidate.

The current `_PROVISIONAL_POSITION_GROUPING_TOLERANCE=0.5` must be removed from candidate inclusion, same-level grouping and nested-base eligibility in M2-C. It may remain only in a frozen baseline comparison fixture. The new position-policy feature is signed normalized offset plus its uncertainty interval; if the interval crosses zero or is unavailable, position is unknown. A future qualified family profile may classify it, but the initial evidence-only profile cannot.

**Example:** for one script token and a contiguous same-level predecessor run `a b c d`, where `d` is the immediate predecessor, enumerate `(d)`, `(c,d)`, `(b,c,d)`, `(a,b,c,d)` in that order. If the run has 300 tokens, the 256 cap stops after the 256th suffix; it must not first allocate all 300 candidate tuples. Result is partial/incomplete, not a 256-way complete search.

#### 5.6.4 Fraction operand pair enumeration

Current `_fraction_decisions` scans all same-owner tokens and applies center-inside, overlap, gap and symmetry gates before constructing a structure only when exactly one numerator and one denominator remain. This can suppress useful competing operand assignments before joint reconstruction.

Change the resolver to:
1. Retain every same-owner token and every existing complete/partial `Expression` parse-forest root with valid finite bounds and compatible coordinate space as a raw bar-relative measurement record. A parse root's bounds are the union of its source-token bounds; if a component marker contributes geometry, retain that marker separately. Compute center-in-bar, overlap ratio, above/below relation, raw gap, normalized gap and stroke-thickness ratio. Remove the current `max(0.25, 0.1 * bar_width)` stroke-thickness rejection and the old 0.5/2.5/1.5 gates from candidate inclusion; all are recorded features.
2. Form numerator and denominator candidate lists from bar-relative geometry over the exact owner-scoped inventory. Each side contains (a) every existing complete/partial `Expression` parse-forest root whose full source bounds lie on that side, (b) a geometry-seeded `fraction_numerator` or `fraction_denominator` request over the maximal source-ordered token interval for that side (including multi-line spans only within the same canonical owner/region and at most 64 tokens), and (c) source-addressed single-token fallbacks when no complete expression root exists. Every candidate group carries exact ordered token IDs, source-observation IDs, parse-root/alternative IDs (if any), owner path, coordinate space, source interval and bounds. A group needs complete P2 lineage and finite compatible bounds; it does not need an already recognized SD-05 parse or a pre-existing accepted `NotationCandidate`. Attach the existing P2-backed `cross_line_projection_overlap` edge when present and record its absence explicitly. A candidate without projection evidence remains a lower-confidence hypothesis; it cannot satisfy a rule that specifically requires projection evidence. Geometry candidate creation must not be gated on `grammar_candidates` being recognized. Keep lexical operand candidates and grammar alternatives as separate evidence links. Never enumerate arbitrary token subsets; use existing forest roots and the one bounded maximal-interval parse request.
3. Enumerate the Cartesian product of numerator and denominator *component groups* in stable `(numerator source interval, denominator source interval, root/production ID, ordered token IDs)` order, excluding overlapping token leaves, identical token IDs, cross-owner/cross-coordinate pairs and invalid source-order relations. Count each tuple before allocation against the shared structural-tuple budget; count every underlying geometry comparison against the existing page geometry comparison budget and every emitted edge against the 100,000 candidate-edge budget.
4. Each pair receives an immutable hypothesis with bar ID, numerator/denominator token IDs, projection-edge IDs, source IDs, raw and normalized measurements, family policy rule IDs, and disposition. Old overlap/gap/symmetry values are recorded as historical feature values only; default policy does not use them as acceptance gates.
5. Competing bars and shared operands remain distinct hypotheses. Remove global fraction component exclusivity as a semantic deletion rule: model direct role ownership separately from recursive containment. Two fractions may share a token only where the typed parent/child ownership graph permits it; otherwise mark the conflict ambiguous. Never delete the hypotheses from the joint graph.
6. If pair budget is exhausted, preserve emitted hypotheses and set `fraction_pair_enumeration_complete=false`; no emitted fraction can be promoted to accepted/unique while the candidate universe is incomplete.

**Examples:** (1) bar B has projected numerator component roots `N1=(a+b)`, `N2=a` and denominator roots `D1=(c+d)`, `D2=c`; enumerate exactly `(N1,D1)`, `(N1,D2)`, `(N2,D1)`, `(N2,D2)` in the stated stable order, retaining each root's full token set. (2) If no expression root exists, single-token fallbacks `n1,n2` and `d1,d2` produce the same four tuples as unresolved hypotheses. If the remaining tuple budget is 3, emit the first three, report the fourth as unexamined frontier and mark the result incomplete. Do not select the first tuple merely because it was first. The expression `(a+b)/(c+d)` must therefore retain one two-token numerator root and one two-token denominator root, not four independent token-only fractions.

#### 5.6.5 Geometry-pair enumeration and nearest-neighbor limitation

Verified: `_nearest_projection_pairs` visits neighboring primary-axis center groups and stops at the first orthogonal-overlapping neighbor in each direction. `_nearest_diagonal_pairs` likewise searches nearest candidates. These are useful adjacency heuristics, but they are not exhaustive pair enumeration and must not be described as preserving every feasible geometric relationship. A nearer unrelated glyph must not suppress a farther but structurally valid base/script, accent/base, radical/index, operator/limit or fraction operand candidate.

**Adversarial correction — do not implement a page-wide all-pairs production graph.** The initial proposal to enumerate every unordered observation pair in every owner/coordinate cohort is rejected as written. For (n) observations it performs (n(n-1)/2) comparisons before directed role expansion. The existing 1,000,000-comparison cap is reached at only 1,415 observations (1,000,405 unordered pairs); a normal dense text page can exceed that by a wide margin. Applying this proposal inside `build_notation_relationship_graph` would make ordinary pages fail closed and would consume the same budget needed by existing graph construction. The all-pairs algorithm is retained only as a **small-fixture reference oracle**, never as the production candidate generator.

**Production candidate universe — two strictly ordered levels.** The current call signatures establish a hard dependency order: `build_notation_relationship_graph(spatial_map, working_document, layout_map=...)` runs before `build_notation_candidate_set(spatial_map, relationship_graph)`. The graph builder has no token set, grammar roots, P3 claim links or construct-family assignments. It therefore cannot emit script-base, fraction-operand, radical-index, accent-base or operator-role candidates. Do not introduce a reverse dependency or rebuild/mutate the graph after tokenization.

**Level A — source-neutral relationship evidence in `NotationRelationshipGraph`.** Keep `build_notation_relationship_graph` as the existing owner-attribution, provider-sequence, line-of-sight, page-geometry and row-hypothesis producer. Its candidates remain source-observation relationships only. The sole proposed generic extension is `relationship_kind="owner_scoped_geometry_pair"` from §5.6.5.1, generated from exact source-observation endpoints and geometry/owner facts available at this stage. Existing relationship kinds remain unchanged. This generic pair carries measurements, endpoint order, owner/page/coordinate identity and evidence provenance; it carries no mathematical family, parse role, candidate token ID, claim coverage, semantic disposition or acceptance score. Do not add `script_base_candidate`, `fraction_bar_operand_candidate`, `radical_index_candidate`, `radicand_candidate`, `accent_base_candidate` or `operator_component_candidate` to `RelationshipKind`.

**Level B — semantic structural hypotheses in the existing resolver/joint graph.** After the relationship graph exists, build the `NotationCandidateSet`; run the P3 claim stage once; then run the existing `resolve_notation_candidates(spatial_map, relationship_graph, candidate_set, ...)`. The family generators described below execute at this level. They join candidate tokens and complete/partial grammar roots to source observations, generic relationship-candidate IDs, row/region hypotheses and P3 claim-coverage records. Their outputs are `NotationStructureHypothesis`, `NotationDirectComponentReference`, `NotationComponentRoleAssignment` and, where useful, `NotationJointGraph` nodes/edges. They do not create `NotationRelationshipCandidate` records or mutate the input graph. Each hypothesis identity binds the graph ID, candidate-set ID, P3 claim-result ID, exact source/owner/coordinate identities, parent production, role map, policy digest and enumeration report. This preserves the one-way dependency: P1/P2 observations → neutral relationship graph → lexical candidate set/P3 claims → semantic hypotheses → bounded joint reconstruction.

The family/role is part of the hypothesis/component-role identity, not a numeric measurement or a neutral graph edge. Every generated hypothesis has exact archive/page/source-index identity, one canonical owner path, one coordinate space and ordered direct-component roles. Do not infer role from edge direction alone. The family bullets below specify resolver-level hypothesis enumeration, not additional relationship-graph edge kinds.
1. **Scripts:** use existing `_neutral_script_attachment_candidates` seeds and exact provider-sequence runs. For each script group, enumerate every compatible Primary/Postfix/Unary parse root plus every bounded lexical predecessor suffix. Parse roots may span multiple provider lines only when a single existing owner and PageLayoutMap region contain the full source interval; lexical suffix fallbacks remain same-provider-line. Each emitted pair is `base_component → script_group`; preserve packed alternatives and all suffixes until policy/grammar adjudication. No nearest-base selection and no numeric distance cutoff. The existing 256-per-script and proposed 100,000-per-page base-candidate budgets apply before allocation.
2. **Fractions:** for each source-addressed horizontal-rule observation, enumerate every same-owner text token and every complete/partial Expression parse root in the same coordinate space as a possible numerator or denominator using only the signed writing-frame side relation (above/below); do not require an existing grammar candidate, center containment, overlap ratio or maximum gap. The bar-to-token candidates are independent on each side. Enumerate numerator×denominator tuples lazily, excluding identical token IDs, and charge each tuple to the shared structural-tuple budget. Preserve separate line scales and the exact bar/token P2 references.
3. **Radicals:** for each typed radical-glyph observation, enumerate all same-owner Expression/Primary parse roots plus single-token fallbacks with source order/position compatible with an index-side or radicand-side role in the writing frame. For a composite index or radicand, issue one role-specific geometry-seeded request over its maximal source interval (64-token cap) and preserve all packed alternatives. Do not use nearest glyph, a fixed distance, or a presumed index size to prune. The radical sign, index candidate and radicand candidate remain three separately addressable components; indexed-radical grammar prerequisites remain mandatory.
4. **Accents:** for each typed native vector-shape candidate, enumerate all text-token bases and complete/partial Expression parse roots in the same owner and coordinate frame that are source/region-compatible. Preserve all possible bases, including multi-token roots; a composite base is one child hypothesis with its full token leaf set, not one candidate per glyph. A shape without typed accent evidence remains generic drawing evidence and does not create an accent candidate.
5. **Large operators:** for each typed large-operator glyph, enumerate all same-owner Expression/Primary parse roots and bounded maximal-interval token fallbacks in its writing frame as possible lower-limit, upper-limit, body or differential roles. Limits/body may span provider lines only within the same canonical owner and compatible layout region.
- For each source-backed chemical reaction arrow, enumerate same-owner text/parse-root candidates in the arrow-relative upper/lower condition region as `reaction_condition` or `reaction_catalyst` alternatives. Parse candidate intervals through existing `GeometrySeededParseRequest` with both `structure_component_role` and registry-mapped `parse_component_role`, plus parent hypothesis/production IDs; do not create synthetic grammar tokens or a new parser. Retain every compatible candidate, and require `sd07.reaction_condition_attachment` before assigning either semantic role. Role-side measurements are evidence only; grammar and SD-06/SD-07 prerequisites still decide whether a role can be fulfilled.
6. **Arrays/systems:** reuse existing `RowHypothesis`, `PageLayoutMap`, exact owner paths and the recursive grammar/component-role requests in §6.5.3.2–.3. Do not turn arbitrary page-wide aligned text into array cells or system relations.

A generator may prune only by **identity or a necessary structural predicate**: distinct endpoint IDs, exact owner/page/coordinate compatibility, source-token lineage, provider-sequence contiguity where the grammar requires it, or a role's directional half-plane when the role definition itself requires that side. It may not prune by nearest-neighbor rank, maximum distance, aspect ratio, overlap percentage, font-size ratio or an unqualified policy threshold. Missing geometry retains a source-addressed unresolved hypothesis when identity/role scope can still be established; it does not become a zero measurement.

**Reference oracle and parity:** implement a test-only brute-force enumerator for small fixtures (maximum 64 observations per owner scope) that generates the same typed role-compatible pair set without spatial shortcuts. For each production family generator, assert exact candidate-ID set equality with that oracle after applying only the same identity/role/necessary-predicate rules. Add randomized small-page property tests and the adversarial “nearer unrelated glyph, farther valid base” cases. The oracle must reject larger inputs rather than accidentally becoming a production fallback.

**Budgets and memory:** retain the existing 1,000,000 geometry-comparison and 100,000 candidate-edge limits for the relationship graph; apply the 100,000 structural-tuple budget to numerator×denominator, nested child-role tuples and matrix partitions. Add explicit per-family counters to `NotationEnumerationReport` so a script suffix, fraction operand pair, radical role pair, accent/base pair or operator role pair cannot consume another family’s budget invisibly. Count before constructing each candidate. Use lazy sorted iterators; never build a full Cartesian product or an unbounded list of pairs. The worst-case work is still proportional to the typed role-compatible universe and may exhaust the budget; exhaustion is incomplete and prevents unique acceptance. Keep the graph's current all-or-nothing publication contract: if its edge/comparison limit is hit, publish no graph and return a typed limit report with the last examined stable key. The resolver/joint reconstruction may retain already emitted typed hypotheses only when their result explicitly carries incomplete status.

**Candidate basis and LOS:** preserve the existing `provider_sequence`, `line_of_sight` and `non_line_of_sight_geometry` bases. Existing nearest projection/diagonal pairs remain additional `nearest_adjacency_candidate` evidence; they do not define the family candidate universe. Evaluate existing LOS evidence for eligible pairs per §5.6.9, but blocked/unknown visibility never removes a pair. Cross-owner page geometry remains layout/context only and cannot become a direct notation-attachment edge.

**Adversarial tests:** a farther script candidate behind a nearer unrelated token; a non-nearest accent/base pair; two competing fraction bars with the farther bar structurally valid; radical index/radicand candidates with intervening glyphs; a full pair universe at exactly 1,000,000 comparisons and one over; a candidate-edge overflow; and optimized predicate-specific enumerators compared to brute-force exact sets. Assert non-nearest alternatives survive and all budget exits are incomplete/fail-closed as specified.

##### 5.6.5.1 Generic owner-scoped pair measurement keys

Keep the existing frozen `NotationRelationshipCandidate` shape and add `relationship_kind="owner_scoped_geometry_pair"`. Its `measurements: dict[str,float]` uses only these stable numeric keys when measurable (suffix defines unit):
- `along_offset_pt`, `normal_offset_pt`: signed target-center minus source-center in the source writing frame.
- `along_gap_pt`, `normal_gap_pt`: nonnegative projected interval separation; zero when intervals overlap.
- `source_width_pt`, `source_height_pt`, `target_width_pt`, `target_height_pt`.
- `width_ratio_target_over_source`, `height_ratio_target_over_source`.
- `center_distance_pt`, `angle_delta_rad`.
- `bounds_overlap_x_ratio`, `bounds_overlap_y_ratio`; `quad_overlap_ratio` only when both glyph quads exist.
- `source_order_delta`, `provider_line_delta`.
- `source_font_size_pt`, `target_font_size_pt`.
- `source_local_scale_pt`, `target_local_scale_pt`, `normal_offset_over_source_scale`, `normal_offset_over_target_scale`, `along_gap_over_source_scale`, `along_gap_over_target_scale`.
- `stroke_width_pt`, `path_length_pt`, `endpoint_gap_pt` only for vector-shape pairs.

`measurement_labels` contains a nonempty unit/meaning label for every emitted measurement key (e.g. `along_offset_pt: "signed target-source offset in source line frame"`). Missing required features are omitted from `measurements` and reported as unavailable by the family policy/evaluation record; never substitute zero. Non-applicable features are not emitted. Every numeric value must be finite. No candidate score, probability or accept/reject label is stored in the relationship graph.

 Definitions: project all four bounds corners into the source observation's local writing frame before computing extents/overlaps (`x=along`, `y=normal`); width/height ratios are target extent divided by source extent; interval overlap ratio is intersection length divided by the smaller positive interval length; `quad_overlap_ratio` is polygon intersection area divided by the smaller positive quad area (not IoU); `center_distance_pt` is Euclidean center distance in the shared page coordinate space; `angle_delta_rad` is the absolute minimal axis-angle difference modulo π in [0, π/2]; `source_order_delta` and `provider_line_delta` are target minus source. Zero/degenerate denominators make the feature unavailable, never zero.The generic pair uses `candidate_basis="non_line_of_sight_geometry"`, exact `owner_path`, non-null `coordinate_space`, and starts with `visibility="not_evaluated"`. Visibility is a separate observation, not a pair-generation filter. Its `candidate_id` is a deterministic digest of page, coordinate space, owner path, ordered endpoint IDs, relationship kind and relationship rule version. Reverse-directed candidates have distinct IDs and preserve source/target role order.

#### 5.6.6 Geometry-seeded parse request enumeration

`_geometry_seed_specs` currently builds and sorts the complete spec list before `reconstruct_notation_jointly` enforces 128 requests and 64 tokens/request. Refactor it into a deterministic iterator over the existing and newly completed source families. For each typed geometry candidate, first reuse all compatible complete/partial parse-forest roots already present in `NotationCandidate.parse_forest_nodes`; then create at most one maximal source-interval request per required component role when no complete root satisfies that role. The request contains the exact source-ordered token IDs for that owner/region, not all arbitrary subranges. Include cross-line tokens only when a single existing canonical owner and PageLayoutMap region contains them. Preserve each packed alternative and partial root. Then enumerate: script attachment/base candidates; fraction-bar to all same-owner numerator/denominator candidates; radical-sign/index/radicand candidates; accent-shape to simple/composite base candidates; large-operator glyph to lower-limit/upper-limit/body/differential candidates; page-geometry and owner relationships; row hypotheses and matrix row/cell partitions; array/system membership candidates; and all prior fraction/script resolution hypotheses. Preserve source-family priority and stable tie-breakers; no family may be omitted because another family has a nearer candidate. The consumer:
- checks request budget before constructing request identity or invoking the parser;
- records oversized requests as `skipped_oversize` with token count and source IDs;
- records all not-yet-visited source family cursors in a frontier digest when 128 is reached;
- preserves the existing exact-owner validation and grammar/parser/reconstruction version fields in each request identity;
- marks `JointNotationReconstructionResult` incomplete if any source hypothesis is unprocessed or any parse request hits parser/materializer limits.
A partial joint graph may contain useful hypotheses, but it cannot claim global completeness or select a unique structure.

#### 5.6.7 Nested structure enumeration and recursion

Use the SPPF and typed geometry-role edges as the only recursive sources; do not recursively reparse arbitrary overlapping token subsets. Enumerate child structures bottom-up. A parent alternative is legal only if every direct child has a completed parse/hypothesis, child source-leaf sets are disjoint for direct ownership, parent leaf set is the exact union of its direct children plus its own structural-marker leaves, and owner/coordinate/archive identity matches. Count each attempted role-labelled child tuple against the shared per-page `MAX_JOINT_STRUCTURE_TUPLE_ATTEMPTS=100,000` budget before construction; this same budget covers matrix row partitions and all other composite families. Recursive containment is allowed through descendants; direct token ownership is unique within a parent. Cycle detection uses typed node IDs and reports a cycle rather than silently dropping it. Memoization key includes node ID plus remaining depth budget; incomplete expansion results are not cached as complete (see 6.4).

**Nested example:** `x^(i_j)` must preserve three hypotheses: (A) x owns i as superscript and i owns j as subscript; (B) x owns the grouped `i_j` as one superscript subtree; (C) unresolved script grouping. The direct child roles differ; the transitive leaf set may overlap through containment, but a leaf cannot be directly owned by both x and i at the same structural level. Retain all alternatives until qualified evidence and semantic constraints distinguish them.

#### 5.6.8 Completion and downstream safety contract

Propagate enumeration reports from graph → candidate set → resolution → joint reconstruction detail. Internal downstream results carry upstream report IDs/digests; the external `NotationArtifact` exposes only the bounded enumeration summary defined in 5.10, never internal report/frontier IDs. A limit in any prerequisite stage sets aggregate status `incomplete`; downstream may add evidence but may not reset the status to complete. The resolver preserves the existing `NotationRelationDecision.disposition` vocabulary (`accepted`, `rejected`, `ambiguous`, `unresolved`, `unsupported`) and records enumeration completeness separately. The parser preserves Part 30 recognition outcomes; the terminal accounting ledger uses Part 25 dispositions. A no-candidate result is valid only when the relevant candidate enumeration is complete; a limit hit maps to the existing `resource_limit_exceeded`/`limit_exceeded` status, not a new semantic outcome.

**Adversarial acceptance tests:** deterministic output across repeated runs and shuffled input order; exact owner/coordinate boundaries; 256/257 script base boundary; fraction 2×2 and 2×2 with budget 3; geometry sweep equality to brute force; 128/129 request boundary; 64/65 token boundary; parser depth/work/projection boundaries; nested x^(i_j) alternatives; graph budget fail-closed; and no unique accepted result whenever any upstream frontier remains. Assert reports, counts, frontier digests and stable IDs, not only candidate counts.

#### 5.6.9 Line-of-sight and non-LOS evidence — reuse existing relationship model

Part 24 §4.4 requires LOS and non-LOS exploration. The current code already has this foundation; do not introduce a parallel visibility model:
- `notation_relationships.py` defines `CandidateBasis = provider_sequence | line_of_sight | non_line_of_sight_geometry` and `VisibilityStatus = clear | blocked | not_evaluated`.
- `NotationRelationshipCandidate` already carries `candidate_basis`, `visibility`, `intervening_observation_ids`, coordinate space, measurements and source/page-region references.
- `build_notation_relationship_graph` creates provider-sequence edges, writing-direction-adjacency LOS edges, and non-LOS cross-line projection/drawing-to-text overlap candidates.
- The current LOS implementation tests the segment between adjacent geometric character centers against `page_blockers_by_space` using `_segment_intersects_bounds`; blocked pairs remain candidates. Non-LOS projection edges are retained with `visibility="not_evaluated"`.

**Verified limitations and required extension:**
1. LOS is currently evaluated only for adjacent geometric characters in a provider line, not every geometry-seeded relation pair that may connect a base to a raised/lowered token or a drawing component to a text component.
2. Blocker detection uses axis-aligned bounds, not exact glyph quads or drawing-path geometry. It can overstate blocking when a segment crosses an AABB but not the actual glyph/path.
3. Missing/partial geometry is skipped or represented as not evaluated; there is no explicit `unknown` or `possible_blocker` status.
4. Clipping/paint visibility is not fully captured, so visual occlusion cannot be asserted from geometric overlap alone. This is consistent with the M1-C Phase-1 decision: source-neutral geometry/paint evidence is in scope, pixel-level visibility, occlusion and arbitrary-PDF completeness are not.

Keep the existing `NotationRelationshipCandidate` and `CandidateBasis`. Extend `RelationshipKind` with `owner_scoped_geometry_pair`; extend `VisibilityStatus` with `possible_blocker` and `unknown`. Relax the current validator so visibility may be evaluated for `line_of_sight` and `non_line_of_sight_geometry` candidates; `provider_sequence` candidates remain `not_evaluated`. A blocked/possible blocker requires blocker IDs. `VisibilityStatus` is a geometric-intersection evidence field only: `clear` = no geometric blocker found in captured evidence; `blocked` = exact captured native vector path intersects the test segment; `possible_blocker` = only a conservative AABB/provider-recovered-quad/control-envelope intersects; `unknown` = required endpoint/transform/path evidence unavailable; `not_evaluated` = no meaningful segment. None of these values asserts pixel-level visibility or paint occlusion. No new graph or stage. For each geometry-seeded candidate pair with same coordinate space and valid anchors, evaluate visibility within the existing geometry-comparison budget:
- Use exact glyph quad and native drawing path geometry where available. A proven intersection with captured native vector-path geometry produces `blocked` with exact blocker IDs; `blocked` means geometric path intersection only, never visual occlusion. An intersection with a provider-recovered glyph quad produces only `possible_blocker`, because the recovered quad is a bounding envelope, not the glyph's painted ink outline.
- If only an AABB or conservative cubic control envelope intersects, produce `possible_blocker`, not `blocked`.
- If endpoints, coordinate transform, path, clip or paint evidence is missing, produce `unknown`.
- If the complete relevant captured geometry is available and no geometric blocker intersects, produce `clear`; this means no blocker was found in the captured geometry, not that the page is visually unobstructed.
- Preserve the candidate for every status. LOS is evidence only; it is never a hard candidate filter, semantic role, or acceptance criterion.
- Continue to preserve non-LOS candidates with `visibility="not_evaluated"` where a direct visibility segment is not meaningful (e.g. cross-line projection overlap). Do not convert non-LOS to blocked.

**Adversarial fixtures:** clear adjacent text; a glyph between endpoints; a vector line crossing the segment; a segment crossing only the AABB but not the exact glyph quad; a cubic whose control envelope intersects but curve does not; missing quad/path; clipped/paint-incomplete geometry; and a blocked base-to-script pair that remains available to the global solver. Assert candidate presence is identical whether visibility is clear, blocked, possible or unknown; only the evidence field changes.

### 5.7 Cross-section reconciliation and precedence rules

This section resolves conflicts between earlier proposal text and the concrete contracts in 5.5–5.6 and 6.4–6.5. If an earlier subsection differs, this subsection and the later concrete contracts govern.

1. **Policy context is mandatory and explicit.** Remove the 5.2 suggestion to silently construct a default policy when the graph builder receives no policy. Update all callers and tests to construct one immutable `NotationPolicyContext` at the archive/page boundary and pass it through graph → resolver → joint reconstruction. Its default family profile is explicit data, not an implicit fallback path. No mutable global or per-stage recalibration.
2. **Scale fallback is owner-line local only in the first implementation.** Remove the 5.2 suggestion to fall back to a compatible page cohort. Page-wide pooling crosses baselines and owner/region boundaries and is not justified by the current evidence. If the exact owner-line ordinary-text cohort has no usable font-size cohort or positive glyph extent, scale is unavailable and semantic position remains unresolved. A future document/page cohort may be introduced only by a separately qualified policy version and an explicit compatibility proof.
3. **Component roots are distinct from document roots.** The admission manifest includes `STRUCTURAL_COMPONENT` and `CONDITIONAL_COMPONENT` in addition to root, wrapper and lexical dispositions. `document_root` may project only complete structural/conditional roots. `geometry_component` may project only a registered component for its requested role; component output is never reclassified as a complete equation merely because its parse succeeded.
4. **Conditional prerequisites are evidence validators, not strings.** For each `structural_prerequisite` value, implement a named validator that checks the relevant graph object, role, owner, source IDs and qualification status. A grammar attribute or production alias alone does not satisfy the prerequisite.
5. **Partial enumeration cannot become complete downstream.** The aggregate completeness bit is monotonic: once a prerequisite stage is incomplete, no later stage can reset it. Partial candidates remain useful evidence but no unique semantic acceptance is allowed until the relevant frontier is exhausted.
6. **Versioning follows identity impact.** Policy, grammar, relationship, resolver and reconstruction versions are bumped only when their serialized semantics or digest inputs change. A policy digest is bound into all dependent result identities; it does not replace archive/source-index/page/owner identity.
7. **Initial policy behavior is evidence-only.** No numeric family threshold is qualified in this design. Existing constants are baseline features and migration fixtures, not production fallbacks. Structural invariants (same owner, valid finite bounds, exact source identity, child-role accounting, acyclic containment) remain hard constraints independent of family policy.
8. **M1-B remains deferred and unqualified.** Part 27 explicitly defers the `0.5` measurement/baseline-reference qualification, and Part 28 prohibits M2 from calibrating, promoting or depending on it. The M2 calibrator excludes this feature entirely. Ordinary raised/lowered geometry cannot accept/reject a script attachment or assign exponent/index/charge/isotope semantics. Exact `^`/`_` syntax or homogeneous Unicode superscript/subscript roles may establish vertical role only when source-order grammar and owner-scoped prerequisites unambiguously identify the base without geometry; otherwise preserve alternatives and abstain. Reopening M1-B requires a separate owner-approved scope decision.
9. **Theoretical nullable CFG support is not the current parser contract.** Part 30 discusses nullable productions in its general Earley strategy/test list, but the actual `GrammarProduction` constructor rejects an empty RHS. The current implementation design therefore uses explicit nonempty base productions and consuming recursive extensions. Do not add epsilon productions as part of this change; changing the parser's nullable-production contract would be a separate engine decision with its own Earley/SPPF correctness tests.
10. **P1 v6 is binding; no capture extension is proposed.** Part 27's M1-D no-change decision governs this increment. P4 may derive a provider-recovered quad from the already archived v6 RAWDICT span/character and captured line direction using the matching PyMuPDF runtime, inside `build_page_spatial_map`; it must not reopen the PDF, rerun `Page.get_text`, modify the archive, add a facet or change ProcessingLimits. The derived quad is not an exact text matrix/CTM and does not establish arbitrary affine invariance. If the runtime differs or the needed source geometry is absent, mark the derived feature unavailable and abstain. Any future P1 v7 proposal requires a separate owner-approved M1-D reopening under Part 27 §39.3.

### 5.8 Exact model changes required by the current Pydantic contracts

The following are proposed schema changes to existing models, not new orchestration stages. Current field names were verified in `notation_relationships.py`, `notation_candidates.py`, `notation_resolver.py`, `notation_reconstruction.py` and `models/v1/notation.py`.

| Existing model | Current relevant fields | Required additions / behavior |
|---|---|---|
| `NotationRelationshipGraph` (`specialists/notation_relationships.py`) | archive/index/document/page/layout identity, scope qualification, owner attributions, script positions, source-observation candidates, page geometry, row hypotheses | Keep it policy-independent and token/grammar/P3-independent. Retain existing neutral candidate kinds; the only proposed generic pair kind is `owner_scoped_geometry_pair` (§5.6.5.1). Add immutable `observation_correspondences`, exact graph-level `unmatched_rawdict_observation_ids`/`unmatched_trace_observation_ids`, `unlocated_native_geometry_observation_ids`, the exact `PageLayoutMap.spatial_relationships` and `canonical_region_references` tuples, drawing `candidate_owner_paths` on `NotationObservationOwnerAttribution`, and graph `enumeration_reports`. Include all in graph identity. No construct-family or semantic-role candidates are stored here; those are generated after tokenization in resolver hypotheses. Share the existing 100,000-edge / 1,000,000-comparison budgets across neutral pairs, correspondences and owner-candidate derivation. On exhaustion raise `NotationEnumerationLimitError` with a typed report and publish no partial graph. |
| `NotationCandidateSet` (`specialists/notation_candidates.py`) | graph ID, tokens, candidates, terminal dispositions, source accounting | Keep lexical and policy-independent. Each token may carry sorted `observation_correspondence_ids` and optional `UnicodeScriptDirectionEvidence`; these are supporting evidence only. Exclude derived correspondence/direction fields from token_id; include them in candidate-set identity. Preserve exact RAWDICT text/source ranges and each candidate's grammar limit/outcome. Its exact `relationship_graph_id` binds the graph/correspondence evidence; do not add a duplicate policy digest. |
| `NotationResolutionResult` (`specialists/notation_resolver.py`) | accepted `structures`, `decisions`, neutral script candidates, graph/candidate identity | Add `policy_context_id`, `policy_digest`, `hypotheses: tuple[NotationStructureHypothesis,...]`, `enumeration_reports`, aggregate completeness. Each hypothesis carries owner-scope disposition and local blockers. Keep `structures` as accepted projections only; do not discard unresolved/ambiguous/blocked hypotheses. |
| `NotationJointGraph` (`models/v1/notation.py`) | nodes, edges, `unprocessed_candidate_ids`, `resource_limit_exceeded` | Add the exact `NotationEnumerationReport` tuple, `policy_digest`, and full `NotationHypothesisBlocker` records/IDs. Derive omitted-edge counts/digests/frontier/last key from the edge-enumeration report rather than duplicating counters under different names. Include reports, policy digest and blockers in graph identity/validation. Do not retain an unbounded list of omitted edge IDs. |
| `JointNotationReconstructionResult` (`specialists/notation_reconstruction.py`) | artifacts, parse requests, `unprocessed_geometry_candidate_ids`, `resource_limit_exceeded` | Add `reconstruction_details` (internal full graph/interpretations/parse roots/hypotheses/local blockers), sorted `unlocated_native_geometry_observation_ids` copied from the graph, `policy_context_id`, `policy_digest`, `enumeration_reports`, and aggregate completeness. Aggregate completeness is partial whenever this tuple is nonempty, even if independent equation artifacts are recognized. `artifacts` remains external v2.0 projections and may expose bounded blocker diagnostics only, never internal hypothesis graphs. Include both internal detail IDs and external artifact IDs in reconstruction ID. |
| `GeometrySeededParseRequest` | geometry candidate, owner, tokens, outcome, parser limits, generic component role | Add `admission_context`, `structure_component_role`, mapped `parse_component_role`, `parent_hypothesis_id`, `parent_production_id`, policy digest and enumeration report IDs. A component request may only materialize registered component productions. |
| `NotationArtifact` (`models/v1/notation.py`) | Currently exposes archive/index/page/owner, source tokens/references, interpretations, geometry roots, joint graph, projection, producer versions, diagnostics | Split internal data into `NotationReconstructionDetail`; external artifact v2.0 retains only outcome, P2 source references, compact alternative summary, projection, layout outcome, opaque policy provenance, producer versions and bounded diagnostics. Remove parser tokens, AST/interpretation nodes, geometry roots and joint graph from the external model. |

Define `NotationStructureHypothesis` as a frozen typed record in `notation_resolver.py`: `hypothesis_id`, `structure_kind`, `structure_family_id`, `font_profile_ids`, exact `owner_path` (empty unless `owner_scope_status="exact"`), `owner_scope_status` (`exact`, `region_candidate`, `unresolved`), `owner_scope_candidate_id`, sorted `candidate_owner_paths`, sorted `owner_scope_evidence_ids`, ordered `direct_components` (each has role, component kind = token, child hypothesis or marker bundle, component ID, exact source observation/token IDs and contributing P3 claim IDs), `marker_observation_ids` plus exact `NotationMarkerRoleReference` records, `local_blockers`, `evidence_edge_ids`, `grammar_candidate_ids`, `grammar_production_ids`, raw/normalized measurements, threshold-adjudication IDs, enumeration-report IDs, policy digest, disposition (`candidate`, `accepted`, `rejected`, `ambiguous`, `unresolved`, `unsupported`), reason codes and rule version. Validate unique direct component IDs per role/ordinal, exact source lineage, same archive/page/coordinate/owner scope, role cardinality, owner-scope evidence resolution and acyclic child-hypothesis references. A hypothesis with `owner_scope_status="region_candidate"` or `"unresolved"` cannot be accepted. A hypothesis with any local blocker cannot be accepted. Recursive descendant token coverage is derived; never duplicate descendant leaves as direct children. A token may occur in competing hypotheses, but not twice as a direct consuming child in one interpretation.

**Additional immutable evidence/validation records required by §§6.2.1.1–.4 and 6.5.3.7:**

- ObservationCorrespondenceAlternative and ObservationCorrespondence in notation_evidence.py: exact RAWDICT/trace mapping alternatives and connected ambiguity groups; fields and matching algorithm are normative in §G02.1. They are stored in NotationRelationshipGraph and never merge P2 identities.
- UnicodeScriptDirectionEvidence in notation_candidates.py: exact codepoint direction, codepoint sequence, Unicode database version, rule ID and reason codes; algorithm is normative in §6.5.3.7.
- NotationHypothesisBlocker in models/v1/notation.py: shared immutable unowned-native-geometry blocker record consumed by the resolver and NotationJointGraph; fields, identity and propagation rules are normative in §6.2.1.4.
- NotationEnumerationLimitError in specialists/notation_relationships.py: the single typed expected resource-limit exception used by relationship, candidate, resolver and reconstruction enumeration. It carries the shared models/v1/notation.py NotationEnumerationReport and stable frontier; notation_candidates.py, notation_resolver.py and notation_reconstruction.py import this one type from the relationship module (which remains their existing graph dependency). The vertical-slice adapter catches only this exception. No stage-specific resource-limit exception subclasses are added.
- PageGeometryCandidate adds relationship_kind=drawing_text_scope_candidate, supporting_layout_relationship_ids and supporting_measurement_evidence_ids for exhaustive drawing/text scope pairs; graph validation resolves layout IDs against retained PageLayoutSpatialRelationship records and measurement IDs against the exact PageSpatialMap observations. The candidate identity is endpoint/rule based; the enclosing graph identity also binds all supporting layout and measurement evidence.
- NotationObservationOwnerAttribution adds candidate_owner_paths, supporting_layout_relationship_ids, supporting_page_geometry_candidate_ids, owner_scope_candidate_status and owner_scope_candidate_id. Region-derived candidates keep status=unattributed and owner_path=(); they never become canonical ownership by mutation.
- NotationRelationshipGraph retains full page-layout relationships and canonical region references so every evidence ID used by candidate owner scope can be resolved without a second layout-map input to the resolver.

**Critical existing truncation and memory defect:** `_build_joint_graph` in `notation_reconstruction.py` accumulates every generated edge in `edges_by_id`; if the count exceeds `MAX_JOINT_GRAPH_EDGES=16,384`, it sorts and slices to the first 16,384. It marks `resource_limited=True` but does not record which edge IDs were dropped, and it has no edge-attempt budget. This can consume unbounded intermediate memory before the output cap is applied. Replace this with a deterministic streaming top-K selector: process edge candidates in stable source-node/target-node/kind/evidence order, retain only the 16,384 smallest edge IDs in a bounded max-heap, and increment an edge-attempt counter before evaluating each edge. Add `MAX_JOINT_GRAPH_EDGE_ATTEMPTS=1,000,000` as an initial engineering resource cap (not a geometry threshold). For attempted-but-not-retained edges, increment `omitted_edge_count` and update a deterministic digest over their stable IDs; do not keep all omitted IDs in memory. If the attempt cap is reached, stop generation and record `unprocessed_edge_frontier_digest` over the input node identities, deterministic generator version and next source/target/kind cursor, plus `last_examined_edge_id`. Include these fields in graph identity. Keep the output ordering by edge ID. This preserves the existing smallest-edge-ID selection when the full candidate universe is examined, while bounding retained edge memory; when the attempt budget stops early, the graph is explicitly incomplete and no unique semantic acceptance is allowed. At the 4,096-node cap, existing code records unprocessed candidate IDs; add a deterministic count/digest/frontier report and do not keep scanning after the frontier is established.

**Other observed completion gaps:** `NotationResolutionResult` currently has no resource/completeness field; the 256 script-base cap returns an unresolved parent with no explicit machine-readable truncation report. `JointNotationReconstructionResult` has a boolean and unprocessed geometry candidate IDs but no per-stage frontier report. `NotationCandidateSet` carries per-candidate resource outcomes but no aggregate enumeration report. Add the report to each stage and make aggregate completeness the logical AND of prerequisite completeness. A downstream stage may enrich a partial result but cannot reset it to complete.

**Schema migration tests:** construct each model at normal, ambiguous and limit-exceeded states; round-trip canonical JSON; tamper with policy digest, omitted edge IDs, report counts, owner scope and child references; verify identity failure. Test exact edge accounting at 16,384/16,385, node accounting at 4,096/4,097, request accounting at 128/129, and geometry-token count at 64/65. No artifact with incomplete enumeration may report a unique accepted interpretation.

### 5.9 Shared record schemas, role vocabulary and validation rules

This section removes remaining ambiguity about where the proposed records live and what they contain. These are additions to existing V1 models and helpers; they do not create another pipeline.

#### 5.9.1 Shared records and ownership

- Define the single shared `NotationEnumerationReport` schema exactly as specified in §5.6.2. It is imported by all existing specialists. Counts reconcile for complete and incomplete reports; `omitted_count` describes attempted-but-not-retained candidates, while `first_unexamined_key/frontier_digest` describe unattempted work. Do not create stage-specific report variants or alias field names.
- The repository currently has two structurally identical `NotationOwnerReference` classes: the consumer-facing one in `models/v1/notation.py` (already used by `NotationJointGraph` and `NotationArtifact`) and a duplicate in `specialists/notation_relationships.py` (used by owner attribution/graph models). Remove the specialist-local duplicate and import the shared model from `models/v1/notation.py` everywhere. Keep the `OwnerElementType` alias local if useful for the owner mapping, but do not create a second Pydantic owner-path type. This avoids runtime conversion between graph, evidence, resolver and artifact owner paths. Add an identity/serialization test proving graph owner paths and artifact owner paths use the same model and serialize identically.

Define `NotationPolicyContext` in `specialists/notation_policy.py`: archive ID, source-index SHA-256, page number, spatial-map ID, relationship-graph ID, exact policy manifest version/digest, construct-family registry digest, font-profile registry digest, explicit default construct/font profile IDs, document/page override IDs, provider and capture-profile versions, owner-line/font-face calibration cohorts and policy digest. Candidate-specific `EffectiveMathPolicy` records the exact construct-family class, role-ordered base/child font-profile IDs, equation override ID and threshold qualification status; qualification is per rule/threshold set, not one global page boolean. It is built once per page **after** the policy-independent relationship graph and passed unchanged to resolver and reconstruction. It is not passed into or stored on the graph. Its default profile is explicit; no implicit optional parameter.
- Define frozen `GlyphGeometryEvidence` in `specialists/notation_evidence.py` and attach it as an optional typed field on `SpatialObservation`. Add `evidence_id`, SHA-256 over canonical JSON of every other field. Exact fields: `status: Literal["available","unavailable","invalid","not_attempted_budget"]`; `coordinate_space_id`; optional ordered corners `(ul,ur,ll,lr)`; optional six-value affine matrix **only** when the provider actually supplies a matrix; `evidence_source: Literal["provider_matrix","provider_quad","pymupdf_recovered_char_quad","unavailable"]`; `basis_kind: Literal["provider_affine_matrix","provider_quad_basis","unavailable"]`; exact P2 source locator (source address, observation ID, nested path); PyMuPDF/MuPDF runtime versions for a derived quad; determinant, 2-norm condition number and numeric-error interval when a basis is available; bounded reason code otherwise. A quad-derived basis is `provider_quad_basis`, never `provider_affine_matrix`; `pymupdf.recovered_char_quad` identifies the derivation method, not a provider-supplied matrix. `status="available"` requires finite usable geometry; `unavailable`/`invalid`/`not_attempted_budget` carry no usable basis. Existing `origin`/`bounds` remain unchanged.
- Keep the existing `ScriptPositionEvidence` in `specialists/notation_relationships.py` as the raw measurement record; do not add a parallel script-position model. It already carries `normal_offset_from_line_reference`, `baseline_reference_method`, `baseline_reference_observation_ids`, `measurement_uncertainty_status`, `measurement_uncertainty_bound`, `measurement_uncertainty_basis` and `position_classification_status`.
- Derive the closed point-measurement interval only when `measurement_uncertainty_status == "bounded"` and the bound/basis are present: `[normal_offset_from_line_reference - measurement_uncertainty_bound, normal_offset_from_line_reference + measurement_uncertainty_bound]` in page points. When status is `unavailable`, the interval is absent; do not treat the point estimate as exact or synthesize a 0.5-point bound.
- The current producer at `notation_relationships.py:1749–1765` explicitly sets uncertainty to unavailable and classification to unqualified; retain that until a provider-error model is independently qualified. `position_classification_status="qualified"` is not set by the default policy.
- If a normalized scale interval is later available, compute interval division using all endpoint combinations and require a strictly positive scale interval; otherwise the normalized interval is unavailable. The existing `all_character_median_unqualified` baseline reference remains evidence-only; it cannot satisfy a qualified rule.
- Define `SD05ProductionAdmission` in `specialists/notation_grammar.py` as an immutable exact-ID registry. Each entry stores production ID, disposition, optional `structure_kind`, `component_list_kind_options`, `completeness`, `partial_reason_codes`, `role_only_component`, exact source LHS/RHS, node kind, family, `profile_id`, the complete ordered source `attributes` tuple, aliases, required prerequisites, allowed parse contexts, allowed `ParseComponentRole` values, an explicit RHS child-position-to-`NotationStructureComponentRole` map, a separate `NotationStructureComponentRole → ParseComponentRole` mapping for child parse requests, marker-role map, condition-validator ID and grammar version. `structure_kind=None` is valid only for transparent wrappers, lexical-only productions, marker-only structural components, or role-only structural components that merely project existing token/child references into a parent role and do not create an independent hypothesis. Marker-only entries require a nonempty marker-role map; role-only entries require an explicit parent role map and `role_only_component=True`. Every structural/conditional root must declare a non-null structure kind. The source `profile_id` and source attributes must match the 150-row manifest exactly before any proposed admission disposition is applied.
- Define `NotationStructureHypothesis` in `specialists/notation_resolver.py`; keep accepted `ResolvedNotationStructure` as the existing final projection. The hypothesis is the retained pre-resolution alternative.
- Define the `MathFamilyPolicy` interface and concrete construct-family classes, `MathPolicyThresholdSet`, the `FontFamilyProfile` interface with only `DefaultFontFamilyProfile`, an initially empty exact-name `FontProfileRegistry`, and `ThresholdAdjudicationRecord` in `specialists/notation_policy.py`. Named font-family profiles are not part of this implementation until independently qualified. `ThresholdAdjudicationRecord` stores separate `structure_family_id`, role-ordered `font_profile_ids`/exact font-face keys, override IDs, provider/capture versions and policy digest; do not put empirical policy into `SpatialObservation` or alter P2 source identity.

#### 5.9.2 Exact parser component-role and geometry-marker vocabularies

Replace the current generic `GeometrySeededParseRequest.component_role` Literal atomically; do not retain `source`, `target`, `base`, `script`, `numerator`, `denominator`, `row_member`, `attachment`, `component` or `evidence` as compatibility roles. Define `ParseComponentRole` once in `notation_grammar.py` and import it in `notation_reconstruction.py`:
`general_expression`, `general_relation`, `script_base`, `script_operand`, `script_operand_list`, `prescript_operand_list`, `prescript_anchor`, `fraction_numerator`, `fraction_denominator`, `radical_index`, `radicand`, `accent_base`, `operator_lower_limit`, `operator_upper_limit`, `operator_body`, `differential`, `array_entry`, `system_relation`, `function_argument`, `function_argument_list`, `sequence_term`, `vector_operand`, `set_predicate`, `set_domain`, `unit_expression`, `chemical_formula`, `formula_group`, `reaction_side`, `reaction_condition`, `reaction_catalyst`, `array_entry_list`, `system_relation_list`, `operator_bounds`, `operator_glyph`, `differential_marker`.

A geometry-seeded parse request is text-token-only and carries one exact semantic `structure_component_role`, its registry-mapped `parse_component_role`, `admission_context`, parent hypothesis ID, parent production ID, source token interval, owner path, coordinate space, grammar version and policy digest. Geometry-only P2 observations are not parse requests. The request ID binds both role enums and the parent production; they must never be conflated. Define `NotationMarkerRole` in `notation_evidence.py` with `fraction_bar`, `radical_sign`, `radical_vinculum`, `accent_mark`, `delimiter_open`, `delimiter_close`, `prescript_anchor_open`, `prescript_anchor_close`, `vector_stroke`, `integral_glyph`, `script_upper_marker`, `script_lower_marker`, `operator_glyph`, `operator_upper_marker`, `operator_lower_marker`, `differential_mark`, `ellipsis_marker`, `relation_marker`, `separator`, `composition_marker`, `set_operator_marker`, `quantifier_marker`, `equality_marker`, `definition_marker`, `constraint_marker`, `reaction_arrow`, `participant_separator`, `unit_operator`, `plusminus_marker`, `nabla_operator`, `vector_operator_marker`, `angle_prefix`, `power_marker`, `stoichiometric_coefficient_marker`, `charge_marker`, `isotope_marker`, `phase_marker`, `additive_operator`, `multiplicative_operator`, `division_marker`, `set_relation_marker`, `prefix_operator`, `set_builder_bar`. Store each marker as a frozen `NotationMarkerRoleReference(source_observation_id, source_token_id: str | None, claim_coverage: tuple[CandidateClaimCoverage,...], consuming: bool, role, ordinal: int | None, component_role_assignment_id: str | None, coordinate_space, owner_path, geometry_evidence_id)` on `NotationStructureHypothesis`; `claim_ids` is a derived sorted projection of `claim_coverage.claim_id`, not a second source of truth. `CandidateClaimCoverage` is imported from `models/v1/notation.py`; `notation_evidence.py` must not import `notation_resolver.py`. A text marker has `source_token_id` set, `consuming=True`, and exact P3 claim coverage whose union is that one token. A geometry-only marker has `source_token_id=None`, `consuming=False`, and empty claim coverage. `marker_observation_ids` must exactly equal the IDs in these references.

Each role is a request for an exact token interval, not a semantic assertion. A parser response must carry the requested role unchanged. The admission registry decides whether a production can satisfy that role. A role mismatch is a failed hypothesis, not a reason to relabel the parse. Marker roles preserve original P2 identity; they never create synthetic tokens.

#### 5.9.3 Hypothesis structure and direct-versus-recursive ownership

Define frozen `NotationStructureHypothesis` and `NotationDirectComponentReference` in `specialists/notation_resolver.py`. `structure_kind` is a finite versioned enum for this design:
`expression`, `component_list`, `fraction`, `script_cluster`, `radical`, `accent`, `tuple_or_array`, `array`, `matrix`, `system`, `large_operator_application`, `integral_application`, `operator_bounds`, `power`, `fence`, `nary_expression`, `function_application`, `function_composition`, `vector_expression`, `chemical_formula`, `formula_group`, `chemical_species`, `chemical_reaction`, `reaction_side`, `set_expression`, `set_builder`, `quantified_expression`, `relation`, `equation`, `definition`, `constraint`, `quantity`, `unit_expression`, `sequence`, `physics_pattern`, `differential_term`. `component_list_kind` is a separate finite enum: `script_operand_list`, `prescript_operand_list`, `array_entry_list`, `system_relation_list`, `function_argument_list`, `matrix_row`. An unregistered structure kind/list kind is a configuration error; it is not dynamically treated as accepted. Extend the enum only with a grammar/policy version update and tests.

**Exact records:**
Define frozen shared `CandidateClaimCoverage(candidate_id, claim_id, covered_token_ids)` in `models/v1/notation.py`, not in `notation_resolver.py`: `covered_token_ids` is nonempty, unique and source-ordered; every token must belong to the referenced candidate, and the P3 claim-stage validator must prove the exact intersection. Both evidence-layer marker references and resolver-layer direct-component references import this one model, avoiding a `notation_evidence` ↔ `notation_resolver` circular dependency. Define frozen `NotationComponentRoleAssignment(assignment_id, component_id, component_kind, role, ordinal, disposition, evidence_edge_ids, measurement_ids, threshold_adjudication_ids, reason_codes, policy_digest)`. `component_kind` is `token`, `child_hypothesis` or `marker_bundle`; a marker bundle ID is the deterministic digest of its ordered marker references. `role` is a `NotationStructureComponentRole`; `ordinal` is zero-based for repeated semantic roles and null for a singleton role. `NotationStructureHypothesis` carries every candidate role assignment; unresolved script operands retain generic `script_operand` plus competing semantic assignments. A unique accepted role assignment is required before producing a semantic `ResolvedNotationStructure`.
Define `NotationStructureComponentRole` as a separate enum from parser `ParseComponentRole`: `script_base`, `script_operand`, `script_operand_list`, `prescript_operand_list`, `prescript_anchor`, `power_base`, `power_exponent`, `superscript`, `subscript`, `prescript_superscript`, `prescript_subscript`, `fraction_numerator`, `fraction_denominator`, `radical_index`, `radicand`, `accent_base`, `operator_lower_limit`, `operator_upper_limit`, `operator_body`, `operator_body_relation`, `operator_bounds`, `differential`, `array_entry`, `array_entry_list`, `matrix_row`, `matrix_cell`, `system_relation`, `system_relation_list`, `function_name`, `function_argument`, `function_argument_list`, `function_left`, `function_right`, `sequence_term`, `nary_term`, `vector_operand`, `set_predicate`, `set_domain`, `unit_expression`, `unit_operand`, `unit_exponent`, `quantity_value`, `quantity_uncertainty`, `numeric_value`, `identifier`, `chemical_element`, `stoichiometric_coefficient`, `formula_group_multiplier`, `chemical_formula`, `formula_group`, `reaction_side`, `reaction_species`, `atom_count_script`, `charge_script`, `isotope_formula`, `reaction_condition`, `reaction_catalyst`, `general_expression`, `general_relation`, `set_left_operand`, `set_right_operand`, `relation_lhs`, `relation_rhs`, `additive_left_operand`, `additive_right_operand`, `multiplicative_left_operand`, `multiplicative_right_operand`, `unary_operand`, `angle_operand`, `quantified_expression`. Operator glyphs and differential marks are marker roles, not direct expression components; use `NotationMarkerRole.operator_glyph` and `NotationMarkerRole.differential_mark` rather than duplicating them in this enum. `prescript_anchor` is a role assignment to a marker bundle, not a child hypothesis: the nonempty PrescriptAnchor production projects exactly two source-backed delimiter marker references into the parent script-cluster hypothesis. `NotationDirectComponentReference` also carries `ordinal: int | None`; repeated roles use zero-based ordinals and preserve source order. `NotationDirectComponentReference.role` uses this structure-role enum; `GeometrySeededParseRequest.structure_component_role` uses this structure-role enum; `GeometrySeededParseRequest.parse_component_role` uses parser `ParseComponentRole`. Both are mandatory and mapped by the parent production's explicit RHS role map in §6.5.4. The RHS role map in 6.5.4 uses `NotationStructureComponentRole`.
- `NotationDirectComponentReference(role: NotationStructureComponentRole, ordinal: int | None, reference_kind, reference_id, source_token_ids, source_observation_ids, claim_coverage: tuple[CandidateClaimCoverage,...], consuming)`. `reference_kind` is `token` or `child_hypothesis`.
- For `reference_kind="token"`, `reference_id` is the exact token ID; `source_token_ids` must equal the one-element tuple containing that ID; `source_observation_ids` are the complete P2 source-observation IDs for that token; `claim_coverage` records each P3 candidate claim and the exact intersection of its candidate token set with this component's token set; `consuming=True`.
- For `reference_kind="child_hypothesis"`, `reference_id` is the child hypothesis ID; direct `source_token_ids`, `source_observation_ids` and `claim_coverage` are empty (descendant coverage is derived recursively); `consuming=True`.
- Markers are not expression-operand child components. They are `NotationMarkerRoleReference` values as defined in 5.9.2, attached in a separate `marker_role_references` tuple. A text marker has `source_token_id` and P3 `claim_coverage`; a geometry-only drawing/path marker has `source_token_id=None` and no claim coverage. For a text marker, coverage references record the exact candidate-token intersection and must cover that marker token; missing links make the parent hypothesis unresolved. `marker_observation_ids` is a derived sorted projection and must equal the IDs in those references.
`NotationStructureHypothesis` fields: stable `hypothesis_id`, `structure_kind`, optional `component_list_kind`, `completeness: Literal["complete","partial"]`, `missing_role_reason_codes`, `origin_kind: Literal["grammar_root","geometry_synthesis"]`, optional `root_production_id`, optional `grammar_root_node_id`, optional `synthesis_rule_id`, `structure_kind_schema_version`, `structure_family_id`, role-ordered `font_profile_ids`, archive/index/page/coordinate identity, canonical `owner_path`, ordered `direct_components`, candidate `role_assignments`, `marker_role_references`, derived `direct_operand_token_ids`, `direct_marker_token_ids` and `recursive_source_token_ids`, derived source observation IDs, derived P3 claim IDs (including text marker claims), evidence-edge IDs, grammar candidate IDs, grammar production IDs, raw/normalized measurements, threshold-adjudication IDs, enumeration-report IDs, policy digest, disposition (`candidate`, `accepted`, `rejected`, `ambiguous`, `unresolved`, `unsupported`), reason codes and producer/rule versions. For `origin_kind="grammar_root"`, root production and packed-forest root IDs are mandatory and `synthesis_rule_id=None`; for `geometry_synthesis`, both grammar IDs are null and a registered `synthesis_rule_id` is mandatory. `component_list_kind` is mandatory iff `structure_kind="component_list"`; candidate completeness is `complete` or `partial`. A partial hypothesis records every missing accepted-role reason and can never be accepted.

**Ownership invariants:**
1. Direct component references are unique by `(role, reference_kind, reference_id)`; every role's cardinality is checked against the structure-kind schema. Fraction: exactly one numerator and denominator plus exactly one bar marker reference in `marker_role_references`; its `consuming` flag is derived from whether the marker has a text token. Script cluster: exactly one script base and one or more script operands (maximum 64; `MAX_SCRIPT_OPERANDS_PER_CLUSTER=64`); policy/geometry assigns at most one each of `superscript`, `subscript`, `prescript_superscript`, `prescript_subscript`. Keep generic `script_operand` roles for unresolved assignments; do not assume upper/lower from `@script`. Radical: one radical sign and radicand, optional index and vinculum. Integral application: exactly one operator glyph marker, body and differential child, with lower/upper bounds only when the production declares them. Array/matrix: ordered rows/cells with matrix cardinality/rectangularity validated by `sd07.array_membership`. ReactionSide: one or more complete `chemical_species` direct child hypotheses and exactly one `NotationMarkerRoleReference(role="participant_separator")` between each adjacent pair; the marker cannot be leading/trailing and cannot reuse a token already assigned to a charge. A plus glyph is a participant separator only when complete species exist on both sides inside the same ChemicalReaction; no whitespace requirement. The marker is not a `NotationStructureComponentRole` child. Chemical reaction: exactly two `reaction_side` child hypotheses and one `reaction_arrow` marker; zero or more `reaction_condition` and `reaction_catalyst` child hypotheses with stable source-order ordinals. Each condition/catalyst must be a direct source-backed component of the same canonical owner/reaction scope, disjoint from both reaction sides, stoichiometric coefficients and phase markers. A missing/ambiguous arrow or unqualified arrow-relative geometry leaves these children unresolved; never attach by nearest text alone.
2. A token reference owns only its direct token. A child-hypothesis reference owns the child's recursive leaves but does not copy them into the parent's direct token list. The parent's recursive source-token set is the exact union of direct token references, each child's recursive token set and text marker `source_token_id` values.
3. Within one hypothesis, direct consuming components and child recursive leaf sets must be pairwise disjoint. The same source token may appear in multiple competing hypotheses, but cannot be consumed twice in one selected interpretation. Geometry-only markers (`source_token_id=None`) may support multiple competing hypotheses and are not included in token coverage. Text marker tokens are included in parent token coverage, must be disjoint from direct/child token leaves, and their claim IDs must resolve through the P3 candidate-claim bijection.
4. Every direct token/observation/claim ID resolves to the exact candidate set, P2 source index and P3 claim-stage result. For each direct text component, include every P3 candidate claim whose candidate token set intersects the component token set; each `CandidateClaimCoverage.covered_token_ids` is that exact intersection. The union of covered token IDs must exactly equal the component token set; a candidate claim may therefore support multiple components without owning them. Apply the same rule to text marker tokens. Otherwise set `claim_coverage_incomplete` and keep the hypothesis unresolved.
5. Every child has identical archive/index/page/coordinate identity and compatible canonical owner path. Cross-owner composition is prohibited unless a specific existing scope qualification authorizes it.
6. Child-hypothesis references are acyclic. The validator computes recursive descendants with memoization by hypothesis ID plus remaining depth/budget context; cycles, missing children or incomplete child enumeration propagate incomplete status and cannot be accepted.
7. An accepted projection requires complete enumeration reports for every prerequisite scope, satisfied structural invariants, qualified family policy where numeric adjudication is required, and no unresolved competing alternative that the rule claims to exclude. Otherwise disposition is ambiguous, unresolved, unsupported or resource-limited.

Extend `NotationJointNodeKind` with `structure_hypothesis`; retain existing `resource_limit_exceeded` node status for budget-limited hypotheses. Extend `NotationJointEdgeKind` with `direct_component_role`, `recursive_containment`, `marker_attachment`, `policy_adjudication`, `semantic_support`, `operator_scope` and `enumeration_frontier`. Keep the existing `resolved_structure` node for accepted projections. Update Pydantic Literal types, identity payloads and graph validators together; no free-form edge-kind strings.

##### 5.9.3.1A Normative structure-kind schema registry

The enum alone is not an implementation contract. Add one immutable `STRUCTURE_KIND_SCHEMAS` registry in the existing `specialists/notation_resolver.py`, versioned as `STRUCTURE_KIND_SCHEMA_VERSION="notation-structure-kinds-v1"`. Each record has `structure_kind`, optional `component_list_kind`, allowed `origin_kind`, allowed root nonterminals/production IDs, required direct roles, per-role `(min_count,max_count,allowed_reference_kind,allowed_child_structure_kinds)`, required/optional marker roles and cardinalities, prerequisite validator IDs, source-coverage rule and composition eligibility. No hypothesis may be accepted if its `root_production_id/synthesis_rule_id` does not select exactly one schema.

Use these abbreviations only in this table: E=`expression`; R=`relation`; CF=`chemical_formula`; FG=`formula_group`; CS=`chemical_species`; RS=`reaction_side`; UE=`unit_expression`; DF=`differential_term`; CL=`component_list`; FA=`function_application`; OB=`operator_bounds`. A child kind listed after a role is the only allowed `child_hypothesis` kind for that role; token roles must use `reference_kind="token"`.

| Structure kind | Required direct roles and exact cardinality | Allowed child kinds / token roles | Marker-role cardinality | Prerequisite / admission |
|---|---|---|---|---|
| `expression` | Determined solely by the selected production's RHS role map; no invented fixed roles | Child kinds allowed only when child root nonterminal is admitted as an `Expression`; terminals use the exact token role in the production manifest | Exactly those declared by the root production | Generic wrapper; never independently establishes a mathematical family |
| `component_list/script_operand_list` | `script_operand=1..64` | source token or E | `script_upper_marker`/`script_lower_marker` 0..64; marker ordinal equals operand ordinal | Exact ScriptOperandList production; preserve source order |
| `component_list/prescript_operand_list` | `script_operand=1..64` | source token or E | `script_upper_marker`/`script_lower_marker` 0..64; marker ordinal equals operand ordinal | Exact ScriptOperandList production; preserve source order |
| `component_list/array_entry_list` | `array_entry=2..256` | E | Separators = entries − 1; delimiters paired when present | `sd07.array_membership` |
| `component_list/system_relation_list` | `system_relation=2..256` | R, equation | Separators = relations − 1; delimiters paired when present | `sd07.system_membership` |
| `component_list/function_argument_list` | `function_argument=1..256` | E | Delimiters paired when present; separators = arguments − 1 | Exact function-list production |
| `component_list/matrix_row` | `matrix_cell=2..256` | E | Cell separators = cells − 1 | `m2.matrix.row_partition.v1`; row order is source order |
| `fraction` | `fraction_numerator=1`, `fraction_denominator=1` | E | `fraction_bar=1` | Fraction geometry/ownership prerequisites; bar is a marker, never an operand |
| `script_cluster` | `script_base=1`; post-script list 0..1; prescript list 0..1; at least one list; `prescript_anchor=0..1` marker-bundle assignment | E plus CL children with list kinds `script_operand_list`/`prescript_operand_list` | `prescript_anchor_open=1` and `prescript_anchor_close=1` together iff anchored-prescript production; operand markers live on the list child and are ordinal-aligned | `sd06.script_attachment`; unresolved geometry remains a hypothesis |
| `power` | `power_base=1`, `power_exponent=1` | E | `power_marker=1` | Exact power production; base/exponent roles remain distinct |
| `radical` | `radicand=1`, `radical_index=0..1` | E | `radical_sign=1`, `radical_vinculum=0..1` | `sd07.radical_scope` |
| `accent` | `accent_base=1` | E | `accent_mark=1` | Accent attachment prerequisite; no nearest-neighbour auto-acceptance |
| `tuple_or_array` | `array_entry_list=1` | CL with list kind `array_entry_list` | Delimiters paired if present; separators = entries − 1 are on the list child | `sd07.array_membership` |
| `array` | `array_entry_list=1` | CL with list kind `array_entry_list` | Delimiters paired if present; separators = entries − 1 are on the list child | `sd07.array_membership` |
| `matrix` | `matrix_row=2..256` | CL with list kind `matrix_row` | Delimiters paired if present; row separators = rows − 1 | `sd07.array_membership`; every row has identical cell count |
| `system` | `system_relation_list=1` | CL with list kind `system_relation_list` | Braces paired if present; relation separators = relations − 1 are on the list child | `sd07.system_membership` |
| `large_operator_application` | Exactly one of `operator_body=1` or `operator_body_relation=1`; lower/upper limits each 0..1; differential 0..1 | E, R, DF | `operator_glyph=1`; lower/upper markers correspond one-to-one with limit children | Exact operator production; no limit child without its marker/role |
`integral_application` | Candidate: `operator_body=0..1`, `differential=0..1`, lower/upper limits 0..1; a candidate must contain a body, differential or at least one limit. Accepted: `operator_body=1`, `differential=1`, limits 0..1 | E, DF, OB | `integral_glyph=1`; lower/upper markers correspond one-to-one with limit children | The two partial productions `sd05.operator.incomplete_body.v1` and `sd05.operator.large.v1` require both lower/upper limits and carry `missing_operator_body` + `missing_differential`; unresolved only. Complete production requires body+differential. |
| `operator_bounds` | Lower and upper limits each 0..1; at least one required | E | Lower/upper marker count exactly matches corresponding limit child count | Exact integral/operator-bounds production |
| `fence` | `general_expression=1` | E | `delimiter_open=1`, `delimiter_close=1` | Exact paired delimiter evidence |
| `nary_expression` | `nary_term=2..256` | E | Exactly one repeated operator marker or separators = terms − 1, as declared by production | Exact n-ary production; operator identity retained |
| `function_application` | `function_name=1`; either `function_argument_list=1` or direct `function_argument=1..256`, never both | Function name token; E or CL with list kind `function_argument_list` | Delimiters paired if production declares them; separators = arguments − 1 are on the list child | Exact function application production |
| `function_composition` | `function_left=1`, `function_right=1` | FA or E | `composition_marker=1` | Exact composition production |
| `vector_expression` | `vector_operand=1..256` | E | Vector operator/stroke markers only when production declares them | M3 vector-decoration gate; otherwise conditional |
| `chemical_formula` | `chemical_element=1..256`; formula groups, coefficients, atom-count scripts, charge scripts, isotope expressions and group multipliers are optional but must match exact production roles | FG, script_cluster, E; element/coefficient/multiplier tokens | Isotope/charge markers only when present in exact source production | Chemistry grammar prerequisite; no guessed atom/charge attachment |
| `formula_group` | `chemical_formula=1`, multiplier 0..1 | CF; multiplier token | Open/close delimiters exactly one paired set | Exact formula-group production |
| `chemical_species` | `chemical_formula=1`; coefficient, charge script, isotope expression and phase are each 0..1 | CF, script_cluster, E; coefficient token | Phase/charge/isotope markers correspond one-to-one with present component | Exact species production; no reaction inference from isolated formula |
| `reaction_side` | `reaction_species=1..256` | CS | Participant separators = species − 1 | Exact side production; no leading/trailing separator |
| `chemical_reaction` | `reaction_side=2`; condition and catalyst each 0..1 | RS, E | `reaction_arrow=1` | Exact reaction production; both sides complete |
| `set_expression` | `set_left_operand=1`, `set_right_operand=1` | E | `set_operator_marker=1` | Exact set-operation production |
| `set_builder` | `set_predicate=1`, `set_domain=1` | E | `set_builder_bar=1`; delimiters paired when present | Exact set-builder production |
| `quantified_expression` | `quantified_expression=1` | R or E | `quantifier_marker=1` | Exact quantifier production |
| `relation` | `relation_lhs=1`, `relation_rhs=1` | E | `relation_marker=1` | Exact relation production |
| `equation` | `relation_lhs=1`, `relation_rhs=1` | E | `equality_marker=1` | Exact equality production |
| `definition` | `relation_lhs=1`, `relation_rhs=1` | E | `definition_marker=1` | Exact definition production |
| `constraint` | `relation_lhs=1`, `relation_rhs=1` | E | `constraint_marker=1` | Exact constraint production |
| `quantity` | `quantity_value=1`, `unit_expression=1`, uncertainty 0..1 | E, UE | Plus/minus marker count exactly matches uncertainty child count | Exact quantity production; unit grammar must be complete |
| `unit_expression` | `unit_operand=1..256`, exponent 0..1 per declared operand | UE or unit tokens | Unit operators = operands − 1 | Exact unit production; preserve numerator/denominator order |
| `sequence` | `sequence_term=2..256` | E | Separators = terms − 1; ellipsis 0..1 | Exact sequence production |
| `physics_pattern` | Exact role/cardinality map from one `PhysicsPatternRule`; no generic fallback | Only child kinds named by that rule | Only marker roles named by that rule | Always conditional until `m2.phy01.pattern_adjudication` is qualified |
| `differential_term` | `differential=1` | E | `differential_mark=1` | Exact differential production; physical meaning remains family-gated |

**Registry invariants:** Table cardinalities are acceptance cardinalities. A source production marked `completeness="partial_candidate"` may emit a structurally valid partial hypothesis with missing accepted-required roles; record each missing role and keep disposition unresolved. It can never be accepted until a separate complete parent hypothesis supplies those roles with exact ownership and no leaf overlap. Every direct role in a hypothesis must occur in its selected schema and its production's RHS map. A child reference's `structure_kind` must be in the role's allowed child-kind set. A token reference is allowed only for token roles and must cover exactly one source token. List counts/order are exact; list ordinals are contiguous from zero. Repeated marker-role ordinals are contiguous from zero and align with the corresponding component-role ordinal; marker-bundle assignments contain exactly the registered ordered marker roles and all references name the same assignment ID. Paired delimiters are both present or both absent. Dynamic separator counts are derived from adjacent children, not guessed from text. `component_list_kind` is mandatory only for `component_list`. Unknown roles, extra roles, duplicate singleton roles, invalid child kinds, unbalanced marker pairs or source-lineage contradictions reject the hypothesis as invalid. Missing accepted-required roles reject only acceptance; on an explicitly partial production they remain unresolved with reason codes, not silently repaired by nearest-neighbour inference.

**Worked structural examples:** A fraction with numerator `a+b` and denominator `c` has one `fraction` hypothesis; its numerator child is one `expression` hypothesis with direct roles `additive_left_operand`, `additive_right_operand` and one `additive_operator` marker. The denominator child is one `expression` hypothesis. A 2×3 matrix has one `matrix` hypothesis, two `component_list/matrix_row` children, and exactly three `matrix_cell` children per row; six cell references are disjoint and source-ordered. A reaction `2H₂ + O₂ → 2H₂O` has one `chemical_reaction`, two `reaction_side` children, three `chemical_species` children distributed 2+1, one reaction-arrow marker and one participant-separator marker on the left side. These examples define shape only; they do not qualify family thresholds or OCR.

##### 5.9.3.1B Geometry-synthesis rule registry

Grammar-root hypotheses use `root_production_id → SD05ProductionAdmission.structure_kind`. Geometry-derived hypotheses use this finite registry in the same `notation_resolver.py`; no unregistered synthesis rule may emit a structure. These are candidate constructors, not acceptance shortcuts. Every output begins `disposition="candidate"`; named prerequisites and policy adjudication still decide accepted/rejected/ambiguous/unresolved.

| synthesis_rule_id | Output kind | Existing inputs only | Required validator/evidence | Status |
|---|---|---|---|---|
| `m2.fraction.geometry_hypothesis.v1` | `fraction` | `PageSpatialMap`, `NotationRelationshipGraph.candidates`, `page_geometry_candidates`, source-token candidates | Same canonical owner; distinct numerator/denominator token leaves; one source-addressed horizontal bar marker; ordered above/below and bar alignment evidence; `m2.fraction.ownership.v1` | Candidate only until threshold/ownership gates qualify |
| `m2.script.attachment_hypothesis.v1` | `script_cluster` | `NotationRelationshipGraph.script_positions`, candidates, `PageSpatialMap` | Exact base/operand observation IDs; source order; owner equality; qualified script-position measurement or explicit Unicode role; `sd06.script_attachment` | Candidate only; unqualified measurement remains unresolved |
| `m2.radical.scope_hypothesis.v1` | `radical` | `PageSpatialMap`, `NotationRelationshipGraph.page_geometry_candidates` and candidates | One radical-sign marker; radicand leaf set; optional index; vinculum support when present; `sd07.radical_scope` | Candidate only until scope evidence qualifies |
| `m2.accent.attachment_hypothesis.v1` | `accent` | `PageSpatialMap`, `NotationRelationshipGraph.page_geometry_candidates` | One accent-mark observation and one base expression; preserve all overlapping base hypotheses; no nearest-only selection | Candidate only until accent ownership rule qualifies |
| `m2.matrix.row_partition.v1` | `component_list/matrix_row` | Existing `RowHypothesis` plus the affine writing-frame extension specified in §6.5.3.3 | One owner/frame; source-ordered cell hypotheses; all row membership alternatives retained | Proposed; page-y-only legacy row data cannot qualify affine matrix rows |
| `m2.matrix.assemble.v1` | `matrix` | Row-partition hypotheses from `m2.matrix.row_partition.v1` and `PageSpatialMap` | At least two rows; identical cell count; row/cell order; pairwise disjoint direct leaves; `sd07.array_membership` | Candidate only; rectangularity is structural, not a font threshold |
| `m2.array.membership_hypothesis.v1` | `array` | `PageSpatialMap`, `NotationRelationshipGraph.candidates`, grammar component lists | Delimiter/separator evidence; ordered entry roots; exact owner and source coverage; `sd07.array_membership` | Candidate only |
| `m2.system.membership_hypothesis.v1` | `system` | `PageSpatialMap`, `NotationRelationshipGraph.candidates`, relation roots | At least two relation children; owner/frame identity; separator/delimiter evidence; `sd07.system_membership` | Candidate only |
| `m2.operator.bounds_hypothesis.v1` | `operator_bounds` | `PageSpatialMap`, `NotationRelationshipGraph.script_positions`, page geometry candidates | One or both limit expressions; exact operator owner; upper/lower marker pairing; no nearest-only winner | Candidate only |
| `m2.reaction.side_partition.v1` | `reaction_side` | Chemistry lexical candidates and existing source-ordered notation tokens | One or more complete `chemical_species` children; participant separators exactly between adjacent species; no geometry-only species invention | Candidate only |
| `m2.reaction.condition_attachment.v1` | `chemical_reaction` | Reaction grammar root, reaction sides and `PageSpatialMap` | Exactly two reaction sides and one arrow marker; optional condition/catalyst children require their own source evidence | Candidate only |

The registry consumes the current graph's source-neutral candidate types: `NotationRelationshipCandidate.relationship_kind ∈ {provider_sequence, writing_direction_adjacency, cross_line_projection_overlap, bounds_overlap_candidate}` plus the one proposed generic `owner_scoped_geometry_pair` kind from §5.6.5.1; `PageGeometryCandidate.relationship_kind ∈ {page_above_below, alignment_edge_proximity}`; `ScriptPositionEvidence`; and `RowHypothesis`. `owner_scoped_geometry_pair` is source-observation geometry only and is emitted before tokenization. Do not invent semantic relationship kinds such as `fraction_bar`, `radical_scope`, `script_base_candidate` or `accent_base_candidate` on `NotationRelationshipGraph`; marker roles and semantic parent/child roles are assigned after tokenization by the resolver from source observations, grammar roots, P3 claim coverage and these neutral measured edges.

#### 5.9.4 Policy-family classification

There are two independent policy dimensions. `structure_family_id` is the mathematical construct family (scripts/fractions/radicals/accents/large operators); resolve it from exact requested geometry role and registered grammar-family labels. `font_profile_id` is the exact observed font family cohort and is resolved only through the exact verified font-name alias table. No raw font aliases are currently verified in this repository; the initial registry is empty and all names resolve to DefaultFontFamilyProfile while the exact raw font-face key remains in the cohort identity. Do not infer a typesetting engine from a font name. Effective policy precedence is default construct policy → identified font profile → explicit document override → explicit page override → explicit equation-local override. A more specific override may refine feature normalization/threshold data only when qualified; it cannot bypass structural invariants, promote an unqualified rule or replace missing evidence. Mixed-font equations resolve the base and child font profiles separately; if no qualified mixed-font rule exists, use the default font profile and keep the relationship unresolved. Unknown construct family selects `DefaultMathFamilyPolicy`; unknown font selects `DefaultFontFamilyProfile`. Preserve conflicting/unknown identity as a record; no fuzzy font-name matching or generic subset-prefix stripping.

### 5.10 External notation artifact boundary — adversarial contract correction

**Verified conflict:** Part 25 explicitly says the artifact attached to `EquationPayload` is an external typed artifact and must not expose parser-specific AST/SLT/packed-forest classes, scoring internals or candidate graphs. The current `models/v1/notation.py::NotationArtifact` violates that contract: it exposes `interpretations` containing expression nodes/roots, `geometry_parse_roots`, `joint_graph`, and internal `source_token_ids`. `notation_reconstruction.py::_make_artifact` populates those fields, and `equation_payload_from_notation_artifact` attaches the complete model to `EquationPayload`. This is not merely a future concern; it is an existing design-contract mismatch.

**Required correction:** split the internal reconstruction result from the external canonical artifact. Do not create another pipeline or parser:
- Add internal frozen `NotationReconstructionDetail` in `specialists/notation_reconstruction.py` with exact fields: `detail_id`, `artifact_id`, `archive_id`, `source_index_sha256`, `page_number`, `owner_path`, `candidate_id`, `source_token_ids`, full per-character `observation_references: tuple[NotationObservationReference,...]`, `source_ranges`, `interpretations`, `geometry_parse_roots`, `joint_graph`, structural hypotheses and role assignments, geometry parse requests, `ThresholdAdjudicationRecord` values, `NotationEnumerationReport` values, producer versions and diagnostics. Its `detail_id` is SHA-256 over canonical JSON of every field except itself. Exactly one detail is paired to each external artifact ID; duplicate or missing pairs are a failed reconstruction result. It is consumed by internal resolution, claims, replay and diagnostics only.
- Keep `JointNotationReconstructionResult` as the internal stage result. Add `reconstruction_details: tuple[NotationReconstructionDetail,...]`; its `artifacts` field contains only external `NotationArtifact` projections. Internal result identity commits to both details and external artifact IDs.
- Change `_make_artifact` into two pure functions: `_make_reconstruction_detail(...)` builds the full graph/interpretations/geometry roots; `_make_external_artifact(detail, ...)` projects the allowed fields. Do not copy internal node/edge arrays into the external artifact.
- Keep `equation_payload_from_notation_artifact(artifact: NotationArtifact)` as the existing adapter. `EquationPayload` shape and the existing canonical owner/builder boundary remain unchanged.

**External `NotationArtifact` schema v2.0:** retain only:
- `artifact_id`, `schema_version="notation-artifact-2.0"`;
- archive ID, source-index digest, page number and canonical owner path;
- outcome/status using the existing `NotationArtifactStatus` vocabulary;
- exact `source_text`, a tuple of typed `source_ranges` (one contiguous RAWDICT interval per consumed P1 text SourceAddress), and compact P2 `source_references` (one span-level reference per text SourceAddress plus every required geometry-marker/supporting observation reference; no parser token IDs);
- optional `NotationAlternativeSummary` entries containing alternative-group ID, alternative count, selected flag, domain (mathematics/physics/chemistry/unspecified), opaque sorted `structure_family_ids` and role-ordered `font_profile_ids`, outcome and ambiguity reason codes only—no raw font names, metrics, AST nodes, grammar production IDs, parse roots or candidate graph;
- `NotationProjection` (plain text/LaTeX/MathML, renderer/version, projection status);
- compact `NotationLayoutOutcome` (display/inline/unknown, line grouping, alignment, label and continuation statuses; unknown when SD-09 evidence is absent);
- opaque `NotationPolicyProvenance` (policy ID/digest and qualification status);
- bounded `NotationEnumerationSummary` (overall completeness plus per-stage attempted/emitted/omitted counts and budget names/values; no candidate IDs, last keys or frontier contents);
- producer/rule version map, bounded diagnostic codes/counts. Do not expose candidate IDs, graph nodes/edges, frontier contents, parser counters per production, threshold-adjudication IDs or calibration samples.

Remove `source_token_ids`, `interpretations`, `geometry_parse_roots` and `joint_graph` from external `NotationArtifact`; move their content into `NotationReconstructionDetail`. The following concrete schema-2.0 records are normative (all models frozen with `extra="forbid"`; collections are tuples, not mutable lists):

```python
class NotationSourceRange(BaseModel):
    source_address_id: str
    start: int                 # RAWDICT character index, inclusive
    end: int                   # RAWDICT character index, exclusive; end > start
    offset_unit: Literal["rawdict_span_character_index"]
    indexing: Literal["half_open"]

class NotationSourceReference(BaseModel):
    page_number: int
    reference_kind: Literal["text_span", "geometry_marker", "supporting_observation"]
    source_address_id: str | None
    source_observation_id: str  # SHA-256 P2 observation identity
    p2_identity_key: tuple[str, ...]
    archive_section: str
    archive_path: str
    archive_role: str
    nested_path: tuple[str | int, ...]

class NotationObservationReference(BaseModel):
    # Internal-only: one record for every character/geometry observation used.
    page_number: int
    source_address_id: str | None
    source_observation_id: str
    observation_kind: str
    p2_identity_key: tuple[str, ...]
    archive_section: str
    archive_path: str
    archive_role: str
    nested_path: tuple[str | int, ...]

class NotationAlternativeSummary(BaseModel):
    alternative_group_id: str   # SHA-256
    alternative_count: int      # >= 1
    selected: bool
    domain: Literal["mathematics", "physics", "chemistry", "unspecified"]
    structure_family_ids: tuple[str, ...]  # sorted unique opaque IDs
    font_profile_ids: tuple[str, ...]      # ordered by semantic role
    outcome: Literal["recognized", "ambiguous", "partial", "unsupported", "unknown"]
    reason_codes: tuple[str, ...]

class NotationPolicyProvenance(BaseModel):
    policy_id: str
    policy_digest: str          # SHA-256
    qualification_status: Literal["qualified", "unqualified", "mixed", "unknown"]

class NotationLayoutOutcome(BaseModel):
    display_mode: Literal["display", "inline", "unknown"]
    line_grouping: Literal["single_line", "multi_line", "unknown"]
    alignment: Literal["left", "center", "right", "unknown"]
    label_status: Literal["present", "absent", "unknown"]
    continuation_status: Literal["continued", "not_continued", "unknown"]
    evidence_observation_ids: tuple[str, ...]

class NotationEnumerationStageSummary(BaseModel):
    stage_id: str
    budget_name: str
    budget_value: int
    attempted_count: int
    emitted_count: int
    omitted_count: int
    complete: bool

class NotationEnumerationSummary(BaseModel):
    completeness: Literal["complete", "limit_exceeded", "unavailable"]
    stages: tuple[NotationEnumerationStageSummary, ...]

class NotationArtifact(BaseModel):
    artifact_id: str            # SHA-256 of every other field's canonical JSON
    schema_version: Literal["notation-artifact-2.0"]
    archive_id: str
    source_index_sha256: str
    page_number: int
    owner_path: tuple[NotationOwnerReference, ...]
    status: NotationArtifactStatus
    composition_scope: Literal[
        "complete_expression", "incomplete_expression",
        "notation_or_nonnotation_ambiguous", "unknown"
    ]
    source_text: str
    source_ranges: tuple[NotationSourceRange, ...]
    source_references: tuple[NotationSourceReference, ...]
    alternative_summaries: tuple[NotationAlternativeSummary, ...]
    projection: NotationProjection
    layout_outcome: NotationLayoutOutcome
    policy_provenance: NotationPolicyProvenance
    producer_versions: tuple[tuple[str, str], ...]  # sorted unique key/value pairs
    enumeration_summary: NotationEnumerationSummary
    diagnostics: tuple[str, ...]  # bounded stable diagnostic codes only
```

**Schema validators and cross-field rules:**
- SHA-256 fields are exactly 64 lowercase hexadecimal characters. `artifact_id` is recomputed from canonical JSON of every other field (sorted keys, compact separators, UTF-8, finite numbers only); a mismatch rejects deserialization/verification.
- `source_ranges` is unique by `source_address_id`, nonempty, within the P2 RAWDICT span, and sorted by exact P1 native source order. Each range has exactly one same-address `reference_kind="text_span"` reference. Every text-span reference has exactly one range. Geometry-marker/supporting references have no range. `source_references` is unique by `source_observation_id`; all references match artifact archive/page identity.
- Alternative group IDs are unique; counts are positive; family IDs are sorted/unique; font-profile IDs retain semantic role order. At most one alternative summary is selected. `status="recognized"` requires `composition_scope="complete_expression"`, exactly one selected summary with `outcome="recognized"`, and complete enumeration. A complete but semantically ambiguous expression has `status="ambiguous"`, `composition_scope="complete_expression"`, no selected summary and at least two compatible complete alternatives. Ambiguity between notation and ordinary prose uses `composition_scope="notation_or_nonnotation_ambiguous"` and is not composable. Partial recognition uses `incomplete_expression`; unknown/inapplicable cases use `unknown`.
- `enumeration_summary.completeness="complete"` only when every required stage is complete and report counts reconcile. Any exhausted required budget makes it `limit_exceeded`; missing required evidence makes it `unavailable`. The external summary never includes candidate IDs, last keys or frontier digests.
- `producer_versions` is sorted by unique key. Diagnostics are stable bounded codes, never raw source text, font names, stack traces or arbitrary parser messages.
- `source_text` must equal the exact concatenation of the P2-resolved `source_ranges`; this is checked by `validate_external_artifact_against_p2(artifact, archive, source_index)`, not by a Pydantic validator that lacks archive bytes.

Bump schema to 2.0 and update `EquationPayload` serialization/schema references, serializers, API schemas, fixture snapshots and all tests atomically. Part 30 states no production persisted parser artifacts or live external consumers exist; therefore follow the clean-design rule and do not add v1 compatibility adapters or legacy parsing paths.

**Exact source-text and P2-reference projection rule (required by the composition contract):**

The external artifact uses two separate ledgers. Do not overload a per-character evidence reference with a repeated token-range hull.

1. `NotationSourceRange` is the authoritative text-consumption record: `(source_address_id, start, end, offset_unit="rawdict_span_character_index", indexing="half_open")`. It identifies one nonempty contiguous range in one P1 RAWDICT text span. An artifact has at most one range per `source_address_id`; if a single expression needs disjoint ranges in the same span, it is not composable as one Equation. The tuple is sorted by the P1 `SourceAddress.native_position`, then start/end.
2. `NotationSourceReference` is the P2 evidence locator ledger and has no `source_range` field in schema 2.0. It carries `page_number`, `reference_kind` (`text_span`, `geometry_marker` or `supporting_observation`), optional `source_address_id`, unique `source_observation_id`, exact `p2_identity_key`, `archive_section`, `archive_path`, `archive_role` and `nested_path`. Emit exactly one `text_span` reference for each source address in `source_ranges`; retain each geometry marker/supporting observation as its own reference. A text-span reference must resolve to the exact P2 RAWDICT span for that source address. Geometry-only references have no text range and never create synthetic text tokens.
3. Keep all per-character source-observation IDs, token IDs, lexical alternatives and exact character locators in internal `NotationReconstructionDetail.observation_references: tuple[NotationObservationReference,...]`. Do not expose them as repeated external span references. The external `NotationSourceReference` tuple is a compact projection grouped to one verified span-level reference per text source address plus the required geometry/supporting observations.
4. For each `NotationSourceRange`, resolve the exact RAWDICT span through its P2 `EvidenceLocation` and reconstruct the range by concatenating `rawdict_span["chars"][i]["c"]` for `start <= i < end`. Validate the range against `len(rawdict_span["chars"])`, not `len(CapturedTextSpan.text)`; one RAWDICT character's `c` value may contain multiple Unicode codepoints. `source_text` is the concatenation of these exact range strings in source-address reading order. Never construct it from `token.text`, normalized text or invented separators.
5. The source-range hull may include only characters belonging to the expression plus intervening whitespace. Every consumed non-whitespace character must be represented by the selected expression's source-token/marker evidence. If unrepresented punctuation or prose lies between expression characters, or the range crosses an unowned source gap, reject composition and preserve the original TextSegment. Whitespace before/after the expression remains in residual segments; whitespace between expression tokens is included in the expression range and exact `source_text`.
6. P2 text-span references and `source_ranges` are cross-validated: each range has exactly one same-address `text_span` reference; every `text_span` reference has exactly one range; geometry/supporting references have none. The P2 resolver independently verifies archive/index/page identity, the exact source address, nested locator and reconstructed character sequence before any canonical mutation.
7. Source references are unique by `source_observation_id` and sorted by source order, then reference kind and observation ID. Source ranges are unique by `source_address_id` and sorted by native source order. The artifact identity digest commits to both ledgers and the exact `source_text`.

This split avoids the current model's ambiguity: `_source_references` emits one reference per character observation and repeats the entire token range on each reference, while the canonical composition contract needs one contiguous span interval. Schema 2.0 deliberately makes the span range and the P2 observation ledger separate typed fields.


**Outcome mapping:** preserve the existing Part 30 recognition outcomes (`EXPLICITLY_IDENTIFIED`, `STRUCTURALLY_RECOGNIZED`, `PATTERN_ONLY`, `PARTIALLY_RECOGNIZED`, `AMBIGUOUS`, `UNSUPPORTED`, `INSUFFICIENT_EVIDENCE`) internally, and the Part 25 terminal dispositions (`consumed`, `retained_non_notation`, `unresolved`, `unsupported`, `unavailable`, `excluded_by_scope`, `limit_exceeded`, `failed`) for source accounting. Do not invent a new external `incomplete_budget` outcome. A report with incomplete enumeration maps to the existing `limit_exceeded`/resource-limit outcome and prevents unique acceptance. A complete but unresolved candidate maps to `PARTIALLY_RECOGNIZED`, `AMBIGUOUS` or `INSUFFICIENT_EVIDENCE` as appropriate. Keep `NotationRelationDecision.disposition` values `accepted`, `rejected`, `ambiguous`, `unresolved`, `unsupported`; use reason codes and report completeness rather than expanding that enum unnecessarily.

**Exact outcome/terminal mapping:**

| Internal Part 30 recognition outcome | External `NotationArtifact.status` | Part 25 source terminal disposition | Projection rule |
|---|---|---|---|
| `EXPLICITLY_IDENTIFIED` | `recognized` | `consumed` | Emit normalized projection only when family policy and all structural prerequisites are qualified. |
| `STRUCTURALLY_RECOGNIZED` | `recognized` | `consumed` | Emit projection only when one complete structure is selected; retain pattern/domain labels as provenance. |
| `PATTERN_ONLY` | `insufficient_evidence` | `unresolved` | No disputed LaTeX/MathML; retain source text and bounded evidence summary. |
| `PARTIALLY_RECOGNIZED` | `partially_recognized` | `unresolved` | Do not emit a complete Equation for the incomplete span; preserve recognized subparts and source coverage internally. |
| `AMBIGUOUS` | `ambiguous` | `consumed` only when `composition_scope="complete_expression"` and the exact source range is composed into one Equation; otherwise `unresolved` | A complete expression envelope with multiple compatible interpretations may be one Equation with source text only and no disputed LaTeX/MathML. Ambiguity between notation and prose is not composable. |
| `UNSUPPORTED` | `unsupported` | `unsupported` or `retained_non_notation` according to scope | Never fabricate a parse; preserve original content. |
| `INSUFFICIENT_EVIDENCE` | `insufficient_evidence` | `unavailable` or `unresolved` | Preserve source content; state which capture/evidence prerequisite is unavailable. |
| Any parser/graph/materializer budget exhausted | `resource_limit_exceeded` | `limit_exceeded` | No unique acceptance; preserve exact bounded summary and frontier digest internally. |
| Scope explicitly excludes the content | `excluded_by_scope` | `excluded_by_scope` | Leave it to the owning content path; do not create a notation Equation. |
| Internal execution/validation failure | `failed` | `failed` | Fail closed; do not silently convert to unsupported or no-candidate. |

`retained_non_notation` is used only when the complete candidate enumeration establishes that the source span is ordinary non-notation content; it is not a synonym for unsupported or unrecognized. A limit-exceeded search can never produce `retained_non_notation` because absence was not established.

**Canonical composition rule:** only a source-complete notation expression envelope becomes one canonical `ElementType.EQUATION`. A uniquely recognized expression may carry normalized projections only when its family policy and all structural prerequisites are qualified. A complete expression with multiple compatible interpretations may still become one Equation with `status="ambiguous"`, exact source text, and no disputed LaTeX/MathML. It is composable only when the ambiguity is between interpretations of the same complete notation expression, not between notation and ordinary prose, and all alternatives share the same page/owner/source interval. Incomplete, limit-exceeded, unsupported or insufficient-evidence material remains source-backed content with its terminal disposition; it is not fabricated into a complete Equation. The internal reconstruction detail remains available for investigation/replay but never leaks into the canonical document payload.

**Adversarial tests:** assert external artifact JSON contains no `joint_graph`, `geometry_parse_roots`, `interpretations.nodes`, parser root IDs, grammar production IDs or per-production scoring/counters; assert internal reconstruction detail retains them and round-trips. Verify ambiguous complete expression yields one Equation and no disputed projection; partial expression yields retained source content and no Equation; projection failure does not erase a valid source-backed artifact; policy/limit diagnostics survive external projection only as bounded summaries. Verify no internal field is reachable through `EquationPayload.notation_artifact`.

### 5.11 Close the joint-solver feedback gap inside the existing reconstruction function

**Verified current behavior:** `reconstruct_notation_jointly` receives an already computed `NotationResolutionResult`, calls `_geometry_seed_specs` once, parses each geometry-seeded token interval once, then builds artifacts and `NotationJointGraph`. The graph builder receives the original `resolution_result.structures`. Geometry-seeded parse roots are attached to the graph/artifact, but are not passed back through `resolve_notation_candidates` and cannot create new structural hypotheses or revise a competing assignment. The current implementation is therefore a useful joint-evidence vertical slice, but not yet the bounded fixed-point solver specified in Part 24 §4.4.

**Required minimal correction:** promote the existing `reconstruct_notation_jointly` implementation to own a deterministic bounded agenda. Do not add another pipeline, specialist runner or cyclic specialist call chain.

#### 5.11.1 New internal parse-evidence input to the existing resolver

Define frozen `NotationGeometryParseEvidence` in `specialists/notation_resolver.py`:
- `evidence_id`, geometry candidate ID/kind, exact `structure_component_role`, mapped `parse_component_role`, admission context, parent hypothesis ID and parent production ID;
- owner path, archive/index/page identity, source observation IDs and ordered token IDs;
- complete grammar root IDs, production IDs, family labels, convention/profile IDs and parser/grammar versions;
- parse outcome (`parsed`, `no_match`, `resource_limit_exceeded`, `unavailable`);
- source interval and token coverage status, policy digest and request ID.

The evidence record is a bounded summary of a geometry-seeded parse, not an AST or a new source identity. It is created from each existing `GeometrySeededParseRequest` and its `GrammarResult`; it references the full parse alternatives held in the internal reconstruction detail. Extend `resolve_notation_candidates` with a required policy context and an optional tuple of these internal geometry-parse evidence records. The resolver combines them with the original `NotationCandidateSet` alternatives and the existing `NotationRelationshipGraph`; it returns a new immutable `NotationResolutionResult` preserving all prior and new hypotheses/decisions. It must not mutate the input result.

#### 5.11.2 Deterministic agenda algorithm

Within `reconstruct_notation_jointly`:
1. Validate archive/index/page/owner, relationship-graph, candidate-set, initial-resolution and policy digests exactly as today.
2. Seed an ordered queue from the initial resolution's **all hypotheses**, not only accepted `structures`, plus existing page-geometry, row and source-relationship candidates. Candidate and ambiguous hypotheses may seed additional parses; unsupported or scope-violating hypotheses may not.
3. Pull the next stable geometry spec using the priority/order contract in 5.6.6. Deduplicate by request ID, which includes geometry candidate ID, both role enums, parent hypothesis/production IDs, exact owner/source/token IDs, grammar/parser/admission versions and policy digest.
4. Enforce the 128-request and 64-token/request limits before constructing the parse. Parse only the ordered text-token interval; drawing/path observations remain geometry references.
5. Convert the parse outcome into `NotationGeometryParseEvidence`. A complete root is new syntax evidence; a partial/no-match/limit/unavailable result is retained with its explicit outcome and cannot satisfy a prerequisite requiring a complete root.
6. Re-run `resolve_notation_candidates` with the accumulated geometry-parse evidence. It must preserve the initial alternatives and produce new `NotationStructureHypothesis` records, not only accepted structures.
7. Derive further geometry specs from newly added hypotheses and append only unseen request IDs. If no new hypothesis IDs and no new request IDs are produced, the agenda is at a fixed point.
8. Continue until fixed point or any existing request/parser/materialization/graph budget is reached. Because each pass must add at least one previously unseen request and total requests are capped at 128, the maximum number of productive resolver passes is 128; one final no-change pass may confirm convergence. Do not add an independent arbitrary iteration limit.
9. Build the final joint graph and internal reconstruction detail from the final resolution result, every parse request/evidence record, all competing hypotheses, and every limit/frontier report. External `NotationArtifact` is projected only after the final result is frozen.

Stable queue key: `(owner_key, geometry_kind, structure_component_role, parse_component_role, parent_hypothesis_id, parent_production_id, source_observation_ids, token_ids, geometry_candidate_id)`. If two specs have the same key, merge provenance only when their semantic roles and exact source intervals are identical; otherwise retain separate alternatives. No Python object identity or set order enters the key.

#### 5.11.3 Monotonicity and solver invariants

- Evidence and hypotheses are append-only. A new parse root may add a hypothesis or change its adjudication status, but it may not delete a prior candidate or source observation.
- A prior `accepted` structure is not immutable truth: if new evidence introduces a competing compatible hypothesis, downgrade the selected projection to ambiguous/unresolved and retain both.
- A candidate may be rejected only by a named hard invariant or a qualified family rule with recorded evidence. A missing parse, unknown geometry, blocked LOS or resource cap does not reject it.
- Resolver outputs are deterministic functions of the complete accumulated evidence set and policy digest. Re-running with the same set produces the same hypothesis IDs/statuses.
- Aggregate completeness is monotonic: if any parse request or upstream stage is incomplete, the final joint result is incomplete even if the remaining evidence yields one candidate.
- The fixed point is reached only when the agenda is empty and every required candidate source family has been enumerated completely. An empty queue caused by a limit is not a fixed point.

#### 5.11.4 Exact model/call-site changes

- `NotationResolutionResult`: add `geometry_parse_evidence_ids`, `hypotheses`, `enumeration_reports`, `policy_digest` and `complete`; keep `structures` as accepted projections.
- `resolve_notation_candidates`: add required keyword-only `policy_context` and `claim_stage_result`, plus optional `geometry_parse_evidence`; validate the P3 candidate/claim bijection before resolution. Update all tests/callers atomically. No implicit default policy.
- `reconstruct_notation_jointly`: accept the same `policy_context` and immutable `claim_stage_result`; retain initial/final resolution IDs and claim-result ID; build geometry requests iteratively and use the final resolution for graph/artifact construction.
- `JointNotationReconstructionResult`: include initial/final resolution IDs, claim-result ID, all parse requests/evidence IDs, fixed-point status, enumeration reports and internal reconstruction details.
- `_build_joint_graph`: include every hypothesis and geometry-parse evidence edge, not only `resolution_result.structures`; preserve rejected/ambiguous/unresolved nodes and limit frontiers.
- `_geometry_seed_specs`: accept all hypotheses and return a deterministic iterator; include geometry-role seeds even when there is no complete expression parse.

**Acceptance fixtures:** geometry-seeded fraction numerator/denominator parses add a competing fraction hypothesis; a script base parse reveals a nested script and triggers a second request; a new parse creates a competing parent and downgrades prior acceptance to ambiguity; a blocked-LOS candidate still participates; no new hypothesis yields a fixed point; request cap reached before fixed point yields `resource_limit_exceeded` and no unique result. Assert pass count, request IDs, final resolution ID, all retained alternatives and completeness report.

## 6. Updated architecture — existing components, native PDF only

This is a component dependency view, not a verified runtime call sequence. All named functions/classes in the diagram are existing repository symbols; the final specialist integration edge requires verification and completion (G15).

```mermaid
flowchart TD
 P1["PyMuPDFPageCaptureWorker"] --> P2["build_page_spatial_map / PageSpatialMap"]
 P2 --> G["build_notation_relationship_graph / NotationRelationshipGraph"]
 G --> P["build_notation_policy_context / NotationPolicyContext (proposed pure helper)"]
 G --> C["build_notation_candidate_set / NotationCandidateSet"]
 C --> E["BoundedEarleyParser"]
 G --> R["resolve_notation_candidates / NotationResolutionResult"]
 C --> R
 P --> R
 E --> J["reconstruct_notation_jointly"]
 R -->|"all structural hypotheses, not only accepted structures"| J
 J --> A["equation_payload_from_notation_artifact / EquationPayload"]
 A -. G15 integration .-> D["CanonicalDocumentBuilder"]
```

| Existing module | Existing contract to extend | Work |
|---|---|---|
| capture/pymupdf/page_capture.py | PyMuPDFPageCaptureWorker | G01: enrich capture only where needed |
| specialists/notation_evidence.py | build_page_spatial_map, SpatialObservation, PageSpatialMap | G02: evidence correlation and lexical fidelity |
| specialists/notation_relationships.py | build_notation_relationship_graph, ScriptPositionEvidence, NotationRelationshipCandidate, NotationScopeQualification | G03–G07: pair geometry, scope and rule hypotheses |
| specialists/notation_resolver.py | resolve_notation_candidates, _neutral_script_attachment_candidates, _script_decisions, _fraction_decisions, _resolve_fraction_component_exclusivity, ResolvedNotationStructure | G06–G10: attachment, ownership, nested structures |
| specialists/notation_candidates.py | build_notation_candidate_set, NotationCandidateSet, NotationLexicalAlternative | G02/G11: preserve alternatives |
| specialists/notation_grammar.py | existing grammar productions | G11: extend coverage |
| specialists/notation_earley.py | BoundedEarleyParser | retain; change only for demonstrated defects |
| specialists/notation_reconstruction.py | reconstruct_notation_jointly, _build_geometry_parse_roots, _build_joint_graph, JointNotationReconstructionResult, equation_payload_from_notation_artifact | G11–G12/G15: joint constraints and existing payload adapter |
| specialists/registry.py | SpecialistRegistry, SpecialistRunner | G15: verify and complete existing specialist integration |
| models/v1/notation.py | existing notation artifact and interpretation contracts | extend only when existing fields cannot represent required evidence |
| existing tests, source oracle and CI | existing qualification infrastructure | G16: baseline and regression qualification |

No new pipeline, source index, region processing stage, evidence fusion stage, parser, authoritative tree or composition framework is approved. G04 optional metrics are helper evidence within existing components, not a new stage. G05 scope belongs in existing relationship graph and layout contracts. G07 rule evidence belongs in existing graph/resolver. G13–G14 are excluded. The policy helper and contracts in sections 5.1–5.3 are the selected design proposal; other proposed symbols elsewhere in this document are illustrative, not approved additions: first demonstrate an existing contract cannot be extended safely, then document the concrete defect, alternatives, and minimal change. Verify actual callers and signatures before implementation; do not infer orchestration from the diagram. Preserve existing source identity and ambiguity contracts.

### 6.1 Normative data contracts and integration boundaries

| Existing producer | Required output and consumer contract |
|---|---|
| PyMuPDFPageCaptureWorker / build_page_spatial_map | Preserve original observation identities; attach optional capture and correspondence evidence. |
| Proposed pure notation_policy.py helper | Build one immutable `NotationPolicyContext` from the existing `PageSpatialMap`, policy-independent `NotationRelationshipGraph`, and digest-verified `NotationPolicyManifest`; resolve candidate-specific `EffectiveMathPolicy` values for the existing resolver. No independent stage, second source index, graph mutation or runtime threshold fitting. |
| build_notation_relationship_graph | Carry only source-neutral measurements, scope and pair/rule evidence. Preserve unknown features; do not embed policy or calibration state. |
| build_notation_candidate_set / existing grammar | Preserve lexical alternatives and packed roots; geometry seeds may span provider lines within qualified scope. |
| resolve_notation_candidates | Consume the exact page `NotationPolicyContext` and P3 claim result; emit role-labelled structural hypotheses including unresolved alternatives and candidate-specific adjudication records. Direct ownership constraints are interpretation-local, not global token exclusion. |
| reconstruct_notation_jointly | Consume all hypotheses and packed roots; evaluate identity, scope, ownership, acyclicity and grammar compatibility; preserve residual ambiguity and incomplete search. |
| equation_payload_from_notation_artifact | Derive payload from supported interpretation projections; persist policy digest and adjudication references in existing notation artifact. |
| SpecialistRegistry / SpecialistRunner / CanonicalDocumentBuilder | Verify actual caller and composition contracts before modifying integration; no parallel orchestration. |

The diagram remains a dependency view, not a verified call sequence. Policy is an in-process helper invoked by the graph builder, not an orchestrated stage. Downstream consumers validate the same policy digest; do not recalibrate independently. G15 caller verification and production-level grammar review remain open implementation-readiness blockers.

### 6.2 Verified execution substrate and composition safety contract

Branch inspection: registry.py, builder.py, notation_claims.py and specialists/__init__.py (2026-12-19). This verifies callable boundaries, not a production entry-point trace. Branch tree discovery (GitHub Git tree recursive response, truncated=false) corrects the earlier assumed path: mapper is a package, not mapper.py. See 6.2.1 for verified mapper and existing integrated specialist boundaries. Application-level invocation remains to be traced.

- SpecialistRunner.run(specialist_id, inputs) delegates directly to descriptor.execute(inputs); it does not construct dependencies, schedule stages, catch exceptions or commit mutations. Missing execution raises NotImplementedError. SpecialistRegistry.register rejects duplicate IDs. SpecialistProbe.probe_page permits overlapping applicability; probe results cannot grant exclusive ownership.
- register_notation_claim_stage registers notation_claims version 1.0 with run_notation_claim_stage. NotationClaimStageInput is frozen and contains archive, source_index, candidate_set. The stage rejects wrong input types, constructs claims/evidence and checks one claim per candidate. NotationClaimStageResult checks archive/index identity, unique claims and terminal units, equal claim/terminal counts, unique and disjoint tokenized/unconsumed observations whose union equals the source-text inventory, terminal membership and facet coverage digest. Preserve all these checks; additionally test candidate-to-terminal bijection rather than relying on counts alone.
- CanonicalDocumentBuilder.add_root and add_child mutate the document and maintain root/child references; mark_source_consumed requires a unique page inventory and unique source ID. validate revalidates the complete model and replaces the builder's document with an independent validated instance. None of these methods is a transaction or a semantic resolver.

Proposed integration safety rules (binding for G15): prepare all page reconstruction results against one unchanged working-document snapshot; validate archive/index/page/owner identities and policy digest before mutation. Build a composition plan without modifying the input. Apply it to a deep copy using the existing builder, validate, and return the validated copy only on success. Never mark a source consumed merely because it appears in a competing hypothesis or P3 claim. An unresolved interpretation must not silently replace existing text. Repeated application must either return the identical validated result or reject an already-applied plan before mutation; never append duplicate roots. The exact element insertion/replacement API remains gated on inspection of the actual document payload and composition callers; do not invent a second canonical document owner.

Adversarial acceptance cases: duplicate specialist registration; missing execute; wrong stage input; archive/index mismatch; equal claim counts with mismatched terminal identities; overlapping probe proposals; a composition plan whose second mutation fails after its first succeeds (original document byte-equivalent); duplicate application; missing source inventory; unresolved equation retaining original text. These are proposed tests, not executed results.


#### 6.2.1 Verified mapper and existing integrated specialist path

All paths below are relative to src/learning_platform/pipeline/v1 unless otherwise stated. The feature-branch recursive tree was inspected, not default-branch search.

- mapper/archive_adapter.py: ArchiveToMapperAdapter.to_mapper_input converts CaptureArchive to CaptureObservationDocument.
- mapper/pdfmapperpmp_to_cd_mapper.py:200–205: PdfMapperPmpToCdMapper.map_document returns BaselineMappingResult; map_capture_observations at 449 is its convenience entry. Mapping dispositions include unsupported_by_mapping_contract (305–366); do not equate baseline absence of a canonical node with missing source evidence.
- mapper/canonical_document_mould.py:43–79: CanonicalDocumentMould.create_sealed_baseline invokes mapper, serializes document and report with sorted keys and finite JSON, hashes both; create_pipeline_document independently invokes mapper to produce B, not a copy of A. SealedCanonicalDocument.load_document returns a fresh graph; verify checks both hashes. Preserve this A/B boundary.
- specialists/tables/vertical_slice.py:43–207: TableVerticalSliceInput binds archive, source_index, baseline, mapping_report, capture, working_document and page_number. run_table_vertical_slice validates sealed A, archive/index/report/source digest, exact archive adapter input, A/B document identity and B extraction archive; reconciles P2 and resolves exact source records; probes/runs TableReconstructionSpecialist; invokes TableComposer.compose; rechecks A; builds table claims and verifies ClaimEvidenceIndex binding. Result includes working_document, reserved_text_source_ids, inventory reconciliation, claim_set and claim_evidence_index. This is an existing integrated P4 reference, not evidence that a production application calls it.
- specialists/text_flow.py:564–1049: TextFlowSpecialist.run (607) validates A/P2/archive/capture/B, reverse-resolves each P2 block/span, and creates one Paragraph root per conservative TextLineGroup plus one TextSegment child per nonempty span. It marks the block/span inventory entries consumed, preserves exact span text, emits one source disposition per span, and returns TextFlowExecutionResult(working_document, page_result, claims, evidence index). This is the existing component that creates paragraph owners; notation must not create a competing paragraph detector.
- specialists/list_reconstruction.py:668–710, 743–1398: ListReconstructionInput requires the Stage-1 TextFlowExecutionResult. The specialist consumes only deferred list spans, rejects duplicate/overlapping or source-order-conflicting groups, and emits LIST/LIST_ITEM roots with content-only TextSegment children. It already records exact half-open source_text_range metadata and marker_source_ranges on LIST_ITEM. Stage-2 output must preserve every Stage-1 node.
- specialists/footnote_reconstruction.py:305–323, 371–970: FootnoteReconstructionInput consumes the Stage-1 TextFlow result and optional Stage-2 list result. It validates Stage-1/2 handoff identity and unchanged Stage-1 nodes, then creates page-local FootnoteAssociation records. Each association targets a specific TextSegment ID and an exact [marker_start, marker_end) range in that segment's text. The association is a document-level relation, not a replacement of the source text.
- The existing P4 handoff contract is therefore: optional TableVerticalSlice first (its reserved_text_source_ids are passed to TextFlowInput.reserved_source_ids); TextFlowSpecialist; ListReconstructionSpecialist using TextFlowExecutionResult; FootnoteReconstructionSpecialist using TextFlowExecutionResult plus the List result when deferred list spans exist; notation reconstruction last, using the final returned B. Notation must run after footnotes because footnote associations already point to canonical TextSegment IDs/ranges. Do not run notation between Stage 1 and Stage 2 or Stage 2 and Stage 3: those specialists explicitly validate prior-stage node identity.
- The source TextFlow and TableComposer currently create full-span TextSegment children without a source_text_range field in their metadata; ListReconstruction already records source_text_range for its partial content projection. Add source_text_range={start:0,end:len(span.text)} to full-span TextFlow/TableComposer segments in the implementation change. Notation may split only a segment whose range is explicit and whose text equals the corresponding P2 source substring. Do not infer offsets from rendered text, normalized text, or geometry.
- specialists/__init__.py exports the text/list/footnote/table registration helpers and notation evidence/relationship builders, but defines no P4 coordinator or complete notation reconstruction registration. SpecialistRunner.run is a direct call, not a scheduler. tests/unit/pipeline/v1/specialists/test_text_flow_e2e.py proves only P1→P2→P3→TextFlow→B reload; it does not prove table→text→list→footnote→notation orchestration. No production caller for the full P4 handoff was found in the inspected tree. The application runner/factory remains a separate path (§6.2.2); do not claim this chain is invoked by the application.
- tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py:132–281: _compose is a test helper, not a production adapter. It constructs roots/owners/list/table children, adds equations and marks sources consumed; 293–347 tests accounting and owner contexts; 360–472 exercises actual P2 source addresses. Reuse these tests as regression contracts, not as proof of end-to-end reconstruction.

Selected integration direction: retain independent A/B creation and existing P2 reconciliation; use the table vertical slice as a contract reference for notation integration, not as a new shared orchestration framework. Do not place notation reconstruction in the baseline mapper: doing so changes A and B together and destroys the baseline comparison. Do not copy table-specific source reservation semantics blindly; notation may be nested under table/list/text owners. Existing table reservations and owner identity must be respected. Application caller and relative table/text/notation ordering require further verification before a hook is selected.

Adversarial checks: A and its report hashes unchanged; B failure leaves caller B unchanged; archive mismatch rejected before reconstruction; unsupported baseline mapping still traceable through P2; existing table-owned equation remains under its owner; test helper is never imported into application code. No application tests executed in this audit.

#### 6.2.1.1 Native drawing owner-scope candidates — the missing bridge

**Verified current limitation:** the mapper explicitly records each page NativeObjectRecord as unsupported_by_mapping_contract; it does not create a canonical paragraph/equation owner for a drawing. PageLayoutMap is owner-neutral: _region_candidates groups P1 text_block with its text_span/text_character members and separately groups P1 drawing with its drawing_component members. PageLayoutSpatialRelationship records only exact bounds_intersection/bounds_contains/bounds_touch between component bounds in the same coordinate space. The table page-layout adapter can add active canonical table-region references, but there is no generic paragraph/list owner overlay for drawing components. In notation_relationships.py, page_root_paths are created only from text_character source addresses; other observations are attributed only when their exact source_address_id appears in _owner_paths(working_document,page). Consequently, a native drawing component normally remains unattributed even when it visually overlaps a text owner. Do not claim G07/G09/G10 vector evidence is already owner-bound.

**Minimal extension in existing components:** do not change the baseline mapper's unsupported_by_mapping_contract disposition, create a drawing CanonicalDocument node, or add another layout/ownership stage. Extend the existing PageLayoutMap and NotationObservationOwnerAttribution data path with an explicitly candidate-only owner bridge:

1. Build owner_by_text_observation from the existing exact owner attribution of each text_character observation. The source is the exact RAWDICT SourceAddress → canonical owner path from _owner_paths, or the explicit page_root path already assigned by the relationship builder. No source-order/index join is permitted.
2. For every PageLayoutRegionCandidate, derive its text-owner set from only its member text_character observations. Keep the exact region_candidate_id → sorted distinct owner paths and contributing text observation IDs. A region with more than one owner path is multi-owner; do not flatten it.
3. For each drawing_component observation, enumerate every existing PageLayoutSpatialRelationship and PageGeometryCandidate whose exact endpoint observation ID is that drawing component and whose opposite endpoint is a text_character/text_span/text_block observation in the same page and coordinate space. Also emit the exhaustive drawing_text_scope_candidate pairs specified in §6.2.1.5; do not rely only on the existing nearest-projection PageGeometryCandidate subset. Preserve relation kind, overlap/offset measurements, region IDs and exact component endpoint IDs. Do not use a nearest region or infer from the parent drawing block index.
4. Resolve a text_character endpoint through its exact owner_attribution record. Resolve a text_span endpoint through its exact owner_attribution when attributed; otherwise use only the owner set derived from the containing text-block PageLayoutRegionCandidate's member text_character observations. Resolve a text_block endpoint through that same exact member-character owner set. Collect all distinct owner paths reached by the drawing component. If none, disposition is unavailable. If one, disposition is unique_candidate. If more than one, disposition is ambiguous and every owner path is retained. A unique candidate is still geometric scope evidence, not a canonical source link.
5. Extend NotationObservationOwnerAttribution with optional candidate_owner_paths, supporting_layout_relationship_ids, supporting_page_geometry_candidate_ids and owner_scope_candidate_status: Literal["not_applicable","unavailable","unique_candidate","ambiguous"]. Keep status="unattributed", owner_path=() and basis="region_owner_candidate" for every region-derived association. Extend the validator so candidate paths are nonempty, sorted/unique, and all referenced layout/geometry evidence IDs resolve to the exact graph records. Only canonical_source_address and page_root_scope may produce status="attributed".
6. PageLayoutCanonicalRegionReference is not drawing-owner evidence in this version. The current table adapter's candidate_id and component_id identify a table candidate/slot, not a drawing observation or PageLayoutRegionCandidate. Retain active/alternative table references as table-boundary constraints only; an alternative_not_selected reference never constrains a selected table owner. Do not promote an owner-neutral region to active merely because its bounds overlap.
7. The resolver may use a unique region owner candidate to retain a drawing-marker structural hypothesis and to join it to text roots whose exact owner path matches that candidate. It must carry owner_scope_status="region_candidate" when one or more candidate owner paths exist, or "unresolved" when none exist; owner_path remains empty and candidate owner paths/relationship IDs are carried separately. Multiple candidate owners remain separate hypotheses. A region-derived owner candidate alone never satisfies the hard owner_scope constraint and never permits accepted/recognized status or Equation composition. Acceptance requires either an exact canonical source-address owner link or a separately qualified owner-association rule with independent held-out evidence; until then the drawing hypothesis is unresolved.
8. Count every drawing-to-text owner association examination and emitted owner candidate against the existing shared page geometry comparison/edge budgets. On exhaustion, graph construction fails atomically under the typed resource-limit contract in §G02.1/§5.6.5. No partial owner candidate set is published as complete.

**Required tests:** drawing component whose region intersects one paragraph owner; component touching one owner region; component intersecting two adjacent paragraph owners; component overlapping a table cell with an active table overlay; component near an alternative_not_selected table overlay; no intersection; coordinate-space mismatch; drawing region containing text region; text region containing drawing region; same drawing linked to two text components under the same owner; same drawing linked to two different owners; duplicate layout relationship; missing/ambiguous owner path; geometry-budget exhaustion. Assert exact source/region/owner IDs, deterministic candidate sets, no fabricated canonical owner path, no source inventory mutation and no accepted notation when scope is only region-derived.

**Capability consequence:** until the owner-association rule is independently qualified, vector-derived fraction bars, radical hooks/vincula and accents can be enumerated as unresolved candidates only. Text-backed marker glyphs whose source address already maps to a canonical owner continue through the existing exact owner path. This is a deliberate fail-closed boundary, not proof that vector-only math has been recognized.

#### 6.2.1.2 Graph retention and validation of candidate owner scope

The resolver receives NotationRelationshipGraph, not PageLayoutMap. It therefore cannot validate a supporting PageLayoutSpatialRelationship ID if the graph retains only layout_map_id. Make the evidence self-contained in the existing graph:

- Add immutable fields to NotationRelationshipGraph: observation_correspondences; unmatched_rawdict_observation_ids; unmatched_trace_observation_ids; unlocated_native_geometry_observation_ids; page_layout_relationships (the exact PageLayoutMap.spatial_relationships tuple); and canonical_region_references (the exact PageLayoutMap.canonical_region_references tuple). Include all fields, sorted by their stable endpoint/region keys, in graph_id and verify_identity. The graph still binds layout_map_id and must verify the copied layout tuples equal the input PageLayoutMap tuples before construction. Validate that every RAWDICT/trace character observation appears in either a correspondence group or its respective unmatched tuple; no observation is both matched and unmatched. Validate unlocated_native_geometry_observation_ids as the sorted exact subset of drawing_component observations whose bounds are unavailable or whose provider primitive has no supported point/bounds representation.
- Retain the exact PageLayoutCanonicalRegionReference tuple in the graph for table/region constraints, but do not treat those references as drawing-owner evidence in this version. The current table adapter's candidate_id is a table reconstruction candidate ID and component_id is a table/table-cell component or slot ID; neither is the drawing_component observation ID nor a PageLayoutRegionCandidate ID. A table overlay therefore cannot be used as a drawing-owner link without a separate exact component association.
- Add owner_scope_candidate_id to NotationObservationOwnerAttribution, computed from the drawing observation ID, sorted candidate owner paths, sorted PageLayoutSpatialRelationship IDs, sorted PageGeometryCandidate IDs and the owner-candidate rule version. It is null only for not_applicable/unavailable; it is required for unique_candidate/ambiguous.
- In build_notation_relationship_graph, order work as: (1) exact source-address/page-root owner attribution for every observation; (2) existing neutral script/row/page-geometry candidate generation; (3) region-owner candidate derivation for drawing_component observations; (4) final graph digest and cross-record validation. This order allows a drawing with no canonical source link to retain neutral page-geometry edges before owner-scope candidates are derived. Do not make semantic family decisions in this builder.
- For each drawing component, use the exact PageLayoutSpatialRelationship endpoints and PageGeometryCandidate endpoints that include that drawing observation. The opposite endpoint must resolve to a text_character/text_span/text_block observation in the same page and coordinate space. Resolve text_character ownership through its exact owner_attribution record. Resolve text_span ownership through its exact owner_attribution when attributed; otherwise use only the owner set derived from its containing text-block PageLayoutRegionCandidate's member text_character observations. Resolve text_block ownership through that exact member-character owner set. Do not infer owner from PageLayoutCanonicalRegionReference in this version: current table references identify table candidate/slot geometry, not a drawing component. They remain available as table-cell boundary/context constraints and alternative_not_selected references never supply owner evidence. The resulting owner paths are candidate scope only.
- The graph validator must verify every candidate path has a nonempty, valid NotationOwnerReference chain; every supporting layout/page-geometry relation ID exists in the retained graph tuples; canonical-region references are validated separately as table-boundary context and are not included in owner-candidate identity; every referenced observation belongs to the same page/archive/index; and every relationship's coordinate space equals the drawing observation's coordinate space. Candidate paths and evidence IDs are sorted/unique. A candidate path cannot be copied into owner_path, and owner_attribution.status must remain unattributed with basis region_owner_candidate.
- The resolver can now validate and enumerate candidate owner paths without receiving PageLayoutMap as a second independent input. It must include owner_scope_candidate_id and the full supporting evidence IDs in each NotationStructureHypothesis. If the same drawing observation has two owner paths, create separate hypotheses; do not select the first sorted owner.

This is a bounded extension to the existing graph contract. It does not change CanonicalDocument, P1/P2 source identity, mapper disposition, PageLayoutMap ownership semantics or the application pipeline. It makes the evidence auditable while preserving the rule that geometric region overlap is not canonical ownership.

#### 6.2.1.3 Local treatment of unowned drawing observations

An unowned drawing observation must not silently disappear, but it must not make every unrelated text expression on the page unresolved.

- Page-wide NotationScopeQualification continues to qualify page identity and the canonical owner boundaries of the text observations used by a hypothesis. The mere presence of an unowned drawing_component does not set global_resolution_eligible=false for all text-only hypotheses.
- Every drawing_component with owner_attribution.status="unattributed"—including owner_scope_candidate_status="unavailable", "unique_candidate" or "ambiguous"—remains in P2/P3 source accounting and in the graph's unowned_observation_ids. All three statuses create a local blocker when an exact layout/geometry relation connects the drawing to a proposed structure; a unique candidate is still unqualified scope evidence, not ownership. None can become a marker reference in an accepted structure.
- If that unowned drawing component has an exact PageLayoutSpatialRelationship or PageGeometryCandidate endpoint to a text observation that contributes to a proposed structure, attach the same local blocker record to every NotationStructureHypothesis whose recursive descendant-token source-observation coverage intersects those related text observation IDs. Resolve text_character observations to RAWDICT token source IDs through ObservationCorrespondence; do not use trace IDs as token identity. For a text_span or text_block endpoint, expand through the exact PageLayoutRegionCandidate component membership to its member text_character observations, and include both the original endpoint ID and expanded character IDs in related_text_observation_ids. This includes the smallest containing structure and every consuming structural ancestor, so a possible fraction bar cannot block only a numerator/denominator child while leaving the parent fraction accepted. The record fields are blocker_kind="unowned_native_geometry", source_observation_id, related_text_observation_ids, relation/candidate IDs, coordinate space and reason. The hypothesis remains candidate/unresolved; no accepted Equation is emitted from it.
- If no exact layout/geometry relation connects a located unowned drawing to the expression, it does not block an independent text-only parse. The graph still reports the unowned observation; no claim is made that it is non-mathematical. An unlocated drawing (bounds unavailable/unsupported primitive) cannot be localized to an equation: retain it in unlocated_native_geometry_observation_ids and keep independent equation artifacts eligible, but set the aggregate JointNotationReconstructionResult completeness to partial and list those exact source observation IDs in its unresolved coverage. The aggregate result must never claim complete page coverage while an unlocated native drawing remains.
- Local blockers are part of hypothesis identity and enumeration accounting. They are not dropped during fixed-point iteration, and a later pass may clear one only by adding a verified owner-scope/marker hypothesis for the same exact observation; it may not delete the source observation.
- A page with unresolved local drawing blockers can still emit other independently complete equations. It must preserve the blocked region's original text and report the affected source/observation IDs.

This avoids both failure modes: globally disabling unrelated equations because a decorative drawing is unowned, and accepting a text-only parse that silently ignores a potentially relevant unowned native stroke.

#### 6.2.1.4 Exact local-blocker record and propagation

Define frozen `NotationHypothesisBlocker` in `models/v1/notation.py` adjacent to `NotationJointGraph` (shared model layer); import it into `specialists/notation_resolver.py` and add `local_blockers: tuple[NotationHypothesisBlocker, ...]` to `NotationStructureHypothesis`. Do not make the shared models layer import a pipeline specialist.

`NotationHypothesisBlocker` fields:
- `blocker_id: str` — SHA-256 over the canonical JSON of all remaining fields.
- `blocker_kind: Literal["unowned_native_geometry"]`.
- `source_observation_id: str` — exact drawing_component observation ID.
- `related_text_observation_ids: tuple[str, ...]` — nonempty, sorted, unique IDs of text endpoints in the exact supporting relations.
- `page_layout_relationship_ids: tuple[str, ...]` and `page_geometry_candidate_ids: tuple[str, ...]` — sorted, unique; at least one tuple is nonempty.
- `coordinate_space: str`.
- `reason_code: Literal["no_owner_path","unqualified_owner_candidate","ambiguous_owner_paths","unsupported_primitive_geometry","coordinate_scope_unresolved"]`.
- `detail: str` — stable machine reason, not free-form model commentary.

Validation must resolve the source observation as kind drawing_component and every related text observation as text_character/text_span/text_block in the same page and coordinate space. Each layout relationship/page geometry candidate must include the exact drawing observation and at least one listed text endpoint. The source observation's owner_attribution.status must be unattributed and owner_scope_candidate_status must be unavailable, unique_candidate or ambiguous. A unique candidate is still unqualified and therefore produces the same blocker when it is geometrically related to a proposed structure; only an exact canonical source-owner attribution or independently qualified owner-association rule can clear it. A blocker ID includes the exact source IDs and evidence IDs; no coordinate-only identity.

Propagation rules:
1. A hypothesis with any local blocker cannot have disposition accepted, cannot be projected to a NotationArtifact with status recognized, and cannot be converted to ResolvedNotationStructure or EquationPayload.
2. NotationJointGraph stores blocker IDs and the full blocker records in its deterministic identity; candidate enumeration and fixed-point iteration retain them.
3. A later iteration may replace the blocker only when it adds a verified owner-scope/marker hypothesis for the same source observation and exact related text endpoints. The prior blocker remains in the iteration history/report; it is not erased from evidence.
4. If the drawing remains unavailable/ambiguous after the fixed-point budget, the final result is partial/unresolved with exact source IDs and the original text retained.
5. An unrelated text-only hypothesis has no blocker unless it shares an exact layout/page-geometry relation endpoint with that drawing observation.

#### 6.2.1.5 Exhaustive drawing-to-text scope candidate enumeration

The existing PageGeometryCandidate alignment_edge_proximity path is a nearest-projection/nearest-diagonal search. It is intentionally bounded but is not exhaustive: a drawing stroke can be relevant to a non-nearest operand. PageLayoutSpatialRelationship covers only component bounds intersection/containment/touch. Neither existing relation set is sufficient as the sole local-blocker/owner-scope source. Add one neutral relationship kind, drawing_text_scope_candidate, to the existing PageGeometryCandidate model and emit it inside build_notation_relationship_graph; this is not a new stage or semantic marker classifier.

**Exact pair universe:** for each page and exact coordinate_space, enumerate every pair (drawing_component, text_character) with finite nonempty bounds. Use sorted observation IDs for deterministic iteration. Do not include text_trace_character, image_occurrence, text_span or text_block as direct endpoints; trace remains independently correlated evidence, while span/block owner sets are derived from member text characters. Every pair examination increments the existing max_geometry_comparisons counter before measurement. No nearest-neighbor pruning, owner filtering, source-order equality, paint-order equality or arbitrary distance cutoff is allowed.

**Candidate predicate:** project page bounds onto page x/y intervals in page points. Select the text-local frame in this strict order: (1) available, valid GlyphGeometryEvidence with finite nondegenerate quad and condition/error bound < 1, using the exact affine inverse in §6.7.4; (2) otherwise a valid ScriptPositionEvidence.writing_direction, using its orthonormal line-direction frame in page points; (3) otherwise no local frame. Never infer a local frame from bounds alone. For drawing geometry, use provider_component_points when present: line endpoints for `l`, four ordered vertices for `qu`, and four cubic control points for `c` (the latter remain a conservative control-point envelope, not a tight curve). For `re`, use four corners derived from exact rectangle bounds. If provider points are unavailable but bounds are finite, use four bounds corners and label drawing_geometry_basis=conservative_bounds_only. If the text-local frame is GlyphGeometryEvidence, transform every selected drawing point and the text quad corners into glyph-local coordinates; if it is ScriptPositionEvidence, project the drawing points and text bounds into its along/normal frame. Emit one drawing_text_scope_candidate if at least one of these exact predicates holds:
- page x intervals overlap or touch (page_x_interval_overlap >= 0); or
- page y intervals overlap or touch (page_y_interval_overlap >= 0); or
- glyph-local u intervals overlap or touch (glyph_local_u_interval_overlap >= 0); or
- glyph-local v intervals overlap or touch (glyph_local_v_interval_overlap >= 0); or
- line-frame along intervals overlap or touch (line_frame_along_interval_overlap_pt >= 0); or
- line-frame normal intervals overlap or touch (line_frame_normal_interval_overlap_pt >= 0); or
- an exact PageLayoutSpatialRelationship already links the drawing component to the text character through their containing regions.
A missing/invalid GlyphGeometryEvidence falls back to ScriptPositionEvidence only when its writing_direction is finite and normalized; otherwise all local measurements are unavailable. Missing local measurements are not zero and do not reject a pair that satisfies a page-axis/layout predicate. A drawing component with bounds unavailable is added to unlocated_native_geometry_observation_ids and is handled by the page-completeness rule in §6.2.1.3; it is not silently treated as geometrically unrelated. No minimum overlap, maximum gap, aspect ratio or font-size cutoff is used. A pair with every available page/glyph-local/line-frame interval overlap < 0 and no exact layout relationship is not emitted. This is a broad scope candidate, not proof of mathematical attachment.

**Record:** extend PageGeometryCandidate.relationship_kind with drawing_text_scope_candidate. Direction is fixed: source_observation_id is drawing_component, target_observation_id is text_character. Retain source/target owner-attribution status/path, source/target PageLayoutRegionReference tuples, coordinate_space, page/glyph-local/line-frame interval-overlap measurements where available, exact measurement-basis labels, supporting_measurement_evidence_ids, source observation bounds basis, and relationship rule version. Candidate ID is SHA-256 over archive/index/page, drawing observation ID, text observation ID, relationship kind and rule version. The validator requires the exact endpoint kinds, same page and coordinate space, finite measurement values, and at least one qualifying overlap/layout predicate. It must not require an owner path; the text endpoint may have a page_root owner and the drawing endpoint remains unattributed.

**Owner derivation:** the existing region-owner candidate bridge (§6.2.1.1) consumes every such candidate plus all exact PageLayoutSpatialRelationship records. It resolves the text endpoint's owner through exact owner_attribution or the containing text-block member-character owner set. A candidate owner path is still region_candidate, never exact. Multiple candidate owners remain ambiguous. When a PageLayoutSpatialRelationship endpoint is a text_span/text_block, expand its exact region membership to text_character observations for token/source matching while retaining the original span/block endpoint as evidence. An unowned drawing with a qualifying scope candidate becomes a local blocker for every proposed structure whose recursive descendant-token source-observation coverage contains the candidate's text target; this prevents a non-nearest stroke from being silently ignored at either child or parent structure level. If the same drawing candidate connects to several tokens under the same owner, use one blocker record for that drawing/evidence set and attach it to every affected hypothesis with all related text IDs; it does not create several independent drawing identities.

**Budgets and failure:** share max_geometry_comparisons=1,000,000 with all current projection/row comparisons and share max_candidate_edges=100,000 with all existing relationship/page-geometry edges. Count the pair before predicate evaluation and the candidate before allocation. Any cap exhaustion raises NotationEnumerationLimitError and returns no graph. Replace only the resource-exhaustion ValueError branches in the existing _append_candidate, _append_page_geometry_candidate, _nearest_projection_pairs, _nearest_diagonal_pairs and _row_hypotheses_for_group paths with this typed exception; preserve ValueError for malformed inputs, invalid geometry and identity/contract violations. The exception carries the exact NotationEnumerationReport (stage, limit name/value, attempted/emitted counts, last stable key and scope digest). The vertical-slice adapter catches only this exception. The owner-scope candidate relation cannot be silently truncated or represented as complete. The current nearest candidates remain available for their existing purposes; this exhaustive pair set is specifically for drawing/text scope and local blockers.

**Concrete helper/model delta:**

- Extend the PageGeometryCandidate relationship_kind Literal and the _page_geometry_candidate_id relationship-kind annotation with drawing_text_scope_candidate. Add a dedicated private _append_drawing_text_scope_candidate(...) in notation_relationships.py rather than weakening the existing alignment_edge_proximity validator.
- Helper arguments: page_geometry_candidates (the list to append to), page_map, layout_region_references, layout_relationships_by_observation_pair, attribution_by_id, glyph_geometry_by_observation_id, script_position_by_observation_id, drawing_component, text_character, measurements, measurement_labels, supporting_measurement_evidence_ids, max_candidate_edges and existing_candidate_count. Pass existing_candidate_count=len(candidates), where candidates is the existing NotationRelationshipCandidate list; the helper enforces len(page_geometry_candidates)+existing_candidate_count < max_candidate_edges before append, matching the existing _append_page_geometry_candidate accounting and covering all graph edge/candidate records with one 100,000 cap. It requires source kind drawing_component, target kind text_character, exact page/coordinate equality and the qualifying predicate described above. It constructs the existing PageGeometryCandidate model with source=drawing, target=text, exact owner statuses/paths and page-region references.
- Measurement keys are page_x_interval_overlap_pt, page_y_interval_overlap_pt, glyph_local_u_interval_overlap, glyph_local_v_interval_overlap, line_frame_along_interval_overlap_pt and line_frame_normal_interval_overlap_pt. Include only finite available floats; omit unavailable keys. Add measurement_labels.text_local_frame_basis (`glyph_quad_affine`, `line_direction_frame`, `page_axes_only`, `unavailable`), drawing_geometry_basis (`provider_points`, `rectangle_bounds`, `conservative_bounds_only`, `unavailable`), local_unit_basis (`glyph_local_dimensionless`, `page_points`, `unavailable`) and qualifying_predicates (sorted '+'-joined subset of page_x_overlap, page_y_overlap, glyph_local_u_overlap, glyph_local_v_overlap, line_frame_along_overlap, line_frame_normal_overlap, layout_relationship). Add supporting_layout_relationship_ids and supporting_measurement_evidence_ids tuples to PageGeometryCandidate. The first is the sorted IDs from layout_relationships_by_observation_pair for this exact unordered drawing/text endpoint pair. The second contains every GlyphGeometryEvidence.evidence_id considered (including invalid/unavailable evidence that triggered fallback) and the target ScriptPositionEvidence.observation_id when its line frame is used; it is empty only for page-axes-only measurements. Glyph-local overlap values are broad-phase candidate predicates only; never pass dimensionless glyph-local values directly to MathFamilyPolicy threshold calibration. Threshold features use point-valued measurements or an explicitly recorded conversion through the glyph basis-vector lengths, with basis/unit labels preserved. Never pool glyph-local dimensionless values with page-point measurements.
- PageGeometryCandidate.validate_geometry_candidate adds a dedicated branch: require drawing_text_scope_candidate endpoints/coordinate space, at least one available page/glyph-local/line-frame overlap >= 0 or a nonempty supporting_layout_relationship_ids tuple, sorted unique supporting evidence IDs, and exact source/target owner attribution fields. The graph validator resolves every supporting ID against retained page_layout_relationships and verifies the unordered endpoints equal the candidate's drawing/text pair. Do not require nearest_edge_pair, nearest projection descriptor or a positive gap for this kind. Existing alignment_edge_proximity/page_above_below validators remain unchanged.
- _page_geometry_candidate_id remains the identity helper; source is always drawing and target is always text, so the same pair has one stable direction and one candidate ID. Deduplicate by candidate_id before graph publication; if the same pair qualifies through several axes, store all qualifying predicates in one candidate, not duplicate edges.
- In build_notation_relationship_graph, build layout_relationships_by_observation_pair from every PageLayoutSpatialRelationship, normalizing its unordered component endpoint pair, then iterate sorted drawing_component IDs and sorted text_character IDs grouped by coordinate_space. Increment geometry_comparisons before evaluating every pair. If geometry_comparisons would exceed max_geometry_comparisons, raise NotationEnumerationLimitError with the exact last pair and attempted count. If appending would exceed max_candidate_edges, raise the same typed error. Never return the prefix of emitted candidates.

**Tests:** a drawing stroke that is nearest to a different token but overlaps the local axis of a non-nearest expression operand must still produce a scope candidate; a long horizontal rule overlapping multiple text characters produces all compatible candidates; rotated/sheared glyphs use GlyphGeometryEvidence when valid; ill-conditioned/unavailable glyph quads fall back to ScriptPositionEvidence and then page axes; each fallback is labeled and no measurement units are mixed; all axes disjoint produces no candidate; same pair discovered through layout and interval predicates produces one stable candidate with all qualifying reasons; shuffled observation order preserves IDs; exact comparison/edge budget boundary and exhaustion produce deterministic report/no graph. Assert no marker role, no accepted owner path and no semantic structure is created by this relation alone.

#### 6.2.2 Application execution boundary and migration gate

Verified branch source: scripts/prove_pipeline_fresh_run.py:38,60 imports and awaits pipeline.document.runner.run_pipeline(process_id, resolved, factory). src/learning_platform/pipeline/document/runner.py:707–727 wraps _run_pipeline_impl in finally cleanup of a verified private source copy. At 433–530 the implementation validates process/document/run identity, resource ownership and receipt digest, and uses the verified execution path. At 600–705 it withholds Resource attachment for incomplete units, otherwise dispatches to structure.attach_resource or attach_book with all_layouts; it records attachment status and commits. This is a PageLayout-based application path, not the v1 CanonicalDocument B path. Separately pipeline/factory.py:17–69 wires UrlAwareParser and PipelineOrchestrator with normalizer/enricher/unit/concept/graph/sequence stages; it does not wire the v1 notation specialist. Neither inspected entry point directly invokes the v1 mapper or reconstruction. This is a positive finding about these entry points, not a repository-wide absence proof.

G15 implementation boundary: first qualify native notation against the existing v1 archive/P2/A/B contracts in 6.2.1. Do not insert a CanonicalDocument into all_layouts or change attach_resource/attach_book payloads; they are different contracts. Do not bypass verified execution-copy source integrity, resource ownership or incomplete-unit attachment checks. Application adoption requires an explicit canonical B consumer/persistence contract and a caller trace; no claim that adding a specialist registration enables application execution. The existing application pipeline remains unchanged until that contract is established. This is a migration gate, not a proposal for a second application pipeline.

Acceptance: the existing fresh-run proof continues to use its current contract; a v1 integration test starts from a real native PDF archive and independently creates A/B, reconciles P2, reconstructs and composes B, verifies A unchanged and checks every emitted source reference against P2. An application adoption test must additionally prove that the actual application caller invokes the qualified v1 path and persists the intended result under the correct process/document/run identity. Do not substitute the v1 test for the application test.

#### 6.2.3 Normative notation-to-CanonicalDocument B composition contract

This section closes the earlier “exact element insertion/replacement API remains gated” gap using the actual V1 models and the existing text/list/footnote handoffs. It is a narrow extension of the existing specialist path, not a second document model or a new pipeline.

##### 6.2.3.1 Existing canonical payload and owner rules

The following contracts are already present and must be reused:

- models/v1/document.py defines ElementType.EQUATION and EquationPayload(type="equation", latex, mathml, plain_text, display, label, notation_artifact). Do not add a second equation payload or store the notation artifact only in metadata.
- DocumentElement already carries id, type, parent_id, child_ids, payload, page_number, sequence, bounds, source_addresses and metadata. Equation elements must use those fields; the notation artifact remains the typed payload's notation_artifact. Add a typed source_ranges tuple to TextSegmentPayload and a typed marker_source_ranges tuple to ListItemPayload, both using the existing NotationSourceRange model. Do not make source ranges authoritative in metadata.
- _ALLOWED_CHILDREN already permits inline Equation children under Paragraph, Heading, Caption, Link, ListItem and TableCell. The document validator rejects an inline equation as a root, rejects display equations under Paragraph/Heading/Caption/Link, and permits display equations as roots or block children where the parent permits block elements. Respect these checks; do not weaken the validator.
- NotationArtifact already stores archive_id, source_index_sha256, page_number, owner_path, source_token_ids, source_references, interpretations, geometry_parse_roots, joint_graph and projection. NotationSourceRange is a half-open rawdict_span_character_index range within one SourceAddress. Use these ranges as the authoritative character offsets for composition. Do not infer offsets from LaTeX, normalized text, visual bounds or string search.
- CanonicalDocument.page_element_inventory is unique by source_id. TextFlow/Table/List have already marked their original span source IDs consumed. Notation must not call mark_source_consumed a second time; it refines the canonical projection of an already-consumed source span.
- FootnoteAssociation is a document-level relation to one exact TextSegment element ID and one half-open range in that segment's current payload text. Its marker_start/marker_end are Python Unicode-codepoint offsets into TextSegmentPayload.text (the model checks end-start == len(marker_text)); they are not RAWDICT character indices. A notation rewrite must preserve or explicitly remap that target; silently deleting it makes the CanonicalDocument invalid.
- Current implementation detail: ListReconstruction stores LIST_ITEM.metadata.marker_source_ranges and partial TextSegment.metadata.source_text_range, both calculated from Python string/regex offsets over CapturedTextSpan.text. TextFlow and TableComposer create full-span TextSegments without a source range. Migrate these to typed ListItemPayload.marker_source_ranges and TextSegmentPayload.source_ranges. Convert Python codepoint boundaries to RAWDICT character-index boundaries through the exact per-character mapping; do not copy the current metadata integers into NotationSourceRange. List marker ranges are excluded from list-item content ownership and must not be turned into equation content.

##### 6.2.3.2 Required V1 call order and single working B

Implement one thin run_notation_vertical_slice adapter in the existing specialists/notation_reconstruction.py module. It consumes the existing P4 handoffs; it does not schedule or replace them.

Input contract (frozen dataclass; exact field types are normative):
- `archive: CaptureArchive`
- `source_index: SourceObservationIndex`
- `baseline: SealedCanonicalDocument`
- `mapping_report: BaselineMappingReport`
- `capture: CaptureObservationDocument`
- `page_number: int` (one-based physical page; required, never inferred from a result)
- `table_result: TableVerticalSliceResult | None`
- `text_flow_result: TextFlowExecutionResult`
- `list_result: ListReconstructionExecutionResult | None`
- `footnote_result: FootnoteReconstructionExecutionResult`
- `policy_manifest: NotationPolicyManifest` (immutable parsed manifest whose canonical SHA-256 is recomputed and checked at entry)
- `specialist_runner: SpecialistRunner` (the existing runner configured with the existing registry containing `register_notation_claim_stage`; no new runner or registry is created)
- `max_page_candidate_tokens: int = 50_000` and `max_owner_candidate_tokens: int = 2_000` (positive, explicit resource limits; these names are distinct because the existing candidate builder uses separate page and per-owner limits).
The adapter result is a frozen `NotationVerticalSliceResult` with: `status: Literal["completed","partial","failed"]`; `page_number`; `working_document: CanonicalDocument | None` (present only for completed/partial success); `candidate_set: NotationCandidateSet | None`; `claim_stage_result: NotationClaimStageResult | None`; `relationship_graph: NotationRelationshipGraph | None`; `policy_context: NotationPolicyContext | None`; `resolution_result: NotationResolutionResult | None`; `reconstruction_result: JointNotationReconstructionResult | None` (including internal reconstruction details); `composition_plan_digest: str | None`; `source_dispositions: tuple[SourceDisposition,...]`; `transformations: tuple[TransformationRecord,...]`; and stable `failure_code/reason_codes`. A validation or internal exception returns `status="failed"`, `working_document=None`, and the caller's original B remains unchanged; evidence/resource abstention returns `status="partial"` with the unchanged or safely composed B and explicit unresolved dispositions. Do not return a partially mutated B.

The final working B is footnote_result.working_document. Do not accept a second independent working_document argument; that would allow the caller to pass a graph different from the checked handoff. The table result is optional because a page may have no selected table. The list result is required exactly when TextFlowPageResult.deferred_list_item_source_ids is non-empty. Footnote result is required even when its result status is not_applicable: it is the final owner/association handoff and returns the validated B.

Validate before constructing the spatial map:
1. baseline.verify() is true; baseline.load_mapping_report() equals mapping_report; mapping_report.archive_id and source_sha256 equal archive manifest identity.
2. ArchiveToMapperAdapter().to_mapper_input(archive) equals capture; source_index.archive_id equals archive.archive_id; reconcile_source_observation_index(archive, source_index) succeeds.
3. `text_flow_result.page_result.specialist_id/version` is `text_flow/1.1` and `page_result.page_number == page_number`. If table_result is supplied, its B must be an ancestor of TextFlow B: every table result node and table root/child reference must still exist unchanged in text_flow_result.working_document; its reserved_text_source_ids must be represented by the Stage-1 unresolved dispositions and must not be represented by a TextFlow paragraph/segment.
4. If TextFlow deferred list IDs are non-empty, `list_result` must be present; if empty, it may be absent or present only with an empty Stage-2 disposition set. When present, `list_result.page_result.specialist_id/version` is `list_reconstruction/1.0`, its page matches, its source dispositions account for exactly the deferred IDs, and every Stage-1 node remains unchanged in `list_result.working_document`.
5. `footnote_result.page_result.specialist_id/version` is `footnote_reconstruction/1.0` and `page_result.page_number == page_number`. Its B must contain all nodes from the preceding text/list B unchanged. Every FootnoteAssociation must resolve to an existing TextSegment and its exact marker range must still equal marker_text.
6. `footnote_result.working_document.document_id == capture.document_id`; `metadata.extraction.archive_id == archive.archive_id`; the requested page and page inventory each occur exactly once. No source inventory ID is duplicated.
7. Capture the sealed A canonical_json and mapping-report hashes before work; recheck both immediately before returning.

The adapter's internal call order is fixed:
1. `spatial_map = build_page_spatial_map(archive, source_index, page_number, max_glyph_quad_derivations=max_page_candidate_tokens)`. The glyph-quad derivation budget is the page token budget (50,000), not the per-owner candidate cap.
2. If `table_result` exists, `table_refs = build_table_page_layout_references(table_result.page_result, final_B)`; otherwise `table_refs = ()`. Reuse the existing table-to-layout adapter and preserve selected table/table-cell canonical owners.
3. `layout_map = build_page_layout_map(spatial_map, canonical_region_references=table_refs)`.
4. `relationship_graph = build_notation_relationship_graph(spatial_map, final_B, layout_map=layout_map, with the existing 100,000-edge / 1,000,000-comparison graph budgets)`. This is the existing policy-independent graph builder; do not pass a policy context that cannot exist until the graph has supplied owner attribution.
5. `policy_context = build_notation_policy_context(spatial_map, relationship_graph, policy_manifest)`. Verify its archive/index/page/spatial-map/graph/manifest digests and retain this exact immutable object for the remaining calls.
6. `candidate_set = build_notation_candidate_set(spatial_map, relationship_graph, max_tokens=max_page_candidate_tokens, max_candidate_tokens=max_owner_candidate_tokens)`.
7. `claim_stage = specialist_runner.run("notation_claims", NotationClaimStageInput(archive=archive, source_index=source_index, candidate_set=candidate_set))`. Verify archive/index/candidate-set/page IDs, ClaimEvidenceIndex binding and the candidate→claim→terminal bijection. This is the single P3 invocation required by §6.2.4; do not call `run_notation_claim_stage` separately.
8. `resolution = resolve_notation_candidates(spatial_map, relationship_graph, candidate_set, policy_context=policy_context, claim_stage_result=claim_stage)`. The resolver must retain the same policy-context and P3 result digests in its identity.
9. `joint = reconstruct_notation_jointly(spatial_map, relationship_graph, candidate_set, resolution, policy_context=policy_context, claim_stage_result=claim_stage, max_geometry_seeded_parse_requests=128, max_geometry_seeded_parse_tokens=64)`. Enforce the existing 4,096-node / 16,384-edge joint-graph caps and the new edge-attempt/structural-tuple budgets specified in §5.6; exhaustion is incomplete, never unique acceptance.
10. Build and validate the complete composition plan from paired `joint.reconstruction_details` and `joint.artifacts` (internal detail proves interpretation eligibility; the external artifact supplies the canonical payload/provenance). Do not mutate `final_B` while planning.
11. Deep-copy `final_B` through `CanonicalDocumentBuilder.for_transaction(final_B)`, apply the complete plan through the existing builder, validate the whole copied graph, verify A and the mapping-report hashes again, and return the validated B plus all P3/P4 evidence outputs.

If any identity, handoff, policy-manifest, enumeration-integrity, source-range, ownership or composition invariant fails, return the typed `failed` result and leave the original `final_B` unchanged. Expected evidence/resource abstention returns `partial` with explicit reports and unchanged source content where no safe composition exists. Do not catch programming errors and relabel them as unsupported/unavailable; do not return a partially mutated graph. The adapter must not invoke pipeline/document/runner.py or modify its all_layouts/Resource contract; that application path is separate and still not wired to V1.

##### 6.2.3.3 Accepted artifact selection and exact source-range partition

An artifact is eligible to create a canonical Equation only when all conditions hold:
- Its paired internal `NotationReconstructionDetail` exists, its `artifact_id` equals the external artifact ID, and its archive/index/page/owner/source-range/policy identities match exactly.
- For `status="recognized"`, the detail contains exactly one selected interpretation with internal status `recognized`, all required constraints are satisfied, and `composition_scope="complete_expression"`.
- For `status="ambiguous"`, the detail contains at least two compatible source-complete notation interpretations over the exact same source interval and canonical owner; every interpretation satisfies source coverage/owner/page constraints, and the ambiguity is not notation-versus-prose. The external artifact must have `composition_scope="complete_expression"`, no selected alternative and no disputed normalized projection. The adapter may compose this as one Equation carrying exact source text only.
- All other statuses/scopes are non-composing. Never look for `NotationInterpretation` inside the external schema-2.0 artifact.
- candidate-set and joint reconstruction identities match archive, P2 index, page and relationship graph;
- the interpretation has satisfied source_coverage, owner_scope and page_scope constraints, and no unresolved structural prerequisite;
- no relevant enumeration report is incomplete, no joint resource limit is exceeded, and the artifact is not listed in unprocessed geometry candidates;
- every `source_ranges` entry is within its exact P2 RAWDICT span; each has exactly one matching span-level `source_references` entry; all geometry-marker/supporting references resolve to their exact P2 locators;
- all source ranges map to existing TextSegment children under the exact same canonical owner, or to one exact owner group that can be replaced atomically;
- no source range overlaps a reserved list marker range or an established FootnoteAssociation marker range;
- the artifact does not conflict with another selected artifact's consuming source ranges.

All other artifacts remain in the returned notation evidence and P3 claim set, but do not replace canonical source text. In particular, `pattern_only`, `partially_recognized`, `insufficient_evidence`, `unsupported`, `unavailable`, `excluded_by_scope`, `failed`, `resource_limit_exceeded`, and ambiguous artifacts whose `composition_scope` is not `complete_expression` are non-composing.

For each eligible artifact:
1. Read `artifact.source_ranges` directly. It already contains one canonical contiguous interval per source address; do not reconstruct ranges by deduplicating per-character references. Verify that each range has exactly one matching `reference_kind="text_span"` source reference and that no extra text-span reference exists without a range.
2. For each source_address_id, resolve the exact RAWDICT span through its P2 EvidenceLocation and read rawdict_span["chars"]. Validate offset_unit == rawdict_span_character_index, indexing == half_open, and 0 <= start < end <= len(rawdict_span["chars"]). Do not compare a RAWDICT character index to len(CapturedTextSpan.text): one RAWDICT char c value may contain more than one Unicode codepoint. Validate that the source address belongs to artifact.page_number and the archive/index.
3. Sort intervals by the original P1 SourceAddress.native_position and then start/end. Within each source span, intervals must form the exact contiguous source interval assigned to this artifact. A gap is allowed only when the gap is itself represented by source-addressed whitespace token ranges in the same artifact; never absorb an unreferenced punctuation/prose range between the first and last token.
4. Locate the current TextSegment whose TextSegmentPayload.source_ranges contains the interval for the same source_address_id. Reconstruct the expected payload by concatenating rawdict_span["chars"][start:end][i]["c"] in order; require exact equality with TextSegmentPayload.text. A full-span segment has range [0,len(rawdict_span["chars"])] even when no notation is present. Migrate TextFlow and TableComposer to write this typed full-span range and ListReconstruction to write typed content-only ranges before enabling notation composition; there is no metadata fallback in the final contract.
5. Every segment to be replaced must be a direct child of the artifact's exact final owner element. Selected child IDs must form a contiguous run in parent.child_ids and their source order must match the artifact ranges. If a non-text child, a different owner, an unrepresented source gap or an owner boundary interrupts the run, do not compose that artifact.
6. Build a single ordered replacement stream for all selected artifacts in that owner. Split original source segments at exact accepted interval boundaries. Emit unchanged residual text slices and one Equation element per non-overlapping artifact. Multiple equations in one paragraph are supported only when their source intervals do not overlap and their replacements can be ordered unambiguously. A nested fraction/radical/script is part of one artifact's NotationExpressionNode tree; it is not a second overlapping Equation element.
7. Verify the replacement stream is an exact partition using RAWDICT character indices: for every original TextSegment range, the ordered residual `TextSegmentPayload.source_ranges` and `EquationPayload.notation_artifact.source_ranges` partition every character index exactly once, with no gaps or overlaps. Reconstruct each output text by concatenating its rawdict char c values and compare to its payload. Whitespace before/after the equation remains in residual text. Whitespace between the first and last equation token must be explicitly represented by source references in that artifact; otherwise the artifact is non-contiguous and cannot be composed as one Equation. Never leave a residual whitespace slice interleaved inside a single Equation element. Punctuation/prose between expression tokens is never absorbed.

The equation element contract:
- type=ElementType.EQUATION; payload=equation_payload_from_notation_artifact(artifact, display=<derived by the display rule below>).
`source_addresses` is the unique ordered set of all original P1 `SourceAddress` records referenced by the artifact's text ranges and geometry/supporting P2 references; order by each address's exact `native_position`. Do not create synthetic source addresses.
- page_number is artifact.page_number; bounds is the union of all compatible source-token and marker-observation bounds. If there are no usable bounds, set bounds=None; never invent a zero rectangle.
- metadata includes p4_specialist="notation_reconstruction", notation_artifact_id, notation_composition_rule_version and policy_digest. The authoritative ranges remain in EquationPayload.notation_artifact.source_references; do not duplicate them as untyped metadata. Preserve source lineage and the artifact itself in EquationPayload.notation_artifact.
- For an inline equation, parent_id is the existing paragraph/list_item/table_cell owner ID and display=False. sequence is the exact position in the parent's child_ids after the replacement stream is applied.
- For a display equation, display=True only when the artifact consumes every non-whitespace source range in one entire owner content unit, leaves no residual text, and there is exactly one accepted artifact for that unit. A paragraph root that is wholly replaced becomes a display Equation root; a whole list-item or table-cell content unit may contain a display Equation child because those parent types permit block children. Never mark a partial formula display merely because its font is larger, centered or visually separated. If complete-unit coverage cannot be proven, compose inline (where permitted) or retain source text unresolved.

##### 6.2.3.4 Minimal CanonicalDocumentBuilder extension and atomic application

Before enabling range-aware notation composition, make these exact typed model changes in the existing models/v1/document.py and inventory/source_observation_index.py; do not store authoritative ranges in DocumentElement.metadata:

- Extend TextSegmentPayload with source_ranges: tuple[NotationSourceRange, ...] = (). For a PDF-backed text segment, require exactly one range for its one SourceAddress in this increment; the range uses the existing NotationSourceRange.offset_unit="rawdict_span_character_index" and half-open indexing. A full-span TextFlow/TableComposer segment is [0, len(rawdict_chars)]. A list-content segment is its marker-excluded interval. Non-PDF segments with no source addresses may have no source_ranges.
- Extend ListItemPayload with marker_source_ranges: tuple[NotationSourceRange, ...] = (). These ranges identify the marker source characters excluded from child TextSegment content. The existing LIST_ITEM.metadata.marker_source_ranges key is removed; there must be one typed authority.
- Extend the existing `SourceObservationResolver.resolve_entries(archive, index)` with optional `identity_keys: Sequence[tuple[str,...]] | None`. It calls `verify_index` exactly once, validates that requested keys are unique and all belong to `index.entries`, then resolves only those entries through the existing `_resolve_entry_verified`; `None` preserves the current complete-index behavior. Do not create a second resolver class or call `resolve_entry` repeatedly (that would re-verify the full archive/index for every address).
- Add `SourceObservationResolver.resolve_rawdict_characters(archive, index, source_address_id, *, resolved_entries=None) -> tuple[str,...]` in the same existing module. It looks up identity key `("source", source_address_id)`, finds the unique `EvidenceLocation(section="page_observations", role="supporting")` that resolves the exact RAWDICT span, and returns its ordered `chars[i]["c"]` tuple. It verifies the span against the typed mapper-input record's captured text and never reopens the PDF. If `resolved_entries` is supplied, it uses that already verified subset. A missing/duplicate RAWDICT locator, mismatched SourceAddress or text mismatch is an integrity error, not a guessed fallback.
- Add rawdict_char_counts_by_source_id to TableCompositionInput. TableVerticalSlice computes this map from its existing archive/source_index using resolve_rawdict_characters; TableComposer uses it to write the full-span TextSegmentPayload.source_ranges. Do not make TableComposer reopen or independently resolve the archive.
- TextFlowSpecialist writes one full-span TextSegmentPayload.source_ranges entry per emitted text segment. ListReconstructionSpecialist converts its current Python-string marker/content boundaries to RAWDICT character boundaries using the resolver result: construct prefix sums p[0]=0, p[i+1]=p[i]+len(char_text[i]); a codepoint boundary k maps only if k equals one p[i], in which case the RAWDICT boundary is i. If a boundary falls inside a multi-codepoint char_text, reject that list projection as unavailable; never split a RAWDICT char. Store the marker interval in ListItemPayload.marker_source_ranges and content interval in TextSegmentPayload.source_ranges. TableComposer writes [0,char_count] for each full-span table-cell text segment.
- FootnoteAssociation.marker_start/marker_end remain Unicode-codepoint offsets into the current TextSegmentPayload.text by existing model contract. They are not changed to RAWDICT indices. All remapping between footnote offsets and source ranges must use the same prefix-sum mapping above.

The current CanonicalDocumentBuilder has add_root, add_child, add_footnote_association, mark_source_consumed and validate; it has no remove/replace operation. Add only these two narrowly scoped methods in the existing specialists/builder.py:

- replace_children_with_sequence(parent_id, old_child_ids, replacement_elements): old_child_ids must be a non-empty contiguous slice of parent.child_ids; every old child must exist, have parent_id equal to parent_id, and be a TEXT_SEGMENT selected by the validated plan. Every replacement must have parent_id equal to parent_id and a unique ID not already in the document. Replace the child-ID slice in place with replacement IDs; remove the old TextSegment nodes from document.nodes and _nodes; add the replacement nodes to document.nodes and _nodes; renumber every direct child's sequence to its zero-based index in the resulting child_ids. Reject any old child referenced by an unremapped FootnoteAssociation, OrderSequence or other canonical relation.
- replace_root_with_element(old_root_id, replacement_root): old_root_id must identify a parentless Paragraph root whose entire child subtree is included in the plan; replacement_root must be a parentless display Equation with a fresh deterministic ID. Replace old_root_id in roots and reading_order.root_ids at the same index; replace it in reading_order.node_ids and every OrderSequence.node_ids; remove the old paragraph and all its now-unreferenced descendants from nodes/_nodes; add replacement_root; preserve page/source ordering. Reject promotion if any child is still referenced by a footnote relation or another canonical relation.

Do not add a generic transaction manager or a second document builder. Add CanonicalDocumentBuilder.for_transaction(document), which constructs the existing builder over CanonicalDocument.model_validate(document.model_dump(mode="python")); the caller retains the original unchanged until the validated copy is returned. Use this same factory in TextFlowSpecialist.run, ListReconstructionSpecialist.run, FootnoteReconstructionSpecialist.run, TableComposer.compose and run_notation_vertical_slice. Each specialist validates its private B and publishes it only on success. This is a small atomicity extension to the existing builder, not a new flow. The notation adapter builds all plans first; then applies them in stable owner/source order; calls builder.validate() once after all planned changes. If any mutation or validation fails, discard the private copy and return no replacement B. Recheck baseline.verify() and baseline canonical/report digests before publication.

Do not call mark_source_consumed for notation replacements. The upstream TextFlow/Table/List stage already consumed each original source span exactly once. The notation transformation records the refined projection:
- input_source_ids: every original span ID touched by the artifact;
- output_element_ids: the new Equation ID plus every residual TextSegment ID;
- operation: "compose_source_ranges_into_equation";
- rule_version: exact notation composition version;
- evidence: artifact ID, source ranges, P2 identity, owner element ID and policy digest.
For each affected original source span, the notation page result emits one source-disposition override that replaces the earlier canonical target list with the exact new Equation/residual TextSegment IDs. It does not emit a second terminal inventory disposition. The union of replacement output source ranges must equal the original source span range exactly.

##### 6.2.3.5 Footnote/list marker preservation during segment replacement

Before planning replacements, collect:
- every FootnoteAssociation marker interval keyed by (marker_source_id, marker_start, marker_end), where start/end are codepoint offsets in the current TextSegment payload;
- every ListItemPayload.marker_source_ranges interval keyed by source_address_id, where start/end are RAWDICT character indices.

A notation artifact whose consuming source range intersects any of those protected intervals is not composable; retain the artifact as unresolved and preserve the existing text. Do not decide whether the marker is math or footnote/list syntax by deleting either interpretation.

When a notation interval does not overlap a protected marker but splits the same TextSegment:
1. The residual text slices must include the complete protected marker interval in exactly one slice.
2. Preserve the existing marker source ID and exact marker text.
3. Remap FootnoteAssociation.marker_element_id to the new residual TextSegment ID. Convert the old codepoint marker boundaries to RAWDICT character-index boundaries using the old TextSegmentPayload.source_ranges mapping (prefix sums of len(char["c"])); boundaries inside one RAWDICT char are invalid. Then convert those RAWDICT boundaries to codepoint offsets in the new residual payload using the new segment's own prefix sums. Set marker_start/marker_end to those new codepoint offsets and verify payload.text[marker_start:marker_end] equals FootnoteAssociation.marker_text. Never subtract a RAWDICT character index directly from a codepoint offset.
4. Keep association_id, marker_source_id, note_body_element_id, note_body_source_ids, page_number, evidence_source_ids and rule_version unchanged; the relation's source identity has not changed, only its canonical projection target and local slice offsets.
5. For ListItemPayload.marker_source_ranges, retain the exact typed RAWDICT character-index ranges unchanged. A list marker is not a child TextSegment and is never moved into an equation.

If a protected marker interval is split across residual slices, absent from the resulting text, or no longer resolves to one TextSegment, reject the entire affected notation composition plan before mutating B.

##### 6.2.3.6 Determinism, idempotency and required tests

- Equation IDs are UUID5 values in a fixed notation-composition namespace over (archive_id, page_number, owner_element_id, artifact_id, composition_rule_version). Residual TextSegment IDs are UUID5 values over (source_address_id, source_range_start, source_range_end, composition_rule_version). Never use random UUIDs.
- Re-running the same adapter on an already-composed B must detect an existing Equation whose payload.notation_artifact.artifact_id and source ranges exactly match the selected artifact and return an idempotent no-op for that artifact. If a different artifact overlaps an existing equation's source ranges, return a conflict and do not create duplicate nodes.
- Source text, source ranges, P2 locators, page inventory, A, mapping report, table/list/footnote owners and all unaffected canonical nodes must remain unchanged.
- The final CanonicalDocument must pass its existing complete graph validator, including root reachability, parent/child identity, allowed-child types, equation display rules, footnote associations and reading-order root identity.
- Required tests: inline equation between prose text slices; equation crossing two adjacent provider spans; two disjoint equations in one paragraph; overlapping artifacts rejected atomically; equation in a table cell; equation in a list item while preserving its marker; established footnote marker outside an equation remapped to the correct residual segment and adjusted offsets; footnote marker inside an equation blocks composition; display equation replacing an entire paragraph root; display equation rejected when residual prose remains; exact source-range partition with Unicode/multi-codepoint tokens; malformed/out-of-range source references; cross-owner candidate rejected; geometry-only marker source addresses retained; ambiguous/resource-limited artifacts leave original text unchanged; injected failure on the second replacement leaves caller B byte-equivalent; repeated invocation is idempotent; A and mapping report hashes remain unchanged; B reload preserves EquationPayload.notation_artifact and all source references.
- Multi-codepoint RAWDICT test: one rawdict char record with c="fi" contributes one RAWDICT character index and two payload codepoints. Source range [0,1] must reconstruct "fi"; [0,1] is valid and a split at payload codepoint offset 1 is invalid because it would split one source character. Test the reverse prefix-sum mapping and fail closed when a footnote/list marker boundary is not a rawdict-character boundary.
- Full-span source-range migration tests: TextFlow and TableComposer emit [0,char_count] for every PDF TextSegment; ListReconstruction emits content-only TextSegmentPayload.source_ranges and typed ListItemPayload.marker_source_ranges; no new output relies on metadata.source_text_range or metadata.marker_source_ranges.
- Atomic builder tests: CanonicalDocumentBuilder.for_transaction leaves the input unchanged on exceptions in TextFlow, ListReconstruction, FootnoteReconstruction, TableComposer and notation replacement; successful results preserve page inventory, owner child order, footnote associations and reading order.

This contract deliberately leaves display inference conservative: only complete-owner coverage yields display=True. It does not add a font-size/centering heuristic or claim display classification for mixed-content paragraphs.


##### 6.2.3.5 Fail-closed P2 references and parser exception handling (current-code corrections)

The current implementation has three concrete integrity defects that this design must remove; these are not optional hardening:
- `specialists/notation_reconstruction.py::_source_references` silently `continue`s when a token or additional observation ID is absent from `observations_by_id`. Replace this single function with `_internal_observation_references(...)` and `_external_source_references(...)`. The internal helper emits one `NotationObservationReference` for every token-character and selected geometry/supporting observation. If any requested ID is absent, raise `NotationEvidenceIntegrityError` (defined in the existing `specialists/notation_evidence.py`); never omit it.
- The external helper emits exactly one `reference_kind="text_span"` record for each `NotationSourceRange.source_address_id`, by finding exactly one `SpatialObservation(kind="text_span", source_address_id=...)` and copying its exact P2 locator. It then emits each required geometry-marker/supporting observation once. It does not emit per-character references and does not attach ranges to references. Zero or multiple text-span observations for one source address is an integrity failure.
- `specialists/notation_reconstruction.py::_make_artifact` currently constructs `source_text` from selected `token.text` values. Replace this with the verified `source_ranges` projection: resolve each exact RAWDICT span using the existing `SourceObservationResolver`, concatenate `chars[i]["c"]` for each half-open range, and compare with the captured typed text. Token text is only lexical evidence; it is not a source-preservation representation and can omit whitespace or other un-tokenized characters.
- `specialists/notation_candidates.py::build_notation_candidate_set` currently catches every `Exception` from `parse_notation_tokens` and converts it into an empty `GrammarResult` plus `grammar_failure_code`. Remove this catch and the exception-derived failure code. A valid no-match is a normal `GrammarResult` with no alternatives; a parser budget is a normal result with explicit limit events. Invalid context, broken invariants, programming defects and configuration errors must propagate.
- `specialists/notation_reconstruction.py::reconstruct_notation_jointly` currently catches every `Exception` around geometry-seeded parsing and converts it to an `outcome="unavailable"` request. Remove this catch. A no-match or budget exhaustion is represented by the returned `GrammarResult`; unexpected exceptions propagate to the page adapter, which returns `status="failed"` with the original B unchanged. Do not turn programming failures into evidence absence.
- The only non-fatal unavailable path is an explicitly represented missing/unsupported P2 facet or absent geometry evidence detected before parser invocation; it produces a stable typed reason code and an incomplete/partial result. Do not catch `Exception` or `BaseException` to implement that path.

**Required regression tests:** (1) delete one token observation from the spatial map and assert `NotationEvidenceIntegrityError`; (2) duplicate a text-span observation for one source address and assert external-reference projection fails; (3) monkeypatch `parse_notation_tokens` to raise `RuntimeError` in candidate building and assert it propagates; (4) monkeypatch the geometry-seeded parser to raise `RuntimeError` and assert the page adapter returns failed with original B byte-identical; (5) no-match and each parser budget return explicit normal result statuses, not exceptions; (6) source-range reconstruction preserves spaces, punctuation checks and multi-codepoint RAWDICT `c` values exactly; (7) selected P2 identity keys resolve once with one index verification and no full-PDF access.

#### 6.2.4 P3 claim-stage invocation — existing runner, exact hand-off

The P3 claim builder is implemented but the inspected source does not establish a production invocation from the notation reconstruction path:
- `notation_claims.py::NotationClaimStageInput` contains `archive`, `source_index`, `candidate_set`.
- `run_notation_claim_stage` builds one material claim per M2 candidate, a `ClaimEvidenceIndex`, and exact tokenized/unconsumed source accounting.
- `register_notation_claim_stage` registers specialist ID `notation_claims`, version `1.0`, with `execute=run_notation_claim_stage`.
- `SpecialistRunner.run` dispatches directly to the descriptor's `execute`; it does not schedule, catch errors, or create transactions.
- The current `NotationClaimStageResult` checks claim count equals candidate count, but does not expose an explicit candidate-ID→claim-ID bijection for downstream structure provenance.

**Required hand-off:** invoke the existing registered P3 specialist exactly once per `NotationCandidateSet`, after candidate construction and before initial resolution:
```python
claim_result = specialist_runner.run(
    "notation_claims",
    NotationClaimStageInput(
        archive=archive,
        source_index=source_index,
        candidate_set=candidate_set,
    ),
)
resolution = resolve_notation_candidates(
    spatial_map,
    relationship_graph,
    candidate_set,
    policy_context=policy_context,
    claim_stage_result=claim_result,
)
reconstruction = reconstruct_notation_jointly(
    ...,
    claim_stage_result=claim_result,
)
```
The code above describes the existing runner contract and required keyword-only additions; it is not a claim that a production caller currently exists. The thin run_notation_vertical_slice adapter in §6.2.3 receives this existing runner and performs this call once. The single M2 caller that assembles the candidate set and invokes reconstruction owns this invocation. Do not create a second registry, a second runner, or a new notation pipeline.

**P3 result contract change:** add frozen `CandidateClaimLink(candidate_id, claim_id, terminal_unit_id)` and `candidate_claim_links` to `NotationClaimStageResult`; bump its schema version to `2.0`. In `run_notation_claim_stage`, construct one link per candidate using the exact deterministic claim ID produced for that candidate and its terminal disposition's `terminal_unit_id`. Validate:
- candidate IDs, claim IDs and terminal unit IDs are each unique;
- link count equals candidate count, claim count and terminal-disposition count;
- link claim-ID set equals the claim-set claim-ID set;
- link terminal-unit-ID set equals the terminal-disposition terminal-unit-ID set;
- each link is sorted by candidate ID and the result remains bound to the exact archive/index/candidate-set/page digests.

Pass the immutable result into the resolver and reconstruction detail. Validate archive ID, source-index SHA-256, candidate-set ID and page number on every call. For each direct text component, attach sorted `CandidateClaimCoverage(candidate_id, claim_id, covered_token_ids)` records for every P3 candidate whose token set intersects the component's token set and whose page/owner match; `covered_token_ids` is the exact intersection. The union of covered token IDs must exactly equal the component's direct token IDs; if it does not, record `claim_coverage_incomplete` and keep the hypothesis unresolved. A line-level P3 claim may support several components with different coverage slices; this is provenance only, not semantic ownership. Retain all overlapping contributing claims; do not choose one by score. Geometry-only marker components (fraction bar, radical stroke, accent path) have no text claim and instead carry exact P2 source observation references. A hypothesis with no supporting P3 coverage is unresolved unless every uncovered component is a geometry-only marker (`source_token_id=None`) and its P2 evidence is independently indexed.

**Failure behavior:** a P3 exception, invalid claim/evidence index, missing candidate link or identity mismatch produces a failed/incomplete reconstruction result and no accepted Equation. Do not convert a P3 failure to unsupported or retained_non_notation. The P3 stage is not rerun on each fixed-point pass; the same immutable claim result is reused as provenance while new geometry-seeded parse evidence is accumulated.

**Tests:** register/run via `SpecialistRunner`; assert exactly one execution per candidate set; assert candidate/claim/terminal bijection; tamper archive/index/candidate-set/page IDs; remove a claim link; mismatch terminal unit; simulate stage exception; verify fixed-point resolver retains the same claim result ID across passes and external `NotationArtifact` exposes no claim IDs.

### 6.3 Grammar production audit — initial verified inventory

notation_grammar.py declares grammar sd05-compositional-1.18, conventions sd05-conventions-1.13 and parser bounded-earley-sppf-1.6. Existing grammar is source-agnostic; do not encode page geometry as lexical certainty. The exact 150-production source manifest (IDs, LHS/RHS, node kind/family, profile IDs and source attributes) is reconciled in §6.5.1. This audit is not a regex-only ID count; it uses balanced `GrammarProduction(...)` call boundaries and compares every declaration field recorded there. The 150 source IDs are all unique; the remaining semantic-admission, alias/prerequisite, context and component-role decisions are specified in §§6.5.2–6.5.6:

- `sd05.content.relation.v1`
- `sd05.content.expression.v1`
- `sd05.content.differential_term.v1`
- `sd05.calculus.integral_application.content.v1`
- `sd05.content.chemical_reaction.v1`
- `sd05.content.set_builder.v1`
- `sd05.content.vector.v1`
- `sd05.content.array.v1`
- `sd05.content.system.v1`
- `sd05.content.sequence.v1`
- `sd05.expression.additive.v1`
- `sd05.expression.quantity.v1`
- `sd05.expression.chemical.v1`
- `sd05.expression.set.v1`
- `sd05.expression.vector.v1`
- `sd05.expression.array.v1`
- `sd05.expression.radical_expression.v1`
- `sd05.expression.function_composition.v1`
- `sd05.relation.binary.v1`
- `sd05.relation.chain.left.v1`
- `sd05.relation.chain.right.v1`
- `sd05.expression.additive.binary.v1`
- `sd05.expression.additive.binary.right.v1`
- `sd05.expression.additive.term.v1`
- `sd05.expression.multiplicative.v1`
- `sd05.expression.multiplicative.division.right.v1`
- `sd05.expression.juxtaposition.standard.v1`
- `sd05.expression.juxtaposition.v1`
- `sd05.expression.multiplicative.power.v1`
- `sd05.expression.power.v1`
- `sd05.expression.power.unary.v1`
- `sd05.expression.power.unary_tighter.v1`
- `sd05.expression.unary.v1`
- `sd05.expression.unary.postfix.v1`
- `sd05.expression.unary.tight_prefix.v1`
- `sd05.expression.script_attachment.v1`
- `sd05.expression.script_attachment.unary.v1`
- `sd05.expression.postfix.primary.v1`
- `sd05.primary.number.v1`
- `sd05.lexical.identifier_alternative.v1`
- `sd05.primary.unit.v1`
- `sd05.function.application.v1`
- `sd05.function.application.ambiguous.v1`
- `sd05.expression.grouped.v1`
- `sd05.expression.grouped.bracket.v1`
- `sd05.expression.primary.quantity.v1`
- `sd05.expression.primary.chemistry.v1`
- `sd05.expression.primary.calculus.v1`
- `sd05.expression.primary.vector.v1`
- `sd05.expression.primary.set.v1`
- `sd05.expression.primary.array.v1`
- `sd05.expression.primary.radical.v1`
- `sd05.expression.primary.composition.v1`
- `sd05.expression.adjacent.identifier.v1`
- `sd05.expression.adjacent.number.v1`
- `sd05.expression.adjacent.unit.v1`
- `sd05.expression.adjacent.element.v1`
- `sd05.function.application.adjacent_factor.v1`
- `sd05.quantity.numeric_unit.v1`
- `sd05.quantity.numeric_unit_expression.v1`
- `sd05.quantity.measured_value_uncertainty.v1`
- `sd05.quantity.unit_atom.v1`
- `sd05.quantity.unit_product.v1`
- `sd05.quantity.unit_power.v1`
- `sd05.chemistry.element.v1`
- `sd05.chemistry.element_sequence.v1`
- `sd05.chemistry.formula.group.v1`
- `sd05.chemistry.formula_group.composition.v1`
- `sd05.chemistry.formula_group.parenthesis.v1`
- `sd05.chemistry.formula_group.bracket.v1`
- `sd05.chemistry.formula_group.multiplier.v1`
- `sd05.chemistry.formula_composition.v1`
- `sd05.chemistry.atom_count_subscript.v1`
- `sd05.chemistry.reaction_side.species.v1`
- `sd05.chemistry.reaction_side.composition.v1`
- `sd05.chemistry.reaction_arrow.v1`
- `sd05.sets_logic.binary.v1`
- `sd05.sets_logic.set_builder.v1`
- `sd05.calculus.integral_application.v1`
- `sd05.calculus.integral_operator.v1`
- `sd05.calculus.integral_bounds.v1`
- `sd05.calculus.integral_body.v1`
- `sd05.calculus.differential_attachment.v1`
- `sd05.calculus.integral_application.indefinite.v1`
- `sd05.calculus.integral_application.open.v1`
- `sd05.operator.incomplete_body.v1`
- `sd05.calculus.derivative_ratio.v1`
- `sd05.vector_calculus.operator_application.v1`
- `sd05.array.separated_entries.v1`
- `sd05.array.separated_entries.bracket.v1`
- `sd05.system.comma_separated_relations.v1`
- `sd05.function.composition.v1`
- `sd05.sequence.ellipsis.v1`
- `sd05.expression.radical.v1`
- `sd05.expression.indexed_radical.v1`
- `sd05.function.power_application.v1`
- `sd05.content.physics_style_pattern.v1`
- `sd05.physics_style.quantity_relation.v1`
- `sd05.physics_style.F_ma.v1`
- `sd05.physics_style.v_squared_relation.v1`
- `sd05.content.equation.v1`
- `sd05.content.definition.v1`
- `sd05.content.constraint.v1`
- `sd05.content.large_operator.v1`
- `sd05.content.nary.v1`
- `sd05.expression.large_operator.v1`
- `sd05.expression.nary.v1`
- `sd05.equation.equality.v1`
- `sd05.definition.assignment.v1`
- `sd05.constraint.relation.v1`
- `sd05.sets_logic.relation.v1`
- `sd05.content.set_relation.v1`
- `sd05.sets_logic.quantifier.v1`
- `sd05.content.quantifier.v1`
- `sd05.geometry.angle_prefix.v1`
- `sd05.expression.subscript_candidate.v1`
- `sd05.expression.nary.sequence.v1`
- `sd05.expression.nary.pair.v1`
- `sd05.system.comma_separated_relations.unbraced.v1`
- `sd05.operator.large.v1`
- `sd05.operator.application.v1`
- `sd05.operator.application.simple.v1`
- `sd05.quantity.unit_operation.v1`
- `sd05.chemistry.charge_candidate.v1`
- `sd05.chemistry.isotope_prefix.v1`
- `sd05.chemistry.phase_marker.v1`
- `sd05.chemistry.stoichiometric_coefficient.v1`
- `sd05.chemistry.formula_composition.unpositioned.v1`
- `sd05.chemistry.formula_composition.unpositioned_suffix.v1`
- `sd05.calculus.differential_atom.v1`
- `sd05.calculus.differential_term.v1`
- `sd05.calculus.derivative_ratio.expanded.v1`
- `sd05.expression.function_power.script.v1`
- `sd05.expression.function_power.spaced.v1`
- `sd05.function.large_operator.application.v1`
- `sd05.function.argument_list.single.v1`
- `sd05.function.argument_list.pair.v1`
- `sd05.function.argument_list.nary.v1`
- `sd05.chemistry.reaction_side.species_coefficient.v1`
- `sd05.expression.function_power.script_argument.v1`
- `sd05.sequence.parenthesized_ellipsis.v1`
- `sd05.quantity.unit_juxtaposition.v1`
- `sd05.quantity.unit_juxtaposition.spaced.v1`
- `sd05.calculus.derivative_ratio.differentials.v1`
- `sd05.operator.large.postfix.v1`
- `sd05.expression.adjacent.grouped.v1`
- `sd05.function.application.adjacent.v1`
- `sd05.primary.integral_operator.v1`
- `sd05.primary.large_operator.v1`
- `sd05.expression.multiplicative.division.single_letter_product.v1`

Verified examples and required changes:

| Existing production | Limitation of this production | Proposed extension |
|---|---|---|
| sd05.expression.script_attachment.v1 | Primary followed by one script terminal | Recursive role-labelled attachment from geometry hypotheses; preserve original lexical production |
| sd05.expression.indexed_radical.v1 | Script, radical, expression; structural prerequisite exists | Bind index and radicand to independently enumerated child hypotheses, not entire remaining line |
| sd05.array.separated_entries.v1 and bracket.v1 | Exactly two comma-separated expressions | Preserve tuple alternative; add recursive row/cell list productions for arbitrary bounded dimensions |
| sd05.system.comma_separated_relations.v1 | Exactly two relations | Add recursive relation list and geometry-backed row membership |
| sd05.calculus.integral_bounds.v1 | Explicit lower then upper markers | Accept independent optional geometry-backed upper/lower roles without fabricating marker observations |
| sd05.chemistry.atom_count_subscript.v1 | Script terminal requires structural prerequisite | Keep chemistry versus algebra alternatives; require matching child attachment, not just any script in region |

Proposed geometry-backed grammar interface: add an optional structural lattice input to the existing parse entry point, carrying immutable hypothesis ID, role-labelled child parse-root IDs, leaf token IDs and source scope. Never synthesize a source-addressed glyph for a missing delimiter or marker. For a nested fraction, parse each numerator/denominator child independently and reference its packed root; do not flatten child alternatives into an arbitrary provider-line sequence. A structure with no complete child parse remains unresolved, not discarded. Preserve ordinary lexical parsing for the same region. Exact lattice edge and materializer modifications remain gated on inspecting their validators and production-specific materialization; this inventory alone does not prove end-to-end grammar coverage.

Adversarial cases: 3×2 matrix versus two independent triples; radical followed by unrelated additive term; x raised 2 versus degree/prime annotation; integral with only lower limit; chemistry H₂ versus indexed variable; nested fraction with unresolved denominator. Require packed alternatives, exact source leaf accounting and explicit budget exhaustion. Existing grammar limits include 64 parse alternatives, 20,000 materialization combinations, 64 nesting depth, 20,000 production steps, 256 region tokens, 8 lexical alternatives, 64 token-text length, 32 alternatives/state, 64 alternatives/node, 100,000 chart states and 100,000 forest nodes. These are resource limits, not mathematical impossibility rules.

### 6.4 Grammar materialization correctness (G11/G12)

Verified in specialists/notation_grammar.py, materialize_sd05_earley_result, lines 662–850: expand checks depth > max_nesting_depth before consulting memo[node_id]; child expansion increments depth; active cycles and missing nodes return empty. Consequently cache results depend on remaining depth and active ancestors. An empty result is not necessarily proof of no derivation.

**Required implementation:** retain the existing SPPF and ParseNode contracts. Replace the local memo key with (node_id, max_nesting_depth - depth). Cache only completed expansions independent of active-ancestor exclusions. Internally return an expansion record containing alternatives, complete flag and reason set (DEPTH_LIMIT, WORK_LIMIT, ACTIVE_CYCLE, INVALID_FOREST_REFERENCE). Propagate child incompleteness even when another child or packed alternative succeeds. Do not cache incomplete expansions. Keep active keyed by node ID, not depth. Remove active entries in finally. Missing child references are invalid forest evidence, not a grammatical rejection. A cycle is not silently treated as absence of a derivation; preserve the forest and report incomplete projection. Existing global combination budget remains global across cache keys; count every examined combination once per actual examination, not cache hit. Add `MAX_MATERIALIZATION_EXPANSION_ATTEMPTS=100,000` per parse result (engineering resource cap, not an empirical threshold); count each uncached node expansion attempt before lookup/validation, including missing references and cycle encounters. Expose limit and actual count in diagnostics. The existing `MAX_MATERIALIZATION_COMBINATIONS=20,000` remains a separate global derivation-combination cap. Exhaustion stops expansion, retains already emitted alternatives and marks projection incomplete.

**Worked regression:** max depth 3, root depth 0; shared node S has child T with child terminal U. At S depth 2, U depth 4 is inadmissible; at S depth 1, U depth 3 is admissible. Run both visitation orders; the shallow path must retain its AST and the deep path must never emit an AST beyond depth 3. Test an active cycle S→T→S with an independent terminal alternative at S; retain the terminal alternative and report cycle incompleteness. Test a missing child ID, work exhaustion, and a repeated completed expansion at equal remaining depth. Assert diagnostics and unchanged SPPF identity, not just AST count.

**Grammar contract:** GrammarProduction rejects empty RHS. Implement nonempty recursive list productions with a singleton base and recursive extension; optional roles use distinct nonempty productions, not epsilon. Every recursive structural extension must consume additional source leaves or be a finite acyclic wrapper. Do not introduce synthetic source tokens for structural markers. **Version identities:** keep `PARSER_VERSION="bounded-earley-sppf-1.6"` because the Earley chart/SPPF algorithm is unchanged; bump `specialists/notation_grammar.py::GRAMMAR_VERSION` to `sd05-compositional-1.19` for production/admission changes; add `MATERIALIZER_VERSION="sd05-materializer-2.0"` for depth-aware expansion, admission and diagnostic semantics. Include all three versions in `GrammarResult`, candidate-set identity, enumeration report and producer-version provenance. No compatibility adapter.

**Adversarial acceptance:** depth-aware memoization alone is insufficient when active cycles or global work exhaustion affect results. Incomplete expansion must never establish unique semantics. Existing production-prefix and family filters in materialize_sd05_earley_result require explicit admission tests for each new structural production and its transparent wrappers; a recognized packed derivation that is not publicly projected must remain distinguishable from grammar rejection. Keep public projection bounds separate from forest completeness. Exact production admission matrix remains the next audit item.

#### 6.4.1 Exact materializer result and diagnostic changes

Current `MaterializationDiagnostics` has `packed_nodes_expanded`, `derivation_combinations_examined`, `ast_alternatives_emitted`, `alternatives_truncated` and per-production counts. Current `GrammarResult` exposes one `limit_name/limit_value`, plus separate Earley and partial-projection limit fields. This loses simultaneous limit causes and does not expose depth-dependent expansion incompleteness.

Add:
- Internal frozen `ExpansionResult(alternatives, complete, reason_codes, omitted_packed_alternative_ids)`.
- Internal memo key `(node_id, remaining_depth)`; cache only `complete=True` results. A cache hit is valid only for the same remaining depth and complete result.
- `MaterializationDiagnostics.expansion_attempts`, `expansion_cache_hits`, `frontier_probes`, `active_cycle_encounters`, `invalid_forest_references`, `depth_truncated_expansions`, `work_truncated_expansions`, and stable sorted `incomplete_node_ids`. Keep existing counters and per-production metrics.
- `GrammarResult.limit_events`: ordered immutable entries `(stage, limit_name, limit_value, attempted_count, scope/root ID, last_examined_key, reason)`. Replace the single `limit_name/limit_value` fields; bump the grammar result schema and update every consumer/test atomically. No compatibility summary or legacy adapter.
- `ParseAlternative` root admission diagnostics: exact production IDs, admission context, disposition, failed condition IDs and prerequisite evidence IDs. A parse alternative that is in the SPPF but rejected from public projection must have a diagnosable reason; do not silently omit it.

**Budget accounting detail:** `derivation_combinations_examined` counts combinations actually evaluated. The existing post-budget iterator probe consumes one look-ahead combination only to determine whether pending work exists; count it separately as `frontier_probes` and record its stable packed-production/root key. It must not be reported as an evaluated combination. If the probe finds no next item, no work-limit event is emitted. If it finds one, record the unprocessed frontier and mark incomplete. No further iterator advancement is allowed after that probe.

**Memo lookup ordering — required correction from the current source:** the current expand() checks the global materialization_work_limit flag before consulting memo[node_id]. That means a previously completed shared subtree is returned as empty after an unrelated branch exhausts the global budget, even though reusing the cached subtree performs no new expansion. The replacement algorithm must use this exact order:

1. Validate depth first. If depth exceeds max_nesting_depth, return an incomplete DEPTH_LIMIT result for this invocation; do not consult a cache entry produced with a different remaining depth.
2. Compute remaining_depth = max_nesting_depth - depth and look up (node_id, remaining_depth). Return a cached result only when it is complete and independent of active-ancestor exclusions. A complete cache hit is allowed even after a global work/combination budget has been exhausted because it performs no new expansion or combination evaluation.
3. For an uncached invocation, increment expansion_attempts exactly once before active-cycle or forest-reference validation. If the expansion-attempt budget is exceeded, return an incomplete WORK_LIMIT result; do not cache it. This charges missing references and active-cycle encounters as attempts, while cache hits do not increment the counter.
4. If node_id is already active, increment active_cycle_encounters and return an incomplete ACTIVE_CYCLE result. Do not cache it.
5. Add node_id to active, validate the forest node, and expand its packed alternatives. The derivation-combination budget is checked only immediately before evaluating each packed-child tuple; if exhausted, stop evaluating new tuples, retain alternatives already produced for this invocation, mark the ExpansionResult incomplete with WORK_LIMIT and the exact frontier, and remove node_id in a finally block. A combination-budget exhaustion does not prevent entering a node or reusing a completed child cache when no new tuple evaluation is needed.
6. Cache only a complete ExpansionResult under (node_id, remaining_depth). An incomplete result may contain successful alternatives for the current caller, but it is never reusable as a complete subtree.

The derivation-combination budget is separate from the expansion-attempt budget. A cached child hit does not increment either counter. A combination is charged immediately before its packed-child tuple is evaluated; the one-item frontier probe is charged only to frontier_probes. If the global combination budget is exhausted while expanding a parent, previously completed child alternatives remain available to that invocation, but the parent returns complete=false and cannot be emitted as a complete root. This rule prevents both cache-dependent loss of evidence and a false complete parse. Add a regression with two roots sharing S: the first expands S completely, another branch exhausts the global combination budget, and the second root reuses S but is still marked incomplete if it requires a new parent combination. Also assert that the cached S expansion is not discarded or re-expanded.

**Exception safety:** wrap every `active.add(node_id)` with `try/finally: active.remove(node_id)`. Missing node IDs and active cycles create explicit incomplete reasons; neither is converted to a clean empty parse. Preserve all alternatives from successful sibling packed derivations while marking the containing expansion incomplete if any admissible derivation was truncated. This is required so an independently valid alternative survives a separate cyclic/depth-limited alternative without a false completeness claim.

**Regression assertion:** a root with (1) one complete terminal alternative and (2) one cyclic child alternative returns the terminal AST, reports `ACTIVE_CYCLE`, has `complete=false`, and is not memoized as complete. A later shallower root that reaches the shared subtree may still materialize it. Repeat for depth truncation and work truncation. Validate all diagnostics are stable under permutation of packed alternatives after deterministic ordering.

### 6.5 Production admission, semantic preservation and coverage (G11/G12)

**Verified inventory:** `notation_earley.py` declares 150 distinct `GrammarProduction.production_id` values (150 unique in the current branch). The grammar engine is CFG-only, rejects epsilon RHS, and carries `node_kind`, `family`, `profile_id`, attributes and production IDs into packed alternatives. `notation_grammar.py` then projects SPPF nodes into AST alternatives and applies a second admission gate.

**Current admission gate (verified):** `_SD05_STRUCTURAL_PRODUCTION_PREFIXES` is a tuple of string prefixes. A materialized root is dropped unless at least one production ID in its tree starts with an admitted prefix. `allow_single_atom_operands` conditionally admits three additional prefixes. Further special cases reject a one-token identifier unless chemical terminal evidence exists, and reject `sd05.physics_style.quantity_relation.v1` unless the tree families contain `quantities_units` or `vector_calculus`. Root alternatives are then deduplicated by profile plus structural tree signature and capped per (start,end,ordered token IDs). This is not a complete semantic admission contract: an unrecognized new production can parse successfully and disappear during projection without a production-specific rejection reason.

**Required replacement:** introduce a declarative, immutable `SD05ProductionAdmission` registry adjacent to the current prefix tuple in `notation_grammar.py`. Each entry is keyed by exact production ID and declares:
- disposition: `STRUCTURAL_ROOT`, `STRUCTURAL_COMPONENT`, `TRANSPARENT_WRAPPER`, `LEXICAL_ONLY`, `CONDITIONAL_ROOT`, or `CONDITIONAL_COMPONENT`;
- expected `node_kind` and family labels;
- optional named condition (for example `chemical_single_atom`, `physics_quantity_bearing`);
- whether it may independently establish a public root or only contribute provenance beneath another root;
- grammar version introduced and test fixture ID.

Build the effective root evidence from all production IDs on the materialized tree, not from a prefix string. A tree is projectable only if it contains at least one registered `STRUCTURAL_ROOT` or a satisfied `CONDITIONAL_ROOT`; wrappers preserve the root and provenance but never establish a root by themselves; lexical-only productions never establish a semantic root. If a tree contains an unknown production ID, retain it in SPPF diagnostics and report `UNREGISTERED_PRODUCTION`; do not silently convert it to “no parse”. A conditional rejection reports its condition and evidence IDs. Existing one-token chemistry and physics conditions become named, tested conditions, not scattered inline branches. Keep profile and family compatibility checks separate from root admission.

**Initial classification of the existing 150 IDs (implementation task):**
- Structural grammar/root families: `sd05.relation.*`, `sd05.equation.*`, `sd05.definition.*`, `sd05.constraint.*`, `sd05.sets_logic.*`, `sd05.geometry.angle_prefix.v1`, `sd05.operator.*`, `sd05.calculus.*`, `sd05.vector_calculus.*`, `sd05.array.*`, `sd05.system.*`, `sd05.sequence.*`, `sd05.function.composition.v1`, `sd05.function.application*.v1`, `sd05.function.power_application.v1`, `sd05.expression.function_power.*`, `sd05.expression.radical*.v1`, `sd05.expression.script_attachment*.v1`, `sd05.expression.subscript_candidate.v1`, `sd05.expression.nary.*`, `sd05.physics_style.*`, and the chemistry composition/reaction productions. These are not all equivalent: e.g. lexical chemistry elements are lexical evidence, while formula composition and reaction productions are structural roots. The exact registry must classify each ID individually.
- Transparent wrappers currently declared by `_EARLEY_TRANSPARENT_PRODUCTIONS`: Content wrappers and precedence/pass-through wrappers such as `sd05.content.relation.v1`, `sd05.content.expression.v1`, `sd05.expression.additive.v1`, `sd05.expression.multiplicative.power.v1`, `sd05.expression.power.unary.v1`, `sd05.expression.unary.postfix.v1`, `sd05.expression.postfix.primary.v1`, and the `sd05.expression.primary.*` wrappers. Preserve this existing explicit set and require every new wrapper to be registered here or explicitly materialized as a semantic node. Do not classify wrappers as root-producing merely because their prefix matches a structural family.
- Lexical-only / operand productions include `sd05.primary.number.v1`, `sd05.primary.unit.v1`, `sd05.expression.adjacent.*`, `sd05.expression.adjacent.grouped.v1`, and `sd05.chemistry.element.v1` when used as a leaf. Their presence supports a parent interpretation but does not by itself prove a complete mathematical structure. The current `allow_single_atom_operands` flag is removed as part of the admission-context migration; replace it with explicit `operand_component` plus an exact parent role.

**Coverage gaps verified from the current production list:**
1. Fractions have no dedicated fraction production ID. Division is represented by generic multiplicative productions (`sd05.expression.multiplicative.v1`, `sd05.expression.multiplicative.division.right.v1`, and aliases/precedence variants); fraction interpretation is therefore currently supplied by geometry relationship resolution, not a fraction-specific grammar production. Do not create a competing fraction parser. Keep division syntax alternatives and geometry fraction hypotheses together in the joint reconstruction graph; semantic fraction selection must retain unresolved division alternatives.
2. Arrays have only two-entry parenthesis and bracket productions (`sd05.array.separated_entries.v1`, `.bracket.v1`). Add bounded recursive entry/row productions only after the lexical layer proves the row/column separators and source tokens. Use nonempty base production for one entry and recursive extension that consumes a separator plus another expression/row; no epsilon. Keep the current two-entry productions as explicit two-entry cases; recursive productions cover three or more. Normalize both forms through the same ordered role map before merging structural hypotheses, while retaining distinct production provenance.
3. Systems have only a two-relation braced production and an unbraced two-relation production with structural prerequisite `sd07.system_membership`. Add a bounded recursive relation-list production with a two-relation minimum, preserving braces/unbraced context and requiring the existing system-membership qualification. Do not interpret arbitrary comma-separated relations as a system without that evidence.
4. `ArgumentList` already has single, pair and recursive n-ary productions. Reuse this established pattern for array rows and system relations; do not create a generic universal list nonterminal that erases family-specific separators and membership semantics.
5. Scripts currently have one-run postfix `@script` and one lower-marker production, with no general pre-script or multi-run list. Replace the three single-run productions with the 16 `ScriptOperand`/`ScriptOperandList`/Postfix productions in 6.5.3.4. Geometry/policy assigns upper/lower/pre/post roles; generic `@script` alone never proves superscript/subscript semantics or prescript ordering.
6. Radical grammar has `sd05.expression.radical.v1` and indexed radical, whose RHS changes to `ScriptOperand @radical Expression`; the latter carries `sd06.script_attachment+sd07.radical_scope` prerequisite. Do not relax this prerequisite. Index and radicand must be independently addressable child parses with explicit role labels and evidence.
7. Integral bounds have `@lower_marker Expression @upper_marker Expression` and the large-operator family; keep both bounds and body as separate children. Incomplete-body production is not proof that the integral body was recognized.
8. Accent/vector notation has no dedicated accent production in the inspected 150-ID inventory. Add a grammar production only when an accent token/shape has a typed lexical edge and a geometry candidate with an explicit accent role; otherwise retain the vector/accent hypothesis as unresolved geometry evidence.

**Required migration tests:** enumerate all current `SD05_GRAMMAR_PRODUCTIONS` and assert exactly one admission-registry entry per ID, no duplicate IDs, no unregistered IDs, valid node_kind/family expectations, and wrapper classification consistent with `_EARLEY_TRANSPARENT_PRODUCTIONS`. For every new production, test (a) parser recognizes it, (b) materializer retains it, (c) public admission returns the intended status, (d) production IDs and aliases survive provenance merging, (e) semantic alternatives remain distinct when meaning-bearing attributes differ, and (f) an unsupported or condition-failing tree is diagnosable. Golden tests must compare old and new alternatives for all existing fixtures before removing the three replaced productions; then update grammar/result versions and all callers/tests atomically. Do not retain the replaced productions as compatibility paths.

**Adversarial issue:** prefix matching is both over-inclusive and under-specified. It can admit a leaf/operand production as if it were a semantic root, and a new valid production outside the tuple is silently discarded. Exact per-ID classification closes both paths. Do not remove the prefix tuple until the registry has 150/150 coverage and fixture parity is demonstrated. The registry migration is a parser-projection change and must bump `GRAMMAR_VERSION` and the artifact/reconstruction version wherever those versions participate in persisted identity.

#### 6.5.1 Exact target admission manifest for grammar 1.19 (171/171 IDs)

The current grammar 1.18 source manifest contains 150 `GrammarProduction(...)` declarations. A balanced-parenthesis scan reconciled all 150 current IDs, LHS values, ordered RHS symbols, node kinds, family labels, profile IDs and source attributes; all IDs are unique. The target grammar 1.19 manifest below removes the three replaced script-attachment productions, adds the eight recursive array/system productions from §6.5.3.1 and the sixteen script operand/list productions from §6.5.3.4, and updates the RHS of the existing indexed-radical and chemistry atom-count productions. Therefore 150 − 3 + 8 + 16 = 171 target entries. The source `profile_id` and `attributes` fields are retained exactly for unchanged declarations; the existing-production prerequisite/owner-gate additions and changes in §6.5.2 are reflected in the target table; new declarations use `profile_id="standard"` and the exact attributes shown in §6.5.3.1/.4. The new `structure_kind`, `component_list_kind` and `completeness` columns are explicit design mappings, not source-code fields. `—` means that the production creates no `NotationStructureHypothesis`: transparent wrappers and lexical/role-wrapper terminals are preserved as evidence; marker-only structural components must provide an exact marker-role map and cannot create child hypotheses. Every structural/conditional root and every non-marker structural component has an explicit kind or is explicitly declared a role-only parse component. These mappings are not inferred from disposition. The 31 `TRANSPARENT_WRAPPER` rows were independently compared against `_EARLEY_TRANSPARENT_PRODUCTIONS`: 31/31 exact, no missing or extra IDs. The target manifest has 171 unique IDs; the transparent-wrapper set remains 31. Disposition semantics are:
- `STRUCTURAL_ROOT`: may be a complete syntax root in document-root context; it is still only a syntax candidate, not accepted math semantics.
- `STRUCTURAL_COMPONENT`: may be materialized only as a child/geometry-seeded component root with an explicit requested role; cannot establish a complete document expression alone.
- `TRANSPARENT_WRAPPER`: preserves child structure and production provenance, but cannot independently establish a root.
- `LEXICAL_ONLY`: source token/operand evidence; cannot establish structure.
- `CONDITIONAL_ROOT`: can be a complete root only when the named structural prerequisite or explicit request condition is satisfied. An unmet prerequisite is a diagnostic, not silent filtering.
- `CONDITIONAL_COMPONENT`: can be materialized only as a component in the declared geometry role and only when its structural prerequisite is satisfied; it cannot establish a complete expression.

The parser entry point must accept an explicit `admission_context` (`document_root` or `geometry_component`) and an optional requested component role. Remove the current boolean `allow_single_atom_operands` in the same change; replace all callers with `document_root`, `geometry_component` or `operand_component` plus an exact role. Do not retain a compatibility input or allow a component-only production to leak into a document-root parse. A conditional root is never silently dropped because its prerequisite is absent. The validator returns `satisfied` only when the exact prerequisite is present and independently validated against source evidence; `violated` only when positive evidence proves the condition false; otherwise it returns `unknown` and preserves the root as unresolved. A string in production attributes alone is not proof that a prerequisite was met.

| Production ID | LHS | RHS | Node kind / family | profile_id | source attributes | structure_kind | component_list_kind | completeness | Disposition |
|---|---|---|---|---|---|---|---|---|---|
| `sd05.content.relation.v1` | Content | `Relation` | `relation / relation` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.expression.v1` | Content | `Expression` | `expression / algebra` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.differential_term.v1` | Content | `DifferentialTerm` | `differential_term_candidate / calculus` | `differential_terms` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.calculus.integral_application.content.v1` | Content | `CalculusExpression` | `integral_application_candidate / calculus` | `differential_terms` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.chemical_reaction.v1` | Content | `ChemicalReaction` | `chemical_reaction_candidate / chemical_reaction` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.set_builder.v1` | Content | `SetBuilder` | `set_builder_candidate / sets_logic` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.vector.v1` | Content | `VectorExpression` | `vector_calculus_application / vector_calculus` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.array.v1` | Content | `ArrayCandidate` | `array_candidate / matrices_arrays` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.system.v1` | Content | `SystemCandidate` | `system_candidate / systems` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.sequence.v1` | Content | `SequenceCandidate` | `sequence_candidate / sequences` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.additive.v1` | Expression | `Additive` | `expression / algebra` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.quantity.v1` | Expression | `Quantity` | `quantity_candidate / quantities_units` | `unit_vocabulary` | `—` | `quantity` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.chemical.v1` | Expression | `ChemicalFormula` | `chemical_formula_candidate / chemical_formula` | `chemical_symbols` | `—` | `chemical_formula` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.set.v1` | Expression | `SetExpression` | `set_expression_candidate / sets_logic` | `standard` | `—` | `set_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.vector.v1` | Expression | `VectorExpression` | `vector_calculus_application / vector_calculus` | `standard` | `—` | `vector_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.array.v1` | Expression | `ArrayCandidate` | `array_candidate / matrices_arrays` | `standard` | `—` | `array` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.radical_expression.v1` | Expression | `Radical` | `radical_candidate / radicals` | `standard` | `—` | `radical` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.function_composition.v1` | Expression | `FunctionComposition` | `function_composition_candidate / functions` | `standard` | `—` | `function_composition` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.relation.binary.v1` | Relation | `Expression @relation Expression` | `binary_expression / relation` | `standard` | `—` | `relation` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.relation.chain.left.v1` | Relation | `Relation @relation Expression` | `relation_chain_candidate / relation` | `standard` | `—` | `relation` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.relation.chain.right.v1` | Relation | `Expression @relation Relation` | `relation_chain_candidate / relation` | `relation_right_associative` | `—` | `relation` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.additive.binary.v1` | Additive | `Additive @additive Multiplicative` | `binary_expression / algebra` | `standard` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.additive.binary.right.v1` | Additive | `Multiplicative @additive Additive` | `binary_expression / algebra` | `additive_right_associative` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.additive.term.v1` | Additive | `Multiplicative` | `expression / algebra` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.multiplicative.v1` | Multiplicative | `Multiplicative @multiplicative Power` | `binary_expression / algebra` | `standard` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.multiplicative.division.right.v1` | Multiplicative | `Power @division Multiplicative` | `binary_expression / algebra` | `division_right_associative` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.juxtaposition.standard.v1` | Multiplicative | `Multiplicative AdjacentPrimary` | `implicit_product / algebra` | `standard` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.juxtaposition.v1` | Multiplicative | `Multiplicative AdjacentPrimary` | `implicit_product / algebra` | `implicit_product_tighter_than_division` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.multiplicative.power.v1` | Multiplicative | `Power` | `expression / algebra` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.power.v1` | Power | `Postfix @power Power` | `binary_expression / algebra` | `standard` | `—` | `power` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.power.unary.v1` | Power | `Unary` | `expression / algebra` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.power.unary_tighter.v1` | Power | `TightUnary @power Power` | `binary_expression / algebra` | `unary_tighter_than_power` | `—` | `power` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.unary.v1` | Unary | `@prefix Power` | `unary_expression / algebra` | `standard` | `production_aliases=sd05.expression.unary.power_precedence.v1` | `expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.unary.postfix.v1` | Unary | `Postfix` | `expression / algebra` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.unary.tight_prefix.v1` | TightUnary | `@prefix Postfix` | `unary_expression / algebra` | `unary_tighter_than_power` | `—` | `expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.postfix.primary.v1` | Postfix | `Primary` | `expression / algebra` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.primary.number.v1` | Primary | `@number` | `number / arithmetic` | `standard` | `—` | — | — | `complete` | LEXICAL_ONLY |
| `sd05.lexical.identifier_alternative.v1` | Primary | `@identifier` | `identifier / algebra` | `standard` | `—` | `expression` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.primary.unit.v1` | Primary | `@unit` | `unit / quantities_units` | `standard` | `—` | — | — | `complete` | LEXICAL_ONLY |
| `sd05.function.application.v1` | Primary | `@function_name @open_paren ArgumentList @close_paren` | `function_application / functions` | `standard` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.function.application.ambiguous.v1` | Primary | `@identifier @open_paren ArgumentList @close_paren` | `function_application / functions` | `identifier_parenthesis_as_function` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.grouped.v1` | Primary | `@open_paren Expression @close_paren` | `grouped_expression / grouping` | `standard` | `—` | `fence` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.grouped.bracket.v1` | Primary | `@open_bracket Expression @close_bracket` | `grouped_expression / grouping` | `standard` | `—` | `fence` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.primary.quantity.v1` | Primary | `Quantity` | `quantity_candidate / quantities_units` | `unit_vocabulary` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.primary.chemistry.v1` | Primary | `ChemicalFormula` | `chemical_formula_candidate / chemical_formula` | `chemical_symbols` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.primary.calculus.v1` | Primary | `CalculusPrimary` | `calculus_candidate / calculus` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.primary.vector.v1` | Primary | `VectorExpression` | `vector_calculus_application / vector_calculus` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.primary.set.v1` | Primary | `SetExpression` | `set_expression_candidate / sets_logic` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.primary.array.v1` | Primary | `ArrayCandidate` | `array_candidate / matrices_arrays` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.primary.radical.v1` | Primary | `Radical` | `radical_candidate / radicals` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.primary.composition.v1` | Primary | `FunctionComposition` | `function_composition_candidate / functions` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.adjacent.identifier.v1` | AdjacentPrimary | `@identifier_adjacent` | `identifier / algebra` | `standard` | `—` | — | — | `complete` | LEXICAL_ONLY |
| `sd05.expression.adjacent.number.v1` | AdjacentPrimary | `@number_adjacent` | `number / arithmetic` | `standard` | `—` | — | — | `complete` | LEXICAL_ONLY |
| `sd05.expression.adjacent.unit.v1` | AdjacentPrimary | `@unit_adjacent` | `unit / quantities_units` | `standard` | `—` | — | — | `complete` | LEXICAL_ONLY |
| `sd05.expression.adjacent.element.v1` | AdjacentPrimary | `@chemical_element_adjacent` | `chemical_element_candidate / chemical_formula` | `standard` | `—` | — | — | `complete` | LEXICAL_ONLY |
| `sd05.function.application.adjacent_factor.v1` | AdjacentPrimary | `@function_name @identifier_adjacent` | `function_application / functions` | `standard` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.quantity.numeric_unit.v1` | Quantity | `@number @unit` | `quantity_candidate / quantities_units` | `unit_vocabulary` | `—` | `quantity` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.quantity.numeric_unit_expression.v1` | Quantity | `@number UnitExpression` | `quantity_candidate / quantities_units` | `unit_vocabulary` | `—` | `quantity` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.quantity.measured_value_uncertainty.v1` | Quantity | `@number @plusminus @number UnitExpression` | `measured_value_uncertainty_candidate / quantities_units` | `unit_vocabulary` | `—` | `quantity` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.quantity.unit_atom.v1` | UnitExpression | `@unit` | `unit / quantities_units` | `unit_vocabulary` | `—` | — | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.quantity.unit_product.v1` | UnitExpression | `UnitExpression @multiplicative @unit` | `unit_product_candidate / quantities_units` | `unit_vocabulary` | `—` | `unit_expression` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.quantity.unit_power.v1` | UnitExpression | `UnitExpression @power @number` | `unit_power_candidate / quantities_units` | `unit_vocabulary` | `—` | `unit_expression` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.element.v1` | ChemicalFormula | `@chemical_element_adjacent` | `chemical_element_candidate / chemical_formula` | `chemical_symbols` | `—` | `chemical_formula` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.chemistry.element_sequence.v1` | ChemicalFormula | `@chemical_sequence` | `chemical_formula_candidate / chemical_formula` | `chemical_symbols` | `—` | `chemical_formula` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.chemistry.formula.group.v1` | ChemicalFormula | `FormulaGroup` | `chemical_formula_group_candidate / chemical_formula` | `chemical_symbols` | `—` | `formula_group` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.formula_group.composition.v1` | ChemicalFormula | `ChemicalFormula FormulaGroup` | `chemical_formula_composition_candidate / chemical_formula` | `chemical_symbols` | `—` | `chemical_formula` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.chemistry.formula_group.parenthesis.v1` | FormulaGroup | `@open_paren ChemicalFormula @close_paren` | `chemical_formula_group_candidate / chemical_formula` | `chemical_symbols` | `—` | `formula_group` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.formula_group.bracket.v1` | FormulaGroup | `@open_bracket ChemicalFormula @close_bracket` | `chemical_formula_group_candidate / chemical_formula` | `chemical_symbols` | `—` | `formula_group` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.formula_group.multiplier.v1` | FormulaGroup | `FormulaGroup @number` | `chemical_group_multiplier_candidate / chemical_formula` | `chemical_symbols` | `structural_prerequisite=sd06.chemical_group_multiplier_attachment` | `formula_group` | — | `complete` | CONDITIONAL_COMPONENT |
| `sd05.chemistry.formula_composition.v1` | ChemicalFormula | `ChemicalFormula @chemical_element_adjacent` | `chemical_formula_composition_candidate / chemical_formula` | `chemical_symbols` | `—` | `chemical_formula` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.chemistry.atom_count_subscript.v1` | ChemicalFormula | `ChemicalFormula ScriptOperand` | `chemical_atom_count_candidate / chemical_formula` | `chemical_symbols` | `structural_prerequisite=sd06.script_attachment+sd06.chemical_atom_count_attachment` | `chemical_formula` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.chemistry.reaction_side.species.v1` | ReactionSide | `ChemicalFormula` | `chemical_reaction_side_candidate / chemical_reaction` | `standard` | `—` | `chemical_species` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.reaction_side.composition.v1` | ReactionSide | `ReactionSide @participant_separator ChemicalFormula` | `chemical_reaction_side_candidate / chemical_reaction` | `standard` | `—` | `reaction_side` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.reaction_arrow.v1` | ChemicalReaction | `ReactionSide @reaction_arrow ReactionSide` | `chemical_reaction_candidate / chemical_reaction` | `chemical_symbols` | `—` | `chemical_reaction` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.sets_logic.binary.v1` | SetExpression | `Expression @set_operator Expression` | `set_expression_candidate / sets_logic` | `standard` | `—` | `set_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.sets_logic.set_builder.v1` | SetBuilder | `@open_brace Relation @bar Expression @close_brace` | `set_builder_candidate / sets_logic` | `standard` | `—` | `set_builder` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.calculus.integral_application.v1` | CalculusExpression | `IntegralOperator IntegralBounds IntegralBody DifferentialAttachment` | `integral_application_candidate / calculus` | `differential_terms` | `—` | `integral_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.calculus.integral_operator.v1` | IntegralOperator | `@integral` | `integral_operator_candidate / calculus` | `differential_terms` | `—` | — | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.calculus.integral_bounds.v1` | IntegralBounds | `@lower_marker Expression @upper_marker Expression` | `integral_bounds_candidate / calculus` | `differential_terms` | `structural_prerequisite=sd06.sd07.operator_limits` | `operator_bounds` | — | `complete` | CONDITIONAL_COMPONENT |
| `sd05.calculus.integral_body.v1` | IntegralBody | `Expression` | `integral_body_candidate / calculus` | `differential_terms` | `—` | `expression` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.calculus.differential_attachment.v1` | DifferentialAttachment | `DifferentialAtom` | `differential_attachment_candidate / calculus` | `differential_terms` | `—` | `differential_term` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.calculus.integral_application.indefinite.v1` | CalculusExpression | `IntegralOperator IntegralBody DifferentialAttachment` | `integral_application_candidate / calculus` | `differential_terms` | `—` | `integral_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.calculus.integral_application.open.v1` | CalculusExpression | `IntegralOperator IntegralBody DifferentialAttachment` | `integral_application_candidate / calculus` | `large_operator_as_function` | `—` | `integral_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.operator.incomplete_body.v1` | CalculusExpression | `@integral @lower_marker Expression @upper_marker Expression` | `integral_application_candidate / calculus` | `large_operator_as_function` | `—` | `integral_application` | — | `partial_candidate` | STRUCTURAL_COMPONENT |
| `sd05.calculus.derivative_ratio.v1` | CalculusPrimary | `@identifier @division @differential` | `derivative_operator_candidate / calculus` | `differential_terms` | `production_aliases=sd05.calculus.derivative_ratio.identifier.v1,sd05.calculus.derivative_ratio.identifier.v2` | `differential_term` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.vector_calculus.operator_application.v1` | VectorExpression | `@nabla @vector_operator Expression` | `vector_calculus_application / vector_calculus` | `standard` | `—` | `vector_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.array.separated_entries.v1` | ArrayCandidate | `@open_paren Expression @comma Expression @close_paren` | `tuple_or_array_candidate / matrices_arrays` | `standard` | `structural_prerequisite=sd07.array_membership; production_aliases=sd05.array.separated_entries.evidence.contract.v1` | `array` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.array.separated_entries.bracket.v1` | ArrayCandidate | `@open_bracket Expression @comma Expression @close_bracket` | `tuple_or_array_candidate / matrices_arrays` | `standard` | `structural_prerequisite=sd07.array_membership; production_aliases=sd05.array.separated_entries.bracket.evidence.contract.v1` | `array` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.system.comma_separated_relations.v1` | SystemCandidate | `@open_brace Relation @comma Relation @close_brace` | `system_candidate / systems` | `standard` | `structural_prerequisite=sd07.system_membership` | `system` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.function.composition.v1` | FunctionComposition | `Expression @composition Expression` | `function_composition_candidate / functions` | `standard` | `—` | `function_composition` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.sequence.ellipsis.v1` | SequenceCandidate | `Expression @ellipsis Expression` | `sequence_candidate / sequences` | `standard` | `—` | `sequence` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.radical.v1` | Radical | `@radical Expression` | `radical_candidate / radicals` | `standard` | `structural_prerequisite=sd07.radical_scope` | `radical` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.expression.indexed_radical.v1` | Radical | `ScriptOperand @radical Expression` | `indexed_radical_candidate / radicals` | `standard` | `structural_prerequisite=sd06.script_attachment+sd07.radical_scope; production_aliases=sd05.expression.indexed_radical.evidence.v1` | `radical` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.function.power_application.v1` | Primary | `@identifier @power @number @open_paren Expression @close_paren` | `function_power_application_candidate / functions` | `function_power_parenthesis` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.content.physics_style_pattern.v1` | Content | `PhysicsPattern` | `physics_style_pattern_candidate / physics_style_pattern` | `physics_style_patterns` | `—` | `physics_pattern` | — | `complete` | CONDITIONAL_ROOT; requires an exact PhysicsPatternRule whose rule-specific admission_state is qualified |
| `sd05.physics_style.quantity_relation.v1` | PhysicsPattern | `Relation` | `physics_quantity_relation_candidate / physics_style_pattern` | `quantity_bearing_relation` | `—` | `physics_pattern` | — | `complete` | CONDITIONAL_ROOT; exact PhysicsPatternRule match and rule-specific admission_state required; family labels alone are insufficient |
| `sd05.physics_style.F_ma.v1` | PhysicsPattern | `@physics_force_symbol @equality @physics_ma_identifier` | `physics_fma_template_candidate / physics_style_pattern` | `physics_template_F_ma` | `m2.phy01.pattern_adjudication` | `physics_pattern` | — | `complete` | CONDITIONAL_ROOT; requires `m2.phy01.pattern_adjudication` |
| `sd05.physics_style.v_squared_relation.v1` | PhysicsPattern | `@physics_velocity @script @equality @physics_initial_velocity @script @additive @number @physics_as_identifier` | `physics_v_squared_template_candidate / physics_style_pattern` | `physics_template_v2_u2_2as` | `m2.phy01.pattern_adjudication` | `physics_pattern` | — | `complete` | CONDITIONAL_ROOT; exact Unicode superscript roles and `m2.phy01.pattern_adjudication` required; no M1-B geometry dependency |
| `sd05.content.equation.v1` | Content | `Equation` | `equation_candidate / relation` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.definition.v1` | Content | `Definition` | `definition_candidate / relation` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.constraint.v1` | Content | `Constraint` | `constraint_candidate / relation` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.large_operator.v1` | Content | `LargeOperatorApplication` | `large_operator_candidate / calculus` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.content.nary.v1` | Content | `NaryExpression` | `nary_expression_candidate / sequences` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.expression.large_operator.v1` | Expression | `LargeOperatorApplication` | `large_operator_candidate / calculus` | `standard` | `—` | `large_operator_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.nary.v1` | Expression | `NaryExpression` | `nary_expression_candidate / sequences` | `standard` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.equation.equality.v1` | Equation | `Expression @equality Expression` | `binary_expression / relation` | `standard` | `—` | `equation` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.definition.assignment.v1` | Definition | `Expression @definition Expression` | `definition_candidate / relation` | `standard` | `—` | `definition` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.constraint.relation.v1` | Constraint | `Expression @constraint_relation Expression` | `constraint_candidate / relation` | `standard` | `—` | `constraint` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.sets_logic.relation.v1` | SetRelation | `Expression @set_relation Expression` | `set_relation_candidate / sets_logic` | `standard` | `—` | `relation` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.content.set_relation.v1` | Content | `SetRelation` | `set_relation_candidate / sets_logic` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.sets_logic.quantifier.v1` | QuantifiedExpression | `@quantifier Expression @relation Expression` | `quantifier_candidate / sets_logic` | `standard` | `production_aliases=sd05.sets_logic.quantifier.application.v1` | `quantified_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.content.quantifier.v1` | Content | `QuantifiedExpression` | `quantifier_candidate / sets_logic` | `standard` | `—` | — | — | `complete` | TRANSPARENT_WRAPPER |
| `sd05.geometry.angle_prefix.v1` | Primary | `@angle_prefix Expression` | `angle_prefix_candidate / geometry` | `standard` | `—` | `expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.nary.sequence.v1` | NaryExpression | `@number @comma @number @comma @number` | `nary_expression_candidate / sequences` | `standard` | `structural_prerequisite=sd07.sequence_structure` | `nary_expression` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.expression.nary.pair.v1` | NaryExpression | `@number @comma @number` | `nary_expression_candidate / sequences` | `standard` | `structural_prerequisite=sd07.sequence_structure` | `nary_expression` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.system.comma_separated_relations.unbraced.v1` | SystemCandidate | `Relation @comma Relation` | `system_candidate / systems` | `standard` | `structural_prerequisite=sd07.system_membership; production_aliases=sd05.system.comma_separated_relations.unbraced.evidence.contract.v1` | `system` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.operator.large.v1` | LargeOperatorApplication | `@integral @lower_marker Expression @upper_marker Expression` | `large_operator_candidate / calculus` | `large_operator_as_function` | `structural_prerequisite=sd06.sd07.operator_limits` | `integral_application` | — | `partial_candidate` | CONDITIONAL_COMPONENT |
| `sd05.operator.application.v1` | LargeOperatorApplication | `@large_operator @lower_marker @open_brace Relation @close_brace @upper_marker Expression Expression` | `large_operator_application_candidate / calculus` | `large_operator_as_function` | `structural_prerequisite=sd06.sd07.operator_limits` | `large_operator_application` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.operator.application.simple.v1` | LargeOperatorApplication | `@large_operator Expression` | `large_operator_application_candidate / calculus` | `large_operator_as_function` | `—` | `large_operator_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.quantity.unit_operation.v1` | UnitExpression | `UnitExpression @division UnitExpression` | `unit_quotient_candidate / quantities_units` | `unit_vocabulary` | `—` | `unit_expression` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.charge_candidate.v1` | ChemicalFormula | `ChemicalFormula @charge_script` | `chemical_charge_candidate / chemical_formula` | `chemical_symbols` | `structural_prerequisite=sd06.chemical_charge_attachment` | `chemical_species` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.chemistry.isotope_prefix.v1` | ChemicalFormula | `@isotope_prefix ChemicalFormula` | `chemical_isotope_candidate / chemical_formula` | `chemical_symbols` | `structural_prerequisite=sd06.chemical_isotope_attachment` | `chemical_species` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.chemistry.phase_marker.v1` | ChemicalFormula | `ChemicalFormula @open_paren @phase_marker @close_paren` | `chemical_phase_candidate / chemical_formula` | `chemical_symbols` | `production_aliases=sd05.chemistry.reaction_side.phase.v1` | `chemical_species` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.chemistry.stoichiometric_coefficient.v1` | ChemicalFormula | `@stoichiometric_coefficient ChemicalFormula` | `stoichiometric_coefficient_candidate / chemical_formula` | `chemical_symbols` | `production_aliases=sd05.chemistry.reaction_side.coefficient.v1` | `chemical_species` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.chemistry.formula_composition.unpositioned.v1` | ChemicalFormula | `ChemicalFormula @number ChemicalFormula` | `chemical_formula_composition_candidate / chemical_formula` | `chemical_symbols` | `structural_prerequisite=sd06.chemical_atom_count_attachment` | `chemical_formula` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.chemistry.formula_composition.unpositioned_suffix.v1` | ChemicalFormula | `ChemicalFormula @number` | `chemical_formula_composition_candidate / chemical_formula` | `chemical_symbols` | `structural_prerequisite=sd06.chemical_atom_count_attachment` | `chemical_formula` | — | `complete` | CONDITIONAL_ROOT |
| `sd05.calculus.differential_atom.v1` | DifferentialAtom | `@differential` | `differential_term_candidate / calculus_differential` | `differential_terms` | `—` | — | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.calculus.differential_term.v1` | DifferentialTerm | `Expression DifferentialAtom` | `differential_term_candidate / calculus` | `differential_terms` | `—` | `differential_term` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.calculus.derivative_ratio.expanded.v1` | CalculusPrimary | `@identifier @division @identifier @identifier` | `derivative_operator_candidate / calculus` | `differential_terms` | `production_aliases=sd05.calculus.derivative_ratio.expanded.v3` | `differential_term` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.function_power.script.v1` | Primary | `@function_name @script @identifier_adjacent` | `function_power_application_candidate / functions` | `function_power_parenthesis` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.function_power.spaced.v1` | Primary | `@function_name @script Primary` | `function_power_application_candidate / functions` | `function_power_parenthesis` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.function.large_operator.application.v1` | LargeOperatorApplication | `@large_operator @open_paren ArgumentList @close_paren` | `large_operator_candidate / functions` | `large_operator_as_function` | `—` | `large_operator_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.function.argument_list.single.v1` | ArgumentList | `Expression` | `argument_list_candidate / functions` | `standard` | `—` | `component_list` | `function_argument_list` | `complete` | STRUCTURAL_COMPONENT |
| `sd05.function.argument_list.pair.v1` | ArgumentList | `Expression @comma Expression` | `argument_list_candidate / functions` | `standard` | `—` | `component_list` | `function_argument_list` | `complete` | STRUCTURAL_COMPONENT |
| `sd05.function.argument_list.nary.v1` | ArgumentList | `ArgumentList @comma Expression` | `argument_list_candidate / functions` | `standard` | `—` | `component_list` | `function_argument_list` | `complete` | STRUCTURAL_COMPONENT |
| `sd05.chemistry.reaction_side.species_coefficient.v1` | ReactionSide | `@stoichiometric_coefficient ChemicalFormula` | `chemical_reaction_side_candidate / chemical_reaction` | `chemical_symbols` | `—` | `chemical_species` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.expression.function_power.script_argument.v1` | Primary | `@function_name @script Expression` | `function_power_application_candidate / functions` | `function_power_parenthesis` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.sequence.parenthesized_ellipsis.v1` | SequenceCandidate | `@open_paren Expression @comma Expression @comma @ellipsis @close_paren` | `sequence_candidate / sequences` | `standard` | `structural_prerequisite=sd07.sequence_structure` | `sequence` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.quantity.unit_juxtaposition.v1` | UnitExpression | `UnitExpression @unit_adjacent` | `unit_product_candidate / quantities_units` | `unit_vocabulary` | `—` | `unit_expression` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.quantity.unit_juxtaposition.spaced.v1` | UnitExpression | `UnitExpression @unit` | `unit_product_candidate / quantities_units` | `unit_vocabulary` | `—` | `unit_expression` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.calculus.derivative_ratio.differentials.v1` | CalculusPrimary | `@differential @division @differential` | `derivative_operator_candidate / calculus` | `differential_terms` | `—` | `differential_term` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.operator.large.postfix.v1` | LargeOperatorApplication | `Postfix @upper_marker Expression` | `large_operator_candidate / calculus` | `large_operator_as_function` | `structural_prerequisite=sd06.sd07.operator_limits` | `large_operator_application` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.expression.adjacent.grouped.v1` | AdjacentPrimary | `@open_paren_adjacent Expression @close_paren` | `grouped_expression / grouping` | `standard` | `—` | `fence` | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.function.application.adjacent.v1` | Primary | `@function_name @identifier_adjacent` | `function_application / functions` | `standard` | `—` | `function_application` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.primary.integral_operator.v1` | Primary | `@integral` | `large_operator_candidate / calculus` | `large_operator_as_function` | `—` | — | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.primary.large_operator.v1` | Primary | `@large_operator` | `large_operator_candidate / calculus` | `large_operator_as_function` | `—` | — | — | `complete` | STRUCTURAL_COMPONENT |
| `sd05.expression.multiplicative.division.single_letter_product.v1` | Multiplicative | `Power @division Power @identifier_adjacent_split` | `binary_expression / algebra` | `single_letter_product_after_division` | `—` | `nary_expression` | — | `complete` | STRUCTURAL_ROOT |
| `sd05.array.entry_tail.single.v1` | `ArrayEntryTail` | `Expression` | `array_entry_candidate / matrices_arrays` | `standard` | — | `component_list` | `array_entry_list` | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.array.entry_tail.append.v1` | `ArrayEntryTail` | `ArrayEntryTail @comma Expression` | `array_entry_candidate / matrices_arrays` | `standard` | — | `component_list` | `array_entry_list` | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.array.separated_entries.recursive.v1` | `ArrayCandidate` | `@open_paren Expression @comma ArrayEntryTail @close_paren` | `tuple_or_array_candidate / matrices_arrays` | `standard` | `structural_prerequisite=sd07.array_membership` | `array` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.array.separated_entries.bracket_recursive.v1` | `ArrayCandidate` | `@open_bracket Expression @comma ArrayEntryTail @close_bracket` | `tuple_or_array_candidate / matrices_arrays` | `standard` | `structural_prerequisite=sd07.array_membership` | `array` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.system.relation_tail.single.v1` | `SystemRelationTail` | `Relation` | `system_relation_candidate / systems` | `standard` | — | `component_list` | `system_relation_list` | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.system.relation_tail.append.v1` | `SystemRelationTail` | `SystemRelationTail @comma Relation` | `system_relation_candidate / systems` | `standard` | — | `component_list` | `system_relation_list` | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.system.comma_separated_relations.recursive.v1` | `SystemCandidate` | `@open_brace Relation @comma SystemRelationTail @close_brace` | `system_candidate / systems` | `standard` | `structural_prerequisite=sd07.system_membership` | `system` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.system.comma_separated_relations.unbraced_recursive.v1` | `SystemCandidate` | `Relation @comma SystemRelationTail` | `system_candidate / systems` | `standard` | `structural_prerequisite=sd07.system_membership` | `system` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.script_operand.unicode.v1` | `ScriptOperand` | `@script` | `script_operand_candidate / scripts` | `standard` | — | — | — | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.script_operand.superscript.v1` | `ScriptOperand` | `@upper_marker Postfix` | `script_operand_candidate / scripts` | `standard` | — | — | — | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.script_operand.subscript.v1` | `ScriptOperand` | `@lower_marker Postfix` | `script_operand_candidate / scripts` | `standard` | — | — | — | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.script_operand.superscript.braced.v1` | `ScriptOperand` | `@upper_marker @open_brace Expression @close_brace` | `script_operand_candidate / scripts` | `standard` | — | — | — | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.script_operand.subscript.braced.v1` | `ScriptOperand` | `@lower_marker @open_brace Expression @close_brace` | `script_operand_candidate / scripts` | `standard` | — | — | — | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.script_operand_list.single.v1` | `ScriptOperandList` | `ScriptOperand` | `script_operand_list_candidate / scripts` | `standard` | — | `component_list` | `script_operand_list or prescript_operand_list` | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.script_operand_list.recursive.v1` | `ScriptOperandList` | `ScriptOperandList ScriptOperand` | `script_operand_list_candidate / scripts` | `standard` | — | `component_list` | `script_operand_list or prescript_operand_list` | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.expression.script_attachment.postfix_list.v1` | `Postfix` | `Primary ScriptOperandList` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=post` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.expression.script_attachment.prescript_list.v1` | `Postfix` | `ScriptOperandList Primary` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=pre` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.expression.script_attachment.both_lists.v1` | `Postfix` | `ScriptOperandList Primary ScriptOperandList` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=both` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.expression.script_attachment.unary_postfix_list.v1` | `Postfix` | `Unary ScriptOperandList` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=post` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.expression.script_attachment.unary_prescript_list.v1` | `Postfix` | `ScriptOperandList Unary` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=pre` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.expression.script_attachment.unary_both_lists.v1` | `Postfix` | `ScriptOperandList Unary ScriptOperandList` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=both` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.prescript.anchor.empty_group.v1` | `PrescriptAnchor` | `@open_brace @close_brace` | `prescript_anchor_candidate / scripts` | `standard` | — | — | — | `complete` | `STRUCTURAL_COMPONENT` |
| `sd05.expression.script_attachment.prescript_anchor.v1` | `Postfix` | `PrescriptAnchor ScriptOperandList Primary` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=pre` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |
| `sd05.expression.script_attachment.prescript_anchor_both.v1` | `Postfix` | `PrescriptAnchor ScriptOperandList Primary ScriptOperandList` | `scripted_expression_candidate / scripts` | `standard` | `structural_prerequisite=sd06.script_attachment; script_side=both` | `script_cluster` | — | `complete` | `CONDITIONAL_ROOT` |

**Role-only script parse components:** the five ScriptOperand productions are STRUCTURAL_COMPONENT entries with no standalone NotationStructureHypothesis. Their exact parse root is a role wrapper: the Unicode variant supplies one source-addressed token; superscript/subscript variants supply the exact nested Postfix or Expression child. The parent script_cluster hypothesis references that token or child hypothesis directly under the script_operand role; it must not create a duplicate expression or consume the same source twice. ScriptOperandList produces only a component_list hypothesis with component_list_kind=script_operand_list; it is not independently a mathematical expression. PrescriptAnchor.empty_group is a marker-only component: its brace tokens are assigned by the exact marker-role map and it creates no child hypothesis. These dispositions are intentional and covered by registry cardinality tests.

#### 6.5.2 Structural prerequisite validators — exact current inventory

A source audit found that the 150 current grammar productions carry only a subset of the structural prerequisite metadata needed by generalized math handling; `notation_candidates.py` copies present strings from the SPPF into `NotationCandidate.structural_prerequisites`. `notation_resolver.py`, `notation_relationships.py`, `notation_reconstruction.py` and `notation_claims.py` do not currently implement validators for these prerequisite IDs; claims code only propagates the strings. Therefore current prerequisite fields are declarative metadata, not proof that SD-06/SD-07 geometry has been satisfied. The table below is the **target prerequisite manifest**: add the specified missing attributes to existing productions and the 24 new structural productions (eight recursive array/system and sixteen script operand/list productions). Register production-declared prerequisites in `SD05ProductionAdmission`; register role-level validators in the same structural-prerequisite registry keyed by `(structure_kind, component_role)` rather than pretending they are grammar productions. Owner-adjudication gates such as `m2.phy01.pattern_adjudication` are conditional admission requirements, not geometric validators.

**Required metadata additions to existing grammar declarations (same production IDs; grammar version increments to 1.19):**
- Remove `sd05.expression.script_attachment.v1`, `.unary.v1` and `sd05.expression.subscript_candidate.v1`; the eight replacement postfix/prescript/both-list productions in 6.5.3.4 (including the two anchored prescript roots) each declare `("structural_prerequisite", "sd06.script_attachment")`. The five `ScriptOperand` productions and two `ScriptOperandList` productions are component-only and carry no attachment prerequisite themselves.
- Add `("structural_prerequisite", "sd07.radical_scope")` to `sd05.expression.radical.v1`. Keep the indexed-radical production's composite prerequisite and evaluate its two constituent validators independently.
- Change `sd05.chemistry.atom_count_subscript.v1` prerequisite to `sd06.script_attachment+sd06.chemical_atom_count_attachment`; both validators must pass independently, and the script policy must assign the operand to `subscript`.
- Add `("structural_prerequisite", "sd07.system_membership")` to the existing braced `sd05.system.comma_separated_relations.v1`; the unbraced production already declares it.
- Keep existing `sd06.script_attachment`, `sd06.chemical_*`, `sd06.sd07.operator_limits`, `sd07.array_membership` and `sd07.sequence_structure` metadata. Add `m2.phy01.pattern_adjudication` only to `sd05.physics_style.F_ma.v1` and `sd05.physics_style.v_squared_relation.v1`; the Content and broad quantity-relation wrappers inherit the exact rule's admission_state and must not override it. The registry is authoritative and must match the production attributes exactly after the version bump; duplicate or contradictory declarations fail grammar startup validation.

Implement the validators as pure functions in the existing `specialists/notation_resolver.py` and call them from the existing `resolve_notation_candidates` flow. Do not add separate SD06/SD07 pipeline stages or a second resolver.

| Prerequisite ID | Exact productions declaring it | Validator contract and required evidence |
|---|---|---|
| `sd06.chemical_group_multiplier_attachment` | `sd05.chemistry.formula_group.multiplier.v1` | FormulaGroup has a complete child formula and exact following numeric token; token belongs to same owner/formula scope; source order and bracket/group closure are valid. Return unknown if chemical family evidence is missing; never interpret arbitrary parenthesized math followed by a number as a chemical multiplier. |
| `sd06.script_attachment` | `sd05.expression.script_attachment.postfix_list.v1`, `.prescript_list.v1`, `.both_lists.v1`, `.unary_postfix_list.v1`, `.unary_prescript_list.v1`, `.unary_both_lists.v1`, `sd05.expression.script_attachment.prescript_anchor.v1`, `sd05.expression.script_attachment.prescript_anchor_both.v1`, `sd05.chemistry.atom_count_subscript.v1`, `sd05.expression.indexed_radical.v1` | One direct base reference and 1–64 source-addressed script operands (the 64 limit is the explicit resource cap in §6.5.3.4). The base reference is selected only by the production's exact role map: Primary/Unary child for script_cluster; ChemicalFormula child for atom_count_subscript; radical_sign marker for indexed_radical. Each operand is either a Unicode `@script` run or an explicit upper/lower marker plus a complete Postfix child when unbraced, or a complete Expression child enclosed by explicit brace markers when braced. The empty PrescriptAnchor is two delimiter-marker references, not an operand. Preserve exact token lineage and same canonical owner. The containing Postfix RHS list supplies `script_side` (`pre` or `post`) and the exact ordered RHS/source-token sequence supplies the base/list relation: post means base precedes the operand list; pre means operand list precedes base; both means the base is between the two lists. Require exact owner equality and a complete source-order relation in that direction; do not use provider index equality across RAWDICT/texttrace streams. Explicit `@upper_marker`/`@lower_marker` establishes `vertical_role` from the source token, recorded as marker role `script_upper_marker`/`script_lower_marker`; a UnicodeScriptDirectionEvidence record with direction=upper/lower establishes it under §6.5.3.7. These two cases need no numeric geometry threshold to establish vertical role. Generic `@script` alone has `vertical_role=unknown`; only a separately qualified geometry policy may classify it, and M1-B is currently deferred, so it remains unresolved in M2. For `script_cluster` roots only, map `(post, upper)` to `superscript`, `(post, lower)` to `subscript`, `(pre, upper)` to `prescript_superscript`, and `(pre, lower)` to `prescript_subscript`. Unknown or conflicting axes remain unresolved. Family-specific parent productions override those generic script-cluster labels: for `sd05.expression.indexed_radical.v1`, the ScriptOperand must be `upper` and precede the radical_sign marker, and its component role is `radical_index` (not `prescript_superscript`); otherwise the radical-index role is unknown. For `sd05.chemistry.atom_count_subscript.v1`, the ScriptOperand must be `lower` and follow the ChemicalFormula child, and its component role is `atom_count_script` (not generic `subscript`); otherwise atom-count attachment is unknown. Geometry may add measurements/evidence but cannot override explicit marker direction or Unicode role. A generic `@script`, raw nonzero offset or nearest-base result is insufficient. |
| `sd06.sd07.operator_limits` | `sd05.calculus.integral_bounds.v1`, `sd05.operator.large.v1`, `sd05.operator.application.v1`, `sd05.operator.large.postfix.v1` | Validate exactly the limit roles declared by the production's RHS role map; do not synthesize a missing lower/upper role. `integral_bounds` and `operator.large` are bounds components (lower+upper, no body); `operator.large.postfix` is an upper-only component; `operator.application` must bind its declared lower limit, body relation, upper limit and operator body. A complete integral application additionally requires the existing operator/body/differential child roles. Check operator-relative alignment, owner and scope; display/inline mode is unknown unless source evidence exists. A bounds-only/incomplete-body production remains a component hypothesis, not a complete integral. |
| `sd07.array_membership` | `sd05.array.separated_entries.v1`, `sd05.array.separated_entries.bracket.v1`, `sd05.array.separated_entries.recursive.v1`, `sd05.array.separated_entries.bracket_recursive.v1` | Exact opening/closing delimiters, separators, at least two complete entry parses, row/column membership hypotheses and common owner. For a matrix require at least two rows and two columns with equal cell count; preserve ragged arrays separately. Distinguish tuple from array/matrix; a two-item comma group alone is not matrix proof. |
| `sd07.radical_scope` | `sd05.expression.radical.v1`, `sd05.expression.indexed_radical.v1` | Radical sign, hook/vinculum and radicand are source-addressed components; the radicand is the complete scoped expression under the radical overbar/hook. Preserve alternatives when the vinculum does not uniquely identify the radicand extent; missing path geometry is unknown, not rejection. |
| `sd06.script_attachment+sd07.radical_scope` | `sd05.expression.indexed_radical.v1` | Both validators must return satisfied: index is a direct child of radical sign with the correct leading role, and radicand is the scoped expression under the radical vinculum/hook. Preserve unknown index or incomplete radicand; do not accept the concatenated prerequisite string as one opaque flag. |
| `sd07.sequence_structure` | `sd05.expression.nary.sequence.v1`, `sd05.expression.nary.pair.v1`, `sd05.sequence.parenthesized_ellipsis.v1` | Ordered term children with exact comma/ellipsis source markers, consistent owner/scope and complete term parses. Distinguish a mathematical sequence from prose/list punctuation; ellipsis role must be explicit. |
| `sd07.system_membership` | `sd05.system.comma_separated_relations.v1`, `sd05.system.comma_separated_relations.unbraced.v1`, `sd05.system.comma_separated_relations.recursive.v1`, `sd05.system.comma_separated_relations.unbraced_recursive.v1` | At least two complete relation children, common system scope and exact comma separators. Braced variants require exact matching brace markers; unbraced variants additionally require explicit system-scope evidence. A comma-separated pair of relations alone is not system membership. |
| `sd07.chemical_participant_separator` | `sd05.chemistry.reaction_side.composition.v1` | The `@participant_separator` terminal is a nonexclusive lexical alternative emitted for `+` alongside the generic `@additive` terminal; it becomes a semantic `participant_separator` only when it lies between two complete source-backed `ChemicalSpecies` children in the same `ReactionSide`, under a complete `ChemicalReaction` with one configured arrow and two sides. Require exact source order and disjoint species/charge leaves. Whitespace is not required. If either neighboring species is incomplete, if the plus token is also claimed by a charge attachment, or if the parent reaction scope is absent, return `unknown` and preserve generic addition/charge alternatives. The same glyph must never be assigned simultaneously as charge and separator. |
| `sd07.reaction_condition_attachment` | Geometry-seeded `reaction_condition` and `reaction_catalyst` component hypotheses attached to a `ChemicalReaction` parent; no linear grammar production is added because conditions/catalysts may be positioned above/below the arrow rather than in the source token sequence. | Require one exact source-backed `reaction_arrow` marker, one complete `ChemicalReaction` with exactly two source-backed `ReactionSide` children, same canonical owner and reaction scope, complete P2/P3 lineage for text components, non-overlap with reaction-side/coefficient/phase token leaves, and an arrow-relative region/coordinate frame. The candidate must be a complete existing `Expression`, `Quantity` or `ChemicalFormula` root or a source-addressed unresolved token group. Geometry/ownership evidence must identify the arrow scope without nearest-neighbor selection. If multiple arrows/conditions compete, the owner path is missing, or arrow-relative geometry is unqualified, return `unknown` and preserve all alternatives. This validator establishes component attachment only; it does not infer catalyst chemistry, temperature or reaction semantics from text alone. |
| `m2.phy01.pattern_adjudication` (owner gate, not an SD-06/SD-07 validator) | `sd05.physics_style.F_ma.v1`, `sd05.physics_style.v_squared_relation.v1` | Requires an explicit owner decision resolving the F=ma generic-only versus physics-style acceptance-matrix mismatch, exact pattern-rule definitions, source-bound human labels, negative controls and held-out qualification. Until then status is `unknown/deferred_owner_adjudication`; preserve generic equation roots and conditional PhysicsPattern candidates, but do not emit an accepted physics-style semantic label. This gate is independent of M1-B and must not consume its deferred 0.5 measurement.
| `sd06.chemical_charge_attachment` | `sd05.chemistry.charge_candidate.v1` | Charge token is a direct charge child of a chemically established formula/species, with source position/role evidence and no competing arithmetic operator interpretation silently removed. |
| `sd06.chemical_isotope_attachment` | `sd05.chemistry.isotope_prefix.v1` | Isotope prefix token is source-adjacent and role-bound to an element/formula child; preserve mass-number and element-symbol alternatives, validate chemical context. |
| `sd06.chemical_atom_count_attachment` | `sd05.chemistry.atom_count_subscript.v1`, `sd05.chemistry.formula_composition.unpositioned.v1`, `sd05.chemistry.formula_composition.unpositioned_suffix.v1` | A `ScriptOperand` child may attach to the preceding element/group as atom count only when its child parse is numeric, the family policy assigns lower-script, and chemical formula context plus explicit atom-count evidence is present. Preserve charge, isotope and stoichiometric-coefficient alternatives; unpositioned digits remain ambiguous between formula count and ordinary arithmetic. |

Each validator returns immutable `PrerequisiteEvaluation(prerequisite_id, status, evidence_ids, source_token_ids, reason_codes, policy_adjudication_ids)`, where status is `satisfied`, `unknown` or `violated`. `unknown` is not false and must preserve the candidate. A `CONDITIONAL_ROOT` is eligible for semantic resolution only when all its prerequisites are satisfied; if any are unknown, keep it as an unresolved/ambiguous candidate; if any are violated, record a rejected hypothesis with the contradictory evidence. A production with no prerequisite may still require ordinary family policy qualification before acceptance.

**Validator tests:** one positive, one hard negative and one missing-evidence/unknown case per prerequisite ID; source-address and owner tampering; mixed math/chemistry; nested radical and operator components; unbraced relation sequences; parser-only metadata with no corresponding geometry must remain unknown. Verify the candidate's prerequisite strings are preserved exactly from the SPPF and are never rewritten into satisfied status by the grammar materializer.

#### 6.5.3 Terminal vocabulary and geometry-only composite coverage

Verified in `notation_grammar.py::_sd05_terminal_kinds`: current terminal mapping includes number, identifier, unit, function name, chemical element/sequence, differential, Unicode script, charge script, isotope prefix, relation/equality/definition/constraint/set relation, angle, additive/multiplicative/division/power, upper/lower marker, prefix, parentheses/brackets/braces, comma, bar, phase marker, integral/large operator, radical, reaction arrow, set operator, nabla/vector operator, composition, ellipsis and quantifier.

The inspected mapper does **not** currently emit terminals for semicolon/matrix row separator, accent mark, overline/arrow accent, transpose, prescript, or an explicit matrix column/row boundary. The existing token builder groups RAWDICT characters by owner and provider line and calls `parse_notation_tokens(line_tokens)` for each line. Therefore a multi-line matrix/system cannot be made complete merely by adding a recursive comma production.

**Required implementation, without synthetic glyphs or a second parser:**
1. Extend same-line `ArrayCandidate` grammar with a nonempty recursive entry list using the existing `@comma` terminal. Keep parenthesis/bracket delimiters and existing two-entry productions as golden-equivalence aliases. This recognizes tuples/one-row arrays only; `sd07.array_membership` remains required before array semantics.
2. Build multi-row `matrix` hypotheses in the existing `NotationJointGraph`/ `NotationStructureHypothesis` from independently parsed row-member child roots and existing `RowHypothesis` evidence. Each row is an exact ordered list of child parse roots/tokens; require at least two rows and a consistent column count for rectangular matrices. Preserve ragged arrays as a separate array hypothesis, not a matrix. Row boundaries are geometry/layout hypotheses with P2 source lineage, not fake `@semicolon` tokens.
3. Keep `SystemCandidate` relation parsing family-specific. Extend the comma relation list recursively for braced same-line systems; for multi-line systems, parse each relation independently and create a system hypothesis from exact brace/scope/row-membership evidence. Unbraced comma-separated relations remain conditional on `sd07.system_membership`.
4. Fractions remain a joint geometry + lexical/grammar structure: generic division grammar stays intact, horizontal native vector rules produce geometry hypotheses. No dedicated fraction production is required for candidate generation; do not make a resolved fraction prerequisite for parsing numerator/denominator.
5. Radicals reuse `@radical` and `Radical` productions. Index and vinculum roles come from geometry/lexical evidence and the existing `sd06.script_attachment+sd07.radical_scope` validator. A missing vinculum does not erase the radical glyph or radicand hypothesis; it yields an unresolved/alternate assembly.
6. Accents remain geometry hypotheses until a source token has an explicit typed lexical edge. Add no generic `@accent` terminal merely because a stroke overlaps a glyph. If a native Unicode combining mark is present, preserve its lexical token and add an explicit accent role; vector-drawn hats/arrows/bars are native shape hypotheses with P2 drawing provenance.
7. Keep bars as ambiguous delimiter evidence: `|`, `∣` and `:` currently map to `bar`; they may participate in set-builder, absolute-value, determinant, bra-ket, conditional or other notation. The parser must preserve all matching grammar alternatives; geometry alone does not choose the semantic bar role.
8. Superscript caret `^` currently maps to both `power` and `upper_marker`; underscore maps to `lower_marker`; Unicode super/subscript characters map to generic `script`. Preserve these as distinct lexical/grammar alternatives. Do not infer a generic script role from the presence of `^ ` or `_` without the relevant grammar and geometric child relationship.

**Concrete composite acceptance fixtures:**
- One-row tuple `(a,b,c)`: one recursive ArrayCandidate with three ordered entry roots.
- 2×3 matrix: two row hypotheses, each with three entry roots, one matrix hypothesis. 
- Two independent triples on adjacent prose lines: no matrix hypothesis unless a common delimiter/scope and row membership evidence exists.
- Ragged 2×3/2×2 array: array hypothesis retained; matrix disposition unsupported/ambiguous, not padded.
- Two relation lines in a braced system: two relation child roots and one system hypothesis with brace source IDs.
- Two aligned equations without braces: remain separate relations unless `sd07.system_membership` evidence supports a system.
- `|x|`, `{x | x>0}`, `<u|v>`, determinant bars: preserve bar-role alternatives and require balanced scope/grammar.
- `\hat{x}` represented by a native vector path: accent-mark hypothesis with shape source IDs and base alternatives; no invented accent token.
- `x^T`: power/script and transpose alternatives remain unresolved unless domain/context evidence qualifies transpose.

##### 6.5.3.1 Exact recursive grammar additions for same-line arrays and systems

Add the following eight nonempty productions to `notation_earley.py`. They reuse the existing `@comma`, `@open_paren`, `@close_paren`, `@open_bracket`, `@close_bracket`, `@open_brace`, `@close_brace` and existing `Expression`/`Relation` nonterminals. No new lexical terminal is introduced.

```python
GrammarProduction(
    "sd05.array.entry_tail.single.v1",
    "ArrayEntryTail",
    ("Expression",),
    "array_entry_candidate",
    "matrices_arrays",
),
GrammarProduction(
    "sd05.array.entry_tail.append.v1",
    "ArrayEntryTail",
    ("ArrayEntryTail", "@comma", "Expression"),
    "array_entry_candidate",
    "matrices_arrays",
),
GrammarProduction(
    "sd05.array.separated_entries.recursive.v1",
    "ArrayCandidate",
    ("@open_paren", "Expression", "@comma", "ArrayEntryTail", "@close_paren"),
    "tuple_or_array_candidate",
    "matrices_arrays",
    attributes=(("structural_prerequisite", "sd07.array_membership"),),
),
GrammarProduction(
    "sd05.array.separated_entries.bracket_recursive.v1",
    "ArrayCandidate",
    ("@open_bracket", "Expression", "@comma", "ArrayEntryTail", "@close_bracket"),
    "tuple_or_array_candidate",
    "matrices_arrays",
    attributes=(("structural_prerequisite", "sd07.array_membership"),),
),
GrammarProduction(
    "sd05.system.relation_tail.single.v1",
    "SystemRelationTail",
    ("Relation",),
    "system_relation_candidate",
    "systems",
),
GrammarProduction(
    "sd05.system.relation_tail.append.v1",
    "SystemRelationTail",
    ("SystemRelationTail", "@comma", "Relation"),
    "system_relation_candidate",
    "systems",
),
GrammarProduction(
    "sd05.system.comma_separated_relations.recursive.v1",
    "SystemCandidate",
    ("@open_brace", "Relation", "@comma", "SystemRelationTail", "@close_brace"),
    "system_candidate",
    "systems",
    attributes=(("structural_prerequisite", "sd07.system_membership"),),
),
GrammarProduction(
    "sd05.system.comma_separated_relations.unbraced_recursive.v1",
    "SystemCandidate",
    ("Relation", "@comma", "SystemRelationTail"),
    "system_candidate",
    "systems",
    attributes=(("structural_prerequisite", "sd07.system_membership"),),
)
```

The code block contains eight declarations (two base/append pairs plus two array and two system roots); register all eight IDs. The minimum cardinality is enforced by the root shape: one first Expression/Relation, one comma, and a nonempty tail. The recursive tail consumes a comma and another child, so it strictly grows the leaf set and cannot create a zero-progress cycle. The unbraced system still requires the `sd07.system_membership` validator. The braced system also declares `sd07.system_membership`; its validator checks exact brace tokens, relation children and owner scope.

**Migration:** retain the existing two-entry array and system production IDs during parity tests. For a two-entry expression, normalize both old and new parse trees through their RHS role maps into the same ordered direct `entry[0]`/`entry[1]` component list. Only after this role normalization, and only when exact source IDs/owner/scope match, merge them into one structural hypothesis while retaining both production IDs as provenance. Keep the distinct parse trees in internal reconstruction detail. For three or more entries, the new recursive production is the only complete grammar path. Add role maps: array root `entry[0]`, `entry_tail`; array tail base `entry[1]`, recursive tail `prior_entries`, `entry[i]`; system root `relation[0]`, `relation_tail`; system tail base `relation[1]`, recursive tail `prior_relations`, `relation[i]`. Marker terminals remain separate source references.

**Versioning and tests:** bump `specialists/notation_grammar.py::GRAMMAR_VERSION` from `sd05-compositional-1.18` to `sd05-compositional-1.19`; do not bump the Earley algorithm version unless parser implementation changes. Register all eight IDs in `SD05ProductionAdmission`; tail productions are `STRUCTURAL_COMPONENT`, array roots are `CONDITIONAL_ROOT`, braced and unbraced system roots are `CONDITIONAL_ROOT`. Add 2-, 3-, 20-entry arrays and systems, nested arrays, malformed separators, empty delimiters, ragged rows, and a 20,000-combination budget test. Ensure no epsilon RHS, deterministic parse alternatives, and no loss of old 2-entry production provenance.

**Normative structure-kind mapping for the eight added productions:** `sd05.array.entry_tail.single.v1` and `sd05.array.entry_tail.append.v1` map to `component_list/array_entry_list`; `sd05.array.separated_entries.recursive.v1` and `sd05.array.separated_entries.bracket_recursive.v1` map to `array`; `sd05.system.relation_tail.single.v1` and `sd05.system.relation_tail.append.v1` map to `component_list/system_relation_list`; `sd05.system.comma_separated_relations.recursive.v1` and `sd05.system.comma_separated_relations.unbraced_recursive.v1` map to `system`. Tail productions are component hypotheses; root productions are conditional roots. Their `SD05ProductionAdmission` entries declare the listed structure kind, component-list kind, exact RHS role map, and `completeness="complete"`.

##### 6.5.3.2 Multi-row matrix construction without synthetic row terminals

The current terminal inventory has no row separator or column separator. Do not add a synthetic `@row_separator` or treat whitespace/newline as a source glyph. Construct matrix candidates from existing `RowHypothesis`, `PageLayoutMap`, source-addressed `NotationToken` intervals and the fixed-point joint graph.

For each eligible `RowHypothesis`:
1. Require `owner_scope="single_owner"`, one canonical owner path for every member, one page and one coordinate space. Cross-owner rows remain page-layout context only.
2. Resolve member observations to exact ordered tokens through source-address IDs; sort by the line's writing direction and provider source order. Preserve all token IDs and exact gaps/bounds.
3. For a row with n ordered tokens, enumerate every contiguous partition into k≥2 candidate cells by choosing cut positions among the n−1 inter-token boundaries. Each cut is a candidate, not a semantic separator. Record the measured gap, source order, line/frame and region refs. Generate partitions lazily in lexicographic cut-index order; do not materialize the (2^{n-1}-1) partition set.
4. For each cell interval, issue a geometry-component parse request with role `array_entry`; use the exact token interval and existing Earley grammar. A cell with no complete parse remains an unresolved cell hypothesis, not an empty cell.
5. Group two or more ordered row hypotheses only when they share canonical owner/page/coordinate scope and are supported by existing region/row/column references. Preserve overlapping groupings as alternatives. Do not require identical page-region IDs.
6. Combine row partition alternatives only when every row has the same k cell slots. Create `matrix` hypotheses with direct row children; each row contains ordered `cell[r,c]` child hypotheses. Retain per-column x-interval overlap, center/edge displacement, row baseline spacing, enclosure evidence and LOS/blocked evidence as measurements, not hard numeric cutoffs.
7. The `sd07.array_membership` validator requires at least two rows, at least two cells per row, a consistent column count, complete source coverage of each cell, same owner and no duplicated direct token ownership. If row counts differ, retain a ragged `array` hypothesis and mark `matrix` unsupported/ambiguous; never pad missing cells.
8. A common enclosing delimiter is strong structural evidence but not mandatory for every native matrix. Without enclosure, a matrix remains a candidate until independent row/column membership evidence and a qualified policy establish the structure. Two aligned equations are not automatically a matrix.

**Bound:** count every cut-set partition, row-group combination and cell parse request before construction against the existing page-level geometry comparison, structural tuple and 128-request budgets. If a limit is reached, retain emitted matrix/array hypotheses, record the frontier, and prohibit unique acceptance. The worst-case partition count is exponential; no unbounded Cartesian product is allowed.

**Worked 2×3 example:** row 1 tokens `a b c`, row 2 tokens `d e f`. Enumerate row-1 cuts `{1}`, `{2}`, `{1,2}` and row-2 cuts the same way. Pair only equal cell counts:
- `{1,2}` + `{1,2}` yields 3 columns and six cell parse requests.
- `{1}` + `{1}` yields 2 columns and four cell parse requests.
- `{2}` + `{2}` yields 2 columns and four cell parse requests.
All three are retained until column alignment, delimiter, grammar and semantic evidence adjudicate them. If the request budget permits only five requests, the 2×3 candidate is incomplete and cannot be selected as unique.

##### 6.5.3.3 Generalize existing RowHypothesis from page-y to writing-frame normal intervals

The current `RowIntervalGroup(top,bottom)`, `RowPairMeasurement(vertical_overlap,vertical_gap)` and `RowHypothesis` are explicitly page-y based. Reusing them unchanged would make matrix/row grouping incorrect for vertical, rotated, sheared or anisotropically scaled writing. Extend the existing models and `_row_hypotheses_for_group`; do not create a second row detector.

**Replace the page-y-only contracts:**
- `RowIntervalGroup`: `group_id`, `writing_frame_id`, `normal_min`, `normal_max`, sorted `member_observation_ids`.
- `RowPairMeasurement`: ordered interval-group IDs, `normal_overlap`, `normal_gap`; require overlap >0 and gap=0 for members of the same row clique.
- `RowHypothesis`: add `writing_frame_id`, `writing_mode`, normalized `line_direction`, `normal_direction`, `normal_interval`, `block_progression_direction` (known/unknown), and retain existing owner scope, members, interval groups, pairwise measurements and ambiguity status. Bump relationship rule version; no page-y compatibility fields.

**Frame construction:**
1. Require a finite nonzero RAWDICT line direction `d=(dx,dy)`; normalize it. For `wmode=0`, d is the horizontal/line progression axis; for `wmode=1`, d is the vertical/line progression axis. Do not hardcode page-y as the normal.
2. Derive a common local basis from all eligible ordinary-text glyph quads in the same owner/region/coordinate scope, not from one reference glyph or the largest-font cohort. For each quad, calculate along and normal edge vectors; sign-align the along vector to the RAWDICT line direction and the normal vector to the writing-mode normal. Compute componentwise robust medians for both vectors and record every source observation ID, per-quad residual, median/MAD and basis digest. Use the resulting matrix only when finite, nondegenerate and it has a useful propagated numeric-error interval under §6.7.4. If residuals are multimodal or inconsistent, mark the frame unavailable/ambiguous; do not select a convenient glyph. Transform every glyph-quad corner through the inverse common basis; the second local coordinate is the row-normal coordinate. The frame preserves a common nonsingular transform only when the recovered quads actually preserve it.
3. If no valid common quad basis exists, use `n=(-d_y,d_x)` only as a `frame_capability="direction_only"` fallback. Direction-only intervals may generate candidate row hypotheses, but they are not affine-qualified and cannot establish matrix membership under an unknown shear/anisotropic transform. Because v6 has no complete transform chain, do not infer that such transforms are absent.
4. Build `writing_frame_id` from page, coordinate space, writing mode, normalized d, selected reference observation/basis digest, frame capability and exact owner/region identity. Compare direction/basis vectors using only floating-point numerical tolerance from 5.5.8; do not merge visibly different line orientations using an empirical angle cutoff.
5. Project every glyph quad (or bounds fallback for direction-only evidence) into the selected frame and compute its normal interval. Group observations with positive normal-interval overlap into the existing maximal-clique row hypotheses. Preserve all maximal cliques; a glyph may participate in multiple competing row hypotheses. A missing line direction, invalid basis or degenerate interval is unavailable and cannot create a qualified row.
4. Compute each row's normal interval from the union of its member intervals. Sort members within a row along d and source order. Derive block progression from an explicit `PageLayoutMap` region/traversal relation when present. If it is absent, retain both possible row orders and mark progression unknown; do not assume top-to-bottom or left-to-right.
5. Group rows into matrix candidates only when writing-frame IDs, owner, page and coordinate space match. For horizontal writing the normal axis naturally corresponds to page vertical; for vertical writing it corresponds to page horizontal. Rotated writing uses the actual n vector.

**Regression tests:** retain every existing horizontal page-y row test with identical membership; add 90° rotation and vertical-writing metamorphic fixtures, arbitrary rotation/shear of the same source, mixed writing modes, missing line direction, overlapping alternative row cliques, reversed/unknown block progression and cross-owner rows. The same source transformed by a common nonsingular affine transform must produce the same row/cell membership when the derived quads preserve that common transform and the shared local basis remains numerically usable. If the provider-derived quads do not preserve it, or the basis/error interval is unavailable, mark the frame unavailable for affine qualification; direction-only/page-y fallback may retain candidates but must not claim affine invariance.

##### 6.5.3.4 Recursive script operands, explicit markers and prescript grammar

Verified limitation: `build_notation_candidate_set` groups contiguous characters only while character class, source address and source index remain contiguous. A Unicode script run in one provider span becomes one `NotationToken`; separate script runs in separate spans/addresses become separate `@script` tokens. Current `Postfix -> Primary @script` and `Postfix -> Unary @script` productions accept only one run and have no pre-script production. The current `Postfix -> Primary @lower_marker Expression` accepts one explicit lower marker only. The current power grammar also interprets `^ ` as exponentiation. Geometry may find multiple script runs, but the grammar cannot represent a general pre/post script cluster.

Replace the three current productions `sd05.expression.script_attachment.v1`, `sd05.expression.script_attachment.unary.v1` and `sd05.expression.subscript_candidate.v1` with these sixteen nonempty productions (no epsilon):
```python
GrammarProduction("sd05.script_operand.unicode.v1", "ScriptOperand",
                  ("@script",), "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.superscript.v1", "ScriptOperand",
                  ("@upper_marker", "Postfix"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.subscript.v1", "ScriptOperand",
                  ("@lower_marker", "Postfix"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.superscript.braced.v1", "ScriptOperand",
                  ("@upper_marker", "@open_brace", "Expression", "@close_brace"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.subscript.braced.v1", "ScriptOperand",
                  ("@lower_marker", "@open_brace", "Expression", "@close_brace"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand_list.single.v1", "ScriptOperandList",
                  ("ScriptOperand",), "script_operand_list_candidate", "scripts"),
GrammarProduction("sd05.script_operand_list.recursive.v1", "ScriptOperandList",
                  ("ScriptOperandList", "ScriptOperand"),
                  "script_operand_list_candidate", "scripts"),
GrammarProduction("sd05.expression.script_attachment.postfix_list.v1", "Postfix",
                  ("Primary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "post"))),
GrammarProduction("sd05.expression.script_attachment.prescript_list.v1", "Postfix",
                  ("ScriptOperandList", "Primary"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "pre"))),
GrammarProduction("sd05.expression.script_attachment.both_lists.v1", "Postfix",
                  ("ScriptOperandList", "Primary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "both"))),
GrammarProduction("sd05.expression.script_attachment.unary_postfix_list.v1", "Postfix",
                  ("Unary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "post"))),
GrammarProduction("sd05.expression.script_attachment.unary_prescript_list.v1", "Postfix",
                  ("ScriptOperandList", "Unary"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "pre"))),
GrammarProduction("sd05.expression.script_attachment.unary_both_lists.v1", "Postfix",
                  ("ScriptOperandList", "Unary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "both"))),
GrammarProduction("sd05.prescript.anchor.empty_group.v1", "PrescriptAnchor",
                  ("@open_brace", "@close_brace"),
                  "prescript_anchor_candidate", "scripts"),
GrammarProduction("sd05.expression.script_attachment.prescript_anchor.v1", "Postfix",
                  ("PrescriptAnchor", "ScriptOperandList", "Primary"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "pre"))),
GrammarProduction("sd05.expression.script_attachment.prescript_anchor_both.v1", "Postfix",
                  ("PrescriptAnchor", "ScriptOperandList", "Primary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "both"))),
```

`ScriptOperand` is `STRUCTURAL_COMPONENT`, allowed only for `script_operand`. Its role map is:
- Unicode: one source-addressed `@script` token.
- Explicit unbraced upper/lower: one marker (`script_upper_marker`/`script_lower_marker`) plus one Postfix child.
- Explicit braced upper/lower: one marker, one Expression child and exact `delimiter_open`/`delimiter_close` marker references.
`ScriptOperandList` is `STRUCTURAL_COMPONENT`, allowed only for `script_operand_list` or `prescript_operand_list`; each recursive extension adds one additional ScriptOperand. `PrescriptAnchor` is `STRUCTURAL_COMPONENT`, allowed only for `prescript_anchor`; its two RHS terminals are delimiter marker references and it has no operand child. The eight Postfix productions are `CONDITIONAL_ROOT` and require `sd06.script_attachment`. Their exact RHS role maps are:
- postfix: `script_base`, `script_operand_list`;
- prescript: `prescript_operand_list`, `script_base`;
- both: `prescript_operand_list`, `script_base`, `script_operand_list`;
- anchored prescript: `prescript_anchor`, `prescript_operand_list`, `script_base`;
- anchored both: `prescript_anchor`, `prescript_operand_list`, `script_base`, `script_operand_list`.
Unary variants use the same role maps with `Unary` as the base nonterminal.

Update `sd05.expression.indexed_radical.v1` RHS from `@script @radical Expression` to `ScriptOperand @radical Expression`; keep its composite `sd06.script_attachment+sd07.radical_scope` prerequisite and map `radical_index`, radical marker, `radicand`. Update `sd05.chemistry.atom_count_subscript.v1` RHS from `ChemicalFormula @script` to `ChemicalFormula ScriptOperand`; keep chemical-context and script-attachment prerequisites and require the family policy to assign the operand to `subscript`, not `superscript`. These two existing IDs remain but their RHS changes under grammar version 1.19.

Flatten each admitted operand list into ordered direct `script_operand` component references; preserve original token/source IDs and list production provenance. Request a nested parse for an explicit script operand only when its Postfix child (unbraced) or Expression child (braced) has multiple tokens or the parent role requests it. Determine script_side from the containing Postfix RHS list; determine vertical_role from explicit marker first, exact homogeneous Unicode role second, and qualified geometry policy third. Map the pair to superscript, subscript, prescript_superscript or prescript_subscript. A generic script_character_candidate, modifier letter or conflicting signal remains role-unknown; unresolved assignments remain generic script_operand alternatives. A `script_cluster` hypothesis has exactly one base and 1–64 script operands (`MAX_SCRIPT_OPERANDS_PER_CLUSTER=64`, a resource cap). More than 64 produces an incomplete enumeration report; never truncate. At most one operand may be assigned to each semantic role in a single flat cluster; multiple operands assigned to the same role must be represented as nested/competing hypotheses, not silently merged.

The existing power productions remain a competing arithmetic interpretation of ^; do not suppress either parse. **Unbraced scope is one postfix atom, not an unrestricted Expression.** The two unbraced ScriptOperand productions therefore consume Postfix; only the braced variants consume a full Expression between explicit brace terminals. This prevents x_i^j+k from silently absorbing +k into the subscript and preserves nested forms such as x_{i_j} through the braced expression. The recursive grammar consumes source tokens on every cycle; no epsilon production is introduced.

The literal TeX-style prescript example {}^{a}_{b}X begins with an empty brace group. The current 16-production proposal could not parse that source because it had no empty-group anchor. The 16 nonempty productions shown above include the nonempty PrescriptAnchor production and the two anchored Postfix productions. PrescriptAnchor consumes the two real brace tokens; it is not an empty/epsilon production and creates no synthetic token. Its role map contains exactly delimiter_open and delimiter_close marker references and no operand token. The new script grammar therefore contains **16 productions**; the count is five ScriptOperand productions, two ScriptOperandList productions, six script-attachment Postfix productions, one PrescriptAnchor production and two anchored Postfix productions.

The resolver joins explicit-marker and Unicode-run evidence into the same script_cluster without consuming a source token twice. A literal ^/** token is an upper-marker source reference and _ is a lower-marker source reference; this establishes the syntactic requested role, not by itself the physical base attachment. The attachment still requires the existing sd06.script_attachment prerequisite unless a separately approved and independently qualified textual-convention rule explicitly discharges it. A Unicode @script run has no explicit upper/lower marker and remains role-neutral until SD-06 geometry and the qualified family policy distinguish it. The native superscript flag remains corroboration only. For x_i^j, the base x is owned once; i and j are separate direct script operands. For {}^{a}_{b}X^{c}_{d}, the empty anchor is retained as two marker references, X is owned once, and a,b,c,d are four script operands with pre/post position hypotheses. If source order or geometry cannot distinguish assignments, retain alternatives and return ambiguous.
**Role resolution is a two-axis mapping, not four mutually exclusive geometric classes.** The parent Postfix determines whether an operand list is pre-base or post-base. The operand marker/codepoint/geometry determines upper or lower. Thus a single prescript list may legally contain both an upper and a lower operand, as in {}^{a}_{b}X; the two operands map to prescript_superscript and prescript_subscript. A postscript list may similarly contain both superscript and subscript. The four-role cardinality rule applies to those combined roles, not to a single pre/post flag.

**Unicode role classification migration:** notation_candidates.py::_is_script_character currently accepts Unicode names containing SUPERSCRIPT, SUBSCRIPT or starting MODIFIER LETTER, but _lexical_alternatives emits only the generic script_character_candidate. Extend the existing lexical alternative kind set with unicode_superscript_candidate and unicode_subscript_candidate. Emit one of those only when every codepoint in the token has the same exact Unicode-name role (SUPERSCRIPT or SUBSCRIPT); otherwise emit only script_character_candidate. Keep MODIFIER LETTER in the generic candidate path. notation_grammar.py::_sd05_terminal_kinds maps all three alternatives to the same @script terminal; the lexical role remains attached to the source token for the resolver. Update _script_token_ids, _neutral_script_attachment_candidates and _interpretation_status to recognize all three kinds. Do not split or rewrite the original source token. Add tests for ², ⁺, ₓ, ₁, mixed ⁺₁, modifier-letter ʰ, and unknown script glyphs; only the homogeneous named Unicode cases receive a vertical role.

**Exact existing-code migration required by replacing the three production IDs:**

| Existing source/call site | Current behavior verified in the branch | Required atomic change |
|---|---|---|
| specialists/notation_earley.py::SD05_GRAMMAR_PRODUCTIONS | Declares the old postfix, unary-postfix and subscript productions; indexed radical and chemistry atom-count productions also consume raw @script. | Replace the three IDs with the 16-production set above; change indexed-radical RHS to ScriptOperand @radical Expression and atom-count RHS to ChemicalFormula ScriptOperand; keep their existing SD-06/SD-07 prerequisites. Update exact admission entries, child-role maps, transparent-wrapper registry, grammar version and production-count assertions in the same commit. |
| specialists/notation_grammar.py::_sd05_terminal_kinds | Already maps ^ and ** to both power and upper_marker, _ to lower_marker, and literal braces to open/close brace terminals. | Preserve these mappings; add exact lexical tests for each terminal and assert the same caret token can retain both arithmetic-power and script-marker alternatives. Do not synthesize marker tokens. |
| specialists/notation_resolver.py::_script_decisions | Filters recognized candidates using only the old postfix production ID or juxtaposition; it loops only over Unicode script-position observations. | Replace the old-ID test with the six postfix-list IDs plus the two anchored IDs. Resolve explicit marker references separately from Unicode script-position observations. Enumerate all neutral base groups before role assignment; a ScriptOperand component root alone is not a complete script attachment. Preserve an unresolved hypothesis when the parser root or SD-06 attachment evidence is absent; do not silently skip the script token. |
| specialists/notation_reconstruction.py::_interpretation_status | Detects script syntax using only the old postfix production ID (plus the physics v-squared special case), and identifies script tokens only by Unicode script-character lexical alternatives. | Recognize all new Postfix production IDs; derive explicit upper/lower marker references from the parse tree and retain Unicode script tokens separately. Emit script_position/geometry_attachment constraints per operand; explicit marker role does not imply accepted physical attachment. |
| specialists/notation_candidates.py::_GRAMMAR_SCRIPT and legacy _grammar_evidence helpers | The dead flat matcher inserts the old production ID while scanning Unicode script runs; production candidate construction actually calls parse_notation_tokens. | Do not retain a fabricated old production ID. Remove the unused flat matcher/helper chain if repository-wide caller search confirms no runtime caller; if a diagnostic pattern is still required, record it in NotationCandidate.pattern_labels (e.g. unicode_script_run_candidate) rather than grammar_production_ids. The Earley forest is the sole source of grammar production IDs. Replace any test of the legacy matcher with public-parser/forest tests. |
| GeometrySeededParseRequest and _geometry_seed_specs in specialists/notation_reconstruction.py | The model still permits generic roles source, target, base, script, numerator, denominator, row_member, attachment, component, evidence; generic relationship/page-geometry candidates currently seed source/target parse requests. | Replace generic roles with `structure_component_role: NotationStructureComponentRole` plus the exact registry-mapped `parse_component_role: ParseComponentRole`. Require `parent_hypothesis_id` and `parent_production_id`; `admission_context` is `geometry_component` or `operand_component`. Map script base/operand to `script_base`/`script_operand`, fraction operands to `fraction_numerator`/`fraction_denominator`, and all other families through the parent's explicit `parse_role_map`. Generic source/target adjacency and row-member evidence remain graph/layout context; they do not issue parser requests until a typed parent hypothesis assigns a role. Remove allow_single_atom_operands; use the request's explicit `admission_context`, both role enums and parent production ID; no boolean fallback. |


Remove the three old production IDs from `SD05ProductionAdmission`; do not retain compatibility productions. Add the sixteen new IDs and exact role maps. The target registry count becomes 171: 150 current minus three replaced script productions, plus eight recursive array/system productions and sixteen script productions. Update production inventory/admission tests and bump `specialists/notation_grammar.py::GRAMMAR_VERSION` to 1.19.

**Normative structure-kind mapping for the sixteen added productions:** the five `sd05.script_operand.*` productions and `sd05.prescript.anchor.empty_group.v1` are role-only components with `structure_kind=None` (the former project their token/child into the parent's `script_operand` role; the latter projects exactly two delimiter markers into `prescript_anchor`). The two `sd05.script_operand_list.*` productions map to `component_list` with allowed list kinds `script_operand_list` or `prescript_operand_list`; the containing Postfix RHS role selects which one is used. The anchored Postfix RHS maps the PrescriptAnchor child to a `prescript_anchor` role assignment with `component_kind="marker_bundle"`; its two terminal marker refs are `prescript_anchor_open` and `prescript_anchor_close`. All six `sd05.expression.script_attachment.*_list.v1` and both `sd05.expression.script_attachment.prescript_anchor*.v1` roots map to `script_cluster`. All eight Postfix roots are conditional roots with `sd06.script_attachment`; the operand/list/anchor productions are component-only. The existing indexed-radical and chemistry atom-count productions retain their current `radical` and `chemical_formula` structure kinds respectively, with their exact revised RHS role maps. These sixteen entries, plus the eight array/system entries, bring the admission registry to 171 IDs after removing the three superseded script IDs. The `PrescriptAnchor` component has `structure_kind=None` and `role_only_component=True`; its parent `prescript_anchor` role assignment has `component_kind="marker_bundle"` and references the two ordered marker refs, not a child hypothesis.

#### 6.5.3.5 Chemistry reaction conditions, current symbol registries and physics-pattern gate

**Reaction conditions/catalysts are geometry-attached components, not inline grammar terminals.** The current V1 grammar has ChemicalReaction/ReactionSide/reaction_arrow structure but no reaction-condition/catalyst attachment. Part 24 §27 requires those annotations to attach to the arrow only through SD-07 geometry/ownership evidence. Implement this by extending the existing NotationRelationshipGraph, GeometrySeededParseRequest, NotationStructureHypothesis and resolver:
- For each source-backed reaction-arrow marker, enumerate every same-owner candidate expression/quantity/formula in its upper/lower operator-relative region. Emit parser requests with component_role="reaction_condition" or "reaction_catalyst"; each request carries exact token IDs, P2 source-observation IDs, owner path, region ID, coordinate space, parent chemical-reaction hypothesis ID and policy digest.
- The parent chemical_reaction hypothesis has exactly two reaction_side child hypotheses and one reaction_arrow marker; zero or more condition/catalyst child hypotheses. Repeated roles use zero-based ordinals in source order. Each child has disjoint token leaves from the two reaction sides, coefficients and phase markers.
- Register sd07.reaction_condition_attachment as a role-level validator in the existing structural-prerequisite registry. It is not a prerequisite on every ChemicalReaction production because a reaction need not have a condition/catalyst. It is invoked only when either role is proposed. The validator requires exact arrow identity, same owner/reaction scope, source-bound text claims, arrow-relative region evidence, and no competing arrow/condition assignment. It returns unknown when owner/region/coordinate evidence is missing or multiple candidates compete. No nearest-arrow assignment.
- The participant-separator validator keeps the original plus token and its generic additive alternative; it does not require whitespace around the separator. The reaction-condition validator establishes only that a source component is attached to a reaction arrow. It does not infer the chemistry meaning of the text: Pt may be an element, variable or catalyst; heat may be prose or a condition. Preserve lexical/grammar alternatives and require the CHEM-01 source-bound human label before a semantic catalyst/condition label is emitted.
- The existing reaction-side composition production consumes the nonexclusive @participant_separator terminal alternative for +. The same token also retains its generic @additive alternative; only the role-level validator above admits the participant_separator marker. Compact and spaced forms are both supported when species/owner evidence is complete. A plus used as charge or mathematical addition remains an alternative.
- No new CFG production is added for an above/below annotation; the candidate condition itself is parsed by existing Expression, Quantity or ChemicalFormula roots. This preserves the source-token sequence and avoids synthetic terminals.

**The shared scientific-symbol and unit registries are already implemented in the current branch; do not create another registry.** pipeline/scientific_symbol_registry.py is data-only and currently declares SCIENTIFIC_SYMBOL_REGISTRY_VERSION="scientific-symbols-1.0", the exact 118 case-sensitive ELEMENT_SYMBOLS, the shared REACTION_ARROW_SYMBOLS tuple, UNIT_REGISTRY_VERSION="1.3", 21 LEGACY_UNIT_SYMBOLS, and 45 V1_UNIT_SYMBOLS including °C. Both notation_grammar.py and the existing legacy chemistry profile import the same element/arrow registry; V1 candidate generation imports the V1 unit set. The current notation_candidates.py::_character_class deliberately treats ° as letter-class so it stays with following C even when the PDF provider emits separate character observations; _lexical_alternatives("°C") emits a unit_candidate, and notation_grammar.py::_sd05_terminal_kinds maps it to @unit. The prior Part 24 missing-°C gap is therefore already addressed in this branch; no new production or registry version bump is needed.

Add/retain exact regression tests in the existing candidate/grammar tests:
- RAWDICT characters 2, 5, °, C become source-preserving tokens 25 and °C; the compound unit token references both original character observations and has unit_candidate.
- A provider that emits °C as one token yields the same unit interpretation and source coverage.
- C alone retains unit, identifier and chemical-element alternatives; it is not forced to a unit.
- 20 ° C with an actual whitespace observation is not merged into °C.
- °F remains unsupported/ambiguous; do not infer Fahrenheit or add unit conversion.
- Compact and spaced chemical participant separators (for example `NaCl+AgNO3` and `NaCl + AgNO3`) are both accepted only when complete species/arrow/reaction-side evidence exists; `a+b` remains generic addition, and the plus in `NH4+` remains a charge alternative, never a participant separator.
- Assert the registry version is 1.3, V1 unit count is 45, legacy unit count remains 21, element count is 118, and reaction-arrow vocabulary remains shared.

**Physics-style patterns are conditional candidate interpretations, not automatic domain labels.** Current source audit:
- notation_grammar.py::build_sd05_token_lattice accepts allow_physics_patterns=False; when enabled, it adds F=ma token roles for exact ("F","=","ma"), and a velocity template for ("v","²","=","u","²","+","2","as") only when script-position measurement status is qualified.
- notation_earley.py contains sd05.content.physics_style_pattern.v1, the broad sd05.physics_style.quantity_relation.v1: PhysicsPattern -> Relation wrapper, and the exact F_ma/v_squared_relation productions.
- Part 24 §28 records an unresolved PHY-01 mismatch: the current test expects F=ma to remain generic, while the family matrix proposes a physics-style interpretation. The owner must resolve this before a physics semantic label is accepted. M1-B also prohibits using its deferred 0.5 script measurement.

Required changes:
1. Remove `allow_physics_patterns` from `build_sd05_token_lattice`, `parse_notation_tokens_earley`, `parse_notation_tokens` and all callers. The lattice always emits conditional lexical alternatives for exact patterns; it does not decide the domain from owner element type or a caller boolean. These alternatives remain conditional through materialization and resolver admission.
2. Define a frozen, data-only `PhysicsPatternRule` tuple in the existing `notation_grammar.py` (no new module): `rule_id`, `production_id`, exact ordered token-text/lexical-role pattern, per-boundary source-adjacency policy, negative-control IDs, required condition IDs and `admission_state`. Initial entries are: `physics.quantity_relation.v1` (candidate_only pending source-bound human labels); `physics.vector_relation.v1` (deferred_m3 until vector decoration attachment is qualified); `physics.differential_relation.v1` (candidate_only pending independent labels); `physics.uncertainty_relation.v1` (candidate_only pending independent labels); `physics.fma.v1` and `physics.v2_u2_2as.v1` (deferred_owner_adjudication under PHY-01).

The rule table is exact and versioned; no other Relation is a physics-style candidate unless a new row is reviewed and tested:

| rule_id | production_id | Required complete source/grammar shape | Required evidence and exclusions | Initial admission_state |
|---|---|---|---|---|
| physics.quantity_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation with one complete Quantity parse root whose source interval exactly equals one complete relation-operand interval. | Quantity must contain a source-backed MeasuredValue/Number and UnitExpression; preserve the other operand and generic Relation. A Quantity merely nested somewhere below an operand is insufficient. | candidate_only |
| physics.vector_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation with one complete VectorExpression/VectorOperand root whose interval equals a complete relation-operand interval. | Require explicit vector/tensor source marker and M3-qualified decoration attachment. A bold font name, arrow-like nearby drawing or family label alone is insufficient. | deferred_m3 |
| physics.differential_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation with a complete DerivativeRatio/DifferentialTerm root occupying a complete relation-operand interval and a complete Quantity or VectorExpression on the other operand. | Require exact differential marker/operator source refs and SD-06/SD-07 operator-role prerequisites. A variable named d or a descendant calculus family label alone is insufficient. | candidate_only |
| physics.uncertainty_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation operand root is Quantity(MeasuredValue(Number, PlusMinus(Number)), UnitExpression). | PlusMinus must be attached to the measured value, unit to the complete measured value, and all leaves source-disjoint. An unrelated plus-minus glyph anywhere in the relation is insufficient. | candidate_only |
| physics.fma.v1 | sd05.physics_style.F_ma.v1 | Ordered lexical sequence F, =, ma with exact token source IDs; F and ma retain generic identifier alternatives. | Generic Equation/Relation remains complete. Do not infer ma=m×a or a physical law. Owner must resolve PHY-01 and approve matched negative controls. | deferred_owner_adjudication |
| physics.v2_u2_2as.v1 | sd05.physics_style.v_squared_relation.v1 | Ordered lexical sequence v, U+00B2 SUPERSCRIPT TWO, =, u, U+00B2 SUPERSCRIPT TWO, +, 2, as. | Both superscript roles derive from exact Unicode codepoints and source-order grammar, never M1-B geometry. Preserve as identifier versus a*s; ordinary raised ASCII 2 and caret syntax do not match. Owner must resolve PHY-01. | deferred_owner_adjudication |

A rule match creates a conditional candidate and provenance record; it does not assign physical meaning. The external `NotationArtifact` may expose an accepted `physics_style` label only after that rule's own admission state becomes `qualified`; until then it exposes only an unresolved/conditional alternative summary. The broad Relation wrapper must never promote an unrelated descendant family label into a PhysicsPattern.
3. F=ma matching may add nonexclusive physics_force_symbol/physics_ma_identifier lexical alternatives, but the complete generic Equation/Relation derivation must remain. The conditional PhysicsPattern candidate is unresolved until m2.phy01.pattern_adjudication is satisfied. Do not classify ma as mass×acceleration merely because it follows F.
4. The v² pattern may use exact Unicode superscript codepoint ² plus source-order grammar; remove the current script_position_measurement_status=="qualified" requirement. This does not close M1-B: the pattern remains a conditional candidate and cannot be semantically accepted until PHY-01 is adjudicated. Ordinary raised ASCII 2 does not satisfy the Unicode role. Preserve as as identifier versus a*s alternatives.
5. The broad sd05.physics_style.quantity_relation.v1 wrapper must not classify every Relation whose descendants carry quantities_units or vector_calculus. It may expose only a candidate matched by one of the exact PhysicsPatternRule records: a complete Quantity operand; explicit vector/tensor notation plus the M3 decoration prerequisite; a configured differential/operator relation with the required quantity/vector child; or a MeasuredValue with an attached plus-minus tolerance and unit. Family labels are evidence, not a classifier. F=ma and v²=u²+2as remain separately deferred under PHY-01.
6. The sd05.content.physics_style_pattern.v1, F_ma and v_squared_relation roots are CONDITIONAL_ROOT with m2.phy01.pattern_adjudication; the broad quantity-relation wrapper is conditional and cannot independently establish a document root.
7. Update the F=ma regression: preserve a complete generic equation; preserve a conditional physics-pattern alternative; assert no accepted physics semantic label. Update v² tests analogously. Negative controls include calculus-only relations containing units, ordinary variable products, v^2 caret syntax, prose containing F/ma, spaced a s, and unrelated plus-minus measurements.
8. Until owner adjudication and source-bound held-out labels exist, PhysicsPatternRule results remain candidate/unresolved; no physics-style label enters the external NotationArtifact as accepted semantics.

The target grammar count remains 171: this subsection adds no CFG productions. It adds two role-level chemistry/physics evidence paths and changes the admission status of existing physics productions.

#### 6.5.3.6 Native drawing-marker hypotheses without a shape recognizer

This is a bounded candidate generator inside the existing `build_notation_relationship_graph` / `resolve_notation_candidates` / `_geometry_seed_specs` path, not a new recognizer stage or pipeline. It makes native drawing evidence available to the generalized resolver without claiming that a line or curve has already been identified as a fraction bar, radical sign, radical vinculum or accent.

**Source observations and exact parent linkage:** enumerate only existing `SpatialObservation(kind="drawing_component")` records. The current producer stores `attributes["provider_component_kind"]`, optional `attributes["provider_component_points"]`, `bounds`, `coordinate_space`, `source_address_id`, and nested locator `("payload","items",component_index)`. Resolve the parent drawing/context observation by the same exact `source_address_id`; read stroke/fill/width/cap/join/dash/opacity/paint fields only from that exact parent observation. Do not join by drawing-list index across unrelated P2 records. Supported provider kinds are:
- `"l"`: exact two provider endpoints; a zero-length or malformed line is unavailable geometry, not a fabricated direction.
- `"c"`: exact four control points and `bounds_basis="control_point_envelope"`; the envelope is not a tight curve or exact curve intersection.
- `"re"`: provider rectangle bounds; preserve fill and stroke independently.
- `"qu"`: exact four ordered provider points after the G01 preservation change.
- Any other primitive: preserve the source observation and locator, but expose no shape-specific measurements.

The source observation and parent drawing observation remain separate. A drawing component is never rewritten, split, welded or assigned a synthetic P2 source address.

**Candidate construction and roles:**

1. The relationship-graph stage emits only source-neutral measurements. `NotationRelationshipCandidate(relationship_kind="owner_scoped_geometry_pair")` and the existing semantic-role measurement pairs require the same page, coordinate space and exact canonical owner scope; their candidate IDs bind ordered observation IDs and rule version. `PageGeometryCandidate(relationship_kind="drawing_text_scope_candidate")` from §6.2.1.5 is a separate exhaustive scope/blocker relation for unowned drawings: it never satisfies exact owner scope, never enters the marker-role hypothesis set and can never justify acceptance.
2. After `NotationCandidateSet` and the one P3 claim result exist, the resolver enumerates possible marker/structure hypotheses. A source-backed text glyph marker (for example lexical `√`, `+`, `−`) uses its exact token and P3 claim coverage. A drawing marker uses `source_token_id=None`, empty claim coverage, `consuming=False`, exact `source_observation_id`, `geometry_evidence_id` and owner/coordinate identity.
3. An eligible drawing component for marker-role generation must have `owner_attribution.status="attributed"`, a nonempty exact canonical `owner_path`, valid page/coordinate identity and supported primitive geometry. A region-derived unique/ambiguous owner candidate remains `unattributed`; it is excluded from marker-role generation and is handled only by the local blocker path in §§6.2.1.1–.5. For each eligible exact-owner drawing component, retain competing `fraction_bar`, `radical_sign`, `radical_vinculum` and `accent_mark` role hypotheses whenever the component has the minimum primitive evidence required for that role. Primitive kind is not a symbol classifier: the same horizontal line may remain fraction-bar, radical-vinculum, accent/overline, minus/underline, table-border and nonmath alternatives. Do not select one role by length, thickness, nearest text or font size.
4. A `fraction` hypothesis pairs one bar-role candidate with every same-owner, same-coordinate complete/partial Expression root or bounded token fallback on the positive and negative writing-frame normal sides. Numerator/denominator assignment is a role alternative; preserve both orientations if the source does not establish which side is numerator. The only geometric exclusion is an endpoint identity/scope mismatch or failure of the required opposite-side predicate; there is no minimum gap, overlap, length or aspect-ratio cutoff.
5. A `radical` hypothesis pairs a radical-sign role candidate with every same-owner radicand root/token interval and optional index candidate. A text radical token is stronger source evidence than a generic drawing path but does not suppress a competing drawing-sign hypothesis. A vinculum candidate is a separate optional marker reference. Do not infer a radical solely from a checkmark/V-shaped path; preserve it as an unresolved candidate until independent structure/grammar evidence supports the role.
6. An `accent` hypothesis pairs an accent-mark role candidate with every same-owner compatible token or complete/partial Expression root, including composite roots. Retain overlapping and nested bases. No nearest-base, maximum-distance, width-ratio or font-size cutoff is permitted. Accent subtype (hat, arrow, dot, tilde, overline, mean, conjugate, vector, derivative) remains unresolved unless separately source-supported; an `accent_mark` role alone does not determine mathematical meaning.
7. The same drawing observation may appear in multiple competing hypotheses. The role is local to that hypothesis; it does not consume or exclusively own the drawing source. Direct/recursive expression ownership is validated later by `_validate_structure_ownership`; marker reuse is governed by the structure-kind schema and interpretation, not a global source-token exclusivity map.

**Measurement contract:** retain exact provider points (including G01 ordered quadrilateral vertices), coordinate space, primitive kind, parent drawing style, line/control-point direction, target GlyphGeometryEvidence/ScriptPositionEvidence IDs and local writing-frame along/normal extents, signed endpoint offsets, endpoint gap, stroke width, path-length estimate (only when derivable from the primitive), fill/stroke distinction, paint sequence when available, bounds basis and all unavailable reasons. Every measurement has a unit/meaning label, source observation IDs and geometry rule version. A control-point envelope must never be used as exact curve area/length; absent transforms must never be represented as affine-correct stroke thickness. No missing feature is zero.

**Enumeration and failure:** count marker-role candidates and structure tuples against the shared `NotationEnumerationReport` limits from §5.6.2/§5.6.5; count before allocation. Iterate stable sorted observation/token/root IDs and never materialize a Cartesian product. Budget exhaustion is incomplete and prohibits unique acceptance; the source observation remains in P2/P3 accounting. No raster crop, OCR, image recognizer or external shape model is introduced.

**Qualification boundary:** this work qualifies candidate recall and provenance only. It does not qualify marker identity, family thresholds, fraction/radical/accent acceptance or semantic meaning. Until independent held-out labels and family-specific threshold adjudication are approved, all drawing-derived marker roles have `disposition="candidate"` or `"unresolved"`; they cannot be the sole reason an artifact is `recognized`. The existing native text-token grammar path may still recognize explicit source-backed markers when its own structural prerequisites are satisfied.

**Acceptance examples:** one horizontal line above a token must retain fraction/accent/radical-vinculum alternatives; one line between two expression roots must retain both numerator/denominator orientations until a qualified rule resolves them; a checkmark-like path beside a radical candidate remains unresolved; one wide overbar over `AB` retains both one-token and composite-base hypotheses; a table border near text cannot cross owner scope; a cubic with only control-point envelope cannot be treated as an exact radical vinculum; cap exhaustion returns incomplete with stable last key. Assert no shape path mutation, no fabricated source token, no semantic role selected from a single primitive kind and no unique recognition from an unqualified marker.

#### 6.5.3.7 Unicode script direction evidence — exact, non-normalizing

The current _is_script_character helper in notation_candidates.py classifies a token as script-like when unicodedata.name contains SUPERSCRIPT or SUBSCRIPT or begins MODIFIER LETTER. That is a lexical candidate test only; it does not distinguish upper/lower direction. Add immutable UnicodeScriptDirectionEvidence to notation_candidates.py and attach it to NotationToken for every script_character_candidate.

Fields: direction: Literal["upper","lower","mixed","unknown"]; codepoints: tuple[int,...] in source order; unicode_data_version: str from unicodedata.unidata_version; mapping_rule_id="unicode-script-direction/name-v1"; reason_codes: sorted unique tuple. Token ID remains based on exact RAWDICT source locator/text and excludes this derived field; candidate-set identity includes it.

Exact algorithm, no Unicode normalization:
1. Preserve the original token text and codepoint sequence exactly. Do not apply NFKC/NFKD, case folding, confusable mapping or compatibility decomposition.
2. For each codepoint, read unicodedata.name(codepoint, ""). If the name contains the exact substring "SUPERSCRIPT", classify that codepoint upper. Else if it contains "SUBSCRIPT", classify lower. Else classify unknown. In particular, "MODIFIER LETTER ..." is lexically script-like but direction unknown unless its Unicode name also explicitly contains SUPERSCRIPT or SUBSCRIPT.
3. If every codepoint is upper, token direction is upper. If every codepoint is lower, direction is lower. If at least one upper and one lower, direction is mixed. If any codepoint is unknown, direction is unknown, even if the remaining codepoints agree.
4. Empty text, non-script token or unsupported codepoint is unknown with a stable reason code. Do not infer direction from font, glyph ID, nonzero offset, visual appearance or family prior.
5. The helper is pure and versioned. Include unicode_data_version and mapping_rule_id in the evidence record and candidate-set digest. A Python/Unicode database upgrade therefore changes the derived evidence identity and requires the Unicode fixture suite to be rerun.

**Examples:** U+00B2 "²" and U+207F "ⁿ" → upper; U+2083 "₃" and U+2099 "ₙ" → lower; U+1D43 "ᵃ" (MODIFIER LETTER SMALL A) → unknown; "²₃" → mixed; a script run containing one unclassified modifier letter → unknown. No case is rewritten into an ordinary digit/letter.

**Resolver use:** explicit RHS @upper_marker/@lower_marker always controls vertical_role. Otherwise only direction=upper/lower may satisfy the Unicode vertical-role evidence for ScriptOperand. mixed/unknown never satisfies a required upper/lower role. For indexed radical, require upper; for chemical atom-count subscript, require lower. The parent production still supplies script_side and the direct child/base relation. If direction is unknown, retain the ScriptOperand and parent structure as unresolved; do not fall back to the current 0.5 grouping band. Geometry-derived direction remains separately gated by M1-B.

**Tests:** exhaustive codepoint tests over every codepoint accepted by the pinned Python Unicode database as a script character; explicit upper/lower/modifier/mixed/unassigned examples; Unicode database version in golden output; no normalized text changes; source token ID unchanged when only derived direction metadata changes; candidate-set ID changes when Unicode data version changes.

#### 6.5.4 RHS child-role map for semantic productions

The `SD05ProductionAdmission` registry must contain explicit maps for productions that can satisfy a structural prerequisite. Do not infer roles from `node_kind` or family labels alone. `rhs_child_role_map: tuple[(rhs_index, NotationStructureComponentRole, ordinal)]` maps nonterminal children; `rhs_child_component_kind_map: tuple[(rhs_index, Literal["child_hypothesis","role_only_projection","marker_bundle"])]` declares whether that child creates a hypothesis, projects its underlying token/child into the parent role, or projects an ordered marker bundle; `rhs_token_role_map: tuple[(rhs_index, NotationStructureComponentRole, ordinal)]` maps terminal operand tokens; `rhs_marker_role_map: tuple[(rhs_index, NotationMarkerRole)]` maps terminal marker evidence. Every RHS position is classified exactly once according to whether it is a nonterminal child, operand token or marker. `allowed_parse_component_roles` is a separate parser `ParseComponentRole` allow-list; `NotationStructureComponentRole` is used only in the RHS structural role maps. The tables below show exact RHS positions; a terminal marker never becomes a parse-root child. Every marker token retains its P2 observation/source-token IDs and P3 claim-coverage refs.

| Production ID / family | Ordered RHS structural role summary (exact child/token/marker maps below) | Admission notes |
|---|---|---|
| `sd05.script_operand.unicode.v1` | one `script_operand` token | Component-only; exact Unicode script run. |
| `sd05.script_operand.superscript.v1`, `.subscript.v1` | upper/lower marker reference plus `script_operand` Postfix child | Component-only; unbraced marker consumes exactly one postfix atom. |
| `sd05.script_operand.superscript.braced.v1`, `.subscript.braced.v1` | upper/lower marker, delimiter-open, `script_operand` Expression, delimiter-close | Component-only; braced marker consumes a full Expression; braces remain P2 source evidence. |
| `sd05.script_operand_list.single.v1` | one `script_operand` child | Component-only; one nonempty operand. |
| `sd05.script_operand_list.recursive.v1` | `prior_operands`, `script_operand` | Component-only; recursive extension adds one operand. |
| `sd05.expression.script_attachment.postfix_list.v1`, `.prescript_list.v1`, `.both_lists.v1`, `.unary_postfix_list.v1`, `.unary_prescript_list.v1`, `.unary_both_lists.v1` | Postfix: `script_base`, `script_operand_list`; prescript: `prescript_operand_list`, `script_base`; both: `prescript_operand_list`, `script_base`, `script_operand_list` | Conditional root; all require `sd06.script_attachment`; role assignment is family-policy evidence, not inferred from production order alone. |
| `sd05.expression.script_attachment.prescript_anchor.v1` | `prescript_anchor`, `prescript_operand_list`, `script_base` | Conditional root; requires `sd06.script_attachment`; anchor is syntax evidence only. |
| `sd05.expression.script_attachment.prescript_anchor_both.v1` | `prescript_anchor`, `prescript_operand_list`, `script_base`, `script_operand_list` | Conditional root; requires `sd06.script_attachment`; preserves both pre- and post-script operands. |
| `sd05.prescript.anchor.empty_group.v1` | `delimiter_open`, `delimiter_close` marker references | Structural component; consumes two actual brace terminals and no operand. |
| `sd05.expression.indexed_radical.v1` | Target RHS index 0 `ScriptOperand` child → `radical_index`; RHS index 1 `@radical` → `radical_sign` marker; RHS index 2 `Expression` child → `radicand` | §6.5.3.4 changes the current `@script` terminal to `ScriptOperand` under grammar 1.19. The index is a real child hypothesis; a multi-token/bracketed index is admitted only through the registered ScriptOperand productions. |
| `sd05.expression.radical.v1` | `radicand` (with `@radical` marker) | Radical sign is a marker observation; do not consume it as radicand text. |
| `sd05.array.separated_entries.v1`, `.bracket.v1` | `array_entry` ordinals 0,1 | Delimiter/comma markers are source evidence. Extend recursive list with `entry[i]`; array membership remains conditional. |
| `sd05.array.entry_tail.single.v1` | `array_entry` ordinal 1 | Nonempty base tail; component only. |
| `sd05.array.entry_tail.append.v1` | `array_entry_list` ordinal 0; `array_entry` appended ordinal | Recursive tail; consumes comma + one new Expression. |
| `sd05.array.separated_entries.recursive.v1`, `.bracket_recursive.v1` | `array_entry` ordinal 0; `array_entry_list` ordinal 1 | Conditional root; requires `sd07.array_membership`. |

| `sd05.system.comma_separated_relations.v1`, `.unbraced.v1` | `system_relation` ordinals 0,1 | Braces/comma are marker evidence. Recursive extension appends `relation[i]`; unbraced form requires system membership. |
| `sd05.system.relation_tail.single.v1` | `system_relation` ordinal 1 | Nonempty base tail; component only. |
| `sd05.system.relation_tail.append.v1` | `system_relation_list` ordinal 0; `system_relation` appended ordinal | Recursive tail; consumes comma + one new Relation. |
| `sd05.system.comma_separated_relations.recursive.v1`, `.unbraced_recursive.v1` | `system_relation` ordinal 0; `system_relation_list` ordinal 1 | Conditional root; both require `sd07.system_membership`. |

| `sd05.expression.nary.pair.v1`, `.sequence.v1` | `nary_term` ordinals 0,1 (and 2 for sequence) | Commas are marker evidence; sequence membership remains conditional. |
| `sd05.sequence.parenthesized_ellipsis.v1` | `sequence_term` ordinals 0,1 | Parentheses/comma/ellipsis are marker evidence; ellipsis must be a sequence marker, not arbitrary punctuation. |
| `sd05.calculus.integral_bounds.v1` | `lower_limit`, `upper_limit` | `@lower_marker` and `@upper_marker` are separate marker IDs. Component only; requires operator-limit validator. |
| `sd05.calculus.integral_application.v1` | `operator_glyph`, `operator_bounds`, `operator_body`, `differential` | All four are direct components. Body must be independently parsed; a bounds-only parse is not complete. |
| `sd05.calculus.integral_application.indefinite.v1`, `.open.v1` | `operator_glyph`, `operator_body`, `differential` | No bounds child; preserve open/indefinite distinction from grammar family/profile. |
| `sd05.operator.large.v1` | `operator_lower_limit`, `operator_upper_limit` | Component only; no body child in this production. |
| `sd05.operator.application.v1` | `operator_body_relation`, `operator_upper_limit`, `operator_body` | Map RHS Expression children by exact positions after `@upper_marker`: first is upper limit, second is body. Validate against golden fixtures before admitting as a complete operator. |
| `sd05.operator.application.simple.v1` | `operator_body` | Operator and argument are separate; no limits. |
| `sd05.operator.large.postfix.v1` | `operator_glyph`, `operator_upper_limit` | Component only; no lower limit/body implied. |
| `sd05.chemistry.atom_count_subscript.v1` | `chemical_formula`, `atom_count_script` (`ScriptOperand`) | Conditional root; requires chemical context and lower-script attachment evidence. |
| `sd05.chemistry.charge_candidate.v1` | `chemical_formula`, `charge_script` | Conditional root; preserve arithmetic operator alternative. |
| `sd05.chemistry.isotope_prefix.v1` | `chemical_formula` (marker role isotope_prefix) | Conditional root; isotope mass-number role must remain distinct from stoichiometric coefficient. |
| `sd05.chemistry.formula_group.multiplier.v1` | `formula_group`, `formula_group_multiplier` | Conditional component; group must be closed and multiplier source-adjacent. |
| `sd05.chemistry.formula_composition.unpositioned.v1`, `.unpositioned_suffix.v1` | `chemical_formula` ordinals 0,1; `atom_count_script` between them | Conditional root; preserve arithmetic interpretation and require chemical formula context. |
| `sd05.chemistry.reaction_arrow.v1` | `reaction_side` ordinals 0,1 | Arrow is marker evidence; sides are separate ordered components. |
| `sd05.chemistry.reaction_side.composition.v1` | `reaction_side` ordinal 0; `reaction_species` ordinal 1 | Component only; participant separator is marker evidence. |
| `sd05.function.application.v1`, `.ambiguous.v1`, `.adjacent.v1`, `.adjacent_factor.v1` | `function_name`; `function_argument` ordinal 0 or `function_argument_list` | Preserve function-name-vs-identifier alternatives; arguments are child parses. |
| `sd05.function.composition.v1` | `function_left`, `function_right` | Composition marker is separate evidence. |
| `sd05.relation.binary.v1`, `sd05.equation.equality.v1`, `sd05.definition.assignment.v1`, `sd05.constraint.relation.v1` | `relation_lhs`, `relation_rhs` | Relation/equality/definition/constraint marker is separate evidence; do not merge operator into operand. |
| `sd05.expression.additive.binary.v1`, `.right.v1` | `additive_left_operand`, `additive_right_operand` | Additive marker is separate evidence; preserve associativity alternative. |
| `sd05.expression.multiplicative.v1`, `.division.right.v1`, `.multiplicative.division.single_letter_product.v1` | `multiplicative_left_operand`, `multiplicative_right_operand` (plus split identifier token) | Division/juxtaposition alternatives remain distinct; no fraction semantic assertion from division production alone. |
| `sd05.expression.power.v1`, `.power.unary_tighter.v1` | `power_base`, `power_exponent` | `@power` is a separate source marker; retain arithmetic exponentiation and script-cluster interpretations until geometry/semantics resolve them. |
| `sd05.expression.unary.v1`, `.tight_prefix.v1` | `unary_operand` | Prefix marker is separate evidence. |
| `sd05.geometry.angle_prefix.v1` | `angle_operand` | Angle marker is separate evidence. |
| `sd05.sets_logic.set_builder.v1` | `set_predicate`, `set_domain` | Brace/bar markers separate; preserve absolute-value/bar alternatives. |
| `sd05.sets_logic.quantifier.v1` | `quantified_expression`, `relation_rhs` | Quantifier/relation markers separate. |
| `sd05.vector_calculus.operator_application.v1` | `vector_operand` | Nabla/vector operator markers separate; no accent role implied. |
| `sd05.quantity.numeric_unit.v1`, `.numeric_unit_expression.v1`, `.measured_value_uncertainty.v1` | `quantity_value`, `unit_expression`, optionally `quantity_uncertainty` | Unit is a child component, not a standalone expression root. |
| `sd05.quantity.unit_product.v1`, `.unit_power.v1`, `.unit_operation.v1` | `unit_left`, `unit_right` or `unit_base`, `unit_exponent` | Component only; preserve dimensional syntax without treating it as a measured quantity. |

**Exact RHS child-role indices for script productions (zero-based):**

| Production ID | RHS index → NotationStructureComponentRole |
|---|---|
| sd05.script_operand.unicode.v1 | no nonterminal child; RHS terminal index 0 → token role script_operand |
| sd05.script_operand.superscript.v1, sd05.script_operand.subscript.v1 | index 1 → script_operand (Postfix child); marker index 0 is in the marker-role map |
| sd05.script_operand.superscript.braced.v1, sd05.script_operand.subscript.braced.v1 | index 2 → script_operand (Expression child); marker indices 0,1,3 are in the marker-role map |
| sd05.script_operand_list.single.v1 | index 0 → script_operand ordinal 0 |
| sd05.script_operand_list.recursive.v1 | index 0 → prior script_operand_list; index 1 → appended script_operand |
| sd05.expression.script_attachment.postfix_list.v1 | index 0 → script_base; index 1 → script_operand_list |
| sd05.expression.script_attachment.prescript_list.v1 | index 0 → prescript_operand_list; index 1 → script_base |
| sd05.expression.script_attachment.both_lists.v1 | index 0 → prescript_operand_list; index 1 → script_base; index 2 → script_operand_list |
| sd05.expression.script_attachment.unary_postfix_list.v1 | index 0 → script_base; index 1 → script_operand_list |
| sd05.expression.script_attachment.unary_prescript_list.v1 | index 0 → prescript_operand_list; index 1 → script_base |
| sd05.expression.script_attachment.unary_both_lists.v1 | index 0 → prescript_operand_list; index 1 → script_base; index 2 → script_operand_list |
| sd05.prescript.anchor.empty_group.v1 | no nonterminal child; both RHS terminals are marker roles |
| sd05.expression.script_attachment.prescript_anchor.v1 | index 0 → prescript_anchor; index 1 → prescript_operand_list; index 2 → script_base |
| sd05.expression.script_attachment.prescript_anchor_both.v1 | index 0 → prescript_anchor; index 1 → prescript_operand_list; index 2 → script_base; index 3 → script_operand_list |

For the unary productions, the Unary nonterminal is the script_base child at the stated index. Do not map the same RHS position as both a child and a marker/token. The explicit marker positions remain in rhs_marker_role_map; the Unicode @script terminal is in rhs_token_role_map. The parent list position—not the Unicode codepoint—sets pre/post side.

##### 6.5.4.1 Terminal operand-token role map

These are rhs_token_role_map entries. Indices are zero-based and refer to the exact RHS tuple. Each entry creates a source-addressed NotationDirectComponentReference(reference_kind="token"); it is never converted into a synthetic parse node.

| Production ID | RHS index → NotationStructureComponentRole |
|---|---|
| sd05.script_operand.unicode.v1 | 0 → script_operand |
| sd05.primary.number.v1, sd05.expression.adjacent.number.v1 | 0 → numeric_value |
| sd05.lexical.identifier_alternative.v1, sd05.expression.adjacent.identifier.v1 | 0 → identifier |
| sd05.primary.unit.v1, sd05.expression.adjacent.unit.v1, sd05.quantity.unit_atom.v1 | 0 → unit_expression |
| sd05.expression.adjacent.element.v1, sd05.chemistry.element.v1 | 0 → chemical_element |
| sd05.chemistry.element_sequence.v1 | 0 → chemical_formula |
| sd05.function.application.v1 | 0 → function_name |
| sd05.function.application.ambiguous.v1 | 0 → identifier (retain function-name interpretation as an alternative) |
| sd05.function.application.adjacent.v1, sd05.function.application.adjacent_factor.v1 | 0 → function_name; 1 → identifier |
| sd05.function.power_application.v1 | 0 → identifier; 2 → numeric_value |
| sd05.expression.function_power.script.v1 | 0 → function_name; 1 → script_operand; 2 → identifier |
| sd05.expression.function_power.spaced.v1 | 0 → function_name; 1 → script_operand |
| sd05.expression.function_power.script_argument.v1 | 0 → function_name; 1 → script_operand |
| sd05.quantity.numeric_unit.v1 | 0 → quantity_value; 1 → unit_expression |
| sd05.quantity.numeric_unit_expression.v1 | 0 → quantity_value |
| sd05.quantity.measured_value_uncertainty.v1 | 0 → quantity_value; 2 → quantity_uncertainty |
| sd05.quantity.unit_product.v1 | 2 → unit_expression |
| sd05.quantity.unit_juxtaposition.v1, sd05.quantity.unit_juxtaposition.spaced.v1 | 1 → unit_expression |
| sd05.quantity.unit_power.v1 | 2 → unit_exponent |
| sd05.chemistry.stoichiometric_coefficient.v1, sd05.chemistry.reaction_side.species_coefficient.v1 | 0 → stoichiometric_coefficient |
| sd05.chemistry.formula_group.multiplier.v1 | 1 → formula_group_multiplier |
| sd05.chemistry.formula_composition.unpositioned.v1, sd05.chemistry.formula_composition.unpositioned_suffix.v1 | 1 → atom_count_script |
| sd05.expression.nary.pair.v1 | 0,2 → nary_term ordinals 0,1 |
| sd05.expression.nary.sequence.v1 | 0,2,4 → nary_term ordinals 0,1,2 |
| sd05.physics_style.F_ma.v1 | 0 → physics_symbol; 2 → identifier |
| sd05.physics_style.v_squared_relation.v1 | 0,3 → physics_symbol ordinals 0,1; 1,4 → script_operand ordinals 0,1; 6 → numeric_value; 7 → identifier |
| sd05.expression.multiplicative.division.single_letter_product.v1 | 3 → identifier |
| sd05.calculus.derivative_ratio.v1 | 0 → identifier |
| sd05.calculus.derivative_ratio.expanded.v1 | 0,2,3 → identifier ordinals 0,1,2 |

The registry stores actual integer positions, not symbolic labels. Each listed position must match a terminal of the expected lexical kind in the exact GrammarProduction RHS. Unlisted terminals in a semantic production receive an explicit marker role or an untyped token role; no source token is silently dropped.

##### 6.5.4.2 Terminal marker-role map

These are rhs_marker_role_map entries. Indices are zero-based. A marker terminal is stored as a NotationMarkerRoleReference; if it is a text token, its source token and P3 claim-coverage slice are included. If it is a drawing/path observation, source_token_id=None.

| Production ID | RHS index → NotationMarkerRole |
|---|---|
| sd05.script_operand.superscript.v1, .superscript.braced.v1 | 0 → script_upper_marker |
| sd05.script_operand.subscript.v1, .subscript.braced.v1 | 0 → script_lower_marker |
| sd05.script_operand.superscript.braced.v1, .subscript.braced.v1 | 1 → delimiter_open; 3 → delimiter_close |
| sd05.prescript.anchor.empty_group.v1 | 0 → delimiter_open; 1 → delimiter_close |
| sd05.expression.radical.v1 | 0 → radical_sign |
| sd05.expression.indexed_radical.v1 | 1 → radical_sign |
| sd05.array.separated_entries.v1, .bracket.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.array.entry_tail.append.v1 | 1 → separator |
| sd05.array.separated_entries.recursive.v1, .bracket_recursive.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.system.comma_separated_relations.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.system.comma_separated_relations.unbraced.v1 | 1 → separator |
| sd05.system.relation_tail.append.v1 | 1 → separator |
| sd05.system.comma_separated_relations.recursive.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.system.comma_separated_relations.unbraced_recursive.v1 | 1 → separator |
| sd05.expression.nary.pair.v1 | 1 → separator |
| sd05.expression.nary.sequence.v1 | 1,3 → separator |
| sd05.sequence.parenthesized_ellipsis.v1 | 0 → delimiter_open; 2,4 → separator; 5 → ellipsis_marker; 6 → delimiter_close |
| sd05.calculus.integral_bounds.v1 | 0 → operator_lower_marker; 2 → operator_upper_marker |
| sd05.calculus.integral_operator.v1, sd05.primary.integral_operator.v1 | 0 → integral_glyph |
| sd05.operator.large.v1, sd05.operator.incomplete_body.v1 | 0 → integral_glyph; 1 → operator_lower_marker; 3 → operator_upper_marker |
| sd05.calculus.differential_atom.v1 | 0 → differential_mark |
| sd05.calculus.derivative_ratio.v1 | 1 → division_marker; 2 → differential_mark |
| sd05.calculus.derivative_ratio.expanded.v1 | 1 → division_marker |
| sd05.calculus.derivative_ratio.differentials.v1 | 0,2 → differential_mark; 1 → division_marker |
| sd05.operator.application.v1 | 0 → operator_glyph; 1 → operator_lower_marker; 2 → delimiter_open; 4 → delimiter_close; 5 → operator_upper_marker |
| sd05.operator.application.simple.v1, sd05.primary.large_operator.v1 | 0 → operator_glyph |
| sd05.operator.large.postfix.v1 | 1 → operator_upper_marker |
| sd05.chemistry.charge_candidate.v1 | 1 → charge_marker |
| sd05.chemistry.isotope_prefix.v1 | 0 → isotope_marker |
| sd05.chemistry.phase_marker.v1 | 1 → delimiter_open; 2 → phase_marker; 3 → delimiter_close |
| sd05.chemistry.reaction_arrow.v1 | 1 → reaction_arrow |
| sd05.chemistry.reaction_side.composition.v1 | 1 → participant_separator |
| sd05.function.application.v1, sd05.function.application.ambiguous.v1 | 1 → delimiter_open; 3 → delimiter_close |
| sd05.function.composition.v1 | 1 → composition_marker |
| sd05.function.power_application.v1 | 1 → power_marker; 3 → delimiter_open; 5 → delimiter_close |
| sd05.relation.binary.v1 | 1 → relation_marker |
| sd05.equation.equality.v1, sd05.physics_style.F_ma.v1 | 1 → equality_marker |
| sd05.physics_style.v_squared_relation.v1 | 2 → equality_marker |
| sd05.physics_style.v_squared_relation.v1 | 5 → additive_operator |
| sd05.definition.assignment.v1 | 1 → definition_marker |
| sd05.constraint.relation.v1 | 1 → constraint_marker |
| sd05.expression.additive.binary.v1, .right.v1 | 1 → additive_operator |
| sd05.expression.multiplicative.v1 | 1 → multiplicative_operator |
| sd05.expression.multiplicative.division.right.v1, .division.single_letter_product.v1 | 1 → division_marker |
| sd05.expression.power.v1, .power.unary_tighter.v1 | 1 → power_marker |
| sd05.expression.unary.v1, .unary.tight_prefix.v1 | 0 → prefix_operator |
| sd05.geometry.angle_prefix.v1 | 0 → angle_prefix |
| sd05.expression.grouped.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.expression.grouped.bracket.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.expression.adjacent.grouped.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.chemistry.formula_group.parenthesis.v1, .bracket.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.sets_logic.set_builder.v1 | 0 → delimiter_open; 2 → set_builder_bar; 4 → delimiter_close |
| sd05.sets_logic.quantifier.v1 | 0 → quantifier_marker; 2 → relation_marker |
| sd05.sets_logic.binary.v1 | 1 → set_operator_marker |
| sd05.vector_calculus.operator_application.v1 | 0 → nabla_operator; 1 → vector_operator_marker |
| sd05.quantity.measured_value_uncertainty.v1 | 1 → plusminus_marker |
| sd05.quantity.unit_product.v1 | 1 → multiplicative_operator |
| sd05.quantity.unit_power.v1 | 1 → power_marker |
| sd05.quantity.unit_operation.v1 | 1 → division_marker |

##### 6.5.4.3 Deterministic nonterminal child-role index resolution

The first table in §6.5.4 gives each semantic production's **ordered child-role sequence**; §§6.5.4.1–.2 give the exact terminal-token and terminal-marker RHS indices. To materialize the exact `rhs_child_role_map` without guesswork, apply this rule to the exact ordered `GrammarProduction.rhs` tuple from the pinned source grammar:

1. Apply the production's explicit `rhs_token_role_map` and `rhs_marker_role_map` entries first. These entries must point to terminal symbols (the RHS symbol begins with `@`). They are not child positions.
2. Enumerate the remaining RHS positions whose symbols are nonterminals (do not begin with `@`) in ascending RHS-index order.
3. Read the production's ordered child-role sequence from the first §6.5.4 table, excluding roles already explicitly mapped as terminal tokens or markers. Zip the remaining nonterminal RHS positions to the remaining child roles in order. The resulting tuples are the exact `rhs_child_role_map`; assign each listed ordinal exactly as written in that role summary. This is a deterministic positional rule, not inference from `node_kind` or family.
4. If the production has no semantic child-role sequence, map every remaining nonterminal to `untyped_child[i]`. If the number of remaining nonterminals and remaining child roles differs, the registry is invalid and startup must fail; do not guess, drop a child or silently mark a required role optional.
5. A transparent wrapper is handled by its explicit `TRANSPARENT_WRAPPER` disposition and one-child validation; it is not assigned a semantic role merely because it wraps a structural root.

**Role-only ScriptOperand materialization (no duplicate wrapper hypothesis):**

- A ScriptOperand parse root never creates a standalone NotationStructureHypothesis. It emits exactly one NotationComponentRoleAssignment for the parent-requested role, preserving its production ID, exact RHS indices, source token/observation IDs, P3 claim IDs and vertical-role evidence. Any explicit marker references are stored on the owning ScriptOperandList/parent hypothesis as NotationMarkerRoleReference records; they are not a second consuming component.
- sd05.script_operand.unicode.v1 emits component_kind=token with component_id equal to the exact RAWDICT token ID and role script_operand. It carries UnicodeScriptDirectionEvidence; unknown/mixed direction remains generic and unresolved.
- sd05.script_operand.superscript.v1 and sd05.script_operand.subscript.v1 emit component_kind=child_hypothesis referencing the exact nested Postfix child; the owning ScriptOperandList hypothesis stores the `@upper_marker`/`@lower_marker` terminal as an exact NotationMarkerRoleReference with role `script_upper_marker`/`script_lower_marker`. The assignment role remains script_operand; vertical_role is explicit upper/lower. The marker reference does not consume the child or create another component assignment.
- The braced superscript/subscript variants emit the exact nested Expression child as component_kind=child_hypothesis and store, on the owning ScriptOperandList hypothesis, four exact NotationMarkerRoleReference records in RHS order: `script_upper_marker`/`script_lower_marker`, `delimiter_open` and `delimiter_close`. No marker or brace token is silently consumed by the child expression.
- ScriptOperandList emits one component_list hypothesis. Its direct component assignments are role=script_operand with ordinals 0..N-1 in source order; N is 1..64. The parent Postfix production selects component_list_kind: post list → script_operand_list; pre list → prescript_operand_list; both lists → first prescript_operand_list and second script_operand_list. The list kind is not guessed from token geometry.
- PrescriptAnchor.empty_group emits a marker-bundle assignment with role=prescript_anchor and exactly two ordered references: delimiter_open then delimiter_close. It creates no child hypothesis and contributes no script operand.
- A Postfix script_cluster hypothesis has direct roles for its Primary/Unary base, each operand-list child and optional prescript_anchor marker bundle. The exact parent production's script_side attribute supplies pre/post/both; each list's direct ScriptOperand assignments retain individual vertical-role evidence.
- The indexed-radical parent maps the ScriptOperand assignment to radical_index, the @radical token to radical_sign, and the Expression child to radicand. The atom-count parent maps ChemicalFormula to chemical_formula and the ScriptOperand assignment to atom_count_script. These family roles override generic script_cluster roles as specified in §6.5.2.
- Source accounting is over the underlying direct token/child leaves exactly once. A role-only ScriptOperand wrapper and its parent list/cluster do not each claim/consume the same token; the wrapper contributes a typed assignment/provenance edge, while direct ownership is recorded at the nearest actual token/child component.

**Worked exact mappings against the target RHS after the grammar migrations in §6.5.3:**

| Production ID | Exact RHS | Resulting `rhs_child_role_map` |
|---|---|---|
| `sd05.expression.radical.v1` | `("@radical", "Expression")` | `((1, radicand, 0),)` |
| `sd05.expression.indexed_radical.v1` | `("ScriptOperand", "@radical", "Expression")` | `((0, radical_index, 0), (2, radicand, 0))`; RHS index 1 is `radical_sign` marker |
| `sd05.chemistry.atom_count_subscript.v1` | `("ChemicalFormula", "ScriptOperand")` | `((0, chemical_formula, 0), (1, atom_count_script, 0))`; family resolver must assign the script operand to subscript, never superscript |
| `sd05.calculus.integral_bounds.v1` | `("@lower_marker", "Expression", "@upper_marker", "Expression")` | `((1, lower_limit, 0), (3, upper_limit, 0))` |
| `sd05.array.separated_entries.v1` | `("@open_paren", "Expression", "@comma", "Expression", "@close_paren")` | `((1, array_entry, 0), (3, array_entry, 1))` |
| `sd05.array.entry_tail.append.v1` | `("ArrayEntryTail", "@comma", "Expression")` | `((0, array_entry_list, 0), (2, array_entry, 1))` |
| `sd05.operator.application.v1` | `("@large_operator", "@lower_marker", "@open_brace", "Relation", "@close_brace", "@upper_marker", "Expression", "Expression")` | `((3, operator_body_relation, 0), (6, operator_upper_limit, 0), (7, operator_body, 0))` |
| `sd05.function.argument_list.pair.v1` | `("Expression", "@comma", "Expression")` | `((0, function_argument, 0), (2, function_argument, 1))` |

The examples are normative. The same procedure is applied to every semantic production in the 171-entry target manifest; the complete generated registry is validated against the exact source RHS at startup and in a test that compares every RHS position. A role summary that cannot be reconciled with the pinned source grammar is a design defect requiring this document to be corrected before implementation; it is not permission for the coding agent to improvise.

**Registry validation:** for every production, every RHS index is assigned exactly once to one of rhs_child_role_map, rhs_token_role_map or rhs_marker_role_map. No index may be duplicated or omitted. The validator checks that child entries point to nonterminals, token/marker entries point to terminals, and the referenced NotationStructureComponentRole/NotationMarkerRole exists. Any mismatch is a grammar-startup error. For productions not listed in the semantic maps, assign untyped_child[i], untyped_token[i] or untyped_marker[i]; such positions remain provenance-bearing but cannot satisfy a structural prerequisite or accepted semantic role.

All remaining current productions must still have a registry entry and complete child/token/marker maps. If no semantic role is defined, map nonterminal children to `untyped_child[i]`, terminal operands to `untyped_token[i]` and terminal markers to `untyped_marker[i]`; such positions preserve provenance but cannot satisfy a family structural prerequisite. The role-map test reconstructs the exact ordered RHS and rejects missing, duplicate, type-incompatible or out-of-range positions. Aliases retain the canonical production's maps only when their RHS and semantic meaning are identical; otherwise they require their own explicit maps.

#### 6.5.5 Exact production admission algorithm — replace prefix/family filters

The current `materialize_sd05_earley_result` admits public roots when **any** production ID in the materialized tree starts with a member of `_SD05_STRUCTURAL_PRODUCTION_PREFIXES`. It separately hardcodes physics-family and single-identifier filters. This allows component productions under broad prefixes to be treated as roots and makes new production behavior depend on string naming. Replace both prefix/family filters with the exact `SD05ProductionAdmission` registry.

**Call contract:** define `ParseAdmissionContext = Literal["document_root","geometry_component","operand_component"]`. Add required keyword-only `admission_context`, `parse_component_role`, `structure_component_role`, `parent_hypothesis_id` and `parent_production_id` to `parse_notation_tokens`, `parse_notation_tokens_earley` and `materialize_sd05_earley_result`.
- `document_root`: used by `build_notation_candidate_set` for ordinary owner-line parsing; both role fields and both parent IDs are `None`.
- `geometry_component`: used by `GeometrySeededParseRequest`; both exact `parse_component_role: ParseComponentRole` and `structure_component_role: NotationStructureComponentRole` are mandatory, as are parent production and hypothesis IDs. The registry's explicit role map must prove the mapping.
- `operand_component`: used only when a registered parent production explicitly requests a single lexical operand; both roles and parent production/hypothesis IDs are mandatory. A caller cannot self-declare this context.
Invalid context/role/parent combinations are configuration errors. Add `admission_context`, `parse_component_role`, `structure_component_role`, `parent_hypothesis_id`, `parent_production_id` and `admission_diagnostic_ids` to each `ParseAlternative` and `GrammarResult`; include them in deterministic result/candidate IDs so a root admitted as a geometry component or operand cannot be reused as a document root. Define `ProductionAdmissionDiagnostic` in `notation_grammar.py` with production/root ID, context, both requested roles, parent hypothesis/production IDs, disposition, prerequisite statuses, failed condition IDs, source IDs and reason codes. Remove `allow_single_atom_operands` from all parser/materializer signatures and all callers after migration; do not keep a compatibility boolean.

**Admission procedure for every materialized root:**
1. Collect the exact root production ID, all provenance/alias IDs, and every descendant production ID. Every ID must have one registry entry for the active grammar version; an unknown ID raises `GrammarAdmissionConfigurationError` and prevents candidate-set publication. Never silently skip an unregistered production.
2. Apply transparent wrappers using registry disposition `TRANSPARENT_WRAPPER`, not a separate ID set. A transparent wrapper must have exactly one child; flatten it using the current attribute merge rules (preserve child nonstandard profile/family and wrapper provenance/aliases). A non-single-child transparent wrapper is a grammar configuration error.
3. Classify the resulting root production itself, not any arbitrary descendant:
   - `STRUCTURAL_ROOT`: eligible as a public `document_root`; also eligible in `geometry_component` when the requested parent role/context allow-list matches.
   - `CONDITIONAL_ROOT`: retain in the candidate forest and emit a conditional alternative; run every named prerequisite/condition validator. `satisfied` allows structural resolution, `unknown` preserves unresolved evidence, and `violated` records a rejected alternative. Missing evidence is `unknown`, not proof of violation.
   - `STRUCTURAL_COMPONENT`: never a public `document_root`; eligible as a separately requested root only in `geometry_component` when the requested component role and parent IDs match its registry role map.
   - `CONDITIONAL_COMPONENT`: same root restriction as `STRUCTURAL_COMPONENT`, plus declared prerequisites must be satisfied before it can fulfill the requested role; unknown remains unresolved.
   - `LEXICAL_ONLY`: eligible as a separately requested root only in `operand_component` when the registered parent production's exact role map requests that lexical terminal. It is never a complete expression root.
   - `TRANSPARENT_WRAPPER`: must already have been flattened; it cannot independently satisfy a root/component request.
   Descendant productions are validated separately under the exact parent production's RHS role map, not against the public root context: a STRUCTURAL_COMPONENT/CONDITIONAL_COMPONENT may occur as a nested child only when the parent RHS declares its exact child position and role; a LEXICAL_ONLY terminal may occur only when the parent's token-role map requests it; a STRUCTURAL_ROOT/CONDITIONAL_ROOT may be nested only when the parent map declares a child_hypothesis role and its own prerequisites are satisfied/unknown as above. Thus a document_root parse of a Postfix script_cluster may contain ScriptOperandList and ScriptOperand structural-component descendants, but neither can be published as an independent document root. A child with role `untyped_child[i]` cannot satisfy a named structural role.
4. Validate exact RHS child-position-to-role mapping, source-token coverage, ordered child intervals, owner/page/coordinate identity and required marker references.
5. Attach a `ProductionAdmissionDiagnostic` to every retained or rejected alternative: root production ID, registry disposition, context, requested role, prerequisite IDs/statuses, failed condition IDs, source IDs and reason codes.
6. Apply public per-span alternative limits only after admission and structural deduplication. A rejected root remains in the SPPF/forest accounting; a component root remains available in the geometry request; neither is counted as a complete expression root.

**Move current hardcoded conditions into registry validators:**
- `sd05.physics_style.quantity_relation.v1`: the current `Relation` wrapper is not sufficient evidence. Require a complete exact PhysicsPatternRule match over the entire relation and its declared child roles; descendant family labels such as `quantities_units` or `vector_calculus` are supporting context only, never a classifier. The `F=ma` and `v²=u²+2as` rule records are `deferred_owner_adjudication`; validator returns `unknown` until PHY-01 is resolved. Quantity, vector, differential and uncertainty rules remain candidate-only or M3-gated until their own source-bound labels/structural prerequisites qualify.
- `sd05.lexical.identifier_alternative.v1`: a single-identifier `CONDITIONAL_ROOT` is admitted as a complete root only when the exact source token has `chemical_element_adjacent` or `chemical_sequence` terminal evidence. Otherwise it is rejected as a document root; it may still be admitted as a component when an exact parent role requests it.
- `sd05.primary.number.v1` and `sd05.primary.unit.v1`: lexical-only operands; only an explicit parent role or `operand_component` may admit them.
- All aliases are provenance only unless the registry explicitly declares semantic equivalence and identical RHS role mapping.

**Acceptance:** every one of the 171 target productions (150 current minus three replaced script productions, plus eight recursive array/system and sixteen script operand/list productions) has exactly one registry entry; permuting production declaration order does not change admission; a component-only parse cannot become a document root; unknown prerequisites remain candidates; invalid registry ID fails before any public result; transparent wrapper flattening preserves provenance and profile; physics/single-identifier behavior matches current positive/negative fixtures without prefix checks. Delete `_SD05_STRUCTURAL_PRODUCTION_PREFIXES` and `_EARLEY_TRANSPARENT_PRODUCTIONS` only after parity tests pass.

#### 6.5.6 Component-role admission matrix

Use the frozen `ParseComponentRole` enum defined in 5.9.2. Every `SD05ProductionAdmission` entry stores an explicit expanded `allowed_parse_component_roles` tuple. It may reference a role group in source, but the registry's validated runtime entry must contain the complete role tuple. No wildcard role.

A production whose LHS belongs to more than one semantic group receives the union of those groups' roles (for example, `Equation` is both expression-valued and relation-valued; `ChemicalFormula` is expression-valued and chemical-formula-valued). The union is materialized in the immutable registry entry and validated at startup.

| Root node-kind/nonterminal group | Allowed component roles |
|---|---|
| Expression-valued roots: `Expression`, `Equation`, `Definition`, `Constraint`, `Quantity`, `ChemicalFormula`, `ChemicalReaction`, `SetExpression`, `SetBuilder`, `SetRelation`, `QuantifiedExpression`, `VectorExpression`, `ArrayCandidate`, `SystemCandidate`, `SequenceCandidate`, `NaryExpression`, `FunctionComposition`, function application roots, `Radical`, `CalculusExpression`, `CalculusPrimary`, `LargeOperatorApplication`, `PhysicsPattern` | `general_expression`, `script_base`, `script_operand`, `fraction_numerator`, `fraction_denominator`, `radical_index`, `radicand`, `accent_base`, `operator_lower_limit`, `operator_upper_limit`, `operator_body`, `array_entry`, `function_argument`, `sequence_term`, `vector_operand`, `set_domain` |
| Relation-valued roots: `Relation`, `Equation`, `Definition`, `Constraint`, `SetRelation` | `general_relation`, `system_relation`, `set_predicate`, `operator_body` |
| `UnitExpression` | `unit_expression` |
| `ChemicalFormula` | `chemical_formula`, `general_expression` |
| `FormulaGroup` | `formula_group` |
| `ReactionSide` | `reaction_side` |
| `ChemicalReaction` | `reaction_side`, `reaction_condition`, `reaction_catalyst`, `general_expression` |
| `DifferentialTerm` | `general_expression`, `differential` |
| `DifferentialAttachment` | `differential` |
| `DifferentialAtom` | `differential_marker` |
| `ArgumentList` | `function_argument_list` |
| `ScriptOperand` | `script_operand` |
| `ScriptOperandList` | `script_operand_list`, `prescript_operand_list` |
| `ArrayEntryTail` | `array_entry_list` |
| `SystemRelationTail` | `system_relation_list` |
| `IntegralBounds` | `operator_bounds` |
| `IntegralBody` | `operator_body` |
| `IntegralOperator` | `operator_glyph` |

The registry applies both the production's disposition and this role matrix:
- `STRUCTURAL_ROOT`/`CONDITIONAL_ROOT` may be document roots; as geometry components they may serve only roles in the expanded allow-list.
- `STRUCTURAL_COMPONENT`/`CONDITIONAL_COMPONENT` may never be document roots; they may serve only roles in the expanded allow-list, with all prerequisites satisfied for conditional components.
- `LEXICAL_ONLY` is operand-only and requires an exact parent production role map; it cannot satisfy `general_expression`.
- `TRANSPARENT_WRAPPER` is flattened and cannot independently satisfy a role.

A component request whose root nonterminal does not match the role's declared nonterminal family is a configuration/grammar admission rejection, not a candidate. A semantically incompatible but syntactically valid expression root remains a candidate with a failed/unknown structural validator. This distinction prevents a valid expression from being dropped merely because its semantic role is uncertain.

Geometry-only marker observations use `NotationMarkerRole` and `NotationMarkerRoleReference` from 5.9.2; they are attached directly to a structural hypothesis and never sent through the parser or synthesized as grammar tokens.

**Request identity** includes both role enums, `admission_context`, parent hypothesis/production IDs, source token IDs, owner path, grammar/parser/materializer versions and policy digest. A parse cached for `fraction_numerator` cannot be reused as `operator_upper_limit` without revalidation under the new role; the underlying SPPF may be shared only when token lattice and grammar version are identical.

### 6.6 Existing test-suite migration map and regression ownership

The repository already has substantial tests; do not create a parallel test harness. Extend the existing suites below and preserve the source-oracle/generator contracts.

| Existing test module / test | Current verified behavior | Required migration / added assertion |
|---|---|---|
| `tests/unit/pipeline/v1/specialists/test_notation_earley.py::test_earley_rejects_invalid_edges_and_epsilon_rules` | Confirms epsilon productions are rejected | Keep unchanged; add recursive array/system grammar tests proving singleton base + consuming recursive extension, no epsilon, no zero-progress cycle. |
| `test_sd05_grammar_production_ids_are_unique_and_metadata_is_explicit` | Checks unique IDs and metadata | Add 150/150 exact `SD05ProductionAdmission` registry coverage; validate LHS/RHS/node kind/family/aliases/prerequisites and context-specific disposition. |
| `tests/unit/pipeline/v1/specialists/test_notation_grammar.py::test_nesting_depth_limit_is_explicit` | Tests depth limit reporting | Add shared-subtree deep-first and shallow-first traversal-order regressions, depth-dependent memoization, active cycle, invalid child reference, and incomplete-cache non-reuse from 6.4. |
| `test_complete_sppf_root_and_source_coverage_survive_limited_ast_projection` and `test_parse_diagnostics_separate_chart_work_from_materialization_truncation` | Separate complete SPPF root from limited AST projection | Extend diagnostics to include expansion attempts, all limit reasons, production admission rejections and root/component context. Forest recognition must remain distinct from materialized projection and semantic root admission. |
| `tests/unit/pipeline/v1/specialists/test_notation_candidate_contract.py::test_partial_root_is_not_promoted_to_complete_grammar_evidence` | Prevents partial roots from being promoted | Extend to component roots and unknown/unregistered productions; assert component parse cannot become document root. |
| `tests/unit/pipeline/v1/specialists/test_notation_relationships.py::test_fraction_resolver_requires_sd05_grammar_candidate_before_using_geometry` | Despite its name, this fixture has no recognized SD-05 candidate; it verifies two source-addressed lexical operand candidates are combined with a P2-backed bar | Rename to state the real contract: source-addressed lexical operands are preserved and combined with neutral bar evidence. Preserve exact P2 source mapping and owner checks; do not require a completed grammar parse. |
| `test_fraction_resolver_preserves_ambiguous_geometry_without_sd05_candidate` and `test_fraction_resolver_preserves_competing_bar_geometry_without_sd05_candidate` | Preserve ambiguous/competing bars without recognized SD-05 candidates | Extend to 2×2 numerator/denominator pair enumeration, no threshold-based prefilter, incomplete frontier, and no first-candidate selection. |
| `test_sd06_neutral_base_group_candidates_do_not_require_sd05_grammar` | Generates neutral script base alternatives without grammar | Preserve source-token lineage, but remove numeric-band pruning. Assert candidate IDs remain stable and candidate inventory is invariant when only displacement magnitudes vary without changing source/owner/line relationships. |
| `test_sd06_nested_script_candidates_preserve_parent_child_lineage`, `test_sd06_nested_script_candidates_support_opposite_global_position`, `test_sd06_nested_script_with_competing_parent_preserves_ambiguity` | Tests nested script parent/child lineage and alternatives | Add role-labelled direct ownership, competing parent alternatives, unavailable scale, uncertainty interval crossing zero, and incomplete enumeration. Do not require a hard raised/lowered label in the neutral candidate. |
| `test_sd06_same_level_adjacent_scripts_remain_one_group_not_nested` | Existing tokenizer groups adjacent alphabetic characters into one source token | Keep lexical grouping assertion; add geometry-level alternatives proving same-level grouping does not depend on `0.5` absolute displacement. |
| `test_sd06_neutral_baseline_band_has_explicit_inclusive_boundary` | Encodes the current 0.5 band boundary | Replace as a production behavior test with a baseline-only characterization fixture. New test varies displacement through former boundaries and asserts candidate retention, normalized feature change, and no semantic acceptance under evidence-only policy. |
| `test_sd06_dominant_span_size_reference_resists_script_population_skew` | Largest span-size cohort protects ordinary baseline against script-population skew | Preserve; extend to record exact reference source IDs, positive glyph extent scale, singleton/zero-MAD/missing-size behavior and deterministic cohort digest. |
| `test_writing_direction_adjacency_records_clear_and_intervening_p2_observations` and `test_cross_line_projection_candidate_survives_a_blocked_direct_segment` | Existing LOS candidates record clear/blocked blockers; non-LOS projection candidates survive blocked direct segments with `not_evaluated` visibility | Preserve these tests; add owner-scoped non-nearest pair LOS evaluation, `possible_blocker`/`unknown`, exact quad/path intersection, and candidate preservation for every visibility status. |
| `test_c1_c2_geometry_comparison_budget_fails_without_partial_graph` and `test_relationship_candidate_limit_fails_without_returning_partial_graph` | Graph builder fails closed on comparison/edge exhaustion | Preserve fail-closed behavior; assert typed stage/limit/count/frontier diagnostics and no published partial graph. |
| `tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py::test_geometry_first_fraction_bar_seeds_operand_parses_and_typed_roots` | Existing geometry-first fraction requests parse operand intervals | Extend to all role-labelled pairs, request cap 128/129, 64/65 tokens, component admission context, policy digest and upstream incompleteness propagation. |
| `tests/unit/test_notation_source_oracle.py` source-identity and semantic-review tests | Source oracle distinguishes unique, ambiguous, absent and review-gated semantic expectations | Keep the oracle independent. Add per-family labels only after human review; preserve acceptable-alternative sets for genuinely ambiguous geometry. Do not feed resolver output back as labels. |
| `tests/unit/pipeline/v1/test_pymupdf_capture.py`, `tests/unit/pipeline/v1/capture/test_page_capture_geometry.py`, `test_capture_contracts.py`, `test_page_process.py`, `test_source_observation_index.py` | P1/P2 capture, archive, facet and source-index regression guards | Assert profile v6, capture identity, RAWDICT, line_geometry, SourceAddress and SourceObservationIndex behavior remain unchanged; no new facet, ProcessingLimits field or archive mutation. P4-derived quad behavior is tested in `specialists/test_notation_evidence.py` and `test_notation_relationships.py`. |
| `tests/unit/pipeline/v1/specialists/test_notation_claims.py` | P3 claim/evidence index and tokenized/unconsumed coverage | Add `CandidateClaimLink` bijection; one claim-stage invocation per candidate set; archive/index/page/candidate-set tampering; P3 failure propagation; stable claim-result ID across fixed-point passes. |
| `tests/unit/pipeline/v1/specialists/test_notation_grammar.py`, `test_notation_earley.py` | SD-05 terminal lattice, grammar productions, bounded Earley/SPPF | Add eight recursive array/system productions, exact RHS role maps, braced/unbraced membership prerequisites, 2/3/20 entries, no epsilon/zero-progress cycle, production admission matrix and root/component/transparent-wrapper distinctions. |
| `tests/unit/pipeline/v1/specialists/test_notation_relationships.py` | Existing owner-scoped relationship candidates, LOS and page-wide geometry candidates | Add `owner_scoped_geometry_pair`, full-pair reference enumeration, non-nearest preservation, shared comparison/edge budgets, exact/possible/unknown blocker geometry, overlapping region references and deterministic frontier. |
| `tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py` | Existing geometry-seeded parse requests and joint graph construction | Add bounded fixed-point agenda, parse-evidence feedback into resolver, new competing hypothesis downgrading prior acceptance, fixed-point determinism, request/tuple budget incomplete status, and internal reconstruction detail retention. |
| `tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py` | Existing canonical builder A/B/P2 source-accounting contract | Assert external `NotationArtifact` v2.0 contains no AST/interpretations/geometry roots/joint graph/parser token IDs; internal reconstruction detail retains them; ambiguous complete expression creates one Equation without disputed projection; incomplete expression remains source-backed and unconsumed. |


**Test fixtures and commands:** reuse `scripts/generate_notation_test_pdfs.py`, `tests/fixtures/notation_pdf_generator`, `scripts/build_notation_source_oracle.py`, `tests/fixtures/notation_recognition_oracle`, and the existing unit/integration tests. The focused acceptance set is every module listed in the table plus `tests/integration/test_notation_pdf_generator_e2e.py`. Run the repository's configured environment and test command from its project configuration; do not assume a system Python or introduce a new dependency. Capture the exact branch commit, Python/PyMuPDF versions, fixture manifest digest and test result in the qualification report. A test pass is necessary but not a substitute for labeled candidate-recall and held-out precision measurements.

### 6.7 Affine and native-shape evidence — derive bounded quads from v6 RAWDICT

#### 6.7.1 Binding M1 decisions and the actual V1 evidence boundary

The M1-D no-change decision in Part 27 §39 is binding for this implementation: retain `pymupdf-native` profile v6. Do not add profile v7, a new P1 facet, transform-chain capture, or a new ProcessingLimits field in this increment. Reopen M1-D only if a concrete v6 source fact is missing and the complete §39.3 evidence packet is approved by the owner. Theoretical affine capability is not by itself approval to expand P1.

The existing v6 archive already contains the inputs needed for a bounded P4-derived character quad:
- `capture/pymupdf/page_capture.py::PyMuPDFPageCaptureWorker.capture_page` calls `Page.get_text("rawdict", flags=..., sort=False)`, preserves the original RAWDICT text/character records, and stores `line_geometry` for each text block. Each line record contains `line_index`, `bounds`, `direction` (the RAWDICT line `dir`) and `writing_mode`.
- `SourceAddress.native_position` for a text span is exactly `(block_index, line_index, span_index)`. RAWDICT characters remain nested under that span at `("chars", char_index)`; they are not independent P1 SourceAddresses.
- `inventory/source_observation_index.py` already resolves each text span to its exact RAWDICT span through the `text_rawdict` supporting EvidenceLocation.
- `specialists/notation_evidence.py::build_page_spatial_map` already iterates the resolved RAWDICT `chars` and emits one `text_character` SpatialObservation per character with the existing span SourceAddress and nested path. It also has the parent text-block `line_geometry` needed to recover the line direction.
- The `CaptureArchive` carries the exact `CaptureRuntime` in `archive.runtime` (Python, PyMuPDF binding and MuPDF engine versions). `PageFrameEvidence.transform_chain_status` remains `not_captured`; v6 does not provide the complete PDF/MuPDF/page-rotation/derotation transform chain.

Therefore the required change is a P4 derived-evidence calculation inside the existing page-spatial-map builder. It does not reopen the PDF, rerun `Page.get_text`, modify the archive, add a P1 facet, or mint a source identity.

#### 6.7.2 Exact derived-quad call and source binding

PyMuPDF documents `recover_char_quad(line_dir, span, char)` in its [2.0 function reference](https://pymupdf.readthedocs.io/en/2.0/functions.html#recover_char_quad); the repository's `pyproject.toml` constraint is `pymupdf>=2.2,<2.3` and `uv.lock` resolves the package entry as `version = "2.2"`. This is a P4 derivation from the archived RAWDICT dictionaries, not a new call in the P1 capture profile.

Within the existing `build_page_spatial_map` text-span branch:
1. Read `(block_index, line_index, span_index)` from the exact span SourceAddress.native_position.
2. Resolve the parent text-block SpatialObservation's `attributes["line_geometry"]`; select the unique record whose `line_index` equals the span's line_index. Require its `direction` to be a two-number finite nonzero vector. Do not substitute a neighboring line direction or pass `None`.
3. Resolve exactly one RAWDICT span from the existing `text_rawdict` supporting EvidenceLocation, then enumerate its `chars` in source order. The character at index `i` is the exact mapping `raw_span["chars"][i]`.
4. Before calling PyMuPDF, compare the current `pymupdf_runtime()` binding and MuPDF engine versions with `archive.runtime.pymupdf_version` and `archive.runtime.mupdf_version`. If either differs, do not call the function; mark derived quads unavailable with reason `runtime_mismatch`. Never recompute an old archive with a different provider version and claim deterministic equivalence.
5. For each attempted character, call `pymupdf.recover_char_quad(tuple(line_direction), raw_span, raw_char)`. Read the returned Quad's `ul`, `ur`, `ll`, `lr` points and store them as finite `(x,y)` pairs in that order. The quad coordinates must be in the same `mupdf-top-left-y-down-unrotated` coordinate space as the RAWDICT `bbox`/origin and the current PageGeometry.
6. Attach a `GlyphGeometryEvidence` value to the already-created `text_character` SpatialObservation. Its identity remains `(source_address_id=span_address.stable_id, nested_path=("chars", i))`; no additional SourceAddress or EvidenceLocation is created.

Attach the P4-derived `GlyphGeometryEvidence` to the existing `text_character` SpatialObservation using the §5.9.1 schema. For an attempted valid result set `status="available"`, `evidence_source="pymupdf_recovered_char_quad"`, `basis_kind="provider_quad_basis"`, the four ordered corners, exact coordinate space, source address/nested path and runtime versions. A provider exception/non-finite/degenerate result sets `status="invalid"` or `"unavailable"` with a bounded reason; a budget-skipped character sets `status="not_attempted_budget"`. This is derived geometry, not a P1 source fact. Preserve the original character origin, bounds, style, text and P2 locator unchanged.

#### 6.7.3 Bounded derivation and failure semantics

The existing candidate builder is bounded at 50,000 tokens per page. Pass that same value from the vertical-slice adapter as the required keyword-only `max_glyph_quad_derivations` argument to `build_page_spatial_map`; do not introduce a second independently configured limit. The adapter therefore calls both `build_page_spatial_map(..., max_glyph_quad_derivations=max_page_candidate_tokens)` and `build_notation_candidate_set(..., max_tokens=max_page_candidate_tokens, max_candidate_tokens=max_owner_candidate_tokens)`.

- Count one attempt immediately before each provider call, in deterministic P2 source order.
- If the attempt limit is reached, do not call the provider for the next character. Set page-map glyph geometry status to partial and record the exact frontier `(source_address_id, ("chars", char_index))`, attempts, configured limit and frontier digest. All later character observations remain present with status `not_attempted_budget`; do not drop them or mark them checked absent.
- A per-character provider exception, invalid/non-finite corner, zero-area quad or degenerate basis marks only that character unavailable/invalid and continues. The page-map glyph geometry status is partial.
- A runtime mismatch makes the entire derived-quad facet unavailable; ordinary v6 bounds/origins/line directions remain usable as lower-grade evidence.
- No text characters yields checked_absent. All attempted characters with valid quads and no frontier yields observed. Partial/unavailable geometry never makes the underlying P1/P2 page observation incomplete; it makes only this derived geometry view incomplete.
- Include the derivation algorithm version, runtime versions, per-character statuses, quads and frontier in the PageSpatialMap digest. The sealed CaptureArchive, capture identity, CaptureProfile v6 and SourceObservationIndex digest must remain byte-for-byte unchanged.

#### 6.7.4 Local frame calculation and strict capability claim

For a valid recovered quad, define the local basis at its upper-left corner:
[
u = ur-ul,qquad v = ll-ul,qquad
A = \begin{bmatrix}u_x & v_x\\u_y & v_y\end{bmatrix}.
]
Transform a page-space point (p) into the glyph-local frame by solving (A z = p-ul), i.e. (z=A^{-1}(p-ul)). Do not use dot products as a substitute for the inverse when (u) and (v) are not orthogonal.

Require finite corners and a nonzero finite determinant. Compute the 2-norm condition number from the singular values of the 2×2 basis. Do not impose a fixed condition-number cutoff such as 10^8: propagate floating-point error using the same `gamma_64 = (64*epsilon)/(1-64*epsilon)` model defined in §5.5.8. The local-frame relative numeric-error bound is `condition_number * gamma_64`; if it is non-finite or greater than/equal to 1, the inverse has no useful finite error bound and the local-frame feature is unavailable. If it is finite but large, retain the correspondingly wide numeric interval; policy evaluation remains ambiguous unless a qualified interval is wholly inside its accepted region. Verify the fourth corner against `ur + ll - ul` using a residual bound derived from `gamma_64 * max(1, max_abs_corner_coordinate, ||u||, ||v||)`; if it exceeds this floating-point bound, mark the quad invalid for affine-frame use while retaining raw corners. These are numerical error checks, not family thresholds. A composite base must use the exact glyph anchor selected by its grammar/component role; if no unique anchor exists, use the existing page writing frame or mark the local-frame feature unavailable. Never select the nearest glyph as an implicit base.

**Do not claim arbitrary affine invariance.** `recover_char_quad` returns a provider-recovered quad; it does not expose the original PDF text rendering matrix or full CTM. The current v6 capture explicitly records `transform_chain_status="not_captured"`. The quad may support orientation-aware local measurements for cases where the recovered corners preserve the relevant transform, but it does not prove that shear, anisotropic scale, nested Form XObject transforms or page derotation have been recovered exactly. Metamorphic tests must record which transform classes pass. Any class that fails is unsupported and must abstain; do not infer the missing matrix from axis-aligned bounds or font names.

#### 6.7.5 Script-specific M1-B constraint

Part 27 explicitly defers M1-B's `0.5` measurement/baseline-reference qualification. Part 28 explicitly prohibits M2 from silently calibrating, promoting or depending on it. Therefore:
- Do not train, calibrate, replace or otherwise qualify M1-B's `0.5` measurement/baseline reference in `MathPolicyCalibrator`.
- The default `ScriptMathFamilyPolicy` has `geometry_attachment_qualification="deferred_m1b"`; script-position geometry is evidence-only and cannot accept/reject a script/base attachment.
- Exact explicit `^`/`_` marker syntax and exact homogeneous Unicode superscript/subscript lexical roles may establish vertical role, but base attachment is accepted only when the source-order grammar and owner-scoped structural prerequisites unambiguously identify the base without relying on M1-B geometry. If geometry is needed to choose between bases, preserve alternatives and return ambiguous/unresolved.
- Ordinary raised/lowered glyphs without explicit marker or exact Unicode role do not become exponents, subscripts, charges or isotopes from position alone. Retain neutral measurements and candidate alternatives.
- A future M1-B measurement qualification requires a separate owner-approved scope decision; this M2 design does not reopen it.

#### 6.7.6 Required tests and non-claims

Extend the existing `tests/unit/pipeline/v1/specialists/test_notation_evidence.py` and `test_notation_relationships.py`; do not change P1 capture-profile tests or ProcessingLimits constructors for this P4 derivation.

Required tests:
- Exact RAWDICT span SourceAddress.native_position to parent text-block line_geometry.direction mapping, including multiple lines/spans and rotated English.
- Quad recovery uses only archived RAWDICT span/char plus captured line direction; no PDF reopen, no second Page.get_text call, no new P1 SourceAddress, no archive mutation.
- Runtime binding/engine match yields deterministic quad; either mismatch yields unavailable and does not call recover_char_quad.
- Four-corner ordering, finite values, invalid/degenerate quad, missing line direction and per-character provider exception.
- 50,000-attempt boundary, exact frontier and not_attempted_budget statuses; PageSpatialMap remains explicit partial and source observations remain present.
- Local-frame inverse agrees with known source coordinates for supported fixtures; singular frames or frames whose propagated floating-point error bound is unbounded are unavailable; finite wide intervals are retained rather than rejected by a fixed condition-number cutoff.
- Metamorphic rotation/scale tests and explicit shear/anisotropic tests; record only transform classes that pass. A failing transform class is an abstention test, not a reason to loosen geometry gates.
- Rebuilding the PageSpatialMap from the same archive/runtime produces the same digest; archive, P1 profile v6 and P2 index digests are unchanged.
- Explicit-marker/Unicode script grammar cases do not depend on the deferred M1-B 0.5 measurement; geometry-only raised-glyph cases remain unresolved.

No P1 profile v7, no new capture facet, no OCR, no pixel-level visibility/occlusion, no exact text-matrix/CTM recovery, and no arbitrary-affine completeness claim are part of this implementation.
### 6.8 Region hypotheses and owner/region boundaries — reuse existing page layout

Part 24 §4.4 requires overlapping, revisable region hypotheses; regions are spatial context, not source owners or hard partitions. The current code already has the correct inputs:
- `PageLayoutMap` supplies page-region/column candidate IDs and traversal positions.
- `NotationPageRegionReference` stores a region candidate ID, traversal index and column candidate IDs.
- `NotationRelationshipCandidate` and `PageGeometryCandidate` retain source/target region references.
- `RowHypothesis` preserves maximal cliques of overlapping page-y intervals and explicitly records `single_owner`, `cross_owner` or `contains_unattributed`, including competing memberships.

Do not create a second page-layout map or a new region-detection pipeline. Extend the existing `_geometry_seed_specs` and `NotationJointGraph`:
1. A geometry-seeded region/group node references the exact contributing page-region candidate IDs, row-hypothesis IDs, source observation IDs, token IDs, owner path and coordinate space. Add `page_region_candidate_ids` and `row_hypothesis_ids` to the internal `NotationJointGraphNode` and `GeometrySeededParseRequest`; include them in identity.
2. Region membership is many-to-many. One observation may belong to multiple overlapping region candidates; preserve each membership and its traversal/column metadata. Do not flatten overlapping regions into a disjoint partition or select one region by nearest center.
3. A notation region may combine adjacent/overlapping page regions or rows when the exact same canonical owner and coordinate-space contracts permit it. A multi-line equation or matrix may span multiple page-layout region candidates. Region boundaries alone do not reject the composition.
4. The canonical owner is a hard boundary. A notation group may not cross paragraph/list-item/table-cell/standalone owner paths unless an existing upstream owner relationship explicitly authorizes it. `RowHypothesis.owner_scope != "single_owner"` is never a direct notation-attachment scope; retain it as page-layout context only.
5. New evidence creates a new deterministic group/hypothesis ID with parent candidate IDs and provenance; do not mutate the prior region hypothesis or source observations. The global solver may invalidate or supersede a derived grouping, but must preserve its prior record and reason.
6. Parse requests consume the ordered text tokens within the selected region hypothesis; drawing/path/image observations remain non-contiguous geometry components and are linked through relationship IDs, never inserted as synthetic grammar tokens.
7. Region enumeration is bounded by the existing graph edge/comparison and geometry-request limits. A limit preserves the emitted groups plus frontier digest and marks the joint result incomplete.

**Tests:** one expression spanning two overlapping page regions within a paragraph owner; a multi-line matrix spanning distinct region/row hypotheses; the same visual geometry split across two paragraph owners (must not join); a row hypothesis containing multiple owners (context only); one observation belonging to two overlapping region candidates; and shuffled region input order yielding identical IDs/order. These tests prove reuse of existing SD-18 context without converting it into mathematical ownership.

## 7. Implementation sequence aligned to the approved five-step roadmap

Part 29 owns the five delivery steps. This document refines the M2/M3 implementation contracts inside Steps 1–3 and specifies the Step 4 hand-off; it does not create new milestones or change scope.

| Approved step | Work-package ownership | This design's implementation content | Exit evidence |
|---|---|---|---|
| **1 — Define and qualify capability** | M2-02, M2-03 | G16 oracle/qualification; source and family evidence inventory; threshold qualification corpus; P4-derived quad/runtime qualification and explicit transform-support classification | Human-reviewed source-bound labels, family × construct × owner coverage, matched/held-out controls, exact P1/P2 and owner correspondence |
| **2 — Generate joint syntax and geometry hypotheses** | M2 / SD-05 | G01–G07, G11; bounded P4-derived glyph quads from archived v6 RAWDICT (no P1 capture change); exact production admission; depth-safe SPPF materialization; recursive arrays/systems; full owner-scoped geometry pair candidates; neutral policy measurements | Deterministic bounded SPPF/geometry candidates, complete source accounting, alternatives preserved, no role inferred from grammar or geometry alone |
| **3 — Resolve expression structure globally** | M3 / SD-06 and SD-07 | G08–G12; direct vs recursive ownership; radicals/accents/operator/array/system hypotheses; bounded tuple enumeration; resolver fixed point in existing `reconstruct_notation_jointly` | Globally consistent accepted structures or retained ambiguous/unresolved alternatives; complete enumeration or explicit limit outcome; no greedy deletion |
| **4 — Compose notation into canonical owners** | M4, M5 / SD-08 and Stage 4_T cell-owner contract | G15; external artifact v2.0/internal reconstruction split; A/B baseline preservation; paragraph/list/table-cell owner boundaries; incomplete source retention | Existing canonical builder composition contract passes; exactly one Equation per complete expression; ambiguous complete expression has no disputed projection; incomplete content remains source-backed |
| **5 — Display, render and certify** | M6 / SD-09 | Outside this M2/M3 design except for the external `NotationLayoutOutcome` hand-off | Separate display-layout/rendering qualification and full Stage 4_M certification under Part 29 |

### 7.1 Engineering implementation order within Steps 1–4

1. Freeze model/schema decisions: `NotationPolicyContext`, `NotationEnumerationReport`, `NotationStructureHypothesis`, `NotationGeometryParseEvidence`, `SD05ProductionAdmission`, internal `NotationReconstructionDetail`, external `NotationArtifact` v2.0. Update model identity and schema tests.
2. Implement bounded P4-derived character quads from the archived v6 RAWDICT in `build_page_spatial_map` using the matching PyMuPDF runtime and the same 50,000 cap as candidate tokens. Do not change P1 profile v6, reopen the PDF, or claim arbitrary affine/CTM recovery.
3. Implement materializer depth-safe memoization and complete diagnostics (6.4), then exact production admission/child-role mapping and recursive array/system productions (6.5).
4. Implement owner-scoped full pair enumeration, visibility extension, overlapping region references, neutral script/fraction candidate enumeration and P4-derived local-basis measurements (5.6/6.7). Keep existing page-wide geometry candidates for layout context.
5. Invoke the existing P3 `notation_claims` specialist once per candidate set through `SpecialistRunner` and enforce candidate→claim→terminal bijection (6.2.3). The result is provenance for the resolver, not a semantic score.
6. Implement family-policy scale measurement and evidence-only adjudication (5.5) for all construct families. Do not select numeric thresholds until Step 1/M2-03 human labels and held-out qualification exist. Script geometry features may be recorded to preserve candidate alternatives, but M1-B's deferred 0.5 measurement/baseline reference is excluded from calibration and cannot accept/reject attachment. Explicit marker/Unicode script syntax may establish vertical role; base attachment still requires unambiguous source-order grammar or remains unresolved.
7. Implement direct/recursive ownership and all structural prerequisite validators (6.5.2), then the bounded fixed-point agenda in the existing `reconstruct_notation_jointly` (5.11).
8. Split internal reconstruction detail from external artifact (5.10), then validate the existing canonical composition adapter and A/B immutability contract (6.2). Do not wire a second pipeline or bypass existing owner/source accounting.
9. Run focused unit tests, native-PDF generator tests, source-oracle tests and canonical composition integration tests in the repository's configured environment. Record branch commit, runtime/dependency versions, fixture manifest, command, result and any skipped/xfail status. Then run independent human adjudication and held-out qualification; CI alone does not qualify semantic thresholds.

### 7.2 Binding scope and non-goals

- Native PDF only. G13/G14 and OCR expansion are excluded by the binding scope decision.
- Do not add OCR/vision, image-to-math recognition, a second document pipeline, a new canonical tree, a new source index, or a parallel page-layout engine.
- Reuse existing `PyMuPDFPageCaptureWorker`, P1/P2 archive/source index, `PageSpatialMap`, `PageLayoutMap`, `NotationRelationshipGraph`, `NotationCandidateSet`, bounded Earley/SPPF, `resolve_notation_candidates`, `reconstruct_notation_jointly`, `NotationClaimStage`, `CanonicalDocumentBuilder` and `EquationPayload` contracts.
- New modules are limited to the missing shared contracts/helpers identified in this document; they are not new orchestration stages.
- No numeric threshold is production-qualified in this design. All initial family profiles are evidence-only. Resource caps are engineering limits and cause explicit incomplete outcomes.

## 8. Adversarial closure and remaining gates

### 8.1 Verified and specified in this pass

- Inspected the 150 literal `GrammarProduction` declarations, the 31 transparent productions, current prefix/family admission filters, terminal vocabulary, and the AST materializer.
- Identified depth-dependent memoization, cycle/incomplete-result caching risk, and missing expansion diagnostics; specified remediation and traversal-order regressions.
- Audited current array/system productions and missing multi-row row/column terminals; specified eight nonempty recursive productions and geometry-only matrix composition.
- Inspected existing LOS candidate basis/visibility behavior and corrected the proposal to extend it rather than create a parallel LOS model.
- Inspected current relationship pair enumeration; rejected page-wide all-pairs as a production strategy, specified typed owner-scoped family generators, and retained brute-force all-pairs only as a small-fixture parity oracle alongside existing nearest-neighbor evidence.
- Inspected current script/fraction thresholds and component-exclusivity logic; specified neutral candidate retention, bounded alternatives and evidence-only policy migration.
- Inspected current v6 capture fields; specified bounded P4-derived PyMuPDF character quads from archived RAWDICT, with no P1 profile change. Arbitrary affine/CTM recovery remains an explicit non-claim, and M1-B's deferred 0.5 measurement is not recalibrated.
- Inspected current `NotationArtifact` model and adapter; identified and specified the external/internal artifact boundary correction.
- Inspected current `reconstruct_notation_jointly`; specified the missing bounded feedback loop inside the existing function.
- Reviewed the relevant governing sections of Parts 24–30, including Part 25 artifact constraints, Part 27 M1-B status, Part 28 M2-03 oracle state, and Part 29 five-step sequencing. The reviewed code baseline is pinned in §1; subsequent commits changed only this design document.

### 8.2 Still open — do not claim implementation-ready qualification

1. **M1-B script-position deferral:** the 0.5 measurement/baseline-reference qualification remains deferred and unqualified. The M2 calibrator must not use it. Geometry-only script/base attachment remains unresolved; exact marker/Unicode syntax may be accepted only when grammar and owner/source prerequisites identify the base without geometry. P1 capture remains profile v6; no v7/facet change is part of this design.
2. **Semantic oracle:** current M2-03 AI adjudication is provisional, owner visual review is not semantic gold, canonical owner paths are missing for the 44-case packet, five v1 cases are invalidated, and two cases remain open. No numeric family thresholds can be qualified from this corpus.
3. **Independent held-out corpus:** six imported pages from one TeX document do not provide broad document-level generalization. A source-bound human-adjudicated corpus and predeclared family-specific acceptance targets remain required.
4. **Full prior-document audit:** relevant governing sections of Parts 24–30 were reviewed, but this pass did not perform an exhaustive line-by-line audit of every section and appendix. Any further conflict discovered in those authoritative documents supersedes this proposal and must be reconciled before coding.
5. **Runtime/application adoption:** the v1 mapper/A/B/P2 and table composition paths were inspected; the application `PipelineOrchestrator` path does not currently establish notation-stage invocation or persistence. Step 4 adoption remains a gated integration task, not a claim that the application already consumes notation artifacts.
6. **Code/test execution:** no application code was changed and no tests were run during this design pass. All proposed model, capture, parser, resolver and composition changes require implementation and validation.
7. **Production semantics:** the 150/150 production manifest is a design classification, not empirical production acceptance. New productions, role maps, prerequisite validators and family policies require tests and independent evidence before they can authorize accepted structures.

### 8.3.1 Per-gap design completeness matrix

Status meanings: **Specified** means the bounded M2 implementation contract is detailed enough to code without inventing behavior; it does not mean implemented or qualified. **Partial** means a concrete design dependency or required source contract is still missing. **Excluded** means intentionally out of M2 scope. Code status below refers to the pinned source baseline in §1; subsequent branch commits changed only this document.

| Gap | Design completeness | Existing-code position | Qualification / unresolved item |
|---|---|---|---|
| G01 native capture evidence | **Specified for bounded P4-derived character quads and qu point preservation.** No P1 schema/profile change. | Existing capture/archive and spatial map; new quad derivation and qu preservation are not implemented. | Runtime API/version and geometry metamorphic tests pending; arbitrary CTM remains out of scope. |
| G02 RAWDICT/trace correlation | **Specified conservatively in §G02.1.** Exact source/coordinate/font/text matching only; no forced join or Unicode rewrite. | Independent RAWDICT/trace observations exist; correspondence model/builder is not implemented. | No tests executed; exact-match coverage and ambiguity behavior need fixture qualification. |
| G03 local geometry and uncertainty | **Partial.** Rotation-aware direction frame, derived quad basis and interval propagation are specified. | Existing projected bbox/line geometry and provisional font-size cohort; no derived character quads or full transform chain. | M1-B script attachment remains deferred; arbitrary affine/shear/reflection is not supported or claimed. Full generalized affine invariance is not complete. |
| G04 optional font metrics | **Specified as unavailable-by-default.** No font loader, TFM/MATH inference or fuzzy font identity. | Trace font name/size exists; embedded font resource identity and MATH metrics do not. | Future metrics are optional, separately sourced and separately qualified; not an M2 blocker for syntax candidates. |
| G05 region and owner scope | **Partial for accepted ownership; candidate association is specified.** Exact source-owner attribution remains authoritative; a fail-closed region/layout candidate bridge for unowned drawings is specified in §§6.2.1.1–.4. | PageLayoutMap is owner-neutral; canonical region overlays exist, including table-cell adapter; mapper marks native drawing objects unsupported_by_mapping_contract; relationship attribution currently uses canonical source links or text page-root fallback. | Region-derived owner candidates remain unattributed and cannot satisfy hard owner_scope. A separate owner-association rule needs independent held-out qualification before drawing-derived structures can be accepted. |
| G06 script candidates | **Specified for exhaustive bounded candidate retention and syntax-only acceptance.** Geometry is explicitly evidence-only under M1-B deferral. | Existing neutral script candidates and provisional .5 gate; new enumeration/policy migration is not implemented. | Geometry-dependent base selection remains unresolved until M1-B is separately reopened and qualified. |
| G07 rule/vector evidence | **Partial.** Primitive measurement and neutral-pair schema are specified; semantic marker roles are candidate-only. | Existing line/cubic drawing observations and neutral candidates; qu point preservation is absent. | Shares G05 drawing-owner attribution blocker; marker-role precision/recall needs independent labels. |
| G08 recursive ownership | **Specified.** Direct vs transitive ownership, acyclicity, schema registry, alternatives and conflict rules are defined. | Current fraction exclusivity is flat/shared-token based; new hypothesis/ownership validator is absent. | Nested/sibling/cycle property tests and independent structure labels pending. |
| G09 accents | **Partial.** Candidate-only native-shape hypothesis path is specified; no accepted accent identity/meaning rule. | Drawing observations exist; no qualified shape-to-symbol recognizer or accent attachment rule. | Shares G05 owner-attribution blocker; held-out shape and base-attachment qualification is required before recognition. |
| G10 radicals | **Partial.** Lexical radical and candidate-only sign/vinculum/index/radicand structure are specified; vector hook/vinculum acceptance is not. | Radical lexical grammar exists; hook/vinculum assembly and degree geometry are not qualified. | Shares G05 owner-attribution blocker; radical marker/extent qualification remains open. |
| G11 grammar and domain coverage | **Specified for target grammar 1.19.** The manifest is 171/171 unique: 147 unchanged current declarations mechanically match source; 24 additions match the exact grammar definitions in §§6.5.3.1/.4; three old script productions are removed; indexed-radical and atom-count RHS changes plus five prerequisite/owner-gate attribute changes are explicit. Exact child/token/marker role maps and admission validators are defined. | Current code remains grammar 1.18 with 150 declarations, prefix/family filters and current materializer; target registry is not implemented. | Parser/materializer tests and independent family qualification pending. Do not claim target grammar 1.19 exists in code until the registry, RHS, validators and materializer changes are implemented and tested. |
| G12 joint ambiguity/fixed point | **Specified.** Existing reconstruction function, hypotheses, evidence feedback, stable agenda and fail-closed budgets are defined. | Existing one-pass joint graph/geometry-seeded parsing; no resolver feedback fixed point. | Determinism, convergence, truncation and semantic selection tests pending; no production qualification claim. |
| G13 OCR/recognizer admission | **Excluded.** No new OCR/recognizer/provider/crop pipeline in M2. | Existing application OCR provider is outside V1 notation integration. | Remains excluded; image-only math is reported unsupported. |
| G14 multimodal fusion | **Excluded.** No OCR/native fusion or multimodal confidence calibration in M2. | Native observations remain separate; no V1 fusion path established. | Remains excluded; do not imply image-only content is handled. |
| G15 canonical composition | **Specified for the internal V1 vertical-slice adapter and atomic B composition in §6.2.3.** Application adoption is deliberately separate. | Existing A/B, P2, table/text/list/footnote components and EquationPayload adapter; notation invocation and atomic range replacement are absent. | Internal integration tests pending. Application caller/persistence/reload contract remains a separate gated task. |
| G16 qualification | **Partial.** Oracle/test architecture and reporting dimensions are specified; corpus/labels/targets are not sufficient to qualify thresholds. | Existing source-oracle scripts, PDF generator and tests; CI coverage has gaps. | Independent held-out human labels, predeclared per-family operating points, confidence intervals and CI execution remain blockers. |

**Current overall result:** 9 gaps have a bounded design contract (G01, G02, G04, G06, G08, G11, G12, G13, G14) subject to tests/qualification; 7 remain partial (G03, G05, G07, G09, G10, G15, G16). “Specified” does not mean production-ready. In particular, G05 currently blocks acceptance of drawing-derived G07/G09/G10 structures; G11 blocks claiming the generalized grammar admission registry is fully enumerated; G16 blocks any empirical threshold promotion.

### 8.3 Implementation-readiness decision

**The design is not yet implementation-ready as a whole.** The per-gap matrix in §8.3.1 records eight partial items and the exact blockers. Do not start a coding agent on end-to-end accepted-notation implementation from this document until G05 owner-association qualification and the affected G07/G09/G10 shape-role acceptance contracts are closed. G11's target grammar admission manifest is now specified, but its code implementation and tests remain outstanding. The specified portions may be implemented independently only where their stated dependencies are satisfied. No threshold may be promoted and no drawing-derived structure may be accepted while its qualification/owner scope remains unresolved. This replaces the earlier overbroad statement that the document was already a detailed implementation specification.

## 9. Repository evidence index

All links pinned to reviewed commit:

- [P1 capture](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/capture/pymupdf/page_capture.py)
- [Spatial evidence](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_evidence.py)
- [Relationships and script evidence](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_relationships.py)
- [Resolver grouping](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_resolver.py#L397-L735)
- [Fraction resolver](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_resolver.py#L801-L1147)
- [Fraction exclusivity](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_resolver.py#L1429-L1481)
- [Candidate generation](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_candidates.py)
- [Grammar](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_grammar.py)
- [Earley](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_earley.py)
- [Joint reconstruction and payload adapter](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_reconstruction.py#L1909-L2118)
- [Notation models](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/models/v1/notation.py)
- [Registry](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/registry.py)
- [P3 notation claims](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_claims.py)
- [P2 source observation index](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/inventory/source_observation_index.py)
- [Archive-to-mapper adapter](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/mapper/archive_adapter.py)
- [Canonical document mould and sealed A/B baselines](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/mapper/canonical_document_mould.py)
- [Canonical document builder](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/builder.py)
- [Existing table composer](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/tables/composer.py)
- [Application document runner](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/document/runner.py)
- [Application pipeline factory](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/factory.py)
- [P3 claim tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/specialists/test_notation_claims.py)
- [Grammar tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/specialists/test_notation_grammar.py)
- [Reconstruction tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py)
- [Relationship tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/specialists/test_notation_relationships.py)
- [Composition contract tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py)
- [Capture contract tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/test_capture_contracts.py)
- [PyMuPDF capture tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/test_pymupdf_capture.py)
- [Source observation index tests](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/test_source_observation_index.py)
- [Existing OCR provider path](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/document/ocr_provider.py) (tree verified only)
- [Generalized parser design](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/docs/chatgpt/designs/canonical-document-assessment/30-pipeline-v1-p4-stage-4m-m2-generalized-parser-design.md) (tree verified; fresh detailed review pending)
- [Earlier focused CI](https://github.com/balajit/learning_platform/actions/runs/50386911787)
