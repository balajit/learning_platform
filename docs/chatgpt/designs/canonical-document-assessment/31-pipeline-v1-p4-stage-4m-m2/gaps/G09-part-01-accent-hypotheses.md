<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G09 continuation — accent hypotheses

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.5.3.9 — 6.5.3.9 Accent hypothesis enumeration and feature schema

## Original source blocks

<a id="src-b0104"></a>
<!-- SOURCE_BLOCK_START id="B0104" sha256="d68a947575ba03b99c2d46e09ec3ead008e50a787230cf043dbabd8b51d0088f" -->
#### 6.5.3.9 Accent hypothesis enumeration and feature schema

Reuse the existing NotationStructureHypothesis(structure_kind="accent"), NotationComponentRoleAssignment(role="accent_base"), NotationMarkerRoleReference(role="accent_mark"), PageGeometryCandidate, owner_scoped_geometry_pair and AccentMathFamilyPolicy. Do not add ShapeHypothesis, AccentAttachmentCandidate, a shape-recognition stage or a second marker model.

**Marker source forms:**
- Unicode combining mark in the same RAWDICT token as its base: create a non-consuming NotationMarkerRoleReference with source_token_id set, source_text_codepoint_range identifying the exact combining codepoint sequence, consuming=false, empty claim_coverage and component_role_assignment_id pointing to the consuming accent_base assignment. The base token remains unchanged; the base projection is derived by concatenating the token's exact SpatialObservation.text values in source order and omitting only the referenced codepoint range from the named source observation. No normalization, case folding or grapheme resegmentation is allowed. No geometry-based attachment decision is required to establish this within-token relation.
- Standalone text accent-marker tokens are not recognized in this implementation. The inspected token builder groups backslash punctuation separately from the following alphabetic run, and the current SD05 grammar has no accent production. Therefore TeX-like sequences such as \\hat remain ordinary lexical alternatives/unconsumed source; do not combine them into a synthetic marker token or claim accent recognition. A future explicit macro grammar change must define exact source token boundaries, production IDs, marker role maps and P3 coverage in a separate grammar-version update.
- Native drawing/path marker: require exact owner-attributed drawing_component and source-addressed parent drawing evidence; create a non-consuming marker reference with source_token_id=None, empty claim coverage and exact geometry_evidence_id. An unowned/region-only drawing is excluded from accent synthesis and creates the local blocker described in [§§6.2.1.3–.5](../traceability/section-mapping.md#xref-a022cf25bb3c89d5).
- Preserve original token text, Unicode codepoint sequence, P2 observation ID, P3 claim IDs, provider primitive kind, exact source locator and coordinate space. Never normalize the source token or manufacture a glyph token from a drawing path.

**Base enumeration:**
1. For a text combining mark, the base is the same source token with the marker codepoint range excluded from its semantic projection. The exact codepoint offset is authoritative; do not run nearest-glyph geometry.
2. For a standalone text marker or exact-owner drawing marker, enumerate every token, complete/partial Expression root and composite multi-token expression in the same exact owner/page/coordinate space that has at least one owner_scoped_geometry_pair from the marker to one of its descendant text characters. Keep single-token, grouped-expression and composite-nucleus bases.
3. Do not choose the nearest base. Preserve all overlapping base candidates, all signed clearances, all possible accent-to-base groupings and stacked-accent order. If one accent could attach to either a single glyph or a multi-token nucleus, emit both hypotheses.
4. A source-derived hypothesis has origin_kind="source_synthesis", synthesis_rule_id="accent/marker_base_association/v1", root_production_id=None and grammar_root_node_id=None. It has exactly one accent_base direct child/token reference and one accent_mark marker reference. A combining mark may share its source token with the base only under the non-consuming codepoint-range invariant in [§5.9.2/§5.9.3](../traceability/section-mapping.md#xref-6e4b51239b159e08). A separate text marker consumes its own marker token; a drawing marker never consumes a text token.
5. Accent shape identity and accent meaning remain separate. Preserve competing shape labels (bar/overline, hat, arrow, dot, double-dot, tilde, vector stroke, unknown) as candidate attributes; semantic interpretations (mean, conjugate, vector, time derivative, unit vector, complex conjugate) are separate NotationInterpretation alternatives. The number of covered glyphs does not determine meaning.
6. The inspected current SD05 grammar contains no accent production, and the current tokenizer does not produce a single source token for TeX control words. Therefore only a Unicode combining mark with an exact within-token codepoint range uses source_synthesis rule accent/marker_base_association/v1 in this implementation; do not claim TeX macro accent recognition or invent a grammar production. The combining-mark relation may be accepted only when the exact codepoint range and base token are source-resolved and ownership invariants pass. A future macro grammar/tokenization change requires an explicit grammar-version/production-manifest update. A detached native drawing accent remains evidence_only until its family policy has independent labels and a qualified error/threshold model.

**AccentMathFamilyPolicy feature schema accent/v1:** preserve nullable finite measurements with explicit unit, frame, uncertainty and provenance:
- Marker geometry: primitive kind, provider points, bounds basis, fill/stroke, stroke width in provider units, path length only when exact, curvature/tangent alternatives for cubic paths, local orientation candidates, paint sequence when captured and geometry evidence ID.
- Base geometry: union u/v intervals of every base glyph quad in the common owner-line frame; glyph count; base token/root IDs; base projected width/height; local scale from [§5.5.3](../shared/01-family-policy-and-thresholds.md#src-b0037); frame basis and fallback status.
- Attachment: signed normal gap (positive separated, zero touching, negative overlap), gap/local-scale, overlap length, overlap ratio (only when denominator finite and positive), marker/base center offset, left/right overhang, marker span/base span ratio, endpoint-to-base-edge distances and per-character overlap/clearance vector. Keep the per-character vector; do not reduce it to nearest glyph.
- Grouping: single-glyph versus composite-root base ID, number/source-order of covered glyphs, whether marker span crosses whitespace or multiple tokens, alternative base IDs, stacked marker order and all ambiguity flags.
- Provenance: marker/base P2 observation IDs, source token IDs/codepoint range, P3 claim coverage, exact owner path, coordinate space, geometry evidence IDs, supporting owner_scoped_geometry_pair/PageGeometryCandidate IDs, P2/P3 digests, policy context/digest and feature schema version.
- For combining marks, geometric extent of the mark is not assumed to be separately captured from the base glyph quad; record geometry as shared/unavailable and let exact codepoint identity establish only the within-token relation.

**No irreversible geometry gates:** nearest-overlap, minimum overlap ratio, fixed gap, accent-width ratio, boldness, paint order and glyph count are not acceptance rules. A native drawing accent with incomplete marker/base evidence remains a candidate/unresolved hypothesis. AccentMathFamilyPolicy defaults to evidence_only; no geometry-only accent becomes recognized solely because it is the only candidate.

**Bounded enumeration:** stable order is marker reference ID, base hypothesis ID, base role assignment ID, accent shape alternative ID. Call shared budget.compare before each marker/base pair and budget.emit before allocating each hypothesis. On exhaustion retain emitted hypotheses plus exact NotationEnumerationReport, set completeness incomplete and prohibit accepted/unique output.

**Required tests:** combining acute/grave/circumflex/diaeresis in same token; TeX-like accent macro remains unconsumed/unresolved under current tokenization; overline single glyph and multi-token AB; widehat over composite nucleus; arrow crossing neighboring glyphs; dot and double dot; stacked accents; italic correction; rotated/sheared text; exact-owner vector stroke; unowned/region-only drawing blocker; bold heading; ambiguous single-glyph versus composite base; malformed/out-of-range codepoint offsets; Unicode normalization unchanged; shared token marker/base non-consuming ownership; budget boundary/exhaustion. Assert raw token bytes/codepoints and source IDs are unchanged.

<!-- SOURCE_BLOCK_END id="B0104" -->
