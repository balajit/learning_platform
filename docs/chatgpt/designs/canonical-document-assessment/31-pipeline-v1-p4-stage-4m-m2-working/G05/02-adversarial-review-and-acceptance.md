# G05 — adversarial review, worked contracts and acceptance

This document is subordinate to [01 — region hypotheses, admission and owner scope](01-region-scope-contract.md). It records the repository-grounded adversarial review and the tests required to implement G05 without weakening existing ownership, source-lineage or resource boundaries.

## 1. Adversarial review of the proposed contract

### A. Do not turn page traversal into a global parse gate

**Attack:** a page has native text and a valid paragraph owner, but mixed coordinate spaces or overlapping source regions make page traversal unresolved. If G05 sets `global_resolution_eligible=False`, all local notation candidates disappear even though their source and owner identities are valid.

**Counterexample already in the repository:** `test_unresolved_page_traversal_is_context_not_a_notation_gate` expects candidates and `global_resolution_eligible=True` for an unresolved traversal.

**Correction:** retain the test's behavior. Add a separate region-coverage disposition. Local candidates can be processed while page-wide coverage is partial/unavailable. The system must not label that result exhaustive.

### B. Region identity is not ownership

**Attack:** two paragraph owners share a page-layout region because it groups source hierarchy or geometrically overlapping observations. A naive grouping algorithm merges the text into one equation.

**Correction:** every request and joint node has exactly one owner path. Before creating the request, validate all selected token owner paths and all parse-participating observation attributions against that exact path. Reject the combined seed on any mismatch. Do not repair the mismatch by selecting a parent page root or the nearest region.

### C. Region membership is not a partition

**Attack:** one glyph/observation belongs to two overlapping page-region candidates. Code stores a single `region_candidate_id` (e.g. first/nearest) and loses the alternate membership; downstream identity and candidate coverage become input-order dependent.

**Correction:** preserve all references per observation, including traversal index and column IDs. Store sorted ID unions on request/node, and retain detailed references on relationship endpoints and row-member mappings. A source observation may appear in more than one region/group hypothesis without being copied or mutated.

### D. A row clique is not a complete equation region

**Attack:** the interval clique for the numerator row is treated as the entire equation; a denominator/matrix row in a second region is discarded because the regions differ.

**Correction:** row hypotheses are contextual components. A multi-row group is allowed only when an existing bounded relationship/resolver/grammar candidate connects exact tokens under one owner and coordinate space. The group carries all contributing row/region IDs. Do not add a page-wide all-pairs join or a distance threshold to force composition.

### E. Geometry must not become grammar

**Attack:** drawing paths or line components are inserted as artificial tokens; image-only content becomes an empty equation; a prose line is classified as a fraction or matrix solely from alignment.

**Correction:** drawings remain source-addressed geometry components linked by relationship IDs. Grammar consumes only existing ordered text tokens. Image-only regions remain unsupported and visible in coverage. Prose, tables, captions, figure labels and non-math shapes remain competing interpretations.

### F. Cross-owner row context must not become a parse seed

**Attack:** a row hypothesis has members from two owners or contains an unattributed observation. A seed builder takes its token union and parses across both.

**Correction:** rows with `owner_scope != "single_owner"` are context only. Every request must have a non-empty exact owner path and all selected tokens must match it. Cross-owner/unattributed members cannot be included in the request's source observations.

### G. Provenance must affect identity

**Attack:** request identity hashes geometry candidate, tokens and observations but omits region IDs, row IDs, coordinate space and owner. A change in region membership produces the same request ID; deduplication silently erases a distinct hypothesis.

**Correction:** hash exact owner path, coordinate space, sorted page-region IDs, sorted row IDs, source observation IDs, token IDs, grammar/parser versions and rule version. Include the same provenance in joint node identity and the enclosing graph digest.

### H. Coverage and resource exhaustion must be honest

**Attack:** request budget reaches 128 or token budget 64; later groups are dropped but region coverage remains complete. Or a new region cross-product exhausts memory before the existing limit is checked.

**Correction:** use existing request/token/node/edge/comparison limits. Charge combination work before allocation. Preserve processed results and existing unprocessed candidate IDs. Mark coverage partial with `region_hypothesis_budget_exhausted`; do not emit a complete-looking graph.

### I. Preserve source order; do not use layout traversal as token order

**Attack:** a two-column traversal interleaves region IDs and is used to concatenate grammar tokens. The resulting expression crosses columns or changes when traversal heuristics change.

**Correction:** token order remains the existing P2/source order in the candidate set. Region traversal is metadata only. The grammar request uses the exact ordered token IDs already selected by the candidate/geometry seed. Traversal may help explain layout, never rewrite source order.

## 2. Repository-aligned implementation sketches

These are design sketches for the existing modules, not claims that code has already been changed.

### 2.1 Build deterministic observation provenance

```python
def _region_provenance_indexes(
    graph: NotationRelationshipGraph,
) -> tuple[
    dict[str, tuple[NotationPageRegionReference, ...]],
    dict[str, tuple[str, ...]],
]:
    refs: dict[str, dict[tuple[str, int | None, tuple[str, ...]], NotationPageRegionReference]] = {}
    rows: dict[str, set[str]] = {}

    def retain(observation_id: str, values: Sequence[NotationPageRegionReference]) -> None:
        bucket = refs.setdefault(observation_id, {})
        for value in values:
            key = (
                value.region_candidate_id,
                value.traversal_index,
                value.column_candidate_ids,
            )
            bucket[key] = value

    for observation_id, reference in graph.observation_page_regions:
        retain(observation_id, (reference,))

    for edge in graph.candidates:
        retain(edge.source_observation_id, edge.source_page_regions)
        retain(edge.target_observation_id, edge.target_page_regions)

    for edge in graph.page_geometry_candidates:
        retain(edge.source_observation_id, edge.source_page_regions)
        retain(edge.target_observation_id, edge.target_page_regions)

    for row in graph.row_hypotheses:
        for observation_id in row.member_observation_ids:
            rows.setdefault(observation_id, set()).add(row.hypothesis_id)

    frozen_refs = {
        observation_id: tuple(sorted(
            values.values(),
            key=lambda item: (
                item.region_candidate_id,
                -1 if item.traversal_index is None else item.traversal_index,
                item.column_candidate_ids,
            ),
        ))
        for observation_id, values in refs.items()
    }
    frozen_rows = {
        observation_id: tuple(sorted(values))
        for observation_id, values in rows.items()
    }
    return frozen_refs, frozen_rows
```

The production helper should also add row memberships from every row hypothesis, not only those with a region reference. It must preserve an explicit empty region state rather than inventing a region.

### 2.2 Provenance-aware seed construction

```python
def _seed_provenance(
    observation_ids: Sequence[str],
    *,
    owner_path: Sequence[NotationOwnerReference],
    coordinate_spaces_by_observation: Mapping[str, str | None],
    owner_by_observation: Mapping[str, NotationObservationOwnerAttribution],
    region_refs_by_observation: Mapping[
        str, tuple[NotationPageRegionReference, ...]
    ],
    row_ids_by_observation: Mapping[str, tuple[str, ...]],
) -> tuple[tuple[str, ...], tuple[str, ...], str] | None:
    expected_owner = _owner_key(owner_path)
    spaces: set[str] = set()

    for observation_id in observation_ids:
        attribution = owner_by_observation.get(observation_id)
        if (
            attribution is None
            or attribution.status != "attributed"
            or _owner_key(attribution.owner_path) != expected_owner
        ):
            return None
        space = coordinate_spaces_by_observation.get(observation_id)
        if space is None or not space.strip():
            return None
        spaces.add(space)

    if len(spaces) != 1:
        return None

    region_ids = tuple(sorted({
        reference.region_candidate_id
        for observation_id in observation_ids
        for reference in region_refs_by_observation.get(observation_id, ())
    }))
    row_ids = tuple(sorted({
        row_id
        for observation_id in observation_ids
        for row_id in row_ids_by_observation.get(observation_id, ())
    }))
    return region_ids, row_ids, next(iter(spaces))
```

The caller must validate the selected token owner paths independently. Observation provenance does not replace token-owner validation. If a geometry seed legitimately contains a non-text observation (e.g. a drawing component), that observation still needs an exact owner attribution and compatible coordinate space.

### 2.3 Identity payload

```python
request_identity = {
    "geometry_candidate_id": candidate_id,
    "geometry_kind": geometry_kind,
    "component_role": component_role,
    "owner_path": [
        {"element_id": item.element_id, "element_type": item.element_type}
        for item in owner_path
    ],
    "coordinate_space": coordinate_space,
    "page_region_candidate_ids": list(page_region_candidate_ids),
    "row_hypothesis_ids": list(row_hypothesis_ids),
    "source_observation_ids": list(source_observation_ids),
    "token_ids": list(token_ids),
    "grammar_version": GRAMMAR_VERSION,
    "parser_version": PARSER_VERSION,
    "rule_version": RECONSTRUCTION_RULE_VERSION,
}
request_id = _digest(request_identity)
```

The same region/row/coordinate fields must enter `NotationJointGraphNode` construction and its `node_id` digest. Do not rely on a later graph digest to repair a collision in a node's own identity.

## 3. Worked acceptance fixtures

| Fixture | Setup | Required result |
|---|---|---|
| overlapping memberships | one observation is in regions A and B; another is in B; same owner/frame | request/node retains A and B, with deterministic identity |
| multi-line matrix | two rows and two regions, same paragraph owner and coordinate space; one existing grammar/component candidate covers the ordered tokens | one group may reference both row and region IDs; no synthetic tokens |
| two paragraph owners | visually overlapping geometry, different exact owner paths | no combined request/node; independent owner-local hypotheses survive |
| cross-owner row | `RowHypothesis.owner_scope="cross_owner"` | row retained as context; no row-seeded parse request |
| unattributed row member | one row member has no owner attribution | row retained; unattributed observation not included in a parse request |
| no region membership | same owner/frame, valid source observations but no region references | local request may survive with empty region IDs; coverage is partial if the missing membership is a relevant native source observation |
| traversal unresolved | valid local native text and owner, unresolved layout traversal | local candidates remain; coverage partial; global eligibility unchanged |
| traversal partial | some ordered regions and some unresolved regions | preserve both ordered and unresolved region IDs; local requests survive; coverage partial |
| image-only region | native page includes an image region but no native text evidence | no empty grammar candidate; unsupported content appears in coverage reasons |
| mixed text/vector | text and vector source observations in one region and same owner | text tokens parse; vector evidence links through relationship IDs only |
| prose/table/figure label | aligned ordinary text or non-math shape | no automatic equation admission; competing non-math interpretation retained |
| request budget | more than 128 eligible geometry requests | first bounded set retained; remaining candidate IDs recorded; coverage partial |
| token budget | one request exceeds 64 tokens | request not silently truncated; existing limit disposition retained |
| shuffled input | same graph evidence in different iteration order | same row, request, node and graph IDs |

### 3.1 Concrete multi-region example

Assume a paragraph owner `p-17`, coordinate space `mupdf-page`, region IDs `r-a` and `r-b`, and row IDs `row-1` and `row-2`. The matrix tokens are in source order `(t1,t2,t3,t4,t5,t6)`. A geometry/resolver candidate already covers observations `(o1,o2,o3,o4,o5,o6)`.

Expected request fields:

```python
owner_path = (NotationOwnerReference(
    element_id="p-17", element_type="paragraph"
),)
coordinate_space = "mupdf-page"
page_region_candidate_ids = ("<sha256-r-a>", "<sha256-r-b>")
row_hypothesis_ids = ("<sha256-row-1>", "<sha256-row-2>")
token_ids = ("t1", "t2", "t3", "t4", "t5", "t6")
source_observation_ids = ("o1", "o2", "o3", "o4", "o5", "o6")
```

The strings in angle brackets above are illustrative labels, not valid production IDs. Production IDs are full 64-character SHA-256 values. The grammar request receives the source-ordered tokens, not a region-sorted token list.

## 4. Test ownership and concrete test contracts

Add tests to existing modules; do not create a second test harness.

### `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`

- Extend existing row-hypothesis tests to assert each member's full region-reference membership, including one member in two overlapping regions.
- Tamper a row's member-region mapping: unknown member, duplicate pair, unsorted pair, or mismatched region reference must fail model validation.
- Preserve `test_unresolved_page_traversal_is_context_not_a_notation_gate`; add assertions that coverage is partial while local candidates remain eligible.
- Verify page-layout `partial`/ `unresolved`/ `observation_unavailable` dispositions map to coverage independently of global resolution eligibility.
- Verify relevant unassigned native text/drawing evidence creates a stable coverage reason; trace characters/bboxlog alone do not.
- Verify image-only content is explicitly represented as unsupported coverage, never as an empty notation candidate.
- Verify deterministic row identity after shuffling observations and region references.

### `tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py`

- Assert `GeometrySeededParseRequest` carries exact sorted region IDs, row IDs, owner path and coordinate space.
- Assert overlapping memberships are not collapsed and change request identity.
- Assert row/region provenance changes joint-node identity.
- Assert a multi-row/multi-region matrix candidate retains all contributing IDs.
- Assert two different paragraph owners never share a request or node, even when their geometry/region IDs overlap.
- Assert cross-owner and unattributed rows cannot seed a parse request.
- Assert source token order remains the candidate's source order, independent of traversal order.
- Assert budget exhaustion retains existing unprocessed IDs and partial coverage.

### `tests/unit/pipeline/v1/specialists/test_page_layout.py`

No new region detector is required. Reuse its current fixtures for two columns, spanning bands, overlapping regions, partial region geometry, mixed coordinate spaces and unresolved traversal. Add only a focused overlapping-membership fixture if existing fixtures do not already provide one.

## 5. Acceptance matrix

| Requirement | Design decision | Acceptance evidence |
|---|---|---|
| existing page layout reused | no second detector/map | references are existing candidate IDs |
| exact owner boundary | hard equality on full owner path | cross-paragraph counterexample rejected |
| exact coordinate space | one common non-empty value per geometry group | mixed-space candidate abstains |
| many-to-many regions | preserve all IDs and detailed refs | overlap fixture |
| multi-region/multi-row expressions | allowed with same owner/frame and existing bounded candidate | matrix fixture |
| region not semantic equation | grammar/resolver remains authoritative | prose/figure/table counterexamples |
| native vector support | geometry relation only; no synthetic token | mixed text/vector fixture |
| image-only scope | explicit unsupported coverage | no empty equation |
| unresolved traversal | local candidates remain usable | existing regression test retained |
| coverage completeness | separate explicit disposition | partial/unavailable tests |
| bounded execution | existing limits only | request/token/node/comparison tests |
| deterministic provenance | identity includes all region/row context | shuffle and identity mutation tests |

## 6. Final adversarial decision

**G05 is design-complete for the bounded M2 contract** when the parent contract and this acceptance suite are implemented as written. The design closes the ambiguity around overlapping regions, multi-line/multi-region composition, owner boundaries, region coverage, provenance identity and bounded failure semantics.

It does **not**:
- implement application source changes;
- claim empirical owner-association qualification has run;
- accept drawing-derived fraction/accent/radical structures (G07/G09/G10);
- add OCR, image recognition, a new layout detector or a new region-planning stage;
- promote any geometry threshold or infer semantics from region membership.

No application tests were run for this documentation-only amendment. The required tests are explicit and repository-aligned; test execution belongs to the subsequent implementation/qualification change.

## 7. Runtime implementation and verification update — 2026-12-19

G05 runtime behavior is implemented in the existing relationship and reconstruction paths; no region-planning model or parallel layout pipeline was added. `NotationRelationshipGraph` now carries the complete sorted observation-to-region relation and validates endpoint references against it. `RowHypothesis` preserves the union of member region IDs, with region membership included in row identity. `NotationScopeQualification` reports complete, partial, or unavailable region coverage independently of global-resolution eligibility. Row-comparison exhaustion retains already emitted hypotheses and an explicit frontier. Geometry-seeded requests and joint-graph nodes carry exact owner, coordinate-space, region, and row provenance in their identities; request admission rejects mixed or unavailable ownership/coordinate evidence and preserves token source order. Request and joint-node budget exhaustion marks reconstruction region coverage partial while retaining completed outputs.

| G05 acceptance behavior | Executable evidence |
|---|---|
| overlapping observation memberships and row region union | `test_relationship_graph_preserves_overlapping_region_memberships_and_row_union` |
| multi-row/multi-region request within one owner and coordinate space | `test_geometry_request_spans_multiple_rows_and_regions_with_one_owner_and_frame` |
| identical-geometry observations under different owners remain separate | `test_identical_geometry_in_distinct_owners_never_shares_a_seed` |
| cross-owner and unattributed rows remain context-only | `test_row_hypotheses_with_mixed_or_missing_ownership_do_not_seed_requests` |
| unresolved traversal preserves local candidates with partial coverage | `test_unresolved_page_traversal_is_context_not_a_notation_gate` |
| unavailable coverage does not disable local candidates | `test_region_coverage_is_unavailable_without_blocking_local_candidates` |
| row/request budget exhaustion retains results and marks incomplete coverage | `test_row_budget_exhaustion_preserves_emitted_hypotheses_and_marks_partial_coverage`; `test_geometry_request_budget_retains_processed_requests_and_marks_partial_coverage` |
| region/row/coordinate changes affect request and node identities | `test_region_and_row_provenance_change_request_and_joint_node_identity` |
| shuffled observations preserve graph, request and joint-node output | `test_relationship_graph_membership_is_deterministic_under_shuffled_inputs` |

**Executed local verification:** `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py` — **99 passed, 6 warnings**. `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py` — **4 passed, 6 warnings** after aligning two assertions in `test_joint_reconstruction_keeps_unqualified_v_squared_geometry_unresolved` with the active `sd05.equation.equality.v1` production used for `=`; the physics-template abstention assertions remain unchanged. Ruff passed for the changed implementation/test files, Python compile checks passed, and `git diff --check` passed.

**Qualification limitations:** the supplementary `uv run mypy src/learning_platform/pipeline/v1/specialists` command remains red with 106 errors across 12 files; this run does not establish a clean mypy gate or attribute all errors to this change. Remote CI has not run for this local change set. These are not production qualification or G16 evidence. G05 is implemented and locally verified within the listed scope; empirical owner-association/held-out qualification remains open, and G07 has not started.
