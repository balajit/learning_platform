<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G05 continuation — region hypotheses

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.8 — 6.8 Region hypotheses and owner/region boundaries — reuse existing page layout

## Original source blocks

<a id="src-b0120"></a>
<!-- SOURCE_BLOCK_START id="B0120" sha256="b27c4fb64f228042c4ac91a609eba0ff468efca32b0ea23b5a100108901ff72e" -->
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

<!-- SOURCE_BLOCK_END id="B0120" -->
