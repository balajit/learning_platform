# 10 — Pipeline V1 Phase 2: Evidence-First Table Reconstruction

**Status:** Target design and implementation plan; design only  
**Branch:** feat/dev_canonical_model_impl  
**Depends on:** 09 — PDF Pipeline V1: Independent, Source-First Architecture  
**Solution inputs:** SD-10 Table Detection and Boundary Reconstruction; SD-11 Table Topology Reconstruction; SD-12 Table Cell Content Reconstruction  
**Implementation authorization:** Not granted. This document does not start Phase 2 or modify production code.


> **Cross-cutting identity rule:** Every canonical element entering baseline A receives an origin ID. Any meaningful family-specific transformation creates a new Base64URL composite ID carrying the complete lineage through all prior splits, joins, merges and other transformations. Split outputs require distinct stable child discriminators; merge outputs retain every parent lineage. Preserve the typed transformation records and source accounting rules. See Canonical Document Contract v1 §4.2.1 and Part 14 §6.5; family-specific designs must not define competing identity schemes.

---

## 1. Executive decision

Phase 2 adds table reconstruction to the independent, source-first PDF Pipeline V1. It implements three distinct responsibilities as a sequence of evidence-producing capabilities:

1. **SD-10 — region and boundary:** establish the source-table inventory, discover native candidates, match candidates to source regions, establish component-local boundaries and orientation, and preserve conflicts.
2. **SD-11 — topology:** preserve native row/column/cell slot structures and alternative topologies; assess spans, headers, irregularity and positional relationships without regularizing the grid.
3. **SD-12 — cell content:** assign source observations to supported cells, compose mixed content inside cells, compare native extraction with source-backed content, and account for completeness by modality.

These are separate bounded stages with explicit ownership. A candidate is not a table; a table boundary is not a topology; a topology is not cell content. No stage may silently perform the next stage's work.

Phase 2 builds on the Phase 1 source session, PyMuPDF mapper, immutable source mould, observation index, interpretation workspace, V1 canonical builder, reconciliation and certification. It does not call or adapt the legacy pagewise stages, legacy table emitter, legacy TableBlock construction path, or parser2 table handling.

**Target output:** one V1 canonical table representation with source-traced region components, topology, cell ownership, ordered mixed content, uncertainty and completeness. All native attempts and source observations remain independently recoverable. No second canonical document model is introduced.

## 2. Scope and non-goals

### In scope

- Page-local table and structured table-like chart region inventory.
- Native PyMuPDF table candidate capture and bounded alternate attempts.
- Per-component boundary and orientation evidence.
- Row/column/cell slot topology, spans, header evidence and irregular structures.
- Source-element-to-cell assignment and cell-local mixed-content composition.
- Native Table.extract comparison and modality-aware completeness.
- V1 table model contract extension, canonical builder integration, reconciliation and certification.
- Targeted visual adjudication and qualification fixtures.

### Explicitly out of scope

- A second/custom general-purpose table detector or generalized geometry engine.
- OCR-based raster table detection or OCR cell reconstruction.
- Automatic semantic header interpretation.
- Automatic formula/chemical meaning inference from cell position or neighboring values.
- Cross-page table joining (PD-19); Phase 2 emits page-local structures and continuity evidence only.
- Arbitrary projective/perspective transforms or generalized non-rectangular table geometry beyond source-supported polygons.
- Table rendering, Markdown/DataFrame export as canonical data, or student-facing presentation design.
- Reuse of legacy table extraction/emission code as the V1 implementation.
- Broad changes to Book, StudyPlan or learning-domain orchestration.

A raster image that appears to contain a table remains an image/source region with an unresolved table-structure capability unless a separately authorized OCR/table-structure design is implemented.

## 3. Governing evidence and ownership model

| Layer | Owner | What it establishes | What it must not claim |
|---|---|---|---|
| Immutable page observations | Phase 1 source capture / mapper | Text, characters, drawings, image resources and placements, geometry, links, annotations, widgets, page context and capture outcomes | Table semantics, cell membership or semantic order |
| Native table attempts | SD-10 adapter | Versioned find_tables candidates, bounds, cell geometry, row/column projections, header and extraction projections | Ground truth or source-table inventory |
| Source table inventory and boundary adjudication | SD-10 | Logical source structures, page-local components, edge support, orientation, candidate match, conflicts and review disposition | Cell topology or cell content ownership |
| Native/derived topology | SD-11 | Rows, columns, positional slots, None, cell bounds, header metadata, optional placements/spans and alternatives | Cell text reconstruction or header meaning |
| Cell ownership/content | SD-12 | Source-to-cell assignments, cell-local ordered groups, mixed modalities, discrepancies and completeness | Rewriting source observations or inventing cells |
| Canonical V1 builder | Phase 1 canonical boundary | Typed V1 table/cell/content nodes and relationships from accepted evidence | Re-reading PDF or deciding unsupported semantics |

### 3.1 Source inventory is independent of detection

Before candidate quality can be assessed, establish a source inventory from the original page evidence and, where needed, targeted visual inspection. It must identify:
- logical source tables or structured table-like charts;
- page-local region components for each logical structure;
- likely non-table lookalikes (framed panels, aligned prose, diagrams, charts, exercise columns);
- source regions for which no native candidate exists.

Keep separate the questions "is this a source table/chart?" and "does this native candidate match its source boundary?" A framed panel may be accurately bounded by PyMuPDF and still be a false positive as a semantic table.

The inventory is an adjudication/evidence record, not a new runtime detector. In production, candidate generation begins with native PyMuPDF capability; source evidence, explicit hypotheses and targeted review establish the supported inventory and disposition.

### 3.2 Logical table versus page-local components

A logical table/chart can comprise multiple discontiguous page-local grid components. Model the logical entity and components separately. Do not create a whitespace-spanning bbox or merge components because a detector did so. Do not split them into unrelated logical tables solely because the detector returned separate candidates. Component association requires explicit source evidence such as labels, sequence, conventions or visual relationship; proximity alone is insufficient.

Each component has its own page identity, immutable page-space polygon/bounds, local orientation frame where needed, edge-support records, candidate-attempt links, and boundary disposition. Cross-page membership is deferred to PD-19.

## 4. Phase 2 pipeline

~~~text
Phase 1 immutable source mould + observation index
                       |
                       v
             Source table inventory
                       |
                       v
        Native find_tables baseline attempt
                       |
           source-motivated alternate?
                       |
                       v
      Candidate matching and boundary review
                       |
                       v
      Component frame + edge support records
                       |
                       v
          SD-10 region disposition
                       |
                       v
       Preserve native topology per attempt
                       |
                       v
       Baseline/refined/alternate comparison
                       |
                       v
        SD-11 topology disposition
                       |
                       v
        Source observation -> cell candidates
                       |
                       v
         SD-12 ownership adjudication
                       |
                       v
       Ordered mixed-content cell composition
                       |
                       v
      Native/source discrepancy + completeness
                       |
                       v
         V1 canonical table construction
                       |
                       v
      Table-region reconciliation/certification
~~~

The stages may be implemented as separate functions/modules or cohesive services, but their input/output contracts and ownership boundaries are mandatory. The orchestration must not collapse them into one heuristic that returns a rectangular list of strings.

## 5. SD-10 — Table-region discovery and boundary reconstruction

### 5.1 Capture the baseline first

For every eligible page in the source session:
1. Reuse the captured page and drawing paths from Phase 1; do not re-open the PDF or re-extract drawings just for tables.
2. Preserve the page identity, page boxes, rotation, coordinate frame, capture profile and exact PyMuPDF/MuPDF version.
3. Run the documented default Page.find_tables() once as the mandatory baseline.
4. Materialize all returned data while the owning page is alive: candidate identity, bbox, cell bounds including None, row/column counts, header metadata and exact Table.extract output (including null/empty values).
5. Record exact effective arguments, implicit defaults, attempt class and outcome. Do not store only a boolean, bbox or Markdown string.
6. Treat no candidates as NO_TABLE_IDENTIFIED for that attempt only; it is not proof of source-table absence.

The 2.2 default is layout-gated (use_layout=True). It is not equivalent to a pure line baseline. Record implicit default and explicit configuration distinctly.

### 5.2 Bounded alternate attempts

Run an alternate only when an observation or unresolved inventory item gives a concrete hypothesis about a miss or degradation. Examples:
- lines_strict where rectangle graphics plausibly create false grid lines;
- text where source evidence indicates a borderless aligned table;
- independent horizontal/vertical strategies where the source construction differs by dimension;
- use_layout=False to test whether layout gating suppresses a source-supported candidate;
- union=True or refine=True as derived attempts, not independent confirmation;
- captured paths to reuse the Phase 1 drawing observations;
- add_lines/add_boxes only as explicitly derived virtual inputs, never as original source drawings.

Classify attempts as BASELINE, ALTERNATE, DERIVED or PARAMETER_PROBE. Record the hypothesis, evidence references, exact arguments, version and parent attempt. Reusing paths, unioning candidates, refining a grid or changing a strategy does not create independent source evidence. Do not exhaustively sweep strategies/tolerances or choose the most regular output.

### 5.3 Boundary support is edge-specific

For every selected component, record support for each outer edge. Evidence may include:
- original vector segments, stroked paths and filled border geometry;
- text extents and repeated row/column alignment;
- image placement extents and transformed footprints;
- stable spatial separation/whitespace;
- targeted rendered-page evidence.

A native candidate bbox, cell count, extraction string, regular grid, or agreement between derived attempts is not independent edge support. Record the evidence references, direct/derived basis, page-space geometry, local-axis coordinate, support disposition and conflicts for every edge. If a material edge is ambiguous, abstain and preserve alternatives.

Also record text, drawings and image placements contained by, intersecting, crossing or outside each candidate. This is boundary coverage evidence, not cell ownership.

### 5.4 Orientation-aware and discontiguous regions

Original source coordinates remain immutable in the PD-00 page frame. A page /Rotate value and a table/chart's local presentation orientation are different facts.

Where source direction evidence demonstrates a rotated component:
1. Establish a local origin and two basis vectors from source text directions, drawing segments, image transforms and page context.
2. Resolve axis signs only from source progression/labels/sequence evidence.
3. Preserve the exact observations supporting the frame and mark it SUPPORTED, CONFLICT or INSUFFICIENT_EVIDENCE.
4. Transform all four corners of source rectangles to local polygons for comparison; do not rewrite page-space geometry.
5. Keep component-local axes separate from page axes and detector row/column indices.
6. If one apparent region contains multiple orientations, represent separate components; if orientation cannot be established, retain ambiguity.

Do not add a general-purpose coordinate engine. The origin + two basis vectors are the scoped transform; extend only for a qualified source case that requires it.

### 5.5 Outcomes and source-review dispositions

Attempt/evidence outcomes include TABLE_CANDIDATE, BOUNDARY_SUPPORTED, BOUNDARY_CONFLICT, PARTIAL_CANDIDATE, NO_TABLE_IDENTIFIED, INSUFFICIENT_EVIDENCE, DETECTION_FAILED and UNSUPPORTED.

Source-review dispositions are separate: SOURCE_TABLE_CONFIRMED, SOURCE_TABLE_ABSENT, CANDIDATE_FALSE_POSITIVE, CANDIDATE_PARTIAL, CANDIDATE_OVER_MERGED, SOURCE_TABLE_MISSED, SOURCE_BOUNDARY_UNRESOLVED.

Do not mix review dispositions into the runtime detector outcome enum. A logical entity is boundary-supported only when every required component and their association are supported. A supported component must not be downgraded merely because a different component remains unresolved.

### 5.6 Visual adjudication

Render the original page with Page.get_pixmap() only when structured evidence cannot resolve a material boundary, component association or orientation question. Record render parameters, coordinate mapping and the exact visual decision/evidence. Rendering supplements; it does not replace or mutate source observations.

## 6. SD-11 — Table topology reconstruction

### 6.1 Preserve native topology verbatim

For every SD-10 candidate and every attempt, materialize separately:
- row_count and col_count;
- ordered rows, each row bbox and ordered row.cells slot array;
- every None entry at its exact row/column position;
- Table.cells sequence as a separate native projection (not a slot-indexed matrix);
- header bbox, cell bounds, names and external state;
- optional placements, header_rows, section_rows and other observed refinement attributes with availability state;
- refined topology as a separate result, never overwriting baseline;
- exact attempt, version and SD-10 candidate references.

Materialize while the page is valid; never retain live PyMuPDF TableFinder/Table objects in the canonical model. Optional, undocumented or unpopulated attributes must distinguish AVAILABLE, NOT_POPULATED, UNAVAILABLE and FAILED.

### 6.2 Preserve alternatives; do not regularize

Baseline, pure-line, union and refined topologies remain independent alternatives. Record changed/moved/added/removed boundaries, row/column counts, slot arrays, None entries, cell sequence, header metadata and spans. A refined topology may be less faithful despite being more regular.

rows[].cells is the positional slot view. Table.cells is a separate geometry sequence and must never be zipped to row/column indices. placements is a separate refined span-aware view; do not overwrite either of the others with it.

A None slot means only that this native topology has no cell rectangle at that position. It is not automatically a merged continuation, empty cell, intentionally absent cell, missing geometry or detection failure. A refined colspan/rowspan is a native hypothesis requiring source support.

Preserve actual row heights, column widths, gaps, irregular extents, overlap and conflicts. Never create a missing cell or copy neighboring values to make a rectangular grid.

### 6.3 Rows, columns, spans and headers

Preserve native page-axis indices and geometry. Consume SD-10's component-local frame via a separate axis mapping; do not transpose/renumber native arrays in place. A semantic mapping such as period/group axes for a rotated periodic chart is derived and source-traced.

A span is accepted only when native placement evidence and source geometry support it. If baseline/refined/source evidence disagree, retain each alternative and mark the affected topology unresolved/conflicted.

Preserve header.names, header.cells, header.bbox, header.external, and optional header_rows/section_rows. These are native header/section observations, not semantic heading hierarchy. Do not infer header meaning from label wording, first-row position or repeated values.

Topology outcomes include TOPOLOGY_PRESERVED, TOPOLOGY_REFINED, TOPOLOGY_IRREGULAR, TOPOLOGY_CONFLICT, TOPOLOGY_PARTIAL, TOPOLOGY_UNRESOLVED, TOPOLOGY_UNAVAILABLE and TOPOLOGY_FAILED.

## 7. SD-12 — Cell content reconstruction

### 7.1 Eligible cells and source-element assignment

Only cells belonging to an SD-10 supported region and an SD-11 supported topology are eligible for definitive content assignment. Keep unresolved topology alternatives separate; a missing cell rectangle is not an assignable cell.

For every source observation in the table region:
1. Preserve its original source address, parent hierarchy, geometry, coordinate frame, capture provenance and raw value.
2. Derive comparison geometry in the component-local frame where SD-10 defines one; retain original page-space geometry.
3. Generate candidate cell relationships and record the measured relation: contained, intersects, touches, crosses or outside.
4. Assess ownership using geometry plus source structure and boundary support. Full containment is strong evidence, but not sufficient for rules, borders, backgrounds, shared annotations or other non-content roles.
5. If one owner is uniquely supported, record that assignment and its evidence/rule.
6. If an observation intersects multiple cells, crosses a boundary, or has competing structural meaning, preserve all candidate owners and abstain. Do not select by centroid, nearest cell or largest overlap alone.
7. Keep content inside a table region but outside all cells as explicit unassigned table-region content.
8. Keep external header observations distinct from body-cell content.
9. Account for every observation as cell content, structural boundary, cell appearance/background, linked non-owning evidence, unassigned table-region content, unresolved or outside the region.

A source span that crosses cells is never rewritten. If independent character observations establish a safe partition, create derived fragments referencing the exact original character addresses; retain the original span. If no safe split is supported, keep a multi-cell conflict. Do not split an indivisible character or infer missing characters.

A path may be a table rule, border, cell appearance, diagram or symbol. A bbox intersection cannot determine its role. Preserve path items/paint attributes and assess role using SD-10/11 evidence. For images, preserve resource identity separately from each placement, including transform, mask and clipping context; assign the placement only when its transformed footprint and source context support it.

### 7.2 Ordered mixed-content cell composition

A cell is a content region, not a string. Preserve source character/span hierarchy and style, font, size, color, flags, writing mode, direction, baseline and geometry where available.

Use the Phase 1 text/math/image/vector specialists for supported content. A cell may contain several groups: heading, prose, equation, list, image, vector mark, link, annotation or widget. Keep them as typed content nodes with source lineage. Do not flatten them into a single text run or treat native Table.extract as complete content.

Cell-local reading order is separate from source extraction order, paint order, page reading order and native row/column indices. Use text direction/grouping evidence and SD-10's local frame. Do not sort every object by top-left coordinate or content-stream order to manufacture a total sequence. Preserve separate groups or alternative sequences when order is not established.

A merged cell owns content once. Covered row/column slots reference the span relationship; they do not receive copied content. A source observation explicitly shared across positions keeps one identity with multiple supported relationships. Ambiguous cross-cell ownership remains unresolved.

Preserve links, annotations and widgets as native objects with their destination/content/field information; associate them with cells only when geometry or explicit target evidence supports it. Preserve meaningful fills, colors and strokes separately from text and grid boundaries.

### 7.3 Native/source comparison and completeness

Preserve exact Table.extract output for each attempt/version/candidate/row/cell, including None and empty strings. Compare it with source-backed cell content without rewriting either. Classify at least:
- exact agreement;
- whitespace/line-break difference;
- ordering difference;
- missing source text;
- unmatched native text;
- likely character/glyph mapping difference;
- text assigned to another cell;
- non-text source observations not represented in native extraction.

to_markdown, to_pandas, HTML and other convenience projections are not canonical topology or cell content. In particular, a projection that fills missing slots to approximate spans must not erase the difference between empty, merged, missing geometry and unavailable content.

Per-cell dispositions:
- CELL_CONTENT_COMPLETE
- CELL_CONTENT_PARTIAL
- CELL_CONTENT_UNRESOLVED
- CELL_EMPTY_OBSERVED
- CELL_CONTENT_UNAVAILABLE
- CELL_EXTRACTION_FAILED
- CELL_GEOMETRY_MISSING

An empty string, no captured text, or None slot does not establish CELL_EMPTY_OBSERVED. That status requires supported cell geometry and adequate examination of every relevant, available modality. Record text, drawing, image placement, visual review and OCR (if separately authorized) as available, partial, unavailable, failed or not applicable. Overall completeness cannot exceed the weakest required modality/ownership evidence.

At table-region level, every in-scope source observation must be cell-owned, structural boundary, cell appearance, linked non-owning evidence, unassigned table-region content or unresolved. A cell with partial assigned content and unresolved observations is partial, not complete.

## 8. Canonical V1 model and builder integration

### 8.1 Current model gap (verified)

The current V1 DocumentNodeV1 imports the legacy ContentBlock union. The existing TableBlock/CanTableCell types in models/document.py are insufficient as a complete SD-10/11/12 representation:
- CanTableCell.content is only list[TextRun], so it cannot own ordered mixed content such as paragraphs, equations, lists, images, figures, drawings, links or widgets;
- rows/cells do not represent the positional None slot view separately from the compact Table.cells view;
- cell/row/component geometry, coordinate frame, native attempt identity, topology alternatives, evidence references, ownership status and modality completeness are not first-class typed fields;
- row_span, col_span and header cannot alone express uncertain/native versus accepted span/header evidence;
- a single table bbox cannot represent a logical table with discontiguous page-local components.

These are verified gaps in the current type definitions, not an assertion that the entire V1 contract is missing. Phase 2 must close them before table output is considered certified.

### 8.2 Recommended model direction

Keep CanonicalDocumentV1 as the only canonical envelope. Extend the V1 content/relationship contracts, not the legacy model and not a second canonical document.

Preferred structural direction:
- a table node owns explicit page-local region-component references and logical table metadata;
- each component references its accepted boundary evidence and the candidate attempts it adjudicates;
- topology is represented as versioned attempt records with exact row slot arrays (including null slots), compact cell geometry sequence, header records and optional refined placements;
- accepted row and cell structures are explicit typed entities with stable IDs, native row/column positions, geometry/coordinate-frame references, span relationships and topology disposition;
- cell content is represented by references to ordinary V1 content nodes (paragraph, equation, list, figure/image, drawing, etc.), not by a text-only list[TextRun];
- source observations and derived fragments retain their original source addresses and transformation provenance;
- unresolved alternatives and unassigned region observations remain represented and queryable.

The implementation may choose whether rows/cells become first-class DocumentNodeV1 children or typed structural records referenced by content nodes. The choice must preserve graph identity, mixed content, explicit slot positions, cell ownership and round-trip serialization. Prefer first-class nodes if the canonical graph/consumer contract can express row/cell containment cleanly; otherwise define typed table-local IDs and explicit node-reference edges. Do not hide required state in arbitrary metadata dictionaries.

### 8.3 Canonical construction rules

Only the Phase 1 canonical builder creates canonical IDs and hierarchy. Table processors produce evidence and accepted interpretation records; they do not create competing canonical nodes.

- Stable IDs derive from source addresses, table/component/topology identity and semantic role, with deterministic retry behavior.
- A table's logical identity is distinct from its page-local region components.
- Native candidate/topology attempts are evidence records, not canonical semantic content.
- Only accepted topology is used for definitive cell ownership; unresolved alternatives remain attached as alternatives.
- Cell content nodes are linked once to their owning cell; shared references do not duplicate source ownership.
- Row/column position, cell span and header claims are explicit and evidence-backed.
- Empty, missing, unavailable, failed and unresolved states remain distinct.
- Cell-local order is a scoped sequence and is not promoted to document reading order.
- Table title/caption/axis-label associations remain separate relationships owned by PD-16/PD-18.
- Cross-page continuity remains a separate PD-19 relationship; do not merge page-local grids in Phase 2.

## 9. Proposed Pipeline V1 table package

Responsibility map; implement only the cohesive modules needed by the first vertical slice.

~~~text
pipeline/v1/
    pdf/
        tables/
            contracts.py          # attempts, candidates, components, outcomes
            capture.py            # Page.find_tables invocation/materialization
            inventory.py          # source-table inventory and lookalike review
            boundary.py           # candidate matching, edge support, local frames
            topology.py           # exact native topology and alternatives
            assignment.py         # source observation -> candidate cell relations
            composition.py        # ordered mixed-content cell composition
            comparison.py         # Table.extract vs source-backed cell content
            completeness.py       # cell/region modality dispositions
            visual_review.py      # targeted render/adjudication records
    interpretation/
        dispatch.py               # shared bounded specialist dispatch
    canonical/
        builder.py                # sole V1 table/cell node construction
        reconcile.py              # extend Phase 1 source disposition checks
        certify.py                # extend V1 table invariants
~~~

Keep PyMuPDF calls in the PDF adapter. Keep region/topology/cell interpretation in typed records. Keep format-neutral canonical assembly in the shared V1 builder. Do not build a general table framework or plug-in registry before multiple qualified use cases require it.

## 10. Processing pseudocode

~~~python
def process_tables(page_context, source_mould, observation_index, profile):
    # SD-10: candidate discovery
    baseline = capture_find_tables(
        page_context.page,
        attempt_class="BASELINE",
        args=profile.table_baseline_args,
    )
    preserve_exact_attempt(baseline)

    inventory = establish_or_load_source_inventory(
        page_context=page_context,
        source_mould=source_mould,
        # Inventory is independent of native candidates.
    )

    attempts = [baseline]
    for hypothesis in inventory.native_attempt_hypotheses:
        attempts.append(run_bounded_attempt(
            page_context=page_context,
            hypothesis=hypothesis,
            reuse_captured_paths=source_mould.drawings,
        ))

    components = match_candidates_to_components(
        inventory=inventory,
        attempts=attempts,
    )
    for component in components:
        assess_component_orientation(component, source_mould)
        assess_each_outer_edge(component, source_mould, attempts)
        assess_text_drawing_image_coverage(component, source_mould)
        adjudicate_boundary_or_retain_conflict(component)

    # SD-11: preserve and assess topology per attempt
    topologies = []
    for candidate in all_candidates(components, attempts):
        topologies.append(materialize_native_topology(candidate))
        if topology_hypothesis_justifies_refine(candidate, source_mould):
            topologies.append(materialize_refined_topology(candidate))
    topology_decisions = compare_without_overwriting(topologies, source_mould)
    accepted_cells = cells_from_supported_topology_only(topology_decisions)

    # SD-12: assign source observations and compose content
    assignments = []
    for observation in observations_in_supported_regions(source_mould, components):
        candidates = spatial_cell_candidates(
            observation=observation,
            cells=accepted_cells,
            coordinate_frames=components.local_frames,
        )
        assignments.append(adjudicate_ownership(
            observation, candidates, source_structure=observation_index
        ))

    cell_content = compose_ordered_mixed_content(
        assignments=assignments,
        specialists=bounded_specialist_dispatch(),
        preserve_unresolved=True,
    )
    comparisons = compare_native_extracts_with_source_content(
        attempts=attempts,
        topology=topologies,
        cell_content=cell_content,
    )
    completeness = assess_cell_and_region_completeness(
        source_mould, components, accepted_cells, assignments, cell_content
    )

    # Canonical construction happens only after evidence/interpretation.
    table_records = build_v1_table_records(
        components, topology_decisions, cell_content,
        comparisons, completeness,
    )
    reconcile_all_table_region_observations(table_records, source_mould)
    certify_table_contract(table_records)
    return table_records
~~~

Pseudocode is normative about stage order and evidence preservation, not exact method names. Inventory/review may be partly human-adjudicated during qualification; runtime must not pretend a missing visual adjudication has occurred.

## 11. Implementation sequence and vertical slices

### Phase 2.0 — Model and contract qualification

- Audit V1 canonical contract and existing TableBlock/cell types against §8.
- Define typed source table, region component, edge support, native attempt, topology, slot, span, cell ownership, mixed-content and completeness contracts.
- Decide row/cell node identity/reference strategy.
- Add serialization/reload and invariant tests before any detector orchestration.
- Confirm the PyMuPDF runtime and flags profile with SD-11 capture design.

### Phase 2.1 — SD-10 boundary evidence slice

Start with one controlled ruled table and one negative framed panel. Capture default baseline, source inventory, four-edge support, candidate match, false-positive/absence distinctions and region reconciliation. Then add borderless, partial-rule, image-intersecting and discontiguous/rotated components.

### Phase 2.2 — SD-11 topology slice

For a supported region, preserve row slot arrays, compact cells, header and optional placements independently. Add None slots, empty-versus-missing geometry, irregular rows, external headers, merged cells and baseline/refined conflicts. Do not implement cell content yet beyond preserving native extract projections.

### Phase 2.3 — SD-12 assignment slice

Assign simple text spans to supported cells using unique evidence. Add cross-cell spans, structural rules, image placements, unassigned region content and ambiguous ownership. Verify every observation receives a disposition and no source object is duplicated/dropped.

### Phase 2.4 — Mixed content and completeness

Add ordered multi-paragraph/list/equation/figure/image/vector content, cell-local order, links/annotations/widgets, native/source comparison and per-modality completeness. A cell cannot be complete while required observations or modality coverage remain unresolved/unavailable.

### Phase 2.5 — Canonical integration and corpus qualification

Build V1 table/cell structures, certify, serialize/reload and exercise downstream read projections. Qualify on controlled synthetic PDFs and independent real PDFs, including the SD-10/11/12 evidence fixtures. Do not declare broad table support from one happy-path table.

## 12. Testing and acceptance criteria

### SD-10 tests

- Baseline call and exact configuration/version/outcome are persisted.
- Alternate attempts occur only from recorded hypotheses and retain parent/evidence links.
- Default layout-gated, pure-line, text, strict-line, union and refine outputs are not collapsed or counted as independent votes.
- Source inventory can include a table missed by all native attempts.
- A framed panel or aligned prose candidate can be adjudicated as false positive.
- Each component's four edges have explicit support records.
- Image placements are included in boundary coverage.
- Discontiguous logical tables preserve component identity without a whitespace-spanning envelope.
- Rotated components use local frames while original page-space geometry remains unchanged.
- Unresolved material edges remain unresolved and trigger targeted visual review when required.

### SD-11 tests

- Exact row counts, column counts, row slot arrays, None positions, row bboxes and compact Table.cells sequence round-trip independently.
- Optional attributes distinguish available/not populated/unavailable/failed.
- Baseline/refined/union topologies remain separate and diffs are traceable.
- None, empty cell, missing geometry, unavailable content and failed extraction remain distinct.
- No invented cells or copied neighboring values.
- Merged-cell spans require source support; covered slots do not get duplicated content.
- Unequal dimensions, ragged rows, nested candidates and rotated local axes are preserved.
- External header and native header annotations are preserved without semantic promotion.

### SD-12 tests

- Assignment requires supported region and topology.
- Candidate relations record containment/intersection/touch/cross/outside and coordinate frame.
- Ambiguous overlaps remain unresolved; no centroid/nearest/overlap-only owner.
- Character fragments retain original span and exact source atom references.
- Structural rules/backgrounds are not duplicated as cell content.
- Image resource and placement identity/transform remain distinct.
- Mixed cell content retains ordered groups and separate source/native/derived order.
- Merged cell content is owned once; shared references do not duplicate content.
- Native extraction is preserved exactly; all discrepancy classes are reported.
- Empty observed requires supported geometry and adequate modality coverage.
- Every region observation receives an explicit disposition.

### Metrics and acceptance gates

Report separately:
- source table inventory coverage and candidate precision/recall;
- component boundary agreement and edge support completeness;
- topology boundary agreement, row/column assignment, span accuracy and false-cell creation;
- source-element-to-cell assignment precision and unresolved rate;
- source observations accounted for, lost observations and duplicate ownership;
- cell completeness by modality;
- cell-local ordering/grouping fidelity;
- native/source discrepancy categories;
- false content assignment to negative/non-table regions.

Acceptance requires zero silent source-observation loss, zero silent duplication, zero invented cell geometry, deterministic retry/serialization, and correct abstention on unresolved cases. Numerical precision/recall thresholds must be set from the qualification corpus and reviewed before cutover; do not invent a universal threshold in this design.

## 13. Difficult cases and expected behavior

| Case | Required Phase 2 behavior |
|---|---|
| Fully ruled table | Preserve native line candidate, drawing edges, topology and cell assignments with lineage. |
| Borderless table | Use source-motivated text strategy; preserve false-positive risk and edge evidence. |
| Framed panel / aligned prose | Candidate may be false positive; no semantic table/cell content is emitted without source inventory support. |
| Partially ruled / missing outer edge | Support edges independently; unresolved edge remains unresolved. |
| Adjacent or multiple tables | Keep candidate/component matching explicit; do not merge based on detector envelope. |
| Discontiguous chart/table | Logical entity references multiple components; no gap-spanning geometry. |
| Rotated periodic-style chart | Keep page-space geometry and native indices; local frame/axis mapping is derived separately. |
| Merged cell | Preserve baseline and refined span hypotheses; accept only with source support; own content once. |
| None slot | Preserve positional slot and unresolved meaning; never fill by neighboring values. |
| Empty native string with symbol/image | Not empty; preserve and adjudicate image/drawing observations. |
| Formula cell | Use structured math specialist and source glyph evidence; native flattened text is comparison only. |
| Cross-cell source span | Split only at supported source-atom boundaries; otherwise preserve competing ownership. |
| Content inside region outside cells | Retain as unassigned region content, not dropped or forced into nearest cell. |
| External header/title/caption | Preserve native header state; title/caption/axis-label relationship remains separate. |
| Rasterized table | Preserve image region and capability limitation; no unsupported OCR table claim. |
| Table across pages | Keep page-local tables; cross-page continuity is deferred to PD-19. |

## 14. Risks, alternatives and open decisions

### Risks

1. **V1 table model cannot yet express required content:** current CanTableCell is text-only. If not resolved first, the new pipeline will flatten content or create opaque metadata.
2. **False confidence from native candidates:** default, union, refine and alternate outputs may be mistaken for independent corroboration.
3. **Topology regularization:** consumers may expect rectangular arrays and force missing slots/spans into a convenient grid.
4. **Incomplete modality capture:** text-only extraction may mark a symbol/image cell complete incorrectly.
5. **Unbounded attempts:** running every strategy/parameter combination creates cost and false-positive pressure.
6. **Coordinate confusion:** page rotation, component-local orientation and display/render frames can be conflated.
7. **Visual qualification gap:** unresolved edges, graphical symbols and exact values may require source rendering.
8. **Performance and archive size:** preserving every attempt and source observation increases storage; retention and deduplication must not destroy provenance.
9. **Cross-page ambiguity:** Phase 2 is page-local; downstream users may incorrectly assume full logical table continuity.

### Alternatives

| Alternative | Decision | Rationale |
|---|---|---|
| Use Table.extract or Markdown as canonical cells | Reject | Loses glyph fidelity, non-text content, uncertainty and topology distinctions. |
| Run every strategy and choose the largest/most regular result | Reject | Attempts are correlated; regularity is not source truth. |
| Use refined topology as authoritative | Reject | Refinement can damage grouping and is a derived hypothesis. |
| Assign by centroid/nearest cell/largest overlap | Reject | Fails boundary-crossing/shared/structural content and hides ambiguity. |
| Flatten each cell to text runs | Reject | Cannot represent mixed content, modality, source lineage or cell-local groups. |
| Build a separate table canonical model | Reject | Creates a competing source of truth. |
| Extend V1 evidence and content contracts, preserving alternatives | Adopt | Maintains one canonical authority and traceable evidence. |

### Decisions to close before implementation

- Exact V1 row/cell identity strategy (first-class graph nodes vs typed table-local structural records with explicit references).
- Typed enum/state names and schema evolution/version policy.
- Which source observations are retained inline versus in the immutable source archive.
- Visual review record format and who/what can adjudicate it.
- Storage/retention policy for native attempts and rendered evidence.
- Qualification corpus, independent visual oracle and numeric acceptance thresholds.
- Whether Phase 2 first vertical slice includes only text cells or also a representative mixed-content cell. Recommendation: begin with text-only for the first ownership slice, but capture and disposition all other modalities from the outset.

## 15. Dependencies and phase boundary

**Required dependencies:** Phase 1 source session/profile/mapper/mould/index; V1 canonical model/builder/reconciliation/certification; SD-10/11/12; PD-00 through PD-04; PD-05 through PD-09 for mathematical content; PD-13 through PD-18 for image/vector/figure/appearance and layout relationships; PD-20 through PD-22 for ambiguity, provenance and completeness.

**Deferred dependency:** PD-19 for cross-page continuity.

This is a Phase 2 design, not implementation authorization. Phase 2 must not begin until Phase 1 model and mapper contracts are approved and the required typed table contracts are agreed. Production changes, tests, migrations and runtime configuration remain untouched by this deliverable.

## 16. Source files and designs reviewed

**Solution designs**
- docs/chatgpt/ideas/solutions/sd-10-table-detection-and-boundary-reconstruction.md
- docs/chatgpt/ideas/solutions/sd-11-table-topology-reconstruction.md
- docs/chatgpt/ideas/solutions/sd-12-table-cell-content-reconstruction.md

**Pipeline V1 architecture**
- docs/chatgpt/designs/canonical-document-assessment/09-pipeline-v1-independent-architecture.md

**Repository model baseline**
- src/learning_platform/models/v1/document.py
- src/learning_platform/models/document.py

**Related source designs**
- docs/chatgpt/ideas/solutions/pd-00-page-level-source-information-and-observation-context.md
- docs/chatgpt/ideas/solutions/sd-01-character-extraction-and-identity.md
- docs/chatgpt/ideas/solutions/sd-02-text-ordering-and-reading-sequence.md
- docs/chatgpt/ideas/solutions/sd-03-text-grouping-and-continuity.md
- docs/chatgpt/ideas/solutions/sd-04-text-geometry-and-baseline-reconstruction.md

**Status note:** This deliverable changes design documentation only. It does not create Pipeline V1 modules, table model code, mapper code, tests, migrations, or runtime configuration.
