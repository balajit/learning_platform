# G10 — radical scope and marker-evidence contract

**Disposition:** design-complete for the bounded native-PDF radical-hypothesis contract below. This amendment supersedes immutable source blocks **B0017** (G10 gap definition) and **B0105** (radical hypothesis enumeration) only where explicitly stated. The decomposed baseline remains unchanged. This closes the design gap; it does not claim application implementation, drawing-owner qualification, or production readiness.

**Reviewed repository:** \`balajit/learning_platform\`, branch \`feat/dev_canonical_model_impl_p4\`, inspected HEAD \`3c29b61aa4b94362e6edae9f2ec807d9ee72934e\`.

## 1. Engineering findings

G10 is not a request for a radical recognizer or a second drawing-geometry subsystem. The repository already has lexical radical grammar, immutable native drawing observations, owner-attribution records, neutral geometry candidates, and bounded parser infrastructure. The missing behavior is the source-preserving, ambiguity-preserving radical hypothesis path and its exact contracts.

### Verified implementation facts

1. \`notation_earley.py\` already declares:
   - \`sd05.expression.radical.v1\`: \`Radical -> @radical Expression\`;
   - \`sd05.expression.indexed_radical.v1\`: \`Radical -> @script @radical Expression\`, with prerequisites \`sd06.script_attachment+sd07.radical_scope\`.
   The target grammar is not missing a radical production.
2. \`notation_candidates.py\` recognizes \`√\` as an operator/lexical operand boundary and the SD05 terminal projector recognizes \`√\`, \`∛\`, and \`∜\` as \`radical\`. Its tokenizer creates source-addressed tokens; it does not construct radical structures.
3. \`notation_relationships.py\` currently exposes \`provider_sequence\`, \`writing_direction_adjacency\`, \`cross_line_projection_overlap\`, and \`bounds_overlap_candidate\`. It does **not** expose \`owner_scoped_geometry_pair\`. Its drawing-to-text projection pass is currently limited to provider \`"l"\` components and emits neutral cross-line projection edges. \`PageGeometryCandidate\` is a nearest projection/diagonal candidate set, not an exhaustive pair universe.
4. \`notation_evidence.py::build_page_spatial_map\` creates one parent \`SpatialObservation(kind="drawing")\` and child \`drawing_component\` observations at exact nested locators \`("payload", "items", index)\`. The parent retains paint/style attributes; the child retains primitive kind, bounds, and supported provider points. A cubic's bounds are a conservative control-point envelope.
5. \`notation_relationships.py\` records owner attribution for observations. Its current attribution can be \`page_root_scope\` as well as \`canonical_source_address\`; G10 drawing admission must require the latter, not merely \`status == "attributed"\`.
6. \`notation_resolver.py\` currently has only \`fraction\` and \`script_attachment\` in \`StructureKind\`, and only those paths are resolved. There is no radical enumerator.
7. \`models/v1/notation.py\` does not currently define the proposed shared \`NotationStructureHypothesis\`, \`NotationComponentRoleAssignment\`, or \`NotationMarkerRoleReference\` types. They are design contracts, not existing runtime classes.
8. The current resolver's fraction path inspects drawing projection candidates and grammar candidates; it is not a general marker-role enumerator. Reusing its line-specific fraction heuristics for radical assembly would conflate fraction bars, radical vincula, accents, minus signs, table rules, and decoration.

### Actual deficiencies to solve

- No radical structure hypothesis path connecting exact SD05 grammar roots to direct \`radicand\`, optional \`radical_index\`, and radical marker references.
- No drawing-derived \`radical_sign\` / \`radical_vinculum\` hypothesis path using exact source-addressed primitives and canonical owner scope.
- No complete enumeration of all compatible radicand roots, optional index assignments, vinculum alternatives, and degree-versus-preceding-power alternatives.
- No exact parent drawing context contract at radical measurement time; child primitive geometry alone is insufficient to interpret stroke/fill/clip/paint fields.
- No radical/v1 feature provenance or distinction between unavailable measurements and numeric zero.
- No bounded radical tuple/hypothesis report and no explicit fail-closed integration contract.
- No tests proving overhang, nested radicals, disconnected/clipped rules, false marker candidates, or source immutability.

## 2. Binding architecture and non-goals

Retain the existing flow:

\`CaptureArchive/P2 → PageSpatialMap → PageLayoutMap/NotationRelationshipGraph → NotationCandidateSet/SD05 SPPF → shared structure hypotheses → existing joint resolver/reconstruction\`.

Reuse:
- \`SpatialObservation\`, \`PageSpatialMap\`, exact parent drawing context, and child \`drawing_component\` observations from G01/G07;
- \`NotationRelationshipGraph\`, \`PageGeometryCandidate\`, G03's \`owner_scoped_geometry_pair\`, and G05 canonical owner attribution/local blockers;
- the shared \`NotationStructureHypothesis\`, \`NotationComponentRoleAssignment\`, \`NotationMarkerRoleReference\`, structure-kind schemas, synthesis-rule registry, and \`RadicalMathFamilyPolicy\`;
- SD05 grammar roots and RHS role maps, including G11's exact indexed-radical mapping;
- the shared per-page joint-structure tuple budget and enumeration report.

Do **not** add:
- \`RadicalAssemblyCandidate\`, \`build_radical_assembly_candidates\`, \`measure_shape_join\`, a radical-only graph, a new parser/stage, a second marker model, or a second drawing capture/index path;
- synthetic grammar tokens for drawing paths;
- geometry mutation, path welding, endpoint snapping, or a source-path merge;
- a hard geometric acceptance threshold, including the old fixed \`0.15em\` hook/vinculum rule;
- a dependency on font kern/assembly metrics, OCR, raster recognition, or pixel-level visibility.

Geometry proposes alternatives. Grammar, source ownership, exact role mapping, and the existing joint solver remain authoritative. Welding is logical association only; each source primitive remains immutable and independently addressable.

## 3. Exact grammar-root contract

### 3.1 Unindexed radical

For \`sd05.expression.radical.v1\`:
- \`origin_kind="grammar_root"\`;
- \`root_production_id\` and \`grammar_root_node_id\` are the exact materialized SPPF root identities;
- exactly one \`radical_sign\` marker reference points to the exact \`@radical\` terminal token and its exact P3 claim coverage;
- the radical-sign terminal is consuming and is accounted exactly once by the grammar-root token coverage;
- exactly one direct \`radicand\` child-hypothesis assignment references the exact \`Expression\` RHS child;
- no \`radical_index\` assignment is permitted;
- optional drawing \`radical_vinculum\` references may be attached only under §4; they do not change the grammar-root origin.

A source-resolved radical-sign token plus its exact grammar root is sufficient for lexical radical syntax. A visible vinculum is **not** a prerequisite.

### 3.2 Indexed radical

For \`sd05.expression.indexed_radical.v1\`, preserve the exact RHS order:

\`("@script", "@radical", "Expression")\`.

- The \`@script\` terminal must be materialized by the exact SD06 \`ScriptOperand\` child/role contract and assigned directly as \`radical_index\`.
- The index must satisfy the explicit upper-role prerequisite in the SD06 validator. Unknown or mixed vertical evidence remains unresolved; geometry or glyph size must not invent \`upper\`.
- The \`@radical\` terminal is the exact consuming \`radical_sign\` marker reference.
- The \`Expression\` RHS child is the one direct \`radicand\` assignment.
- No index token may also be consumed as a preceding power inside the same hypothesis. Competing interpretations belong in separate hypotheses.

G11's normative role map is \`((0, radical_index, 0), (2, radicand, 0))\`; RHS index 1 is the radical-sign marker. A mismatch between runtime grammar RHS and this map is a grammar/registry configuration error, not a reason to guess.

### 3.3 Ownership and exact source accounting

For every grammar-root hypothesis:
- all component and marker references have the same archive, physical page, exact canonical owner path, and source coordinate identity;
- direct child identities match the exact SPPF RHS positions and role map;
- recursive consuming leaf sets of direct children are pairwise disjoint;
- the radical-sign token is accounted exactly once;
- every source token/observation is accounted for by its owning grammar/role reference or the existing source-accounting disposition;
- no source token is silently moved between \`radical_index\`, \`radicand\`, and a preceding power.

Do not require the radicand's glyph bounding box to be contained by the radical-sign or vinculum box. The radical sign and radicand are different structural components; overhang is normal and must remain representable.

## 4. Drawing-derived marker hypotheses

### 4.1 Exact parent and primitive identity

A drawing marker candidate must resolve its child primitive to exactly one parent drawing observation using all of:
- \`kind == "drawing_component"\`;
- exact P2 identity key;
- exact evidence location;
- exact \`source_address_id\`;
- exact nested locator \`("payload", "items", i)\`, where \`i\` is a non-negative integer;
- one parent \`kind == "drawing"\` with \`nested_path == ()\`;
- parent \`component_count\` is an integer and \`i < component_count\`.

Build the parent lookup once, keyed by P2 identity/evidence location/source address, so resolving all components is O(P + C), not O(P×C). Missing, duplicate, malformed, or inconsistent parent linkage makes parent paint evidence unavailable; never select a parent by nearest bounds, sequence number, or list order.

Read paint/style only from that exact parent: \`seqno\`, type, fill/color/width, opacity, line cap/join, dashes, scissor, blend/isolation and other captured fields. Read provider geometry only from the exact child. Do not copy the parent payload into each child observation.

### 4.2 Canonical-owner and coordinate admission

A drawing component may enter radical marker enumeration only when:
1. the exact parent/child P2 lineage in §4.1 passes;
2. the child owner attribution has \`status="attributed"\` **and** \`basis="canonical_source_address"\`;
3. its complete canonical owner path equals the radicand candidate owner path;
4. marker and radicand are on the same physical page and use the same non-empty coordinate-space identity;
5. the primitive type and geometry needed for the proposed measurement are supported and finite.

Page-root attribution is not canonical ownership. Region membership, visual overlap, containment, nearest text, drawing sequence, paint order, and page traversal cannot repair a missing owner. Unowned/region-only drawings remain local blockers under G05 and cannot synthesize radical roles.

A marker-to-text geometry relation must use G03's exact directed \`owner_scoped_geometry_pair\`; test both endpoint orientations. The pair must name the exact marker and descendant text-character observation IDs. A \`PageGeometryCandidate\` may support measurements but cannot be treated as the exhaustive universe of eligible pairs: it is a nearest-neighbor subset. Do not require positive overlap as an enumeration gate.

### 4.3 Marker-role semantics

Use the shared \`NotationMarkerRoleReference\` model:
- \`role="radical_sign"\` for a grammar terminal or an independently enumerated drawing hook candidate;
- \`role="radical_vinculum"\` for a drawing rule candidate;
- drawing references carry \`source_token_id=None\`, exact \`source_observation_id\`, exact \`geometry_evidence_id\`, and empty P3 claim coverage;
- grammar text references carry the exact token/observation/claim identities and consuming semantics from §3.

A hook may be one provider path or multiple source-addressed components. A vinculum may be connected, disconnected, clipped, absent, or represented by multiple paths. Preserve every source component separately. If one source path is compatible with both hook and vinculum roles, emit both role alternatives referencing the same observation; do not split, weld, reorder, or mutate that path.

A drawing-only radical hypothesis has:
- \`origin_kind="source_synthesis"\`;
- \`synthesis_rule_id="radical/drawing_marker_scope/v1"\`;
- null grammar root/production IDs;
- one or more \`radical_sign\` marker references;
- exactly one direct \`radicand\` Expression child/token assignment;
- optional exact \`radical_index\` assignment only when an independently valid SD05/SD06 source grammar role exists;
- zero or more \`radical_vinculum\` marker references.

Geometry-only radical-sign/vinculum combinations remain \`evidence_only\`. A sole candidate is not proof. A drawing hook cannot create a lexical radical token or grammar root.

For each eligible drawing hook candidate, enumerate **every** same-owner Expression root/token fallback in the exact coordinate space whose descendant text-character observations have an exact G03 owner-scoped pair with the marker. Retain single-token, grouped, composite, complete and partial roots. A partial root carries its incompleteness reason and cannot be accepted.

For each radicand, enumerate every compatible optional vinculum candidate, including the explicit no-vinculum alternative. Do not infer index direction from geometry. Preserve all supported radical-sign/hook and vinculum role alternatives.

## 5. Degree versus preceding-power ambiguity

For sequences such as \`2^3√x\`, preserve both interpretations whenever the exact grammar/ownership model can construct them:
- a preceding Power whose exponent is \`3\`, followed by an unindexed radical \`√x\`;
- an indexed radical whose explicit upper \`ScriptOperand\` is \`3\`, with the preceding \`2\` remaining in its own expression context.

The index interpretation is legal only when the indexed-radical production's exact RHS and SD06 upper-role prerequisite pass. A preceding power's exponent cannot be silently reassigned to \`radical_index\`. Do not select by nearest glyph, relative size, source order alone, or a local geometry score. If both source-valid structures remain, retain both and disposition the joint interpretation as ambiguous/unresolved until qualified evidence resolves it.

The same rule applies to nested radicals: recursively preserve the exact nested \`Expression\` roots and their direct leaf ownership. Do not flatten \`√(√x)\` or merge the two radical-sign references into one marker.

## 6. Radical/v1 feature and provenance schema

All numeric values are nullable finite measurements with explicit unit, basis, uncertainty, and provenance. Missing evidence is \`None\` plus a reason/status, never numeric zero. Raw and normalized values are separate.

| Feature group | Required fields |
|---|---|
| Radical sign/hook | provider primitive kind; exact point/bounds evidence IDs; width/height; projected u/v extents; hook endpoint alternatives; local tangent/angle candidates; connected-component count; stroke/fill distinction; captured stroke width; paint sequence when available |
| Vinculum | projected u length and v thickness; angle to common owner-line u; endpoints; endpoint-to-hook gaps; endpoint-to-radicand-edge gaps; stroke width; fill/stroke distinction; path-length basis; exact geometry evidence IDs |
| Radicand | union projected u/v intervals and centroid of descendant glyph quads/bounds in one common owner-line frame; left/right overhang relative to vinculum endpoints (signed pt and divided by local scale); signed normal gap from vinculum; radicand width/height; local scale |
| Hook/vinculum association | \`endpoint_gap_pt\`; \`endpoint_gap_over_local_scale\`; \`endpoint_gap_over_stroke_width\` only when a same-coordinate captured stroke width exists; tangent-angle delta; endpoint direction alternatives; same-path boolean only when exact parent path identity proves it; separate component count; connectedness status (\`same_source_path\`, \`separate_source_paths\`, \`unknown\`) |
| Index | exact ScriptOperand source/role; explicit upper-role evidence IDs/status; index/radicand scale ratio; relative u/v offsets; competing preceding-power assignment IDs |
| Context/provenance | marker/radicand/index/vinculum token, observation, claim and hypothesis IDs; exact owner path; page; coordinate space; supporting owner-scoped pair/PageGeometryCandidate IDs; P2/P3 digests; policy context/digest; feature schema version |

Use the common-frame projection rules from G03. Do not aggregate page-axis or per-glyph normalized coordinates. For radicand extent, transform every glyph quad/bounds into one common owner-line frame, then take the union. If only conservative AABBs/control-point envelopes exist, label the basis and uncertainty; do not present them as exact ink or curve bounds.

### Worked numerical example

Assume a common owner-line frame with local scale \(s=12\) pt. A candidate vinculum has projected interval \([45,100]\) pt; the radicand's union interval is \([40,110]\) pt. The signed overhangs are:
- left: \(45-40=5\) pt, or \(5/12=0.4167\) local scales;
- right: \(110-100=10\) pt, or \(10/12=0.8333\) local scales.

Both are valid evidence values; neither rejects the radical. Now suppose hook-to-vinculum endpoint gap is \(1.8\) pt, stroke width is \(0.6\) pt, and local scale remains \(12\) pt:
- gap/local-scale \(=1.8/12=0.15\);
- gap/stroke-width \(=1.8/0.6=3.0\).

These are different dimensionless quantities with different denominators. The value 0.15 is **not** an em-based weld threshold, and the value 3.0 is not a stroke-width acceptance rule. Both remain features for a future independently qualified policy. If stroke width is missing, the second ratio is unavailable; it is not zero and must not be imputed from font size or bbox height.

### Counterexample: AABB containment

A radicand's AABB may extend beyond a radical-sign or vinculum AABB while the glyph quads, writing frame, and exact grammar roles establish a valid radicand. Conversely, an AABB can overlap a line even when the actual curved/path geometry does not. Therefore bbox containment is neither necessary nor sufficient for radical scope. Preserve source roles and signed frame-relative extents instead.

## 7. Bounded enumeration and failure semantics

Reuse the shared per-page \`MAX_JOINT_STRUCTURE_TUPLE_ATTEMPTS=100_000\` budget. Do not introduce a radical-specific uncoordinated budget.

Stable tuple order:
1. radical-sign/hook candidate ID;
2. radicand root ID;
3. radical-index root ID, with null first;
4. vinculum candidate ID, with null first;
5. degree-versus-preceding-power alternative ID.

Call \`budget.compare()\` **before** constructing each candidate tuple and \`budget.emit()\` **before** allocating each hypothesis. Do not allocate a Cartesian product and then truncate it. Preserve already emitted hypotheses and the exact \`NotationEnumerationReport\`; on exhaustion set completeness to \`incomplete\` and prohibit accepted/unique output. A no-candidate result is valid only when all relevant candidate enumerations completed.

The shared completion rule is monotonic: if any prerequisite frontier is incomplete, downstream radical resolution may add evidence but cannot reset aggregate completeness to complete. Keep disposition (\`accepted\`, \`rejected\`, \`ambiguous\`, \`unresolved\`, \`unsupported\`) separate from enumeration completeness. Use the existing resource-limit status vocabulary; do not invent a new semantic disposition.

### Repository-aligned pseudocode

The following is the target algorithm contract, not a claim that these functions/classes already exist:

\`\`\`python
def enumerate_radical_hypotheses(
    marker_candidates, expression_roots, index_assignments,
    vinculum_candidates, degree_power_alternatives, budget,
):
    emitted = []
    for marker in sorted(marker_candidates, key=lambda x: x.candidate_id):
        for radicand in compatible_expression_roots(marker, expression_roots):
            for index in sorted(
                compatible_indices(radicand, index_assignments),
                key=lambda x: (x is not None, x.id if x else ""),
            ):
                for vinculum in sorted(
                    compatible_vincula(marker, radicand, vinculum_candidates),
                    key=lambda x: (x is not None, x.candidate_id if x else ""),
                ):
                    for interpretation in sorted(
                        compatible_degree_power_alternatives(radicand, index),
                        key=lambda x: x.alternative_id,
                    ):
                        budget.compare()  # before tuple construction
                        candidate = validate_radical_tuple(
                            marker, radicand, index, vinculum, interpretation
                        )
                        if candidate is None:
                            continue
                        budget.emit()  # before hypothesis allocation
                        emitted.append(build_source_preserving_hypothesis(candidate))
    return emitted, budget.report()
\`\`\`

Compatibility functions must be lazy iterators over pre-indexed owner/page/frame groups. They may not construct a full product in memory. Every returned tuple is revalidated against exact role, source, owner, page and coordinate identities before emission.

## 8. Versioning and integration

- Register \`radical/drawing_marker_scope/v1\` in the shared synthesis-rule registry with output kind \`radical\`; its validator must enforce the drawing/owner/source contract in §4. Do not register a second radical-specific marker or geometry model.
- Keep \`sd05.expression.radical.v1\` and \`sd05.expression.indexed_radical.v1\` IDs unchanged; G10 changes structure-hypothesis semantics, not the lexical grammar. If the runtime RHS or role map changes, that is a separate grammar-versioned G11 change.
- Feature schema ID is \`radical/v1\`. Relationship evidence must use G03's exact \`owner_scoped_geometry_pair\` contract and G07's parent/primitive contract; do not approximate them with \`cross_line_projection_overlap\` or nearest-only \`PageGeometryCandidate\` edges.
- Resolver integration must preserve the existing disposition vocabulary and shared enumeration report. It must not mark a grammar candidate \`recognized\` merely because a geometry hypothesis exists.
- No font assembly/kern data is available in the pinned capture path. Such data is optional future evidence and cannot be required for V1.

## 9. Explicit supersession and remaining gates

This amendment supersedes B0017/B0105 only where it specifies the exact grammar-root role assignments, canonical drawing-owner admission, exact parent linkage, radical marker source forms, overhang semantics, degree/power ambiguity, feature schema, tuple order/budget, and fail-closed completion behavior. Unchanged shared contracts remain authoritative.

**Implementation dependencies, not implied completion claims:**
- G03: common-frame geometry, local scale, uncertainty, and owner-scoped geometry-pair implementation;
- G05: canonical drawing-owner association and local-blocker propagation;
- G07: exact drawing-parent/primitive and paint-context lookup;
- G11: exact indexed-radical production role-map registry and SD06 prerequisite;
- G12/G15: joint ambiguity and source-accounting integration;
- G16: independent held-out qualification.

No drawing-derived radical role may be accepted until the upstream owner and geometry contracts are implemented and independently tested. No semantic interpretation is inferred from the radical shape alone.
