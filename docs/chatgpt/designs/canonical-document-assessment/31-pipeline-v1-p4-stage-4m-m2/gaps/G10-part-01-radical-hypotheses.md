<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G10 continuation — radical hypotheses

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.5.3.10 — 6.5.3.10 Radical hypothesis enumeration and feature schema

## Original source blocks

<a id="src-b0105"></a>
<!-- SOURCE_BLOCK_START id="B0105" sha256="ec743b276e08c9951d61f16dc581d7525ab3525d514c77db2d5dd928ab277ab7" -->
#### 6.5.3.10 Radical hypothesis enumeration and feature schema

Reuse the current grammar productions sd05.expression.radical.v1 and sd05.expression.indexed_radical.v1, their existing RHS role maps, NotationStructureHypothesis(structure_kind="radical"), NotationMarkerRoleReference, owner_scoped_geometry_pair and RadicalMathFamilyPolicy. Do not add RadicalAssemblyCandidate, build_radical_assembly_candidates, measure_shape_join or a new pipeline stage.

**Grammar-root radical:**
- For sd05.expression.radical.v1, origin_kind="grammar_root", root_production_id and grammar_root_node_id are the exact packed-forest root IDs, one marker reference role=radical_sign points to the exact @radical text token with consuming=true and exact P3 claim coverage, and one direct radicand child_hypothesis references the exact Expression child.
- For sd05.expression.indexed_radical.v1, preserve the exact RHS order: one radical_index direct child/token assignment from ScriptOperand, one radical_sign marker reference from @radical, and one radicand direct child_hypothesis from Expression. The ScriptOperand must satisfy the sd06 script validator's explicit upper-role prerequisite; do not infer index direction from geometry.
- sd07.radical_scope validates exact RHS/child identity, same archive/page/coordinate space and exact owner_path for radical sign/index/radicand, source-order scope, disjoint direct leaf ownership and no unaccounted token. It does not require radicand bbox containment inside a radical-sign or vinculum bbox. The radicand may overhang either end of a vinculum.
- A radical_sign text token is sufficient for the lexical radical structure when the exact grammar root and owner/ownership prerequisites pass; radical_vinculum is optional. No visible rule does not invalidate an explicit lexical radical.

**Drawing-derived radical candidates:**
- A drawing component may be considered for radical_sign or radical_vinculum only when owner_attribution.status="attributed", its exact owner_path equals the radicand candidate owner, page/coordinate identity matches, and the source primitive is supported. Region-only/unique/ambiguous owner candidates remain unattributed and are handled only by local blockers.
- Retain competing radical_sign and radical_vinculum marker-role alternatives for every eligible drawing primitive with exact geometry. Do not classify a checkmark, V shape, table border or unrelated path as a radical; keep those as competing nonmath/other-marker alternatives until a qualified policy.
- A radical hook may be one path or multiple source-addressed components. A vinculum may be connected to the hook, disconnected, clipped, absent or represented by multiple paths. Preserve each exact source observation separately; a marker-role bundle is the deterministic digest of its ordered NotationMarkerRoleReference records. If one source path supports both hook and vinculum roles, retain both role alternatives referencing the same source observation; do not mutate, join or weld the path.
- For each eligible radical_sign marker candidate, enumerate every same-owner Expression root/token fallback in the exact coordinate space whose descendant text characters have owner_scoped_geometry_pair relations to the marker. For each radicand candidate, enumerate every compatible optional radical_vinculum candidate and every compatible radical_index candidate. Preserve the no-vinculum alternative.
- A drawing-derived radical hypothesis has origin_kind="source_synthesis", synthesis_rule_id="radical/drawing_marker_scope/v1", root_production_id=None and grammar_root_node_id=None. It contains one or more radical_sign marker references, one radicand direct child/token assignment, optional radical_index direct child/token assignment and zero or more radical_vinculum marker references. A grammar-root radical may also carry optional exact-owner drawing vinculum references without changing origin_kind.
- A geometry-only radical_sign/vinculum hypothesis is evidence_only until independently qualified. It cannot be projected to a recognized NotationArtifact merely because it is the sole candidate.

**RadicalMathFamilyPolicy feature schema radical/v1:** all numeric values are nullable finite measurements with units, basis, uncertainty and provenance; unavailable is never zero.
- Radical sign: provider primitive kind, exact points/bounds, height/width, projected u/v extent, hook endpoint coordinates, local tangent/angle candidates, connected-component count, stroke/fill, stroke width and paint sequence when captured.
- Vinculum: projected u length, v thickness, angle relative to common owner-line u, endpoint coordinates, endpoint-to-hook gaps, endpoint-to-radicand-edge gaps, stroke width, fill/stroke distinction, path-length basis and exact geometry evidence IDs.
- Radicand: projected u/v intervals and centroid from all descendant glyph quads/bounds in one common owner-line frame; left/right overhang relative to vinculum endpoints (signed pt and divided by local scale); normal gap from vinculum (signed pt and divided by local scale); radicand width/height and local scale. Use the common-frame rules from the fraction section; never aggregate dimensionless per-glyph coordinates across tokens.
- Hook/vinculum assembly: endpoint_gap_pt, endpoint_gap_over_local_scale, endpoint_gap_over_stroke_width (only when same-coordinate stroke width is available), tangent_angle_delta_rad, endpoint direction alternatives, same_path_boolean only when exact parent path identity proves it, separate_path_component_count and connectedness_status (same_source_path, separate_source_paths, unknown). No distance ratio is a hard weld rule.
- Index: exact ScriptOperand source/role, vertical-role evidence, index/radicand scale ratio, relative u/v offsets and competing preceding-power assignment IDs. If the index/base attachment depends on geometry, preserve both interpretations; do not accept the radical_index role from geometry alone.
- Context/provenance: radical/radicand/index/vinculum observation/token/claim IDs, exact owner path, coordinate space, supporting owner_scoped_geometry_pair/PageGeometryCandidate IDs, P2/P3 digests, policy context/digest and feature schema version.

**Remove current irreversible rules:** remove the fixed 0.15em radical hook/vinculum weld formula and strict radicand bbox containment as acceptance/rejection rules. Preserve endpoint distance/local scale and endpoint distance/stroke width as separate raw/normalized features. Font kern/assembly data is unavailable under current capture; do not synthesize it or make it a prerequisite. Preserve overhang and nested-radical alternatives.

**Degree-versus-preceding-power ambiguity:** for sequences such as 2^3√x, retain both the grammar/ownership-valid preceding Power interpretation and the indexed-radical interpretation when both can be formed from exact source tokens. An index requires an explicit upper ScriptOperand or exact homogeneous Unicode superscript role immediately in the indexed_radical RHS position; a preceding power's exponent cannot be silently reassigned to radical_index. If source/owner grammar cannot distinguish, disposition is ambiguous/unresolved. Do not choose by nearest glyph or relative size.

**Bounded enumeration:** stable order is radical_sign candidate ID, radicand root ID, radical_index root ID (null first), vinculum candidate ID (null first), then degree/power alternative ID. Call shared budget.compare before each candidate tuple and budget.emit before each hypothesis. Cap is max_candidate_tuples=100,000; do not allocate the Cartesian product first. On exhaustion preserve emitted hypotheses and NotationEnumerationReport, mark incomplete and prohibit accepted/unique output.

**Required tests:** √x with and without visible vinculum; indexed/nth radical with explicit upper index; nested radicals; radical sign text glyph versus drawing path; one path serving hook and vinculum; disconnected hook/vinculum; clipped and multiple-path vincula; radicand shorter/longer than vinculum; left/right overhang; rotated/sheared text; missing stroke width; endpoint gaps with different local scales; 2^3√x degree-versus-preceding-power ambiguity; checkmark/V/table-border false candidates; owner mismatch; region-only/unowned drawing blocker; no path mutation; budget boundary/exhaustion. Assert no 0.15em gate and no strict bbox containment.

<!-- SOURCE_BLOCK_END id="B0105" -->
