# G05 — region hypotheses, admission and owner scope

**Disposition:** design-complete for the bounded native-PDF region/scope contract below. This amendment supersedes source block `B0012` and the implementation details in `B0120) only where explicitly stated. The immutable decomposition remains unchanged. This closes the design gap; it does not claim application implementation, production qualification, or closure of G07/G09/G10.

**Reviewed implementation baseline:** `879bc6dca5546033852727afce9aa798dc057b5a`. **Active design branch head before this amendment:** `d0bfaa01e8d1e5080e818b8959511e13aa2ed52e`.

## 1. Engineering findings

The repository already has the right primitives. G05 is not a request for another page-layout detector.

- `page_layout.py` builds `PageLayoutMap` from archived P1/P2 observations. `PageLayoutRegionCandidate` is explicitly a source-hierarchy grouping, not an accepted semantic region. A region can have incomplete/unavailable geometry; observation membership is many-to-many and validated against the source inventory.
- `PageLayoutTraversal` orders region candidates when its evidence permits. It can be `ordered`, `partial`, `unresolved`, or `observation_unavailable`. Traversal is page context, not a mathematical ownership boundary.
- `NotationRelationshipCandidate` and `PageGeometryCandidate` already retain endpoint `NotationPageRegionReference` values, including region ID, traversal index and column IDs. They are neutral source-addressed relations.
- `RowHypothesis` currently retains observation membership and owner-scope classification, but not the page-region memberships of each member. Its intervals are page-y intervals in the pinned implementation.
- `NotationJointGraphNode` and `GeometrySeededParseRequest` retain owner, tokens and observations, but neither records page-region IDs, row-hypothesis IDs or coordinate space. `_geometry_seed_specs` therefore drops region/row provenance as hypotheses move into the grammar/joint-graph stage.
- `_geometry_seed_specs` already rejects tokens whose canonical owner differs from the requested owner. Relationship candidates are also validated to have two attributed endpoints with exactly the same owner path. Keep these hard guards.
- `_build_joint_graph` and request identity currently omit region/row membership. Two otherwise similar geometry hypotheses cannot be distinguished by the region/row context they were derived from.
- The page-layout traversal is deliberately not a global-resolution gate. `test_unresolved_page_traversal_is_context_not_a_notation_gate` requires notation candidates to remain available when traversal is unresolved. Preserve this behavior.

The actual gap is therefore **loss of region/row provenance and incomplete coverage accounting**, not absence of a page-layout map and not permission to cross owners.

## Repository anchors inspected

All source links are pinned to the reviewed implementation commit, not the moving branch:

- [Page-layout region candidates and membership validation](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/page_layout.py#L60-L172)
- [Page-layout traversal and accounting invariants](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/page_layout.py#L210-L287)
- [PageLayoutMap membership and traversal validation](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/page_layout.py#L380-L520)
- [Scope qualification, region references, row hypotheses and graph invariants](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_relationships.py#L111-L671)
- [Owner-path resolution and row-hypothesis generation](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_relationships.py#L682-L1445)
- [Relationship graph construction and scope qualification](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_relationships.py#L1447-L2341)
- [Geometry-seeded parse request contract](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_reconstruction.py#L60-L110)
- [Joint graph construction](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_reconstruction.py#L737-L1100)
- [Geometry seed enumeration and bounded request materialization](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/pipeline/v1/specialists/notation_reconstruction.py#L1561-L2085)
- [Joint graph node model and identity](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/src/learning_platform/models/v1/notation.py#L110-L240)
- [Unresolved traversal is context, not a notation gate](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/specialists/test_notation_relationships.py#L1325-L1365)
- [Page-layout overlap, partial geometry and traversal fixtures](https://github.com/balajit/learning_platform/blob/879bc6dca5546033852727afce9aa798dc057b5a/tests/unit/pipeline/v1/specialists/test_page_layout.py#L421-L751)

## 2. Binding semantics

### 2.1 Four different concepts — do not collapse them

1. **Page-layout region candidate:** an existing `PageLayoutRegionCandidate`, derived from source hierarchy. It describes spatial context and provenance only.
2. **Region/group hypothesis:** a revisable, source-addressed grouping in the existing notation joint graph. It references one or more existing page-region candidates and row hypotheses, plus exact observations, tokens, owner and coordinate space. It is not an equation and is not a new model family or pipeline stage.
3. **Canonical content owner:** the exact existing owner path resolved from the canonical document/source address. It is the hard attachment boundary.
4. **Notation interpretation:** an existing grammar/resolver result. It alone can establish equation structure; page geometry and region membership cannot.

Do not add `NotationRegionEvidence`, `RegionAdmissionDecision`, `plan_notation_regions`, a region-planning stage, another layout map, or a second paragraph detector.

### 2.2 Hard and soft boundaries

Hard requirements for any parse request, geometry group or notation attachment:

- one physical page and one archive/source-index identity;
- one exact canonical owner path, including owner element IDs and element types;
- one non-null coordinate-space identity for geometry composition;
- source observations and tokens remain exactly source-addressed;
- no inferred owner from geometric containment, region membership, nearest center, column, traversal order or overlap.

Page-region IDs, traversal positions, columns, row hypotheses, geometry overlap and adjacency are contextual evidence. They may create or preserve alternatives; none is a hard ownership boundary. A row with `owner_scope != "single_owner"` is layout context only and cannot directly seed a notation parse request.

A multi-line expression or matrix may span several rows and page-layout regions **only when** all contributing source tokens and observations resolve to the exact same canonical owner and coordinate space. Region boundaries alone do not reject a valid composition. Conversely, identical geometry in two paragraph owners never permits a join.

### 2.3 Overlap and non-mathematical content

- Region membership is many-to-many. Preserve every membership, including traversal and column metadata. Never choose one region by nearest center or flatten overlaps into disjoint page partitions.
- A source observation may contribute to multiple region/group hypotheses. Keep separate deterministic hypothesis IDs and parent/provenance references; do not mutate the earlier hypothesis.
- Prose, tables, figure labels, captions and non-mathematical shapes remain competing non-mathematical interpretations. A region is not an equation because it contains aligned text or a line.
- Native text and native vector observations may support the same region simultaneously. A drawing/path is a geometry component linked by relationship/evidence IDs; it is never inserted as a synthetic grammar token.
- Image-only regions remain explicitly unsupported under the native-PDF/no-OCR scope. They must not become empty equations or disappear from coverage accounting.

## 3. Required model extensions — reuse existing records

All additions below are to existing models. Do not introduce a parallel region model.

### 3.1 Preserve the complete observation-to-region relation

Extend `NotationRelationshipGraph` with the complete page-local membership relation:

```python
observation_page_regions: tuple[
    tuple[str, NotationPageRegionReference], ...
] = ()
```

Each pair is `(observation_id, region_reference)`. It is sorted by `(observation_id, region_candidate_id)`; duplicate pairs are invalid; each observation ID must exist in `owner_attributions`. One observation may have several references. Retain each reference's traversal index and column IDs. An observation with no region has no pair; do not fabricate a region ID. Include this relation in graph identity and validate it against the `layout_region_references` derived from every `PageLayoutMap.spatial_element`.

Extend `RowHypothesis` with:

```python
page_region_candidate_ids: tuple[str, ...] = ()
```

This is the sorted unique union of region IDs for all row members. The graph validator recomputes it from `observation_page_regions` and rejects mismatches. The full per-observation references remain in `NotationRelationshipGraph.observation_page_regions`; do not duplicate bulky metadata inside every row.

Populate the graph relation in `build_notation_relationship_graph` by flattening the existing `layout_region_references` mapping. Populate each row's region-ID union from its member observations. Include both additions in their respective identity payloads. The existing relationship and page-geometry candidates continue carrying endpoint references; validate those references against the graph-level membership relation rather than replacing them.

### 3.2 Carry context into parse requests and joint nodes

Extend existing `GeometrySeededParseRequest` and `NotationJointGraphNode` with:

```python
page_region_candidate_ids: tuple[str, ...] = ()
row_hypothesis_ids: tuple[str, ...] = ()
coordinate_space: str | None = None
```

Validation:
- each ID is a 64-character SHA-256 identity;
- each tuple is unique and lexicographically sorted;
- `coordinate_space`, when present, is non-empty;
- a region/group geometry request must have one coordinate space;
- every referenced row ID must be one of the row hypotheses contributing observations to that request;
- a cross-owner or unattributed row may be retained as evidence, but cannot be the sole source of a parse request.

Include all three fields in request and node identity payloads. Include the exact owner path in the parse-request identity as well; it is currently a model field but is absent from `request_identity`. Do not rely on the geometry candidate ID alone to distinguish otherwise identical requests with different region/row provenance.

The source `NotationPageRegionReference` metadata remains on relationship endpoints and row-member references. The new ID tuples are compact provenance links, not a replacement for those detailed references.

### 3.3 Coverage is not global-resolution eligibility

Extend `NotationScopeQualification` with:

```python
region_coverage_disposition: Literal["complete", "partial", "unavailable"]
region_coverage_reasons: tuple[str, ...] = ()
```

Reasons are stable, sorted reason codes, not prose. The builder derives them from existing page-layout and observation-accounting evidence:

- `traversal_partial` or `traversal_unresolved` when traversal is partial/unresolved;
- `layout_observation_unavailable` when page layout reports unavailable observations;
- `unassigned_native_text` and/or `unassigned_native_drawing` when a source-addressed native text character or drawing component has no page-region membership;
- `image_only_content_unsupported` when a page-region candidate contains a source-addressed image observation but no source-addressed native `text_character` observation in that same region. An image region with native text in the same region is not image-only; image pixels are never treated as text.
- `region_geometry_incomplete` when a relevant region candidate has partial, unavailable or conflicting-coordinate-space geometry;
- `region_hypothesis_budget_exhausted` when the existing geometry-request or joint-graph budget leaves candidates unprocessed;
- `image_only_content_unsupported` when image-only content is present under the binding no-OCR scope.

Ignore intentionally independent/unbound trace characters and bboxlog events when deciding whether source-hierarchy region coverage is complete; their absence from a source-hierarchy region is not proof that native source text was lost. Keep their existing evidence dispositions.

Disposition is `unavailable` only when page observations/layout are unavailable; otherwise it is `partial` when one or more reasons exist, and `complete` only when no reason exists. The graph may still contain usable local candidates when coverage is partial or unavailable.

**Do not change the semantics of `global_resolution_eligible` to require complete traversal or complete region coverage.** It continues to answer whether the established page and canonical-owner boundaries permit the resolver to process the candidate graph. Coverage answers whether the system can claim it has enumerated the relevant page regions. The existing unresolved-traversal test is binding: unresolved traversal is context, not a notation gate. A partial-coverage result must never be reported as exhaustive.

## 4. Region/group hypothesis propagation algorithm

Keep the existing one-way pipeline:

`PageLayoutMap → NotationRelationshipGraph → candidate set/resolver → _geometry_seed_specs → GeometrySeededParseRequest → _build_joint_graph`.

No stage is added.

### 4.1 Build observation provenance indexes once

At the beginning of `_geometry_seed_specs`, build deterministic indexes:

- `owner_by_observation` from graph owner attributions;
- `region_refs_by_observation` from the complete `NotationRelationshipGraph.observation_page_regions` relation;
- `row_ids_by_observation` from all row-hypothesis memberships.

The graph-level relation is authoritative for the complete inventory. Cross-check endpoint references on `NotationRelationshipCandidate` and `PageGeometryCandidate` against it; a mismatch is invalid graph provenance, not a reason to silently union or choose one side. For each observation, retain all unique `NotationPageRegionReference` values keyed by `(region_candidate_id, traversal_index, column_candidate_ids)`; never overwrite one membership with another. Sort all index outputs before identity calculation.

### 4.2 Enrich each existing geometry seed

Extend the existing local `add(...)` helper in `_geometry_seed_specs`. After it has resolved the final token and observation sets:

1. Resolve every token's owner path. Reject the seed if token owner paths are not exactly the requested owner path.
2. For observations that are eligible to participate in the same notation component, require an attributed owner path equal to that exact path. Unattributed/cross-owner observations may remain in the graph as context but cannot be pulled into the parse component.
3. Resolve all region references for all selected observations. The request's `page_region_candidate_ids` is the sorted union of every contributing region ID. Do not select a single region, and do not infer missing memberships from geometry.
4. Resolve all row IDs for the selected observations. The request's `row_hypothesis_ids` is the sorted union. For a row-hypothesis seed, include that exact hypothesis ID.
5. Require one common non-null coordinate-space value for geometry composition. If selected evidence spans coordinate spaces, preserve the underlying source hypotheses but do not create a combined geometry request.
6. Add region IDs, row IDs, coordinate space and exact owner key to the deduplication key. Two otherwise similar seeds with different region/row membership are different hypotheses.

When a single observation belongs to two overlapping regions, the resulting seed contains both IDs. When a candidate spans two page regions or two row hypotheses under one exact owner and coordinate space, it retains both IDs. No region boundary alone rejects it.

### 4.3 Multi-line and multi-region composition

Do not build a page-wide all-pairs region join. Use only existing bounded evidence and token candidates:

- Existing relationship/page-geometry candidates provide neutral pair provenance.
- Existing row hypotheses provide bounded row membership.
- Existing candidate tokens provide exact source order and canonical owner.
- Existing resolver structures and grammar roots provide candidate component membership.

A multi-line/multi-region group is emitted only when an existing geometry/resolver candidate or a bounded token candidate already connects the contributing observations. Its group identity is a digest of the sorted parent candidate IDs, sorted region IDs, sorted row IDs, exact owner key, coordinate space, sorted observation IDs and sorted token IDs. The parse request consumes the exact selected tokens in source order. It does not synthesize tokens from geometry and does not concatenate across owner boundaries.

This is intentionally conservative: two visually adjacent rows are not joined merely because their boxes are close. If no existing candidate establishes a bounded relationship, preserve the two hypotheses independently and let the grammar/resolver retain ambiguity. G05 does not introduce a new geometric distance threshold or a new region-adjacency classifier.

### 4.4 Joint graph construction

Pass the enriched provenance through `GeometrySeededParseRequest` and `_build_joint_graph`. For every geometry node, union the request/seed region IDs and row IDs for the exact source observation/token set. Include these values and coordinate space in `add_node` identity and in `NotationJointGraphNode`.

For a resolved multi-line structure, derive the union from its exact `component_observation_ids` and `component_token_ids`; do not inherit a broader owner-wide region set. This ensures a matrix spanning two rows references those two row hypotheses and the page regions actually contributing to the structure, not every region in the paragraph.

The node's `source_observation_ids` and `source_token_ids` remain authoritative for exact source lineage. Region/row IDs are context/provenance, not replacements for source lineage.

## 5. Budgets, deterministic behavior and failure semantics

Reuse existing limits:
- relationship graph: `max_candidate_edges` and `max_geometry_comparisons`;
- geometry parse requests: `MAX_GEOMETRY_SEEDED_PARSE_REQUESTS` and `MAX_GEOMETRY_SEEDED_PARSE_TOKENS`;
- joint graph: `MAX_JOINT_GRAPH_NODES` and `MAX_JOINT_GRAPH_EDGES`.

Do not introduce an unbounded region cross-product or a new all-pairs pass. Charge membership/combination work to the existing geometry-comparison budget and request materialization to the existing request/node limits. If a request/node limit is reached, preserve emitted hypotheses, record the existing unprocessed candidate IDs, set the existing resource-limit outcome, and set region coverage to partial with `region_hypothesis_budget_exhausted`. Never return a truncated graph with complete coverage.

All IDs and tuples are independent of input iteration order: sort parent IDs, observation IDs, token IDs, region IDs, row IDs and reference metadata before hashing. New evidence creates a new deterministic hypothesis ID; prior hypotheses and source observations remain immutable.

## 6. Worked examples

### 6.1 Overlapping page regions

Observation `o1` belongs to region candidates `rA` and `rB`; `o2` belongs to `rB`. Both observations have owner path `(paragraph:p1)`, coordinate space `mupdf-page`, and a neutral geometry candidate relates them.

Expected geometry request:

```python
page_region_candidate_ids = (rA, rB)  # sorted; preserve both memberships
row_hypothesis_ids = (row7,)
coordinate_space = "mupdf-page"
owner_path = (paragraph_p1,)
source_observation_ids = (o1, o2)
```

The request is one hypothesis with two region memberships. It is not duplicated into an arbitrary choice of region A or B. If a later candidate uses only `o1`, it retains both `rA` and `rB`.

### 6.2 Multi-line matrix across two regions

Rows `row1` and `row2` and regions `r1` and `r2` contribute tokens `t1..t8). Every token and observation maps to the exact same paragraph owner and coordinate space. An existing candidate/grammar component covers the ordered token interval.

Expected joint geometry/group node references `(r1, r2)` and `(row1, row2)`, with only the contributing source observations and ordered tokens. The region boundaries do not reject the matrix. The geometry evidence does not manufacture row separators or grammar terminals; the existing grammar establishes matrix syntax.

### 6.3 Same visual row, different owners

The left text belongs to paragraph `p1`; the right text belongs to paragraph `p2`. Their boxes overlap and their page-region IDs may even be shared by a source-hierarchy grouping.

Expected: no combined request or joint node. Each owner can retain its own local hypothesis. A shared page region, overlapping bounds or common row context cannot override the exact owner path.

## 7. Implementation order

1. Add the complete `observation_page_regions` relation to `NotationRelationshipGraph` and `page_region_candidate_ids` to `RowHypothesis`; bind both into identity/validation.
2. Populate the graph-level relation and each row's region-ID union from `layout_region_references` in `build_notation_relationship_graph`.
3. Add the separate region-coverage disposition/reason codes to `NotationScopeQualification`; preserve the existing global-resolution semantics.
4. Enrich `_geometry_seed_specs` with observation→region and observation→row indexes, strict owner/coordinate checks, and provenance-aware deduplication.
5. Extend `GeometrySeededParseRequest` and `NotationJointGraphNode`; bind all new fields into their identity payloads.
6. Propagate exact component provenance into `_build_joint_graph`, including resolved multi-line structures.
7. Add the tests in the companion adversarial/acceptance document. Update all constructors/fixtures that instantiate the extended Pydantic models.

No capture profile, P1/P2 source identity, OCR, parser, second layout detector, canonical owner model or application orchestration change is part of G05.

## 8. Supersession and remaining gates

This amendment supersedes:
- source block `B0012`: its high-level requirements remain binding, with the concrete model/algorithm contracts above;
- source block `B0120`: the six listed requirements remain binding, now with explicit model fields, identity rules, bounded propagation and coverage semantics.

Unchanged source contracts remain authoritative, including §4 role allocation, §5.1–5.3 empirical policy, §6.2.1 drawing-owner scope, §6.8 no-new-layout-pipeline, §8.3 G05's blocker relationship to G07/G09/G10, and §8.4 readiness gating.

G05 design closure does not accept drawing-derived shapes. G07/G09/G10 must still satisfy their own structure/marker evidence contracts, and owner-association tests must be implemented and run before production acceptance. No empirical geometry threshold is introduced by this design.
