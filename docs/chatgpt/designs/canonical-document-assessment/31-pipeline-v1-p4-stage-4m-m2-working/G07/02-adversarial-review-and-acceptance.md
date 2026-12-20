# G07 — adversarial review, worked counterexamples and acceptance

This document is subordinate to [01 — drawing-rule evidence contract](01-drawing-rule-evidence-contract.md). It records the adversarial review and repository-aligned test contracts for G07. It does not report tests as executed.

## 1. Adversarial review

### A. Parent style is not component geometry

**Attack:** a line child is measured using only its zero-height AABB. The system drops it as degenerate or treats its bbox height as stroke width.

**Correction:** use the two provider endpoints for direction/length and the exact parent drawing observation for width/cap/join/dash/opacity/fill/clip context. A zero-height AABB is valid. If width is absent, preserve it as unavailable rather than inventing a value.

### B. Same bounds do not prove same drawing

**Attack:** two parent drawing records have identical bounds; code associates a component with whichever parent was iterated first.

**Correction:** exact child-to-parent join requires P2 identity, EvidenceLocation, SourceAddress ID and nested item index. Zero or multiple parents is unavailable. Geometry and iteration order are never join keys.

### C. Sequence equality does not establish paint identity

**Attack:** a bboxlog event and drawing record share a \`seqno\`; code assumes they are the same painted object and borrows its event type/bounds.

**Correction:** bboxlog remains an independent facet unless a unique, exact cross-facet identity is proven. Sequence equality alone is not enough. Never let a paint event rewrite a source drawing's geometry or semantic role.

### D. A line is not a fraction bar

**Attack:** a horizontal line overlaps two text boxes and the resolver accepts a fraction even when the line is a table border, underline, minus sign, or decorative rule.

**Correction:** geometry produces candidate evidence only. Preserve all competing structure alternatives. Require two exact source token operands, grammar-backed fraction coverage, same-owner scope, exact source lineage, and joint constraints. A line cannot manufacture either operand.

### E. A nearest edge is not an exhaustive pair set

**Attack:** the nearest projection neighbor is unrelated, so a farther valid rule/operand relation is never represented.

**Correction:** retain nearest-neighbor graph edges as adjacency context. Resolver family enumeration must enumerate its bounded source-token operand alternatives independently and may measure an exact selected pair on demand. Do not add an unbounded page-wide all-pairs graph.

### F. A cubic envelope is not a curve

**Attack:** a cubic with control points outside its actual curve bounds is measured as if its AABB were a tight curve or straight rule.

**Correction:** preserve four control points and label bounds \`control_point_envelope\`; use only conservative intersection/proximity evidence. Do not derive exact curve length, extrema, stroke thickness or rule role.

### G. A filled thin rectangle is not automatically a stroke

**Attack:** a filled rectangle with 0.6-unit height is interpreted as a stroked fraction bar, although it may be a filled graphic or table decoration.

**Correction:** retain primitive kind and parent fill/stroke fields separately. A filled rectangle can be a neutral shape candidate; it cannot be silently rewritten as a line or stroked path.

### H. A quadrilateral is not its AABB

**Attack:** a rotated quadrilateral is reduced to its AABB; corner order is lost and an unrelated text glyph appears to overlap its enlarged rectangle.

**Correction:** consume G01's ordered \`ul,ur,ll,lr\` points, derive the AABB from those same points, and keep both representations. Never sort corners by x/y. AABB-based relations are conservative only.

### I. Drawing ownership cannot be inferred from proximity

**Attack:** a native line visually lies inside paragraph P1 but its drawing SourceAddress is not bound to P1. The builder assigns it to the nearest text owner or inherits the region's owner.

**Correction:** no canonical owner means no owner-scoped rule candidate. Preserve unattributed page geometry and report coverage/ownership gaps. G05 owner association must be explicit and independently qualified. The test fixture that manually binds a drawing address is not production evidence.

### J. A common coordinate label is necessary but not sufficient for affine claims

**Attack:** two observations share a coordinate-space string; code assumes stroke width and geometric ratios are invariant under arbitrary transforms.

**Correction:** coordinate-space equality is a composition precondition, not a recovered transform. Preserve provider width in its captured frame. Do not claim CTM recovery or affine-correct thickness. Use G03's exact transform-class and uncertainty limits.

## 2. Representative repository-aligned code sketch

The following is a narrow measurement helper for the existing graph builder. It intentionally returns neutral numeric measurements and labels; it does not classify a rule.

\`\`\`python
import math
from math import hypot

def line_primitive_measurements(
    component: SpatialObservation,
    parent: SpatialObservation,
    text_direction: tuple[float, float],
) -> tuple[dict[str, float], dict[str, str]]:
    if component.attributes.get("provider_component_kind") != "l":
        raise ValueError("line measurements require a provider line component")
    if (
        component.source_address_id is None
        or component.source_address_id != parent.source_address_id
        or component.locator.p2_identity_key != parent.locator.p2_identity_key
        or component.locator.evidence_location != parent.locator.evidence_location
        or parent.kind != "drawing"
    ):
        raise ValueError("component and parent must share the exact P2 drawing identity")
    if component.coordinate_space is None or not component.coordinate_space.strip():
        raise ValueError("line component coordinate space is unavailable")
    if parent.coordinate_space != component.coordinate_space:
        raise ValueError("parent and component coordinate spaces differ")
    points = component.attributes.get("provider_component_points")
    if not isinstance(points, list) or len(points) != 2:
        raise ValueError("provider line endpoints are unavailable")
    (x0, y0), (x1, y1) = points
    dx, dy = float(x1) - float(x0), float(y1) - float(y0)
    length = hypot(dx, dy)
    direction_length = hypot(*text_direction)
    if not math.isfinite(direction_length) or not math.isclose(direction_length, 1.0):
        raise ValueError("text direction must be finite and normalized")
    along = (text_direction[0], text_direction[1])
    normal = (-text_direction[1], text_direction[0])
    along_extent = sorted((x0 * along[0] + y0 * along[1], x1 * along[0] + y1 * along[1]))
    normal_extent = sorted((x0 * normal[0] + y0 * normal[1], x1 * normal[0] + y1 * normal[1]))
    measurements = {
        "line_dx": dx,
        "line_dy": dy,
        "line_length": length,
        "drawing_along_extent": along_extent[1] - along_extent[0],
        "drawing_normal_extent": normal_extent[1] - normal_extent[0],
    }
    labels = {
        "line_points_basis": "provider_line_endpoints",
        "component_bounds_basis": str(component.attributes.get("bounds_basis", "unavailable")),
        "parent_paint_context": "exact_p2_drawing_parent",
        "coordinate_space": component.coordinate_space or "unavailable",
    }
    width = parent.attributes.get("width")
    if (
        isinstance(width, (int, float))
        and not isinstance(width, bool)
        and math.isfinite(float(width))
        and float(width) >= 0
    ):
        measurements["provider_stroke_width"] = float(width)
        labels["provider_stroke_width_basis"] = "parent_drawing_width"
    if length > 0:
        measurements["line_unit_x"] = dx / length
        measurements["line_unit_y"] = dy / length
    else:
        labels["line_direction_status"] = "degenerate"
    return measurements, labels
\`\`\`

Production code must additionally validate the exact parent lookup and coordinate-space equality described in the parent contract. It must use the existing edge's measured projection values and preserve all finite values with \`allow_nan=False\` identity serialization. The sketch is illustrative; no application source is changed by this design.

## 3. Worked counterexamples

| Case | Geometry / context | Required outcome |
|---|---|---|
| zero-height line | endpoints (0,10)→(20,10), parent width 0.8 | preserve; length 20, normal extent 0, width 0.8 |
| degenerate line | endpoints (4,4)→(4,4) | preserve; length 0, no unit direction |
| no stroke width | valid endpoints, parent has no width | geometry candidate remains; width unavailable |
| line with no stroke | parent color absent, fill present | shape evidence only; do not claim visible stroke |
| transparent/clipped line | stroke opacity 0 or scissor excludes region | paint context says not visibly established; no role admission |
| cubic loop | control points bound a large envelope around a small curve | envelope only; no exact curve measurement |
| rotated quad | corners ordered but AABB much larger than quad | retain ordered corners; AABB overlap is conservative |
| thin filled rectangle | 20×0.6 filled shape, no stroke | rectangle candidate, not a line by coercion |
| table border | long line overlaps text rows and cell edges | retain competing table/non-math hypothesis |
| minus vs overbar | short line near one glyph | unresolved candidate; no operand/role from geometry alone |
| unbound drawing | line inside one paragraph's bbox but no source-address owner binding | no owner-scoped edge or accepted structure |
| two owners | line or glyph geometry overlaps owners P1/P2 | no cross-owner relation |
| nearest-neighbor trap | nearest glyph is unrelated; farther token pair is a valid grammar alternative | resolver retains bounded farther alternative |
| shuffled observations | same archive, observations permuted | identical parent resolution, candidate measurements and graph ID |

## 4. Numerical adversarial examples

### 4.1 AABB inflation for a rotated quadrilateral

Take a 10×4 rectangle rotated 45°. Its exact edge lengths remain 10 and 4, but its axis-aligned envelope is approximately 9.90×9.90. The AABB area is about 98.0; the quadrilateral area is 40. AABB overlap can therefore be more than twice the actual shape area in this example. A candidate based only on AABB must be labelled conservative; ordered quad points are required for any quadrilateral-specific projection.

### 4.2 Stroke width is not bbox height

For a horizontal line from (0,10) to (20,10) with provider width 0.8, the geometric bbox height is 0. A rule such as \`width = y1-y0\` returns 0 and loses a valid stroke; substituting 0.8 from parent drawing width is correct only when that exact parent record reports a finite width and its stroke is present. The value remains in provider coordinates, not an effective transformed width.

### 4.3 Pair enumeration versus nearest-neighbor

A base token has along interval [0,10]. Two candidate glyphs on another line have intervals [1,4] and [8,12]. A nearest-only search can retain the first and omit the second; an exhaustive bounded resolver enumeration must preserve both token alternatives when grammar/owner prerequisites permit. The graph's nearest projection edge remains useful adjacency evidence but is not a semantic completeness certificate.

## 5. Test ownership and executable contracts

Add tests to existing modules; do not add a second harness.

### \`tests/unit/pipeline/v1/specialists/test_notation_evidence.py\`

- line/cubic/rectangle/quadrat observations retain their exact parent P2 identity, evidence location and nested path;
- parent lookup rejects missing, duplicate, wrong-source-address and out-of-range component indices;
- qu points preserve exact \`ul,ur,ll,lr\` order and AABB derives from those same points (G01-owned assertion);
- malformed/unsupported primitive retains locator and reports unavailable geometry;
- changing parent style evidence changes the relationship graph digest without changing P2 source identity.

### \`tests/unit/pipeline/v1/specialists/test_notation_relationships.py\`

- zero-height line produces finite endpoint/length/width measurements and is not filtered by a positive bbox-height cutoff;
- degenerate line has no unit direction and no divide-by-zero;
- parent width, cap, join, dashes, stroke/fill/opacity/scissor are resolved from the exact parent only;
- drawing-to-text candidate endpoints require identical owner path and coordinate space;
- unbound drawing remains context only; geometric proximity cannot assign an owner;
- line measurements use the existing text direction basis and keep signed displacement;
- cubic, rectangle and quadrilateral measurements retain primitive-specific labels;
- candidate identity changes with the relationship rule version; graph identity binds all new measurements;
- no semantic role is emitted by the graph builder.

### \`tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py\`

- nearest-neighbor graph omission does not remove a farther grammar/owner-compatible resolver pair;
- a line candidate cannot create missing numerator/denominator tokens;
- ambiguous line evidence preserves both fraction and non-fraction alternatives;
- cross-owner and unattributed drawing observations never seed a structure;
- request/graph budget exhaustion is explicit and not reported complete.

### \`tests/unit/pipeline/v1/specialists/test_page_layout.py\`

Reuse existing overlapping-region, table-region and partial-geometry fixtures. Assert region membership remains contextual and never substitutes for drawing owner attribution.

## 6. Acceptance matrix

| Requirement | Acceptance evidence |
|---|---|
| existing capture reused | no P1 profile/facet or source-address change |
| exact parent context | one-to-one P2 locator join; mismatch abstains |
| primitive fidelity | l/c/re/qu representations preserve their respective geometry limits |
| zero-height rule evidence | endpoint + parent width retained |
| no semantic inference | graph emits neutral measurements only |
| owner isolation | exact full owner path required; unbound drawing cannot attach |
| coordinate isolation | same non-empty coordinate space required |
| no nearest-only semantic loss | resolver preserves bounded alternatives independently |
| deterministic identity | shuffle invariance and rule-version-bound graph digest |
| bounded work | existing edge/comparison/family budgets only |
| native-only scope | image-only/OCR cases remain unsupported |

## 7. Final adversarial decision

**G07 is design-complete for bounded native-PDF candidate evidence** when implemented according to the parent contract and accepted by the tests above. It does not authorize semantic role selection or accepted drawing-derived structures until G05 owner association and G16 held-out marker qualification are complete.

No application source changes or tests were performed for this documentation-only deliverable. This is a verified design contract, not a claim of runtime implementation or production qualification.

## 8. Runtime implementation and acceptance traceability — 2026-12-19

| G07 adversarial behavior | Executable evidence |
|---|---|
| exact P2 child-to-parent resolution, including P2 key, evidence location, nested component index and unique-parent requirement | `test_drawing_line_candidates_retain_exact_parent_paint_context_without_seqno_join`; `test_drawing_parent_lookup_rejects_missing_and_duplicate_parents_without_dropping_children` |
| same-bounds parent drawings remain distinct | `test_same_bounds_drawing_records_keep_distinct_exact_parents` |
| line endpoint metrics, zero-height and zero-length behavior, raw/missing parent width | `test_drawing_line_candidates_retain_exact_parent_paint_context_without_seqno_join`; `test_degenerate_lines_and_non_line_primitives_keep_neutral_measurement_bases` |
| `seqno` mismatch does not change exact component-parent provenance | `test_drawing_line_candidates_retain_exact_parent_paint_context_without_seqno_join` mutates the drawing sequence while retaining an intentionally unmatched bboxlog sequence; the relationship graph identity and parent reference stay stable |
| cubic control-point envelope, thin rectangle, ordered quadrilateral basis | `test_degenerate_lines_and_non_line_primitives_keep_neutral_measurement_bases`; G01-owned `test_quadrilateral_points_and_bounds_share_exact_ordered_corners` |
| unowned drawing within text geometry remains context-only | `test_unowned_drawing_inside_text_bounds_remains_page_context_only` |
| cross-owner overlap cannot seed a combined geometry request | `test_drawing_and_text_with_overlapping_geometry_do_not_cross_canonical_owners` |
| table border, underline, and minus-like lines remain neutral candidates with no synthetic text tokens | `test_rule_shaped_drawings_remain_neutral_candidates[table_border]`; `[underline]`; `[minus_sign]` |
| deterministic graph/request/node output under shuffled observations | `test_relationship_graph_membership_is_deterministic_under_shuffled_inputs` |

G07 extended the existing relationship candidate records with exact parent observation references/status and added primitive measurements/labels to those records. It does not call the separate bboxlog paint-context association map to infer a drawing parent; parent paint context is the exact P2 drawing observation. Parent payload is not copied into component observations. G07 set `RELATIONSHIP_RULE_VERSION` to `3.0`; R1 later advances it to `4.0` to bind optional drawing-owner outcomes into graph identity.

**Executed local verification:** `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py` — **108 passed, 6 warnings**; `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py` — **4 passed, 6 warnings**; `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_evidence.py -k quadrilateral` — **7 passed, 10 deselected, 6 warnings**; `uv run pytest -q tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py` — **13 passed, 6 warnings**. Ruff, compile checks, and `git diff --check` pass. `uv run mypy src/learning_platform/pipeline/v1/specialists` remains red with **102 errors across 12 files**; CI has not run because the change set is unpushed.

**Remaining qualification gates:** production canonical owner binding for drawing source addresses is not established by the test fixture; unowned drawing remains context-only. No semantic line classifier, G16 held-out result, or production-readiness claim is made.

## 9. R1 optional owner outcomes — 2026-12-19

R1 adds a deterministic per-drawing binding record to the relationship graph and copies it into `JointNotationReconstructionResult`. Each record carries the exact drawing source-address identity, all parent/component observation IDs, `bound`/`unbound`/`multiple`/`conflicting` status, a reason code, and a canonical owner path only for a unique exact source-address association. Source identity is checked against the page's P2-backed root locator, physical page, document identity and provider-native position. Multiple/conflicting mappings and geometric table assignments are not consumed as owners. Unowned observations remain indexed in the graph and reconstruction serialization.

**Acceptance evidence:** `test_non_text_observations_require_explicit_canonical_source_ownership`, `test_missing_drawing_owner_mapping_is_explicit_and_preserves_every_observation`, `test_multiple_and_conflicting_drawing_owner_links_fail_closed`, `test_exact_drawing_link_wins_over_overlapping_owner_geometry_and_is_order_stable`, `test_geometry_derived_table_drawing_link_is_not_owner_authority`, and `test_unowned_drawing_evidence_and_binding_reason_survive_reconstruction_serialization`.

**Producer limitation:** the current PyMuPDF 2.2 capture profile emits no authoritative drawing-to-owner relation. The exact-link case qualifies the supplied association contract, not an extraction producer. Therefore current captured PDFs remain unbound by default; no geometry, table region, proximity, z-order, sequence, or iteration-order association is accepted. A source-provider mapping/structure-tree crosswalk remains an open production qualification gate. G16 and semantic drawing interpretation are unchanged and out of scope.

**Executed R1 checks:** full relationship suite **112 passed**, reconstruction suite **5 passed**, quadrilateral evidence **7 passed, 10 deselected**, paint-context/paint-relationship suites **13 passed**; Ruff, compile checks, and `git diff --check` pass. Targeted mypy remains red with **67 errors across the two modified specialist modules**, with no diagnostics at the newly added binding/propagation lines.
