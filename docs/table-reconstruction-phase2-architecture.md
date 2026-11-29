# Phase 2 Table Reconstruction Architecture

## Status and scope

This document defines the target architecture for Phase 2 architecture and design. It is a design artifact, not an implementation report and not a readiness claim. No source, test, fixture, dependency, or render pin changes are authorized by this document.

The design is grounded in the existing document pipeline and the Phase 1 inventory. The central architectural gap is shared source-linked logical reconstruction and reconciliation across existing specialized table paths, not the absence of table detectors.

## Architectural constraints

1. No new independent table detector is introduced.
2. `TableTopology` remains the single physical/logical topology foundation.
3. `Block`, `MatrixedGroup`, existing lattice fields, and canonical table nodes remain compatibility contracts.
4. Existing detector acceptance criteria remain authoritative for their respective paths.
5. Evidence production, logical reconstruction, reconciliation, validation, and canonical projection are separate responsibilities.
6. Conservation is an acceptance invariant, not merely a report or confidence dimension.
7. Ambiguity is preserved explicitly; equal or conflicting evidence is never silently selected.
8. The separate Docling borderless path is integrated by evidence exchange or intentionally remains ingestion-specific; it is not duplicated without a demonstrated need.

## Target data flow

```mermaid
flowchart TD
    PDF[PDF page] --> CAP[Immutable extraction capture]
    CAP --> TXT[Text span word character evidence]
    CAP --> DRW[Drawing and ruling evidence]
    CAP --> NAT[Native table observations]
    CAP --> IMG[Image and OCR evidence]
    TXT --> LAT[Lattice adapter]
    DRW --> LAT
    TXT --> MAT[Matrixed adapter]
    DRW --> MAT
    TXT --> IG[Inferred-grid adapter]
    DRW --> IG
    TXT --> ROW[Row-only adapter]
    TXT --> ALN[Alignment proposal adapter]
    NAT --> EVID[Common table evidence]
    LAT --> EVID
    MAT --> EVID
    IG --> EVID
    ROW --> EVID
    ALN --> EVID
    EVID --> PHYS[Physical observation reconciliation]
    PHYS --> LOG[Detector-independent logical reconstruction]
    LOG --> TOPO[Validated TableTopology]
    TOPO --> CONS[Conservation and disposition enforcement]
    CONS --> PROJ[Source-to-canonical projection]
    PROJ --> EMIT[Existing canonical emission]
    CONS --> COMP[Completeness and verification]
```

## Stage A — Evidence normalization

Stage A is complete at the design level when every existing specialized path can describe its observations through one additive, source-linked envelope without becoming an accepted canonical table. Stage A does not reconstruct logical cells, reconcile competing candidates, move lines, or change detector acceptance.

The normalized envelope contains:

- Page number, table-region bbox, coordinate system, and original coordinates.
- Candidate identity, detector identity, strategy, status, and rejection/degradation reason.
- Explicit x/y boundary observations with evidence kind, source references, and detector provenance.
- Physical cell observations, when a detector or provider supplies them.
- Claimed source line/span IDs and an explicit record of unclaimed or unavailable source evidence.
- Provisional and final source-ownership assignments, including competing claims, transformation lineage, and final disposition.
- Native drawing/ruling references, frame identity, rule continuity, and geometry status.
- Detector-local confidence dimensions without collapsing them into one acceptance score.
- Competing candidate IDs and missing/conflicting evidence.

Stage A adapters preserve each path’s local contract:

| Existing path | Stage A normalized output | Stage A must not do |
| --- | --- | --- |
| Lattice | Region, rows/columns, cell boxes, horizontal/vertical rules, frame and drawing references, assigned source lines | Invent merges or replace strict-line acceptance. |
| Matrixed/open | Frame-scoped candidate lines, rule intersections, full-span row evidence, x-bands, ownership audit | Accept alignment-only grids or claim lattice-owned lines. |
| Inferred/hybrid | Existing row levels, tile edges, gutter signals, slot assignments, colspan/rowspan proposals, audit references | Run a second slot-inference algorithm or promote unsupported spans. |
| Row-only | Qualified row bands, one-column evidence, line ownership, veto reasons | Manufacture additional columns or absorb prose/art/bullets. |
| Text/alignment | Repeated row/column alignment proposal and contributing text evidence | Become an accepted table solely from recurring left edges. |
| Native capture | Provider cells, statuses, bboxes, source references, native merge facts if present | Assert inferred compatibility merges as native. |
| Docling | Ingestion-specific grid, source node references, normalized geometry, fallback diagnostics | Masquerade as PyMuPDF lattice evidence. |

### Stage A exit contract

Stage A is ready for Stage B only when these design and implementation checks are satisfied:

1. Every candidate has a stable ID and detector identity.
2. Every boundary used by a candidate is represented explicitly or marked unavailable.
3. Every claimed source line/span has a stable reference or an explicit unresolved disposition.
4. Every candidate records accepted, rejected, proposed, degraded, unresolved, or error status without conflating those states.
5. Existing detector outputs and acceptance decisions remain unchanged on the current fixture corpus.
6. Rejected and proposal-only observations remain available for reconciliation diagnostics.
7. Normalization is deterministic and does not transfer ownership.

Stage A does not require that all candidates agree. Disagreement is an expected input to Stage C reconciliation.

## Stage B — Detector-independent logical reconstruction

Stage B consumes normalized observations and produces a provisional logical grid. It does not accept a candidate merely because a detector supplied it, and it does not mutate layout ownership.

### Stage B input and output contracts

Input is a page-local evidence set containing candidate regions, explicit and inferred boundary observations, physical cells, source line/span boxes, frame identity, coordinate-system identity, and detector-local statuses. Rejected candidates may contribute diagnostic evidence but cannot contribute accepted ownership.

Output is a provisional `TableTopology` with rows, columns, logical cells, physical references, occupancy, boundary evidence IDs, source line/span IDs, confidence dimensions, and unresolved findings. The output is not canonical until Stage C reconciliation and Stage D validation succeed.

### Row reconstruction algorithm

For each candidate, row reconstruction follows this deterministic procedure:

1. Select horizontal boundary evidence whose candidate region, frame, and coordinate system match. Verified horizontal rules are retained as observed boundaries; fragmented rules are joined only by the existing rule-stitching semantics in `segment._stitch_h()`/`table_builder._stitch_h()`.
2. Sort source text boxes by vertical center, baseline, and stable source ID. Use the existing row bands supplied by lattice or inferred-grid paths without recomputing them.
3. If explicit horizontal boundaries exist, create intervals between ordered boundaries and retain ruled empty intervals. If boundaries are incomplete, mark the missing intervals and use text bands only for provisional grouping.
4. Cluster text boxes into visual bands using vertical overlap and the existing baseline/line-height tolerances. A continuation line joins the preceding logical row when it remains in the same column envelope, has compatible vertical progression, and the existing wrap/carry rules classify it as continuation; otherwise it starts a provisional row.
5. A provisional text row is promoted to a logical row only when it has row evidence independent of a single text box. A wrapped line remains content in the prior row and does not create a new logical row.
6. Explicit ruling wins over text clustering. A ruled empty interval is `EMPTY`; an interval with missing boundary evidence is `UNRESOLVED` when no safe row assignment exists.
7. Record every source line/span either in one row candidate, as unassigned flow, or as unresolved evidence. No line is discarded during this procedure.

### Column reconstruction algorithm

Column reconstruction applies this precedence within the candidate scope:

1. Verified interior vertical rules.
2. Existing recurring horizontal-rule tile edges from `inferred_grid.infer_slots()`.
3. Existing strict-majority text-gutter consensus from `inferred_grid.gap_mids_filtered()` and `consensus_boundaries()`.
4. Recurring left/right alignment anchors.
5. Right- and decimal-aligned numeric anchors only when they recur across qualified rows.

The engine consumes boundaries already produced by the existing helpers; it does not copy their heuristics. For a path that already has slots, Stage B imports those slots and records their evidence. For a candidate with multiple independent boundary observations, it clusters observations by axis and coordinate using the existing path tolerance, stable sorting, and source evidence. It does not introduce a new arbitrary percentage or tolerance.

Each cluster receives a stable boundary identity. A cluster is `observed` when supported by a rule/drawing; `inferred` when supported by qualified tile/gutter/alignment evidence; `fragmented` when observations do not form a continuous boundary; and `unresolved` when competing clusters cannot be selected. A boundary cluster with insufficient quorum is retained as diagnostic evidence but does not split the grid.

### Occupancy and spans

The row/column intervals form an `R × C` coordinate matrix. Source lines/spans are assigned by the existing geometry ownership idiom: center-in-cell first, bounded overlap fallback only where the existing path permits it, and unassigned flow otherwise.

- `POPULATED` requires source content assigned to the cell.
- `EMPTY` requires an observed physical empty cell or explicit ruled logical absence.
- `SPANNED` is a covered coordinate with no independent content.
- `UNRESOLVED` covers missing geometry, conflicting boundaries, or content that cannot be assigned safely.

Colspan is proposed only when a source line/box crosses adjacent boundaries and the existing lattice/matrixed boundary-crosser rule supports that interpretation. Rowspan is proposed only when the existing `tall_cell_spans()` or inferred-grid scoped-cut logic shows a source cell continuing across otherwise empty coordinates and no full-width divider contradicts it. A missing boundary alone never proves a merge.

### Insufficient or incompatible evidence

Reconstruction terminates when all candidate boundaries have been consumed, no new existing helper output is available, or a bounded reconstruction iteration limit is reached. It returns the best explicit provisional topology plus findings; it never invents a boundary to force completion. Incompatible row/column dimensions create an unresolved conflict record and preserve both candidate observations. Physical content that cannot be mapped remains document flow or unresolved; it is not folded into the nearest logical cell merely to fill the matrix.

### Stage B geometry edge cases

The following cases have defined non-inventive behavior:

| Case | Required behavior | Termination/outcome implication |
| --- | --- | --- |
| No explicit outer boundaries | Use only existing qualified text bands/slots; retain the region as provisional evidence. | `evidence_exhausted` if no safe grid exists; never accepted from bbox alone. |
| Only one horizontal or vertical boundary | Treat it as partial structural evidence; do not manufacture the missing axis or outer edge. | `no_safe_boundary` or `unresolved` unless existing path evidence completes the axis. |
| Coincident boundary observations | Preserve all source identities, cluster deterministically under the existing coordinate serialization policy, and record support relationships. | `completed` only if interpretations agree; otherwise `conflict`. |
| Fragmented rules with different endpoints | Reuse existing stitching semantics; otherwise preserve fragments and mark the boundary fragmented. | `no_safe_boundary`/`degraded`, never silent stitching. |
| Text crossing multiple columns | Apply the existing boundary-crosser rule only when its evidence contract passes; otherwise keep the source atom unresolved or flow. | `completed` may yield `accepted_unresolved` only if the canonical outcome gates pass; no arbitrary split. |
| Span partially intersecting the candidate region | Keep the atom outside the candidate unless the existing ownership idiom proves a permitted whole-word/span assignment. | Explicit unassigned flow or unresolved ownership. |
| Rotated/transformed coordinates | Use the capture-declared normalized coordinate system and preserve original coordinates; do not re-rotate heuristically. | `completed` only when normalized evidence is coherent; otherwise `unsupported`/`degraded`. |
| Degenerate/zero-area geometry | Preserve the observation as invalid geometry evidence. | `no_safe_boundary` or `rejected`; never allocate a zero-area table as success. |
| Text-free row with explicit physical structure | Retain a physical empty row/cell when the structure establishes it. | `EMPTY` and potentially accepted if all other conservation checks pass. |
| Drawing-only candidate | Keep drawing evidence and missing-content obligations separate. | Rejected/degraded unless an existing path supplies qualified content ownership. |

Termination is not acceptance: `completed` means the bounded algorithm consumed available evidence, while canonical outcome still requires reconciliation, ownership, mapping, and conservation validation.

### Reconstruction pseudocode

The following is an algorithm contract, not implementation code:

```text
reconstruct(evidence_set):
    region = normalize_region(evidence_set.coordinate_system, evidence_set.bbox)
    row_boundaries = import_existing_rows(evidence_set)
    if no explicit row boundaries:
        row_boundaries = cluster_text_bands(evidence_set.text_boxes)
    row_boundaries = classify_continuations_and_missing_edges(row_boundaries)

    column_boundaries = import_verified_vertical_rules(evidence_set)
    if no verified column boundaries:
        column_boundaries = import_existing_tile_edges(evidence_set)
    if no sufficient tile boundaries:
        column_boundaries = import_existing_gutter_consensus(evidence_set)
    if still insufficient:
        column_boundaries = import_qualified_alignment_anchors(evidence_set)
    column_boundaries = cluster_and_classify_boundaries(column_boundaries)

    grid = make_coordinate_matrix(row_boundaries, column_boundaries)
    for source_atom in ordered_source_atoms(evidence_set):
        owner = existing_geometry_owner(source_atom, grid)
        if owner is unique:
            assign_content_atom(owner, source_atom)
        elif owner is an exact supported boundary-crossing span:
            mark_colspan_proposal(owner, source_atom)
        else:
            record_unassigned_or_unresolved(source_atom)

    classify_occupancy(grid, physical_observations, source_assignments)
    propose_existing_supported_rowspans_and_colspans(grid, evidence_set)
    validate_bounds_overlap_and_source_mapping(grid)
    return provisional_topology_and_findings(grid)
```

The function calls named `import_existing_*` are adapters to established outputs, not new copies of their algorithms. `cluster_and_classify_boundaries()` only reconciles already-produced observations; it must not replace `inferred_grid.consensus_boundaries()` or lattice rule stitching.

Representative outcomes:

| Evidence | Reconstruction result |
| --- | --- |
| Full horizontal and vertical lattice rules with four populated cells | Four `POPULATED` coordinates, observed boundaries, direct source mappings. |
| Horizontal rules with no interior vertical rules and existing inferred-grid slots | Rows from rules, columns from inferred slots, hybrid provenance, no new slot heuristic. |
| One long description line plus two continuation lines within the same column envelope | One logical row/cell with three source lines; no phantom rows. |
| Ruled empty interval with no text | `EMPTY` only when the physical/rule evidence establishes the interval. |
| Alignment proposal with recurring left edges but no independent row structure | Proposal retained; no accepted logical table. |
| Two candidates with equal dimensions and equal source overlap but different boundary clusters | `UNRESOLVED` reconciliation with both candidate IDs; content remains unclaimed flow until a later decision. |

## Stage C — Cross-path reconciliation

Stage C compares provisional structures and candidate observations. The executable precedence matrix is:

| Competing evidence | Decision |
| --- | --- |
| Native cells vs lattice cells | Preserve native cells as physical observations; reconcile geometry and source references explicitly. Native cells do not automatically win inferred merges. |
| Lattice rules vs text alignment | Verified lattice boundaries control the same axis; alignment remains supporting or conflicting evidence. |
| Matrixed group vs lattice region | Lattice-owned lines and rules are protected; matrixed candidates overlapping them are rejected or marked conflict according to existing ownership vetoes. |
| Inferred-grid vs alignment proposal | Existing inferred-grid quorum and rule-tile evidence control; alignment proposal remains diagnostic unless independently qualified. |
| Row-only vs multi-column candidate | Row-only can establish one column only when its existing qualification passes; it cannot manufacture or defeat verified multi-column structure. |
| Equal-confidence candidates | No selection; emit an unresolved reconciliation with both candidate IDs. |
| Different dimensions | Record a deterministic dimension conflict; select only when source references and precedence establish a strict winner. |
| Missing source references | No silent promotion; candidate is degraded or unresolved. |
| Rejected/proposal-only vs accepted candidate | Rejected/proposal-only evidence remains diagnostic and cannot override accepted ownership. |

The executable comparison contract first forms candidate groups: candidates match when their page identity and source-region overlap meet the existing geometry ownership semantics, or when they share a source-reference identity; bbox overlap alone is weaker and cannot merge unrelated regions. Within a group, compare in this order:

1. Reject candidates with invalid identity, missing required source references, or detector `rejected`/proposal-only status for final ownership; preserve them diagnostically.
2. Compare exact source-reference agreement, then region agreement, then detector precedence (`native physical` > `lattice` > `matrixed` > `inferred-grid` > `row-only` > `alignment proposal`) only for the same structural claim.
3. Compare evidence dimensions independently: observed boundary continuity, physical-cell coverage, source ownership completeness, dimension agreement, and mapping completeness. Missing evidence is a penalty and never ties with observed evidence.
4. Apply dimension disagreement as a conflict. Identical source references do not erase a dimension conflict; a strict winner requires stronger structural evidence and clean conservation, not identity alone.
5. Confidence is diagnostic and may break no structural tie. It cannot override stronger structural evidence, a conservation failure, or a missing required reference.
6. A strict winner exists only when one candidate is strictly better on at least one precedence/evidence dimension and no dimension is worse in a way that changes the claimed structure. Otherwise preserve both and return unresolved. Stable candidate ID orders records and findings only; it never selects an otherwise equal candidate.

Pairwise consequences: native cells remain physical observations against lattice geometry; lattice outranks alignment on a shared ruled axis; matrixed cannot claim lattice-owned lines; inferred-grid outranks alignment only when its existing quorum passes; qualified row-only cannot defeat verified multi-column structure; equal dimensions with different boundaries remain unresolved; different dimensions with identical source references remain unresolved unless strict structural evidence resolves them; missing references prevent promotion; and two accepted candidates claiming one source atom produce a conflict until one claim is rejected by this contract. Reconciliation never changes a detector’s original status.

Concrete pairwise examples:

| Case | Candidate records | Expected reconciliation record |
| --- | --- | --- |
| Native physical observations versus lattice | `N`: native 2×2 physical cells, explicit source refs, no merge fact; `L`: lattice 1×2 inferred colspan | Preserve both observations; native physical cells remain authoritative for physical disposition; inferred span is diagnostic/conflicting, not native. |
| Lattice versus alignment | `L`: continuous verified vertical rules; `A`: same region, recurring text gutters only | Lattice controls the shared axis; alignment support is retained and cannot replace rules. |
| Matrixed versus lattice | `M`: matrixed lines overlap a lattice-owned frame; `L`: accepted strict frame | Protect lattice-owned lines; mark `M` rejected/conflict per existing veto; never duplicate ownership. |
| Inferred-grid versus alignment | `I`: existing slot quorum and tile edges; `A`: alignment proposal with no independent row evidence | `I` controls; `A` remains proposal/diagnostic. |
| Row-only versus multi-column | `R`: qualified one-column row stack; `M`: verified multi-column candidate sharing some lines | Preserve the verified multi-column structure; `R` cannot collapse it, and unshared rows remain subject to existing row-only rules. |
| Equal dimensions, different boundaries | `X` and `Y`: both 3×3, same region/source overlap, different boundary clusters and equal evidence | Preserve both with `ambiguous_boundary_match`; unresolved, never candidate-ID winner. |
| Different dimensions, identical source refs | `X`: 2×3 and `Y`: 3×2 claim identical atoms | Record `dimension_conflict`; identity agreement alone is insufficient, so unresolved unless one has strictly stronger structural evidence and clean conservation. |
| Equal evidence, different detector identities | `X`: accepted lattice; `Y`: accepted native with equal physical/boundary evidence | Preserve both if no structural precedence applies to the same claim; detector label and candidate ID only order records. |
| Missing source references | `X`: complete geometry but one claimed atom has no stable source reference; `Y`: complete source-backed candidate | `X` cannot be promoted; preserve it as degraded/unresolved and reconcile `Y` only if its ownership is independently clean. |
| Two accepted candidates claim one atom | `X` and `Y`: accepted observations both claim `span:S` for different cells | Create a stable ownership conflict; no final owner until one claim is rejected by reconciliation. |

## Stage D — Conservation and topology validation

Stage D validates the provisional/reconciled topology and produces a disposition partition before canonical projection. It combines `snapshot_ink()`/`audit_ink()` with topology-level content and structural accounting described in the data-model document. A dirty partition, invalid span, unknown physical reference, missing disposition, compatibility disagreement, or unresolved source required for an accepted cell prevents `status="accepted"`.

## Stage E — Canonical projection and verification

Stage E projects only the validated topology through existing `emit.py` functions. Legacy `table_cells`, `table_cell_lines`, and span fields remain compatibility views during migration. The emitter cannot fall back to them as a successful alternate when topology validation fails.

## Separation of shared responsibilities

`table_topology.py` remains the topology model and validator, but it must not become the owner of every table concern. The shared design separates four independently testable contracts:

| Responsibility | Contract owner | Must not own |
| --- | --- | --- |
| Evidence normalization | Existing detector/capture adapters plus the normalized evidence contract | Logical spans, reconciliation precedence, or canonical emission. |
| Logical reconstruction | A reconstruction boundary consuming normalized evidence and existing geometry helpers | Detector-specific acceptance, source ownership transfer, or candidate precedence. |
| Reconciliation policy | A reconciliation boundary producing deterministic candidate conflicts and accepted evidence sets | Low-level cell geometry heuristics or canonical serialization. |
| Topology model/validation | `table_topology.py` and its validator | Detector discovery, slot inference, candidate scoring, or pipeline orchestration. |

These responsibilities may remain in a small number of existing modules, but their APIs and tests must remain separable. The implementation must not move all normalization, reconstruction, reconciliation, and validation into `table_topology.py` merely because it is the existing foundation.

## Component responsibilities

### Immutable extraction capture

`document/extraction/capture.py` and `document/extraction/models.py` remain the source-evidence boundary. They own page geometry, text, words, characters, drawings, images, native table observations, stable source references, coverage, and capture failures. Capture must not assert inferred logical merges that the provider did not supply.

### Existing evidence producers

| Producer | Existing source | Evidence it contributes | Acceptance rule that remains local |
| --- | --- | --- | --- |
| Lattice | `tables.find_table_regions()` and `assign_cells()` | Region, native row/column dimensions, cell boxes, rule geometry, assigned lines | Strict line geometry and frame classification remain authoritative for accepted lattice regions. |
| Matrixed/open | `table_builder._matrixed_groups()` | Stub rows, frame ownership, rule intersections, compartments, line ownership | Rule intersection or qualifying full-span horizontal evidence remains required. Alignment alone cannot accept this path. |
| Inferred/hybrid | `table_builder._rebuild_inferred_grid()` and `inferred_grid.infer_slots()` | Ruled row bands, tile edges, recurring gutters, slots, colspans, scoped subrows and rowspans | Only invoked for the existing verified rows-only case; unsupported evidence remains pooled or unresolved. |
| Row-only | `segment._rowonly_groups()` | Contiguous row stack, row bands, single-column ownership, rhythm and lane evidence | Stub, lane, rhythm, prose, bullet, table-region, and art vetoes remain unchanged. |
| Text/alignment proposal | `tables._alignment_proposal()` and PyMuPDF text strategy | Candidate rows, columns, text boxes, repeated alignment evidence | Proposal-only until common reconstruction independently qualifies both dimensions and conservation. |
| Native capture | `capture._table_records()` | Provider cell observations, status, bbox, source span references, native dimensions | Native merge authority is accepted only when explicitly supplied; compatibility span proposals remain separate. |
| Docling borderless | `DoclingPyMuPDFMerger._recover_borderless_tables()` | Ingestion-specific text grid and fallback table structure | Existing Docling thresholds and page-with-existing-table guard remain until a shared evidence adapter is approved. |

### Common table evidence

The proposed common evidence layer is an additive normalization boundary, not a detector. It converts producer-specific observations into source-linked evidence records while retaining the original observation and detector identity. Proposed types and fields are specified in `table-reconstruction-phase2-data-model.md`.

### Physical reconciliation

Physical reconciliation groups observations that refer to the same page region and source elements. It does not choose logical spans. It records agreements, conflicts, missing evidence, and candidate relationships. A native table, lattice region, matrixed group, and alignment proposal may all remain attached to one reconciliation set.

### Logical reconstruction

Logical reconstruction operates on reconciled physical observations plus text and rule evidence. It derives row bands, column boundaries, cell ownership, occupancy, and spans independently of the producer that supplied the evidence. It may accept a hybrid structure only when the contributing evidence is independently recorded and conservation passes.

The reconstruction boundary reuses existing lattice and inferred-grid behavior by consuming their normalized outputs and calling their established helpers where appropriate. It does not duplicate `_rect_row_levels()`, `assign_cells()`, `infer_slots()`, `_rebuild_inferred_grid()`, or `_rowonly_groups()` in a new all-purpose implementation. New logic is limited to combining normalized evidence, creating explicit unresolved states, and producing topology inputs.

### Validation and projection

`TableTopology` becomes the validated handoff. Canonical emission consumes a validated topology projection rather than treating legacy `table_cells`, `table_cell_spans`, or `MatrixedGroup.cells` as an independent authority. Compatibility fields remain populated during migration and are checked against the topology projection.

## Pipeline integration

The existing public chain remains:

```text
segment_page() → detect_page() → resolve_page() → emit_nodes()
```

Phase 2 does not refactor stages for symmetry alone. The current inventory shows table inspection and grouping occur during `segment_page()`, `detect_page()` mainly confirms existing blocks, and `resolve_page()` folds lattice text and attaches topology. The first implementation slice should therefore add explicit evidence and reconstruction calls at existing boundaries, then measure whether moving grouping decisions is necessary.

The preferred migration is:

1. Preserve current segmentation outputs and detector behavior.
2. Add producer evidence capture alongside current compatibility objects.
3. Reconcile and reconstruct in `resolve_page()` where ownership already becomes authoritative.
4. Validate topology before emission.
5. Keep `emit.py` compatibility projections until topology and legacy projections agree under tests.
6. Remove or disable legacy authority only after migration gates pass.

Detection must not move or delete lines. Ownership transfer remains a resolve/reconstruction responsibility, preserving the existing matrixed-first, lattice-protected, row-only-last behavior.

### Actual lifecycle mapping

```mermaid
flowchart LR
    S[segment_page]
    D[detect_page]
    R[resolve_page]
    E[emit_nodes]
    S --> A[Stage A evidence discovery and normalization]
    A --> D
    D --> B[Stage B provisional logical reconstruction]
    B --> C[Stage C reconciliation]
    C --> O[Ownership transfer at existing resolve boundary]
    O --> V[Stage D topology and conservation validation]
    V --> E
    E --> F[Stage E canonical verification and completeness]
```

This is a conceptual responsibility map, not a request for five new pipeline functions. Existing participation is: `segment_page()` discovers and currently forms path-specific candidates; `detect_page()` annotates and confirms existing blocks; `resolve_page()` performs ownership-sensitive folding, inferred-grid processing, topology attachment, and the future Stage B–D handoff; `emit_nodes()` performs Stage E projection. The single-page repair path is `runner.extract_page_layout()`, while the unit/page orchestration path is `runner.run_pipeline()` through `_process_unit_pages()`; both must use the same normalized evidence and validation contract before any stage-boundary migration is considered.

## Ownership and conservation contract

The contract applies to every source line, span, physical table cell, drawing boundary, and image observation that is claimed by a table candidate.

```text
Each source element has exactly one final disposition; provisional claims may be multiple until reconciliation.
Each emitted logical cell has one or more traceable source references, or an explicit unresolved status.
No source element is silently duplicated, dropped, or moved outside its evidence envelope.
Every physical observation is represented, transformed, explicitly empty, unsupported, failed, or unresolved.
Every logical coordinate is a logical cell, merged continuation, explicit logical absence, or unresolved.
```

Provisional claims are candidate-specific and may be multiple. Final ownership is reconciliation-wide: the validator uses the complete source-atom universe of the matched candidate group/table, not each candidate independently. A source atom claimed by two otherwise valid candidates cannot receive two final cell owners; reconciliation must reject one claim or produce an unresolved/non-success result.

For merged cells, physical ownership and logical coverage are separate relations. One physical observation maps to at most one logical origin owner. The origin cell then covers additional coordinates through logical-coordinate coverage records marked `continuation`; those records do not create additional physical-observation mappings or duplicate canonical cells.

The existing `snapshot_ink()` and `audit_ink()` reports are reusable accounting primitives. They must be supplemented by a topology-level disposition validator and an emission gate:

- Clean conservation plus valid structure permits normal successful emission.
- Clean conservation with unresolved geometry or cells permits degraded/unresolved emission only when the unresolved records are serialized.
- Dirty conservation, duplicate ownership, missing source evidence for claimed content, or invalid physical/logical mapping prevents successful table emission.
- Rejected candidates leave their unclaimed content in normal document flow and preserve the rejected observation.

Document-wide representation is a separate final ledger: exactly one `FlowAssignment` exists for each `(document_id, source_atom_id)`. A final table owner uses `canonical_table` with exactly-once canonical emission and cannot also receive ordinary flow; an unclaimed or rejected atom uses exactly-once `ordinary_flow`; unresolved and extraction-failed atoms receive one non-emitted ledger record with explicit findings. The ledger links to the final ownership assignment and preserved candidate claims, validates scope/source equality, and is required before completeness can report no content loss or duplication.

### Canonical outcome state machine

The emission boundary consumes a validated topology result with one of four outcomes:

Outcome selection is ordered and mutually exclusive:

1. Contradictory result flags or invalid identity/referential state select `rejected`.
2. Ownership, topology, mapping, projection safety, or conservation failure selects `rejected`.
3. If conservation validation or any required validation/qualification is incomplete, select `degraded`; incomplete validation never proves clean conservation. `required_evidence_complete` is an explicit predicate: it is true only when every required evidence obligation for the candidate/scope is present, validated, and not missing; it is not inferred from retained-record cleanliness. `qualification_incomplete` may carry additional qualification gaps but cannot contradict `required_evidence_complete`.
4. Otherwise, required unresolved evidence or non-serializable unresolved evidence selects `rejected`.
5. Otherwise, non-required unresolved positions select `accepted_unresolved` only when `required_evidence_complete=True`, source verification is explicit, conservation is clean, all available validation completed, and shadow comparison completed and agrees.
6. Otherwise, select `accepted` only when source verification is explicit, `required_evidence_complete` is true, conservation is clean, and shadow comparison completed and agrees.

The order is normative. A resource or provider limitation cannot be `accepted_unresolved` merely because the currently retained records look internally clean; incomplete validation is `degraded`.

The decision function is total over validated result records:

```text
choose_outcome(result):
    if result.invalid_state or result.contradictory_flags or result.required_evidence_inconsistent or result.source_verification_inconsistent:
        return rejected
    if result.projection_unsafe or result.resource_violation_prevents_safe_projection:
        return rejected
    if result.ownership_dirty or result.mapping_invalid:
        return rejected
    if result.conservation_validation_complete and not result.conservation_clean:
        return rejected
    if result.known_unresolved_required:
        return rejected
    if not result.conservation_validation_complete:
        return degraded
    if result.validation_incomplete or result.qualification_incomplete:
        return degraded
    if not result.required_evidence_complete:
        return degraded
    if result.unresolved_not_serializable:
        return rejected
    if not result.shadow_comparison_complete:
        return degraded
    if not result.shadow_comparison_agrees:
        return rejected
    if result.source_verification != verified:
        return degraded
    if result.unresolved_non_required:
        return accepted_unresolved
    if result.source_verification == verified:
        return accepted
    return rejected
```

An otherwise clean but unverified topology is therefore `degraded`, including when it has non-required unresolved positions; `accepted_unresolved` requires verified source identity. A dirty conservation result cannot become `accepted_unresolved`; `conservation_clean=True` is valid only when `conservation_validation_complete=True`. A resource violation that prevents complete validation is `degraded`; a resource violation that makes safe projection impossible is `rejected`. Contradictory inputs such as `source_verification="verified"` with missing source evidence, `conservation_clean=True` with dirty ownership, `unresolved_non_required=True` with required unresolved evidence, `validation_incomplete=True` with an all-evidence-validated claim, `required_evidence_complete=True` with a missing required obligation, `required_evidence_complete=False` with a complete-required-evidence claim, or `projection_unsafe=True` with successful projection status are represented by `required_evidence_inconsistent`, `source_verification_inconsistent`, or `contradictory_flags` and select `rejected` with a finding. Every result record must carry the booleans/findings needed by this function; no caller may infer an outcome from a single status field.

The minimum decision truth table is:

| Validity/validation state | Conservation | Required evidence | Shadow comparison | Unresolved state | Source verification | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| Contradictory flags, invalid identity, unsafe projection, or dirty ownership/mapping | Any | Any | Any | Any | Any | `rejected` |
| Conservation validation incomplete | Not established | Not established | Any | Any | Any | `degraded` |
| Validation incomplete or qualification incomplete | Clean and complete | Incomplete/unknown | Any | Any | Any | `degraded` |
| Required unresolved or unresolved not serializable | Clean and complete | Complete | Complete/agrees | Required/invalid | Any | `rejected` |
| Clean complete validation, shadow incomplete | Clean and complete | Complete | Incomplete | None/non-required | Any | `degraded` |
| Clean complete validation, shadow disagrees | Clean and complete | Complete | Disagrees | None/non-required | Any | `rejected` |
| Clean complete validation, non-required unresolved | Clean and complete | Complete | Complete/agrees | Non-required only | Verified | `accepted_unresolved` |
| Clean complete validation, non-required unresolved | Clean and complete | Complete | Complete/agrees | Non-required only | Not verified | `degraded` |
| Clean complete validation, no unresolved | Clean and complete | Complete | Complete/agrees | None | Not verified | `degraded` |
| Clean complete validation, no unresolved | Clean and complete | Complete | Complete/agrees | None | Verified | `accepted` |

| Outcome | Mutually exclusive predicate | Canonical behavior | Table/page/document/completeness behavior |
| --- | --- | --- | --- |
| `accepted` | Topology valid; `source_verification="verified"`; all ownership-scope content atoms have exactly one final disposition, every represented atom has one final cell owner, and no rejected/unresolved/flow/failed atom is claimed as table content; physical/logical mappings are exhaustive; no unresolved required evidence; compatibility shadow comparison agrees. | Emit normal canonical table only. | Table and page may count as successful; document completion may count it as represented. |
| `accepted_unresolved` | Validation of all available evidence completed; `required_evidence_complete=True`; `source_verification="verified"`; topology and content conservation are clean; shadow comparison completed and agrees; every unresolved position/evidence record is explicit and non-required for safe projection; no atom has duplicate/lost ownership. | Emit a visibly unresolved table with affected-cell metadata; never invent values or emit covered continuations. | Table is emitted but non-success; page/document cannot claim complete table reconstruction; completeness records unresolved positions separately. |
| `degraded` | Content and mappings remain attributable, but geometry/provider/resource limitations prevent complete validation or qualification. | Emit only a marked degraded diagnostic/table projection when it preserves source and uncertainty; otherwise use rejected. | Page/document remain non-success; completeness records unsupported/failed/unresolved dispositions. |
| `rejected` | Any dirty conservation, duplicate/lost content, invalid topology, unresolved required ownership, incompatible mapping, legacy/topology mismatch, or unsafe resource violation. | No successful canonical table; leave source content in flow and preserve a rejected diagnostic. | Page/document remain non-success for this candidate; completeness records rejection and retained source evidence. |

The state machine is `provisional → reconciled → validated → {accepted, accepted_unresolved, degraded, rejected}`. `terminated_by="completed"` is only an algorithmic termination and is not a state transition; any other termination requires `accepted_unresolved`, `degraded`, or `rejected` according to the predicates above, never `accepted`.

`emit.py` must not fall back to legacy grids after a topology failure. Legacy fields may be used for diagnostics, but a compatibility/topology disagreement is itself a failed validation outcome.

## Resource-limit contract

The limits are lexically related and have one precedence rule: the occupancy-cell cap is the hard product cap. The maximum row and column dimensions are independent axis caps; if `rows * columns > max_occupancy_cells`, reconstruction degrades before allocating the full matrix and never truncates it.

Initial design guardrails, subject to WP0 corpus measurement, are:

| Stage/resource | Initial bound | Applies to | Exceeded behavior |
| --- | ---: | --- | --- |
| Candidate collection | 64 candidates/page | Capture, adapters, reconciliation | Retain detailed records only within the cap; represent excess candidates by bounded deterministic samples, count, stable digest, and `resource_limit` findings. Prevent final acceptance; never silently process unbounded candidates. |
| Boundary normalization | 100,000 clusters/candidate | Stage A adapters | Preserve raw observations and missing/limit finding; no normalized candidate may claim complete boundaries. |
| Logical rows | 2,000 | Stage B reconstruction | Preserve source observations without allocating a truncated grid; return degraded/unresolved. |
| Logical columns | 256 | Stage B reconstruction | Preserve source observations without allocating a truncated grid; return degraded/unresolved. |
| Occupancy coordinates | 100,000 | Stage B and topology validation | Hard cap; if `R*C` exceeds it, do not construct the matrix or claim complete validation. |
| Boundary comparisons | 1,000,000/candidate | Stage A/B/C spatial comparison | Stop comparisons deterministically and return degraded/unresolved. |
| Reconstruction iterations | 32/candidate | Stage B | Return bounded provisional structure with `resource_limit`; never continue unbounded. |
| Topology validation records | 100,000 coordinates plus one disposition per physical observation | Stage D | Preserve available records and fail closed if exhaustive validation cannot complete. |
| Serialization/emission payload | Existing page/document output budget plus bounded evidence record count | Stage D/E | Do not truncate evidence; emit degraded/rejected diagnostic and prevent successful projection if serialization cannot preserve it. |
| Subdivision iterations | 32/cell | Existing lattice split path / Stage B | Pool the cell and record the limit finding. |

Spatial comparisons must use a deterministic sweep/index strategy: sort intervals by primary coordinate, compare only active overlapping intervals, and count each comparison. An implementation that cannot provide the active-set bound must use the explicit comparison budget and degrade when it is reached. Evidence retention is bounded separately from processing: retain detailed records within each stage cap, and represent excess input with a bounded deterministic sample, count, stable digest, and source-reference summary. This preserves evidence that excess occurred without loading or retaining an unbounded payload. WP8 defines and tests every guard before WP6 can integrate the path; WP6 cannot bypass a guard by selecting a legacy projection. WP0 must measure these values against the existing corpus before implementation finalizes them.

## Occupancy and outcomes

The logical occupancy vocabulary is additive to the existing `CellState` vocabulary. A compatibility mapping is required rather than replacing existing values:

| Logical occupancy | Existing or mapped state | Meaning |
| --- | --- | --- |
| `POPULATED` | `OBSERVED_CONTENT` | Source content is assigned to the logical cell. |
| `EMPTY` | `PHYSICAL_EMPTY` or `LOGICAL_ABSENCE` | Empty is supported by physical observation or explicit logical structure. |
| `SPANNED` | `MERGED_CONTINUATION` | Coordinate is covered by another logical cell and owns no independent content. |
| `UNRESOLVED` | `UNRESOLVED`, `MISSING_GEOMETRY`, `GEOMETRY_UNCERTAIN`, or relevant failure | Evidence cannot safely distinguish the structure. |

The topology also records confidence dimensions separately: region, rows, columns, occupancy, spans, and reconciliation. Content conservation is never averaged into confidence.

## Reconciliation policy

Reconciliation is deterministic and evidence-preserving:

1. Exact source-region and source-reference agreement is stronger than bbox-only overlap.
2. Native physical observations establish observed cells but do not assert inferred merges.
3. Verified lattice rules outrank text-only boundaries for the same axis.
4. Verified matrixed rules establish compartments only within their frame and ownership scope.
5. Inferred-grid tile edges and recurring gutters may fill missing boundaries only when the path’s existing quorum and conservation rules pass.
6. Row-only evidence may establish a qualified single-column table but cannot manufacture additional columns.
7. A candidate with conflicting dimensions remains unresolved unless one observation is strictly stronger under the documented precedence.
8. Equal evidence remains unresolved and is serialized with candidate references.
9. Unassigned content remains document flow and is recorded as unassigned candidate evidence.

## Docling integration decision

Phase 2 should not duplicate `_recover_borderless_tables()`. The recommended first step is an ingestion-specific adapter that converts its accepted grid into common evidence with `detector="docling-borderless"`, source node references, normalized geometry, and the existing fallback’s rejection reasons. The common logical reconstruction and conservation gate then validate the resulting evidence before canonical projection where that path can provide sufficient source identity.

If Docling cannot provide stable source references or sufficient geometry, it remains an independent compatibility output with an explicit boundary and its own qualification status. Convergence is preferable, but it is not a prerequisite for the main pipeline’s first reconstruction slice.

## Non-goals

- Replacing PyMuPDF lattice detection.
- Weakening matrixed rule requirements to accept borderless prose.
- Creating a second canonical table hierarchy.
- Regenerating render pins without source evidence.
- Treating confidence as a substitute for conservation.
- Claiming borderless, rotated, nested, cross-page, shaded, or scanned-table support before qualification exists.

## Source traceability

The architecture is grounded in `tables.py` (`inspect_table_regions`, `assign_cells`, `find_frame_boxes`), `table_builder.py` (`_matrixed_groups`, `_rebuild_inferred_grid`, `audit_ink`, `subdivide_lattice_cell`), `inferred_grid.py` (`infer_slots`), `segment.py` (`_rowonly_groups`, topology attachment), `resolve.py` (`_fold_table_text` and lifecycle ordering), `models.py`, `table_topology.py`, `emit.py`, `completeness.py`, `verification/table_verify.py`, and the corresponding tests named in the Phase 1 inventory.
