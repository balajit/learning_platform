<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# Shared context and source scope

[Master index](README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

<a id="src-b0001"></a>
<!-- SOURCE_BLOCK_START id="B0001" sha256="0f7cb5e07d29d17dbe4fb97691628db5483f8cbb5cec567ec5e68ea8a8e8a501" -->
# Stage 4M / M2 — Repository-grounded adversarial gap analysis

<!-- SOURCE_BLOCK_END id="B0001" -->

<a id="src-b0002"></a>
<!-- SOURCE_BLOCK_START id="B0002" sha256="491e6435abb40fc1ddfcda2293cc73d9c254846f81d57603f016fbf02adadd59" -->
## Binding scope decision — native PDF only (2026-12-19)

Owner decision: OCR expansion is out of scope. M2 delivery is limited to native PDF evidence, structural reconstruction, joint semantics, canonical integration and qualification. [G13](gaps/G13-recognizer-admission-excluded.md#src-b0020)–[G14](gaps/G14-multimodal-fusion-excluded.md#src-b0021) and all OCR/multimodal expansion portions of other gaps are excluded from implementation, acceptance gates and estimates; retained below solely as historical analysis, not an approved future milestone. No new recognizer, OCR adapter, raster recognition, fusion or provider qualification is required. Preserve existing behavior and report unsupported image-only content without claiming reconstruction. Native provenance and geometry qualification remain mandatory. This decision supersedes conflicting recommendations and scheduling language below.

**Reviewed code baseline:** `balajit/learning_platform`, `feat/dev_canonical_model_impl_p4`, commit `879bc6dca5546033852727afce9aa798dc057b5a`. The current branch head is the latest design-document commit; a GitHub compare from the reviewed code baseline to that head shows 29 commits and only this design document changed (no application or test source changes). **Status:** proposed technical design; qualification gates open. No implementation authorized by this document.

<!-- SOURCE_BLOCK_END id="B0002" -->

<a id="src-b0003"></a>
<!-- SOURCE_BLOCK_START id="B0003" sha256="3a2f6ad83ab75246a295846a3d4a1dd780b2cf46548cd91229e162f7210fd4c2" -->
## 1. Evidence and review boundaries

Inputs: project `Google-Report.txt`, `Google Feedback Summary.txt`, `github-url.txt`, `universal_pdf_equation_component_detection_parsing_design.html`, and `latex_geometry_experiment.zip`. The original Google report explicitly lacked repository access; its architectural assertions are hypotheses. The feedback summary records an earlier direct repository audit and independent experiment. This review reopened the Gemini design, inspected the original metric JSON, refreshed branch identity, enumerated the repository tree and retrieved the core notation modules and fraction exclusivity implementation. Findings based on the earlier audit are identified as baseline evidence; absence of a symbol in the inspected modules is not proof of absence throughout the repository. No tests were executed in this review. OCR provider capabilities are not independently verified. Proposed symbol names below are design contracts, not claims that those symbols already exist.

Repository references use the immutable [commit](https://github.com/balajit/learning_platform/tree/879bc6dca5546033852727afce9aa798dc057b5a). In this document S = `src/learning_platform/pipeline/v1/specialists/`, M = `src/learning_platform/models/v1/`. Line ranges refer to this commit. Severity P0 = correctness or integrity blocker; P1 = coverage/qualification blocker; P2 = expansion. Classification: E existing; X extension; Q qualification; N new capability; R reject proposal as stated. N means missing from the inspected V1 notation path, not necessarily the whole application.

<!-- SOURCE_BLOCK_END id="B0003" -->

<a id="src-b0004"></a>
<!-- SOURCE_BLOCK_START id="B0004" sha256="b153dc6afb1c3840dea4d73739b5fd8e54fe9c89ebdfeba2cfee61de3b6b4579" -->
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

<!-- SOURCE_BLOCK_END id="B0004" -->

<a id="src-b0005"></a>
<!-- SOURCE_BLOCK_START id="B0005" sha256="2d776b9785718c32e5289918d60dcc364a62b03da2b200ddc470093176fe1538" -->
## 3. Existing architecture and capability mapping

Retain P1 capture → P2 source index/spatial map → relationship graph → token lattice and bounded Earley/SPPF → neutral resolver + geometry-seeded parse roots → joint graph and interpretations → EquationPayload → canonical composition. Do not introduce a second source index, parser, independent authoritative SLT, or parallel document tree.

| Gemini capability | Existing repository anchor | Status / gap |
|---|---|---|
| RAWDICT, trace, drawing, bboxlog capture | `capture/pymupdf/page_capture.py` 210–320,413–520 | E; [G01](gaps/G01-reuse-existing-native-capture-evidence.md#src-b0007) |
| independent source identities | S `notation_evidence.py::build_page_spatial_map`, `SpatialObservation`, `PageSpatialMap` | E; [G02](gaps/G02-evidence-correlation-and-lexical-fidelity.md#src-b0008) |
| page rotation and local line projection | S `notation_relationships.py::_line_metadata`, `_project_point`, `_project_bounds` | E/X; [G03](gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010) |
| font resources, TFM/MATH, CTM | capture + `_span_font_sizes_by_source` | X/N; [G01](gaps/G01-reuse-existing-native-capture-evidence.md#src-b0007),[G04](gaps/G04-optional-font-metrics-are-unavailable-evidence.md#src-b0011) |
| ink bbox fallback, Type3/CMap health | capture + spatial observations | X; [G01](gaps/G01-reuse-existing-native-capture-evidence.md#src-b0007),[G02](gaps/G02-evidence-correlation-and-lexical-fidelity.md#src-b0008) |
| region triage / columns | `PageLayoutMap`, owner attribution, `NotationScopeQualification`, `PageGeometryCandidate` | E/X; [G05](gaps/G05-region-admission-and-scope-in-the-existing-page-graph.md#src-b0012) |
| pair-local scripts, nested and competing bases | `ScriptPositionEvidence`, `NeutralScriptBaseCandidate`, `NeutralScriptAttachmentCandidate`, `_neutral_script_attachment_candidates` | E/X/Q; [G03](gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010),[G06](gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013) |
| raised roles, prescripts, isotope/tensor slots | `NotationLexicalAlternative`, `GrammarToken`, `NotationInterpretation` | X/Q; [G06](gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013),[G11](gaps/G11-structural-and-domain-coverage.md#src-b0018) |
| rule primitives, stroke/rectangle | `SpatialObservation`, `NotationRelationshipCandidate`, `_fraction_decisions` | E/X; [G07](gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md#src-b0014) |
| nested fraction ownership | `_resolve_fraction_component_exclusivity`, `ResolvedNotationStructure` | X; [G08](gaps/G08-recursive-containment-versus-direct-ownership.md#src-b0015) |
| accents, arrows, hats, dots, bars | drawing evidence + graph + grammar | X; [G09](gaps/G09-accent-hypotheses-and-marker-models.md#src-b0016) |
| radical glyph, hook, vinculum, degree | `_RADICAL_OPERATORS`, `_GRAMMAR_RADICAL`, graph | E lexical/X spatial; [G10](gaps/G10-radical-scope-and-marker-evidence.md#src-b0017) |
| large operators, calculus, evaluation bars | `_LARGE_OPERATORS`, grammar, joint interpretations | E lexical/X/Q; [G11](gaps/G11-structural-and-domain-coverage.md#src-b0018) |
| fences, extensible glyphs, matrices, bra-ket | `_OPEN_TO_CLOSE`, grammar, row hypotheses | E partial/X; [G11](gaps/G11-structural-and-domain-coverage.md#src-b0018) |
| units, chemistry, confusables | `_lexical_alternatives`, `UNIT_VOCABULARY_VERSION`, `chemical_symbol_segments` | E/X/Q; [G02](gaps/G02-evidence-correlation-and-lexical-fidelity.md#src-b0008),[G11](gaps/G11-structural-and-domain-coverage.md#src-b0018) |
| bounded SLT/SPPF | `build_sd05_token_lattice`, `parse_notation_tokens`, `PackedParseNode`, `NotationPackedForestNode` | E; [G12](gaps/G12-joint-ambiguity-resolution-and-existing-graph.md#src-b0019) |
| semantic lifting and prose context | `NotationExpressionNode`, `NotationInterpretation`, `NotationConstraint`, `_make_interpretation` | E/X; [G12](gaps/G12-joint-ambiguity-resolution-and-existing-graph.md#src-b0019) |
| outlined glyphs / shape recognition | drawing observations; no qualified recognizer established | N; [G09](gaps/G09-accent-hypotheses-and-marker-models.md#src-b0016),[G13](gaps/G13-recognizer-admission-excluded.md#src-b0020) |
| raster OCR / deskew / fusion | tree contains `pipeline/document/ocr_provider.py`; V1 notation adapter not established | N integration; [G13](gaps/G13-recognizer-admission-excluded.md#src-b0020),[G14](gaps/G14-multimodal-fusion-excluded.md#src-b0021) |
| provenance / uncertainty | `NotationSourceReference`, `NotationSourceRange`, `ScriptPositionEvidence` | E/X/Q; [G02](gaps/G02-evidence-correlation-and-lexical-fidelity.md#src-b0008),[G03](gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010),[G14](gaps/G14-multimodal-fusion-excluded.md#src-b0021) |
| canonical output | `equation_payload_from_notation_artifact`, `EquationPayload.notation_artifact`, `SpecialistRegistry`, `SpecialistRunner` | E/X/Q; [G15](gaps/G15-canonical-composition-and-orchestration.md#src-b0022) |
| regression / CDM | source oracle scripts, existing notation tests | E/X/Q; [G16](gaps/G16-qualification-infrastructure.md#src-b0023) |

<!-- SOURCE_BLOCK_END id="B0005" -->

<a id="src-b0006"></a>
<!-- SOURCE_BLOCK_START id="B0006" sha256="2fff397ab697c49988f2656020469710e0e6dae2d163881e3ac08d8012de7106" -->
## 4. Gap register and implementation contracts

**Normative cross-gap contract:** sections 5.1–5.3 govern every empirical decision below. [G03](gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010)/[G04](gaps/G04-optional-font-metrics-are-unavailable-evidence.md#src-b0011) supply measurements and optional metric evidence; [G05](gaps/G05-region-admission-and-scope-in-the-existing-page-graph.md#src-b0012) supplies scope; [G06](gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013)/[G07](gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md#src-b0014)/[G09](gaps/G09-accent-hypotheses-and-marker-models.md#src-b0016)/[G10](gaps/G10-radical-scope-and-marker-evidence.md#src-b0017) produce hypotheses with adjudication references; [G08](gaps/G08-recursive-containment-versus-direct-ownership.md#src-b0015) enforces direct ownership and acyclicity per interpretation; [G11](gaps/G11-structural-and-domain-coverage.md#src-b0018)/[G12](gaps/G12-joint-ambiguity-resolution-and-existing-graph.md#src-b0019) consume alternatives jointly. [G15](gaps/G15-canonical-composition-and-orchestration.md#src-b0022) persists the existing artifact and payload; [G16](gaps/G16-qualification-infrastructure.md#src-b0023) qualifies candidate recall separately from final decisions. Proposed symbols are not automatically approved new modules. [G13](gaps/G13-recognizer-admission-excluded.md#src-b0020)/[G14](gaps/G14-multimodal-fusion-excluded.md#src-b0021) are excluded. No empirical rejection is permitted without independent qualification.

<!-- SOURCE_BLOCK_END id="B0006" -->
