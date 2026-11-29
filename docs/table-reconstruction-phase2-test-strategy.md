# Phase 2 Table Reconstruction Test Strategy

## Status and evidence rule

This document distinguishes existing coverage from new qualification. It does not claim tests were run during Phase 2 design. The historical 56-pass/4-failure/7-warning checkpoint is not the current baseline. The latest recorded qualification record reports 90 passed and 6 warnings for its focused selection, 27 failed and 1,619 passed in the full configured suite, and `NOT READY`; WP0 must record the exact revisions and selections before implementation.

| Record | Revision recorded by source report | Selection identity | Result | Design use |
| --- | --- | --- | --- | --- |
| Historical focused checkpoint | Previous frame-fence remediation line; exact focused command is in the session history | Earlier focused table cluster | 56 passed, 4 failed, 7 warnings | Historical failure context only. |
| Latest qualification record | `5df26e4` in `docs/reviews/table-equation-reconstruction-qualification.md` | Focused topology/completeness/extraction/table/math/verification selection | 90 passed, 6 warnings | Latest focused evidence, not a full-suite result. |
| Latest qualification record | `5df26e4` | Full configured suite | 27 failed, 1,619 passed, 15 skipped, 12 deselected, 14 warnings | Current recorded regression evidence; must still be re-established by WP0 for the implementation baseline. |

## Test layers

### Existing unit and contract coverage

Existing tests cover lattice regions and assignment, matrixed rule gates, inferred-grid consensus, row-only grouping, frame fences, spans, cell splitting, ink ledgers, topology validation, canonical emission, synthetic E2E behavior, and selected hand transcriptions. Key files include `test_table_regions.py`, `test_table_contract.py`, `test_table_typing.py`, `test_table_topology.py`, `test_table_ledger.py`, `test_cell_split_fixtures.py`, `test_synth_table_e2e.py`, `test_frame_fence.py`, `test_a2_transcribed.py`, `test_table_b_transcribed.py`, and `test_table_c_transcribed.py`.

### New unit tests

New tests should target additive evidence adapters, topology mappings, occupancy, reconciliation, conservation gates, resource limits, and failure propagation. Existing assertions and render pins remain unchanged.

### Integration tests

Run the real `segment_page() → detect_page() → resolve_page() → emit_nodes()` path for each detector family and both runner paths. Assert candidate evidence, topology, compatibility projection, canonical output, completeness accounting, and degraded status together.

### Property-based tests

Use Hypothesis or the repository’s approved property-testing mechanism only after dependency approval. Generate bounded row/column grids with empty cells, spans, missing boundaries, boundary displacement, wrapped lines, duplicate claims, and conflicting candidates. Properties include deterministic output, in-bounds cells, non-overlapping spans, exhaustive coordinate dispositions, single ownership, and conservation.

### Source and corpus tests

Use existing PDFs and hand transcriptions as read-only evidence. Add new fixtures only when the source artifact and expected geometry/content are independently documented. Never regenerate expected output from the implementation.

### Performance tests

Measure candidate count, boundary comparisons, reconstruction iterations, peak rows/columns/cells, elapsed time, and memory on synthetic stress pages and representative corpus pages. Resource-limit tests must assert deterministic degraded results.

## Stage A evidence-normalization qualification

Stage A tests verify normalization only; they must not assert newly accepted logical tables. Each adapter is tested against the existing detector result and a normalized record.

| Adapter | Required Stage A assertions |
| --- | --- |
| Lattice | Candidate bbox, dimensions, cell boxes, horizontal/vertical boundaries, frame evidence, source drawing references, assigned source lines, and strict acceptance status are preserved. |
| Matrixed/open | Frame identity, candidate line IDs, rule-intersection evidence, full-span row evidence, claimed ownership, and rejection when rules are absent are preserved. |
| Inferred/hybrid | Existing row levels, tile edges, gutter signals, slot assignments, span proposals, and rebuild audit are represented without rerunning inference. |
| Row-only | Row bands, line IDs, one-column strategy, rhythm/lane evidence, and prose/bullet/art/table veto reasons are retained. |
| Alignment proposal | Repeated row/column evidence and contributing text references are retained with `proposed` status; no canonical table is emitted by Stage A. |
| Native capture | Provider cell status, bbox, source references, dimensions, and explicit native merge facts are retained; absent merge facts remain absent. |
| Docling | Fallback grid, node references, normalized geometry, detector identity, and existing rejection diagnostics are retained without being labeled PyMuPDF-native. |

Stage A negative tests must prove that normalization does not move lines, delete rejected content, convert proposals into accepted tables, or turn inferred compatibility spans into native merge authority.

Stage A serialization tests must prove stable ordering of candidate IDs, boundary evidence, source references, diagnostics, and conflicts. Missing geometry and missing source references must serialize as explicit missing/unresolved evidence.

## T01–T24 qualification matrix

| ID | Case | Existing coverage | New qualification required |
| --- | --- | --- | --- |
| T01 | Fully ruled 3×4 | Synthetic ruled lattice and `test_pipeline_document.py` cover lattice emission; exact 3×4 common-topology mapping is not identified. | Add a source-linked 3×4 topology and canonical projection test. |
| T02 | Horizontal rules only | `t_quantities` and `test_table_typing.py` qualify inferred columns from ruled rows. | Assert common evidence and reconciliation records, not only `MatrixedGroup`. |
| T03 | Vertical rules only | No dedicated main-pipeline qualification identified. | Add synthetic vertical-only fixture and row-band reconstruction test. |
| T04 | Borderless 4×3 | Docling fallback has a 4×5 positive test; main alignment path is proposal-only. | Add main-pipeline evidence-qualified 4×3 fixture plus aligned-prose negative. |
| T05 | Mixed lattice/text | Inferred-grid rebuild combines ruled rows and text slots. | Add competing lattice/alignment observations and hybrid topology test. |
| T06 | Merged header across 3 columns | Full-width lattice span tests and topology colspan tests exist. | Add source-linked three-column header with physical/logical mapping. |
| T07 | Tall multirow cell | `test_tall_cell_span.py` and EE tests cover ruling vetoes. | Add topology source mapping and unresolved divider conflict case. |
| T08 | Empty interior cells | Lattice varied fixture and topology physical-empty tests exist. | Distinguish physical empty, logical absence, and missing geometry end-to-end. |
| T09 | Wrapped description | Flow/wrap and cell-line tests exist, but no exact logical-row adversary. | Add three-line wrapped cell with neighboring numeric cells and no phantom row. |
| T10 | Right-aligned numbers | Geometry cell homing is covered indirectly. | Add explicit right-alignment boundary evidence fixture. |
| T11 | Decimal-aligned values | No dedicated test identified. | Add numeric alignment fixture and prose/list false positives. |
| T12 | Multiple page tables | Frame-fence and page-layout tests cover side-by-side/stacked separation. | Assert candidate reconciliation does not merge separate regions. |
| T13 | Table adjacent to figure | Table contract and figure conditions cover separation. | Add source disposition test for figure/table boundary collision. |
| T14 | Aligned prose columns | Cornell and prose-frame rejection exist. | Add borderless candidate disagreement where prose remains flow. |
| T15 | Aligned bullet list | Bullet vetoes exist in row-only tests. | Add multi-column numeric bullet adversary at alignment-proposal boundary. |
| T16 | Broken rules | Rule stitching and veto tests exist. | Add fragmented rule reconstruction with explicit unsupported degradation. |
| T17 | Slight skew | No dedicated qualification identified. | Add skewed rules/text fixture with bounded clustering and deterministic result. |
| T18 | Rotated table | Geometry capture records rotation; table reconstruction test is absent. | Add rotated native PDF and either correct normalization or explicit degradation. |
| T19 | Nested tables | Nested cell split scenarios exist, not nested semantic tables. | Add nested-table fixture and explicit ambiguity/hierarchy decision test. |
| T20 | Cross-page continuation | No table continuation model/test identified. | Add multi-page fixture and explicit unsupported or continuation result. |
| T21 | Shaded no-stroke table | Shaded-banner negative exists. | Add positive shaded table only if independent text evidence qualifies it. |
| T22 | Scanned image-only | OCR pipeline exists, but no table qualification. | Add deterministic OCR provider fixture and explicit OCR/table evidence path. |
| T23 | Single-row quantity | `test_table_regions.py` explicitly qualifies 1×N lattices. | Add common topology and conservation assertion. |
| T24 | Single-column row stack | Row-only fixtures and E2E tests qualify it. | Add topology occupancy and canonical degraded/rejected boundary tests. |

## T01–T24 outcome policy

Each case has a required outcome category. A safe degradation is a qualified result only when source evidence and the reason are preserved and no successful canonical table is claimed.

| ID range/case | First reconstruction release outcome |
| --- | --- |
| T01–T17 | Mandatory successful reconstruction when the fixture provides the required evidence; failures are release blockers unless the case is explicitly marked unresolved by the source fixture. |
| T18 Rotated table | Successful reconstruction is mandatory only if normalized coordinates preserve the table; otherwise explicit `unsupported`/`degraded` with source evidence is the qualified outcome. |
| T19 Nested tables | Explicit `unresolved`/`degraded` with preserved evidence is acceptable for the first release; no false successful nested hierarchy. |
| T20 Cross-page continuation | Explicit `unsupported`/`degraded` is acceptable until continuation evidence and ownership are implemented; repeated headers alone cannot produce success. |
| T21 Shaded no-stroke table | Successful reconstruction is required only when independent text geometry evidence passes; otherwise safe rejection/degradation is the qualified outcome. |
| T22 Scanned image-only table | Successful OCR-assisted reconstruction requires a deterministic qualified OCR provider; otherwise explicit unsupported/degraded output is required. |
| T23–T24 | Mandatory successful reconstruction for the existing qualified single-row and row-only paths, with explicit degradation tests for insufficient evidence. |

The outcome category is part of every fixture’s expected result. A test that confirms safe degradation does not count as successful feature support.

## Detector-disagreement tests

Add synthetic and mocked-provider tests for:

- Lattice 3×3 versus alignment 3×4.
- Native 2×2 physical cells versus inferred colspan proposal.
- Matrixed frame candidate overlapping a lattice edge.
- Row-only candidate sharing lines with a matrixed candidate.
- Equal geometry/dimension candidates with different source references.
- Partial rules supporting rows but conflicting with text gutters.
- Candidate with missing cell geometry and otherwise complete text.

Each test must assert candidate IDs, precedence reason, unresolved conflict records, source ownership, and canonical outcome.

## Stage and package coverage

| Stage/package | Required qualification |
| --- | --- |
| Stage A / WP1–WP2 | Normalized evidence equality against existing detector results; stable IDs; no line movement; preserved rejected/proposed observations. |
| Stage B / WP3 | Row/column algorithm examples, boundary clustering, continuation handling, occupancy, span proposals, bounded termination, and unresolved outputs. |
| Stage C / WP4 | Precedence matrix, equal-confidence ties, dimension conflicts, native/inferred disagreements, and rejection preservation. |
| Stage D / WP5 | Content, structural, physical, and logical conservation partitions; failure injection; no dirty successful emission. |
| Stage E / WP6/WP9 | Both runner paths, topology-versus-legacy projection, canonical statuses, completeness findings, corpus regression, and source comparison. |

## Conservation and failure injection

Inject the following after each reconstruction stage:

- Drop one source line or span.
- Duplicate one line into two cells.
- Add a foreign line with no source reference.
- Move a fragment outside its source bbox.
- Create an out-of-bounds logical span.
- Reference an unobserved physical cell.
- Omit a coordinate disposition.
- Make compatibility cells disagree with topology.
- Corrupt a boundary source reference.
- Exceed a resource limit.

Expected results are explicit: normal success is prohibited for dirty or structurally invalid results; degraded/unresolved output must preserve the evidence and finding; rejected candidates must leave source content in flow.

The independent conservation assertions are:

```text
ContentAtoms = represented_once ⊔ explicitly_unresolved
             ⊔ explicitly_unassigned_flow ⊔ explicitly_rejected
             ⊔ extraction_failed
ObservedStructuralEvidence = observed_or_inferred_support
                            ⊔ conflicted ⊔ unsupported
MissingStructuralObligations = expected_but_not_observed
PhysicalObservations = represented ⊔ transformed ⊔ merged ⊔ explicit_empty
                      ⊔ unsupported ⊔ failed ⊔ unresolved
LogicalCoordinates = logical_cell ⊔ spanned_continuation
                    ⊔ explicit_empty
                    ⊔ explicit_logical_absence ⊔ unresolved
```

Tests must verify disjointness and exhaustiveness for each ownership/disposition partition, while allowing one structural evidence identity to have multiple support relationships. Missing structural obligations are tested separately and never counted as observed evidence. `audit_ink()` covers content line/span accounting and must be cross-checked with topology-level physical and logical dispositions.

Table-claim ownership and document-flow representation are separate partitions. A rejected table claim receives one `EXPLICITLY_REJECTED` final ownership assignment; the same source atom receives one linked ordinary-flow assignment and is emitted once in ordinary document flow. The diagnostic reference is not a second content atom and must not be counted twice in either partition.

## F-13–F-22 dedicated contract tests

These are synthetic evidence tests and must use expected records authored independently of the implementation. They must not regenerate expected outputs from the code under test.

| Finding | Required test assertions |
| --- | --- |
| F-13 ownership | Multiple provisional claims for one source atom survive reconciliation; exactly one final cell owner or one explicit non-owner disposition exists across the complete reconciliation group; transformations reference permitted word/span slices; partition is disjoint and exhaustive. |
| F-14 identity | Canonical identity vectors cover equivalent repeated runs, changed source digest, extraction configuration, schema, geometry, and source references. Stable source identity and extraction-instance identity are separately asserted. |
| F-15 immutability | Mutation attempts against nested evidence tuples, ownership records, mappings, confidence values, topology records, and defensive copies fail or leave the immutable record unchanged; mutating a candidate observation after topology construction cannot change topology or serialized output because topology stores `CandidateObservationSnapshot`, not `TableCandidateObservation`. |
| F-16 legacy compatibility | Actual current defaults (`valid`, `compatibility_projection`) and field names round-trip; old valid/no-evidence data remains unverified and is not promoted without shadow validation; new schema fields are additive. |
| F-17 mapping | Normal, explicit-empty, merged-origin/continuation, unresolved, missing, and incompatible physical observations validate bidirectionally with one final physical disposition each; merged continuations are logical-coordinate coverage records, never duplicate physical ownership mappings. |
| F-18 reconciliation | Pairwise cases cover native/lattice, lattice/alignment, matrixed/lattice, inferred/alignment, row-only/multicolumn, equal boundaries, dimension conflicts, missing references, equal detector evidence, and duplicate source claims; candidate ID never resolves an otherwise equal structural tie. |
| F-19 outcomes | State-transition tests prove mutually exclusive `accepted`, `accepted_unresolved`, `degraded`, and `rejected` predicates and table/page/document/completeness propagation. `accepted_unresolved` requires complete validation of available evidence; provider/geometry/resource limits that prevent complete validation select `degraded`; `terminated_by="completed"` alone cannot yield acceptance. |
| F-20 resources | Candidate, boundary, comparison, matrix, validation, serialization, and emission guards terminate deterministically, preserve bounded IDs/references, and prevent successful legacy bypass. |
| F-21 structural evidence | `ObservedStructuralEvidence` and `MissingStructuralObligation` records have independent identities and required fields; one shared boundary has one identity, multiple support relationships, one structural disposition, and no content ownership duplication; missing obligations cannot validate as observed evidence. |
| F-22 geometry | No-outer-boundary, one-axis boundary, coincident, fragmented, crossing, partial-region, rotated, zero-area, text-free, and drawing-only cases produce the specified termination and non-inventive outcomes. |

## Mandatory synthetic scenario fixtures

The following fixtures are required before implementation qualification:

- **Competing detectors:** one native span, three legitimate candidate claims, preserved provisional assignments, one final owner or unresolved conflict, and no duplicate content ownership.
- **Shared boundary:** one vertical-rule identity supports two adjacent cells and two candidates through support relationships without duplicate content ownership or structural failure.
- **Merged header:** one physical header origin has one physical mapping, while one origin and two continuation logical-coordinate coverage records cover three coordinates; emit one canonical cell with no duplicate physical or continuation ownership.
- **Empty versus missing:** observed empty, logical absence, and missing geometry remain three distinct dispositions and values.
- **Equal-strength conflict:** two candidates with equal evidence and different dimensions are both preserved with a stable conflict identity and unresolved outcome.
- **Dirty conservation:** a source span removed before projection produces a finding, retains source evidence, and cannot emit a normal successful table.
- **Resource exhaustion:** an occupancy-over-budget candidate allocates no full matrix, truncates no content, preserves bounded evidence references, and returns deterministic degraded/unresolved output.
- **Legacy topology:** an old payload with `status="valid"` and no new fields round-trips as an unverified compatibility projection and cannot claim source verification.
- **Global ownership conflict:** two independently valid candidates claim one source atom for different cells; candidate-local validation is insufficient, and the reconciliation-wide validator must reject one claim or return an unresolved/non-success result.
- **Immutable snapshot isolation:** mutate a mutable compatibility observation after constructing topology; the topology and canonical serialization remain unchanged because only immutable candidate snapshots are embedded.
- **Merged mapping:** one physical header observation maps once to an origin cell; one origin and two continuation `LogicalCoordinateCoverage` records cover three coordinates without three physical mappings.

## Property invariants

For every accepted topology:

```python
assert all(0 <= cell.row < topology.rows for cell in topology.cells)
assert all(0 <= cell.column < topology.columns for cell in topology.cells)
assert no_invalid_span_overlap(topology)
assert every_logical_coordinate_has_one_disposition(topology)
assert every_physical_observation_has_one_disposition(topology)
assert every_physical_observation_has_at_most_one_logical_owner(topology)
assert final_source_ownership_is_unique_across_reconciliation_scope(result)
assert source_ownership_counts(result) <= 1
assert conservation_validation_complete(result)
assert conservation_partition_is_exhaustive(result)
assert reconstruct(page_evidence) == reconstruct(page_evidence)
```

For `accepted_unresolved`, assert complete conservation validation, `required_evidence_complete=True`, verified source identity, explicit non-required unresolved records, complete agreeing shadow comparison, and no duplicate/lost ownership. For `degraded`, assert only what the validation state justifies: complete source capture must remain exhaustive for captured atoms, extraction failures must be explicit, bounded evidence and findings must be preserved, and no successful canonical status is allowed. Do not assert exhaustive topology, physical, or logical partitions when the validator stopped before establishing them. A safe degraded diagnostic projection requires source attribution, no known duplicate/lost ownership, serializable uncertainty, and an explicit `degraded` status; incomplete or unsafe attribution requires `rejected`. The last equality means deterministic serialized structure, not object identity.

## Final residual contract fixtures

Each fixture below must specify exact records, validator findings, and canonical outcome; asserting only that construction does not raise is insufficient.

| Fixture | Expected records and validation result |
| --- | --- |
| Mutable snapshot isolation | Construct topology from a mutable compatibility observation, mutate its nested lists, and assert the stored `CandidateObservationSnapshot` and canonical serialization are unchanged. `accepted`/`degraded` outcome is unaffected by the mutation. |
| Global ownership conflict | Candidates A and B in one `ownership_scope_id` claim `span:S` for different cells. Candidate-local claims remain preserved; global validation rejects one or returns unresolved/non-success. Two final owners are invalid. |
| Merged header | One physical observation has one origin mapping; one origin and two continuation `LogicalCoordinateCoverage` records cover three coordinates. No continuation has a physical owner and one canonical cell is emitted. |
| Absent coordinate | `LogicalCoordinateCoverage(logical_cell_id=None, role="explicit_absence")` is valid only with no physical observation IDs and an explicit logical-absence disposition. |
| Physical empty coordinate | One physical observation has mapping role `empty`, disposition `explicit_empty`, and coverage role `explicit_empty` tied to a logical empty cell; one explicit empty canonical cell is emitted and the coordinate counts complete. |
| Unresolved coordinate | `LogicalCoordinateCoverage(logical_cell_id=None, role="unresolved")` is valid only with an unresolved finding and non-accepted outcome; it cannot reference a fabricated cell. |
| Rejected source atom retained in flow | `EXPLICITLY_REJECTED` maps to the table-claim `explicitly_rejected` category, has no logical cell owner, and links to exactly one ordinary-flow assignment emitted once; the rejected claim remains auditable without double-counting the atom. |
| Invalid ownership lifecycle | Provisional/final mismatches, final non-owner with a logical cell, final owner for a rejected candidate, duplicate final records, and out-of-scope candidates each produce deterministic validation findings. |
| Unknown ownership scope | A final assignment whose candidate is not in the reconciliation group's `ownership_scope_id` is invalid and cannot produce `accepted`. |
| Invalid missing obligation | Missing x/y/both-axis geometry cases, reversed intervals, mixed scalar/bbox geometry, missing coordinate system, and unknown source scope are rejected as invalid obligations. |
| Orphan structural support | A support references missing observed evidence, or observed evidence references missing support; both directions fail validation. |
| Shared structural support | One observed evidence identity supports multiple candidates/cells through distinct support records; identity remains singular, support is shared, and content ownership is unchanged. |
| Unverified clean topology | Ownership, conservation, and mapping are clean but `source_verification="not_verified"`; outcome is deterministically `degraded`, never `accepted`. |
| Resource incomplete validation | A limit prevents complete validation but safe attribution remains; outcome is `degraded`, not `accepted_unresolved`. |
| Unsafe projection | Invalid ownership, invalid mapping, or unsafe resource violation produces `rejected` and preserves source evidence. |
| Legacy topology | Old `status="valid"` topology with no additive fields remains an unverified compatibility projection and cannot claim `accepted`. |

## F-36–F-41 adversarial fixtures

| Finding | Required concrete fixture and expected result |
| --- | --- |
| F-36 outcome/conservation | Construct every truth-table row, including dirty conservation plus non-required unresolved, incomplete conservation validation, verified status without source evidence, clean ownership with dirty conservation, required/non-required unresolved contradiction, incomplete validation with an all-evidence claim, unsafe projection with successful-status claim, and required-evidence contradictions. Each produces the specified deterministic outcome and finding. |
| F-37 empty coverage | Exercise observed content, observed empty, known logical absence, merged continuation, unresolved coordinate, extraction failure, unsupported physical observation, and physical-empty/logical-populated conflict with exact mapping, coverage, canonical emission, completeness, and outcome records. |
| F-38 qualified identity | Use two tables with identical local coordinates and assert distinct qualified IDs; inject cross-table and cross-ownership mapping references and assert both mapping-index and denormalized-owner validation fail. |
| F-39 support roles | Construct valid and invalid records for every support role, zero-support unsupported/conflicted evidence, rejected-candidate diagnostics, multiple targets, orphan targets, and cross-scope references; assert exact findings. |
| F-40 rejected flow | Reject a candidate claim, create one linked ordinary-flow assignment, emit the atom once as document flow, retain the rejected claim and diagnostic, and assert neither partition double-counts the atom. Include unclaimed and extraction-failed atoms plus a table-owned atom that must not receive ordinary-flow emission. |
| F-41 partial validation | Exercise complete capture/incomplete topology validation, incomplete capture with explicit extraction failure, occupancy exhaustion before allocation, later validation exhaustion, safe degraded projection, and unsafe projection rejection. Assertions are limited to proven partitions and never claim unverified conservation is exhaustive. |

## F-42–F-45 closure fixtures

| Finding | Required concrete fixture and expected result |
| --- | --- |
| F-42 flow cardinality and linkage | Cover every final ownership disposition with exactly one document-wide representation: canonical-table owner, unclaimed ordinary flow, rejected claim linked to one ordinary-flow assignment plus preserved reconciled claim, unresolved withheld representation, and extraction failure. Add negative cases for missing/duplicate flow records, wrong or cross-scope ownership references, source-atom mismatch, table-plus-flow double emission, and multiple reconciliation scopes producing multiple document representations. |
| F-43 lifecycle transition identity | Construct provisional, reconciled accepted/rejected/unresolved, and final owner/non-owner records. Reconciled records retain non-null candidate identity, require `prior_assignment_id`, preserve logical target/reason rules, and final non-owner records link back without erasing the candidate-specific claim. Missing, duplicate, wrong-source, and wrong-candidate transition references fail deterministically. |
| F-44 required-evidence outcome gates | Add truth-table cases for verified/unverified source with and without non-required unresolved positions, explicit `required_evidence_complete` true/false, missing required evidence incorrectly marked complete, qualification contradiction, incomplete shadow comparison, and contradictory source-verification flags. Unverified unresolved output is `degraded`; only verified clean complete unresolved output is `accepted_unresolved`. |
| F-45 coverage scope qualification | Use identical local coordinates in two tables/scopes; assert distinct coverage identities and reject missing, cross-table, and cross-scope logical-cell/physical-observation references. Every coverage record must carry and match `ownership_scope_id`. |

### F-42–F-45 synthetic record vectors

The closure fixtures use authored records rather than construction-only checks. The following compact vectors define the minimum inputs and expected results:

| Vector | Input records | Expected validator result and outcome |
| --- | --- | --- |
| `flow-rejected-A1` | `A1` in document `D`; provisional `P1(scope=S,candidate=C1,A1)` → reconciled `R1(rejected,C1,A1)` → final `F1(EXPLICITLY_REJECTED,candidate=None,A1,prior=R1)`; `FlowAssignment(FA1,D,A1,S,F1,related=R1,ordinary_flow,emitted_once=True)`. | Valid; one ordinary-flow emission, rejected claim retained, no duplicate/lost-content finding. |
| `flow-unclaimed-A2` | `A2` has no candidate claim; final `F2(EXPLICITLY_UNASSIGNED_FLOW,candidate=None,A2)`; `FlowAssignment(FA2,D,A2,scope=None,ownership=None,ordinary_flow,emitted_once=True)`. | Valid; exactly one ordinary-flow emission and no synthetic candidate. |
| `flow-owned-A3` | Final `F3(FINAL_CELL_OWNER,candidate=C3,A3,cell=L3)`; `FlowAssignment(FA3,D,A3,S3,F3,canonical_table,emitted_once=True)` plus an injected ordinary-flow `FA3b`. | `FA3` valid; `FA3b` rejected as duplicate document representation/table-plus-flow emission. |
| `flow-failed-A4` | Final `F4(EXTRACTION_FAILED,candidate=None,A4,reason=missing capture)`; `FlowAssignment(FA4,D,A4,scope=None,ownership=F4,extraction_failed,emitted_once=False)`. | Valid failure accounting; no canonical or ordinary-flow content emission. |
| `flow-invalid-links` | Duplicate `FA5/FA6` for `A5`; `FA7` links `F7` from scope `S2` to `A5` in `S1`; `FA8` links `F8` to `A6`; rejected `F9` has no flow assignment. | Deterministic duplicate, cross-scope, source-mismatch, and missing-link findings; non-success outcome. |
| `lifecycle-C1` | Provisional `P10(C1,A10,L10)`; reconciled `R10(EXPLICITLY_REJECTED,C1,A10,L10,prior=P10)`; final `F10(EXPLICITLY_REJECTED,None,A10,None,prior=R10)`. | Valid lineage; candidate identity remains on `R10`, final non-owner has no candidate, and the final record is not mistaken for the reconciled claim. |
| `lifecycle-invalid` | Reconciled `R11` with null candidate, `R12` with `prior=P-other`, final `F12` with missing prior, and duplicate final records for `A11`. | Deterministic lifecycle/reference findings; no accepted outcome. |
| `outcome-U1` | Clean complete result, `required_evidence_complete=True`, verified source, no unresolved, agreeing complete shadow. | `accepted`. |
| `outcome-U2` | Same as U1 with non-required unresolved records. | `accepted_unresolved`. |
| `outcome-U3` | Same as U2 but `source_verification=not_verified`. | `degraded`. |
| `outcome-U4` | Clean retained records, `conservation_validation_complete=False`, `required_evidence_complete=False`, no known unsafe projection. | `degraded`; no exhaustive conservation assertion. |
| `outcome-U5` | `required_evidence_complete=True` but required obligation missing, with `required_evidence_inconsistent=True`. | `rejected` with contradiction finding. |
| `coverage-T1/T2` | Two tables `T1/T2` in scopes `S1/S2`, both local `(row=0,column=0)`, distinct qualified cell/coverage IDs; injected coverage from `T1/S1` referencing cell/physical observation from `T2/S2`. | Same-table records valid; injected cross-table/scope reference rejected. |

The outcome decision tests must also cover the complete ordered function: invalid state, dirty ownership, unsafe projection, incomplete validation, unverified evidence, required unresolved evidence, non-required unresolved evidence, clean verified acceptance, and the final defensive rejection branch.

The outcome matrix must additionally cover dirty conservation with non-required unresolved positions (`rejected`), incomplete conservation validation (`degraded`), incomplete or disagreeing shadow comparison (`degraded`/`rejected`), contradictory flag combinations (`rejected`), clean unresolved output with completed agreeing shadow comparison (`accepted_unresolved`), and clean verified output (`accepted`).

## Regression strategy

Run the existing focused table cluster before and after each work package, then the full configured suite. Preserve historical failure results and add new run records. Do not change tests or pins to obtain a pass. Real PDF comparisons must include source identity, page selection, environment, and whether visual canonical rendering was independently available.

## Performance and limits

Test candidate cap, maximum rows, columns, cells, boundary comparisons, reconstruction iterations, and subdivision iterations. Each over-limit test must assert a structured reason, bounded runtime, preserved source evidence, and non-success status. Include pages with many drawings and many text lines to expose nested comparisons.

## Acceptance gates

Phase 2 implementation is not qualified until all existing tests remain explained, new mandatory tests pass, unresolved cases are explicit, conservation is enforced in production emission, and current full-suite/source-comparison evidence is recorded. Readiness remains `NOT READY` while mandatory gates are blocked.
