# G07 — drawing observations and neutral geometry for rule evidence

**Disposition:** design-complete for the bounded native-PDF rule-evidence contract. This amendment supersedes the G07 source block \`B0014\` only where explicitly stated. It does not make drawing geometry semantic, qualify marker roles, or authorize application-source changes.

**Reviewed implementation baseline:** \`879bc6dca5546033852727afce9aa798dc057b5a\`. **Active design branch head before this amendment:** \`74d39e4130151b93030cff59f5354ef26676fb17\` (\`feat/dev_canonical_model_impl_p4\`; latest commits are design-only).

## 1. Engineering finding

The repository already captures native drawing evidence and already emits neutral geometry candidates. G07 is not a request for another drawing parser or a new evidence subsystem.

Verified current behavior:

1. \`notation_evidence.py::build_page_spatial_map\` creates one parent \`SpatialObservation(kind="drawing")\` for each P2 drawing source address and one child \`drawing_component\` per captured \`payload.items[i]\`. The child retains the same P2 identity, evidence location and source-address ID, plus nested path \`("payload", "items", i)\`.
2. The parent drawing observation retains provider paint/style attributes including \`seqno\`, \`type\`, \`fill\`, \`color\`, \`width\`, \`stroke_opacity\`, \`lineCap\`, \`lineJoin\`, \`dashes\`, \`scissor\`, and \`opacity\`. The child retains primitive kind, bounds, and line/cubic points. Cubic bounds are explicitly a control-point envelope.
3. \`notation_relationships.py\` currently emits drawing-to-text \`cross_line_projection_overlap\` edges only for provider \`"l"\` components. The edge carries along-axis overlap, text-origin displacement from the line envelope, and projected drawing extents. It does not carry parent stroke width or paint state.
4. The page-wide \`PageGeometryCandidate\` already represents nearest projection/diagonal geometry relations among text characters, drawing components and image occurrences. Its rectangle measurements are neutral; it is not an exhaustive pair universe and is not a semantic rule classifier.
5. \`_owner_paths\` attributes a drawing only when its exact drawing \`SourceAddress\` is already bound to a canonical owner. The existing relationship candidate validator rejects unattributed endpoints. The test helper's \`bind_drawings=True\` explicitly appends drawing addresses to an owner; this is fixture setup, not proof that the application mapper currently binds drawings to paragraph/list/table-cell owners. G05 defines the no-inference owner contract but does not claim owner-association qualification has run.
6. \`_drawing_component_points\` currently exposes \`l\` and \`c\` points, not the ordered four points of \`qu\`. G01 owns that preservation correction. G07 consumes the corrected G01 representation and must not duplicate it.

The actual deficiencies are therefore: (a) no explicit, validated child-to-parent drawing-context lookup for rule measurement; (b) missing primitive-specific measurement provenance on existing neutral candidates; (c) incomplete line-edge measurement context (notably parent stroke width/paint); and (d) no contract preventing nearest-neighbor/AABB candidates from being mistaken for complete or semantic rule evidence.

## 2. Binding architecture and non-goals

Retain the existing flow:

\`CaptureArchive / P2 → PageSpatialMap → PageLayoutMap → NotationRelationshipGraph → existing candidate set / resolver → joint reconstruction\`.

- Reuse \`SpatialObservation\`, \`NotationRelationshipCandidate\`, \`PageGeometryCandidate\`, and their existing graph identity/validation.
- Keep the drawing parent and primitive child as separate observations. The parent is the paint/style context; the child is the geometric primitive. Do not copy the parent payload into every child.
- A component's parent is resolved by exact P2 identity, exact \`EvidenceLocation\`, exact \`source_address_id\`, and its nested \`("payload","items",index)\` locator. Require exactly one parent drawing observation and a valid index. Do not join by bounds, sequence number, iteration order, or approximate geometry.
- Keep relation kinds neutral. A line may be evidence for a fraction bar, radical vinculum, accent, underline, minus, table border, or a non-mathematical line. No role is assigned in \`notation_evidence.py\` or \`notation_relationships.py\`.
- Semantic roles such as \`fraction_bar\` and \`radical_vinculum\` exist only as candidate role references in the existing \`NotationStructureHypothesis\` / marker-role path. Grammar, owner/source prerequisites and the existing resolver/joint solver remain authoritative.
- Never synthesize grammar tokens from drawings. Text tokens retain exact P2 source order.
- Do not add \`RuleGeometryEvidence\`, \`build_rule_geometry_candidates\`, \`measure_rule_association\`, a second drawing model, a new stage, a second source index, OCR, raster recognition, or a new page-layout detector.
- No numeric geometry threshold is promoted. Family-policy thresholds remain evidence-only until G16's independent labels and held-out qualification are complete.

## 3. Exact primitive and parent contract

### 3.1 Parent lookup

Build one deterministic index from the existing \`PageSpatialMap\`:

\`\`\`python
def drawing_parent_for_component(
    component: SpatialObservation,
    observations_by_id: Mapping[str, SpatialObservation],
) -> SpatialObservation | None:
    path = component.locator.nested_path
    if (
        component.kind != "drawing_component"
        or component.source_address_id is None
        or len(path) != 3
        or path[:2] != ("payload", "items")
        or type(path[2]) is not int
        or path[2] < 0
    ):
        return None

    parents = [
        item for item in observations_by_id.values()
        if item.kind == "drawing"
        and item.source_address_id == component.source_address_id
        and item.locator.p2_identity_key == component.locator.p2_identity_key
        and item.locator.evidence_location == component.locator.evidence_location
        and item.locator.nested_path == ()
    ]
    if len(parents) != 1:
        return None

    count = parents[0].attributes.get("component_count")
    if type(count) is not int or path[2] >= count:
        return None
    return parents[0]
\`\`\`

This is a lookup contract, not a new persisted model. In production, build the parent index once in linear time rather than scanning all observations per component. Missing, duplicate or mismatched parent evidence yields an explicit unavailable measurement; it does not discard the child observation or fall back to another drawing.

### 3.2 Provider primitive geometry

| Primitive | Geometry that may be measured | Required limitation |
|---|---|---|
| \`l\` | exact provider endpoints; \`dx\`, \`dy\`, Euclidean length, normalized direction when non-degenerate, AABB and projected intervals | zero-length line has no direction; zero-height/zero-width bounds are valid |
| \`c\` | four provider control points and their conservative envelope | control-point envelope is not the curve; do not derive exact curve length, extrema, or straight-rule identity |
| \`re\` | exact provider rectangle bounds, width and height | thin rectangle remains a rectangle candidate; fill and stroke are distinct |
| \`qu\` | exact ordered \`ul, ur, ll, lr\` provider points from G01, plus derived AABB and edge vectors | AABB is not the quadrilateral; do not reorder points by sorting x/y |
| unsupported/malformed | locator, provider kind and unavailable reason | preserve observation; do not infer geometry |

The G01 \`qu\` correction must make points and AABB derive from the same validated four points. G07 does not add a second quad normalizer.

### 3.3 Parent paint/style context

Read paint/style only from the exact parent drawing observation:

- stroke color/presence, stroke opacity, width, cap, join and dashes;
- fill color/presence and fill opacity;
- overall opacity, clipping/scissor and blend/isolation fields where captured;
- provider sequence/type metadata as context.

Do not interpret \`width\` as effective visible thickness when stroke is absent, clipped, transparent, or transformed by an unavailable CTM. Keep provider width in its captured coordinate space. Do not claim affine-correct stroke thickness. Parent \`seqno\` is context, not a semantic order. A \`bboxlog_event\` may be linked only if an exact, unique identity relation is independently established; equal sequence numbers alone are insufficient.

## 4. Neutral measurement contract

Extend the existing \`measurements\` / \`measurement_labels\` on \`NotationRelationshipCandidate\` and \`PageGeometryCandidate\`; retain their current typed endpoint identities and validators. No separate evidence record is required.

For a line component, the existing drawing-to-character relation should preserve, when available:

- \`line_dx\`, \`line_dy\`, \`line_length\`;
- \`line_unit_x\`, \`line_unit_y\` (omit when degenerate);
- \`provider_stroke_width\` (omit when unavailable);
- \`drawing_along_extent\`, \`drawing_normal_extent\`, \`along_axis_overlap\`;
- signed \`normal_origin_delta\` using the existing text-line direction basis;
- explicit labels for point source, bounds basis, coordinate space, width source, and paint-state availability.

The measurements are observations, not scores. Keep raw provider width separate from projected extents. Do not divide by zero-width/zero-height operands: overlap ratios are unavailable when the denominator extent is zero. A zero-height line is not discarded because its endpoints and parent stroke width may still be valid.

For \`c\`, \`re\`, and \`qu\`, enrich the existing page geometry candidate only with primitive-specific, source-backed metrics that can be computed from their retained geometry. Do not force these shapes through the line-specific rule path. A cubic envelope remains conservative; a filled rectangle/quadrilateral remains a possible non-math shape. If a family resolver enumerates a pair not present in the nearest-neighbor graph, it may measure that exact pair on demand from the immutable observations under its existing family budget. A nearest-neighbor edge is never a prerequisite for semantic candidate completeness.

The relationship rule version must change when measurement semantics change (proposed \`RELATIONSHIP_RULE_VERSION = "2.8"\`). The existing candidate IDs include archive/source identity and rule version but not a serialized measurement payload; the version change prevents old and new derivations from sharing an identity. Include every new measurement and label in the graph digest through the existing model dump.

## 5. Owner and coordinate-space admission

A drawing-derived relationship eligible for notation resolution requires all of the following:

1. the child and exact parent resolve to the same drawing \`SourceAddress\` / P2 identity;
2. that drawing source address has an explicit canonical owner attribution under the G05 contract;
3. the text endpoint is attributed to exactly the same full owner path;
4. both endpoints use the same non-empty coordinate-space identity;
5. the component geometry and any required parent paint fields are available for the specific measurement being made.

No owner may be inferred from overlap, containment, nearest text, page region, column, traversal, drawing sequence, or visual proximity. If the drawing address is not bound to an owner, retain its page-wide \`PageGeometryCandidate\` with unattributed status where existing graph rules permit, but do not emit an owner-scoped \`NotationRelationshipCandidate\` and do not accept a drawing-derived structure. The test-only \`bind_drawings=True\` helper must not be described as a production owner-association implementation.

Region membership is contextual and many-to-many under G05. Preserve all endpoint \`NotationPageRegionReference\` values. Region membership never repairs a missing owner. A multi-line expression may span regions only under the exact same owner and coordinate space.

## 6. Worked numerical example

A captured line has provider endpoints \(p_1=(100,60)\), \(p_2=(120,60)\), and parent drawing width \(w=0.8\) page units. Two text observations have bounds:

- upper operand glyph: \((104,42,116,53)\), center normal coordinate \(47.5\);
- lower operand glyph: \((104,68,116,79)\), center normal coordinate \(73.5\).

For a horizontal text direction \(d=(1,0)\), the line basis has normal \(n=(0,1)\).

\`line_length = sqrt((120-100)^2 + (60-60)^2) = 20\`.

The line's along interval is \([100,120]\); each glyph's along interval is \([104,116]\). Thus overlap is \(116-104=12\) page units for each glyph. The line normal interval is \([60,60]\), so its normal extent is zero. Signed center deltas are \(47.5-60=-12.5\) and \(73.5-60=+13.5\). The raw provider width is \(0.8\), so the length/width ratio is \(25\) when width is valid and nonzero.

The graph may retain two neutral line-to-text candidates with these exact measurements. It may not conclude that the line is a fraction bar: an underline, minus/overbar, table rule or decorative line can have similar geometry. A fraction hypothesis additionally requires source-backed numerator and denominator token candidates, same-owner scope, grammar support and the existing resolver/joint constraints. No threshold is implied by the numbers above.

## 7. Explicit failure semantics

- Missing parent, invalid nested index, malformed primitive points or non-finite measurements: retain source observation; mark the affected derived measurement unavailable with a stable reason; do not emit a partially fabricated candidate.
- Degenerate line endpoints: retain the line observation; omit direction/length-normalized features; do not divide by zero.
- Missing stroke width: retain geometry-only candidate; do not substitute font size, bbox height or a global default.
- Fill-only/transparent/clipped line: retain paint facts; do not claim a visible stroke.
- Cubic control-point envelope: label as conservative; no exact-curve inference.
- Mixed coordinate spaces or missing coordinate space: no combined geometry measurement.
- Unattributed drawing or cross-owner endpoints: context only, no owner-scoped rule evidence.
- Candidate/comparison budget exhaustion: use the existing owning-stage limit outcome; preserve the unprocessed frontier or fail closed as that stage already specifies. Never return a truncated candidate universe as complete.
- Image-only content remains unsupported under the binding native-PDF/no-OCR decision.

## 8. Supersession and remaining gates

This amendment supersedes G07 source block \`B0014\` where it specifies the reuse of drawing observations, primitive measurements, neutral candidate semantics, parent paint context and no parallel subsystem. Unchanged source contracts remain authoritative, including G01 quad preservation, G03 geometry/uncertainty limits, G05 owner/region boundaries, G08 fraction enumeration, G09/G10 marker hypotheses, G11 grammar coverage, G12 joint ambiguity and G16 qualification.

**Design closure does not mean implementation or qualification.** G05/R1's optional owner-binding result and adversarial contract tests are now implemented, but the current PyMuPDF producer supplies no authoritative drawing-owner association; unbound captures cannot seed owner-scoped structure. Any drawing-derived structure still requires an authoritative supplied association and G16's independent marker/family qualification. Geometry thresholds remain unqualified.

## 9. Runtime implementation status — 2026-12-19

G07 is implemented in the existing `PageSpatialMap` → `NotationRelationshipGraph` path. A bounded index resolves each `drawing_component` to exactly one `drawing` parent using the child's SourceAddress ID, P2 identity key, evidence location, and `("payload", "items", index)` locator. Missing, duplicate, malformed, or out-of-range parents produce unavailable parent provenance; the child observation remains intact. No sequence number or bounds are used for that lookup. Existing `NotationRelationshipCandidate` and `PageGeometryCandidate` records now carry typed parent-observation references/status, primitive-specific neutral measurements, and measurement-basis labels. Parent paint fields remain on the parent observation; the edge references that exact observation and captures raw provider width without copying parent payload into child observations or claiming effective stroke thickness.

The existing G01 quadrilateral normalization was verified and consumed; G07 did not introduce another normalizer. Drawing paths remain neutral candidates, unowned paths remain page-local context, text-token source order is unchanged, and the existing interval sweep/candidate budgets remain the only enumeration bounds.

**Local verification:** the relationship specialist suite passed **108 tests, 6 warnings**; the reconstruction specialist suite passed **4 tests, 6 warnings**; ordered-quad evidence tests passed **7 tests, 10 deselected, 6 warnings**; existing paint-context/paint-relationship suites passed **13 tests, 6 warnings**. Ruff and compile checks passed. The scoped mypy command remains red with 102 errors across 12 specialist files, and remote CI is pending for this unpushed change set.

R1 now carries optional owned/unowned drawing binding outcomes through relationship and reconstruction results. A unique exact canonical source-address link is auditable; missing, multiple, conflicting, or table-geometry-derived associations stay page-local with a machine-readable reason. This improves the prior test-only fixture contract but does not establish that the current PyMuPDF capture producer emits an authoritative drawing-owner association: the provider exposes drawing identities and nested locators without a direct content-owner link. Current captured PDFs therefore remain unbound unless an exact canonical source-address association is supplied. No drawing-derived semantic structures are accepted, and G16/held-out qualification remains open.
